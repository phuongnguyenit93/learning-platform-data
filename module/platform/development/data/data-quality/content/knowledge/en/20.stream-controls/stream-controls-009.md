# Routing Defective Events to an Evidenced Quarantine Stream

**Chapter:** Stream Controls  
**Module:** `DATA_QUALITY`  
**Language:** English

A Kafka stream ingests `PAYMENT_CAPTURED` events. Within one minute, the pipeline hits three situations:

- Event `E-1001` has `currency="??"`, violating an established payment contract.
- Event `E-1002` has a `customer_id` not yet found in the reference snapshot, yet the system knows customer data can arrive late.
- Event `E-1003` is structurally valid, yet the ledger reconciliation service times out; the pipeline **does not know** whether the amount is right or wrong.

Publishing all three to an `errors` topic with `invalid_data=true` conflates three fundamentally different cases. Logging "parse error" and committing offsets leaves operators without enough context to locate the original message. Emitting error records containing raw account numbers into a widely readable topic turns monitoring into a data leak risk. And if a consumer successfully writes to the quarantine stream yet crashes before committing its offset, a retry can **create duplicate quarantine records or duplicate business side effects**.

A **quarantine stream** is a controlled processing route for events **barred from flowing straight into primary outputs** at decision time. Every quarantine action requires **sufficient evidence to identify, explain, investigate, and re-evaluate**, paired with idempotency, access control, SLAs, and source provenance.

Within `DATA_QUALITY`, "sufficient evidence" means more than an exception message. It binds the event, source, time context, check versions, and handling decisions to the six quality dimensions: **completeness, validity, accuracy, consistency, uniqueness, and timeliness**. This lesson covers architecture, contracts, PostgreSQL SQL, Java 17+, Kafka-style stream handling, metrics, and operations from fault detection through **release** clearance.

## Learning Objectives

After this lesson, learners can:

1. Distinguish `ACCEPT`, `WARN`, `REJECT`, and `QUARANTINE` from `PENDING`, `CHECK_ERROR`, and `UNKNOWN` in streaming pipelines.
2. Design a **quarantine envelope** carrying identity, provenance, rule evidence, execution context, security scope, and lifecycle metadata.
3. Distinguish **business-invalid events**, **suspected violations**, **late reference data**, **malformed payloads**, and **technical checker failures**.
4. Determine when to **ACK/commit offsets**, when to enforce bounded retries or pause partitions, and when to persist a durable quarantine receipt first.
5. Preserve idempotency across broker redeliveries, producer retries, replays/backfills, and manual re-processing.
6. Prevent quarantine topics from becoming **PII leak vectors**, "indefinite dumping grounds," or backdoors bypassing data-quality rules.
7. Write SQL storing receipts, cases, rule results, evidence, decision versions, and resolution states; compute backlogs and error rates with accurate denominators.
8. Build a deterministic Java policy engine evaluating all mandatory rules.
9. Design **revalidation/release** paths with approvals, snapshots, idempotent publishing, and hard gates.
10. Test failure modes including poison messages, serializer errors, missing source manifests, duplicate partition offsets, post-write timeouts, and unknown side-effect states.

## 1. "Quarantine" Is a Flow-Control Decision, Not a Catch-All Error Label

### 1.1. Four Actions and Three Incomplete States

| Status / Action | Admitted to Serving Data? | Meaning | Next Path |
| --- | --- | --- | --- |
| **`ACCEPT`** | Yes, if batch/product gates pass | Full mandatory rule set passed contract | Curated / output |
| **`WARN`** | Conditionally by usage | Permitted warning present | Curated + warning ledger, remediation |
| **`REJECT`** | No | Confirmed violation under non-admissible policy | Producer feedback, reject audit; compliant retention |
| **`QUARANTINE`** | No | Controlled hold for verification/correction | Case/owner/SLA, correction or recheck |
| **`PENDING`** | Not in finalized outputs | Temporary unmet dependency: late parent, open window | Await watermark/deadline or stateful join |
| **`CHECK_ERROR`** | Not for usages requiring that rule | Validator/dependency failed to complete; data truth unconfirmed | Technical hold and bounded retry |
| **`UNKNOWN` / `UNVERIFIABLE`** | No if mandatory checks require verification | Lacking evidence for rule outcome | Supply evidence or escalate |

**`QUARANTINE` is a routing action**, whereas `PENDING` and `CHECK_ERROR` are **causes/measurement states**. A case can reside in the quarantine store with `handling_action=QUARANTINE` and `evaluation_state=CHECK_ERROR` without claiming the event is "confirmed bad."

### 1.2. DLQ and Quarantine Are Not Always the Same Thing

| Mechanism | Primary Goal | Examples | Recovery Condition |
| --- | --- | --- | --- |
| **Technical dead-letter queue (DLQ)** | Isolate messages unprocessable by consumer after errors/retries | Deserialization failure, incompatible encoding, poison payload | Fix connector/schema/parser then replay |
| **Business quarantine stream** | Hold events posing quality/semantic risks | Amount disagrees with ledger, suspected duplicate event | Source reconciliation, correction, revalidation |
| **Technical hold / retry topic** | Await dependency or pipeline recovery without asserting bad data | Registry lookup timeout, database unavailable | Retry same input/context or updated checker |
| **Reject / audit stream** | Report confirmed violations barred from entry | Confirmed bad contract currency, invalid key | Producer fixes and emits contract-valid revision |
| **Security suppression flow** | Enforce erasure/processing restrictions, blocking replay restoration | Consent revoked, erasure approved | Governance rules; never "release" as routine DQ fix |

A platform may host DLQs and business quarantine on shared messaging infrastructure, yet **contracts, ACLs, SLAs, lifecycles, and root causes must never be lumped blindly together**.

### 1.3. Never Use Exception Classes as the Final Decision

A `NumberFormatException` can occur because:

- Payload genuinely contains illegal characters violating the source contract.
- Parser code mishandles valid decimal formatting from a new source.
- A schema migration rolled out out of sync.
- Message bytes truncated in transport.

Catching the exception and immediately stamping `REJECT_BAD_DATA` without raw references and schema/version context produces false rejects. Likewise, a `country_code` rule timing out never proves `country_code` is invalid.

## 2. Establish Identity Before Choosing a Route

### 2.1. Distinguishing Multiple Grains

| Key / Context | Example | Role |
| --- | --- | --- |
| **Broker coordinates** | `cluster/topic/partition/offset` | Locate one **physical log record** in a specific cluster |
| **Transport receipt ID** | `rcpt-5839` | Audit each individual ingestion receipt |
| **Source event key** | `(tenant,source,event_id,revision)` | Identify a logical event version across retries |
| **Business entity key** | `customer-123`, `order-456` | Look up entities and current states |
| **Business operation key** | `capture-payment-789` | Prevent duplicate financial side effects |
| **Rule evaluation key** | `(event version,policy version,source snapshot,run)` | Reproduce check outcomes |
| **Quarantine case key** | `(tenant,source,event key/revision,policy)` | Prevent endless duplicate cases on redelivery |
| **Quarantine attempt / receipt key** | `consumer/cluster/topic/partition/offset` or stable receipt ID | Distinguish physical receipt attempts |

**Offsets are not business event IDs.** Events shift offsets after replays into new topics, cross-region replication, or producer retries. One business operation can emit multiple events (`AUTHORIZED`, `CAPTURED`, `REFUNDED`). Never substitute offsets or `order_id` indiscriminately.

### 2.2. Broker Coordinates Are Meaningful Only Within Namespace and Epoch

To pinpoint a physical record, retain at least:

~~~text
cluster_id
topic_namespace / topic_name
partition_id
offset
source_log_generation_or_snapshot (if available)
~~~

Offset `1001` across two topics is **not the same message**. Recreating or repartitioning topics changes offsets while logical events stay fixed. Under compaction or retention expiry, old offsets remain **historical locators**, not guarantees the message stays readable; pair them with permissioned, properly retained raw archives.

### 2.3. Blank Keys Must Never Collapse Into Literal `"UNKNOWN"`

If parsing fails before `source_event_id` can be read, never lump all such messages under one logical key `UNKNOWN`. Track a **stable physical receipt reference** and handle `INVALID_IDENTITY/UNPARSEABLE` individually; persist encrypted raw bytes with checksums, provenance, and offsets for diagnosis.

If `event_id` is absent under a faulty producer contract, policy can `REJECT` immediately; if unparseable due to a schema registry outage, **do not classify it as a business fault**—place on technical hold.

## 3. Classifying Faults by Evidence and Impact

### 3.1. Typical Decision Matrix

| Observation | Evidence State | Initial Action | Reason |
| --- | --- | --- | --- |
| `currency="??"` under enum contract v4 with healthy schema registry | `CONFIRMED_FAIL` | `REJECT` or `QUARANTINE` per policy | Verified domain violation |
| `customer_id` missing parent while parent stream lags watermark | `PENDING_DEPENDENCY` | `PENDING` / holding state | Referential integrity inconclusive |
| Parent still absent past deadline and source confirmed complete | `CONFIRMED_ORPHAN` (given full semantics/source) | `QUARANTINE`/`REJECT` per severity | Evidenced missing parent |
| Ledger lookup timeout; amount unreconciled | `CHECK_ERROR` | Technical hold / quarantine | Accuracy inconclusive |
| Undeserializable broker message with raw bytes saved | `UNPARSEABLE` | Technical DLQ / quarantine per contract | Fix parser/schema; lacks trusted logical ID |
| Same event ID/revision, differing fingerprint | `CONFIRMED_KEY_CONFLICT` | `QUARANTINE_CONFLICT` | Never silently pick "first wins" |
| Exact retry with matching fingerprint | `CONFIRMED_REDELIVERY` | Return stored outcome, open no new case | Transport redelivery |
| Confirmed double-charge | `CONFIRMED_CRITICAL` | Block side effect + incident, quarantine/evidence | Severe impact regardless of rate |
| Event past event-time window yet within grace period | `LATE_BUT_ALLOWED` | Handle per window policy | Not necessarily invalid |
| Event past final watermark altering published reports | `LATE_CORRECTION` | Reconciliation / restatement route | Never silently rewrite old SLAs |
| Approved erasure/suppression | `USAGE_FORBIDDEN` | `SUPPRESSED` | Bar release or restoration from quarantine |

Never force one action onto every context: exploratory analytics may `WARN` on unmapped region codes, whereas payment capture demands verified currencies and ledger matches prior to side effects.

### 3.2. Six Quality Dimensions in Streaming Events

| `DATA_QUALITY` Dimension | Streaming Example | Form of Evidence |
| --- | --- | --- |
| **Completeness** | Event lacks `payment_id`; partition lacks heartbeat/manifest | Rule finding + expected-source watermark/manifest |
| **Validity** | Out-of-enum currency, unparseable timestamp | Schema/contract version, field path, masked value context |
| **Accuracy** | Amount disagrees with ledger | As-of snapshot, reference ID, tolerance, evidence ref |
| **Consistency** | Payment points to customer non-existent at valid time | Parent source version, join key, watermark/deadline |
| **Uniqueness** | Same operation executed twice, key-payload conflict | Operation ledger, event ID/revision, fingerprints |
| **Timeliness** | Event breaches SLA or arrives past window close | Event time, ingest time, deadline, watermark, policy |

**Quarantines do not replace profiling.** A stream recording only caught faults **cannot reveal missing sources** if a producer vanishes entirely; maintain expected-source grids, checkpoint tracking, and manifests/heartbeats independently.

### 3.3. Severity, Confidence, and Recoverability Are Orthogonal Axes

Three independent dimensions:

1. **Severity / impact:** damage if corrupted data gets consumed.
2. **Evidence confidence:** confirmed breach vs. suspected signal vs. checker failure.
3. **Recoverability:** can await references, source corrections, parser fixes, or requires permanent rejection.

A `CRITICAL` rule returning `UNKNOWN` from a checker outage **is not counted as confirmed fraud**, yet **must not publish** if mandatory. A confirmed `LOW` issue may pass as `WARN` without quarantine when contracts permit.

## 4. Quarantine Must Preserve Originals Without Leaking Payloads

### 4.1. Processing Pipeline Architecture

~~~mermaid
flowchart TD
    A[Producer / Source] --> B[Kafka input topic or event bus]
    B --> C[Raw receipt + controlled provenance]
    C --> D[Parse and validate context/schema]
    D --> E[Mandatory + advisory DQ rules]
    E --> F{Evaluation complete and policy action?}
    F -->|ACCEPT| G[Curated staging]
    F -->|WARN| H[Curated staging + warning ledger]
    F -->|REJECT| I[Reject audit + producer feedback]
    F -->|QUARANTINE| J[Durable quarantine event + evidence refs]
    F -->|PENDING/CHECK_ERROR| K[Bounded hold/retry + clear reason]
    D -->|Malformed/unknown schema| L[Technical DLQ or hold with raw ref]
    J --> M[Quarantine case store + owner/SLA]
    K --> M
    L --> M
    M --> N[Review, correction, or checker recovery]
    N --> O[Revalidate under updated snapshot and policy]
    O --> P{Rules, permissions, and product gates pass?}
    P -->|No| M
    P -->|Yes| Q[Idempotent release + decision audit]
    G --> R[Product/batch/stream gate]
    H --> R
    R --> S{Publish permission?}
    S -->|Yes| T[Downstream consumers]
    S -->|No| U[Hold output version, incident/reconciliation]
    Q --> R
~~~

A message **ACKed at transport** is not automatically `ACCEPT`ed for data quality; it may simply have **persisted safely to quarantine** so the stream can keep advancing. Conversely, committing offsets prematurely before durable evidence/quarantine writes **destroys recoverability**.

### 4.2. Scope of "Durably Persisted"

Know which boundary guarantees recovery across architectures:

- **Kafka read-process-write inside one transactional Kafka domain:** quarantine records and consumer offsets commit atomically in **one Kafka transaction** when configured properly, with downstream consumers set to `read_committed`.
- **Database + Kafka span two systems:** no automatic cross-system atomicity exists. Use durable intake/inbox, transactional outboxes, or audited retry/idempotency protocols.
- **Object store + broker:** require durable raw references, immutable object versions, and publish preconditions; never treat S3/blob writes plus Kafka offset commits as atomic.
- **External payments/emails:** require business operation idempotency and reconciliation; Kafka/DLQ guarantees never automatically protect external APIs.

**Never claim "end-to-end exactly once"** solely from unique constraints or Kafka transactional producers. Specify the exact **guarantee boundary** and which records can redeliver.

## 5. Quarantine Envelope: Minimum Sufficient Evidence to Explain

### 5.1. Required Source and Identity Fields

A structured envelope should contain:

| Group | Fields | Purpose |
| --- | --- | --- |
| **Quarantine identity** | `quarantine_event_id`, `case_id`, `attempt_id` | Separate routing event, case, and attempt |
| **Tenant / source** | `tenant_id`, `source_system`, `source_contract_version` | Access scoping and business-key context |
| **Broker provenance** | `cluster_id`, `topic_name`, `partition`, `offset`, `record_timestamp` | Trace raw messages while broker retention lasts |
| **Logical identity** | `source_event_id`, `source_revision`, `entity_type`, `entity_ref`, `operation_ref` | Deduplicate/replay at exact grain |
| **Original input** | `raw_object_ref`, `raw_sha256`, `raw_byte_length` | Verify byte integrity inside protected archive |
| **Canonical payload** | `canonicalization_version`, `canonical_fingerprint` | Detect same-key business payload conflicts |
| **Execution context** | `ingest_run_id`, `evaluation_run_id`, `input_snapshot_id`, `event_time`, `ingested_at` | Reproduce as-of ordering and timeliness |
| **Decision** | `handling_action`, `evaluation_state`, `decision_version`, `policy_version` | Clarify why event was quarantined |
| **Validation evidence** | `rule_id`, `rule_version`, `rule_outcome`, `severity`, `evidence_state`, `reason_code`, `field_path` | Explain exact rule findings beyond exception strings |
| **Dependency evidence** | `reference_snapshot_id`, `dependency_state`, `watermark`, `deadline` | Distinguish late parents from confirmed orphans |
| **Governance** | `classification`, `retention_policy_id`, `access_scope`, `owner_team`, `review_due_at` | Enforce ACLs, retention, SLAs |
| **Lifecycle** | `case_state`, `retry_count`, `last_attempt_at`, `resolution_ref`, `release_ref` | Track investigation and remediation |

Not every field populates for every record. Unparseable payloads lack `source_event_id` or `event_time`. Distinguish `MISSING`, `UNPARSEABLE`, and `NOT_APPLICABLE`; **never backfill synthetic placeholder IDs** that collide disparate records into one event.

### 5.2. Safe Envelope Example for Currency Violation

