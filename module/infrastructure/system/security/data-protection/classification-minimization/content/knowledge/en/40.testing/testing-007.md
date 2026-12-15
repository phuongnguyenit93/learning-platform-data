# Test Deletion – Testing Data Deletion Across the Lifecycle and Copies

**Test deletion** is the activity of verifying that a **deletion, processing restriction, or end-of-retention decision** is applied accurately to the **target subject, record class, purpose, scope, systems, and associated copies**, without destroying data that must be retained under valid obligations. An adequate deletion test does not merely invoke a DELETE API, observe HTTP 200, or check that one row vanished from a database; it must verify whether data can still be **read, searched, exported, replayed, restored, copied, or processed by third parties** after the decision takes effect.

For example, suppose a customer completes a deletion workflow for no-longer-needed contact information. The **customer_profile** table sets `contactEmail` to NULL, yet the old email still lingers in **support SaaS, search indexes, Kafka before-images, object exports, CI snapshots, error logs, and backups**. A unit test asserting only `customer.getEmail() == null` will PASS while the system has neither proven scoped deletion nor prevented old backups from **resurrecting the email** upon restore.

Within module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, chapter **Testing**, this lesson connects deletion with **data inventory, classification labels, processing purposes, data minimization, masking, retention, access controls, logs, copies, test data, and vendors**. Learners will design **deletion-decision test oracles, data-flow and copy graphs, state machines, synthetic test fixtures, API/SQL/message/backup/vendor test cases, evidence, and metrics** to distinguish what is verified from what is merely vendor-attested or unobservable.

> **Core Principle:** **A successful DELETE at one endpoint does not mean all data has disappeared.** Conclusions must state **what is deleted, why, where, since when, for whom, what must stay retained, which copies were handled, and what evidence proves it**. Whenever a copy cannot be inspected or a valid hold/record-class restriction applies, use scoped statuses such as **PARTIALLY_VERIFIED, PROVIDER_ATTESTED, HOLD_APPLIED, RESTORE_SUPPRESSION_VERIFIED, or UNKNOWN**—never claim `ALL_COPIES_DELETED`.

## 1. What Does Test Deletion Verify?

A deletion test must verify the **decision**, the **execution process**, and the **effective impact on users/consumers**.

| Testing Layer | Question | Example Oracle |
| --- | --- | --- |
| **Decision authorization** | Is the deletion request authorized for the right subject/tenant/purpose and record class? | Never delete tenant B data when actor from tenant A requests deletion. |
| **Scope resolution** | Are exact fields, records, relationships, and retention duties resolved? | Delete unneeded contacts only; retain invoices under valid policy where required. |
| **Execution** | Do deletion tasks actually run across the right stores/copies? | Primary, search, caches, and approved vendors yield distinct per-target outcomes. |
| **Serving suppression** | Can restricted data still be returned via APIs/search/exports? | GET/export/AI retrieval no longer return the deleted email. |
| **Propagation** | Does the decision reach queues, events, downstream services, and replicas? | Consumers process deletion events idempotently. |
| **Restore safety** | Do historical backups/snapshots serve stale data post-restore? | Reconcile current deletion ledger before opening reads/exports. |
| **Hold/exception** | Are records under valid holds protected strictly within scope? | Never hard-delete held records; block disallowed purposes. |
| **Evidence** | Is status proven per copy and timestamp? | Task receipts, verification probes, vendor attestations with limitations. |

### More Than Testing HTTP DELETE

In many systems, deletion originates from a **privacy request**, **retention expiration**, **tenant offboarding**, **document withdrawal**, **contract termination**, **data correction**, or **incident remediation**. A single DELETE endpoint may not exist; the flow may be an **asynchronous workflow involving approvals, holds, and downstream tasks**.

### Lesson Goal

Establish **testable invariants** proving records and copies are **no longer processed outside scope**, while avoiding overclaiming physical deletion when only logical suppression, backup expiration, or attestations exist.

## 2. Distinguishing Deletion, Restriction, Retention, Correction, and Anonymization

| Action | Intended Result | Must Not Be Confused With |
| --- | --- | --- |
| **Hard delete** | Removes record/bytes from a specific store under its semantics | Deleting all backups, logs, replicas if unverified. |
| **Soft delete/tombstone** | Marks record inactive/unserved; bytes may remain | Physical erasure. |
| **Logical restriction** | Prevents use/disclosure outside permitted purposes | Deleting data from every store. |
| **Retention expiry** | Triggers disposition per record-class trigger | All assets expiring on a single fixed date. |
| **Correction** | New value replaces old value across relevant copies | Deleting history obligated to persist. |
| **Pseudonymization** | Replaces identifiers with linkable/mappable tokens | Anonymization or deletion. |
| **Anonymization** | Removes identifiability within an assessed threat model | Hashing names/emails or stripping direct IDs alone. |
| **Crypto erasure** | Renders data undecryptable per verified key design | Automatically wiping plaintext/extracted copies. |
| **Return/export then delete** | Returns scoped data, then disposes vendor copies | Revoking connection tokens alone. |

**Test deletion must adopt explicit definitions of completion**. For instance, **SUPPRESSED_FOR_SERVING** may be reached before **PHYSICAL_PURGE_CONFIRMED**, while a **VALID_HOLD** requires retaining a restricted copy. Never collapse every workflow into a single boolean `deleted=true`.

## 3. Why Deletion Is Harder Than Creation and Reading

Data is replicated for **performance, search, analytics, durability, and integrations**. One logical record spans **multiple representations** managed by technologies with distinct semantics.

~~~mermaid
flowchart TD
  R["Approved deletion / retention decision"] --> RES["Resolve subject, scope, holds and current policy"]
  RES --> LED["Durable deletion ledger and serving gate"]
  LED --> P["Primary database"]
  LED --> C["Cache and CDN"]
  LED --> S["Search / vector indexes / AI summaries"]
  LED --> E["CDC, broker, DLQ and replay"]
  LED --> W["Warehouse, exports and analytics"]
  LED --> V["Vendor SaaS and subprocessors"]
  LED --> B["Snapshots, backups, restore"]
  LED --> T["QA/test fixtures, logs and artifacts"]
  P --> PROOF["Per-copy status and evidence"]
  C --> PROOF
  S --> PROOF
  E --> PROOF
  W --> PROOF
  V --> PROOF
  B --> PROOF
  T --> PROOF
  PROOF --> DEC{"Scope verified?"}
  DEC -->|No| X["Pending / hold / exception / investigation"]
  DEC -->|Yes| FIN["Verified only within declared scope"]
~~~

### Three Forms of Inconsistency

1. **Spatial:** Primary updated while downstream copies remain untouched.
2. **Temporal:** Clean at deletion time, yet subsequent retries, replays, or restores recreate the data.
3. **Semantic:** UI hides the record as "deleted", or policy deletes CONTACT while email remains in FREE_TEXT/AI summaries.

### Distributed System Constraints

Not every store participates in a shared ACID transaction. Systems typically require **workflows, durable queues, idempotent handlers, retries, reconciliation, and point-in-time evidence**; tests must evaluate realistic distributed semantics instead of assuming instantaneous global synchronous deletion.

## 4. Test Oracles Must Originate from Authoritative Decisions

Never treat a SQL DELETE command or HTTP 200 status as the authority deciding deletion. The **oracle** must know **who requested, under what authority, why/for what purpose, which record classes, which holds, and which data-map version applies**.

~~~yaml
deletionDecision:
  decisionRef: "deletion-decision-test-042"
  decisionVersion: 3
  subjectRef: "subject-test-a"
  tenantRef: "tenant-test-a"
  action: DELETE_OR_RESTRICT
  purposeEndedRefs: [MARKETING_CONTACT, EXPIRED_SUPPORT_CONTACT]
  eligibleRecordClassRefs: [CUSTOMER_CONTACT, SUPPORT_TEMP_ATTACHMENT]
  protectedRecordClassRefs: [ACTIVE_FINANCIAL_RECORD]
  sourceClassificationRegistryRef: "DATA_LABELS@4"
  lifecyclePolicyRef: "RECORD_LIFECYCLE@6"
  holdDecisionRef: "hold-scope-review-opaque-1"
  approvedRecipientScopeRefs: [INTERNAL_CONTACT_SOR, APPROVED_SUPPORT_VENDOR]
  createdByRef: "authorized-privacy-workflow"
  approvedAt: "2026-11-30T08:30:00Z"
  currentState: APPROVED
~~~

This is an **illustrative test fixture**, not a legal agreement or directly executable Spring Boot config. `subjectRef`/`tenantRef` must resolve via a **trusted identity registry**; never trust a caller-supplied target subject to delete someone else's records.

### Distinguishing Policy from Runtime

Oracles need two classes of evidence: **decision scope** defining what should occur, and **runtime verification** observing what actually happened. If primary deleted a row while search still returns the stale value, runtime FAILS despite a properly signed decision.

## 5. Data Classification and Record Classes Govern Deletion Scope

One subject may hold **contact profiles, invoices, tickets, identity documents, logs, and backups** carrying different purposes and obligations. Relying solely on high/low sensitivity labels to decide retention/deletion is wrong.

| Asset | Suggested Classification | Deletion Questions to Ask |
| --- | --- | --- |
| **Contact email/phone** | CONTACT / CONFIDENTIAL | Which purposes remain active? Which vendors received copies? |
| **Shipping address** | LOCATION / CONFIDENTIAL | Has shipment concluded? Is delivery evidence required? |
| **Invoice/ledger** | FINANCIAL_RECORD / RESTRICTED_BY_RECORD_CLASS | What retention duties or valid holds apply? |
| **Identity document** | IDENTITY / RESTRICTED | Raw bytes, OCR, thumbnails, refs, verification outcomes? |
| **Support ticket** | FREE_TEXT / CONTENT_SENSITIVE | Do notes/attachments contain contacts/identities/secrets? |
| **Fraud inference** | INFERRED_PROFILE / PURPOSE_RESTRICTED | Which features and purposes remain permitted? |
| **Logs/traces** | METADATA or PERSONAL_DATA per content | Raw bodies, correlation keys, incident evidence/retention? |
| **Test fixtures** | SYNTHETIC or PRODUCTION_DERIVED | Provenance and copies across Git/CI/test DBs? |
| **Backups** | Protection floor of recoverable data | Expiry, restore controls, valid holds? |

**Deletion scope does not default to the entire account**. Requesting deletion of a marketing profile does not necessarily delete every invoice; a record class under a valid hold may stay stored yet **strictly restricted in use and access**.

### Testing Source-of-Record Priority

Before testing whether deletion succeeded, verify **source-of-record ownership**: where the authoritative profile lives, who owns derived copies, and whether `userRef`↔`customerRef` mappings are versioned. Deleting at the wrong service can leave data unchanged or create split-brain state.

## 6. Data Inventory and Copy Graphs Define Test Scope

You cannot verify "all deleted" without knowing **everywhere data can exist**. Deletion tests rely on an **inventory tracking owners, copy types, regions, retention, transforms, and lookup keys**, paired with discovery to surface unregistered paths.

| Copy Surface | Questions |
| --- | --- |
| **Transactional DB** | Parent/child rows, JSON columns, audit history, soft deletes, partitions? |
| **Read replicas** | Replication lag and rules against serving stale records? |
| **Object store** | Originals, versions, thumbnails, OCR, presigned links? |
| **Cache/CDN** | Do keys include principal/tenant? Does revocation invalidate entries? |
| **Search/vector indexes** | Documents, chunks, embeddings, summaries, ACL filters? |
| **Kafka/CDC** | Before/after images, snapshots, tombstones, topic retention, DLQ/replay? |
| **Warehouse/BI** | Raw joins, aggregates, exports, materialized views? |
| **SaaS/subprocessors** | Ingestion, internal logs, backups, AI features, exports? |
| **Logging/APM** | Bodies/headers/query params, support diagnostics, screenshots? |
| **QA/CI** | Fixtures, dumps, temp tables, reports, screenshots, local clones? |
| **Backup/DR** | Full/incremental, WAL/PITR, restore points, regions, keys? |

### Coverage Needs a Denominator

If a catalog lists 7 copies while an SDK ships error telemetry to an unrecorded third party, claiming "7/7 copies deleted" reflects an **incomplete inventory**. Cross-check **source schemas, connector configs, event topics, network paths, vendor registers, log sinks, and observed exports** to expose gaps.

## 7. Deletion Types Carry Distinct Semantics

| Type | Example | Minimum Verification |
| --- | --- | --- |
| **Record delete** | Delete row and permitted relations | No stale reads/restores; referential integrity preserved. |
| **Field-level delete** | Strip `contactEmail` while keeping `orderRef` | Field absent from all representations; sibling classes preserved properly. |
| **Cascading delete** | Order attachments, previews, metadata | No orphans or out-of-scope deletions. |
| **Tombstone/suppression** | CDC DELETE marker | Serving/consumers blocked; raw prior values follow own lifecycle. |
| **Partition expiry** | Drop expired log partition | Only eligible partition/record class; never purge held data. |
| **Object version purge** | Delete file versions | Current and prior versions, replication, derived previews. |
| **Crypto erasure** | Destroy key for scoped data | Verify no lingering keys, plaintext copies, or alternate decrypt paths. |
| **Vendor deletion** | Request SaaS purge | Receipts, search/export/backend retention, attestation scope. |
| **Retention suppression** | Hold preserves data while halting other use | Hold-only access, audit logging, expiry/review tracking. |

### No Single Boolean Captures All Meanings

An API returning **`deleted=true`** could mean "inactive in UI", "primary row purged", or "vendor queued async job." Tests require contracts specifying **semantics, operation scope, job state, copies, and proof**.

## 8. Definition of Done: Rich State Machines Instead of One Flag

To avoid overstating completion, adopt a **deletion-and-evidence state machine**. Example:

~~~text
REQUESTED
  -> AUTHORIZED
  -> SCOPE_RESOLVED
  -> HOLDS_AND_RETENTION_EVALUATED
  -> SERVING_RESTRICTED
  -> TASKS_QUEUED
  -> PRIMARY_APPLIED
  -> DOWNSTREAM_IN_PROGRESS
  -> VERIFIED_IN_SCOPE

Exception paths:
  INVALID_REQUEST / UNAUTHORIZED
  HOLD_APPLIED
  RETRY_REQUIRED
  VENDOR_ATTESTATION_PENDING
  COPY_UNKNOWN
  PARTIALLY_VERIFIED
  FAILED_REQUIRES_REMEDIATION
