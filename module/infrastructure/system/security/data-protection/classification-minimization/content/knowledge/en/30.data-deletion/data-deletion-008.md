# Delete message: Scoped Message Deletion and Safe Propagation of Deletion Requests Across the Data Lifecycle

## 1. What Is Delete Message?

In the **Data deletion** chapter, **Delete message** carries two technical meanings that are easily conflated:

1. **Deleting a message itself** (message as data): removing or restricting access to chat contents, emails, notifications, internal messages, message broker payloads, attachments, and derived artifacts once deletion conditions are met.
2. **Sending a message requesting/notifying deletion** (message about deletion): a **deletion command/request/event** enabling system components to coordinate deleting a subject's data across databases, search indexes, caches, object storage, analytics, and consumers.

These two meanings are related yet **not identical**. A `MessageDeletionRequested` event is not proof that the message was deleted; an API `DELETE /messages/{id}` returning success does not prove data vanished from logs, copies, notification previews, replicas, or backups.

**Example:** A user requests deletion of a conversation whose purpose has ended. The backend must verify who has deletion authority, whether the record falls in scope, and whether retention rules or legal holds apply; then the system can mark hidden/deleted at source, dispatch delete commands to search and caches, handle attachments, and record per-target execution status. If a copy sits with a recipient outside direct control, status must reflect **requested/acknowledged/unverified**, rather than promising all copies were deleted.

In the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module, this topic connects to **data inventory and classification, minimizing collection/processing/sharing, masking, retention, data deletion, and protecting logs, backups, and test data**. Message deletion is an exercise in **permissions, distributed correctness, and lifecycle evidence**, not merely a SQL statement.

> **Core principle:** Identify **the exact data to delete, the authorized requester, and retention conditions**, then execute **deletion or access restriction wherever the data actually resides**, with clear outcomes and without spreading new plaintext during deletion.

### Learning Objectives

After this lesson, learners can:

1. Distinguish **business messages, deletion requests, deletion commands, deletion events, tombstones, and acknowledgments**.
2. Distinguish **hide, archive, soft delete, logical delete, hard delete, purge, cryptographic erasure**, and practical limits.
3. Design **message inventories and deletion scopes** across content, attachments, threads, recipients, caches, brokers, search, analytics, and backups.
4. Check **actor, tenant, owner, participant, purpose, retention, legal hold, and system authority** before deleting.
5. Build the flow **request → authorize → policy evaluate → record intent → execute per target → reconcile → audit**.
6. Design **idempotent delete commands**, transactional outbox/inbox, state machines, retries, and dead-letter handling.
7. Understand **Kafka tombstones/log compaction**, queue acknowledgments, replays, and the difference between **logical visibility** and **physical erasure**.
8. Protect **deletion metadata, logs, key management, backup restores, and downstream recipients**.
9. Write **YAML, JSON, SQL, Java/Spring Boot, Mermaid, and Gherkin** examples for message deletion.
10. Verify through **negative tests, coverage metrics, a case study, and operational checklists**.

## 2. Classifying Messages and Deletable Objects

A **message** is a data object that can exist across many layers. Never assume deleting one row removes all other representations.

| Message Type | Contents and Possible Locations | Deletion Semantics Needing Clarity |
| --- | --- | --- |
| **Chat/direct message** | Text, sender, recipient, thread, media, reactions, edit history. | Delete for sender, for all participants, or backend purge when eligible? |
| **Support ticket message** | Customer–agent conversation, free text, attachments, audit/case history. | Ticket retention obligations and access post-case-closure. |
| **Email** | Source/destination mailboxes, SMTP relays, gateways, archives, recipient local copies. | Deleting on source server differs completely from deleting already-sent external emails. |
| **Push/SMS notification** | Provider payloads, templates, device previews, gateway logs. | Deleting app content cannot reliably erase notifications already delivered to devices. |
| **Event broker message** | Topics/queues, consumer offsets, DLQs, retries, materialized views. | Block replays, expire retention, process derived records and tombstones. |
| **Audit/security event** | Access metadata, actions, correlations, retention. | Not arbitrarily deletable with chat-delete rights; independent retention/evidence. |
| **Exported transcript** | CSV/PDF, object storage, downloads, prints, partner portals. | Exports are separate copies with distinct lifecycles and responsibilities. |
| **Index/preview/summary** | Search snippets, embeddings, notification previews, AI-generated summaries. | Derived content may hold deleted message data. |
| **Message deletion command** | Control plane/outbox/topic/inbox. | Must exclude raw message body; only scope/refs needed to execute. |
| **Deletion audit/receipt** | Decisions, target outcomes, timestamps. | Retain minimal metadata per policy, excluding deleted contents. |

### Non-Body Metadata Can Still Be Sensitive

**Sender/recipient identifiers, contact timestamps, locations, group memberships, message length, subjects, filenames, reaction history, and correlation IDs** can expose relationships and behavior. Do not delete only the **body** and claim the entire message is gone if metadata and previews remain identifying.

### System Control Messages Differ from Business Messages

A `DELETE_REQUESTED` event may need to outlive the deleted message body to **prevent resurrection upon restore**. Still, this control event requires **justified minimal retention, access controls, and zero plaintext**; never turn the deletion ledger into a permanent new PII repository.

## 3. How Do Delete, Hide, Archive, Soft Delete, and Purge Differ?

| Action | Effect | What Remains Unproven |
| --- | --- | --- |
| **Hide for me** | No longer displayed in one user's UI. | Backend or other recipients deleted it. |
| **Remove from conversation view** | Removed from a timeline/thread. | Attachments, search indexes, and edit histories deleted. |
| **Archive** | Moved out of routine active flows. | Data erased; retention ended. |
| **Mask/redact response** | Obscures or omits content in views/releases. | Whether originals still exist in storage. |
| **Soft delete** | Sets flags/states, usually keeping bytes for undo/retention. | Physical delete occurred. |
| **Logical delete/tombstone** | Signals key/object invalid in views/queries/consumers. | Log segments/replicas/backups purged. |
| **Hard delete** | Deletes row/object from one physical/managed target. | Other targets, backups, and exports deleted. |
| **Purge** | Removes data from storage scope via a defined coverage process. | External/downloaded copies may sit beyond control. |
| **Crypto-erasure** | Renders data undecryptable if key scope and copy conditions hold. | Zero plaintext copies, shared-key impact, or alternate keys. |
| **Revoke access** | Blocks new reads/downloads per permissions/grants. | Previously downloaded copies recalled. |

### UI Wording Must Reflect True Semantics

If the UI says **"Delete for me"**, the backend must not record **"erased for all."** If **"Delete for everyone"** only hides content on clients while offline copies remain unverifiable, explain the control scope accurately rather than promising deletion across all devices/copies.

### Soft Delete Is a State, Not the Final Result

Soft delete can serve an **undo** window or retention obligation, yet when retention ends, a **purge pipeline** must clean up records, files, and managed copies. A `deleted=true` column kept forever fails physical erasure when policy demands deletion.

## 4. Delete Message in the Data Lifecycle

A message can traverse the sequence:

~~~mermaid
flowchart LR
    C["Create / collect minimal content"] --> V["Validate purpose + classification"]
    V --> S[("Primary message store")]
    S --> D["Deliver / share to authorized recipients"]
    D --> R[("Recipient copies / device")]
    S --> I[("Search / cache / preview")]
    S --> B[("Backup / replica")]
    S --> A["Archive under retention"]
    A --> P{"Delete trigger + holds evaluated"}
    P -- "Not yet eligible" --> H["Restrict use / hold / schedule"]
    P -- "Eligible" --> X["Delete orchestration / tombstone"]
    X --> S
    X --> I
    X --> B
    X -. "Follow-up" .-> R
    X --> L[("Minimal deletion ledger")]
~~~

**Do not interpret arrow X → B as "immediately deletes all backups."** Backups are handled per retention/lifecycle or conditional crypto-erasure; restores must apply the current deletion ledger before serving again.

### Common Triggers

| Trigger | Example | Must Verify |
| --- | --- | --- |
| **User request** | Sender deletes a chat message. | Who is allowed to delete, scope, and recipient copies. |
| **Retention expiry** | Temporary notification expires. | Other holds/obligations, record versions. |
| **Purpose ended** | Ticket closed and valid window elapsed. | Avoid keeping raw messages "just in case" for analytics/debug. |
| **Consent/processing-condition change** | Secondary purpose no longer permitted. | Do independent obligations/purposes require retention? |
| **Security incident** | Token/secret leaked in message. | Contain, rotate secret, clean logs/indexes, and preserve incident evidence. |
| **Data quality/correction** | Wrong info needs recall or replacement. | Correction/update vs. deletion; downstream recipients. |
| **Environment cleanup** | Test fixtures, staging imports no longer needed. | Test keys, copies, snapshots, logs, CI artifacts. |
| **Administrative policy** | Purge content per approved schedule. | Governance authority, audits, and unauthorized-delete guards. |

**One "delete" request can collide with multiple purposes/retention schedules.** Never treat an incoming request as an immediate wipe-all command without assessing obligations, permissions, and holds; equally, never cite "audit needs" to retain raw content past retention.

## 5. Defining Deletion Scope Before Sending Commands

Deletion designs must identify **exact objects, versions, recipients, and derivatives**. A request carrying only `message_id` lacks context when IDs repeat across tenants or data exists in multiple versions.

| Scope Dimension | Question |
| --- | --- |
| **Tenant** | Which tenant owns the message? Is the actor authorized in that tenant? |
| **Conversation/thread** | One message or the whole thread? Are there replies, quotes, or linked threads? |
| **Message ref + version** | Original, edited revision, or all related revisions? |
| **Requester/actor** | Who asks? Sender, recipient, data owner, retention worker, or delegated admin? |
| **Action** | Hide for me, delete for all participants, purge post-retention, revoke public link? |
| **Purpose/legal state** | Expired retention, active holds, independent retention obligations? |
| **Payload categories** | Body, metadata, attachments, previews, indexes, embeddings, audit refs? |
| **Targets** | Primary DB, replicas, caches, search, object storage, brokers, analytics, recipients, backups. |
| **Recipient scope** | Which people or systems received/forwarded/exported the message? |
| **Allowed timing** | Is there an undo window or immediate deletion at specific targets? |
| **Verification** | What does each target report, SLA, retries, unknown/external copy status? |

### Do Not Assume Thread-Level Delete from Message-Level Requests

Deleting one message in `conversation X` does not automatically authorize deleting the whole thread or content created by others. Nor may an account admin delete held evidence outside independent review workflows.

### Pseudonymous IDs Still Need Protection

`message_ref`, `conversation_ref`, and `subject_ref` can link to real individuals. Deletion commands should avoid **raw phone/email/message bodies**, yet still require classification, access controls, retention, and log minimization for reference metadata.

## 6. Authorization: Who Is Permitted to Delete?

Deletion permission differs from read/edit permissions. An actor allowed to **view a message** is not automatically allowed to **delete messages sent by others**; a service holding SQL `DELETE` privileges is not automatically allowed to delete across arbitrary tenants.

### Illustrative Action Matrix

| Actor/Workload | Actions Potentially Permitted | Conditions |
| --- | --- | --- |
| **Sender** | Hide/delete own message per product policy. | Authenticated owner, time/feature limits, conversation membership if needed. |
| **Recipient** | Hide for self or delete local copy under own control. | Never escalated into delete-for-everyone without authority. |
| **Moderator/administrator** | Handle policy violations or valid requests within admin scope. | Authority, case, SoD/audits, never violating retention/holds. |
| **Retention worker** | Purge eligible records. | Policy schedule, trusted workload identity, target scope/version. |
| **Privacy/data-deletion workflow** | Execute verified deletion requests. | Trusted decision/approval source, tenant/subject mapping. |
| **Search index consumer** | Remove tombstoned documents from index. | Index ownership + exact scope only; never deletes source DB. |
| **Attachment storage worker** | Delete objects/versions per record mapping. | Object ownership, shared-reference checks, retention. |
| **Partner integration** | Process authenticated, scoped delete notices. | Contracts, incoming message authenticity, local lifecycle checks. |

### IDOR/BOLA Risks

An API like `DELETE /messages/M-123` checking only `WHERE message_ref = 'M-123'` can let actors delete other tenants' records. Bind **tenant, conversation membership, sender/permission, action scope, and current policy** on the backend rather than trusting hard-to-guess IDs.

### Service Credentials Are Not Business Permissions

A worker holding DB `DELETE` privileges on message tables for retention must never serve public API calls deleting by **client-supplied tenant/message IDs**. Require **trusted decision records/deletion manifests** and narrowly scoped workload IAM. Prevent **confused deputy** attacks where privileged services act on unprivileged callers' behalf to delete others' data.

## 7. Purpose, Retention, and Legal Holds Before Deletion

Deletion supports **data minimization**, yet must also respect established **valid retention conditions**. Exact rules depend on the organization, data categories, and applicable regulations; no single timeframe or retention rule applies to all countries and all message types.

| State | Proper Decision Direction |
| --- | --- |
| **Retention expired, no holds/retention conditions** | Begin purge per approved deletion plan and SLA. |
| **Within valid undo window** | May soft-delete/hide and schedule hard delete after expiry per policy. |
| **Scoped legal/investigation hold active** | Preserve held data; restrict access/reviews, recording reason/expiry. |
| **Message needed for an independent valid purpose** | Evaluate splitting purposes/copies; stop reuse for ended purposes. |
| **Only requester lost access** | Revoke access without erasing records under retention obligations. |
| **Message contains exposed secret** | Contain and rotate/revoke credential; delete content/copies per incident/retention policy. |
| **Test data no longer needed** | Delete test messages, attachments, logs/snapshots; avoid real data in tests upfront. |
| **Identity or record scope unverified** | Do not execute destructive deletes; request verification and record status. |

