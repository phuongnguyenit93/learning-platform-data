# Separating Rules, Executors, and Error-Handling Policies

> **Chapter:** Implementation with Java  
> **Module:** DATA_QUALITY  
> **Objective:** Design a data quality checking system in Java 17 where **quality rules**, **execution and evidence collection (executor)**, and **result/error handling policies (policy)** have clear boundaries. Learners build typed outcomes PASS/FAIL/INSUFFICIENT_DATA/NOT_APPLICABLE, distinguish rule execution failures from data outcomes, handle missing sources, replay, versioning, retry/quarantine/hold/publish, verify expected rule-instance coverage, persist metrics/evidence with SQL, and test anomalous scenarios on sample data. The principles apply across all six dimensions: **completeness, validity, accuracy, consistency, uniqueness, and timeliness**.

## 1. Design Problem: A `boolean isValid` Function Is Not Enough for DATA_QUALITY

In an order-processing project, a developer might start with this Java snippet:

```java
// Intentionally oversimplified example; DO NOT use as a DQ architecture.
boolean isValid(Order o) {
    return o.customerId() != null
        && o.amount().signum() > 0;
}
```

This code ignores a whole series of critical questions:

- When `status=REFUNDED`, a negative amount can be valid; applying a positive-amount rule to every order type is **wrong applicability**.
- When `status=UNKNOWN_CODE`, there is insufficient information to decide whether a PAID-only rule applies; returning false and treating it as an amount FAIL will **report the wrong root cause**.
- When the customer registry/CDC is not sealed yet, a missing lookup does not prove the ID is invalid; it may require `INSUFFICIENT_DATA`.
- If a database lookup times out, that is an **execution failure**, not bad data.
- If the source fails to send event O12, a pipeline looping over 11 records has no object on which to call `isValid(O12)`; completeness must use an independent **expected manifest**.
- If the broker retries O04 under a new delivery ID, scanning raw deliveries will count O04 twice.
- When one record fails two rules simultaneously, we must count **two rule violations** but **one defective logical record**.
- If a check fails, should the record be quarantined, an alert sent, the whole batch blocked, or the source corrected? **Operational policy** is not the check definition.
- If a worker crashes right after writing a result but before ACK, a retry can duplicate metrics/effects without idempotency.
- If a rule changes version, dashboards cannot compare old vs. new PASS rates without storing versions and denominators.

A structure like `try { if (!valid) throw ...; sendToDLQ(); } catch(Exception e) { retry(); }` mixes **bad data**, **infrastructure failures**, and **remediation actions**, causing invalid records to retry forever or quarantining records that merely timed out.

**Core idea:** a trustworthy DQ result requires separating at least three components:

1. **Rule:** "Which business contract does this data satisfy or violate, over which applicable population, with what evidence?"
2. **Executor:** "At which snapshot/version was the rule run? Did it produce complete, trustworthy results? How are technical errors and retries handled?"
3. **Policy:** "Given verified results, severity, source readiness, and business risk, may the system accept, warn, quarantine, hold, or reject publication?"

### 1.1. Separation of Responsibilities Does Not Mean Disconnection

A rule **does not** directly send emails, quarantine records, or update dashboards. An executor **does not** arbitrarily turn `U` into `FAIL` for convenience. A policy **does not** recompute business truth with a separate predicate while ignoring rule outputs. The three layers connect through **typed, versioned contracts with provenance**.

### 1.2. Example: One Record with Two Violations but One Primary Action

Order O10 is missing `customer_id` and arrived 35 minutes late. The rules produce:

```text
CUSTOMER_REQUIRED     -> FAIL / missing customer
STATUS_DOMAIN         -> PASS
PAID_AMOUNT_POSITIVE  -> NOT_APPLICABLE / status PENDING
ARRIVAL_WITHIN_15M    -> FAIL / 35 minutes

quality counts:
    rule FAIL instances = 2
    distinct bad logical events = 1

policy:
    QUARANTINE record because required customer missing
    ALSO emit lateness telemetry/alert according to policy
```

Policy prioritizes the business-protective action **QUARANTINE**, while preserving all rule outcomes for root-cause analysis. Do not write `else if` in the rule layer such that detecting a customer FAIL skips the timeliness rule.

## 2. Three-Layer Architecture and Surrounding Contracts

### 2.1. Overall Diagram

```mermaid
flowchart TD
    A["Producer manifests + raw deliveries"] --> B["Canonical input / revision guard"]
    B --> C["RuleExecutor: snapshot, attempt, budget, evidence"]
    R["Versioned rule catalog + pure rule implementations"] --> C
    F["Reference snapshots / contracts"] --> C
    C --> D["Typed evaluation receipts + execution states"]
    E["Expected rule-instance inventory"] --> G["Result reconciliation"]
    D --> G
    G --> H["DecisionPolicy: severity, retry, quarantine, hold"]
    H --> I["Idempotent effect executor + outbox"]
    I --> J["Accepted view / quarantine / alerts / publish gate"]
    J --> K["Consumer applied-generation proof"]
    G --> L["P/F/U/N/A/M metrics + coverage + evidence"]
    K --> L
```

Alongside the three core layers lies the **input/output management boundary**: source manifests, authoritative revisions, reference readiness, output ledgers, and consumers. If inputs are missing or results are absent, no pure Java rule can detect all errors on its own.

### 2.2. Responsibility Boundary Table

| Component | Responsible For | Strictly Avoid |
| --- | --- | --- |
| **Rule definition** | Rule ID/version, dimension, applicable population, thresholds, reason codes, checking logic on normalized data. | Network retries, DB commits, sending alerts, deleting records. |
| **Rule evaluator** | Returning grounded P/F/U/N/A outcomes from pinned inputs/context. | Deciding business actions or turning timeouts into data FAILs. |
| **Executor/orchestrator** | Scheduling expected checks, concurrency/attempts, timeouts, error classification, receipts, tracing, idempotency. | Rewriting business rules inside `catch` blocks. |
| **Policy engine** | Mapping trusted outcomes + severity + source/scope risk → actions/holds/escalations. | Mutating source truth or ignoring U/MISSING to keep the pipeline green. |
| **Effect handler** | Writing quarantines, metric runs, outbox, alerts/consumer reconciliation by idempotency key. | Using bare `event_id` when namespace/version matters. |
| **Governance/catalog** | Approving versions, rule ownership, exceptions, priorities, SLAs/thresholds, audits. | Silent config edits that break reproducibility. |

### 2.3. Dependency Direction

```text
domain model / Rule contracts
           ↑
     pure rules
           ↑
    executor adapters
           ↑
         policy
           ↑
     effect adapters

External source/ref/storage/broker APIs are injected through ports,
not hardcoded inside business predicates.
```

The arrows here represent **dependency on shared contracts**; in implementation, hexagonal/clean architecture can be used so orchestration layers depend on interfaces like `Rule`, `ResultStore`, `ReferenceProvider`, and `ActionSink` rather than concrete database vendors.

### 2.4. When Does a Rule Need Reference Data?

Not every rule is a pure predicate looking at a single row. An accuracy or referential-integrity rule may require a **verified reference snapshot**. There are two approaches:

1. The executor prepares an `EvaluationContext` containing the customer registry as-of/proof and invokes a **deterministic rule** on that snapshot.
2. The rule receives a **read-only reference port**, while the executor pins source/ref versions, allocates a budget, and classifies timeouts so the rule never swallows errors and returns FAIL.

For our practice exercises, choose approach (1): rules perform no I/O. That makes unit tests fast and reproducible; reference readiness/incompleteness is expressed in context/outcomes rather than inside any rule's `catch(SQLException)`.

## 3. Three State Spaces That Must Never Be Collapsed

### 3.1. Data Evaluation Outcomes

| Outcome | Meaning | Example |
| --- | --- | --- |
| **PASS** | Rule applies, data/evidence is sufficient, condition holds. | PAID amount=100 VND >0. |
| **FAIL** | Rule applies, evidence is sufficient, condition is violated. | PAID amount=-20 VND. |
| **INSUFFICIENT_DATA (U)** | Rule ran, but required conditions or evidence are insufficient. | Status unknown so paid-only applicability is undetermined; reference not yet sealed. |
| **NOT_APPLICABLE (N/A)** | Proven grounds that the rule does not apply to this event/scope. | Amount-positive rule applies only to PAID; REFUNDED is excluded. |

**Rule logic can identify known invalid data even when a dependent rule cannot decide yet.** For example, `STATUS_DOMAIN=FAIL` on `UNKNOWN_CODE` while `PAID_AMOUNT_POSITIVE=U`; do not count `U` as a second FAIL. To know how many records are defective, count by *rule FAIL* and take the union at logical grain.

### 3.2. Execution and Measurement Collection States

| Execution/Collection State | Meaning | Initial Action |
| --- | --- | --- |
| **SUCCEEDED** | A rule outcome was produced for the right snapshot; still needs proof validation/persistence. | Send to result reconciliation. |
| **RETRYABLE_FAILURE** | Transient infrastructure failure; no trusted outcome yet. | Retry per budget/idempotency. |
| **PERMANENT_FAILURE** | Config/contract/code error not resolved by immediate retry. | Escalate/dead-letter execution, block mandatory measurement. |
| **MISSING_RESULT** | Expected check absent from trusted result store at cutoff. | Reconcile/retry worker, never auto-assign PASS. |
| **STALE_RESULT** | Result exists, but source/rule/ref version differs from expected. | Re-evaluate, never mix into the metric run. |
| **DUPLICATE_CONFLICT** | Two receipts share an idempotency scope with differing outcomes/hashes. | Quarantine evidence and investigate. |

**MISSING_RESULT** is detected when reconciling the expected inventory against actual trusted receipts; individual rule code cannot return MISSING_RESULT for an event the executor never invoked.

### 3.3. Operational Decisions Are Neither Data Nor Execution Outcomes

| Action | Meaning | Scope |
| --- | --- | --- |
| **ACCEPT** | Admit row into accepted stream/view when rule gates pass. | Record/effect. |
| **ACCEPT_WITH_ALERT** | Still use row, but emit alert/metric for soft rule. | Record + alert. |
| **QUARANTINE** | Retain raw/evidence and exclude row from trusted outputs. | Record/partition. |
| **HOLD_FOR_EVIDENCE** | Wait for sufficient source/ref/truth or rule results; do not auto-FAIL/ACCEPT. | Record/partition/batch. |
| **RETRY_EVALUATION** | Rerun measurement task; do not retry to "fix" bad data. | Evaluation attempt. |
| **REJECT_PUBLICATION** | Block data product/run publication per mandatory gate. | Batch/window/product. |
| **ESCALATE** | Route issue to owner with reason, impact, and deadline. | Incident/operations. |

One record can have a **primary action** like QUARANTINE plus multiple **secondary effects** such as alerts, rechecks, and evidence writes. Policy must store **reasons and versions**, not just an `accepted` boolean.

### 3.4. Three Distinct Result Structures

```text
RuleDecision:
  rule_id, rule_version
  outcome = P/F/U/N
  reason_code
  evidence_ref / applicability_proof

ExecutionReceipt:
  logical_event_key, source_revision
  rule_id/version, reference snapshot
  run_id/attempt_id
  execution_state
  optional RuleDecision when succeeded
  error_class (sanitized)

PolicyDecision:
  policy_version, scope, triggering rule(s)
  primary_action + secondary effects
  reason, owner, review_deadline
  input receipt IDs / evidence digest
```

**SUCCEEDED** paired with `outcome=FAIL` is completely normal: measurement **completed successfully and detected defective data**. Conversely, a timed-out run has no `outcome=FAIL` because the data was never evaluated.

## 4. End-to-End Scenario: 12 Expected Orders, 11 Logical Arrivals, 12 Deliveries

### 4.1. Source Contract and Grain

Source `POS_A`, tenant `T1`, batch `B-2026-12-10`, logical key:

```text
(tenant_id, source_system, batch_id, order_id)
```

Manifest `M1` is **sealed and verified**, listing expected O01..O12 (12 keys). The producer sends 11 logical events O01..O11; O12 does not arrive before cutoff. O04 is redelivered under a different delivery ID, making raw delivery count = 12. In the fixture, each logical event has a single authoritative source revision 1.

Rule catalog version `rules-v1`:

| Rule ID | Dimension | Applicable Population | PASS Condition |
| --- | --- | --- | --- |
| `CUSTOMER_REQUIRED` | Completeness | Every arrived canonical order. | Customer ID has a nonblank value per normalization policy. |
| `STATUS_DOMAIN` | Validity | Every arrived canonical order. | Status in PAID/PENDING/CANCELLED/REFUNDED. |
| `PAID_AMOUNT_POSITIVE` | Validity | Valid PAID status only. | Numeric amount >0 VND; invalid status → U; valid non-PAID → verified N/A. |
| `ARRIVAL_WITHIN_15M` | Timeliness | Every canonical order with reliable event/first-arrival times. | First arrival non-negative and lag ≤15 minutes. |

These rules **do not** suffice to prove financial accuracy or referential existence; those require independent, versioned truth/reference snapshots.

### 4.2. Sample Data

| Order | Customer | Status | Amount VND | Arrival lag | Note |
| --- | --- | --- | ---: | ---: | --- |
| O01 | C01 | PAID | 100 | 2 minutes | Passes all four rules. |
| O02 | C02 | PAID | 200 | 3 minutes | Passes. |
| O03 | Blank | PAID | 150 | 3 minutes | Customer required FAIL. |
| O04 | C04 | PAID | 80 | 2 minutes | Has an extra delivery replay. |
| O05 | C05 | PAID | -20 | 3 minutes | Paid amount FAIL. |
| O06 | C06 | REFUNDED | -30 | 2 minutes | Paid-only rule N/A. |
| O07 | C07 | CANCELLED | 70 | 2 minutes | Paid-only rule N/A. |
| O08 | C08 | PENDING | 90 | 4 minutes | Paid-only rule N/A. |
| O09 | C09 | PAID | 50 | 21 minutes | Arrival late FAIL. |
| O10 | NULL | PENDING | 60 | 35 minutes | Customer FAIL **and** late FAIL. |
| O11 | C11 | UNKNOWN_CODE | 120 | 3 minutes | Status FAIL; paid amount U. |
| O12 | — | **Did not arrive** | — | — | Expected missing source; no row to run rules on. |

Do not arbitrarily mark O12 as FAIL on all four row rules. It is **source missing** per the verified manifest; record-level validity/timeliness have no data to evaluate.

### 4.3. Result Oracle

```text
expected logical source keys          12
arrived canonical logical orders      11
raw transport deliveries              12
missing source keys                    1  (O12)
extra delivery                         1  (O04 replay)

CUSTOMER_REQUIRED:       P=9,  F=2, U=0, N=0
STATUS_DOMAIN:           P=10, F=1, U=0, N=0
PAID_AMOUNT_POSITIVE:    P=5,  F=1, U=1, N=4
ARRIVAL_WITHIN_15M:      P=9,  F=2, U=0, N=0

trusted logical rule decisions        44 (11 x 4)
outcomes overall P/F/U/N          33 / 6 / 1 / 4
distinct logical orders with FAIL      5
total rule FAIL instances              6
observed canonical amount VND        870
observed PAID amount VND             560
```

From the 11 canonical orders:

- O03, O05, O09, O10, O11 are **5 distinct orders** with at least one FAIL.
- O10 has **two** violations, so total FAIL instances = 6.
- `PAID_AMOUNT_POSITIVE` has exactly 6 applicable confirmed PAID orders: 5 PASS, 1 FAIL; N/A=4, U=1.
- Raw amount if adding O04's replay of 80 becomes **950 VND**, but that is a delivery-level sum, not the observed logical order sum or verified revenue.
- Timeliness "on time among arrived" = `9/11 ≈ 81.82%`; "source arrival completeness" = `11/12 ≈ 91.67%`. Never swap denominators or call missing O12 "on time."

### 4.4. Illustrative Application Policy

**Rule severity/gating** approved by the policy owner for this lesson:

```text
HARD:
  CUSTOMER_REQUIRED
  STATUS_DOMAIN
  PAID_AMOUNT_POSITIVE

SOFT / observe-and-alert:
  ARRIVAL_WITHIN_15M

If mandatory rule execution missing/error:
  RETRY_EVALUATION, HOLD record/product until reconciled
If any trusted HARD FAIL:
  QUARANTINE
Else if HARD U:
  HOLD_FOR_EVIDENCE
Else if only SOFT FAIL:
  ACCEPT_WITH_ALERT
Else:
  ACCEPT

Batch source completeness:
  O12 missing at verified cutoff -> REJECT_PUBLICATION
  unless an explicit scoped waiver is approved and audited
```

Points to remember: **quarantining a record** does not fix the source; **reject publication** is a data product gate, not a row outcome. Illustrative policies can change by risk profile (finance, reporting, monitoring) and must retain version, owner, and cutoff.

### 4.5. Expected Action Breakdown

| Policy Action Across 11 Arrived Orders | Orders | Count |
| --- | --- | ---: |
| QUARANTINE (HARD FAIL) | O03, O05, O10, O11 | 4 |
| ACCEPT_WITH_ALERT (SOFT FAIL only) | O09 | 1 |
| ACCEPT | O01, O02, O04, O06, O07, O08 | 6 |
| HOLD_FOR_EVIDENCE | None when fixture results are complete. | 0 |
| RETRY_EVALUATION | None when rule runs succeed. | 0 |

O11 has `STATUS_DOMAIN` FAIL and PAID rule `U`; policy selects **QUARANTINE due to HARD FAIL**, without letting HARD U mask FAIL. O10 has a hard customer FAIL and a soft late FAIL, so it is also QUARANTINED while keeping lateness evidence. O12 does not appear in the row-level actions table; the batch gate rejects per the manifest. These are **two scopes** that must be calculated separately.

## 5. Domain Model Design in Java 17: Typed Results, No Ambiguous Booleans

### 5.1. Immutable Records for Input

Java 17 provides `record`, ideal for data without mutable setters:

```java
import java.math.BigDecimal;
import java.time.Instant;

record OrderEvent(
    String tenantId,
    String sourceSystem,
    String batchId,
    String orderId,
    long sourceRevision,
    String customerId,
    String status,
    BigDecimal amountVnd,
    Instant eventAt,
    Instant firstIngestedAt,
    String payloadFingerprint
) {}
```

Never use `double` for money, and never let presentation/UI auto-normalize status and silently alter source evidence. A `record` is only immutable at field-reference level (**shallow immutable**); if it holds mutable `List`/`Map`, defensive copying or unmodifiable contexts are required. JSON/PII payloads should be handled at boundaries under ACLs rather than printed raw into error logs.

### 5.2. Four Outcomes and Meaningful Reason Codes

```java
enum QualityOutcome {
    PASS,
    FAIL,
    INSUFFICIENT_DATA,
    NOT_APPLICABLE
}

record RuleDecision(
    QualityOutcome outcome,
    String reasonCode,
    String evidenceRef
) {
    RuleDecision {
        java.util.Objects.requireNonNull(outcome);
        java.util.Objects.requireNonNull(reasonCode);
        java.util.Objects.requireNonNull(evidenceRef);
    }
}
```

