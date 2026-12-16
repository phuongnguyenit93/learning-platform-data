# Designing Check Result Models and Evaluation Contexts

A data quality control system detects that **two orders are missing from the source**, **one record is missing a customer ID**, **one record is missing an amount**, **one required email is absent**, and **two events share the same transaction key**. The job succeeds, every received row has an evaluation result, and five valid records are moved to the fact table. A dashboard that only stores `success=true` can easily show green, even though the source is incomplete and critical errors still exist.

The root cause is collapsing **program execution success**, **check outcome**, **record-level decision**, and **permission to use the data product** into a single boolean variable. For a reliable **DATA_QUALITY** pipeline, we must design a **check result model** and an **evaluation context** with sufficiently rich semantics before deploying more rules.

The lesson **"Designing Check Result Models and Evaluation Contexts"** belongs to the **Implementation with Java** chapter. The **DATA_QUALITY** module evaluates quality across **completeness, validity, accuracy, consistency, uniqueness, and timeliness**, rather than checking format alone. Learners practice data profiling, rules and metrics, anomaly detection, error/quarantine records, and pipeline monitoring with SQL and Java. This lesson provides a **Java 17+ design using records, enums, immutable types, stratified results, and versioned contexts**, along with fixtures, reconciliation checks, and exercises with solutions.

> **Design principle:** A result is only auditable when it answers **what was checked, on which population, as of which timestamp, with which rule and reference versions, what value was observed, whether sufficient evidence was available, what outcome the rule produced, and who is allowed to use the data after that decision**. A `PASS` on one check does not mean `READY` for the entire data product.

In this lesson, data and thresholds are invented **for illustration only**. Evidence URIs such as `restricted://demo/...` and hashes such as `sha256:DEMO-...` are placeholder labels, not verifiable files or SHA-256 digests. The Java code runs standalone on Java 17 and does not read production data or publish real datasets.

## 1. Learning Objectives

After this lesson, you can:

1. Explain the differences among **execution status, rule outcome, measurement status, record disposition, aggregate metrics, and data product readiness**.
2. Design an `EvaluationContext` containing source snapshot, tenant/source, window, cutoff, as-of, population, manifest, versions, consumer, and provenance.
3. Design `RuleSpec` and `CheckResult` with immutable IDs, dimension, severity, outcome, reason code, timestamp, and evidence reference.
4. Clearly distinguish `PASS`, `WARN`, `FAIL`, `UNKNOWN`, `NOT_APPLICABLE`, and `ERROR`, and avoid confusing `UNKNOWN` with passing data.
5. Distinguish `MeasurementStatus.FINAL` from `Outcome.PASS`, as well as `MISSING_MEASUREMENT` from a zero failure count.
6. Organize **per-field/per-event**, **per-partition**, and **per-dataset/consumer** check results without arbitrarily changing grain.
7. Design handling for `NULL`, conditionally required fields, exceptions, unready references, and late-arriving source data.
8. Correctly compute numerators/denominators, violation counts, unique failed events, and unmeasurable states.
9. Use Java 17 to evaluate 10 received events out of 12 expected events; produce **40 rule results, 5 accepted, 5 quarantined**.
10. Verify **manifest→raw→decision→accepted fact** and avoid treating accepted-only parity as proof of full source completeness.
11. Design idempotency, immutable evidence, rule/version evolution, serialization, access control, replay, and error states.
12. Build a test matrix and rollout runbook for an extensible, monitorable, and auditable rule engine.

## 2. Problems with a Boolean-Only Result Model

A common implementation looks like this:

```java
boolean valid = email != null
             && amount != null
             && amount > 0;
```

It has at least six problems:

- It does not know **whether email is required for this event type**.
- It does not distinguish **SQL NULL email** from an empty string, whitespace, an absent JSON key, or unextracted data.
- If `amount` is a nullable `Long`, unboxing can cause a `NullPointerException`.
- There is no **rule ID/version**, so a logic change makes metrics across days incomparable.
- There is no **population, expected manifest, or as-of**, so it only checks seen records and can miss unarrived source events.
- There is no **reason, evidence, severity, or consumer contract**, so it cannot rationally decide whether publication is allowed.

Similarly, a DTO:

```java
record CheckResult(boolean success, String message) {}
```

cannot express **non-applicable rule**, **pending dependency**, **job exception**, **measurement not yet final**, **non-blocking warning**, or **missing evidence**.

### 2.1. Results Must Reflect Multiple Dimensions

| Question | Concept to Model |
|---|---|
| Did the job finish running? | `ExecutionStatus` |
| What did the check observe? | `Observation` / metric |
| Does the check apply to this row? | `Applicability` |
| Did the rule pass or violate? | `RuleOutcome` |
| Is the evidence sufficient to trust? | `MeasurementStatus` and provenance |
| Is the error severe? | `Severity` / policy |
| Where does the record go? | `RowDisposition` |
| Is the source data complete for the full window? | `SourceCompletenessGate` |
| Does the fact table match the accepted set? | `ParityResult` |
| Which consumers may use the data product? | `ConsumerReadiness` |
| What needs fixing and who owns it? | `ReasonCode`, evidence, and ownership |

No single `success` attribute can replace all of this information.

## 3. Result Layer Architecture

```text
     EvaluationContext (immutable, version-pinned)
     ┌─────────────────────────────────────────┐
     │ source snapshot / manifest / as-of      │
     │ tenant / source / consumer / window      │
     │ rule set / reference / schema versions  │
     └──────────────────┬──────────────────────┘
                        │
             RuleSpec + Input Subjects
                        │
             Evaluation / Profiling
                        │
      ┌─────────────────┴─────────────────┐
      │                                   │
 PER-EVENT CheckResult               AGGREGATE Metric
 outcome, reason, severity           numerator/denominator
 applicability, evidence             unknown/NA, status
      │                                   │
      └───────────────┬───────────────────┘
                      │
            RowDisposition per key
           ACCEPTED / QUARANTINED /
                 PENDING
                      │
         Source manifest completeness
         + accepted→fact exact parity
         + timeliness + hard gates
                      │
          Consumer-specific readiness
          READY / READY_WITH_LIMITATIONS
                / BLOCK / UNKNOWN
                      │
            Immutable audit and alert
```

**Do not swap responsibilities:**

- `CheckResult` does not on its own decide whether a consumer may publish.
- `RowDisposition` does not prove that expected source events have arrived.
- `MetricRollup` does not replace per-event evidence needed to fix defects.
- `ExecutionStatus.SUCCESS` does not mean `RuleOutcome.PASS`.
- `ConsumerReadiness.READY_WITH_LIMITATIONS` does not allow bypassing hard privacy or financial integrity gates.

## 4. What Must an Evaluation Context Answer?

A context is the **fixed set of assumptions for a single check run**. It does not merely contain `LocalDate.now()` or thresholds from environment variables.

| Group | Fields That Should Exist | Why |
|---|---|---|
| Run identity | `runId`, idempotency key | Traceability and duplicate-write prevention |
| Data identity | `datasetId`, `sourceSnapshotId` | Avoid comparing results from two different source snapshots |
| Namespace | `tenantId`, `sourceSystem` | Avoid confusing event IDs across tenants/sources |
| Business population | grain, entity kind, cohort, partitions | Correct denominator and keys |
| Time | event window, source cutoff, evaluatedAt/asOf | Evaluate on-time vs. eventual |
| Source expected | manifest ID, closed/verified, expected keys/counts | Detect missing source records |
| Contract | consumer, purpose, policy version | Purpose-specific readiness |
| Semantics | rule set, schema, normalization version | Accurate comparison and replay |
| Reference | reference snapshot/version/effective time | Check accuracy/referential validity |
| Runtime | evaluator build/code digest | Reproducibility |
| Privacy | evidence policy/classification | Prevent PII leakage in results |
| Ownership | rule/data/consumer owners | Incident routing |

### 4.1. `runId` and `sourceSnapshotId` Are Not the Same

- `runId` identifies **the execution/evaluation run**: reruns can create new runs.
- `sourceSnapshotId` identifies **the input data snapshot**: multiple runs can read the same snapshot.
- `ruleSetVersion` identifies **the check semantics**: on the same snapshot, different rules can produce different results.
- `consumerPolicyVersion` identifies **how results map to readiness**: the same results can give Finance `BLOCK` while Ops gets a limited preview.

Do not rely solely on a timestamp as the unique identifier if multiple workers or reruns can occur at the same instant.

### 4.2. The Context Should Be Immutable

```java
record EvaluationContext(
    String runId,
    String sourceSnapshotId,
    String tenantId,
    String sourceSystem,
    String consumer,
    Instant windowStart,
    Instant windowEnd,
    Instant sourceCutoff,
    Instant evaluatedAt,
    String ruleSetVersion,
    String schemaVersion,
    String normalizationVersion,
    String referenceSnapshotId
) {}
```

This is a **sketch**; the full Java section below adds manifest, invariant checks, and operations. The idea is to **pass the context as a value object**, not read global mutable variables mid-processing.

If one worker uses reference v1 while another uses v2 and both write under the same `runId`, the final metric has no single consistent meaning. You must **pin** versions and reject mixed runs.

## 5. Source Manifest and Population Are Part of the Context

A system receiving 10 events cannot know on its own that 2 events from the source have not arrived if it only inspects the rows already present. Therefore `EvaluationContext` must reference an **independently verified source manifest**.

Fixture:

```text
expected source unique events   = 12
manifest partitions:
    P0 expected 6
    P1 expected 6

received unique source events   = 10
observed partitions:
    P0 observed 6
    P1 observed 4

source completeness             = 10 / 12
                                ≈ 83.3333%
source gap                      = 2 (count only)
```

**Do not set `expected=observed` just to avoid FAIL.** The manifest needs source owner, generation ID, signature/hash or provenance, expected cycle, and closed/verified flags. If the manifest is not yet verified, source completeness quality is **UNKNOWN**, not PASS.

### 5.1. Do Not Fabricate Event IDs for Missing Items

If the manifest only states P1 expected 6, observed 4, we know **two unique events are missing by count**, **not their event IDs or amounts**. Per-event `CheckResult` entries can only be created for events that actually have identity and evidence.

This is why an **aggregate source result** is needed independently of **per-row validation results**.

## 6. Distinguishing Six Quality Dimensions in RuleSpec

| Dimension | Example Rule | Required Denominator / Evidence |
|---|---|---|
| **Completeness** | Source expected vs. observed; customer required | Manifest or observed scope, without mixing |
| **Validity** | SALE amount must be >0; valid domain/status | Business event type, domain version |
| **Accuracy** | Amount matches verified ledger | Authoritative reference/fact snapshot |
| **Consistency** | Currency, unit, status across two systems | Schema/semantic mapping version |
| **Uniqueness** | One sale confirmation per business order key | Business grain, event ID, version/correction |
| **Timeliness** | Source delivered before cutoff; event freshness | Source schedule, cutoff, event/received time |

**Do not index metrics by rule name alone.** For example, `customer_required` belongs to completeness at observed-event scope, whereas `source_receipt` is also completeness but its denominator is the verified expected population. Both can use `Dimension.COMPLETENESS` while still requiring separate **metric definitions**.

### 6.1. What Should RuleSpec Contain?

```text
rule_id / rule_version
dimension / severity
description / owner
applicability predicate version
population and business grain
required fields / normalization contract
accepted condition / unknown strategy
threshold or comparison method (if aggregate)
evidence and privacy policy
effective_from/effective_to
dependency versions
```

For example, "email is required if status=FULFILLED" must record the **status dependency**. If status is missing, it must not return `NOT_APPLICABLE` as if it had verified that status is not FULFILLED.

## 7. RuleOutcome: Not Just PASS/FAIL

Proposed enum:

| Outcome | Meaning | Proves the Rule Passed? |
|---|---|---|
| `PASS` | Sufficient evidence to conclude the condition is met | **Yes**, for the exact scope |
| `WARN` | Anomaly present below blocking threshold, or defined warning level | Not equivalent to PASS |
| `FAIL` | Evidence of rule violation | No |
| `UNKNOWN` | Cannot conclude due to undetermined dependency/semantics | No |
| `NOT_APPLICABLE` | Rule is proven not applicable to the subject | Not PASS; excluded from applicable denominator |
| `ERROR` | Evaluator/connector/parsing did not complete reliably | No |

**Two different sources of UNKNOWN:**

1. **Data-dependent UNKNOWN:** for example, status is NULL so whether email must be checked is undetermined; evaluation can complete and record `MeasurementStatus.FINAL` for the UNKNOWN observation.
2. **Measurement-dependent UNKNOWN:** collector did not run, query timed out, reference failed to load; **there is no reliable observation**, typically `MISSING_MEASUREMENT` or `ERROR`.

Therefore, a separate measurement status enum is needed rather than forcing every situation into a single Outcome.

### 7.1. NOT_APPLICABLE Must Be Proven

E001 has `status='SUBMITTED'`, email NULL. The rule "email required if FULFILLED" is `NOT_APPLICABLE` because status was verified to be valid and **not FULFILLED**. A row with `status=NULL` must not return N/A under the same logic; it must first surface `UNKNOWN_DEPENDENCY_STATUS` or `MISSING_STATUS`.

### 7.2. WARN Differs from FAIL

For example, a rule monitoring merchant distribution that reports **drift p-value/PSI exceeding a warning threshold** but below a hard threshold can emit `WARN`. However, **missing required email**, **incorrect settlement amount**, **privacy leak**, or **duplicate critical business key** are typically blocking `FAIL`s by policy. Do not alter `Severity` by downgrading labels from FAIL to WARN just to legitimize bad data.

## 8. MeasurementStatus Is Independent of Outcome

Proposed statuses:

```text
FINAL
PROVISIONAL
MISSING_MEASUREMENT
UNTRUSTED_EVIDENCE
```

| MeasurementStatus | Semantics | Common Consequence |
|---|---|---|
| `FINAL` | Measurement finalized within as-of/snapshot with complete evidence | Eligible for PASS/FAIL/UNKNOWN |
| `PROVISIONAL` | Waiting on watermark/finality/dependency | Does not substitute for final hard gate |
| `MISSING_MEASUREMENT` | Run/collector expected but no result exists | Do not report 0 failures |
| `UNTRUSTED_EVIDENCE` | Manifest, reference, digest, or scope cannot be verified | UNKNOWN/BLOCK based on risk |

