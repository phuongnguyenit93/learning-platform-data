# Correction workflow

## Learning objectives

After this lesson, learners can:

- Explain a **correction workflow** as a controlled process to detect, verify, decide, remediate, and verify inaccurate or no-longer-fit-for-purpose data.
- Distinguish **accuracy, validity, completeness, consistency, timeliness, uniqueness, and provenance**, never equating "valid format" with "factual truth."
- Identify the **authoritative source (source of truth)** and decision owner for each field/asset before editing.
- Distinguish **correction, annotation, contest/dispute, retraction, reclassification, deletion**, and a data subject's **rectification request**.
- Design the flow **intake → authenticate and assess → verify evidence → approve → controlled update → propagate → reconcile → close request**.
- Apply edits safely with **revisions/optimistic concurrency, idempotency, transactional outbox**, audit metadata, and partial-failure handling.
- Manage corrections across **APIs, databases, caches, indexes, BI/ETL, events, logs, backups, processors, and AI/RAG** without duplicating raw sensitive data.
- Enforce permissions by **purpose, need-to-know, tenant, action, and classification label**, applying minimization, retention, deletion, and protection of correction evidence.
- Design metrics, tests, incident remediation scenarios, and end-to-end workflow practice exercises.

This lesson belongs to the **Accuracy and quality** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module. In this module, data is inventoried, sensitivity-tagged, and constrained by purpose and sharing scope; systems minimize collection, mask, enforce retention, delete, and protect logs, copies, and test data across the lifecycle. Correction workflows tie **data quality** to **governance accountability**: fixing errors is not just updating one column, but ensuring downstream decisions and consumers **do not keep acting on data known to be wrong**.

## 1. What is a correction workflow?

A **correction workflow** is a governed process to **receive an accuracy concern, identify affected assets/values, inspect sources and evidence, reach an authorized decision, correct or annotate data, and verify impact across every consuming destination**.

For example, in a support system:

- A customer reports **the contact email in a ticket was mistyped**.
- An OCR service misreads a character on a document.
- An automated step sets `verification_status = VERIFIED` on insufficient evidence.
- BI reports continue showing numbers from records found to be duplicated.
- An AI/RAG assistant keeps citing an old conclusion after the source was amended.

An `UPDATE support_cases SET ...` statement fixes the source DB, yet is **insufficient** to declare the workflow complete: caches, search indexes, reports, exports, processors, or derived copies may still hold old values.

> A correction workflow must answer: **who proposed changing what, what basis was used, who had authority to decide, what actually changed, which systems received the change, and what remains unverified?**

### Not every discrepancy has a single "true value"

A birth date from a source record can match concrete evidence; an opinion, statement, risk assessment, or chat transcript may be **point-in-time source-attributed info** with no single objective truth inside the system.

Thus, a correction workflow may decide to:

- **Update the value** when evidence is sufficiently reliable.
- **Append source context or annotation** when data reflects opinions/disputes.
- **Flag as unverified** to block automated decision-making.
- **Retract a wrongly generated conclusion** rather than overwriting original evidence.
- **Reject the correction request**, recording explainable rationale and an appeal/review channel.
- **Delete or minimize data** if the value is no longer needed for valid purposes under applicable policy.

## 2. Accuracy and data quality dimensions

**Accuracy** means the degree to which data represents the real-world object, event, or fact described **in the right context and point in time**. Regex or data types alone cannot validate every field.

| Quality dimension | Question | Example |
| --- | --- | --- |
| **Accuracy** | Does the value reflect the real object/event? | Does the stored address match the address confirmed by an authorized party? |
| **Validity** | Does the value conform to schema, format, valid ranges? | `2026-02-30` is an invalid calendar date |
| **Completeness** | Are required fields present for the activity? | An order lacks the status needed for delivery |
| **Consistency** | Do systems/fields contradict each other? | Source says `CANCELED`, cache says `ACTIVE` |
| **Timeliness/Currency** | Is the value still valid at time of use? | Delivery address changed after checkout |
| **Uniqueness** | Are there duplicate records for the same entity? | One request entered twice |
| **Integrity** | Are links, keys, and states consistent? | Ticket references a non-existent customer ID |
| **Provenance/Lineage** | Where did the value originate and what transforms ran? | OCR from file version 3, model version M |
| **Relevance** | Is the data needed for the active purpose? | Original ID photo is unneeded on a status-only screen |

**Validity ≠ accuracy.** `sample@example.test` passes email formatting in the example yet does not prove it is the customer's real contact channel. **Consistency ≠ accuracy**: two systems repeating the same wrong value are consistent yet inaccurate.

### Quality does not authorize unlimited collection

Never invoke "needing accurate data" to collect every document, photo, location, or identifier. Collect only evidence **proportionate to the value being verified, risk level, and approved purpose**; never retain raw evidence longer than needed or obligated.

## 3. Distinguishing correction from neighboring operations

| Operation | Meaning | Watch out for |
| --- | --- | --- |
| **Correction** | Fixing a value determined to be wrong | Verify source, scope, effective time, and impact |
| **Rectification request** | Individual requesting fixes to info about them | Verify requester/representative and process per applicable rules |
| **Annotation** | Adding explanation, conditions, sources, or warnings | Useful for contested interpretations/statements |
| **Dispute/contest** | Marking info as currently challenged | May need to restrict automated decisions while unresolved |
| **Retraction** | Withdrawing an invalid conclusion/publication | Do not erase historical evidence still needed for reconciliation |
| **Reclassification** | Changing an asset's protection label | Does not change content or verify factual accuracy |
| **Deletion/erasure** | Removing data per purpose and applicable conditions | Not every correction request is fulfilled by deletion |
| **Data enrichment** | Adding new attributes from other sources | Expands data footprint; needs separate purpose and review |
| **Normalization** | Standardizing representation | Never alter verified meaning or content |
| **Deduplication/merge** | Combining records determined to be duplicates | Risk of merging two distinct people; needs controls and reversibility |

For instance, formatting a phone number into E.164 international form does not prove it belongs to the user. Retraining a model with higher confidence does not prove old OCR text was right or wrong. A record under correction review does not automatically qualify for downgrading from `RESTRICTED` to `INTERNAL`.

### Correcting data does not mean rewriting history

Recorded transactions or audit events may require preserving original entries and **appending adjusting/corrective entries** instead of overwriting. In ledgers, append-only logs, or evidential documents, retaining history must follow **purpose, obligations, and access permissions**, never keeping both values forever by default.

## 4. Error detection sources and intake

Concerns can arise from:

- Data subjects, authorized representatives, or support teams.
- Data stewards or business owners spotting discrepancies during reconciliation.
- Schema validators, quality rules, referential integrity, or duplicate detectors.
- Cross-checks against authoritative source systems.
- Low-confidence OCR, parsers, or automated models.
- Mismatches across databases, caches, BI, search indexes, or APIs.
- Incident reviews after wrong decisions, wrong exports, or mislabeling.
- Adjustment requests from processors or integrated systems under approved workflows.

**A signal is a candidate, not final proof.** Quality monitors can mistake "unusual value" for "wrong." Verify subject, source, and field semantics before editing.

### Minimal intake