~~~

### What Should States Convey?

**PRIMARY_APPLIED** is merely a milestone, not global completion. **VERIFIED_IN_SCOPE** applies only once all **required copies and expected behaviors** in the coverage contract are checked, with **unobserved copies and valid holds** recorded explicitly. Where direct inspection is impossible, use **PROVIDER_ATTESTED_WITH_LIMITATIONS** instead of claiming verified physical erasure.

### Gate Action Immediately Upon Decision

To prevent serving restricted data while async cleanup runs, enforce a **serving restriction/tombstone** as soon as a valid decision arrives, while async purges converge behind it. Tests must prove **GET/search/export/retry** cannot bypass that gate during queue lag.

## 9. Core Invariants to Test

A sound deletion design provides **testable invariants**:

1. **Authorization:** Actors cannot delete another tenant/subject's data; privileged deletes require clear scope.
2. **Scope:** Only eligible record classes/fields are disposed; valid holds stay intact.
3. **No serving after effective restriction:** Restricted data stops appearing across defined serving paths.
4. **Idempotency:** Repeating events/jobs neither corrupts data nor replays deleted payloads.
5. **No resurrection:** Retries, replays, syncs, imports, and restores never re-expose stale data.
6. **Monotonic decisions:** Older decisions never roll back newer restrictions.
7. **Referential correctness:** No unintended orphans or over-broad parent-child wipes.
8. **Purpose boundaries:** Deleting for one purpose neither breaks valid retention nor shares data for new purposes.
9. **Per-copy evidence:** Each store/recipient records verified evidence; unknown never passes.
10. **Safe diagnostics:** Audits/tests/reports never spawn extra raw PII copies outside scope.

### Semantics-Dependent Invariants

A backup policy may permit **encrypted snapshots to age out naturally**, provided **restricted records cannot be restored/served** without ledger reconciliation; the practical invariant is **no unauthorized reactivation**, rather than pretending every physical bit vanished instantaneously.

## 10. Negative Tests Must Be Designed Upfront

Testing only valid happy paths misses **cross-tenant deletion, over-deletion, hold bypasses, stale caches, and replay resurrection**.

| Case | Expected |
| --- | --- |
| User A requests deletion of subject B | DENY; B untouched and sensitive existence undisclosed. |
| User supplies self-asserted `tenantRef` conflicting with identity | Never trust caller header as authorization proof. |
| Support role has READ, lacks DELETE | DELETE blocked; metadata-only audit emitted. |
| Valid hold protects invoice during full-account delete | Invoice preserved with restricted use; eligible contacts deleted. |
| Delete job runs twice | Idempotent; touches no other records and does not revert states. |
| Retention policy updates mid-job | Resolves current policy/decision version per approved rules. |
| Late deletion event arrives after legitimate re-creation | Does not wipe newer object generation outside decision scope. |
| Audit log prints raw email when delete fails | Log-sink scan FAILS. |
| SaaS returns accepted but incomplete | Stay unverified; continue tracking task. |
| Kafka replays old create after delete | Serving gate/reconciler blocks resurrection. |

**Never use real personal data to prove denial or cleanup** when synthetic fixtures faithfully model permissions, timestamps, record classes, versions, and restore paths.

## 11. Testing APIs: DELETE, Privacy Requests, and Async Semantics

HTTP DELETE only names a transport verb; it does not define **an entire business/legal deletion workflow**. Many workflows use POST to submit a **deletion request** requiring approvals, scope resolution, and async execution. APIs may return **202 Accepted**, while 200/204 mean different things depending on contract.

### Illustrative Contract

~~~http
POST /privacy/deletion-requests
Authorization: Bearer <test-only-placeholder>
Content-Type: application/json

{
  "subjectRef": "subject-test-a",
  "requestScopeRef": "EXPIRED_CONTACT_DATA"
}
~~~

**This simulated request uses placeholders**, never live tokens. Production APIs must not blindly trust a caller-supplied `subjectRef`; validate trusted principals, verified ownership/delegation, and permitted actions.

~~~json
{
  "requestRef": "deletion-request-test-042",
  "state": "ACCEPTED_FOR_EVALUATION",
  "statusUrl": "/privacy/deletion-requests/deletion-request-test-042",
  "decisionRef": null
}
~~~

### Key Assertions

| Step | Expected |
| --- | --- |
| **Submit** | No record-existence leakage to unauthorized callers; authentication and authorization enforced. |
| **Decision** | Ownership, record class, holds, and purposes verified; raw client claims distrusted. |
| **Idempotency** | Retrying the same idempotency key/request never spawns duplicate destructive workflows. |
| **Status** | Status mirrors real milestones rather than claiming completion on queue acceptance. |
| **Error** | Safe `reasonCode`, omitting customer contacts or SQL rows from bodies and logs. |
| **Cancellation/holds** | Handled per policy/progress without promising impossible physical undo. |
| **Concurrent updates** | Deletion gates cannot be overwritten by concurrent PUT/PATCH stale values. |
| **Response** | Never echoes raw PII or deleted copies "as proof of deletion." |

### No-Op and Not-Found

Deleting a non-existent record can **idempotently reach the target state** without revealing whether the record existed. That differs from asserting **all downstream copies are gone**: workflows must still check for **historical copies** or confirm zero in-scope copies exist.

## 12. Testing Deletion Authority by Actor, Tenant, Purpose, and Action

Data deletion can be irreversible. Tests must differentiate permissions across **data subjects, delegated representatives, support staff, retention schedulers, security operators, and vendor service accounts**.

| Actor | Action | Illustrative Outcome |
| --- | --- | --- |
| **Subject A** | Requests deletion of own eligible contact | Submitted after identity/authorization verification. |
| **Subject A** | Attempts to delete B's legally held financials | B unaffected; holds/policies enforced strictly. |
| **Support agent** | Initiates request assisting verified subject | Follows delegated workflow/scope; no blanket table purges. |
| **Retention scheduler** | Expires records by approved class | Scoped job identity, pinned policy version, approved scope. |
| **Vendor integration** | Runs deletion tasks for copies vendor holds | No bulk delete rights beyond received scope. |
| **DB admin** | Executes destructive maintenance SQL | Technical privilege never replaces business approval or evidence. |
| **Unauthenticated caller** | Queries status or deletes another subject | DENY or non-disclosing response per threat model. |

### Cross-Tenant Tests Need Two Sides

Do not assert merely that tenant A fails to delete B; verify **B stays untouched**, **audits do not leak B's metadata**, **A cannot guess `subjectRef` to read status**, and **admin/service principals respect scoped isolation**.

### Bulk Deletion

Bulk operations risk massive row counts across mixed record classes. Test **max scope caps, approvals, authorized dry-run counts, batch progress, hold exclusions, and rollback/halt behavior**. Never run `SELECT *` and delete an entire tenant just because one purpose ended.

## 13. Retention Triggers and Legal Holds: Delete on Time Without Over-Deleting

Retention follows **record class, purpose, trigger, legal duties, contracts, and valid holds**; sensitivity classification aids handling but does not dictate deletion dates.

~~~text
Example record decisions:
  contactForMarketing:
    trigger = approved marketing purpose ended
    disposition = delete or restrict as appropriate

  invoiceRecord:
    trigger = relevant record-class retention event
    disposition = retain if required, restricted access

  incidentEvidence:
    trigger = case closure + authorized disposition review
    disposition = hold-aware restricted evidence lifecycle
~~~

### Indispensable Test Cases

1. Expired-purpose record with **no hold**: delete or restrict per approved policy.
2. Expired-purpose record under **valid hold**: no hard delete within hold scope; block disallowed usage.
3. Document-scoped hold: does not freeze an entire customer account indefinitely.
4. Hold released: re-evaluate record class/purpose without blindly deleting if another obligation applies.
5. Shifted/adjusted retention trigger: re-evaluate under current approved policy with audit.
6. Restored historical backup: enforce current hold/restriction decisions prior to serving.
7. Mixed dataset: purge eligible fields/rows without breaking transactional or ledger integrity.

### Avoid Arbitrary Day Counts

This lesson does not mandate fixed **7/30/90-day** deadlines across data types. Durations, exceptions, notification duties, and holds depend on **system, jurisdiction, contracts, and owner policy**. Tests must read **explicit `policyRef` and triggers** rather than hardcoding thresholds as legal statements.

## 14. SQL: Field Deletion, Referential Integrity, and Soft-Delete Behavior

SQL can perform conditional cleanup, yet requires **row ownership and approved scope** rather than trusting unverified client `customerRef` inputs. Below is a PostgreSQL **field minimization** example (not a ready-to-run production migration):

~~~sql
-- :trusted_tenant_ref / :approved_customer_ref resolved server-side.
-- Preconditions: current decision approved; no incompatible hold for this field.
UPDATE customer_profile
SET
    contact_email = NULL,
    contact_phone = NULL,
    updated_at = CURRENT_TIMESTAMP
WHERE tenant_ref = :trusted_tenant_ref
  AND customer_ref = :approved_customer_ref
  AND contact_retention_state = 'ELIGIBLE_FOR_DELETION';
~~~

### Assertions Must Go Beyond Affected Row Counts

Even if `affected rows == 1`, inspect **change logs, audit trails, search, replicas, and downstream exports**. If `affected rows == 0`, it may signal **missing record, active hold, concurrency conflict, or policy drift**—neither treat it automatically as a generic failure nor as proof the entire system is clean.

### Referential Actions

| Relationship | Risk | Test |
| --- | --- | --- |
| **ON DELETE CASCADE** | Wipes sibling records under distinct retention/holds | Cascade strictly within owned/eligible children. |
| **ON DELETE SET NULL** | Clears FK while raw data lingers in child row | Scan nested/free-text fields and copies. |
| **Soft delete** | Default ORM filter hides row while admin/export reads it | Policy-aligned raw access/query tests. |
| **Audit history** | Before-image captures stale contact | History classification, retention, access, and holds. |
| **Trigger/outbox** | Trigger emits raw old values in event | Schema, consumer, and copy controls. |
| **Partition drop** | Mixed subjects/holds wiped alongside partition | Partition eligibility and hold-safe plans. |

### Temporal Data and Event Sourcing

In event-sourced architectures, deleting one projection row never erases immutable event history. Test **projection rebuilds, compacted streams, immutable event limits, crypto erasure where appropriate, and serving suppression**. Never promise SQL deletes immutable history when architecture prevents it.

## 15. Transactions, Concurrency, and Isolation During Deletion

While cleanup executes, a concurrent **PUT customer profile**, scheduled sync, or consumer retry can overwrite with stale emails. Tests must exercise **interleavings**, not solely sequential happy paths.

~~~mermaid
sequenceDiagram
  participant U as Authorized Request
  participant D as Deletion Service
  participant L as Decision Ledger
  participant P as Primary DB
  participant C as Consumer
  U->>D: Request scoped deletion
  D->>L: Persist approved decision + version
  D->>P: Apply serving restriction and field purge
  P-->>D: Primary outcome
  D->>C: Emit idempotent deletion instruction
  C->>L: Read current version before applying replay
  alt old update event
    C-->>C: Reject reactivation
  else current deletion
    C-->>D: Verified scoped execution receipt
  end
  D->>L: Record per-copy evidence
~~~

### Concurrency Races to Test

- **Delete vs. update:** Concurrent PUT cannot resurrect old contacts; reject stale versions.
- **Delete vs. recreate:** Distinguish new record generations; old delete events must not wipe fresh records.
- **Delete vs. hold:** Holds applied or lifted mid-flight trigger re-evaluation per approved semantics rather than blind execution.
- **Delete vs. export:** In-flight exports cannot emit restricted data if policy demands immediate blocking.
- **Delete vs. cache refresh:** Invalidation paired with in-flight cache fills cannot repopulate stale values.
- **Delete vs. CDC replay:** Old create/update events cannot overturn active restrictions.

### TOCTOU and Durable Serving Gates

Between primary DB updates and async copy cleanup lies a window where stale values could still escape. Use a **trusted decision ledger or suppression check** at egress/read gates to block exposure while async jobs finish. Verify enforcement across **multiple timestamps**, not merely batch end.

## 16. Deletion Task Orchestration and Idempotency

Realistic workflows orchestrate **per-store tasks** with retries and dependencies. One global job flag hides which copies completed.

### Task Contract

~~~json
{
  "taskRef": "deletion-task-test-search-6",
  "decisionRef": "deletion-decision-test-042",
  "decisionVersion": 3,
  "assetRef": "support-search-index",
  "copyRef": "index-copy-test-19",
  "tenantRef": "tenant-test-a",
  "subjectRef": "subject-test-a",
  "action": "SUPPRESS_AND_PURGE_ELIGIBLE_CONTENT",
  "recordClassRefs": ["CUSTOMER_CONTACT", "SUPPORT_TEMP_ATTACHMENT"],
  "policyRef": "RECORD_LIFECYCLE@6",
  "deadlinePolicyRef": "APPROVED_ASYNC_PROCESSING_OBJECTIVE",
  "idempotencyRef": "opaque-idempotency-202",
  "state": "QUEUED"
}
~~~

### Key Principles

Bind **idempotency keys** to **decision/version + copy/operation**, never customer emails or secrets. Consumers must distinguish **duplicates** from **newer decisions**. Queue acceptance does not prove **verified deletion**, and retries must never **copy raw sensitive payloads into DLQs** for debugging.

### Errors and Partial Failures

When a vendor API times out, execution state is uncertain. Rely on **idempotent retries or status queries** within vendor capabilities; record **INDETERMINATE/PENDING_VERIFICATION** instead of marking `FAILED_FINAL` and blindly re-emitting raw records.

## 17. Caches, CDNs, and Browser/Mobile Offline Copies

Even after APIs strip a field from responses, **browser local storage, service worker caches, CDNs, mobile offline DBs, and downloaded files** can retain copies. Tests must distinguish **system-controlled copies** from **user-downloaded copies** where physical removal cannot be guaranteed.