~~~json
{
  "schemaVersion": "dq-quarantine-v1",
  "quarantineEventId": "qe-A-ORDER-E1001-r1-POL3",
  "caseId": "case-A-ORDER-E1001-r1",
  "attemptId": "receipt-A-input-p2-o501",
  "tenantId": "A",
  "sourceSystem": "PAYMENT_GATEWAY_A",
  "sourceContractVersion": "payment-v4",
  "sourceEventId": "E-1001",
  "sourceRevision": 1,
  "broker": {
    "clusterId": "cluster-primary",
    "topic": "payments.input.v1",
    "partition": 2,
    "offset": 501
  },
  "payload": {
    "rawObjectRef": "secure-ref:raw/payment/receipt-501",
    "rawSha256": "sha256:illustrative-digest",
    "canonicalizationVersion": "payment-canon-v3",
    "canonicalFingerprint": "sha256:illustrative-canonical"
  },
  "context": {
    "ingestRunId": "ingest-20261210-a",
    "evaluationRunId": "evaluation-20261210-a",
    "sourceSnapshotId": "source-snap-20261210",
    "rulePolicyVersion": "DQ-PAY-v3",
    "eventTime": "2026-12-10T01:00:00Z",
    "observedAt": "2026-12-10T01:00:03Z"
  },
  "evaluation": {
    "handlingAction": "QUARANTINE",
    "evaluationState": "COMPLETE",
    "decisionReason": "REQUIRED_DOMAIN_VIOLATION",
    "findings": [
      {
        "ruleId": "PAYMENT_CURRENCY_DOMAIN",
        "ruleVersion": "4",
        "outcome": "FAIL",
        "evidenceState": "CONFIRMED",
        "severity": "HIGH",
        "reasonCode": "CURRENCY_NOT_ALLOWED",
        "fieldPath": "/currency",
        "evidenceRef": "secure-ref:evidence/pay-501-currency"
      }
    ]
  },
  "case": {
    "state": "OPEN",
    "ownerTeam": "payment-data-stewards",
    "retentionPolicyId": "PAYMENT-QUARANTINE-R1",
    "classification": "CONFIDENTIAL",
    "accessScope": "steward-payment-dq"
  }
}
~~~

**This is sample illustrative data**, not live hashes, production schemas, or deployed IAM scopes. It carries **opaque references** to payloads/evidence; exclude card numbers, IBANs, emails, raw event payloads, and tokens. UTC timestamps, owners, and retention IDs here are placeholders to be replaced by real contracts.

### 5.3. Stable Reason Codes, Controlled Field Values

Emit:

~~~text
reason_code = CURRENCY_NOT_ALLOWED
field_path  = /currency
rule_id     = PAYMENT_CURRENCY_DOMAIN
rule_ver    = 4
evidence_ref = secure-ref:evidence/pay-501-currency
~~~

Never emit:

~~~text
error = "Card 4111... of customer user@example.com bad currency, raw API key ... "
~~~

Raw exception messages leak PII/secrets and vary across library releases, making poor **API/metric keys**. Keep scrubbed traces strictly for controlled debugging, never as standalone business evidence.

### 5.4. Preserve All Findings, Not Only the First Failure

One event can trigger simultaneously:

~~~text
R1: currency FAIL CONFIRMED HIGH
R2: amount ledger CHECK_ERROR UNKNOWN CRITICAL (validator timeout)
R3: optional note FAIL CONFIRMED LOW
~~~

The quarantine case must preserve **all three results**, including checks that failed to run. Dropping `R2` after seeing `R1` risks releasing the event once currency is fixed while `R2` was never evaluated. Precedence picks one action, yet **evidence must never truncate upon the first blocking fault**.

## 6. Designing Auditable, Reproducible Evidence

### 6.1. Four Layers of Evidence

| Layer | Examples | Proves | Does Not Prove |
| --- | --- | --- | --- |
| **Source provenance** | Topic, partition, offset, producer, raw object version, manifest | **Which physical message** entered the system | Business validity of contents |
| **Payload integrity** | Byte length, raw SHA-256, immutable object version | Copy matches stored raw bytes | Event uniqueness or valid currency |
| **Rule evidence** | Rule definition/version, field path, outcome, snapshot, reason code | **Why** the validator scored PASS/FAIL/UNKNOWN | Validator bug-freedom or reference accuracy |
| **Decision / audit** | Policy version, reasons, approver, lifecycle transitions | **Who/which policy** quarantined or released at time T | Downstream applied side effects once |

Forensic investigations inspect all four layers together rather than a single `error_message` string.

### 6.2. Raw Hash Differs From Canonical Fingerprint

Two JSON payloads with identical business semantics yet reordered keys:

~~~json
{"amount_minor":500000,"currency":"VND"}
~~~

~~~json
{"currency":"VND","amount_minor":500000}
~~~

produce **different raw SHA-256 digests** yet the **same canonical business fingerprint** under semantic normalization. Conversely, 500,000 VND and 500,000 USD are never equivalent despite equal numeric values.

Persist **both** when possible:

~~~text
raw_sha256             = digest over exact raw archive bytes
raw_byte_length        = byte count
raw_archive_object_ver = immutable object version / contract ETag
canonical_fingerprint  = digest under business schema version
canonicalization_ver   = normalization rule version
~~~

Never use canonical hashes as **business operation identities**: two genuine payments can carry identical amounts and currencies. And never use raw hashes to test **semantic equivalence** across encoding changes.

### 6.3. When No Readable Payload Exists

Consumers can fail right at deserialization. A minimal quarantine receipt retains:

~~~text
quarantine_event_id (deterministic physical identity)
cluster / topic / partition / offset
raw bytes reference (encrypted object store)
raw byte length / raw SHA-256
serialization format / schema ID (if safely extractable)
deserializer version / error code
ingested_at / processor version
parse_status = UNPARSEABLE
logical_event_id = UNKNOWN_NOT_EXTRACTED
retention/access policy
~~~

`logical_event_id=UNKNOWN_NOT_EXTRACTED` is a **reporting status**, never a unique-constraint business key merging unrelated poison messages.

If the raw object store also experiences an outage, never commit offsets claiming "moved to quarantine" without durable evidence storage. Pause/retry boundedly or halt the partition; dropping bytes to a DLQ without raw payload requires explicit policy sign-off logging lost recoverability.

### 6.4. Error Codes, Field Paths, and Friendly Descriptions

A finding entry:

~~~text
rule_id        = PAYMENT_ALLOWED_CURRENCY
rule_version   = 4
outcome        = FAIL
evidence_state = CONFIRMED
severity       = HIGH
field_path     = /payment/currency
reason_code    = CURRENCY_OUTSIDE_ALLOWED_SET
detector       = currency-domain-validator/2.3
reference_id   = payment-domain-snapshot-20261210
~~~

UI descriptions explain **impact and next action**: "Currency code is outside the allowed set of contract `payment-v4`; producer must fix and send a new revision." Omit sensitive raw values from shared messages; authorized reviewers inspect raw artifacts through `evidence_ref`.

### 6.5. References Must Be Versioned

If `customer_id=C-7` lacks a parent at 01:00 yet finds it at 01:05, querying the live registry at 01:06 fails to reproduce the original failure. Record:

- `parent_snapshot_id` or **as-of / valid-time** evaluated.
- `dependency_watermark` / readiness and grace policy.
- Lookup result state (`NOT_FOUND`, `CHECK_ERROR`, `NOT_READY`).
- Rule and canonical mapping versions.
- Timezone/currency normalization semantics where applicable.

**Revalidation** after the parent arrives is a **new decision on new evidence**, never erasing the fact that at 01:00 the checker lacked proof.

### 6.6. Chain of Custody and Retention Limits

For sensitive data:

1. Store immutable raw/evidence objects in encrypted, ACL-gated storage rather than broadcasting payloads onto open error topics.
2. Record source refs, digests, timestamps, and service identities upon receipt.
3. Reviews, corrections, and releases emit **new audit events** rather than mutating historical findings silently.
4. Bound retention under law and business policies; never retain PII indefinitely "for evidence."
5. Propagate valid erasure/suppression across raw archives, quarantine stores, snapshots/backups, and downstream systems; retain minimal tombstones if allowed so replays never resurrect erased records.

Low-entropy PII hashes (email, phone) **are not automatically anonymous** against dictionary attacks. Keep sensitive digests out of broad logs and behind ACLs.

## 7. Precedence-Ordered Routing Policy and Complete Reason Codes

### 7.1. Rule Results, Evidence Confidence, and Actions Differ

Minimum attributes of a rule result:

~~~text
rule_id / version / mandatory / applicable
evaluation_state: COMPLETE | PENDING | CHECK_ERROR
outcome: PASS | FAIL | NOT_APPLICABLE | UNKNOWN
evidence_state: CONFIRMED | SUSPECTED | UNVERIFIABLE
severity: INFO | LOW | MEDIUM | HIGH | CRITICAL
on_confirmed_fail: WARN | REJECT | QUARANTINE
hard_gate: true | false
reason_code / evidence_ref / observed_at / reference_snapshot
~~~

`mandatory` requires a **trusted evaluation outcome** prior to release, though not every FAIL must REJECT—low-severity breaches may `WARN` if usage permits. `NOT_APPLICABLE` requires explicit, evidenced applicability logic.

### 7.2. Illustrative Precedence Order

1. **Approved `SUPPRESSION`/`SECURITY`** → highest priority; blocks normal release/quarantine exposure when prohibited.
2. **Confirmed critical violation** (especially duplicate side effects or unauthorized exposure) → block and incident. If a mandatory checker also errored, mark `BLOCKED_WITH_GAPS` without dropping confirmed findings.
3. **Mandatory `CHECK_ERROR` or missing required result** → technical hold/quarantine, never data FAIL.
4. **Mandatory `PENDING`** → hold with deadline/watermark; not yet final.
5. **High-severity suspected fail or confirmed fail needing investigation** → `QUARANTINE`.
6. **Confirmed non-admissible fail with no inline fix path** → `REJECT`.
7. **Permitted soft violations only** → `WARN` and proceed with warning metadata.
8. **Zero blocking findings and all mandatory rules complete** → `ACCEPT` (subject to product gates).

**One winning action never hides remaining findings.** When one record triggers both confirmed currency FAIL and ledger `CHECK_ERROR`, preserve both so fixing currency alone cannot sneak past an unverified ledger check.

### 7.3. When Should a Quarantine Event Be Emitted?

| Decision / Evaluation State | Example Topic / Stream | Must Retain |
| --- | --- | --- |
| `QUARANTINE + COMPLETE` | `dq.quarantine.business.v1` | Confirmed/suspected findings, raw refs, review owner |
| `QUARANTINE + CHECK_ERROR` | `dq.quarantine.technical.v1` or retry-hold | Dependency outage, retry budget; do not increment invalid rate |
| `PENDING` | `dq.hold.pending.v1` or deadline state store | Join key, watermark, expected dependency |
| `REJECT` | `dq.reject.audit.v1`, producer feedback | Confirmed violations, contract, reason codes |
| `UNPARSEABLE` | `dq.dlq.parse.v1` with durable raw ref | Broker coordinates, raw digest/length, parser version |
| `WARN` | Main output + warning side ledger | Usage limits, rule refs, remediation owner |
| `SUPPRESSED` | Dedicated privacy workflow | Permissions/retention; block payload leakage |

Topic names here are **architectural examples**, not provisioned resources. Choose namespaces, partition counts, retentions, and ACLs per operational requirements.

### 7.4. Never Govern Solely by "Failure Count"

An event with:

~~~text
3 LOW advisory failures (missing optional description)
1 CRITICAL confirmed duplicate side effect
aggregate pass ratio = 99.9%
~~~

must still **BLOCK the business side effect**. Hard gates act independently of aggregate scores. Conversely, 100 `CHECK_ERROR`s from a registry outage do not prove 100 defective records; report **measurement reliability** separately.

## 8. Event Time, Watermarks, and Late Arrivals

### 8.1. Distinct Clocks

| Timestamp | Meaning | Caution |
| --- | --- | --- |
| `event_occurred_at` | Business occurrence time per source | Watch timezone parsing errors and clock skew |
| `source_committed_at` | Source commit timestamp if supplied | Not automatically identical to event time |
| `broker_record_timestamp` | Broker/producer-configured record timestamp | Not when the business event occurred |
| `ingested_at` | When pipeline received/persisted raw | Replaying tomorrow does not make old events new |
| `validated_at` | When rule outcome completed | Not ready time if mandatory checks remain unfinished |
| `watermark_as_of` | Processor's event-time progress signal | **Contract estimate**, never proof source is 100% complete |
| `decision_at` | When policy engine picked an action | Persist for audits and reprocessing |
| `ready_at` | When event satisfied usage eligibility | Measures data-product timeliness |

### 8.2. Late Parents: Do Not Immediately Quarantine Forever

Example:

~~~text
01:00:05  Payment E-1002 arrives; customer C-7 not yet seen.
01:00:07  Customer stream watermark has not passed event time.
01:00:08  Referential integrity rule = PENDING_DEPENDENCY.
01:01:12  Customer C-7 arrives within allowed grace period.
01:01:15  Recheck FK = PASS; payment proceeds subject to other rules.
~~~

Emitting `CONFIRMED_ORPHAN` at 01:00:08 triggers false rejects. Use **bounded pending state** / stateful joins backed by watermarks + grace periods, logging context and retry budgets. Confirm an orphan only once completeness/time evidence holds; if the parent source remains unsealed, stay **`UNKNOWN`/`PENDING_SLA_BREACH`** rather than declaring permanent corruption.

### 8.3. Watermarks Do Not Guarantee Every Event Arrived

A watermark `T=01:00` drives engine window closing, yet never supplies **expected logical IDs**. Silent sources fail to advance watermarks or hide broker lag. Critical data products must verify **source manifests/heartbeats, offset coverage, and control totals** before declaring completeness.

### 8.4. Late Events Past Deadline

When events arrive past final window close:

- Route to a **late-event reconciliation stream** to emit new snapshots/restatements.
- Never silently **mutate published aggregates** without a versioned correction protocol.
- Keep event time and ingest time separate.
- Never rewrite historical `ON_TIME` flags when records became ready past deadline.
- Do not let parsers `REJECT` valid records solely for arriving late unless contracts explicitly prohibit late arrivals.

An event that is **valid and accurate** yet delayed is a **timeliness** signal/breach, not necessarily corrupt values.

## 9. Offset Commits, Redeliveries, and Idempotency

### 9.1. Safe Ordering Before Committing Offsets

Consumer processing flow:

~~~text
read physical message
  -> identify and persist sufficient provenance/raw safely
  -> evaluate policy or durable technical hold
  -> persist ACCEPT/WARN/REJECT/QUARANTINE decision/outbox
  -> only after corresponding durable processing boundary:
       mark consumed / commit offset under reliability protocol
~~~

Committing offsets before defective events durably persist to quarantine risks **silent data loss** on crashes. Persisting quarantine before offset commits risks redelivery; pair it with **idempotent quarantine event IDs / case keys**.

### 9.2. Choosing Stable Case and Attempt Keys

~~~text
logical_case_key =
  tenant_id + source_system + source_event_id
  + source_revision + quarantine_policy_scope

physical_attempt_key =
  cluster_id + topic + partition + offset
  + receipt_generation_if_needed

decision_key =
  logical_event_identity + source_snapshot_id
  + rule_policy_version + evaluation_generation
~~~

When unparseable payloads lack a logical ID, use **stable physical record identity** for the technical DLQ without collapsing disparate poison messages. If a logical event replays through a new topic, match via **business identity** when source keys stay stable instead of opening duplicate cases over changed offsets.

### 9.3. Redelivery After Quarantine Send

~~~text
T0: read Kafka p2/offset501
T1: publish quarantine event QE-1001 succeeds
T2: consumer crashes before committing offset 502
T3: consumer restarts and re-reads p2/offset501
T4: attempts to publish QE-1001 again
~~~

Expected behavior:

- Broker/topic may see **two physical deliveries** of the quarantine message if non-transactional.
- Case store retains **one logical case** under unique constraints.
- Attempt ledger logs another physical attempt without **inflating confirmed invalid record counts**.
- Reviewers see one case per event version, not duplicate tickets.

### 9.4. Do Not Confuse Idempotent Producers With Idempotent Business State

Kafka's idempotent producer prevents duplicate broker appends within a **single producer session/sequence scope**. It cannot stop applications from **minting a new event ID** on retry, nor protect external databases or payment gateways.

A Kafka read-process-write transaction atomically commits **Kafka outputs and input offsets** inside Kafka, yet still requires stable business keys, conflict checks, and external idempotency.

### 9.5. Poison Messages Must Not Retry Forever

A schema-broken payload will still fail after 1,000 retries. Endless `NACK`ing blocks the partition. Design:

1. Separate **permanent parse/contract failures** from **transient checker outages**.
2. Use bounded retries with backoff for transient errors.
3. Once exhausted, route to durable technical DLQ/quarantine **with raw references** or raise policy incidents; keep secrets out of logs.
4. Commit source offsets **only after** durable state meets the reliability contract.
5. Persist owners, retry budgets, and next-attempt timestamps; never reset retry counts on worker restarts.

### 9.6. Pause One Partition, Not Always the Whole Stream

One event lacking an ID on partition 4 may be quarantined individually while partition 5 proceeds. However, if a **required key-mapper or authorization service** goes down across a whole tenant, admitting records risks violating contracts—policy may **pause the source/tenant**. Choose pause granularity by business blast radius and isolation boundaries.

## 10. PostgreSQL: Storing Raw Receipts, Quarantine Cases, and Evidence

Examples use PostgreSQL 14+ with illustrative schemas for **learning the control model**; production requires partitioning, retention limits, deeper foreign keys, encryption, ACLs, schema migrations, and source snapshot verification. Never dispatch live payments from demo SQL.

### 10.1. Physical Receipts Ledger