Example of two completely different results:

```text
rule outcome      = FAIL
measurement       = FINAL
reason            = MISSING_CUSTOMER
→ Reliably evaluated and found defective data.

rule outcome      = UNKNOWN
measurement       = MISSING_MEASUREMENT
reason            = COLLECTOR_NOT_RUN
→ Neither presence nor absence of defects has been proven.
```

**A run can have FINAL measurements while quality results are FAIL.** "Check completed" does not mean "data passed."

### 8.1. Do Not Allow PASS When Evidence Is Untrusted

A good invariant in the model constructor:

```java
if (outcome == Outcome.PASS
        && measurementStatus != MeasurementStatus.FINAL) {
    throw new IllegalArgumentException(
        "PASS requires FINAL evidence"
    );
}
```

Depending on the real-time model, there may be `PROVISIONAL_PASS` or a separate provisional result type, but **never call it a final PASS** in consumer hard gates.

## 9. Severity Is Policy, Not Outcome

`Severity.BLOCKING` means a rule violation can block; `Severity.ADVISORY` is a contractual warning. Yet Severity does not change the outcome:

```text
Blocking rule + PASS    → rule passed
Blocking rule + FAIL    → requires quarantine/BLOCK
Blocking rule + UNKNOWN → insufficient evidence; usually PENDING/BLOCK
Advisory rule + WARN    → alert/triage; consumer policy decides
Advisory rule + ERROR   → does not auto-PASS; log operationally
```

Do not hardcode `"BLOCK"` as the sole result of each field and infer the whole consumer from it. Some consumers are allowed an **accepted-only preview** under a time-bounded waiver, while Finance full settlement remains `BLOCK`.

### 9.1. Severity by Context/Version

The same completeness measurement can have different thresholds:

- `Finance v2` requires 100% source, exact amount, zero duplicate critical events.
- `Ops preview v1` may view an accepted subset with a disclaimer and approved scope.
- `Analytics exploratory` may accept approximate distribution metrics with confidence bounds.

**Do not alter the measured value** to suit a consumer. Keep observations independent, then apply a versioned **consumer-specific gate**.

## 10. Result Grains: Field, Event, Partition, Dataset, and Consumer

| Level | Subject ID | Example |
|---|---|---|
| Field | `snapshot,source,event_id,field_path` | E003 missing customer |
| Event | `snapshot,tenant,source,event_id` | E007 duplicated business key |
| Partition | `snapshot,source,part_id` | P1 received 4/6 events |
| Dataset/window | `snapshot,window,cohort` | Source receipt 10/12 |
| Rule/metric | `rule_id,version,population` | Email completeness 2/3 |
| Consumer/data product | `consumer,policy_version,publication_revision` | Finance BLOCK |

**Do not cram everything into a single table with only `event_id,passed`**: a source gap has no event ID; distribution drift is an aggregate metric; accepted→fact parity can span two datasets.

### 10.1. SubjectKey

You can use a sealed interface for multiple subject kinds:

```java
sealed interface SubjectKey
    permits EventSubject, PartitionSubject, DatasetSubject {}

record EventSubject(
    String snapshotId,
    String tenantId,
    String sourceSystem,
    String eventId
) implements SubjectKey {}

record PartitionSubject(
    String snapshotId, String partId
) implements SubjectKey {}

record DatasetSubject(
    String snapshotId, String windowId
) implements SubjectKey {}
```

Java 17 supports `sealed` and `record`. When using polymorphic serialization, you must **define an explicit discriminator/schema version**, rather than relying arbitrarily on Java class names in JSON.

## 11. The Denominator Matters More Than a Pretty Ratio

A trustworthy `MetricRollup` needs at least:

```text
metric_id and metric_definition_version
subject population and business grain
applicable_count
pass_count
warn_count
fail_count
unknown_count
error_count
not_applicable_count
denominator status
source/reference/rule versions
finality and evidence ref
```

In the fixture, email is only required when FULFILLED:

```text
observed source events = 10
FULFILLED events       = 3
known applicable       = 3
email PASS             = 2
email FAIL             = 1
email NOT_APPLICABLE   = 7
email completeness     = 2 / 3 ≈ 66.6667%
```

**Do not divide 2/10**, because the seven SUBMITTED events are not in the population of the email-required rule. At the same time, **do not omit UNKNOWN events** without reporting `unknown_count`; when status is NULL, the applicable denominator itself may be unknown.

### 11.1. Four Distinct Count Types

- **`violation_occurrences`:** count of violating (event, rule) pairs.
- **`failed_unique_events`:** count of distinct event IDs with at least one blocking failure.
- **`failed_business_entities`:** count of affected business keys.
- **`missing_source_events`:** gap between manifest and observed key population.

These counts cannot be summed arbitrarily because **their scopes differ** and they may overlap.

### 11.2. Do Not Auto-Report "100%" When Denominator = 0

If there are no FULFILLED events, `pass/(pass+fail)` has denominator 0. Return `NO_APPLICABLE_POPULATION` with an **undefined** numeric ratio per contract, rather than defaulting to 100% or 0%. If a manifest has verified expected 0 / observed 0, that can be `EMPTY_VALID` at the source layer; the two situations are not identical.

## 12. EvidenceRef: Sufficient Traceability Without Leakage

A result should reference evidence rather than embedding every payload:

```json
{
  "evidence_ref": "restricted://demo/dq-run-W0-v1/E003",
  "digest": "sha256:DEMO-E003",
  "source_snapshot_id": "snap-W0-v1",
  "rule_id": "required.customer",
  "rule_version": "v1",
  "reason_code": "MISSING_CUSTOMER"
}
```

This is **illustrative JSON**. The URI does not exist; the digest is a demo label. Production systems must use **real hashes** and an evidence repository with ACLs, retention, and lineage. Never write `contact_email`, personal IDs, or raw payment details into public logs just to explain a failure.

### 12.1. Evidence Tiers

1. **Summary:** reason code, counts, and scope; generally safer for dashboards.
2. **Event-scoped metadata:** opaque event key/ref, rule version, hash, source manifest.
3. **Restricted raw snapshot:** actual payload, permitted reviewers, and retention expiry.
4. **Decision/approval:** who authorized an exception, when it expires, which consumers may use it.
5. **Replay chain:** original run → correction → re-evaluation → revised publication.

If you cut storage costs by deleting all event-level evidence, a metric saying "10 defective events" may have no way to recover which events need fixing.

## 13. Result Idempotency and Identity

A **logical result identity** can include:

```text
tenant_id
source_system
source_snapshot_id
run_id
subject_kind + subject_key
rule_id + rule_version
reference/normalization version
measurement revision
```

There are at least two scenarios:

- **Same identity + same content digest:** retrying the result write can be a no-op / idempotent.
- **Same identity + different content digest:** **must not silently overwrite**; detect `RESULT_ID_CONFLICT` or create an approved new revision.

`runId` should identify an immutable evaluation run, but **does not replace sourceSnapshot/ruleVersion** if you need to know whether two runs are comparable.

### 13.1. Avoid Under-Keying

`(event_id,rule_id)` is insufficient if the same ID appears across multiple tenants, sources, or snapshots. `(run_id,event_id,rule_id)` also does not prove the run was bound to the right policy/reference. The storage schema design must pin the context or foreign-key to an **immutable context manifest**.

## 14. Immutability: A Record Alone Is Not Enough If It Holds Mutable Collections

A Java `record` keeps fields final, but does not automatically lock elements of a passed-in `List` or `Map`:

```java
record UnsafeManifest(Map<String, Integer> expected) {}

Map<String, Integer> source = new HashMap<>();
source.put("P0", 6);
UnsafeManifest unsafe = new UnsafeManifest(source);
source.put("P0", 999);
// unsafe.expected() can now see 999!
```

Solution:

```java
record Manifest(Map<String, Integer> expected) {
    public Manifest {
        expected = Map.copyOf(expected);
    }
}
```

`Map.copyOf` creates a snapshot **of the entries**, though it does not deep-copy mutable value objects. In this example both `String` keys and `Integer` values are immutable. For nested payload structures, immutable DTOs or proper deep copies are required.

### 14.1. Constructors Must Validate Invariants

For example:

- `windowStart < windowEnd`;
- `sourceCutoff ≥ windowEnd` per the fixture's source policy;
- `evaluatedAt ≥ sourceCutoff` if running a final daily snapshot;
- `expected counts ≥0` and manifest reference non-empty;
- `ruleId`, `snapshotId`, `runId` non-null and non-blank;
- `PASS` never paired with `MISSING_MEASUREMENT`;
- `FAIL/UNKNOWN/ERROR` must have a `reasonCode`;
- accepted decisions contain no blocking failures or unknown required checks;
- `READY` state never paired with a missing source manifest or hard-failed rules.

**Do not force every context to be final:** real-time provisional runs need their own model or must explicitly allow `PROVISIONAL` with clear policy, rather than faking finality for convenience.

## 15. End-to-End Illustrative Fixture

Assumed data:

```text
source_snapshot = snap-W0-v1
run_id          = dq-run-W0-v1
tenant/source   = T1 / ORDER_API
window          = [2026-12-10T10:00:00Z,
                   2026-12-10T10:10:00Z)
cutoff          = 2026-12-10T10:16:00Z
evaluated_at    = 2026-12-10T10:18:00Z

manifest:
  P0 expected 6
  P1 expected 6
  CLOSED, VERIFIED
observed:
  P0 event IDs E001...E006 (6)
  P1 event IDs E007...E010 (4)
  total unique observed 10
```

### 15.1. Ten Received Events

| Event | Part | Status | Customer | Email | Amount VND minor | Business key |
|---|---|---|---|---|---:|---|
| E001 | P0 | SUBMITTED | C001 | NULL | 1.000 | O001 |
| E002 | P0 | FULFILLED | C002 | a@example.test | 2.000 | O002 |
| E003 | P0 | SUBMITTED | **'   '** | NULL | 3.000 | O003 |
| E004 | P0 | FULFILLED | C004 | **NULL** | 4.000 | O004 |
| E005 | P0 | SUBMITTED | C005 | NULL | **NULL** | O005 |
| E006 | P0 | SUBMITTED | C006 | NULL | 6.000 | O006 |
| E007 | P1 | SUBMITTED | C007 | NULL | 7.000 | **O007** |
| E008 | P1 | FULFILLED | C008 | c@example.test | 8.000 | O008 |
| E009 | P1 | SUBMITTED | C009 | NULL | 9.000 | **O007** |
| E010 | P1 | SUBMITTED | C010 | NULL | 10.000 | O010 |

All are `SALE_CONFIRMED`, `currency_code='VND'`. For a SALE_CONFIRMED event, amount must be non-null and positive; customer must be nonblank; email is required only if status is `FULFILLED`; each `tenant+source+orderId+eventKind` must have exactly one distinct event ID.

### 15.2. Definitions of the Four Per-Event Rules

| Rule ID | PASS Condition | FAIL | NOT_APPLICABLE/UNKNOWN |
|---|---|---|---|
| `required.customer` | customer nonblank after normalization | E003 | Every event in scope |
| `validity.sale_amount` | amount != NULL and >0 | E005 | Unsupported kind → UNKNOWN |
| `required.fulfilled_email` | status=FULFILLED and email nonblank | E004 | 7 SUBMITTED → N/A; other/null status → UNKNOWN |
| `unique.business_confirmation` | business key unique | E007,E009 | missing key/unknown kind → FAIL/UNKNOWN |

### 15.3. Predictions Before Running Java

```text
source receipt = 10/12 = 83.3333%, gap2 (P1)
per-event rule observations = 10 * 4 = 40

outcomes:
  PASS            = 28
  FAIL            = 5
  NOT_APPLICABLE  = 7
  UNKNOWN         = 0
  ERROR           = 0

failed event IDs:
  E003: MISSING_CUSTOMER
  E004: MISSING_FULFILLED_EMAIL
  E005: MISSING_AMOUNT
  E007: DUPLICATE_BUSINESS_KEY
  E009: DUPLICATE_BUSINESS_KEY

decisions:
  ACCEPTED        = 5 (E001,E002,E006,E008,E010)
  QUARANTINED     = 5
  PENDING         = 0
  decision coverage = 10/10 = 100%

accepted-only candidate fact:
  keys    = 5
  amount  = 1000+2000+6000+8000+10000
          = 27000 VND minor
  accepted→fact parity = PASS
  Finance full-source readiness = BLOCK
```

**Note:** The total of **5 FAILs** in the fixture happens to equal **5 distinct failed events**, but that is only a **coincidence because no event violated more than one rule**. In practice an event can have multiple failures; `COUNT(DISTINCT event_id)` or a set of IDs must be used for the failed-event rate.

## 16. Java 17: Enums and Model Layers

The complete code in section 19 will define:

```java
enum Dimension {
    COMPLETENESS,
    VALIDITY,
    ACCURACY,
    CONSISTENCY,
    UNIQUENESS,
    TIMELINESS
}

enum Outcome {
    PASS, WARN, FAIL,
    UNKNOWN, NOT_APPLICABLE, ERROR
}

enum MeasurementStatus {
    FINAL,
    PROVISIONAL,
    MISSING_MEASUREMENT,
    UNTRUSTED_EVIDENCE
}

enum Severity {
    ADVISORY, BLOCKING
}

enum Disposition {
    ACCEPTED, QUARANTINED, PENDING
}

enum Readiness {
    READY, READY_WITH_LIMITATIONS,
    BLOCK, UNKNOWN
}
```

Key point: **`Outcome.ERROR` is not automatically `Outcome.FAIL`**. A rule evaluator network/timeout error has a different root cause than a genuinely missing field in a record. Both may block publication, but their owners and remediation paths differ.

### 16.1. `CheckResult` Contract

A row-level result should contain:

```text
context_run_id
source_snapshot_id
tenant/source
subject_kind = EVENT
event_id
rule_id and rule_version
dimension and severity
outcome
measurement_status
reason_code (for FAIL/UNKNOWN/ERROR)
evidence_ref + digest
observed_at / as_of
```

