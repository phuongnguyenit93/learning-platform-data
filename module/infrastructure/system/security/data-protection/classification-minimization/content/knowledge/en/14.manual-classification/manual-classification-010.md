# Auditing label operations

## Learning objectives

After this lesson, learners can:

- Explain what **auditing label operations** is, why manually applying, modifying, upgrading, downgrading, or removing labels requires a verifiable history, and distinguish an **audit trail** from current labels, technical logs, or file-versioning systems.
- Identify the full set of events to record: label proposals, approvals, rejections, applications, scope changes, overrides of automated suggestions, bulk updates, application failures, and incident remediation changes.
- Design event schemas containing **actor, asset/field, old–new label, rationale, purpose, policy, permissions, approval, timestamp, outcome, and correlation ID** without copying sensitive content into audits.
- Build workflows enforcing **separation between proposer and approver**, optimistic concurrency checks, consistent event recording, and detection of anomalous downgrade behavior.
- Apply data lineage to examine how one label change affects **APIs, exports, logs, backups, test data, processors, and AI/RAG**.
- Establish access, retention, immutability/tamper-evidence, monitoring, and testing policies for audit trails while recognizing the limits of each measure.
- Design workflows for handling mislabeling or unauthorized label changes within data governance and privacy frameworks.

This lesson belongs to the **Manual classification** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module. In this module, organizations inventory and classify data to limit processing purpose and sharing scope, and apply masking, minimization, retention, deletion, and copy protection. **Auditing label operations** is the accountability layer for human decisions throughout that entire process.

## 1. What is auditing label operations?

A **label** describes governance attributes of data—for example, confidentiality tiers `PUBLIC`, `INTERNAL`, `CONFIDENTIAL`, `RESTRICTED` under **a hypothetical organizational classification policy**. In manual governance, data owners or authorized personnel can apply, confirm, fix, or propose downgrading/upgrading labels after examining content and purpose.

**Auditing label operations** is a controlled sequence of records showing **which action occurred on a label, who performed it, when, on what scope, under which rationale and permissions, and with what outcome**—sufficient to review accountability, detect unauthorized label changes, and identify affected systems.

For example, a support report holding customer info is labeled `CONFIDENTIAL`. An employee wants to downgrade it to `INTERNAL` to place it on a broader dashboard. The audit must show who proposed it, what content changed, evidence of redaction/aggregation, who approved it, which label was actually applied, and which exports were affected. Without history, auditors see only `INTERNAL` and struggle to know whether the downgrade was valid.

**Key point:** auditing does not automatically make a decision right. It provides **traceability, reconciliation, and verifiability** of decisions; runtime permission enforcement, purpose controls, and data reduction still require independent implementation.

### Distinguishing four types of information

| Information | Core question | Example |
| --- | --- | --- |
| **Current classification state** | What is the asset's current label? | `RESTRICTED`, policy version 4 |
| **Label-change audit trail** | When, why, and by whom was the label proposed/approved/changed? | `CONFIDENTIAL → RESTRICTED` via review |
| **Access audit log** | Who read, exported, edited, or deleted data? | Export API blocked for lacking permission |
| **Content/data version history** | How did the data content change? | PDF redacted in version 3 |

These four sources are related yet non-equivalent. An access audit record does not replace a downgrade approval decision; a commit history does not prove the modifier held policy authority. Link them via **asset ID, version, policy version, request ID, and correlation ID** without copying raw data between locations.

## 2. Why do manual label changes need auditing?

Labels commonly participate in multiple decisions:

- **Access control:** who may view originals, masked views, edit, or export.
- **Data minimization:** whether APIs and jobs must omit fields or build redacted copies before sharing.
- **Data sharing:** which recipients, compartments, tenants, or processors/subprocessors may access.
- **Purpose limitation:** whether data may be used in a specific processing activity.
- **Derived data:** whether OCR text, summaries, search indexes, and embeddings must retain corresponding labels/protection.
- **Data lifecycle:** rules for retention, deletion, managing copies, audits, and backups under relevant policies.

When a label is downgraded wrongly, read permissions or export paths can unintentionally widen. When a label is upgraded yet downstream fails to update, copies can remain exposed. When an asset loses its label, systems may enter a state lacking enough metadata to decide permissions.

Audits must help answer:

1. Who took accountability for the change?
2. Was the action merely requested or actually executed? Do they differ?
3. Which data copy and **scope** were affected?
4. Which policy was in effect at that time?
5. Is there evidence that the upgrade/downgrade was reviewed with proper authority?
6. Have downstream systems received and enforced the change?
7. Did any access/sharing occur in the window between change and sync?
8. Does the decision remain valid after schema, source, purpose, or recipient changes?

Never store only `last_modified_by`. That field is overwritten on every edit and cannot reconstruct the full decision chain.

## 3. Which operations must be audited?

Every operation altering **security-relevant state** should be considered for recording. Not every form open, hover, or label view is a label-change event; sensitive viewing operations may belong to a separate **access audit**.

| Event | When emitted | What to store |
| --- | --- | --- |
| `LABEL_PROPOSED` | User proposes applying/changing label | Intended label, prior label, rationale, proposer, asset version |
| `LABEL_ASSIGNED` | Initial labeling succeeds | Label, scope, rule/policy, actor, outcome |
| `LABEL_CONFIRMED` | Reviewer confirms applied label | Decision, approver, evidence, version |
| `LABEL_UPGRADE_REQUESTED` | Request to raise protection tier | Old/new label, cause such as sensitive data found |
| `LABEL_DOWNGRADE_REQUESTED` | Request to lower protection tier | Sharing purpose, sensitivity-reduction evidence, accountable person |
| `LABEL_CHANGE_APPROVED` | Authorized party consents | Approving person/role, scope, and conditions |
| `LABEL_CHANGE_REJECTED` | Request denied | Denial reason or decision code; do not copy sensitive content |
| `LABEL_CHANGE_APPLIED` | Label in authoritative source changed | New revision, before/after label, transaction/correlation ID |
| `LABEL_CHANGE_FAILED` | Application failed | Safe technical cause; whether state changed or not |
| `LABEL_SCOPE_CHANGED` | File label changed to field/record or compartment changed | Object and granularity, old/new scope |
| `LABEL_OVERRIDE_REQUESTED` | Human wants to fix classifier suggestion | Machine suggestion, override rationale, evidence |
| `LABEL_OVERRIDE_APPLIED` | Override approved and applied | Decision and originating rule/model version |
| `LABEL_BULK_CHANGE_REQUESTED` | Request for bulk modification | Query/snapshot scope, expected asset count, owner |
| `LABEL_BULK_CHANGE_COMPLETED` | Bulk job finishes | Success/failure counts, batch ID, per-item links |
| `LABEL_RESTORED` | Restore right classification after drift | Cause, revision/approval basis |
| `LABEL_RETIRED` | Decommission label per policy | Reason, asset lifecycle, replacement protection measures |

