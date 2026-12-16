# Designing Accept, Warn, Reject, and Quarantine Policies

**Chapter:** Invalid Data Handling  
**Module:** `DATA_QUALITY`

A pipeline receives 100,000 order records per day. In one batch, 30 rows are missing a delivery note, 8 rows have a region code not yet updated in the reference catalog, 2 rows have an invalid currency code, and 1 payment row shows signs of being resent such that the transaction could be recorded a second time. Should the system **load everything and warn**, **reject the entire batch**, or **hold the suspicious rows for investigation**?

There is no single answer for all data. A missing optional note may be acceptable; a new region code may require a warning and reconciliation; an invalid currency may require rejecting the record; and a transaction with a risk of double charging may require **blocking side effects and quarantining immediately**, even if there is only one case. If the region-code lookup service is failing, the system also **must not conclude that the record is valid** simply because no check failure was returned.

In `DATA_QUALITY`, invalid data handling is the process of turning **check evidence** into a **decision on what is permitted to be done with the data**, at the right scope and time. This requires balancing **completeness, validity, accuracy, consistency, uniqueness, and timeliness**, along with observability, recovery mechanisms, usage rights, and business impact.

This lesson covers four primary actions: **accept (`ACCEPT`)**, **accept with warning (`WARN`)**, **reject (`REJECT`)**, and **quarantine (`QUARANTINE`)**; while separating **undecided states** such as `PENDING` and `CHECK_ERROR`. Learners will build a policy matrix, evaluation workflow, audit trail structure, control metrics, PostgreSQL queries, and Java 17+ examples.

## Learning Objectives

After this lesson, learners can:

1. Distinguish **rule violations**, **severity**, **evidence certainty**, **handling actions**, and **record lifecycle states**.
2. Design **ACCEPT / WARN / REJECT / QUARANTINE** policies by data asset type, intended usage, scope, impact level, and recoverability conditions.
3. Avoid conflating **confirmed invalid**, **suspected**, **missing**, **late**, **not applicable** data, and **check system errors**.
4. Decide when to block **a single record, a group, an entire batch, or a downstream output**, avoiding both dangerous fail-open behavior and unnecessary pipeline halts.
5. Design a **quarantine store that is immutable, access-controlled, and tracks reason, resolution SLA, and provenance**, protecting personal data.
6. Compute **accept, warn, reject, and quarantine** rates with appropriate denominators, keeping `NO_DATA / PENDING / CHECK_ERROR` and expected sources that have not arrived separate.
7. Use PostgreSQL and Java to implement policies with **versioning, deterministic precedence, idempotency, and auditing**.
8. Handle corrections/reprocessing/replays, ensure no duplicate side effects, and verify quality before releasing recovered data.

## 1. The Four Actions Differ in Purpose and Consequence

### 1.1. Action Definition Table

| Action | Does the record enter the **consumption data zone**? | When is it appropriate? | Accompanying requirements |
| --- | --- | --- | --- |
| **ACCEPT** | Yes, per the usage contract. | All **mandatory** conditions pass; source and checks are sufficiently reliable. | Record snapshot, rule version, and minimal evidence. |
| **WARN** | **Possibly**, if policy permits. | Minor error/missing optional field, or a soft signal confirmed **not to prohibit** usage in that context. | Attach warning codes, owner, deadline, and usage restrictions if needed. |
| **REJECT** | Not in outputs requiring standard compliance; may still be stored in raw/audit per policy. | Clear violation of an **unacceptable** rule with no suitable automatic recovery path at ingestion. | Rejection code, evidence, and producer feedback; do not unconditionally delete evidence. |
| **QUARANTINE** | Does not enter primary outputs until released. | Serious suspicion, conflict, enrichment/verification needed, or held for correction/resubmission. | Dedicated quarantine store, review state, SLA, release authority, and reprocessing mechanism. |

**WARN does not mean the record has been proven completely correct.** It is only a decision **permitting conditional use under a specific contract**. A record given WARN in an exploratory report may have to be QUARANTINE when used for payment settlement.

**REJECT does not mean deleting raw.** Storing raw/audit follows retention and privacy rules; in some cases deletion/suppression is legally required rather than keeping data indefinitely just for debugging.

**QUARANTINE is not permanent REJECT.** Quarantine is a **control state and handling workflow** that can lead to `RELEASED`, `CORRECTED_AND_RELEASED`, `REJECTED_AFTER_REVIEW`, or `ERASED_BY_POLICY`; there is no default "auto-release after 24 hours".

### 1.2. WARN Cannot Always Be Published

Examples:

| Record | Context | Possible handling |
| --- | --- | --- |
| Product missing optional description | Exploratory dashboard | WARN and allow use; record completeness issue. |
| Email ownership not verified | Sending newsletter | Do not auto-WARN to send; requires consent and verification per policy. |
| Region code not yet in reference table | Exploratory report | May WARN if the domain allows temporary codes and downstream supports them. |
| Region code not in registry | Generating shipping labels requiring valid codes | QUARANTINE or REJECT per contract. |
| Amount possibly multiplied by 100 due to mapping | Payment ledger | Block publication, QUARANTINE/REJECT, and inspect source. |

The policy must specify **intended usage** and who has authority to decide that a violation may receive only a warning.

### 1.3. Do Not Merge Actions with Measurement States

| Classification | Example values | Question answered |
| --- | --- | --- |
| **Rule result** | `PASS / FAIL / UNKNOWN / NOT_APPLICABLE` | What evidence does an individual rule have? |
| **Evidence state** | `CONFIRMED / SUSPECTED / UNVERIFIABLE` | How reliable is the result? |
| **Severity** | `INFO / LOW / MEDIUM / HIGH / CRITICAL` | How large could the impact be? |
| **Policy action** | `ACCEPT / WARN / REJECT / QUARANTINE` | Where is the data allowed to go? |
| **Processing state** | `PENDING / CHECK_ERROR / PROCESSED` | Have the pipeline and checks finished? |
| **Lifecycle** | `OPEN / UNDER_REVIEW / FIXED / RELEASED / CLOSED` | Which step is the quarantine/incident at? |

A rule returning `UNKNOWN` because the registry is unreachable **is not** `PASS`. Nor is it necessarily a *value* quality `FAIL`; it is a **measurement error** and may block publishing under safety principles.

## 2. Defining Decision Grain and Scope

### 2.1. Action Level Must Be Clear

| Level | Example | How to avoid over-handling |
| --- | --- | --- |
| **Attribute value** | A customer's phone is no longer verified. | Restrict the field/usage; do not necessarily invalidate the entire customer. |
| **Logical record** | An order has an invalid currency. | Reject/quarantine that order; other orders may proceed. |
| **Group/batch** | Batch of 10,000 orders where 500 lack a parent. | Isolate records, or block the batch if missing parents stem from a batch-wide snapshot error. |
| **Partition/source** | A Kafka partition replays all events. | Block side effects and check uniqueness by partition. |
| **Data product/downstream** | Cash collection report must include all banks before 08:00. | Gate the report output, even if some records are already valid. |

**Do not use a single record error rate to replace batch completeness decisions.** In financial reporting, 0.01% missing transactions can block *the entire report* if they affect reconciliation. Conversely, 3% missing product descriptions can be WARN without stopping every pipeline.

### 2.2. Identification Keys and Versions Must Be Accurate

Distinguish:

~~~text
physical_receipt_id  = ID of one delivery receipt; retries may emit multiple times
logical_event_key    = (tenant_id, source_system, event_id)
business_entity_key  = order_id / customer_id / payment_id per contract
source_revision      = version of the same entity/event if business rules allow
processing_run_id    = a single check execution run
source_snapshot_id   = frozen dataset used for the decision
policy_version       = handling rules applied
~~~

If the same logical payment is received three times due to broker retries, there are not necessarily **three invalid payments**. However, if a disbursement command is executed twice, that is a **critical side effect** requiring reconciliation, even though raw data may contain two syntactically valid messages.

**Security scope:** `event_id=123` in two different tenants may be two independent events. Dedupe/quarantine identity must include **tenant and source namespace**.

### 2.3. Boundary Between Raw, Canonical, and Consumption Outputs

~~~text
SOURCE
  |
  v
RAW / LANDING (controlled immutability, provenance, access control)
  |
  +--> PROFILE + VALIDATE (rule results, evidence, snapshot)
            |
            v
       POLICY ENGINE
            |
    +-------+---------+----------+
    |                 |          |
  ACCEPT            WARN      REJECT
    |                 |          |
    +----> CURATED <--+       REJECT AUDIT
            |
            v
       DOWNSTREAM GATES

       QUARANTINE / HOLD (separate store)
            |
       REVIEW / CORRECT
            |
       REVALIDATE -> RELEASE (new version, idempotent)
~~~

This is a conceptual diagram: **record-level decisions** and **batch/product-level gates** can block at multiple points. Only `ACCEPT`/`WARN` per policy may enter curated serving; do not let consumers query the quarantine area directly to "fill in missing data".

## 3. Policy Matrix Based on Risk and Recoverability

### 3.1. Two Key Axes

1. **Consequence severity (impact/severity):** could bad data cause financial loss, expose private data to the wrong party, break relationships, corrupt reports, or only degrade UX?
2. **Certainty/resolvability (evidence/remediability):** is the violation confirmed or only suspected? Is there an authoritative reference, and can it be corrected with auditing?

| Severity | Evidence / handling capability | Illustrative action | Notes |
| --- | --- | --- | --- |
| INFO/LOW | PASS, non-critical issue | ACCEPT or WARN | May still record profile metrics. |
| LOW/MEDIUM | Confirmed FAIL on optional field | WARN per policy | Do not auto-modify raw. |
| HIGH | Confirmed FAIL, must not be published | REJECT | Record reason, notify producer. |
| HIGH/CRITICAL | Suspected bad data needing investigation | QUARANTINE | Hold for reconciliation; do not use for business serving. |
| CRITICAL | Confirmed violation with severe side effect/risk | REJECT + incident, or QUARANTINE + incident per workflow | Prohibit downstream side effects. |
| Any | `CHECK_ERROR` on mandatory rule | HOLD/QUARANTINE or pipeline gate | A check error **does not prove the record failed**. |
| Any | Period `PENDING`, cutoff not reached | Keep PENDING; no final decision yet | Do not auto-count as FAIL. |

This matrix is only a discussion framework. Real policies must be based on **data contracts, regulations, dependency levels, and owner decisions**, and be versioned.

### 3.2. Example Violation Classification

| Rule | Error type | Suggested level | Case-based action | What to verify |
| --- | --- | --- | --- | --- |
| `optional_note_not_null` | Completeness | LOW | WARN | Is the note truly required? |
| `order_currency_allowed` | Validity | HIGH | REJECT/QUARANTINE | Unit mismatch, source contract change? |
| `amount_matches_ledger` | Accuracy | CRITICAL | QUARANTINE, gate report | Reconcile ledger at matching snapshot/as-of. |
| `order_customer_fk_exists` | Consistency/referential | MEDIUM/HIGH | QUARANTINE until parent confirmed | Can parent arrive late? |
| `payment_idempotency` | Uniqueness | CRITICAL if repeated side effect | Block side effect + incident | Physical retry differs from double charge. |
| `delivered_before_deadline` | Timeliness | Use-case dependent | WARN/GATE_FAILED | Does data have a hard deadline? |
| `email_is_authorized_for_marketing` | Usage rights | CRITICAL/mandatory | Do not release for marketing | Permission/consent is not format validation. |

**Do not use this table as a company-wide policy.** The same new region code may be acceptable in analytical reporting but disallowed for generating shipping manifests.

### 3.3. Do Not Offset Critical Errors with Overall Pass Rate

Suppose a batch has:

~~~text
received logical records  = 100000
valid under generic checks = 99999
one confirmed double-charge side effect = 1
generic pass rate = 99.999%
~~~

**A 99.999% rate does not automatically permit releasing the batch.** If policy defines `confirmed_double_charge_count > 0` as a hard gate, the outcome must be **BLOCKED_BY_CRITICAL_RULE**.

Separate:

\[
\text{score or pass rate}\neq\text{release permission}.
\]

A rule with a small weight but a severe violation can block an entire dependent output; it does not need to drag the total score down to 0 to be considered blocking.

## 4. Precisely Defining "Acceptable" and "Must Hold"

### 4.1. ACCEPT: Sufficient Conditions Required

Only ACCEPT when:

- The mandatory rule set for **asset/field/usage** has been defined and executed on the right snapshot.
- Mandatory rules **PASS** or have an approved valid exception.
- There are no legal/consent blocks, identity conflicts, missing critical sources, or critical gate failures.
- There is no `CHECK_ERROR` in checks required by policy to succeed.
- The record has exact **entity grain, identity key, and version** so downstream does not duplicate.

A record-level `ACCEPT` status does not replace **batch-level completeness**: every received record might pass while **an entire other source file never arrived**.

### 4.2. WARN: Conditional Release, Never Silent

