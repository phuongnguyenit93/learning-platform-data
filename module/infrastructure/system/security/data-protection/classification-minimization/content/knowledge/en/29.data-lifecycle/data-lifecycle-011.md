# Lifecycle evidence

## Learning objectives

After completing this lesson, learners can:

- Explain **lifecycle evidence**: the collection of records, traces, verification outcomes, and decisions with clear provenance that prove data is governed **from intake until purpose expiry, restriction, transfer, retention, or deletion**.
- Distinguish **policy/intention, request, decision, execution, verification, acknowledgment, and attestation**; avoid confusing “command sent” with “completed everywhere.”
- Build an **evidence map** across inventory, classification, labeling, collection, purpose, access, transformation, sharing, retention, archive, correction, deletion, and backup restore.
- Design a **minimal evidence schema** covering asset, owner, tenant, activity, purpose, classification, policy version, action, actor, source version, scope, timestamps, outcome, and verification references.
- Explain **provenance, lineage, correlation, chain of custody, integrity, tamper evidence, clock skew, sequence, key rotation, and the limits of digital signatures/hashes** in producing trustworthy evidence.
- Distinguish **self-reported system evidence** from **independently verified evidence**, primary evidence from downstream/processor evidence, and online confirmation from **pending backups**.
- Structure **safe audit metadata** so you do not create another repository of PII, credentials, OCR text, raw requests/responses, AI prompts, or content meant to be deleted.
- Build **evidence requirements by risk and processing purpose**, scope read/export permissions on evidence, enforce separate retention, and integrate appropriate legal hold workflows.
- Design **state machines, policy YAML, JSON Schemas, sample events, SQL, and pseudocode**, and run end-to-end tests using synthetic canaries.
- Identify **evidence gaps** and report honestly when evidence is missing, copies remain unverified, systems are offline, or processors have not responded.

This lesson belongs to the **Data lifecycle** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module. The module focuses on data classification and minimization via inventory, sensitivity labeling, purpose/sharing scoping, masking, collection limits, retention, deletion, and protecting logs, copies, and test data. **Lifecycle evidence** bridges **policies on paper** and **what is verifiable in live systems**: an organization needs to know not only “what the policy states,” but also “what the system actually did with specific data categories, when, under whose authority, and with what outcome and limitations.”

## 1. What is lifecycle evidence?

**Lifecycle evidence** is the traceable set of information regarding a data governance operation, including **decision basis, requested action, execution result, affected targets, verification proof, and the status of all copies**. It supports audits, investigations, data subject rights, retention operations, and proving enforcement of approved controls.

A report might read:

```text
Policy: Delete temporary documents when purpose ends.
Status: Done.
```

Those two lines **are insufficient as concrete proof**. You must know:

- Which **policy version** applied, and since when?
- Which asset and **tenant/source revision**?
- Which retention trigger or request initiated the decision?
- Were holds and retention obligations checked?
- Which systems received commands, and which executed them?
- Does “Done” mean primary deletion only, no longer served online, or all copies reconciled?
- What is the status of caches, replicas, object versions, reports, RAG, and vendors?
- Who or what mechanism **verified the outcome**, and by what method?
- Which parts are pending, unobservable, or out of scope?
- Where is the evidence stored, who may view it, and for how long?

### A better evidence example

```json
{
  "eventType": "data_deletion_verification",
  "evidenceRef": "EVID-EXAMPLE-104",
  "requestRef": "DEL-EXAMPLE-104",
  "assetRef": "DOC-EXAMPLE-104",
  "tenantRef": "TENANT-EXAMPLE-A",
  "policyRef": "RETENTION-ID-DOC-V2",
  "sourceRevision": 17,
  "primaryState": "VERIFIED",
  "searchState": "VERIFIED",
  "processorState": "ACK_PENDING",
  "backupState": "CONTROLLED_PENDING_EXPIRY",
  "overallState": "DOWNSTREAM_RECONCILING"
}
```

All identifiers above are **synthetic placeholders**. The event contains no images, OCR text, or raw identification numbers. Nor does it **claim every copy is deleted** while vendor and backup targets remain pending.

## 2. Evidence is different from assertions

Not every log line, dashboard tile, or email carries the same evidentiary weight.

| Type | Example | What does it prove? |
| --- | --- | --- |
| **Intent/policy** | `retention=...` in approved YAML | Intended policy; does not prove runtime execution |
| **Request** | API accepts `DELETE`, status 202 | A request was accepted; does not prove deletion occurred |
| **Decision** | PDP returns `ALLOW`, with policy version | Rules evaluated to a decision under the recorded scope |
| **Execution record** | Worker logs delete operation for a target | An action ran; trustworthiness still needs assessment |
| **System response** | Storage API returns success | System replied per its API semantics; not all copies |
| **Verification** | Reconcile record/version, probe endpoint | A specific condition was checked at a specific time |
| **Recipient acknowledgment** | Processor confirms primary completion | Scope acknowledged by processor; excludes subprocessor automatically |
| **Reconciliation report** | Primary/derived/backup/processor matrix | Status map highlighting pending items |
| **Independent test** | Synthetic canary checks all declared sinks | Control works in the tested scenario |
| **Attestation** | Authorized person signs conclusion from dossier | Accountable sign-off; does not make weak underlying proof absolute |

A `deleteSuccess=true` log emitted by the deletion service itself is a **useful signal**, yet if emitted before transaction commit or without checking object versions, the claim is overstated.

### Five-question model

When reading any piece of evidence, ask: **Who/what source says this? About what scope? Based on what observation? At what point in time? What does it not cover?**

## 3. Evidence must span the entire lifecycle, not just deletion

```mermaid
flowchart TD
  INV["Inventory: identify assets and lineage"] --> CLASS["Classification and labeling"]
  CLASS --> COL["Collection/ingestion per purpose"]
  COL --> PROC["Processing and transformation"]
  PROC --> ACCESS["Access, use, and restriction"]
  ACCESS --> SHARE["Sharing/egress/processor"]
  SHARE --> RET["Retention, archive, and holds"]
  RET --> FIX["Correction, review, reclassification"]
  FIX --> DEL["Deletion/expiry/crypto erasure"]
  DEL --> RECON["Backup, restore, and copy reconciliation"]
  INV -. "Evidence refs + policy version" .-> EV["Lifecycle evidence registry"]
  COL -. "Decision/execution" .-> EV
  ACCESS -. "Authz outcomes" .-> EV
  SHARE -. "Recipient/field contract" .-> EV
  RET -. "Trigger/hold" .-> EV
  DEL -. "Per-target verification" .-> EV
  RECON -. "Pending/closed with scope" .-> EV
```

Every stage must preserve **enough trace for inspection purposes**, without turning the evidence registry into a full copy of business payloads.

| Stage | Verification question | Appropriate evidence |
| --- | --- | --- |
| Inventory | Where does data exist? | Asset registry, owner, source refs, dependency inventory |
| Classification | Why was this label assigned? | Label decision, rule/version, reviewer, effective time |
| Collection | Were only permitted fields/purposes collected? | Approved field contract, validation outcome, source/purpose refs |
| Processing | Why was data transformed? | Processing activity, code/policy version, input/output asset refs |
| Access | Who accessed data in what scope? | Subject/action/tenant/resource decision, entitlement version |
| Masking | Did output match fields and redaction level? | Mask policy, output schema version, canary/test result |
| Sharing | What was sent to whom? | Recipient contract, field set, delivery status, acknowledgment |
| Retention | Why is it still retained? | Trigger basis, expiry/hold decision, review metadata |
| Correction | Which version was corrected? | Source/derived revision, notification/invalidation outcome |
| Deletion | How were targets processed? | Manifest, per-target state, verifier evidence |
| Backup/restore | Could deleted data resurface? | Restore gate results, deletion ledger reconciliation |
| Incident | What proves impact assessment? | Incident scope, access restrictions, chain of custody, unresolved items |

You do not need an event for **every read of a non-sensitive column**. Granularity must stay proportionate to risk, obligations, and operational capacity. Logging excessive raw data can itself **violate minimization policy**.

## 4. Evidence requirements start from purposes and obligations

Do not collect evidence merely to “have lots of logs.” Define **the questions you must be able to answer**.

Examples:

- Who approved exporting restricted data?
- Was access backed by an active case assignment and tenant at send time?
- Under which retention rule and hold status was a deletion request evaluated?
- Has the source document been removed from search and retrieval?
- Was the vendor notified to process copies, or has completion been confirmed?
- Do backup restores reapply current deletion decisions prior to serving?
- Is evidence missing from a service or stage?
- How many sinks and recipients were affected by a token leak incident?
- Was a new field added to an output contract without review?
- Was test data synthetically generated instead of extracted out of purpose from production?

### Example evidence requirement

```yaml
evidence_requirement:
  id: EVIDREQ-IDENTITY-EXPORT-V1
  state: DRAFT_FOR_REVIEW
  question: Was restricted data transferred to an approved recipient
  processing_activity_ref: ACT-IDENTITY-VERIFICATION
  data_owner_role: identity-data-owner
  scope:
    asset_classification: RESTRICTED
    actions: [external_api_transfer, bulk_export]
  minimum_fields:
    - actor_ref
    - tenant_ref
    - asset_ref
    - purpose_ref
    - policy_ref
    - policy_version
    - recipient_contract_ref
    - allowed_field_set_ref
    - execution_outcome
    - verification_ref
  prohibited_fields:
    - raw_identity_image
    - raw_ocr_text
    - authentication_secret
    - full_request_body
  retention_policy_ref: LIFECYCLE-EVIDENCE-RETENTION
  reviewer_role: privacy-and-security
  approval_ref: null
```

This configuration is **unapproved and not executable in an application**; it simply describes evidence requirements. Real enforcement/testing and an appropriate store remain necessary.