| Copy | Assertion |
| --- | --- |
| **Application cache** | Key invalidation, no stale fills, current entitlement checks. |
| **CDN** | Never cache personalized raw data on shared keys; scoped purges/TTLs. |
| **Browser local storage** | App clears keys within control without assuming full browser-history wiping. |
| **Mobile offline DB** | Purge/restrict on sync/revocation; prevent serving stale values. |
| **Download/export files** | Restrict exports, track recipients, never promise remote erasure of local user files. |
| **Support agent workstations** | Managed device/attachment policies and endpoint controls where applicable. |

### Negative Test

User A downloads data while authorized, then gets revoked; User B sharing a cache route must not receive stale data. Reconnecting offline mobile clients must **never re-upload deleted values**; for long-offline devices, state **policy convergence bounds** and verification limits honestly.

## 18. Search, OCR, Document Previews, and Vector Indexes

Deleting a source document while leaving **thumbnails, OCR text, search term caches, vector chunks, embeddings, or AI summaries** still leaves content discoverable or inferable.

~~~text
identityDocument (raw file)
  -> extractedText
  -> thumbnail / PDF preview
  -> search index document
  -> vector embedding / retrieval chunk
  -> AI summary / answer cache
  -> logs, traces and backup
~~~

### Per-Representation Tests

1. **Direct lookup:** File ID/object URL unreadable outside valid holds.
2. **Search:** Synthetic marker queries return zero out-of-scope documents or metadata.
3. **OCR/text:** Extracted text and text layers follow the deletion decision.
4. **Preview:** Thumbnails, PDF previews, and object versions stop serving raw bytes.
5. **Vector retrieval:** Chunks unretrievable across all routes and alternate indexes.
6. **AI outputs:** Cached summaries stop repeating restricted values.
7. **Reindex/rebuild:** Snapshots never re-import old raw sources pre-reconciliation.
8. **Evidence:** Index versions, purge receipts, access probes, scan coverage, and limitations.

### Embedding Deletion Is More Than Deleting a File

Vector stores hold **segments, snapshots, caches, and replicas** with independent deletion mechanics. Embeddings carry linkability/semantic leakage—never claim they are harmless merely because plaintext is absent. Anchor tests to **provider capabilities + retrieval checks + lifecycle evidence**.

## 19. Kafka, CDC, Outboxes, and DLQs: Preventing Replay Resurrection

Async pipelines store **historical updates and before-images**. A DELETE event processed before a delayed UPDATE event can recreate the record.

### Test Conditions

| Scenario | Expected |
| --- | --- |
| **DELETE tombstone** | Consumer strips/restricts exact record and preserves decision version. |
| **Old UPDATE after DELETE** | Cannot overwrite with restricted raw value; stale event rejected/quarantined. |
| **Duplicate DELETE** | Idempotent; leaves newer record generations untouched. |
| **CDC snapshot post-deletion** | Snapshot avoids serving stale pre-delete values. |
| **Before-image retention** | Topic/DLQ raw values enforce retention and recipient controls. |
| **Schema v1/v2** | Legacy payloads cannot bypass active restrictions. |
| **Broker consumer lag** | Egress gates still refuse out-of-policy serving. |
| **Topic compaction** | Never assume old bytes vanished instantaneously across all brokers/backups. |
| **Serialization failure** | Error logs never print full event payloads or secrets. |

### Carry Decisions in Envelopes, Not Unneeded PII

~~~json
{
  "eventId": "event-deletion-test-18",
  "eventType": "DATA_DISPOSITION_REQUESTED",
  "schemaVersion": 2,
  "subjectRef": "subject-test-a",
  "tenantRef": "tenant-test-a",
  "decisionRef": "deletion-decision-test-042",
  "decisionVersion": 3,
  "recordClassRefs": ["CUSTOMER_CONTACT"],
  "action": "SUPPRESS_AND_DELETE_IF_ELIGIBLE",
  "occurredAt": "2026-11-30T08:35:00Z"
}
~~~

**Never broadcast emails, addresses, or identity documents purely to coordinate deletion** when opaque stable identifiers suffice. Because those identifiers remain linkable, topic ACLs/retention and log minimization still apply.

### Kafka Exactly-Once Is Not End-to-End Deletion Correctness

Even with transactional broker semantics, **downstream databases, vendor APIs, restores, search indexes, and retries** sit outside broker transactions. Rely on **idempotency + reconciliation + current decision checks** rather than equating broker guarantees with whole-system deletion.

## 20. Analytics, Warehouses, Aggregates, and Exports

A contact purged in primary may linger in **raw warehouse tables, materialized views, historical partitions, BI extracts, CSV downloads, and dashboards**.

### Two Separate Questions

1. **Does the output retain subject/linkable data?** A privacy-reviewed aggregate may eliminate individual linkability under a threat model, yet tiny cohorts or repeated queries allow inference.
2. **Are derived record classes governed by distinct deletion or retention rules?** Avoid applying identical retention blindly across unrelated metrics and source history.

### Test Cases

- Purge raw contacts from warehouse fact/dimension tables or restrict per decision.
- Refresh/invalidate views holding PII or linkable references.
- Evaluate **small-group/differencing risks** on aggregates before declaring them safe to keep/share broadly.
- Revoke/expire system-managed **signed URLs and download endpoints**.
- Audit **past exports delivered to authorized vendors/users** alongside capability limits; never claim control over external local files.
- Execute post-deletion **backfills/replays** proving stale rows do not repopulate.

### Provenance Matters

When materialized aggregates stem from a deleted source, neither blindly delete nor blindly keep them—require **source-to-derived lineage, classification/purpose analysis, and an explicit decision**. "Aggregate" is an arithmetic operation, not a proof of anonymity.

## 21. Logs, Metrics, Traces, Security Events, and Forensic Evidence

Logs form an independent copy with their own lifecycle and permissions. Deleting a source record does not erase entire security audit trails, nor justify keeping raw PII indefinitely under the label **audit evidence**.

| Sink | Potential Residue | Required Test |
| --- | --- | --- |
| **HTTP/access logs** | Emails in URLs/queries, bodies, headers, tokens | Raw-value scan, log schema minimization. |
| **ORM SQL/bind logs** | Contacts, addresses, `identityRef` in SQL binds | Redaction/disablement and actual log inspection. |
| **APM/tracing** | Span attributes, tags, exception fields | Controlled synthetic canaries and vendor scope. |
| **Application errors** | Expected/actual payloads, stack locals | Safe `errorCode`/refs; never echo sensitive data. |
| **Security audit store** | Actor/`subjectRef`, action, decision, source version | Need-to-know ACLs, retention/class, no full raw rows. |
| **Metrics/alerts** | `customerRef`/email in metric labels | Aggregate/ref-only schemas, cardinality/ACL reviews. |
| **Crash/core dumps** | Decrypted sensitive values in memory | Dump creation, retention, and access policy checks. |
| **CI/JUnit artifacts** | Screenshots, HTML reports, assertion diffs | Pre-publish scanning and artifact cleanup. |

### Test Without Generating Fresh PII

Plant **synthetic canaries** like `contact-canary-opaque-71@example.invalid` in authorized test jobs, verifying the marker **never appears** in sinks forbidden from storing raw contacts. Never test redaction using real customer emails. Where valid holds require keeping forensic evidence, verify **segregated ACLs, purposes, and retention** on the evidence store.

### Prove Deletion Without Printing Old Values

Test logs need only **decisionRef, copyRef, fieldRef, status, affected counts, verification timestamp, and reasonCode**—never copies of deleted emails or ID numbers so reviewers can "visually double-check."

## 22. Backups, WAL/PITR, Snapshots, and Restore Integrity

Backups are built to recover **historical state**. Records deleted today therefore persist in **full backups, incremental chains, WAL/PITR logs, replicated snapshots, and object versions**.

### Separate Three Objectives

1. **Operational deletion:** Decisions applied across live sources and operational copies in scope.
2. **Backup lifecycle:** Historical copies protected and aged out per valid backup/hold policies.
3. **Restore suppression:** When restoring from pre-deletion snapshots, data must never be **served outside permissions/purposes** before current decisions reapply.

### Synthetic Restore Testing

~~~text
T0: Create synthetic subject A, contactValue=CANARY_A
T1: Capture test backup/restore point
T2: Approve deletion decision D(version=3) for A's eligible contact
T3: Apply primary deletion and suppression
T4: Restore T1 backup into isolated non-public environment
T5: Reconcile current decision ledger D, holds and label/policy updates
T6: Run synthetic read/search/export/integration probes
Expected:
    CANARY_A not served outside any valid hold/scope
    old sync/replay cannot republish CANARY_A
    restore copy has owner, label, region and expiry
    evidence says exactly which restore paths were tested
~~~

### Why Inspecting Retention Config Alone Falls Short

A backup config reading "expires after N days" does not verify every **replica, restore snapshot, tape/archive, vendor copy, or local export** expired. Tests confirm **declared cycles and restore behavior**, without claiming physical destruction across unobservable provider internals.

### Common Pitfalls

- Restoring **before** loading the current deletion/correction ledger.
- Restored QA databases connecting to **live webhooks/notifications**.
- Stale backups holding **outdated IAM grants, labels, or hold flags**.
- Overly broad recovery operator access.
- Omitting PITR/WAL historical PII from the copy inventory.
- Cloning **multi-tenant snapshots** into shared dev/QA environments without approval.

## 23. Crypto-Erasure: Checking Key Scope and Alternate Plaintext Paths

**Cryptographic erasure** renders ciphertext unreadable when **all necessary keys and decryption paths** are destroyed per design. Yet revoking or deleting one key never automatically eliminates **exported plaintexts, caches, memory dumps, backups wrapped under older keys, or alternate DEKs**.

### Required Checks

| Condition | Test |
| --- | --- |
| **Key-to-data mapping** | Dedicated key per exact dataset/subject? Shared-key blast radius? |
| **Encryption coverage** | Which stores, versions, and replicas share the key hierarchy? |
| **Key residency** | KMS, escrow, backups, rotated older versions, exported key material? |
| **Decrypt grants** | Any principals/services retaining decrypt access post-decision? |
| **Alternate plaintext** | Unencrypted logs, indexes, exports, or raw memory copies? |
| **Restore** | Can backups decrypt using old wrapped keys or recovery keys? |
| **Collateral impact** | Would destroying the key corrupt other data requiring retention? |
| **Evidence** | KMS state, scoped decryption failures, provider attestations, limitations. |

### Never Destroy a Shared Key to Delete One Subject

A shared tenant or multi-class key can protect invoices and held records. **Per-subject crypto-shredding** works only if key isolation and copy architecture support it upfront. Tests must expose **shared keys** and block claims of key-based deletion while plaintext paths remain open.

## 24. Third-Party SaaS, Subprocessors, and Deletion Evidence

Once data enters vendor tools, deletion flows through **APIs, contracts, and portals** with divergent semantics. Many vendors soft-delete or purge primary tables while keeping backups or subprocessor copies on independent schedules.

### Evidence Tiers

| Tier | Example | Interpretation |
| --- | --- | --- |
| **REQUEST_ACCEPTED** | Vendor API returns `requestRef` | Does not prove data has been processed. |
| **PRIMARY_ACTION_REPORTED** | Ticket status "deleted" | Single vendor action; insufficient for search/backups/exports. |
| **VERIFIED_VIA_ALLOWED_API** | Synthetic GET/search yields empty | Confirms tested API routes, not all internal backend stores. |
| **PROVIDER_ATTESTED** | Vendor letter/report confirms scope | Contractual attestation carrying explicit scope/caveats. |
| **INDEPENDENTLY_ASSESSED** | Audit report covering exact service/period | Supports controls in scope, not individual object guarantees. |
| **UNKNOWN_OR_UNSUPPORTED** | AI summary lacks deletion API | Log risk/contract gap and restrict usage. |

### Never Equate Token Revocation with Deletion

Revoking OAuth/service tokens stops **new ingestion from source** without deleting copies already ingested by the vendor. Offboarding requires **halting sync, authorized return/export, disposition, subprocessor follow-up, and per-copy evidence**.

### AI Vendors

Prompts, attachments, vector indexes, summaries, eval reports, and provider logs all act as copies. Inspect contracts for **training use, regions, retention/deletion, access, and onward transfers** per actual feature—never infer compliance from brand reputation or generic security badges.

## 25. Source-of-Truth Data Correction and Deletion

A **corrected** record is not wiped completely; rather, **stale values must be replaced across permitted destinations** and suppressed/deleted where dictated by record class.

### Test Workflow

~~~text
sourceValue(V0) -> correctedValue(V1)
     \-> change decision ledger with source record/version
         \-> target primary update
         \-> invalidate caches / rebuild indexes
         \-> vendor correction or restriction instruction
         \-> ETL / CDC version-aware update
         \-> restore reconciliation for V0 historical state
~~~

### Invariants

- **V0 never republishes** from queued updates or old snapshots.
- **V1 inherits current classification and consent/purpose** without silent over-sharing.
- **History keeps V0 if policy mandates**, while blocking unauthorized user-facing reads.
- **Derived artifacts** like geocodes, search terms, and AI summaries holding V0 are re-evaluated.
- **Cross-tenant keys** cannot alter another subject's record.

### Why Subject Mapping Needs Governance

One individual may map across `customerRef`, email hashes, `deviceRef`, `paymentRef`, and partner user IDs. Incomplete mapping causes partial deletion. Yet tests must not needlessly aggregate every live identifier when synthetic mappings suffice; protect mapping tables as linkable personal data within approved scopes.

## 26. Test Fixtures and Dev/CI Environments

**Deletion testing must never create real data leaks.** Strong fixtures model **subject identity, tenants, record classes, holds, versions, copy lineage, and replays** using repeatable synthetic data.

~~~yaml
deletionFixture:
  fixtureRef: DELETION_E2E_SYNTHETIC
  version: "2.0"
  sourceMode: VERIFIED_SYNTHETIC
  tenantRefs: [tenant-test-a, tenant-test-b]
  subjects:
    - subjectRef: subject-test-a
      contactMarker: "contact-test-a@example.invalid"
      recordClasses: [CUSTOMER_CONTACT, ORDER_STATUS, INVOICE_RECORD]
      holdScopes: [INVOICE_RECORD]
    - subjectRef: subject-test-b
      contactMarker: "contact-test-b@example.invalid"
      recordClasses: [CUSTOMER_CONTACT]
      holdScopes: []
  testCopies: [PRIMARY_TEST_DB, SEARCH_TEST_INDEX, BROKER_TEST_TOPIC, TEST_BACKUP]
  outboundNotificationAllowed: false
  environmentsAllowed: [ISOLATED_INTEGRATION_CI, APPROVED_QA]
  expectedPolicyRef: RECORD_LIFECYCLE_TEST@4