WARN must explicitly specify:

~~~text
warning_code     = OPTIONAL_DELIVERY_NOTE_MISSING
impact_scope     = order display; not payment settlement
allow_usage      = analytics, support_search
disallow_usage   = none for this optional field
warning_owner    = data-steward-order
due_date         = (policy-defined, if required)
source_snapshot  = DQ-SNAP-20261205
policy_version   = IH-v1
~~~

If data consumers cannot read warning metadata, WARN can turn into **silent ACCEPT**, causing loss of control. The API/data contract must publish field/record status or maintain a warning ledger and block unauthorized usage.

**Do not promote WARN to ACCEPT simply because the warning is overdue**; escalated remediation may be required.

### 4.3. REJECT: Explicit, Actionable Feedback, and Evidence-Backed

REJECT is appropriate when the defect is confirmed, unusable, and **the source must fix and resubmit**. For example, `currency='??'` in a payment event classified as invalid by contract, or a record lacking a required key so the logical event cannot be identified.

Producer feedback should include **machine-readable error codes**, for example:

~~~text
producer_receipt_ref = ...
decision             = REJECT
reason_code          = CURRENCY_DOMAIN_INVALID
field_path           = /currency
contract_version     = payment-v4
policy_version       = IH-v1
replay_method        = correct-and-resubmit-with-stable-source-identity
~~~

Avoid returning raw values containing PII or secrets. If a value is `NULL` and logical ID cannot be determined, store a safe **receipt reference** for explanation; do not use `hash(NULL)` as a business key.

### 4.4. QUARANTINE: Unreleased, With a Resolution Plan

Quarantine should be used when there is a path to resolution:

- Re-check against an authoritative source or late-arriving parent data.
- Human review on conflicts lacking sufficient evidence.
- Fix mapping/schema via a new version.
- Supply permitted fields from the source and resubmit.
- Reconcile replay/duplicate events and side effects.

Indefinite quarantine without an owner/SLA is **unmanaged data debt**, not a complete control solution.

### 4.5. CHECK_ERROR Does Not Become a "Bad Record Type"

For example, the country code registry times out. The system cannot conclude whether `country='VN'` is right or wrong. If the rule is mandatory:

~~~text
rule_outcome    = UNKNOWN
evaluation_state = CHECK_ERROR
decision_state  = HOLD_FOR_RETRY / CHECK_ERROR
publish_allowed = FALSE
~~~

Under a safety-first policy, records can be temporarily held in technical quarantine or a **bounded** retry queue. Do not add those records to `invalid_count` as confirmed data defects; report `check_error_count` separately.

## 5. Precedence-Ordered Decision Policy

### 5.1. Collect All Evidence Before Taking Action

Each rule produces a result of the form:

~~~text
rule_id / rule_version
rule_outcome: PASS | FAIL | UNKNOWN | NOT_APPLICABLE
evidence_state: CONFIRMED | SUSPECTED | UNVERIFIABLE
severity: INFO | LOW | MEDIUM | HIGH | CRITICAL
failure_mode / field_path
is_mandatory
is_hard_gate
suggested_action
source_snapshot_id / observed_at
reason_code / evidence_ref
~~~

Do not let whichever rule runs first decide the outcome for the batch or record. When there are **2 warnings and 1 critical violation**, the outcome must follow a **defined precedence order**, regardless of the order returned by JDBC/Kafka/SQL.

### 5.2. Illustrative Deterministic Order

1. **SUPPRESSION / usage rights / security gate**: approved deletion/processing-restriction orders must be enforced first; do not allow other decisions to restore blocked data.
2. **Measurement error or missing mandatory inputs**: `CHECK_ERROR / PENDING / MISSING_MANIFEST` cannot become ACCEPT; preserve an explicit state and do not publish.
3. **Confirmed critical**: block downstream, open incident. Per policy, choose `REJECT` if there is no in-pipeline fix path, or `QUARANTINE` if held for reconciliation.
4. **Confirmed high/medium**: `REJECT` or `QUARANTINE` based on recoverability and downstream impact.
5. **Non-blocking violations**: `WARN` if conditional publishing is permitted.
6. **No violations**: `ACCEPT`, provided separate batch/product gates also pass.

**Precedence does not mean a row only has one reason**: retain **all reason codes** and critical findings, even when the final action is QUARANTINE. If an optional rule encounters a check error without affecting permissibility, policy may allow WARN with an optional-rule check-error marker; **explicitly document which rules are allowed to ignore measurement errors**.

### 5.3. Publishing Gate Differs from Per-Record Action

A batch may have 99,900 ACCEPT/WARN records and 100 REJECT records. If the product contract is "valid order data only, skip invalid orders with complete count reporting", the valid subset may publish **alongside rejected counts and warnings**. But if the product is a **settlement total** requiring 100% of logical payments, the entire report may become `BATCH_GATE_FAILED`.

Do not deliver an **aggregate file missing 100 records** downstream while still reporting "100% completeness" just because all *retained* rows are valid.

## 6. Rules and `DATA_QUALITY` Dimensions

| Dimension | Example rule | What to clarify on failure |
| --- | --- | --- |
| **Completeness** | Order key must not be null; batch must receive complete manifest. | A missing field differs from an entire missing source; NULL differs from explicit clear. |
| **Validity** | Currency enum/format/contract numeric bounds. | Matching regex does not prove entity correctness or intended usage. |
| **Accuracy** | Amount reconciles with ledger; address matches authoritative source. | Confirmed error or missing reference source? |
| **Consistency** | Order/customer relationship valid at the same snapshot. | A late parent may be pending rather than permanently invalid. |
| **Uniqueness** | Each logical payment processed once. | Broker redelivery differs from duplicate business side effect. |
| **Timeliness** | Arrived before deadline; watermark complete. | Do not arbitrarily substitute `ingested_at` for event time. |

**Handling order also depends on measurement**: a record with an invalid currency makes amount reconciliation difficult, but that does not mean the system should conclude the amount is definitely inaccurate. It may record `ACCURACY_UNVERIFIABLE` after `VALIDITY_FAIL` if accuracy requires a valid canonical currency.

### 6.1. Types of NULL to Distinguish

| State | Example | Risk if "backfilled" blindly |
| --- | --- | --- |
| `MISSING` | Producer omitted a mandatory field. | Hides completeness errors. |
| `NOT_APPLICABLE` | Field does not apply to this transaction type. | Triggers false rejects. |
| `EXPLICITLY_CLEARED` | User actively deleted their phone number. | Restores deleted data against semantics. |
| `ERASURE_REQUIRED` | Data rights request demands deletion/restriction. | Violates rights if restored from an old snapshot. |
| `CHECK_ERROR` | Reference lookup failed. | Treats a system error as missing data. |
| `PENDING` | Batch incomplete; expected parent has not arrived yet. | Rejects too early or passes too early. |

A single `NULL` value is insufficient to infer these states. Separate **source contracts and event states** are needed.

## 7. Threshold Design: Error Rates Alone Are Insufficient to Decide

### 7.1. Record Rate, Batch Rate, and Critical Count

Suppose batch A has:

~~~text
eligible logical records    = 10_000
accepted                    = 9_500
warned                      =   300
rejected                    =   150
quarantined                 =    50
confirmed critical records  =     0
~~~

If actions are decided **mutually exclusively** on one logical record and the population is fully evaluated:

\[
10{,}000=9{,}500+300+150+50.
\]

Rates over the evaluated set:

\[
\begin{aligned}
\operatorname{AcceptRate}&=9{,}500/10{,}000=95\%,\\
\operatorname{WarnRate}&=300/10{,}000=3\%,\\
\operatorname{RejectRate}&=150/10{,}000=1.5\%,\\
\operatorname{QuarantineRate}&=50/10{,}000=0.5\%.
\end{aligned}
\]

**Do not treat a 1.5% reject rate as automatically permitting release**. The contract may require under 0.1%, or an entire bank source may be completely missing and absent from the 10,000 received records. Separate gate:

~~~text
publish_allowed =
    all_required_sources_complete
    AND check_error_count = 0
    AND confirmed_critical_side_effect_count = 0
    AND reject_rate <= approved_limit
    AND quarantine_rate <= approved_limit
    AND rule_specific_constraints_satisfied
~~~

Limits are only meaningful when **approved, versioned, and paired with the right denominator**.

### 7.2. Counting Across Different Rules

| Metric | Numerator | Denominator | Trap |
| --- | --- | --- | --- |
| `invalid_currency_rate` | Records with invalid currency. | Records **required to have valid currency**. | Filtering out NULL currencies before measuring to inflate score. |
| `duplicate_receipt_rate` | Extra physical receipts received. | Total receipts. | Not equivalent to double-charge rate. |
| `double_side_effect_count` | Logical payments with verified duplicated side effects. | May report absolute count and total logical payments. | Even one error may block. |
| `customer_fk_mismatch_rate` | Facts missing parent in the right snapshot. | Facts required to reference parent, eligible for check. | Parent may arrive late. |
| `stale_record_rate` | Records violating freshness SLA. | Records **expected ready** before deadline. | Measuring only over records already ready. |
| `check_error_rate` | Rule executions unfinished due to check error. | Expected rule executions. | Do not treat as confirmed data defect. |

### 7.3. Low Volume and Volatile Rates

A new source has 1 REJECT out of 2 records: **50%** rate but high uncertainty. A large source has 1,000 REJECTs out of 1 million records: **0.1%** rate, yet volume and impact may be large.

Report **count, denominator, and support** alongside rates, and evaluate thresholds by severity. When sample size is too small:

- Return `LOW_SUPPORT` for long-term rate inference.
- Route to human review.
- **Do not ignore confirmed critical violations** just because sample count is low.
- Use a Wilson interval or suitable Bayesian model to estimate rates, but never use "smoothing" to hide actions on a specific record.

### 7.4. Hard and Soft Threshold Rules

| Type | Illustrative example | Output |
| --- | --- | --- |
| **Hard field rule** | Payment `idempotency_key` required. | Missing → REJECT/QUARANTINE per contract. |
| **Hard batch gate** | Zero verified duplicate payment side effects. | One case → BLOCK dependent batch/report. |
| **Soft record rule** | Missing optional note. | WARN and create remediation backlog. |
| **Soft batch threshold** | Over 2% WARN on auxiliary codes. | Alert owner; may still publish. |
| **Completeness gate** | Required source manifests must be COMPLETE before cutoff. | PENDING/CHECK_ERROR → do not publish final dataset. |
| **Time-based escalation** | Quarantine unreviewed past SLA. | Escalate; do not auto-ACCEPT. |

## 8. Designing a Durable Quarantine Area

### 8.1. Quarantine Differs from a "Dump Errors Here" Folder

A quarantine store must keep **references to the original**, state, reason, owner, and policy version. Raw data can be stored securely in a separate encrypted repository while the operational table stores only an **opaque reference**.

~~~text
quarantine_id
tenant_id / source_system / logical_event_ref
raw_object_ref / raw_content_hash (when permitted)
source_event_id / source_revision
ingest_run_id / source_snapshot_id / as_of
policy_version / rule_versions
violation_codes / severity / evidence_refs
quarantine_reason / decision_id
first_detected_at / last_checked_at
quarantine_state / retry_count
owner_team / due_at / escalation_at
resolution_type / approved_by / resolved_at
release_event_ref / release_version
~~~

**Do not put personal data, payment secrets, or login tokens in free-form logs**. Hashing low-entropy PII values can also be reversed; real security architecture and access controls are needed—do not treat "hashed" as anonymous.

### 8.2. Quarantine Lifecycle

~~~text
OPEN
  ├─> WAITING_FOR_SOURCE      -- missing parent/reference or correction
  ├─> RETRY_PENDING           -- transient lookup/system problem
  ├─> UNDER_REVIEW            -- requires manual decision
  ├─> CORRECTION_PROPOSED     -- fix exists but not yet rechecked
  └─> ESCALATED               -- SLA breached/high risk

CORRECTION_PROPOSED -> REVALIDATING
REVALIDATING -> RELEASED            (when all checks/gates pass)
REVALIDATING -> OPEN / UNDER_REVIEW (if errors remain)
UNDER_REVIEW -> REJECTED_AFTER_REVIEW
OPEN / UNDER_REVIEW -> ERASED_BY_POLICY (when law/rights require)
~~~

**There is no `OPEN -> RELEASED` transition without re-checking**. If only a parent is added, referential integrity and dependent rules must still be re-verified. When policy changes, recompute under the approved version and preserve the old decision.

### 8.3. Defining Quarantine SLAs

Examples:

| Severity | Target handling (illustrative) | Overdue action |
| --- | --- | --- |
| CRITICAL | Immediate priority per incident response SLA. | Pager/escalation, block side effects. |
| HIGH | Per business SLA, e.g., within business day. | Route to owner/risk review. |
| MEDIUM | Per steward cycle, e.g., 2 business days. | Notify owner and raise priority. |
| LOW | Per backlog planning. | Track trend, count, and age. |