~~~sql
CREATE TABLE dq_stream_receipts (
    cluster_id TEXT NOT NULL,
    topic_generation TEXT NOT NULL,
    topic_name TEXT NOT NULL,
    partition_id INTEGER NOT NULL CHECK (partition_id >= 0),
    record_offset BIGINT NOT NULL CHECK (record_offset >= 0),
    tenant_id TEXT,
    source_system TEXT,
    source_event_id TEXT,
    source_revision BIGINT CHECK (
        source_revision IS NULL OR source_revision >= 1
    ),
    identity_state TEXT NOT NULL CHECK (
        identity_state IN (
            'PARSED', 'INVALID', 'UNPARSEABLE',
            'UNVERIFIED'
        )
    ),
    raw_object_ref TEXT NOT NULL,
    raw_sha256 TEXT NOT NULL,
    raw_byte_length BIGINT NOT NULL CHECK (
        raw_byte_length >= 0
    ),
    canonicalization_version TEXT,
    canonical_fingerprint TEXT,
    first_received_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (
        cluster_id, topic_generation,
        topic_name, partition_id, record_offset
    ),
    CHECK (
        identity_state <> 'PARSED'
        OR (
            tenant_id IS NOT NULL
            AND source_system IS NOT NULL
            AND source_event_id IS NOT NULL
            AND source_revision IS NOT NULL
        )
    )
);
~~~

**Notes:**

- Primary key identifies **one physical broker record** in a topic generation, **not a logical event**. Redeliveries of the same offset share one physical receipt row while spawning multiple **processing attempts**.
- `topic_generation` prevents collisions if topics are deleted and recreated or restored into new epochs; obtain generations reliably from infrastructure rather than ad-hoc timestamps.
- `identity_state='UNPARSEABLE'` allows NULL source event IDs while persisting evidence. Never substitute literal `"UNKNOWN"` as an event ID.
- `raw_object_ref` points opaquely to ACL-protected storage; `raw_sha256` and `raw_byte_length` verify byte integrity, not semantic validity.
- For `identity_state='UNVERIFIED'`, mark tenant/source fields from untrusted headers clearly rather than letting them drive cross-tenant authorization.

### 10.2. Quarantine Cases With Two Uniqueness Modes

~~~sql
CREATE TABLE dq_quarantine_cases (
    case_id TEXT PRIMARY KEY,
    tenant_id TEXT,
    source_system TEXT,
    source_event_id TEXT,
    source_revision BIGINT,
    physical_origin_ref TEXT NOT NULL,
    policy_version TEXT NOT NULL,
    handling_action TEXT NOT NULL CHECK (
        handling_action IN ('QUARANTINE', 'HOLD')
    ),
    evaluation_state TEXT NOT NULL CHECK (
        evaluation_state IN (
            'COMPLETE', 'PENDING', 'CHECK_ERROR'
        )
    ),
    case_state TEXT NOT NULL CHECK (
        case_state IN (
            'OPEN', 'WAITING_FOR_SOURCE',
            'RETRY_PENDING', 'UNDER_REVIEW',
            'CORRECTION_PROPOSED', 'REVALIDATING',
            'RELEASED', 'REJECTED_AFTER_REVIEW',
            'ERASED_BY_POLICY'
        )
    ),
    highest_severity TEXT NOT NULL CHECK (
        highest_severity IN (
            'INFO', 'LOW', 'MEDIUM', 'HIGH', 'CRITICAL'
        )
    ),
    decision_reason_code TEXT NOT NULL,
    owner_team TEXT NOT NULL,
    access_scope TEXT NOT NULL,
    retention_policy_id TEXT NOT NULL,
    first_detected_at TIMESTAMPTZ NOT NULL,
    last_updated_at TIMESTAMPTZ NOT NULL,
    review_due_at TIMESTAMPTZ,
    resolution_ref TEXT,
    released_by TEXT,
    released_at TIMESTAMPTZ,
    CHECK (
        (source_event_id IS NULL AND source_revision IS NULL)
        OR (
            source_event_id IS NOT NULL
            AND source_revision IS NOT NULL
            AND source_revision >= 1
            AND tenant_id IS NOT NULL
            AND source_system IS NOT NULL
        )
    )
);

-- Trusted logical identity: one case per
-- tenant/source/event/revision/policy.
CREATE UNIQUE INDEX uq_quarantine_logical_case
ON dq_quarantine_cases (
    tenant_id, source_system,
    source_event_id, source_revision, policy_version
)
WHERE source_event_id IS NOT NULL;

-- Unparseable logical ID: physical_origin_ref
-- must be a stable ingestion-assigned physical identity.
CREATE UNIQUE INDEX uq_quarantine_physical_case
ON dq_quarantine_cases (
    physical_origin_ref, policy_version
)
WHERE source_event_id IS NULL;
~~~

**Separating both paths:**

- Parsed events with trusted `(tenant,source,event_id,revision)` consolidate under one case across broker retries and cross-topic replays.
- Unparseable payloads use stable **physical origin identities** rather than forcing unrelated corrupt messages onto one key.

New policy versions can open **new decision/case versions** linked via event lineage so reviewers do not mistake them for brand new business events. `case_state='RELEASED'` never authorizes bypassing mandatory revalidation.

### 10.3. Processing Attempts and Case-to-Receipt Links

~~~sql
CREATE TABLE dq_stream_processing_attempts (
    attempt_id TEXT PRIMARY KEY,
    cluster_id TEXT NOT NULL,
    topic_generation TEXT NOT NULL,
    topic_name TEXT NOT NULL,
    partition_id INTEGER NOT NULL,
    record_offset BIGINT NOT NULL,
    processor_instance TEXT NOT NULL,
    attempt_reason TEXT NOT NULL,
    attempt_started_at TIMESTAMPTZ NOT NULL,
    attempt_finished_at TIMESTAMPTZ,
    attempt_result TEXT,
    FOREIGN KEY (
        cluster_id, topic_generation,
        topic_name, partition_id, record_offset
    )
    REFERENCES dq_stream_receipts (
        cluster_id, topic_generation,
        topic_name, partition_id, record_offset
    )
);

CREATE TABLE dq_quarantine_case_receipts (
    case_id TEXT NOT NULL
        REFERENCES dq_quarantine_cases(case_id),
    cluster_id TEXT NOT NULL,
    topic_generation TEXT NOT NULL,
    topic_name TEXT NOT NULL,
    partition_id INTEGER NOT NULL,
    record_offset BIGINT NOT NULL,
    linked_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (
        case_id, cluster_id, topic_generation,
        topic_name, partition_id, record_offset
    ),
    FOREIGN KEY (
        cluster_id, topic_generation,
        topic_name, partition_id, record_offset
    )
    REFERENCES dq_stream_receipts (
        cluster_id, topic_generation,
        topic_name, partition_id, record_offset
    )
);
~~~

For an event processed three times across consumer crashes:

~~~text
physical broker record: input/p2/offset501 -> 1 receipt row
processing attempts:       a1, a2, a3   -> 3 attempt rows
quarantine case:           E-1001/rev1   -> 1 case row
case-to-receipt link:      offset501     -> 1 link
~~~

If the producer retries at offset 502 with the same logical ID/revision, there are **two physical receipts** linked to **still one logical case**. Separating tables prevents dashboards from reporting "three bad records" for one retried event.

### 10.4. Per-Evaluation Evidence and Validator Findings

~~~sql
CREATE TABLE dq_quarantine_evaluations (
    evaluation_id TEXT PRIMARY KEY,
    case_id TEXT NOT NULL
        REFERENCES dq_quarantine_cases(case_id),
    policy_version TEXT NOT NULL,
    source_snapshot_id TEXT NOT NULL,
    validator_build TEXT NOT NULL,
    evaluation_state TEXT NOT NULL CHECK (
        evaluation_state IN (
            'COMPLETE', 'PENDING', 'CHECK_ERROR'
        )
    ),
    evaluated_at TIMESTAMPTZ NOT NULL,
    evidence_manifest_ref TEXT NOT NULL
);

CREATE TABLE dq_quarantine_rule_findings (
    evaluation_id TEXT NOT NULL
        REFERENCES dq_quarantine_evaluations(evaluation_id),
    rule_id TEXT NOT NULL,
    rule_version TEXT NOT NULL,
    mandatory BOOLEAN NOT NULL,
    check_state TEXT NOT NULL CHECK (
        check_state IN (
            'COMPLETE', 'PENDING', 'CHECK_ERROR'
        )
    ),
    outcome TEXT NOT NULL CHECK (
        outcome IN (
            'PASS', 'FAIL', 'UNKNOWN', 'NOT_APPLICABLE'
        )
    ),
    evidence_state TEXT NOT NULL CHECK (
        evidence_state IN (
            'CONFIRMED', 'SUSPECTED', 'UNVERIFIABLE'
        )
    ),
    severity TEXT NOT NULL CHECK (
        severity IN (
            'INFO', 'LOW', 'MEDIUM', 'HIGH', 'CRITICAL'
        )
    ),
    reason_code TEXT,
    field_path TEXT,
    evidence_ref TEXT,
    PRIMARY KEY (evaluation_id, rule_id),
    CHECK (
        (
            check_state = 'COMPLETE'
            AND outcome IN (
                'PASS', 'FAIL', 'NOT_APPLICABLE'
            )
        )
        OR (
            check_state <> 'COMPLETE'
            AND outcome = 'UNKNOWN'
        )
    )
);
~~~

**Preserve all mandatory check outcomes:** storing only `FAIL` rows cannot prove skipped rules ever ran. Complete evaluations reconcile against the **expected rule registry**, preserving valid `PASS` and `NOT_APPLICABLE` entries. Missing mandatory rows flag `MISSING_RESULT/CHECK_ERROR`, never `ACCEPT`.

**Never overwrite prior evaluations** on rerun. Issue a new `evaluation_id`/snapshot/version so historical reasons for quarantine and subsequent release remain intact.

### 10.5. Dedicated Outbox for Routing Events

~~~sql
CREATE TABLE dq_quarantine_event_outbox (
    outbox_event_id TEXT PRIMARY KEY,
    case_id TEXT NOT NULL
        REFERENCES dq_quarantine_cases(case_id),
    evaluation_id TEXT NOT NULL
        REFERENCES dq_quarantine_evaluations(evaluation_id),
    destination_topic TEXT NOT NULL,
    routing_event_type TEXT NOT NULL CHECK (
        routing_event_type IN (
            'CASE_OPENED', 'CASE_EVIDENCE_ADDED',
            'CASE_REVALIDATION_REQUESTED',
            'CASE_RELEASED', 'CASE_REJECTED',
            'CASE_ESCALATED'
        )
    ),
    envelope_object_ref TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    published_at TIMESTAMPTZ,
    UNIQUE (
        case_id, evaluation_id, routing_event_type
    )
);
~~~

`outbox_event_id` must be **deterministic per logical routing event**—retrying DB transactions generates no new IDs. If the publisher dispatches to Kafka then crashes before updating `published_at`, it may redeliver; **downstream consumers need idempotent inbox/case keys**. Outboxes alone never guarantee exactly-once against external APIs.

### 10.6. Case Lifecycle Audit Rather Than In-Place History Mutations

~~~sql
CREATE TABLE dq_quarantine_case_audit (
    audit_event_id TEXT PRIMARY KEY,
    case_id TEXT NOT NULL
        REFERENCES dq_quarantine_cases(case_id),
    previous_state TEXT,
    next_state TEXT NOT NULL,
    event_reason_code TEXT NOT NULL,
    actor_type TEXT NOT NULL,
    actor_ref TEXT NOT NULL,
    evidence_ref TEXT,
    occurred_at TIMESTAMPTZ NOT NULL
);
~~~

`dq_quarantine_cases.case_state` reflects current status; `dq_quarantine_case_audit` appends **every transition** keyed by `audit_event_id`. Production commits state, audit, and outbox atomically with transition guards and ownership checks. Never let consumers run `UPDATE ... SET case_state='RELEASED'` without revalidation, approvals, and authorization.

## 11. PostgreSQL: Ingesting Receipts and Opening Cases Idempotently

### 11.1. Idempotent Raw Receipt Insert by Broker Coordinates

~~~sql
BEGIN;

INSERT INTO dq_stream_receipts (
    cluster_id, topic_generation, topic_name,
    partition_id, record_offset,
    tenant_id, source_system,
    source_event_id, source_revision, identity_state,
    raw_object_ref, raw_sha256, raw_byte_length,
    canonicalization_version, canonical_fingerprint,
    first_received_at
)
VALUES (
    'cluster-primary', 'generation-1', 'payments.input.v1',
    2, 501,
    'A', 'PAYMENT_GATEWAY_A', 'E-1001', 1, 'PARSED',
    'secure-ref:raw/payment/receipt-501',
    'sha256:illustrative-raw-digest', 512,
    'payment-canon-v3',
    'sha256:illustrative-canonical-digest',
    CURRENT_TIMESTAMP
)
ON CONFLICT (
    cluster_id, topic_generation,
    topic_name, partition_id, record_offset
) DO NOTHING;

-- When INSERT inserts 0 rows: MUST re-read below and compare
-- raw_sha256/identity/snapshot against the incoming record.
SELECT
    tenant_id, source_system, source_event_id,
    source_revision, identity_state,
    raw_sha256, raw_byte_length,
    canonicalization_version, canonical_fingerprint
FROM dq_stream_receipts
WHERE cluster_id = 'cluster-primary'
  AND topic_generation = 'generation-1'
  AND topic_name = 'payments.input.v1'
  AND partition_id = 2 AND record_offset = 501
FOR UPDATE;

COMMIT;
~~~

**Never treat `ON CONFLICT DO NOTHING` as proof contents matched.** Differing raw hashes at identical broker coordinates signal wrong topic generation, archive tampering, corruption, or identity bugs—trigger **`CONFLICT/INCIDENT`** and block release.

`sha256:illustrative-*` strings are **placeholders**, not computed digests; compute real digests over bytes/canonical fields per version.

### 11.2. Opening Cases With Stable Keys

In application code, derive `case_id` from **stable namespace, event, revision, and policy**—e.g., canonical length-prefixed UTF-8 encoding hashed with domain separation rather than naive string concatenation vulnerable to delimiter collisions. Unparseable payloads derive from stable physical origins.

~~~sql
BEGIN;

INSERT INTO dq_quarantine_cases (
    case_id, tenant_id, source_system,
    source_event_id, source_revision,
    physical_origin_ref, policy_version,
    handling_action, evaluation_state, case_state,
    highest_severity, decision_reason_code,
    owner_team, access_scope, retention_policy_id,
    first_detected_at, last_updated_at, review_due_at
)
VALUES (
    'case-A-E1001-r1-POL3',
    'A', 'PAYMENT_GATEWAY_A',
    'E-1001', 1,
    'broker:cluster-primary/g1/payments.input.v1/p2/o501',
    'DQ-PAY-v3',
    'QUARANTINE', 'COMPLETE', 'OPEN',
    'HIGH', 'REQUIRED_DOMAIN_VIOLATION',
    'payment-data-stewards', 'payment-dq-reviewers',
    'PAYMENT-QUARANTINE-R1',
    CURRENT_TIMESTAMP, CURRENT_TIMESTAMP,
    CURRENT_TIMESTAMP + INTERVAL '1 day'
)
ON CONFLICT DO NOTHING;

SELECT
    case_id, tenant_id, source_system,
    source_event_id, source_revision,
    policy_version, handling_action,
    evaluation_state, case_state
FROM dq_quarantine_cases
WHERE case_id = 'case-A-E1001-r1-POL3'
FOR UPDATE;

-- MANDATORY: verify case key/policy/identity match input.
-- If context mismatches -> rollback/escalate; never attach
-- evidence under the wrong tenant or source.

INSERT INTO dq_quarantine_case_receipts (
    case_id, cluster_id, topic_generation,
    topic_name, partition_id, record_offset, linked_at
)
VALUES (
    'case-A-E1001-r1-POL3',
    'cluster-primary', 'generation-1',
    'payments.input.v1', 2, 501, CURRENT_TIMESTAMP
)
ON CONFLICT DO NOTHING;

COMMIT;
~~~

**Mandatory application invariants beyond bare SQL:**

1. Link cases and raw receipts only when **tenant, source, and identities truly match**; enforce via transaction checks or tighter foreign keys.
2. If the logical unique index hits the same event/policy under a different `case_id`, never let `ON CONFLICT DO NOTHING` ignore it silently; read by logical key, compare, and raise deterministic-ID faults.
3. `review_due_at + 1 day` is an illustrative SLA; overdue cases escalate, **never auto-release**.
4. Never overwrite active `UNDER_REVIEW` or `REVALIDATING` statuses back to `OPEN` on retries; keep current workflow state.
5. When the same logical identity arrives at offset 502 with a differing fingerprint, retain **one case** linked to the **second receipt** and emit finding `KEY_PAYLOAD_CONFLICT`, never picking "latest wins."

### 11.3. Storing Multiple Rule Findings in One Evaluation

~~~sql
INSERT INTO dq_quarantine_evaluations (
    evaluation_id, case_id, policy_version,
    source_snapshot_id, validator_build,
    evaluation_state, evaluated_at,
    evidence_manifest_ref
)
VALUES (
    'eval-E1001-DQPAYv3-SNAP01',
    'case-A-E1001-r1-POL3',
    'DQ-PAY-v3', 'source-snap-20261210',
    'dq-validator/2.3', 'COMPLETE',
    CURRENT_TIMESTAMP,
    'secure-ref:evaluation-manifest/E1001-01'
)
ON CONFLICT (evaluation_id) DO NOTHING;