### Holds Differ from Permission to Continue Using

A hold preserves messages for a specific case or obligation—it **grants no permission for general staff viewing/sharing**. Once a hold lifts, the system must **re-evaluate deletion schedules** so stale hold states never linger unmanaged forever.

### Partial Deletion by Purpose Does Not Necessarily Erase All Copies

For instance, a support note can no longer be used for personalization, yet a separate copy must remain for an open complaint process. Distinguish **purpose-based processing restrictions**, **deleting secondary copies**, and **scoped retention**. Never abuse this exception to leave raw content in unrelated logs or analytics.

## 8. Classification and Sensitive Data Inside the Delete Flow

Source data isn't the only thing needing labels; **deletion requests, manifests, audit ledgers, DLQs, and backup metadata** can also carry sensitive info.

| Data | Risk | Mitigation |
| --- | --- | --- |
| **Raw message body** | Contains PII, secrets, unpredictable free text. | Omit from deletion events; use trusted IDs/scopes only. |
| **Attachment filename/content** | Names and contents can identify individuals. | Controlled `object_ref`; avoid logging sensitive filenames. |
| **Participant list** | Exposes group links and contact history. | Store only refs needed for coordination; limit reads and retention. |
| **Deletion reason** | May reveal incidents or health/financial details. | Reason codes; case details kept in authorized stores when needed. |
| **Audit timestamps** | Reveal individual behavioral patterns. | Minimal metadata, IAM, separate retention. |
| **Tombstone keys** | Can expose phones/emails if poorly keyed. | Use appropriate opaque/keyed IDs; never put raw email/phone in broker keys. |
| **Snapshot/dead-letter copies** | May preserve payloads after primary deletion. | Avoid embedding raw payloads; set TTL/ACLs and handle per plan. |

### Restricted Labels Do Not Grant Arbitrary Deletion Rights

Restricted/secret materials require special handling, yet **high sensitivity does not let any admin delete arbitrarily**. An exposed secret must be **rotated/revoked in the secret manager**; deleting a chat message containing a secret does not invalidate a copied token.

## 9. Data Map and Inventory for a Message

Suppose a message passes through a support app; the system can generate:

~~~mermaid
flowchart TD
    UI["Sender / authenticated client"] --> API["Messaging API"]
    API --> DB[("Messages DB")]
    DB --> IX[("Search / vectors / summaries")]
    DB --> CACHE[("Cache / preview")]
    DB --> OUT["Outbox / event broker"]
    OUT --> NOTI["Notification service"]
    OUT --> A[("Analytics derivative")]
    NOTI --> DEV["Recipient device / push provider"]
    API --> ATT[("Attachment object storage")]
    DB -. "Backup" .-> BK[("Backup / replica")]
    ATT -. "Object versions" .-> VER[("Snapshots / versions")]
    DB --> EXP[("Exports / transcripts")]
    API -. "Audit metadata" .-> AUD[("Audit service")]
    EXP --> REC["External recipient"]
~~~

**One DB delete command touches only one node in the graph.** Locate **revision histories, attachment thumbnails, embeds, notification previews, DLQs, offline clients, exports, and logs**. Some targets lie outside direct control; policies must clearly separate **managed vs. external** and state collectible evidence tiers.

### Minimal Inventory for Deletion Targets

| Field | Example |
| --- | --- |
| **source_asset_ref** | `support-messages` |
| **deletion_subject_ref** | `message-demo-042` or group/thread per scope |
| **tenant_ref** | `tenant-demo-A` |
| **primary_owner** | `messaging-service` |
| **target_ref** | `messages-db`, `search`, `cache`, `attachment-store`, `analytics-view` |
| **target_type** | `primary`, `derived`, `replica`, `backup`, `external` |
| **copy/version semantics** | row version, object version, index document ID |
| **deletion method** | hard delete, tombstone, eviction, lifecycle, recipient request |
| **verification method** | readback, target receipt, lifecycle report, external acknowledgment |
| **retention/hold policy** | schedule ref, exclusions, hold state |
| **owner and SLA** | accountable owner, orchestration thresholds, and escalation |

## 10. Deletion Action Semantics in Chat Products

In user interfaces, buttons typically carry distinct meanings:

| UI Action | Backend Execution Must Clarify |
| --- | --- |
| **Delete for me** | Hides/deletes in that user's view or copy; does not delete content for other recipients unless authorized. |
| **Delete for everyone** | Per policy, stops display in managed views and processes managed copies; cannot guarantee deleting screenshots/offline copies. |
| **Delete entire conversation** | Scopes to user or shared thread; avoids deleting others' messages without authority. |
| **Auto-delete after TTL** | Scheduler/purge jobs execute on valid timers rather than merely hiding in UI upon expiry. |
| **Delete attachment** | Checks reference counts/ownership, object versions, previews, and links. |
| **Delete notification** | Deletes in-app record; already-sent push/email/SMS may lie beyond recall. |
| **Delete exported transcript** | Deletes managed-store export, links/permissions, and versions; handles partner downloads separately. |

### Revoking Access Differs from Deleting Content

If a user leaves a chat group, **membership revocation** stops them from accessing new messages, yet does not delete historical messages or copies they downloaded. If deletion is needed per retention, trigger a scoped **deletion workflow** rather than conflating membership revocation with physical purge.

### Watch Message References

A message may be **quoted/replied to**, forwarded, or summarized in another message. Deleting the original does not automatically erase content **copied into quotes**. Policies covering **lineage, derived copies, and participant rights** are needed to handle related objects without accidentally erasing independently created content.

## 11. Deletion Requests, Commands, Events, Tombstones, and Receipts

A **delete message** in an event-driven architecture can play several roles. **Event names and states must reflect reality:**

| Message Role | Essence | Illustrative Name | What Must Not Be Inferred |
| --- | --- | --- | --- |
| **Deletion request** | Party proposes deletion; pending verification. | `MessageDeletionRequested` | Not a command forcing immediate execution. |
| **Authorized deletion command** | Instructs target to act after auth/policy decision. | `DeleteMessageAtSearchIndex` | Not proof the target finished. |
| **Deletion initiated event** | Workflow started or source tombstone recorded. | `MessageDeletionInitiated` | Does not mean all copies vanished. |
| **Target deletion acknowledgment** | Target reports specific result. | `MessageDeletedFromSearchIndex` | Does not verify caches/backups/external recipients. |
| **Aggregate workflow outcome** | Orchestrator summarizes state and evidence. | `MessageDeletionReconciled` | Must state managed-target coverage and outstanding copies. |
| **Tombstone** | Marker indicating key/record deleted or invalid per store/broker semantics. | Key with null value or DB tombstone row | Does not guarantee instant byte purge. |
| **Incident-related deletion hold** | Decision not to delete due to valid retention/hold. | `DeletionDeferredByHold` | Does not mean users may keep reading raw content. |

### Meaning of "Message" in Event Names

`DeleteMessage` could be read as deleting a **chat message**, or as a **message requesting deletion of another object**. Contracts should include `asset_type`, `subject_ref`, `target`, `action`, `version`, and explicit event names. Example:

~~~text
Business record:
  type = SUPPORT_MESSAGE
  record_ref = MSG-DEMO-042

Control command:
  type = DELETE_ASSET_FROM_TARGET
  asset_type = SUPPORT_MESSAGE
  target = SEARCH_INDEX
  operation_ref = DEL-DEMO-042

Outcome:
  type = TARGET_DELETION_COMPLETED
  target = SEARCH_INDEX
  result = CONFIRMED_WITH_SCOPE
~~~

### Avoid Unscoped "Deleted" Events

If only the primary database soft-deleted, never emit `MESSAGE_ERASED_EVERYWHERE`. Emit `SOURCE_VISIBILITY_REVOKED` or `DELETION_WORKFLOW_STARTED` matching the actual action; consumers emit `TARGET_DELETE_CONFIRMED` only after finishing their exact target and verification method.

## 12. End-to-End Workflow: From Request to Reconcilable Deletion

1. **Intake:** record `request_ref` and requested action without copying raw body into the deletion request.
2. **Authenticate:** verify actor or retention workload from trusted identity.
3. **Authorize object/action:** tenant, conversation relation, ownership, moderator authority, and target scope.
4. **Evaluate policy:** purpose, retention, holds, incident handling, undo window, action semantics.
5. **Build deletion manifest:** exact message/version, attachments, derived targets, recipients, and retention exclusions.
6. **Record decision/intent:** persist deletion ledger and source visibility state consistently with outbox where applicable.
7. **Publish commands:** send per-target deletion commands to authorized workers without putting raw messages onto brokers.
8. **Execute idempotently:** each worker checks target/tenant/version and applies soft/hard delete/evict/tombstone per policy.
9. **Collect acknowledgments:** record status/evidence/method/time per target, including `PARTIAL`, `UNKNOWN`, `DEFERRED`.
10. **Reconcile:** bounded retries, DLQ handling, backup schedules, restore guards, and external recipients.
11. **Complete with scope:** report status reflecting **verified targets**, never collapsing "request sent" into "deleted."
12. **Retain minimal evidence:** protect the deletion ledger under separate retention and review periodically.

~~~mermaid
flowchart TD
    R["Delete request: opaque refs"] --> ID["Authenticate actor/workload"]
    ID --> AUTH{"Object/action authorized?"}
    AUTH -- "No" --> DENY["Deny without deleting"]
    AUTH -- "Yes" --> POL["Evaluate retention, purpose, legal hold"]
    POL --> DEC{"Eligible now?"}
    DEC -- "No" --> DEF["Defer/restrict with reason and review date"]
    DEC -- "Yes" --> MAN["Build versioned deletion manifest"]
    MAN --> INT[("Durable deletion intent + outbox")]
    INT --> PUB["Dispatch per-target commands"]
    PUB --> DB["Primary DB"]
    PUB --> IDX["Search/cache"]
    PUB --> FILE["Attachments/object versions"]
    PUB --> DER["Analytics/derived outputs"]
    PUB --> EXT["Recipient follow-up"]
    DB --> LED[("Target outcome ledger")]
    IDX --> LED
    FILE --> LED
    DER --> LED
    EXT --> LED
    LED --> REC{"All in-scope targets reconciled?"}
    REC -- "No" --> RET["Retry / DLQ / owner escalation"]
    RET --> LED
    REC -- "Yes" --> DONE["Report scoped completion + limitations"]
    DENY -. "Safe metadata" .-> LED
    DEF -. "Deferred metadata" .-> LED
~~~

**Do not read the diagram as promising a distributed transaction.** Source DBs, brokers, search, storage, and partners have independent failure/consistency modes. Deletion coordinators must handle **at-least-once delivery, partial success, and retries** without deleting newer records by mistake.

## 13. State Machine: Avoid One `deleted` Flag Across Everything

~~~mermaid
stateDiagram-v2
    [*] --> RECEIVED
    RECEIVED --> REJECTED: insufficient_authority_or_scope
    RECEIVED --> DEFERRED: valid_retention_or_hold
    RECEIVED --> AUTHORIZED: authorized_and_eligible
    DEFERRED --> AUTHORIZED: policy_revalidated_after_release
    AUTHORIZED --> INTENT_RECORDED: manifest_and_outbox_committed
    INTENT_RECORDED --> IN_PROGRESS: commands_dispatched
    IN_PROGRESS --> PARTIAL: some_targets_failed_or_pending
    IN_PROGRESS --> VERIFIED_MANAGED: target_evidence_complete
    PARTIAL --> IN_PROGRESS: retry_with_same_operation_scope
    PARTIAL --> ESCALATED: retry_exhausted
    ESCALATED --> IN_PROGRESS: approved_remediation
    VERIFIED_MANAGED --> EXTERNAL_PENDING: external_copy_follow_up_needed
    VERIFIED_MANAGED --> COMPLETED_SCOPED: no_external_requirement
    EXTERNAL_PENDING --> COMPLETED_SCOPED: scoped_obligations_reconciled
    EXTERNAL_PENDING --> COMPLETED_WITH_LIMITATIONS: unverified_external_copies
    REJECTED --> [*]
    COMPLETED_SCOPED --> [*]
    COMPLETED_WITH_LIMITATIONS --> [*]
~~~

This is a **logical workflow model**. Each target can carry a status:

| Target Outcome | Meaning |
| --- | --- |
| **NOT_APPLICABLE** | Evidence confirms target never held in-scope data; no delete needed. |
| **PENDING** | Planned/queued, not yet executed. |
| **DEFERRED_BY_POLICY** | Ineligible for physical delete yet (e.g., backup schedule/hold); owner/expiry defined. |
| **DELETION_REQUEST_ACCEPTED** | Target accepted command; deletion unconfirmed. |
| **CONFIRMED_NOT_SERVABLE** | Verified queries/APIs no longer serve the data. |
| **PHYSICAL_PURGE_CONFIRMED** | Target confirmed purged per defined technique/coverage. |
| **FAILED_RETRYABLE** | Transient error requiring retry. |
| **FAILED_PERMANENT** | Error requiring operational/design remediation. |
| **UNKNOWN** | Insufficient evidence; never auto-report success. |
| **EXTERNAL_ACKNOWLEDGED** | Recipient confirmed per contract; does not necessarily prove all offline copies gone. |