A correction request needs **references**, not full profile copies:

| Field | Role |
| --- | --- |
| `correction_request_id` | Idempotent tracking identifier |
| `asset_id` / `field_ref` | Pinpoints exact affected data |
| `source_record_version` | Value/version the proposer saw |
| `requester_ref` / `requester_type` | User, representative, steward, or service |
| `request_channel` | Portal, support, internal review, quality alert |
| `reason_code` | Standardized reason: typo, stale, duplicate, OCR mismatch... |
| `proposed_value_ref` | Safe reference to proposed value when needed |
| `evidence_ref` | Link to controlled evidence |
| `purpose_ref` | Purpose requiring correction, preventing reuse creep |
| `detected_at` / `submitted_at` | Detection and intake timestamps |
| `priority/risk` | Impact tier for triage |
| `correlation_id` | Links workflows, APIs, workers, and downstream |

Never put document photos, raw ID numbers, passwords, full OCR text, or tokens into **shared event buses, support tickets, or audits**. Where sensitive evidence is needed, store it in a restricted vault with separate permissions and retention, passing only references to approved reviewers.

## 5. Source of truth: where should edits happen?

Systems may replicate the same data across **forms, operational DBs, MDM, CRM, data warehouses, search indexes, caches, and exports**. If every store edits independently, older sync jobs can overwrite newer fixes.

Before updating, determine:

1. **Which field** is edited and on which entity?
2. **Which source holds authority** for that field in this activity?
3. Was the value created by **user, staff, sensor, OCR, model, or calculation**?
4. What is the precedence rule when two sources conflict?
5. Is the source record **locked/signed/committed** or still draft?
6. Which derived assets and recipients currently consume that value?
7. If the origin was wrong, fix at the **true source** or emit an adjusting event and reconcile?

### Example field-level ownership

| Field | Example authoritative source | Decision maker | What not to do |
| --- | --- | --- | --- |
| Ticket contact email | Workflow-verified contact record | Account/data owner per policy | Copy from an unreconciled old CSV |
| Order status | Order lifecycle service | Order owner | Edit BI dashboards directly |
| Verification outcome | Approved verification workflow | Reviewer/verification owner | Let support agents edit just to close tickets |
| OCR text | Parser output tagged with source/version | Document-processing owner | Treat high confidence as final truth |
| `verification_status` | Verified final decision | Authorized reviewer | Sync backward from arbitrary OCR text |
| BI metrics | Output computed from defined sources | Analytics owner | Overwrite report numbers without fixing source bugs |
| Classification label | Classification/governance source | Data owner per policy | Mark public just to make editing/sharing easier |

"Master data" does not automatically govern every field. A CRM may govern current contacts while the order system retains the **checkout delivery address** as a historical event. A user updating their address **does not authorize** overwriting historical delivery documents.

## 6. End-to-end correction process

A workflow can span these steps:

1. **Receive:** accept request, assign ID, deduplicate, acknowledge receipt.
2. **Authenticate/authorize:** verify subject and requester/representative authority, tenant, and scope without demanding excessive evidence.
3. **Locate:** pinpoint asset, field, source version, and active processing usages.
4. **Triage:** assess risk, impact on in-flight decisions, and priority.
5. **Review evidence:** check trusted sources and evidence validity; log gaps if insufficient.
6. **Select resolution:** edit value, annotate, mark disputed, retract conclusion, delete, or explain rejection.
7. **Approve:** authorized approver signs off; enforce separation of duties for high-risk fields when policy requires.
8. **Apply:** update at authoritative source with proper revision/transaction controls.
9. **Propagate:** emit events, update materialized views, caches/indexes, derived data, and shared targets.
10. **Verify:** reconcile versions and downstream outcomes, ensuring stale copies are no longer served out of scope.
11. **Notify/close:** inform requester where fitting, persist decision and pending/exception states.
12. **Prevent recurrence:** fix intake validation, parsers, mappings, contracts, timestamps, or processes causing the bug.

### Processing flow diagram

```mermaid
flowchart TD
  A["Receive correction request"] --> B["Verify requester, tenant, scope"]
  B --> C{"Valid request and asset located?"}
  C -- "No" --> X["DENIED / NEEDS_INFORMATION; log safe outcome"]
  C -- "Yes" --> D["Triage impact and check source-of-truth"]
  D --> E["Verify evidence/provenance/version"]
  E --> F{"Sufficient evidence to decide?"}
  F -- "Not yet" --> G["DISPUTED / NEEDS_INFORMATION; restrict use if needed"]
  G --> E
  F -- "Yes" --> H["Select edit / annotate / retract / delete / reject"]
  H --> I{"Authority and policy satisfied?"}
  I -- "No" --> J["REJECTED / REVIEW_REQUIRED"]
  I -- "Yes" --> K["Apply per expected revision + transaction"]
  K --> L{"Commit succeeded?"}
  L -- "No" --> M["CONFLICT / FAILED; never claim fixed"]
  L -- "Yes" --> N["Applied event + outbox"]
  N --> O["Propagate via source lineage and recipients"]
  O --> P["Reconcile each sink and check residual risk"]
  P --> Q["Notify/close within verified scope"]
```

### Do not use one "UPDATED" event for all states

Distinguish `REQUESTED`, `UNDER_REVIEW`, `APPROVED`, `APPLIED`, `PROPAGATION_PENDING`, and `COMPLETED`. An agent approving a request **does not mean the database committed**; a database commit **does not mean recipients updated**.

## 7. States and state transitions

A clear state model prevents APIs, UIs, schedulers, and auditors from misreading progress.

| State | Meaning | Notes |
| --- | --- | --- |
| `SUBMITTED` | Request received | Current value unchanged |
| `IDENTITY_REVIEW` | Need to verify requester authority | Never leak extra info in responses |
| `NEEDS_INFORMATION` | Missing evidence/asset scope | Never auto-write proposer-supplied values |
| `UNDER_REVIEW` | Reviewer evaluating | May mark disputed |
| `DISPUTED` | Accuracy contested | Decide interim usage by risk tier |
| `APPROVED` | Resolution approved | **Does not** yet mean applied |
| `REJECTED` | Change declined | Reason and review channel if fitting |
| `APPLYING` | System updating | Needs idempotency and concurrency checks |
| `CONFLICT` | Revision/source changed while pending | Re-evaluate rather than overwriting blindly |
| `APPLIED` | Committed at authoritative source | Does not prove downstream synced |
| `PROPAGATION_PENDING` | Secondary systems processing | Needs monitoring and timeout/escalation |
| `PARTIALLY_PROPAGATED` | Some sinks updated, some failed | Record completed vs. remaining scope |
| `VERIFIED` | Matches defined verification criteria | Evidence contains no raw payloads |
| `CLOSED` | Workflow finished in accountable scope | Never close wrongly with major unresolved risk |
| `CANCELED/SUPERSEDED` | Validly withdrawn or replaced | Never auto-revert already applied data |

### Illustrative state machine