INSERT INTO dq_quarantine_rule_findings (
    evaluation_id, rule_id, rule_version, mandatory,
    check_state, outcome, evidence_state,
    severity, reason_code, field_path, evidence_ref
)
VALUES
(
    'eval-E1001-DQPAYv3-SNAP01',
    'PAYMENT_CURRENCY_DOMAIN', '4', TRUE,
    'COMPLETE', 'FAIL', 'CONFIRMED',
    'HIGH', 'CURRENCY_NOT_ALLOWED', '/currency',
    'secure-ref:evidence/pay-501-currency'
),
(
    'eval-E1001-DQPAYv3-SNAP01',
    'PAYMENT_OPERATION_ID_UNIQUE', '6', TRUE,
    'COMPLETE', 'PASS', 'CONFIRMED',
    'CRITICAL', NULL, NULL, NULL
)
ON CONFLICT (evaluation_id, rule_id) DO NOTHING;
~~~

**On collision of `evaluation_id` or `(evaluation_id,rule_id)`, compare full semantic fields/fingerprints** rather than ignoring blindly. Re-running on changed inputs under an old `evaluation_id` raises **`INVALID_CONTEXT`**; allocate a new `evaluation_id`/snapshot version instead of overwriting history.

### 11.4. Outbox and Offset Commits: Choose Explicitly

**Pattern A — Kafka transactional path:** Kafka transactions commit quarantine outputs and input offsets **together inside Kafka**, ideal when all atomic writes stay within Kafka, though external Postgres audits/archives still require consistency/replay strategies.

**Pattern B — Postgres durable intake + outbox:** persist receipt, case, findings, and routing outbox **in one Postgres transaction**; commit source offsets strictly after durable intake. Publishers dispatch outboxes asynchronously and consumers enforce idempotency. Reconcile any rare discrepancies between committed offsets and durable intake.

Example outbox insert after verifying case and evaluation:

~~~sql
INSERT INTO dq_quarantine_event_outbox (
    outbox_event_id, case_id, evaluation_id,
    destination_topic, routing_event_type,
    envelope_object_ref, created_at
)
VALUES (
    'qe-A-E1001-r1-DQPAYv3-eval01',
    'case-A-E1001-r1-POL3',
    'eval-E1001-DQPAYv3-SNAP01',
    'dq.quarantine.business.v1',
    'CASE_OPENED',
    'secure-ref:envelopes/qe-E1001-01',
    CURRENT_TIMESTAMP
)
ON CONFLICT (outbox_event_id) DO NOTHING;
~~~

**Never execute outbox `INSERT`s standalone to bypass gates.** Production commits outboxes alongside verified cases/decisions, respecting topic ACLs and PII-free envelopes.

## 12. PostgreSQL: Never Infer `ACCEPT` When Check Results Are Missing

### 12.1. Manifest of Mandatory Rules by Source and Policy

~~~sql
CREATE TABLE dq_stream_rule_policy (
    policy_version TEXT NOT NULL,
    source_system TEXT NOT NULL,
    rule_id TEXT NOT NULL,
    mandatory BOOLEAN NOT NULL,
    allow_not_applicable BOOLEAN NOT NULL DEFAULT FALSE,
    failure_action TEXT NOT NULL CHECK (
        failure_action IN (
            'WARN', 'REJECT', 'QUARANTINE'
        )
    ),
    hard_gate BOOLEAN NOT NULL DEFAULT FALSE,
    policy_owner TEXT NOT NULL,
    PRIMARY KEY (
        policy_version, source_system, rule_id
    )
);
~~~

Expected rule sets must be **pre-approved and versioned**. Querying only `dq_quarantine_rule_findings` misses unexecuted rules because absent rows vanish from output.

### 12.2. Finding Mandatory Rules Lacking Reliable Results

~~~sql
SELECT
    c.case_id,
    e.evaluation_id,
    p.rule_id,
    p.mandatory,
    p.allow_not_applicable,
    COALESCE(f.check_state, 'MISSING_RESULT')
        AS check_state,
    COALESCE(f.outcome, 'UNKNOWN') AS outcome,
    CASE
        WHEN f.rule_id IS NULL THEN 'MISSING_RESULT'
        WHEN f.check_state = 'CHECK_ERROR'
            THEN 'CHECK_ERROR'
        WHEN f.check_state = 'PENDING'
            THEN 'PENDING'
        WHEN f.outcome = 'NOT_APPLICABLE'
         AND NOT p.allow_not_applicable
            THEN 'INVALID_APPLICABILITY'
        ELSE 'COMPLETE'
    END AS validation_state
FROM dq_quarantine_cases AS c
JOIN dq_quarantine_evaluations AS e
  ON e.case_id = c.case_id
JOIN dq_stream_rule_policy AS p
  ON p.policy_version = e.policy_version
 AND p.source_system = c.source_system
 AND p.mandatory = TRUE
LEFT JOIN dq_quarantine_rule_findings AS f
  ON f.evaluation_id = e.evaluation_id
 AND f.rule_id = p.rule_id
WHERE e.evaluation_id = 'eval-E1001-DQPAYv3-SNAP01'
  AND (
      f.rule_id IS NULL
      OR f.check_state <> 'COMPLETE'
      OR (
          f.outcome = 'NOT_APPLICABLE'
          AND NOT p.allow_not_applicable
      )
  )
ORDER BY c.case_id, p.rule_id;
~~~

**Notes:**

1. `MISSING_RESULT` ≠ `FAIL`: rule never executed or persisted; never call data confirmed bad.
2. `CHECK_ERROR` ≠ `PENDING`: checker outages differ from awaiting dependencies.
3. `NOT_APPLICABLE` requires authorized applicability logic; block arbitrary producer exemptions.
4. This assumes the policy registry itself is complete; protect it via independent **config/policy approval validation**.
5. When parsing fails too severely to identify `source_system`, **never guess a policy**; route to technical DLQ/hold and inspect source metadata first.

### 12.3. Counting Confirmed `FAIL`s Separately From `CHECK_ERROR`

~~~sql
SELECT
    e.policy_version,
    f.rule_id,
    f.severity,
    f.check_state,
    f.outcome,
    f.evidence_state,
    COUNT(*) AS evaluation_rule_pairs
FROM dq_quarantine_evaluations AS e
JOIN dq_quarantine_rule_findings AS f
  ON f.evaluation_id = e.evaluation_id
WHERE e.evaluated_at >=
    TIMESTAMPTZ '2026-12-10 00:00:00+07'
  AND e.evaluated_at <
    TIMESTAMPTZ '2026-12-11 00:00:00+07'
GROUP BY e.policy_version, f.rule_id,
         f.severity, f.check_state,
         f.outcome, f.evidence_state
ORDER BY f.rule_id, f.check_state, f.outcome;
~~~

This counts **rule-evaluation pairs**, not defective business events. One event failing three rules emits three rows; one case revalidated twice appears across **two evaluations**. Count distinct faulty cases via `COUNT(DISTINCT e.case_id)` in scope or over finalized decisions.

**Never fold `CHECK_ERROR`/`UNKNOWN` into `confirmed_invalid_count`.** Publish `check_error_count` and `measurement_coverage` alongside invalid rates so checker outages never look like cleaner data.

### 12.4. Detecting Key–Payload Conflicts Post-Replay

~~~sql
SELECT
    tenant_id,
    source_system,
    source_event_id,
    source_revision,
    canonicalization_version,
    COUNT(*) AS physical_receipts,
    COUNT(DISTINCT canonical_fingerprint)
        AS distinct_business_fingerprints,
    COUNT(*) FILTER (
        WHERE canonical_fingerprint IS NULL
    ) AS fingerprint_unavailable
FROM dq_stream_receipts
WHERE identity_state = 'PARSED'
  AND tenant_id IS NOT NULL
  AND source_system IS NOT NULL
  AND source_event_id IS NOT NULL
  AND source_revision IS NOT NULL
GROUP BY
    tenant_id, source_system,
    source_event_id, source_revision,
    canonicalization_version
HAVING COUNT(DISTINCT canonical_fingerprint) > 1
    OR COUNT(*) FILTER (
        WHERE canonical_fingerprint IS NULL
    ) > 0
ORDER BY physical_receipts DESC;
~~~

**Do not flag conflicts** solely because hashes differ across **distinct `canonicalization_version`s**. Grouping by version compares like-for-like; cross-version differences reflect schema migrations requiring separate audits.

`COUNT(DISTINCT ...)` skips NULLs; `fingerprint_unavailable` keeps missing digests visible. Report `identity_state='UNPARSEABLE'` separately under **technical errors** rather than pooling under NULL event IDs.

## 13. PostgreSQL: Monitoring Backlogs Without Double-Counting Incidents

### 13.1. Quarantine Backlog by Owner, Severity, and Age

~~~sql
SELECT
    owner_team,
    highest_severity,
    case_state,
    COUNT(*) AS open_cases,
    COUNT(*) FILTER (
        WHERE review_due_at IS NOT NULL
          AND review_due_at < CURRENT_TIMESTAMP
    ) AS overdue_cases,
    ROUND(
        PERCENTILE_CONT(0.95) WITHIN GROUP (
            ORDER BY EXTRACT(
                EPOCH FROM (
                    CURRENT_TIMESTAMP - first_detected_at
                )
            )
        )::NUMERIC / 3600, 2
    ) AS backlog_age_p95_hours
FROM dq_quarantine_cases
WHERE case_state IN (
    'OPEN', 'WAITING_FOR_SOURCE',
    'RETRY_PENDING', 'UNDER_REVIEW',
    'CORRECTION_PROPOSED', 'REVALIDATING'
)
GROUP BY owner_team, highest_severity, case_state
ORDER BY highest_severity, owner_team, case_state;
~~~

Cases past `review_due_at` must **escalate**, never auto-release. `backlog_age_p95_hours` measures from `first_detected_at` to now—distinct from processing latency or time-since-retry; document exact metric definitions.

### 13.2. Physical Receipts vs. Processing Attempts vs. Cases

~~~sql
WITH counts AS (
    SELECT
        COUNT(*) AS physical_receipts
    FROM dq_stream_receipts
    WHERE first_received_at >=
        TIMESTAMPTZ '2026-12-10 00:00:00+07'
      AND first_received_at <
        TIMESTAMPTZ '2026-12-11 00:00:00+07'
),
attempts AS (
    SELECT
        COUNT(*) AS processing_attempts
    FROM dq_stream_processing_attempts
    WHERE attempt_started_at >=
        TIMESTAMPTZ '2026-12-10 00:00:00+07'
      AND attempt_started_at <
        TIMESTAMPTZ '2026-12-11 00:00:00+07'
),
cases AS (
    SELECT
        COUNT(*) AS cases_opened
    FROM dq_quarantine_cases
    WHERE first_detected_at >=
        TIMESTAMPTZ '2026-12-10 00:00:00+07'
      AND first_detected_at <
        TIMESTAMPTZ '2026-12-11 00:00:00+07'
)
SELECT *
FROM counts CROSS JOIN attempts CROSS JOIN cases;
~~~

These three numbers have **different grains**; never compute `cases_opened/processing_attempts` as a **logical event defect rate**:

~~~text
100 physical receipts
120 processing attempts (20 crash retries)
5 logical quarantine cases
=> 5 business cases, not 20 or 120 invalid records
~~~

A valid `quarantine_rate` divides over **all evaluated logical event versions** (ACCEPT/WARN/REJECT/QUARANTINE) in that scope; the quarantine store alone lacks that full denominator.

### 13.3. Authorized Audit Views Without Logging Payloads

~~~sql
WITH receipt_counts AS (
    SELECT
        case_id,
        COUNT(*) AS distinct_broker_records_in_case
    FROM dq_quarantine_case_receipts
    GROUP BY case_id
)
SELECT
    c.case_id, c.tenant_id, c.source_system,
    c.source_event_id, c.source_revision,
    c.case_state, c.highest_severity,
    c.decision_reason_code, c.owner_team,
    c.first_detected_at, c.review_due_at,
    COALESCE(r.distinct_broker_records_in_case, 0)
        AS distinct_broker_records_in_case
FROM dq_quarantine_cases AS c
LEFT JOIN receipt_counts AS r
  ON r.case_id = c.case_id
WHERE c.case_state <> 'ERASED_BY_POLICY';
~~~

Count **rows in the composite-keyed link table** to obtain distinct physical broker records. Never run `COUNT(DISTINCT record_offset)` across partitions/topics where offsets repeat. Keep physical broker records distinct from processing attempts and logical cases.

### 13.4. Detecting Zero Arrivals From Required Sources

Quarantine topics see only **events that entered ingestion**. If `BANK_SETTLEMENT` stops sending completely, quarantine cases read 0 while sources still trigger **`MISSING_MANIFEST`**.

Illustrative expected-source grid:

~~~sql
WITH expected_sources(
    tenant_id, source_system, business_date
) AS (
    VALUES
        ('A', 'PAYMENT_GATEWAY_A', DATE '2026-12-10'),
        ('A', 'BANK_SETTLEMENT', DATE '2026-12-10')
),
observed_by_receipt_date AS (
    SELECT
        tenant_id,
        source_system,
        (first_received_at AT TIME ZONE
            'Asia/Ho_Chi_Minh')::DATE AS receipt_date,
        COUNT(*) AS receipts
    FROM dq_stream_receipts
    WHERE tenant_id IS NOT NULL
      AND source_system IS NOT NULL
    GROUP BY tenant_id, source_system, receipt_date
)
SELECT
    e.tenant_id, e.source_system, e.business_date,
    o.receipts,
    CASE
        WHEN o.receipts IS NULL THEN 'NO_RECEIPTS_OBSERVED'
        ELSE 'RECEIPTS_SEEN_NOT_PROOF_OF_COMPLETE'
    END AS preliminary_state
FROM expected_sources AS e
LEFT JOIN observed_by_receipt_date AS o
  ON o.tenant_id = e.tenant_id
 AND o.source_system = e.source_system
 AND o.receipt_date = e.business_date;
~~~

**Important:** checking **receipt dates** flags silent feeds, **not business-date completeness**. Event times can span midnight or backfills arrive days later. Production relies on **source calendars/manifests, event-time windows, heartbeats, and watermarks** to separate `COMPLETE_ZERO`, `PENDING`, `MISSING_MANIFEST`, and `NOT_EXPECTED`.

### 13.5. Operational Metrics Require Exact Denominators

| Metric | Correct Denominator / Unit | Common Trap |
| --- | --- | --- |
| `technical_dlq_count` | Distinct physical DLQ records with idempotency keys | One record redelivered 10 times |
| `business_quarantined_events` | Distinct logical event versions/cases | Counting 3 rule failures as 3 bad events |
| `quarantine_rate` | Unique quarantined logical events / all eligible evaluated logical events | Measuring solely from quarantine store |
| `check_error_rate` | Incomplete mandatory executions / expected mandatory executions | Lumping checker faults into data invalids |
| `pending_age_p95` | P95 age of pending states on defined clock | Confusing with topic retention age |
| `raw_receipt_retry_rate` | Exact retry physical receipts / classified physical receipts | Measuring post-dedup curated data loses retries |
| `case_open_backlog` | Unclosed cases by owner/severity | Excluding `WAITING_FOR_SOURCE` cases |
| `unauthorized_release_count` | Confirmed incidents by scope | Calling offset progression "release" |
| `critical_duplicate_effect_count` | Confirmed duplicate business-operation side effects | Keying on `source_event_id`/offset instead of operation key |
| `required_source_coverage` | `COMPLETE` sources / expected meaningful sources | Missing sources shrinking denominators |
| `quarantine_evidence_coverage` | Cases with full mandatory evidence / cases needing evidence | Logging raw PII to claim "complete evidence" |
| `reprocess_success_rate` | Authorized revalidations with valid decisions / completed revalidations | Counting unfinished retries as successes |

## 14. Lifecycle, Review, Correction, and Release

### 14.1. Never Release Straight From `OPEN`

Illustrative lifecycle:

~~~text
OPEN
  +--> WAITING_FOR_SOURCE (parent/ref/event window)
  +--> RETRY_PENDING (transient checker issue)
  +--> UNDER_REVIEW (business evidence conflict)
  +--> CORRECTION_PROPOSED (new source revision)
  +--> REVALIDATING (re-run mandatory rules)
  +--> REJECTED_AFTER_REVIEW (confirmed non-recoverable)
  +--> ERASED_BY_POLICY (erasure/suppression)

REVALIDATING
  +--> RELEASED (only with new valid decision + approval)
  +--> OPEN / UNDER_REVIEW (still insufficient evidence)
~~~

Never transition **`OPEN → RELEASED`** merely because 24 hours elapsed. Require:

1. Source correction/revision or fresh dependency evidence.
2. Revalidation of **all mandatory rules and value-dependent checks** on a versioned snapshot.
3. `ACCEPT` or `WARN` decision **permitted** for intended usage.
4. Zero `CHECK_ERROR`/`PENDING` on mandatory rules.
5. Zero blocking critical/financial/privacy/security gates.
6. Authorized reviewer/approver, full audit, and reason codes.
7. Publication via stable event ID/outbox without multiplying side effects.
8. Downstream compensation/restatement if prior records caused effects.