**`CONFIRMED_NOT_SERVABLE` differs from `PHYSICAL_PURGE_CONFIRMED`.** For instance, search removed the document from query hits yet data stays in unmerged segments or snapshots; pick matching evidence.

### Tombstone Ledgers May Need to Outlive Messages

If deleting a message also immediately wipes **every trace of deletion intent**, restores/consumer replays can bring old copies back. Keep **minimal tombstones/versions or deletion ledgers per approved duration** to block resurrection, without retaining raw content or excessive metadata.

## 14. Deletion Manifest: Immutable Task Boundary

A **deletion manifest** lists exact target systems, object versions, and methods. It stops workers from expanding a single-message deletion into **deleting all tenant messages**.

~~~yaml
manifest_ref: deletion-manifest-demo-042
manifest_version: 1
operation_ref: deletion-op-demo-042
service_name: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
asset_type: SUPPORT_MESSAGE
tenant_ref: tenant-demo-A
conversation_ref: conversation-demo-12
message_ref: message-demo-042
asset_version: 7
requested_action: DELETE_FOR_EVERYONE_WHERE_MANAGED
purpose_ref: approved_message_retention_end
policy_ref: message_deletion_policy:v3
requester_ref: retention-worker-demo-02
eligible_after: "2026-12-01T00:00:00Z"
scope:
  include:
    - primary_message_body
    - managed_edit_versions
    - message_search_documents
    - managed_cache_and_previews
    - message_owned_attachments
    - derived_summaries_containing_prohibited_content
  exclude_or_handle_separately:
    - independent_audit_evidence_under_approved_schedule
    - data_under_valid_specific_hold
    - external_recipient_offline_copies
targets:
  - target_ref: messages-db
    method: policy_scoped_purge
  - target_ref: search-index
    method: delete_by_authorized_document_ref
  - target_ref: cache
    method: invalidate_scoped_keys
  - target_ref: attachment-store
    method: purge_owned_objects_and_versions
  - target_ref: notification-previews
    method: remove_managed_previews
  - target_ref: backup-lifecycle
    method: verify_retention_and_restore_reconciliation
  - target_ref: external-recipient-follow-up
    method: request_acknowledgment_if_required
verification:
  require_target_outcomes: true
  do_not_claim_unverified_physical_erasure: true
  audit_payload: metadata_only
~~~

**YAML illustrates governance documentation**, not syntax for any specific deletion platform. IDs/fields are fake. Target lists must come from **trusted inventory/lineage**; clients must never alter manifests post-approval or inject arbitrary targets to delete unrelated data.

### Do Not Confuse Manifests with Plaintext Storage

Manifests should hold **opaque refs, versions, classification categories, targets, and policies**, never copying **message bodies, participant emails, access tokens, DEKs, or attachment files**. If content inspection is needed to discover derived copies, perform it inside an authorized zone and record only minimal results.

## 15. Deletion Command Contract: Safe and Idempotent

A deletion command needs enough data for targets to verify **authenticity, scoped authorization, version, and replay safety**, without needing the message body.

~~~json
{
  "schema": "DeleteMessageCommand:v2",
  "operation_ref": "delete-op-demo-042",
  "manifest_ref": "deletion-manifest-demo-042",
  "target_ref": "search-index",
  "tenant_ref": "tenant-demo-A",
  "asset_type": "SUPPORT_MESSAGE",
  "message_ref": "message-demo-042",
  "asset_version": 7,
  "policy_ref": "message_deletion_policy:v3",
  "decision_ref": "authorized-delete-decision-demo-042",
  "requested_action": "REMOVE_MANAGED_INDEX_DERIVATIVES",
  "issued_at": "2026-12-01T00:00:00Z",
  "correlation_ref": "delete-trace-demo-042"
}
~~~

### Mandatory Properties

1. **Authenticated producer:** consumers accept commands only from authorized deletion coordinators/workloads with proper source/trust verification.
2. **Schema version:** upgrades follow a compatibility plan; unknown fields/actions never default to delete-all.
3. **Scope binding:** tenant, message, asset version, target, action, policy/decision/manifest refs.
4. **Idempotency:** applying the same `operation_ref + target_ref + asset_version` repeatedly must never delete unrelated objects.
5. **Current checks:** if the record changed version or ID was reused, targets must not delete the newer copy.
6. **No raw payloads:** never emit bodies/contacts/full attachments in events to avoid creating new copies.
7. **Audit outcomes:** targets report exact state; never log "completed" merely on command receipt.
8. **Retry-safe:** commands may arrive multiple times, out of order, or late after restore; consumers must process conditionally.

### Command Lifetimes and Idempotency Keys

Never rely solely on a **5-minute TTL** and drop commands if a target is unreachable longer: use queues/DLQs and ledgers to retain pending work. Simultaneously, prevent stale commands from deleting newer records sharing a reused ID. **Operation scope and version** provide essential safety over arbitrary TTLs.

## 16. Deletion Result Events and Status APIs

When a target processes a command, it should emit a **receipt containing concrete outcomes**, without embedding deleted data in the response.

~~~json
{
  "schema": "DeletionTargetOutcome:v2",
  "operation_ref": "delete-op-demo-042",
  "target_ref": "search-index",
  "tenant_ref": "tenant-demo-A",
  "asset_type": "SUPPORT_MESSAGE",
  "asset_version": 7,
  "outcome": "CONFIRMED_NOT_SERVABLE",
  "verification_method": "authorized_index_query",
  "attempt": 2,
  "occurred_at": "2026-12-01T00:01:00Z",
  "reason_code": "INDEX_DOCUMENT_REMOVED",
  "correlation_ref": "delete-trace-demo-042"
}
~~~

### Status API for Requesters

APIs may return **202 Accepted** upon authenticating/accepting an async request along with `operation_ref`, yet **202 does not mean data has been deleted**. A status endpoint may return:

~~~json
{
  "operation_ref": "delete-op-demo-042",
  "state": "PARTIAL",
  "in_scope_targets": 6,
  "managed_targets_confirmed": 4,
  "managed_targets_pending": 1,
  "targets_deferred_by_policy": 1,
  "external_follow_up": "PENDING_IF_REQUIRED",
  "message": "Request accepted; detailed outcomes are restricted by permissions."
}
~~~

**Target counts and names can themselves be sensitive metadata.** Responses for ordinary users should show **summarized statuses**, reserving detailed per-target/evidence views for authorized operators. Avoid exposing existence of other tenants' messages via unnecessary "not found" response differences.

### HTTP Semantics

- **202 Accepted:** workflow accepted for processing, not yet complete.
- **204 No Content:** use only when the endpoint finished its action per **its exact API scope**, never implying global physical purge if it only hid UI views.
- **404/403 or generic responses:** choose per security model to prevent ID enumeration; never confirm out-of-scope records.
- **409 Conflict / 423 Locked where appropriate:** may express hold/version conflicts, keeping external messages safe without leaking sensitive hold reasons.

**DELETE APIs should have idempotent business semantics**, though repeated calls need not always return the identical HTTP code; what matters is **never causing wrong side effects or broadening scope**.

## 17. SQL: Primary Deletes and Tenant/Version Guards

### 17.1. Storing Messages Keyed with Tenant Constraints

~~~sql
-- PostgreSQL-like SQL; illustrative schema, not a ready-made migration.
CREATE TABLE support_messages (
    tenant_ref VARCHAR(80) NOT NULL,
    conversation_ref VARCHAR(80) NOT NULL,
    message_ref VARCHAR(100) NOT NULL,
    sender_ref VARCHAR(100) NOT NULL,
    body_ciphertext BYTEA,
    body_encryption_version INTEGER,
    row_version BIGINT NOT NULL DEFAULT 1,
    lifecycle_state VARCHAR(24) NOT NULL DEFAULT 'ACTIVE',
    deleted_at TIMESTAMPTZ,
    PRIMARY KEY (tenant_ref, message_ref),
    CHECK (lifecycle_state IN (
      'ACTIVE', 'DELETE_PENDING', 'DELETED_LOGICAL', 'HELD'
    ))
);
~~~

A **logical tombstone** can keep tenant/message/version and state without retaining raw bodies. Yet under a valid hold, policy may require retaining ciphertext in a **restricted-access store** until hold release. Never write triggers that wipe an entire thread when the request targets a single message.

### 17.2. Transitioning to Non-Serving Before Purge

~~~sql
-- Run only after verifying actor, tenant, action, and lifecycle policy.
UPDATE support_messages
SET lifecycle_state = 'DELETE_PENDING',
    deleted_at = :trusted_now,
    row_version = row_version + 1
WHERE tenant_ref = :authorized_tenant_ref
  AND conversation_ref = :authorized_conversation_ref
  AND message_ref = :authorized_message_ref
  AND row_version = :expected_row_version
  AND lifecycle_state = 'ACTIVE';
~~~

**`Affected rows = 1` proves only the DB state transitioned.** Ordinary read queries must **filter `lifecycle_state`**, and caches/search must be invalidated. On 0 rows, handle **already deleted, version mismatch, wrong tenant, or concurrent update** per authorized reason codes—never retry with an unguarded `DELETE`.

### 17.3. Purging the Exact Record After Policy Recheck

~~~sql
-- Example physically deleting exact verified tenant/message/version.
DELETE FROM support_messages
WHERE tenant_ref = :authorized_tenant_ref
  AND conversation_ref = :authorized_conversation_ref
  AND message_ref = :authorized_message_ref
  AND row_version = :expected_delete_pending_version
  AND lifecycle_state = 'DELETE_PENDING';
~~~

**Never claim system-wide purge completed** merely because `DELETE` affected 1 row. Backups, replica lag, indexes, files, and external copies have distinct outcomes. Regarding order, designs should **persist durable deletion ledgers and outboxes before hard deletes** to avoid losing coordination state; never delete source references before building manifests/copy inventories.

### 17.4. Do Not Use Unsafe Deletes

~~~sql
-- NEVER use for scoped message deletion:
-- DELETE FROM support_messages WHERE message_ref = :id;
-- DELETE FROM support_messages WHERE tenant_ref = :tenant;
-- TRUNCATE support_messages;
~~~

These lack scope or sweep too broadly. Batch purges require **approved manifests, batch caps, tenant isolation, checkpoints, and reviews** to avoid deleting out of policy.

## 18. SQL: Deletion Ledger, Per-Target Status, and Outbox

Another illustrative schema keeping workflow and outcomes separate from message content:

~~~sql
CREATE TABLE deletion_operations (
    operation_ref VARCHAR(100) PRIMARY KEY,
    tenant_ref VARCHAR(80) NOT NULL,
    asset_type VARCHAR(60) NOT NULL,
    message_ref VARCHAR(100) NOT NULL,
    asset_version BIGINT NOT NULL,
    manifest_ref VARCHAR(100) NOT NULL,
    decision_ref VARCHAR(100) NOT NULL,
    policy_ref VARCHAR(100) NOT NULL,
    status VARCHAR(40) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL
);

CREATE TABLE deletion_target_outcomes (
    operation_ref VARCHAR(100) NOT NULL,
    target_ref VARCHAR(100) NOT NULL,
    tenant_ref VARCHAR(80) NOT NULL,
    outcome VARCHAR(40) NOT NULL,
    attempt_count INTEGER NOT NULL DEFAULT 0,
    verification_method VARCHAR(100),
    updated_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (operation_ref, target_ref)
);

CREATE TABLE deletion_outbox (
    outbox_ref VARCHAR(100) PRIMARY KEY,
    operation_ref VARCHAR(100) NOT NULL,
    target_ref VARCHAR(100) NOT NULL,
    command_type VARCHAR(100) NOT NULL,
    schema_version INTEGER NOT NULL,
    published_at TIMESTAMPTZ
);
~~~

**This deletion outbox stores only command metadata**; if versioned payloads are needed, store serialized commands **containing no raw bodies** under strict access controls. Real implementations need proper **FKs/indexes, tenant constraints, schema retention, leases/backoff, uniqueness/idempotency, transactional commits, encryption, access policies, and integrity**.

### Transactional Outbox Pattern

In the **same DB transaction**, persist **deletion intent/state** and **outbox records**. Outbox relays publish commands to brokers; if relays redeliver, consumers remain idempotent. Updating `published_at` after publishing can fail, causing duplicate dispatches—an expected behavior to **design for**, not a system bug.

### Consumer Inbox / Idempotency

Target workers can persist processed `operation_ref + target_ref + asset_version` and outcomes. When a command repeats:

- If already `CONFIRMED` for the exact scope, return the outcome **without deleting further data**.
- If still `PENDING`/`UNKNOWN`, inspect target state and **reconcile**.
- If asset version mismatches the current record, **do not delete newer versions**.
- If the command came from an untrusted source or wrong scope, **reject** and log a minimal security event.

Never claim "idempotency keys live forever" without a retention design; when ledgers expire, enforce **versioned tombstones, restore guards, or equivalents** preventing old replays while brokers/backups can still emit past data.

## 19. Spring Boot: Authorized Deletion Request Intake

The following illustrates an **application service** separating **authorization**, **lifecycle decisions**, **manifests**, **durable intent**, **dispatch**, and **auditing**. Code uses hypothetical abstractions to express responsibilities and **will not compile standalone** without type and infrastructure definitions.

### 19.1. Minimal Request DTOs