An **evidence reference** can be a locator, manifest digest, or hashed assertion in a real system. The fixture uses placeholder labels to illustrate structure; never treat a string `"evidence-ok"` as a signed proof. Avoid embedding customer IDs, raw SQL, or secrets inside `reasonCode`.

Examples:

```text
PASS + "PAID_AMOUNT_POSITIVE" + rule-input-snapshot-ref
FAIL + "PAID_AMOUNT_NON_POSITIVE" + rule-input-snapshot-ref
U    + "STATUS_UNKNOWN_FOR_PAID_RULE" + rule-input-snapshot-ref
N/A  + "NON_PAID_STATUS_EXCLUDED" + applicability-contract-ref
```

`RuleDecision` does not carry `status=SUCCEEDED`; that belongs to **ExecutionReceipt**.

### 5.3. Execution Record Keeps Operational State Independent

```java
enum ExecutionState {
    SUCCEEDED,
    RETRYABLE_FAILURE,
    PERMANENT_FAILURE,
    MISSING_RESULT,
    STALE_RESULT
}

record ExecutionReceipt(
    String evaluationKey,
    String ruleId,
    String ruleVersion,
    String attemptId,
    ExecutionState state,
    RuleDecision decision,
    String safeFailureCode
) {
    ExecutionReceipt {
        if (state == ExecutionState.SUCCEEDED
            && decision == null) {
            throw new IllegalArgumentException(
                "Succeeded execution needs a decision"
            );
        }
        if (state != ExecutionState.SUCCEEDED
            && decision != null) {
            throw new IllegalArgumentException(
                "Non-success cannot claim trusted DQ outcome"
            );
        }
    }
}
```

The snippet above is a **standalone contract sketch** for explanation; section 9 provides a **complete single-file Java program** applying the same principles with shorter internal type names. `MISSING_RESULT` is not emitted by a specific failed execution; it appears at the reconciliation layer when an expected receipt is absent, so production systems typically store it as a collection status rather than forcing rule code to emit it.

### 5.4. Pure Rules and Versioned Context

```java
interface QualityRule<T> {
    String id();
    String version();
    RuleDecision evaluate(
        T record,
        EvaluationContext context
    );
}

record EvaluationContext(
    String sourceSnapshotId,
    String ruleSetVersion,
    String referenceSnapshotId,
    boolean referenceReady,
    Instant asOfCutoff
) {}
```

In production architecture, `EvaluationContext` also carries permissions/tenant, currency/rule semantics, a verified expected manifest locator, and provenance. Never use an unconditional boolean `referenceReady=true` to assume all references exist; confirm **the snapshot is sealed/verified and complete for the keyspace**. When context is immutable and source/ref versions are pinned, rules can replay deterministically.

### 5.5. Typed Outcomes Prevent Catch-All Handlers

Compare:

```java
// Wrong: every error turns into a data FAIL.
try {
    return lookupAndValidate(input);
} catch (Exception ignored) {
    return false;
}
```

With the new design:

```text
source has authoritative contradictory value
    -> RuleDecision FAIL

reference absent because not sealed
    -> RuleDecision INSUFFICIENT_DATA

reference lookup cannot connect
    -> ExecutionState RETRYABLE_FAILURE

rule code throws NullPointerException
    -> ExecutionState PERMANENT_FAILURE
       or incident investigation, not data FAIL

rule expected but no persisted receipt
    -> MISSING_RESULT on reconciliation
```

Even a rule without external I/O can throw an exception due to a code bug; the executor must protect result persistence and monitoring without falling back to PASS. Classifying transient vs. permanent errors requires concrete infrastructure/version error policies; do not blindly assume every `RuntimeException` is retryable.

## 6. Rule Design: Applicability, Predicates, and Evidence

### 6.1. The Rule Catalog Is a Contract, Not Just a Class Name

Each rule needs versioned metadata:

```yaml
id: "PAID_AMOUNT_POSITIVE"
version: "1.0.0"
dimension: "VALIDITY"
target_grain: "tenant,source,batch,order_id,source_revision"
applicability:
  source_status_version: "status-contract-v1"
  known_paid_status: "PAID"
  verified_exclusions:
    - "PENDING"
    - "CANCELLED"
    - "REFUNDED"
  unknown_status: "INSUFFICIENT_DATA"
predicate:
  amount_currency: "VND"
  amount_format: "NUMERIC"
  required_for_paid: true
  strictly_greater_than: 0
evidence:
  require_source_payload_version: true
  require_rule_version: true
owner: "data-quality-rule-owner"
```

For real multi-currency sources, amounts must include currency and effective conversion rules; do not compare `amount>0` directly against unparsed strings or arbitrary currencies. The "paid amount positive" rule is a **validity business rule**, not proof that the amount matches the invoice (accuracy).

### 6.2. Separating Applicability from Predicate

A conditional rule has two logical steps:

1. **Determine applicability with evidence:** PAID status → applicable; other valid status → N/A; unknown status → U.
2. **Only when applicable:** amount >0 → PASS, while NULL/0/negative → FAIL per contract.

```java
// Pseudocode: no external I/O, evidenceRef is illustrative.
RuleDecision paidAmount(OrderEvent e) {
    if (e.status() == null) {
        return new RuleDecision(
            QualityOutcome.INSUFFICIENT_DATA,
            "STATUS_MISSING_FOR_APPLICABILITY","evidence"
        );
    }
    if ("PAID".equals(e.status())) {
        boolean positive = e.amountVnd() != null
            && e.amountVnd().signum() > 0;
        return new RuleDecision(
            positive ? QualityOutcome.PASS
                     : QualityOutcome.FAIL,
            positive ? "PAID_AMOUNT_POSITIVE"
                     : "PAID_AMOUNT_NON_POSITIVE",
            "evidence"
        );
    }
    if (java.util.Set.of(
        "PENDING","CANCELLED","REFUNDED"
    ).contains(e.status())) {
        return new RuleDecision(
            QualityOutcome.NOT_APPLICABLE,
            "VERIFIED_NON_PAID_STATUS","evidence"
        );
    }
    return new RuleDecision(
        QualityOutcome.INSUFFICIENT_DATA,
        "UNKNOWN_STATUS_FOR_APPLICABILITY","evidence"
    );
}
```

Here `Set.of(...).contains(e.status())` is called **after** the NULL branch; Java's immutable `Set.of` rejects nulls and `contains(null)` can throw `NullPointerException`. Putting NULL after it would cause a **PERMANENT_FAILURE** from a bug instead of U, distorting DQ benchmarks; conformance tests are essential.

### 6.3. Normalization and the Gap Between SQL and Java

A required-customer rule often uses:

```sql
customer_id IS NULL OR BTRIM(customer_id)=''
```

In PostgreSQL, `BTRIM` strips **spaces** by default and is not automatically equivalent to all Unicode whitespace. In Java, `String.isBlank()` checks Unicode whitespace per the JDK definition, so the two runtimes can differ on tabs, non-breaking spaces, or other Unicode characters. In our sample, we treat **blank as ASCII spaces only** so Java aligns with the sample SQL policy; in production, define a normalization version, SQL↔Java conformance tests, and source requirements.

### 6.4. Rules Needing a Reference Snapshot: Unready Is Not Orphan

Example `CUSTOMER_EXISTS`:

```text
if customerId is missing:
  required-field rule = FAIL
  existence rule = U or BLOCKED_BY_REQUIRED_FIELD
  depending explicit applicability contract

else if authoritative customer registry not ready:
  existence rule = U / REFERENCE_NOT_READY

else if verified snapshot says customerId absent:
  existence rule = FAIL / CONFIRMED_ORPHAN

else:
  existence rule = PASS
```

If an external registry lookup times out, the executor records **RETRYABLE_FAILURE** before any trusted rule decision exists. Never swallow the timeout and return `FAIL/ORPHAN`. Registry as-of/version and timestamp/tenant scoping are required to avoid false orphans from CDC lag.

### 6.5. Do Not Short-Circuit Dependent Rules in Ways That Drop Evidence

If `STATUS_DOMAIN` FAILS, PAID amount applicability is U; if `CUSTOMER_REQUIRED` FAILS, timeliness can still be checked. Avoid:

```java
if (!validCustomer(e)) return failed;
if (!validStatus(e)) return failed;
if (!validAmount(e)) return failed;
// ...
```

Instead, the executor runs **all expected applicable/conditional checks from the catalog** and collects every outcome. For rules depending on normalized inputs, use a dependency DAG; blocked rules must emit **U/blocked reason** or an explicit collection state rather than disappearing from the inventory.

### 6.6. Rule Semantics Should Preserve Stable Reason Codes

Sample reason codes:

| Rule | Outcome | Reason |
| --- | --- | --- |
| CUSTOMER_REQUIRED | PASS | `CUSTOMER_PRESENT` |
| CUSTOMER_REQUIRED | FAIL | `CUSTOMER_NULL_OR_BLANK` |
| STATUS_DOMAIN | FAIL | `STATUS_OUT_OF_DOMAIN` |
| PAID_AMOUNT_POSITIVE | U | `STATUS_UNKNOWN_FOR_APPLICABILITY` |
| PAID_AMOUNT_POSITIVE | N/A | `VERIFIED_NON_PAID_STATUS` |
| ARRIVAL_WITHIN_15M | FAIL | `ARRIVAL_LAG_ABOVE_15M` |
| ARRIVAL_WITHIN_15M | U | `TIMESTAMP_INTEGRITY_UNKNOWN` |

Reason code changes must be versioned so RCA dashboards do not break error groupings. **Never** embed PII, SQL error stacks, or raw payloads in reason labels/tags.

## 7. The Executor: Orchestration, Retries, Receipts, and Missing Checks

### 7.1. Executor Workflow

```mermaid
flowchart TD
    A["Expected rules for logical source event"] --> B["Pin source + rule + reference versions"]
    B --> C{"Input ready?"}
    C -->|No source event| D["SOURCE_MISSING in manifest reconciliation"]
    C -->|Input present| E["Run rule with timeout/budget"]
    E -->|Return RuleDecision| F["SUCCEEDED + P/F/U/N/A"]
    E -->|Transient error| G["RETRYABLE_FAILURE no DQ outcome"]
    E -->|Permanent error| H["PERMANENT_FAILURE no DQ outcome"]
    F --> I["Persist idempotent receipt"]
    G --> I
    H --> I
    I --> J["Compare expected instances vs trusted receipts"]
    J --> K{"Complete and versions match?"}
    K -->|No| L["MISSING/STALE/CONFLICT -> hold/retry/escalate"]
    K -->|Yes| M["Policy engine may decide actions"]
```

### 7.2. Expected Inventory Is Central

With 11 arrived canonical orders and 4 mandatory/declared rules, the executor expects **44 rule instances**. It must record expected keys **before or atomically with run scheduling**:

```text
eval_key =
  tenant/source/batch/order_id/source_revision
  + rule_id/rule_version
  + source_snapshot_id/reference_snapshot_id
  + evaluation_run_id
```

If you only compute `COUNT(actual_result_rows)` as the expected count, a worker dying before writing will silently shrink the denominator. Build the expected rule inventory from the rule catalog + canonical source keys (per versioned applicability planning) and LEFT JOIN actual trusted results.

### 7.3. Retries Belong to the Executor, Not the Rule

A rule class should not call `Thread.sleep(2000)` and query the DB again on timeout. The executor decides:

- Is this a recognized transient error (timeout, 429, connection reset)?
- Max retry budget, exponential backoff, and jitter?
- Circuit breaker / reference readiness and remaining deadline?
- Is the same snapshot/version still valid or is replanning needed?
- Is there already a committed result for this idempotency key?
- Is this a poison bug or permanent config/schema mismatch?

Retries **never turn** a business FAIL into PASS. If `PAID_AMOUNT_POSITIVE=FAIL` because amount is -20, rerunning the rule on the same source snapshot still produces FAIL; quarantine/escalate per policy instead of retrying infinitely hoping the defect disappears.

### 7.4. Timeouts Have No Trusted Outcome

If a worker times out after 5 seconds, the executor writes `RETRYABLE_FAILURE` or an appropriate error state, **never** `RuleDecision(FAIL)` for the record. If an earlier execution committed but its ACK was lost, retries must fetch/dedup by key before writing; never emit two trusted outcomes for one version.

### 7.5. Execution Error Budgets and Isolation

| Error Cause | Retryable? | Must Never Do |
| --- | --- | --- |
| 503 / reference service unavailable | Yes, within budget and pinned snapshot. | Emit an orphan FAIL. |
| Network timeout / connection reset | Yes, ensuring idempotency and cutoff. | Write PASS from a stale cached result. |
| Unsupported rule version | Not until config is fixed. | Silently substitute an old rule version. |
| Malformed source schema/payload | Usually permanent input/contract issue or quarantine. | Retry infinitely and clog the queue. |
| `NullPointerException` in rule code | Bug; investigate/deploy fix. | Mark data FAIL without evidence. |
| Missing source event | Refetch/replay per manifest, scope-level issue. | Fabricate a dummy event and fail all rules. |
| Reference unsealed though lookup available | Rule U or executor hold per contract. | Treat negative lookup as confirmed orphan. |
| Worker crash before result write | Missing on reconciliation, retry. | Report 0 FAILs as 100% PASS. |

### 7.6. Parallelism Must Respect Source Ordering

Mathematically independent rules can run in parallel across records, while preserving:

- Source-key/tenant namespaces and authoritative revisions.
- Per-record expected rule inventory.
- Correlation IDs and one committed result/version.
- Stateful sequence, window, or watermark rules must use proper source order/as-of.
- Deadlines and backpressure; never report "complete" while checks are pending.

An executor using `CompletableFuture.allOf` to gather results must handle timeouts/errors **per expected check**, rather than letting one aggregate exception discard 43 successful results or falsely mark the 44th check as PASS.

### 7.7. Batch Partial Results and Checkpoints

For a batch of 1 million events:

```text
run inventory: expected source keys and rule checks
  -> partition/attempt lease with fencing token
  -> evaluator workers write idempotent receipts
  -> reconciliation counts trusted/stale/missing
  -> rule + data quality gates
  -> atomic metric generation publish
  -> outbox and consumer applied-version proof
```

A **successful checkpoint** must reflect committed data/receipts, not merely a worker's in-memory cursor. During crashes/replays, leases and CAS fencing tokens prevent stale workers from overwriting newer generations. The policy layer must not alter source events just to "clear pending items."

## 8. Policy Handling: Versioned Decisions and Precedence

### 8.1. Policy Does Not Re-Evaluate Facts

Policy receives **verified** `ExecutionReceipt` records from the executor; it does not query a different table at a different source snapshot to decide `amount>0`. If rule logic changes, create a new version and re-evaluate rather than patching policy to pretend data passed.

### 8.2. Record-Level Precedence Table

| Condition | Primary Action | Secondary Effects |
| --- | --- | --- |
| Mandatory expected receipt missing/errored/stale | RETRY_EVALUATION or HOLD once retry budget exhausted. | Alert evaluator owner, keep expected inventory. |
| Has trusted **HARD FAIL** | QUARANTINE. | Log rule FAIL, incident/source owner. |
| No HARD FAIL, but has **HARD U** | HOLD_FOR_EVIDENCE. | Recheck reference/applicability. |
| No hard issue, has **SOFT FAIL** | ACCEPT_WITH_ALERT. | Lateness metric/alert. |
| No impactful issue per policy | ACCEPT. | Normal metrics/evidence. |

If HARD FAIL and HARD U occur together, still quarantine for the verified failure; **never delete U** from evidence. If a mandatory evaluation lacks a trusted receipt, total outcome completeness is uncertain; typically prioritize **HOLD/RETRY** even if another rule already failed, ensuring full observation and catching technical failures. Policy may **proactively quarantine** on a confirmed hard FAIL while keeping the run incomplete; record the distinct action scopes explicitly.

### 8.3. Record-Level Action Differs from Batch Publication Gate

A batch might have 6 ACCEPTED records, 1 ACCEPT_WITH_ALERT, and 4 QUARANTINED, while **expected O12 never arrived**. If the batch's source completeness threshold is 100%, the publication gate emits `REJECT_PUBLICATION`, even if accepted records can sit in staging.

When business allows partial publication:

- A waiver is needed with owner, source/partition/window scope, expiry, and residual risk.
- Downstream knows `PARTIAL`, expected count, missing count, and manifest version.
- Never label partial delivery 100% source-complete.
- When O12 arrives late, revalidate and publish a new generation/revision; retain the historical late/missing breach.

### 8.4. Policy Matrix Stored Outside Rule Implementations

```yaml
policy_id: "dq-order-policy-v1"
scope: "T1/POS_A/order-batch"
rule_set_version: "rules-v1"
hard_rules:
  - "CUSTOMER_REQUIRED"
  - "STATUS_DOMAIN"
  - "PAID_AMOUNT_POSITIVE"
soft_rules:
  - "ARRIVAL_WITHIN_15M"
on_hard_fail: "QUARANTINE"
on_hard_insufficient: "HOLD_FOR_EVIDENCE"
on_soft_fail_only: "ACCEPT_WITH_ALERT"
on_execution_failure: "RETRY_EVALUATION"
on_missing_trusted_result_at_cutoff: "HOLD_AND_ESCALATE"
batch_source_coverage_gate:
  expected_manifest_required: true
  threshold: 1.0
  on_breach: "REJECT_PUBLICATION"
owners:
  policy_owner: "business-data-owner"
  evaluator_owner: "dq-platform-team"
  quarantine_owner: "source-steward"
```

This is an example policy and does not mean all data products require 100% completeness or make lateness SOFT. Thresholds, owners, and waivers must be approved per real use case.

### 8.5. Keep Side Effects Out of the Policy Function

A clean, testable design:

```java
// Conceptual contract:
// DecisionPolicy decides; EffectExecutor performs.
PolicyDecision decide(
    List<ExecutionReceipt> verifiedReceipts,
    PolicyConfiguration policy
);

// Side-effect boundary:
// void persistDecisionAndOutbox(PolicyDecision decision);
```

This is a **conceptual signature**, not a standalone compilable Java file because the types would live in production classes. In section 9, a self-contained program simulates decisions and assertions with no external I/O.

### 8.6. Business Ordering and Decision Rationale

A policy explanation should record:

```text
order O10:
  policy_version: dq-order-policy-v1
  action: QUARANTINE
  triggering_hard_rule: CUSTOMER_REQUIRED/FAIL
  additional_observation:
    ARRIVAL_WITHIN_15M/FAIL (35 minutes)
  evidence:
    source revision + rule result receipts
  executor_health: all four SUCCEEDED
  consumer_effects: not published to trusted view
```

Never log full customer payloads; keep only reason codes, restricted evidence refs, and counts. Defective data / quarantine records must follow remediation SLAs and retention rules so quarantine does not turn into an ungoverned sensitive data dump.