You do not need to embed emails or raw PII inside the result. Numeric observations can be stored in a separate **typed observation** with unit, precision, and privacy classification.

## 17. Java: Pre-Evaluation Input Checks

Before executing the four rules, ensure each raw event in the batch:

1. Belongs to the context's exact `tenant_id/source_system`.
2. Has a non-empty `event_id`, unique at the **canonical event grain**.
3. Has a `partitionId` and source window matching the manifest.
4. Has not lost delivery attempts or identity conflicts prior to forming canonical events.
5. Uses stable data types: `Long amountMinor` for VND minor units, `Instant` for UTC timestamps.
6. Does not mix `runId`/snapshot/reference versions across multiple workers.

In the fixture, Java assumes **10 event IDs already canonicalized from landing attempts**. If real ingestion has at-least-once retries or same-ID different-payload conflicts, an **upstream identity validation/quarantine layer** is needed prior to these per-event checks. An exception detecting a duplicate source ID **must not drop one of the two and proceed as PASS**.

### 17.1. Pre-Rule Errors Are Not PASS

For example:

```text
Input source snapshot hash does not match manifest:
  MeasurementStatus.UNTRUSTED_EVIDENCE
  Outcome.UNKNOWN
  reason=SOURCE_SNAPSHOT_MISMATCH

Reference service timeout:
  MeasurementStatus.MISSING_MEASUREMENT
  Outcome.ERROR
  reason=REFERENCE_UNAVAILABLE

Unexpected event ID duplicated with differing payload:
  source identity hard conflict / quarantine
  not "use first row, ignore rest"
```

These states can be produced by the orchestration layer and do not necessarily have to be attached to an event-level rule if no trusted event ID exists yet.

## 18. Fail-Closed Rules and Unknown Policy

"Fail-closed" does not necessarily mean every event with `UNKNOWN` automatically gets labeled "field invalid." For example:

- **`FAIL` hard rule:** evidence of a record violation → **QUARANTINED**.
- **`UNKNOWN` hard rule:** inconclusive due to missing dependency → **PENDING/BLOCKED**, never ACCEPTED.
- **`ERROR` rule engine:** requires retry/incident → **PENDING/BLOCKED**; record technical owner.
- **Proven `NOT_APPLICABLE`:** does not block acceptance if all other required rules pass.
- **Advisory `WARN`:** handled per policy, never silently turned into PASS.
- **Missing rule result:** if a required rule has no result → **PENDING/MISSING_MEASUREMENT**, never accepted just because no FAIL was found.

If there is a blocking FAIL alongside an UNKNOWN on another rule, you may **quarantine the event for the verified FAIL**, while **retaining the UNKNOWN reason as well** so the full evaluation is not mistaken as complete. The full-source consumer still cannot be READY.

## 19. Java 17: Standalone Program from Context to Readiness

The following code uses a single file `QualityEvaluationModelDemo.java` if you want to practice in your own Java sandbox. Per the authoring guidelines here, **do not run tests on production systems**. The program requires no framework or database and uses fixed timestamps so results are reproducible.

The code includes:

- immutable `Manifest` and `EvaluationContext`;
- typed `RuleSpec`, `CheckResult`, `EvidenceRef`;
- the four rules from the fixture;
- `MetricRollup` keeping PASS/FAIL/UNKNOWN/N/A separate;
- `SourceMetric` from manifest and observed partitions;
- `RowDecision` with PENDING/fail-closed;
- `Fact` and exact accepted-to-fact parity;
- `ConsumerGate` for Finance;
- assertions for all key results and the UNKNOWN status scenario.

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.TreeMap;
import java.util.stream.Collectors;

public final class QualityEvaluationModelDemo {

    enum Dimension {
        COMPLETENESS, VALIDITY, ACCURACY,
        CONSISTENCY, UNIQUENESS, TIMELINESS
    }

    enum Outcome {
        PASS, WARN, FAIL,
        UNKNOWN, NOT_APPLICABLE, ERROR
    }

    enum MeasurementStatus {
        FINAL, PROVISIONAL,
        MISSING_MEASUREMENT, UNTRUSTED_EVIDENCE
    }

    enum Severity {
        ADVISORY, BLOCKING
    }

    enum Disposition {
        ACCEPTED, QUARANTINED, PENDING
    }

    enum Readiness {
        READY, READY_WITH_LIMITATIONS,
        BLOCK, UNKNOWN
    }

    record RuleSpec(
        String id, String version,
        Dimension dimension, Severity severity
    ) {
        RuleSpec {
            requireText(id, "rule id");
            requireText(version, "rule version");
            Objects.requireNonNull(dimension);
            Objects.requireNonNull(severity);
        }
    }

    record Manifest(
        String reference,
        Map<String,Integer> expectedByPartition,
        boolean closed,
        boolean verified
    ) {
        Manifest {
            requireText(reference, "manifest reference");
            expectedByPartition =
                Map.copyOf(expectedByPartition);
            for (var entry : expectedByPartition.entrySet()) {
                requireText(entry.getKey(), "partition");
                if (entry.getValue() < 0) {
                    throw new IllegalArgumentException(
                        "negative expected population"
                    );
                }
            }
        }

        long expectedUnique() {
            return expectedByPartition.values().stream()
                .mapToLong(Integer::longValue).sum();
        }
    }

    record EvaluationContext(
        String runId,
        String sourceSnapshotId,
        String tenantId,
        String sourceSystem,
        String consumer,
        Instant windowStart,
        Instant windowEnd,
        Instant sourceCutoff,
        Instant evaluatedAt,
        Manifest manifest,
        String ruleSetVersion,
        String schemaVersion,
        String normalizationVersion,
        String referenceSnapshotId,
        String evaluatorBuild
    ) {
        EvaluationContext {
            requireText(runId, "run id");
            requireText(sourceSnapshotId, "snapshot");
            requireText(tenantId, "tenant");
            requireText(sourceSystem, "source");
            requireText(consumer, "consumer");
            requireText(ruleSetVersion, "rules");
            requireText(schemaVersion, "schema");
            requireText(normalizationVersion, "normalization");
            requireText(referenceSnapshotId, "reference");
            requireText(evaluatorBuild, "build");
            Objects.requireNonNull(manifest);
            Objects.requireNonNull(windowStart);
            Objects.requireNonNull(windowEnd);
            Objects.requireNonNull(sourceCutoff);
            Objects.requireNonNull(evaluatedAt);
            if (!windowStart.isBefore(windowEnd)
                 || sourceCutoff.isBefore(windowEnd)
                 || evaluatedAt.isBefore(sourceCutoff)) {
                throw new IllegalArgumentException(
                    "invalid event/cutoff/evaluation timeline"
                );
            }
        }
    }

    record RawEvent(
        String eventId,
        String tenantId,
        String sourceSystem,
        String partitionId,
        String orderId,
        String eventKind,
        String statusCode,
        String customerId,
        String contactEmail,
        Long amountMinor,
        String currencyCode,
        Instant eventAt
    ) {
        RawEvent {
            requireText(eventId, "event id");
            requireText(tenantId, "event tenant");
            requireText(sourceSystem, "event source");
            requireText(partitionId, "event partition");
            // orderId, statusCode, customerId, email,
            // amountMinor and eventAt may be missing in raw.
        }
    }

    record BusinessKey(
        String tenantId,
        String sourceSystem,
        String normalizedOrderId,
        String eventKind
    ) {}

    record EvidenceRef(
        String restrictedRef,
        String digest
    ) {
        EvidenceRef {
            requireText(restrictedRef, "evidence ref");
            requireText(digest, "evidence digest");
        }
    }

    record CheckResult(
        String runId,
        String sourceSnapshotId,
        String eventId,
        RuleSpec rule,
        Outcome outcome,
        MeasurementStatus measurementStatus,
        String reasonCode,
        EvidenceRef evidence,
        Instant observedAt
    ) {
        CheckResult {
            requireText(runId, "result run");
            requireText(sourceSnapshotId, "result snapshot");
            requireText(eventId, "result event");
            Objects.requireNonNull(rule);
            Objects.requireNonNull(outcome);
            Objects.requireNonNull(measurementStatus);
            Objects.requireNonNull(evidence);
            Objects.requireNonNull(observedAt);

            if (outcome == Outcome.PASS
                && measurementStatus
                   != MeasurementStatus.FINAL) {
                throw new IllegalArgumentException(
                    "PASS cannot use nonfinal evidence"
                );
            }
            if (outcome == Outcome.FAIL
                || outcome == Outcome.UNKNOWN
                || outcome == Outcome.ERROR) {
                requireText(reasonCode, "failure/unknown reason");
            }
            if ((outcome == Outcome.PASS
                || outcome == Outcome.NOT_APPLICABLE)
                && reasonCode != null) {
                throw new IllegalArgumentException(
                    "PASS/NA should not have violation reason"
                );
            }
        }
    }

    record RuleRollup(
        String ruleId,
        long pass,
        long warn,
        long fail,
        long unknown,
        long error,
        long notApplicable,
        long totalResults
    ) {
        long knownApplicable() {
            return pass + warn + fail;
        }

        BigDecimal passRate() {
            long denominator = knownApplicable();
            if (denominator == 0) return null;
            return BigDecimal.valueOf(pass).divide(
                BigDecimal.valueOf(denominator),
                6,
                RoundingMode.HALF_UP
            );
        }
    }

    record SourceMetric(
        long expectedUnique,
        long observedUnique,
        Map<String,Long> observedByPartition,
        Outcome outcome,
        MeasurementStatus measurementStatus,
        String reasonCode
    ) {
        SourceMetric {
            observedByPartition =
                Map.copyOf(observedByPartition);
        }

        BigDecimal receiptRatio() {
            if (expectedUnique == 0
                || measurementStatus
                   != MeasurementStatus.FINAL) {
                return null;
            }
            return BigDecimal.valueOf(
                observedUnique
            ).divide(
                BigDecimal.valueOf(expectedUnique),
                6,
                RoundingMode.HALF_UP
            );
        }
    }

    record RowDecision(
        String runId,
        String eventId,
        Disposition disposition,
        List<String> reasons
    ) {
        RowDecision {
            reasons = List.copyOf(reasons);
        }
    }

    record Fact(
        String sourceSnapshotId,
        String tenantId,
        String sourceSystem,
        String eventId,
        String orderId,
        long amountMinor,
        String currencyCode
    ) {}

    record Parity(
        boolean exact,
        List<String> differences,
        long factAmountMinor
    ) {
        Parity {
            differences = List.copyOf(differences);
        }
    }

    record ConsumerGate(
        String runId,
        String consumer,
        Readiness readiness,
        List<String> reasons
    ) {
        ConsumerGate {
            reasons = List.copyOf(reasons);
        }
    }

    static final RuleSpec CUSTOMER = new RuleSpec(
        "required.customer", "v1",
        Dimension.COMPLETENESS, Severity.BLOCKING
    );
    static final RuleSpec AMOUNT = new RuleSpec(
        "validity.sale_amount", "v1",
        Dimension.VALIDITY, Severity.BLOCKING
    );
    static final RuleSpec EMAIL = new RuleSpec(
        "required.fulfilled_email", "v1",
        Dimension.COMPLETENESS, Severity.BLOCKING
    );
    static final RuleSpec UNIQUE = new RuleSpec(
        "unique.business_confirmation", "v1",
        Dimension.UNIQUENESS, Severity.BLOCKING
    );

    static final Set<String> REQUIRED_RULES = Set.of(
        CUSTOMER.id(), AMOUNT.id(),
        EMAIL.id(), UNIQUE.id()
    );