~~~java
package com.example.deletion;

public record DeleteMessageRequest(
    String conversationRef,
    String messageRef,
    String actionRef,
    String reasonCode
) {}

public record DeletionReceipt(
    String operationRef,
    String status,
    String correlationRef
) {}
~~~

**Never accept `tenant_ref`, `actor_ref`, `is_admin`, `approved`, or target SQL from clients and trust them.** Backends derive actor/tenant from session/workload identity and verify current conversation/message ownership and actions. Never copy message bodies into `reasonCode` or audits.

### 19.2. Application Service and Transactional Intent

~~~java
package com.example.deletion;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class DeleteMessageApplicationService {

    private final MessageDeletionAuthorization authorization;
    private final MessageLifecyclePolicy lifecyclePolicy;
    private final DeletionManifestPlanner planner;
    private final DeletionOperationRepository operations;
    private final DeletionOutboxRepository outbox;
    private final SafeDeletionAudit audit;

    public DeleteMessageApplicationService(
        MessageDeletionAuthorization authorization,
        MessageLifecyclePolicy lifecyclePolicy,
        DeletionManifestPlanner planner,
        DeletionOperationRepository operations,
        DeletionOutboxRepository outbox,
        SafeDeletionAudit audit
    ) {
        this.authorization = authorization;
        this.lifecyclePolicy = lifecyclePolicy;
        this.planner = planner;
        this.operations = operations;
        this.outbox = outbox;
        this.audit = audit;
    }

    @Transactional
    public DeletionReceipt requestDelete(
        TrustedActor actor,
        DeleteMessageRequest request
    ) {
        // Verified actor + tenant + conversation + message + action.
        AuthorizedMessageScope scope =
            authorization.requireCurrentPermission(actor, request);

        // Read trusted lifecycle/retention/hold state, not client flags.
        DeletionDecision decision =
            lifecyclePolicy.evaluateCurrent(scope);

        if (!decision.isEligibleForRequestedAction()) {
            audit.recordSafeDecision(scope, decision.reasonCode());
            return operations.recordDeferredOrDenied(scope, decision);
        }

        // Immutable plan: exact message version and owned copies.
        DeletionManifest manifest =
            planner.buildScopedManifest(scope, decision);

        // Persist operation and outbox records transactionally.
        DeletionReceipt receipt =
            operations.recordIntentIfAbsent(
                scope, decision, manifest
            );
        outbox.enqueueTargetsIfAbsent(
            receipt.operationRef(), manifest
        );
        audit.recordSafeDecision(scope, "DELETE_INTENT_RECORDED");
        return receipt;
    }
}
~~~

**Hypothetical abstractions:** `TrustedActor`, `MessageDeletionAuthorization`, `AuthorizedMessageScope`, `MessageLifecyclePolicy`, `DeletionDecision`, `DeletionManifestPlanner`, `DeletionManifest`, `DeletionOperationRepository`, `DeletionOutboxRepository`, `SafeDeletionAudit`. Production requires configuring **DB transaction managers, object/version constraints, idempotency keys, concurrency handling, and audit consistency**. If `audit.recordSafeDecision` writes to an external sink outside the DB transaction, do not assume atomic commit; consider a dedicated **audit outbox** or transaction-compatible ledger.

### 19.3. Controller Returning Accepted Instead of Promising Erased

~~~java
package com.example.deletion;

import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class DeleteMessageControllerExample {

    private final DeleteMessageFacade facade;

    public DeleteMessageControllerExample(DeleteMessageFacade facade) {
        this.facade = facade;
    }

    @DeleteMapping("/api/conversations/{conversationRef}/messages/{messageRef}")
    public ResponseEntity<DeletionReceipt> delete(
        @PathVariable String conversationRef,
        @PathVariable String messageRef
    ) {
        DeletionReceipt receipt =
            facade.requestWithVerifiedCurrentActor(
                conversationRef, messageRef, "DELETE_FOR_SELF"
            );
        return ResponseEntity.accepted().body(receipt);
    }
}
~~~

`DeleteMessageFacade` is a hypothetical abstraction. Real endpoints need **authentication, appropriate CSRF protection for cookie sessions, rate limiting, and object authorization**, and must reflect `DELETE_FOR_SELF` vs. `DELETE_FOR_ALL` semantics. **`202 Accepted`** means the workflow accepted the request, **not that all targets finished purging**.

### Important Point About Transactions

A DB transaction can persist **intent and outbox**, yet cannot span **message brokers, object storage, search, partner APIs, and device copies**. Never hold DB transactions open across network calls to targets, and never turn async exceptions into fake synchronous deletion successes.

## 20. Per-Target Deletion Consumers and Idempotency

Workers holding deletion privileges must verify **trusted producer, tenant, target, asset version, and operation policy** before acting. They must never execute raw SQL strings or arbitrary object keys supplied inside deletion commands.

### Illustrative Java Code

~~~java
package com.example.deletion;

import org.springframework.stereotype.Service;

@Service
public class SearchIndexDeleteWorker {

    private final VerifiedDeletionCommandVerifier verifier;
    private final DeletionInbox inbox;
    private final AuthorizedSearchIndex index;
    private final DeletionOutcomePublisher outcomes;

    public SearchIndexDeleteWorker(
        VerifiedDeletionCommandVerifier verifier,
        DeletionInbox inbox,
        AuthorizedSearchIndex index,
        DeletionOutcomePublisher outcomes
    ) {
        this.verifier = verifier;
        this.inbox = inbox;
        this.index = index;
        this.outcomes = outcomes;
    }

    public void handle(DeleteMessageCommand command) {
        VerifiedTargetDeleteScope scope =
            verifier.requireValidCommandForTarget(
                command, "search-index"
            );

        // Claim by operation + target + version. Duplicate is safe.
        DeletionClaim claim = inbox.claimOrReadExisting(scope);
        if (claim.isAlreadyVerified()) {
            outcomes.publishExistingSafeOutcome(scope, claim);
            return;
        }

        // Verify the indexed document belongs to this exact scope
        // and do not delete a new document with a reused identifier.
        IndexDeletionOutcome result =
            index.deleteAuthorizedVersion(scope);

        inbox.recordScopedOutcome(scope, result);
        outcomes.publishSafeOutcome(scope, result);
    }
}
~~~

**Hypothetical abstractions:** `VerifiedDeletionCommandVerifier`, `DeletionInbox`, `AuthorizedSearchIndex`, `DeleteMessageCommand`, `VerifiedTargetDeleteScope`, `DeletionClaim`, `IndexDeletionOutcome`, `DeletionOutcomePublisher`. Real systems must handle **database claim transactions, retries, consumer concurrency, service failures, message ordering, and token/command integrity**.

### Do Not Treat "Not Found" as Sufficient in Every Case

If an index document **does not exist** at the target, the outcome may be `NOT_APPLICABLE` or `CONFIRMED_NOT_SERVABLE` given evidence and current index state. Yet if the document gets **rebuilt from source/old events right afterward**, durable deletion fails. Enforce **source tombstones, replay guards, and reindex policies**.

### Failures While Publishing Outcomes

If an index was deleted yet sending the acknowledgment failed, the command retries. An idempotent worker must **reconcile index state** and return an equivalent outcome rather than deleting uncontrollably or marking the target permanently failed. Wherever exactly-once semantics are claimed within a scope, clearly state **the exact boundary**—never claim exactly-once across all storage and networks.

## 21. Kafka Tombstones: Delete Markers Do Not Mean Immediate Erasure

In a **Kafka log-compacted topic**, a record with a **non-null key** and a **null value** is commonly called a **tombstone**. It signals that the key's value was deleted in the **compacted view**, instructing consumers/materialized states to drop the key too. **Tombstones do not guarantee old record bytes vanish instantaneously from log segments or backups.**

### Logical Example

~~~text
topic: message-current-state
key: tenant-A/message-demo-042

offset 100: value={message_state_version: 5, status: ACTIVE}
offset 115: value={message_state_version: 6, status: ACTIVE}
offset 130: value=null    <-- tombstone for this key

Consumer materialized view:
  remove key tenant-A/message-demo-042
~~~

**This is an illustrative representation**; putting raw phones/emails in keys is discouraged. In real Kafka deployments, tombstones follow specific semantics under `cleanup.policy=compact`, tombstone retention (`delete.retention.ms`), and compactor behavior. Check your exact deployment version/configs; **never rely on tombstones to meet immediate backup deletion requirements**.

### Four Limitations to Understand

1. **Compaction is asynchronous:** old records can remain in logs until segments meet compaction criteria.
2. **Offline consumers/replays:** lagging consumers or ones mishandling tombstones can retain stale state.
3. **Other topics are unaffected automatically:** consumers that copied raw messages to separate topics/snapshots/search/analytics need explicit deletion commands at those targets.
4. **Keys/headers/metadata:** tombstones delete a key's value from views, without protecting sensitive data recorded inside keys, headers, or broker logs.

### Topic Retention vs. Compaction

- **Retention-based deletion** expires whole segments by configured time/size; it cannot immediately delete a single business message by arbitrary key.
- **Log compaction** retains the latest state per key plus tombstones; it does not guarantee physical erasure within a fixed SLA unless backed by operational evidence.
- **`DeleteRecords` or administrative topic deletion** carries broader scope affecting many records/consumers; never use as the default answer for deleting one business message.

**Tombstones are one element of deletion propagation design**, not complete proof of data deletion everywhere.

## 22. Queues, Retries, DLQs, and Other Message Brokers

Not every broker shares Kafka tombstone semantics. In **work queues**, messages flow through **delivery, acknowledgment, visibility/leases, retries, and dead-letter queues**.

### Queue Acknowledgment Is Not Business Deletion

When a worker **acks** a command off a queue, the broker may stop redelivering it per delivery semantics; **it does not prove the business object was deleted**. Conversely, deleting a message **from a queue** may only drop a **pending event**, leaving data intact in DBs, search, or recipients.

### Common Issues

| Situation | Risk | Mitigation |
| --- | --- | --- |
| **Ack before target deletion succeeds** | Lost command; target retains data. | Durable inbox/outbox, ack post-processing or recovery ledger. |
| **Multiple retries** | Double side effects or deleting newer versions. | Idempotency and version-bound target operations. |
| **DLQ lacking retention** | Deletion metadata/payloads linger; commands stall. | DLQ owners, alerts, access controls, TTL, and redrive runbooks. |
| **Out-of-order messages** | Old event rewrites content after tombstone. | Version gating, deletion ledger/source state, replay controls. |
| **Replaying raw events** | Recreates deleted content in caches/indexes. | Consumers check current deletion state before materializing. |
| **Queue holds raw message bodies** | Delete command creates a new PII copy. | Opaque refs + target scope; fetch authorized details when needed. |
| **Broker backup restore** | Delete commands lost; old content resurrects. | Restore reconciliation and durable ledgers. |

### Backoff and Poison Messages

If a target is unavailable, use **bounded retries, jittered exponential backoff where appropriate, alerts, and DLQs**, avoiding retry storms. Commands with invalid schemas or tenant mismatches usually require **quarantine/rejection and security review**, not endless retries like transient network errors.

### Never Purge a Queue to Delete One Business Record

Purging a queue can **drop commands for other records** and break workflows. Business message deletion must go through **manifests and per-target deletions**, never broad administrative queue purges for one record.

## 23. Search Indexes, Caches, Previews, and Embeddings

A message can be **indexed, excerpted, embedded as vectors, cached, or summarized**. Deleting the DB row while search still returns snippets is a **cross-lifecycle deletion failure**.

### Representations Requiring Inventory

| Derived Target | Example | Appropriate Verification |
| --- | --- | --- |
| **Full-text index** | Documents with body, subject, keywords. | Delete by document ref/version; query/index admin evidence. |
| **Autocomplete/snippets** | Excerpts revealing message content. | Rebuild/invalidate from source post-delete; test with synthetic markers. |
| **Redis/application cache** | Message DTOs, conversation timelines, permission decisions. | Invalidate tenant/conversation/message keys; verify cache misses. |
| **CDN/HTTP cache** | Chat responses, attachment previews. | Purge exact keys/paths and cache headers, not implicit TTLs alone. |
| **Vector database/embeddings** | Vectors linked to message sources, metadata, chunks. | Delete/update per `source_ref`/chunk lineage; verify search returns no stale text. |
| **AI-generated summaries** | Conversation summaries quoting deleted messages. | Identify derived parts containing deleted content; redact/delete/rebuild per policy. |
| **Notification previews** | Text in in-app inboxes or push histories. | Delete managed copies; document provider/device limits. |
| **Analytics materialized views** | Message/participant fields or counts. | Recompute/adjust per policy; preserve independent aggregates if unneeded to delete. |

### Embeddings Are Not Harmless by Default

Embeddings can retain source signals or allow inference alongside metadata/queries. Never treat vectors as **anonymous** or retainable indefinitely after the original message is deleted. Enforce policies on **lineage, key/chunk identifiers, retention, updates/deletes, and stale-serving tests**.

### Cache Key / Tenant Isolation

A cache key `message:42` shared across tenants risks wrong deletions or cross-tenant leaks. Use **tenant-aware opaque keys** avoiding raw emails/phones. Purge by `message_ref + tenant + version` as needed; never call **flush-all** to delete one user's message.

### Read Repair and Stale Data

As soon as primary state enters `DELETE_PENDING`, public endpoints should **stop returning the message** per approved semantics. If a cache miss reads a lagging replica and re-caches the message, enforce a **deletion guard** and version check on read paths to stop resurrection.