## 9. Self-Contained Java 17: Rule → Executor → Policy → Oracle Verification

The following example is written as a **single source file** named `SeparatedDqPipelineDemo.java`, using only the Java 17 standard library. It has no network, database, or file I/O; its only side effect is printing a summary. It is intended to verify layer separation and arithmetic, **not** serve as a deployed production service. Inputs are synthetic `Order` records with 12 transport deliveries / 11 logical events; an independent expected manifest declares 12 orders.

### 9.1. Full Program

```java
import java.math.BigDecimal;
import java.time.Duration;
import java.time.Instant;
import java.time.OffsetDateTime;
import java.util.ArrayList;
import java.util.EnumMap;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public final class SeparatedDqPipelineDemo {

    enum Outcome {
        PASS, FAIL, INSUFFICIENT_DATA, NOT_APPLICABLE
    }

    enum ExecState {
        SUCCEEDED, RETRYABLE_FAILURE, PERMANENT_FAILURE
    }

    enum Action {
        ACCEPT,
        ACCEPT_WITH_ALERT,
        QUARANTINE,
        HOLD_FOR_EVIDENCE,
        RETRY_EVALUATION,
        REJECT_PUBLICATION
    }

    record Order(
        String tenantId,
        String sourceSystem,
        String batchId,
        String orderId,
        long sourceRevision,
        String customerId,
        String status,
        BigDecimal amountVnd,
        Instant eventAt,
        Instant firstIngestedAt,
        String payloadFingerprint
    ) {
        Order {
            Objects.requireNonNull(tenantId);
            Objects.requireNonNull(sourceSystem);
            Objects.requireNonNull(batchId);
            Objects.requireNonNull(orderId);
            Objects.requireNonNull(payloadFingerprint);
            if (sourceRevision < 1) {
                throw new IllegalArgumentException(
                    "Invalid source revision"
                );
            }
        }

        String logicalKey() {
            return tenantId+"|"+sourceSystem+"|"
                +batchId+"|"+orderId;
        }
    }

    record Delivery(
        String deliveryId,
        Order order
    ) {}

    record Context(
        String sourceSnapshotId,
        String ruleSetVersion,
        String policyVersion
    ) {}

    record Result(
        Outcome outcome,
        String reasonCode,
        String evidenceRef
    ) {
        Result {
            Objects.requireNonNull(outcome);
            Objects.requireNonNull(reasonCode);
            Objects.requireNonNull(evidenceRef);
        }
    }

    interface QualityRule {
        String id();
        String version();
        Result evaluate(Order order,Context context);
    }

    static Result result(
        Outcome outcome,String reason,
        Context context,Order order
    ) {
        // Demonstration locator, NOT cryptographic evidence.
        String ref=context.sourceSnapshotId()
            +"|"+order.logicalKey()
            +"|rev"+order.sourceRevision();
        return new Result(outcome,reason,ref);
    }

    static boolean missingCustomer(String value) {
        if (value == null) return true;
        // Only ASCII space is considered blank in this
        // fixture, matching default SQL BTRIM behavior.
        for (int i=0; i<value.length(); i++) {
            if (value.charAt(i) != ' ') return false;
        }
        return true;
    }

    static final Set<String> VALID_STATUSES =
        Set.of("PAID","PENDING","CANCELLED","REFUNDED");

    static final class CustomerRule implements QualityRule {
        public String id() { return "CUSTOMER_REQUIRED"; }
        public String version() { return "1"; }
        public Result evaluate(Order o,Context c) {
            boolean missing=missingCustomer(o.customerId());
            return result(
                missing ? Outcome.FAIL : Outcome.PASS,
                missing ? "CUSTOMER_NULL_OR_BLANK"
                        : "CUSTOMER_PRESENT",
                c,o
            );
        }
    }

    static final class StatusRule implements QualityRule {
        public String id() { return "STATUS_DOMAIN"; }
        public String version() { return "1"; }
        public Result evaluate(Order o,Context c) {
            // Avoid Set.of(...).contains(null).
            boolean valid=o.status()!=null
                && VALID_STATUSES.contains(o.status());
            return result(
                valid ? Outcome.PASS : Outcome.FAIL,
                valid ? "STATUS_ALLOWED" : "STATUS_UNKNOWN",
                c,o
            );
        }
    }

    static final class PaidAmountRule implements QualityRule {
        public String id() {
            return "PAID_AMOUNT_POSITIVE";
        }
        public String version() { return "1"; }
        public Result evaluate(Order o,Context c) {
            String status=o.status();
            if (status==null
                || !VALID_STATUSES.contains(status)) {
                return result(
                    Outcome.INSUFFICIENT_DATA,
                    "STATUS_UNKNOWN_FOR_PAID_RULE",c,o
                );
            }
            if (!"PAID".equals(status)) {
                return result(
                    Outcome.NOT_APPLICABLE,
                    "VERIFIED_NON_PAID_STATUS",c,o
                );
            }
            boolean positive=o.amountVnd()!=null
                && o.amountVnd().signum()>0;
            return result(
                positive ? Outcome.PASS : Outcome.FAIL,
                positive ? "PAID_AMOUNT_POSITIVE"
                         : "PAID_AMOUNT_NON_POSITIVE",
                c,o
            );
        }
    }

    static final class TimelinessRule implements QualityRule {
        public String id() {
            return "ARRIVAL_WITHIN_15M";
        }
        public String version() { return "1"; }
        public Result evaluate(Order o,Context c) {
            if (o.eventAt()==null
                || o.firstIngestedAt()==null) {
                return result(
                    Outcome.INSUFFICIENT_DATA,
                    "TIMESTAMP_MISSING",c,o
                );
            }
            Duration lag=Duration.between(
                o.eventAt(),o.firstIngestedAt()
            );
            if (lag.isNegative()) {
                return result(
                    Outcome.INSUFFICIENT_DATA,
                    "CLOCK_INTEGRITY_UNKNOWN",c,o
                );
            }
            boolean onTime=lag.compareTo(
                Duration.ofMinutes(15)
            )<=0;
            return result(
                onTime ? Outcome.PASS : Outcome.FAIL,
                onTime ? "ON_TIME"
                       : "ARRIVAL_LAG_ABOVE_15M",
                c,o
            );
        }
    }

    static final class RetryableRuleException
        extends RuntimeException {
        RetryableRuleException(String safeCode) {
            super(safeCode);
        }
    }

    record Receipt(
        String evaluationKey,
        String logicalKey,
        String ruleId,
        String ruleVersion,
        ExecState state,
        Result decision,
        String safeErrorCode
    ) {
        Receipt {
            Objects.requireNonNull(evaluationKey);
            Objects.requireNonNull(logicalKey);
            Objects.requireNonNull(ruleId);
            Objects.requireNonNull(state);
            if (state==ExecState.SUCCEEDED
                && decision==null) {
                throw new IllegalArgumentException(
                    "Succeeded without rule result"
                );
            }
            if (state!=ExecState.SUCCEEDED
                && decision!=null) {
                throw new IllegalArgumentException(
                    "Execution failure cannot claim DQ result"
                );
            }
        }
    }

    static final class Runner {
        List<Receipt> execute(
            Order order,List<QualityRule> rules,
            Context context
        ) {
            List<Receipt> receipts=new ArrayList<>();
            for (QualityRule rule : rules) {
                String key=context.sourceSnapshotId()
                    +"|"+order.logicalKey()
                    +"|rev"+order.sourceRevision()
                    +"|"+rule.id()+"@"+rule.version();
                try {
                    Result decision=Objects.requireNonNull(
                        rule.evaluate(order,context)
                    );
                    receipts.add(new Receipt(
                        key,order.logicalKey(),
                        rule.id(),rule.version(),
                        ExecState.SUCCEEDED,
                        decision,null
                    ));
                } catch (RetryableRuleException error) {
                    receipts.add(new Receipt(
                        key,order.logicalKey(),
                        rule.id(),rule.version(),
                        ExecState.RETRYABLE_FAILURE,
                        null,"DEPENDENCY_TEMPORARY"
                    ));
                } catch (RuntimeException error) {
                    // Sanitized classification; never return
                    // a data-quality FAIL from this catch.
                    receipts.add(new Receipt(
                        key,order.logicalKey(),
                        rule.id(),rule.version(),
                        ExecState.PERMANENT_FAILURE,
                        null,"RULE_EXECUTION_ERROR"
                    ));
                }
            }
            return List.copyOf(receipts);
        }
    }

    record PolicyDecision(
        Action action,
        String reason,
        List<String> triggeringRules
    ) {
        PolicyDecision {
            triggeringRules=List.copyOf(triggeringRules);
        }
    }

    static final class PolicyEngine {
        private final Set<String> hardRules=Set.of(
            "CUSTOMER_REQUIRED",
            "STATUS_DOMAIN",
            "PAID_AMOUNT_POSITIVE"
        );
        private final Set<String> softRules=Set.of(
            "ARRIVAL_WITHIN_15M"
        );
        private final Set<String> mandatoryRules=Set.of(
            "CUSTOMER_REQUIRED",
            "STATUS_DOMAIN",
            "PAID_AMOUNT_POSITIVE",
            "ARRIVAL_WITHIN_15M"
        );

        PolicyDecision decide(List<Receipt> receipts) {
            Map<String,Receipt> byRule=new HashMap<>();
            for (Receipt r : receipts) {
                // Conflicting duplicate receipts are not
                // silently chosen or overwritten.
                if (byRule.putIfAbsent(r.ruleId(),r)!=null) {
                    return new PolicyDecision(
                        Action.HOLD_FOR_EVIDENCE,
                        "DUPLICATE_RULE_RECEIPT",
                        List.of(r.ruleId())
                    );
                }
            }
            if (!byRule.keySet().equals(mandatoryRules)) {
                return new PolicyDecision(
                    Action.RETRY_EVALUATION,
                    "MISSING_OR_UNKNOWN_RULE_RECEIPT",
                    List.of()
                );
            }
            for (Receipt r : receipts) {
                if (r.state()!=ExecState.SUCCEEDED
                    || r.decision()==null) {
                    return new PolicyDecision(
                        Action.RETRY_EVALUATION,
                        "EVALUATION_NOT_COMPLETE",
                        List.of(r.ruleId())
                    );
                }
            }

            List<String> hardFailures=new ArrayList<>();
            List<String> hardUnknowns=new ArrayList<>();
            List<String> softIssues=new ArrayList<>();

            for (Receipt r : receipts) {
                Outcome outcome=r.decision().outcome();
                if (hardRules.contains(r.ruleId())) {
                    if (outcome==Outcome.FAIL) {
                        hardFailures.add(r.ruleId());
                    } else if (
                        outcome==Outcome.INSUFFICIENT_DATA
                    ) {
                        hardUnknowns.add(r.ruleId());
                    }
                } else if (softRules.contains(r.ruleId())) {
                    if (outcome==Outcome.FAIL
                        || outcome==Outcome.INSUFFICIENT_DATA) {
                        softIssues.add(r.ruleId());
                    }
                }
            }

            if (!hardFailures.isEmpty()) {
                return new PolicyDecision(
                    Action.QUARANTINE,
                    "HARD_RULE_FAIL",hardFailures
                );
            }
            if (!hardUnknowns.isEmpty()) {
                return new PolicyDecision(
                    Action.HOLD_FOR_EVIDENCE,
                    "HARD_RULE_UNKNOWN",hardUnknowns
                );
            }
            if (!softIssues.isEmpty()) {
                return new PolicyDecision(
                    Action.ACCEPT_WITH_ALERT,
                    "SOFT_RULE_ISSUE",softIssues
                );
            }
            return new PolicyDecision(
                Action.ACCEPT,"RULE_GATES_CLEAR",List.of()
            );
        }
    }

    record CanonicalView(
        List<Order> canonicalOrders,
        int rawDeliveries,
        int replayDeliveries
    ) {}

    static CanonicalView canonicalize(
        List<Delivery> raw
    ) {
        Map<String,Order> current=new LinkedHashMap<>();
        int replays=0;
        Set<String> deliveryIds=new HashSet<>();
        for (Delivery d : raw) {
            if (!deliveryIds.add(d.deliveryId())) {
                throw new IllegalArgumentException(
                    "Duplicate transport delivery ID"
                );
            }
            Order o=d.order();
            Order existing=current.putIfAbsent(
                o.logicalKey(),o
            );
            if (existing!=null) {
                if (!existing.equals(o)) {
                    // Source correction or conflicting
                    // same-revision delivery needs a
                    // separate authoritative protocol.
                    throw new IllegalArgumentException(
                        "SOURCE_VERSION_OR_PAYLOAD_CONFLICT"
                    );
                }
                replays++;
            }
        }
        return new CanonicalView(
            List.copyOf(current.values()),
            raw.size(),replays
        );
    }

    static Order order(
        int n,String customerId,
        String status,long amount,int lagMinutes
    ) {
        String id=String.format("O%02d",n);
        Instant occurredAt=OffsetDateTime.parse(
            "2026-12-10T08:00:00+07:00"
        ).toInstant().plus(
            Duration.ofMinutes(n)
        );
        return new Order(
            "T1","POS_A","B-2026-12-10",
            id,1L,customerId,status,
            BigDecimal.valueOf(amount),
            occurredAt,
            occurredAt.plus(
                Duration.ofMinutes(lagMinutes)
            ),
            "fixture-payload-"+id
        );
    }

    static List<Delivery> fixtureDeliveries() {
        List<Order> orders=List.of(
            order(1,"C01","PAID",100,2),
            order(2,"C02","PAID",200,3),
            order(3,"  ","PAID",150,3),
            order(4,"C04","PAID",80,2),
            order(5,"C05","PAID",-20,3),
            order(6,"C06","REFUNDED",-30,2),
            order(7,"C07","CANCELLED",70,2),
            order(8,"C08","PENDING",90,4),
            order(9,"C09","PAID",50,21),
            order(10,null,"PENDING",60,35),
            order(11,"C11","UNKNOWN_CODE",120,3)
        );
        List<Delivery> raw=new ArrayList<>();
        Order o04=null;
        for (Order o : orders) {
            raw.add(new Delivery(
                "D-"+o.orderId(),o
            ));
            if (o.orderId().equals("O04")) {
                o04=o;
            }
        }
        raw.add(new Delivery("REPLAY-O04",o04));
        return List.copyOf(raw);
    }

    static Set<String> expectedLogicalKeys() {
        Set<String> expected=new LinkedHashSet<>();
        for (int i=1; i<=12; i++) {
            String id=String.format("O%02d",i);
            expected.add(
                "T1|POS_A|B-2026-12-10|"+id
            );
        }
        return Set.copyOf(expected);
    }

    static void require(
        boolean ok,String reason
    ) {
        if (!ok) throw new AssertionError(reason);
    }

    static int countOutcome(
        List<Receipt> all,Outcome outcome
    ) {
        int count=0;
        for (Receipt r : all) {
            if (r.state()==ExecState.SUCCEEDED
                && r.decision().outcome()==outcome) {
                count++;
            }
        }
        return count;
    }

    static int countRuleOutcome(
        List<Receipt> all,
        String id,Outcome outcome
    ) {
        int count=0;
        for (Receipt r : all) {
            if (r.ruleId().equals(id)
                && r.state()==ExecState.SUCCEEDED
                && r.decision().outcome()==outcome) {
                count++;
            }
        }
        return count;
    }

    public static void main(String[] args) {
        Set<String> expected=expectedLogicalKeys();
        CanonicalView input=canonicalize(
            fixtureDeliveries()
        );
        Set<String> arrived=new HashSet<>();
        BigDecimal logicalAmount=BigDecimal.ZERO;
        BigDecimal paidAmount=BigDecimal.ZERO;
        for (Order o : input.canonicalOrders()) {
            arrived.add(o.logicalKey());
            logicalAmount=logicalAmount.add(o.amountVnd());
            if ("PAID".equals(o.status())) {
                paidAmount=paidAmount.add(o.amountVnd());
            }
        }

        Set<String> missing=new HashSet<>(expected);
        missing.removeAll(arrived);
        Set<String> unexpected=new HashSet<>(arrived);
        unexpected.removeAll(expected);

        require(expected.size()==12,"expected=12");
        require(arrived.size()==11,"arrived=11");
        require(input.rawDeliveries()==12,"raw=12");
        require(input.replayDeliveries()==1,"replay=1");
        require(missing.size()==1
            && missing.iterator().next().endsWith("|O12"),
            "missing source O12");
        require(unexpected.isEmpty(),"unexpected source keys");
        require(logicalAmount.compareTo(
            BigDecimal.valueOf(870)
        )==0,"logical amount 870");
        require(paidAmount.compareTo(
            BigDecimal.valueOf(560)
        )==0,"PAID amount 560");

        List<QualityRule> rules=List.of(
            new CustomerRule(),
            new StatusRule(),
            new PaidAmountRule(),
            new TimelinessRule()
        );
        Context context=new Context(
            "CANONICAL-S1",
            "rules-v1",
            "dq-order-policy-v1"
        );
        Runner runner=new Runner();
        PolicyEngine policy=new PolicyEngine();
        Map<Action,Integer> actions=new EnumMap<>(
            Action.class
        );
        List<Receipt> allReceipts=new ArrayList<>();
        Set<String> distinctBadOrders=new HashSet<>();

        for (Order o : input.canonicalOrders()) {
            List<Receipt> receipts=runner.execute(
                o,rules,context
            );
            require(receipts.size()==4,
                "four results per observed order");
            allReceipts.addAll(receipts);

            for (Receipt r : receipts) {
                if (r.state()==ExecState.SUCCEEDED
                    && r.decision().outcome()==Outcome.FAIL) {
                    distinctBadOrders.add(o.logicalKey());
                }
            }
            PolicyDecision decision=policy.decide(
                receipts
            );
            actions.merge(
                decision.action(),1,Integer::sum
            );
        }

        require(allReceipts.size()==44,"44 rule results");
        require(countOutcome(allReceipts,Outcome.PASS)==33,
            "33 P");
        require(countOutcome(allReceipts,Outcome.FAIL)==6,
            "6 F");
        require(countOutcome(
            allReceipts,Outcome.INSUFFICIENT_DATA
        )==1,"1 U");
        require(countOutcome(
            allReceipts,Outcome.NOT_APPLICABLE
        )==4,"4 NA");
        require(distinctBadOrders.size()==5,
            "5 distinct bad logical orders");

        String amountRule="PAID_AMOUNT_POSITIVE";
        require(countRuleOutcome(
            allReceipts,amountRule,Outcome.PASS
        )==5,"paid P");
        require(countRuleOutcome(
            allReceipts,amountRule,Outcome.FAIL
        )==1,"paid F");
        require(countRuleOutcome(
            allReceipts,amountRule,Outcome.NOT_APPLICABLE
        )==4,"paid NA");
        require(countRuleOutcome(
            allReceipts,amountRule,Outcome.INSUFFICIENT_DATA
        )==1,"paid U");

        require(actions.getOrDefault(
            Action.QUARANTINE,0
        )==4,"4 quarantined");
        require(actions.getOrDefault(
            Action.ACCEPT_WITH_ALERT,0
        )==1,"1 accepted-with-alert");
        require(actions.getOrDefault(
            Action.ACCEPT,0
        )==6,"6 accepted");
        require(actions.values().stream()
            .mapToInt(Integer::intValue).sum()==11,
            "all 11 records accounted");

        // Simulate one missing result:
        // policy does not fabricate a data FAIL/PASS.
        Order testOrder=input.canonicalOrders().get(0);
        List<Receipt> incomplete=new ArrayList<>(
            runner.execute(testOrder,rules,context)
        );
        incomplete.remove(0);
        require(
            policy.decide(incomplete).action()
                ==Action.RETRY_EVALUATION,
            "missing receipt -> retry/hold"
        );

        Action batchPublication=missing.isEmpty()
            ? Action.ACCEPT
            : Action.REJECT_PUBLICATION;
        require(
            batchPublication==Action.REJECT_PUBLICATION,
            "verified source M1 missing O12"
        );

        System.out.println(
            "expected=12, arrived=11, raw=12, "
            +"missing=1, replays=1"
        );
        System.out.println(
            "rule=P33/F6/U1/N4, badOrders=5"
        );
        System.out.println(
            "actions: ACCEPT=6, ALERT=1, QUARANTINE=4"
        );
        System.out.println(
            "batch: REJECT_PUBLICATION, source missing O12"
        );
    }
}
```