    static void requireText(String value,String label) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(
                "missing "+label
            );
        }
    }

    static void check(
        boolean condition,String message
    ) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    static String normalize(String raw) {
        if (raw == null) return null;
        String value = raw.strip();
        return value.isEmpty() ? null : value;
    }

    static EvaluationContext context() {
        return new EvaluationContext(
            "dq-run-W0-v1",
            "snap-W0-v1",
            "T1",
            "ORDER_API",
            "Finance",
            Instant.parse("2026-12-10T10:00:00Z"),
            Instant.parse("2026-12-10T10:10:00Z"),
            Instant.parse("2026-12-10T10:16:00Z"),
            Instant.parse("2026-12-10T10:18:00Z"),
            new Manifest(
                "manifest-W0-v1",
                Map.of("P0",6,"P1",6),
                true,
                true
            ),
            "dq-rules-v1",
            "orders-schema-v1",
            "trim-ascii-v1",
            "merchant-ref-v1",
            "quality-evaluator-build-v1"
        );
    }

    static List<RawEvent> fixture() {
        List<RawEvent> events = new ArrayList<>();
        Instant base = Instant.parse(
            "2026-12-10T10:00:00Z"
        );

        for (int i=1; i<=10; i++) {
            String id = String.format(
                java.util.Locale.ROOT,"E%03d",i
            );
            String order = i==9 ? "O007" :
                String.format(java.util.Locale.ROOT,"O%03d",i);
            String customer = i==3 ? "   " :
                String.format(java.util.Locale.ROOT,"C%03d",i);
            String status = (i==2 || i==4 || i==8)
                ? "FULFILLED" : "SUBMITTED";
            String email = i==2 ? "a@example.test" :
                i==8 ? "c@example.test" : null;
            Long amount = i==5
                ? null : 1000L*i;

            events.add(new RawEvent(
                id,"T1","ORDER_API",
                i<=6 ? "P0" : "P1",
                order,"SALE_CONFIRMED",
                status,customer,email,amount,
                "VND",base.plusSeconds(i*30L)
            ));
        }
        return List.copyOf(events);
    }

    static void assertCanonicalPopulation(
        EvaluationContext ctx,
        List<RawEvent> events
    ) {
        Set<String> ids = new HashSet<>();
        for (RawEvent event : events) {
            check(ctx.tenantId().equals(event.tenantId())
                && ctx.sourceSystem().equals(
                    event.sourceSystem()),
                "event scope differs from context"
            );
            check(ids.add(event.eventId()),
                "duplicate source event identity:"
                + event.eventId()
            );
            check(event.eventAt()!=null
                    && !event.eventAt().isBefore(
                        ctx.windowStart())
                    && event.eventAt().isBefore(
                        ctx.windowEnd()),
                "wrong event-time window"
            );
        }
    }

    static CheckResult result(
        EvaluationContext ctx,
        RawEvent event,
        RuleSpec rule,
        Outcome outcome,
        String reason
    ) {
        // Demo placeholders; NOT actual SHA-256 digests.
        EvidenceRef evidence = new EvidenceRef(
            "restricted://demo/"+ctx.runId()
                +"/"+event.eventId(),
            "sha256:DEMO-"+event.eventId()
        );
        return new CheckResult(
            ctx.runId(),ctx.sourceSnapshotId(),
            event.eventId(),rule,outcome,
            MeasurementStatus.FINAL,
            reason,evidence,ctx.evaluatedAt()
        );
    }

    static List<CheckResult> evaluate(
        EvaluationContext ctx,
        List<RawEvent> events
    ) {
        assertCanonicalPopulation(ctx,events);
        Map<BusinessKey,Long> businessCounts =
            new HashMap<>();

        for (RawEvent e : events) {
            String order = normalize(e.orderId());
            if (order!=null
                && "SALE_CONFIRMED".equals(e.eventKind())) {
                BusinessKey key = new BusinessKey(
                    e.tenantId(),e.sourceSystem(),
                    order,e.eventKind()
                );
                businessCounts.merge(key,1L,Long::sum);
            }
        }

        List<CheckResult> results = new ArrayList<>();

        for (RawEvent e : events) {
            // Rule 1: customer must be nonblank.
            results.add(result(
                ctx,e,CUSTOMER,
                normalize(e.customerId())==null
                    ? Outcome.FAIL : Outcome.PASS,
                normalize(e.customerId())==null
                    ? "MISSING_CUSTOMER" : null
            ));

            // Rule 2: positive amount for SALE_CONFIRMED.
            if (!"SALE_CONFIRMED".equals(e.eventKind())) {
                results.add(result(
                    ctx,e,AMOUNT,Outcome.UNKNOWN,
                    "UNSUPPORTED_EVENT_KIND"
                ));
            } else if (e.amountMinor()==null) {
                results.add(result(
                    ctx,e,AMOUNT,Outcome.FAIL,
                    "MISSING_AMOUNT"
                ));
            } else if (e.amountMinor()<=0) {
                results.add(result(
                    ctx,e,AMOUNT,Outcome.FAIL,
                    "INVALID_SALE_AMOUNT"
                ));
            } else {
                results.add(result(
                    ctx,e,AMOUNT,Outcome.PASS,null
                ));
            }

            // Rule 3: email is required if FULFILLED.
            if ("FULFILLED".equals(e.statusCode())) {
                boolean missing =
                    normalize(e.contactEmail())==null;
                results.add(result(
                    ctx,e,EMAIL,
                    missing ? Outcome.FAIL : Outcome.PASS,
                    missing
                        ? "MISSING_FULFILLED_EMAIL"
                        : null
                ));
            } else if ("SUBMITTED".equals(e.statusCode())) {
                results.add(result(
                    ctx,e,EMAIL,
                    Outcome.NOT_APPLICABLE,null
                ));
            } else {
                results.add(result(
                    ctx,e,EMAIL,Outcome.UNKNOWN,
                    "UNKNOWN_DEPENDENCY_STATUS"
                ));
            }

            // Rule 4: one SALE_CONFIRMED per order key.
            String order = normalize(e.orderId());
            if (order==null) {
                results.add(result(
                    ctx,e,UNIQUE,Outcome.FAIL,
                    "MISSING_BUSINESS_KEY"
                ));
            } else if (!"SALE_CONFIRMED".equals(
                    e.eventKind())) {
                results.add(result(
                    ctx,e,UNIQUE,Outcome.UNKNOWN,
                    "UNSUPPORTED_EVENT_KIND"
                ));
            } else {
                BusinessKey key = new BusinessKey(
                    e.tenantId(),e.sourceSystem(),
                    order,e.eventKind()
                );
                long count=businessCounts.getOrDefault(
                    key,0L
                );
                results.add(result(
                    ctx,e,UNIQUE,
                    count==1 ? Outcome.PASS : Outcome.FAIL,
                    count==1 ? null :
                        "DUPLICATE_BUSINESS_KEY"
                ));
            }
        }

        return List.copyOf(results);
    }

    static Map<String,RuleRollup> rollup(
        List<CheckResult> results
    ) {
        Map<String,List<CheckResult>> byRule =
            results.stream().collect(
                Collectors.groupingBy(
                    r -> r.rule().id(),
                    TreeMap::new,
                    Collectors.toList()
                )
            );
        Map<String,RuleRollup> out = new TreeMap<>();

        for (var entry : byRule.entrySet()) {
            List<CheckResult> subset=entry.getValue();
            long pass=0,warn=0,fail=0;
            long unknown=0,error=0,na=0;
            for (CheckResult r : subset) {
                switch(r.outcome()) {
                    case PASS -> pass++;
                    case WARN -> warn++;
                    case FAIL -> fail++;
                    case UNKNOWN -> unknown++;
                    case ERROR -> error++;
                    case NOT_APPLICABLE -> na++;
                }
            }
            out.put(entry.getKey(),new RuleRollup(
                entry.getKey(),pass,warn,fail,
                unknown,error,na,subset.size()
            ));
        }
        return Map.copyOf(out);
    }

    static SourceMetric sourceMetric(
        EvaluationContext ctx,
        List<RawEvent> events
    ) {
        Map<String,Long> observed = new HashMap<>();
        for (RawEvent e : events) {
            observed.merge(e.partitionId(),1L,Long::sum);
        }
        long total = events.size();
        long expected = ctx.manifest().expectedUnique();

        if (!ctx.manifest().closed()
            || !ctx.manifest().verified()) {
            return new SourceMetric(
                expected,total,observed,
                Outcome.UNKNOWN,
                MeasurementStatus.UNTRUSTED_EVIDENCE,
                "UNVERIFIED_SOURCE_MANIFEST"
            );
        }

        if (expected == 0) {
            return new SourceMetric(
                0,total,observed,
                total==0
                    ? Outcome.NOT_APPLICABLE
                    : Outcome.FAIL,
                MeasurementStatus.FINAL,
                total==0
                    ? "EMPTY_VALID_REQUIRES_POLICY"
                    : "UNEXPECTED_SOURCE_EVENTS"
            );
        }

        boolean unexpected = observed.keySet().stream()
            .anyMatch(part ->
                !ctx.manifest().expectedByPartition()
                    .containsKey(part)
            );

        boolean partitionMismatch =
            ctx.manifest().expectedByPartition()
                .entrySet().stream().anyMatch(entry ->
                    observed.getOrDefault(
                        entry.getKey(),0L
                    ) != entry.getValue()
                );

        boolean complete =
            !unexpected && !partitionMismatch
            && total==expected;

        return new SourceMetric(
            expected,total,observed,
            complete ? Outcome.PASS : Outcome.FAIL,
            MeasurementStatus.FINAL,
            complete ? null
                     : "SOURCE_PARTITION_COUNT_MISMATCH"
        );
    }

    static List<RowDecision> decide(
        EvaluationContext ctx,
        List<RawEvent> events,
        List<CheckResult> results
    ) {
        Map<String,List<CheckResult>> byEvent =
            results.stream().collect(
                Collectors.groupingBy(
                    CheckResult::eventId
                )
            );
        List<RowDecision> out = new ArrayList<>();

        for (RawEvent e : events) {
            List<CheckResult> checks =
                byEvent.getOrDefault(e.eventId(),List.of());

            Set<String> seen = checks.stream()
                .map(c -> c.rule().id())
                .collect(Collectors.toSet());

            if (checks.size()!=REQUIRED_RULES.size()
                || !seen.equals(REQUIRED_RULES)) {
                out.add(new RowDecision(
                    ctx.runId(),e.eventId(),
                    Disposition.PENDING,
                    List.of("MISSING_REQUIRED_RULE_RESULTS")
                ));
                continue;
            }

            List<String> reasons = new ArrayList<>();
            boolean blockingFail = false;
            boolean untrusted = false;

            for (CheckResult c : checks) {
                if (!c.runId().equals(ctx.runId())
                    || !c.sourceSnapshotId().equals(
                        ctx.sourceSnapshotId())) {
                    untrusted=true;
                    reasons.add("CONTEXT_MISMATCH");
                    continue;
                }

                if (c.measurementStatus()
                    != MeasurementStatus.FINAL) {
                    untrusted=true;
                    reasons.add("NONFINAL_MEASUREMENT:"
                        + c.rule().id());
                }

                if (c.outcome()==Outcome.FAIL
                    && c.rule().severity()
                       == Severity.BLOCKING) {
                    blockingFail=true;
                    reasons.add(c.reasonCode());
                } else if (c.outcome()==Outcome.UNKNOWN
                    || c.outcome()==Outcome.ERROR) {
                    untrusted=true;
                    reasons.add(c.reasonCode());
                }
            }

            Disposition action =
                blockingFail
                ? Disposition.QUARANTINED
                : untrusted
                  ? Disposition.PENDING
                  : Disposition.ACCEPTED;

            out.add(new RowDecision(
                ctx.runId(),e.eventId(),action,reasons
            ));
        }
        return List.copyOf(out);
    }

    static List<Fact> candidateFacts(
        EvaluationContext ctx,
        List<RawEvent> events,
        List<RowDecision> decisions
    ) {
        Map<String,RawEvent> rawById =
            events.stream().collect(
                Collectors.toMap(
                    RawEvent::eventId,e -> e
                )
            );
        List<Fact> facts=new ArrayList<>();
        Set<BusinessKey> acceptedKeys=new HashSet<>();

        for (RowDecision d : decisions) {
            if (d.disposition()!=Disposition.ACCEPTED)
                continue;
            RawEvent e=rawById.get(d.eventId());
            if (e==null || e.amountMinor()==null
                || e.amountMinor()<=0) {
                throw new IllegalStateException(
                    "invalid accepted fact materialization"
                );
            }
            String order=normalize(e.orderId());
            if (order==null) {
                throw new IllegalStateException(
                    "accepted missing business key"
                );
            }
            BusinessKey key=new BusinessKey(
                e.tenantId(),e.sourceSystem(),
                order,e.eventKind()
            );
            if (!acceptedKeys.add(key)) {
                throw new IllegalStateException(
                    "accepted business-key duplicate"
                );
            }
            facts.add(new Fact(
                ctx.sourceSnapshotId(),
                e.tenantId(),e.sourceSystem(),
                e.eventId(),order,e.amountMinor(),
                e.currencyCode()
            ));
        }
        return List.copyOf(facts);
    }

    static Parity parity(
        EvaluationContext ctx,
        List<RawEvent> events,
        List<RowDecision> decisions,
        List<Fact> facts
    ) {
        Map<String,RawEvent> raw = events.stream()
            .collect(Collectors.toMap(
                RawEvent::eventId,e -> e
            ));
        Map<String,Fact> factById=new LinkedHashMap<>();
        List<String> differences=new ArrayList<>();

        for (Fact f : facts) {
            if (factById.putIfAbsent(
                f.eventId(),f)!=null) {
                differences.add(
                    "DUPLICATED_FACT:"+f.eventId()
                );
            }
        }

        Set<String> accepted=new HashSet<>();
        for (RowDecision d : decisions) {
            if (d.disposition()!=Disposition.ACCEPTED)
                continue;
            accepted.add(d.eventId());
            Fact f=factById.get(d.eventId());
            RawEvent r=raw.get(d.eventId());

            if (f==null || r==null) {
                differences.add(
                    "MISSING_FACT:"+d.eventId()
                );
            } else if (!ctx.sourceSnapshotId().equals(
                       f.sourceSnapshotId())
                || !r.tenantId().equals(f.tenantId())
                || !r.sourceSystem().equals(
                    f.sourceSystem())
                || !Objects.equals(
                    normalize(r.orderId()),f.orderId())
                || !Objects.equals(
                    r.amountMinor(),f.amountMinor())
                || !Objects.equals(
                    r.currencyCode(),f.currencyCode())) {
                differences.add(
                    "FACT_VALUE_MISMATCH:"+d.eventId()
                );
            }
        }

        for (Fact f : facts) {
            if (!accepted.contains(f.eventId())) {
                differences.add(
                    "EXTRA_FACT:"+f.eventId()
                );
            }
        }

        long total=0;
        for (Fact f : facts) {
            total=Math.addExact(total,f.amountMinor());
        }
        return new Parity(
            differences.isEmpty(),differences,total
        );
    }

    static ConsumerGate financeGate(
        EvaluationContext ctx,
        SourceMetric source,
        List<RowDecision> decisions,
        Parity parity
    ) {
        List<String> blockers=new ArrayList<>();
        boolean unknown=false;

        if (source.measurementStatus()
            != MeasurementStatus.FINAL
            || source.outcome()==Outcome.UNKNOWN) {
            unknown=true;
        } else if (source.outcome()!=Outcome.PASS) {
            blockers.add("SOURCE_NOT_COMPLETE");
        }

        for (RowDecision d : decisions) {
            if (d.disposition()
                ==Disposition.QUARANTINED) {
                blockers.add("CRITICAL_ROW_FAILURE");
                break;
            }
        }
        if (decisions.stream().anyMatch(d ->
            d.disposition()==Disposition.PENDING)) {
            unknown=true;
        }
        if (!parity.exact()) {
            blockers.add("ACCEPTED_FACT_PARITY_FAILED");
        }

        Readiness readiness =
            !blockers.isEmpty()
            ? Readiness.BLOCK
            : unknown
              ? Readiness.UNKNOWN
              : Readiness.READY;

        List<String> explanations =
            new ArrayList<>(blockers);
        if (unknown) {
            explanations.add(
                "UNVERIFIED_OR_PENDING_MEASUREMENT"
            );
        }

        return new ConsumerGate(
            ctx.runId(),ctx.consumer(),readiness,
            explanations
        );
    }

    public static void main(String[] args) {
        EvaluationContext ctx=context();
        List<RawEvent> events=fixture();

        check(events.size()==10,
            "ten observed source event IDs");

        List<CheckResult> checks=evaluate(ctx,events);
        check(checks.size()==40,
            "four checks per event");

        Map<String,RuleRollup> metrics=
            rollup(checks);

        check(metrics.get(CUSTOMER.id()).pass()==9
            && metrics.get(CUSTOMER.id()).fail()==1,
            "customer completeness");
        check(metrics.get(AMOUNT.id()).pass()==9
            && metrics.get(AMOUNT.id()).fail()==1,
            "amount validity");
        check(metrics.get(EMAIL.id()).pass()==2
            && metrics.get(EMAIL.id()).fail()==1
            && metrics.get(EMAIL.id())
                .notApplicable()==7,
            "conditional email 2/3");
        check(metrics.get(UNIQUE.id()).pass()==8
            && metrics.get(UNIQUE.id()).fail()==2,
            "two events share O007");

        long pass=checks.stream().filter(
            c -> c.outcome()==Outcome.PASS
        ).count();
        long fail=checks.stream().filter(
            c -> c.outcome()==Outcome.FAIL
        ).count();
        long na=checks.stream().filter(
            c -> c.outcome()==Outcome.NOT_APPLICABLE
        ).count();

        check(pass==28 && fail==5 && na==7,
            "28 PASS / 5 FAIL / 7 NA = 40");

        SourceMetric source=sourceMetric(
            ctx,events
        );
        check(source.expectedUnique()==12
            && source.observedUnique()==10
            && source.outcome()==Outcome.FAIL,
            "verified manifest gap two");
        check(source.observedByPartition()
                .get("P0")==6L
            && source.observedByPartition()
                .get("P1")==4L,
            "P0=6/P1=4");

        List<RowDecision> decisions=decide(
            ctx,events,checks
        );

        long accepted=decisions.stream().filter(
            d -> d.disposition()==Disposition.ACCEPTED
        ).count();
        long quarantined=decisions.stream().filter(
            d -> d.disposition()
                ==Disposition.QUARANTINED
        ).count();
        long pending=decisions.stream().filter(
            d -> d.disposition()==Disposition.PENDING
        ).count();

        check(accepted==5 && quarantined==5
            && pending==0,
            "5 accepted/5 quarantined");

        List<String> acceptedIds=decisions.stream()
            .filter(d -> d.disposition()
                ==Disposition.ACCEPTED)
            .map(RowDecision::eventId)
            .toList();

        check(acceptedIds.equals(List.of(
            "E001","E002","E006","E008","E010"
        )), "exact accepted identities");

        List<Fact> facts=candidateFacts(
            ctx,events,decisions
        );
        Parity parity=parity(
            ctx,events,decisions,facts
        );
        check(facts.size()==5 && parity.exact()
            && parity.factAmountMinor()==27000,
            "accepted fact parity and VND amount");

        ConsumerGate finance=financeGate(
            ctx,source,decisions,parity
        );
        check(finance.readiness()==Readiness.BLOCK,
            "Finance must block missing source");

        // Dependency state is unknown, NOT N/A.
        RawEvent unknownStatus=new RawEvent(
            "TEST","T1","ORDER_API","P1",
            "O999","SALE_CONFIRMED",
            null,"C999",null,9999L,"VND",
            Instant.parse("2026-12-10T10:03:00Z")
        );
        List<CheckResult> extra=evaluate(
            ctx,List.of(unknownStatus)
        );
        check(extra.stream().anyMatch(c ->
            c.rule().id().equals(EMAIL.id())
            && c.outcome()==Outcome.UNKNOWN),
            "NULL status gives UNKNOWN email applicability"
        );
        check(decide(
            ctx,List.of(unknownStatus),extra
        ).get(0).disposition()==Disposition.PENDING,
            "unknown hard dependency must not ACCEPT"
        );

        System.out.println(
            "Source: expected="+source.expectedUnique()
                +" observed="+source.observedUnique()
                +" receipt="+source.receiptRatio()
        );
        System.out.println(
            "Checks: PASS="+pass
                +" FAIL="+fail+" NA="+na
        );
        System.out.println(
            "Decisions: ACCEPTED="+accepted
                +" QUARANTINED="+quarantined
                +" PENDING="+pending
        );
        System.out.println(
            "Fact parity="+parity.exact()
                +" amount VND="+parity.factAmountMinor()
        );
        System.out.println(
            "Finance readiness="+finance.readiness()
        );
        System.out.println(
            "PASS: context, evidence, rule results, "
            + "manifest and consumer gate"
        );
    }
}
```

### 19.1. Read Carefully What the Sample Code Intentionally Omits

- No database, source connector, or queue calls; data comes from a fixture.
- No real SHA-256 computation or ACL enforcement on `restricted://demo`.
- No raw JSON parsing, so it does not separate JSON absent vs. JSON null; a real pipeline requires a typed ingestion envelope.
- Does not retain transport delivery attempts; **assumes upstream canonicalization and same-ID payload conflict checking** have already run.
- Does not perform reference joins/accuracy comparisons or timeliness SLAs beyond the assumed time window; enums show the extension model.
- No persisted decision revisions, transaction/outbox, CDC corrections, or approvals/waivers.
- Does not check business keys across snapshots; the code processes a single source snapshot.
- Does not simulate heavy distribution anomalies, streaming watermarks, or histograms.
- `Math.addExact` prevents silent overflow when summing `long`, though production must sum per currency/scale, potentially using `BigInteger`/`BigDecimal`.
- `String.strip()` is Java normalization; it is not automatically equivalent to PostgreSQL `BTRIM()` for all Unicode characters.
- `Map.copyOf` is not a deep copy for nested mutable payloads.
- Java execution is presented as **an educational example**, not a substitute for STEP 6 Content QA or production runtime verification.