## 24. Attachments, Thumbnails, Object Versions, and Shared References

Attachments can exist in **object storage, preview renderers, thumbnail services, virus-scanning caches, signed URLs, CDNs, backups, and downloaded copies**.

### One Attachment May Be Shared by Multiple Messages

If a system uses **content-addressed/deduplicated storage**, two messages may reference the same object. Deleting the attachment when message A is deleted can break message B while B still has valid retention. Therefore:

1. Resolve **ownership and reference graphs** before purging.
2. Remove the **deleted message's reference** within scope.
3. Delete the shared object only when **zero valid references remain** and object retention/holds allow.
4. Handle **object versions, replicas, thumbnails, previews, and indexes**.
5. Revoke **managed access tokens/URLs** without claiming prior downloads were deleted.
6. Record **per-object/per-target** outcomes and reconcile to avoid orphaned data.

### Signed URLs Do Not Replace Deletion

An expired signed URL stops new access through controlled paths, yet **does not delete object bytes** or recipient downloads. Conversely, deleting the main object while leaving a **public legacy version** risks content recovery. Enforce storage lifecycles and version-access permissions.

### Delete Files Without Downloading Them to Inspect

Workers should delete by **trusted object refs** and evidence rather than pulling full attachments into memory/logs merely to confirm existence. If content checks are required to resolve shared refs, do so via **metadata/lineage** inside trusted zones first.

### Filenames and URLs Can Also Be Sensitive

Avoid placing **customer emails, phone numbers, diagnoses, or ticket subjects** directly into object keys/paths; paths end up in access logs, audits, and backup listings. For deletion events, send only opaque object refs, never token-bearing URLs.

## 25. Email, SMS, Push, and On-Device Messages

**The same deletion promise cannot apply across every channel.** Once a message leaves the application toward **email, SMS, push providers, operating systems, or user devices**, it may sit beyond direct source control.

| Channel | What Source Can Do | Cannot Guarantee Automatically |
| --- | --- | --- |
| **In-app chat** | Hide/delete managed records/views, invalidate caches, notify clients. | Screenshots or offline copies saved by recipients. |
| **Managed internal email** | Process mailboxes/retention per authority, archives, and holds. | Recall all externally forwarded copies and every synced client. |
| **External email** | Request recipient deletion, revoke portal links if used, coordinate per contract. | Guaranteed deletion across every recipient inbox/backup. |
| **SMS** | Delete application logs/inbound records; request provider handling per contract if feasible. | Delete delivered SMS on someone else's phone. |
| **Push notification** | Delete in-app notifications and restrict future pushes. | Execute deletion inside all OS notification centers or screenshots. |
| **Partner webhooks/events** | Send authenticated deletion notices, collect outcomes. | Consumer execution without enforcement/contracts/evidence. |

### "Recall Message" Requires Technical Conditions

Some apps provide **recall / delete for everyone**, yet semantics depend on app state, device connectivity, offline states, and copies made. Never document full endpoint erasure unless **real controllability and testing** prove it.

### Deleting Content While Keeping Limited Evidence

For complaints/incidents, retaining a **scoped audit event/case evidence** per separate policy may be needed. If original content must stay under a valid hold, **isolate permissions and purpose**—never leave plaintext in general chat logs for "investigative convenience."

## 26. Backups, Snapshots, and Anti-Resurrection Restores

Backups rarely support immediate per-message deletion across every historical snapshot; many snapshots are immutable during retention. Build a **deletion/reconciliation plan** rather than claiming "deleted from all backups" without evidence.

### Four Control Layers

1. **Live data:** stop serving messages promptly per action/policy semantics.
2. **Replicas/search/caches:** invalidation, tombstones, eventual consistency bounds, and monitoring.
3. **Backups/snapshots:** lifecycle, encryption/key retention, restore permissions, and expiry when eligible.
4. **Restore:** apply **current deletion ledgers/tombstones and policies** before opening restored data to APIs or consumers.

### Restore Scenario

~~~text
T0  MSG-042 exists in primary DB and backup snapshot S1.
T1  Retention ends; deletion operation DEL-042 is approved.
T2  Primary + search purged; source ledger holds tombstone v7.
T3  An incident forces restoring from snapshot S1.
T4  Replaying data without applying DEL-042 lets MSG-042 reappear.
T5  Restore pipeline replays current deletion ledger/guards,
    keeping message hidden and purging recovered targets.
~~~

### Required Practices

- **Deletion ledgers** must survive/reconcile across disaster recovery for as long as needed, never depending solely on old backups.
- On restore, **never expose public endpoints before reapplying current permission/deletion states** per plan.
- Test **restoring backups containing a deleted message** using synthetic fixtures.
- If backups contain PII past permitted retention, owners need justified **expiration/purge/key handling schedules**.
- **Never copy production snapshots to staging** bypassing classification, masking, and purpose.
- Never treat deleting a single encryption key as a cure-all when that key protects many valid records.

### Do Not Abuse DELETE Requests to Wipe Anti-Fraud Audits

Restores require accurate **deletion state**, yet need not erase all metadata evidence serving independent retention purposes. Audits and deletion ledgers require their own **permissions/retention**, protected from arbitrary user-API destruction.

## 27. Cryptographic Erasure: When Applicable and Its Limits

**Cryptographic erasure** can make encrypted data unreadable if **required key material is destroyed/rendered inaccessible**, yet works only when technical conditions are proven.

### Conditions to Evaluate

| Condition | Why Important |
| --- | --- |
| **Data truly encrypted strongly and comprehensively across target copies** | Plaintext logs/exports remain untouched by key deletion. |
| **Appropriate DEK scope** | Destroying a key protecting other retained messages breaks valid data. |
| **No remaining usable DEK/KEK copies** | Cached/plaintext keys, key backups, replicas, or escrow may exist. |
| **No alternate decryption paths** | Partners with raw plaintext or another key can still read. |
| **Key destruction is practically irreversible on the platform** | Disabled keys/revoked grants can be re-enabled; not equivalent to destruction. |
| **Retention/holds satisfied** | Must not destroy data under active retention obligations. |
| **Appropriate audit evidence** | Logs key scope, operation outcome, and limits without logging raw keys. |

### Revoke, Rewrap, and Rotate Differ

- **Revoke KMS Decrypt grant:** limits new key calls; doesn't necessarily stop already-unwrapped local DEKs.
- **KEK rewrap/rotation:** changes the wrapping layer; doesn't neutralize an already-exposed DEK.
- **DEK rotation/re-encrypt:** creates a new DEK for ciphertext; carries cost and version management.
- **Key destruction:** can aid erasure when scope/copies/restores align; unsuitable for single-message deletion under shared DEKs.

### Place Crypto-Erasure at the Right Layer

If a message has its **own DEK, zero plaintext copies, no shared key dependencies, and verified key destruction**, crypto-erasure can form part of the deletion strategy. In practice, **metadata/index/cache/attachment/recipient copy cleanup** is still required—never call it system-wide deletion when evidence is incomplete.

## 28. Deletion Notices for Partners and External Copies

When messages were shared with partners/consumers, the source system can emit **deletion notices** per contract. Notices are not arbitrary delete commands pushed over public endpoints.

### Downstream Deletion Notice Contract

~~~json
{
  "schema": "DownstreamDeletionNotice:v1",
  "notice_ref": "notice-demo-042",
  "deletion_operation_ref": "delete-op-demo-042",
  "recipient_ref": "approved-partner-demo-01",
  "source_asset_ref": "support-message-share-demo",
  "tenant_scope_ref": "tenant-demo-A",
  "shared_copy_ref": "recipient-copy-demo-042",
  "source_asset_version": 7,
  "required_action": "STOP_PROCESSING_AND_DELETE_IF_ELIGIBLE",
  "purpose_ref": "approved_case_processing",
  "issued_at": "2026-12-01T00:00:00Z",
  "acknowledgment_required": true,
  "correlation_ref": "delete-trace-demo-042"
}
~~~

Notices must travel over **authenticated, signed/verified channels where appropriate**, binding trusted **recipient identity and `copy_ref`**; never ask partners to return raw copies to prove deletion.

### Outcomes to Distinguish

| Downstream Status | Meaning |
| --- | --- |
| **NOTICE_SENT** | Source sent notice; unconfirmed if partner received. |
| **NOTICE_ACCEPTED** | Recipient gateway accepted; unconfirmed if deleted. |
| **DELETION_SCHEDULED** | Partner scheduled per retention/holds with review date. |
| **DELETION_ACKNOWLEDGED** | Partner confirmed deletion within defined scope. |
| **DEFERRED_WITH_REASON** | Valid retention/hold basis needing review. |
| **NO_VERIFIABLE_ACK** | Insufficient evidence; never assume success. |
| **OUT_OF_DIRECT_CONTROL** | Offline copies/devices outside source enforcement. |

### Copy Registries and Onward Sharing

A message may be **forwarded/quoted/exported** to further recipients. Where contracts allow conditional onward sharing, track **recipient chains/copy ownership** or follow-up mechanisms. Where sources lack full visibility, state **practical limits** clearly rather than claiming global deletion.

### Never Let Deletion Notices Leak Data

Never put **message bodies, raw phones/emails, full participant lists, or attachments** into notices. Opaque refs can still be sensitive metadata; enforce **classification, IAM, TLS, retention, and logging minimization** on notice channels.

## 29. Policy-as-Data for Delete Message

A **deletion policy** must specify **action semantics, actor authority, retention gates, target coverage, evidence, and timing**. The YAML below illustrates governance; it **grants no rights and executes no deletion by itself**.

~~~yaml
policy_id: scoped_message_deletion
policy_version: 3
service_name: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
owners:
  data: messaging_data_owner
  security: data_protection_team
  application: messaging_platform
  retention: records_lifecycle_owner
default_decision: deny
asset_scope:
  types:
    - SUPPORT_MESSAGE
    - IN_APP_CHAT_MESSAGE
    - MANAGED_NOTIFICATION
  environments:
    - production
actions:
  DELETE_FOR_SELF:
    require_authenticated_participant: true
    physical_erasure_implied: false
    scope: actor_specific_view_or_copy
  DELETE_FOR_EVERYONE_WHERE_MANAGED:
    require_authorized_sender_or_moderation_case: true
    check_current_conversation_policy: true
    no_guarantee_for_external_offline_copies: true
  PURGE_AFTER_RETENTION:
    require_trusted_retention_workload: true
    require_retention_eligibility: true
    prohibit_purge_while_valid_hold_applies: true
required_checks:
  - authenticated_actor_or_workload
  - trusted_tenant_conversation_and_message_scope
  - permitted_action_for_current_actor
  - current_message_version
  - approved_retention_and_processing_conditions
  - legal_or_investigation_hold_check
  - source_and_derived_copy_inventory
  - no_non_overridable_prohibition
manifest:
  immutable_after_decision: true
  include_targets_from_trusted_inventory: true
  limit_to_authorized_tenant_message_and_version: true
  exclude_raw_message_body: true
  include_owned_attachments_and_previews_if_applicable: true
execution:
  durable_intent_and_transactional_outbox: required
  trust_and_schema_validation: required
  target_inbox_idempotency: required
  target_result_tracking: required
  retry_with_backoff_and_escalation: required
  fail_closed_on_unknown_actor_scope_or_policy: true
  prevent_replay_resurrection: true
  prohibit_unbounded_bulk_delete: true
evidence:
  minimum_target_result:
    - target_ref
    - operation_ref
    - asset_version
    - outcome
    - verification_method
    - occurred_at
  store_raw_content: false
  store_raw_keys_or_credentials: false
  audit_retention_ref: approved_deletion_evidence_schedule
copy_lifecycle:
  source_logical_visibility: immediate_after_accepted_transition_if_policy
  managed_cache_and_index: scoped_invalidation_and_verification
  attachments: owner_and_shared_reference_aware
  backups: approved_retention_and_restore_reconciliation
  external: contract_based_notice_ack_and_scope_limitation
review_triggers:
  - new_message_type_or_attachment_storage
  - new_search_or_embedding_pipeline
  - recipient_or_partner_changed
  - retention_or_hold_policy_changed
  - broker_or_backup_configuration_changed
  - repeated_deletion_target_failures
  - data_leak_or_replay_resurrection_incident
~~~

### Mapping Policy to Enforcement Points

| Policy Concern | Where Enforcement Must Live |
| --- | --- |
| **Actor/action** | Authentication + application authorization + trusted service roles. |
| **Tenant/message/version** | Domain services, repository queries, deletion manifests, consumer verifiers. |
| **Retention/hold** | Lifecycle/policy service backed by current state sources. |
| **Durable deletion intent** | DB transactions with outboxes/ledgers. |
| **Target execution** | DB/search/cache/object/broker/partner-specific workers. |
| **Idempotency/replay** | Inbox/operation ledgers, tombstone/version checks, restore reconciliation. |
| **Audit** | Safe per-target events/ledgers with protection and retention. |
| **External copies** | Recipient registries/contracts, notices, acknowledgments, limitations. |

**Having `fail_closed` or `store_raw_content=false` in YAML does not prove the system enforces it.** Verify via **contract tests, source inspection, runtime audits, and drills** along each path.

## 30. Deletion Auditing: Proof Without Retaining Content Meant to Be Deleted

A core challenge is **proving deletion without writing the deleted data** into logs/audits. The solution is retaining **minimal references, decisions, target outcomes, timings, and verification methods**, excluding raw bodies/attachments.