### 9.2. Expected Output

```text
expected=12, arrived=11, raw=12, missing=1, replays=1
rule=P33/F6/U1/N4, badOrders=5
actions: ACCEPT=6, ALERT=1, QUARANTINE=4
batch: REJECT_PUBLICATION, source missing O12
```

**This is expected output per the assertions, not a Java execution log recorded during authoring.** Run with JDK 17 in a learning environment to verify yourself, e.g., `javac SeparatedDqPipelineDemo.java` then `java SeparatedDqPipelineDemo`; do not treat this Java loop as proof of production workload or service throughput.

## 10. Program Analysis: Preserved Boundaries and Remaining Gaps

### 10.1. Sound Properties of the Program

- Four rules receive `Order + Context` and only return `Result`; they do not send alerts, write to a DB, or self-quarantine.
- `Runner` is responsible for constructing `evaluationKey`, invoking rules, and classifying exceptions into execution statuses; it does not turn runtime failures into data FAILs.
- `PolicyEngine` does not recheck `amountVnd.signum()`; it only reads rule receipts and catalog severity.
- `canonicalize` keeps one logical event for O04 rather than counting the transport retry as a twelfth order.
- The expected manifest is **built independently** from source receipts; O12 is detected despite having no event row.
- Assertions verify **44 expected decisions** while separating **5 bad orders vs. 6 failures**.
- Batch gate and record action are evaluated separately: missing O12 rejects the batch without turning the 11 row-level decisions false.
- Money checks use `BigDecimal`, never `double` for financial amounts.

### 10.2. Why This Demo Is Not Production-Ready

| Missing in Demo | Why Production Needs It |
| --- | --- |
| No persistent expected-instance ledger. | Crashing after planning before writing receipts loses the denominator if held only in an in-memory list. |
| No stable source/manifest signature verification. | `Set<String> expected` in code is an assumption, not publisher-signed proof. |
| No per-attempt retry deadline/backoff/circuit breaker. | `RETRYABLE_FAILURE` in the receipt only classifies; it does not actually retry. |
| No verified reference truth/as-of. | Cannot yet conclude referential or financial accuracy. |
| No rule/set/reference version checks inside `PolicyEngine`. | Stale results could be mixed in if storage feeds mismatched receipts. |
| No `evaluationKey` check against a trusted persisted store. | Demo proves behavior on identical input, not protection against all replay/race transactions. |
| No idempotent decision/outbox/consumer ACK. | Cannot achieve exactly-once **effect** in distributed systems. |
| No handling for source revision n+1. | Code intentionally rejects source corrections; production needs compare-and-swap/retractions. |
| No secure evidence store / PII redaction. | Demo strings are not signed traces or secure evidence. |
| Hard/soft mapping is hardcoded. | Production needs a versioned policy catalog, approvals, and change control. |
| No source SLA/currency/unit/dimension lineage. | Insufficient to compute quality scores or full data-product acceptance gates. |
| No source event-first ingest clock integrity check outside the rule. | Timeliness U must be tracked in the data+measurement health stage per policy. |

**Do not add "try/catch everything and continue" to paper over these gaps.** Replace them with interfaces, versioned stores, reconciliation, and tests for each failure mode.

### 10.3. Testing Retryable vs. Permanent States Separately

A test can inject two rule implementations:

```java
// Snippet inside SeparatedDqPipelineDemo (conceptual).
// A dependency adapter may raise a typed retryable exception:
QualityRule temporarilyUnavailable = new QualityRule() {
    public String id() { return "CUSTOMER_EXISTS"; }
    public String version() { return "1"; }
    public Result evaluate(Order o,Context c) {
        throw new RetryableRuleException(
            "REFERENCE_TIMEOUT"
        );
    }
};

QualityRule buggyRule = new QualityRule() {
    public String id() { return "BROKEN_RULE"; }
    public String version() { return "1"; }
    public Result evaluate(Order o,Context c) {
        throw new IllegalStateException(
            "Unexpected rule state"
        );
    }
};
```

Expected:

```text
CUSTOMER_EXISTS:
  execution_state = RETRYABLE_FAILURE
  rule_result = null

BROKEN_RULE:
  execution_state = PERMANENT_FAILURE
  rule_result = null
```

Never record `FAIL/REFERENCE_NOT_FOUND` for a timeout, and never infinitely retry a code bug. If the rule engine hits a severe `Error` such as out-of-memory, the executor should not treat it as a permanent row defect and carry on; process supervision and resource monitoring must enforce a separate fault boundary.

### 10.4. Retry Policy: Transient Errors Stop Retrying at the Deadline

Instead of retrying forever:

```text
attempt 1: dependency unavailable
  -> RETRYABLE_FAILURE
  -> backoff with jitter

attempt 2: dependency unavailable
  -> RETRYABLE_FAILURE
  -> backoff with jitter

attempt 3: deadline exceeded
  -> execution state remains unresolved
  -> HOLD mandatory metric + escalate dependency owner
  -> do not invent PASS/FAIL
```

The attempt count is illustrative; real budgets depend on source/reference SLAs, retry storm risk, task concurrency, business deadlines, and idempotency safeguards. If a timeout occurs after commit before ACK, use read-after-write/reconciliation rather than creating two accepted effects.

### 10.5. Distinguishing Errors *in Source Data* from Errors *During Measurement*

"Malformed JSON payload" is a property of the **source data** or ingestion contract. If the parser has enough evidence and the `SCHEMA_VALIDITY` rule executes successfully, it can be a data **FAIL**. However, if the parser process crashes from out-of-memory, we **do not know** whether the payload was invalid; that is an execution failure. An exception type like `JsonProcessingException` might stem from invalid source input or mismatched schema/version config; classification policy must use stage, provenance, and evidence—not exception class names alone.

### 10.6. One Source Key, Two Source Revisions

If O05's amount is corrected from -20 to +20 in source revision 2:

```text
rev1 authoritative at earlier as-of:
  PAID_AMOUNT_POSITIVE -> FAIL
  observed canonical amount sum = 870 VND

rev2 authoritative at later as-of:
  PAID_AMOUNT_POSITIVE -> PASS
  observed current amount sum = 910 VND
  paid amount sum = 600 VND
  distinct logical orders still = 11

re-evaluation must carry:
  source_snapshot/version + rule_version
  old/new metric revision
  correction reason and approved evidence
  downstream effects/retraction protocol
```

If the executor treats rev2 as a twelfth order, canonical counts and metrics are inflated. If policy flips FAIL→PASS without re-evaluating the source, provenance is lost. Storage may append audit revisions, while the **current logical view** must ensure one authoritative version per event/as-of.

## 11. Independent SQL Reconciliation: Expected Source, Canonical, and Rule Outcomes

SQL serves as an **oracle/reconciliation and result store**, not a replacement for the entire Java executor. Below is a dedicated PostgreSQL schema for this lesson prefixed with `dq_java`, ready to load and test on the same fixture. Statements are intended for an **empty, authorized** test environment—never run blindly on production.

### 11.1. Setting Up Verified Source Manifests and Canonical Source

```sql
CREATE SCHEMA IF NOT EXISTS dq_java;

CREATE TABLE dq_java.source_manifest (
    tenant_id text NOT NULL,
    source_system text NOT NULL,
    batch_id text NOT NULL,
    manifest_id text NOT NULL,
    sealed boolean NOT NULL,
    verified boolean NOT NULL,
    cutoff_at timestamptz NOT NULL,
    expected_count integer NOT NULL
        CHECK (expected_count>=0),
    PRIMARY KEY (
        tenant_id,source_system,batch_id,manifest_id
    )
);

CREATE TABLE dq_java.expected_source_keys (
    tenant_id text NOT NULL,
    source_system text NOT NULL,
    batch_id text NOT NULL,
    manifest_id text NOT NULL,
    order_id text NOT NULL,
    PRIMARY KEY (
        tenant_id,source_system,batch_id,
        manifest_id,order_id
    ),
    FOREIGN KEY (
        tenant_id,source_system,batch_id,manifest_id
    ) REFERENCES dq_java.source_manifest (
        tenant_id,source_system,batch_id,manifest_id
    )
);

CREATE TABLE dq_java.canonical_orders (
    tenant_id text NOT NULL,
    source_system text NOT NULL,
    batch_id text NOT NULL,
    source_snapshot_id text NOT NULL,
    order_id text NOT NULL,
    source_revision bigint NOT NULL
        CHECK (source_revision>=1),
    customer_id text,
    status text,
    amount_vnd numeric(18,0),
    event_at timestamptz NOT NULL,
    first_ingested_at timestamptz NOT NULL,
    source_payload_ref text NOT NULL,
    PRIMARY KEY (
        tenant_id,source_system,batch_id,
        source_snapshot_id,order_id
    )
);

INSERT INTO dq_java.source_manifest (
    tenant_id,source_system,batch_id,manifest_id,
    sealed,verified,cutoff_at,expected_count
) VALUES (
    'T1','POS_A','B-2026-12-10','M1',
    true,true,'2026-12-10 12:00:00+07',12
);

INSERT INTO dq_java.expected_source_keys (
    tenant_id,source_system,batch_id,
    manifest_id,order_id
)
SELECT
    'T1','POS_A','B-2026-12-10','M1',
    'O' || LPAD(n::text,2,'0')
FROM generate_series(1,12) AS g(n);
```

**Verified/sealed in the fixture are deliberate assumptions**, not `INSERT true` magically creating a trusted source signature. Production needs a manifest signer/source evidence, schema/version, expected partition completeness, and trusted deadlines. `source_payload_ref` is only a locator per source record; never put raw PII into metrics.

### 11.2. Loading 11 Canonical Orders per the Fixture

```sql
WITH records (
    n,customer_id,status,amount_vnd,lag_minutes
) AS (
    VALUES
      (1,'C01'::text,'PAID'::text,100::numeric,2),
      (2,'C02','PAID',200,3),
      (3,'  ','PAID',150,3),
      (4,'C04','PAID',80,2),
      (5,'C05','PAID',-20,3),
      (6,'C06','REFUNDED',-30,2),
      (7,'C07','CANCELLED',70,2),
      (8,'C08','PENDING',90,4),
      (9,'C09','PAID',50,21),
      (10,NULL::text,'PENDING',60,35),
      (11,'C11','UNKNOWN_CODE',120,3)
)
INSERT INTO dq_java.canonical_orders (
    tenant_id,source_system,batch_id,
    source_snapshot_id,order_id,source_revision,
    customer_id,status,amount_vnd,
    event_at,first_ingested_at,source_payload_ref
)
SELECT
    'T1','POS_A','B-2026-12-10',
    'CANONICAL-S1','O' || LPAD(n::text,2,'0'),
    1,customer_id,status,amount_vnd,
    '2026-12-10 08:00:00+07'::timestamptz
      + n*INTERVAL '1 minute',
    '2026-12-10 08:00:00+07'::timestamptz
      + (n+lag_minutes)*INTERVAL '1 minute',
    'synthetic-payload-' || LPAD(n::text,2,'0')
FROM records;
```

The raw transport ledger is not created in this schema: it is fully modeled by Java's `Delivery` and stored separately in production. Therefore the PostgreSQL canonical fixture has **11 rows**, omits the raw O04 replay, and does not verify raw deliveries = 12. Do not interpret canonical-only SQL as having reconciled transport retries/audits.

### 11.3. Two-Way Source Expected Reconciliation

```sql
WITH expected AS (
    SELECT e.*
    FROM dq_java.expected_source_keys AS e
    JOIN dq_java.source_manifest AS m
      ON m.tenant_id=e.tenant_id
     AND m.source_system=e.source_system
     AND m.batch_id=e.batch_id
     AND m.manifest_id=e.manifest_id
    WHERE e.tenant_id='T1'
      AND e.source_system='POS_A'
      AND e.batch_id='B-2026-12-10'
      AND m.sealed AND m.verified
),
missing AS (
    SELECT e.order_id
    FROM expected AS e
    LEFT JOIN dq_java.canonical_orders AS c
      ON c.tenant_id=e.tenant_id
     AND c.source_system=e.source_system
     AND c.batch_id=e.batch_id
     AND c.source_snapshot_id='CANONICAL-S1'
     AND c.order_id=e.order_id
    WHERE c.order_id IS NULL
),
unexpected AS (
    SELECT c.order_id
    FROM dq_java.canonical_orders AS c
    WHERE c.tenant_id='T1'
      AND c.source_system='POS_A'
      AND c.batch_id='B-2026-12-10'
      AND c.source_snapshot_id='CANONICAL-S1'
      AND NOT EXISTS (
          SELECT 1
          FROM expected AS e
          WHERE e.tenant_id=c.tenant_id
            AND e.source_system=c.source_system
            AND e.batch_id=c.batch_id
            AND e.order_id=c.order_id
      )
)
SELECT
    (SELECT COUNT(*) FROM expected)
        AS expected_logical,
    (SELECT COUNT(*) FROM dq_java.canonical_orders
     WHERE tenant_id='T1'
       AND source_system='POS_A'
       AND batch_id='B-2026-12-10'
       AND source_snapshot_id='CANONICAL-S1')
        AS arrived_logical,
    (SELECT COUNT(*) FROM missing) AS missing,
    (SELECT COUNT(*) FROM unexpected) AS unexpected,
    (SELECT STRING_AGG(order_id,',' ORDER BY order_id)
     FROM missing) AS missing_keys;
```

Result `expected=12,arrived=11,missing=1,unexpected=0,missing_keys='O12'`. Check **two-way key set equality**, not just `expected_count=arrived_count`; an unexpected event can offset a missing event while counts still match.

### 11.4. Recomputing Rule Outcomes in SQL to Cross-Check Java Logic

```sql
WITH scoped AS (
    SELECT *
    FROM dq_java.canonical_orders
    WHERE tenant_id='T1'
      AND source_system='POS_A'
      AND batch_id='B-2026-12-10'
      AND source_snapshot_id='CANONICAL-S1'
),
flags AS (
    SELECT
        c.order_id,
        CASE
          WHEN customer_id IS NULL
            OR BTRIM(customer_id)=''
            THEN 'FAIL' ELSE 'PASS'
        END AS customer_outcome,
        CASE
          WHEN status IS NULL
            OR status NOT IN (
                'PAID','PENDING','CANCELLED','REFUNDED'
            ) THEN 'FAIL'
          ELSE 'PASS'
        END AS status_outcome,
        CASE
          WHEN status IS NULL
            OR status NOT IN (
                'PAID','PENDING','CANCELLED','REFUNDED'
            ) THEN 'INSUFFICIENT_DATA'
          WHEN status<>'PAID'
            THEN 'NOT_APPLICABLE'
          WHEN amount_vnd>0
            THEN 'PASS'
          ELSE 'FAIL'
        END AS amount_outcome,
        CASE
          WHEN first_ingested_at<event_at
            THEN 'INSUFFICIENT_DATA'
          WHEN first_ingested_at>
               event_at+INTERVAL '15 minutes'
            THEN 'FAIL'
          ELSE 'PASS'
        END AS timeliness_outcome,
        amount_vnd,status
    FROM scoped AS c
),
unpivot AS (
    SELECT
        f.order_id,v.rule_id,v.outcome
    FROM flags AS f
    CROSS JOIN LATERAL (
        VALUES
          ('CUSTOMER_REQUIRED',customer_outcome),
          ('STATUS_DOMAIN',status_outcome),
          ('PAID_AMOUNT_POSITIVE',amount_outcome),
          ('ARRIVAL_WITHIN_15M',timeliness_outcome)
    ) AS v(rule_id,outcome)
)
SELECT
    rule_id,
    COUNT(*) AS trusted_decisions_simulated,
    COUNT(*) FILTER (
        WHERE outcome='PASS'
    ) AS passed,
    COUNT(*) FILTER (
        WHERE outcome='FAIL'
    ) AS failed,
    COUNT(*) FILTER (
        WHERE outcome='INSUFFICIENT_DATA'
    ) AS unknown,
    COUNT(*) FILTER (
        WHERE outcome='NOT_APPLICABLE'
    ) AS not_applicable
FROM unpivot
GROUP BY rule_id
ORDER BY rule_id;
```

Expectations per rule match the **oracle in `4.3`**. This query **recomputes rule flags directly in SQL** to verify semantics against Java; it **does not prove the actual executor ran and persisted trusted results**. The column name `trusted_decisions_simulated` stresses this phrasing; using it as an actual production result count would be wrong. The next section separates the **expected check inventory** and **persisted execution receipts** to expose this gap.

## 12. PostgreSQL: Expected Rule Instances, Attempts, and Trusted Result Ledger

### 12.1. Versioned Catalog Is the Source of Expected Rules

```sql
CREATE TABLE dq_java.rule_catalog (
    rule_set_version text NOT NULL,
    rule_id text NOT NULL,
    rule_version text NOT NULL,
    dimension text NOT NULL,
    severity text NOT NULL
        CHECK (severity IN ('HARD','SOFT')),
    mandatory boolean NOT NULL,
    PRIMARY KEY (
        rule_set_version,rule_id,rule_version
    )
);

INSERT INTO dq_java.rule_catalog (
    rule_set_version,rule_id,rule_version,
    dimension,severity,mandatory
) VALUES
('rules-v1','CUSTOMER_REQUIRED','1',
 'COMPLETENESS','HARD',true),
('rules-v1','STATUS_DOMAIN','1',
 'VALIDITY','HARD',true),
('rules-v1','PAID_AMOUNT_POSITIVE','1',
 'VALIDITY','HARD',true),
('rules-v1','ARRIVAL_WITHIN_15M','1',
 'TIMELINESS','SOFT',true);
```