~~~

### Prevent External Side Effects

Prevent test jobs from dispatching **SMS, emails, payments, webhooks, or AI prompts** to real endpoints. Use **reserved test domains, mocks, non-production sandbox keys, and egress allowlists/denylists**. Even fake data triggers real disruptions if wired to live endpoints.

### Environment Cleanup Is Not Compliance Deletion

Wiping **test DB volumes, Docker containers, reports, and CI caches** after runs is test hygiene—it proves nothing about production or vendor deletion. Keep **test teardown** cleanly separate from **subject deletion testing**.

## 27. Unit Testing Deletion Decisions Before Touching Data

Unit tests verify **decision logic**: subject scope, record classes, purpose eligibility, holds, versions, and permitted actions. They do not verify real DB or backup deletion.

| Test | Expected |
| --- | --- |
| Expired contact, no hold | Eligible field deletion/suppression. |
| Invoice under valid hold | `RETAIN_RESTRICTED`, no hard delete. |
| Other subject/tenant | `DENY` prior to execution. |
| Unknown record class | `REVIEW_REQUIRED`, never delete blindly. |
| Stale decision version | Cannot override newer restriction. |
| Empty/corrupt subject mapping | Never fall back dangerously to another row. |
| Null/unknown retention trigger | Never hard-delete by default. |
| Hold released | Re-evaluate current policy rather than purging everything. |
| Purpose still active | Never treat one request type as permission to wipe all data. |

### Independent Test Oracles

Derive expected decisions from **owner-reviewed policy test cases** rather than calling the system under test to compute expectations. For sensitive paths, maintain **explicit test matrices and contract versions**.

## 28. Integration Testing: DB, Brokers, Indexes, and APIs

Integration tests run against **real transactions or test containers** to catch bugs hidden by mocks, strictly using synthetic data and test-only credentials.

### Sample Flow

~~~text
start isolated Postgres and broker/search test services
seed tenant A/B synthetic subjects + purpose/hold rules
verify before-delete data is readable only to authorized actor
create deletion decision for subject A's eligible contact
assert serving gate + primary field/row semantics
wait for async tasks by condition/polling with bounded test timeout
assert index/cache/consumer results and per-copy receipts
inject delayed UPDATE and duplicate DELETE
assert old contact value never becomes readable again
assert B unchanged and held A invoice preserved under restricted scope
inspect safe logs/artifacts
teardown test containers/volumes
~~~

### Avoid Flaky Tests

Avoid brittle `Thread.sleep` assertions claiming async cleanup always completes in N seconds; use **bounded eventual assertions**, clearly distinguishing **liveness** from **safety**. Safety ("never serve restricted data post-gate") holds immediately, while async purges converge within bounded windows.

### Combine Positive and Negative Assertions

Post-deletion, tenant A's actor cannot read the stale contact; tenant B's actor still reads **B's authorized records**; A's held invoice remains accessible only within **hold/restricted purpose**. Seeing A's contact vanish while accidentally deleting B or invoices is an **over-deletion bug**.

## 29. API/UI Tests and Status Viewer Authorization

Deletion status itself constitutes **sensitive metadata**. Prevent clients from enumerating `requestRef` IDs to inspect others' deletions, and never return old deleted values to display progress.

~~~json
{
  "requestRef": "deletion-request-test-042",
  "state": "PARTIALLY_VERIFIED",
  "scopeRef": "EXPIRED_CONTACT_DATA",
  "milestones": [
    {"storeRef": "primary", "state": "VERIFIED"},
    {"storeRef": "search", "state": "VERIFIED"},
    {"storeRef": "vendor", "state": "ATTESTATION_PENDING"},
    {"storeRef": "backup", "state": "RESTORE_SUPPRESSION_VERIFIED"}
  ],
  "outstandingReasonRefs": ["VENDOR_COPY_EVIDENCE_PENDING"]
}
~~~

### Security Assertions

Restrict status APIs to **authorized requesters/delegated operators** using strict field allowlists, hiding `identityDocument`, full subject contacts, hidden holds, or internal security internals. Admin views exposing extra detail require proportional **role/purpose/audit controls**.

### Accuracy and Wording

UI labels must never claim "Completely Deleted" while status is **request accepted or primary applied**. Communicate honest progress and retained policy-required categories without disclosing sensitive data beyond authorization.

## 30. Testing Completeness of the Copy Graph

Deletion testing goes beyond checking pre-listed stores; it must catch **new copies introduced via code, SDKs, or vendor changes**. This is a **coverage problem**, not a static checklist.

### Discovery Sources

1. **Data inventory and lineage catalogs** by field, record, asset, and version.
2. **API/event schemas and actual egress captures** from synthetic runs.
3. **Database schemas, triggers, views, and CDC connector configs**.
4. **Cloud object bucket inventories, versioning, and retention rules**.
5. **Search/vector index registries, AI tool logs, and provider settings**.
6. **Third-party/subprocessor registers, OAuth scopes, and export lists**.
7. **CI/report/QA cleanup inventories and SDK telemetry configs**.
8. **Backup/restore catalogs, key mappings, and replication regions**.

### Detecting Drift

If a new release introduces an **AI summary cache** omitted from the copy graph, deletion suites must never report 100% coverage. Flag **UNMAPPED_COPY**, halt sensitive egress per policy, and route to owners rather than silently ignoring uncatalogued caches.

### Never Infer Absence from One Query

A SQL query returning empty in primary does not prove **old Parquet exports, vendor logs, browser downloads, or backups** lack it. Evidence binds strictly to the **time window and observation method** of each store type.

## 31. Policy-as-Data YAML: Data-Flow Deletion Verification Requirements

The YAML below is an **illustrative policy model**, not a directly runnable config for PostgreSQL, Spring Boot, or cloud providers. Enforcement requires **trusted registries, authorization layers, workflow engines, connectors, tests, and evidence stores**.

~~~yaml
deletionVerificationPolicy:
  policyId: TEST_DATA_DELETION
  version: "4.0"
  approvalState: APPROVED
  dataOwnerRole: dataset_owner
  privacyReviewerRole: privacy_governance
  recordManagerRole: records_governance
  platformSecurityOwnerRole: security_engineering
  testOwnerRole: quality_engineering
  trustedSourceOfRecordRegistryRef: DATA_INVENTORY
  trustedRecordClassRegistryRef: RECORD_CLASSES
  trustedRetentionRegistryRef: RETENTION_POLICY_DECISIONS
  trustedHoldRegistryRef: AUTHORIZED_HOLDS
  trustedCopyRegistryRef: DATA_COPY_LINEAGE
  trustedIdentityRegistryRef: SUBJECT_IDENTITY_AND_TENANT_BINDINGS

  requestDecision:
    requireAuthenticatedAuthorizedRequester: true
    resolveSubjectTenantFromTrustedContext: true
    verifyDelegatedRepresentationWhenApplicable: true
    requireApprovedPurposeAndRecordClassScope: true
    prohibitClientProvidedDeletionAuthority: true
    recordDecisionVersionAndPolicyRefs: true
    evaluateCurrentValidHoldBeforeDestructiveAction: true
    unknownRecordClassAction: RESTRICT_AND_REVIEW
    unknownSubjectMappingAction: RESTRICT_AND_REVIEW

  servingSafety:
    requireEffectiveRestrictionWhenDecisionApplies: true
    forbidStaleDataFromCacheSearchExportAndAi: true
    recheckCurrentDecisionOnSensitiveEgress: true
    requireVersionAwareReplayAndRestoreSuppression: true
    forbidOldUpdateReactivatingDeletedValue: true
    prohibitReportCompletionFromApiAcceptedAlone: true

  execution:
    requirePerCopyTasksAndIdempotencyKeys: true
    requireTaskOwnerAndOperationScope: true
    requireBoundedRetriesAndReconciliation: true
    requireCopySpecificCompletionEvidence: true
    preserveInScopeValidHoldRecords: true
    requireNegativeOverDeletionTests: true
    prohibitRawPiiInTaskLogsAndDlq: true
    noUnknownCopyAutomaticPass: true

  stores:
    database:
      testFieldRowAndCascadeSemantics: true
      testRelatedRowsAndSoftDeleteBypass: true
      testConcurrencyAndRowOwnership: true
    cache:
      testInvalidationStaleFillAndCrossTenantKeys: true
    searchAndAi:
      testTextOcrPreviewEmbeddingsChunksSummariesAndAcl: true
    eventStream:
      testBeforeAfterTombstoneRetriesAndReplay: true
      testOutOfOrderAndDuplicateEvents: true
    analyticsAndExports:
      testMaterializedViewsAndRawDerivedCopies: true
      reviewAggregateLinkabilityBeforeRetention: true
    logsAndQa:
      testTelemetrySinksAndCiArtifactsWithSyntheticCanaries: true
      prohibitUnreviewedProductionFixtures: true
    backups:
      requireRestoreReconciliationBeforeServing: true
      requireFullIncrementalAndKeyScopeReview: true
      recordProviderEvidenceLimitations: true
    vendors:
      requireRecipientSubprocessorAndFeatureScope: true
      distinguishAcceptedCompletedAndAttested: true
      requireReturnAndDispositionWorkflowAtExit: true

  assurance:
    requireIndependentExpectedStateOracle: true
    requireMetadataAndEffectiveAccessAssertions: true
    requireSourceToSinkCopyCoverage: true
    requirePositiveAndNegativeTests: true
    requireEvidenceScopeAndTime: true
    distinguishDirectVerificationFromVendorAttestation: true
    prohibitAllCopiesDeletedClaimWithoutProof: true

  decisions:
    successState: VERIFIED_IN_SCOPE
    partialState: PARTIALLY_VERIFIED
    holdState: HOLD_APPLIED
    unknownState: UNKNOWN_OR_UNVERIFIED
    failureState: FAILED_REQUIRES_REMEDIATION
    requireOutstandingCopiesAndLimitsInReport: true

  reassessmentTriggers:
    - new_data_source_or_copy
    - new_vendor_or_subprocessor
    - new_ai_or_search_index
    - new_record_class_or_hold
    - retention_policy_or_deletion_rule_change
    - schema_or_serializer_change
    - backup_or_restore_architecture_change
    - new_event_replay_or_queue_version
    - authorization_or_tenant_scope_change
    - cleanup_failure_or_data_resurrection
~~~

### Why Policy Needs Multiple Dimensions

A CONFIDENTIAL label never defines **WHEN TO DELETE**. Deletion needs **approved lifecycle triggers, eligible record classes, valid holds, and recipient-specific operations**, paired with execution verification. Rules must also guard against **over-deletion**, not solely under-deletion.

### Policy Changes Do Not Retroactively Fix the Past

When retention, holds, or vendor features shift, **queued tasks, restore plans, and existing approvals** may turn stale. Tests must confirm **current policy reconciliation and version binding** instead of assuming a new YAML file retroactively cleans all copies.

## 32. Deletion Evidence Manifest JSON: Properly Scoped and Bounded

Test reports record metadata by **decision, copy, operation, and evidence type** without duplicating data slated for deletion.

~~~json
{
  "verificationRef": "deletion-verification-test-008",
  "testRunRef": "ci-run-opaque-251",
  "policyRef": "TEST_DATA_DELETION@4.0",
  "decision": {
    "decisionRef": "deletion-decision-test-042",
    "decisionVersion": 3,
    "tenantRef": "tenant-test-a",
    "subjectRef": "subject-test-a",
    "requestedScopeRef": "EXPIRED_CONTACT_DATA",
    "recordClassRefs": ["CUSTOMER_CONTACT"],
    "holdDecisionRef": "hold-scope-review-opaque-1"
  },
  "coverage": {
    "sourceInventoryVersion": "DATA_INVENTORY@9",
    "copyLineageRef": "copy-graph-test-opaque-27",
    "observedEdges": 12,
    "unobservedCopyRefs": ["vendor-cold-backup-opaque"],
    "testFixtureRef": "DELETION_E2E_SYNTHETIC@2"
  },
  "perCopyResults": [
    {
      "copyRef": "primary-profile-test-copy",
      "operation": "FIELD_PURGE",
      "state": "VERIFIED",
      "evidenceType": "SQL_AND_AUTHORIZED_API_PROBE",
      "evidenceRef": "db-test-result-opaque-1"
    },
    {
      "copyRef": "search-index-test-copy",
      "operation": "SUPPRESS_AND_PURGE",
      "state": "VERIFIED",
      "evidenceType": "SYNTHETIC_SEARCH_PROBE",
      "evidenceRef": "search-test-result-opaque-2"
    },
    {
      "copyRef": "test-backup",
      "operation": "RESTORE_RECONCILIATION",
      "state": "RESTORE_SUPPRESSION_VERIFIED",
      "evidenceType": "ISOLATED_RESTORE_TEST",
      "evidenceRef": "backup-test-result-opaque-3"
    },
    {
      "copyRef": "vendor-cold-backup-opaque",
      "operation": "BACKUP_RETENTION_AND_DISPOSITION",
      "state": "PROVIDER_ATTESTED_WITH_LIMITATIONS",
      "evidenceType": "VENDOR_ATTESTATION",
      "evidenceRef": "vendor-letter-opaque-4",
      "limitations": ["NOT_PHYSICALLY_OBSERVED"]
    }
  ],
  "effectiveServingRestrictionTest": "PASS",
  "negativeCrossTenantTest": "PASS",
  "negativeOverDeletionTest": "PASS",
  "result": {
    "state": "PARTIALLY_VERIFIED",
    "reasonCodes": ["VENDOR_PHYSICAL_COPY_UNVERIFIED"],
    "ownerRef": "data-protection-test-owner",
    "recordedAt": "2026-11-30T09:30:00Z"
  }
}
~~~

### Never Mistake State Names for Proof

A record stamped `state=VERIFIED` lacking backing evidence proves nothing. Require binding to **runRef, actor/test identity, source/target versions, observed behavior, and scoped `evidenceRef`**; when a vendor merely sends a confirmation letter, record **attested** instead of fabricating physical storage inspection.

### Safeguard Metadata

`subjectRef` and `copyRef` remain **linkable**. Evidence stores need classification, IAM, retention, and auditing—never store raw emails, ID numbers, API keys, or full deleted records "as proof."