## 5. Three layers of evidence: decision, execution, verification

A sound design separates at least three layers.

### Layer A — Decision evidence

Records the evaluated policy:

- `policy_ref`, `policy_version`.
- Classification, label/source version.
- Authenticated actor/workload identity and role/relationship.
- Tenant/resource/action/purpose.
- Recipient and device posture when relevant.
- `ALLOW`, `DENY`, `REVIEW_REQUIRED`, or hold decision.
- Obligations: masking, field projection, expiry, approval.

An `ALLOW` decision alone does not prove the user received data or completed a task.

### Layer B — Execution evidence

Records what the execution system attempted:

- Job/event/request reference.
- Target/service and operation code.
- Start timestamp, transaction/outbox reference.
- Response category, retries, errors, partial state.
- Source revision, expected manifest, scoped counts where appropriate.
- `SENT`/`DELIVERED` status per delivery semantics.

A successful execution event alone does not prove no other copies remain.

### Layer C — Verification evidence

Records checks at the exact boundary:

- Checker identity/version, method, and target scope.
- Which query/check ran without exposing raw data.
- Observation timestamp and matching sequence/revision.
- Pass/fail/unknown; pending/exception.
- Evidence artifact ref, checksum/signature/integrity metadata if applicable.
- Unchecked targets and reasons.

**Never collapse all three layers into one `done=true` field.** Asynchronous systems, especially vendors and backups, need independent state tracking.

## 6. Evidence mapping by asset and recipient

A deletion or sharing workflow must know **where evidence lives across systems**, not just in the primary service.

```mermaid
flowchart LR
  APP["Source application"] --> DB["DB primary + replica"]
  APP --> OBJ["Object store + versions"]
  APP --> CACHE["Cache, index, BI"]
  APP --> EVT["Queues, CDC, DLQ"]
  APP --> OBS["Logs, traces, APM"]
  APP --> AI["OCR, RAG, prompt/cache"]
  APP --> VENDOR["External processors"]
  DB --> BAK["Backup/restore"]
  OBJ --> BAK
  DB -. "Target evidence" .-> REG["Evidence registry"]
  OBJ -. "Version evidence" .-> REG
  CACHE -. "Invalidation check" .-> REG
  EVT -. "Replay/tombstone state" .-> REG
  OBS -. "Audit metadata" .-> REG
  AI -. "Source-lineage check" .-> REG
  VENDOR -. "ACK + contract scope" .-> REG
  BAK -. "Expiry + restore gate" .-> REG
```

### Sample scope matrix

| Target | Required status | Concrete evidence |
| --- | --- | --- |
| Primary DB | `PRIMARY_VERIFIED` | Scoped query/transaction outcome and verifier |
| Replica | `REPLICA_APPLIED` or `PENDING` | Replay/replication state, read permissions |
| Object versions | `ELIGIBLE_VERSIONS_HANDLED` | Version IDs/lock exceptions per scope |
| Cache/search | `INVALIDATED_VERIFIED` | Search/cache check by source revision |
| Warehouse/BI | `DERIVED_SCOPE_RECONCILED` | Asset lineage and output version |
| Event/CDC/DLQ | `REPLAY_SAFE` or `PENDING` | Tombstone/retention/consumer watermarks |
| APM/log | `RESTRICTED/RECONCILED` | Log retention, raw findings, vendor scope |
| OCR/RAG | `DERIVED_RECONCILED` | Image/text/chunk/vector references |
| External processor | `ACK_PENDING`/`VERIFIED_BY_CONTRACT` | Recipient-specific evidence |
| Backup | `CONTROLLED_PENDING_EXPIRY` | Policy, snapshot window, restore gate |
| Recipient download | `OFFLINE_COPY_UNVERIFIED` if applicable | Revoking online ≠ deleting offline |

This is an **illustrative taxonomy**, not a universal standard for every platform. Policy must define `verified` and closure criteria strictly per target.

## 7. Designing a lifecycle evidence registry

An evidence registry can centralize **metadata and links to restricted proofs**, without copying business content.

### Field groups

**Identity and correlation:**

- Unique `evidence_id`.
- `event_type`, `schema_version`.
- `request_ref` / `job_ref` / `correlation_ref`.
- `source_system_ref` / `producer_version`.
- `asset_ref`, `tenant_ref`, `source_revision` (classified and restricted).
- `processing_activity_ref` / `purpose_ref`.

**Decision context:**

- `policy_ref` / `policy_version` / `effective_at`.
- `classification_ref`, `label_version`.
- `actor_ref`, `action`, `recipient_ref`.
- `authorization_decision_ref`, `approval_ref`, `hold_review_ref`.

**Execution/verification:**

- `target_ref` / `operation_code`.
- `requested_at`, `decided_at`, `executed_at`, `verified_at`.
- `decision`, `execution_state`, `verification_state`.
- `verification_method_ref`, `verifier_ref`.
- `exception_code` and `retry_state`.
- `outstanding_target_refs`, `reconciliation_ref`.

**Governance:**

- `retention_policy_ref` for the evidence itself.
- `integrity_record_ref`.
- `access_scope` and owner.
- `redaction_policy_version`.
- `correction/supersession_ref` if a prior record was erroneous.

### Avoid creating a permanent out-of-purpose identifier

`asset_ref`, `actor_ref`, and `correlation_ref` can still link back to individuals. The registry needs **need-to-know controls and dedicated retention**. Never store emails, national IDs, or document fields just to make log searching easier.

## 8. Minimal evidence event JSON

```json
{
  "schemaVersion": 1,
  "eventType": "data_lifecycle_decision",
  "evidenceRef": "EVID-EXAMPLE-001",
  "recordedAt": "2026-11-30T09:45:00+07:00",
  "sourceSystemRef": "CASE-PLATFORM",
  "tenantRef": "TENANT-EXAMPLE-A",
  "assetRef": "DOC-EXAMPLE-104",
  "sourceRevision": 17,
  "processingActivityRef": "ACT-VERIFY-CASE",
  "policyRef": "RETENTION-ID-DOC-V2",
  "policyVersion": 2,
  "classificationRef": "RESTRICTED-IDENTITY",
  "action": "evaluate_deletion",
  "decision": "ELIGIBLE",
  "reasonCode": "RETENTION_DUE",
  "holdCheckRef": "HOLD-CHECK-EXAMPLE-104",
  "executionState": "NOT_STARTED",
  "verificationState": "NOT_ASSESSED"
}
```

What this proves is simply that **a decision event was recorded** with those declared attributes. `ELIGIBLE` **does not prove deletion occurred**; `NOT_ASSESSED` certainly must not be presented as passing verification.

### Fields need clear semantics

- Is `recordedAt` when the **evidence system received/wrote it** or when the **producer saw the event occur**? Separate them when needed.
- Is `sourceRevision` the asset’s revision or the job’s revision? Keep it unambiguous.
- Which engine produced `decision`, and was the policy loaded cleanly?
- Does `verificationState` map to a concrete method and checked target?
- Is `reasonCode` a controlled enum rather than raw exception text?

**Structured JSON is not automatically safe.** Adding `payload: fullCustomerProfile` turns the evidence store right back into a raw data warehouse.

## 9. JSON Schema: blocking arbitrary fields

A strict contract prevents producers from attaching unexpected raw objects.

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "LifecycleDecisionEvidenceV1",
  "type": "object",
  "additionalProperties": false,
  "required": [
    "schemaVersion",
    "eventType",
    "evidenceRef",
    "recordedAt",
    "sourceSystemRef",
    "tenantRef",
    "assetRef",
    "policyRef",
    "policyVersion",
    "action",
    "decision",
    "verificationState"
  ],
  "properties": {
    "schemaVersion": {"const": 1},
    "eventType": {"const": "data_lifecycle_decision"},
    "evidenceRef": {"type": "string", "maxLength": 64},
    "recordedAt": {"type": "string", "format": "date-time"},
    "sourceSystemRef": {"type": "string", "maxLength": 64},
    "tenantRef": {"type": "string", "maxLength": 64},
    "assetRef": {"type": "string", "maxLength": 64},
    "sourceRevision": {"type": "integer", "minimum": 0},
    "processingActivityRef": {"type": "string", "maxLength": 64},
    "policyRef": {"type": "string", "maxLength": 64},
    "policyVersion": {"type": "integer", "minimum": 1},
    "classificationRef": {"type": "string", "maxLength": 64},
    "action": {"enum": ["evaluate_deletion", "evaluate_retention"]},
    "decision": {"enum": ["ELIGIBLE", "HOLD_REVIEW", "NOT_ELIGIBLE"]},
    "reasonCode": {"type": "string", "maxLength": 64},
    "holdCheckRef": {"type": "string", "maxLength": 64},
    "executionState": {"enum": ["NOT_STARTED", "REQUESTED", "EXECUTING"]},
    "verificationState": {"enum": ["NOT_ASSESSED", "PENDING", "VERIFIED", "FAILED"]}
  }
}
```

**Limitations:** `additionalProperties: false` works only when validation is actively executed, and does not validate that actor/tenant/asset references are authentic or free of disguised PII. Handling of `format: date-time` in JSON Schema draft 2020-12 varies across validators and configs; test the exact validator you adopt. This schema covers **decision evidence** only—do not merge every event type into one giant object accepting arbitrary fields.

### When schema validation fails

Never write `logger.error("invalid evidence={}", eventRaw)`. Log only **event type, schema version, producer ref, policy ref, bounded error category/field name**, without dumping the rejected payload. Since field names may be client-controlled, bound their character set and length too.

## 10. Trustworthiness of evidence sources

An event can be syntactically valid yet originate from an untrusted producer.

### Critical questions

1. Is the producer authenticated via workload identity, or just passing `source="trusted"` in a request?
2. Is it authorized to emit that event type for that specific asset/tenant?
3. Was the event emitted before or after the database transaction committed?
4. Is there a durable outbox so events are not lost on service crashes?
5. Could two services both report “delete succeeded” on different source revisions?
6. How are duplicate, delayed, or out-of-order events handled?
7. Can events be edited or deleted after recording, and by whom?
8. Which clock generated timestamps, and what clock skew exists?
9. If a producer self-verifies, is there an independent check for high-risk assets?
10. Does the registry separate production, staging, and synthetic test events?

### Illustrative trust levels

| Level | Example | Scope restriction required |
| --- | --- | --- |
| **Self-reported** | Service emits `SUCCESS` | Merely an assertion by the service |
| **Authenticated execution** | Event from workload identity + outbox commit | Stronger provenance; semantics still need checks |
| **Target-observed** | Target storage/API confirms handling exact asset version | Bound to that target |
| **Independently verified** | Separate checker confirms invariant via approved method | Adds independence; inspection limits still apply |
| **Contractual attestation** | Processor signs confirmation/report per scope | Recipient assertion, not direct internal observation |
| **Reconciled** | All mandatory targets have outcomes and exceptions | Can close within policy scope; never claim absolute omniscient proof |

Never use a **higher trust level** to erase scope limitations. A digital signature on the statement “deleted everywhere” proves who signed it and byte integrity, not that the statement itself is true.

## 11. Provenance and data lineage

**Provenance** answers **who created the evidence, when, from which system/basis, and through what transformations**.

**Data lineage** answers **where data originated, how it was transformed, and which assets/copies were derived**, telling you where evidence is needed.

Example:

```text
DOC-EXAMPLE-104 (source revision 17)
  -> OCR-EXAMPLE-104 (OCR parser version 4)
  -> CHUNKSET-EXAMPLE-104 (splitter version 2)
  -> VECTOR-INDEX-EXAMPLE-104 (index generation 8)
  -> SUPPORT-STATUS-EXAMPLE-104 (workflow version 3)
  -> EXPORT-EXAMPLE-104 (recipient contract version 5)