These **are not statutory legal deadlines**; apply dedicated SLAs and avoid auto-releasing on expiration.

### 8.4. Access Governance and Retention

- Separate permissions to **view metadata**, **view payload**, **correct source**, and **approve release**.
- Reviewers should see only minimal data required to decide; sensitive records need masking/redaction.
- Audit every access/state update; apply least privilege.
- Bound retention by asset type and legal requirements; handle **erasure/suppression** across raw, quarantine, and snapshots when required.
- Do not copy invalid payloads into emails/chat/issue trackers without appropriate access controls.
- Cap retry counts and design independent dead-letter/quarantine paths to prevent infinite loops.

## 9. Processing Architecture: Clear Record and Batch Boundaries

### 9.1. Two-Stage Workflow

**Stage 1 — classify record:** for each logical event, run mandatory and soft rules, recording outcomes with evidence. The policy engine derives a **reproducible** final action and records reason codes.

**Stage 2 — gate batch/product:** check manifest completeness, check coverage, accept/warn/reject/quarantine metrics, severity, and SLAs. Decide from this whether the curated dataset or final report can be published.

~~~mermaid
flowchart TD
    A[Receive event by tenant/source, store raw under access control] --> B[Lock logical identity, snapshot, and policy version]
    B --> C{Manifest/check sources complete?}
    C -->|No| D[PENDING or CHECK_ERROR, hold without publishing]
    C -->|Yes| E[Run mandatory + advisory rules]
    E --> F[Collect rule outcomes and evidence]
    F --> G{Erasure/suppression or security gate?}
    G -->|Yes| H[Block usage, apply data rights policy]
    G -->|No| I{Mandatory rule UNKNOWN/CHECK_ERROR?}
    I -->|Yes| J[Technical hold/quarantine, bounded retry]
    I -->|No| K{Critical/high violation?}
    K -->|Yes, needs investigation/fix| L[QUARANTINE + incident/review]
    K -->|Yes, confirmed disallowed error| M[REJECT + producer feedback]
    K -->|No| N{Permitted soft violation?}
    N -->|Yes| O[WARN + restricted usage/reason codes]
    N -->|No| P[ACCEPT]
    P --> Q[Curated staging]
    O --> Q
    Q --> R{Batch/product gates satisfied?}
    R -->|No| S[BLOCK/PENDING: do not publish final release]
    R -->|Yes| T[Idempotent versioned publish]
    J --> U[Recheck / correct / authorized release]
    L --> U
    U --> E
~~~

### 9.2. Do Not Infer ACCEPT from Zero Violation Rows

A `violations` table stores only FAILs. If a query returns zero rows, it could mean:

- All rules genuinely PASSED.
- The check worker has not run yet.
- The lookup service failed.
- The rule registry is missing mandatory checks.
- The source sent no data.

Therefore, maintain an **expected rule manifest** and an `evaluation_state` per rule/run. Only when all mandatory rules have valid results may ACCEPT be inferred.

### 9.3. Do Not Confuse Data Reject with Transport Reject

HTTP 400/422 from an API can be a **synchronous rejection** before acceptance; however, a Kafka/topic ingestion ACK for a message does not mean its content is accepted into the curated domain. Design **physical receipt acknowledgment** and **business processing outcome** separately.

A message successfully saved to raw may have:

~~~text
transport_ack = ACKED
validation_decision = QUARANTINE
curated_published = FALSE
~~~

Conflating ACK with ACCEPT can leave producers unaware that records were quarantined; automatically NACKing every invalid record in an at-least-once queue can cause an unfixable record to be redelivered endlessly.

## 10. Illustrating a Decision Batch

Batch `ORD-20261205-A` has 1,000 logical orders, with both manifest and lookup snapshot COMPLETE. Illustrative rule policy:

| Group | Record count | Key characteristic | Action |
| --- | ---: | --- | --- |
| No violations | 960 | All mandatory checks pass. | **ACCEPT** |
| Missing optional note | 20 | `optional_note` empty; does not affect payment. | **WARN** |
| Clearly invalid currency | 10 | `currency='??'`, no valid mapping. | **REJECT** |
| Customer FK unreconciled | 8 | Parent may arrive late; must wait for verification. | **QUARANTINE** |
| Amount conflicts with ledger | 2 | Potential financial impact; needs investigation. | **QUARANTINE** |
| **Total** | **1,000** | Each logical order has one final action. | |

Result:

\[
\begin{aligned}
\operatorname{AcceptRate}&=960/1000=96\%,\\
\operatorname{WarnRate}&=20/1000=2\%,\\
\operatorname{RejectRate}&=10/1000=1\%,\\
\operatorname{QuarantineRate}&=10/1000=1\%.
\end{aligned}
\]

If batch policy allows `WARN <= 3%`, `REJECT <= 1%`, but **prohibits releasing settlement reports while any amount/ledger conflict remains**, the batch **cannot publish the final financial report**, even though most records are ACCEPT and reject rate is within limit.

### 10.1. Two Outputs to Separate

~~~text
record_output:
    960 ACCEPT
     20 WARN
     10 REJECT
     10 QUARANTINE

product_decision:
    is_complete                 = true
    confirmed_critical_count   = 0
    unresolved_ledger_conflict = 2
    report_publish_state       = BLOCKED_BY_UNRESOLVED_CONFLICT
    nonfinancial_curated_path  = allowed only if its own contract permits
~~~

Do not use `confirmed_critical_count=0` to conclude that the two conflicts are safe: **unconfirmed** is not **disproven**.

### 10.2. Fixing Data Must Change Evidence, Not Arbitrarily Edit Actions

If the 8 customer parents appear in a subsequent snapshot, a revalidation job can move those 8 records from QUARANTINE to ACCEPT after re-checking all required rules. Never simply run `UPDATE action='ACCEPT'` because an earlier check lacked evidence.

For the 2 amount conflicts, verify the authoritative source, compare version/rounding/currency, check for double side effects, and escalate to business teams if needed. They may become **CORRECTED_AND_RELEASED** or **REJECTED_AFTER_REVIEW**, and need not be released together.

## 11. Data Model for Reproducible Policy Execution

To keep the PostgreSQL examples clear, assume each run receives a list of **logical records** for one asset, one snapshot, and one `policy_version`. These SQL statements are training models; production systems need transaction boundaries, access controls, partitioning, and complete run metadata.

### 11.1. Rule Policy Registry

~~~sql
CREATE TABLE dq_handling_rule_policy (
    policy_version TEXT NOT NULL,
    asset_id TEXT NOT NULL,
    rule_id TEXT NOT NULL,
    mandatory BOOLEAN NOT NULL,
    allow_not_applicable BOOLEAN NOT NULL DEFAULT FALSE,
    severity TEXT NOT NULL CHECK (
        severity IN ('INFO', 'LOW', 'MEDIUM', 'HIGH', 'CRITICAL')
    ),
    fail_action TEXT NOT NULL CHECK (
        fail_action IN ('WARN', 'REJECT', 'QUARANTINE')
    ),
    critical_gate BOOLEAN NOT NULL DEFAULT FALSE,
    policy_owner TEXT NOT NULL,
    PRIMARY KEY (policy_version, asset_id, rule_id),
    CONSTRAINT chk_critical_action CHECK (
        NOT critical_gate OR severity = 'CRITICAL'
    )
);
~~~

**Note:** `critical_gate` here requires CRITICAL severity; it does not mean a non-critical rule cannot block due to batch thresholds. A `mandatory=TRUE` rule can also have `fail_action='WARN'` if the business permits violating values but **cannot skip the check**; mandatory means **must run and have a known outcome**, not necessarily must REJECT.

### 11.2. Expected Record Registry and Check Results

~~~sql
CREATE TABLE dq_run_records (
    run_id TEXT NOT NULL,
    policy_version TEXT NOT NULL,
    asset_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    logical_event_key TEXT NOT NULL,
    source_snapshot_id TEXT NOT NULL,
    raw_object_ref TEXT NOT NULL,
    PRIMARY KEY (
        run_id, tenant_id, source_system, logical_event_key
    )
);

CREATE TABLE dq_rule_checks (
    run_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    logical_event_key TEXT NOT NULL,
    rule_id TEXT NOT NULL,
    check_state TEXT NOT NULL CHECK (
        check_state IN ('COMPLETE', 'PENDING', 'CHECK_ERROR')
    ),
    rule_outcome TEXT NOT NULL CHECK (
        rule_outcome IN (
            'PASS', 'FAIL', 'UNKNOWN', 'NOT_APPLICABLE'
        )
    ),
    evidence_state TEXT NOT NULL CHECK (
        evidence_state IN (
            'CONFIRMED', 'SUSPECTED', 'UNVERIFIABLE'
        )
    ),
    reason_code TEXT,
    evidence_ref TEXT,
    evaluated_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (
        run_id, tenant_id, source_system,
        logical_event_key, rule_id
    ),
    FOREIGN KEY (
        run_id, tenant_id, source_system, logical_event_key
    )
    REFERENCES dq_run_records (
        run_id, tenant_id, source_system, logical_event_key
    ),
    CONSTRAINT chk_complete_outcome CHECK (
        (
            check_state = 'COMPLETE'
            AND rule_outcome IN (
                'PASS', 'FAIL', 'NOT_APPLICABLE'
            )
        )
        OR (
            check_state <> 'COMPLETE'
            AND rule_outcome = 'UNKNOWN'
        )
    )
);
~~~

**Important contracts:**

1. `logical_event_key` is verified non-empty per schema or uses an extracted **opaque safe envelope identity** if the payload lacks a business key. Do not share the same string `UNKNOWN` for all records missing a key; they still need distinct receipt identifiers in the error zone.
2. `dq_run_records` must originate from a **finalized run manifest**; do not treat "all records in the table" as the full expected source population. If a source disappears, detect it at the **run/source manifest** first.
3. A run can include multiple tenants/sources, but rule outcomes **must never mix** across tenants or logical keys.
4. `source_snapshot_id` must be consistent with a versioned snapshot per run; simple DDL does not enforce cross-row constraints. Real systems require separate run metadata and validation.
5. `dq_rule_checks` stores only **one final outcome** per record/rule/run. Attempts and failure/retry events should be stored in a separate **audit attempt log**, rather than overwriting and losing history.
6. `evidence_state='SUSPECTED'` does not prove the record is invalid. When rule outcome is FAIL but evidence is unconfirmed, the policy engine can **QUARANTINE for review**, rather than REJECT as a confirmed error.
7. `reason_code` must be a stable machine-readable code, not a string containing PII; `evidence_ref` points to an access-controlled store.

### 11.3. Batch-Level Run Completion Conditions

Example:

~~~sql
CREATE TABLE dq_run_manifest (
    run_id TEXT NOT NULL,
    asset_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    policy_version TEXT NOT NULL,
    source_snapshot_id TEXT NOT NULL,
    period_state TEXT NOT NULL CHECK (
        period_state IN (
            'COMPLETE', 'PENDING', 'CHECK_ERROR', 'NOT_EXPECTED'
        )
    ),
    expected_logical_events BIGINT,
    source_watermark TIMESTAMPTZ,
    published_deadline TIMESTAMPTZ,
    PRIMARY KEY (run_id, tenant_id, source_system),
    CHECK (
        expected_logical_events IS NULL
        OR expected_logical_events >= 0
    )
);
~~~

A **run manifest** only for sources that showed up is not enough to detect a completely missing source. Compare against a **required source registry** by tenant/asset/business period. Periods `NOT_EXPECTED` per an approved schedule are not missing sources; `PENDING` and `CHECK_ERROR` must not be counted as COMPLETE sources.

## 12. PostgreSQL: Checking Policy and Measurement Coverage

### 12.1. Registry Missing Rules or Unreasonable Policy

~~~sql
SELECT
    p.policy_version, p.asset_id,
    COUNT(*) AS configured_rules,
    COUNT(*) FILTER (WHERE p.mandatory) AS mandatory_rules,
    COUNT(*) FILTER (
        WHERE p.severity = 'CRITICAL'
          AND p.critical_gate
    ) AS critical_gate_rules,
    COUNT(*) FILTER (
        WHERE p.fail_action = 'WARN'
          AND p.severity = 'CRITICAL'
    ) AS critical_warn_configurations
FROM dq_handling_rule_policy AS p
WHERE p.policy_version = 'IH-v1'
GROUP BY p.policy_version, p.asset_id;
~~~

`critical_warn_configurations > 0` is a **warning requiring approval**, not necessarily a syntax error: a CRITICAL rule might have `critical_gate=TRUE` blocking separately while `fail_action='WARN'` was accidentally misconfigured. Before releasing a policy, check for **conflicting rules**, minimum mandatory rule counts, and expected asset lists from the business registry.

### 12.2. Detecting Mandatory Rules Missing Results