### 19.2. An Important Note About `SourceMetric`

`sourceMetric()` in the demo checks manifest verified/closed, expected counts, and observed partitions. It **does not verify that the manifest was genuinely signed by the source owner**, does not scan for unexpected global tenants/sources, and does not check raw transport duplicates. In a real system, those conditions must be measured in the source ingestion pipeline before concluding `FINAL`.

### 19.3. Why Does the Java Check Return FAIL While the Run Completes?

In `main`, all rule results have `MeasurementStatus.FINAL`, the source metric is also FINAL, yet the source metric has `Outcome.FAIL` and five per-event rules FAIL. This is exact: **checking finished and proved the data has defects**. An exception or timeout causing missing results would have a different status and must never be turned into PASS.

## 20. Fixture Results and How to Read Them

### 20.1. Four Rule Rollups

| Rule | PASS | FAIL | N/A | Known applicable | Pass rate |
|---|---:|---:|---:|---:|---:|
| `required.customer` | 9 | 1 | 0 | 10 | 90% |
| `validity.sale_amount` | 9 | 1 | 0 | 10 | 90% |
| `required.fulfilled_email` | 2 | 1 | 7 | 3 | 66.6667% |
| `unique.business_confirmation` | 8 | 2 | 0 | 10 | 80% |
| **Total rule observations** | **28** | **5** | **7** | **33** | Do not aggregate as a default "quality score" |

The total `knownApplicable=33` is **the count of applicable rule evaluations**, not 33 source events. Each event has multiple rules, so do not divide `28/33` and call it "28 out of 33 records passed."

### 20.2. Event Decisions

| Event | Result | Primary reason |
|---|---|---|
| E001 | ACCEPTED | — |
| E002 | ACCEPTED | — |
| E003 | QUARANTINED | MISSING_CUSTOMER |
| E004 | QUARANTINED | MISSING_FULFILLED_EMAIL |
| E005 | QUARANTINED | MISSING_AMOUNT |
| E006 | ACCEPTED | — |
| E007 | QUARANTINED | DUPLICATE_BUSINESS_KEY |
| E008 | ACCEPTED | — |
| E009 | QUARANTINED | DUPLICATE_BUSINESS_KEY |
| E010 | ACCEPTED | — |

Here `accepted=5`, `quarantined=5`, `pending=0`. **Zero PENDING only proves all observed events were classified**, not that the expected source population is complete.

### 20.3. Source and Fact Both Look "Right," but at Different Scopes

```text
Source manifest:
  expected12 / observed10 = 83.3333% → FAIL

Row decisions:
  observed10 / decided10 = 100% → complete execution

Accepted projection:
  accepted5 / fact5, sum27000 VND → exact parity PASS

Finance full-source consumer:
  source short2 + quarantined5
  → Readiness.BLOCK
```

Do not "fix" source receipt to `10/10=100%`, nor treat the five rejected events as unarrived source records. The two missing source events **have no per-event CheckResult**, because there is no row or evidence on which to evaluate fields.

## 21. SQL Reconciliation Against the Same Java Fixture

Even though the focus is Java, we still need to compare **computed values** against equivalent SQL measurements. Below is a standalone query using `VALUES` in PostgreSQL 15+ without creating tables.

### 21.1. Checking Customer, Amount, and Email with FILTER

```sql
WITH raw (
  event_id,part_id,order_id,status_code,
  customer_id,email,amount_minor
) AS (
  VALUES
    ('E001','P0','O001','SUBMITTED','C001',
       NULL::TEXT,1000::BIGINT),
    ('E002','P0','O002','FULFILLED','C002',
       'a@example.test',2000::BIGINT),
    ('E003','P0','O003','SUBMITTED','   ',
       NULL::TEXT,3000::BIGINT),
    ('E004','P0','O004','FULFILLED','C004',
       NULL::TEXT,4000::BIGINT),
    ('E005','P0','O005','SUBMITTED','C005',
       NULL::TEXT,NULL::BIGINT),
    ('E006','P0','O006','SUBMITTED','C006',
       NULL::TEXT,6000::BIGINT),
    ('E007','P1','O007','SUBMITTED','C007',
       NULL::TEXT,7000::BIGINT),
    ('E008','P1','O008','FULFILLED','C008',
       'c@example.test',8000::BIGINT),
    ('E009','P1','O007','SUBMITTED','C009',
       NULL::TEXT,9000::BIGINT),
    ('E010','P1','O010','SUBMITTED','C010',
       NULL::TEXT,10000::BIGINT)
)
SELECT
    COUNT(*) AS observed_events,
    COUNT(*) FILTER (
      WHERE NULLIF(BTRIM(customer_id),'') IS NULL
    ) AS missing_customer,
    COUNT(*) FILTER (
      WHERE amount_minor IS NULL
         OR amount_minor<=0
    ) AS invalid_or_missing_amount,
    COUNT(*) FILTER (
      WHERE status_code='FULFILLED'
    ) AS email_applicable,
    COUNT(*) FILTER (
      WHERE status_code='FULFILLED'
        AND NULLIF(BTRIM(email),'') IS NULL
    ) AS missing_fulfilled_email
FROM raw;
```

Expected `10,1,1,3,1`. Note `BTRIM` vs. Java `strip`: the fixture uses ASCII spaces so results match; for NBSP/Unicode, separate cross-runtime tests are required.

### 21.2. Checking Business Duplicate Groups with GROUP BY/HAVING

```sql
WITH raw(event_id,tenant_id,source_system,order_id,event_kind) AS (
  VALUES
  ('E001','T1','ORDER_API','O001','SALE_CONFIRMED'),
  ('E002','T1','ORDER_API','O002','SALE_CONFIRMED'),
  ('E003','T1','ORDER_API','O003','SALE_CONFIRMED'),
  ('E004','T1','ORDER_API','O004','SALE_CONFIRMED'),
  ('E005','T1','ORDER_API','O005','SALE_CONFIRMED'),
  ('E006','T1','ORDER_API','O006','SALE_CONFIRMED'),
  ('E007','T1','ORDER_API','O007','SALE_CONFIRMED'),
  ('E008','T1','ORDER_API','O008','SALE_CONFIRMED'),
  ('E009','T1','ORDER_API','O007','SALE_CONFIRMED'),
  ('E010','T1','ORDER_API','O010','SALE_CONFIRMED')
)
SELECT
    tenant_id,source_system,
    order_id,event_kind,
    COUNT(DISTINCT event_id) AS event_ids,
    ARRAY_AGG(event_id ORDER BY event_id) AS affected
FROM raw
GROUP BY tenant_id,source_system,order_id,event_kind
HAVING COUNT(DISTINCT event_id)>1;
```

Expected **one group O007 with E007/E009**. In production you must check same-ID payload conflicts and transport retries before counting distinct business events; the Java demo assumes input consists of **canonical unique source event IDs**.

### 21.3. SQL NULL and Conditional Rules Must Match Java

```sql
SELECT
  CASE
    WHEN 'SUBMITTED'='FULFILLED'
      THEN 'APPLICABLE'
    WHEN 'SUBMITTED'='SUBMITTED'
      THEN 'NOT_APPLICABLE'
    ELSE 'UNKNOWN_DEPENDENCY'
  END AS status_outcome;
```

If `status_code=NULL`, the equality predicate is UNKNOWN, so use an explicit `CASE` with `ELSE 'UNKNOWN_DEPENDENCY'`. In Java as well, never simply write `!status.equals("FULFILLED")` if status can be null.

### 21.4. A SQL Result Metrics Table Must Preserve Context Keys

```sql
-- Sketch schema: run in a sandbox if needed.
CREATE TABLE dqj_metric_result (
    run_id TEXT NOT NULL,
    source_snapshot_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    subject_kind TEXT NOT NULL,
    subject_key TEXT NOT NULL,
    rule_id TEXT NOT NULL,
    rule_version TEXT NOT NULL,
    outcome TEXT NOT NULL,
    measurement_status TEXT NOT NULL,
    reason_code TEXT,
    evidence_ref TEXT NOT NULL,
    observed_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (
      run_id,source_snapshot_id,tenant_id,
      source_system,subject_kind,subject_key,
      rule_id,rule_version
    ),
    CHECK (outcome IN (
      'PASS','WARN','FAIL','UNKNOWN',
      'NOT_APPLICABLE','ERROR'
    )),
    CHECK (measurement_status IN (
      'FINAL','PROVISIONAL',
      'MISSING_MEASUREMENT','UNTRUSTED_EVIDENCE'
    ))
);
```

This schema is a **per-subject result sketch**, not yet sufficient for batch audit or observation revisions; production needs an append-only policy, context/manifest FKs, payload digests/versions, and invariants for reason/outcome. An aggregation table `metric numerator/denominator` should be kept separate because subjects have different grains.