```mermaid
stateDiagram-v2
  [*] --> SUBMITTED
  SUBMITTED --> IDENTITY_REVIEW
  IDENTITY_REVIEW --> NEEDS_INFORMATION: Missing verification
  NEEDS_INFORMATION --> IDENTITY_REVIEW: Supplemented
  IDENTITY_REVIEW --> UNDER_REVIEW: Authorized
  UNDER_REVIEW --> DISPUTED: Fact contested
  DISPUTED --> UNDER_REVIEW: New evidence
  UNDER_REVIEW --> REJECTED: Disapproved
  UNDER_REVIEW --> APPROVED: Decided
  APPROVED --> APPLYING
  APPLYING --> CONFLICT: Revision changed
  CONFLICT --> UNDER_REVIEW: Re-review
  APPLYING --> APPLIED: Commit succeeded
  APPLIED --> PROPAGATION_PENDING
  PROPAGATION_PENDING --> VERIFIED: Reconciliation passed
  PROPAGATION_PENDING --> PARTIALLY_PROPAGATED: Sink failed
  PARTIALLY_PROPAGATED --> PROPAGATION_PENDING: Retry/remediate
  VERIFIED --> CLOSED
  REJECTED --> CLOSED
  CLOSED --> [*]
```

This is a **reference model**. Production systems may add `EXCEPTION`, `HELD`, `FAILED`, or `CANCELED`; prevent an `APPLIED` change from being "undone" merely by deleting events instead of issuing proper adjusting operations.

## 8. Requester verification and privacy protection

When someone requests a profile fix, checking that they know `customer_id` or a phone number is insufficient. Verify authority over the record and action while **never collecting sensitive documents beyond need**.

### Request sources

- **Data subject/customer:** requests regarding their own info through supported channels.
- **Authorized representative:** verify delegation within permitted scope.
- **Operations staff:** propose/edit only fields within their assignment.
- **Data steward/owner:** approve changes per assignment.
- **Automated rules/models:** spot discrepancies, usually **candidates** needing risk-based review.
- **Processors:** submit proposals or correction notices per contract, without automatically governing all data.

### Preventing abuse vectors

1. **BOLA/IDOR:** caller edits someone else's profile by swapping record IDs.
2. **Mass assignment:** API accepts whole entities and lets callers alter `verification_status`, `risk_score`, or `classification` out of bounds.
3. **Cross-tenant update:** client supplies tenant parameter unchecked.
4. **Social engineering:** requesting email swaps to hijack notifications or account recovery.
5. **Privilege escalation:** support accounts editing values reserved for specialist reviewers.
6. **Evidence exfiltration:** forcing requesters to upload superfluous IDs via wide-access ticket channels.
7. **Replay:** resubmitting old correction requests after records changed or requests were withdrawn.
8. **Confused deputy:** a service takes user input and uses system credentials to edit out-of-scope sources.

For changes impacting account security, payments, or sensitive decisions, check risk and apply appropriate extra verification; **never adopt "every edit requires uploading an ID photo"** without justification.

## 9. Evidence and provenance: verifying without over-collecting

Distinguish:

- **User-declared values:** valid source for preferences or personal contacts, yet not automatic proof for all fields.
- **Source-system values:** carry versions, timestamps, owners, and trust boundaries.
- **Evidential documents:** assess authenticity, scope, and minimal viewing footprint.
- **OCR/ML outputs:** carry confidence and provenance; not accurate by default.
- **Inferred/aggregated data:** shifts when inputs or algorithms change; never overwrite origin records.

### Useful provenance profile

| Attribute | Purpose |
| --- | --- |
| `source_asset_ref` | Source asset |
| `source_version` | Content version used |
| `capture_method` | User entry, API, OCR, import, manual reviewer... |
| `captured_at` | Capture timestamp |
| `effective_at` | Timestamp value takes effect in business logic |
| `verified_by` / `review_ref` | Verifying person or workflow |
| `evidence_ref` | Reference to role-restricted evidence |
| `transform_version` | Parser/model/rule generating the value |
| `confidence` | Supporting signal, not absolute truth |
| `classification` / `purpose_ref` | Protection and usage conditions |

**Do not store whole documents twice** across requests and audits to create "proof." Where sensitive old/new comparisons are needed, use a separate access-controlled, retention-bounded change store; routine audits need only **field ref, version, reason, decision, and evidence ref**.

### When two sources disagree

Do not default to `last-write-wins` for all fields. Rules may need to:

- Prefer sources verified for the specific activity.
- Prefer values by **effective time** for historical events.
- Record **conflicted/disputed** instead of auto-editing.
- Route to appropriate owners or reviewers for verification.
- Document why one source carried higher trust in that case.

For instance, delivery address at order completion and current contact address need not match; apparent conflicts may not be errors.

## 10. Choosing correction strategies by data type

### Frequently updated contact fields

Support emails or phone numbers can be updated once verified by authorized parties. However, **changing login/recovery emails** affects account security and requires dedicated workflows with stronger verification.

### Historical event fields

Transaction statuses, receipts, or finalized records may need **correction records** or adjusting events to preserve accountability. Never assume history can be overwritten just because current info differs.

### Inferred/OCR outputs

When OCR misreads characters, check:
- Exact source image/version.
- Parser/model version generating the OCR text.
- Authorized reviewer.
- Which outputs were derived from that OCR.
- Whether to edit raw OCR text, create a **reviewed transcription**, or update only the verification result.

A reviewer fixing OCR output does not mean editing the source image. A flawed source image also does not prove translations/summaries failed identically.

### Duplicate records

Merging duplicates **is not just deleting one row**. It touches ticket links, order histories, ACLs, tenants, and external IDs. Never merge two people solely on matching name/phone; evaluate identity resolution, rollback/compensation plans, and per-entity permissions.

### Fields no longer needed for purpose

Do not spend effort fixing a field the organization **no longer needs to collect/retain** when ending collection and deleting/restricting per retention is better. Corrections must never excuse holding source copies or evidence indefinitely.

## 11. YAML correction record template

The simulated template below covers a document-extraction field. IDs, sources, and states are illustrative only, not real personal data or approved records.

```yaml
correction_request:
  request_id: CORR-REQ-EXAMPLE-014
  schema_version: 1
  state: APPROVED
  submitted_at: "2026-11-30T09:00:00+07:00"
  received_at: "2026-11-30T09:00:01+07:00"

  requester:
    actor_ref: USER-EXAMPLE-004
    requester_type: authorized_case_reviewer
    verified_relationship_ref: CASE-REVIEW-ASSIGNMENT-014

  target:
    asset_id: CASE-EXAMPLE-104
    asset_type: verification_record
    field_ref: verification_status
    tenant_ref: TENANT-EXAMPLE-A
    current_revision_at_submission: 12
    classification_ref: CASE-RESTRICTED-V2

  proposed_resolution:
    action: CORRECT_VALUE
    old_value_code: PENDING_REVIEW
    new_value_code: NEEDS_FURTHER_REVIEW
    reason_code: PRIOR_VERIFICATION_RESULT_NOT_SUPPORTED
    purpose_ref: ACT-REVIEW-IDENTITY-CASE
    effective_at: "2026-11-30T09:05:00+07:00"
    evidence_ref: RESTRICTED-REVIEW-EVIDENCE-EXAMPLE-014
    raw_document_in_request: false

  verification:
    source_of_truth_ref: VERIFICATION-REVIEW-SERVICE
    source_document_version_ref: DOCUMENT-VERSION-EXAMPLE-3
    reviewer_ref: AUTHORIZED-REVIEWER-EXAMPLE-002
    review_decision: APPROVED
    policy_version: CORRECTION-POLICY-V3

  execution:
    expected_revision: 12
    result_revision: null
    applied_at: null
    source_apply_status: NOT_YET_APPLIED

  propagation:
    downstream_assets:
      - CASE-STATUS-CACHE
      - SUPPORT-SEARCH-INDEX
      - APPROVED-CASE-PARTNER
    reconciliation_state: NOT_STARTED

  audit:
    correlation_id: CORR-TRACE-EXAMPLE-014
    raw_identity_document_logged: false
    retention_policy_ref: CORRECTION-AUDIT-RETENTION
```