```

To substantiate deletion, the registry must know **which targets existed at which revision**, rather than checking a single table ID. If an index is rebuilt from an older snapshot after source deletion, you need **a deletion ledger/tombstone and restore evidence** to prevent resurrection.

### Lineage does not need raw values

Use opaque references, asset versions, operation codes, and field-set IDs; avoid raw document titles, filenames, or user emails. Even opaque IDs remain **linkable identifiers**, requiring suitable classification and ACLs.

## 12. Correlation IDs, request IDs, and end-to-end evidence chains

To reconcile across steps, use semantically clear references:

- `processing_activity_ref` — approved activity.
- `asset_ref` — source asset.
- `source_revision` — version at decision time.
- `request_ref` — retention/export/deletion request.
- `decision_ref` — policy evaluation instance.
- `execution_ref` — worker/transaction run.
- `verification_ref` — outcome check run.
- `recipient_ack_ref` — processor acknowledgment.
- `restore_run_ref` — snapshot restore execution.
- `correlation_ref` — links workflow steps.

**Never use email addresses, government IDs, raw tokens, or sensitive filenames as correlation IDs.** If reverse lookup from a ref to a person is needed, govern that mapping with separate permissions, purposes, and retention.

### Do not assign one universal ID across a person’s entire life

A persistent cross-system ID makes activities linkable across services beyond need-to-know. When tracing is required, prefer refs **scoped by case/workflow/tenant and retention window**, rather than a single global identifier exposed across all environments.

## 13. Time and event ordering

Evidence records can carry multiple timestamps:

| Timestamp | Meaning |
| --- | --- |
| `event_occurred_at` | When the producer states the event happened |
| `decision_at` | When the PDP evaluated policy |
| `execution_started_at` | When the worker began work |
| `execution_committed_at` | When transaction/target commit was observed |
| `collector_received_at` | When the evidence service received the event |
| `verified_at` | When the checker inspected target state |
| `processor_ack_at` | When the recipient sent ACK |
| `effective_at` | When policy or grant took effect |
| `retention_due_at` | When policy triggers review/disposal |
| `restored_at` | When a snapshot was restored |

### Never use timestamps ambiguously

Clock skew, timezone bugs, delayed queues, and replays mean `event_occurred_at` may not match commit order. An older event with an earlier timestamp arriving after a newer tombstone must never silently recreate a deleted record.

Use **source revisions, monotonic sequences, and transaction/outbox references** for ordering rather than raw wall-clock comparisons. Cross-system ordering requires explicit protocol semantics; never assume synchronized server clocks.

### Time-bound assertions

A checker observing “no record found at 11:00” proves state **only for the checker’s query scope and permissions at 11:00**. It does not prove the record never existed at 10:59 or wasn’t replayed at 11:01. Combine with replay controls, caches, and target versions.

## 14. Integrity and tamper evidence

A trustworthy evidence registry must prevent or detect **unauthorized tampering/deletion**. Techniques include:

- Append-only semantics suited to the workload.
- Digital signatures from producers or receipts.
- Hash digests of **canonical event bytes**, not raw PII.
- Sequence numbers / hash chaining along streams.
- Write-once/immutable retention within appropriate windows.
- Access controls, separation of duties, and auditing of admin actions.
- Centralized evidence collector separated from app producer permissions.
- Key signing, rotation, revocation, and certificate/key identity verification.
- Backups/recoveries carrying matching retention and tamper-evidence.
- Independent reconciliation between business state and evidence state.

### Illustrative hash chain

```text
E1: H1 = Hash(canonical(E1))
E2: H2 = Hash(H1 || canonical(E2))
E3: H3 = Hash(H2 || canonical(E3))
```

If an intermediate event is modified, recomputing the chain detects the mismatch **only if** a trusted, separately protected checkpoint/anchor exists for comparison. However:

- An attacker with full power to rewrite every event **and all hashes/checkpoints** can rebuild the chain.
- Hashing does not prove the event payload is truthful.
- Hashing does not prove completeness or that no events were dropped.
- Hashing low-entropy values like emails/IDs remains guessable/linkable.
- Digital signatures are only as strong as key governance and the trust model.
- Never claim hash chaining is “conclusive legal proof” or “unforgeable” in every setting.

### WORM/immutable storage has trade-offs

Immutable storage protects written records during protection windows, yet conflicts with **minimization/retention and deletion requests** if an event accidentally captures raw PII. Designing minimal evidence upfront is vastly better than locking unauthorized payloads into WORM vaults.

## 15. Chain of custody and access control

**Chain of custody** is the continuous record documenting by whom, when, and under what authority evidence was collected, stored, accessed, transferred, processed, and exported, supporting integrity and provenance assessments.

### Custody handoffs

1. Producer emits event or target returns verification.
2. Evidence collector receives and authenticates the source.
3. Event undergoes schema validation and receives receipt/correlation IDs.
4. Data is stored under approved permissions and retention.
5. Analyst queries or exports within approved purpose.
6. Subset of evidence enters a case, incident, or legal workflow.
7. Recipient acknowledges receipt and scope.
8. Evidence reaches expiry, hold, or archive per policy.
9. When evidence is deleted, record disposition at an appropriate metadata level to avoid infinite meta-retention loops.

### Auditing access to evidence

Not everyone operating infrastructure should read user-related evidence. For subject- or incident-scoped evidence, enforce **least privilege, need-to-know, separation of duties**, and monitoring of exports/copies.

A chain-of-custody log is meaningful only if it **does not replace underlying proofs with self-assertions** or drop critical transfers.

## 16. Evidence retention differs from source data retention

A tough question: “When customer data is deleted, must we also delete the evidence showing we deleted it?”

The answer depends on applicable purposes and obligations. You may need to keep **minimal metadata** to demonstrate request handling; however, evidence must never serve as a backdoor to keep original records past expiry.

### Separating the assets

| Asset | Example | Lifecycle |
| --- | --- | --- |
| Business source | ID photos, OCR text, user profile | Separate purpose, retention, and obligations |
| Evidence metadata | Policy/version, request ref, decision, target outcome | Audit/proof purpose with dedicated retention |
| Restricted evidence artifact | Diagnostic snapshot from a substantiated incident | Tight permissions, approval, dedicated expiry/disposal |
| Cryptographic integrity metadata | Signatures/receipts/checkpoints | Still review linkability and duration |
| Linkage mapping | Ref → original subject/asset | Sensitive asset with dedicated access/retention |

Never retain all evidence indefinitely merely under the banner of “audit immutability.” **Time-bounded immutability** and **finite substantiated retention** coexist cleanly when designed upfront.

### Once the source is deleted

- Keep only fields needed to prove disposition.
- Strip prohibited raw/derived fields.
- Assess which identifiers remain linkable to subjects.
- Evaluate legal holds and scoped retention obligations.
- Never design an evidence store capable of **reconstructing deleted payloads** from hidden snapshots without authorization.

## 17. Evidence for inventory and classification

Inventory and labels evolve over time. A row simply reading `classification=RESTRICTED` fails to explain “why, since when, and under which rule.”

### Classification evidence should capture

- Asset/source ref and revision.
- Proposed label and effective label.
- Rule/model/version applied.
- Manual reviewer and approval where required.
- Confidence/uncertainty when classified automatically.
- Controlled override reason code, no raw text.
- Effective time and superseded label.
- Scope of label inheritance to derived assets.
- Reclassification events and downstream effects.

### Example

```json
{
  "eventType": "classification_changed",
  "assetRef": "DOC-EXAMPLE-104",
  "sourceRevision": 18,
  "oldLabelRef": "INTERNAL",
  "newLabelRef": "RESTRICTED",
  "classifierRef": "CONTENT-RULES-V4",
  "reviewRef": "LABEL-REVIEW-EXAMPLE-09",
  "effectiveAt": "2026-11-30T10:00:00+07:00",
  "downstreamPolicyReevaluation": "PENDING"
}
```

A label updated at primary **does not prove** search caches, export grants, or vendor shares adopted the new label. `downstreamPolicyReevaluation: PENDING` must be tracked to completion.

## 18. Evidence for minimization during collection and processing

In a form or API, collection minimization must be backed by **field contracts** and output tests.

### What to capture

1. Which purpose covers the processing activity.
2. Source endpoint/form version.
3. Field allowlist and prohibited fields.
4. Whether client/server collects fields beyond contract.
5. Who reviews and versions contract updates when fields are added.
6. Whether request bodies are dumped to logs on validation failures.
7. Which derived stores and processors receive outputs.
8. Which artifacts/tests verify no excess fields are captured.

### Contract evidence

```yaml
collection_evidence:
  activity_ref: ACT-CASE-STATUS-CHECK
  api_contract_ref: CASE-STATUS-INPUT-V3
  policy_ref: COLLECTION-MINIMIZATION-V2
  allowed_input_field_refs:
    - case_ref
    - request_context_code
  prohibited_field_categories:
    - identity_document_image
    - raw_ocr_text
    - password_or_token
  schema_validation_ref: CONTRACT-TEST-CASE-STATUS-V3
  production_schema_version: 3
  policy_review_state: APPROVED