Event names are merely a **governance vocabulary template**. Systems may use other names yet must distinguish **proposal**, **decision**, **execution**, and **outcome**, avoiding an unexplainable generic `UPDATED` event.

**Denied operations** (e.g., an unauthorized user trying to downgrade `RESTRICTED`) should also have protected security-decision or attempted-change audit records. Clearly mark `DENIED`/`FAILED` rather than making it look as if the label changed.

## 4. Minimum contents of an audit event

A good event must suffice to **explain and verify**, without re-storing file contents or sensitive field values.

| Group | Suggested fields | Purpose |
| --- | --- | --- |
| Event | `event_id`, `event_type`, `schema_version` | Unique identification, consistent interpretation |
| Time | `occurred_at`, `recorded_at` | Distinguish action time from log ingestion time |
| Actor | `actor_id`, `actor_role`, `actor_type`, `delegation_ref` | Know which actor/service context acted |
| Object | `asset_id`, `asset_type`, `resource_path_ref` | Point to asset without storing payload |
| Scope | `field_ref`, `record_scope_ref`, `tenant_id`, `compartments` | Know if relabeling whole table, one field, or one record |
| Change | `old_label`, `new_label`, `label_scheme_version` | Trace label values and effective definitions |
| Version | `expected_revision`, `result_revision` | Prevent overwriting concurrent changes |
| Conditions | `activity_id`, `purpose_ref`, `reason_code` | Explain why processed and which purpose served |
| Approval | `review_id`, `approver_id`, `approval_state`, `conditions_ref` | Prove valid decision path |
| Control | `policy_decision`, `policy_version`, `authz_scope_ref` | Trace authorization evaluation result |
| Outcome | `outcome`, `error_code`, `applied_at` | Distinguish completion, denial, failure |
| Correlation | `request_id`, `correlation_id`, `batch_id` | Connect UI/API/jobs to events, downstream, and logs |
| Evidence | `evidence_ref`, `previous_event_ref`, `integrity_ref` | Link reviews, tamper-evidence by design |
| Operations | `producer_service`, `environment`, `origin` | Know where and which region emitted the event |

**Do not log:** real ID numbers, record contents, scan images, passwords, access tokens, raw prompts/responses, or full document text into audits merely to prove a label changed. IDs, field paths, or reason codes themselves can relate to individuals; protect and minimize detail per purpose.

### Two timestamps that must be distinguished

- `occurred_at`: time the application determined the operation occurred or decision was made.
- `recorded_at`: time the audit system received/durably wrote the event.

Skew can occur due to networks, queues, retries, or clock drift. Never rely solely on timestamps to infer absolute ordering; require **revision, event ID, sequence/transaction ID**, and clock-sync rules. For changes from offline systems, proposal, approval, and application timestamps may all be needed.

## 5. Before–after labels must capture full scope

Illustrative confidentiality scale:

```text
PUBLIC < INTERNAL < CONFIDENTIAL < RESTRICTED
```

Ordering helps spot **confidentiality tier increases/decreases** within one hierarchy, yet governance labels can be multi-dimensional. `(CONFIDENTIAL, {PROJECT-ALPHA})` and `(CONFIDENTIAL, {PROJECT-BETA})` are not equivalent in sharing scope; switching Alpha to Beta is a potential permission change even if `level` stays constant.

Thus, events may need to record:

- `old_level` and `new_level` under the **same classification scheme/version**.
- `old_compartments` and `new_compartments`.
- `old_tenant_scope` and `new_tenant_scope` if a valid asset transfer occurred.
- `field_scope` or `record_scope` when granularity changes.
- `old_review_status` and `new_review_status` on the separate governance-state axis.
- `policy_version` and `reason` when label scales or code meanings change.

**Never log "upgrade" solely because rank increased while ignoring that a compartment was removed.** A change that raises level yet broadens recipients can still be a sensitive change needing review.

### Labels do not replace permissions or retention

Labels `PUBLIC`/`RESTRICTED` describe protection levels per illustrative policy. **Purpose, tenant, access entitlement, retention, and business criticality** are independent dimensions. High-clearance staff still need assigned duty; downgraded files do not auto-permit marketing or AI training; changing labels does not auto-extend or shorten retention.

## 6. Review and approval cycle for manual changes

A safe workflow separates **proposing** from **applying**. Depending on risk, proposers may need independent approval, especially for downgrades, widening sharing scope, changing tenants/compartments, or overriding automated detector alerts.

```mermaid
flowchart TD
  A["User proposes applying/changing label"] --> B["Verify actor, permissions, purpose, asset version"]
  B --> C{"Proposal has sufficient info?"}
  C -- "No" --> D["NEEDS_INFORMATION / audit info request"]
  D --> B
  C -- "Yes" --> E["Assess level, scope change, and consequences"]
  E --> F{"Independent approval needed?"}
  F -- "Yes" --> G["Owner / privacy / security review"]
  F -- "No per policy" --> H["Check policy and conditions"]
  G --> H
  H --> I{"Consented?"}
  I -- "No" --> J["REJECTED / DENIED; log outcome"]
  I -- "Yes" --> K["Apply label at current revision"]
  K --> L{"Transaction succeeded?"}
  L -- "No" --> M["FAILED / CONFLICT; keep old label"]
  M --> E
  L -- "Yes" --> N["APPLIED + consistent event"]
  N --> O["Notify lineage/downstream, verify"]
  O --> P["Monitor audit, conditions, retention, and re-review"]
```