**Note:** `state: APPROVED` does not mean `APPLIED`; `result_revision: null` and `source_apply_status: NOT_YET_APPLIED` show the source is not yet updated. If editing verbatim sensitive info, replace `old_value_code`/`new_value_code` with **references to an authorized store**, keeping raw values out of shared queues or logs.

### Template for unresolved disputes

```yaml
correction_request:
  request_id: CORR-DISPUTED-EXAMPLE-015
  state: DISPUTED
  target:
    asset_id: CASE-EXAMPLE-105
    field_ref: external_claimed_event_time
  resolution:
    action: ANNOTATE_PENDING_EVIDENCE
    reason_code: SOURCES_DISAGREE
    source_a_ref: EVIDENCE-EXAMPLE-A
    source_b_ref: EVIDENCE-EXAMPLE-B
    original_value_preserved_only_if_required: true
    authorized_use_restrictions_ref: DISPUTED-DATA-USE-POLICY
  audit:
    raw_evidence_logged: false
```

"Disputed" neither proves the requester right nor permits deleting original events. If high-impact decisions rely on that value, consider **pausing or applying conservative rules** per policy and context.

## 12. Concurrent corrections and revision protection

Suppose two reviewers open record revision 8 simultaneously.

- Reviewer A spots a wrong source value and updates it to revision 9.
- Reviewer B still holds revision 8 on screen and submits an edit based on stale knowledge.

If the backend runs `UPDATE ... WHERE id = ?` without checking revision, B can accidentally **overwrite A's correction**.

### Compare-and-set / optimistic locking

```sql
-- Technical illustration with dummy values and standard SQL syntax.
-- Executed in a transaction; permissions checked at service/DB.
UPDATE verification_records
SET verification_status = :approved_new_status,
    revision = revision + 1,
    updated_at = :server_time
WHERE record_id = :authorized_record_id
  AND tenant_id = :authorized_tenant_id
  AND revision = :expected_revision;
```

If 0 rows update, never report success; distinguish **not found/unauthorized/conflict** per API disclosure rules and respond safely. Never silently retry high-impact corrections against a new revision bypassing review, since prior evidence and approvals may apply only to the earlier version.

### TOCTOU risk

Even if a reviewer held assignment when opening the form, **permissions, labels, or purposes may change** before applying. Recheck conditions at commit time or bind via transactions/versions. `read_masked` permission never authorizes editing raw identities or verification conclusions.

### Idempotency

Clients may time out post-commit and resend the same correction request. Bind `operation_id` or idempotency keys to **actor, asset, request/version, and payload** to return prior outcomes instead of bumping revisions repeatedly. Protect keys against cross-user/tenant reuse.

## 13. Consistency of updates and audits: transactional outbox

A workflow may update the database yet fail to publish downstream events. Logging "fixed" without tracking leaves indexes/caches/processors serving stale data.

### Reference pattern

```mermaid
sequenceDiagram
  participant R as Reviewer
  participant API as Correction API
  participant DB as Authoritative DB
  participant OB as Transactional Outbox
  participant PUB as Publisher
  participant DS as Downstream
  participant AU as Audit

  R->>API: Apply approved correction + expected revision
  API->>API: Authz, approval, evidence, policy version
  API->>DB: Begin transaction + compare-and-set
  API->>OB: Write correction event in same transaction
  DB-->>API: Commit / conflict
  API-->>R: APPLIED_TO_SOURCE / CONFLICT
  PUB->>OB: Poll pending events
  PUB->>DS: Event ID + source version + field/asset refs
  DS-->>PUB: ACK / retry / error
  PUB->>AU: Record delivery metadata and reconciliation
```

**Transactional outbox** helps keep state and outbox writes atomic, yet **does not guarantee end-to-end exactly-once delivery** downstream. Publishers can retry; consumers still need **idempotent updates, event-ID dedup, source-revision checks, and policy checks**.

### Never push raw sensitive values into broad events

A correction event typically needs only:

```json
{
  "eventId": "CORRECTION-EVENT-EXAMPLE-014",
  "eventType": "DATA_CORRECTION_APPLIED",
  "assetRef": "CASE-EXAMPLE-104",
  "fieldRef": "verification_status",
  "sourceRevision": 13,
  "classificationRef": "CASE-RESTRICTED-V2",
  "correctionRequestRef": "CORR-REQ-EXAMPLE-014",
  "occurredAt": "2026-11-30T09:15:00+07:00"
}
```

Authorized consumers can **re-fetch fields from controlled sources** using service identities and scoped actions. Never send document images, OCR text, or full before/after snapshots to every subscriber just to signal data changed.

### When downstream needs the new value

If an event contract genuinely requires a value, emit only **fields approved for that exact recipient** per label, purpose, tenant, destination, and retention. A minimal event is not automatically anonymous or safe if `assetRef` links to personal data.

## 14. Pseudocode: safe correction from request to source

The Python snippet below is **pseudocode for design discussion**, not production implementation. It illustrates checking permissions, evidence, revisions, updates, outbox, and states.

```python
def apply_correction(request_id, actor, repository, policy, approvals):
    request = repository.load_correction_request(request_id)
    if request is None:
        return {"status": "NOT_FOUND_OR_DENIED"}

    if not actor.is_authenticated:
        return {"status": "DENIED"}

    with repository.transaction() as tx:
        correction = tx.lock_correction_request(request_id)
        target = tx.load_authoritative_asset(correction.asset_id)

        if target is None:
            return {"status": "NOT_FOUND_OR_DENIED"}

        if not policy.can_correct(
            actor=actor,
            asset=target,
            field=correction.field_ref,
            purpose=correction.purpose_ref,
            action=correction.resolution_action,
        ):
            return {"status": "DENIED"}

        if not approvals.valid_for_exact_source_version(
            correction.review_ref, target.id,
            correction.field_ref, target.revision,
            correction.purpose_ref
        ):
            return {"status": "REVIEW_REQUIRED"}

        if target.revision != correction.expected_revision:
            return {"status": "CONFLICT"}

        new_value = tx.resolve_approved_value_securely(
            correction.approved_value_ref
        )

        tx.update_field_conditionally(
            asset_id=target.id,
            field_ref=correction.field_ref,
            expected_revision=target.revision,
            approved_value=new_value,
        )

        event = {
            "event_id": stable_event_id(correction.operation_id),
            "event_type": "DATA_CORRECTION_APPLIED",
            "asset_ref": target.id,
            "field_ref": correction.field_ref,
            "source_revision": target.revision + 1,
            "request_ref": correction.id,
            "policy_version": policy.version,
            "reason_code": correction.reason_code,
            "raw_value_in_event": False
        }

        tx.record_correction_applied(correction.id)
        tx.insert_outbox(event)

    return {"status": "APPLIED_TO_SOURCE"}
```