~~~sql
SELECT
    r.run_id,
    r.tenant_id,
    r.source_system,
    r.logical_event_key,
    p.rule_id,
    COALESCE(c.check_state, 'MISSING_RESULT')
        AS check_state,
    COALESCE(c.rule_outcome, 'UNKNOWN')
        AS rule_outcome,
    p.severity
FROM dq_run_records AS r
JOIN dq_handling_rule_policy AS p
  ON p.asset_id = r.asset_id
 AND p.policy_version = r.policy_version
 AND p.mandatory = TRUE
LEFT JOIN dq_rule_checks AS c
  ON c.run_id = r.run_id
 AND c.tenant_id = r.tenant_id
 AND c.source_system = r.source_system
 AND c.logical_event_key = r.logical_event_key
 AND c.rule_id = p.rule_id
WHERE r.run_id = 'RUN-20261205'
  AND (
      c.rule_id IS NULL
      OR c.check_state <> 'COMPLETE'
      OR (
          c.rule_outcome = 'NOT_APPLICABLE'
          AND p.allow_not_applicable = FALSE
      )
  )
ORDER BY r.tenant_id, r.source_system,
         r.logical_event_key, p.rule_id;
~~~

**Meaning:**

- Start from the **expected rule set**. A rule that did not run produces `MISSING_RESULT`; it is not lost from the report.
- `PENDING` means checking is in progress; do not treat it as `FAIL`.
- `CHECK_ERROR` means measurement system failure; **do not** add it to confirmed data error counts.
- `NOT_APPLICABLE` is only valid if policy allows it per case; a mandatory rule does not automatically apply to every payload if predefined entity-type branches exist.
- This query does not replace checking for **completely missing sources/manifests**: if `dq_run_records` has no records, a batch-level expected source grid is required.

### 12.3. Counts by Check State

~~~sql
SELECT
    r.asset_id, r.tenant_id, r.source_system,
    c.rule_id,
    c.check_state,
    c.rule_outcome,
    c.evidence_state,
    COUNT(*) AS checked_rule_record_pairs
FROM dq_run_records AS r
JOIN dq_rule_checks AS c
  ON c.run_id = r.run_id
 AND c.tenant_id = r.tenant_id
 AND c.source_system = r.source_system
 AND c.logical_event_key = r.logical_event_key
WHERE r.run_id = 'RUN-20261205'
GROUP BY r.asset_id, r.tenant_id, r.source_system,
         c.rule_id, c.check_state, c.rule_outcome,
         c.evidence_state
ORDER BY r.asset_id, r.source_system,
         c.rule_id, c.check_state;
~~~

These are **rule-record pairs**, not counts of invalid logical records. One logical record failing three rules appears **three times** in rule-level totals. To measure affected records, use `COUNT(DISTINCT (tenant,source,logical_key))` or use **record decisions** after finalizing actions.

## 13. PostgreSQL: Deriving Decisions from All Rule Results

### 13.1. Example Action Conventions

In this query:

- `mandatory CHECK_ERROR/MISSING_RESULT/UNKNOWN` → **CHECK_ERROR** and hold the record, never ACCEPT.
- `mandatory PENDING` → **PENDING**.
- `mandatory NOT_APPLICABLE` where policy forbids it → **CHECK_ERROR**.
- `FAIL + evidence=SUSPECTED` or `UNVERIFIABLE` → **QUARANTINE**, not a definitive REJECT.
- `FAIL CONFIRMED + critical_gate` → **QUARANTINE_CRITICAL** for incident/review, blocking publication; this is a **local example decision**—`REJECT` may be used if business policy approves.
- Remaining `FAIL CONFIRMED` follow approved actions: prioritize **QUARANTINE > REJECT > WARN** when one record has multiple violations.
- No FAILs and all mandatory rules have results → **ACCEPT**.

If **confirmed critical** coexists with **any mandatory CHECK_ERROR/PENDING**, return **BLOCKED_WITH_GAPS** so neither the known incident is hidden nor full measurement is pretended.

Rules with `mandatory=FALSE` returning PENDING/CHECK_ERROR **do not block** in this example if their policy permits; production systems should record `OPTIONAL_RULE_CHECK_ERROR` and evaluate policy sufficiency.

### 13.2. Precedence-Ordered Classification Query

~~~sql
WITH evidence AS (
    SELECT
        r.run_id, r.asset_id, r.tenant_id,
        r.source_system, r.logical_event_key,
        r.policy_version, r.source_snapshot_id,
        p.rule_id, p.mandatory, p.allow_not_applicable,
        p.fail_action, p.severity, p.critical_gate,
        c.check_state, c.rule_outcome,
        c.evidence_state, c.reason_code,
        CASE
            WHEN p.mandatory AND (
                c.rule_id IS NULL
                OR c.check_state = 'CHECK_ERROR'
                OR (
                    c.check_state = 'COMPLETE'
                    AND c.rule_outcome = 'NOT_APPLICABLE'
                    AND NOT p.allow_not_applicable
                )
            ) THEN TRUE ELSE FALSE
        END AS required_check_error,
        CASE WHEN p.mandatory
              AND c.check_state = 'PENDING'
             THEN TRUE ELSE FALSE END AS required_pending,
        CASE WHEN c.check_state = 'COMPLETE'
              AND c.rule_outcome = 'FAIL'
             THEN TRUE ELSE FALSE END AS is_fail,
        CASE WHEN c.check_state = 'COMPLETE'
              AND c.rule_outcome = 'FAIL'
              AND c.evidence_state = 'CONFIRMED'
              AND p.critical_gate
             THEN TRUE ELSE FALSE END AS confirmed_critical
    FROM dq_run_records AS r
    JOIN dq_handling_rule_policy AS p
      ON p.policy_version = r.policy_version
     AND p.asset_id = r.asset_id
    LEFT JOIN dq_rule_checks AS c
      ON c.run_id = r.run_id
     AND c.tenant_id = r.tenant_id
     AND c.source_system = r.source_system
     AND c.logical_event_key = r.logical_event_key
     AND c.rule_id = p.rule_id
    WHERE r.run_id = 'RUN-20261205'
      AND r.policy_version = 'IH-v1'
),
by_record AS (
    SELECT
        run_id, asset_id, tenant_id, source_system,
        logical_event_key, policy_version,
        source_snapshot_id,
        COUNT(*) AS configured_rule_count,
        COUNT(*) FILTER (
            WHERE required_check_error
        ) AS mandatory_error_count,
        COUNT(*) FILTER (
            WHERE required_pending
        ) AS mandatory_pending_count,
        COUNT(*) FILTER (
            WHERE confirmed_critical
        ) AS confirmed_critical_count,
        COUNT(*) FILTER (
            WHERE is_fail
              AND evidence_state IS DISTINCT FROM 'CONFIRMED'
        ) AS suspected_fail_count,
        COUNT(*) FILTER (
            WHERE is_fail
              AND evidence_state = 'CONFIRMED'
              AND fail_action = 'QUARANTINE'
        ) AS quarantine_fail_count,
        COUNT(*) FILTER (
            WHERE is_fail
              AND evidence_state = 'CONFIRMED'
              AND fail_action = 'REJECT'
        ) AS reject_fail_count,
        COUNT(*) FILTER (
            WHERE is_fail
              AND evidence_state = 'CONFIRMED'
              AND fail_action = 'WARN'
        ) AS warn_fail_count,
        ARRAY_REMOVE(
            ARRAY_AGG(DISTINCT CASE
                WHEN required_check_error
                    THEN rule_id || ':CHECK_ERROR'
                WHEN required_pending
                    THEN rule_id || ':PENDING'
                WHEN is_fail
                    THEN COALESCE(reason_code, rule_id || ':FAIL')
                ELSE NULL
            END), NULL
        ) AS reason_codes
    FROM evidence
    GROUP BY
        run_id, asset_id, tenant_id, source_system,
        logical_event_key, policy_version,
        source_snapshot_id
)
SELECT
    run_id, asset_id, tenant_id, source_system,
    logical_event_key, policy_version,
    source_snapshot_id,
    reason_codes,
    mandatory_error_count,
    mandatory_pending_count,
    confirmed_critical_count,
    CASE
        WHEN confirmed_critical_count > 0
         AND (
             mandatory_error_count > 0
             OR mandatory_pending_count > 0
         ) THEN 'BLOCKED_WITH_GAPS'
        WHEN confirmed_critical_count > 0
            THEN 'QUARANTINE_CRITICAL'
        WHEN mandatory_error_count > 0
            THEN 'CHECK_ERROR'
        WHEN mandatory_pending_count > 0
            THEN 'PENDING'
        WHEN suspected_fail_count > 0
          OR quarantine_fail_count > 0
            THEN 'QUARANTINE'
        WHEN reject_fail_count > 0
            THEN 'REJECT'
        WHEN warn_fail_count > 0
            THEN 'WARN'
        ELSE 'ACCEPT'
    END AS decision_state
FROM by_record
ORDER BY tenant_id, source_system, logical_event_key;
~~~

### 13.3. Guarantees and Limitations of the Query

1. Starts from `dq_run_records JOIN policy` and **LEFT JOIN checks**, so a missing mandatory rule produces `required_check_error=TRUE`. The query uses `COUNT(*) FILTER` to retain **all reasons** rather than picking only the first error.
2. `confirmed_critical` is confirmed based on `check_state='COMPLETE'`, `rule_outcome='FAIL'`, `evidence_state='CONFIRMED'`, and `critical_gate=TRUE`. A `CHECK_ERROR` row with a serious `reason_code` **is not automatically proof of a critical violation**.
3. When rule outcome is `NOT_APPLICABLE` and policy permits, that rule **does not FAIL the record**. However, applicability conditions must be proven by business attributes, not an arbitrary flag set by the producer to bypass checks.
4. `QUARANTINE_CRITICAL` and `BLOCKED_WITH_GAPS` **are not part of the four general actions**: they are high-risk states; the publishing layer must treat them as **not permitted to publish**.
5. This example policy decides **QUARANTINE before REJECT** when a record has two different violations. This choice retains the record for review; an organization may prioritize REJECT for confirmed unfixable violations. Precedence must be versioned.
6. Checks absent from the registry **do not appear** in results; therefore, **the registry must be complete and owner-approved**. If the policy omits a critical rule, the query cannot detect it from the results table.
7. In this query, `source_snapshot_id` is retained for auditing. If a run has multiple invalid snapshots or checks from a different data contract version, report `INVALID_CONTEXT/CHECK_ERROR` before computing actions.
8. This evaluation template does not include entity-level **suppression/erasure/consent gates**; rights checks must sit **before publication** and can override actions. Never use an `ACCEPT` from this query to bypass an approved erasure order.
9. Never expose `reason_codes` containing raw PII on public APIs. Use stable codes and opaque references; place detailed evidence in an access-controlled store.

### 13.4. Why Not Use "MAX(severity)" Alone?

Two CRITICAL rules can differ:

~~~text
R1: CRITICAL, FAIL CONFIRMED, double-charge side effect
R2: CRITICAL, UNKNOWN, checker registry unavailable
~~~

Taking `MAX(severity)` for both fails to distinguish a **confirmed incident** from a **measurement error**. Outcome, evidence, recoverability, mandatory status, and hard gates are all needed. Severity only describes potential consequence; it does not itself prove a violation.

## 14. PostgreSQL: Idempotent Decision and Quarantine Persistence

### 14.1. Decisions Must Have Version Keys and Reasons

~~~sql
CREATE TABLE dq_record_decisions (
    run_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    logical_event_key TEXT NOT NULL,
    policy_version TEXT NOT NULL,
    source_snapshot_id TEXT NOT NULL,
    decision_state TEXT NOT NULL CHECK (
        decision_state IN (
            'ACCEPT', 'WARN', 'REJECT', 'QUARANTINE',
            'QUARANTINE_CRITICAL', 'BLOCKED_WITH_GAPS',
            'CHECK_ERROR', 'PENDING', 'SUPPRESSED'
        )
    ),
    reason_codes TEXT[] NOT NULL,
    decision_fingerprint TEXT NOT NULL,
    decided_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (
        run_id, tenant_id, source_system,
        logical_event_key, policy_version
    )
);

CREATE TABLE dq_quarantine_items (
    run_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    logical_event_key TEXT NOT NULL,
    policy_version TEXT NOT NULL,
    raw_object_ref TEXT NOT NULL,
    quarantine_state TEXT NOT NULL CHECK (
        quarantine_state IN (
            'OPEN', 'UNDER_REVIEW', 'RETRY_PENDING',
            'CORRECTION_PROPOSED', 'REVALIDATING',
            'RELEASED', 'REJECTED_AFTER_REVIEW',
            'ERASED_BY_POLICY'
        )
    ),
    owner_team TEXT NOT NULL,
    first_detected_at TIMESTAMPTZ NOT NULL,
    due_at TIMESTAMPTZ,
    PRIMARY KEY (
        run_id, tenant_id, source_system,
        logical_event_key, policy_version
    )
);
~~~