## 22. Mapping Three-Valued SQL to Java Results

SQL search conditions have **TRUE, FALSE, UNKNOWN**; Java `boolean` has only TRUE/FALSE, and `Boolean` is nullable. Mapping:

| SQL | Java Rule Outcome (for a "required and valid field" rule) |
|---|---|
| Predicate TRUE | PASS |
| Predicate FALSE | FAIL if the rule applies |
| Predicate UNKNOWN because required field is NULL | FAIL + `MISSING_FIELD` |
| Predicate UNKNOWN because status dependency is NULL | UNKNOWN + dependency reason |
| Predicate not applicable per verified status | NOT_APPLICABLE |
| Query timeout/no measurement | ERROR/UNKNOWN + MISSING_MEASUREMENT |
| Missing source row despite manifest expectation | Aggregate source FAIL/UNKNOWN, **do not fabricate row results** |

Do not build a generic helper:

```java
boolean ok = Boolean.TRUE.equals(predicate);
```

and treat every `null` as the same kind of error. This expression can check a **boolean condition requiring TRUE**, while still needing to preserve **reason, requiredness, and applicability**.

### 22.1. Designing a Typed Tri-State When Needed

```java
enum Truth {
    TRUE, FALSE, UNKNOWN
}

record PredicateObservation(
    Truth truth,
    String operandEvidenceRef,
    String reasonCode
) {}
```

From `PredicateObservation`, business policy selects the Outcome. Do not map `UNKNOWN→FAIL` automatically for every rule, because optional fields and dependencies would be misinterpreted.

## 23. Time: Event-Time, Processing-Time, As-Of, and Finality

An `EvaluationContext` should separate:

- **`eventAt`:** when the event actually occurred per the source contract.
- **`receivedAt`:** when the infrastructure received it.
- **`windowStart/windowEnd`:** the time population being evaluated.
- **`sourceCutoff`:** the deadline for complete/on-time receipt in the window.
- **`evaluatedAt`:** when the measurement executed.
- **`publishedAt`:** when consumers are allowed to see this data version.
- **`finality`/watermark:** certainty level that no more valid late events remain or that policy corrections are finalized.

In the fixture, event time lies in `[10:00,10:10)Z`, source cutoff `10:16Z`, and evaluatedAt `10:18Z`. However, the demo's `RawEvent` model does not store `receivedAt`, so **this code cannot verify per-event arrival before cutoff**. The source owner/ingestion gate must provide as-of receipt evidence and late-arrival counts; do not declare `source on-time PASS` merely because event times fall in the window.

### 23.1. Avoid Calling `Instant.now()` Inside Each Rule

If rules read the system clock independently, one record could be evaluated at two different as-of timestamps if a job spans across a cutoff. Use a **context-scoped clock/timestamps** and an injected clock for unit tests; if a rule genuinely needs wall clock time, record the explicit clock source/version and concrete `observedAt`.

### 23.2. Re-Evaluation and History

When late source events arrive after cutoff:

1. Preserve the **historical on-time observation** of 10/12 at cutoff.
2. Create a **new source snapshot/revision** when adding the missing events.
3. Re-run impacted checks, including global uniqueness and fact parity.
4. Compare source/rule/reference versions.
5. Publish an approved restatement if consumers need it.
6. Do not overwrite the old metric record to hide the SLA breach.

## 24. Designing Results for Reference and Accuracy Checks

Not every rule is row-local.

Merchant reference example:

```text
subject: E123
rule: merchant.valid_at_event_time
context:
  sourceSnapshot: snap-W0-v1
  referenceSnapshot: merchants-ref-v3
  effectiveAt: source eventAt

observed:
  matching_valid_reference_rows = 0
outcome:
  FAIL / UNKNOWN depending on verified reference availability
reason:
  REFERENCE_NOT_FOUND / REFERENCE_SNAPSHOT_UNAVAILABLE
```

If the reference snapshot is verified and at the right effective time, **0 matches** is a business **FAIL**. If the reference store timed out, **never report 0 matches**: the situation is an **UNKNOWN/ERROR measurement**, not a nonexistent merchant.

### 24.1. Fact Parity Is a Two-Sided Result

```text
subject = accepted_snapshot ↔ published_fact_revision
expected keys = accepted business event keys
actual keys = materialized fact keys
compare:
  event keys + business keys
  amount minor units + currency + revision
result:
  missing, extra, value mismatch, unchanged
```

A fact-level result should carry **both data snapshot IDs** and a comparison policy. Checking only `COUNT(*)` or `SUM(amount)` can miss offsetting errors.

## 25. Building a Security-Bounded Error/Evidence Model

Distinguish:

| Field | Example | Storage Approach |
|---|---|---|
| `reasonCode` | `MISSING_CUSTOMER` | Enum/catalog-controlled string |
| `fieldPath` | `$.customer.id` | Versioned schema path |
| `observedType` | `JSON_NULL` | Contains no raw PII |
| `expectedRule` | `required.nonblank` | Rule definition reference |
| `evidenceRef` | Opaque restricted reference | ACL + retention |
| `digest` | Actual SHA-256 | Integrity verification |
| `owner` | Source/Steward/Platform | Routing |
| `rawValue` | Email/customer value | **Never embed in public results/logs** |
| `suggestedFix` | Re-submit key/amount | Domain-based, never auto-impute |
| `exceptionApproval` | Scope, approvers, expiry | Separate governance record |

Store raw evidence in a controlled store, using reference IDs instead of copying sensitive values. If logs are needed for incidents, apply policy-driven redaction/sampling, but **never drop the key trace and reason** for hard errors.

## 26. Rules for Comparing Two Results to Detect Drift

Two `CheckResult` records are directly comparable only if:

```text
same source snapshot?   yes for exact rerun parity
same subject key/grain? yes
same rule id/version?   yes for semantic equivalence
same normalization?     yes
same reference version? yes for reference-based rules
same as-of/finality?    yes for historical comparison
same denominator?       yes for aggregate metric comparison
same consumer purpose?  yes for readiness comparison
```

If a rule changes from v1 to v2, observations can shift due to **changed rule semantics**, not data drift. If the source snapshot changes, distinguish **data change** from **execution nondeterminism**. A system needs a versioned metric registry and a comparison compatibility policy.

### 26.1. Same-Run Result Conflict

If `runId,subject,ruleVersion` are identical yet two workers write `PASS` and `FAIL`:

- Do not choose last-write-wins.
- Compare input snapshot/row fingerprints, reference versions, and rule-set digest.
- Log a `RUN_RESULT_CONFLICT` incident.
- Fail publication for hard scope.
- Replay deterministically with pinned source/context.

### 26.2. Exceptions/Waivers Must Not Mutate Outcome

A source with a failing rule where a consumer approved **limited use** should not rewrite `Outcome.FAIL → PASS`. Keep the FAIL observation; record a separate waiver:

```yaml
waiver:
  rule_id: optional_distribution_drift
  consumer: OpsPreview
  source_snapshot: snap-W0-v1
  scope: accepted_only
  approved_by:
    - data_owner
    - consumer_owner
  expires_at: "2026-12-10T11:00:00Z"
  nonwaivable_gates:
    - security
    - source_identity_conflicts
    - accepted_fact_exact_parity
```

This is a **hypothetical architectural example**; it does not mean a specific waiver was granted. An expired or out-of-scope waiver must yield BLOCK/UNKNOWN and never auto-renew.

## 27. Separating Check Results from Event Disposition

An event can have multiple results:

```text
E007
  required.customer                 PASS
  validity.sale_amount              PASS
  required.fulfilled_email          NOT_APPLICABLE
  unique.business_confirmation      FAIL
                                    DUPLICATE_BUSINESS_KEY
            ↓
  RowDisposition.QUARANTINED
```

An event with **3 non-violating rules** cannot "score 75% and be accepted" if the failing rule is blocking uniqueness.

### 27.1. Row-Level Precedence Order

A typical policy:

```text
if trusted BLOCKING FAIL exists:
    QUARANTINED
else if BLOCKING UNKNOWN/ERROR/nonfinal
    or mandatory check result missing:
    PENDING
else:
    ACCEPTED
```

**Not every FAIL can be auto-remediated.** A reference accuracy incident needs the source steward; a business key conflict needs the Data Owner to verify authority; a collector failure needs Platform on-call.

### 27.2. Preserve All Reasons

When E003 is simultaneously missing customer and amount, `primaryReason` may hold one prioritized reason, but `allViolations` must retain both. Do not use total rule FAIL count as the unique failed-events count; the fixture only avoided overlap by coincidence.

## 28. Consumer Readiness Is a Product-Level Evaluation

Only after passing through all layers:

1. **Source manifest**: expected, observed, finality.
2. **Rule results**: hard failures and unknowns.
3. **Decisions**: accepted/quarantined/pending coverage.
4. **Accepted→fact parity**: exact keys/values/currencies.
5. **Consumer contract**: scope, SLA, privacy/accuracy requirements.
6. **Governance exception**: if allowed, scope/owner/expiry.

can `READY/BLOCK/UNKNOWN` be produced for a consumer.

```text
Java evaluator completes all 40 checks
                 │
       28 PASS / 5 FAIL / 7 N/A
                 │
        5 accepted / 5 quarantined
                 │
            fact parity PASS
                 │
         source manifest FAIL 10/12
                 │
        Finance full-settlement BLOCK
```

**There is no contradiction here.** Five accepted facts can be accurate while the source is incomplete; the total of 27,000 is an accepted-only sum, not the full-window total.

### 28.1. READY_WITH_LIMITATIONS Is Never Enabled Automatically

The sample Java code only emits `READY/BLOCK/UNKNOWN`. The enum includes `READY_WITH_LIMITATIONS` so the design has a place for an approved policy, **not** to automatically let Ops view data simply because "accepted rows exist." A limited release requires approval, effective time, purpose, access controls, fact parity, and non-waivable rules.

## 29. Designing the API or Message Contract

Sample event-level result sent over a queue or persisted:

```json
{
  "schema_version": "quality.result.v1",
  "result_id": "dq-run-W0-v1/E003/required.customer/v1",
  "context": {
    "run_id": "dq-run-W0-v1",
    "source_snapshot_id": "snap-W0-v1",
    "tenant_id": "T1",
    "source_system": "ORDER_API",
    "rule_set_version": "dq-rules-v1",
    "normalization_version": "trim-ascii-v1",
    "evaluated_at": "2026-12-10T10:18:00Z"
  },
  "subject": {
    "kind": "EVENT",
    "event_id": "E003"
  },
  "rule": {
    "id": "required.customer",
    "version": "v1",
    "dimension": "COMPLETENESS",
    "severity": "BLOCKING"
  },
  "outcome": "FAIL",
  "measurement_status": "FINAL",
  "reason_code": "MISSING_CUSTOMER",
  "evidence_ref": "restricted://demo/dq-run-W0-v1/E003",
  "digest": "sha256:DEMO-E003"
}
```

Do not treat this JSON as a complete production schema: source manifest ID, schema/ref versions, policy/evaluator build, event key namespace, and actual cryptographic digests must be added or referenced via an immutable context manifest. `result_id` is only a human-readable example; production should use an opaque idempotency key or canonical encoding to avoid delimiter collisions.

### 29.1. Compatibility During Schema Evolution

- Add optional fields with clear semantic defaults, never defaulting to PASS.
- Changing a field's meaning requires bumping `schema_version`.
- The rule catalog has `effective_from`; do not rewrite historical results.
- Consumer parsers encountering an unknown outcome enum must return **UNKNOWN/REJECT**, never default to PASS.
- Versioned codecs must preserve `BigDecimal/Long`, UTC timestamps, and null/missing semantics.
- Round-trip serialization/deserialization tests are required for context and results.

### 29.2. Do Not Store Java Objects Using Native Serialization as a Long-Term Contract

Java `Serializable` is generally unsuitable as a cross-language contract or versioned event log. You may choose JSON Schema, Avro, Protobuf, or a typed schema registry depending on infrastructure, but you must specify **field presence, enum evolution, privacy classification, and backward compatibility**. This lesson does not mandate a specific library.

## 30. Error Handling and Operational Monitoring

| Scenario | Correct Status | Action |
|---|---|---|
| Customer nonblank, rule final | PASS | Proceed |
| Customer blank | FAIL/MISSING_CUSTOMER | Quarantine and RCA |
| Email NULL when SUBMITTED | NOT_APPLICABLE | Do not increment failure count |
| Status NULL so email requirement unknown | UNKNOWN | PENDING/dependency failure |
| Reference timeout | ERROR/MISSING_MEASUREMENT | Retry, alert Platform, never PASS |
| Unverified manifest | UNKNOWN/UNTRUSTED_EVIDENCE | Do not pass source completeness gate |
| Mandatory rule failed to execute | MISSING_REQUIRED_RULE_RESULTS | PENDING/BLOCK |
| Rule returns PASS on provisional input | Invariant violation | Reject result |
| Source expected 12 / observed 10 | FINAL+FAIL | Source incident |
| Fact parity mismatch | FAIL | BLOCK consumer publication |
| Approved limited-use waiver | Original FAIL preserved | Scope/expiry-specific gate |
| Same result ID, different digest | RESULT_ID_CONFLICT | Quarantine result revision |
| Collector missing metrics despite closed expected run | MISSING_MEASUREMENT | Monitor the monitor |

### 30.1. Layer-by-Layer Monitoring

- **Ingestion:** expected partitions, raw attempts, source received unique, conflicts/retries.
- **Execution:** evaluator successes/errors/timeouts, rule coverage, latency, retries.
- **Measurement:** FINAL/PROVISIONAL/MISSING/UNTRUSTED distribution, stale versions.
- **Quality:** outcomes per rule/cohort, unknown rate, quarantine rate, dedup impact.
- **Publication:** accepted→fact key/value parity, consumer readiness revisions.
- **Operations:** incident age, owner ACK, evidence access, retention expiry.
- **Governance:** rule/schema/reference/policy version drift, waiver expiry.

A quality dashboard showing "0 failed" when the collector is dead is a monitoring failure; an **expected evaluation schedule/manifest** is required to detect missing observations.