### Gaps to address in real implementations

- `field_ref` must **never** interpolate into dynamic SQL column names without allowlisting.
- `approved_value_ref` must be authorized and bound to the exact request/asset/version—never arbitrary client input.
- Handle **zero-row updates** and transaction exceptions properly; never emit `APPLIED` after rollback.
- Early returns inside transactions need clear rules for logging independent **attempted/denied/conflict audits**; rolled-back transactions cannot preserve audit rows without separate design.
- Outbox events should commit **atomically with source updates**, while recipients may still lag or fail.
- Every correction must check permissions of **requester, approver, and applier**, plus potential conflicts of interest.
- For historical/ledger data, replace `update_field_conditionally` with **correction events/compensating transactions** rather than mutating immutable records.
- Keep raw sensitive data out of exceptions, tracing, and analytics.

## 15. Correction scope: edit a field, record, or conclusion?

A "wrong email" report might target:

- **Current profile email**.
- **Ticket-specific contact email**.
- **Checkout email snapshot**.
- **Account authentication email**.
- **Email already sent to processors/partners**.
- **Copies in logs, exports, and BI**.

Do not overwrite all of them because they carry **different purposes and temporal meanings**.

### Address change example

A customer placed past orders at Address A and has now moved to B. **Current address** updates to B after verification; **delivery address on completed orders** may still accurately reflect historical event A. If an order is currently in transit, changing the destination needs a dedicated workflow impacting the carrier and fulfillment conditions.

### Effective time and recorded time

Consider tracking:

- `valid_from` / `valid_to`: when value holds in the business world.
- `recorded_at`: when the system logged or edited it.
- `source_version`: source copy used during a decision.

For example, an address took effect on Day 1 yet was entered on Day 3. Querying "address on Day 2" vs. "what the system knew on Day 2" are distinct questions. **Bitemporal data** helps in history-heavy systems, yet never justifies storing every personal before/after value forever by default.

## 16. Propagating corrections via data lineage

A wrong value rarely lives in one place. Systems hold **copies and derived assets**.

```mermaid
flowchart TD
  SRC["Authoritative source + revision"] --> COR["Applied correction + event"]
  COR --> CACHE["Cache / session / CDN"]
  COR --> API["API views / exports"]
  COR --> IDX["Search index / OCR / RAG"]
  COR --> BI["ETL / BI / materialized views"]
  COR --> EVT["Events / webhooks / DLQs"]
  COR --> PROC["Processors / recipients"]
  COR --> BK["Backups / archives / test"]
  CACHE --> VER["Reconcile version, scope, outcome"]
  API --> VER
  IDX --> VER
  BI --> VER
  EVT --> VER
  PROC --> VER
  BK --> VER
  VER --> CLOSE["Close when criteria met and log pending"]
```

### Impact matrix

| Sink | Post-correction risk | Handling direction |
| --- | --- | --- |
| **Read replicas** | Reads stale value due to replication lag | Track versions and lag; block sensitive decisions when stale |
| **Caches/sessions** | Keeps serving wrong info | Invalidate by tenant/asset/version keys; fallback TTL |
| **Search indexes** | Returns snippets or filters on old values | Reindex/remove, test search queries |
| **API responses** | DTO reads another source or stale query | Check contracts, fields, source of truth |
| **CSV/PDF exports** | Already-issued copies remain wrong | Correction notice or replacement file per feasibility and duties |
| **Events/webhooks** | Consumers hold stale state | Adjusting events per contract and idempotency |
| **ETL/data warehouse** | Raw/curated reports wrong | Scoped backfill, versioning, and impact disclosure |
| **BI aggregates** | Old counts/rates inaccurate | Recompute and document adjusted periods/snapshots |
| **OCR/AI summaries** | Conclusions built on stale sources | Re-evaluate outputs, invalidate caches, audit models/prompts |
| **RAG chunks** | Retrieval cites inaccurate data | Verify sources/ACLs, reindex or block old chunks |
| **Backups/restores** | Restores old wrong values | Replay corrections and deletions/ACLs post-restore |
| **Processors** | External parties use old data | Notify per contract, track acknowledgments and limits |
| **Test/staging** | Old datasets hold wrong or real info | Prefer synthetic; handle any copied production data |
| **Logs/audits** | Contain raw wrong values | Never silently falsify history; restrict access, handle retention per policy |

**Never treat "cache TTL expired" as proof every copy is fixed.** Recognize that users/recipients may have downloaded old values earlier, and respect technical limits on notifying or recalling per channel.

## 17. Propagating without creating a competing source of truth

### Preferred direction

The authoritative source **decides** the new version; other systems **receive notices and sync per contract**. Avoid letting each consumer invent its own "right value" and write back upstream without a reconciliation design.

Example:

```text
Source revision 21 = PENDING_REVIEW
Correction approved and applied
Source revision 22 = NEEDS_FURTHER_REVIEW

Search index 21       -> stale, reindex
Cache 21              -> invalidate
BI snapshot 21        -> recompute/annotate
Partner copy 21       -> correction notice, await acknowledgment
RAG chunk source v21  -> block/reindex before retrieval
```

A late revision 21 event **must not overwrite** revision 22. Consumers must check event ID, source revision, ordering, and permissions. Under at-least-once queues, corrections may arrive multiple times; idempotent consumers must avoid double-writing or rolling back to old values.

### Copies that cannot be edited in place

Downloaded PDFs, sent emails, or published reports often cannot be edited "in place." Options may include:

- Issuing a **revised version** with ID/version.
- Sending errata notices to identified recipients.
- Marking old versions **superseded** where still controllable.
- Restricting/managing temporary links and exports.
- Recording notified scope, unconfirmed recipients, and residual risk.

Never promise "the correction propagated everywhere" when third parties, offline copies, or backups lack confirmation.

## 18. Disputed data and handling sensitive decisions

In some workflows, **acting on uncertain data** causes greater harm than slower remediation.

For instance, if a verification status is suspected to be wrongly `VERIFIED` and downstream auto-permits data sharing or transactions based on it, the workflow must **reduce ongoing risk** during review.

Measures depending on policy and impact:

1. Flag the field/record as `DISPUTED` or `REVIEW_REQUIRED`.
2. Restrict certain actions relying on the contested value.
3. Route decisions to authorized human reviewers where needed.
4. Surface confidence/source indicators without leaking out-of-scope info.
5. Keep source values separate from opinions/correction claims rather than merging into unverified "fact."
6. Post-decision, record rationale and trigger updates/notifications/impact checks.

Never let any user disable another user's operations merely by filing an arbitrary correction request. **Temporary restrictions** must rely on risk, verification, and anti-abuse controls, not act as an unguarded admin kill switch.

## 19. Corrections and historical data: retention, provenance, audits