```

This illustrates **configuration and test evidence**; it does not prove no live production request ever carries out-of-contract data. Combine with runtime schema enforcement, log hygiene, and drift monitoring.

## 19. Evidence for access and sharing

Data transfers should reconcile **actor, resource, tenant, purpose, action, recipient, and field scope**.

### Distinguish three events

- **Authorization:** request allowed under policy at a given point in time.
- **Egress execution:** payload conforming to the field-set contract was transmitted.
- **Recipient receipt/usage:** partner received or processed data per contract.

An `ALLOW` does not verify the final payload obeyed the allowlist; an `HTTP 200` does not guarantee the recipient will not retain or re-share further.

### Example of field-minimized sharing

```json
{
  "eventType": "external_data_transfer",
  "sourceAssetRef": "CASE-EXAMPLE-104",
  "tenantRef": "TENANT-EXAMPLE-A",
  "action": "send_status",
  "purposeRef": "APPROVED-CASE-NOTIFICATION",
  "recipientContractRef": "CONTRACT-STATUS-ONLY-V5",
  "fieldSetRef": "STATUS-PROJECTION-V3",
  "authzDecisionRef": "AUTHZ-EXAMPLE-104",
  "executionState": "SENT",
  "deliveryState": "ACK_PENDING",
  "onwardTransferState": "NOT_ASSESSED"
}
```

Even `fieldSetRef` requires **testing the actual payload at egress**. Another serializer might append raw fields after authorization passes. Never write full payloads into evidence as proof; rely on schema/integration tests and field-contract verification.

## 20. Evidence for masking, redaction, and DLP

Masking can happen in service mappers, database views, API gateways, log appenders, or exporters. Evidence must specify **which layer was checked**.

| Control | Required evidence | What it does not prove |
| --- | --- | --- |
| Server-side masking | Field policy/version, output schema, response test | That all other exporters use the same mapper |
| Log redaction | Structured-event contract and stdout/collector canary | That SDKs/traces lack raw data if untested |
| Query projection | SQL/DTO schema, field/row authz test | Absence of PII in WHERE/ORDER/query logs |
| PDF redaction | Text layer, metadata, embedded object inspection | Merely visually blacked-out regions in screenshot |
| Endpoint DLP | Blocked actions tested at OS/app level | Prevention of external camera capture |
| External sharing DLP | Recipient/action/field contract, egress outcome | That downloaded files disappear after revocation |
| BI aggregation | Query and disclosure-risk review | That small cohorts cannot be re-identified |
| AI/RAG controls | Pre-retrieval ACLs, prompt field contract | That models lack data from other sources |

### An invalid proof pattern

> “The JSON has `masked=true`, so the file is anonymized and safe to share.”

`masked=true` is merely a **producer-set status flag**. Conclusions require inspecting actual content, recipients, purposes, linkability, and alternate egress paths. **Masking does not automatically equal anonymization.**

## 21. Evidence for retention, archival, and legal holds

Retention is more than a number of days in config. Evidence must show **basis, trigger, policy version, scope, and execution outcomes**.

### Milestones to distinguish

| Event | Verification question |
| --- | --- |
| `retention_policy_approved` | Who decided, for what purpose/asset class? |
| `retention_started` | Measured from which event and clock source? |
| `retention_due` | Reached under which trigger and timezone? |
| `hold_check_completed` | Which holds/obligations remain active? |
| `access_restricted` | Is expired-purpose data still served online? |
| `archive_transitioned` | Which copies moved to archive, and who retains access? |
| `deletion_eligible` | Which assets qualify for deletion, and what exceptions apply? |
| `retention_exception_reviewed` | Owner, scope, and next review date? |

Example retention evaluation event:

```json
{
  "eventType": "retention_eligibility_evaluated",
  "assetRef": "DOC-EXAMPLE-104",
  "tenantRef": "TENANT-EXAMPLE-A",
  "sourceRevision": 17,
  "processingActivityRef": "ACT-VERIFY-CASE",
  "retentionPolicyRef": "RETENTION-ID-DOC-V2",
  "retentionTriggerRef": "VERIFICATION_PURPOSE_COMPLETED",
  "holdDecisionRef": "HOLD-CHECK-EXAMPLE-104",
  "eligibilityState": "ELIGIBLE",
  "decisionAt": "2026-11-30T10:00:00+07:00",
  "executionState": "NOT_STARTED"
}
```

`ELIGIBLE` does not mean the asset is deleted. `holdDecisionRef` only carries weight when traceable to the **exact version of an authoritative hold decision**, never a client-supplied value.

### Hold evidence must remain bounded

- `hold_ref`, owner, and authorized reviewer.
- Specific asset/record/tenant scope.
- Governed basis/reference under applicable workflows.
- Effective timestamp, status, review schedule, and release/supersede event.
- Retained read permissions and restricted usage purposes.
- Decisions covering which copies fall inside/outside the hold.

Never dump sensitive free-text rationale into shared logs when a `reason_category` and protected review reference suffice. **A hold is not justification to keep all copies indefinitely.**

## 22. Deletion evidence must be tracked per target

Deletion is normally an **asynchronous multi-step workflow**. `DELETE_REQUESTED` alone never proves completion.

### Three layers for a deletion request

1. **Eligibility:** verified scope, purpose/retention, hold review, owner, and policy version.
2. **Execution:** how primary DB/object, caches, search, queues, logs, tests, BI, AI, processors, and backups were handled.
3. **Verification:** checker, method, outcome, timestamp, and any pending/exception targets.

```mermaid
stateDiagram-v2
  [*] --> REQUESTED
  REQUESTED --> VALIDATING
  VALIDATING --> HOLD_REVIEW: Hold/obligation remains
  VALIDATING --> ELIGIBLE: Conditions met
  HOLD_REVIEW --> ELIGIBLE: Released and reviewed
  HOLD_REVIEW --> RESTRICTED_RETAIN: Hold remains active
  ELIGIBLE --> ACCESS_RESTRICTING
  ACCESS_RESTRICTING --> PRIMARY_EXECUTING
  PRIMARY_EXECUTING --> DERIVED_CLEANUP
  DERIVED_CLEANUP --> PROCESSOR_RECONCILING
  PROCESSOR_RECONCILING --> VERIFYING
  VERIFYING --> CLOSED_WITH_SCOPE: Meets closure criteria
  VERIFYING --> PENDING_RETRY: Missing evidence
  PENDING_RETRY --> DERIVED_CLEANUP
  RESTRICTED_RETAIN --> [*]
  CLOSED_WITH_SCOPE --> [*]