## 33. SQL Catalog: Decisions, Copy Graphs, Tasks, and Verification

This PostgreSQL example models **governance metadata**, not live application tables. Production implementations require **row-level authorization, immutable history, optimistic locking, foreign keys to registries, job leasing, and security boundaries**.

~~~sql
CREATE SCHEMA IF NOT EXISTS deletion_governance;

CREATE TABLE deletion_governance.deletion_decision (
    decision_ref             text PRIMARY KEY,
    decision_version         bigint NOT NULL,
    subject_ref              text NOT NULL,
    tenant_ref               text NOT NULL,
    request_scope_ref        text NOT NULL,
    policy_ref               text NOT NULL,
    hold_decision_ref        text,
    approved_action_ref      text NOT NULL,
    decision_state           text NOT NULL,
    authorized_by_ref        text NOT NULL,
    approved_at              timestamptz NOT NULL
);

CREATE TABLE deletion_governance.deletion_copy (
    copy_ref                 text PRIMARY KEY,
    decision_ref             text NOT NULL
        REFERENCES deletion_governance.deletion_decision(decision_ref),
    asset_ref                text NOT NULL,
    destination_ref          text NOT NULL,
    source_lineage_ref       text NOT NULL,
    record_class_ref         text NOT NULL,
    effective_label_ref      text NOT NULL,
    retention_policy_ref     text NOT NULL,
    disposition_state        text NOT NULL,
    current_evidence_ref     text,
    last_verified_at         timestamptz
);

CREATE TABLE deletion_governance.deletion_task (
    task_ref                 text PRIMARY KEY,
    decision_ref             text NOT NULL
        REFERENCES deletion_governance.deletion_decision(decision_ref),
    copy_ref                 text NOT NULL
        REFERENCES deletion_governance.deletion_copy(copy_ref),
    idempotency_ref          text NOT NULL,
    operation_ref            text NOT NULL,
    task_state               text NOT NULL,
    attempt_count            integer NOT NULL DEFAULT 0,
    last_reason_code         text,
    last_attempt_at          timestamptz,
    completed_at             timestamptz,
    UNIQUE (decision_ref, copy_ref, idempotency_ref)
);

CREATE TABLE deletion_governance.deletion_verification (
    verification_ref         text PRIMARY KEY,
    task_ref                 text NOT NULL
        REFERENCES deletion_governance.deletion_task(task_ref),
    method_ref               text NOT NULL,
    evidence_ref             text NOT NULL,
    assurance_state          text NOT NULL,
    coverage_ref             text NOT NULL,
    policy_version_ref       text NOT NULL,
    source_version_ref       text NOT NULL,
    observed_at              timestamptz NOT NULL
);

CREATE TABLE deletion_governance.deletion_exception (
    exception_ref            text PRIMARY KEY,
    decision_ref             text NOT NULL
        REFERENCES deletion_governance.deletion_decision(decision_ref),
    copy_ref                 text,
    exception_type_ref       text NOT NULL,
    authority_ref            text NOT NULL,
    reason_code              text NOT NULL,
    scope_ref                text NOT NULL,
    review_due_at            timestamptz,
    resolved_at              timestamptz
);
~~~

### Never Use the Governance Catalog Directly to Delete Application Data

These tables store only **decision/task/evidence refs**. Systems must resolve **actual subject mappings** through an authorized service, confirming allowed record classes and holds before touching application DBs. Never run SQL `DELETE` from unchecked request `subjectRef`s.

### One Decision Can Span Multiple Record Classes

The schema assigns one `request_scope_ref` per `decision_ref`; production may need a **`decision_record_class` join table** alongside **copy version/subject scoping**. This minimal layout illustrates lifecycle concepts rather than replacing full governance schemas.

## 34. SQL Queries Detecting Pending Copies and False Completion

~~~sql
-- Copies lacking verified evidence within applicable scope.
SELECT
    c.decision_ref, c.copy_ref, c.asset_ref,
    c.destination_ref, c.disposition_state,
    c.last_verified_at
FROM deletion_governance.deletion_copy AS c
WHERE c.disposition_state IN (
    'UNKNOWN', 'PENDING', 'PARTIAL', 'PROVIDER_ATTESTED_ONLY'
)
   OR c.last_verified_at IS NULL;

-- Tasks marked COMPLETED yet missing verification evidence.
SELECT
    t.task_ref, t.copy_ref, t.task_state,
    t.completed_at
FROM deletion_governance.deletion_task AS t
WHERE t.task_state = 'COMPLETED'
  AND NOT EXISTS (
      SELECT 1
      FROM deletion_governance.deletion_verification AS v
      WHERE v.task_ref = t.task_ref
  );

-- Tasks needing retries or carrying indeterminate outcomes.
SELECT
    decision_ref, copy_ref, task_ref,
    operation_ref, task_state, attempt_count, last_reason_code
FROM deletion_governance.deletion_task
WHERE task_state IN ('RETRY_REQUIRED', 'INDETERMINATE', 'FAILED');

-- Unresolved or review-due exceptions and holds.
SELECT
    decision_ref, exception_ref, copy_ref,
    exception_type_ref, scope_ref, review_due_at
FROM deletion_governance.deletion_exception
WHERE resolved_at IS NULL;

-- Decisions still pending in aggregate status.
SELECT
    decision_ref, tenant_ref, request_scope_ref,
    decision_state, approved_at
FROM deletion_governance.deletion_decision
WHERE decision_state IN (
    'PARTIALLY_VERIFIED', 'UNKNOWN_OR_UNVERIFIED', 'RETRY_REQUIRED'
);
~~~

### Queries Provide Actionable Signals Only

Seeing zero pending rows **does not prove all copies are deleted**: a copy could be **missing from inventory**, evidence could be stale, or tasks could target the wrong record. Completion gates must validate against **known copy graphs, required verification methods, current versions, and accepted exceptions**, not merely `COUNT(*)=0`.

### Keep Reports Free of Exposed Data

Queries should emit only **opaque IDs and reason codes**, never pulling `contactEmail` or raw tickets into dashboards. Even metadata read access for ongoing deletions should remain restricted.

## 35. Pseudocode: Authorize, Suppress, Dispatch, Verify, Reconcile

~~~text
function processDeletionRequest(request, actor):
    assertAuthenticated(actor)
    subject = trustedSubjectDirectory.resolveAuthorizedTarget(actor, request)
    if subject is null:
        return SAFE_DENIAL_OR_NONDISCLOSING_RESPONSE

    purpose = trustedPurposeRegistry.resolve(request.scopeRef)
    policy = trustedRecordLifecycleRegistry.currentFor(subject, purpose)
    hold = trustedHoldRegistry.currentScopedHolds(subject)
    if purpose is null or policy is null:
        return RESTRICT_AND_REVIEW("MISSING_LIFECYCLE_DECISION")

    decision = trustedDecisionEngine.evaluate(
        subject, policy, hold, actor.action
    )
    if decision.unauthorized:
        return DENY("ACTION_NOT_ALLOWED")

    persistDecisionAndVersionAtomically(decision)
    enforceServingGateForEligibleScope(decision)

    copies = trustedCopyRegistry.resolveRequiredCopies(
        subject, decision.eligibleRecordClasses, decision.version
    )
    if copies.unresolvedOrUnknown:
        recordFinding("COPY_INVENTORY_INCOMPLETE", copies.unknownRefs)
        keepExternalEgressRestrictedForAffectedData(decision)

    for copy in copies.known:
        if decision.validHoldAppliesTo(copy):
            registerScopedHoldAndRestrictedAccess(copy, decision)
        else:
            enqueueIdempotentTask(
                decisionRef = decision.ref,
                decisionVersion = decision.version,
                copyRef = copy.ref,
                action = chooseApprovedDisposition(copy, policy)
            )

    return ACCEPTED_WITH_DECISION_REF(decision.ref)

function reconcileDeletion(decisionRef):
    decision = trustedDecisionRegistry.getCurrent(decisionRef)
    ensureServingGateActiveForAffectedScope(decision)

    for task in trustedTaskRegistry.tasks(decision):
        if task.isStaleAgainstCurrentDecision():
            quarantineOrReplan(task)
            continue
        result = executeOrQueryCurrentTaskStatusIdempotently(task)
        evidence = verifyWithApprovedMethod(
            task.copyRef, result, decision,
            includeNegativeServingAndResurrectionChecks = true
        )
        recordMetadataOnlyEvidence(task.ref, evidence)

    outstanding = evaluateCopyCoverageAndExceptions(decision)
    if outstanding.any:
        return PARTIALLY_VERIFIED_WITH_REASONS(outstanding)
    return VERIFIED_IN_DECLARED_SCOPE(decision.ref)
~~~

### Never Confuse Test Oracles with Implementations

This pseudocode models **the workflow requiring verification**. Test oracles need **independent expected decisions** rather than testing code against its own generated outputs. In production, **atomic persistence + serving gates** must prevent crashes between persisting a decision and enforcing the gate.

### Safety-First Ordering

Enforce **durable decisions + restrictions ahead of long-running tasks**; where distributed transactions do not exist, rely on **outboxes/sagas/reconciliation** and fail-safe egress controls to minimize exposure windows.

## 36. Java: Decision Model by Record Class and Valid Hold

This **Java 17 records** snippet uses record classes and scoped holds to illustrate **preventing over-deletion**. It performs no identity verification, lacks legal knowledge, and **does not mutate databases**; callers must supply **trusted, pre-authorized scope** and current policies.

~~~java
package com.example.dataprotection.deletion;

import java.util.Objects;
import java.util.Set;

enum RecordClass {
    CONTACT, TEMP_ATTACHMENT, INVOICE, INCIDENT_EVIDENCE
}

enum DispositionAction {
    DELETE_ELIGIBLE,
    RETAIN_RESTRICTED,
    REVIEW_REQUIRED
}

record DeletionContext(
    String tenantRef,
    String subjectRef,
    Set<RecordClass> eligibleClasses,
    Set<RecordClass> validHoldClasses,
    long policyVersion
) {
    DeletionContext {
        Objects.requireNonNull(tenantRef);
        Objects.requireNonNull(subjectRef);
        Objects.requireNonNull(eligibleClasses);
        Objects.requireNonNull(validHoldClasses);
        eligibleClasses = Set.copyOf(eligibleClasses);
        validHoldClasses = Set.copyOf(validHoldClasses);
    }
}

record DispositionDecision(
    RecordClass recordClass,
    DispositionAction action,
    long policyVersion
) {}

final class DeletionDecisionPolicy {
    private DeletionDecisionPolicy() {}

    static DispositionDecision decide(
        DeletionContext context,
        RecordClass recordClass
    ) {
        Objects.requireNonNull(context);
        Objects.requireNonNull(recordClass);
        if (context.policyVersion() <= 0) {
            return new DispositionDecision(
                recordClass, DispositionAction.REVIEW_REQUIRED,
                context.policyVersion()
            );
        }
        if (context.validHoldClasses().contains(recordClass)) {
            return new DispositionDecision(
                recordClass, DispositionAction.RETAIN_RESTRICTED,
                context.policyVersion()
            );
        }
        if (context.eligibleClasses().contains(recordClass)) {
            return new DispositionDecision(
                recordClass, DispositionAction.DELETE_ELIGIBLE,
                context.policyVersion()
            );
        }
        return new DispositionDecision(
            recordClass, DispositionAction.REVIEW_REQUIRED,
            context.policyVersion()
        );
    }
}
~~~

### Why Check Order Matters

The example prioritizes **valid holds** ahead of **eligible deletion** for a record class. In real deployments, **holds must resolve to exact subjects/records, legal authority, and current validity**, never trusting a raw Set from the client. An unlisted class may require retention even without a hold—never delete merely because no hold exists.

### Do Not Claim Production Readiness from This Snippet

This code performs **no** authentication, auditing, source mapping, transactional gating, or copy propagation. It serves solely to unit test a **pure decision function** over trusted inputs—never wire it directly as a deletion endpoint.

## 37. JUnit 5: Testing Eligible, Held, and Unknown Policies

~~~java
package com.example.dataprotection.deletion;

import java.util.Set;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class DeletionDecisionPolicyTest {
    private static DeletionContext scenario(long policyVersion) {
        return new DeletionContext(
            "tenant-test-a",
            "subject-test-a",
            Set.of(RecordClass.CONTACT, RecordClass.TEMP_ATTACHMENT),
            Set.of(RecordClass.INVOICE),
            policyVersion
        );
    }

    @Test
    void eligibleContactCanBeDeletedInApprovedScope() {
        DispositionDecision decision =
            DeletionDecisionPolicy.decide(scenario(4), RecordClass.CONTACT);
        assertEquals(DispositionAction.DELETE_ELIGIBLE, decision.action());
        assertEquals(4, decision.policyVersion());
    }

    @Test
    void heldRecordMustNotBeHardDeleted() {
        DispositionDecision decision =
            DeletionDecisionPolicy.decide(scenario(4), RecordClass.INVOICE);
        assertEquals(DispositionAction.RETAIN_RESTRICTED, decision.action());
    }

    @Test
    void unlistedRecordNeedsReviewInsteadOfDefaultDeletion() {
        DispositionDecision decision = DeletionDecisionPolicy.decide(
            scenario(4), RecordClass.INCIDENT_EVIDENCE
        );
        assertEquals(DispositionAction.REVIEW_REQUIRED, decision.action());
    }

    @Test
    void staleOrMissingPolicyVersionFailsSafe() {
        DispositionDecision decision =
            DeletionDecisionPolicy.decide(scenario(0), RecordClass.CONTACT);
        assertEquals(DispositionAction.REVIEW_REQUIRED, decision.action());
    }

    @Test
    void holdOverridesDeletionEligibility() {
        DeletionContext context = new DeletionContext(
            "tenant-test-a",
            "subject-test-a",
            Set.of(RecordClass.CONTACT),
            Set.of(RecordClass.CONTACT),
            4
        );
        DispositionDecision decision =
            DeletionDecisionPolicy.decide(context, RecordClass.CONTACT);
        assertEquals(DispositionAction.RETAIN_RESTRICTED, decision.action());
    }
}
~~~

**This illustrative example has not been compiled/run against a project**; executing it requires JUnit 5 dependencies and a compatible JDK. These tests validate **decision logic only**—they do not prove contacts disappeared from REST APIs, search, Kafka, or backups; write dedicated integration and E2E tests for those layers.