`mandatory=true` on a SOFT rule only means **the measurement must be collected completely**; it does not mean a late record gets rejected. Distinguish **mandatory measurement coverage** from **hard data quality gates**.

### 12.2. Expected Evaluation Inventory from Source Snapshot + Catalog

```sql
CREATE TABLE dq_java.expected_checks (
    run_id text NOT NULL,
    tenant_id text NOT NULL,
    source_system text NOT NULL,
    batch_id text NOT NULL,
    source_snapshot_id text NOT NULL,
    order_id text NOT NULL,
    source_revision bigint NOT NULL,
    rule_set_version text NOT NULL,
    rule_id text NOT NULL,
    rule_version text NOT NULL,
    PRIMARY KEY (
        run_id,tenant_id,source_system,batch_id,
        order_id,source_revision,rule_id,rule_version
    )
);

INSERT INTO dq_java.expected_checks (
    run_id,tenant_id,source_system,batch_id,
    source_snapshot_id,order_id,source_revision,
    rule_set_version,rule_id,rule_version
)
SELECT
    'DQ-RUN-1',
    c.tenant_id,c.source_system,c.batch_id,
    c.source_snapshot_id,c.order_id,c.source_revision,
    r.rule_set_version,r.rule_id,r.rule_version
FROM dq_java.canonical_orders AS c
CROSS JOIN dq_java.rule_catalog AS r
WHERE c.tenant_id='T1'
  AND c.source_system='POS_A'
  AND c.batch_id='B-2026-12-10'
  AND c.source_snapshot_id='CANONICAL-S1'
  AND r.rule_set_version='rules-v1'
  AND r.mandatory;
```

Expected checks = `11 arrived canonical orders × 4 rules = 44`. **Missing source O12 is not among the 44 expected row checks**, because there is no canonical row on which to evaluate predicates; that is a separate **source manifest coverage FAIL**. If a product requires an inventory per **expected source key × rule**, you can plan 48 potential checks, but you must separate **4 blocked-by-source-missing** from 44 evaluable checks to avoid reporting four fake data FAILs.

### 12.3. Attempt Ledger Records Execution Status Only

```sql
CREATE TABLE dq_java.execution_attempts (
    run_id text NOT NULL,
    tenant_id text NOT NULL,
    source_system text NOT NULL,
    batch_id text NOT NULL,
    order_id text NOT NULL,
    source_revision bigint NOT NULL,
    rule_id text NOT NULL,
    rule_version text NOT NULL,
    attempt_id text NOT NULL,
    execution_state text NOT NULL CHECK (
        execution_state IN (
            'SUCCEEDED','RETRYABLE_FAILURE',
            'PERMANENT_FAILURE'
        )
    ),
    safe_error_code text,
    started_at timestamptz NOT NULL,
    finished_at timestamptz,
    PRIMARY KEY (
        run_id,tenant_id,source_system,batch_id,
        order_id,source_revision,rule_id,
        rule_version,attempt_id
    )
);
```

Retries add **attempts** without creating extra **authoritative trusted decisions**. If execution fails, this provides measurement health evidence; never write a data FAIL into the result ledger.

### 12.4. Trusted Decision Ledger Keyed by Logical Check

```sql
CREATE TABLE dq_java.trusted_rule_results (
    run_id text NOT NULL,
    tenant_id text NOT NULL,
    source_system text NOT NULL,
    batch_id text NOT NULL,
    source_snapshot_id text NOT NULL,
    order_id text NOT NULL,
    source_revision bigint NOT NULL,
    rule_set_version text NOT NULL,
    rule_id text NOT NULL,
    rule_version text NOT NULL,
    outcome text NOT NULL CHECK (
        outcome IN (
            'PASS','FAIL',
            'INSUFFICIENT_DATA','NOT_APPLICABLE'
        )
    ),
    reason_code text NOT NULL,
    evidence_ref text NOT NULL,
    producer_attempt_id text NOT NULL,
    committed_at timestamptz NOT NULL,
    PRIMARY KEY (
        run_id,tenant_id,source_system,batch_id,
        order_id,source_revision,rule_id,rule_version
    ),
    FOREIGN KEY (
        run_id,tenant_id,source_system,batch_id,
        order_id,source_revision,rule_id,rule_version
    ) REFERENCES dq_java.expected_checks (
        run_id,tenant_id,source_system,batch_id,
        order_id,source_revision,rule_id,rule_version
    )
);
```

`source_snapshot_id` and `rule_set_version` sit on the result row to verify **match with expected**, though in this simplified schema they are not part of the foreign key, requiring reconciliation, triggers, or transactional assertions in the application. In production, constrain source/rule/reference snapshots via an immutable run manifest or full composite foreign keys and immutability constraints. `reason_code`/`evidence_ref` require signature/provenance/ACL verification—do not trust them merely because columns are NOT NULL.

### 12.5. Before Workers Emit Results, Never Declare PASS

Right after seeding source + catalog + expected checks, `trusted_rule_results` is still empty:

```sql
SELECT
    COUNT(*) AS expected_rule_instances,
    COUNT(r.outcome) AS trusted_results_present,
    COUNT(*) FILTER (
        WHERE r.outcome IS NULL
    ) AS missing_results,
    COUNT(*) FILTER (
        WHERE r.outcome='PASS'
    ) AS passed,
    COUNT(*) FILTER (
        WHERE r.outcome='FAIL'
    ) AS failed
FROM dq_java.expected_checks AS e
LEFT JOIN dq_java.trusted_rule_results AS r
  ON r.run_id=e.run_id
 AND r.tenant_id=e.tenant_id
 AND r.source_system=e.source_system
 AND r.batch_id=e.batch_id
 AND r.order_id=e.order_id
 AND r.source_revision=e.source_revision
 AND r.rule_id=e.rule_id
 AND r.rule_version=e.rule_version
 AND r.source_snapshot_id=e.source_snapshot_id
 AND r.rule_set_version=e.rule_set_version
WHERE e.run_id='DQ-RUN-1';
```

Result **before the executor persists**:

```text
expected_rule_instances = 44
trusted_results_present = 0
missing_results         = 44
passed                  = 0
failed                  = 0
```

This does not mean "all orders passed with zero failures." It means **44 planned measurements lack trusted results**. Even though the SQL query in section 11.4 computed 33 PASS/6 FAIL, that is an **independent simulation**, not persisted execution receipts. Production needs the Java executor to actually write results and the reconciler to verify them.

### 12.6. A Timed-Out Attempt Is Not a DQ FAIL

```sql
INSERT INTO dq_java.execution_attempts (
    run_id,tenant_id,source_system,batch_id,
    order_id,source_revision,rule_id,rule_version,
    attempt_id,execution_state,safe_error_code,
    started_at,finished_at
) VALUES (
    'DQ-RUN-1','T1','POS_A','B-2026-12-10',
    'O09',1,'ARRIVAL_WITHIN_15M','1',
    'ATTEMPT-O09-R1','RETRYABLE_FAILURE',
    'WORKER_TIMEOUT',
    '2026-12-10 12:00+07',
    '2026-12-10 12:00:05+07'
);
```

Per the SQL fixture, `ARRIVAL_WITHIN_15M` would give O09 FAIL due to 21 minutes. Yet **this specific worker attempt timed out**, so no trusted decision exists from it. The reconciler still sees a missing result for O09/rule until an attempt succeeds and commits matching source/rule versions and evidence. Never copy an SQL predicate into a catch block to close the error without following protocol.

### 12.7. A Stale Result Must Not Be Counted in Trusted Coverage

Suppose the result table contains `rule_version='0'` from an older batch while expected requires `'1'`. A JOIN solely on `order_id,rule_id` would miscount it. The reconciler must check:

```text
tenant/source/batch/order_id + authoritative source_revision
source_snapshot_id + rule_set_version
rule_id + rule_version
reference_snapshot_id / applicability evidence
run_id + trusted commit state
```

`STALE_RESULT` is a collection state, not a P/F/U/N outcome. If two different results exist for the same logical check/source/rule versions, mark `DUPLICATE_CONFLICT` and preserve evidence; never take `MAX(outcome)`.

### 12.8. Source Coverage and Evaluator Coverage Can Fail Independently

Two coverage ratios:

\[
\text{Source arrival coverage} = \frac{11}{12} \approx 91.67\%.
\]

\[
\text{Trusted evaluator coverage} =
\frac{\text{trusted matching results}}{44}.
\]

Right after seeding, evaluator coverage = `0/44 = 0%`. If the executor then writes 43 version-matching trusted results, coverage = `43/44 ≈ 97.73%`; `1 MISSING_RESULT` must still be retained. Do not divide trusted results by **48 potential checks** without explicitly noting the four checks blocked by missing O12, and never claim one ratio substitutes for the other.

## 13. Data Quality Metrics: Ensure Coverage Before Scoring Quality

### 13.1. Separate PASS, FAIL, U, N/A, and Missing Counts

For a specific rule:

\[
\text{pass share on applicable evaluated}
=\frac{P}{P+F}.
\]

For the PAID amount fixture: `P=5, F=1, N/A=4, U=1`, pass share = `5/6 ≈ 83.33%`. Using `P/11` puts undetermined statuses and verified non-PAID records into the wrong denominator. If `P+F=0`, the ratio is **not estimable**; never default to 100%.

**Evaluator coverage** must be reported separately against `expected checks`, including MISSING/STALE/ERROR. P/F/U/N/A are decision outcomes **with trusted evidence** and must never absorb MISSING counts from dead workers.

### 13.2. Count Bad Logical Events Once

```sql
-- Query for after a Java executor has actually written
-- trusted results for run DQ-RUN-1.
WITH per_order AS (
    SELECT
        tenant_id,source_system,batch_id,
        order_id,source_revision,
        COUNT(*) FILTER (
            WHERE outcome='FAIL'
        ) AS failed_rule_instances
    FROM dq_java.trusted_rule_results
    WHERE run_id='DQ-RUN-1'
    GROUP BY
        tenant_id,source_system,batch_id,
        order_id,source_revision
)
SELECT
    COUNT(*) FILTER (
        WHERE failed_rule_instances>0
    ) AS distinct_bad_orders,
    SUM(failed_rule_instances)
        AS total_rule_fail_instances
FROM per_order;
```

Once all 44 trusted results of the fixture are persisted, expect **5 distinct bad orders** and **6 rule FAIL instances**. **If the result table is still empty as in `12.5`**, the aggregate returns zero groups (`bad orders=0`; `SUM` may be NULL)—**never** use that 0/NULL to claim the data is clean. Always pair the query with a measurement coverage gate.

### 13.3. Rule Coverage and Source Completeness Cannot Be Added Directly

When O12 is missing from the source, there are no row-level amounts/status/customer to check. The system can still observe:

```text
source:
  expected=12, arrived=11, missing=1

among 11 observed canonical rows:
  expected rule instances=44
  trusted evaluations=44
  rule outcomes P33/F6/U1/N4

product publication:
  REJECT_PUBLICATION due missing expected source O12
```

A batch can be measurement-complete **over the arrived population** yet data-source-incomplete **over the expected population**. Report grain and reason clearly rather than collapsing into a single `100% pass`.

### 13.4. Six Dimensions Do Not Follow Automatically from Four Rules

| Dimension | Covered in Fixture | Needs Extension For |
| --- | --- | --- |
| Completeness | Required customer and expected source keys. | Conditionally required fields, expected partitions/horizon. |
| Validity | Status domain, PAID positive amount. | Currency, schema contracts, source exceptions. |
| Accuracy | No independent truth yet. | Authoritative billing/CRM source-of-truth as-of + discrepancy policy. |
| Consistency | No cross-layer canonical/ref/consumer equality checks yet. | Pinned reference snapshots, reconciliation. |
| Uniqueness | O04 replay dedup and one logical key. | Duplicate business effect detection, same-revision conflict, entity matching. |
| Timeliness | First arrival lag ≤15 minutes. | Source deadline, batch/window freshness, and consumer apply lag. |

Well-structured rule code does not automatically prove **all six dimensions were measured**. Catalog/coverage reports must include **NOT_MEASURED** rules and dimensions requiring external truth, avoiding inferring accuracy from validity.

### 13.5. Conditional, Exceptioned, and Sampled Rule Populations

If a rule has a valid business exception, an N/A outcome needs applicability proof. If a rule only checks a 1% sample, you need:

```text
sample selection method + seed + target population
sampled expected checks + actual trusted results
sampling weights / uncertainty for population estimates
explicit distinction from exact hard gates
```

Do not use 100% PASS on a sample to assert the entire product meets uniqueness or financial accuracy when hard rules demand exact checks. The rule engine/ledger must know the approved scope and metric definition version.

### 13.6. Quality Scores Are Meaningful Only After Modeling Measurement Trust

An aggregate score may weight dimensions, provided it preserves:

- Which dimensions/rules are unmeasured or have unready references?
- P/F/U/N/A/M for each rule?
- Whether expected logical records / source windows are complete?
- Whether thresholds/waivers/versions have owners?
- Whether consumers received the scored result version?

Do not average PASS rates by dropping U dimensions or treating N/A=PASS; that introduces **selection bias** and inflates scores when the system loses observability. If the score gates publication, incomplete status must be handled by policy before releasing any score.

## 14. Reference Data and Dependency Chains: When Is a Rule U vs. Executor Error?

### 14.1. Three Cases That Look Similar on the Surface but Differ Fundamentally

For rule `CUSTOMER_EXISTS`, all three cases below can yield "no match found":

| Scenario | What Is Known | Correct Result |
| --- | --- | --- |
| Registry `REF-S1` sealed/verified, complete keyspace, C09 absent. | Independent evidence confirms the key is absent. | Rule `FAIL/CONFIRMED_ORPHAN`. |
| Registry CDC lagging, partition C not yet sealed. | Unknown whether key is delayed or truly nonexistent. | Rule `INSUFFICIENT_DATA/REFERENCE_NOT_READY`. |
| Registry API times out before responding. | Rule did not finish reliably. | Executor `RETRYABLE_FAILURE`, no RuleDecision. |

Marking all three as `FAIL/ORPHAN` floods DQ with false positives whenever references lag or infrastructure glitches. Marking all three as `NOT_APPLICABLE` hides genuine referential defects. Separating Rule/Executor/Policy solves this with distinct, meaningful states.

### 14.2. Ports to Fetch Snapshots, Never Querying Inside Predicates

An adapter design:

```java
// Conceptual interfaces, not a standalone compilation unit.
interface ReferenceSnapshotProvider {
    VerifiedReferenceSnapshot pin(
        String tenantId,
        String referenceVersion,
        java.time.Instant asOfCutoff
    ) throws TemporaryDependencyUnavailable;
}

interface CustomerLookup {
    boolean exists(
        String customerId,
        VerifiedReferenceSnapshot snapshot
    );
}
```

In production, `VerifiedReferenceSnapshot` and `TemporaryDependencyUnavailable` must be declared with clear contracts; this snippet **only illustrates the boundary**. The executor calls the provider **before** evaluating rules, checks timestamp/signature/completeness, and passes a read-only context. Rules inspect only the pinned snapshot/index and never decide retries on API errors.

### 14.3. Dependency Graph Structure for Conditional Rules

```mermaid
flowchart LR
    A["STATUS_DOMAIN"] --> B["PAID_AMOUNT_POSITIVE"]
    C["CUSTOMER_REQUIRED"] --> D["CUSTOMER_EXISTS"]
    E["REFERENCE_SNAPSHOT_READY"] --> D
    F["EVENT_TIMESTAMP_INTEGRITY"] --> G["ARRIVAL_WITHIN_15M"]
    H["SOURCE_EXPECTED_MANIFEST"] --> I["SOURCE_ARRIVAL_COMPLETENESS"]
    J["EXECUTION_RECEIPTS"] --> K["MANDATORY_RULE_COVERAGE"]
```

Edges indicate **understanding/checking predecessors**, not necessarily sequential execution that drops successors. For example, a `STATUS_DOMAIN` FAIL still requires `PAID_AMOUNT_POSITIVE=U` so the expected inventory has an explicit state rather than producing no output and being mistaken for `MISSING_RESULT`.

### 14.4. Distinguishing Blocked-by-Failed-Precondition from NOT_APPLICABLE

O03 blank customer:

```text
CUSTOMER_REQUIRED = FAIL
CUSTOMER_EXISTS   = U / BLOCKED_BY_MISSING_ID
                    (or valid N/A only if contract
                     explicitly excludes missing IDs)
```

If the rule catalog specifies `CUSTOMER_EXISTS` applies only to nonblank IDs, N/A with proof is valid. If the catalog requires "customer must exist for every order," a missing ID means **insufficient data to check existence** while the required rule already FAILED. Avoid turning both into PASS or emitting an extra confirmed-orphan FAIL when there is no ID to look up.

### 14.5. Consumer Consistency Is Another Rule or Gate

A valid source order and executor receipts do not mean the downstream mart applied them accurately. An end-to-end check may need:

```text
source_snapshot_id / order revision
quality_run_id / policy version / accepted generation
consumer_id / applied_generation / applied_at
source-vs-consumer key set and amount reconciliation
```

If a consumer has not applied yet, that may be **pipeline delivery lag** or an **incomplete execution gate**, not bad source data. A `CONSUMER_APPLIED_VERSION` check can run at batch/partition scope or as a publication checkpoint. Keep each rule at its proper grain; never force a batch-level rule onto 11 row-level events and inflate denominators.

### 14.6. Evaluation Timing Must Be Consistent

If the executor reads source snapshot S1 at 10:00 and reference snapshot R2 at 10:30 after R2 received corrections, a referential as-of rule can diverge from an S1/R1 run. Never use an unpinned mutable "latest":

1. Pin source revision and as-of cutoff.
2. Pin reference source/snapshot and effective-time semantics.
3. Pin rule set/version and business exception catalog.
4. Emit receipts carrying all required versions/evidence.
5. After corrections, create a **new run/metric revision** rather than back-editing receipts.

Measurement accuracy is a **temporal consistency** problem, not merely exception handling.

## 15. Idempotency, Transactions, and Side Effects: PolicyDecision Alone Is Not Enough

### 15.1. Two Replay Layers to Guard Against

**Input replay:** the same logical source revision O04 arrives under two delivery IDs. The canonicalizer must avoid recounting the business event, while raw attempts remain audited.

**Output replay:** policy decides QUARANTINE on O05 and commits the decision, but ACK is lost; the worker reruns and emits the action a second time. If the effect handler simply "appends a quarantine record" and "sends an alert" without deduplication, duplicate actions/incidents occur even though the data failed once.

Idempotency keys must cover enough scope:

```text
source logical key + source revision
rule ID + version + reference snapshot
evaluation run / source snapshot
policy ID + version + scope
action type + decision generation
```

**Do not use delivery ID alone:** replays carry new delivery IDs. **Do not use order ID alone:** the same ID can exist across tenants or source revisions.