### Illustrative Event

~~~json
{
  "event_ref": "deletion-audit-demo-042",
  "operation_ref": "delete-op-demo-042",
  "decision_ref": "authorized-delete-decision-demo-042",
  "actor_ref": "retention-worker-demo-02",
  "workload_ref": "messaging-deletion-coordinator",
  "tenant_scope_ref": "tenant-demo-A",
  "asset_type": "SUPPORT_MESSAGE",
  "message_ref": "message-demo-042",
  "asset_version": 7,
  "policy_ref": "scoped_message_deletion:v3",
  "action": "PURGE_AFTER_RETENTION",
  "target_ref": "attachment-store",
  "outcome": "PHYSICAL_PURGE_CONFIRMED",
  "verification_method": "managed_object_version_inventory",
  "correlation_ref": "delete-trace-demo-042",
  "occurred_at": "2026-12-01T00:02:00Z"
}
~~~

**All IDs are fake.** References and timestamps can still link to individuals/sensitive activities. Therefore, audits need dedicated **classification, IAM, encryption, integrity, retention, and deletion schedules**; never treat audit metadata as public data.

### Never Use One Target's Audit to Conclude for All Targets

A DB log saying `DELETE affected 1 row` does not prove Search, Cache, Attachments, or external recipients deleted. A Kafka `tombstone` does not verify a downstream vector DB deleted chunks. A target returning `HTTP 202` proves only request acceptance per endpoint semantics, not completed purge.

### Evidence Differs by Target

| Target | Usable Evidence | Limitations |
| --- | --- | --- |
| **Primary DB** | Scoped row state/readback/query, operation ID. | Physical pages/backups not automatically proven. |
| **Search index** | Index query by `source_ref`/version returns no content. | Snapshots/segments/reindex paths remain separate. |
| **Cache** | Key invalidation/miss, TTL policy. | Replicas/other caches/prior client memory. |
| **Object storage** | Object/version listing/access tests, lifecycle job receipts. | External downloads and separate storage backups. |
| **Broker** | Tombstone processed, topic retention/consumer offsets. | Raw records may persist in log segments/backups. |
| **Partner** | Scoped deletion acknowledgment or contractual report. | Does not guarantee all offline device copies deleted. |
| **Backup** | Snapshot lifecycle/restore tests/ledger reconciliation. | Never assume instant purge for immutable backups. |

### Data Minimization for Security Evidence

Never print full **message bodies, emails/phones, PII-laden filenames, access tokens, key material, or unneeded ciphertexts** into stack traces, traces, dead-letter payloads, or incident tickets. If raw evidence is validly required for a case, store it in a **separate store with approval, purpose, and retention**, never general application logs.

## 31. Metrics and SLOs: Tracking Real Deletion Progress

**Counts of DELETE APIs returning 200/202** do not measure lifecycle-wide deletion effectiveness. Track from intake through target outcomes, including **unknown and deferred** items.

| Metric | Meaning | Must Not Infer |
| --- | --- | --- |
| **Deletion requests received** | Count by asset/action/tenant. | All valid or requiring hard delete. |
| **Authorization denial rate** | Share denied due to actor/scope/policy. | Attack confirmed solely from deny count. |
| **Eligible vs. held/deferred** | Cases deletable vs. validly retained. | Valid hold grants free reuse of raw data. |
| **Managed target coverage** | Targets inside inventory/manifest vs. total known targets. | Zero shadow copies outside inventory. |
| **Logical non-servability latency** | Time from decision until API/index stops serving content. | Physical bytes were erased. |
| **Target purge latency** | Time to confirmed physical purge per target evidence. | Copies outside that target were purged. |
| **Pending/retry/DLQ age** | Whether incomplete delete commands sit too long. | DLQ items self-resolve. |
| **Tombstone consumption lag** | How far consumers processed deletion markers. | Broker log segments physically erased. |
| **Restore resurrection test coverage** | Whether old restores reapply ledgers. | All backups/copies covered if testing one snapshot. |
| **External deletion follow-up** | Notices/acks/pending/unverifiable copies. | Ack means all offline copies deleted. |
| **Over-retained deletion evidence** | Ledgers/logs/quarantine exceeding schedules. | Must keep raw data until audit finishes. |
| **Deletion outcome reconciliation** | Share of operations with full scoped outcomes. | 100% success despite missing evidence. |

### Illustrative Formulas

~~~text
managed_target_confirmation_rate =
    count(managed_targets_with_required_confirmed_outcome)
    / count(managed_targets_required_by_approved_manifests)

reconciled_operation_rate =
    count(operations_with_all_required_target_outcomes_reconciled)
    / count(eligible_operations_in_defined_cohort)

oldest_pending_age =
    now - min(created_at of pending_in_scope_operations)

logical_visibility_delay =
    timestamp(first_confirmed_nonservable_state)
    - timestamp(authorized_deletion_intent)
~~~

When the denominator is 0, report `NO_DATA`/`NOT_APPLICABLE` instead of 100%. Specify **scope, time window, target set, evidence method, and known gaps**. For unverifiable external copies, report `PARTIAL`/`UNKNOWN` rather than forcing them into completion metrics.

### SLOs Must Bind to Accurate States

You can set separate SLOs for **stopping content serving in the app within a window** and **deleting managed targets on schedule**. **Backup expiry** or **external recipient follow-up** may follow different timelines and must not be hidden behind a generic "done" status.

## 32. Failure Modes, Security Incidents, and Safe Behavior

Deletion can be irreversible; a forged or overly broad deletion command is as dangerous as a data leak. Systems must therefore **guard against unauthorized destruction** while **avoiding over-retention**.

### Failure and Response Table

| Scenario | Right Response Direction |
| --- | --- |
| **User lacks object permission** | Deny, do not delete; response reveals no other tenant's messages. |
| **Forged delete command** | Reject at consumer, audit source/scope, treat as security event. |
| **Missing retention policy** | Hold/review; never hard-delete on guesses or retain forever unowned. |
| **Active legal hold** | Defer/restrict exact hold scope; preserve evidence. |
| **Manifest missing derived target** | Flag coverage gap; update inventory/plan and remediate. |
| **Primary DB deleted, outbox unpublished** | Relay/retry from durable outbox; never lose deletion intent. |
| **Duplicate command** | Idempotency check; never delete newer messages sharing an ID. |
| **Out-of-order events** | Version/tombstone guards block re-materializing stale content. |
| **Search unavailable** | Backoff retries, mark `PARTIAL`; enforce read-path non-servable guard. |
| **Object storage version-delete error** | `PARTIAL` outcome, retry/escalate; never claim full purge. |
| **Unowned growing DLQ** | Alert, manual review, controlled redrive, retention policy. |
| **KMS/key unavailable** | Never skip auth or use hardcoded keys; pick target-fit method and report. |
| **Audit sink failure** | Durable metadata buffer/outbox or safe hold per risk policy; no raw logs. |
| **Partner fails to acknowledge** | External pending/unknown, contract follow-up, never mark success. |
| **Restore resurrects message** | Pause needed reads/egress, reapply ledger, investigate root cause. |
| **Out-of-scope bulk delete** | Halt jobs, contain affected records, protect evidence and incident/recovery workflow. |

### Runbook When a Deleted Message Reappears

1. **Contain** endpoints/reindexing consumers or jobs regenerating stale copies as needed.
2. **Identify the version and source** of reappearance: replica, search rebuild, event replay, backup restore, cache, or partner sync.
3. **Cross-check the deletion ledger/manifest:** operation, timing, actor/policy, target outcomes, and gaps.
4. **Prevent future resurrection** via tombstone/version guards before cleaning current state.
5. **Re-delete affected targets** within authorized scope, avoiding out-of-manifest bulk admin deletes.
6. **Assess audit/incident impact:** who was re-served the data, via which channels, and whether new copies formed.
7. **Fix the root cause:** ordering, replay, restore, key scope, failed events, races, or stale caches.
8. **Regression tests and evidence:** prove stale commands cannot recreate data and update target statuses truthfully.

### Never Use Incidents to Delete Evidence Improperly

An incident may require **containing a message holding a secret**, rotating tokens, and restricting access. Never delete all related logs/audits just to "wipe clean," because investigation may require preserving policy-compliant metadata/evidence. Focus on **isolation, minimization, and justified retention**.

## 33. Threat Model: Data Leakage and Destruction in Delete Pipelines

Delete pipelines carry two-way risk: **under-deleting** exposes/retains excess data; **over-deleting** destroys valid data or evidence.

| Threat | Scenario | Control |
| --- | --- | --- |
| **Unauthorized deletion** | Caller guesses message ID and deletes across tenants. | Per-object/tenant authorization, safe responses, audits. |
| **Privilege escalation via worker** | Caller tricks deletion service into using high-privilege DB admin. | Trusted manifests, producer verification, narrow IAM. |
| **Bulk/wildcard deletion** | Command targets "all messages." | Scope allowlists, batch approvals, hard safety checks. |
| **Stale deletion command replay** | Command v2 arrives after message ref reused for v5. | Asset/version binding, unique IDs, version guards. |
| **Deletion bypass** | Client hides UI while server serves via alternate API. | PEPs/read-path controls, deletion ledgers. |
| **Reconstruction** | Consumer replays old events after tombstone. | Tombstone/version-aware materialization. |
| **Sensitive deletion metadata** | Events place emails/phones in keys/logs. | Opaque refs, metadata minimization, ACLs/retention. |
| **Evidence tampering** | Operator marks `COMPLETED` despite target failures. | Role separation, protected audits, reconciliation. |
| **Backdoor retention** | Backups/exports/tests retain data indefinitely. | Copy inventory, schedules, delete/restore guards. |
| **Compromised recipient** | External copy isn't deleted or gets forwarded. | Recipient contracts, notices/acks, incident response, limit reporting. |
| **Concurrency race** | Edit/restore runs concurrently with purge. | Version checks, state machines, transaction boundaries. |
| **Mass-delete DoS** | Bot floods delete requests to disrupt workloads or destroy data. | Rate limits, permissions, quotas, anomaly detection. |

### Principle of Least Authority

The `search-index` target only needs permission to delete **governed documents within scope**, never DB or object-storage delete rights. **Attachment workers** should delete only objects verified for ownership/ref counts. **Retention coordinators** need decision/orchestration rights without necessarily reading every plaintext body.

### Separation of Duties and Break-Glass

For **high-impact bulk deletions**, require **independent approvers, change reviews, dry-run/manifest previews, rate caps, and monitoring**. If break-glass access is ever invoked to stop severe exposure, enforce **incident scope, expiry, post-event approval/review, and hard prohibitions**—never permanent delete-all grants.

## 34. Delete Message Test Matrix

Testing must cover **positive, negative, failure, consistency, timing, restore, and retention** cases. Use **synthetic fixtures**, never deleting real production content merely to prove code works.