### Separation of duties

For instance, an employee needing a report for a partner presentation should request creating a **redacted or aggregated copy**, rather than flipping the source label from `RESTRICTED` to `PUBLIC`. The proposer describes purpose, the data owner confirms content, privacy/security assess conditions where relevant, and an authorized person approves the decision on the **specific output copy**.

Avoid mandating "two approvers for every action" if the organization uses risk-based design; yet **sensitive downgrades and permission exceptions** need clear approval paths, evidence, and conflict-of-interest controls. Technical admin roles must not by default self-approve downgrades.

### Review status vs. application status

| Status | Meaning | Consequence |
| --- | --- | --- |
| `DRAFT` | Newly created request | Current label unchanged |
| `SUBMITTED` | Sent for evaluation | Must store actor and proposed scope |
| `NEEDS_INFORMATION` | Missing evidence | Do not widen permissions by assumption |
| `UNDER_REVIEW` | Reviewer inspecting | Restricted per active label/policy |
| `APPROVED` | Change permitted within scope | **Does not mean** label write succeeded |
| `REJECTED` | Request denied | Proposed label not applied |
| `APPLIED` | Authoritative source state updated | Record result revision and downstream status |
| `FAILED` / `CONFLICT` | Unable to apply at exact version | Keep actual state; retry with review if needed |
| `SUPERSEDED` | Old request/approval replaced | Do not apply obsolete decision |

Avoid **equating `APPROVED` with `APPLIED`**, and avoid displaying "all synced" when only the data catalog label updated.

## 7. Example audit event record in YAML

The example below is **synthetic data** for design illustration. There are no real ID numbers, tokens, profile photos, or personal info; IDs, roles, and policies do not represent a specific product or regulation.

```yaml
event_id: EVT-LABEL-CHANGE-EXAMPLE-001
event_type: LABEL_CHANGE_APPLIED
schema_version: 1
occurred_at: "2026-11-30T10:15:42+07:00"
recorded_at: "2026-11-30T10:15:43+07:00"

actor:
  actor_ref: USER-EXAMPLE-REVIEWER-04
  actor_type: human
  role_at_time: authorized-data-steward
  acting_on_behalf_of: null

target:
  asset_id: ASSET-SUPPORT-REPORT-001
  asset_type: exported_report
  field_scope: "all"
  tenant_id: TENANT-EXAMPLE-A
  source_version: 7

change:
  old:
    confidentiality_level: RESTRICTED
    compartments: [CUSTOMER-SUPPORT]
    review_status: APPROVED
  new:
    confidentiality_level: CONFIDENTIAL
    compartments: [CUSTOMER-SUPPORT]
    review_status: APPROVED
  classification_scheme_version: "CLASSIFICATION-V2"
  expected_revision: 11
  result_revision: 12

decision:
  processing_activity_id: ACT-SUPPORT-WEEKLY-REPORT
  purpose_ref: "approved-internal-summary"
  reason_code: VERIFIED_REDACTION_AND_AGGREGATION
  review_id: REVIEW-EXAMPLE-2026-014
  approval_state: APPROVED
  approver_ref: USER-EXAMPLE-APPROVER-02
  evidence_ref: EVIDENCE-REDACTION-TEST-2026-014
  policy_version: "LABEL-CHANGE-POLICY-V4"
  policy_decision: ALLOW

execution:
  outcome: APPLIED
  request_id: REQ-EXAMPLE-778
  correlation_id: CORR-EXAMPLE-778
  producer_service: classification-service
  environment: production
  downstream_reconciliation: PENDING

integrity:
  previous_event_ref: EVT-LABEL-CHANGE-EXAMPLE-000
  integrity_evidence_ref: AUDIT-STORE-RECORD-EXAMPLE-01

privacy:
  raw_data_payload_in_audit: false
  retention_policy_ref: AUDIT-RECORD-RETENTION
```

**Important:** `approval_state: APPROVED` in the sample record is illustrative only; it must link to a real, verified review and evidence. `downstream_reconciliation: PENDING` means **not all derived copies are confirmed updated**. Once an audit event is written, never assume logs are tamper-proof merely because an `integrity_evidence_ref` field exists.

### Rejected request record

```yaml
event_id: EVT-LABEL-CHANGE-DENIED-EXAMPLE
event_type: LABEL_DOWNGRADE_REQUESTED
target:
  asset_id: ASSET-IDENTITY-DOCUMENT-EXAMPLE
  field_scope: "all"
change:
  old_level: RESTRICTED
  requested_level: PUBLIC
decision:
  outcome: DENIED
  reason_code: MISSING_AUTHORIZATION_AND_PURPOSE_REVIEW
  policy_version: "LABEL-CHANGE-POLICY-V4"
  review_id: null
execution:
  label_state_changed: false
privacy:
  raw_data_payload_in_audit: false
```

Denied events also require **actor and timestamp in real deployments**; this trimmed sample illustrates only representing the `DENIED` outcome. A denial event is not a new asset state. The real label remains `RESTRICTED`.

## 8. Audit trails must stay compatible with versioned data and policies

An event cannot be fully interpreted without knowing the label definition at the time it occurred. For instance, last year's scale had `SENSITIVE`, while this year split it into `CONFIDENTIAL` and `RESTRICTED`. Reading old events cannot blindly apply today's meanings to old codes.

Store or reference:

- `classification_scheme_id` and `scheme_version` when labels belong to a hierarchy.
- `policy_version` governing who can apply, edit, downgrade/upgrade.
- `resource_version` or revision of asset/metadata before and after application.
- `schema_version` of the audit event itself so readers parse old data accurately.
- `transform_version` if new labels rest on OCR, redaction, model output, or aggregation.
- `evidence_version` and scope of the approved review.
- `downstream_status` when distinguishing "catalog updated" from "all enforcement points synced."

Never interpret historical events using only a single current policy. During taxonomy migrations, record a **separate event** explaining why old labels mapped to new ones. Even if a change merely renames display codes without changing permissions, ensure history remains accurately readable.

## 9. Designing durable and consistent recording

Label audits must not rely on `logger.info("label changed")` and hope every record reaches storage. Failures can happen between updating the label and emitting the event, or when request retries create confusing duplicate records.

### Foundational design pattern

```mermaid
sequenceDiagram
  participant U as Operator
  participant API as Classification API
  participant DB as Metadata DB
  participant O as Outbox
  participant W as Event Publisher
  participant AU as Audit Store
  participant DS as Downstream

  U->>API: Propose label change + expected revision
  API->>API: Authn/authz, purpose, approval, policy check
  API->>DB: Transaction: check revision + update label
  API->>O: Write event to outbox in same transaction
  DB-->>API: Commit success or conflict
  API-->>U: Applied / conflict / denied
  W->>O: Read unpublished events
  W->>AU: Send event with event_id
  AU-->>W: Confirm durable receipt
  W->>DS: Notify new label version
  DS-->>W: Processing status
```

The diagram depicts only the **transactional outbox concept**: saving metadata changes and pending events within one transaction at the same transactional boundary. An outbox reduces the risk of "label updated successfully yet no trace left to emit," though it does not guarantee exactly-once delivery at the receiver. Publishers may retry, so the Audit Store and downstream must **deduplicate by event ID** and implement idempotent handling.

If Metadata DB and Audit Store sit in independent systems, **never assume cross-system atomicity**. Design protocols, reconciliation, and monitoring for "metadata changed yet audit not received," alongside risk-based fail-safe conditions.

### When is synchronous audit recording required?

For high-risk actions such as **downgrading a label that opens sharing permissions**, an organization may require **no change takes effect without durable audit evidence** per system design. Implementation depends on architecture, audit store availability, and transactional capabilities. For other actions, an outbox and delivery verification within defined operational SLAs may suffice.

Do not merely write "DB commit succeeded" and tell users "all systems synced." Expose `APPLIED_TO_SOURCE`, `AUDIT_DELIVERY_PENDING`, or `DOWNSTREAM_PENDING` where appropriate so risk can be evaluated.

## 10. Concurrency, retries, and bulk updates

### Optimistic concurrency

Suppose two reviewers open the same asset at revision 12. Reviewer A upgrades the label upon spotting sensitive info; reviewer B on a stale screen proposes a downgrade. Unconditional updates allow B's request to **overwrite A's change** silently.

Illustrative solution:

- Each asset carries `classification_revision`.
- Clients send `expected_revision` from the inspected snapshot.
- Server compares current revision and applies **compare-and-set** inside a transaction.
- On mismatch, return `CONFLICT` and require reloading state and revisiting decision/approval.
- Audit records the conflicting request and that state **remained unchanged**.

Never auto-retry a **downgrade action** against a new revision without rechecking authority, purpose, and conditions, since the approval may apply only to the old state.

### Idempotency and duplicate submissions

If a connection times out after server commit, clients may retry the exact request. Use a server-verified `operation_id`/idempotency key checked against actor, asset, target, and payload to return the prior result instead of creating another mutation. The Audit Store should also use a stable `event_id` to prevent duplicate records from queues.

### Bulk updates

A "relabel 10,000 assets" button requires:

1. Approved object-scope snapshot or query.
2. Expected record count, old and new labels/compartments/purposes.
3. Approval matching **each asset group's risk**, never bypassing review via bulk actions.
4. Batch ID, operator, policy version, and rationale.
5. Batch-level event **plus** ability to query per-asset outcomes.
6. Report of successes, failures, conflicts, skipped objects, and downstream pending.
7. Mechanism to pause, inspect, or remediate when wrong scope is detected.

Writing just "bulk changed 10,000 labels" cannot pinpoint which exact assets changed. Avoid stuffing raw personal identifiers into one giant audit event; store references to protected asset ID sets and access-controlled batch logs.

## 11. Pseudocode for audited, permission-checked labeling

The following **Python pseudocode** illustrates principles. There is no real database or IAM system, and it must not be treated as production code.

```python
def apply_label_change(actor, request, repo, policy, approvals, audit_outbox):
    """Apply one authorized change and record a durable outbox event."""
    if not actor.is_authenticated:
        return {"status": "DENIED"}

    with repo.transaction() as tx:
        asset = tx.get_asset_for_update(request.asset_id)

        if asset is None:
            return {"status": "NOT_FOUND"}

        if asset.revision != request.expected_revision:
            # Record attempted/conflict event via controlled channel if policy requires.
            return {"status": "CONFLICT", "current_revision": asset.revision}

        if not policy.can_propose_and_apply(
            actor=actor,
            asset=asset,
            action="change_label",
            requested_label=request.new_label,
            purpose=request.purpose,
            destination=request.destination,
        ):
            return {"status": "DENIED"}

        if not approvals.is_valid_for_exact_change(
            review_id=request.review_id,
            actor=actor,
            asset=asset,
            from_label=asset.label,
            to_label=request.new_label,
            purpose=request.purpose,
            policy_version=policy.version,
        ):
            return {"status": "REVIEW_REQUIRED"}

        old = asset.label
        asset.label = request.new_label
        asset.revision += 1

        event = {
            "event_id": ids.stable_event_id(request.operation_id),
            "event_type": "LABEL_CHANGE_APPLIED",
            "asset_id": asset.id,
            "old_label": old,
            "new_label": asset.label,
            "old_revision": request.expected_revision,
            "new_revision": asset.revision,
            "actor_ref": actor.audit_ref,
            "reason_code": request.reason_code,
            "review_ref": request.review_id,
            "policy_version": policy.version,
            "operation_id": request.operation_id,
            "outcome": "APPLIED",
            # Never embed file/data payloads or tokens inside events.
        }

        tx.update(asset)
        tx.insert_outbox(event)

    return {"status": "APPLIED", "revision": asset.revision}
```