**Key semantics:** the same run/policy/record has only **one published final decision**. A valid correction or policy change must be evaluated in a **new run/snapshot/version**, without overwriting the old decision and losing the cause. For events without a business key, generate an approved envelope ID as the **raw receipt** key, and do not treat it as a business dedupe key.

### 14.2. Idempotent Insert Must Not Hide Conflicts

~~~sql
BEGIN;

INSERT INTO dq_record_decisions (
    run_id, tenant_id, source_system, logical_event_key,
    policy_version, source_snapshot_id, decision_state,
    reason_codes, decision_fingerprint, decided_at
)
VALUES (
    'RUN-20261205', 'A', 'ORDER_API', 'ord-1001',
    'IH-v1', 'DQ-SNAP-20261205',
    'QUARANTINE',
    ARRAY['CUSTOMER_FK_UNRESOLVED'],
    'sha256:example-policy-input-digest',
    CURRENT_TIMESTAMP
)
ON CONFLICT (
    run_id, tenant_id, source_system,
    logical_event_key, policy_version
) DO NOTHING;

-- After INSERT or hitting a conflict, the application layer MUST
-- SELECT the stored row and compare fingerprint/decision state.
-- If same key but different fingerprint -> STOP/INCIDENT,
-- do not silently treat as the same decision.
SELECT
    decision_state, decision_fingerprint,
    source_snapshot_id, reason_codes
FROM dq_record_decisions
WHERE run_id = 'RUN-20261205'
  AND tenant_id = 'A'
  AND source_system = 'ORDER_API'
  AND logical_event_key = 'ord-1001'
  AND policy_version = 'IH-v1';

COMMIT;
~~~

**Important:** this is an **illustrative transaction pattern**, not a complete concurrency-safe program. Compare the fingerprint **inside a transaction with proper isolation/locking** before treating the result as valid. `sha256:example-policy-input-digest` is an illustrative placeholder, **not a computed hash**; production must compute standard digests from immutable inputs, versions, and defined canonical encodings, and handle policy changes.

**Do not treat `ON CONFLICT DO NOTHING` as "successfully processed"**. If the same logical key has a different payload, it may be a **payload conflict** requiring investigation; do not silently discard the second delivery and lose the trail.

### 14.3. Placing the Right States into Quarantine

~~~sql
INSERT INTO dq_quarantine_items (
    run_id, tenant_id, source_system,
    logical_event_key, policy_version,
    raw_object_ref, quarantine_state,
    owner_team, first_detected_at, due_at
)
SELECT
    d.run_id, d.tenant_id, d.source_system,
    d.logical_event_key, d.policy_version,
    r.raw_object_ref, 'OPEN',
    'data-stewards-orders',
    CURRENT_TIMESTAMP,
    CURRENT_TIMESTAMP + INTERVAL '1 day'
FROM dq_record_decisions AS d
JOIN dq_run_records AS r
  ON r.run_id = d.run_id
 AND r.tenant_id = d.tenant_id
 AND r.source_system = d.source_system
 AND r.logical_event_key = d.logical_event_key
WHERE d.run_id = 'RUN-20261205'
  AND d.decision_state IN (
      'QUARANTINE', 'QUARANTINE_CRITICAL',
      'BLOCKED_WITH_GAPS', 'CHECK_ERROR'
  )
ON CONFLICT (
    run_id, tenant_id, source_system,
    logical_event_key, policy_version
) DO NOTHING;
~~~

`due_at=1 day` and `owner_team` in the example are **illustrative parameters**, not applicable to all severities. Production must compute SLAs from **severity, business calendar, review permissions, and incident timing**, under a versioned policy; if `SUPPRESSED`/erasure applies, do not place the payload into ordinary quarantine against handling rights.

### 14.4. Why a Transactional Outbox Is Needed

If a system:

1. Writes `decision_state='ACCEPT'` to the database.
2. Calls the payment service or publishes to Kafka.
3. Crashes before recording "published".

On retry, the system may **re-publish** or execute the side effect a second time.

One approach is writing **the decision and outbox event in the same database transaction**, then having a separate publisher forward the outbox to the bus. Consumers must be **idempotent by event/decision version**. The outbox closes the gap between the two actions, **without automatically guaranteeing end-to-end exactly-once against an external service**.

~~~sql
CREATE TABLE dq_decision_outbox (
    outbox_id TEXT PRIMARY KEY,
    run_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    logical_event_key TEXT NOT NULL,
    policy_version TEXT NOT NULL,
    event_type TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    delivered_at TIMESTAMPTZ
);

-- Execute in the SAME TRANSACTION after verifying the stored
-- decision matches fingerprint and batch/product gates allow.
INSERT INTO dq_decision_outbox (
    outbox_id, run_id, tenant_id, source_system,
    logical_event_key, policy_version,
    event_type, created_at
)
SELECT
    'IH:RUN-20261205:A:ORDER_API:ord-1002:IH-v1',
    d.run_id, d.tenant_id, d.source_system,
    d.logical_event_key, d.policy_version,
    'CURATED_RECORD_READY', CURRENT_TIMESTAMP
FROM dq_record_decisions AS d
WHERE d.run_id = 'RUN-20261205'
  AND d.tenant_id = 'A'
  AND d.source_system = 'ORDER_API'
  AND d.logical_event_key = 'ord-1002'
  AND d.policy_version = 'IH-v1'
  AND d.decision_state IN ('ACCEPT', 'WARN')
ON CONFLICT (outbox_id) DO NOTHING;
~~~

**Do not run this INSERT standalone to bypass batch gates.** Gate/permission conditions must be checked **in the same transaction or through an explicit versioned/atomic publish mechanism**. Consumers must still persist processed idempotency keys to avoid duplicate side effects on broker redelivery.

### 14.5. Release Must Revalidate, Not Just Flip a Flag

A quarantined record is fixed via a **new source revision**. Workflow:

1. Create a **new correction with source identity and lineage**, without editing old raw.
2. Use the active policy/version and lock the new snapshot/as-of.
3. Re-run **all mandatory rules** and rules dependent on changed data.
4. Confirm `ACCEPT/WARN` outcome is eligible for the **right usage**; re-check suppression/consent before publishing.
5. Persist the new decision referencing the old quarantine item, reviewer, and evidence.
6. Write an idempotent outbox entry so curated consumers receive exactly one business version.
7. Record release history and downstream impact; if bad data was previously published, issue restatement/correction.

Never just run `UPDATE dq_quarantine_items SET quarantine_state='RELEASED'` and treat the data as validated.

## 15. PostgreSQL: Batch Gates, Expected Sources, and Dashboards

### 15.1. Final Decision Counts by Source

~~~sql
SELECT
    r.asset_id, d.tenant_id, d.source_system,
    d.decision_state,
    COUNT(*) AS logical_records
FROM dq_record_decisions AS d
JOIN dq_run_records AS r
  ON r.run_id = d.run_id
 AND r.tenant_id = d.tenant_id
 AND r.source_system = d.source_system
 AND r.logical_event_key = d.logical_event_key
WHERE d.run_id = 'RUN-20261205'
GROUP BY r.asset_id, d.tenant_id,
         d.source_system, d.decision_state
ORDER BY r.asset_id, d.source_system, d.decision_state;
~~~

This is the count of **logical records with persisted decisions**, not the count of rule FAILs. A `QUARANTINE` record counts as **one** even if it has five violations. Action rates must use **eligible decided records** as the denominator, not total rule failures.

### 15.2. Manifest and Decision Coverage Reconciliation

~~~sql
WITH recorded AS (
    SELECT run_id, tenant_id, source_system,
           COUNT(*) AS received_logical_records
    FROM dq_run_records
    WHERE run_id = 'RUN-20261205'
    GROUP BY run_id, tenant_id, source_system
),
decided AS (
    SELECT run_id, tenant_id, source_system,
           COUNT(*) AS decided_records,
           COUNT(*) FILTER (
               WHERE decision_state IN (
                   'PENDING', 'CHECK_ERROR', 'BLOCKED_WITH_GAPS'
               )
           ) AS not_final_records,
           COUNT(*) FILTER (
               WHERE decision_state IN (
                   'QUARANTINE', 'QUARANTINE_CRITICAL'
               )
           ) AS quarantine_records,
           COUNT(*) FILTER (
               WHERE decision_state = 'REJECT'
           ) AS reject_records
    FROM dq_record_decisions
    WHERE run_id = 'RUN-20261205'
    GROUP BY run_id, tenant_id, source_system
)
SELECT
    m.run_id, m.tenant_id, m.source_system,
    m.period_state, m.expected_logical_events,
    COALESCE(r.received_logical_records, 0)
        AS received_logical_records,
    COALESCE(d.decided_records, 0) AS decided_records,
    COALESCE(d.not_final_records, 0) AS not_final_records,
    COALESCE(d.quarantine_records, 0) AS quarantine_records,
    COALESCE(d.reject_records, 0) AS reject_records,
    CASE
        WHEN m.period_state <> 'COMPLETE'
            THEN m.period_state
        WHEN m.expected_logical_events IS NULL
            THEN 'MISSING_EXPECTATION'
        WHEN m.expected_logical_events IS DISTINCT FROM
             COALESCE(r.received_logical_records, 0)
            THEN 'RECONCILIATION_FAILED'
        WHEN COALESCE(r.received_logical_records, 0)
           <> COALESCE(d.decided_records, 0)
            THEN 'DECISION_COVERAGE_GAP'
        WHEN COALESCE(d.not_final_records, 0) > 0
            THEN 'DECISIONS_NOT_FINAL'
        ELSE 'MEASURED_AND_RECONCILED'
    END AS gate_precheck_state
FROM dq_run_manifest AS m
LEFT JOIN recorded AS r
  ON r.run_id = m.run_id
 AND r.tenant_id = m.tenant_id
 AND r.source_system = m.source_system
LEFT JOIN decided AS d
  ON d.run_id = m.run_id
 AND d.tenant_id = m.tenant_id
 AND d.source_system = m.source_system
WHERE m.run_id = 'RUN-20261205'
ORDER BY m.tenant_id, m.source_system;
~~~

**Missing manifest means absent from this query.** Before using gate results, construct an **expected source grid from the required source registry**, LEFT JOIN `dq_run_manifest`, and report `MISSING_MANIFEST`. Never score 100% complete just because all sources that *arrived* have COMPLETE status.

### 15.3. Action Rates from Finalized Decisions

~~~sql
WITH final_actions AS (
    SELECT
        tenant_id, source_system, decision_state
    FROM dq_record_decisions
    WHERE run_id = 'RUN-20261205'
      AND decision_state IN (
          'ACCEPT', 'WARN', 'REJECT', 'QUARANTINE',
          'QUARANTINE_CRITICAL'
      )
)
SELECT
    tenant_id, source_system,
    COUNT(*) AS finalized_record_decisions,
    COUNT(*) FILTER (
        WHERE decision_state = 'ACCEPT'
    ) AS accepted,
    COUNT(*) FILTER (
        WHERE decision_state = 'WARN'
    ) AS warned,
    COUNT(*) FILTER (
        WHERE decision_state = 'REJECT'
    ) AS rejected,
    COUNT(*) FILTER (
        WHERE decision_state LIKE 'QUARANTINE%'
    ) AS quarantined,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE decision_state = 'REJECT'
        ) / NULLIF(COUNT(*), 0), 2
    ) AS reject_rate_pct_on_finalized
FROM final_actions
GROUP BY tenant_id, source_system;
~~~

**Important regarding the denominator:** this query calculates **reject rate over records with final actions**. It **does not** prove the entire source was measured, because `PENDING/CHECK_ERROR` are excluded; therefore, **publish the precheck from section 15.2 alongside it** as well as the count of sources missing a manifest. For release-decision dashboards, prefer a denominator of reconciled **expected logical records**; if the denominator lacks evidence, display `UNKNOWN` rather than reporting 0% reject.

### 15.4. Gating Financial Products Separately

A gate might look like:

~~~text
all_required_sources = COMPLETE
all_required_record_checks = COMPLETE
manifest_expected_count = logical_received_count
decided_count = logical_received_count
critical_side_effect_count = 0  (verified)
unresolved_ledger_conflict_count = 0
reject_rate <= approved_limit
quarantine_rate <= approved_limit
no_active_suppression_or_security_prohibition
=> report_release = ALLOWED
~~~

Systems should use a **transactional gate decision** or versioned release manifest. Do not let a dashboard showing "96% ACCEPT" trigger a release automatically if ledger conflict rules require **0 unresolved cases**.

### 15.5. Detecting Absent Sources via Expected Grid

In production, `expected_sources` must come from an active registry, not just sources that sent data. This short SQL illustrates detecting a source missing **even its manifest**:

~~~sql
WITH expected_sources AS (
    SELECT *
    FROM (VALUES
        ('RUN-20261205', 'A', 'ORDER_API'),
        ('RUN-20261205', 'A', 'BANK_SETTLEMENT')
    ) AS e(run_id, tenant_id, source_system)
)
SELECT
    e.run_id, e.tenant_id, e.source_system,
    m.period_state,
    m.expected_logical_events,
    CASE
        WHEN m.run_id IS NULL THEN 'MISSING_MANIFEST'
        WHEN m.period_state = 'CHECK_ERROR' THEN 'CHECK_ERROR'
        WHEN m.period_state = 'PENDING' THEN 'PENDING'
        WHEN m.period_state = 'NOT_EXPECTED'
            THEN 'NOT_EXPECTED'
        WHEN m.period_state = 'COMPLETE'
            THEN 'COMPLETE'
        ELSE 'CHECK_ERROR'
    END AS source_state
FROM expected_sources AS e
LEFT JOIN dq_run_manifest AS m
  ON m.run_id = e.run_id
 AND m.tenant_id = e.tenant_id
 AND m.source_system = e.source_system
ORDER BY e.tenant_id, e.source_system;
~~~

If `BANK_SETTLEMENT` has no manifest row, the result is **MISSING_MANIFEST** — do not turn it into "0 errors" or "no transactions". If the registry approves a source not sending on holidays, assign **NOT_EXPECTED** backed by the business calendar rather than inferring it from absence.

## 16. Java 17+: Testable Precedence-Ordered Policy Engine

The following Java example illustrates a **pure decision engine**: it takes policies and rule results for **one logical record at one snapshot**, without database access or external service calls. Because it is a pure function, given the same inputs/policy version, it returns the same action and reasons.

Inputs are assumed to have been verified by the integration layer as sharing the same **tenant, asset, logical key, snapshot, run, and policy version**. The snippet also includes a `privacySuppressed` gate representing a **verified usage-rights decision**; real applications must obtain this gate from an approved registry, not from an untrusted self-declared flag.

~~~java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

enum Outcome {
    PASS, FAIL, UNKNOWN, NOT_APPLICABLE
}

enum CheckState {
    COMPLETE, PENDING, CHECK_ERROR
}

enum EvidenceState {
    CONFIRMED, SUSPECTED, UNVERIFIABLE
}

enum Severity {
    INFO, LOW, MEDIUM, HIGH, CRITICAL
}

enum FailAction {
    WARN, REJECT, QUARANTINE
}

enum HandlingState {
    ACCEPT,
    WARN,
    REJECT,
    QUARANTINE,
    QUARANTINE_CRITICAL,
    CHECK_ERROR,
    PENDING,
    BLOCKED_WITH_GAPS,
    SUPPRESSED
}

record HandlingRule(
        String ruleId,
        boolean mandatory,
        boolean allowNotApplicable,
        Severity severity,
        FailAction actionOnConfirmedFail,
        boolean criticalGate) {}

record CheckResult(
        String ruleId,
        CheckState checkState,
        Outcome outcome,
        EvidenceState evidenceState,
        String reasonCode) {}

record HandlingDecision(
        HandlingState state,
        boolean eligibleForCuratedStaging,
        boolean requiresHold,
        List<String> reasonCodes) {}

final class RecordHandlingPolicyEngine {
    // Check outcomes must come from the same run/snapshot/policy.
    static HandlingDecision decide(
            List<HandlingRule> policies,
            List<CheckResult> results,
            boolean privacySuppressed) {

        if (policies == null || results == null) {
            throw new IllegalArgumentException(
                    "Policy and results required");
        }

        Map<String, HandlingRule> policyById = new HashMap<>();
        int mandatoryRules = 0;
        for (HandlingRule rule : policies) {
            if (rule == null || rule.ruleId() == null
                    || rule.ruleId().isBlank()
                    || rule.severity() == null
                    || rule.actionOnConfirmedFail() == null
                    || policyById.putIfAbsent(
                        rule.ruleId(), rule) != null) {
                throw new IllegalArgumentException(
                        "Invalid or duplicate rule policy");
            }
            if (rule.criticalGate()
                    && (rule.severity() != Severity.CRITICAL
                        || !rule.mandatory())) {
                throw new IllegalArgumentException(
                        "Critical gate must be mandatory CRITICAL");
            }
            if (rule.mandatory()) {
                mandatoryRules++;
            }
        }
        if (policies.isEmpty() || mandatoryRules == 0) {
            throw new IllegalArgumentException(
                    "Missing mandatory rule registry");
        }

        Map<String, CheckResult> byId = new HashMap<>();
        for (CheckResult result : results) {
            if (result == null || result.ruleId() == null
                    || !policyById.containsKey(result.ruleId())
                    || result.checkState() == null
                    || result.outcome() == null
                    || result.evidenceState() == null
                    || byId.putIfAbsent(
                        result.ruleId(), result) != null) {
                throw new IllegalArgumentException(
                        "Unknown/duplicate/invalid rule result");
            }
            if (result.checkState() == CheckState.COMPLETE
                    && result.outcome() == Outcome.UNKNOWN) {
                throw new IllegalArgumentException(
                        "COMPLETE cannot be UNKNOWN");
            }
            if (result.checkState() != CheckState.COMPLETE
                    && result.outcome() != Outcome.UNKNOWN) {
                throw new IllegalArgumentException(
                        "Unfinished check must be UNKNOWN");
            }
        }

        // Only use if suppression authority is independently verified.
        if (privacySuppressed) {
            return new HandlingDecision(
                    HandlingState.SUPPRESSED,
                    false, true, List.of("APPROVED_SUPPRESSION"));
        }

        boolean missingOrError = false;
        boolean pending = false;
        boolean confirmedCritical = false;
        boolean suspectedFailure = false;
        boolean quarantineFailure = false;
        boolean rejectFailure = false;
        boolean warnFailure = false;

        Set<String> reasons = new HashSet<>();

        for (HandlingRule rule : policies) {
            CheckResult result = byId.get(rule.ruleId());
            if (result == null) {
                if (rule.mandatory()) {
                    missingOrError = true;
                    reasons.add(rule.ruleId() + ":MISSING_RESULT");
                } else {
                    reasons.add(rule.ruleId() + ":OPTIONAL_NOT_RUN");
                }
                continue;
            }
            if (result.checkState() == CheckState.CHECK_ERROR) {
                if (rule.mandatory()) {
                    missingOrError = true;
                }
                reasons.add(rule.ruleId() + ":CHECK_ERROR");
                continue;
            }
            if (result.checkState() == CheckState.PENDING) {
                if (rule.mandatory()) {
                    pending = true;
                }
                reasons.add(rule.ruleId() + ":PENDING");
                continue;
            }
            if (result.outcome() == Outcome.NOT_APPLICABLE) {
                if (!rule.allowNotApplicable()) {
                    missingOrError = true;
                    reasons.add(rule.ruleId()
                            + ":INVALID_APPLICABILITY");
                }
                continue;
            }
            if (result.outcome() == Outcome.PASS) {
                continue;
            }
            // Outcome.FAIL at this point.
            reasons.add(
                    result.reasonCode() != null
                        && !result.reasonCode().isBlank()
                        ? result.reasonCode()
                        : rule.ruleId() + ":FAIL");

            if (result.evidenceState()
                    != EvidenceState.CONFIRMED) {
                suspectedFailure = true;
                continue;
            }
            if (rule.criticalGate()) {
                confirmedCritical = true;
                continue;
            }
            switch (rule.actionOnConfirmedFail()) {
                case QUARANTINE -> quarantineFailure = true;
                case REJECT -> rejectFailure = true;
                case WARN -> warnFailure = true;
            }
        }

        HandlingState state;
        if (confirmedCritical && (missingOrError || pending)) {
            state = HandlingState.BLOCKED_WITH_GAPS;
        } else if (confirmedCritical) {
            state = HandlingState.QUARANTINE_CRITICAL;
        } else if (missingOrError) {
            state = HandlingState.CHECK_ERROR;
        } else if (pending) {
            state = HandlingState.PENDING;
        } else if (suspectedFailure || quarantineFailure) {
            state = HandlingState.QUARANTINE;
        } else if (rejectFailure) {
            state = HandlingState.REJECT;
        } else if (warnFailure) {
            state = HandlingState.WARN;
        } else {
            state = HandlingState.ACCEPT;
        }

        boolean staged = state == HandlingState.ACCEPT
                || state == HandlingState.WARN;
        boolean hold = !staged;
        List<String> orderedReasons = reasons.stream()
                .sorted().toList();

        return new HandlingDecision(
                state, staged, hold, orderedReasons);
    }
}
~~~

### 16.1. Significance of the Java Behavior

1. **Insufficient information**: a mandatory rule missing a result row produces `CHECK_ERROR`; no fake `FAIL` row is needed to block.
2. **Critical error plus measurement error**: `confirmedCritical=TRUE` and `missingOrError=TRUE` produce `BLOCKED_WITH_GAPS`, preserving both reason codes.
3. **Suspected evidence**: `FAIL + SUSPECTED` produces `QUARANTINE` for review; it does not REJECT as a proven defect.
4. **Optional check error**: does not block the record in this example, yet records `OPTIONAL_NOT_RUN`/`CHECK_ERROR` so dashboards and owners can monitor it.
5. **SUPPRESSED**: takes precedence over all decisions, including ACCEPT; this gate must be verified via data usage rights, not set arbitrarily by a payload.
6. **Deterministic decision**: reason codes are sorted, independent of HashMap order or rule list order.
7. **Does not auto-conclude batch publication**: `eligibleForCuratedStaging=TRUE` only indicates the record may enter staging per record-level rules. Manifest, batch gates, downstream permissions, and idempotency must still be checked separately.
8. **Does not auto-fix data**: the function never overwrites payloads, deletes records, or calls gateways. Source correction and review require separate workflows.
9. **Carries no namespace keys**: the function omits `tenantId`, `logicalKey`, `snapshotId`, or `policyVersion` to focus on policy logic; the integration layer must enforce scope so two tenants' results are never mixed.
10. **Does not encode all real-world policies**: suppression rules, batch-level thresholds, source completeness, and exception approvals are separate versioned gates.

### 16.2. Usage Example

~~~java
import java.util.List;

List<HandlingRule> policy = List.of(
    new HandlingRule(
        "CURRENCY", true, false,
        Severity.HIGH, FailAction.REJECT, false),
    new HandlingRule(
        "OPTIONAL_NOTE", false, true,
        Severity.LOW, FailAction.WARN, false),
    new HandlingRule(
        "LEDGER_RECONCILIATION", true, false,
        Severity.CRITICAL, FailAction.QUARANTINE, true)
);

List<CheckResult> checks = List.of(
    new CheckResult(
        "CURRENCY", CheckState.COMPLETE,
        Outcome.PASS, EvidenceState.CONFIRMED, null),
    new CheckResult(
        "OPTIONAL_NOTE", CheckState.COMPLETE,
        Outcome.FAIL, EvidenceState.CONFIRMED,
        "OPTIONAL_NOTE_MISSING"),
    new CheckResult(
        "LEDGER_RECONCILIATION", CheckState.COMPLETE,
        Outcome.PASS, EvidenceState.CONFIRMED, null)
);

HandlingDecision decision =
    RecordHandlingPolicyEngine.decide(policy, checks, false);

// decision.state() = WARN
// decision.eligibleForCuratedStaging() = true
// decision.requiresHold() = false
// decision.reasonCodes() = [OPTIONAL_NOTE_MISSING]

List<CheckResult> uncertain = List.of(
    new CheckResult(
        "CURRENCY", CheckState.COMPLETE,
        Outcome.PASS, EvidenceState.CONFIRMED, null),
    new CheckResult(
        "OPTIONAL_NOTE", CheckState.COMPLETE,
        Outcome.FAIL, EvidenceState.CONFIRMED,
        "OPTIONAL_NOTE_MISSING"),
    new CheckResult(
        "LEDGER_RECONCILIATION", CheckState.CHECK_ERROR,
        Outcome.UNKNOWN, EvidenceState.UNVERIFIABLE,
        "LEDGER_SOURCE_UNAVAILABLE")
);

HandlingDecision held =
    RecordHandlingPolicyEngine.decide(policy, uncertain, false);
// held.state() = CHECK_ERROR, not WARN or ACCEPT.
~~~

To run in Java, place the enums/records and `RecordHandlingPolicyEngine` in the same package; put the demo snippet in `main` or a test method with imports at the top of the file. **This is a logic example**, not a production service handling external transactions.

## 17. Reprocessing, Human Review, and Release Authority

### 17.1. Fix at Source or Fix at Processing Layer?

| Root cause | Preferred fix location | What must be preserved |
| --- | --- | --- |
| Payload missing ID | Original producer/source if possible. | Raw receipt, source revision, `reason_code`, idempotency. |
| Currency mapping missing valid new enum | Version schema/mapping then revalidate. | Do not auto-accept unknown codes before approval. |
| Late-arriving parent | Wait for reference snapshot per SLA, re-run lookup. | Valid time, source watermark; do not call early orphans final. |
| Amount mismatches ledger | Reconcile authoritative financial source. | Source documents, currency, rounding, side effects, reviewer. |
| Duplicate physical receipt | Ingestion dedupe/idempotency. | Retain receipt audit; do not duplicate business events. |
| Duplicate business side effect | Fix transaction/dedupe, investigate consequences. | Do not just delete a raw row; handle refunds/corrections if needed. |
| Rule itself is wrong | Fix DQ rule/policy version, re-run checks. | Old rule results to explain false rejects. |
| Erasure/suppression request | Privacy/governance workflow. | Rights scope; do not restore from backups/backfills against policy. |