Correction workflows often want to keep "before and after" values to explain decisions. Yet keeping dual raw copies forever **inflates data volume** and conflicts with minimization.

### Separating three zones

1. **Current authoritative state:** value actively used in workflows.
2. **Restricted correction evidence/history:** metadata/evidence still required for audit or reconciliation under approved purpose and retention.
3. **Operational audits:** event ID, actor, asset/field ref, reason, outcome, version, timestamp—excluding sensitive payloads.

For sensitive fields, audits usually **do not need verbatim old/new values**. Reference a separately scoped, retention-bounded evidence record, or log non-sensitive status codes when sufficient. Immutable original documents may need retention for independent obligations without automatically letting support staff read them.

### When should you delete instead of fix?

If a field was collected without a remaining valid purpose or retention obligation, prioritize stopping collection and **deleting/minimizing** rather than spending effort "fixing" it only to keep storing it needlessly. For data still requiring retention, restrict access and stop sharing or out-of-purpose AI training.

### Deletion requests differ from correction requests

An individual may ask to fix wrong values, delete data, or both. Workflows must determine **applicable scope and legal conditions** per request—never assume all cases mean instant deletion or indefinite retention "for audit."

## 20. Corrections in AI, OCR, and RAG

AI pipelines can generate inaccurate facts or inferences unsupported by sources. When fixing outputs, examine **inputs, transformations, models, outputs, and stored copies**.

### Layers to examine

| Layer | Example error | Appropriate correction |
| --- | --- | --- |
| **Input/source** | Form entered wrong date | Verify and fix authoritative source |
| **OCR/transcription** | Misread character, skipped line | Check source version, produce reviewed OCR copy |
| **Extraction** | Swapped fields between two people | Fix mapping, attach provenance, controlled replay |
| **Classification** | Wrong label or category | Relabel workflow with separate approval/audit |
| **Derived status** | `verification_status` computed from bad OCR | Recompute/review per logic and permissions |
| **RAG index** | Stale chunks or missing ACLs | Reindex/remove and filter permissions pre-prompt |
| **Prompt/tool results** | Serialized raw records beyond purpose | Narrow projections, verify tool authorization |
| **Model answers** | Wrong summary or ungrounded claim | Correct retained/shared outputs, check sources |
| **Analytics/training sets** | Bad data entered eval/train sets | Review purpose, provenance, dataset fix/exclusion |

### Never promise a delete button "fixes the model"

Fixing the source and dropping a RAG chunk **does not mean** removing an influence from already-trained model weights. If data entered training/evaluation, follow dedicated processes per source, model, vendor, and commitments; never claim complete removal without verification.

### RAG content correction workflow

1. Identify `source_asset_id`, `source_version`, `chunk_id`, and index version.
2. Check corrected source and active labels/ACLs.
3. Block or mark stale chunks pre-retrieval if inaccuracies carry risk.
4. Re-chunk/re-embed or remove per policy.
5. Invalidate caches scoped by subject/tenant/purpose/source version.
6. Test reproduction queries using **synthetic data** without printing raw production profiles to logs.
7. Declare completion only after queries confirm right permissions, source, and version.

## 21. Corrections after sharing with processors or partners

Organizations may share data with OCR vendors, couriers, email providers, CRMs, BI tools, or verification partners. When source info changes, assess **whether recipients still use bad values and what duties apply**.

### Transfer correction contract

Integration contracts or procedures should specify:

- Which fields and data were sent for which purposes.
- Which recipients hold copies, logs, archives, or subprocessor copies.
- Whether **correction notices/update events** exist and how sender identity/authorization is checked.
- Where recipients apply updates, response SLAs, and retries.
- How to handle cases where recipients already acted on wrong data or produced exports.
- Access permissions/retention on **old values** in recipient histories.
- Evidence of receipt, application, rejection, failure, or inability to process.
- Limitations regarding offline copies, immutable archives, and downstream rights.

Never attach raw document photos or full before/after dumps into correction webhooks just to notify. Use **asset ref/version, field codes, and specific contracts**, letting approved recipients fetch minimal values via authorized APIs when needed.

## 22. Backups, restores, and preventing resurrection of wrong data

Backups may contain old values already corrected in production. Restoring a snapshot unreconciled can **bring back bad data**, emit stale events, and re-corrupt caches/BI/processors.

### Principled restore runbook

1. Restore into an isolated zone before opening external endpoints or outbound jobs.
2. Read **current** correction, deletion, and ACL states from accessible trusted sources.
3. Run migrations and replay/reconcile valid post-snapshot corrections.
4. Enforce event ordering; prevent stale revisions from overwriting newer corrections.
5. Reindex/invalidate caches, BI, and RAG by version.
6. Verify permissions, retention, and classification updates before reopening traffic.
7. Document anything unrecoverable/unreconciled—never claim all data is right without evidence.

Do not directly edit old backups if architecture and obligations forbid it; maintain **restricted modes, backup expiration, and restore-time reconciliation**. Correction trails must suffice to restore accurate state without dumping raw sensitive data into audits needlessly.

## 23. Auditing: proving decisions without exposing data

A correction event should clearly explain:

- Who submitted the request and what authority/relationship they held?
- Which asset, field, tenant, label, and purpose?
- Which source version and policy version?
- Who reviewed/approved and using which referenced evidence?
- Resolution type: edit, annotate, retract, delete, reject?
- Did commit succeed, and what is the resulting revision?
- Which downstream targets acked, which remain pending or failed?
- When was the request received, applied, and closed?
- Were there retries/conflicts or superseded decisions?

### Audit metadata template

```yaml
event_id: CORR-AUDIT-EXAMPLE-014
event_type: DATA_CORRECTION_APPLIED
occurred_at: "2026-11-30T09:15:00+07:00"
actor_ref: REVIEWER-EXAMPLE-002
requester_ref: USER-EXAMPLE-004

target:
  asset_ref: CASE-EXAMPLE-104
  field_ref: verification_status
  tenant_ref: TENANT-EXAMPLE-A
  classification_ref: CASE-RESTRICTED-V2

decision:
  correction_request_ref: CORR-REQ-EXAMPLE-014
  reason_code: UNSUPPORTED_PREVIOUS_STATUS
  review_ref: CASE-REVIEW-EXAMPLE-014
  policy_version: CORRECTION-POLICY-V3

execution:
  expected_revision: 12
  result_revision: 13
  outcome: APPLIED_TO_SOURCE
  propagation_state: PENDING

privacy:
  raw_identity_document_logged: false
  old_new_sensitive_values_logged: false
  evidence_retention_ref: CORRECTION-REVIEW-RETENTION
  audit_retention_ref: CORRECTION-AUDIT-RETENTION
```

**`APPLIED_TO_SOURCE` is not `PROPAGATION_VERIFIED`.** Audits require integrity protection and read restrictions; correction authors must never alter/delete audit trails to cover actions. Retained actor/asset IDs remain personal-linkable metadata requiring retention and minimization.

### Do not turn audits into a second source database

Printing raw before/after JSON, ID photos, OCR text, passwords, or access tokens into audits creates **a sensitive copy harder to delete and more broadly readable than the source**. If evidence must be kept, separate it into a policy-governed restricted evidence vault and reference it from audits.