### Additional implementation limits and requirements

- Authorization and approval checks must verify **role, asset, action, tenant, compartment, purpose, scope, expiration, and conflicts of interest**, not just role names.
- Trails for `DENIED`, `CONFLICT`, or failures must be designed to record separately when the label-change transaction rolls back. Never emit an event from a rolled-back transaction claiming a change succeeded.
- `ids.stable_event_id` must derive from an authenticated operation ID, preventing clients from hijacking keys to spoof another's task.
- A transactional outbox does not itself prove the Audit Store received it; monitoring and reconciliation of publishing are needed.
- Normalize `old/new label` against classification scheme/version; invalid labels must be rejected.
- When **asset content changes simultaneously**, decide whether approval scope binds to content version/hash to avoid approving a redacted copy yet applying it to a different new file.
- Emergency channels (*break-glass*), if any, need separate conditions, full logging, deadlines, and post-event review—never an audit-bypass path.

## 12. Protecting audit trail integrity

Audits are critical operational evidence and can hold metadata about sensitive people or workflows. Protect **confidentiality, integrity, and availability** of the audit store itself.

| Goal | Reference measure | Limits to understand |
| --- | --- | --- |
| **Restrict edits/deletes** | Application-tier append-only, separate write rights, WORM/immutability where appropriate | Does not prevent all tampering by infrastructure-privileged admins or prior to storage |
| **Detect tampering** | Hash chains, signatures/MACs, snapshot reconciliation, off-trust-zone evidence | Hashes matter only when anchors/keys and event continuity are protected |
| **Access control** | Least privilege; separate label editors from audit admins | Config admins may need ops rights without reading sensitive payloads |
| **Encryption** | Protect at rest/in transit, key governance, proper rotation | Encryption does not prove who edited logs or event completeness |
| **Time sync** | Clock sync, sequence/revision/event timestamps | Still must handle clock skew, retries, and out-of-order arrivals |
| **Collection reliability** | Transactional outbox, queue durability, idempotency, reconciliation | Queues can lag or fail; monitor delivery lag and missing events |
| **External evidence** | Periodic integrity check records, independent authorization | Never claim "tamper-proof" without verifying the trust model |
| **Recovery** | Controlled backups, restore tests, verify chain/event counts | Restoring audit store must preserve newer events and avoid opening edit doors |

### Illustrative hash chain

One way to support **tamper-evidence** is linking events sequentially within a stream:

```text
event_hash_i = HASH(
    canonical(event_id, asset_id, old, new, actor_ref,
              policy_version, outcome, sequence_i)
    + previous_event_hash
)

event_1 --> event_2 --> event_3 --> ...
```

If an older event is altered while the hash chain is properly stored and verified, tampering can be detected. However, an attacker able to alter the entire chain and **anchor** can recompute hashes; thus consider **HMAC keys/signatures, independent anchors, key governance, and missing-event monitoring**. A hash chain **does not guarantee completeness** if an event was never written or was dropped before reaching the store.

Do not put raw secrets or personal data into canonical payloads just to hash them. Audits can use controlled metadata; if document content proof is needed, store policy-compliant references/digests while guarding against fingerprint inference.

## 13. Audit privacy: store enough, never excessive

Audits exist to govern data, yet are themselves **data needing governance**. They can hold actor IDs, IPs, decision histories, asset IDs, field names, and links to personal records; in some contexts, those fields can relate to individuals, work behavior, or customer data.

Minimization principles:

- Record **controlled IDs** instead of full names, emails, or direct identifiers when sufficient.
- Store only `reason_code` and links to access-controlled review records; never copy photos, PDFs, OCR, raw prompts, or full conversations.
- Record old/new **labels**, not old/new **field values**.
- For assets with sensitive filenames (e.g., containing names), use `asset_id` instead of raw paths where possible.
- Limit `IP address` or device details when unnecessary for accountability and investigation.
- Separate **audit evidence** from real data content; link via access-restricted references.
- Define retention, deletion conditions, or access limits for audits per applicable policies/obligations; never keep forever because "used as evidence."
- Restrict exporting audits to monitoring or analytics tools; assess vendors/processors when applicable.

### Audit retention differs from source retention

Audits may need retention to explain decisions over a defined period, yet **never infer directly** from the asset's `RESTRICTED` label, nor auto-delete simultaneously with the source file. Rely on purpose and applicable obligations, determining what granularity must remain, which fields can be reduced or anonymized, who may view, and when processing ends.

Upon deletion requests or data-subject rights changes, assess the **relationship among audits, source data, proof obligations, and individual rights** under applicable rules. Neither arbitrarily alter/erase history to look clean, nor use "audit" as an excuse to keep unnecessary personal info.

## 14. From label changes to lineage and derived copies

One manual label change on a source file can affect assets generated from it:

```mermaid
flowchart LR
  SRC["Source file/asset"] --> LABEL["Audited label change"]
  LABEL --> CATALOG["Catalog: new revision"]
  CATALOG --> MAP["Data lineage / impact graph"]
  MAP --> OCR["OCR text / preview"]
  MAP --> SEARCH["Chunks, embeddings, search index"]
  MAP --> REPORT["Reports / BI / exports"]
  MAP --> CACHE["Cache, summaries, AI output"]
  MAP --> COPIES["Logs, backups, processor copies"]
  OCR --> CHECK["Reassess labels, permissions, and purpose"]
  SEARCH --> CHECK
  REPORT --> CHECK
  CACHE --> CHECK
  COPIES --> CHECK
  CHECK --> STATUS["Record sync status and evidence"]
```

**Never assume changing a source label means all derivatives immediately use the right new label.** Determine:

- Which derivatives retain raw sensitive content (OCR, translations, scans, chunks).
- Which derivatives have **separate purposes and assessments** (e.g., approved aggregate reports).
- Where snapshots or old outputs reside (BI exports, signed URLs, caches, backups, vendors).
- Who is responsible for updating ACLs/labels when sources are upgraded, downgraded, revoked, or deleted.
- What wait window is acceptable and which actions must be blocked while downstream is pending.
- Which events prove each system handled or failed applying the new policy.

A `LABEL_CHANGE_APPLIED` event may spawn `PROPAGATION_REQUESTED` tasks downstream. When each system confirms, store `PROPAGATION_ACKNOWLEDGED` or equivalent status; on failure or timeout, alert and apply suitable restrictions. **Never turn the main audit into a dumping ground for full job payloads.**

### When a source is downgraded

Never auto-downgrade all derivatives. A redacted report may be less sensitive while OCR text still holds source data; conversely, a JOIN or AI inference can produce a more sensitive output. Label decisions on each output must evaluate content, purpose, tenant, and re-identifiability, with separate history.

## 15. Connecting audits to policy engines and egress points

Label audits gain operational meaning only when **policy enforcement** genuinely references new labels at sensitive points.

| Enforcement point | Risk when using stale label | Controls to assess |
| --- | --- | --- |
| API/GraphQL | Returns `RESTRICTED` field under `INTERNAL` policy | Fetch authoritative metadata; verify field/resource/action |
| Object download | Signed URL stays valid after upgrade | Risk-based short TTL; revocation/reauthorization where feasible |
| CSV/PDF export | Released export has overly broad scope | Record output asset/version and recipients; check redaction |
| Event/webhook | Consumer receives newly sensitive field | Contract/field allowlists and destination policy |
| Data warehouse | Curated tables/indexes use stale labels | Lineage, reclassification, and BI permissions |
| Log/monitoring | Debug logs raw data under new label | Source sanitizers; inspect collectors |
| Backup/restore | Snapshot restores old labels/ACLs | Reconcile current decisions before serving |
| Test/staging | Production copies downgraded by environment | Do not assume staging safe; use synthetic where appropriate |
| OCR/AI/RAG | Chunks/summaries carry stale ACLs | Reindex/invalidate and filter permissions pre-prompt |
| Processor/subprocessor | Recipient keeps processing under old scope | Review contracts, purpose, regions, and restrict/delete as needed |

**Labels do not auto-permit new purposes.** Even after a valid downgrade, recipients still need permission per action, tenant, compartment, purpose, and sharing conditions. A downgrade review may apply only to a **specific export**, not all data reuse.

## 16. Controlling anomalous behavior through audits

Audit trails allow spotting notable patterns that a single event may not reveal as risky.

### Signals worth considering for monitoring

- An actor **repeatedly downgrading labels** right before data exports.
- Many assets shifting from `RESTRICTED` to `PUBLIC` in a short window.
- One person **proposing and approving** the same change despite policy requiring separation of duties.
- Changing compartments/tenants expanding recipient scope without corresponding review.
- Label changes during unusual hours or environments, from rarely used accounts.
- Rising `DENIED`/`CONFLICT` rates or repeated consecutive relabel attempts.
- Bulk jobs mutating outside approved snapshots/scopes.
- Catalog label changes **lacking audit events**, or audits showing `APPLIED` yet states mismatch.
- Downstream failing to acknowledge upgrades and continuing to serve out-of-privilege data.
- Repeated `break-glass` usage without post-review.

Never conclude actor fraud from a single signal. Signals must be **cross-checked against context, on-call schedules, change tickets, policy versions, and business conditions**, while respecting employee privacy during monitoring per applicable policies and rules.

### Illustrative alert matrix

| Rule | Signal | Recommended response priority |
| --- | --- | --- |
| `DOWNGRADE_WITHOUT_REVIEW` | High-risk downgrade without valid approval | Restrict/investigate immediately per policy |
| `RAPID_BULK_RELABEL` | Large volume in short window | Verify batch, owner, scope |
| `SELF_APPROVAL_CONFLICT` | Proposed and approved by same actor when prohibited | Block/route for reassessment |
| `MISSING_AUDIT_EVENT` | State revision incremented without matching audit/outbox | Reconcile and check integrity |
| `STALE_DOWNSTREAM_POLICY` | Label upgraded yet search/BI holds old permissions | Restrict egress; remediate propagation |
| `BREAK_GLASS_NO_REVIEW` | Exception used yet post-review overdue | Escalate to supervisor |
| `LABEL_TAXONOMY_DRIFT` | Service using outdated hierarchy version | Migration/config review and testing |

Do not set arbitrary numeric thresholds for every organization. Calibrate by scale, asset type, risk level, and false-positive rate; monitoring must pair with real response paths.

## 17. Reconciling audits with actual state

A system may have complete audit events yet metadata state was altered outside the API. Conversely, state is right yet events dropped due to queue failure. Therefore, periodic or event-driven **reconciliation** is required.

Illustrative steps:

1. Fetch list of assets and `classification_revision` from the authoritative metadata source within permitted read scope.
2. Locate matching `LABEL_CHANGE_APPLIED` events for each revision; verify old/new labels and scope.
3. Reconcile events against decisions/reviews/approvals under the policy version effective at application time.
4. Verify no sequence gaps, un-deduplicated duplicates, or events logged after a rollback.
5. Check downstream objects enforcing labels/policies at the right version and record pending/failure states.
6. Store **reconciliation results and discrepancies** as metadata without copying raw source data.
7. Route anomalies to owner/security/privacy by risk tier; log remediation and retests.

### Reconstructing history

If using event sourcing to determine current labels, start from a trusted snapshot/historical baseline and apply `APPLIED` events in exact order and version. `PROPOSED` or `REJECTED` events **do not** mutate state. Older events with different schemas/taxonomies must be interpreted per version.