**Do not treat fixing the pipeline and fixing data as the same operation.** Fixing a regex or mapping code may flip a record from FAIL to PASS, yet it still requires proof that those records genuinely comply with the contract.

### 17.2. What Is a Reviewer Permitted to Decide?

A review decision needs:

~~~text
quarantine_ref / logical_key / tenant / field_scope
reviewer_role / reviewer_id / reviewed_at
evidence_refs / source_of_truth
review_outcome / reason_code
approved_policy_version / exception_expiry
proposed_correction_ref
revalidation_run_id / new_source_snapshot_id
downstream_impact / notification_status
~~~

Reviewers can **evaluate an exception defined by policy**, propose corrections, request evidence from the producer, or escalate for deeper investigation. Reviewers should not be allowed to bypass **security/privacy gates** or alter financial data without proper authority.

### 17.3. Restricting Manual Overrides

- The **policy owner** approves which exception types are acceptable.
- The **reviewer** provides case-specific evidence.
- The **release approver** verifies rules and release scope for high-risk cases.
- Every override must have a **version, scope, timestamp, and expiration**.
- Expired overrides → revalidate, rather than silently staying PASS forever.
- If underlying entity matching is found to have a **false merge**, split/unmerge first and re-evaluate affected records, rather than just changing one field's action.

### 17.4. Difference Between Retry and Reprocessing

| Operation | Input | Safety conditions |
| --- | --- | --- |
| **Retry checker** | Same source snapshot/input, transient error. | Has retry cap/backoff, invokes no side effects. |
| **Revalidate correction** | Fix or new source revision. | Complete rules/evidence, new version, active policy. |
| **Replay ingestion** | Re-send logical event through broker. | Business idempotency key; no duplicate records/side effects. |
| **Backfill historical** | Past-period events. | Separate event/valid time from ingest time; keep restatements. |
| **Release quarantine** | New decision that passed gates. | Authority, audit, usage rights, and atomic publish. |

A technical retry may keep the **same run key** while recording separate attempts. A valid correction requires a **new run/snapshot/decision version**. Do not overwrite old results simply because scores look better after reprocessing.

### 17.5. Do Not Auto-Fix Data by Guessing

| "Fix" | Why is it dangerous? | Better action |
| --- | --- | --- |
| Replace unknown currency with default VND | May change monetary value. | Quarantine/reject, ask source. |
| Set `customer_id=0` for all NULLs | Merges multiple people's data. | Reject/quarantine by scope, fix source. |
| Pick latest DOB between two differing values | `updated_at` does not prove DOB is right. | Review authoritative source. |
| Use `COALESCE(email_old,email_new)` after user erasure | Restores unauthorized PII. | Respect suppression and usage rights. |
| Drop all outliers and mark PASS | May delete genuine transactions. | Verify source and retain evidence. |
| Mark late parent permanently orphan | Violates timeliness/as-of semantics. | PENDING/QUARANTINE with SLA and recheck. |

## 18. Operational Monitoring and SLOs for Invalid Data Handling

### 18.1. Minimum Metrics

| Metric | Unit / denominator | Purpose |
| --- | --- | --- |
| `logical_received_count` | Logical events/records by source/tenant/run. | Separate business records from raw retries. |
| `expected_source_count` | Sources per expected registry. | Prevent missing sources from vanishing from dashboards. |
| `source_manifest_complete_pct` | COMPLETE sources / expected sending sources. | Source-level ingestion status. |
| `decision_coverage_pct` | Logical records with valid decisions / expected or reconciled received logical records. | Prevent records missing decisions from being treated as ACCEPT. |
| `accept_rate` | ACCEPT / finalized logical records in scope. | Normal-use portion. |
| `warn_rate` | WARN / finalized logical records. | Conditional quality level. |
| `reject_rate` | REJECT / finalized logical records. | Confirmed rejected errors. |
| `quarantine_rate` | QUARANTINE / finalized logical records. | Data held for investigation/correction. |
| `pending_rule_count` | Unfinished rule executions. | Track pipeline SLA. |
| `check_error_count` | Rule-check failures due to measurement system. | Separate check errors from data defects. |
| `critical_gate_count` | Confirmed critical violations / batch or record. | Prevent masking in aggregate scores. |
| `quarantine_backlog_count` | Open items broken down by severity/source/age. | Data debt needing handling. |
| `quarantine_age_p95` | p95 age of unresolved items. | Measure remediation SLA. |
| `reprocess_success_pct` | Correction releases revalidated successfully / valid reprocesses. | Control recovery quality. |
| `false_reject_rate` | Rejects verified erroneous / adjudicated rejects. | Rule/policy quality. |
| `unauthorized_release_count` | Records released bypassing gates, per evidenced incident. | Severe security/quality risk. |
| `late_source_correction_count` | Corrections arriving after cutoff. | Track timeliness and restatements. |

**Denominators must be explicitly stated.** If all records are PENDING, a query considering only finalized rows yields `COUNT(*)=0` and produces no group rows. Dashboards must still display **PENDING, measured coverage, and expected sources**. Never let "no rows" mean "no errors".

### 18.2. Alert by Root Cause, Not Just Rate

| Situation | Alert to prioritize | Why |
| --- | --- | --- |
| One confirmed double-charge | Immediate critical incident. | High impact despite low count. |
| Reject rate jumps from 0.1% to 5% after deploy | By source, `rule_id`, schema version. | Likely new mapping/configuration bug. |
| Quarantine rises while reject stays flat | Age/backlog, parent lag, source conflicts. | Issues are being held unresolved. |
| CHECK_ERROR spikes while REJECT rate drops | Checker availability and missing rule coverage. | Must not misread as data improving. |
| Zero records from mandatory source | Missing manifest/heartbeat. | Dashboards over received data miss vanished sources. |
| Repeated WARN past SLA | Alert by owner/failure mode. | WARN does not replace remediation responsibility. |
| Item reprocessed repeatedly without success | Escalation; no infinite retry. | Avoid loops and data loss. |

### 18.3. Metric Segmentation

To avoid hiding a small high-risk cohort, slice by:

~~~text
tenant_id
source_system / producer_version
asset_id / entity_type
rule_id / rule_version / policy_version
severity / handling_action / evidence_state
business_day / processing_run / snapshot
business_segment / partner / country
quarantine_state / owner_team / age_bucket
criticality / downstream_usage
~~~

Do not slice so finely that personal data is exposed through tiny cohort statistics; apply access controls, display thresholds, and de-identification per policy.

## 19. Policy Governance and Safe Changes

### 19.1. What Does an Auditable Policy Need?

~~~text
policy_id / version / approved_at / effective_from
asset / tenant / data_product / intended_usage
business_owner / data_steward / compliance_contact
required_sources / required_rule_manifest
rule_id / rule_definition_version / eligibility
rule_severity / evidence_threshold / action_on_fail
record_gate / batch_gate / product_gate
thresholds / required_sample_support / exception_policy
quarantine_owner / retry_budget / review_SLA
retention / erasure / access_policy
idempotency_key_contract / replay_policy
monitoring_metrics / rollback_policy
~~~

Changing one field in this list can alter outcomes even when data is unchanged. Therefore, when changing a policy:

1. Write a **change request** stating the incident/consequence and rationale.
2. Compare **old and new policies on the same snapshot** under controlled conditions.
3. Measure how many records shift between `ACCEPT↔WARN↔REJECT↔QUARANTINE`.
4. Verify no critical incidents are missed and false rejects do not spike.
5. Assess upstream/downstream impacts, data rights, and quarantine operations.
6. Approve, release the new `policy_version`, and keep a rollback plan.
7. Never silently alter historical decisions made under the old policy.

### 19.2. Requiring Flexibility by Intended Usage

The same record can behave differently:

~~~text
analytics_usage:
    optional_note_missing -> WARN; can use for aggregate count

delivery_label_usage:
    delivery_postcode_missing -> QUARANTINE; cannot generate label

settlement_usage:
    ledger_reconciliation_unknown -> CHECK_ERROR; cannot close ledger

marketing_usage:
    consent_revoked -> SUPPRESSED; cannot contact
~~~

**No single global `is_valid=TRUE/FALSE` flag suffices for every context.** If a data product serves multiple uses, store decisions per usage/policy version or apply separate serving gates.

### 19.3. Security Constraints Take Priority Over "Complete" Data

Rejection/quarantine does not authorize retaining personal information unlawfully. When a valid erasure request arrives, the system must know where the data resides across:

- Raw/landing.
- Quarantine/dead-letter.
- Curated and materialized views.
- Backups/snapshots and audit trails per regulation.
- Downstream consumers that already received the record.

Have a corresponding **suppression/restrict/erase** plan and prevent reprocessing from pulling old values back in. This lesson does not prescribe a single legal standard; apply active real-world policies and laws.

## 20. Common Pitfalls

| Pitfall | Consequence | Mitigation |
| --- | --- | --- |
| Only ACCEPT/REJECT, no WARN/QUARANTINE. | Either stops too much, or lets every soft error through. | Action matrix by severity and fixability. |
| Treating QUARANTINE as permanent storage. | Unhandled data debt. | Owner, SLA, state machine, remediation. |
| Treating REJECT as immediate raw deletion. | Lost provenance, hard investigation. | Raw/audit with appropriate access and retention. |
| Treating CHECK_ERROR as PASS. | Check outage yields falsely "clean" data. | UNKNOWN/HOLD, bounded retry. |
| Treating CHECK_ERROR as a confirmed data violation. | False rejects, skewed DQ dashboards. | Separate measurement state from rule outcome. |
| Ignoring expected source manifests. | Whole missing source still reports 100% ACCEPT. | Expected source grid and watermarks. |
| Deduping by receipt ID and calling logical events unique. | Retries can still trigger side effects. | Business idempotency key and external reconciliation. |
| Picking the first failing rule as the action. | Outcome depends on execution order. | Aggregate all outcomes with deterministic policy precedence. |
| Using max severity while ignoring evidence. | Conflates suspected with confirmed. | Separate evidence state and check state. |
| Allowing WARN on revoked consent. | Unauthorized data usage. | Priority suppression/security gate. |
| One critical violation alongside 99.999% aggregate pass. | Dangerous defect gets diluted. | Score-independent hard gate. |
| Computing rates only over finalized rows. | PENDING/CHECK_ERROR vanish from denominator. | Separate decision coverage and source completeness. |
| Summing rule-level failures as invalid record count. | One record counted multiple times. | Record-level final decisions and distinct keys. |
| Infinite retries on invalid business payloads. | Poison messages, pipeline congestion. | Reject/quarantine, retry cap, and backoff. |
| Overwriting quarantined records to ACCEPT without re-checking. | Still-broken data leaks through. | Revalidation + new decision version. |
| Guessing fixes for invalid currencies or codes. | Alters transaction semantics. | Source correction or approved mapping. |
| Putting quarantined PII payloads into open tickets/chat. | Sensitive data leak. | Opaque references, least privilege. |
| Changing policy without versioning. | Decisions cannot be reproduced. | Versioning, approval, backtesting, and audit. |
| Using `ON CONFLICT DO NOTHING` to mask payload conflicts. | Silently drops corrections/events. | Compare fingerprint/identity inside transaction. |
| Treating outbox as system-wide exactly-once. | External side effects can still repeat. | Consumer idempotency and reconciliation. |
| Reporting only total reject % across all sources. | Critical errors in small cohorts get drowned out. | Segment by severity/source/usage. |
| Marking late SLA as on-time after backfill. | Dishonest operational history. | Restatement and preserve historical as-of. |
| Computing AVG from ACCEPT table excluding QUARANTINE. | Artificial quality KPIs. | Report held/rejected counts and completeness. |
| Auto-releasing when review SLA expires. | Suspected data leaks into production. | Escalate SLA; never auto-drop gates. |

## 21. Boundary Test Suite