### Expanding the Suite

Add tests for **revoked/newly applied holds, multi-record-class requests, delegation, tenant mismatches, and policy version transitions** driven by inputs resolved via a trusted authorization service. Parameterized tests fit eligible/hold/policy matrices nicely.

## 38. Spring Boot + Testcontainers: Skeleton for Primary Deletion Verification

Testing against an ephemeral real DB catches **JPA mapping, SQL update/delete, transaction boundary, RLS, trigger, and outbox bugs** missed by mocks. Testcontainers alone does not make production data safe—seed strictly with **verified synthetic data**.

~~~java
package com.example.dataprotection.integration;

import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@SpringBootTest
@Testcontainers
class ContactDeletionIntegrationTest {
    @Container
    static final PostgreSQLContainer<?> database =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("deletion_testdb")
            .withUsername("test_fixture_user")
            .withPassword("inert-test-only-password");

    @DynamicPropertySource
    static void configureDatasource(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", database::getJdbcUrl);
        registry.add("spring.datasource.username", database::getUsername);
        registry.add("spring.datasource.password", database::getPassword);
    }

    @Test
    void eligibleContactShouldNotBeReadableAfterDeletion() {
        // 1. Seed synthetic tenant A/B data with known record classes.
        // 2. Create trusted deletion decision for A's eligible contact.
        // 3. Execute application service, not arbitrary raw SQL.
        // 4. Assert A's contact gone or restricted by approved semantics.
        // 5. Assert held invoice A and all records B remain correct.
        // 6. Inspect outbox, API, logs and per-copy task status.
        // 7. Separate E2E jobs must verify search/vendor/backup paths.
    }
}
~~~

### Skeleton Limitations

Assertions appear as comments because repository schemas and application APIs are omitted. Executing it requires **migrations, test principals, repositories/HTTP endpoints, and fixtures** from your project. Never treat this skeleton as a passing test; it demonstrates test architecture and boundaries.

### Isolation and Cleanup

Keep test DBs/containers inside **isolated test networks** with zero production credentials or live outbound SMS/email/payment URLs. Protect stdout/logs and container volumes; **container stopped** does not guarantee all underlying snapshots/artifacts were purged.

## 39. Property-Based and Metamorphic Tests for Deletion

Verify core properties across diverse **subjects, tenants, record classes, holds, versions, and copy graphs** generated synthetically.

| Property Under Defined Conditions | Meaning |
| --- | --- |
| **Idempotent deletion** | Repeated `D` on identical scope causes zero over-deletion. |
| **Scope isolation** | Deleting A never alters B when policies/relations are disjoint. |
| **Hold safety** | Adding valid holds never deletes additional protected records. |
| **No permission widening** | Lower-privileged actor cannot delete more than higher-privileged actor. |
| **No stale reactivation** | Old updates/replays cannot re-expose restricted data. |
| **Copy coverage monotonicity** | Discovering a new copy never widens `verified` claims automatically. |
| **Completion evidence** | Never `VERIFIED` if required copies lack verification or valid exception evidence. |
| **Version coherence** | Stale decisions/versions never overwrite newer restrictions. |
| **No over-deletion** | Ineligible classes are never deleted merely for sharing a subject. |
| **Restore safety** | Post-reconciliation, restored data cannot serve outside scope. |

### Avoid Misapplying Properties Out of Context

**"More holds mean fewer deletes"** applies strictly within a single policy model and scope rather than replacing other legal evaluations. **"Deletion is monotonic"** does not mean a record can never be **legitimately re-created**; distinguish **object generations, fresh source data, and old decisions** so stale deletes do not wipe newly created subjects.

### Fault Injection

Inject **vendor timeouts, broker duplicates, registry outages, partial task failures, stale read replicas, lost ACKs, DB transaction rollbacks, and snapshot restores**; verify **safety first**, followed by liveness/convergence once dependencies recover.

## 40. CI/CD Gates and Release Tests for Deletion

Schema/mapping updates can spawn **new copies** or break deletion lookup keys. CI must inspect **data inventories, schema migrations, connector changes, retention policies, and deletion workflows** pre-release.

~~~mermaid
flowchart TD
  CH["Code/schema/connector/config change"] --> DIFF["Diff data maps and new copies"]
  DIFF --> POL["Check record classes, labels, retention, holds"]
  POL --> CONTRACT["Verify deletion/restore/recipient contracts"]
  CONTRACT --> UNIT["Unit decision and authorization tests"]
  UNIT --> INT["Integration synthetic deletion/replay tests"]
  INT --> E2E["API, index, log, export and restore probes"]
  E2E --> G{"Critical deletion safety gaps?"}
  G -->|Yes| B["Block affected release/egress; assign findings"]
  G -->|No| A["Approve only verified scope"]
  A --> MON["Runtime monitoring and reconciliation"]
  MON --> TR{"New copy, incident or policy drift?"}
  TR -->|Yes| DIFF
  B --> FIX["Remediate, re-review and rerun tests"]
  FIX --> POL
~~~

### What Release Gates Should Verify

- Are **new fields, JSON paths, backups, CDC topics, and vendor AI features** registered in the copy graph?
- Does the deletion workflow carry **current source-to-subject mappings** and proper permissions?
- Do unit **hold/cross-tenant/no-overdelete** tests PASS?
- Do integration **DB + outbox + retry** tests PASS?
- Do E2E **cache/search/API/export and restore suppression** probes PASS within declared scope?
- Does vendor evidence match **current service/region/feature/period** rather than stale letters?
- Do test logs/failures leak synthetic canaries?
- Do **physical erasure claims** match real evidence or properly record attested/unknown?

### Scoped Blocking Without Freezing Unrelated Releases

If a new analytics feature lacks deletion support, **block sensitive data from entering that feature** while permitting verified internal flows per policy. That restriction must be **technically enforced**, not an empty promise to "fix later" while syncing full customer profiles.

## 41. Metrics/KRIs: Deletion Effectiveness and Copy Lifecycle

Metrics should track **decision accuracy, serving safety, graph completeness, per-copy results, and restoration risk**, not merely HTTP DELETE 200 counts.

| Metric/KRI | Meaning | Investigation Signal |
| --- | --- | --- |
| **Authorized decision rate** | Requests with verified identity/action/scope | Cross-tenant deletes or missing approvals. |
| **Record-class scope correctness** | Accurate handling of eligible/held/excluded classes | Over-deletion and under-deletion. |
| **Serving restriction latency** | Delay from effective decision to blocked serving | Caches/indexes/exports serving raw data. |
| **Primary disposition verified** | DB/source behavior confirmed via tests/receipts | Soft deletes miscounted as hard deletes. |
| **Downstream task completion** | Copy tasks reaching expected terminal states | Consumer lag and retry backlogs. |
| **Required-copy inventory coverage** | Known graph vs. newly discovered sinks | Shadow logs/exports/AI/vendors. |
| **Unknown/unverified copies** | Copies lacking adequate evidence | False global completion claims. |
| **Vendor attestation backlog** | Providers awaiting confirmation or scoped narrowly | Unverified subprocessors/backups. |
| **Restore reconciliation pass rate** | Restores reapplying active deletion decisions | Historical resurrection incidents. |
| **Replay resurrection attempts** | Stale create/update events rejected | Tombstone/versioning defects. |
| **Over-deletion incidents** | Misclassified eligible vs. retained records | Bad cascades, hold parsing, or mapping bugs. |
| **Hold-handling exceptions** | Active holds overdue for review | Hold scope creep, unlawful purge risk. |
| **Timeout/indeterminate tasks** | Unknown vendor/broker states | Blind retries or premature success flags. |
| **Index/cache stale serving** | Search/CDN serving post-gate stale values | Invalidation races or policy bypasses. |
| **Secret/PII canary hits in logs** | Test runs emitting raw forbidden fields | Debug/telemetry leakage. |
| **Deletion decision version drift** | Tasks applying outdated versions | Stale jobs rolling back or deleting new records. |
| **Data return/offboarding completeness** | Revocations/exports/dispositions per vendor | Lingering external copies post-exit. |
| **Evidence scope completeness** | Tests covering current copies/actions/versions | Outdated PASS reused on new releases. |

### Avoid Spawning PII Inside Monitoring

Use **decisionRef, copyRef, recordClassRef, policyRef, reasonCode, resultState, and duration buckets**. Never attach `contactEmail`, phone numbers, or `identityDocument` to metric labels, stack traces, or alert webhooks. Since `subjectRef` can remain linkable, restrict dashboard access and retention too.

### "100% Deletion Success" Can Lie

If the denominator includes only **tasks executed** while an export bucket had no task created, 100% masks an uninventoried copy. Separate **discovered required copies, observed outcomes, outstanding copies, provider-attested bounds, and unknown paths**.

## 42. E2E Deletion Test Matrix: Positive, Negative, and Fault Injection

| Scenario | Expected |
| --- | --- |
| Subject A submits valid contact deletion | Decision authorized, scoped to right record/purpose. |
| Subject A requests tenant B deletion | Denied; B unchanged and undisclosed. |
| Client supplies `tenantRef` differing from auth context | Untrusted `tenantRef` ignored/rejected. |
| Delegated agent lacking DELETE permission | Denied for DELETE even if READ is permitted. |
| Unspecified scope without safe policy default | `REVIEW_REQUIRED`, never wipe entire account. |
| Contact deleted while invoice carries valid hold | Eligible contact handled; invoice retained restricted. |
| Hold protects one attachment only | Does not indefinitely hold unrelated ticket/account records. |
| Unknown record class encountered | Do not hard-delete; owner review. |
| Valid hold released | Re-evaluate current retention without over-purging. |
| Retention trigger not yet due | Do not delete prematurely on assumed schedules. |
| Duplicate delete request with identical idempotency key | Zero duplicate destructive workflows. |
| Deletion job retries post-timeout | Idempotent; vendor status queried if supported. |
| Concurrent user PATCH mid-deletion | Cannot write stale contact back past gate. |
| New record generation reuses identifier | Old delete event does not wipe newer generation. |
| DB soft-delete `flag=true` | API/search/exports stop serving; raw row still classified. |
| DB hard-delete row | Exact row/children cleaned without breaking FKs or held records. |
| Cascade delete over order items | Eligible children only; ledgers intact. |
| SQL trigger archives old contact into audit table | Properly labeled/restricted; no auto global done. |
| Materialized view retains stale email | Refreshed/invalidated; synthetic queries return empty. |
| Search index still holds OCR/thumbnails | Derived copies have dedicated tasks and verification. |
| Vector index retains chunks of deleted ticket | Retrieval blocked/invalidated/reindexed per policy. |
| AI summary contains old contact details | Output cache/summary evaluated and stopped from serving. |
| GET status immediately post-accept | Never claims global system completion prematurely. |
| HTTP error returns full deleted object | Fails output minimization/log safety. |
| Querying deletion status of another subject | Denied/non-disclosing response without leaking metadata. |
| Cache stale-fill race post-invalidation | Cannot repopulate raw contacts. |
| CDN caches strictly by URL path | Cannot mix A/B tenants or serve restricted values. |
| Mobile offline sync days later | Does not re-upload deleted values; follows convergence rules. |
| Vendor API returns HTTP 202 | Status `ACCEPTED`, never `VERIFIED`. |
| Vendor deletion times out with ambiguous response | `INDETERMINATE`, query/reconcile rather than marking done. |
| Vendor deletes primary while search retains data | `PARTIAL`, unresolved copy listed explicitly. |
| Vendor backup relies solely on confirmation letter | `PROVIDER_ATTESTED` with documented limitations. |
| New vendor AI subprocessor receives tickets | Reassess recipient/retention; never auto-approved. |
| OAuth revoked while vendor copies persist | Offboarding incomplete. |
| Kafka DELETE tombstone emitted | Accurate consumer state plus decision/version evidence. |
| Old Kafka UPDATE arrives post-DELETE | Cannot resurrect restricted data. |
| Broker DLQ still carries raw before-image | Copy/retention/ACL reviewed; not all-copies-done. |
| Consumer processes duplicate events | Idempotent with zero unexpected copies. |
| V1 event replays into V2 consumer | Current decision/field policy blocks raw emission. |
| CDC bootstraps from pre-delete backup | Reconciles/suppresses prior to serving. |
| Full restore from stale snapshot | Deleted contacts withheld from users/vendors post-ledger sync. |
| PITR restore holds WAL history | Scoped backup evidence; no false physical-purge claim. |
| Encrypted backup key holds broad grants | Decrypt access and restore controls reviewed. |
| Destroying shared key to delete A | Blocked if harming B or held records. |
| Crypto erasure alongside unencrypted CSV export | Cannot claim `all-copies-erased`. |
| Previously downloaded CSV report | Distinguish managed URL purge from external local copies. |
| Logs record contact in request body | Scan finding; trigger retention/incident/sanitization. |
| Test fixture uses live identity document | Fails fixture policy; swap to synthetic fixture. |
| CI JUnit XML prints raw canary | Blocks artifact publication; fix logger. |
| QA restore points to live SMS gateway | Network block halts side effects. |
| Subject mapping misses one vendor ID | Coverage incomplete; blocks completion. |
| Data map omits new analytics sink | Discovery drift flags unmapped copy. |
| Decision upgraded while task queued | Stale task re-evaluated or quarantined. |
| Old hold event attempts to overwrite new decision | Version guard blocks rollback. |
| Vendor cannot verify backup purge | `UNKNOWN`/`ATTESTED`, never `VERIFIED` physical deletion. |
| Purpose still active on sibling record class | Preserves active class even when contact purpose ended. |
| New source field missing from deletion map | CI gate flags schema/copy drift. |
| READ-only role attempts bulk DELETE | `DENY`, metadata-only audit. |
| Bulk delete includes foreign tenant | Scope filters and negative tests protect B. |
| Incident evidence under valid hold | Segregated evidence store with owner/expiry/review. |
| One subject spans multiple classes | Per-class decision/evidence, not one boolean. |
| Serving PASS while backup unknown | `PARTIAL` or `VERIFIED_SERVING_ONLY`, never `ALL_COPIES`. |

### Suite Execution Order