If auditing is only an out-of-band evidence logger, **never assume** the event log is the primary source of truth; explicitly define the relationship among catalog, event store, and security logs. Replaying out of order or applying a denied event as a successful change can produce severe misclassifications.

## 18. Workflow for handling invalid label operations

Scenario: audit detects an employee downgraded a document containing identity data from `RESTRICTED` to `INTERNAL` without approval. Subsequently, the export system sent the raw copy to an unapproved processor.

Required actions may include:

1. **Verify current state:** asset ID, revision, old/new scope, review/policy, actor permissions, and related events.
2. **Limit ongoing risk:** block exports, revoke links/credentials where suitable, pause jobs, or restore the label via an **audited remediation workflow**; never erase old history.
3. **Determine exposure scope:** trace access/export logs, APIs, queues, files, processors/subprocessors, BI, logs, and caches; avoid creating extra raw copies during investigation.
4. **Coordinate right roles:** data owner, business owner, security, privacy/legal, and vendors when needed to determine obligations, remediation, and notification requirements under applicable law.
5. **Remediate derived data:** reclassify/reindex, restrict recipients, handle exports or transferred data as feasible, verify retention/deletion.
6. **Fix root cause:** overly loose propose/approve rights, missing compare-and-set, policy mismatches, slow label sync, or missing alerts.
7. **Record evidence and retest:** log remediation event, authorized actor, data-path restriction results, and regression tests.
8. **Close with verifiable truth:** if backups or processors remain beyond immediate recall, explicitly record limitations, permissions, and handling plans; never assert "deleted all copies."

If signs of fraud, insider abuse, or personal data incidents appear, follow appropriate investigation workflows and obligations; this lesson **does not replace legal assessment** or decision authority of delegated functions.

## 19. Testing label operation audits

Test **valid successes**, **blocked attempts**, and **partial failures**, while verifying audits do not create new leaks.

| Scenario | Expected outcome |
| --- | --- |
| Authorized data steward applies initial label | Label applied; audit holds actor, asset, revision, reason, result |
| Reviewer approves downgrade of verified redacted copy | Only output copy/version downgraded; evidence and approver in audit |
| Proposer self-approves when policy requires SoD | `DENY`/`REVIEW`; state unchanged, attempted-change record logged |
| User with masked view tries to downgrade source file | `DENY` for lacking change-label permission |
| API client sends fake `tenant_id`/`classification` | Server uses authoritative metadata; denies bypass |
| Two reviewers edit same revision in different directions | First valid change commits; second receives `CONFLICT` |
| Request times out then retries same operation ID | No duplicate mutation; audit and state idempotent |
| Review approved yet DB transaction fails | No false `APPLIED` event; audit reflects failed status |
| Metadata commits yet Audit Store temporarily unreachable | Event stays in outbox; monitoring catches lag, handled per policy |
| Publisher sends same event multiple times | Audit Store deduplicates by event ID, retains delivery evidence |
| Batch of 500 assets has 3 conflicts | Reports batch and per-asset results; never reports total success |
| Source upgraded yet RAG chunks still serve old ACL | Propagation alert raised; blocks or restricts out-of-privilege retrieval |
| Label swaps compartment at equal rank | Triggers sharing-permission review; not treated as "unchanged" |
| Redacted PDF still has identifying text layer | Downgrade test fails; approval not applied |
| Scheme version change alters label meaning | Migration event has rationale and mapping; history reads right version |
| Actor alters old audit content | Immutability/tamper-evidence detects per trust model |
| Audit log holds tokens or PII filenames | Sanitizer/contract tests catch it; no raw values written |
| Restore old catalog snapshot | Reconciles versions/audits; never serves old out-of-policy rights |
| Processor receives downgraded file for unapproved purpose | `DENY/REVIEW` at egress; not based on label alone |
| Audit record reaches retention expiry | Handled per separate policy; retains needed evidence and logs status |

### Minimum assertion set

```text
When APPROVED + APPLIED:
  - state.revision increments exactly once
  - old_label/new_label match transaction
  - event carries valid event_id and approval_ref
  - audit holds no raw data payloads
  - downstream status is tracked

When DENIED / REJECTED / CONFLICT:
  - state remains unchanged
  - outcome is never recorded as LABEL_CHANGE_APPLIED
  - attempted-change event or security decision recorded per policy

When downgrading:
  - evidence matches exact output version and scope
  - approver holds authority with SoD when policy requires
  - egress/purpose/tenant still checked independently
```

### Control metrics

- Percentage of label changes **with complete audit events**, owner, reason, and policy version.
- Percentage of downgrades with scope-accurate review/evidence.
- Counts of self-approvals, denied operations, conflicts, and bypasses.
- Count of state revisions without matching `APPLIED` events.
- Outbox publish latency and downstream policy enforcement latency.
- Batch completion rate and retry/dedup rate.
- Percentage of audits free of sensitive payloads; incidents of token/PII exposure needing remediation.
- Percentage of derived assets traceable to source label/version.
- Count of anomalous downgrade alerts handled, false positives, and remediation time.

Metrics are **governance signals**, never proving every decision is right or all legal requirements are met. Sample events, permissions, and completeness must be inspected against real scope.

## 20. Common design mistakes