## 24. Testing the workflow: right data, right permissions, right history

Use synthetic data and test identities/service accounts. Test cases should cover **permitted, denied, concurrent, partial-failure, and recovery** paths.

| Scenario | Expectation |
| --- | --- |
| Valid subject requests edit to authorized record contact email | Accepted, verified, checked against source; never wrongly edits login email |
| Cross-tenant user submits request for another tenant's case | `DENY`, leaks no record info |
| Client tries editing `verification_status` via mass assignment | Blocked as unauthorized action/role/field |
| Request carries unverified evidence | `NEEDS_INFORMATION` or `DISPUTED`, no overwrite |
| Low OCR confidence yet model suggests new value | Routed to risk-based review, never auto-accepted |
| Owner approves correction on source version 12 | Applies to right asset/field/version; produces revision 13 |
| Stale approval used after source reached revision 14 | `CONFLICT/REVIEW_REQUIRED`, no overwrite |
| Two reviewers edit same revision | Only CAS-matching commit succeeds; second gets conflict |
| Client times out and retries same operation ID | Idempotency: no duplicate corrections |
| DB commits yet publisher hasn't sent event | Outbox holds event; backlog/lag monitored |
| Publisher delivers duplicate event | Consumer dedups without duplicates or bad rollbacks |
| Lower-revision event arrives after higher revision | Newer state not reverted to old data |
| Search index un-reindexed | Stale results blocked for sensitive use cases per policy |
| RAG keeps returning bad chunk post-correction | Test catches it, blocks/reindexes/invalidates |
| BI report post-correction still shows old figures | Recomputed/annotated by period and provenance |
| Recipient already downloaded old CSV | Version tracked and notice/errata workflow run; no promise to recall offline files |
| Processor fails to ack correction notice | `PARTIALLY_PROPAGATED` or pending, escalated |
| Source edited yet backup holds old version | Restore test replays corrections before serving |
| Correction logs raw ID numbers | Contract logging test fails |
| System retains raw old/new forever in audits | Privacy/retention review blocks default retention |
| Two identical-name profiles proposed for merge | Do not merge on name alone; require identity evidence |
| Request to edit historically accurate event | Do not overwrite event; evaluate correction/annotation |
| Client tags `classification=PUBLIC` in correction payload | Server ignores client label; assesses label independently |
| Source-of-truth unavailable | Review/retry per policy; never pick "latest" from cache |
| Field lacks approved purpose | Consider deletion/restriction rather than fixing and keeping |
| Requester withdraws proposal post-apply | Do not erase events; use new adjusting workflow |
| Nested JSON object field edited | Only approved field changes; never accept whole object |
| Correction succeeds yet audit logs failed | Reconcile state/events, trigger consistency alert |

### Pseudocode assertion suite

```text
GIVEN correction approved on asset revision 12
WHEN apply transaction commits
THEN authoritative revision == 13
 AND allowed field matches approved decision
 AND transactional outbox contains event with revision 13
 AND no raw sensitive values appear in audit

GIVEN requester lacks relation to target asset
WHEN correction endpoint is called
THEN authoritative state is unchanged
 AND denied attempt is recorded according to policy
 AND no sensitive metadata leaks in response

GIVEN downstream index still contains source revision 12
WHEN a query requiring current verified data arrives
THEN stale content is blocked or appropriately restricted
 AND reconciliation remains pending

GIVEN backup snapshot predates revision 13
WHEN restored service is prepared for traffic
THEN correction and current access/deletion policies are reconciled
 BEFORE affected data is served
```

### Do not test via responses alone

An API returning `200 OK` proves neither DB commit accuracy, zero dropped events, updated data marts, nor restore safety. Write integration tests across repositories/queries, events/outbox, consumers, indexes, and version reconciliation.

## 25. Quality and operational metrics for corrections

| Metric | Question |
| --- | --- |
| `correction_requests_received` | How many requests by field type/source and channel? |
| `request_identity_verified_rate` | Share of requests properly authority-verified? |
| `correction_review_latency` | How long from intake to decision? |
| `correction_apply_latency` | How long from approval to source update? |
| `propagation_lag` | How fast do downstream targets adopt new revisions? |
| `pending_downstream_count` | How many targets await sync/ack? |
| `stale_values_served_after_correction` | Are bad old values still served post-edit? |
| `reopened_or_recorrected_cases` | Rate of repeated fixes on a field due to faulty origins? |
| `unauthorized_correction_attempts` | Attempts failing permission/tenant/action checks? |
| `merge_or_duplicate_errors` | Impactful false merges/duplicates detected? |
| `data_quality_rule_false_alerts` | Noisy rules wasting review effort? |
| `unverified_automatic_fixes` | Auto-edits run without policy/evidence sufficiency? |
| `raw_sensitive_value_in_audit` | Audits/logs containing disallowed payloads? |
| `correction_retention_exceptions` | Evidence/histories extended past policy? |
| `processor_correction_ack_pending` | Which recipients haven't confirmed edits? |
| `restore_reintroduced_wrong_value` | Did restores resurrect bad values? |

Every KPI needs defined **scope, data source, owner, and non-excessive measurement**. Never measure success by "more edits are better": high corrections may signal broken sources. Equally, "few correction requests" may mean users **lack error-reporting channels**.

### Prioritize by impact

Avoid a single fixed SLA for every field. A typo in a rarely used note differs vastly from a wrong verification status gating access rights. Policies must align **risk, response speed, closure criteria, and notification rules** proportionately against applicable obligations.

## 26. Governance roles and approvals

| Role | Responsibility |
| --- | --- |
| **Requester/data subject** | Report errors and affected assets, supply needed evidence where fitting |
| **Support/intake agent** | Minimal intake, guide users, route to right owner |
| **Business/data owner** | Define source-of-truth, business decisions, field scope |
| **Data steward** | Manage inventory, provenance, quality rules, lineage |
| **Privacy function when relevant** | Assess personal data requests, minimization, retention, processing conditions |
| **Security/IAM** | Authn/authz, tenants, roles, abuse prevention, logs/audits |
| **Engineering/API owner** | Implement validation, CAS, transactions/outbox, API contracts |
| **Downstream/BI owner** | Reindex/recompute/backfill/ack, verify derived copies |
| **Processor/vendor owner** | Coordinate externally, track correction notices and copies |
| **Authorized reviewer** | Approve/reject per policy, especially sensitive edits |
| **Operations/SRE** | Monitoring, retries, restore reconciliation, incident response |

**Separation of duties** must reflect risk: for edits opening permissions, altering finances, or changing verification outcomes, proposer and approver may require independence per policy. Never assume a database admin holds authority to decide business values or security conclusions merely because they hold technical write access.

### Policy change conditions

When adding new fields, models, or processors, verify **who holds authority to confirm accuracy and where corrections must propagate**. Without owners and recovery rules, never introduce sensitive fields assuming "we'll fix it via manual tickets."

## 27. Common design mistakes