**Unit:** decisions, holds, versions, idempotency. **Integration:** SQL/cascades/outbox, API auth, caches/indexes/brokers. **E2E:** source→derived→consumer/vendor with synthetic probes. **Recovery:** isolated restores applying current decisions. **Governance:** evidence and copy-graph closure. **Fault tests:** timeouts, duplicates, out-of-order events, partial outages, stale configs.

### Separate Missing-Evidence Failures from Security Leaks

A vendor failing to supply an attestation is an **ASSURANCE_GAP**; an API returning a deleted contact to an unauthorized caller is a **RUNTIME_SECURITY_FAILURE**. Both block full completion yet carry different urgency and remediation workflows.

## 43. Incident Runbook for Undeleted or Resurrected Data

If data continues serving post-deletion, assess **disclosure risk** and **trace the resurrection source**—never run DELETE once more and close the ticket.

### Response Steps

1. **Triage:** Confirm `decisionRef`/version, subject/tenant scope, record class, source/copy, timeline, and failure type without pasting raw PII into public tickets.
2. **Contain:** Block reads, exports, AI retrieval, or vendor syncs; invalidate caches or pause replay paths as scoped.
3. **Resolve authority:** Check current retention/hold/purpose policies so valid evidence is not wiped mistakenly.
4. **Locate source:** Primary DB, snapshots, CDC replay, stale ORM caches, search indexes, SaaS syncs, or manual imports.
5. **Assess exposure:** Which actors/recipients could read it, window, data categories, actual vs. plausible disclosure, and impacted copies.
6. **Fix root cause:** Version fencing, copy mappings, consumer idempotency, restore gates, SQL cascades, index invalidation, or vendor task logic.
7. **Re-run scoped tasks:** Execute idempotently with per-copy receipts and sanitized retry logs.
8. **Verify no-serving and no-overdeletion:** Test actors A/B, held record classes, exports, cached variants, and replay/restore paths.
9. **Handle obligations:** Where real exposure occurred, engage incident/legal/privacy teams under governing policy without inventing notification deadlines.
10. **Update governance:** Refresh copy inventory, schema/retention/hold mappings, runbooks, test matrices, and monitoring.

### Distinguish Rollback from Full Restoration

If a bug accidentally **over-deletes** valid records, never blindly restore the entire production DB from backup, as that resurrects legitimately deleted data belonging to other subjects. Execute **targeted recovery gated by current decisions/holds and authorization** prior to serving.

### Statuses and Evidence

Log **`EGRESS_BLOCKED, ROOT_CAUSE_IDENTIFIED, PRIMARY_FIXED, SEARCH_RECONCILED, REPLAY_SUPPRESSED, RESTORE_TEST_PASSED, VENDOR_ATTESTATION_PENDING`**—never mark "resolved" based on a single canary query coming up empty.

## 44. Deletion Reports: Honest Conclusions

Strong reports separate **directly verified surfaces**, **provider-attested scopes**, **unlocated copies**, and **controlled holds**.

| Claim | Suitable Evidence | Recommended Wording |
| --- | --- | --- |
| **Primary contact field purged** | Authorized SQL read + API test, pinned version | "Verified at primary DB within declared scope." |
| **API stops serving contact** | Positive/negative REST/search tests | "No-serving verified across tested routes and roles." |
| **Vendor processed deletion** | Vendor job receipt/status | "Vendor reported completion for records X; backup unverified." |
| **Search/vector index returns empty** | Scoped queries/ACL, index version | "Inspected query/retrieval routes no longer return record." |
| **Backup suppressed on restore** | Isolated restore + current ledger replay | "Restore suppression verified for restore path Y." |
| **All physical copies destroyed** | Only when backed by direct evidence across all stores | Prohibited when backed only by logical deletion or narrow attestations. |
| **Valid hold retained** | Approved hold scope + restricted read tests | "Retained under scoped hold; excluded from disallowed uses." |
| **Unknown historical copy** | Copy registry gap/finding | "Disposition pending/unknown; owner and remediation assigned." |

### Bind Confidence to Versions

A test passed last quarter on connector v2 does not clear connector v3 after adding an AI log sink. Reports must record **decisionVersion, policyVersion, data-map/copy-graph version, integration version, test environment, time window, and observed outputs**.

### Technical Proof Differs from Legal Assurance

Tests verify technical behavior within tested bounds; determining statutory/contractual compliance still requires **owner/legal/privacy sign-off**. Never equate technical `VERIFIED_IN_SCOPE` with global compliance across all jurisdictions.

## 45. Case Study: Contact Deletion on a Multi-Tenant Delivery Platform

An e-commerce company operates **Spring Boot + PostgreSQL + Kafka + Redis/CDN + OpenSearch/vector retrieval + warehouse + support SaaS**. Data Protection wants to test expired-purpose contact deletion, yet today tests only call the DELETE API and assert HTTP 204.

### Data and Lifecycle

~~~text
Primary DB:
  customer_profile:
    tenantRef, customerRef, contactEmail, contactPhone,
    savedAddress, preferences, updatedAt

  orders:
    tenantRef, orderRef, customerRef, orderStatus,
    shipmentRef, deliveryAddress, paymentRef

  invoices:
    tenantRef, invoiceRef, customerRef, financialRecord, createdAt

  support_ticket:
    tenantRef, ticketRef, customerRef, message,
    attachmentRefs, status, assignedAgentRef

  deletion_request:
    requestRef, tenantRef, subjectRef, state, createdAt

Approved fictional policy model for testing:
  subject A contact purpose ended:
    customerProfile.contactEmail/contactPhone eligible to delete
    old support contact excerpts require review and scoped cleanup

  subject A invoices:
    currently subject to a valid record-class hold
    retained in restricted store and not usable for marketing

  subject B (another tenant):
    no deletion request; data must remain unchanged

  shipment:
    some delivery evidence still under active approved purpose
    not all address records should be erased immediately

Current data labels:
  CONTACT, LOCATION, FINANCIAL_RECORD,
  SUPPORT_FREE_TEXT, LINKABLE_IDENTIFIER, AUTH_SECRET

Current status endpoint:
  DELETE /customers/{customerRef}
    -> SET customer_profile.deleted=true
    -> returns HTTP 204 synchronously
    -> no per-copy task/decision version
~~~

### Data Flows and Copies

~~~text
customer_profile + support_ticket
  -> Spring REST API / GraphQL
  -> CDC full before/after events
  -> Kafka topic customer-changelog-v1
  -> Kafka retry topic / DLQ / replay archive
  -> support SaaS workspace with AI summaries
  -> analytics warehouse customer_order_join
  -> CSV export bucket

customer_profile
  -> Redis customer cache
  -> CDN API response cache
  -> mobile app offline storage

support_ticket
  -> OpenSearch index
  -> OCR extracted text / attachment preview
  -> vector embeddings / AI retrieval chunks

shared operations
  -> gateway request/response logging
  -> APM error tracker
  -> CI test report and QA clone
  -> nightly full backup + incremental/WAL restore chain
~~~

### Test Events

~~~text
Event A:
  Authorized privacy workflow approves deletion D(version=5)
  subject A contact for expired purpose
  invoice record class is under valid hold

Event B:
  Java service marks customer_profile.deleted=true
  GET /customers/subjectA returns 404
  support SaaS and warehouse still have old contact

Event C:
  Redis invalidation runs, but concurrent cache fill re-inserts old email
  CDN cache key contains only URL path

Event D:
  Kafka deletion event version=5 is delayed
  older UPDATE event version=3 is replayed afterwards
  consumer applies it and recreates contact field

Event E:
  Search index removes ticket ID, but OCR document preview
  and vector chunks still contain old synthetic contact marker

Event F:
  Vendor support SaaS responds HTTP 202 to delete request
  team records global state "all copies deleted"
  SaaS AI summary and vendor backup status are unverified

Event G:
  Warehouse raw join remains readable by BI service account
  a CSV export was downloaded by an external partner last month

Event H:
  Team restores a pre-deletion PostgreSQL backup to QA
  restored service reconnects to live webhook
  it republishes subject A's old contact

Event I:
  Developer uses real customer support screenshot in JUnit report
  CI artifact retention is not documented

Event J:
  A data operator proposes DELETE FROM invoices WHERE customerRef=A
  to "finish the deletion" even though invoices have valid hold

Event K:
  User B from tenant B submits DELETE for subject A's customerRef
  endpoint trusts tenantRef from an HTTP header

Current tests:
  Test 1: DELETE returns 204
  Test 2: customer_profile.deleted == true
  Test 3: GET returns 404
  Nothing covers invalid authorization, hold, copies, replay or restore.
~~~

### Tasks for Learners

1. Define an **independent test oracle** from approved decision D, record classes, tenant, purpose, and holds.
2. Explain why **HTTP 204 + deleted flag + GET 404** are insufficient.
3. Map the **copy graph** from source across API/Redis/CDN, Kafka/DLQ, search/OCR/vector, SaaS/AI, warehouse/CSV, logs/CI, backups, and vendor subprocessors.
4. Propose a **state machine** and per-copy tasks incorporating idempotency and `decisionVersion`.
5. Identify **no-serving gate** routes requiring protection while async cleanup executes.
6. Design negative tests ensuring **tenant B cannot delete subject A** or inspect request status.
7. Build **SQL/source assertions** verifying contact cleanup while invoice holds and active shipments remain intact.
8. Design tests for **Redis stale fills, CDN cross-tenant caching, and mobile offline sync**.
9. Design replay tests proving **version 3 after version 5** cannot resurrect contacts.
10. Design tests over **search/previews/OCR/vectors/AI summaries** using synthetic markers.
11. Specify vendor deletion evidence separating **202 Accepted** from verified completion.
12. Evaluate warehouse/exports and **already-downloaded CSVs**, delineating controllable vs. uncontrollable surfaces.
13. Design a **restore test** preventing stale contact republication or live webhook calls.
14. Flag real customer screenshots in CI as an **incident and fixture-governance finding**.
15. Critique the proposal to `DELETE` all invoices against **valid hold rules**.
16. Define **metrics and completion reporting** documenting scope, provider attestations, and unknown copies.
17. Design tests for **retries/idempotency, partial outages, task timeouts, and schema changes**.
18. Present **remediation steps avoiding extra raw PII in logs or test fixtures**.

## 46. Reference Solution Guide for the Case Study

### Step 1 – Separate Decisions from Execution

Record **`DeletionDecision D(version=5)`** in a trusted ledger capturing **tenant A, subject A, eligible contact fields, support excerpt review, invoice hold, shipment purpose, and retention policy refs**. Never define D as "wipe everything for A." Protect request status and ledger reads with authorization; block user B's spoofed headers.

### Step 2 – Apply Serving Restrictions and Fix API Semantics

Marking `deleted=true` can serve as an interim flag, yet proves neither primary field cleanup nor derived copy disposal. Submission APIs should return **`ACCEPTED_FOR_EVALUATION` or `IN_PROGRESS`** per contract; status endpoints return **per-copy metadata** to authorized callers without raw contacts. **No-serving gates** block GET/search/export/AI retrieval immediately upon decision approval, ahead of async purge convergence.

### Step 3 – Handle Primary Stores by Record Class

Purge/suppress `contactEmail`/`contactPhone` and expired-purpose copies per policy; keep **invoices under valid holds** with restricted access; handle active shipments strictly per record class/purpose without wiping addresses wholesale. SQL assertions confirm **A's eligible contacts disposed, A's invoices retained-restricted, B intact**. Never blindly run `DELETE FROM invoices`.

### Step 4 – Idempotent Task Orchestration

Create dedicated tasks for **profile DB, API caches, search/OCR, vectors, Kafka consumers, warehouse, SaaS, export bucket, logs/QA, and restore evidence** carrying `copyRef`, `decisionVersion`, `operationRef`, `idempotencyRef`, owner, and receipts. Completion gates require matching target states; timed-out tasks transition to **`INDETERMINATE`** rather than `SUCCESS`.

### Step 5 – Prevent Cache Stale Fills and Cross-Tenant Leaks

Scope cache keys by **principal/tenant/contract** (or `no-store` for sensitive data) and re-check current decisions on hit/fill. Guard against concurrent fills racing invalidation. Test synthetic users A/B sharing `orderRef` to confirm zero cache crossover. Enforce lifecycle/sync bounds so mobile offline clients never re-upload stale deleted emails.

### Step 6 – Block Kafka Replay Resurrection

Consumers compare **durable current decision versions** against event versions/source generations. Stale UPDATE v3 cannot apply after deletion v5 if it revives contacts; duplicate DELETEs remain idempotent. Audit **before/after images, retry topics, DLQs, replay archives, and consumer logs** because old values still persist historically.

### Step 7 – Purge Derived Representations

Removing a search index ID while **OCR previews and vector chunks** retain canaries is insufficient. Execute cleanup across **object versions, thumbnails, OCR text, index segments, chunks, summaries, and caches**, validating with **synthetic retrieval/access probes** including denied actors. Where AI/vendor features lack granular deletion APIs, raise findings, restrict data egress, and track evidence.

### Step 8 – Handle Vendor 202 and Warehouse Copies

Vendor HTTP 202 signals **`REQUEST_ACCEPTED`**, never `ALL_COPIES_DELETED`. Poll vendor job statuses where available, probe synthetic API/search routes, gather **provider evidence covering stores/backups/subprocessors**, and log limitations. Process warehouse raw joins, views, and export buckets in scope; treat previously downloaded external partner CSVs as **non-reclaimable physically**, tracking recipient/contract follow-up and clear assurance caveats.

### Step 9 – Safe Restores

QA restores from pre-D snapshots must **isolate networks, disable production webhooks/SMS/email integrations**, apply the current deletion/correction/hold ledger, and assert A's contact stays unserved/unrepublished before opening services. Backups may age out per policy, yet must never **restore out-of-scope restricted records**.

### Step 10 – Ban Real Data from Tests

Replace customer screenshots with **synthetic UI fixtures**, scrub image/PDF metadata and CI artifacts, and handle exposed artifacts via incident containment/disposal. Never use live tokens/emails/documents to reproduce deletion defects.

### Step 11 – Verify Both Safety and Liveness

**Safety:** zero stale serving, B and held invoices untouched, v5 decision unrolled, no public exports. **Liveness:** primary, search, consumer, and vendor tasks converge or remain visibly pending with owners and retries. Never mask unfinished tasks behind HTTP 200 API responses.

### Step 12 – Illustrative Verification Summary