```

### Every target needs explicit semantics

| Target | Execution evidence | Verification evidence |
| --- | --- | --- |
| RDBMS primary | Scoped transaction/row outcome | Tenant, revision, access-path check |
| Replica | Replication acknowledgment | Apply watermark, read access check |
| Object store | Delete version request/response | Eligible versions, lock/retention exceptions |
| Cache | Invalidation event | No stale response served |
| Search index | Remove/reindex operation | Authorized query by source/version |
| BI/warehouse | Cleanup/refresh job | Data lineage and output review |
| Queue/CDC | Tombstone/replay controls | Stale events cannot recreate asset |
| OCR/RAG | Chunk/vector invalidation | Non-retrievable within source scope |
| Log/APM | Retention/incident cleanup | Sink and processor scope |
| Export | Link revoke/file deletion | Offline copies may stay unverifiable |
| Processor | Request and callback | Scoped ACK, backup/subprocessor exception |
| Backup | Expiry/snapshot control | Restore test reapplies deletion ledger |

`VERIFIED` on a target is true **only per the recorded verification method and scope**, never a claim that every historical byte was physically overwritten.

## 23. Negative evidence: proving absence

A statement claiming “data no longer exists” must answer:

- **Absent where?** Table, object version, index, API, or recipient?
- **At what time?** Single probe or continuous window?
- **Verified with what privileges?** Could the checker actually see the full scope?
- **By what method?** Query, listing object versions, cache inspect, replay check, or attestation?
- **What remains unobservable?** Offline CSVs, backups, third-party logs?
- **Can it resurface?** Stale CDC, cache repopulation, restores?
- **Are valid exceptions present?** Holds or lawful retention?

Example of a **narrow, verifiable claim**:

```text
Verified DOC-EXAMPLE-104 is no longer served by TENANT-EXAMPLE-A's
primary read API at source revision 17 at verification time.
Search index generation 8 has been invalidated.
Processor ACK and backup expiration remain pending.
```

### “Not found” does not always mean “deleted”

- The query may have used the wrong tenant or scope.
- A broken index may return empty results.
- An under-privileged checker may receive `NOT_FOUND`.
- A cache/CDN may still hold an old copy.
- An object delete marker may simply hide an older version.
- Recipients may hold offline files the server cannot inspect.
- Queues/replays may reinsert the record later.

Verification must distinguish **PASS, FAIL, UNKNOWN, NOT_APPLICABLE**, rather than treating every read failure as PASS. `NOT_APPLICABLE` also requires basis in the manifest and policy.

## 24. Backups and restores: verifying resurrection risks

A system may delete from primary storage yet resurrect assets when restoring an older backup. Evidence must cover:

1. Backup/snapshot ID, storage location, and retention policy.
2. Snapshot timestamp and source revision range.
3. Backup access and encryption/key-management scope.
4. Authoritative post-snapshot deletion ledger.
5. Restore run ID and isolated staging environment.
6. Count and scope of reapplied deletion decisions.
7. Checks across caches, indexes, and materialized views after rebuild.
8. Approval gate before opening serving/egress.
9. Unexpired or unprocessable backups tracked transparently.

```mermaid
flowchart TD
  BK["Backup snapshot"] --> ISO["Restore in isolated environment"]
  ISO --> LED["Load current deletion ledger, holds, policy"]
  LED --> APPLY["Reapply deletion, classification, ACL, revoke"]
  APPLY --> REBUILD["Rebuild cache, search, RAG, BI"]
  REBUILD --> CHECK{"Verification passed?"}
  CHECK -- "No" --> QUAR["Keep isolated, incident/retry"]
  CHECK -- "Yes" --> APPROVE["Authorized release gate"]
  APPROVE --> SERVE["Serve compliant data"]
  CHECK -. "Evidence" .-> REG["Lifecycle evidence registry"]
  APPROVE -. "Approval and scope" .-> REG
```

Retention expiration is a **mandate to process**, not proof of physical purge. If immutable backups remain pending lifecycle or legal hold, record **controlled pending/exception**, tighten access controls, and prevent restores from serving expired data against current policy.

## 25. Processors and subprocessors: tiered acknowledgments

Once data leaves the organization, evidence comes from contracts, API receipts, callbacks, certificates, or recipient audit outputs.

| Status | Meaning |
| --- | --- |
| `DELETION_REQUEST_SENT` | Request transmitted |
| `PROCESSOR_RECEIVED` | Recipient confirmed receipt |
| `PROCESSOR_ACCEPTED` | Recipient accepted for processing |
| `PROCESSOR_PRIMARY_COMPLETED` | Primary copy confirmed processed in scope |
| `PROCESSOR_BACKUP_PENDING` | Recipient backup still pending |
| `SUBPROCESSOR_RECONCILIATION_PENDING` | Subprocessor copies not yet reconciled |
| `PROCESSOR_CLOSED_WITH_SCOPE` | Recipient closed with stated limitations |
| `UNVERIFIABLE_OFFLINE_COPY` | Downloaded offline files cannot be verified |

An `HTTP 200` or “done” email **never automatically proves all copies are deleted**. Verify who confirmed, asset/scope, definition of “completed,” backups/subprocessors, and retention exceptions.

Never resend raw images, OCR text, or source files to a vendor just to help them locate records to delete. Use recipient-scoped references over authorized channels and protect those references too.

If the ACK deadline passes without reply, status stays `PENDING/UNKNOWN` and triggers escalation—**an elapsed deadline never turns missing proof into VERIFIED**.

## 26. AI/RAG and derived-data evidence

An AI pipeline can generate:

```text
Source document
 -> OCR text
 -> normalized text
 -> chunks
 -> embeddings/vector index
 -> retrieval results
 -> prompts/tool calls
 -> model responses
 -> evaluation/observability/cache
```

Evidence must separate:

- **Pre-retrieval authorization:** ACL/tenant/purpose enforced before the model sees chunks.
- **Field/chunk minimization:** permitted fields and source revisions.
- **Provider egress:** model/tool provider, recipient contract, payload category, outcome.
- **Index invalidation:** processed source/chunk refs and generation.
- **Prompt/response cache lifecycle:** retention and cleanup outcome.
- **Evaluation/training provenance:** dataset source, purpose, permissions, copy locations.

Deleting a source document or vector index **does not prove a model lost all influence from training data**. Without applicable technical methods and verification, record `MODEL_UNLEARNING_NOT_ASSESSED` instead of claiming unlearning.

Embeddings and stable tokens are also not inherently anonymous; govern linkability and access.

## 27. Evidence manifest: linking targets

```yaml
deletion_evidence_manifest:
  request_ref: DEL-EXAMPLE-104
  schema_version: 1
  asset_ref: DOC-EXAMPLE-104
  tenant_ref: TENANT-EXAMPLE-A
  source_revision: 17

  eligibility:
    policy_ref: RETENTION-ID-DOC-V2
    hold_review_ref: HOLD-CHECK-EXAMPLE-104
    decision: ELIGIBLE
    evidence_ref: EVID-DECISION-EXAMPLE-104

  targets:
    - target_ref: primary_document_db
      execution_state: COMPLETED
      verification_state: VERIFIED
      verification_ref: EVID-PRIMARY-EXAMPLE-104
    - target_ref: object_store_versions
      execution_state: COMPLETED
      verification_state: VERIFIED
      verification_ref: EVID-OBJECT-EXAMPLE-104
    - target_ref: search_and_rag
      execution_state: PENDING
      verification_state: NOT_ASSESSED
    - target_ref: approved_ocr_processor
      execution_state: REQUEST_SENT
      verification_state: ACK_PENDING
    - target_ref: backup_restore_control
      execution_state: CONTROLLED_PENDING_EXPIRY
      verification_state: RESTORE_GATE_TESTED

  overall:
    state: DOWNSTREAM_RECONCILING
    all_copies_deleted: false
    reconciliation_owner_role: data-lifecycle-owner
```

This manifest uses **synthetic illustrative data**. Each `verification_ref` must resolve to real evidence backed by proper authority and method. Never create rows pre-marked `VERIFIED` to declare compliance. The registry should trace **policy decision → execution → verification → recipient ACK → closure review**, remembering that refs and tenant links remain sensitive.

## 28. Illustrative SQL schema for evidence metadata

```sql
CREATE TABLE lifecycle_evidence_event (
    evidence_id        VARCHAR(80) PRIMARY KEY,
    event_type         VARCHAR(80) NOT NULL,
    schema_version     INTEGER NOT NULL,
    tenant_ref         VARCHAR(80) NOT NULL,
    asset_ref          VARCHAR(80) NOT NULL,
    source_revision    BIGINT,
    request_ref        VARCHAR(80),
    policy_ref         VARCHAR(80),
    policy_version     INTEGER,
    target_ref         VARCHAR(80),
    decision_code      VARCHAR(80),
    execution_state    VARCHAR(80),
    verification_state VARCHAR(80),
    producer_ref       VARCHAR(80) NOT NULL,
    occurred_at        TIMESTAMP WITH TIME ZONE,
    recorded_at        TIMESTAMP WITH TIME ZONE NOT NULL,
    retention_ref      VARCHAR(80) NOT NULL
);
```

This is a minimal sketch, omitting row-level security, IAM, append-only enforcement, signatures, indexes, partitions, and retention enforcement. `asset_ref` and `tenant_ref` still require protection.

Query for **unresolved verification events**:

```sql
SELECT
    target_ref,
    verification_state,
    COUNT(*) AS event_count
FROM lifecycle_evidence_event
WHERE tenant_ref = :authorized_tenant
  AND request_ref = :authorized_request
  AND verification_state IN ('NOT_ASSESSED', 'PENDING', 'FAILED')
GROUP BY target_ref, verification_state;
```

**Important:** An append-only event table can contain multiple events per target; this query counts **events**, not current state. Production requires a read model keyed with sequences/source revisions and deduplication, or an accurate latest-state query.

## 29. Current-state projection vs. event history

A read model can use a composite key:

```sql
CREATE TABLE deletion_target_state (
    tenant_ref         VARCHAR(80) NOT NULL,
    request_ref        VARCHAR(80) NOT NULL,
    target_ref         VARCHAR(80) NOT NULL,
    source_revision    BIGINT NOT NULL,
    state_version      BIGINT NOT NULL,
    current_state      VARCHAR(80) NOT NULL,
    latest_evidence_id VARCHAR(80) NOT NULL,
    updated_at         TIMESTAMP WITH TIME ZONE NOT NULL,
    PRIMARY KEY (tenant_ref, request_ref, target_ref)
);
```

Only accept newer state events under an **ordering/version contract**, handling duplicates and stale events. Transitions are not always linear: a restore can **invalidate prior verification**. You therefore need source/restore epochs and reopening semantics, rather than a simple monotonic enum ranking.

### Principles

- History supports auditing of steps taken.
- Current projection drives dashboards and follow-up actions.
- Policy versions bind to the decision at evaluation time.
- Corrections/supersessions leave trails instead of silent edits where integrity matters.
- Dashboards highlight **UNKNOWN/PENDING/EXCEPTION**, not just green/red.
- Registry queries/APIs enforce resource/tenant authorization, not merely user roles.

## 30. Python: checking per-target coverage

This example processes **synthetic metadata only**, without calling live services or deleting data.

```python
from dataclasses import dataclass
from enum import Enum

class CheckState(str, Enum):
    VERIFIED = "VERIFIED"
    PENDING = "PENDING"
    FAILED = "FAILED"
    UNKNOWN = "UNKNOWN"
    NOT_APPLICABLE = "NOT_APPLICABLE"