| Group | Scenario | Expected Outcome |
| --- | --- | --- |
| **Delete own message** | Sender authorized to delete within valid scope. | Exact action semantics; operation/evidence recorded. |
| **Delete for me** | Recipient hides message in personal view. | Other participants' messages untouched if unauthorized. |
| **Delete for everyone** | Sender/moderator granted broader action. | Managed views handled; external offline copies not falsely promised erased. |
| **No authentication** | Caller lacks valid identity. | Denied; no command emitted. |
| **Wrong sender** | Participant tries deleting another's message. | Denied unless policy explicitly permits. |
| **Wrong tenant** | Tenant A submits Tenant B `message_ref`. | Denied before state mutation; zero metadata leaked. |
| **Wrong conversation** | Valid `message_ref` paired with mismatched `conversation_ref`. | Not deleted; no cross-thread changes. |
| **Missing object relation** | Caller outside conversation knows ID. | Denied. |
| **Admin out of scope** | Team A admin tries deleting Team B thread. | Denied by authority rather than trusting global roles. |
| **Active retention** | Message still under retention obligation. | Restricted/deferred per policy; not hard-purged against rules. |
| **Valid legal hold** | Record belongs to held case. | Held data preserved; minimal audit reason recorded. |
| **Hold released** | Hold lifted; retention expired. | Re-evaluated and workflow resumed per policy. |
| **Already deleted** | Identical request retried. | Idempotent; no unrelated records deleted. |
| **Stale row version** | Command targets v5 while record is v7. | v7 untouched; reconciled/denied properly. |
| **Message ID reused** | New object reuses string ID with new version/identity. | Unaffected by old delete commands. |
| **Duplicate commands** | Broker delivers identical command twice. | Consumer safe; consistent outcome. |
| **Out-of-order events** | `MessageUpdated v4` arrives after tombstone v7. | Raw message not re-materialized. |
| **One target unavailable** | DB deletes while search is down. | Workflow `PARTIAL`, retries/escalates; not full success. |
| **Outbox relay crashes** | Intent committed, message unpublished. | Relay recovers and dispatches; intent preserved. |
| **Outbox duplicate publish** | Publish succeeded, flag update failed. | Inbox idempotent; stays within scope. |
| **DLQ accumulated** | Target job fails repeatedly. | Alerts, owner, controlled redrive; commands not kept forever. |
| **Kafka compacted topic** | Tombstone sent for one key. | Materialized view drops key; log segments not claimed instantly purged. |
| **Kafka consumer lag** | Consumer goes offline then returns. | Reconciles deletes per retention/version without reviving stale copies. |
| **Non-compacted topic** | Retention-only topic carries business content. | Do not expect per-key tombstones to erase individual records immediately. |
| **Queue ack before success** | Worker acks then target fails. | Durable ledger/retries retain pending deletion. |
| **Cache race** | Cache miss reads lagging replica post-source-delete. | Read path / deletion guard blocks serving raw message. |
| **Search snippet** | Original doc deleted while snippet/index cache stays. | Snippet invalidated; query returns accurate state. |
| **Vector chunks** | Message produced multiple embeddings/chunks. | Derived entries deleted/adjusted per lineage. |
| **AI summary** | Summary quotes deleted message text. | Evaluated per policy and redacted/rebuilt; never silently leaked. |
| **Shared attachment** | Two messages reference one object. | Message A reference removed; object preserved while B uses it. |
| **Attachment versions** | File has multiple versions/thumbs/previews. | All in-scope versions processed. |
| **Link expires** | Signed URL expired while object remains. | File not reported purged if only access was revoked. |
| **Email outside org** | Message sent to external mailbox. | Source/managed targets cleared; external follow-up/limits explicit. |
| **Push device offline** | Client hasn't received deletion update. | Managed backend stops serving; offline devices/screenshots never promised erased. |
| **Secret accidentally sent** | Message holds fake flagged token. | Token rotated/revoked per runbook; deleting content alone deemed insufficient. |
| **Audit no raw body** | Fixture contains recognizable fake marker. | Marker absent from audits/logs/DLQs. |
| **Deletion metadata privacy** | Event key contains fake phone. | Test fails; replaced with opaque key/ref. |
| **Backup restore** | Restores snapshot predating deletion. | Current deletion ledger reapplied before serving. |
| **Backup immutable** | Snapshot cannot physically purge immediately per plan. | `DEFERRED_WITH_POLICY` + lifecycle evidence, no fake erase. |
| **Crypto-erasure shared DEK** | Key protects multiple valid messages. | Key preserved rather than destroying out-of-scope data. |
| **Partner acknowledgment missing** | Source sent notice; partner silent. | `EXTERNAL_PENDING`/`UNKNOWN`, never full success. |
| **Unauthorized deletion command** | Forged event sent to worker. | Rejected by producer IAM/trust and manifest scope. |
| **Bulk delete attempt** | Request targets all tenants or millions of records. | Authorization/change review/quotas block wildcards. |
| **Unknown derived target** | New search pipeline added without inventory. | Coverage gap reported; never claims deleted everywhere. |
| **Audit retention expires** | Ledger completed justified retention period. | Policy cleanup avoids reviving stale data. |
| **Temporary test data** | Staging fixtures and CI artifacts. | Cleaned in test env; zero prod impact or lingering real data. |

### Test Observations Must Come from Real Targets

A test checking `DELETE API returns 202` verifies only workflow intake. To prove outcomes, observe **primary readbacks, search, caches, object versions, queues/consumers, target ledgers, recipient statuses, and restore guards** fitting each target. Where an external copy cannot be observed, assert `NOT_VERIFIABLE` rather than faking PASS.

### Verify Zero Side Effects on Negative Cases

For unauthorized tests, assert not only HTTP status, but also **no DB state changes, no outbox rows, no deletion commands, no object deletes, and no raw PII in audits**. Executing an unauthorized `DELETE` and then returning `403` remains a critical bug.

## 35. Gherkin: Acceptance Criteria

~~~gherkin
Feature: Authorized and auditable deletion of messages

  Scenario: A participant can hide a message only for themselves
    Given a message belongs to a conversation with multiple participants
    And the requester is authorized for DELETE_FOR_SELF only
    When the requester deletes the message for themselves
    Then the requester's view is updated
    And other participants' authorized views remain unchanged
    And no global purge is reported

  Scenario: An unauthorized actor cannot delete another tenant's message
    Given tenant A's actor knows a message reference owned by tenant B
    When the actor submits a delete request for that reference
    Then the request is denied before any data mutation
    And no deletion command is emitted to downstream targets

  Scenario: A valid hold defers a physical purge
    Given an approved retention rule would otherwise purge the message
    But a valid specific hold still applies
    When the retention worker evaluates deletion eligibility
    Then physical purge is deferred for the held scope
    And the reason and next review are recorded with safe metadata
    And unrelated copies are handled according to their own policies

  Scenario: Deletion intent survives broker downtime
    Given the primary database can commit deletion intent and outbox
    And the broker is unavailable
    When an authorized deletion is requested
    Then a durable pending deletion operation remains
    And the outbox relay can dispatch it after recovery
    And the API does not claim every target is already purged

  Scenario: Duplicate commands are idempotent
    Given a target already processed deletion operation X for message version 7
    When the same trusted command is delivered again
    Then the target returns its existing scoped outcome
    And no unrelated record is deleted

  Scenario: An old command cannot delete a recreated message
    Given an old delete command targets version 5 of message M
    And the current message with reference M is a distinct version 9
    When the command reaches the target
    Then version and identity guards reject a destructive action on version 9
    And the result is recorded for reconciliation

  Scenario: A late event cannot recreate deleted content
    Given a durable deletion tombstone exists for message M version 7
    And the search consumer has applied the deletion
    When a delayed MessageUpdated event for version 4 is replayed
    Then the consumer does not reinsert the deleted message
    And the index remains nonservable for that content

  Scenario: Attachments use reference-aware deletion
    Given two valid messages refer to the same managed attachment object
    When one message is deleted
    Then only its authorized reference is removed
    And the attachment bytes are not destroyed while another valid reference remains

  Scenario: Search and previews follow source deletion
    Given a message body appears in search snippets and an in-app preview
    And its managed deletion is authorized
    When the target deletion workers finish
    Then the message is not returned by the managed source API
    And the affected search and preview targets no longer serve the content
    And their outcomes are recorded separately

  Scenario: Tombstone does not assert immediate physical erasure
    Given a Kafka compacted topic contains previous records for a message key
    When a tombstone for the key is published
    Then consumers apply the logical deletion according to their contract
    And the system does not claim all log segments and backups are instantly purged

  Scenario: External recipient follow-up is distinct from source deletion
    Given an external recipient previously downloaded a message transcript
    When the source completes deletion of managed targets
    Then the recipient is notified as required by contract
    And its acknowledgment or unknown state is tracked separately
    And deletion of offline copies is not claimed without evidence

  Scenario: Restore cannot resurrect a deleted message
    Given a backup contains a message that was deleted after the backup
    And the current deletion ledger records its deletion scope
    When the old backup is restored
    Then current deletion state is reconciled before serving data
    And the deleted message does not reappear in the active view

  Scenario: Deletion evidence does not preserve raw message content
    Given a synthetic message body includes a distinctive test marker
    When the deletion workflow executes and records outcomes
    Then audit and deletion command events contain only approved metadata
    And the test marker is not copied into general logs or dead-letter payloads
~~~

**These scenarios are acceptance criteria**, not assertions of already executed production tests. Implement corresponding test fixtures/observability using **test-environment synthetic keys and data**, never copying real production messages into CI.

## 36. End-to-End Scenario: Deleting a Message in a Multi-Tenant Support Platform

### 36.1. Context

A multi-tenant customer support platform stores:

~~~text
tenant_ref, conversation_ref, message_ref, message_version,
sender_ref, participant_refs, body_ciphertext, body_key_ref,
attachment_refs, created_at, edited_at, lifecycle_state,
retention_ref, hold_ref
~~~

Components:

- **Support API:** displays threads to customers and authorized agents.
- **Messages DB:** source copies, revisions, and lifecycle states.
- **Search + Vector Index:** search, chunking, and content summaries.
- **Redis + Preview Service:** timeline caching and excerpt previews.
- **Attachment Store:** objects, thumbnails, and versioning.
- **Broker:** update events, notifications, and deletion commands.
- **Email/Push Provider:** notifications sent to recipients.
- **Audit/Deletion Ledger:** decisions, outcomes, and retention evidence.
- **Backup/Disaster Recovery:** snapshots of DB, objects, and event state.
- **Partner Portal:** certain conversations exported/synced for approved purposes.

A customer requests **deleting message `M-DEMO-042`** because they accidentally sent **a simulated exercise auth code**. The message was already shown to a support agent, generated an attachment thumbnail, indexed into search, cached in an in-app notification preview, and included in a transcript export.

### 36.2. Flawed Initial Design

~~~text
DELETE /messages/M-DEMO-042
    -> DELETE FROM messages WHERE id = 'M-DEMO-042'
    -> return HTTP 200 "Deleted everywhere"
~~~

**Problems:**

1. Fails to check **tenant/conversation owner/actor**.
2. Ignores **retention and legal holds**.
3. Leaves **search, vector chunks, cache, attachments, previews, and exports** untouched.
4. Lacks a **deletion manifest/operation ledger**; loses state needed for reconciliation.
5. Broker can replay old `MessageCreated` and rebuild indexes.
6. Fails to distinguish **source-managed copies** from email/recipient offline copies.
7. Lacks evidence supporting "Deleted everywhere"—making an inaccurate promise.
8. Deleting an auth code from a message **does not invalidate the exposed code/token** if still usable.

### 36.3. Target Workflow

**Step A — Authenticate and classify request:** backend verifies requester belongs to tenant and holds exact permissions for message/case; determines `DELETE_FOR_EVERYONE_WHERE_MANAGED` vs. `DELETE_FOR_SELF`. Evaluates classification, retention, and holds. If it were a real secret, trigger **credential rotation/revocation + incident workflow**.

**Step B — Stop serving:** transition source state per policy to `DELETE_PENDING`/`DELETED_LOGICAL`, ensuring read endpoints stop returning the body within approved scope—including across replicas/caches.

**Step C — Build manifest:** capture opaque refs for **DB revisions, search docs, vector chunks, Redis keys, notification previews, attachment refs/versions, managed exports, backup schedules, and external follow-ups**.

**Step D — Durable commands:** in an outbox-backed transaction, write `operation_ref + target/asset version`; relays deliver commands to authorized workers.

**Step E — Per-target deletion:** each worker executes idempotently and returns `CONFIRMED_NOT_SERVABLE`, `PHYSICAL_PURGE_CONFIRMED`, `DEFERRED_BY_POLICY`, or `UNKNOWN`. Attachments undergo **shared-reference** checks; exports/offline recipients follow separate workflows.

**Step F — Reconcile:** track retries/DLQs, consumer replay guards, backup restore reconciliation, partner notices/acks, and body-free audit metadata.

**Step G — Report scoped outcomes:** users see accurate status such as **"Content is no longer displayed in managed application areas; external copies/sources are handled per applicable policies"** once verified, rather than "deleted from every device."

### 36.4. Sequence Diagram

~~~mermaid
sequenceDiagram
    actor U as Authorized requester
    participant API as Support API / Policy
    participant DB as Messages DB and ledger
    participant OB as Transactional outbox
    participant Q as Broker
    participant T as Target workers
    participant X as Search / Cache / Attachments
    participant R as Recipient follow-up
    participant AUD as Scoped outcome audit
    U->>API: Delete message M with action
    API->>API: Verify actor, tenant, relation and retention
    API->>DB: Write scoped deletion intent and visibility state
    DB->>OB: Commit target commands with the intent
    API-->>U: 202 Accepted, operation reference
    OB->>Q: Publish deletion commands
    Q->>T: Deliver target-specific command
    T->>T: Validate issuer, scope, version and idempotency
    T->>X: Delete/invalidate exact managed representation
    X-->>T: Target-scoped outcome
    T->>AUD: Record safe outcome, no plaintext
    T-->>Q: Acknowledge after durable processing
    T->>DB: Update operation/target status
    DB->>R: Issue recipient notice when required
    R-->>DB: Acknowledgment or pending/unknown
    U->>API: Get deletion operation status
    API->>DB: Read authorized summary
    API-->>U: Verified managed outcomes and pending limits
~~~

**This diagram is a conceptual model** and does not imply a single global transaction across **DB → outbox → broker**. Outbox rows commit **atomically with DB data**, while relays/consumers enforce idempotency; real flows may record audits at different points and use consumer inboxes.

### 36.5. Variants to Account For

| Variant | Handling |
| --- | --- |
| **Message under valid hold** | Never hard-purge against rules; isolate access per purpose and mark deferred. |
| **Agent wants to delete whole thread** | Never inherit rights from single-message deletion; require separate scope/authorization/approval. |
| **Shared attachment** | Never destroy data still legitimately referenced; remove only the applicable ref/copy. |
| **Search worker offline** | `PARTIAL` + retries and API read guards; never report all targets complete. |
| **Command v5 arrives after message v8** | Version/identity checks prevent deleting v8. |
| **Backup holds old message** | Restores apply tombstones/ledgers before public serving. |
| **Recipient took screenshot** | Cannot promise recall; handle incidents/communications per policy if needed. |
| **Delete audit past retention** | Retain evidence as needed per separate schedule, then clean up metadata on time. |

### 36.6. Indicators That the Problem Is Well-Solved

The system can answer: **who requested, which action, on which message/version, under which purpose/retention, which targets confirmed, which remain deferred, which external copies are unverifiable, and whether restores can resurrect data**. If it can only answer **"DELETE query ran"**, the design is incomplete.

## 37. Hands-On Exercise: Delete Message in a Multi-Tenant Booking Platform

### 37.1. Problem Statement

A booking platform features chat among customers, support staff, and service providers. Each message includes:

~~~text
message_ref, tenant_ref, conversation_ref, sender_ref,
participant_refs, body, attachment_refs, message_version,
created_at, last_edited_at, lifecycle_state,
retention_ref, hold_ref
~~~

Infrastructure includes **PostgreSQL, Redis, compacted and non-compacted Kafka topics, Search Index, Vector Store, Object Storage, Push Provider, Audits, Backups, and a Partner API**. Messages may contain **phone numbers, addresses, free-text notes, or mistakenly pasted secrets**. The system offers **Delete for me, Delete for everyone, and Auto-delete after retention**.

Current flawed design:

~~~text
1. DELETE /messages/{id} checks only the USER role.
2. SQL DELETE filters only message_ref, without tenant filtering.
3. API immediately returns "erased everywhere".
4. If the search worker errors, the system ignores it.
5. Kafka events carry the entire message body "so consumers know what to delete".
6. On error, workers retry without version checks.
7. Cache stores full DTOs keyed solely by message_ref.
8. Attachments are deleted even when another message still references them.
9. Push notifications carry raw preview snippets with no copy map.
10. Audit saves the entire body before DELETE.
11. Restoring an old backup makes deleted messages reappear.
12. Retention holds are just a frontend checkbox.
13. DLQ lacks owners or retention.
14. An admin can TRUNCATE the whole table for "fast cleanup".
~~~

### 37.2. Learner Tasks

1. Distinguish the three actions `DELETE_FOR_SELF`, `DELETE_FOR_EVERYONE_WHERE_MANAGED`, and `PURGE_AFTER_RETENTION`, along with their permissions.
2. Draw the message **data map** from DB through search, vectors, Redis, attachments, push, Kafka, exports, partners, and backups.
3. Identify **classification/retention/holds** checked for messages and each copy.
4. Write a **deletion request contract** using only references, actions, and reason codes; resolve actor/tenant reliably.
5. Explain why role `USER` cannot replace per-message/tenant/conversation authorization.
6. Design an **immutable deletion manifest** bound to message version, owned attachments, and derived targets.
7. Build a **state machine** separating requested, authorized, deferred, in progress, partial, confirmed, and external pending.
8. Describe **transactional outboxes** and why Kafka events shouldn't publish before DB intent commits without a consistency strategy.
9. Design a **consumer inbox** with idempotency by operation + target + asset version.
10. Explain **Kafka tombstones** under log compaction and their limits regarding physical erasure.
11. Write **SQL tenant/version guards** for state transitions and purges; avoid `DELETE` lacking `WHERE tenant`.
12. Write a **Spring service** checking policies before issuing commands, plus a **target worker** validating trusted producers.
13. Design **search/vector/cache deletion** using lineage; stop stale data from reappearing on index rebuilds.
14. Handle **shared attachments** and storage object versions/thumbnails/ref counts.
15. State capabilities/limits when deleting **emails, push notifications, and recipient offline copies**.
16. Propose a **copy/target outcome ledger** storing no raw bodies while supporting reconciliation.
17. Design a **backup restore guard** blocking resurrection of deleted messages.
18. Evaluate **crypto-erasure** under shared DEKs vs. per-message DEKs.
19. Create **at least 15 test cases**, including wrong tenant, holds, duplicate/out-of-order commands, cache races, missing search targets, shared attachments, replays, and restores.
20. Define **metrics/SLOs** for non-servable latency, managed target confirmation, pending DLQs, and external follow-up.
21. Write an **incident runbook** when a deleted message reappears in search.
22. Propose **post-checks on admin/bulk deletes** and guards against unauthorized mass deletion.

### 37.3. Reference Guidance

| Use Case | Decision | Scope |
| --- | --- | --- |
| **Recipient chooses Delete for me** | Hide that recipient's view/copy. | Other participants' messages untouched. |
| **Sender chooses Delete for everyone** | If policy permits, delete/hide managed copies and derivatives. | Never guarantee erasing recipient screenshots/offline/downloads. |
| **Retention worker purge** | Delete after purpose/retention ends and no valid holds apply. | Target manifest, object versions, indexes, caches, backup plans. |
| **Message holds secret** | Contain/rotate token and delete per scope. | Deleting the message alone never revokes an exposed secret. |
| **Search rebuild** | Check deletion ledger/version before materialization. | Never re-insert tombstoned messages. |
| **External partner transcript** | Send authenticated deletion notice if contract requires. | Track acks/unknowns; never claim offline copies deleted. |

### 37.4. Evaluation Criteria

A strong solution is **never just a `DELETE` query**. It must demonstrate **accurate actor/message/tenant scoping, retention/holds, per-target deletion, idempotency, anti-resurrection, body-free audits, secret protection, external recipient accountability, and verifiable outcomes**.

## 38. Anti-Patterns to Avoid

| Anti-Pattern | Consequence | Fix |
| --- | --- | --- |
| Deleting UI and reporting "permanently deleted." | Backend/copies persist. | Describe exact action and separate target outcomes. |
| Treating `deleted=true` as physical purge. | Over-retention. | Purge pipeline and readback/retention evidence. |
| `DELETE` API keyed solely on message ID. | Cross-tenant/IDOR. | Tenant/conversation/actor/action/version checks. |
| Read access implies delete access. | Deletes unowned content. | Separate delete authorization. |
| Admin/worker holds wildcard DELETE across tenants. | Huge blast radius, destruction risk. | Least privilege + approved manifests + SoD. |
| Skipping legal hold/retention checks. | Destroys held evidence or over-retains. | Lifecycle decision pre-delete. |
| Client sends `is_admin=true` or `force_delete=true`. | Privilege escalation. | Server-derived trusted identity and policies. |
| Deletion commands carry raw bodies/contacts. | Creates new PII copy in brokers/logs. | Minimal opaque refs/metadata. |
| Event named `DeletedEverywhere` on intake. | Misreporting, hides target failures. | Fact-based state/event names. |
| Outbox and DB state commit separately with no recovery. | Lost commands or lost coordination state. | Transactional outboxes, relays, monitoring. |
| Non-idempotent consumers. | Retries delete newer objects. | Operation + target + version guards/inboxes. |
| Ignoring out-of-order updates after tombstones. | Deleted messages resurrected. | Version-aware materialization. |
| Kafka tombstones assumed to clear all log segments immediately. | False erasure claims. | Understand compaction/retention, target evidence. |
| Queue ack treated as DB deletion. | Task can fail while broker drops retries. | Durable target outcome ledgers. |
| DLQ lacks owner/SLA. | Pending deletions stall forever. | Alerts, retention, and redrive runbooks. |
| Flushing entire Redis for one key. | Impacts other tenants, unnecessary cache loss. | Scoped keys and policy-aware invalidation. |
| Index delete lacks source version guard. | Rebuilds/replays bring data back. | Tombstones + lineage + reindex checks. |
| Embeddings treated as anonymous and kept forever. | Derived leaks/linkability. | Vector/chunk retention/deletion per source. |
| Summaries keep quoting deleted messages. | Data remains in derived output. | Track lineage; rebuild/redact per policy. |
| Deleting shared attachment on single-message delete. | Breaks valid references in other messages. | Ref graphs / reference-aware deletion. |
| Only revoking signed URL and calling object deleted. | Objects/versions persist. | Separate access revocation from object purge evidence. |
| "Delete for everyone" promises deleting screenshots. | Exceeds technical control. | State managed/external scope truthfully. |
| Deleting primary DB while ignoring backups. | Restores resurrect messages. | Backup lifecycles + restore reconciliation. |
| Revoking KMS grants called crypto-erasure. | Cached DEKs/other keys/copies stay readable. | Exact key destruction scope and evidence. |
| Destroying shared KEK for one message. | Destroys recovery for valid data. | Per-message/key hierarchy review. |
| Deleting incident audits to leave zero data. | Loses needed evidence, hides incidents. | Independent audit retention + minimization. |
| Audits store full message bodies to prove deletion. | Second PII repository. | Safe metadata, protected evidence. |
| Partner notice treated as deletion acknowledgment. | Unclear if recipient acted. | Per-recipient statuses and follow-up. |
| Retries skip asset version checks. | Stale commands delete new records. | Immutable scope + current version guards. |
| Backup restore opens APIs immediately. | Stale data/grants return. | Apply current ledgers/policies before serving. |
| Unmasked production snapshots in test. | Spreads PII to lower environments. | Synthetic fixtures and separate test keys. |
| KPIs count only HTTP DELETE successes. | Masks partials, unknowns, and copies. | Target metrics, coverage, reconciled outcomes. |
| Deleting one message wipes whole thread via loose join. | Destructive collateral damage. | Exact tenant/conversation/message scope. |
| Ignoring free text / attachments. | Sensitive info persists in snippets/files. | Data maps and derived-copy inventories. |

## 39. Delete Message Design and Operations Checklist

### A. Defining Semantics and Permissions

1. **Is "Delete message" deleting content or sending orchestration commands?** Are API/event names unambiguous?
2. **Which action is requested?** Hide for self, delete for everyone, purge, or revoke access?
3. **Is the actor/workload reliably authenticated?** No trusting self-asserted roles/tenants?
4. **Are conversation/message tenant and object permissions verified?** Are there IDOR/BOLA tests?
5. **Are message version and current state pinned?** Prevents deleting newer records via stale commands?
6. **Do retention, holds, or preservation obligations apply?** With accountable owner and review date?
7. **Are content/attachment classifications and purposes resolved?** No raw retention past purpose?
8. **Do user-facing notices accurately state deletion scope?** No promises to erase screenshots/offline copies?

### B. Planning and Commands

9. **Does inventory cover all managed targets?** DB, caches, search, vectors, previews, attachments, events, logs, backups?
10. **Is there a recipient/external copy map?** Documenting observation limits and contracts?
11. **Is the manifest immutable per message/tenant/version/action?** No caller-supplied arbitrary targets/keys?
12. **Do commands carry only refs and minimal metadata?** Zero raw bodies sent onto brokers?
13. **Do producers and target workers have tight authentication/least-privilege permissions?**
14. **Do durable intent and outbox commit together in appropriate transactions?**
15. **Do inboxes/idempotency block duplicate/replayed commands?**
16. **Do version/tombstone guards stop late updates and restores?**
17. **Are rate/batch caps and SoD enforced on bulk deletions?**

### C. Target Deletion and Verification

18. **Do primary read paths stop serving promptly per policy?** Free from stale caches/replicas?
19. **Do DB purges match exact tenant/conversation/message/version?**
20. **Are search indexes and snippets updated/deleted?**
21. **Are vector chunks/AI summaries checked by lineage?**
22. **Do Redis/CDN/previews have scoped invalidation?**
23. **Are attachments and object versions handled by ownership/reference counts?**
24. **Does the event broker govern tombstones/compaction/replays?** Never mistaking acks for business deletions?
25. **Do queues/retries/DLQs have owners, retention limits, and monitoring?**
26. **Does each target carry independent outcomes/evidence?** Pending/unknown/deferred never rolled into success?
27. **Are physical erasure and non-servability kept distinct?**
28. **Do backups/snapshots/restores include deletion reconciliation?**
29. **Does crypto-erasure evaluate DEK/KEK scopes and plaintext copies?**

### D. Recipient Rights, Auditing, and Operations

30. **Are sent emails/SMS/pushes distinguished from in-app copies?**
31. **Do external deletion notices have identities, scopes, authentication, and contracts?**
32. **Are recipient acknowledgments/unknowns/out-of-control states recorded truthfully?**
33. **Do audits record actor, operation, policy, target, outcome, and correlation without raw bodies?**
34. **Do audits/deletion ledgers have dedicated retention and IAM?**
35. **Are separate SLOs tracked for non-servability and managed purges without conflating backups/external copies?**
36. **Are alerts configured for partials/failures/oldest pending/DLQ age?**
37. **Do runbooks exist for data resurrection or unauthorized deletion?**
38. **Are wrong tenants, wrong versions, duplicates, out-of-order events, and shared attachments tested?**
39. **Are restore drills run on snapshots containing deleted messages?**
40. **Do tests verify zero raw content leaks in logs/traces/events/CI artifacts?**
41. **Do new targets/consumers/message types trigger inventory and policy reviews?**
42. **When evidence is incomplete, do outcomes report `PARTIAL`/`UNKNOWN`?** No unfounded absolute erasure claims?

## 40. Summary

**Delete message** in **Data deletion** spans both **deleting message content** and **orchestrating deletion commands/events** so every place holding or deriving the data honors its lifecycle. A SQL statement, a `deleted=true` flag, a Kafka tombstone, a queue acknowledgment, or an expired link each **solve only part of the scope**, never proving data disappeared across all targets.

Sound design begins with **clear action semantics**, **actor/tenant/message authorization**, **purpose, retention, and legal holds**, then creates an **immutable deletion manifest**, records **durable intent/outbox**, executes **idempotent versioned target commands**, reconciles **per-target outcomes**, and protects **deletion ledgers/audit metadata**. It handles **caches, search/vector summaries, attachments, object versions, event replays, DLQs, backup restores, and downstream recipients** within practical control boundaries.

In the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module, deletion fulfills the commitment **not to retain or share data beyond need**. What matters is not merely a UI Delete button, but ensuring **messages can no longer be used out of purpose, managed copies are disposed on time, exceptions/holds have valid grounds, restores never resurrect data, and evidence never builds a new sensitive repository**. When a copy lies beyond verifiable reach, the system must **state those limits clearly** rather than issuing unfounded claims of total erasure.