| Target | Target Verdict | Evidence |
| --- | --- | --- |
| Primary contact | VERIFIED post-cleanup | SQL/API reads + decision scope. |
| Invoice hold | RETAIN_RESTRICTED | Hold evidence + restricted access checks. |
| Tenant B | UNCHANGED | Cross-tenant negative/no-overdeletion tests. |
| Redis/CDN | VERIFIED_SERVING_RESTRICTION | Concurrent cache/cross-tenant probes. |
| Kafka replay | VERIFIED_NO_RESURRECTION | v3-after-v5 and duplicate tests. |
| OCR/search/vectors | VERIFIED post-remediation | Query/retrieval and object-version probes. |
| Support SaaS | PENDING / PROVIDER_ATTESTED | Vendor job status + scope limitations. |
| Warehouse and managed exports | VERIFIED_IN_SCOPE post-cleanup | Raw/view/export pipeline tests. |
| Externally downloaded CSV | OUTSIDE_DIRECT_CONTROL / FOLLOW_UP | Recipient/contract records; no physical erasure claim. |
| Backup restore | RESTORE_SUPPRESSION_VERIFIED | Isolated restore + ledger reconciliation. |
| CI screenshot | INCIDENT_REMEDIATION | Restricted artifact access + synthetic replacement. |

Whenever **vendor backups and external downloads** remain unverified, report **`PARTIALLY_VERIFIED` or `VERIFIED_SERVING_ONLY` with explicit outstanding scope**—never claim total erasure. Legal compliance sign-off belongs to dedicated reviewers rather than automatic inference from a technical run.

## 47. Anti-Patterns and Common Mistakes in Test Deletion

| Anti-Pattern | Why Wrong or Insufficient | Improvement |
| --- | --- | --- |
| HTTP DELETE 200/204 means deleted | Checks only endpoint response | Test decisions, tasks, stores, and no-serving. |
| DB `deleted=true` equals physical purge | Raw bytes persist in soft deletes | Distinguish soft/hard/suppression and lifecycles. |
| GET 404 proves absence | Search/admin/exports/backups still hold rows | Source-to-sink negative tests. |
| Deleting only profile row for full request | Ignores record classes, attachments, vendor copies | Scoped decisions and copy graphs. |
| Deleting every table sharing `customerRef` | Breaks held invoices or tenant B data | Record-class eligibility, ownership, and holds. |
| Deleting data purely for high sensitivity | Sensitivity never dictates retention triggers | Purpose, class, and hold policies. |
| Ignoring holds because request was approved | Preservation duties may override ended purpose | Evaluate holds prior to destructive steps. |
| Retaining everything indefinitely due to one hold | Hold scope creep and over-retention | Scoped holds and permission reviews. |
| Trusting client `tenantRef` header | Enables cross-tenant deletion | Trusted authenticated subject/tenant mapping. |
| READ access implies DELETE privilege | Destructive action differs from reading | Action-level authorization and approvals. |
| Treating idempotency keys as auth secrets | Keys may be guessable/non-authoritative | Enforce auth alongside scoped idempotency/versions. |
| Retrying DELETE with full raw payloads | Leaks data into queues/logs and risks duplicates | Opaque refs, idempotent retries, status polling. |
| Vendor HTTP 202 equals all-copies-done | Accepted lacks execution proof | Poll/query and gather scoped evidence. |
| Vendor claim equals observed physical purge | Attestations carry narrow bounds | Separate reported, attested, and direct probes. |
| OAuth revoke equals deletion | Vendor keeps historical ingested copies | Return/disposition and subprocessor follow-up. |
| Assuming unknown vendor backups purged | Zero visibility | Record `UNKNOWN`/`ATTESTED_WITH_LIMITATIONS`. |
| Destroying shared key to delete one user | Corrupts other valid/held data | Granular keys and dependency analysis. |
| Relying on crypto erasure while plaintexts persist | Exports/logs/alternate keys still readable | Audit alternate decrypt and plaintext paths. |
| CDN purge removes all copies | Browsers/mobile/downloads still exist | Per-surface coverage and serving gates. |
| Caching solely by URL path | Cross-tenant/user leakage | Key by principal/tenant/contract or `no-store`. |
| Cache invalidation races stale fill | Concurrent reads re-populate stale values | Version-aware read/fill checks. |
| Search drops ID while vector chunks stay | Derived embeddings retain content | OCR/preview/chunk/summary tests. |
| Prompting AI "never mention emails" as deletion | Data still sits in retrieval/model inputs | Upstream minimization and index cleanup. |
| Deleting current object version wipes bytes | Prior versions and replicas remain | Versioned inventory/lifecycle verification. |
| Kafka tombstone erased all history | DLQ/replay/retention keep before-images | Consumer tests and historical copy rules. |
| Kafka exactly-once solves every store | DBs/caches/vendors sit outside broker TX | Durable decisions and reconciliation. |
| Stale events overwrite newer restrictions | Resurrects deleted data | Version/generation checks and suppression. |
| Restoring backups straight to live traffic | Serves restricted historical data | Quarantine + current ledger reconciliation. |
| Encrypted backups count as deleted | Keys/restores recover plaintext | Backup lifecycle and current no-serving checks. |
| Full backups kept indefinitely | Lacks clear purpose/expiry | Backup policy, hold scope, and retention review. |
| Source delete clears warehouse exports | Parquet/CSV derivatives persist independently | Per-derived-copy disposition. |
| Aggregates assumed anonymous automatically | Small-group/differencing inference risks | Audience/threat-model privacy reviews. |
| Downloaded CSVs can be remotely wiped reliably | External devices sit outside direct control | Limit sharing and track follow-ups/uncertainty. |
| Testing only `customer_profile` | Misses logs, AI, vendors, QA, history | Copy graphs and discovery drift checks. |
| Using real PII in tests "for realism" | Replicates sensitive data into QA/CI | Verified synthetic fixtures and mocks. |
| Printing full deleted records in CI debug logs | Breaks minimization and multiplies PII | Metadata-only structured logging. |
| Happy-path-only testing | Misses cross-tenant, holds, replays, outages | Negative and fault-injection suites. |
| Fixed `Thread.sleep` before asserting cleanup | Flaky and misses safety guarantees | Bounded eventual checks plus immediate gates. |
| Checking per-task status without inventory | Unmapped copies never counted | Graph discovery and coverage denominators. |
| All tasks COMPLETED equals all bytes gone | Tasks may lack verification or miss surfaces | Per-copy evidence, versions, and unknowns. |
| Reusing old PASS on new releases | New schemas/connectors/vendor sinks added | Pin tests to exact current versions. |
| Keeping raw proof inline inside deletion tickets | Audit artifacts create new leaks | Opaque refs and restricted forensic stores. |
| Retaining security logs indefinitely | Logs carry classes and PII too | Minimized events plus retention/hold reviews. |
| Downgrading sensitivity because labeled "anonymized" | Linkability or mapping tables may persist | Content and provenance risk checks. |
| Delete events carry full customer objects | Broadcasts PII to all consumers | Opaque `decisionRef` and narrow contracts. |
| QA restores hitting live integrations | Triggers real emails/SMS/webhooks | Isolated networks and sandbox credentials. |
| Treating over-deletion as acceptable for privacy | Destroys required records and integrity | Negative scope/hold tests equal to under-deletion. |
| Pass/fail-only deletion reports | Hides attestations, unknowns, holds, partials | Explicit per-copy states, evidence, limitations. |
| Equating a technical test with legal compliance | Statutory duties vary by role/jurisdiction | Owner/legal/privacy reviews and scoped claims. |

## 48. Self-Assessment Checklist and Learning Outcomes

### Before Executing Deletion

- Do I understand how **Test deletion** goes beyond HTTP DELETE or soft-delete flags?
- Do I maintain **trusted sources of record, subject/tenant identity mappings, and data inventories**?
- Do I know **purposes, eligible record classes, retention triggers, valid holds, and ownership**?
- Do I avoid substituting **sensitivity labels** for retention/deletion policies?
- Can I distinguish **DELETE, RESTRICT, CORRECT, RETAIN_UNDER_HOLD, CRYPTO_ERASE**, and completion tiers?
- Do I refuse to trust caller-supplied `subjectRef`/`tenantRef` inputs for authorization?
- Does the actor hold **DELETE permission** rather than READ/EXPORT alone?
- Do I have a versioned decision specifying **owner, action scope, policy refs, and effective timestamp**?
- Do I define an **independent test oracle** aligned with current source/hold versions?
- Have I mapped the **copy graph** across DBs, caches, events, logs, search, AI, warehouses, backups, QA, and vendors?
- Have I assessed **field-level** and **record-class** scoping instead of blind account wipes?
- Do I treat file/object references as **capabilities granting sensitive data access**?
- When sources, classes, or holds are unknown, does the workflow **fail safely to review**?

### During Deletion Execution

- Is there a **durable decision ledger** blocking serving and replay?
- Does the serving gate activate immediately upon decision approval, ahead of async purges?
- Does every copy/task carry **operation, owner, idempotency key, `decisionVersion`, and receipts/evidence**?
- Does the workflow handle **timeouts, partial failures, retries, duplicates, and indeterminate states**?
- Have **races between delete and update/recreate/export/cache fill** been tested?
- Are **stale DELETEs prevented from wiping newer record generations**?
- Have **cascades, foreign keys, triggers, and row-level policies** been tested?
- Do held records enforce **scoped access restrictions** rather than lingering in marketing/analytics?
- Does deleting one subject leave **other tenants untouched**?
- Do **retained record classes** remain accurate under tightened permissions?
- Have **soft deletes been tested against admin/raw query/export bypasses**?
- Do **audit/exception logs avoid capturing raw PII**?

### Downstream, Storage, and Copies

- Do REST/GraphQL/gRPC responses, errors, headers, and exports suppress restricted fields?
- Do caches/CDNs enforce **invalidation, scoped keys, stale-fill prevention, and current auth**?
- Do mobile/browser offline copies converge without re-uploading stale values?
- Do search/OCR/previews/vector chunks/AI summaries reconcile with source decisions?
- Do Kafka CDC before/after images, tombstones, retries, and DLQ/replays prevent resurrection?
- Are warehouses, raw joins, materialized views, and CSV reports evaluated by data/recipient scope?
- Do I distinguish **managed exports** from **copies downloaded outside direct control**?
- Do vendors/subprocessors record **deletion capability, per-copy receipts, and limitations**?
- Do vendor HTTP 202 responses stay **`ACCEPTED`** rather than `VERIFIED`?
- Are SaaS AI/training/telemetry/backup stores reviewed as **processing recipients**?
- Do object stores track versioning, thumbnails, OCR metadata, and backup lifecycles?
- Does crypto erasure verify **key isolation, coverage, and alternate plaintext paths**?
- Do full/incremental/WAL/PITR backups enforce **retention, holds, and restore safety**?
- Do snapshot restores **reconcile deletion/correction/hold ledgers before serving**?
- Do QA clones and CI artifacts use **synthetic data and test-only credentials**, zero production PII?

### Verification and Reporting

- Do unit tests check **eligibility, holds, stale policies, unknown classes, and scope isolation**?
- Do integration tests exercise **databases, services, outboxes, brokers, caches, and indexes**?
- Do E2E suites include **positive, denied-actor/tenant, and missing-copy cases**?
- Do fault tests simulate **vendor timeouts, registry outages, stale replicas, old replays, and concurrent PUTs**?
- Have I verified **safety** separately from **liveness/convergence**?
- Do metrics measure **required-copy coverage**, not solely completed task counts?
- Do evidence records stamp **source, decision, policy, schema, and copy-graph versions**?
- Do I separate **`REQUEST_ACCEPTED`, `PRIMARY_APPLIED`, `VERIFIED_IN_SCOPE`, `PROVIDER_ATTESTED`, `PARTIALLY_VERIFIED`, and `UNKNOWN`**?
- Do I keep raw deleted values out of **test reports, audit tickets, and monitoring labels**?
- When resurrected data surfaces, do I know how to **contain, trace, reconcile, retest, and assess incidents**?
- After over-deletion mistakes, do I avoid **full DB restores** that resurrect other subjects' deleted data?
- Can I articulate clearly **what is verified, what stays held, what is attested, and what remains UNKNOWN**?
- Do I avoid claiming **`all physical copies deleted`** without evidence across backups, vendors, and downloads?

### Minimum Documentation Package

1. **Decisions and data maps:** Trusted subject/tenant mappings, field/asset classifications, approved purposes, record classes, retention/holds, and copy lineage.
2. **Policy and task contracts:** State machines, serving gates, per-copy idempotency, current decision/version rules, and vendor/restore restrictions.
3. **Executable tests:** Synthetic fixtures, unit decision tests, SQL/JPA/REST/CDC/Kafka/cache/search/vector integration, recovery/restore, cross-tenant/hold/over-delete/fault tests.
4. **Evidence and operations:** Per-copy manifests, outcome/assurance states, metrics, unknown copies, incident runbooks, vendor attestations, offboarding cleanup, and time/version scope.

Without **(1)**, you cannot determine what to delete vs. keep. Without **(2)**, jobs risk over-deleting or resurrecting data. Without **(3)**, policies remain untested claims. Without **(4)**, `COMPLETED` reports hide lingering backups, vendors, or historical copies.

**Expected Learning Outcomes:** Learners can architect and test **deletion workflows aligned with scope, purpose, and record class**; distinguish hard deletes, soft deletes, serving restrictions, retention/holds, and crypto erasure; verify **authorization/tenancy, idempotency/concurrency, DB/cascades, caches, CDC/Kafka, search/OCR/AI, warehouses/exports, logs, vendors, QA, and backup restores**; and apply **policy YAML, JSON evidence manifests, SQL catalogs/queries, Java/JUnit and Spring Boot Testcontainers skeletons, pseudocode/Mermaid diagrams, property/E2E matrices, metrics, runbooks, and case studies** to prove behavior within observable scope.

**Conclusion:** Test deletion never ends at an HTTP DELETE 200, a hidden UI row, or a vendor confirmation email. Reliable results demand **authoritative decisions, properly classified data, zero over-deletion, immediate serving safety, copy propagation, replay/restore resurrection defenses, and honest per-copy evidence**. Report **`VERIFIED_IN_SCOPE`** strictly where tested, while stating **valid holds, vendor attestations, unknown copies, and unverifiable bounds** transparently.