### 14.2. Remediation Paths by Failure Mode

| Failure Mode | Remediation | Must Prove Before Release |
| --- | --- | --- |
| Out-of-domain currency | Producer fixes and sends new revision, or approved mapping | Domain rule PASS; currency/amount consistent |
| Missing parent | Await source snapshot/watermark; rerun FK rule | Parent exists at valid-time/as-of |
| Ledger checker outage | Restore checker; retry same input or pinned snapshot | Accuracy rule COMPLETE with authoritative proof |
| Same-key payload conflict | Investigate producer/revision; apply valid correction protocol | Old fingerprint preserved; lineage and approval |
| Duplicate physical message | No business mutation; return stored outcome | Idempotent cases/outbox/side effects |
| Malformed bytes | Patch parser/schema or producer sends valid replacement | Trusted identity/schema; all mandatory rules pass |
| Late post-watermark arrival | Reconcile/restate per business contract | New completeness reconciled while preserving SLA breach |
| Erasure / suppression | Privacy governance workflow | Prohibited payload blocked from release |

### 14.3. Reviewers Must Not "Flip Statuses to Improve Scores"

Reviewers assess evidence, propose fixes, request source updates, or grant **policy-defined exceptions**. Prohibited actions:

- Flipping `CHECK_ERROR` to `PASS` while checkers remain down.
- Deleting confirmed FAIL evidence simply because values were fixed later.
- Changing `QUARANTINE` to `ACCEPT` without rerunning rules.
- Granting "exceptions" overriding privacy/consent restrictions.
- Retrying payments with fresh operation keys when prior state is `UNKNOWN_EFFECT`.
- Boosting completeness by dropping failed records from expected denominators without approval.

### 14.4. Conditional State Transitions, Not Blind Overwrites

~~~sql
-- Example authorized state transition only.
-- Application tier MUST verify fresh evaluation, approvals,
-- privacy gates, and audit writes in the same transaction.
UPDATE dq_quarantine_cases
SET
    case_state = 'REVALIDATING',
    last_updated_at = CURRENT_TIMESTAMP
WHERE case_id = 'case-A-E1001-r1-POL3'
  AND case_state IN (
      'OPEN', 'WAITING_FOR_SOURCE',
      'UNDER_REVIEW', 'CORRECTION_PROPOSED',
      'RETRY_PENDING'
  )
RETURNING case_id, case_state;
~~~

If 0 rows update, **never assume success**. Another worker may have transitioned the case to `RELEASED` or `ERASED_BY_POLICY`; read and reconcile state. Under concurrent workers, add **optimistic state versions / leases / fencing**—timestamps alone cannot prevent lost updates.

### 14.5. Releases Emit New Decision Versions

Example:

~~~text
old_case_id         = case-A-E1001-r1-POL3
old_decision        = QUARANTINE / currency FAIL
correction_event    = E-1001 revision 2
new_source_snapshot = PAY-SNAP-20261211
new_policy_version  = DQ-PAY-v3
new_evaluation_id   = eval-E1001-r2-POL3-SNAP11
new_decision        = ACCEPT (all mandatory rules pass)
reviewer_approval   = approval-ref:501
release_event_id    = stable-release-A-E1001-r2-POL3
~~~

The case transitions to `RELEASED` **referencing the new release version** and evidence; revision 1 is never silently mutated into revision 2. For operations already triggered pre-quarantine, consult the **effect ledger** so captures or notifications never repeat.

## 15. Java 17+: Deterministic Routing Policy Engine

This class implements a **pure decision function** independent of Kafka or databases: callers supply the policy registry and rule results for **one event version, one snapshot, and one context**, guaranteeing deterministic unit tests and reproducible routing.

**Assumptions:** upstream integration already validated tenant/source/event identity, source snapshots, integrity/canonicalization, and ACLs. `approvedSuppression` comes from an **independently verified governance decision**, never straight from producer payloads.

### 15.1. Complete Decision Logic Sample

~~~java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

public final class StreamQuarantineDecisionEngine {
    private StreamQuarantineDecisionEngine() {}

    public enum CheckState {
        COMPLETE, PENDING, CHECK_ERROR
    }

    public enum Outcome {
        PASS, FAIL, UNKNOWN, NOT_APPLICABLE
    }

    public enum EvidenceState {
        CONFIRMED, SUSPECTED, UNVERIFIABLE
    }

    public enum Severity {
        INFO, LOW, MEDIUM, HIGH, CRITICAL
    }

    public enum FailureAction {
        WARN, REJECT, QUARANTINE
    }

    public enum DecisionState {
        ACCEPT,
        WARN,
        REJECT,
        QUARANTINE,
        QUARANTINE_CRITICAL,
        BLOCKED_WITH_GAPS,
        HOLD_PENDING,
        HOLD_CHECK_ERROR,
        SUPPRESSED
    }

    public record RulePolicy(
            String ruleId,
            boolean mandatory,
            boolean allowNotApplicable,
            Severity severity,
            FailureAction failureAction,
            boolean criticalGate) {}

    public record RuleResult(
            String ruleId,
            CheckState checkState,
            Outcome outcome,
            EvidenceState evidenceState,
            String reasonCode,
            String evidenceRef) {}

    public record RoutingDecision(
            DecisionState state,
            boolean permittedInCuratedStaging,
            boolean quarantineOrHoldRequired,
            String routeClass,
            List<String> reasonCodes) {}

    private static boolean present(String value) {
        return value != null && !value.isBlank();
    }

    public static RoutingDecision decide(
            List<RulePolicy> expectedPolicies,
            List<RuleResult> observedResults,
            boolean approvedSuppression) {

        if (expectedPolicies == null
                || observedResults == null) {
            throw new IllegalArgumentException(
                    "Rule policy and results are required");
        }

        Map<String, RulePolicy> expected = new HashMap<>();
        int mandatoryRules = 0;
        for (RulePolicy policy : expectedPolicies) {
            if (policy == null
                    || !present(policy.ruleId())
                    || policy.severity() == null
                    || policy.failureAction() == null
                    || expected.putIfAbsent(
                            policy.ruleId(), policy) != null) {
                throw new IllegalArgumentException(
                    "Invalid/duplicate rule policy");
            }
            if (policy.criticalGate()
                    && (policy.severity() != Severity.CRITICAL
                        || !policy.mandatory())) {
                throw new IllegalArgumentException(
                    "Critical gate requires CRITICAL mandatory rule");
            }
            if (policy.mandatory()) {
                mandatoryRules++;
            }
        }
        if (expected.isEmpty() || mandatoryRules == 0) {
            throw new IllegalArgumentException(
                    "Missing approved mandatory rule registry");
        }

        Map<String, RuleResult> actual = new HashMap<>();
        for (RuleResult result : observedResults) {
            if (result == null
                    || !present(result.ruleId())
                    || !expected.containsKey(result.ruleId())
                    || result.checkState() == null
                    || result.outcome() == null
                    || result.evidenceState() == null
                    || actual.putIfAbsent(
                            result.ruleId(), result) != null) {
                throw new IllegalArgumentException(
                    "Invalid, unexpected or duplicate result");
            }
            boolean complete =
                    result.checkState() == CheckState.COMPLETE;
            if (complete && result.outcome() == Outcome.UNKNOWN) {
                throw new IllegalArgumentException(
                    "COMPLETE result cannot be UNKNOWN");
            }
            if (!complete && result.outcome() != Outcome.UNKNOWN) {
                throw new IllegalArgumentException(
                    "Incomplete check must be UNKNOWN");
            }
        }

        // Verified suppression from governance registry.
        if (approvedSuppression) {
            return new RoutingDecision(
                    DecisionState.SUPPRESSED,
                    false, true, "PRIVACY_CONTROL",
                    List.of("APPROVED_SUPPRESSION"));
        }

        boolean requiredCheckError = false;
        boolean requiredPending = false;
        boolean criticalConfirmed = false;
        boolean suspectedFail = false;
        boolean confirmedQuarantine = false;
        boolean confirmedReject = false;
        boolean confirmedWarn = false;

        Set<String> reasons = new HashSet<>();

        for (RulePolicy policy : expectedPolicies) {
            RuleResult result = actual.get(policy.ruleId());
            if (result == null) {
                reasons.add(
                        policy.ruleId() + ":MISSING_RESULT");
                if (policy.mandatory()) {
                    requiredCheckError = true;
                }
                continue;
            }
            if (result.checkState()
                    == CheckState.CHECK_ERROR) {
                reasons.add(policy.ruleId() + ":CHECK_ERROR");
                if (policy.mandatory()) {
                    requiredCheckError = true;
                }
                continue;
            }
            if (result.checkState()
                    == CheckState.PENDING) {
                reasons.add(policy.ruleId() + ":PENDING");
                if (policy.mandatory()) {
                    requiredPending = true;
                }
                continue;
            }
            if (result.outcome() == Outcome.NOT_APPLICABLE) {
                if (!policy.allowNotApplicable()) {
                    reasons.add(
                            policy.ruleId()
                            + ":INVALID_APPLICABILITY");
                    requiredCheckError = true;
                }
                continue;
            }
            if (result.outcome() == Outcome.PASS) {
                continue;
            }

            // Outcome.FAIL; reason codes exclude raw PII.
            String reason = present(result.reasonCode())
                    ? result.reasonCode()
                    : policy.ruleId() + ":FAIL";
            reasons.add(reason);

            if (result.evidenceState()
                    != EvidenceState.CONFIRMED) {
                suspectedFail = true;
                continue;
            }

            if (policy.criticalGate()) {
                criticalConfirmed = true;
                continue;
            }
            switch (policy.failureAction()) {
                case QUARANTINE -> confirmedQuarantine = true;
                case REJECT -> confirmedReject = true;
                case WARN -> confirmedWarn = true;
            }
        }

        DecisionState decision;
        if (criticalConfirmed
                && (requiredCheckError || requiredPending)) {
            decision = DecisionState.BLOCKED_WITH_GAPS;
        } else if (criticalConfirmed) {
            decision = DecisionState.QUARANTINE_CRITICAL;
        } else if (requiredCheckError) {
            decision = DecisionState.HOLD_CHECK_ERROR;
        } else if (requiredPending) {
            decision = DecisionState.HOLD_PENDING;
        } else if (suspectedFail || confirmedQuarantine) {
            decision = DecisionState.QUARANTINE;
        } else if (confirmedReject) {
            decision = DecisionState.REJECT;
        } else if (confirmedWarn) {
            decision = DecisionState.WARN;
        } else {
            decision = DecisionState.ACCEPT;
        }

        String routeClass = switch (decision) {
            case ACCEPT, WARN -> "CURATED_STAGING";
            case REJECT -> "REJECT_AUDIT";
            case QUARANTINE, QUARANTINE_CRITICAL,
                 BLOCKED_WITH_GAPS -> "BUSINESS_QUARANTINE";
            case HOLD_PENDING -> "PENDING_HOLD";
            case HOLD_CHECK_ERROR -> "TECHNICAL_HOLD";
            case SUPPRESSED -> "PRIVACY_CONTROL";
        };

        boolean curated = decision == DecisionState.ACCEPT
                || decision == DecisionState.WARN;
        List<String> orderedReasons =
                reasons.stream().sorted().toList();
        return new RoutingDecision(
                decision, curated, !curated,
                routeClass, orderedReasons);
    }
}
~~~

### 15.2. Properties of the Policy Engine

1. **Never infer PASS from an empty error list**: starts from expected policies and inspects every result; missing mandatory results → `HOLD_CHECK_ERROR`.
2. **Confirmed critical faults are never masked**: critical FAIL + mandatory checker outage → `BLOCKED_WITH_GAPS` routed to business quarantine.
3. **`CHECK_ERROR` ≠ confirmed FAIL**: never inflate data-invalid rates with checker outages; keep distinct reason codes.
4. **`SUSPECTED` never hard-`REJECT`s like confirmed**: suspected evidence → `QUARANTINE`.
5. **`REJECT` still retains evidence**: emits reject audit without bypassing retention/erasure governance.
6. **`WARN` enters staging only**: product gates can still bar `WARN` per usage; `permittedInCuratedStaging=true` is not publication approval.
7. **Optional checker outages**: non-blocking here yet still logged; high-risk policies can customize precedence.
8. **Deterministic**: sorted reasons and arrival-order independence; pin policy/rule versions at integration.
9. **No Kafka/SQL side effects**: pure route calculation; integration handles durable evidence, commits, and idempotency.
10. **Pre-release suppression check**: flag comes strictly from governance registries; outputs `SUPPRESSED` without leaking payloads to regular quarantine.

### 15.3. Running Three Example Cases

~~~java
// Place this method inside StreamQuarantineDecisionEngine.
static void demoRouting() {
    List<RulePolicy> policies = List.of(
        new RulePolicy(
            "CURRENCY", true, false,
            Severity.HIGH, FailureAction.REJECT, false),
        new RulePolicy(
            "LEDGER", true, false,
            Severity.CRITICAL,
            FailureAction.QUARANTINE, true),
        new RulePolicy(
            "OPTIONAL_NOTE", false, true,
            Severity.LOW, FailureAction.WARN, false)
    );

    List<RuleResult> error = List.of(
        new RuleResult(
            "CURRENCY", CheckState.COMPLETE,
            Outcome.FAIL, EvidenceState.CONFIRMED,
            "CURRENCY_NOT_ALLOWED", "secure-ref:e1"),
        new RuleResult(
            "LEDGER", CheckState.CHECK_ERROR,
            Outcome.UNKNOWN, EvidenceState.UNVERIFIABLE,
            "LEDGER_TIMEOUT", "secure-ref:e2"),
        new RuleResult(
            "OPTIONAL_NOTE", CheckState.COMPLETE,
            Outcome.PASS, EvidenceState.CONFIRMED,
            null, null)
    );
    RoutingDecision held = decide(
            policies, error, false);
    // HOLD_CHECK_ERROR, keeping both CURRENCY_NOT_ALLOWED
    // and LEDGER:CHECK_ERROR in reasonCodes.

    List<RuleResult> critical = List.of(
        error.get(0),
        new RuleResult(
            "LEDGER", CheckState.COMPLETE,
            Outcome.FAIL, EvidenceState.CONFIRMED,
            "LEDGER_DOUBLE_CAPTURE", "secure-ref:e3"),
        error.get(2)
    );
    RoutingDecision blocked = decide(
            policies, critical, false);
    // QUARANTINE_CRITICAL, excluded from curated.

    RoutingDecision privacy = decide(
            policies, critical, true);
    // SUPPRESSED: barred from publication.
}
~~~

Imports and types live inside **the Section 15.1 class**. `demoRouting()` illustrates expected logical outputs, not claims of live cluster execution.

### 15.4. Avoiding Confusion on the First Case

In `error`, currency failed confirmed (`REJECT` per policy) while mandatory ledger suffered `CHECK_ERROR`. Returning `HOLD_CHECK_ERROR` prevents **finalizing an incomplete evaluation**, while keeping `CURRENCY_NOT_ALLOWED`. Domains prioritizing confirmed `REJECT` despite missing checks must version that precedence and still log measurement gaps.

## 16. Java 17+: Generating Opaque Quarantine IDs and Integrity Envelopes

Cases need **retry-stable IDs**. Calling `UUID.randomUUID()` per consumer redelivery spawns duplicate cases for one event. At the same time, sensitive emails or `payment_id`s must stay out of Kafka keys and logs.

Illustrative approach: encode key fields using **length-prefixed UTF-8**, domain tags, and SHA-256 digests—**never mistaking digests for automatic anonymization**, keeping trusted identity sources and ACLs intact.

### 16.1. Deterministic Logical and Physical Key Factory

~~~java
import java.io.ByteArrayOutputStream;
import java.io.DataOutputStream;
import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.time.Instant;
import java.util.HexFormat;
import java.util.List;

public final class QuarantineEnvelopeFactory {
    private QuarantineEnvelopeFactory() {}

    public record BrokerRef(
            String clusterId,
            String topicGeneration,
            String topicName,
            int partition,
            long offset) {}

    public record LogicalRef(
            String tenantId,
            String sourceSystem,
            String eventId,
            long sourceRevision) {}

    public record EnvelopeMetadata(
            String caseId,
            String quarantineEventId,
            String physicalReceiptRef,
            String rawSha256,
            long rawByteLength,
            String secureRawObjectRef,
            String policyVersion,
            Instant observedAt) {}

    private static boolean filled(String value) {
        return value != null && !value.isBlank();
    }

    private static String sha256(byte[] value) {
        try {
            byte[] hash = MessageDigest.getInstance("SHA-256")
                    .digest(value);
            return HexFormat.of().formatHex(hash);
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException(
                    "SHA-256 is required", e);
        }
    }

    private static String stableOpaqueKey(
            String domain,
            List<String> fields) {
        try {
            ByteArrayOutputStream bytes =
                    new ByteArrayOutputStream();
            try (DataOutputStream out =
                    new DataOutputStream(bytes)) {
                writeField(out, domain);
                for (String field : fields) {
                    if (field == null) {
                        throw new IllegalArgumentException(
                                "Stable key field is null");
                    }
                    writeField(out, field);
                }
                out.flush();
            }
            return "sha256:" + sha256(bytes.toByteArray());
        } catch (IOException e) {
            throw new UncheckedIOException(e);
        }
    }