### 15.2. Writing One Decision per Policy Generation

```sql
CREATE TABLE dq_java.policy_decisions (
    run_id text NOT NULL,
    tenant_id text NOT NULL,
    source_system text NOT NULL,
    batch_id text NOT NULL,
    order_id text NOT NULL,
    source_revision bigint NOT NULL,
    source_snapshot_id text NOT NULL,
    policy_version text NOT NULL,
    decision_generation bigint NOT NULL
        CHECK (decision_generation>=1),
    action text NOT NULL CHECK (
        action IN (
            'ACCEPT','ACCEPT_WITH_ALERT',
            'QUARANTINE','HOLD_FOR_EVIDENCE',
            'RETRY_EVALUATION','REJECT_PUBLICATION'
        )
    ),
    reason_code text NOT NULL,
    evidence_ref text NOT NULL,
    created_at timestamptz NOT NULL,
    PRIMARY KEY (
        run_id,tenant_id,source_system,batch_id,
        order_id,source_revision,
        policy_version,decision_generation
    )
);

CREATE TABLE dq_java.policy_outbox (
    outbox_event_id text PRIMARY KEY,
    effect_key text NOT NULL UNIQUE,
    run_id text NOT NULL,
    topic text NOT NULL,
    payload jsonb NOT NULL,
    created_at timestamptz NOT NULL,
    delivered_at timestamptz
);
```

The schema includes `REJECT_PUBLICATION` in the action enum for general illustration, though **a batch gate has no specific `order_id`**. In production, separate `batch_publication_decisions` keyed by tenant/source/batch/run rather than inventing a fake order ID to shove batch actions into the row-action table.

### 15.3. One Transaction for Decision and Outbox

```sql
BEGIN;

INSERT INTO dq_java.policy_decisions (
    run_id,tenant_id,source_system,batch_id,
    order_id,source_revision,
    source_snapshot_id,policy_version,
    decision_generation,action,reason_code,
    evidence_ref,created_at
) VALUES (
    'DQ-RUN-1','T1','POS_A','B-2026-12-10',
    'O05',1,'CANONICAL-S1','dq-order-policy-v1',
    1,'QUARANTINE','HARD_RULE_FAIL',
    'restricted-O05-rule-results',
    '2026-12-10 12:15+07'
)
ON CONFLICT DO NOTHING;

INSERT INTO dq_java.policy_outbox (
    outbox_event_id,effect_key,run_id,
    topic,payload,created_at
) VALUES (
    'OUTBOX-O05-Q-v1',
    'T1|POS_A|B-2026-12-10|O05|rev1|policy-v1|Q',
    'DQ-RUN-1','dq.quarantine',
    '{"order_id":"O05","action":"QUARANTINE","evidence_ref":"restricted-O05-rule-results"}'::jsonb,
    '2026-12-10 12:15+07'
)
ON CONFLICT DO NOTHING;

COMMIT;
```

**Important warning:** This **illustrates transaction semantics**, not a complete production procedure. Two `ON CONFLICT DO NOTHING` statements can silently drop a **differing payload** with the same key. Application/stored-procedure logic must verify the existing row **matches the full decision/effect payload, source snapshot, and policy version/evidence**; on mismatch, raise `IDEMPOTENCY_CONFLICT` and refuse to publish. Also enforce prior to the transaction that policy decided over complete trusted receipts. The sample outbox payload omits PII and uses synthetic IDs; consumers still need an inbox/dedup table and verified applied state.

### 15.4. At-Least-Once Delivery, Exactly-Once Business Effect

```mermaid
sequenceDiagram
    participant W as DQ policy worker
    participant DB as Decision DB + outbox
    participant O as Outbox publisher
    participant C as Consumer inbox
    W->>DB: Commit policy decision + outbox atomically
    DB-->>W: Commit success
    W--xDB: ACK lost / worker restarted
    W->>DB: Retry same idempotency scope
    DB-->>W: Same committed decision (no duplicate effect)
    O->>C: Publish outbox event
    C->>C: Inbox key CAS / dedup
    C-->>O: ACK
    O->>C: At-least-once retry delivery
    C->>C: Duplicate key -> do not apply effect again
```

Networks and brokers can deliver the same message multiple times. A system achieves **exactly-once effects** on business state via transactions, idempotency, and inbox protocols—never by claiming physical exactly-once message delivery.

### 15.5. Alerting Must Also Prevent Duplication

If a record has `CUSTOMER_REQUIRED` FAIL and `ARRIVAL` late FAIL, policy can emit:

```text
one quarantined-record effect
one required-field issue observation
one lateness observation
zero accepted financial business effects
```

Do not create three quarantine records for three worker retries; audit attempt counts may rise while effect count stays one per policy generation. Group related rule alerts under an incident without deleting observation IDs needed for RCA and trend tracking.

### 15.6. Quarantine Must Not Become a Forgotten Graveyard

A quarantined record requires:

- Stable source key, source revision, reasons, and restricted evidence locator.
- Owner/source steward, remediation priority, and deadline.
- ACLs, retention, PII minimization, and lineage back to the source.
- Recheck triggers when source/reference/rule versions change.
- Accepted/rejected state after remediation and downstream apply proof.
- State-transition history for audit, without deleting old evidence upon reprocessing.

A broken pattern is `catch(SQLException){ sendToQuarantine(record); }`. A DB SQL error does not prove bad data; when an external dependency fails, you need retry/measurement gates and the right incident type.

### 15.7. HOLD Does Not Mean Infinite Retries

`HOLD_FOR_EVIDENCE` waits for clear input/authority, such as an unsealed reference snapshot. `RETRY_EVALUATION` re-invokes the evaluator within a budget. When a reference lacks a checkpoint past its business deadline, tight retries only add load without generating new evidence; use event-driven rechecks or scheduled checks, owner escalation, and backoff. These choices belong in policy/orchestrator code, never inside rules.

## 16. Layered Testing: Unit, Contract, Integration, and Failure Injection

### 16.1. Responsibility-Bounded Test Pyramid

| Layer | Check Type | Oracle |
| --- | --- | --- |
| Pure rule unit | Field values, applicable/N/A/U, NULL/blank, boundary times. | Outcome/reason matches contract. |
| Executor unit | Success, transient/permanent exceptions, timeouts, missing receipts. | Execution state, no fake data FAIL. |
| Policy unit | Hard/soft precedence, U, missing/stale, approvals/waivers. | Primary/secondary actions match version. |
| Catalog/SQL conformance | Same synthetic fixture through Java and SQL. | P/F/U/N/A counts, amounts/keys. |
| Ledger integration | Commit/retry, duplicate attempts, unique result/effect keys. | No duplicate trusted/effect; conflict raises. |
| Batch/stream end-to-end | Missing partition, replay, reference outage, CDC correction. | Manifest coverage, consumer apply, metric revisions. |
| Performance/resilience | Hot tenants, many rule instances, slow references, backpressure. | Tail latency, memory/CPU, zero silent result loss. |

A passing unit test for `CustomerRule` does not prove the source expected manifest is complete; an accurate SQL aggregation does not prove policy effects are idempotent; strong throughput does not prove accepted records are business-valid. Test layers complement rather than replace each other.

### 16.2. Table-Driven Rule Tests with Clear Outcomes

| Input | Rule | Expected |
| --- | --- | --- |
| Customer SQL NULL | CUSTOMER_REQUIRED | FAIL |
| Customer empty string | CUSTOMER_REQUIRED | FAIL |
| Customer spaces-only | CUSTOMER_REQUIRED | FAIL |
| Customer `" C01 "` | CUSTOMER_REQUIRED | PASS per presence rule; normalization/trimming for ID matching is a separate rule. |
| Status PAID | STATUS_DOMAIN | PASS |
| Status UNKNOWN_CODE | STATUS_DOMAIN | FAIL |
| Status NULL | STATUS_DOMAIN | FAIL |
| PAID amount 0 | PAID_AMOUNT_POSITIVE | FAIL |
| PAID amount -20 | PAID_AMOUNT_POSITIVE | FAIL |
| PAID amount NULL | PAID_AMOUNT_POSITIVE | FAIL |
| PAID amount 100 | PAID_AMOUNT_POSITIVE | PASS |
| REFUNDED amount -30 | PAID_AMOUNT_POSITIVE | N/A |
| UNKNOWN_CODE amount 120 | PAID_AMOUNT_POSITIVE | U |
| Arrival lag exactly 15 minutes | ARRIVAL_WITHIN_15M | PASS |
| Arrival lag 15 minutes + 1 second | ARRIVAL_WITHIN_15M | FAIL |
| Negative arrival lag | ARRIVAL_WITHIN_15M | U / clock integrity |

**Normalization conformance:** Java's space-only policy differs from Java `String.isBlank()` and SQL `TRIM` on Unicode. Tabs, non-breaking spaces, and zero-width characters need tests per source-specific normalization version; never swap in a convenience function and assume equivalence.

### 16.3. Executor Injection Tests

| Given | Expected Receipt | Must Not Happen |
| --- | --- | --- |
| Rule returns PASS | SUCCEEDED + PASS. | Record FAIL. |
| Rule returns FAIL | SUCCEEDED + FAIL. | Retry bad data as a network error. |
| Rule returns U | SUCCEEDED + U. | Treat as execution timeout. |
| Rule returns N/A with proof | SUCCEEDED + N/A. | Count N/A as applicable PASS. |
| Reference adapter times out | RETRYABLE_FAILURE, no outcome. | Record orphan FAIL. |
| Rule throws unexpected code bug | PERMANENT_FAILURE, no outcome. | Record data FAIL/PASS. |
| Rule returns NULL result | PERMANENT_FAILURE (contract error). | Claim SUCCEEDED. |
| Expected receipt not persisted | MISSING_RESULT at reconciler. | Report 100% PASS. |
| Receipt has old rule version | STALE_RESULT at reconciler. | Use to pass mandatory gate. |
| Two receipts same key, different outcome | DUPLICATE_CONFLICT. | Silently pick last-writer-wins. |

### 16.4. Policy Tests: Precedence and Action Counts

On the sample data:

```text
O03: HARD FAIL customer        -> QUARANTINE
O05: HARD FAIL paid amount     -> QUARANTINE
O09: SOFT FAIL lateness only   -> ACCEPT_WITH_ALERT
O10: HARD FAIL + SOFT FAIL     -> QUARANTINE
O11: HARD FAIL status + HARD U -> QUARANTINE
O01/O02/O04/O06/O07/O08        -> ACCEPT
O12: missing source key       -> batch REJECT_PUBLICATION
```

Property tests should verify that adding a **SOFT PASS** does not quarantine an otherwise passing record, and adding a **HARD FAIL** never relaxes QUARANTINE to ACCEPT. If an execution receipt is deleted, the run must become incomplete/hold rather than staying ACCEPT.

### 16.5. Bug: "Multiple Quarantine Records" on Retry After Commit

Inject:

1. Executor evaluates O05 PAID amount FAIL; policy yields QUARANTINE.
2. DB transaction commits decision + outbox.
3. ACK to worker is lost; worker retries.
4. Worker reads the existing idempotency key/decision and does not append a new effect.
5. Outbox publisher delivers the message twice; consumer inbox applies it only once.
6. If the same key has a differing result/policy payload, the system raises a conflict or creates a new version per protocol rather than silently ignoring it.

Assert `COUNT(authoritative quarantine effect for O05 rev1 policy-v1)=1`; attempts/transport deliveries may still be >1. That is the criterion for **effect correctness**, not merely "no duplicate deliveries."

### 16.6. Testing an Approved Source Correction

With O05 correction -20→+20, expected:

```text
observed current amount 870 -> 910
observed PAID amount    560 -> 600
PAID_AMOUNT_POSITIVE F   1 ->   0
PAID_AMOUNT_POSITIVE P   5 ->   6
distinct bad orders      5 ->   4
total FAIL instances     6 ->   5
arrived logical orders        11 (unchanged)
```

O05's current policy action can transition QUARANTINE→ACCEPT, but only after an authoritative source correction, a new evaluation run, and downstream apply/retraction—never by mutating the old policy outcome. The **new metric revision** must preserve the original rule FAIL so historical DQ incidents remain visible.

### 16.7. Property Tests and Frequently Missed Invariants

- **Replay invariance:** adding a duplicate delivery with identical source revision/hash does not change canonical outcomes/amounts.
- **Permutation invariance:** changing iteration order of the 11 canonical orders does not change counts/actions; order-sensitive rules must declare explicit source ordering.
- **Set equality:** `expected source keys − arrived = {O12}`; `arrived − expected = ∅`.
- **Outcome partition:** each succeeded rule has exactly one of P/F/U/N/A.
- **Coverage:** after 11×4 successful evaluations, `expected/actual = 44/44`; remove one ⇒ `43/44, MISSING_RESULT=1`.
- **Distinct row accounting:** O10 has two FAILs yet counts as one bad logical order.
- **Policy monotonic hard risk:** adding a hard FAIL never weakens an action unless new execution uncertainty overrides it.
- **No source inflation:** O04 retry increases raw count, not logical count or source revenue.
- **No manufactured truth:** absent reference/readiness never creates an orphan FAIL.
- **Version guard:** stale receipts cannot seal the current run.
- **Correction:** current effects reflect the newest authorized revision; historical audit is never overwritten.
- **Empty denominator:** zero applicable checks → pass share not estimable, never 100%.

### 16.8. Measuring Timing and Load in Real Systems

Pure rule microbenchmarks differ from pipeline benchmarks. At scale:

```text
raw ingest → canonicalize/revision guard
  → reference snapshot pin/fetch
  → expected inventory scheduling
  → rule execution (CPU/heap/GC)
  → result persistence/reconciliation
  → policy/decision outbox
  → consumer applied and audit
```

Measure stage-level p50/p95/p99 latency, CPU, memory, sort/hash, network/reference QPS, retry storms, queue lag, and cost per verified rule instance. Disabling hard rules or skipping U/MISSING speeds up benchmarks at the cost of invalid DQ performance claims. Do not publish production throughput figures from section 9's Java loop.

## 17. Performance, Scale, and Monitoring Across Distributed Layers

### 17.1. Separating Throughput Across the Three Stages

A service might ingest 50,000 raw deliveries/s, canonicalize 45,000 logical events/s, complete 40,000 rule instances/s, and publish 9,000 logical orders/s. These units are **not interchangeable**:

```text
raw_deliveries_per_second
canonical_logical_events_per_second
expected_rule_instances_per_second
trusted_rule_decisions_per_second
policy_decisions_per_second
accepted_business_effects_per_second
consumer_applied_effects_per_second
```

When each event has 4 mandatory rules, 10,000 canonical events/s generate **40,000 rule instances/s** before retries. A 100ms reference lookup does not equate to `threads × 10/s` once thread pools, queues, caches, QPS limits, and dependency contention are factored in.

### 17.2. Bounded Concurrency Instead of Unbounded Futures

In Java 17, use `ThreadPoolExecutor` with a bounded queue/backpressure and per-rule budgets. Avoid creating one `CompletableFuture` per event across billions of events and holding everything in memory via `allOf`. Design around:

1. Partition/window/snapshot scheduling and producer backpressure.
2. Per-rule class concurrency budgets (cheap predicates vs. reference joins).
3. Per-dependency retry budgets/circuit breakers with jitter to avoid retry storms.
4. Checkpoints/claims/leases with fencing tokens and timeouts.
5. Capped in-flight receipts, transactional batch flushes, no partial sealing.
6. Independent expected run/metric inventory and heartbeat.

**Pure rules must not block for long**; heavy I/O dependencies are prepared in executor/adapters. Running everything in one thread misses SLAs; running everything with unbounded parallelism risks resource exhaustion. Measure and tune under control.

### 17.3. Partitioning by Business Grain and Source Order

Row-independent rules can shard by logical event hash. Rules checking **event sequences, window completeness, or CDC reference order** require state ordered by producer partition/aggregate key; the executor cannot treat every event as independent. When routing O10/O11 to different workers, policy still aggregates outcomes, while order-sensitive rules need:

```text
source partition / producer epoch / sequence
event time + watermark
state checkpoint version
allowed lateness / corrections policy
fencing ownership
```

Never use worker arrival time instead of source sequence when the contract mandates source ordering. Late/out-of-order arrivals may be valid in transport while still impacting watermarks, state memory, and tail latency.

### 17.4. Monitoring Must Cover Empty Results Too

Recommended metrics:

| Metric | Grain | Meaning |
| --- | --- | --- |
| `expected_source_windows` vs `arrived_windows` | tenant/source/window | Detects whole missing partitions. |
| `raw_deliveries_per_logical_event` | source cohort | Separates replays from logical counts. |
| `expected_rule_instances` vs `trusted_decisions` | rule/run/partition | Detects MISSING_RESULT or stale results. |
| `quality_outcome_count{P,F,U,N}` | rule/version/limited scope | Evidence-backed data outcomes. |
| `executor_attempt_failure_count` | dependency/error class | Infrastructure errors, never mixed with FAIL. |
| `quarantine_effect_count` | policy/version | Committed actions, not retry attempts. |
| `hold_pending_age_seconds` | source/ref/rule scope | Prolonged reference U or missing results. |
| `alert_delivery_retry_count` | outbox/topic | At-least-once delivery effects. |
| `metric_run_age/coverage` | product/window | Detects dead collectors/workers. |
| `consumer_applied_generation_lag` | consumer/product | End-to-end result consistency. |

**Never put `event_id`, `customer_id`, payload hashes, or raw PII in monitoring labels**: it causes cardinality explosions/cost spikes and risks leaks. Keep keys in an ACL-protected drill-down evidence store.

### 17.5. Silent Missing Metrics Are More Dangerous Than Rising FAILs

If the DQ executor dies, `quality_outcome_count{FAIL}=0` can appear simply because **no results are arriving**. Use an expected manifest/scheduler **outside the executor** to alert:

```text
expected DQ run for 10:00 window
  -> no trusted decisions by deadline
  -> MISSING_RESULT / RUN_STALE
  -> alert independent operator
  -> HOLD mandatory publication
```

An independent heartbeat/check is essential to evaluate **measurement completeness**, not just source quality.

### 17.6. Every Policy Action Has Operational Cost

Quarantine stores raw evidence in restricted storage, alerts flow through the outbox, HOLDs create recheck backlogs, retries consume dependency QPS, and REJECT_PUBLICATION impacts business deadlines. Benchmarks must measure **the full cost**:

```text
source ingest + canonicalization
rule CPU/reference lookups
execution attempts and retries
trusted result persistence/reconciliation
policy decision and effect commit
quarantine/alert/hold operations
consumer apply and recovery
```

Never optimize by disabling noisy rules without assessing precision/recall or business risk. If a rule is expensive, optimize lookups, projections/caches/partitioning, or two-stage screening + verified final checks while maintaining approved measurement coverage and false-negative budgets.

### 17.7. Batch Capacity vs. Stream SLAs Differ