@dataclass(frozen=True)
class TargetEvidence:
    target_ref: str
    state: CheckState
    evidence_ref: str | None

REQUIRED_TARGETS = {
    "primary_db",
    "object_versions",
    "search_rag",
    "processor",
    "backup_restore_gate",
}

def evaluate_scope(items: list[TargetEvidence]) -> dict:
    by_target = {item.target_ref: item for item in items}
    missing = sorted(REQUIRED_TARGETS - set(by_target))
    unresolved = sorted(
        target for target, item in by_target.items()
        if item.state in {
            CheckState.PENDING,
            CheckState.FAILED,
            CheckState.UNKNOWN,
        }
    )
    unproven = sorted(
        target for target, item in by_target.items()
        if item.state == CheckState.VERIFIED
        and not item.evidence_ref
    )
    return {
        "coverage_complete": not missing,
        "missing_targets": missing,
        "unresolved_targets": unresolved,
        "verified_without_reference": unproven,
        "eligible_for_full_verified_claim": (
            not missing and not unresolved and not unproven
            and all(
                by_target[t].state == CheckState.VERIFIED
                for t in REQUIRED_TARGETS
            )
        ),
    }

synthetic = [
    TargetEvidence("primary_db", CheckState.VERIFIED, "EVID-01"),
    TargetEvidence("object_versions", CheckState.VERIFIED, "EVID-02"),
    TargetEvidence("search_rag", CheckState.VERIFIED, "EVID-03"),
    TargetEvidence("processor", CheckState.PENDING, None),
    TargetEvidence(
        "backup_restore_gate", CheckState.VERIFIED, "EVID-05"
    ),
]
result = evaluate_scope(synthetic)
assert result["eligible_for_full_verified_claim"] is False
assert result["unresolved_targets"] == ["processor"]
```

**Limitations:** This function only validates metadata presence/states; it does not check producer authenticity, signatures, scope, timestamps, duplicates, source revisions, verification methods, or validity of `evidence_ref` values. `NOT_APPLICABLE` requires reviewer/policy approval rather than skipping hard targets. Required targets should be derived from asset lineage/manifest instead of hardcoded globally.

## 31. Java/Spring Boot: authorized evidence recording

Applications should emit structured events carrying **opaque refs** rather than serializing entities/requests containing raw PII.

```java
package example.lifecycle;

import java.time.Instant;

public record LifecycleEvidenceEvent(
    String evidenceRef,
    String eventType,
    String requestRef,
    String assetRef,
    String tenantRef,
    long sourceRevision,
    String policyRef,
    int policyVersion,
    String targetRef,
    String executionState,
    String verificationState,
    Instant occurredAt
) {}
```

```java
package example.lifecycle;

public final class EvidenceApplicationService {
    private final EvidenceRepository repository;
    private final AuthorizationService authorization;

    public EvidenceApplicationService(
        EvidenceRepository repository,
        AuthorizationService authorization
    ) {
        this.repository = repository;
        this.authorization = authorization;
    }

    public void record(
        VerifiedWorkload workload,
        LifecycleEvidenceEvent event
    ) {
        if (!authorization.canRecord(
            workload,
            event.tenantRef(),
            event.assetRef(),
            event.eventType(),
            event.targetRef()
        )) {
            throw new SecurityException("EVIDENCE_WRITE_DENIED");
        }
        // Validation, source authn, transactional outbox, and
        // integrity receipts must still be engineered for production.
        repository.append(event);
    }
}
```

These interfaces/classes are illustrative and **do not compile standalone**. The intent is enforcing resource/tenant authorization on evidence emission, protecting event schemas, and omitting raw payloads.

### Anti-pattern

```java
// Never log raw requests/entities or untrusted error messages.
log.info("Evidence: {}", fullRequest);
log.error("Deletion failed: {}", untrustedException.getMessage());
```

Also inspect logback/ORM parameter binding, MDC, distributed tracing, APM, and vendor logs; minimizing one record does not protect unreviewed side pipelines.

## 32. Append-only, corrections, and supersession

An evidence store should resist unauthorized tampering, yet records can still be **wrong due to clock skew, duplicate events, bugs, or pre-commit emission**. Never silently mutate events to make dashboards look spotless.

### Correction workflow

1. Detect the discrepancy and open a review record.
2. Identify affected asset, tenant, source revision, target, and events.
3. Directly inspect the target/source via an authorized method.
4. Emit a **correction/supersession event** pointing to the prior evidence with a reason code.
5. Record reviewer/approver, timestamp, and verification method.
6. Update current projections while preserving history per retention policy.
7. Re-evaluate reports/attestations that relied on the erroneous event.
8. Never use corrections to legitimize unauthorized actions.
9. Never include old/new raw business values inside correction events.

### When append-only meets deletion requests

If an older event accidentally contains raw PII or secrets, conflict can arise between **tamper-evidence and privacy/minimization**. Provide an authorized procedure to quarantine, restrict, redact, or dispose of improper records per obligations while keeping **metadata proving corrective action** when appropriate. Do not mechanically claim “immutable means exempt from all deletion” or “privacy means deleting all mandatory audit proof.”

## 33. Protecting integrity receipts, hashes, and signing keys

Hash chains, digital signatures, and immutable checkpoints help **detect alteration and trace origins** when implemented properly.

### Elements to manage

- Canonical serialization tied to schema version.
- Signing identities bound to producers or the evidence service.
- Key lifecycle: provisioning, rotation, revocation, backup, and access.
- Timestamps and sequences for replay defense.
- Anchors/checkpoints protected outside producer write permissions.
- Export verification and migration/restore validation.
- Segregation of duties among producers, verifiers, and registry admins.
- Retention by evidence category and authorized error-handling procedures.

### Signatures do not turn statements into truth

A validly signed event can still be:

- Emitted by a buggy producer.
- Scoped to the wrong asset or context.
- Signed prior to transaction commit.
- Missing a processor or object version.
- Silent about failed sub-steps.
- Blind to offline copies.

Signatures establish **who signed and that bytes stayed intact under the trust model**—they do not prove completeness, business truthfulness, or universal deletion. **A signed false assertion is still a false assertion.**

### Hashing identifiers is not anonymization

A digest of low-entropy values like emails or IDs remains vulnerable to guessing and linkage. When only an event reference is needed, use governed opaque scoped identifiers instead of hashing PII to evade classification.

## 34. Evidence read access and dedicated retention

Lifecycle evidence can reveal behavioral details even without raw payloads:

- Who viewed or exported a case.
- Whether someone requested deletion.
- Which sensitive processing activity an asset belongs to.
- Which tenant an employee accessed.
- Which processor received an asset and when.
- Whether an incident, hold, or correction occurred.

### Need-to-know permissions

| Role | Potential need | Restriction |
| --- | --- | --- |
| Data owner | View status of governed assets/activities | Does not grant raw source read |
| SRE | Debug target backlogs | Metadata and aggregates only |
| Privacy reviewer | Review rights/deletion/purpose | Only assigned cases |
| Security investigator | Substantiated investigation | Restricted workflow, audited access |
| External auditor | Approved sample evidence/attestations | No bulk export of whole registry |
| Processor owner | Vendor contracts and ACKs | Cannot read other vendors’ evidence |
| Developer/tester | Synthetic fixtures, schemas, test results | No raw production events |
| General dashboard | Counts, coverage, pending trends | Never expose linkable identity refs |

Infrastructure observability tools must not grant read access to all tenants’ evidence simply because a user holds system admin rights.

### Retention is not infinite

Decision history, operational debugging, security audits, incident evidence, processor ACKs, and cryptographic receipts serve **distinct purposes and bases**. Records can remain tamper-evident **for a finite period** and expire per retention policy afterward. Linkage mappings that resolve refs back to raw subjects are sensitive assets requiring their own lifecycle.

## 35. Completeness, correctness, and freshness

Three critical criteria:

1. **Completeness:** are all mandatory targets and event types present per policy, lineage, and scope?
2. **Correctness:** do events accurately reflect what targets did, verified via trusted sources and methods?
3. **Freshness:** after restores, schema changes, grant revocations, or stale events, does evidence still match current state?

### Scenario

Yesterday a verifier confirmed the search index no longer held `DOC-EXAMPLE-104`. Today an offline CDC consumer reconnects and reinserts an old revision. Yesterday’s evidence remains a **valid historical observation**, yet no longer proves the index is clean today.

Systems need:

- Source revision/tombstone gates.
- Monitoring for stale recreation/replay.
- Reverification on state changes.
- Reopening `CLOSED_WITH_SCOPE` whenever residual copies reappear.
- Evidence validity/expiry semantics where applicable.
- Preserving historical records while cleanly updating current projections.

Never turn an old `PASS` into a permanent guarantee.

## 36. Lifecycle evidence testing matrix

Use **synthetic fixtures and test recipients**, never real personal profiles or production credentials as canaries.

| Scenario | Expected outcome |
| --- | --- |
| Asset label upgraded | Classification evidence records rule/reviewer/version and effective time |
| Classifier uncertain | Enters review state, never auto-VERIFIED |
| API collects field outside allowlist | Metadata violation logged without raw value |
| Wrong-tenant user accesses case | DENY without leaking existence in other tenant |
| Masked field returned in scope | Policy/output contract ref and egress outcome recorded |
| Export worker injects nested raw field | Payload contract test fails |
| Unapproved recipient | Blocked, reason code audited |
| Processor returns HTTP 200 | Does not mark all copies deleted |
| Retention not yet due | NOT_ELIGIBLE, delete not enqueued |
| Active hold remains | HOLD_REVIEW or RESTRICTED_RETAIN |
| Job newly enqueued | REQUESTED, not completed |
| Primary DELETE SQL affects 1 row | Execution state recorded, verifier still required |
| Soft-delete flag set | Does not claim physical erasure |
| Object store versioning active | Delete marker alone not treated as complete |
| Cache returns stale document | Verification fails / triggers retry |
| Search index gets stale revision update | Tombstone/version gate blocks update |
| CDC tombstone emitted | Does not auto-claim subscriber copies deleted |
| Source image deleted yet OCR remains | Derived target remains pending/failed |
| RAG chunk with wrong ACL retrieved | Test fails, blocked pre-prompt |
| AI provider hasn’t sent deletion ACK | Processor stays pending |
| Backup not yet expired | Controlled pending, restore gate enforced |
| Old snapshot restored | Quarantined and deletions reapplied pre-serving |
| Guest attempts bulk evidence export | Denied by resource/action policy |
| Evidence JSON includes `rawDocument` | Rejected by schema, metadata-only alert |
| Duplicate event arrives | Deduplicated without double-counting outcomes |
| Out-of-order events arrive | Current projection resolves by version |
| Clock skew present | Ordering does not rely on occurredAt alone |
| Signed event has wrong scope | Integrity PASSES yet semantic validation FAILS |
| Unknown producer workload | Rejected / metadata quarantined |
| Checker lacks read scope on target | UNKNOWN, never PASS |
| Processor misses ACK deadline | Escalated, stays pending |
| Policy/label version updates | Triggers downstream review |
| Incident evidence export requested | Scope, recipient, and audit approved |
| Evidence retention expires | Handled per policy/hold, not retained forever |
| Backup restore revives raw logs | Reconciled prior to serving |
| Offline CSV unverified | Limitation documented, not “all copies deleted” |

### Seven testing layers

1. **Policy:** classification, purpose, retention, holds, and authorization.
2. **Producer:** event shape, source identity, no raw data, outbox.
3. **Collector:** validation, deduplication, schema drift, integrity, retention.
4. **Verifier:** target state, negative/unknown/exception paths.
5. **Distributed:** retries, ordering, revisions, processor ACKs.
6. **Restore:** deletion ledger, rebuilt read models, serving gates.
7. **Reporting:** claims never exceed underlying evidence or purpose.

A test asserting only that the logger emitted `SUCCESS` proves almost nothing about real enforcement.

## 37. Synthetic canaries and practical assertions

Synthetic fixture:

```json
{
  "tenantRef": "TENANT-TEST-A",
  "assetRef": "DOC-TEST-104",
  "sourceRevision": 7,
  "fakeContact": "canary-user@example.test",
  "documentText": "SYNTHETIC_DOCUMENT_CANARY_6P4",
  "fakeToken": "FAKE_TOKEN_CANARY_6P4",
  "processorRef": "MOCK-OCR-PROVIDER"
}
```

Goal: validate APIs/egress, logs, telemetry, the evidence registry, deletion lineage, restores, and vendor test adapters without touching real data.

```text
GIVEN collection contract allows only {caseRef, status}
WHEN producer accidentally adds documentText
THEN schema rejects/drops per policy
 AND evidence registry logs reasonCode only, no raw value