## 31. Risks in Parallelism and Streaming

### 31.1. Context Pinning Across Workers

With multiple Java workers, propagate **one immutable evaluation context** to all partitions. Never let worker A receive rule v1 while worker B receives rule v2 within the same result namespace. If a reference cache reloads mid-job, pin the snapshot ID and verify its digest.

### 31.2. Out-of-Order and Late Events

For streaming:

- `EventSubject` must be tied to an event-time window.
- Metrics have **revision/finality** (`PROVISIONAL→FINAL`).
- Valid late events can create a **new metric revision**, never silently overwriting old FINAL numbers.
- Cross-window uniqueness needs state/indexes with explicit TTL and correction handling.
- Source completeness comes from an **expected manifest/schedule**, not merely the count of stream events seen so far.

### 31.3. At-Least-Once Delivery and Exactly-Once Effects

An event may be delivered multiple times. `runId,eventId,ruleId` requires idempotent output semantics; fact publication needs transactions/unique constraints or an outbox to prevent **double effects**. Transport exactly-once delivery does not replace an idempotent business ledger.

### 31.4. Memory and Result Cardinality

With 100 million events × 20 rules, storing every `CheckResult` for every PASS can produce billions of rows. Strategies:

- Store aggregate metrics for PASS per cohort, with digest and coverage.
- Store per-event FAIL/UNKNOWN/evidence refs per retention policy.
- Retain authoritative decisions/key lineage as required.
- Use streaming reductions and partitioned state.
- Use sampling only for approved **observability/exploratory** purposes, never skipping full hard checks.

**Do not save storage by discarding all FAIL event keys**; otherwise you cannot accurately fix or replay the affected records later.

## 32. Correctness of Result Aggregation

In a multi-rule system, a metric:

```text
passRate = pass / applicable
```

is meaningful only when:

1. `applicable` is defined and counted separately, excluding N/A.
2. UNKNOWN/ERROR are counted and displayed separately.
3. Rule observations are not inflated by delivery retries.
4. Schema/rule versions match within the metric scope.
5. Missing source groups/partitions are not dropped.
6. Denominator=0 is reported as N/A or unknown per policy.
7. Numerators/denominators are summed before rounding, rather than taking an unweighted average of partition ratios.

### 32.1. Example of Wrong Averaging When Partition Sizes Differ

P0 has 1,000 events, 990 PASS (99%); P1 has 10 events, 5 PASS (50%).

Unweighted average of the two ratios:

\[
(99\% + 50\%)/2 = 74.5\%
\]

whereas the true **weighted global pass rate** is:

\[
\frac{990+5}{1000+10}
=\frac{995}{1010}
\approx 98.5149\%.
\]

Both can be valid metrics if they serve **different purposes** (unweighted partition health vs. event-weighted global pass), but they must not share the same `passRate` name. Keeping **raw numerators/denominators** is required to roll up accurately.

### 32.2. Do Not Mix Currencies in SUM

If both VND and USD exist, do not compute `SUM(amount_minor)` across the whole dataset and call it total money. `Metric`/`Parity` must retain `currency_code`, minor-unit scale, and exchange-rate/reference version if converted. The fixture is VND-only, so the total of 27,000 has clear meaning.

## 33. Ensuring Reproducible Decisions

A **replay manifest** can include:

```yaml
evaluation:
  run_id: dq-run-W0-v1
  source_snapshot_id: snap-W0-v1
  tenant: T1
  source: ORDER_API
  consumer: Finance
  window_utc:
    start: 2026-12-10T10:00:00Z
    end: 2026-12-10T10:10:00Z
  source_cutoff: 2026-12-10T10:16:00Z
  evaluated_at: 2026-12-10T10:18:00Z
  manifest:
    ref: manifest-W0-v1
    closed: true
    verified: true
    expected: {P0: 6, P1: 6}
  grain:
    event_id: tenant+source+event_id
    business_key: tenant+source+normalized_order+event_kind
  semantics:
    schema_version: orders-schema-v1
    rules_version: dq-rules-v1
    normalization_version: trim-ascii-v1
    reference_snapshot: merchant-ref-v1
    evaluator_build: quality-evaluator-build-v1
  evidence:
    level: restricted_event_refs
  source_observation:
    observed: 10
    expected: 12
    outcome: FAIL
  consumer_gate:
    policy: finance-full-source-v1
    readiness: BLOCK
```

**This is a sample manifest, not a file on disk.** A production design needs digests/signatures, access controls, policy approvals, code/container hashes, exact timezone/retention, and source retry metadata.

## 34. Java–SQL Compatibility Requires Cross-Testing

Several differences:

| Scenario | Java | PostgreSQL |
|---|---|---|
| Empty string | `""` | `''` is not SQL NULL |
| Nullable boolean | `Boolean null`; auto-unbox can NPE | SQL boolean NULL → UNKNOWN |
| Whitespace trim | `String.strip()` uses Unicode whitespace | `BTRIM(text)` trims DB spaces by default |
| Amount | `Long` / `BigDecimal` | `BIGINT` / `NUMERIC` |
| Date/time | `Instant` | `TIMESTAMPTZ`, display depends on session timezone |
| Null-safe equality | `Objects.equals(a,b)` | `IS NOT DISTINCT FROM` |
| Distinct null | `Set` can hold one null | `COUNT(DISTINCT expr)` ignores NULL; GROUP BY groups NULLs |
| Rounding | Explicit `RoundingMode` | DB-specific `ROUND(NUMERIC,scale)` |
| JSON absent vs. literal null | Decoder/model presence flags | `jsonb ? key` vs. `->>` |
| Decimal money | Never use `double` for authoritative amount | Never use floating-point for financial parity |

Test **semantic equivalence**, **rule applicability**, **denominators**, and **reason codes**—not just PASS counts. If normalization differs on Unicode source bytes, false duplicates or false missing keys can appear.

## 35. Test Design: Unit, Integration, Property, and End-to-End

Four tiers:

1. **Unit tests:** constructors, enums, requiredness, conditional applicability, null/blank, denominators.
2. **Integration tests:** SQL–Java fixture counts, source manifest, source→decision→fact key parity, reference pinning.
3. **Property/metamorphic tests:** permuting event order does not alter outcomes; benign delivery retries do not inflate unique counts; changing an accepted event's amount triggers parity mismatch.
4. **End-to-end:** queue retries, transaction/outbox, consumer approval/readiness, late corrections, alerts, and audits.

### 35.1. Invariants That Should Be Tested

```text
sum(outcome counts for rule) = total rule results
PASS + FAIL + WARN + UNKNOWN + ERROR + NA
    = number of evaluated subject-rule pairs

accepted + quarantined + pending
    = observed distinct source event IDs

source expected != source observed
    can coexist with 100% decision coverage

accepted fact key set
    == accepted event key set
    AND exact values equal
    only for parity PASS

FINAL + FAIL is valid
MISSING_MEASUREMENT + PASS is invalid
UNKNOWN dependency != NOT_APPLICABLE

one run + one source snapshot + pinned versions
    → deterministic result under same evaluator semantics
```

If tests only assert `result!=null` or "no exception thrown," business semantics remain unverified.

## 36. 75-Case Test Matrix

| ID | Scenario | Expected |
|---|---|---|
| J01 | Context has blank runId | Reject |
| J02 | Missing source snapshot ID | Reject |
| J03 | windowStart ≥ windowEnd | Reject |
| J04 | sourceCutoff before windowEnd in final fixture | Reject |
| J05 | evaluatedAt before cutoff | Reject in fixture |
| J06 | Negative manifest expected partition count | Reject |
| J07 | Mutate Map after creating Manifest | Does not alter Manifest |
| J08 | Source manifest verified=false | Source UNKNOWN/UNTRUSTED |
| J09 | Manifest closed=false | Source UNKNOWN |
| J10 | Manifest P0=6,P1=6 | Expected unique 12 |
| J11 | Raw P0=6,P1=4 | Observed unique 10 |
| J12 | Source completeness | 10/12=0.833333 |
| J13 | Source gap count | 2, no fabricated event IDs |
| J14 | Unexpected observed partition P2 | Source FAIL |
| J15 | Missing expected partition | Count=0 and source FAIL |
| J16 | Expected=0/observed=0 | N/A/EMPTY_VALID requires policy |
| J17 | Expected=0/observed>0 | FAIL |
| J18 | 10 rows × 4 rules | 40 CheckResults |
| J19 | Total PASS | 28 |
| J20 | Total FAIL | 5 |
| J21 | Total N/A | 7 |
| J22 | Total UNKNOWN in fixture | 0 |
| J23 | Customer E003 blank-only | FAIL MISSING_CUSTOMER |
| J24 | Customer E001 nonblank | PASS |
| J25 | Amount E005 NULL | FAIL MISSING_AMOUNT |
| J26 | Amount SALE=0 in variant | FAIL INVALID_SALE_AMOUNT |
| J27 | Negative SALE amount | FAIL INVALID_SALE_AMOUNT |
| J28 | Email E001 SUBMITTED NULL | NOT_APPLICABLE |
| J29 | Email E004 FULFILLED NULL | FAIL |
| J30 | Email E002/E008 FULFILLED nonblank | PASS |
| J31 | Email FULFILLED denominator | 3 |
| J32 | Email fulfilled pass count | 2 |
| J33 | Email rate | 2/3=0.666667 |
| J34 | Status NULL | Email applicability UNKNOWN |
| J35 | Status invalid enum | Email applicability UNKNOWN |
| J36 | Unsupported event kind | Amount/uniqueness UNKNOWN |
| J37 | Duplicate O007 E007/E009 | Two FAILs |
| J38 | Distinct source event IDs | 10 |
| J39 | Raw same-ID duplicate appears at canonical stage | Precondition failure; no silent dedup |
| J40 | Missing order ID | FAIL MISSING_BUSINESS_KEY |
| J41 | Whitespace-only order ID | Semantic missing |
| J42 | Source tenant differs from ctx | Scope reject |
| J43 | Event time outside window | Scope reject in demo |
| J44 | PASS with MISSING_MEASUREMENT | Constructor reject |
| J45 | FAIL missing reason | Constructor reject |
| J46 | UNKNOWN missing reason | Constructor reject |
| J47 | ERROR missing reason | Constructor reject |
| J48 | PASS with failure reason | Constructor reject |
| J49 | NOT_APPLICABLE counted as PASS | Reject semantics |
| J50 | Missing required rule result | Row PENDING |
| J51 | Unknown mandatory dependency | Row PENDING |
| J52 | Blocking FAIL on one rule | Row QUARANTINED |
| J53 | E003,E004,E005,E007,E009 | 5 quarantined |
| J54 | E001,E002,E006,E008,E010 | 5 accepted |
| J55 | Decision coverage | 10/10=100% |
| J56 | Source coverage vs. decision coverage differ | 10/12 vs. 10/10 |
| J57 | Accepted fact count | 5 |
| J58 | Accepted fact amount VND | 27000 |
| J59 | Accepted→fact key/value parity | PASS |
| J60 | Fact missing accepted key | Parity FAIL |
| J61 | Fact adds quarantined key | Parity FAIL |
| J62 | Fact amount mismatch | Parity FAIL |
| J63 | Fact currency mismatch | Parity FAIL |
| J64 | Duplicate accepted business key | Reject materialization |
| J65 | Aggregate PASS but source missing | Finance BLOCK |
| J66 | One hard rule FAIL despite many PASSes | Do not READY |
| J67 | Reference connector timeout | ERROR/MISSING_MEASUREMENT |
| J68 | Collector did not run | MISSING_MEASUREMENT, not zero failures |
| J69 | Same result identity / different digest | Conflict, not overwrite |
| J70 | Rule set version changes | New comparison/version |
| J71 | Reference snapshot changes | Re-evaluate impacted rules |
| J72 | Reorder input events | Same key-level outcomes |
| J73 | Late source correction | New revision, preserve historical cutoff |
| J74 | Redacted result contains raw email | Privacy test FAIL |
| J75 | Limited-use waiver expired | No READY_WITH_LIMITATIONS |

### 36.1. Input-Transformation Tests

Important property/metamorphic tests:

- **Permutation invariance:** Reordering the 10 events must not change key-level `CheckResult` or the accepted key set.
- **Retry invariance:** Adding an identical delivery retry in raw transport must not increase canonical source event count, though attempt count increases.
- **Conflict sensitivity:** Adding a delivery with the same ID but different amount must cause **upstream identity FAIL**, rather than picking a winner automatically.
- **Manifest sensitivity:** Raising expected P1 from 6 to 7 while observed stays 4 → source gap grows from 2 to 3; per-row field outcomes do not change on their own.
- **Version sensitivity:** Changing status normalization or reference snapshot must produce a distinct context/version.
- **Idempotent replay:** Same snapshot/rules/reference should yield identical results and evidence digests (if canonical hashing is deterministic).
- **Denominator invariance:** Adding SUBMITTED events with NULL email must not increase the failure count of `required.fulfilled_email`, though source population and other rule counts can increase.

Do not limit tests to the fixture numbers; include tests for non-ASCII whitespace, timezone transitions, nullability, overflows, concurrent workers, and stale evidence.

## 37. 20 Practice Exercises with Solutions

### 37.1. Exercise A — What Information Does a Boolean Omit?

A DTO returns `CheckResult(success=true, message="OK")`. Identify five pieces of information that cannot be audited.

**Answer A:** At least: `runId/sourceSnapshotId`, `subject key/grain`, `rule ID/version`, `measurement status/evidence`, `applicability`, `as-of/window`, `reason/severity`, and `consumer policy`. Owner and normalization/reference version can also be added. You cannot infer data readiness from this boolean.

### 37.2. Exercise B — Outcome Differs from Measurement Status

The evaluator succeeds and finds E003 missing customer. Which `Outcome` and `MeasurementStatus` are correct?

**Answer B:** `Outcome.FAIL`, `MeasurementStatus.FINAL`, reason `MISSING_CUSTOMER`. The fact that the evaluator finished does not turn FAIL into PASS.

### 37.3. Exercise C — Dead Collector

On schedule, metric `source_receipt` should exist, but the collector failed to start and produced no rows.