**Batch:** measure windows completed before deadline, expected source/quality results, max partition skew, and time-to-seal. If workers receive less data because O12 is missing, a fast query is not source-completeness success.

**Stream:** measure offered raw rate vs. accepted/canonical rate, per-rule decision latency, watermarks, in-flight state, retry queues, backpressure, and burst recovery. When source corrections alter current outcomes, retract and recompute idempotently.

Updating a rule catalog or policy version mid-window can mix versions in a metric run. **Pin contracts per run/window**, rolling out new versions to future runs or reprocessing the full scope cleanly.

### 17.8. Reliability and Cost Metrics per Check Unit

```text
CPU-seconds / 1 million trusted mandatory rule instances
reference calls / 1 million eligible rules
retry attempts / source logical record
persisted result bytes / evaluation run
quarantine storage / confirmed bad logical record
unknown (U) ageing and recheck lag
MISSING_RESULT ageing and rate
end-to-end consumer applied completion
```

When comparing two versions, keep source snapshot and rule scope fixed. If a candidate executes 30% fewer rules due to a scheduler bug, lower CPU is not an improvement. Likewise, U and N/A cost less than full reference lookups, producing cheaper runs with weaker evidence; report decision coverage and trust alongside cost.

## 18. Rollout and Incident-Response Runbook for Layered DQ

### 18.1. Phase A — Lock Contracts, Scope, and Owners

1. Enumerate source, tenant, batch/window, logical key, revision, and delivery semantics.
2. Confirm verified expected manifests/keyspaces and business deadlines.
3. Define rule ID/version, dimension, applicability, thresholds/units, reason codes, and independent truth/reference dependencies.
4. Define execution attempts, transient/permanent error taxonomy, timeouts/deadlines, and retry budgets.
5. Approve policy ID/version, HARD/SOFT, actions, exception/waiver approvals, and quarantine/alert owners.
6. Confirm required consumer IDs, publication gates, and metric snapshot scopes.
7. Document privacy/retention/PII/ACL rules and evidence policies.

**Output:** a contract executable in code and tests with clear human accountability, not an ambiguous `boolean isValid` method.

### 18.2. Phase B — Prepare Trustworthy Canonical Inputs

1. Preserve the raw delivery ledger and source publication proof.
2. Verify composite source event identity, same-revision payload conflicts, and approved corrections.
3. Separate duplicate retries from legitimate source events and version updates.
4. Pin source snapshots/cutoffs, as-of reference snapshots, and rule catalog versions.
5. Build the expected source-key inventory independently; reconcile both missing and unexpected keys.
6. Route schema/parse failures to appropriate ingestion DQ/measurement statuses rather than silently dropping records.
7. Report source missing/errors even when 0 canonical rows arrive.

**Output:** Java rules are never asked to evaluate nonexistent source rows or non-authoritative delivery versions.

### 18.3. Phase C — Schedule and Execute Rules

1. Generate the expected rule-instance inventory for the **arrived canonical** scope, keeping source-blocked scope separate.
2. Pin evaluation context, rule versions, reference readiness, and evidence.
3. Executors claim/lease tasks with fencing and budgets; run rules to full outcomes.
4. Record attempts and technical errors independently of data `RuleDecision`.
5. Persist trusted results idempotently without writing two outcomes for one logical evaluation.
6. Retry transient errors within budget; never infinitely retry business FAILs.
7. Reconcile expected/actual/stale/conflicting receipts, holding mandatory gates on gaps.

**Output:** every expected evaluable rule has either a trusted outcome or a transparent gap/execution failure.

### 18.4. Phase D — Policy, Actions, and Publication

1. Verify all mandatory receipts `SUCCEEDED` with matching versions and readiness.
2. Policy aggregates trusted hard/soft FAIL/U/N/A with reasons without re-evaluating different predicates.
3. Apply versioned action priorities without masking secondary observations.
4. Commit policy decisions + outbox atomically with idempotency checks.
5. Write quarantines/holds/alerts with restricted evidence, owners, and deadlines.
6. Check source expected coverage/quality thresholds and batch/product gates separately.
7. Verify consumer inbox dedup and applied-generation proof before marking end-to-end complete.

**Output:** accepted/quarantined/rejected outputs have full lineage, with no duplicate side effects from retries.

### 18.5. Phase E — When Data Quality Fails

If O05 has amount -20:

1. Rule `PAID_AMOUNT_POSITIVE=FAIL` with evidence; executor `SUCCEEDED`.
2. Policy `QUARANTINE`, keeping O05 out of the accepted view.
3. Steward checks invoice/source-of-truth rather than overwriting amount manually.
4. When the source owner issues approved revision n+1, re-evaluate all affected rules.
5. Publish a new metric revision and reconcile consumers; retain the old FAIL/audit.
6. Close the issue only when source, measurement, and consumer prove sustained health—not just because the dashboard FAIL count returned to 0.

If FAIL was a rule false positive, investigate rule version/exceptions/truth rather than deleting records to silence alerts.

### 18.6. Phase F — When Executor or Dependency Fails

If the reference service times out:

1. Executor records `RETRYABLE_FAILURE` + attempt reason, with no `RuleDecision`.
2. Check reference readiness, circuit breaker, retry budget, and pinned snapshot.
3. Reconcile expected checks: no trusted result yet → MISSING/ERROR.
4. Policy HOLDs/RETRYs without labeling the customer an orphan or emitting accepted results.
5. After recovery, retry idempotently and verify evidence/versions.
6. Past deadline, escalate to evaluator/ref owners and update consumer SLO status.

If a rule bug throws NPE, do not retry the same binary millions of times. Deploy a fix/version, reproduce with a synthetic fixture, assess impact, and reprocess the exact affected scope. Distinguish code bugs from source contract issues.

### 18.7. Phase G — When Source Is Missing or Batch Is Incomplete

If O12 fails to arrive while 44 arrived-instance rules ran:

1. Independent manifest reports 1/12 missing at cutoff.
2. Product publication gate emits `REJECT_PUBLICATION` per the fixture threshold.
3. Do not fabricate four row-level FAILs for O12.
4. Request producer replay/source investigation with proof.
5. When O12 arrives late, record first arrival and the historical deadline breach.
6. Create a new evaluation/metric generation and re-evaluate affected scope.
7. Consumers apply the new generation; retain the old snapshot for audit.

If business allows partial publication, require a versioned waiver/policy with scope, owner, expiry, residual risk, and downstream awareness—never rewrite `source_coverage=100%`.

### 18.8. Phase H — Verifying Quality After Fixes and Closing the Loop

An incident closes only when:

```text
source evidence verified / correct revision authoritative
expected source population reconciled or explicit waiver
mandatory rule trusted results / no unexpected stale/missing
P/F/U/N/A and applicability correct under current rule version
policy actions re-evaluated and effects idempotently applied
consumer required generations applied and reconciled
original breach/history retained
RCA action owner + recurrence monitor installed
```

This prevents states where "the source was fixed" while the mart still serves an old version, or "policy ACCEPTED" despite missing evaluator results.

### 18.9. Sample Operational Report Covering All Three Layers

```yaml
report:
  service: "DATA_QUALITY"
  tenant: "T1"
  source: "POS_A"
  batch: "B-2026-12-10"
  source_snapshot: "CANONICAL-S1"
  source_manifest: "M1"
  source_manifest_verified: true
  rule_set: "rules-v1"
  policy_version: "dq-order-policy-v1"
  source:
    expected_logical: 12
    arrived_logical: 11
    raw_transport_deliveries: 12
    missing_logical: 1
    extra_delivery: 1
  expected_rule_instances_on_arrived: 44
  illustrative_completed_evaluations:
    P: 33
    F: 6
    U: 1
    N: 4
    distinct_bad_logical_orders: 5
  policy_actions_on_arrived:
    accept: 6
    accept_with_alert: 1
    quarantine: 4
  batch_publication: "REJECT_PUBLICATION"
  evidence_ref: "restricted-fixture-report-not-a-signed-proof"
  status: "SYNTHETIC_ORACLE_NOT_PRODUCTION_RUN"
```

These illustrative numbers are **the oracle for the fixture and expected Java program**, not persisted production executor results. In real systems, emit `trusted_evaluations=44` only after verifying ledger/evidence/versions; otherwise report MISSING/STALE truthfully. Action counts in the report are **simulated decisions**, not proof that outbox/consumer apply succeeded.

## 19. Anti-Patterns: Architectures That Look Simple but Break DQ

### 19.1. Mixing Rules with Actions

| Anti-pattern | Consequence | Fix |
| --- | --- | --- |
| `if(amount<=0) sendToDLQ(order)` inside the rule. | Side effects hinder unit tests/replay; policy changes force editing rule code. | Rule returns FAIL; policy decides QUARANTINE; effect handler writes DLQ. |
| Rule sends an email on each FAIL. | Retries send duplicate emails; loses incident grouping. | Versioned policy + idempotent outbox. |
| Rule calls `System.exit` on a bad record. | One bad row kills the worker and loses other checks. | Emit structured FAIL and isolate the record. |
| Rule mutates amount/customer ID. | Loses source truth/lineage; creates false accuracy. | Owner remediation / approved source correction. |
| Rule calls `Thread.sleep`/retries lookups itself. | Ignores deadlines/concurrency, risks retry storms. | Executor timeouts/backoff/circuit breakers. |
| Rule class reads policy severity from a global mutable variable. | Same rule/snapshot gives non-reproducible results. | Pure rule semantics; separate versioned policy. |
| Rule returns a bare `boolean`. | Loses U/N/A/reason/evidence, corrupts denominators. | Typed `RuleDecision`. |

### 19.2. Mixing Data Defects with Measurement Errors

| Anti-pattern | What Is Wrong | Fix |
| --- | --- | --- |
| `catch(Exception){return FAIL;}` | Network timeout turns into a fake data defect. | Executor error state, no rule result. |
| `catch(Exception){return PASS;}` | Infrastructure outage disguised as clean data. | Hold/retry/alert measurement gap. |
| Java NPE recorded as `INVALID_CUSTOMER`. | Code bug does not prove bad data. | PERMANENT_FAILURE + code owner. |
| Unsealed ref negative lookup → orphan FAIL. | False positives from CDC lag. | Rule U / `REFERENCE_NOT_READY`, snapshot pinning. |
| Rule worker times out yet `COUNT(FAIL)=0` → 100% PASS rate. | Missing results omitted from denominator. | Expected-instance LEFT JOIN results. |
| Stale-version receipt still counted. | Mixes P/F from different rules/snapshots. | Validate source/rule/ref/policy versions. |
| Invalid status makes PAID amount also FAIL. | PAID applicability is unproven. | STATUS FAIL + amount U. |
| Negative non-PAID amount makes PAID amount FAIL. | Rule applied outside its population. | Verified N/A per status contract. |
| Treating N/A and U as PASS. | Missing evidence inflates ratios artificially. | Applicable P/F rate, report U/N separately. |
| Assuming `String.isBlank` matches SQL `BTRIM`. | Unicode/tab semantics can diverge. | Versioned normalization / conformance tests. |

### 19.3. Mixing Deliveries with Business Logical Grain

| Anti-pattern | Consequence | Fix |
| --- | --- | --- |
| Every `delivery_id` creates an accepted order. | O04 replay inflates counts and revenue. | Stable logical key/revision canonicalization. |
| Using `order_id` alone as key. | Collisions across tenants/sources merge wrongly. | Composite tenant/source/batch/event identity. |
| `DISTINCT` across entire row to dedup. | Revision n+1 with changed payload looks like a new order, hiding conflicts. | Source revision guard and approval/provenance. |
| Skipping O12 because no row exists. | Fake 100% source completeness on arrived-only data. | Independent verified expected manifest. |
| Deleting raw retry deliveries to "clean" data. | Loses transport forensic evidence. | Immutable raw ledger, separate canonical current view. |
| Source correction overwrites old results. | Cannot reconstruct historical DQ incidents. | Append revisions, knowledge as-of, re-evaluate. |
| Record failing two rules counted as two bad rows. | Inflated counts, distorted RCA impact. | Distinct bad logical records separate from rule FAIL instances. |

### 19.4. Mixing Policy with Execution

| Anti-pattern | Consequence | Fix |
| --- | --- | --- |
| Policy reruns a rule on FAIL. | Business defects do not vanish on retry. | Retry only technically failed evaluations. |
| Policy rechecks amount with custom logic. | Rule and policy diverge; no single source of truth. | Policy consumes trusted receipts. |
| ACCEPTing on HARD U because no FAIL appeared. | Insufficiently verified data released as trusted. | `HOLD_FOR_EVIDENCE` on hard U. |
| Always quarantining SOFT FAILs. | Every late arrival triggers an unapproved hard block. | Versioned severity map. |
| HARD FAIL hides soft issues and drops traces. | Incomplete RCA and distorted trends. | Retain all rule receipts and secondary observations. |
| Policy uses an old rule version's result. | Can ACCEPT data that fails the current contract. | Expected vs. trusted version reconciliation. |
| Satisfying batch gate by accepting 11 rows. | Missing expected source O12 remains ignored. | Separate batch manifest gate. |
| Unbounded ownerless waivers. | Grants PASS to unverified risk indefinitely. | Scoped approvals, expiry, residual risk, audit. |
| Putting raw payload in quarantine metric labels. | PII leak and cardinality blow-up. | Restricted evidence locators and bounded labels. |

### 19.5. Mixing Retries with Exactly-Once Effects

| Anti-pattern | Consequence | Fix |
| --- | --- | --- |
| Lost ACK → new alert/quarantine per attempt. | Duplicate business effects and incidents. | Scoped idempotency keys + outbox/inbox. |
| `ON CONFLICT DO NOTHING` without payload comparison. | Conflicting decisions silently ignored. | Assert equality or escalate conflict. |
| Old worker commits after new generation. | Stale outcomes overwrite authoritative current state. | Leases/fencing + CAS version guards. |
| Writing decision and publishing event outside one transaction. | Crash between steps drops action events. | Transactional outbox / atomic commit. |
| Trusting network delivery to be exactly-once. | Consumers apply duplicate effects on retries. | Exactly-once effect contract, inbox dedup. |
| Retrying without deadlines/backoff. | Overloads references/DBs and blows windows. | Bounded retries + circuit breakers/holds/escalation. |
| Boosting throughput by skipping result persistence. | No trusted results/coverage; fake publishing. | Measurement contract first, end-to-end benchmarks. |

### 19.6. Contrast Case: Record FAILS While Executor SUCCEEDS

```text
O05 input amount=-20:
  PAID_AMOUNT_POSITIVE -> FAIL
  rule execution        -> SUCCEEDED
  policy               -> QUARANTINE
  executor retry?       -> NO
  source remediation?   -> YES, via source owner
```

Calling the record PASS just because `state=SUCCEEDED` confuses **execution state** with **data outcome**. Conversely, marking the executor as failed because the rule returned FAIL triggers pointless retries. Both columns belong independently in databases and metrics.

### 19.7. Contrast Case: Data Unclear While Executor SUCCEEDS

```text
O11 status=UNKNOWN_CODE:
  STATUS_DOMAIN        -> FAIL
  PAID_AMOUNT_POSITIVE -> INSUFFICIENT_DATA
  both rule calls      -> SUCCEEDED
  policy               -> QUARANTINE (hard status FAIL)
  unknown count        -> 1, still visible
```

Policy can still choose an action even when a dependent rule is `U`, while the metric catalog preserves `U` to reflect missing evidence. Do not invent an extra amount FAIL from an unrecognized status, and do not mark PAID amount N/A when non-PAID status is unproven.

### 19.8. Contrast Case: Rule Failed to Run, No Data Outcome Exists

```text
CUSTOMER_EXISTS:
  reference call -> timeout
  execution      -> RETRYABLE_FAILURE
  decision       -> absent
  result ledger  -> MISSING_RESULT until recovered
  policy         -> HOLD/RETRY
```

This state **differs** from `RuleDecision U`: `U` is **a decision successfully produced by the checker** after observing unready references or insufficient evidence per contract. A timeout before the checker decides means **no trusted outcome exists**.

### 19.9. Contrast Case: Missing Source Is Not a Record FAIL

```text
source M1:
  expected O01..O12
  canonical arrived O01..O11

source manifest completeness -> FAIL (1 missing)
row-level rule results      -> only 11*4 eligible checks
batch publication           -> REJECT_PUBLICATION
```

Fabricating an all-NULL Order O12 and running rules on it would invent customer FAILs, status FAILs, and timeliness Us with zero evidence, distorting incident counts, false-positive rates, and recovery semantics. Missing sources have their own owner and protocol.

## 20. Practice Exercises with Solutions

### Exercise 1 — Split a Java Method into Three Layers

Given pseudocode:

```java
void process(Order o) {
    if (o.amountVnd().signum() <= 0) {
        saveToQuarantine(o);
        emailOwner(o);
    } else {
        saveAccepted(o);
    }
}
```

**Task:** separate rule, executor, and policy; identify flaws in the pseudocode.

**Solution:** Rule `PAID_AMOUNT_POSITIVE` must first verify status/applicability and return P/F/U/N/A with a reason; not every negative amount is FAIL (REFUNDED is N/A). The executor receives the authoritative source revision/context, runs rules, and records execution receipts / expected checks. Policy reads trusted results + severity to QUARANTINE/HOLD/ACCEPT; the effect handler writes quarantine/alerts/accepted with outbox/idempotency. The sample code can NPE if amount is NULL, ignores status, mixes in side effects, and resends duplicate emails on retries.

### Exercise 2 — Why Does SUCCEEDED Not Mean PASS?

O05 is PAID with amount -20; `PaidAmountRule` runs normally and returns FAIL.

**Solution:** `execution_state=SUCCEEDED`, `data_outcome=FAIL`, `policy_action=QUARANTINE`. Do not retry because the bad value is already evidenced and rerunning on identical input will not fix it. Route to the source owner for remediation/correction. Any dashboard counting SUCCEEDED as PASS has a broken measurement definition.

### Exercise 3 — Compute Four Outcomes for the Paid-Only Rule

Among 11 arrived orders: PAID are O01, O02, O03, O04, O05, O09; REFUNDED/CANCELLED/PENDING are O06, O07, O08, O10; O11 has UNKNOWN_CODE.

**Solution:** P=5 (O01, O02, O03, O04, O09), F=1 (O05), N/A=4 (O06, O07, O08, O10), U=1 (O11). PASS rate among confirmed applicable = `5/(5+1) = 83.33%`. Do not compute `5/11`, and do not mark O11 as N/A when non-PAID status is unverified.

### Exercise 4 — Outcomes Across 44 Expected Rule Instances

`CUSTOMER_REQUIRED` P9/F2, `STATUS_DOMAIN` P10/F1, `PAID_AMOUNT_POSITIVE` P5/F1/N4/U1, `ARRIVAL_WITHIN_15M` P9/F2.

**Solution:**

```text
P=9+10+5+9=33
F=2+1+1+2=6
U=1
N=4
P+F+U+N=44 = 11 arrived * 4 rules
```