GIVEN manifest includes primary, index, processor, backup
WHEN primary/index are VERIFIED while processor lacks ACK
THEN overallState = DOWNSTREAM_RECONCILING
 AND all_copies_deleted != true

GIVEN a signed event claims a stale source revision
WHEN checker reconciles state against target
THEN integrity may PASS while semantic verification FAILS

GIVEN a pre-deletion snapshot is restored
WHEN service prepares to open serving
THEN current deletion ledger/ACLs are reapplied
 AND restore gate evidence PASSES prior to release

GIVEN checker lacks permissions across all object versions
WHEN query returns NOT_FOUND
THEN verificationState = UNKNOWN
 AND never marks PRIMARY_VERIFIED for the entire object store
```

Not seeing a canary in several sinks **does not prove untested paths are safe**. Maintain inventory, threat modeling, producer/collector controls, and drift monitoring.

## 38. Handling evidence gaps and incidents

When events are lost, signatures fail, logs disappear, or targets lack verification:

1. Log an **evidence gap** stating target, time window, policy, asset class, and impact scope.
2. If risk is high, restrict ongoing access/egress; do not wipe all underlying data automatically.
3. Identify root cause: collector outage, SDK schema change, queue loss, producer bug, or offline vendor.
4. Check source/target via **independent verification methods** when feasible.
5. Separate `PASS/FAIL/UNKNOWN/PENDING` and document explicit limitations.
6. Never forge backdated events as if captured live.
7. If reconstructing state, record `reconstructed_at`, source, method, reviewer, and limitations.
8. Evaluate incident response/notification obligations with authorized roles per applicable requirements.
9. Fix producer, outbox, collector, retention, and verification controls.
10. Update reports/attestations that relied on faulty evidence and add regression tests.

### Reconstructed evidence differs from original logs

Reading a snapshot today can help reconstruct yesterday’s state when warranted; it **is not equivalent to an event captured live yesterday**. Chain of custody must reflect that distinction.

## 39. Scoped metrics and reporting

| Metric | Question |
| --- | --- |
| `lifecycle_evidence_coverage` | How many assets/activities have requirements and owners? |
| `evidence_schema_conformance` | How well do producers obey allowlists? |
| `untrusted_event_count` | Events lacking authenticated source? |
| `evidence_ingest_lag` | Latency from occurrence to receipt? |
| `evidence_gap_backlog` | Scope of missing targets/events/verifications? |
| `deletion_target_unverified` | Targets in UNKNOWN/PENDING/FAILED? |
| `processor_ack_pending` | Which recipients have not confirmed? |
| `backup_restore_gate_failures` | Restores failing to reapply the ledger? |
| `stale_revision_events` | Replays risking data resurrection? |
| `policy_version_drift` | Producers using unapproved versions? |
| `label_propagation_pending` | Derived assets awaiting updated labels? |
| `egress_without_recipient_contract` | Transfer flows missing contracts? |
| `raw_value_in_evidence_alerts` | Evidence accidentally carrying raw values? |
| `false_verified_claims` | Completion claims contradicted by verifiers? |
| `evidence_reconstruction_count` | Events reconstructed post-facto? |
| `evidence_retention_overdue` | Evidence kept past retention? |
| `restricted_evidence_access` | Who read/exported sensitive evidence? |
| `synthetic_contract_test_failures` | Leaks caught by canary tests? |

### Sample report

```text
Scope: RESTRICTED_IDENTITY / approved cases
Period: November 2026

Requests accepted: 120
Eligibility reviewed: 120
Primary target verified: 116
Derived targets verified within scope: 108
Processor ACK pending: 9
Backup lifecycle pending: 15
Cases closed with scope: 97
Coverage gaps requiring review: 4