**Answer C:** Record `MISSING_MEASUREMENT` (and typically `Outcome.UNKNOWN/ERROR`), alert Platform. Never `COALESCE(missingCount,0)` to report 0 errors and PASS.

### 37.4. Exercise D — Context Missing Reference Snapshot

A rule checks whether a merchant is valid at event-time, but the context only records `sourceSnapshot`, without `referenceSnapshot`.

**Answer D:** Join/reference results cannot be accurately reproduced after the merchant registry changes. Pin `referenceSnapshotId` and effective-date/correction semantics, or the rule result must be UNKNOWN without evidence.

### 37.5. Exercise E — Conditional Email

In the fixture there are three `FULFILLED` events, two with email values and one NULL; seven `SUBMITTED` events have NULL email.

**Answer E:** The email rule has PASS=2/FAIL=1/NA=7, applicable denominator 3, completeness `2/3≈66.6667%`. Do not label the seven `NA` events as PASS or FAIL.

### 37.6. Exercise F — NULL Status

A new event has `statusCode=NULL`, email NULL, and valid customer/amount/order.

**Answer F:** Email applicability is `UNKNOWN_DEPENDENCY_STATUS`, **not N/A**; row disposition is `PENDING` under the sample policy. Production may also have a dedicated `MISSING_STATUS` rule yielding FAIL/quarantine, but never ACCEPT.

### 37.7. Exercise G — Four Rules × Ten Events

The fixture has 10 events and four checks, one of which is N/A for seven events. What are the total outcomes?

**Answer G:** 40 observations consisting of **28 PASS, 5 FAIL, 7 NOT_APPLICABLE**, UNKNOWN=0/ERROR=0. N/A is still an evidence-backed applicability evaluation result.

### 37.8. Exercise H — Source Expected vs. Raw Observed

Manifest verified P0=6/P1=6; raw P0=6/P1=4.

**Answer H:** Expected=12, observed=10, gap=2 in P1, coverage `10/12≈83.3333%`, source FAIL. Do not fabricate two CheckResults for unknown event IDs.

### 37.9. Exercise I — Distinct Failed Events

There are 5 rule failures; in a variant, E003 also fails a second rule. What are total violations and unique failed events?

**Answer I:** Violations become **6**, while unique failed events remain **5** (assuming no additional failing event is created). This is why per-rule occurrences and `COUNT(DISTINCT eventId)` must be distinguished.

### 37.10. Exercise J — Accepted-Only Facts

Accepted events are E001, E002, E006, E008, E010; amounts are 1000, 2000, 6000, 8000, 10000 VND minor respectively.

**Answer J:** **5 fact keys**, total **27000 VND minor**. Exact parity on the accepted scope passing does not prove the authoritative total across all 12 expected events.

### 37.11. Exercise K — Fact Has Right Row Count but Wrong Keys

Accepted IDs are five events; the fact table replaces E001 with quarantined E009.

**Answer K:** `COUNT=5` still matches, yet exact parity FAILS: missing E001 and extra E009. Use exact business event identity/key-value comparison, not just COUNT/SUM.

### 37.12. Exercise L — Which CheckResult Is Invalid?

`Outcome.PASS`, `MeasurementStatus.MISSING_MEASUREMENT`, reason NULL.

**Answer L:** The constructor must reject it because **PASS requires FINAL evidence**. Missing metrics cannot claim success.

### 37.13. Exercise M — Mutable Map Inside a Record

You pass a `HashMap<String,Integer>` into `Manifest` and later mutate `P0=999`.

**Answer M:** If the record only holds the reference, the context gets mutated. Use `Map.copyOf` for immutable keys/values and validate in the constructor; nested mutable objects need deep copies or value types.

### 37.14. Exercise N — Comparing Rule v1 vs. v2

The source snapshot is unchanged; v2 applies different Unicode blank detection than v1. Missing customer counts increase.

**Answer N:** That reflects a **change in rule semantics/normalization version**, not proof that the source deteriorated. Keep v1 and v2 results separate, run a compatibility diff, and compare on the same source snapshot.

### 37.15. Exercise O — Finance Readiness

All 10 raw events have decisions, 5 accepted facts reconcile accurately; verified expected is 12 and 5 are quarantined.

**Answer O:** **Finance BLOCK** due to source gap 2 and unresolved hard rule failures, even though decision coverage is 100% and accepted→fact parity PASSes.

### 37.16. Exercise P — Weighted vs. Unweighted Metrics

Partition A has 990/1000 PASS, partition B has 5/10 PASS.

**Answer P:** Unweighted mean of partition rates is 74.5%; event-weighted global rate is `995/1010≈98.5149%`. Give clear metric names and denominators; do not mix them when rolling up.

### 37.17. Exercise Q — Reference Service Error

Merchant lookup times out so no reliable match count exists. A developer returns `REFERENCE_NOT_FOUND` for every row.

**Answer Q:** Wrong root cause. Return `ERROR/UNKNOWN` with `MISSING_MEASUREMENT` or `UNTRUSTED_EVIDENCE` and `REFERENCE_UNAVAILABLE`. Only return `REFERENCE_NOT_FOUND` after querying a verified reference snapshot with genuinely zero matches.

### 37.18. Exercise R — Reducing Storage for 100 Million Per-Event PASSes

There are 100 million events × 20 rules/day; you want to reduce result storage costs.

**Answer R:** You can store aggregate per-rule PASS counts, snapshot/coverage hashes, versioned decisions, and restricted FAIL/UNKNOWN event evidence; avoid duplicate payload copies. **Do not drop full hard-gate evaluation or affected key evidence** solely to save storage; choose retention per remediation/audit/privacy policies.

### 37.19. Exercise S — Does a Waiver Change Outcome?

Ops is allowed to preview the accepted-only subset for one hour, even though source completeness FAILED.

**Answer S:** Keep the source result **FAIL**; add a waiver/governance record with purpose, scope, approvers, expiry, and non-waivable gates. Only the consumer gate may emit `READY_WITH_LIMITATIONS` if policy actually permits it; never mutate FAIL into PASS.

### 37.20. Exercise T — Designing a Replayable Event Schema

Someone proposes storing only `ruleId,eventId,failed`. Add the minimum fields required to replay a decision.

**Answer T:** You need `runId,tenant/source,sourceSnapshotId,event grain,ruleVersion,normalizationVersion,schema/reference snapshots,window/asOf,measurementStatus,outcome,reasonCode,evidenceRef/digest,observedAt,policy/evaluator build`, and revision identity; consumer decisions must be separate records. If any source, rule, as-of, or reference factor cannot be reconstructed, old results cannot be fully audited.

## 38. Runbook for Deploying a Java Rule Engine

1. **Lock business scope:** source, consumer, data product, six dimensions, and hard gates.
2. **Lock business grain:** event ID/tenant/source, business key, CDC/revision semantics.
3. **Attach immutable source snapshot:** raw manifests, provenance, expected partitions, as-of/cutoff.
4. **Create `EvaluationContext`:** runId, schema/rules/normalization/reference versions, owners, and policy.
5. **Verify input integrity:** canonical event IDs, payload conflicts, source scope, event window, hashes.
6. **Load `RuleSpec` catalog:** version, severity, applicability, denominator, reason codes.
7. **Evaluate each rule:** typed result, never a single boolean success.
8. **Separate NOT_APPLICABLE and UNKNOWN:** only N/A with proof of non-membership in scope.
9. **Separate field-null from source-missing events:** source manifest gets its own aggregate result.
10. **Emit immutable `CheckResult`:** subject, versions, outcome, measurement status, evidence ref.
11. **Aggregate `RuleRollup`:** PASS/WARN/FAIL/UNKNOWN/ERROR/N/A with proper denominators.
12. **Classify `RowDecision`:** ACCEPTED/QUARANTINED/PENDING; missing rules never ACCEPT.
13. **Preserve all violations:** primary reason may be picked, without dropping secondary failures.
14. **Materialize accepted-only facts:** exact keys, decimal amounts/currencies, no duplicate business grain.
15. **Reconcile accepted→fact:** key/value/currency parity and publication revision.
16. **Reconcile manifest→raw:** expected partitions, missing/extra, and on-time/eventual snapshots.
17. **Apply `ConsumerGate`:** policy/version/hard constraints; waivers enforce scope/expiry.
18. **Persist via transaction/outbox:** idempotency key + immutable revisions, conflict detection.
19. **Operate monitoring:** collector health, unknown/stale/error metrics, quarantine/retry, latency.
20. **Run regression:** 75-case test matrix + SQL/Java equivalence + concurrent/late events.
21. **Practice replay:** authoritative source fix, pinned versions, new result revision, consumer ACK audit.
22. **Review cost and privacy:** aggregate pass, restricted failure evidence, retention, and access controls.

### 38.1. End-of-Window Illustrative Scorecard

```text
Run             dq-run-W0-v1
Source snapshot snap-W0-v1
Tenant/source   T1 / ORDER_API
Consumer        Finance
As-of           2026-12-10T10:18:00Z
Manifest        CLOSED, VERIFIED

Source:
  expected unique events     12
  observed unique events     10
  missing by count            2
  receipt                    83.3333%
  measurement                FINAL
  outcome                    FAIL

Per-event checks:
  count                      40
  PASS                       28
  FAIL                        5
  NOT_APPLICABLE              7
  UNKNOWN/ERROR               0

Decisions:
  accepted                    5
  quarantined                 5
  pending                     0
  decision coverage          10/10

Accepted fact:
  exact event keys            5
  total VND minor             27000
  key/value parity            PASS

Consumer:
  Finance readiness          BLOCK
  blockers                   SOURCE_NOT_COMPLETE,
                             CRITICAL_ROW_FAILURE
```

## 39. Pitfalls to Avoid

| Pitfall | Why It Is Wrong | Right Approach |
|---|---|---|
| Single `success` boolean across all layers | Hides execution/rule/readiness | Separate enums/records |
| `job COMPLETED → dataset READY` | Job may have found FAILs | Separate consumer gate |
| `Outcome.PASS` with missing evidence | Fake green dashboard | Constructor invariant |
| Treating `NULL/UNKNOWN` as PASS | Missing proof | Fail-closed with reason |
| Using `NOT_APPLICABLE` for NULL status | Mismeasures applicability | UNKNOWN dependency |
| Counting N/A in applicable denominator | Distorts completeness | Roll up each outcome |
| Summing violations as failed event count | One event can fail multiple rules | Distinct affected keys |
| Dividing source completeness by observed | Artificially 100% | Verified expected manifest |
| Fabricating fake event rows for source gaps | Invents identity/evidence | Missing-count aggregate |
| Counting raw attempts as distinct event IDs | Retries inflate population | Identity canonicalization |
| Failing to pin source snapshot | Replay breaks | Immutable source ID |
| Failing to pin rule/normalization/ref versions | Results become incomparable | Versioned context |
| Mutable Map inside a record | Context mutates mid-run | Defensive copy |
| Timestamping each rule with `Instant.now()` | Inconsistent as-of | Inject context clock |
| Directly unboxing nullable Boolean | NPE / lost unknown state | Explicit tri-state |
| Treating `String.strip` as identical to `BTRIM` | Unicode differences | Cross-runtime tests |
| `Long` amount ignoring currency/overflow | Financial parity breaks | Minor units/currency/checked arithmetic |
| Connector error recorded as field FAIL | Routes RCA to wrong owner | ERROR/UNKNOWN measurement |
| Optional email NULL marked as failure | False quarantine | Conditional applicability |
| Missing mandatory result still ACCEPTED | Silently skipped checks | PENDING |
| Keeping only primary reason | Loses concurrent defects | All violations |
| Storing only aggregate PASS rate | Cannot remediate failed events | Restricted per-key evidence |
| Logging raw email/customer | Privacy leak | Evidence refs/redaction |
| `ON CONFLICT DO NOTHING` everywhere | Masks changed results | Compare digest/version |
| Checking only fact counts | Keys/values can offset | Exact parity |
| Summing VND and USD amounts together | Loses numeric meaning | Per-currency metrics |
| Unweighted average of partition ratios | Wrong global metric | Sum numerators/denominators |
| Caching across rule versions | Stale quality results | Versioned cache keys |
| Overwriting historical metrics after late fix | Hides on-time breach | Append new revision |
| Treating warnings as PASS for hard privacy | Violates contract | Hard-gate precedence |
| Waiver mutates FAIL into PASS | Breaks audit trail | Separate exception record |
| Not verifying collector ran | Fake zero missing | Monitor of monitor |
| Ignoring unknown enums on deserialization | Dangerous forward compatibility | Reject/UNKNOWN |
| Java unit tests asserting only no-exception | Leaves semantics untested | Exact IDs/reasons/denominators |
| Relying on demo Java instead of storage constraints | Races, duplicate publishing | Unique ledger/transaction/outbox |

## 40. Takeaways

**Designing check result models and evaluation contexts** is the foundation of Data Quality in Java: **`EvaluationContext` fixes the source snapshot, population, as-of, manifest, and versions**; **`RuleSpec` defines meaning, scope, and severity**; **`CheckResult` holds outcome, measurement status, reason, and evidence**; **`MetricRollup` preserves numerators/denominators alongside UNKNOWN/N/A**; **`RowDecision` determines ACCEPTED/QUARANTINED/PENDING**; and **`ConsumerGate` decides READY/BLOCK/UNKNOWN for the intended purpose**.

In the fixture, **12 source events were expected but only 10 arrived**: 40 rule observations yielded **28 PASS, 5 FAIL, 7 NOT_APPLICABLE**. There were **5 accepted and 5 quarantined** events, the accepted-only fact of **5 keys / 27,000 VND** reconciled exactly, yet **source completeness was only 10/12 ≈ 83.33%**, so **Finance remained BLOCK**. That illustrates a vital principle: **evaluation completed, fact subset matches, and full data product is ready** are three distinct conclusions.

A sound model never tries to "paint over" uncertainty green. It **preserves UNKNOWN/ERROR/MISSING_MEASUREMENT**, proves NOT_APPLICABLE, fails closed on hard gates, stores evidence with privacy protection, supports replay when source/rule/reference change, and gives data consumers clarity on **what was checked, what may be used, what must be fixed, and why**.