1. **Storing only the current label:** lacks before/after, actor, rationale, approval, and revision for traceability.
2. **Using lossy app logs instead of durable audits:** writing `logger.info` without transactions/outbox, reconciliation, or risk-appropriate tamper resistance.
3. **Equating `APPROVED` with `APPLIED`:** users assume labels updated despite failed transactions or pending downstream.
4. **Writing raw documents into audits:** creates unnecessary sensitive copy stores.
5. **Omitting scheme/policy version:** history becomes uninterpretable after label renames or re-ordering.
6. **Logging only level, dropping compartment/tenant:** introduces sharing-scope changes invisible to audits.
7. **Letting proposers self-approve all downgrades:** lacks conflict-of-interest controls.
8. **Changing labels from UI while bypassing API:** direct catalog or DB edits skipping policies and events.
9. **Ignoring concurrency:** one reviewer on an old form accidentally overwrites the latest upgrade decision.
10. **Omitting denied/conflict outcomes:** misses signals of unauthorized change attempts or permission bugs.
11. **Failing to track batches per asset:** unable to identify which subset actually changed.
12. **Skipping event delivery verification:** metadata updated yet Audit Store missed the event.
13. **Thinking hash chains are absolute immutability:** neglecting anchor/key protection or missing unrecorded events.
14. **Disconnecting data lineage:** source relabeled yet OCR, RAG, BI, caches, and exports keep old permissions.
15. **Using labels to dictate retention:** retaining/deleting by rank rather than purpose and obligations.
16. **Leaving audit stores unprotected:** broad admin privileges, exporting audits to vendors, and keeping employee/customer IDs indefinitely.
17. **Allowing downgrades to satisfy destination system limits:** right fixes are usually field filtering, redaction, and export approval.
18. **Skipping reassessment after restores:** snapshots resurrect stale labels causing leaks or false denials.
19. **Treating labels as complete sharing permissions:** an `INTERNAL` asset must still evaluate tenant, duty, purpose, and recipients.
20. **Skipping failure-path tests:** happy paths look fine while retries, timeouts, or queue lag drop audit trails.

## 21. Comprehensive hands-on exercise

A customer support platform holds these assets:

- **A — Customer ID photos:** classified `RESTRICTED` for sensitive request verification.
- **B — OCR text:** generated from A; stored at an external processor service, potentially holding ID numbers.
- **C — `verification_status`:** verification result used for tickets.
- **D — Weekly report:** built from ticket data, containing team counts and customer-level filters.
- **E — RAG index:** holds ticket chunks/embeddings, lacking complete ACLs.
- **F — Audit Store:** logs label changes yet currently stores filenames, actor emails, and occasionally raw JSON responses.

An employee wants to downgrade A from `RESTRICTED` to `INTERNAL` to share with a partner. A data steward instead proposes creating a **redacted report copy** from D to reduce information. Meanwhile, a database admin edits A's label directly without going through the service, and the RAG index retains old permissions.

### Tasks

1. Identify risks of downgrading A, and explain **why permission to read records or high clearance does not grant authority to self-downgrade**.
2. Design at least two distinct workflows: **downgrading report export D after verification** and **upgrading/restoring wrongly edited label A**.
3. Name events that must appear in each workflow; distinguish requests, decisions, applied, denied, and downstream acknowledgments.
4. Define a minimal event schema: asset/ref, actor, old/new label and scope, revision, policy version, approval/evidence, purpose, outcome, timestamp, and correlation.
5. Propose how to detect direct database modification of A when audits are missing; describe reconciliation and remediation steps.
6. Indicate impacts on B, C, D, E, F, and backups/processor copies. What data types must stay out of audits?
7. Write three positive tests, four negative tests, and one delivery/restore incident test.

### Answer hints

| Situation | Decision direction | Required audit/evidence |
| --- | --- | --- |
| Downgrade original file A for easy sharing | Do not auto-permit; consider **minimal export** if purpose/recipients fit | `LABEL_DOWNGRADE_REQUESTED` and `DENIED` or `REVIEW_REQUIRED`; keep A unchanged unless permitted |
| Downgrade redacted report D | May consider once info stripped and inference checked | ID and version of transformed D, redaction tests, approval, `APPLIED` event |
| Restore A after unauthorized DB edit | Restrict egress, investigate, apply right label via controlled path | Remediation event, old/new state, review/incident ref, policy, and actor |
| B — OCR text | May retain identifiers similar to A | Reclassify/assess permissions and processor; log propagation status |
| C — Status | May hold less info than A yet still has separate purpose/permissions | Assess output copy scope; do not auto-downgrade/upgrade with A |
| E — RAG index | Un-ACL'd chunks pose risk | Restrict retrieval; attach source, tenant, label, policy, and version |
| F — Audit Store | Storing raw JSON/emails causes data exposure | Sanitization, field reduction, authorization, retention, and remediating existing logs |

**Positive tests:** authorized steward applies/upgrades label at right revision with complete event; redacted report D approved at right version, shared to exact recipients/purpose; assigned support agent views masked data per policy without downloading raw A.

**Negative tests:** user with view rights on A tries to downgrade; proposer self-approves when prohibited; cross-tenant account alters label; API using stale revision returns `CONFLICT` without overwriting newer decision. **Incident tests:** metadata commits yet Audit Store misses event, outbox and alerts must detect; restoring old snapshot must reconcile current revisions and permissions.

**Exclude from audits:** photo A, OCR text B, identifying details inside file contents, tokens, raw JSON bodies, prompt contents, or scans. Retain only minimal audit metadata and references to access-controlled evidence.

### Self-check questions

- Does an `APPROVED` decision without `APPLIED` prove the current label changed?
- If the label scale uses Alpha/Beta compartments, can two `CONFIDENTIAL` assets always be shared together?
- If separate audit retention is needed, may file A's retention period serve as default?
- When a source label is upgraded, which derivatives and egress points must be checked?
- If a hash chain is valid yet an event was blocked before writing, can history be concluded complete?

Answers in order: **no**; **no**; **no**; require data lineage to assets/processors/caches/logs/backups and permissions; **no**, because hash verification alone cannot prove events were not dropped before recording.

## 22. Takeaway

**Auditing label operations is the verifiable history of manual data classification decisions and actions.** Each event must accurately record **who acted, on which asset/scope, from which label to which label, why, under which permissions/policy/approval, at what revision and timestamp, and what actual outcome occurred**. Audits must never store raw sensitive content and must be protected against unauthorized access/tampering. Current labels, approvals, applied events, and downstream states must remain clearly separated. When labels change, reconcile lineage and re-apply controls across APIs, exports, OCR, RAG, logs, backups, test environments, and processors; retention and deletion are always determined by purpose and obligations, never solely by label tier.