Definitions: statuses may overlap across targets.
Do not infer 120 requests deleted every single copy.
```

Figures are **synthetic examples**, not real metrics. Reports require clear denominators, definitions, timestamps, scopes, pending counts, and exceptions—avoid claiming “100% compliant” merely because every request was accepted.

## 40. Implementation roadmap for lifecycle evidence

### Phase A: questions that require proof

1. Inventory assets, sources, derived copies, and processors.
2. Define evidence questions for collection, access, sharing, retention, deletion, and restore.
3. Prioritize high-risk classes such as credentials, identity, cross-tenant, and processors.
4. Choose evidence requirements and target-specific checks.
5. Define separate owners, permissions, and retention; never log raw values by default.

### Phase B: contracts and architecture

6. Version event schemas, policy refs, and field allowlists.
7. Separate decision, execution, verification, and recipient acknowledgments.
8. Design asset refs, correlations, and lineage per purpose.
9. Authenticate producer/workload identities and emit permissions.
10. Use transactional outboxes / durable ingest where needed.
11. Apply collector validation, deduplication, and metadata-only errors.
12. Choose integrity, checkpointing, and chain-of-custody suited to your threat model.
13. Implement deletion manifests, per-target states, and vendor reconciliation.
14. Integrate backup restore gates and stale-replay protections.

### Phase C: testing and operations

15. Test synthetic canaries, invalid payloads, permissions, and missing events.
16. Test outages, duplicates, ordering, revisions, and policy drift.
17. Reconcile dashboards against live target states.
18. Alert on evidence gaps and pending items breaching approved deadlines.
19. Review evidence read/export permissions and processor copies.
20. Reverify current evidence after reclassifications, restores, and reindexing.
21. Migrate legacy logs per retention; do not dump raw data into the registry.
22. Rehearse restores and ledger reapplication prior to serving.
23. Review whenever schemas, purposes, labels, AI providers, or storage change.
24. Explicitly document unresolved limitations and accountability.

**Never implement this by turning on global debug logging.** That creates vast new raw copies while failing to establish actual purpose, authorization, outcomes, or scope.

## 41. Common design mistakes

1. **Treating a YAML policy file as runtime evidence**.
2. **Treating API 202/200 as all copies finished**.
3. **Collapsing request, decision, and verification into `success=true`**.
4. **Recording evidence only on delete**, omitting collection/access/sharing.
5. **Lacking lineage**, missing OCR, BI, search, RAG, and exports.
6. **Omitting policy version**, unable to explain historical decisions.
7. **Using emails or government IDs as correlation IDs**, copying PII into registries.
8. **Not authenticating producers**, trusting client-sent `verified=true`.
9. **Hashing an event and assuming its content is true**, skipping semantic checks.
10. **Running hash chains without protected anchors**, letting attackers rewrite history.
11. **Neglecting signing key governance**, breaking trust anchors.
12. **Assuming signatures prove completeness**, missing dropped events.
13. **Using WORM to justify keeping raw data forever**, ignoring retention.
14. **Equating DB commit with all copies deleted**, ignoring replicas/vendors/backups.
15. **Failing to separate occurred, recorded, and verified timestamps**.
16. **Ordering distributed events by wall clock**, ignoring replays.
17. **Lacking deduplication**, miscounting operations.
18. **Applying late events to current state** despite older source revisions.
19. **Not reopening evidence when restores revive data**.
20. **Equating zero index hits with physical erasure**, skipping backup checks.
21. **Treating object delete markers as removing all versions**.
22. **Treating queue tombstones as removing subscriber copies**.
23. **Recording raw requests inside evidence**, turning registries into PII lakes.
24. **Rejecting schemas yet logging raw rejected payloads**, defeating minimization.
25. **Lacking retention on evidence**, keeping linkable metadata forever.
26. **Storing full actor profiles in audit records**, exceeding purpose.
27. **Allowing every admin to inspect all tenants’ evidence**, bypassing need-to-know.
28. **Allowing bulk evidence export without recipient review**.
29. **Omitting field-set/recipient contracts**, unable to prove minimization.
30. **Conflating `PROCESSOR_RECEIVED` with `PROCESSOR_DELETED`**.
31. **Ignoring subprocessors and offline files** while claiming all-copies-deleted.
32. **Omitting hold exceptions**, deleting wrongly or holding overly broadly.
33. **Restoring backups without deletion ledgers**, resurrecting expired data.
34. **Letting under-privileged checkers return PASS**, invalid verification.
35. **Omitting verification methods**, leaving unclear what was tested.
36. **Treating one verification as permanent**, ignoring stale events.
37. **Mixing synthetic test events with production reports**, skewing metrics.
38. **Calling hashed emails anonymous**, leaving dictionary/linkage exposure.
39. **Assuming masking justifies sharing**, ignoring purpose/recipient.
40. **Recording reconstructed events as original live logs**, breaking custody chains.
41. **Never reviewing SDK/vendor schema changes**, silently shrinking coverage.
42. **Trusting self-reported dashboards** without target reconciliation.
43. **Lacking UNKNOWN/NOT_APPLICABLE**, forcing everything to green/red.
44. **Treating collector outages as deletion success**, hiding missing proof.
45. **Omitting source revisions**, checking the right ID at the wrong version.
46. **Keeping raw-lookup tables disguised as evidence**, defeating retention.
47. **Not separating source retention from audit metadata retention**.
48. **Certifying full-lifecycle compliance without knowing copy locations**.
49. **Issuing attestations without limitations**, creating false certainty.
50. **Leaving evidence gaps unowned**, stalled in pending forever.

## 42. Capstone exercise: lifecycle evidence for support and verification

A simulated platform owns these assets:

- **A — Customer profile:** email, phone, address, account ref.
- **B — Support case:** ticket, status, assignment, tenant.
- **C — Identity document:** ID photo for verification workflows.
- **D — OCR text:** text extracted from C.
- **E — Verification status:** authorized business outcome.
- **F — Search/RAG:** index, chunks, embeddings, retrieval cache.
- **G — Export/partner:** CSV/PDF, webhooks, and recipient copies.
- **H — Telemetry:** logs, metrics, traces, incident alerts.
- **I — Backup/test:** snapshots, CI fixtures, staging.
- **J — Processors:** OCR vendor, AI provider, subprocessor.
- **K — Policy registry:** labels, purposes, retention, holds, sharing contracts.
- **L — Evidence registry:** decisions, executions, verifications, attestations.

### Timeline of events

1. A/B/C are ingested; C initially receives `INTERNAL` because the classifier failed to recognize the image.
2. A reviewer upgrades C’s label to `RESTRICTED`.
3. OCR produces D; F indexes chunks from the older source revision.
4. Agents should only see E, yet debug API logs write raw D into H.
5. G sends status to a partner, while a webhook adds a reference to C outside contract.
6. Purposes for C/D end, retention expires, and a deletion request is accepted.
7. Primary DB reports deletion success; object store versioning retains older versions.
8. Search F invalidates, yet delayed CDC updates risk reinsertion.
9. Processor J acknowledges receiving the request without confirming backups/subprocessors.
10. Restoring snapshot I revives raw C in staging.
11. L holds only a self-reported `DELETE_SUCCESS` with no independent verifier.
12. An auditor asks “are all copies of C/D deleted?”; staff ask to download full H to check.

### Tasks

1. Map lifecycle evidence across A–L: owners, purposes, sources, targets, and permissions.
2. Classify events into **intent/request/decision/execution/verification/acknowledgment/attestation**.
3. Specify evidence for **reclassification** and re-evaluating F/G.
4. Design field-set/recipient evidence proving webhooks emit only scoped E/caseRef.
5. Describe handling raw D inside H without copying it into the evidence registry or broad-access tickets.
6. Draft an evidence requirement, schema, and separate retention for C/D.
7. Build a target manifest spanning primary, object versions, cache/index, processor, backup, test, and export.
8. Explain why `DELETE_SUCCESS` does not mean system-wide completion.
9. Design per-target outcomes while J/I and replay risks stay pending.
10. Build a restore gate and evidence for reapplying the deletion ledger.
11. Choose suitable integrity and chain-of-custody controls.
12. Design three positive tests, six negative tests, two processor/restore tests, and one synthetic canary.
13. Write an audit report stating **limitations and pending items**.
14. Specify who may read L and how long it is kept on its separate basis.

### Solution guide

| Issue | Required evidence | Conclusion |
| --- | --- | --- |
| C mislabeled | Reviewer, rule/model version, effective label | Reclassification recorded, downstream review pending |
| D derived from C | Provenance and source revision | Needs separate derived target |
| F holds stale chunks | Index/replay verification | Source delete alone is insufficient |
| H holds raw OCR | Exposure finding and incident scope | Restrict/remediate copies per policy |
| G over-shares fields | Recipient contract, schema, and egress test | `ALLOW` alone does not verify payload |
| Primary DELETE success | DB execution record | Requires target verification |
| Object versioning | Version inventory and access checks | Delete marker insufficient |
| Delayed CDC | Tombstone/source version tests | Blocks stale recreation |
| Processor received | Recipient receipt | `ACK/COMPLETION_PENDING` |
| Snapshot restore | Quarantine, ledger, verification | Never open serving before reconciliation |
| Registry only self-reported | Source trust and independent checks | Evidence gap |
| Auditor asks for raw logs | Scoped restricted review | No unwarranted bulk PII export |

**Three positive tests:** upgrading C’s label emits proper event and triggers F/G review; status webhook obeys recipient/field contract; deletion manifest includes verification refs for completed targets.

**Six negative tests:** raw OCR entering evidence; cross-tenant case read; delete marker treated as all versions removed; CDC reinserting old source; `PROCESSOR_RECEIVED` treated as `PROCESSOR_DELETED`; under-privileged checker returning PASS; self-reported success promoted to attestation; raw AI traces retained indefinitely.

**Restore test:** snapshots holding C cannot serve before ledger reapplication. **Processor test:** missing backup/subprocessor ACKs stay pending. **Canary test:** fake document/token never appears in the evidence registry or out-of-contract alerts.

### Illustrative report

```text
Scope: DOC-EXAMPLE-104 and inventoried derived assets.
Basis: approved retention policy version and authoritative hold check.

Confirmed:
- Eligibility decision scoped properly to tenant and asset.
- Primary delete execution recorded.
- Search invalidation confirmed within tested scope.

Pending / Missing:
- Historical object versions and access-path checks.
- Stale CDC replay safeguards.
- Processor backup/subprocessor confirmation.
- Restore reconciliation and raw telemetry H cleanup.

Overall: DOWNSTREAM_RECONCILING.
Insufficient evidence to conclude ALL_COPIES_DELETED.
```

This is a simulated report, **not an actual compliance certification**.

## 43. Self-check questions

1. Does a `retention_days` config file prove data was cleaned up on schedule?
2. Does a `DELETE_REQUESTED` log mean primary deletion occurred?
3. Does signing a false event make its payload truthful?
4. Does hashing an email automatically make it anonymous?
5. Does a zero-rows query prove backups, caches, and replicas hold nothing?
6. Does `PROCESSOR_RECEIVED` prove subprocessors deleted their copies?
7. Can a registry free of raw payloads still contain linkable metadata?
8. Should evidence separate decision, execution, and verification?
9. Can a restore render prior verification evidence stale?
10. Can deletion-proof metadata be retained under its own policy without retaining photos/OCR?
11. Should an under-privileged checker or silent vendor be recorded as UNKNOWN/PENDING?
12. Does a hash chain without a protected anchor guarantee detection of all tampering?
13. Does a newer timestamp always imply a newer source revision?
14. Do synthetic canaries completely replace inventory and processor evidence?
15. Should schema validation failures log the full rejected raw event?

**Answers:** Questions 1–6 and 12–15 are **no**; questions 7–11 are **yes**. Every conclusion must specify **source, version, scope, timestamp, verification method, and limitations**.

## Key takeaway

**Lifecycle evidence is neither a giant log dump nor an all-green dashboard.** It is a **traceable system of proof** establishing that classification, collection, usage, sharing, retention, restriction, and deletion were decided and executed **per approved purposes, classifications, permissions, tenants, and policies**. Separate **intent → request → decision → execution → verification → recipient acknowledgment → attestation**, bound to **source revisions, policy versions, actors, targets, timestamps, methods, and evidence refs**. Protect evidence via **producer authentication, provenance, integrity, chain of custody, need-to-know, and separate retention**; keep raw PII, credentials, OCR text, and AI prompts out of the registry. **A command, ACK, signature, or empty query never proves every copy is gone.** Reconcile **primary, replicas, caches, search/BI, logs, OCR/RAG/AI, processors, tests, and backup restores**, keeping honest **UNKNOWN/PENDING/EXCEPTION** statuses backed by valid proof. The ultimate goal is **reporting conclusions strictly bounded by what has actually been verified—including stating clearly when evidence is insufficient to declare completion**.