    private static void writeField(
            DataOutputStream out, String value)
            throws IOException {
        byte[] data =
                value.getBytes(StandardCharsets.UTF_8);
        out.writeInt(data.length);
        out.write(data);
    }

    public static EnvelopeMetadata build(
            BrokerRef broker,
            LogicalRef trustedLogicalIdentityOrNull,
            String policyVersion,
            String secureRawObjectRef,
            byte[] exactRawBytes,
            Instant observedAt) {

        if (broker == null
                || !filled(broker.clusterId())
                || !filled(broker.topicGeneration())
                || !filled(broker.topicName())
                || broker.partition() < 0
                || broker.offset() < 0
                || !filled(policyVersion)
                || !filled(secureRawObjectRef)
                || exactRawBytes == null
                || observedAt == null) {
            throw new IllegalArgumentException(
                    "Missing trusted broker/raw metadata");
        }

        String receipt = stableOpaqueKey(
                "dq.physical.receipt.v1",
                List.of(
                    broker.clusterId(),
                    broker.topicGeneration(),
                    broker.topicName(),
                    Integer.toString(broker.partition()),
                    Long.toString(broker.offset())
                )
        );

        String caseId;
        if (trustedLogicalIdentityOrNull == null) {
            // Parse-failure: only physical identity is trusted.
            caseId = stableOpaqueKey(
                    "dq.case.physical.v1",
                    List.of(receipt, policyVersion));
        } else {
            LogicalRef id = trustedLogicalIdentityOrNull;
            if (!filled(id.tenantId())
                    || !filled(id.sourceSystem())
                    || !filled(id.eventId())
                    || id.sourceRevision() < 1) {
                throw new IllegalArgumentException(
                        "Invalid trusted event identity");
            }
            caseId = stableOpaqueKey(
                    "dq.case.logical.v1",
                    List.of(
                        id.tenantId(), id.sourceSystem(),
                        id.eventId(),
                        Long.toString(id.sourceRevision()),
                        policyVersion));
        }

        // Stable for CASE_OPENED under this policy version.
        String quarantineEventId = stableOpaqueKey(
                "dq.quarantine.case.opened.v1",
                List.of(caseId, "CASE_OPENED"));

        // Raw bytes used only for hashing; excluded from
        // EnvelopeMetadata and Kafka/quarantine logs.
        return new EnvelopeMetadata(
                caseId,
                quarantineEventId,
                receipt,
                "sha256:" + sha256(exactRawBytes),
                exactRawBytes.length,
                secureRawObjectRef,
                policyVersion,
                observedAt
        );
    }
}
~~~

### 16.2. Example of a Redelivered Logical Event

~~~java
// Place inside QuarantineEnvelopeFactory.
static void demoRedelivery() {
    LogicalRef logical = new LogicalRef(
            "A", "PAYMENT_GATEWAY_A", "E-1001", 1);

    EnvelopeMetadata first = build(
            new BrokerRef(
                "cluster-primary", "generation-1",
                "payments.input.v1", 2, 501),
            logical, "DQ-PAY-v3",
            "secure-ref:raw/receipt-501",
            new byte[] {1, 2, 3},
            Instant.parse("2026-12-10T01:00:03Z"));

    EnvelopeMetadata replay = build(
            new BrokerRef(
                "cluster-primary", "generation-1",
                "payments.input.v1", 2, 502),
            logical, "DQ-PAY-v3",
            "secure-ref:raw/receipt-502",
            new byte[] {1, 2, 3},
            Instant.parse("2026-12-10T01:00:05Z"));

    // Two physical receipts at offset 501 and offset 502.
    assert !first.physicalReceiptRef().equals(
            replay.physicalReceiptRef());

    // Same logical identity/revision/policy -> 1 case.
    assert first.caseId().equals(replay.caseId());

    // Same CASE_OPENED logical event -> 1 outbox event ID.
    assert first.quarantineEventId().equals(
            replay.quarantineEventId());

    // Sample arbitrary bytes; production fetches from
    // raw archive durably written prior to ACK.
}
~~~

### 16.3. Important Factory Limitations

1. `quarantineEventId` here identifies **`CASE_OPENED`**. Adding evidence or revalidating must generate a **distinct routing event ID** containing `evaluation_id`/`event_type` rather than reusing `CASE_OPENED`.
2. If the same logical ID/revision arrives with **differing payloads**, the factory intentionally returns the same `caseId` so integration adds **`KEY_PAYLOAD_CONFLICT`** evidence without **overwriting prior raw hashes**.
3. `secureRawObjectRef` is an opaque string; the factory neither persists raw archives nor checks ACLs—callers must prove durability first.
4. SHA-256 neither anonymizes PII nor replaces business operation IDs; consider HMAC/opaque tokens where dictionary reversal risks exist.
5. Pass `trustedLogicalIdentityOrNull` only after verifying event identity; unparseable payloads or untrusted tenants take the physical-only branch.
6. Recreated Kafka topics demand reliable **`topicGeneration`**. Cross-topic replays keep the same logical case key when source event IDs hold across replays.
7. One `caseId` can link multiple receipts and evaluations; count retries from the receipt/attempt ledgers, not the key generator.
8. Never pass `caseId` as a payment key; downstream operations require authoritative `business_operation_id`s.
9. Java `assert` can be disabled at runtime; use unit-test assertions and explicit runtime checks to guard side effects.

## 17. Streaming Engine Integration: Transaction Models Must Be Clear

### 17.1. Kafka-Native Read-Process-Write

When reading and writing solely inside one Kafka cluster:

~~~text
consumer:
  enable.auto.commit = false
  isolation.level = read_committed  (when reading transactional topics)

producer:
  enable.idempotence = true
  acks = all
  transactional.id = stable_partition_or_task_scoped_identity

processor:
  init producer transactions
  poll records (avoid deserializer throwing before capturing raw)
  begin transaction
  for each record:
      derive stable quarantine event ID
      validate/recover raw reference under reliability contract
      evaluate policy and construct sanitized envelope
      send to correct output topic with stable key
  send consumer offsets to Kafka transaction
  commit Kafka transaction

on abort/fencing/rebalance:
  abort or close/fence safely
  reconsume where required, using same logical keys
~~~

**Architectural pseudocode** (not production error-handling code). Key constraints:

- If a Kafka deserializer throws **before the app sees raw bytes**, switch to byte deserializers + app-level parsing or framework error handlers preserving raw bytes.
- Scope transactional producer IDs with **fencing** on rebalance rather than minting random IDs on retries.
- Kafka transactions span **Kafka topics and offsets only**—never Postgres, object stores, or external payments.
- Partition shifts can alter relative ordering; reconstruct state using source revisions/sequences/event times per contract.
- Set downstream consumers to `read_committed` when aborted writes must stay hidden.
- Tune batch sizes, transaction timeouts, poll intervals, and backoff between permanent vs. transient errors.

### 17.2. DB Inbox/Outbox When Case Stores and Workflows Are Required

Practical pattern:

~~~text
SOURCE TOPIC
  |
  v
CONSUMER reads bytes + broker metadata
  |
  v
CONTROLLED RAW ARCHIVE
  |
  v
POSTGRES TRANSACTION:
  receipt UNIQUE
  case UNIQUE / evidence
  decision / case audit
  quarantine routing outbox UNIQUE
  COMMIT
  |
  v
Commit source offset after durable intake
  |
  v
OUTBOX PUBLISHER -> KAFKA QUARANTINE TOPIC
  |
  v
REVIEW / REVALIDATION CONSUMERS (idempotent)
~~~

If the DB commits yet offset commit fails, redelivery hits **inbox/case uniqueness** harmlessly. Committing offsets before DB transactions succeed is a **critical bug** risking lost messages.

**No single SQL statement spans DB–Kafka atomicity.** Monitor pending outboxes, broker ACKs, and receipts/cases to verify your chosen reliability tier.

### 17.3. Routing Failure-Mode Matrix

| Failure Point | Possible State | Safe Handling |
| --- | --- | --- |
| Parser fails pre-identity | Raw bytes intact | Technical DLQ/hold with broker coords, raw ref/digest |
| Raw archive outage | Durable evidence unconfirmed | Withhold quarantine offset commit; retry/pause/escalate |
| Quarantine DB transaction rollback | No durable case/outbox | Withhold source ACK; idempotent retry |
| DB commit succeeds, offset commit fails | Case/outbox persisted; broker redelivers | Unique receipt/case/evaluation blocks duplicate side effects |
| Quarantine Kafka send succeeds, crash before DB mark | Output may exist | Retry with same stable event key; consumer dedup |
| Source offset commits pre-quarantine publish | Data loss risk unless DB intake durable | Permit only after durable DB/outbox + reconciliation |
| Reviewer attempts release during checker outage | Mandatory check unverified | `HOLD`/`CHECK_ERROR`, block release |
| Correction arrives past window close | Final snapshot already shipped | New version/restatement, preserve old SLA record |
| Payment provider timeout post-request | External state ambiguous | `UNKNOWN_EFFECT`, reconcile provider; never mint fresh token |
| New suppression order before release | Usage rights changed | Re-check security gate prior to publish |

### 17.4. Never Let "Quarantine Routing" Trigger Unintended Side Effects

Quarantine routing consumers should strictly:

- Store/read **metadata and evidence refs**.
- Open tickets/workflows on stable case keys.
- Request revalidations with durable evaluation IDs.
- Emit PII-free metrics and alerts.

Never let a redelivered quarantine event execute **`CAPTURE_PAYMENT`**, **`SEND_EMAIL`**, or create **`ORDER`**s. Production releases with downstream actions require **business operation ledgers, idempotency tokens, transactional outboxes, and reconciliation**—dedup on `quarantine_event_id` alone fails if two separate event IDs carry the same payment operation.

## 18. Security, Privacy, Retention, and Review Permissions

### 18.1. Quarantine Often Holds More Sensitive Data Than Main Streams

Rejected events routinely bypass sanitization applied to clean records. Producers leaking:

~~~text
Authorization: Bearer <secret>
card_number = <sensitive>
customer_email = <personal_data>
raw_error = "Validation failed for full request payload: ..."
~~~

into an open `errors` topic trigger **data breaches**. Quarantine must enforce **equal or stricter security** than main streams.

| Surface | Risk | Control |
| --- | --- | --- |
| Kafka record value | Raw PII or secrets broadcast | Metadata, reason codes, opaque refs only; payloads in ACL archive |
| Kafka record key | Identifiable customer/event IDs | Opaque stable keys; omit emails/phones |
| Kafka headers | Auth tokens, session IDs, device IDs | Header allowlists; strip credentials |
| Application logs | Stack traces dumping full payloads | Structured scrubbed logs; cap exception text |
| Monitoring labels | High-cardinality PII, customer IDs | Tag by rule/source/severity; keep case IDs in secured UI |
| Case dashboard | Over-privileged reviewer visibility | Least privilege, masking, field-level ACLs, audit trails |
| Raw archive | Long-lived raw dumps exposed | Encryption, immutable refs/versions, ACLs, expiry/erasure |
| Reprocess / release | Resurrecting erased records | Check suppression pre-replay and pre-publish; idempotent restate |

### 18.2. Double-Check Permissions Around Quarantine Envelopes

1. **Pre-routing:** bind trusted classification/tenant/access scope from source contract or auth context.
2. **Pre-evidence access:** verify current permissions at the evidence store—never issue perpetual presigned URLs.
3. **Pre-release:** re-check latest privacy/security/consent policies for intended usage.

Even opaque references leak identity if deterministic and exposed externally; keep them out of public metrics.

### 18.3. Retention and Erasure Require Lifecycle Policies

No universal expiry fits every case. Define:

~~~text
asset classification
legal/business retention basis
quarantine metadata retention
raw payload retention
evidence/audit retention
consumer/replay window
erasure/suppression protocol
backup/archive handling
case release/closure deadline
deletion verification and downstream propagation
~~~

**Never hoard raw payloads forever "just in case."** When lawful erasure arrives, purge raw archives, quarantines, indexes, backups, and downstream copies per policy, using minimal governed tombstones if needed to block replay resurrection.

### 18.4. Separation of Duties

| Role | Permitted | Disallowed by Default |
| --- | --- | --- |
| Streaming operator | View metadata, retry valid checkers, pause/resume | View all PII or disable mandatory rules |
| Data steward | Review scoped evidence, request edits, triage cases | Release critical payments without approval |
| Policy owner | Approve rule/action/exception policy versions | Alter raw records or erase audit history |
| Security / privacy | Approve viewing, erasure, suppression orders | Be overridden by DQ release workflows |
| Release approver | Approve releases within delegated scope | Authorize out-of-ledger side effects |

Log **actor, reason, evidence ref, approval ID, timestamp, and policy version** for every material action without embedding raw PII in audit logs.

## 19. Observability, Alerting, and Streaming Incident Response

### 19.1. Dashboards Require Exact Denominators

| Metric | Numerator / Denominator or Unit | Decision Supported |
| --- | --- | --- |
| `source_physical_receipts` | Receipts per source/tenant/window | Actual transport volume incl. redeliveries |
| `logical_evaluated_events` | Unique event versions with valid rule runs | DQ denominator |
| `mandatory_evaluation_coverage` | `COMPLETE` mandatory `rule×event` pairs / expected mandatory pairs | Catch skipped checkers |
| `business_quarantine_rate` | Quarantined logical versions / evaluated logical versions | DQ risk exposure |
| `confirmed_invalid_rate` | Confirmed invalid logical events / eligible logical versions | Separates checker outages |
| `technical_hold_count` | Events/cases held on `CHECK_ERROR` | Validator reliability |
| `parse_dlq_count` | Distinct physical unparseable records | Schema/connector health |
| `pending_dependency_count` | Logical events awaiting references/watermarks | Join delay |
| `pending_age_p95` | P95 pending age on defined clock | Upstream wait SLA |
| `critical_confirmed_count` | Logical cases hitting confirmed critical gates | Immediate incidents unmasked by high totals |
| `duplicate_route_attempts` | Redeliveries of quarantine routing messages | Broker/consumer reliability |
| `unique_open_cases` | Unclosed unique case keys | True backlog uninflated by retries |
| `backlog_age_p95` | P95 age of open cases | Remediation SLO |
| `overdue_review_count` | Cases past `due_at` with owner | Escalations |
| `unresolved_key_payload_conflicts` | Open conflicting logical identities | Halt bad replays/releases |
| `evidence_completeness_rate` | Cases carrying mandatory evidence / total requiring it | Auditability |
| `outbox_delivery_lag` | Outbox created → published / pending | Quarantine routing lag |
| `source_manifest_coverage` | `COMPLETE` sources / expected registry sources | Silent-source detection |
| `source_checkpoint_lag` | Offset/watermark gap vs. expected boundary | Missing-event exposure |
| `release_without_revalidation_count` | Confirmed bypasses lacking required checks | Governance breach |
| `duplicate_business_effect_count` | Confirmed duplicated business-operation effects | Financial/safety criticality |

**Never report `0% invalid` when validators failed to run.** Low `mandatory_evaluation_coverage` or missing source manifests must surface `UNKNOWN/INCOMPLETE`. Metrics drawn solely from quarantine topics **miss both `ACCEPT` counts and vanished sources**.

### 19.2. Alerts Must Distinguish Root Causes

| Condition | Alert | Investigation |
| --- | --- | --- |
| Confirmed double-charge | Immediate critical incident per gate | Reconcile operation ledger vs. provider |
| Spike in technical holds | Checker/dependency availability | Inspect registry/DB timeouts, retry budgets, pause state |
| Currency quarantines jump post-deploy | Contract / source drift | Check producer version, rule version, field paths |
| Silent source with 0 quarantines | Missing required source/heartbeat | Inspect source registry, manifest, offset progression |
| Pending parent joins exceed grace | Watermark / source lag | Check parent topic, as-of lookups, stream windows |
| Open cases breach SLA | Owner / escalation | Triage reviewer backlog, evidence gaps, retry loops |
| Pending outbox spikes while case DB healthy | Publisher lag | Check Kafka/ACL/broker health and publisher errors |
| "Invalid rate" abruptly drops to 0 | Audit measurement coverage | Rules disabled or silent checker outage |
| Quarantine envelope rejected by schema | Internal routing incident | Check schema contract, serializer, raw archive; no blind ACK |

### 19.3. Rate Control and Backpressure

Wide checker outages can spawn millions of hold cases:

- Cap in-flight/queue depths per tenant/source so one noisy tenant cannot starve infrastructure.
- Apply backoff and circuit breakers to external validators—**never hammer failing dependencies 1M times/sec**.
- Enforce bounded retry budgets and TTLs leading to durable quarantine/escalation rather than silent drops.
- Monitor outbox lag, consumer lag, broker storage, DB pools, and archive health.
- Pick balanced partition keys preserving required ordering without hot-key bottlenecks.
- Size retention to load and permissions; never pretend growing backlogs are "handled" by committing offsets prematurely.

When quarantine storage fails, enforce **partition/source pausing or durable fallbacks** rather than dropping bad records silently to keep throughput fast.

### 19.4. Incident SLOs Should Match Severity

**Illustrative** example:

~~~text
data product: settlement-stream-v1
critical integrity side effects: target = 0 confirmed cases
mandatory evaluation coverage: target >= 99.9% in measured window
high-severity quarantine review: target within approved SLA
technical hold retries: bounded, with escalation on exhaustion
source completeness: all required sources accounted for
release condition: all hard gates pass on verified snapshot
~~~

Owners approve live targets; critical systems demand 100% mandatory check execution even if dashboards average 99.9%. One confirmed critical failure is never offset by a million clean rows.

## 20. Hand Calculation: Real Surge or Worse Data?

A window receives **10,000 physical receipts**. After identity reconciliation:

~~~text
physical receipts                = 10,000
exact retry physical receipts    =    100
unique logical events observed   =  9,900

ACCEPT                             9,600
WARN                                 100
REJECT                                80
BUSINESS QUARANTINE                   60
TECHNICAL HOLD / CHECK_ERROR          40
PENDING DEPENDENCY                    20
---------------------------------------
all logical event decisions         9,900
~~~

Authoritative manifest expects **10,000 logical event IDs**, leaving **100 unreceived IDs**.

Ratios:

\[
\operatorname{ObservedKeyCoverage}
=9,900/10,000=\mathbf{99\%}
\]

\[
\operatorname{UsableCoverage}
=(9,600+100)/10,000=\mathbf{97\%}
\]

\[
\operatorname{BusinessQuarantineRate}
=60/9,900\approx\mathbf{0.606\%}
\]

\[
\operatorname{TechnicalHoldRate}
=40/9,900\approx\mathbf{0.404\%}
\]

**Never combine business quarantine and technical holds into "confirmed invalids."** Crucially, one of the 60 business quarantine cases carries a **confirmed double-charge**, allowing the critical gate to **BLOCK the entire settlement report** despite high usable coverage.

### 20.1. Post-Backfill and Revalidation

Verified updates:

- Backfilled exact **100 missing logical IDs** without duplicate retries.
- Ledger checker recovered: **40 technical holds → ACCEPT**.
- Parent stream arrived: **20 pending → ACCEPT**.
- Reviewed/revalidated: **30/60 business quarantines → ACCEPT**.
- **80 REJECT** and **30 QUARANTINE** remain unresolved.

| Decision | Before | After |
| --- | ---: | ---: |
| `ACCEPT` | 9,600 | 9,790 |
| `WARN` | 100 | 100 |
| `REJECT` | 80 | 80 |
| `BUSINESS QUARANTINE` | 60 | 30 |
| `TECHNICAL HOLD` | 40 | 0 |
| `PENDING` | 20 | 0 |
| **Logical events observed** | **9,900** | **10,000** |

Updated metrics:

\[
\operatorname{KeyCoverage}=10,000/10,000=100\%.
\]

\[
\operatorname{UsableCoverage}
=(9,790+100)/10,000=\mathbf{98.9\%}.
\]

**110 logical events** remain unusable (80 reject + 30 quarantine). If contracts require **100% usable** or the double-charge remains open, verdict stays **`RELEASE_BLOCKED`**. Backfilling emits a new snapshot while **preserving historical timeliness SLA breaches**.

### 20.2. Identical Numbers Can Signal Opposite Realities

Suppose open quarantines drop from 60 to 30 today. Three distinct possibilities:

1. **Real recovery:** 30 cases fixed and revalidated.
2. **Broken measurement:** checkers stopped opening cases, while technical holds climbed or sources dropped out.
3. **Policy drift:** rules disabled or thresholds loosened unapproved.

Keep **evaluation coverage, source completeness, policy versions, before/after case verdicts**, and raw evidence visible rather than declaring victory from shrinking queues alone.

## 21. Common Design Pitfalls

| Mistake | Consequence | Correct Practice |
| --- | --- | --- |
| Dumping all `FAIL`, `PENDING`, `CHECK_ERROR` to one `invalid=true` error topic | Hides bad data vs. broken validators | Separate evaluation states, confidence, route classes, reasons |
| Logging exception text without raw provenance | Cannot locate original record or snapshot | Broker coords + raw ref/digest + rule/policy evidence |
| Pushing raw PII/secrets onto quarantine topics | Data exposure across Kafka, logs, dashboards | Opaque refs, ACLs, encryption, classification, retention |
| Using Kafka offsets as business event IDs | Replays duplicate or merge cases | Namespace-scoped `(tenant,source,event,revision)`; offsets for provenance |
| Omitting tenant/source namespaces from `event_id` | Cross-tenant false duplicates and lost events | Scoped keys and access checks |
| Assigning unparseable records to key `UNKNOWN` | Merges distinct poison messages into one case | Physical receipt identities / technical DLQ |
| Deduplicating raw JSON strings | Key ordering / whitespace causes false conflicts | Canonical versioned fingerprints + separate raw hashes |
| Deduplicating by payload hash without operation IDs | Collides distinct real payments of equal value | Stable business operation keys/ledgers |
| Running `ON CONFLICT DO NOTHING` on differing hashes | Masks key-payload conflicts | Compare fingerprints, quarantine, retain both evidence refs |
| Generating `UUID.randomUUID()` per consumer retry | Poison messages spawn thousands of cases | Deterministic case keys + unique constraints |
| Committing offsets before durable quarantine writes | Crashes drop events | Atomic Kafka tx or durable DB intake/outbox pre-commit |
| Post-DB commit offset failure without idempotency | Redelivery duplicates cases/side effects | Unique keys per grain across receipts, cases, outbox, consumers |
| Assuming Kafka tx covers Postgres/HTTP | Lacks cross-system atomicity | Scope Kafka tx explicitly; pair external stores with outbox/reconciliation |
| Building unstaffed quarantine topics | Unbounded dumping ground, zero recovery | Case owners, SLAs, state machines, escalation |
| Auto-releasing cases after 24 hours | Unverified suspect records leak to production | Escalate overdue reviews; require revalidation |
| Overwriting historical findings upon rerun | Destroys forensic history of holds | Immutable versioned evaluations and lifecycle audits |
| Letting one passing rule imply all mandatory passed | Releases events with unexecuted checks | Reconcile expected rule manifests; flag `MISSING_RESULT` |
| Counting optional checker outages as confirmed invalids | False rejects, skewed quality metrics | Isolate technical holds / measurement errors |
| Treating watermarks as proof of 100% source completeness | Silent total source outages go unnoticed | Independent source manifests, heartbeats, offset controls |
| Immediately flagging late parents as confirmed orphans | False rejects within grace | `PENDING_DEPENDENCY`, window grace, rechecks |
| Assuming absent parents past grace equal confirmed missing | Premature verdicts while parent sources lag | Verify parent completeness and as-of validity |
| Counting rule findings instead of events in quarantine metrics | One event failing 3 rules counts 3× | `COUNT` distinct cases/logical identities |
| Deduplicating by `offset` ignoring topic/partition | Collides unrelated broker records | Full composite broker coordinates |
| Minting fresh outbox keys on retry | Duplicate alerts and review tasks | Deterministic `outbox_event_id` from case/evaluation/type |
| Treating outbox `published_at` as downstream proof | Consumers can fail or double-apply | Consumer inboxes, operation ledgers, reconciliation |
| Sanitizing raw archives by overwriting payloads | Destroys provenance and defect evidence | Add correction revisions; leave original raw immutable |
| Reprocessing business operations with new tokens | Double charges or duplicate emails | Stable operation idempotency keys + provider reconciliation |
| Skipping suppression checks at release | Re-exposes lawfully erased records | Check privacy/security gates pre-publish and pre-replay |
| Reporting 0% defect rate with 0 quarantine cases | Silent sources or halted checkers | Track source coverage and mandatory evaluation coverage |
| Using `ingested_at` for business-date metrics | Backfills skew today's defect counts | Evaluate on contracted business event times and as-of |
| Letting reviewers mutate `case_state` and erase audits | Enables unauthorized gate bypasses | Role separation, state guards, immutable audits, approvals |
| Sharing identical ACLs across main and error topics | Error topics often carry unmasked raw secrets | Separate ACLs, protected raw archives, classification, minimization |
| Calling SHA-256 of emails "anonymous" | Reversed via small-domain dictionary attacks | Protect opaque IDs/digests with HMAC and retention bounds |

## 22. Boundary Test Suite

Automate these cases across **unit policy engine**, **DB/Kafka integration**, and **end-to-end business outcomes**—never merely assert "message ACKed."

| Case | Scenario | Expected Outcome |
| --- | --- | --- |
| T01 | Event passes all mandatory rules | `ACCEPT` to staging; product gates stay independent |
| T02 | Optional note missing; policy allows `WARN` | `WARN` with reason/evidence; never auto-`ACCEPT` |
| T03 | Currency outside enum, confirmed HIGH FAIL | `REJECT` or `QUARANTINE` per versioned policy |
| T04 | Ledger check `CHECK_ERROR` timeout | Technical hold, not confirmed invalid |
| T05 | Mandatory rule has no result row | `MISSING_RESULT`/`CHECK_ERROR`, never infer `PASS` |
| T06 | Mandatory rule `PENDING` awaiting parent | Hold with deadline/watermark; no premature `REJECT` |
| T07 | Parent arrives inside grace | Recheck `PASS`, complete mandatory checks |
| T08 | Parent still missing past deadline, source incomplete | Withhold confirmed orphan if evidence lacking |
| T09 | Confirmed critical double-charge | Block side effects/reports, open incident despite low rate |
| T10 | Confirmed critical + mandatory `CHECK_ERROR` on same event | `BLOCKED_WITH_GAPS`, keep all findings |
| T11 | Same event/revision exact retry, matching fingerprint | One logical case, zero added business effects |
| T12 | Same event/revision with altered fingerprint | `KEY_PAYLOAD_CONFLICT`, retain both evidence refs |
| T13 | Valid source revision 2 amends revision 1 | New evaluation/decision version; raw preserved |
| T14 | Revision 1 redelivers after revision 3 | Retain audit, block current-state regression |
| T15 | Tenants A & B share `event_id=123` | Distinct identities, isolated ACLs |
| T16 | Blank event ID verified post-parse | `INVALID_IDENTITY`, no shared `UNKNOWN` bucket |
| T17 | Undeserializable raw payload with bytes saved | Technical DLQ carrying coords, raw ref, digest |
| T18 | Deserializer throws before handler | Raw-byte error handler captures safely; zero drops |
| T19 | Raw archive outage during parse fail | Block offset commit lacking durable fallback |
| T20 | Quarantine DB tx rolls back | Un-ACKed source, safe idempotent retry |
| T21 | DB commits yet offset commit fails | Broker redelivery absorbed; no case/outbox duplication |
| T22 | Kafka output transaction aborts | Consumers on `read_committed` never observe aborted outputs |
| T23 | Kafka tx commits Kafka+offsets while external DB fails | Never assume DB atomicity; trigger reconciliation/compensation |
| T24 | Publisher crashes post-Kafka send before DB mark | Stable outbox key retries safely; consumer dedup |
| T25 | Quarantine routing ID mutates per retry | Test catches duplicate cases/alerts as policy fault |
| T26 | One physical record retried across 3 attempts | 1 receipt, 3 attempts, 1 logical case |
| T27 | Producer resends same logical event at new offset | 2 receipts, 1 logical case under trusted key |
| T28 | Replay across new topic preserving source event ID | Links to existing logical case, ignoring offset shift |
| T29 | Topic deleted/recreated reusing offset 501 | Distinguished by `topicGeneration` |
| T30 | Two partitions both contain offset 501 | Separate composite coordinates, no false dedup |
| T31 | JSON key order changes cleanly | Identical canonical fingerprint |
| T32 | VND vs. USD equal numeric amounts | Distinct fingerprints; separate business events |
| T33 | Canonicalization v1 vs. v2 hash differs | Never flag conflict from schema-version shift alone |
| T34 | Raw hash differs yet canonical fingerprint matches | Same semantics; both raw attempts audited |
| T35 | Source clock skew shifts ingest vs. event time | Keeps business key intact; scored in timeliness checks |
| T36 | Late arrival within open window grace | Window handles normally rather than permanent quarantine |
| T37 | Late event after final release | Versioned restatement preserving original SLA breach |
| T38 | Silent source with 0 quarantines | `MISSING_MANIFEST`/`PENDING` flagged on expected grid |
| T39 | Source manifest seals `expected=0` | `COMPLETE_ZERO`, not misread as outage |
| T40 | Rule registry omits mandatory check | `INVALID_POLICY` config validation fails closed |
| T41 | Unauthorized `NOT_APPLICABLE` outcome | Flag `INVALID_APPLICABILITY`/`CHECK_ERROR`/`HOLD` |
| T42 | One event fails 3 rules | 3 findings tied to 1 logical case/event |
| T43 | One case revalidated 4 times | 4 evaluations, 1 case; intact history |
| T44 | Token/email enters envelope schema check | Blocked/scrubbed pre-publish; never broadcast |
| T45 | Customer email placed in Kafka key | Security test catches PII leak; enforce opaque key |
| T46 | Raw SHA-256 or evidence ref alters on same receipt | Integrity conflict raised, never ignored |
| T47 | Case passes SLA `due_at` | Escalated, never auto-`RELEASED` |
| T48 | Reviewer tries skipping unrun mandatory rule | Blocked or requires policy exception approval |
| T49 | Fix arrives while unrelated mandatory rule is `CHECK_ERROR` | Barred from release until mandatory coverage passes |
| T50 | Privacy suppression issued post-`QUARANTINE` | Re-checked and barred from release/replay |
| T51 | Outbox redelivered to consumer | Consumer inbox prevents duplicate side effects |
| T52 | Payment gateway times out post-capture | `UNKNOWN_EFFECT`, reconcile provider; reuse operation key |
| T53 | Same business operation sent under two `event_id`s | Operation ledger blocks duplicate capture |
| T54 | 100 physical retries spawn 100 quarantine cases | Test FAILS; enforce 1 case with multiple attempts |
| T55 | Metrics read quarantine topic without `ACCEPT` baseline | Quarantine rate reports `UNKNOWN`, never 100%/0% |
| T56 | `CHECK_ERROR` rises while confirmed invalid drops | Reports measurement outage rather than cleaner data |
| T57 | Case backlog drops because a rule was disabled | Policy version audit catches drift |
| T58 | Outbox lag climbs while cases open normally | Alerts publisher/broker delivery |
| T59 | Reviewer queries another tenant's case | Access denied and audited |
| T60 | Approved erasure followed by archive backfill | Suppressed records stay excluded |

### 22.1. Four Concurrency and Crash Drills

**Scenario A — Same logical event across two broker offsets**

~~~text
Producer sends E-1001/rev1 at offset 501.
Consumer writes quarantine case, ACKs, yet producer resends
E-1001/rev1 at offset 502.

EXPECTED:
  raw receipts = 2
  logical case keys = 1
  case-to-receipt links = 2
  CASE_OPENED routing event logical IDs = 1
  business side effects = 0
~~~

**Scenario B — DB committed yet Kafka offset uncommitted**

~~~text
Consumer reads p2/offset 501.
DB transaction (receipt+case+outbox) COMMITs.
Process crashes prior to Kafka offset commit.
Restart re-reads p2/offset 501.

EXPECTED:
  no duplicate cases/evaluations/outbox for same version
  receipt checksum/identity verified again
  retry attempt count may increment
  source advances cleanly after durable acknowledgment
~~~

**Scenario C — Same key with mutated payload**

~~~text
First receipt: E-1001/rev1, fingerprint F1.
Second receipt: E-1001/rev1, fingerprint F2.
F1 != F2 under identical canonicalization version.

EXPECTED:
  KEY_PAYLOAD_CONFLICT evidence logged
  F1 preserved unmutated in audit
  case remains OPEN/UNDER_REVIEW
  never auto-release F2 merely for newer arrived_at
~~~

**Scenario D — Ambiguous external effect state**

~~~text
Business operation PAY-1001 sent to provider.
Provider may have captured; HTTP response times out.
Quarantine/retry processor receives event again.

EXPECTED:
  operation ledger = UNKNOWN_EFFECT
  never CAPTURE with a new token
  reconcile by provider reference/operation ID
  raise incident if SLA breached
~~~

### 22.2. Required Invariants

\[
\#\text{quarantine logical cases}
\le \#\text{distinct logical event identities evaluated}
\]

within the same **case scope/policy** (unless intentionally splitting distinct case categories per event with updated grain definitions).

\[
\#\text{physical routing attempts}
\ge \#\text{logical routing events}
\]

when observed over a complete window where every logical event triggered at least one attempt. These invariants validate defined grains without replacing source completeness proofs.

Production test suites should assert tenant isolation, stable keys, zero payload leaks, complete mandatory rule manifests, zero duplicate side effects, durable case/outbox pre-ACK, versioned snapshots, rollback/reprocessing, and privacy gates.

## 23. Practice Exercises

### Scenario A — Designing a Routing Policy for Three Events

Tenant A's stream `payments.input.v1` receives three events:

~~~text
E-1001:
  currency = "??"
  rule CURRENCY_DOMAIN = COMPLETE/FAIL/CONFIRMED/HIGH
  rule LEDGER_AMOUNT = COMPLETE/PASS

E-1002:
  customer_id = C-7
  FK lookup NOT_FOUND
  parent watermark has not passed required event time
  rule FK = PENDING/UNKNOWN

E-1003:
  amount = 500000 VND
  ledger lookup service timeout
  rule LEDGER_AMOUNT = CHECK_ERROR/UNKNOWN/UNVERIFIABLE