This is the **outcome oracle** assuming all 44 executions succeed and have verified receipts. Right after seeding expected checks before running, actual trusted=0, MISSING_RESULT=44; never treat the oracle as already-persisted results.

### Exercise 5 — Defective Record Count Differs from Rule FAIL Count

O03 customer FAIL, O05 amount FAIL, O09 late FAIL, O10 customer+late FAIL, O11 status FAIL.

**Solution:** distinct bad logical orders = 5 (O03, O05, O09, O10, O11), total rule FAIL instances = 6. O10 has two FAILs yet is one record. Use a set of composite logical keys with at least one FAIL; retain individual rule violations for RCA.

### Exercise 6 — Invalid Status and Conditional Rules

O11 has status `UNKNOWN_CODE`, amount 120 VND. `STATUS_DOMAIN` succeeds and returns FAIL; `PAID_AMOUNT_POSITIVE` also runs successfully.

**Solution:** the amount rule must return **INSUFFICIENT_DATA/STATUS_UNKNOWN_FOR_PAID_RULE**, neither FAILing on amount 120 nor marking N/A. Policy prioritizes the HARD status FAIL → QUARANTINE, while still reporting paid-only U=1. That yields one confirmed defective record and one dependent rule whose applicability cannot be decided.

### Exercise 7 — Compute Policy Actions

HARD rules: customer/status/paidAmount; SOFT: timeliness. Execution has all 44 trusted results.

**Solution:** QUARANTINE=4 (O03, O05, O10, O11), ACCEPT_WITH_ALERT=1 (O09), ACCEPT=6 (O01, O02, O04, O06, O07, O08), HOLD=0, RETRY=0. Total `4+1+6=11`. O10 still keeps its lateness observation even though its primary action is quarantine; do not double-count the record.

### Exercise 8 — Missing Source Record O12

Verified manifest M1 expects O01..O12; canonical has O01..O11; all 44 rule evaluations on arrived records SUCCEEDED.

**Solution:** source arrival completeness `11/12 ≈ 91.67%`, missing expected key=O12. Measurement coverage on arrived = `44/44 = 100%`. Under the 100% source threshold policy, batch `REJECT_PUBLICATION`. Do not emit 4 row-level FAILs for O12 because no source row exists. The two coverage metrics are separate.

### Exercise 9 — Duplicate Delivery Inflates Amount

O04 (amount 80) is delivered twice, representing one logical business event.

**Solution:** canonical amount sum = 870 VND, raw delivery amount sum = `870+80 = 950 VND`. Raw count = 12 deliveries, canonical = 11 orders, expected = 12 keys; the three numbers are not interchangeable. Keep raw retries in the forensic ledger; the canonicalizer deduplicates by tenant/source/batch/order ID and source revision.

### Exercise 10 — Same Source Key/Revision with Differing Payloads

Two deliveries for O04 revision 1 have amount 80 in one and 180 in the other, sharing the same stable key.

**Solution:** this is a **same-revision payload conflict** (or anomalous source provenance), never resolved by picking "latest arrival" or `MAX(amount)`. The demo canonicalizer rejects it because `existing.equals(o)==false`. Production quarantines evidence, verifies signatures/source authority, and escalates to the producer. If an approved revision 2 exists, handle it via the correction/version-guard protocol rather than merging as a transport duplicate.

### Exercise 11 — Customer Registry Lookup Timeout

Customer C09 has a validly formatted ID. Rule `CUSTOMER_EXISTS` needs a reference snapshot, but the API times out before responding.

**Solution:** executor `RETRYABLE_FAILURE`, `RuleDecision=null`, result inventory has no trusted decision yet; retry within budget. Do not assign FAIL/ORPHAN without evidence. If the verified registry returned a negative lookup for C09, the rule can FAIL; if CDC is unsealed, the rule returns U; the three cases are distinct.

### Exercise 12 — Unsealed Reference Yet Executor Still Runs

The checker runs `CustomerExists`, receives verified metadata that the reference partition is not yet sealed, and encounters no exception.

**Solution:** executor **SUCCEEDED**, data outcome **INSUFFICIENT_DATA/REFERENCE_NOT_READY**. Policy HOLDs if the rule is hard, attaching a recheck trigger for when the snapshot seals. Do not call it MISSING_RESULT because the checker returned a trusted `U` backed by readiness evidence. If the worker crashed before persisting that result, the collection ledger would report MISSING_RESULT.

### Exercise 13 — Worker Missing One Receipt Out of 44 Expected Checks

43 trusted results are persisted; one rule check lacks a result at cutoff.

**Solution:** evaluator coverage `43/44 ≈ 97.73%`; missing=1. Cannot declare measurement-complete even if all 43 results have 0 FAILs. Policy HOLDs/RETRYs mandatory evaluation and alerts operators per deadline. Never backfill missing with FAIL, U, or N/A; those are **quality outcomes**, whereas MISSING is a **collection state**.

### Exercise 14 — Receipt from an Older Version

Expected `rule_set_version=rules-v1, PAID_AMOUNT_POSITIVE ruleVersion=1`; storage contains an older `ruleVersion=0` result for O05.

**Solution:** the result is **STALE_RESULT/VERSION_MISMATCH** relative to expected rule 1 and must not enter PASS/FAIL numerators. Re-evaluate the source snapshot against rule 1 while keeping the old result for audit. A query joining only on order ID and rule ID without `ruleVersion` would falsely report 100% coverage.

### Exercise 15 — Retry After Commit When ACK Is Lost

The worker committed QUARANTINE for O05 and the outbox event, crashed before receiving ACK, and restarted.

**Solution:** the retry uses the same idempotency scope/key; read or no-op insert **after verifying the existing payload matches**, without emitting a new quarantine effect. Outbox/inbox dedup protects consumers downstream. If the same key carries a different action/evidence, raise a conflict or emit a new decision generation per protocol; never use `ON CONFLICT DO NOTHING` to hide conflicting data.

### Exercise 16 — Comparing `String.isBlank()` and PostgreSQL `BTRIM`

Java `isBlank()` and SQL `BTRIM(customer_id)=''` are used for the same required-field rule. A source sends a customer ID containing only tabs or Unicode whitespace.

**Solution:** the two normalizations **must not be assumed equivalent**. PostgreSQL `BTRIM` strips spaces by default, while Java `isBlank()` follows JDK Unicode whitespace; results can diverge on tabs or certain Unicode characters. Establish a normalization contract/version, edge-case fixtures, and conformance tests; never change the Java rule without re-evaluating metrics/rule versions.

### Exercise 17 — Source Correction of O05 Amount

The source owner approves a correction on O05 changing amount -20→+20 at revision 2, with all other fields unchanged.

**Solution:** canonical current amount sum `870→910 VND`, PAID sum `560→600 VND`; paidAmount P5→6, F1→0; distinct bad orders 5→4, rule FAIL instances 6→5; arrived logical count stays 11, missing source O12 stays 1. O05's policy action can change QUARANTINE→ACCEPT in a **new generation** after re-evaluation/retraction and consumer apply; never overwrite the old incident.

### Exercise 18 — What Does a Mandatory SOFT Rule Mean?

The timeliness rule is SOFT (late arrivals can `ACCEPT_WITH_ALERT`) while `mandatory evaluation=true`. A worker times out on timeliness for O09.

**Solution:** SOFT means a **trusted FAIL** does not block using the record. Mandatory means **a trusted result must exist** or its absence must be handled; the timeout leaves the check missing, so HOLD/RETRY evaluation per policy. Do not turn "soft" into permission to ignore missing worker receipts, and never ACCEPT merely because no FAIL appeared.

### Exercise 19 — Identifying What Needs Blocking, Quarantining, or Alerting

A data product has 2 partitions: p0 is complete with 3 hard FAILs; p1 expects 500 keys yet received only 450. The rule evaluator for p1 finished evaluating all 450 arrivals and found 20 soft late FAILs. The business gate requires 100% expected source and zero unresolved hard FAILs.

**Solution:** p0's hard-failing records require QUARANTINE and routing to the source owner. p1's late-only records can `ACCEPT_WITH_ALERT` at row level, but p1 has 50 missing source keys so product-level publication must **REJECT_PUBLICATION/HOLD**. Even if the executor completed all 450 arrived rows, that does not prove the expected 500 are present. Never disable the source gate to ship the remaining 450 rows as a complete product.

### Exercise 20 — Designing a Production Three-Layer Java DATA_QUALITY Engine

A system has hundreds of sources, PostgreSQL, Java 17, Kafka at-least-once, CDC references, batch/stream, source corrections, and six-dimension reporting. Propose the design and acceptance criteria.

**Solution in execution order:**

1. **Rule catalog:** rule ID/version/dimension, target grain, applicability, thresholds/units, reason codes, and owners.
2. **Immutable inputs:** stable tenant/source/batch/event/revision, source/ref snapshot IDs, as-of cutoffs, and evidence digests.
3. **Source inventory:** verified expected key/window manifests and a separate expected rule-instance catalog.
4. **Canonical layer:** raw attempts audit, replay dedup, same-revision conflicts, authoritative source correction protocol.
5. **Pure rule functions:** P/F/U/verified N/A; free of side effects, retries, or source writes.
6. **Executor orchestration:** attempt IDs, error classification, bounded concurrency/backoff, snapshot pinning, fencing, and idempotent receipts.
7. **Result ledger:** trusted outcomes only when execution SUCCEEDED and context/versions match; MISSING/STALE/conflict detected at reconciliation.
8. **Policy layer:** versioned HARD/SOFT/gates, precedence, record/partition/batch scopes, waiver approvals/expiry.
9. **Effect handler:** atomic decision+outbox, quarantine/alerts, inbox dedup, and exactly-once **effects**.
10. **Six dimensions:** completeness/validity/timeliness plus independent accuracy/consistency/uniqueness evidence.
11. **Metrics:** P/F/U/N/A/M, unique bad logical records, rule FAIL instances, source expected/arrived, no empty-denominator PASS.
12. **Batch/stream:** source manifests + event-time/first arrival, watermarks/late corrections, retractions, and revisioned snapshots.
13. **Conformance tests:** Java/SQL fixture parity, NULL/Unicode/unknown status/amount boundaries, dependency outages, missing results, replays, and corrections.
14. **Operations:** independent heartbeats, owner-driven remediation, end-to-end consumer applied proof, SLOs, privacy, RCA, and canary/rollback.

**Core principle:** Rules state **what the data proves**, the executor states **how far measurement ran and what evidence exists**, and policy states **what actions are permitted**. Keeping these three questions independent makes DATA_QUALITY testable, scalable, recoverable, and explainable without corrupting data outcomes via technical faults.

## 21. Implementation Checklist and Seven Key Principles

### 21.1. Input Contracts and Rules

- [ ] Define tenant/source/batch/window/business event grain and source revisions.
- [ ] Separate raw delivery IDs from logical event/effect keys.
- [ ] Maintain verified expected source manifests/keyspaces independently of arrived records.
- [ ] Pin source snapshots/as-of cutoffs, schema/versions, producer epochs, and correction policies.
- [ ] Rule catalog defines unique rule ID/version, dimension, owner, applicability, and target population.
- [ ] Rules specify required/optional/conditional fields per the business contract.
- [ ] Rule outputs emit typed P/F/U/N/A, `reasonCode`, `evidenceRef`, and version.
- [ ] Use N/A only with verified applicability exclusions, never as a default for missing references.
- [ ] Emit U when references/as-of/conditions lack sufficient evidence.
- [ ] Rules never retry, commit, quarantine, send alerts, or mutate sources.
- [ ] Monetary rules use `BigDecimal`/currency-unit semantics, never `double`.
- [ ] SQL/Java normalization policies are versioned and tested for NULL/blank/Unicode conformance.
- [ ] Do not use required-field validity to claim independent financial accuracy.
- [ ] Referential/accuracy rules pin verified reference/truth snapshots at the right as-of time.
- [ ] Completely missing source events do not get fabricated as fake row data FAILs.

### 21.2. Executor, Attempts, and Result Sets

- [ ] Executor uses an expected-rule-instance inventory derived from catalog + canonical source scope.
- [ ] Separate mandatory measurement coverage from HARD business quality gates.
- [ ] Each rule instance has a stable evaluation key carrying full source/rule/ref/version context.
- [ ] Execution state SUCCEEDED is distinct from data outcome PASS.
- [ ] Retryable/transient failures are never written as data FAIL or PASS.
- [ ] Permanent code/config failures carry error class/owner and never retry indefinitely.
- [ ] Parser/schema errors are classified by provenance: data defect vs. execution error.
- [ ] Rules returning null or throwing exceptions record execution errors, never PASS.
- [ ] Retries enforce deadlines, budgets, jitter, backoff, and circuit breakers.
- [ ] Executor enforces bounded concurrency, queue backpressure, and resource limits.
- [ ] Worker tasks use claims/leases/fencing to prevent stale commits after failover.
- [ ] Result receipts store run/attempt IDs, source/rule/ref versions, and evidence.
- [ ] Trusted results count only when matching expected checks and all versions align.
- [ ] Expected-vs-actual reconciliation detects `MISSING_RESULT` if a worker writes nothing.
- [ ] `STALE_RESULT` and `DUPLICATE_CONFLICT` have dedicated statuses rather than merging into outcomes.
- [ ] Each logical evaluation has at most one authoritative trusted result per generation.
- [ ] Never turn 0 actual FAILs from a dead collector into 100% data quality PASS.

### 21.3. Policy, Side Effects, and Product Quality

- [ ] Policies have ID/version and owner-approved HARD/SOFT, thresholds, and gating.
- [ ] Policy consumes only trusted outcomes without rewriting rule semantics.
- [ ] Hard FAIL → quarantine per policy; hard U → hold when no hard FAIL exists.
- [ ] Soft FAIL → alert/accept only when policy permits.
- [ ] Soft U is never silently ignored if measurement is mandatory.
- [ ] Missing/STALE mandatory results leave the run incomplete, triggering retry/hold/escalation.
- [ ] Primary actions and secondary rule observations are stored separately.
- [ ] Record-level actions never substitute for batch source completeness gates.
- [ ] Source manifest completeness tracks numerator/denominator/cutoff and quality outcome.
- [ ] Waivers/overrides specify scope, owner, approval, expiry, and residual risk.
- [ ] Quarantine retains source evidence, issue owner/retention/rechecks without deleting raw inputs.
- [ ] Policy decision + outbox commit atomically and idempotently.
- [ ] `ON CONFLICT DO NOTHING` is paired with identical-payload verification, never masking conflicts.
- [ ] Consumer inbox/dedup and applied-generation proof prevent duplicate business effects.
- [ ] Never promise exactly-once network delivery; enforce exactly-once effects.
- [ ] Historical source/data/measurement failures and corrected revisions remain auditable.
- [ ] Policy never emits ACCEPT if the accepted set relies on missing sources or missing mandatory results.

### 21.4. Metrics, Monitoring, and Governance

- [ ] Report P/F/U/N/A/MISSING/STALE and rule dimensions/grains separately.
- [ ] Conditional pass share uses `P/(P+F)` over applicable trusted results.
- [ ] Zero denominator or unknown source/ref → `NOT_ESTIMABLE`/U, never 100%.
- [ ] Count distinct bad logical records separately from rule FAIL instances.
- [ ] Raw delivery sums/counts differ from canonical business effects and source expected counts.
- [ ] Separate counts of rule attempts, successful executions, and trusted persisted results.
- [ ] Source completeness and evaluator coverage use two independent denominators.
- [ ] DQ scores declare `NOT_MEASURED` dimensions and missing external truth rather than faking verification.
- [ ] Independent monitors detect completely missing expected windows/metric runs/receipts.
- [ ] Source/ref U and missing results track age, owner, and recheck deadlines.
- [ ] Dashboards never use event/customer IDs or raw PII as high-cardinality labels.
- [ ] Evidence/provenance enforces ACLs, retention, lineage, and approved audit access.
- [ ] Source corrections re-evaluate impacted rules, metric revisions, and consumer effects.
- [ ] Never erase historical lateness or source-missing SLA breaches during backfills.
- [ ] Maintain root-cause reviews and regression tests from confirmed incidents.

### 21.5. Testing, Performance, and Rollout

- [ ] Unit tests cover each rule's P/F/U/N/A, applicability, NULL/blank, and boundaries.
- [ ] Executor tests cover success/transient/permanent/null-result/missing/stale cases.
- [ ] Policy tests cover HARD/SOFT precedence and mixed failures.
- [ ] SQL–Java conformance runs on identical fixture/source/catalog versions.
- [ ] Expected source key sets verify both missing and unexpected keys, not just count totals.
- [ ] Replay tests for O04 and source corrections n+1 never create new logical orders.
- [ ] Exact assertions check 12 expected / 11 arrived / 12 raw / 44 rule instances.
- [ ] Exact assertions check P33/F6/U1/N4, 5 bad orders, 6 failures, and actions 6/1/4.
- [ ] Retries after committed result/outbox/consumer ACK loss never duplicate effects.
- [ ] Two receipts with identical keys and differing payloads raise conflict rather than last-writer-wins.
- [ ] Test fully missing source partitions and zero-result evaluator scenarios.
- [ ] Measure p50/p95/p99, CPU/heap/GC, queue/reference QPS, and temp/memory under load.
- [ ] Scale benchmarks never drop hard rules, U/MISSING, or source coverage just to run faster.
- [ ] Maintain canary/shadow runs, source/consumer reconciliation, and rollback/reopen plans.
- [ ] Close incidents only when source, measurement, policy, and consumer evidence are complete.

### 21.6. Seven Final Principles

1. **A rule is check truth, not an action.** It establishes applicability and returns PASS/FAIL/U/N/A with a reason, without quarantining, emailing, or retrying.
2. **An executor can succeed when finding bad data.** `SUCCEEDED + FAIL` is normal; `RETRYABLE_FAILURE + no outcome` is a technical error, never a data FAIL.
3. **Policy decides based on approved impact levels.** HARD/SOFT, action precedence, waivers, and publication gates must be versioned and owned.
4. **Missing sources or unexecuted rules have no outcome rows.** Independent expected manifests and expected rule-instance inventories expose missing O12 and `MISSING_RESULT` even when actual tables are empty.
5. **One delivery does not equal one business event, and one FAIL does not equal one new bad row.** Preserve composite keys, revisions, deduplication, unique bad records, and failure-instance metrics.
6. **Retries, corrections, and side effects require idempotency and audit.** Atomic decisions/outbox/inbox, source revision guards, metric generations, and consumer checkpoints prevent duplicate impacts or erased history.
7. For **DATA_QUALITY**, separating the three layers lets you implement and monitor **completeness, validity, accuracy, consistency, uniqueness, and timeliness** simultaneously in Java/SQL in a testable, explainable, and recoverable way. **A "completed" pipeline is trustworthy only when data, measurements, and actions are all reconciled against the right scope, versions, and evidence.**