| Case | Input / situation | Expected outcome |
| --- | --- | --- |
| T01 | All mandatory rules PASS, no suppression | Record ACCEPT; batch gate still separate. |
| T02 | Missing optional note, confirmed LOW rule | WARN if usage permits. |
| T03 | Currency `'??'`, confirmed HIGH, action REJECT | REJECT with reason code. |
| T04 | FK missing parent that may arrive late | QUARANTINE/PENDING with SLA; do not assume permanent error. |
| T05 | Amount ledger reconciliation FAIL suspected | QUARANTINE; do not publish as confirmed fraud. |
| T06 | Double-charge side effect CONFIRMED, critical gate | QUARANTINE_CRITICAL + incident, block publish. |
| T07 | Confirmed critical alongside mandatory CHECK_ERROR | BLOCKED_WITH_GAPS, keep both reasons. |
| T08 | Mandatory rule missing `dq_rule_checks` row | CHECK_ERROR/MISSING_RESULT, never ACCEPT. |
| T09 | Mandatory lookup PENDING | PENDING, not final ACCEPT. |
| T10 | Mandatory lookup CHECK_ERROR | CHECK_ERROR, do not count as invalid business record. |
| T11 | Optional rule CHECK_ERROR, policy allows skipping | May ACCEPT/WARN per other rules; still log optional check error. |
| T12 | Rule NOT_APPLICABLE where policy disallows | CHECK_ERROR/INVALID_APPLICABILITY. |
| T13 | All rules pass but privacy suppression approved | SUPPRESSED, do not publish. |
| T14 | FAIL suspected, `fail_action` REJECT | QUARANTINE for verification, not unverified REJECT. |
| T15 | Same record has FAIL WARN and REJECT | REJECT, keep both reason codes. |
| T16 | Same record has FAIL REJECT and QUARANTINE | QUARANTINE per example precedence. |
| T17 | Record has 3 FAIL rules | Count 1 decided record, 3 rule failures. |
| T18 | 1 REJECT out of 2 records | 50% observed, LOW_SUPPORT; do not infer long-term rate. |
| T19 | Required source missing manifest | MISSING_MANIFEST via expected grid. |
| T20 | COMPLETE batch with 0 real records, source not expected to have transactions | Distinct from MISSING_MANIFEST; do not compute 0/0 rate. |
| T21 | 100,000 records with one confirmed double-charge | Critical gate FAIL, not masked by pass rate. |
| T22 | Physical retry occurs; business idempotency prevents side effect | Do not automatically label as double charge. |
| T23 | Retry same run/policy/record, same fingerprint | One persisted decision; idempotent outbox. |
| T24 | Same run/policy key but different payload fingerprint | CONFLICT/CHECK_ERROR, never silent DO NOTHING. |
| T25 | Correction in new snapshot resolves FK | Revalidate and save new decision version. |
| T26 | Reviewer edits action without revalidation | Do not RELEASE. |
| T27 | Rule registry missing critical rule | INVALID_POLICY; do not infer ACCEPT from remaining checks. |
| T28 | Batch 960 ACCEPT, 20 WARN, 10 REJECT, 10 QUARANTINE | Total 1,000; accept 96%, warn 2%, reject 1%, quarantine 1%. |
| T29 | Two unresolved ledger conflicts remain | Block final report per gate, despite 96% accept. |
| T30 | WARN overdue past SLA | Escalate; do not auto-ACCEPT. |
| T31 | Reprocessing after valid erasure request | SUPPRESSED/erasure keeps priority; do not restore PII. |
| T32 | Correction arrives after deadline | New snapshot restores completeness; do not alter old on-time SLA. |
| T33 | Client knows only HTTP ACK | Must still distinguish transport ACK from business ACCEPT. |
| T34 | Rules of asset A run on record of asset B | INVALID_CONTEXT; do not apply wrong policy. |
| T35 | Same `event_id` across two tenants | Keys include tenant/source; do not merge erroneously. |
| T36 | Quarantine p95 age rises while reject rate drops | Do not conclude quality improved; inspect backlog and checker outages. |

## 22. Practice Exercises

### Scenario A: Record Decisions and Batch Gate

Batch `ORD-20261205-A` has 1,000 logical orders, with sources complete per manifest:

| Group | Record count | Rule outcome |
| --- | ---: | --- |
| A | 960 | Mandatory checks pass. |
| B | 20 | Missing optional note, LOW confirmed. |
| C | 10 | Disallowed currency code, HIGH confirmed. |
| D | 8 | Customer FK parent not yet seen, may arrive late. |
| E | 2 | Amount conflicts with ledger, insufficient evidence. |

Policy: LOW optional → WARN, HIGH confirmed invalid → REJECT, pending FK and ledger conflict → QUARANTINE. The final settlement report requires **zero unresolved ledger conflicts**.

**Questions:**

1. Assign actions for A–E and sum each action.
2. Compute ACCEPT, WARN, REJECT, and QUARANTINE rates with denominator 1,000.
3. Can the final settlement report be published? Why?
4. If the 8 FKs get new parents in the next snapshot, can `action='ACCEPT'` be updated directly?
5. If the 2 ledger conflicts turn out to be business-valid, what additional evidence and decision must be stored?
6. Why must you not compute only the ratio of "records entering curated" to claim 100% completeness?

### Scenario B: Check Errors and Critical Records

One logical payment has three rules:

~~~text
R1: currency valid
    COMPLETE, PASS
R2: amount matches ledger
    CHECK_ERROR, UNKNOWN (lookup service outage)
R3: no duplicated financial side effect
    COMPLETE, FAIL, CONFIRMED, CRITICAL
~~~

**Questions:**

1. Why is `R2` neither a PASS nor a FAIL on value?
2. What should the composite decision be?
3. Can the payment proceed because 2/3 rules completed?
4. If R3 were only SUSPECTED instead of CONFIRMED, how should the record state change?
5. If a reviewer confirms R3 came from a resent raw message with no second side effect, what needs fixing: business data, rule calculation, or action?
6. Give a case where downstream must still be blocked even when record rule results are ACCEPT.

### Scenario C: Measurement and Completely Missing Source

On a given day, the system expects data from `ORDER_API` and `BANK_SETTLEMENT`. `ORDER_API` has 9,990 records and 9,990 decisions. `BANK_SETTLEMENT` does not appear in `dq_run_manifest`, yet the dashboard reports:

~~~text
accept_count = 9990
warn_count = 0
reject_count = 0
quarantine_count = 0
reported_accept_rate = 100%
~~~

**Questions:**

1. What does this 100% reflect, and what does it omit?
2. How can a completely missing source be detected?
3. Can `BANK_SETTLEMENT` be recorded as having 0 errors?
4. What is the appropriate state of the final settlement report?
5. If the bank sends backfill data tomorrow, may today's "on-time" status be changed?
6. Name four dashboard metrics to add to alert properly on this situation.

### Scenario D: Policy and Schema Design

A platform processes customer, order, and payment data. There are four failure modes: missing nickname, marketing email without consent, invalid currency, and a temporarily unreachable lookup source.

**Requirements:**

1. Propose actions for each failure mode across **two intended usages**: analytics dashboard and executing financial/marketing side effects.
2. List at least eight metadata fields for `dq_quarantine_items` and why each is needed.
3. Write an explainable precedence rule when one record has both FAIL REJECT, FAIL QUARANTINE, and a mandatory CHECK_ERROR.
4. State a mechanism preventing producers from infinitely resending poison messages.
5. Design an idempotency key for an event and a key for a **decision version**; explain why they differ.
6. Describe the transactional outbox and where duplicate side-effect risk still remains.
7. State the conditions to RELEASE an item after correction and data access controls.
8. Propose at least six test cases, covering payload conflict, erasure, missing source, and check errors.

### Suggested Answers

**Scenario A**

1. A **ACCEPT 960**; B **WARN 20**; C **REJECT 10**; D/E **QUARANTINE 10**.
2. ACCEPT = **96%**; WARN = **2%**; REJECT = **1%**; QUARANTINE = **1%**.
3. **No**, per settlement policy, because two unresolved ledger conflicts remain. Record-level ACCEPT does not automatically authorize a final report.
4. **No.** Needs a new source snapshot/revision, revalidation of mandatory rules, and issuance of a new decision version.
5. Needs reconciliation with the authoritative ledger, valid time, currency, reviewer/approval, reason codes, and revalidation. If genuinely valid, issue a **new ACCEPT/WARN** with audit; if invalid, apply correction or REJECT after review.
6. Because REJECT/QUARANTINE data and expected sources/records that never arrived may be absent from curated; an **expected manifest** and pre/post record counts are required.

**Scenario B**

1. `R2 CHECK_ERROR` is **loss of verification capability**, not a conclusion that the data is right or wrong.
2. **BLOCKED_WITH_GAPS**: there is one confirmed critical violation and one errored mandatory check; keep both reason codes.
3. **No.** A hard gate cannot be offset by a 2/3 rule completion/pass ratio.
4. When R3 is only SUSPECTED, there is no confirmed critical; mandatory R2 is still CHECK_ERROR → record becomes **CHECK_ERROR/HOLD** per the example precedence, while still recording `R3 suspected` for review. Once the checker recovers, if suspicion remains, QUARANTINE.
5. Fix/adjust the **double side-effect counting rule** or evidence, rather than altering payment data. Raw retries can be valid when idempotency holds.
6. For example, required `BANK_SETTLEMENT` source is not COMPLETE; the report gate must block even if individual orders are ACCEPT.

**Scenario C**

1. 100% only reflects **9,990 observed and evaluated records**; it does not prove the other source arrived. The denominator omits `BANK_SETTLEMENT`.
2. Build an expected source grid from the registry and LEFT JOIN manifest/heartbeat, reporting `MISSING_MANIFEST`.
3. **No.** Lack of measurement does not mean zero errors.
4. `PENDING/BLOCKED/CHECK_ERROR` depending on deadline and source policy; **do not release the final report** while the mandatory bank source is unreconciled.
5. **No.** Completeness can be recovered in a new snapshot, but the old day's timeliness/as-of outcome must be preserved.
6. Examples: `expected_source_count`, `manifest_complete_pct`, `missing_manifest_count`, `decision_coverage_pct`, `check_error_count`, `pending_rule_count`, `unresolved_critical_count`.

**Scenario D**

1. Missing nickname → WARN or ACCEPT if not applicable. Marketing lacking/revoked consent → **do not use for marketing**, suppression/quarantine/reject per policy, never WARN and send. Invalid currency in finance → REJECT/QUARANTINE. Mandatory lookup outage → `CHECK_ERROR/HOLD`; analytics may have a separate usage branch with limits if the rule is optional.
2. Examples: `quarantine_id`, `tenant/source`, `logical_key`, `raw_ref`, `run/snapshot`, `policy_version`, `violation_codes`, `severity`, `state`, `owner/due_at`, `reviewer/evidence_ref`, `release_version`.
3. Example: suppression first; confirmed critical with gaps → BLOCKED_WITH_GAPS; mandatory CHECK_ERROR → CHECK_ERROR/HOLD (keeping other FAILs); once checks are complete, QUARANTINE > REJECT > WARN > ACCEPT per illustrative policy. Never choose by arbitrary execution order.
4. **Bounded retries with backoff** for technical errors; confirmed invalid business payloads → REJECT/QUARANTINE and producer feedback; never NACK indefinitely.
5. Event key `(tenant_id, source_system, event_id)` identifies the logical event; decision key adds `run_id, policy_version, snapshot/version` to reproduce a single evaluation. Resending an event should not create a new side effect, whereas policy v2 may produce a **new decision**.
6. Decision + outbox in the same transaction; publisher/consumer may still see redelivered messages. Requires consumer idempotency and reconciliation of external side effects.
7. Sourced correction, rights/suppression check, mandatory revalidation on new snapshot, appropriate audit/reviewer, idempotent publish, and preservation of old quarantine state.
8. Tests: missing mandatory result; CHECK_ERROR; PENDING; confirmed critical; suspected failure; REJECT+QUARANTINE; erasure; same-event retry; payload conflict; missing manifest; late parent; policy change; unauthorized release.

## Key Takeaways

- **ACCEPT, WARN, REJECT, and QUARANTINE are distinct handling decisions**, not simply four degrees of "right/wrong". WARN is conditional, REJECT requires source feedback, and QUARANTINE requires an owner and a recovery workflow.
- **Rule result, evidence, severity, policy action, and lifecycle must be kept separate.** `CHECK_ERROR`/`PENDING` are unmeasured states, not PASS or confirmed data FAIL.
- Decisions require **one logical record and one policy version**, evaluating all mandatory rules, prioritizing suppression/critical gates, and keeping **all reason codes**.
- A record with multiple failing rules is still **one handled record**; do not mix **rule failures** with **invalid record counts** or raw retries with business events.
- **High pass rates cannot override critical risks**: double-charges, consent violations, missing settlement manifests, or unresolved ledger conflicts can block outputs regardless of aggregate score.
- **Quarantine is a governed lifecycle**: preserve evidence safely, enforce PII access controls, review, correction, revalidation, SLA, and versioned release; never auto-release on a timer.
- **Replay protection requires idempotency at both decisions and side effects.** `ON CONFLICT DO NOTHING` cannot catch payload conflicts; an outbox alone does not create end-to-end exactly-once externally.
- In `DATA_QUALITY`, robust invalid data handling combines **completeness, validity, accuracy, consistency, uniqueness, and timeliness**, expected sources/manifests, SQL/Java parity, transparent metrics, and auditing to **keep usable data flowing without letting dangerous data through**.