~~~

Policy: `CURRENCY_DOMAIN` and `LEDGER_AMOUNT` are mandatory; `FK` is mandatory whenever `customer_id` is present. Data driving settlements must pass all mandatory rules; policy permits holding events for investigation.

**Tasks:**

1. Propose `evaluation_state`, `handling_action`, and `route class` for each event.
2. Can E-1003 be labeled "inaccurate amount"? Explain.
3. Should E-1002 immediately be marked `CONFIRMED_ORPHAN`? What watermarks/evidence are needed?
4. Design at least 12 fields for E-1001's quarantine envelope **without emitting raw PII onto the topic**.
5. If E-1001 and E-1003 appear again on a source replay, should new cases open just because Kafka offsets shifted?
6. If E-1001 fixes currency to VND yet the ledger checker returns `CHECK_ERROR` during revalidation, may it release?
7. A dashboard permits `WARN` on optional notes whereas settlement rejects it. Where is usage eligibility enforced?

### Scenario B — Broker Offsets, Raw Archives, and Transactions

A consumer reads `cluster-primary / payments.input.v1 / partition 2 / offset 501`. It successfully publishes a quarantine event to Kafka, yet crashes before committing the input offset. Post-restart it re-reads offset 501 while another worker processes offset 502 containing the **same logical event ID/revision** with a differing payload fingerprint.

**Tasks:**

1. How many physical records and how many logical case keys exist if both offsets share one event identity?
2. Why can publishing to Kafka before committing input offsets emit duplicate quarantine deliveries?
3. Which keys prevent duplicate cases, and which keys audit every physical receipt?
4. Why does `ON CONFLICT DO NOTHING` fail when fingerprints differ?
5. Contrast **Kafka transactions** vs. **DB inbox/outbox**; where do atomicity bounds stop?
6. If the raw archive disconnects before writing a durable raw ref, may the source offset ACK under the quarantine contract?
7. Write six integration-test assertions for concurrent consumers/publishers.

### Scenario C — Evidence and Privacy

A parser logs:

~~~text
Could not decode customer email, card number, and token in payload...
~~~

Developers ask to mirror full raw messages to `company.shared.errors` for 90 days with broad read access. One reviewer wants to release a held record after "fixing the regex."

**Tasks:**

1. Name at least five security, provenance, or correctness risks.
2. Design a safe envelope when logical IDs could not be parsed.
3. Propose where raw bytes live and how integrity is verified.
4. Should every parser failure share one logical key `UNKNOWN`?
5. Does "fixed the regex" qualify for release? Which checks must rerun?
6. If a lawful erasure request arrives prior to replay, how must raw archives, quarantines, logs/backups, and downstream respond?
7. Distinguish `raw SHA-256` from `canonical fingerprint` in forensics.

### Scenario D — Measuring Quarantine Rates With Exact Denominators

A window ingests 10,000 physical receipts with 100 exact retries, leaving 9,900 observed logical events:

| Decision / State | Count |
| --- | ---: |
| `ACCEPT` | 9,600 |
| `WARN` (permitted usage) | 100 |
| `REJECT` | 80 |
| `BUSINESS QUARANTINE` | 60 |
| `TECHNICAL HOLD / CHECK_ERROR` | 40 |
| `PENDING` | 20 |

Manifest expects 10,000 logical IDs. One of the 60 business quarantines carries a confirmed double-charge.

**Tasks:**

1. Compute observed keyset coverage and usable coverage against expected logical IDs.
2. Compute business quarantine rate and technical hold rate over observed logical events.
3. Why must `CHECK_ERROR` stay separate from confirmed invalid rates?
4. After 40 technical holds pass, 20 pending pass, 30 business quarantines resolve, and 100 missing IDs backfill as `ACCEPT`, compute post-recovery counts.
5. May the final settlement report publish while 80 `REJECT`, 30 `QUARANTINE`, and one unresolved critical double-charge remain?
6. If a source goes completely silent yielding 0 quarantines, how must dashboards detect it?
7. If a consumer crashes and retries one event 50 times, which metrics climb and which must stay immune to multiplying by 50?

### Scenario E — Building a Production Streaming Solution

A platform serves multiple tenants across 10+ source streams, compacted topics, flaky external validators, PII payloads, SLA-bound quarantine operations, backfills, and consumers firing emails or payments.

**Tasks:**

1. Define identity keys for **physical receipts, logical events, business operations, quarantine cases, evaluations, and routing outboxes**.
2. Partition topics/streams across `BUSINESS_QUARANTINE`, `TECHNICAL_HOLD`, `PARSE_DLQ`, `PENDING_DEPENDENCY`, and `REJECT_AUDIT`.
3. Architect **transaction/offset commit boundaries** bridging a Postgres case store and Kafka quarantine topics.
4. List mandatory envelope/evidence fields enabling revalidation without exposing raw secrets.
5. Design the state machine, reviewer/approver ACLs, and versioned release workflow.
6. Define ten metrics with exact numerators/denominators/grains separating **physical attempts** from **logical cases**.
7. Detail late-parent handling before/after grace/watermarks alongside source manifests.
8. Propose at least eight failure/crash/security test cases.
9. Explain how to block double-charges if two distinct Kafka `event_id`s trigger one business operation.
10. Specify privacy erasure and retention across raw archives, quarantines, backups, and downstream stores.

## 24. Suggested Answers and Verification Guide

### Answers A — Evidenced Routing

1. E-1001 holds **confirmed currency FAIL** → `QUARANTINE/COMPLETE` (business quarantine) or `REJECT/COMPLETE` per policy, never release. E-1002 is `PENDING/UNKNOWN` → pending hold with parent key, watermark, and deadline. E-1003 is `CHECK_ERROR/UNKNOWN` → technical hold/quarantine without inflating confirmed invalid counts.
2. **No.** Ledger timeouts indicate measurement outages, not proven bad amounts. Retry or restore the reference dependency with evidence.
3. **Not immediately.** Require parent source readiness/watermarks, allowed grace, valid times, and completeness checks; confirm full parent source completeness before flagging confirmed orphans.
4. E.g., `quarantine_event_id`, `case_id`, `tenant/source`, `source_event_id/revision`, `broker cluster/topic/partition/offset`, `raw_object_ref`, `raw_sha256`, `canonical_fingerprint/version`, `event_time`, `policy/rule_version`, `outcome/evidence_state`, `reason_code/field_path`, `owner/SLA`, `access_scope`.
5. Reuse the existing case when logical key/revision/policy match even as receipts/attempts differ. If fingerprints diverge, attach **conflict evidence** without overwriting.
6. **No.** Mandatory ledger `CHECK_ERROR` means incomplete evaluation; revalidate and verify gates before releasing.
7. Enforced by **usage-specific data contracts/policies** and product gates, never a single global flag. `WARN` can feed analytics while blocking settlement.

### Answers B — Crashes and Idempotency

1. **Two physical broker records** (offsets 501/502) and **one logical case identity** on `(tenant,source,event ID,revision,policy)` under trusted keys. Fingerprint mismatches emit a conflict finding.
2. Kafka send finished before input offset committed, triggering broker redelivery; non-transactional producers emit another routing message unless deduplicated by stable IDs.
3. Case keys use business identity/revision/policy; receipt keys use cluster/topic generation/topic/partition/offset; unique attempt IDs track individual executions.
4. Same key with differing bodies is `KEY_PAYLOAD_CONFLICT`, not an exact retry. Lock/read existing rows and compare fingerprints/identities.
5. Kafka transactions cover **Kafka topics and offsets only**, excluding DBs/APIs. Postgres inbox/outbox persists receipts, cases, decisions, and outboxes atomically before committing Kafka offsets; publishers may redeliver while downstream inboxes deduplicate.
6. **No**, whenever reliability contracts mandate durable raw/evidence storage pre-commit with no fallback. Retry, pause, or escalate.
7. E.g., 1 logical case; 2 physical receipt links; conflict preserves both fingerprints; deterministic outbox event IDs; zero unauthorized releases; zero duplicate external operations; source offsets wait for durable writes; logs leak zero PII.

### Answers C — Safe Evidence

1. Risks: leaking emails/cards/tokens; overly broad topic ACLs; excessive retention; unstable exception strings; absent rule/schema versions; missing raw coordinates; regex fixes bypassing mandatory checks; unredacted copies in logs/backups.
2. When event IDs fail parsing: use physical broker identity + stable technical case ID, `parse_state=UNPARSEABLE`, raw ref/digest/byte length, parser/schema version, error code, observed time, access scope, retention, owner, and evaluation state—**never fake business IDs**.
3. Keep raw bytes in encrypted, ACL-controlled archives with object versions/opaque refs, SHA-256 and byte-length checks, audited reads, and lawful retention bounds.
4. **No.** Literal `"UNKNOWN"` merges unrelated poison messages and destroys evidence tracking.
5. **No.** Must pass schema contracts, identify logical keys, execute all mandatory rules, revalidate references/permissions/product gates, and write a fresh decision version.
6. Enforce erasure/suppression across raw archives, quarantines, logs, backups, and downstream per policy, preventing archive replays from restoring erased data.
7. Raw SHA-256 hashes **exact bytes**; canonical fingerprints hash **normalized business semantics** per canonicalization version. Differing raw JSON can carry identical semantics and vice versa.

### Answers D — Exact Denominators

1. Observed keyset coverage = `9,900/10,000 = 99%`. Usable coverage = `(9,600+100)/10,000 = 97%`.
2. Business quarantine rate = `60/9,900 ≈ 0.606%`. Technical hold rate = `40/9,900 ≈ 0.404%`.
3. `CHECK_ERROR` measures **checker capability**, not data defects; report mandatory evaluation coverage/outages separately.
4. Post-recovery: `ACCEPT=9,790`, `WARN=100`, `REJECT=80`, `QUARANTINE=30`, technical holds/pending = 0, total observed = **10,000**.
5. **No**, if products mandate 100% usable payments or while a critical double-charge remains unresolved; hard gates override aggregate percentages.
6. Consult expected source registries, manifests/heartbeats, watermarks, offset progress, and deadlines rather than monitoring quarantine topics alone.
7. **Processing attempt counts** and retry lag rise; **logical event, case, and confirmed-invalid counts** must stay flat (never multiply by 50). New broker offsets increment physical receipt counts while sharing one logical event.

### Answers E — Comprehensive Architecture

1. Physical `(cluster,topic generation,topic,partition,offset)`; logical `(tenant,source,event_id,source_revision)`; operation `(tenant,operation_type,business_operation_id)`; cases append `policy_version` or physical fallback; evaluations key on event/snapshot/policy/evaluation versions; outboxes key on case/evaluation/event type.
2. Route classes separate business quarantine, technical holds, parse DLQs, pending dependencies, and reject audits by ACL/retention/policy via governed configuration rather than hardcoded topic strings.
3. Postgres transaction persists receipts, cases, findings, audits, and outboxes together; commit Kafka offsets afterward. Publishers may retry while downstream inboxes and operation ledgers deduplicate. Alternatively use Kafka transactions within Kafka bounds alone.
4. Carry identities, broker coords, raw archive refs/digests, canonicalization versions/fingerprints, source snapshots, rule/policy versions, outcomes/confidence, timestamps, reason codes/evidence refs, classification, access scope, retention, owner/SLA, and lifecycle.
5. `OPEN → HOLD/REVIEW/CORRECTION → REVALIDATING → RELEASED` or `REJECTED/ERASED`, never auto-releasing; severity-based approvals, audits, and new decision versions.
6. E.g., physical receipts, logical evaluated counts, mandatory coverage, business quarantine rate, confirmed invalid rate, checker error rate, pending age, open cases, overdue reviews, outbox lag, missing sources, critical duplicate effects—distinguishing **attempts ≠ physical records ≠ logical cases ≠ business operations**.
7. Missing parent within grace → `PENDING`; arrival in grace → revalidate; past grace checks parent source `COMPLETE` before confirmed orphan; post-final publishes use new restatement versions while keeping historical SLA records.
8. Test parse failures, archive outages, DB/offset crashes, Kafka aborts, payload conflicts, duplicate source events, missing manifests, checker timeouts, late arrivals, erasures, outbox retries, provider timeouts, and ACL/PII leaks.
9. Enforce unique keys in an operation ledger plus stable provider idempotency keys rather than relying solely on event/outbox IDs; provider timeouts enter `UNKNOWN_EFFECT` reconciliation.
10. Combine encryption, ACLs, classification, opaque refs, access audits, asset-specific retention, erasure propagation, backup/downstream controls, and never retain PII hashes indefinitely.

## 25. Quarantine Implementation Checklist

### Contracts and Evidence

- [ ] Maintained expected stream/source registries and rule manifests by asset, tenant, and policy version.
- [ ] Separated confirmed `FAIL`, `PENDING`, `CHECK_ERROR`, suspected failures, and `NOT_APPLICABLE`.
- [ ] Preserved namespaced broker coordinates alongside stable logical event IDs/revisions when parseable.
- [ ] Stored raw payloads behind **opaque references** with integrity digests and bounded retention.
- [ ] Implemented versioned canonical fingerprints separating exact retries from key-payload conflicts.
- [ ] Included rule IDs/versions, outcomes, evidence confidence, severities, reason codes, and source snapshots/as-of in envelopes.
- [ ] Assigned owners, review SLAs, access scopes, classifications, and lifecycle states.
- [ ] Kept PII/tokens/secrets out of Kafka keys, headers, record values, and metric labels.

### Routing and Reliability

- [ ] Routed business quarantine, technical holds, parse DLQs, pending holds, and reject audits per contract.
- [ ] Prevented source offset commits before events are durably handled or held per reliability protocol.
- [ ] Chose explicitly between Kafka transactions **or** DB inbox/outbox/reconciliation without assuming cross-system atomicity.
- [ ] Kept case IDs, evaluation IDs, and outbox IDs deterministic across retries at exact grain.
- [ ] Tracked raw receipts and processing attempts separately from logical cases.
- [ ] Paired `ON CONFLICT` handling with transactions and fingerprint comparisons rather than blind `DO NOTHING`.
- [ ] Enforced bounded retries, backoff, poison-message isolation, and per-source/tenant backpressure.
- [ ] Protected external business operations with operation idempotency and `UNKNOWN_EFFECT` reconciliation.
- [ ] Monitored silent sources via manifests, heartbeats, and watermarks—not solely arrived records.

### Review, Revalidation, and Release

- [ ] Required assigned reviewers/owners and explicit fix or reject paths for every case.
- [ ] Disabled SLA-expiry auto-releases; routed overdue cases to escalation.
- [ ] Preserved original raw records and past evaluations across versioned corrections/revisions.
- [ ] Re-ran full mandatory rules on reproducible snapshots/policy versions during revalidation.
- [ ] Barred `CHECK_ERROR`/`PENDING` from releasing as `PASS`.
- [ ] Re-checked privacy, security, consent, and critical gates prior to publication.
- [ ] Bound releases to approvals, audits, deterministic outbox event IDs, and downstream idempotency.
- [ ] Emitted new versions for late events/replays without altering historical timeliness records.

### Monitoring and Testing

- [ ] Exposed numerators/denominators/grains clearly across physical receipts, processing attempts, logical events, cases, and business operations.
- [ ] Tracked mandatory evaluation coverage and expected source completeness on dashboards.
- [ ] Alerted on critical incidents, checksum/payload conflicts, outbox lag, checker outages, pending age, and SLA breaches.
- [ ] Ran crash, rebalance, transaction rollback, and offset redelivery tests.
- [ ] Tested multi-tenant isolation, parse failures, raw archive outages, and topic-generation reuse.
- [ ] Audited DLQs, logs, and traces for PII leaks and verified erasure durability against replays.
- [ ] Documented runbooks for rollbacks, incidents, corrections, reconciliations, and safe evidence exports.

## Takeaways

- **A quarantine stream is not an "errors dumping topic."** It is an **evidenced flow-control hold** governed by owners, SLAs, lifecycles, and revalidation paths.
- **Sufficient evidence spans layers:** broker provenance, raw byte integrity, logical identity, rule/source snapshots, policy decisions, audits, and usage permissions—exception text alone never suffices.
- **`CHECK_ERROR`/`PENDING` are not confirmed data FAILs**, yet never qualify as `PASS` for release; confirmed critical faults block independently regardless of high aggregate pass rates.
- **Separate physical receipts, processing attempts, logical events, quarantine cases, and business operations** so retries never inflate defect counts and duplicated effects never slip through.
- **Commit offsets strictly after durable persistence per declared protocol.** Kafka transactions cover Kafka only; databases and external APIs demand independent idempotency and reconciliation.
- **Safe envelopes never broadcast PII or raw secrets**, keeping opaque raw/evidence refs under ACLs, bounded retention, integrity checks, and privacy suppressions.
- **Late parents, watermarks, and source outages have distinct semantics**; verify source completeness before confirming orphans and preserve historical timeliness across late corrections.
- **Releases require fresh decisions post-mandatory revalidation** with approvals and audits rather than editing `case_state` or auto-releasing expired holds.
- Within `DATA_QUALITY`, disciplined quarantine streams simultaneously protect **completeness, validity, accuracy, consistency, uniqueness, and timeliness**, keeping pipelines resilient without losing defective records or duplicating business effects.