1. **Fixing only the UI:** backend, exports, and search retain bad values.
2. **Fixing only the source DB:** caches, BI, AI/RAG, and processors drift out of sync.
3. **Trusting client-supplied values:** lacks permissions, evidence, and authoritative sources.
4. **Assuming valid format means factual accuracy:** schemas do not verify ownership/sources.
5. **Treating high model confidence as final proof:** bypasses provenance and review.
6. **Using one source-of-truth for all fields:** ignores context, time, and ownership.
7. **Overwriting locked historical events:** destroys accountability or breaks reconciliation.
8. **Keeping raw old/new values forever in audits:** raises privacy and retention risks.
9. **Equating approval with applied:** reporting success before commit or upon rollback.
10. **Omitting optimistic concurrency:** later edits overwrite earlier ones.
11. **Non-idempotent retries:** repeated corrections bump revisions and spam notifications.
12. **Skipping apply-time permission checks:** unassigned reviewers submit stale forms.
13. **API mass assignment:** clients edit internal fields, labels, or statuses out of authority.
14. **Failing to separate disputes from corrections:** any question triggers blind edits.
15. **Over-enriching to verify:** demanding unneeded ID photos.
16. **Treating logs as source copies:** logs carry sensitive info without proper retention fixes.
17. **Ignoring event ordering:** stale revisions arrive late and overwrite newer ones.
18. **Lacking source lineage:** unable to tell which outputs need updates.
19. **Reindexing RAG without checking ACLs:** serves accurate values to wrong people.
20. **Calling AI again to "fix" without limiting inputs:** leaks unneeded data to providers.
21. **Not notifying issued exports:** recipients keep using bad files.
22. **Assuming processor fixed data from HTTP 200:** their apps/backups may remain stale.
23. **Skipping backup restore checks:** corrections get reverted on recovery.
24. **Tracking only closed request counts:** overlooks stale values still served post-edit.
25. **Fixing data no longer needed:** misses minimization/deletion opportunity.
26. **Using one retention period for evidence and source data:** ignores distinct purposes and obligations.
27. **Merging two profiles on weak keys:** mislinks info across people/tenants.
28. **Lacking appeal/review paths on rejections:** breaks accountability.
29. **Editing directly in BI:** source continues emitting bad data.
30. **Closing when primary applies despite major downstream failures:** misstates actual completion scope.

## 28. Capstone practice exercise: correcting data from OCR to partners

A support and account-verification platform stores:

- **A — `customer_profile`:** contact email, account status, tenant.
- **B — `identity_document`:** document photos used only in specialized verification activities.
- **C — `identity_ocr_text`:** OCR output from B, potentially containing ID numbers.
- **D — `verification_status`:** reviewer-approved conclusion.
- **E — `support_ticket`:** status, assignee, and question contents.
- **F — `search_index` and `rag_chunks`:** extracted from E/C, holding old source chunks.
- **G — `analytics_report`:** weekly verified case counts derived from D.
- **H — `partner_webhook`:** pushes D status to approved partners.
- **I — `debug_log`, `backup`, `test_dataset`, and `OCR processor`:** may hold copies.
- **J — `correction_audit`:** records requests, reviews, outcomes, and downstream statuses.

A customer reports the contact email in A is no longer right. Simultaneously, a reviewer spots a typo in C that flipped D from `PENDING_REVIEW` to `VERIFIED`. H already received `VERIFIED`; F retains old C; G already computed metrics; and I holds old source copies.

### Requirements

1. List **two separate correction workflows** for contact email and verification conclusion; explain authority and evidence differences.
2. Identify source of truth for A, B, C, D; which values are **historical events** vs. current state?
3. Design minimal intake with ID, actor, tenant, asset/field, source revision, reason, and evidence ref without storing raw ID docs.
4. Describe when correction should **UPDATE a field** vs. **annotate/retract/compensating event**.
5. Propose `DISPUTED` states or usage limits on D when conclusions risk harm during review.
6. Write an update using `expected_revision` and explain conflict, idempotent retry, and outbox handling.
7. Build a downstream impact table for E, F, G, H, I, J; specify ack/reindex/recompute and deletion constraints.
8. Propose handling for already-issued G reports and wrong H partner states without promising recall of all downloaded copies.
9. Design audit events without logging raw B/C, defining evidence retention and deletion timing.
10. Write three positive tests, six negative tests, one event-ordering test, and one pre-correction backup restore test.

### Solution hints

| Asset | Appropriate handling | Permissions and limits |
| --- | --- | --- |
| **A — Email** | Verify subject/representative and edit contact field in proper workflow | Does not automatically change login/recovery email |
| **B — Source photo** | Do not alter merely because OCR erred | Keep/delete per verification purpose, retention, label, and permissions |
| **C — OCR** | Create reviewed transcription or correction tagged with source version | Keep raw OCR out of shared logs/events |
| **D — Conclusion** | Reviewer verifies, retracts/amends status if wrong | Support agents cannot edit; restrict usage while DISPUTED |
| **E — Ticket** | Refresh projection or record fitting correction notice | Proper tenant, assignment, and need-to-know |
| **F — Search/RAG** | Block/reindex stale chunks, invalidate caches | Check source version, classification, ACLs pre-prompt |
| **G — BI** | Recompute affected period, record provenance/output version | Never expose small groups or raw records publicly |
| **H — Partner** | Minimal contract correction event, track acks | Never send B/C images; never claim all copies deleted unverified |
| **I — Copies** | Inventory retention, processor, test/backups; reconcile post-restore | Do not delete obligated records, yet never widen out-of-purpose access |
| **J — Audit** | Actor/asset/version/reason/outcome/ack status | Store no full raw old/new, B/C, or tokens |

**Three positive tests:** authorized user fixes right contact email; reviewer approves D edit and transaction creates revision/event; BI/RAG adopt right version post-correction.

**Six negative tests:** cross-tenant request; support edits D; model auto-writes D unreviewed; stale-revision request; old event arrives after new event; audit holds B photo/C OCR; raw log persists at processor. **Ordering test:** revision 13 arriving before revision 12 is not rolled back. **Restore test:** snapshot with old status must replay corrections and access/deletion policies before serving.

### Self-check questions

- Does passing regex validation prove real-world truth?
- Does `APPROVED` prove the database was updated?
- Does bad OCR make the source image wrong?
- Must a new current email overwrite emails on all past transactions?
- Can BI dashboards be patched directly without fixing sources?
- Does `DATA_CORRECTION_APPLIED` prove every processor updated all copies?
- Does correction justify retaining old values and all evidence forever?
- When the source changed yet RAG chunks are stale, may the model read stale chunks if instructed "don't answer wrongly"?

All eight answers are **no**. Inspect **sources, permissions, evidence, time bounds, execution decisions, and downstream state**.

## Takeaways

**A correction workflow is a verifiable chain from detecting discrepancies to correcting/annotating data and confirming consuming locations updated properly.** Good design checks not just whether new fields match formats, but verifies **source of truth, provenance, requester, authority, evidence, asset version, and effective time**. Execution needs **CAS/transactions, idempotency, outbox, and audit metadata**; propagation tracks **caches, indexes, BI, events, processors, backups, tests, and AI/RAG**. Some values must be corrected, some annotated or retracted; data lacking remaining purpose may need minimization or deletion. In every case, **never create superfluous raw copies, never conceal needed history, and never declare completion beyond verified scope**.
