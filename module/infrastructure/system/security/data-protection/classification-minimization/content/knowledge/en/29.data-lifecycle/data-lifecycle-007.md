# Delete data

## Learning Objectives

After this lesson, learners will be able to:

- Explain **delete data** across the entire lifecycle, distinguishing **soft delete, primary store record deletion, verifiable deletion, media sanitization/destruction, cryptographic erasure**, and **anonymization**.
- Identify when deletion is required from **processing purpose, retention policy, expiration events, valid requests, contract termination, or scope changes**; never auto-delete data still subject to retention obligations, legal holds, or evidentiary preservation.
- Design **data lineage and deletion scope** covering direct identifiers, derived data, logs, caches, replicas, search indexes, warehouses, object storage, snapshots, backups, test data, and copies at processors/subprocessors.
- Design **deletion requests, policy decisions, deletion jobs, events, states, verification, and audits** that are idempotent, tenant-safe, concurrency-controlled, and retryable.
- Describe the difference between **logical unavailability** and **physical media reclamation**, and the limits of `DELETE` in RDBMS/MVCC, versioned object stores, queue/log compaction, and immutable backups.
- Explain **deletion synchronization across microservices**, rehydration/CDC/replay, stale caches, indexes, and the necessity of restore reconciliation.
- Choose deletion strategies for **documents, OCR, embeddings, RAG chunks, prompt caches, AI/provider copies, logs, and test data**, without promising "machine unlearning" lacking mechanisms or evidence.
- Design **exception handling rules, audit metadata, internal SLAs, tracking of unresolved copies, and owner approvals**.
- Write illustrative SQL/Java/Python code, define a YAML policy, test deletion paths, and practice realistic scenarios.
- Avoid concluding "erased cleanly everywhere" after handling only a primary copy, a logical row, a search index, or a request sent to a partner.

This lesson belongs to the **Data lifecycle** chapter of module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. The module focuses on data inventory and classification, sensitivity labeling, defining purpose and sharing scope, limiting collection, applying masking, retention, data deletion, and protecting logs, copies, and test data from birth until no longer needed. **Delete data** is the critical step turning **data minimization** into tangible change: data must not continue existing or serving beyond valid purposes/obligations merely because systems can store it.

## 1. What is Delete data?

**Delete data** is the process of removing or rendering unusable a defined set of information, based on **basis, scope, timing, and an appropriate method**, while checking copies and dependent paths so data is no longer served outside permissions or purposes.

The concept of deletion must answer:

1. **What?** Which asset, record, field, subject, tenant, file, version, document, or derived output?
2. **Why?** Purpose ended, retention expired, valid request, collection error, contract termination?
3. **Is deletion allowed?** Are there legal holds, original-record retention obligations, disputes, or integrity requirements?
4. **Where to delete?** Primary, replicas, caches, search, data lakes, logs, queues, backups, providers, tests?
5. **How?** Omit, drop partition, SQL delete, object version deletion, key destruction, purge/reindex?
6. **When is it considered complete?** Access blocked, primary confirmed, copies pending, or all scopes reconciled?
7. **Who approves and verifies?** Data owner, privacy, retention, security, operations, and recipients?
8. **What evidence?** Job ID, policy version, scope, per-system results, and exceptions — without re-storing raw values.

### Example

An identity verification workflow receives an ID document photo, extracts OCR, and finally produces `verification_status`. After the image's purpose ends and no retention obligation remains:

- The original photo may require deletion per policy.
- OCR text may need independent deletion even after the original photo is gone.
- The derived status may have its own **purpose and retention** if permitted.
- Prompts, RAG chunks, search indexes, CSV exports, error logs, backups, and OCR vendor copies must be evaluated.
- Deletion audits may retain **minimal metadata** under independent retention, without storing the photo or text just to prove deletion.

A single `DELETE FROM identity_document WHERE id = ...` **does not automatically accomplish all of those steps**.

## 2. Deletion is not anonymization, masking, or access restriction

| Mechanism | Behavior | Limitations |
| --- | --- | --- |
| **Hide from UI** | Record not displayed | APIs, DBs, exports, or caches may still access |
| **Access revocation** | Revokes read rights | Does not remove downloaded files or transferred copies |
| **Soft delete** | Sets `deleted_at`, `is_deleted` | Original values remain in storage and recoverable |
| **Logical delete** | Record absent from views or APIs | Physical pages, logs, backups may persist |
| **Hard delete at primary** | Removes row/object from primary | Replicas, WAL, object versions, snapshots may persist |
| **TTL expiration** | Expiration rule makes data eligible for cleanup | Does not guarantee instant cleanup or all copies |
| **Redaction** | Strips content from an output | Source may still hold raw |
| **Masking** | Hides or replaces part of a value | May remain linkable or recoverable |
| **Pseudonymization** | Replaces identifiers with tokens/hashes/mappings | Does not self-become anonymous |
| **Anonymization** | Transforms to meet contextual anonymity criteria | Requires risk review; does not replace source deletion |
| **Cryptographic erasure** | Renders undecryptable via proper key destruction | Only when key structure, copies, plaintext caches, backups meet criteria |
| **Media sanitization/destruction** | Cleans/destroys media per proper technique | Depends on device, scope, proof mechanism, and retention duties |

**Soft delete is an application state, not proof that data was destroyed.** Similarly, a field replaced with `[REDACTED]` in a report does not prove the original document was deleted everywhere.

### One word "deleted" can mean many states

In APIs and reporting, distinguish:

- `REQUEST_ACCEPTED` — request received.
- `NOT_ELIGIBLE` — not yet eligible for deletion per policy.
- `ACCESS_RESTRICTED` — certain access paths blocked.
- `PRIMARY_DELETE_VERIFIED` — primary processed and verified per defined method.
- `DERIVED_CLEANUP_PENDING` — derived copies incomplete.
- `PROCESSOR_DELETE_PENDING` — recipient has not confirmed.
- `BACKUP_EXPIRY_PENDING` — backups awaiting lifecycle/appropriate measures.
- `CLOSED_WITH_SCOPE` — closed with available evidence, explicitly noting limits.

Do not use a boolean `isErasedEverywhere=true` if full global scope cannot be verified.

## 3. How does Delete data connect to retention?

**Retention policy** answers: for which purpose or obligation must data be kept, for how long, and from what milestone?

**Deletion policy** answers: when retention conditions end, which data must be removed across which systems, under what workflow and verification level?

### Decision matrix

| Situation | Action |
| --- | --- |
| Operational purpose still valid | Keep exact fields, right scope, duration, and permissions |
| Purpose ended, no retention basis remains | Start deletion/data reduction workflow per policy |
| An obligation to keep originals remains | Retain narrowly scoped needed set; do not wrongly delete evidence |
| Approved legal hold exists | Pause deletion for held scope, review periodically |
| Only statistics needed for independent purpose | Consider approved aggregation/anonymization; handle raw per separate policy |
| User requests deletion without verified identity/authority | Verify request; do not delete from client-supplied ID alone |
| Copies sent to processor | Assess recipient obligations, send handling request, reconcile |
| Immutable backups not yet due for rotation | Restrict access, schedule expiry/restore reconciliation; record pending/exception |
| Unclear purpose or policy | Send to review; neither auto-delete nor keep forever |

**There is no universal duration across all systems.** Retention periods, deletion methods, and retention obligations depend on data, activities, risks, contracts, and applicable regulations.

### Avoid "keeping just in case"

Keeping all records and copies forever "just in case" widens attack surface, protection costs, and misuse potential. A goal like "might need for research later" cannot substitute for a scoped governance decision.

## 4. Deletion triggers: which events initiate deletion?

Triggers can include:

- Expiration of `retention_until` computed from a verified milestone.
- Workflow completion where temporary data is no longer needed.
- Session, temporary upload, or processing job expiration.
- Account or project closure per policy.
- Contract/recipient relationship termination.
- Source data superseded by a new version and old copy unneeded.
- Authorized subject submitting a deletion/correction request per applicable process.
- Label or purpose changes making a copy no longer permitted to exist.
- Discovery of data collected beyond purpose.
- Test fixtures or staging snapshots expiring.
- Log, queue, index, cache, or export retention expiring.

### Determining the right anchor

Never default to `created_at + 30 days` when policy specifies retention begins at **case closure**, **obligation end**, **last transaction**, or another event. System clocks, timezones, delayed events, and re-ingested data must be accounted for.

Day counts in lesson examples **are not default legal retention periods**.

## 5. Data lineage: finding everywhere data has traveled

One record can spawn many copies:

```mermaid
flowchart TD
  SRC["Source: account/case/document"] --> DB["Primary database"]
  SRC --> OBJ["Object store: images, docs, files"]
  DB --> REP["Replica / CDC / WAL"]
  DB --> CACHE["Application cache"]
  DB --> IDX["Search index / materialized view"]
  DB --> BI["ETL / warehouse / BI report"]
  SRC --> OCR["OCR and AI provider"]
  OCR --> CHUNK["RAG chunks / embeddings / summary"]
  SRC --> EVT["Event / webhook / retry / DLQ"]
  SRC --> LOG["Application logs / APM / tracing"]
  SRC --> TEST["Test/staging snapshot"]
  DB --> BAK["Backup / archive"]
  OBJ --> BAK
  BI --> EXP["CSV/PDF exports"]
  EVT --> PARTNER["Partner/processor copies"]
  LOG --> VENDOR["Observability vendor"]
```

**Deletion lineage** requires tracing source → derivatives → copies → recipients, including data lacking direct identifiers.

### What a deletion inventory should record

| Field | Meaning |
| --- | --- |
| `asset_id` | Asset to process |
| `owner_ref` | Accountable owner |
| `classification_ref` | Sensitivity label/scope |
| `tenant_ref` | Data space boundary |
| `processing_activity_ref` | Usage purpose |
| `retention_policy_ref` | Basis and trigger |
| `subject_or_case_ref` | Valid scoping key; do not log raw into public audits |
| `source_asset_refs` | Upstream source lineage |
| `derived_asset_refs` | OCR, indexes, embeddings, reports... |
| `copy_locations` | Primary, replicas, caches, archives, vendors |
| `recipient_contract_refs` | Recipient rights and obligations |
| `deletion_method_ref` | Approved deletion method |
| `legal_hold_ref` | Active holds if any |
| `last_verified_state` | Evidence-backed status |
| `reconciliation_ref` | Pending copies |

Do not rely solely on table foreign keys to find copies; logs, PDFs, files, prompts, and exports often lack direct schema links.

## 6. Deleting at the right granularity: field, row, subject, tenant, asset

Requests can apply at various levels:

- **Field-level:** delete phone number once contact channel is unneeded while keeping valid transaction status.
- **Record-level:** delete an eligible ticket without affecting others' tickets.
- **Subject-level:** process assets linked to a subject within verified scope.
- **Tenant/project-level:** delete assets after project closure, checking retention obligations.
- **Asset-level:** delete a specific file, report, or snapshot.
- **Partition-level:** drop an entire partition per retention, checking tenant/time boundaries.
- **Derived-output-level:** cache invalidation/search reindex, deleting chunks/caches, or replacing reports.
- **Recipient-level:** request deletion/return of shared copies at a vendor or partner.

### Select minimal scope

An operation to "delete customer X's data" must not erase **events shared with customer Y**, data Y has valid rights over, or vouchers required to be retained. Analyze ownership, many-to-many relations, aggregates, and third-party data.

**Deleting by user-entered name, email, or phone directly is high risk**: values can collide, change, or be spoofed. Use identity verification and server-resolved subject/resource scopes; for cross-system deletion, reconcile without broadcasting raw identifiers.

## 7. Roles and responsibilities in the deletion workflow

| Role | Responsibility |
| --- | --- |
| **Data owner** | Justifies purpose, scope, deletion criteria |
| **Privacy/governance** | Reviews classification, rights requests, minimization, and reporting |
| **Retention/legal function** | Verifies retention obligations, holds, review schedules |
| **Application engineer** | Queries/deletes by tenant and resource, idempotency, tests |
| **DBA/storage engineer** | Understands DB engines, replicas, snapshots, media lifecycles |
| **SRE/operations** | Orchestration, monitoring, retries, restores, evidence |
| **Security/IAM** | Delete job permissions, protects audits, verifies service identities |
| **Processor owner** | Coordinates vendors, contracts, deletion acknowledgments |
| **Business/system owner** | Reviews side effects, recovery processes for accidental deletion |
| **Audit/approver** | Approves exceptions or sensitive deletions per policy |

### Two permissions must stay separate

- **Permission to request deletion** or initiate policy checks.
- **Permission to execute deletion** on a tenant/asset's data across systems.

A service account may be allowed to delete **only approved assets**, never running arbitrary `DELETE` across entire databases or self-disabling holds.

## 8. State machine for deletion orchestration

Do not treat deletion as a synchronous function returning `true` when multiple services, object stores, and processors are involved.

```mermaid
stateDiagram-v2
  [*] --> REQUESTED
  REQUESTED --> VALIDATING
  VALIDATING --> REJECTED: Invalid / unauthorized
  VALIDATING --> HOLD_REVIEW: Obligation/hold present
  HOLD_REVIEW --> RESTRICTED_RETAIN: Keep within scope
  HOLD_REVIEW --> ELIGIBLE: Hold ended, reviewed
  VALIDATING --> ELIGIBLE: Eligible
  ELIGIBLE --> ACCESS_RESTRICTING
  ACCESS_RESTRICTING --> PRIMARY_DELETING
  PRIMARY_DELETING --> DERIVED_CLEANUP
  DERIVED_CLEANUP --> DOWNSTREAM_RECONCILING
  DOWNSTREAM_RECONCILING --> VERIFYING
  VERIFYING --> CLOSED_WITH_SCOPE: Meets closure criteria
  VERIFYING --> RETRY_REQUIRED: Insufficient evidence
  RETRY_REQUIRED --> DERIVED_CLEANUP: Idempotent retry
  RESTRICTED_RETAIN --> [*]
  REJECTED --> [*]
  CLOSED_WITH_SCOPE --> [*]
```

### Useful states

| State | Meaning |
| --- | --- |
| `REQUESTED` | Event/request recorded |
| `VALIDATING` | Authenticating subject, source, purpose, policy, holds |
| `REJECTED` | Disallowed or invalid request |
| `HOLD_REVIEW` | Pausing decision while checking retention basis |
| `RESTRICTED_RETAIN` | Retaining subset per scope/obligation, restricted access |
| `ELIGIBLE` | Eligible to execute within approved scope |
| `ACCESS_RESTRICTING` | Cutting active read/export paths when appropriate |
| `PRIMARY_DELETING` | Deleting primary DB/files |
| `DERIVED_CLEANUP` | Handling indexes, caches, reports, OCR, RAG |
| `DOWNSTREAM_RECONCILING` | Reconciling processors, logs, backups, exports |
| `VERIFYING` | Checking per-destination evidence |
| `RETRY_REQUIRED` | System failed/lacks ACK; cannot declare complete |
| `CLOSED_WITH_SCOPE` | Case closed with verified scope and explicit exceptions |

Some systems need branches for `PARTIAL_SUCCESS`, `HOLD_ACTIVE`, `DELETE_ONLY`, `INCIDENT_REVIEW`. What matters is **each state carries verifiable meaning, not optimistic labels**.

## 9. Pre-deletion validation and legal holds

A deletion request may be invalid or unable to execute immediately:

- Subject unauthenticated, ID guessed/spoofed.
- Requester lacks authority over the asset.
- Data carries contractual or policy retention obligations.
- Part of the document is evidence in an active dispute.
- Source contains multi-party records with differing rights.
- Outstanding debts/disputes/other cases require restricted retention of a subset.
- Request awaits verification or lacks sufficient lineage.
- Asset was previously deleted and needs idempotent handling.

### Scoped legal holds

A hold is not a button to "keep the whole tenant forever". It should have:

```yaml
retention_hold:
  hold_ref: HOLD-CASE-EXAMPLE
  scope:
    asset_refs: [CASE-EVIDENCE-EXAMPLE]
    reason_category: approved_evidence_preservation
  owner_role: authorized_legal_retention_reviewer
  authorized_at: "2026-11-30"
  next_review_ref: HOLD-REVIEW-EXAMPLE
  hold_status: ACTIVE
  access_mode: RESTRICTED
  no_general_analytics_use: true
```

**Example describes metadata only**, not establishing legal conditions. Check effective regulations/contracts for real operations; neither auto-delete needed evidence nor treat holds as unrestricted data usage rights.

### Handling out-of-hold portions

If only one record/document falls under a hold, auxiliary data may still need deletion when purpose ends. Avoid overly broad holds keeping logs, caches, exports, or test copies needlessly.

## 10. Soft delete: useful for applications, incomplete for deletion

Soft delete typically adds a column:

```sql
-- Illustrative DDL
ALTER TABLE support_cases
ADD COLUMN deleted_at TIMESTAMP NULL;
```

Application filters rows:

```sql
SELECT case_id, status
FROM support_cases
WHERE tenant_id = :authorized_tenant
  AND case_id = :authorized_case
  AND deleted_at IS NULL;
```

An update statement:

```sql
UPDATE support_cases
SET deleted_at = :approved_delete_time
WHERE tenant_id = :authorized_tenant
  AND case_id = :approved_case
  AND deleted_at IS NULL;
```

Soft delete can prevent UI display, support undo during a valid window, or coordinate workflows. Yet:

- Rows still hold raw values.
- Admins/queries omitting `deleted_at IS NULL` can read them.
- Replicas, CDC, exports, search indexes, and backups may retain them.
- Unique constraints and joins can be affected.
- A request requiring **retention deletion** must not report completion merely from a flag.
- If a grace period precedes purging, duration and rationale must be approved.

**Soft delete is a lifecycle state, not a replacement for physical/policy-based cleanup.**

## 11. Hard delete in RDBMS: SQL row deletion does not erase every byte

Illustrative SQL deleting a scoped record:

```sql
DELETE FROM support_cases
WHERE tenant_id = :authorized_tenant_id
  AND case_id = :approved_case_id;
```

This is a **logical database operation**, not a guarantee destroying all copies.

### Database layers to account for

- **MVCC:** old versions can remain in pages until engine vacuum/cleanup runs.
- **Transaction logs/WAL/redo:** record changes for recovery/replication with separate retention.
- **Replicas:** may lag or process events differently from primary.
- **Backups/snapshots:** hold data as of backup time.
- **Read models/materialized views:** may not yet refresh.
- **CDC/Debezium:** delete events can reach consumers late or be replayed.
- **ORM caches:** entities or DTOs still sit in app caches.
- **Audit history:** historical records may hold before-images.
- **Physical storage:** byte reuse/wiping depends on engine/hardware.
- **Foreign keys/cascades:** operations may delete or retain child data unexpectedly.

### Do not place full trust in ON DELETE CASCADE

`ON DELETE CASCADE` maintains integrity **inside the database**. It knows nothing of images in object stores, search indexes, sent webhooks, prompt caches, or legal holds in other services. Broad cascades can also wipe out records needing retention.

Review relationship models, shared resources, tenant isolation, retention, and external systems. Cascades can be used when verified strictly in scope, never as a complete deletion workflow.

## 12. Transactions, TOCTOU, and races with new writes

Deletion can collide with in-flight operations:

- Worker loaded the record before deletion.
- API client keeps updating after deletion.
- Consumer receives an old event and **recreates** the record.
- Cache repopulates from a lagging replica.
- Export job is serializing raw files.
- Search index receives stale updates after the delete event.
- Backup restore brings old state back.

### Control strategies

1. Set **deletion pending/restricted** state to block unneeded activity.
2. Record **source version/revision or monotonic tombstone** by design.
3. Re-evaluate policies at read/export/egress points and before long jobs.
4. Make deletion idempotent: retries neither recreate records nor delete wrong ones.
5. Order events/revisions; consumers drop stale upserts.
6. Do not reopen access when primary deletes yet downstream remains pending.
7. Reconcile after restores and before serving.
8. Monitor dead-letter/retry backlogs and unhandled data.

### Race illustration

```text
T0: service reads case revision=5
T1: deletion request approved, revision=6, tombstone ACTIVE
T2: primary deletes/restricts case
T3: update event revision=5 arrives late at search consumer
T4: consumer MUST reject reinserting revision=5
T5: downstream confirms tombstone revision=6
```

**A tombstone must not expire before consumers capable of replaying old events are accounted for**, otherwise the system can resurrect records. Size tombstone lifetimes and versions to the architecture.

## 13. Object storage: versioning, delete markers, and lifecycles

Documents may be stored by object key. In **versioned** object stores, deleting is not just calling one `DELETE object` API.

Points to distinguish:

- Current object stops appearing in normal queries.
- **Delete marker** can hide the current version while older versions persist.
- Snapshots/replication/backups still retain content.
- Object locks or retention holds can block deletion until conditions expire.
- CDN/proxy caches and temporary signed URLs are separate access paths.
- Links already sent to recipients may already have been downloaded.
- Metadata and filenames/object keys can also contain PII.

### Reference workflow

1. Identify bucket, key, version ID, tenant, and owner from trusted sources.
2. Check purpose/retention/holds; never trust client-sent object keys.
3. Cut download links/access appropriately.
4. Delete current and **eligible** versions per object store mechanics.
5. Address lifecycles of replicas/snapshots/archives and object locks.
6. Invalidate caches/indexes/links within control scope.
7. Verify actual access rights and API outcomes per version.
8. Record separate state if immutable archives await expiration.
9. Reconcile when restoring or copying from archives to production.

Never report "versioned object deletion complete" just because the API succeeded on a delete marker.

## 14. Search indexes, caches, and materialized views

Source is deleted, yet:

- Search index holds old documents.
- Autocomplete/facets still reflect the data.
- Cache keeps JSON with PII.
- CDN serves a prior response version.
- BI materialized view holds small-group aggregates.
- Exported reports sit in object storage.
- RAG caches hold chunks/embeddings from an old source version.

### Handling approaches

- Attach **source_asset_id, source_version, tenant, and classification** to derived records where appropriate.
- Emit deletion/invalidation events.
- Indexers must respect tombstones and never reinsert stale versions.
- Cache keys must isolate tenant/user/policy and support proper invalidation.
- Inspect TTLs and refresh schedules of BI views.
- Never assume **deleting a pointer** deletes underlying content.
- Verify direct access to objects/caches/indexes after primary changes.
- For downloaded exports, use recipient copy governance rather than just deleting dashboards.

### Distinguishing freshness from deletion

An "eventually consistent" search index has lag; during that window, if data is no longer permitted to be viewed, the **search PEP** must check ACLs/deletion state from trusted sources or block effectively rather than waiting on index refresh and leaking data.

## 15. Message brokers, queues, CDC, and DLQs

Events carrying raw data can persist in:

- Broker topics/partitions.
- Consumer offsets, replay windows.
- Retry queues.
- Dead-letter queues (DLQs).
- Outbox tables.
- CDC change streams.
- Connector snapshots.
- Consumer-side logs, materialized views, and backups.

### Kafka-style tombstones do not instantly wipe all events

In **compacted topics** under certain designs, a tombstone marks key deletion so compaction cleans prior entries. However, prior consumer reads, compaction lag, retention policies, snapshots/replays, and non-compacted topics must be accounted for.

Never claim a tombstone instantly destroyed every value across all partitions/brokers/consumers. **Data minimization at the producer** beats shipping raw events and trying to scrub brokers afterward.

### Principles

1. Event payloads carry only fields needed by consumers.
2. When references suffice, prefer IDs and authorized API fetches over raw files.
3. Deletion events carry **approved identifiers/refs, versions, and actions**, never full raw records.
4. Consumers handle idempotently, distinguishing deletes from updates.
5. Maintain replay safeguards against recreating old data.
6. Give queues/DLQs/retries owned TTLs.
7. Audit and alert on backlogs, poison events, and stale writes.
8. New processors/subscribers must not replay raw data outside purpose.

## 16. Logs, audits, traces, and telemetry

An application may delete DB records while still logging:

```text
ERROR process failed: userEmail=learner@example.test
requestBody=<RAW_IDENTITY_DOCUMENT_PLACEHOLDER>
Authorization: Bearer FAKE_TOKEN_NOT_REAL
```

Example values are not real data. The real risk is **copying sensitive data into another observability system**.

### Better: avoid logging raw data from the start

```json
{
  "event": "verification_processing_failed",
  "jobRef": "JOB-EXAMPLE-104",
  "reasonCode": "OCR_PROVIDER_TIMEOUT",
  "correlationRef": "CORR-EXAMPLE-105",
  "durationMs": 1200
}
```

To keep deletion feasible:

- Purpose-driven logging allowlists.
- Never dump requests/responses, SQL bind parameters, tokens, prompts, or OCR text.
- Inspect MDC, tracing attributes, baggage, metric labels, APM, and vendors.
- Separate index/log retention policies, never keeping indefinitely.
- Data lineage/source refs to tie logs to assets without raw values.
- On incidents, review and handle old logs per appropriate authority/integrity.

**Deleting logs does not mean arbitrarily editing/deleting audit evidence that must be preserved.** Separate operational logs from security/audit evidence; where retention is required, keep strictly scoped with restricted access, never using them as substitute record stores.

## 17. Backups, snapshots, and restores: the easiest place to misreport

Backups exist for recoverability or separate obligations; sometimes systems cannot selectively delete individual records inside immutable snapshots.

That does not mean expired data may be openly accessed via backups or resurrected upon restore.

### Required design elements

| Component | Measure |
| --- | --- |
| Backup policy | Owner, purpose, retention, encryption, access, and restore controls |
| Versions/snapshots | Know data scope contained and expiry schedules |
| Immutable retention | Track earliest eligible handling time; do not violate obligations |
| Deletion ledger | Record scope and deletion decisions to reapply post-restore |
| Restore quarantine | Recover into isolated zone, do not serve immediately |
| Replay/reconciliation | Reapply deletions, ACLs, classifications, and current retention |
| Rebuild downstream | Search, cache, BI, RAG, exports derived from current state |
| Evidence | Record backup source, policy, pending/verified status |

### Restore runbook

```mermaid
flowchart TD
  BAK["Backup with historical data"] --> ISO["Restore into isolated zone"]
  ISO --> POL["Load current deletion ledger, holds, ACLs, labels"]
  POL --> APPLY["Reapply deletes/restrictions/tombstones"]
  APPLY --> REBUILD["Rebuild caches/indexes/derived per source version"]
  REBUILD --> TEST{"Verify no stale data served?"}
  TEST -- "No" --> BLOCK["Block serving / investigate"]
  TEST -- "Yes" --> OPEN["Open serving per approval"]
  OPEN --> AUD["Audit restore scope and unresolved copies"]
```

**Never say "all copies deleted" when backups still hold raw data.** Report accurately that primary was handled, backups await lifecycle or approved measures, and restores are gated by reconciliation.

## 18. Cryptographic erasure: when is it useful?

**Cryptographic erasure (crypto-shredding)** makes encrypted data undecryptable by disabling or destroying appropriate key material, **provided the design enables independent scoped deletion from the outset**.

Conditions to examine:

1. Each dataset/subject/tenant or partition has a key hierarchy aligned with deletion scope.
2. Keys must be genuinely disabled across **all copies, replicas, and key backups**.
3. No plaintext copies exist in logs, memory dumps, caches, file exports, or processors.
4. No alternate keys, key wrapping paths, or snapshots permit recovery.
5. Key destruction has evidence and follows KMS/HSM governance.
6. Decryption failure tests run safely after completion.
7. Impact on other records sharing the key is assessed — never disable shared keys holding data that must remain.
8. Holds/retention obligations are checked before destroying keys.

**Deleting a tenant-wide key to erase one file is dangerous** if that key protects assets still needed. Conversely, flipping app state while plaintext sits in an exported CSV cannot be fixed by destroying a key.

### Does not equal physical byte wiping

Crypto-erasure renders ciphertexts unreadable, yet encrypted bytes remain on storage. Terminology, methods, and evidence must match applicable deletion criteria; never describe it as overwriting every sector.

## 19. Processors, subprocessors, and external recipients

When data is shared, an **external copy** can outlive the source. Recipients can include OCR providers, cloud storage, analytics, email, BI, customer support, or AI services.

### Before sending deletion requests to processors

- Verify **recipient identity**, contracts, purpose, and exact data received.
- Check which copies sit with them and which flowed onward to subprocessors.
- Determine deletion/return or correction requests per contracts and applicable obligations.
- Use **trusted scoped references/subjects**, avoiding resending raw profiles just to request deletion.
- Protect channels and authority sending delete commands; prevent users from spoofing vendor deletions.
- Define which ACKs mean **received**, **accepted**, **completed**, or **backup pending**.
- Reconcile retries, failures, downloaded files, and exceptions.
- Record scopes that cannot be verified; never auto-tag `ALL_COPIES_DELETED`.

### Example recipient states

| State | Meaning |
| --- | --- |
| `NOT_SENT` | Request not yet sent |
| `SENT` | Sent, delivery not yet proven |
| `RECEIVED` | Partner received per protocol |
| `ACCEPTED` | Partner confirmed acceptance for processing |
| `PRIMARY_CONFIRMED` | Recipient's primary copy confirmed handled |
| `BACKUP_PENDING` | Recipient's backup/other retention still pending |
| `SUBPROCESSOR_PENDING` | Subcontractors not yet reconciled |
| `EXCEPTION_REPORTED` | Limits/retention obligations reported |
| `CLOSED_WITH_EVIDENCE` | Scope handled and evidence finalized |

**A "204 No Content" response from an API does not prove all backups and subprocessors were deleted.** Evaluate contracts and evidence based on actual recipient system behavior.

### Blocking unapproved onward transfers

Stopping new data sends, revoking API keys, or ending contracts may be necessary yet does not delete previously sent copies. Recipient registries, sharing contracts, and processor inventories should support **post-transfer lifecycle** commands.

## 20. OCR, AI, RAG, and derived data

An AI pipeline can spawn many derived copies from images or records:

```text
Original document
  -> OCR text
  -> document chunks
  -> embeddings
  -> vector index
  -> retrieval cache
  -> prompt/model response
  -> agent trace/evaluation dataset
  -> provider log/backup
```

When source retention ends, deleting `original_document` alone does not handle the rest.

### Asset types to evaluate

| Asset | Post-source-deletion risk | Handling approach |
| --- | --- | --- |
| OCR text | Retains full identifying content | Delete/restrict per source lineage and purpose |
| RAG chunks | Hold raw text or rare facts | Invalidate/delete chunks by source/version/ACL |
| Embeddings | Support linkage or inference | Do not assume anonymous; evaluate indexes and caches |
| Search metadata | Titles, filenames, PII snippets | Inspect schemas, delete/reindex |
| Prompts | Hold raw records/chunks | Evaluate app/provider logging and retention |
| Model responses | Can echo source info | Govern caches/outputs/exports per policy |
| Agent tool traces | Hold sensitive arguments/results | Log allowlists, avoid keeping raw by default |
| AI evaluation datasets | Saved sample records | Separate purpose/retention and source lineage |
| Training datasets | Source-derived data | Evaluate sources, purposes, copies, obligations |
| Model weights | Can retain training influence | Never promise unlearning without mechanisms/evidence |
| Providers/subprocessors | Request/response logs or backups | Contracts, deletion requests, reconciliation |

### "Deleted from vector index" must check retrieval paths

A chunk may stop showing for one query yet remain in the collection or backups. Verify by **source ID/version, tenant, document ID, and index generation**; test with proper query privileges rather than one ad-hoc query.

### Model unlearning requires dedicated evidence

If data helped train a model, deleting the dataset off disk **does not mean all influence vanished from the model**. Unlearning/retraining techniques and verification depend on model, pipeline, and threat model; never claim "erased data from weights" without proof. Focus on inventory, responsibility assessment, blocking out-of-purpose training, and coordinating owners/providers per policy.

## 21. Test, staging, and temporary data

A production snapshot used to reproduce a bug is still **a copy with its own lifecycle**. After source deletion, that snapshot may survive on CI runners, laptops, object storage, or staging environments.

### Principles

1. Prioritize **synthetic data** when only schemas, formats, concurrency, and error cases are needed.
2. Use fake credentials and test recipients that never reach real customers.
3. When production-derived data is needed, require approval, permissions, minimization, and separate retention.
4. Never send raw test data into unapproved SaaS logs/AI providers.
5. Clean up test databases, caches, job artifacts, CI logs, and snapshots.
6. Never infer pseudonymized data is anonymous merely because emails were hashed.
7. When sources delete, check whether test copies and derivatives require policy handling.
8. Test deletion using **synthetic codes**, never real personal info or active tokens.

### TTL for temporary data

Temporary uploads, outbox/retries, multipart fragments, OCR working directories, report caches, and file exports should have **owners, TTLs, cleanup jobs, metrics, and alerts**. TTL is a cleanup condition, not proof all copies vanished instantly.

## 22. Deletion policy needs clear conditions and scope

A policy operating across a multi-service system should specify:

- `policy_id` and version.
- `source_asset_ref`, data category, and classification.
- `purpose_ref`, retention trigger, allowed retention exceptions.
- `subject/resource/tenant scope` and verification rules.
- `hold_check`, reviewer/owner.
- `delete_targets`, methods, internal SLAs, and dependencies.
- `downstream_copy_refs`, handling processors/backups/AI/exports.
- `verification_criteria` and how evidence is recorded.
- `retry/idempotency`, tombstones, stale-write protection.
- `audit_retention` containing no raw payloads.
- `reassessment_triggers` when lineage or sources/recipients change.

### Illustrative YAML policy

```yaml
data_deletion_policy:
  policy_id: DELETE-IDENTITY-DOCUMENT-EXAMPLE-V1
  state: DRAFT_FOR_REVIEW
  owner_role: identity-data-owner
  processing_activity_ref: ACT-IDENTITY-VERIFICATION
  classification_ref: RESTRICTED-IDENTITY

  eligibility:
    trigger: verification_purpose_completed_and_retention_due
    source_retention_policy_ref: IDENTITY-DOC-RETENTION
    require_authoritative_hold_check: true
    require_verified_scope: true
    do_not_override_retention_obligation: true

  scope:
    asset_types:
      - identity_document_image
      - identity_ocr_text
    tenant_scope: verified_authorized_tenant
    subject_scope_ref: resolved_by_backend
    subject_id_from_untrusted_request: forbidden
    shared_records_require_review: true

  targets:
    - target: primary_database
      operation: delete_authorized_records
      verification: authoritative_record_check
    - target: object_storage
      operation: delete_eligible_object_versions
      verification: version_and_access_review
    - target: cache_and_search
      operation: invalidate_and_reindex
      verification: source_version_check
    - target: rag_and_derived_assets
      operation: delete_by_source_lineage
      verification: chunk_index_cache_check
    - target: queues_and_retry
      operation: apply_retention_and_stop_replay
      verification: backlog_and_tombstone_review
    - target: approved_processor
      operation: notify_and_reconcile
      verification: contract_evidence
    - target: backup_archive
      operation: lifecycle_and_restore_reconciliation
      verification: expiry_or_restriction_evidence

  invariants:
    idempotent_retries: required
    stale_recreation: forbidden
    legal_hold_preserved: true
    never_log_raw_value: true
    no_cross_tenant_deletion: true
    source_revision_required: true

  audit:
    event_schema_ref: DATA-DELETION-AUDIT-V1
    raw_deleted_values_logged: false
    audit_retention_policy_ref: DELETION-AUDIT-RETENTION

  governance:
    reviewer_role: privacy-and-retention-owner
    approval_ref: null
    integration_test_ref: null
    last_reviewed_at: null
```

**This is an illustrative structure**, not runnable syntax for any database, Spring Boot, or KMS system. `DRAFT_FOR_REVIEW` and `approval_ref: null` indicate it is not yet approved for production.

### Source and derived outputs can differ in retention

A `verification_status` still serving a valid workflow must not be deleted merely because the ID photo's purpose ended. Conversely, keeping `verification_status` does not permit keeping photos/OCR indefinitely. Declare **retention per asset and purpose**.

## 23. API accepting deletion requests

A deletion API must distinguish **accepting a request** from **completing deletion**.

### Contract example

```http
POST /v1/deletion-requests
Authorization: Bearer <approved-session-token>
Content-Type: application/json
Idempotency-Key: opaque-request-key

{
  "assetType": "identity_document",
  "assetRef": "DOC-EXAMPLE-104",
  "reasonCode": "RETENTION_DUE"
}
```

Illustrative request. **Do not** accept client-sent `assetRef` as proof of rights; the backend must verify subject, tenant, resource relationship, purpose, and retention.

Initial response:

```json
{
  "requestRef": "DELETE-REQUEST-EXAMPLE-104",
  "state": "VALIDATING",
  "scope": "AUTHORIZED_ASSET_ONLY"
}
```

Status query:

```http
GET /v1/deletion-requests/DELETE-REQUEST-EXAMPLE-104
```

```json
{
  "requestRef": "DELETE-REQUEST-EXAMPLE-104",
  "state": "DOWNSTREAM_RECONCILING",
  "primaryState": "VERIFIED",
  "derivedState": "PENDING",
  "processorState": "PENDING",
  "backupState": "CONTROLLED_PENDING_EXPIRY"
}
```

**Never return raw records or other subjects' IDs in status APIs.** Request/status endpoints need authorization and anti-existence-disclosure (IDOR/BOLA).

### Idempotency-Key does not replace authentication

Idempotency lets retries run without creating conflicting states. It does not stop a user from deleting someone else's data if resource-level authorization is missing. Bind idempotency to **caller/tenant/scope and request semantics**.

## 24. Sample SQL: scoped deletion and preventing accidental wipes

Hypothetical business table:

```sql
CREATE TABLE case_temp_documents (
    tenant_id     VARCHAR(64) NOT NULL,
    document_id   VARCHAR(64) NOT NULL,
    case_id       VARCHAR(64) NOT NULL,
    object_ref    VARCHAR(128) NOT NULL,
    created_at    TIMESTAMP NOT NULL,
    retention_at  TIMESTAMP,
    legal_hold    BOOLEAN NOT NULL DEFAULT FALSE,
    PRIMARY KEY (tenant_id, document_id)
);
```

Candidate lookup query:

```sql
SELECT tenant_id, document_id, case_id, object_ref
FROM case_temp_documents
WHERE tenant_id = :verified_tenant
  AND retention_at IS NOT NULL
  AND retention_at <= :approved_cutoff
  AND legal_hold = FALSE;
```

Illustrative delete statement:

```sql
DELETE FROM case_temp_documents
WHERE tenant_id = :verified_tenant
  AND document_id = :approved_document
  AND retention_at IS NOT NULL
  AND retention_at <= :approved_cutoff
  AND legal_hold = FALSE;
```

### Points to consider

- This is **illustrative SQL**, never execute directly on real data.
- `legal_hold` inside the table should not be the sole source if holds live in an authoritative service. Require **same-transaction or appropriate consistency protocol** with hold state.
- Deleting the metadata row before recording object key/version and downstream lineage risks losing the basis to clean objects. Write the **authorized deletion manifest** before or inside the transaction per architecture.
- Never use `WHERE email = :request_email` from unverified input for bulk deletion.
- Row count = 0 may mean **already deleted**, **non-existent**, or **ineligible**; do not auto-report erasure success.
- Use `RETURNING` or ID fetches only in secure zones; do not log raw identifiers/paths casually.
- Deleting rows does not handle object versions, logs, backups, processors, or restores.
- Consider transaction isolation, locks, and state changes to prevent races with hold/retention edits.

### Partition drops and tenant scoping

Dropping time-based partitions works well when every record shares the **same trigger**, holds no holds, and holds no other tenants'/purposes' records needing retention. Mixing data in a partition risks deleting valid data. Being "faster" does not replace **accurate scope and evidence**.

## 25. Illustrative Python: idempotent deletion job

The code below simulates a **mock orchestrator** over synthetic data. It only models coordination logic and **does not delete real databases, object storage, or users**.

```python
from dataclasses import dataclass
from enum import Enum

class State(str, Enum):
    REQUESTED = "REQUESTED"
    HOLD_REVIEW = "HOLD_REVIEW"
    ELIGIBLE = "ELIGIBLE"
    PRIMARY_VERIFIED = "PRIMARY_VERIFIED"
    DOWNSTREAM_PENDING = "DOWNSTREAM_PENDING"
    CLOSED_WITH_SCOPE = "CLOSED_WITH_SCOPE"

@dataclass(frozen=True)
class DeleteRequest:
    request_ref: str
    tenant_ref: str
    asset_ref: str
    policy_version: int

class FakeDeletionStore:
    def __init__(self) -> None:
        self.assets = {("TENANT-DEMO", "DOC-DEMO-104")}
        self.holds = set()
        self.events = {}
        self.downstream_ack = set()

    def process(self, req: DeleteRequest) -> State:
        key = (req.tenant_ref, req.asset_ref)
        if req.policy_version != 1:
            raise ValueError("UNSUPPORTED_POLICY_VERSION")

        if key in self.holds:
            self.events[req.request_ref] = State.HOLD_REVIEW
            return State.HOLD_REVIEW

        # discard is idempotent: rerunning does not delete other data.
        self.assets.discard(key)
        self.events[req.request_ref] = State.PRIMARY_VERIFIED

        if key not in self.downstream_ack:
            self.events[req.request_ref] = State.DOWNSTREAM_PENDING
            return State.DOWNSTREAM_PENDING

        self.events[req.request_ref] = State.CLOSED_WITH_SCOPE
        return State.CLOSED_WITH_SCOPE

store = FakeDeletionStore()
request = DeleteRequest(
    request_ref="DELETE-DEMO-104",
    tenant_ref="TENANT-DEMO",
    asset_ref="DOC-DEMO-104",
    policy_version=1,
)

assert store.process(request) == State.DOWNSTREAM_PENDING
assert ("TENANT-DEMO", "DOC-DEMO-104") not in store.assets

store.downstream_ack.add(("TENANT-DEMO", "DOC-DEMO-104"))
assert store.process(request) == State.CLOSED_WITH_SCOPE
```

### What must be added in production?

- Verify callers and approved scopes from authoritative identity/asset services.
- Check holds, retention, ownership, and purpose under appropriate consistency.
- Durable transactions/outbox and revisioned deletion manifests.
- Retries/backoff, dedup, idempotent fan-out, DLQs, and deadlines.
- Integrity-protected audit metadata without raw data.
- Error handling free of plaintext dumps.
- Callback/ACK verification from downstream and processors.
- Backup/restore reconciliation and event replay safeguards.
- Never report `CLOSED_WITH_SCOPE` from a spoofed ACK or missing required targets.

The mock uses `discard` to illustrate idempotency on an in-memory set, **not physical erasure guarantees**.

## 26. Java/Spring Boot: service contracts preventing accidental deletion

A Spring Boot application can decouple API, authorization, retention decisions, and background deletion:

```java
package example.deletion;

public record VerifiedDeleteCommand(
    String requestRef,
    String actorRef,
    String tenantRef,
    String assetRef,
    long expectedSourceVersion
) {}

public enum DeletionDecision {
    ELIGIBLE,
    HOLD_REVIEW,
    NOT_AUTHORIZED,
    RETENTION_NOT_DUE
}
```

Service pseudocode:

```java
package example.deletion;

public final class DeletionApplicationService {
    private final DeletePolicyEngine policy;
    private final DeletionRequestRepository jobs;
    private final OutboxPublisher outbox;

    public DeletionApplicationService(
        DeletePolicyEngine policy,
        DeletionRequestRepository jobs,
        OutboxPublisher outbox
    ) {
        this.policy = policy;
        this.jobs = jobs;
        this.outbox = outbox;
    }

    public String requestDeletion(VerifiedDeleteCommand command) {
        DeletionDecision decision = policy.evaluate(command);

        if (decision != DeletionDecision.ELIGIBLE) {
            // Do not log raw records, do not bypass holds.
            return jobs.recordReviewedDecision(command, decision);
        }

        // In real implementations, use proper transactions/outbox.
        String jobRef = jobs.upsertIdempotentJob(command);

        outbox.enqueueDeletionRequested(
            jobRef,
            command.tenantRef(),
            command.assetRef(),
            command.expectedSourceVersion()
        );

        return jobRef; // "accepted", NOT "deleted everywhere"
    }
}
```

This snippet **does not compile standalone** because interfaces are mocked and transactions unimplemented. The design point is **policy decision before job**, distrusting client IDs, and not returning deleted status immediately on enqueue.

### Invariants

- Never accept caller-sent `legalHold=false` to skip hold checks.
- Never let jobs select tenants from guessable IDs.
- Never delete the wrong record if expected revision changed.
- Never publish empty events lacking target/version.
- Never delete manifests before reconciling downstream.
- Never let queue retries resurrect records from stale snapshots.
- Never use exception messages holding raw payloads as audits.
- Never set `deleted=true` merely upon sending the command.

## 27. Multi-service distribution: Sagas, outbox, and idempotency

Cross-service deletion usually cannot share **one ACID transaction** across databases, object stores, search indexes, vendors, and backups.

### Recommended flow

```mermaid
flowchart TD
  EVT["Retention expiry / verified deletion request"] --> AUTH["Policy + identity + hold review"]
  AUTH --> PLAN["Versioned deletion manifest + scope"]
  PLAN --> GATE["Restrict access / stop egress"]
  GATE --> OUT["Durable outbox: delete requested"]
  OUT --> DB["Primary DB + object storage"]
  OUT --> IDX["Cache / search / BI / RAG"]
  OUT --> VEN["Processor notifications"]
  OUT --> BACK["Backup/restore policy reconciliation"]
  DB --> STATUS["Per-target status + evidence"]
  IDX --> STATUS
  VEN --> STATUS
  BACK --> STATUS
  STATUS --> VERIFY{"Meets closure criteria?"}
  VERIFY -- "No" --> RETRY["Retry / pending / review"]
  RETRY --> OUT
  VERIFY -- "Yes" --> CLOSED["CLOSED_WITH_SCOPE"]
```

### Why use an outbox?

If updating DB state to "deletion requested" commits yet the service crashes before emitting the event, downstream never learns to delete. A transactional outbox or equivalent durable mechanism ensures events recover alongside committed state. It **does not guarantee global ordering, end-to-end exactly-once, or recipient deletion**.

### Idempotency and ordering

- Events carry `deletion_request_ref`, `tenant_ref`, `asset_ref`, `source_version`, and policy ref.
- Consumers retain **states/tombstones long enough** to reject stale events.
- Retries do not delete wrong assets if keys collide across tenants.
- Replayed events yield consistent outcomes.
- One failing target must not mark the whole job complete.
- Resolve "delete vs update/new consent/hold" races explicitly.
- Long-offline consumers reconnecting from snapshots must reconcile deletion ledgers.

**Exactly-once delivery in one component does not mean exactly-once deletion everywhere.** Design idempotent logic and reconciliation.

## 28. Deletion manifest: describing work before deleting

A manifest ensures jobs know all copies to handle **before source metadata disappears**.

```yaml
deletion_manifest:
  request_ref: DELETE-REQUEST-EXAMPLE-104
  state: ELIGIBLE
  policy_ref: DELETE-IDENTITY-DOCUMENT-EXAMPLE-V1
  source_version: 13

  verified_scope:
    tenant_ref: TENANT-EXAMPLE-A
    asset_refs:
      - DOC-EXAMPLE-104
      - OCR-EXAMPLE-104

  targets:
    - target_ref: primary_document_db
      state: PENDING
    - target_ref: object_store_versions
      state: PENDING
    - target_ref: search_index
      state: PENDING
    - target_ref: rag_chunks
      state: PENDING
    - target_ref: approved_ocr_processor
      state: PENDING
    - target_ref: backup_restore_control
      state: CONTROLLED_PENDING_EXPIRY

  constraints:
    hold_review_ref: HOLD-CHECK-EXAMPLE-104
    raw_values_in_manifest: false
    allow_stale_recreation: false

  evidence:
    validation_ref: RETENTION-REVIEW-EXAMPLE-104
    closed_at: null
```

**Manifests are still sensitive assets** because references, tenants, asset links, and events can identify individuals. Store only required metadata with access control, retention, and integrity; never copy ID numbers, file bytes, or OCR text into manifests.

### Manifests are not self-verifying truth

A target may report `SUCCESS` yet policy requires deeper checks, such as listing all object versions or checking source ACLs. Define **per-target verification semantics** and accurate `PENDING/RETRY/EXCEPTION` states.

## 29. Deletion verification: checking at the right layers

A common flawed pattern:

```text
DELETE returned 1 row
  => mark ALL_DATA_ERASED = true
```

This over-claims scope. One row deletion only proves one database operation under specific semantics.

### Layers to check

| Layer | Appropriate verification |
| --- | --- |
| Application API | Asset no longer served against policy; authz intact |
| Primary DB | Row/field scope handled per approved method |
| Replicas | Change applied or lag/pending noted |
| Object store | Current and eligible versions handled; download paths checked |
| Search/cache | Stale documents absent; reindex/invalidation done |
| ETL/BI | Materialized views and lineage raw copies handled |
| Queues/CDC | Tombstones/replays/retention controlled |
| Logs/APM | Raw copies handled/restricted per policy; no new writes |
| RAG/AI | Chunks, embeddings, source links, prompt caches tracked |
| Processors | Acknowledgments/evidence per contract |
| Backups | Expiry/restrictions and restore reconciliation active |
| Test/staging | Snapshots/CI artifacts cleaned within scope |
| Audit | Events, reviewers, policy versions, outcomes without raw data |

### Verify directly without leaking

Do not send raw records to another "verification service" just to check if they still exist. Use **authorized references, source versions, and restricted queries**. For external checks, avoid sending extra sensitive identifiers off-contract.

### Do not erase audit evidence

Audits may need preservation to justify reasons, timing, and outcomes of deletions. Yet audits must exclude **deleted content** and maintain separate retention/need-to-know.

## 30. Deletion audit: sufficient for accountability without spawning copies

Sample event:

```yaml
data_deletion_audit:
  event_id: DELETE-AUDIT-EXAMPLE-104
  occurred_at: "2026-11-30T11:00:00+07:00"

  request:
    request_ref: DELETE-REQUEST-EXAMPLE-104
    trigger_code: RETENTION_DUE
    tenant_ref: TENANT-EXAMPLE-A
    asset_scope_ref: IDENTITY-DOCUMENT-SCOPE-EXAMPLE
    requester_role: authorized_retention_worker

  policy:
    policy_ref: DELETE-IDENTITY-DOCUMENT-EXAMPLE-V1
    policy_version: 1
    hold_review_ref: HOLD-CHECK-EXAMPLE-104
    decision: ELIGIBLE

  execution:
    primary_state: VERIFIED
    search_state: VERIFIED
    processor_state: ACK_PENDING
    backup_state: CONTROLLED_PENDING_EXPIRY
    overall_state: DOWNSTREAM_RECONCILING

  verification:
    evidence_ref: DELETE-EVIDENCE-EXAMPLE-104
    reviewer_role: data-lifecycle-owner
    all_copies_deleted: false

  privacy:
    raw_identifier_logged: false
    raw_document_logged: false
    raw_ocr_logged: false
    audit_retention_policy_ref: DELETION-AUDIT-RETENTION
```

`all_copies_deleted: false` and `overall_state: DOWNSTREAM_RECONCILING` prevent overstatement. Deletion audits **must not become new raw payload stores**; references still require access controls.

### Recording "what was deleted" without original data

- Asset type and scoped reference.
- Policy, version, legal-hold decision.
- Service/target and outcome.
- Timestamps, request ID, job ID.
- Verification evidence.
- Controlled reason/error codes.
- Exceptions, lags, and accountable owners.

Never write passwords, emails, images, OCR text, SQL bind values, or full request bodies into deletion logs.

## 31. Tracking lag and reliability

A deletion system should measure:

| Metric | Question |
| --- | --- |
| `deletion_policy_coverage` | How many assets have policies/owners? |
| `deletion_requests_by_trigger` | Did requests stem from retention, end of purpose, or user requests? |
| `deletion_eligibility_review_pending` | How many requests await basis/hold reviews? |
| `primary_delete_lag` | Lag from eligible to primary verified? |
| `downstream_cleanup_lag` | How long do indexes/caches/RAG/BI lag? |
| `processor_ack_pending` | Which vendors have not confirmed? |
| `backup_expiry_pending` | Which copies await lifecycle? |
| `stale_recreation_attempts` | Are consumers trying to reinsert old data? |
| `deletion_retry_backlog` | Are jobs stuck/excessively retrying? |
| `cross_tenant_delete_denials` | Were cross-tenant deletion attempts blocked? |
| `hold_conflict_findings` | Did jobs attempt to delete held data? |
| `orphan_derived_assets` | Are indexes/chunks missing sources yet uncleaned? |
| `restore_reintroduced_deleted_data` | Did backup restores resurrect old copies? |
| `audit_raw_payload_leaks` | Did deletion logs copy raw data? |
| `false_completion_reports` | Did jobs report complete while targets stayed pending? |
| `temporary_asset_retention_overdue` | Are staging, exports, OCR working files past deadline? |

Metrics must specify **scope and units**. "1,000 requests completed" is meaningless if `completed` only means queued, failing to reflect approved deletion targets.

## 32. Failures and fail-safe scenarios

Scenarios:

- Retention policy service timeout.
- Legal hold registry unreachable.
- Source asset switches tenant/owner.
- Row version changes mid-job.
- Object store refuses delete due to retention/lock.
- Search index downtime.
- Processor fails to return acknowledgment.
- Queue replays stale update.
- Backup restore serving old snapshot.
- Vendor API returns 200 meaning only request accepted.
- Deletion manifest misses a target created right after planning.
- Deletion transaction succeeds yet outbox publish fails.
- Document belongs to multiple subjects/cases.
- One person's deletion right conflicts with another's retention obligation.
- Error debug logging accidentally captures raw source.

### Appropriate responses

| Event | Behavior |
| --- | --- |
| Policy/hold unavailable | Do not skip and mis-delete; route to review/retry |
| Primary deleted, index fails | Record partial, restrict access/retry |
| Processor unconfirmed | `PROCESSOR_DELETE_PENDING` |
| Object locked | Record exception/retention; do not fake deletion confirmation |
| Source revision changed | Re-evaluate scope and policy |
| Old event reinserts | Tombstone/version gate blocks; alert |
| Cross-tenant input | Deny without leaking existence |
| Insufficient lineage | Review and fix inventory; never report "all clean" |
| Backup restore | Quarantine and reconcile before serving |
| Audit pipeline failure | Use durable evidence/outbox per risk; do not dump raw |

Not every error must halt production completely; define safe behavior matching risk and operations. **Never fail-open in ways that restore serving prohibited data.**

## 33. Comprehensive test matrix

Use **synthetic fixtures**, test tenants, and controlled mocks/containers; real user data is unnecessary.

| Scenario | Expected outcome |
| --- | --- |
| Retention due, no hold | Evaluated eligible in exact scope |
| Retention not due | Not deleted |
| Purpose ended yet obligation remains | Restrict/hold review, preserve needed evidence |
| Hold on single file in case | Handle rest per policy, avoid freezing all forever |
| Unauthenticated user requests delete | Not executed |
| Tenant A user requests deleting tenant B | Deny/no metadata leak |
| Service account lacks delete entitlement | Not executed |
| Two requests with same idempotency key/scope | No duplicate conflicting jobs |
| Retry after primary success | Does not delete unrelated records |
| Source version changes between plan and delete | Re-evaluate, avoid deleting wrong revision |
| Soft delete flag set | Does not report physical deletion |
| SQL DELETE returns 0 rows | Do not assume all copies deleted |
| Shared FK record across two subjects | Cascade does not wipe another's data |
| Versioned object store | Handles eligible versions, not just current marker |
| Object lock/retention blocks delete | Accurately records pending/exception |
| CDN still serves deleted object | Test fails; invalidate/block |
| Cache serves record post-delete | Test fails; recheck state/invalidate |
| Search index receives stale update post-delete | Tombstone/version prevents reinsert |
| CDC replays old event | Does not resurrect data |
| Kafka tombstone emitted | Does not auto-claim all brokers/consumers clean |
| DLQ holds raw request | Does not skip retention/processor handling |
| OCR image deleted yet OCR text remains | Derived cleanup catches gap |
| RAG chunk for deleted source still retrieves | Block pre-prompt and delete/invalidate |
| Source-derived embeddings exist | Govern via lineage; do not assume anonymous |
| AI prompt cache retains raw | Copy governance and vendor follow-up |
| Model weights influenced by training source | Do not claim unlearning without basis |
| ETL warehouse holds raw copy | Handle per source lineage/purpose |
| Exported CSV already sent to recipient | Reconcile; source delete alone insufficient |
| Logs hold raw doc/secret | Incident/retention review; do not purge required audits |
| Token vault still holds lookup key | Handle per separate policy; not auto-anonymous |
| Processor has not ACKed deletion | Pending state |
| Subprocessor unreconciled | Do not close all-copies |
| Backup holds old snapshot | Backup pending/restore gate |
| Restore brings deleted data back | Quarantine and reconciliation |
| Data subject request lacks scope | Review; avoid broad deletion by arbitrary email |
| Post-delete audit contains raw values | Test fails |
| Staging file past TTL | Cleanup/alert |
| Uninventoried new derived asset | Discovery/lineage review; do not close missing target |
| Job closed while targets remain pending | Consistency test fails |

### Grouping tests

1. **Decision tests:** purpose, retention, holds, owners, tenants, shared data.
2. **Executor tests:** idempotency, transactional integrity, object versions, failures.
3. **Event/distributed tests:** outbox, replay, tombstones, ordering, retries/DLQs.
4. **Derived tests:** caches/search/BI/OCR/RAG/AI/exports.
5. **Lifecycle tests:** processor acknowledgments, backups, restores, and retention.
6. **Reporting tests:** audit metadata, outcome semantics, status API rights.

One unit test calling `delete()` once successfully **does not prove the system met its scoped deletion obligations**.

## 34. Synthetic canary testing and scope assertions

Use fake data:

```json
{
  "tenantRef": "TENANT-TEST-A",
  "subjectRef": "SUBJECT-TEST-01",
  "documentRef": "DOC-TEST-104",
  "ocrText": "SYNTHETIC_DOCUMENT_CANARY_4K8",
  "exportRef": "EXPORT-TEST-104",
  "providerRef": "MOCK-OCR-PROVIDER"
}
```

After running the deletion workflow, verify primary, derived, queue, and mock recipient paths. Never use real secrets or production records as canaries.

### Sample test scenarios

```text
GIVEN DOC-TEST-104 is past retention and under no hold
 AND tenant A is verified scope
WHEN deletion workflow executes
THEN primary document is no longer served
 AND OCR/cache/index/RAG by source ref are processed
 AND every target has recorded state evidence

GIVEN tenant B owns an asset with a matching document ID
WHEN tenant A requests deletion
THEN tenant B's asset is unchanged
 AND no existence info for B is disclosed

GIVEN consumer receives update revision=5 after tombstone revision=6
WHEN event is replayed
THEN consumer does not recreate revision=5 record
 AND monitoring logs stale recreation attempt

GIVEN processor has not ACKed and backup lifecycle remains active
WHEN status API is read
THEN response is DOWNSTREAM_RECONCILING
 AND never states ALL_COPIES_DELETED

GIVEN old backup snapshot holds previously deleted asset
WHEN restore workflow executes
THEN system restores into isolated zone
 AND reapplies deletion/ACL/retention before serving
```

### Limits of "canary not seen"

Tests only prove the paths and models tested. They do not prove all vendor copies or physical bytes vanished. Combine **policy, inventory, coverage, cross-system evidence, and honest pending states**.

## 35. Handling accidental deletion or overdue deletion

Two distinct incident categories:

**Accidental deletion:** data still needed by purpose/obligation is lost, impacting transactions, integrity, evidence, and users.

**Overdue deletion:** sensitive data persists, risking out-of-purpose use/sharing and requiring reconciliation.

### Incident workflow

1. Identify asset, source, tenant, revision, policy, requester, target, and timeline.
2. Halt further erroneous execution, cancel jobs, or revoke permissions per authority.
3. Preserve **valid audit metadata/evidence**, avoiding copying raw data into broad-access tickets.
4. For accidental deletion, assess recoverability and legal hold/integrity impact; restore only via approved process.
5. For overdue deletion, restrict access/egress and prioritize cleanup by risk.
6. Check downstream, backups, queues/replays, and processors.
7. Assess response/notification obligations per applicable law and data with authoritative teams.
8. Update policies/manifests/guardrails to prevent recurrence.
9. Run regression tests across relevant scenarios and channels.
10. Report scoped outcomes, specifying what is verified and what remains pending.

**Not every hard delete or cryptographic erasure can be "undone".** Thus pre-execution scope/hold checks are vital. Conversely, restoring from backup after a valid deletion must **reapply active deletion decisions before serving**.

## 36. Rollout roadmap on a live system

### Phase 1 — Inventory and policies

1. List source data, derived assets, processors, and copies.
2. Attach classification, purpose, owners, retention, and hold rules.
3. Define granularity by subject, tenant, asset, field, and version.
4. Separate approved delete, retain/restrict, and anonymize/aggregate use cases.
5. Define basis and behavior when policies/metadata are unavailable.

### Phase 2 — Mechanism design

6. Define request/status APIs and action/resource permissions.
7. Build durable, versioned, scoped deletion manifests with target lists.
8. Design events/outbox, idempotency, retries, and tombstones.
9. Integrate primary DB/object stores, caches/search/BI, AI/RAG, logs/exports.
10. Connect processor notifications, contracts, and copy reconciliation.
11. Implement backup/restore gates and immutable snapshot lifecycles.
12. Design safe audits, target verification, and state/reporting.

### Phase 3 — Rollout and operations

13. Test on synthetic data, races, and negative cases.
14. Run approved dry-run/inventory modes; never auto-delete real data recklessly.
15. Roll out by asset/type and risk tier with monitoring.
16. Clean up overdue historical copies, staging/test/log/exports.
17. Measure backlog, coverage, and false-completion metrics.
18. Re-review policies when adding tables/fields, vendors, indexes, or AI pipelines.
19. Periodically test restores with deletion ledger reapplication.
20. Track exceptions and owner reviews, avoiding permanent pending states.

### Do not just add a DELETE cron

A scheduled job running `DELETE WHERE created_at < cutoff` can wipe obligated data, miss copies, delete across tenants, or hit races. Cron can serve as **one executor** inside deletion design, never replacing policy decisions, lineage, audits, and verification.

## 37. Common design mistakes

1. **Setting `is_deleted=true` and claiming clean erasure.**
2. **Deleting only primary DB**, ignoring OCR, search, caches, reports.
3. **Deleting only current object** in versioned buckets.
4. **Treating SQL DELETE as physical byte wipe**, ignoring MVCC/WAL.
5. **Skipping legal hold or retention checks**, wiping needed evidence.
6. **Using overbroad holds**, keeping all logs/tests/exports forever.
7. **Trusting client-supplied tenant/subject IDs**, causing cross-tenant deletion.
8. **Deleting by colliding or mutable emails**, hitting the wrong subject.
9. **Unreviewed ON DELETE CASCADE**, wiping shared records.
10. **Deleting metadata before writing manifest**, losing file cleanup lineage.
11. **Omitting source versions**, deleting newly updated records.
12. **Ignoring stale events/CDC replays**, resurrecting data.
13. **Lacking tombstones**, letting consumers reinsert old copies.
14. **Expiring tombstones too early** relative to replay/copy windows.
15. **Recording `COMPLETED` right upon enqueueing deletion events**.
16. **Treating 200/204 from vendors as all backups deleted**.
17. **Treating Kafka tombstones as instant deletion across all brokers and subscribers**.
18. **Treating TTL as instant**, ignoring cleanup lag.
19. **Overlooking DLQs/outbox as raw copies**.
20. **Forgetting shared drives and downloaded exports**.
21. **Deleting images without deleting OCR text**.
22. **Deleting chunks while leaving embeddings/index caches**, or vice versa.
23. **Assuming embeddings are anonymous**, ignoring linkage/inference.
24. **Deleting training datasets and claiming the model unlearned**, lacking proof.
25. **Deleting search indexes while direct object links still work**.
26. **Revoking URLs without addressing offline files**.
27. **Purging SIEM indexes while ignoring archives/backups/vendors**.
28. **Logging deleted raw values into audits**, creating new copies.
29. **Failing to restrict deletion service account permissions**.
30. **Failing to separate delete requests from delete execution rights**.
31. **Unscoped idempotency keys lacking actor/tenant**, causing conflicting outcomes.
32. **Delete retries wiping new records** when IDs are reused.
33. **Skipping downstream verification**, reporting false completion.
34. **Opening serving immediately after backup restore**, resurrecting deleted data.
35. **Cryptographic erasure using overly broad keys**, breaking needed data.
36. **Destroying keys in one place while key backups remain**, missing the goal.
37. **Ignoring plaintext caches after key erasure**.
38. **Not knowing which processors/subprocessors received data**.
39. **Lacking partial/pending states**, forcing binary success/fail dashboards.
40. **Ignoring multi-subject records**, deleting another person's portion.
41. **Unversioned retention policies/decisions**, unable to reconstruct basis.
42. **No deletion path for test/staging data**, letting raw outlive source.
43. **No separate audit retention**, keeping linkable IDs forever.
44. **Not handling object lock/immutable storage**, causing silent job failures.
45. **Dumping raw requests/responses on exceptions**, increasing exposure.
46. **Using deletion to dodge audit obligations**, erasing required evidence.
47. **Ignoring legal exceptions**, asserting an absolute right to delete.
48. **Ignoring source classification upgrades**, leaving new copies unaddressed.
49. **Running one lookup query**, instead of checking all indexes/copies.
50. **Reporting "all copies deleted" while pending**, causing severe misunderstanding.

## 38. Comprehensive practice exercise: deleting data on a support and verification platform

A system holds these assets:

- **A — Customer profile:** email, phone, account, and address.
- **B — Support case:** ticket, support notes, tenant, timestamps, status.
- **C — Identity document:** ID photo used for verification.
- **D — OCR text:** text extracted from C.
- **E — Verification result:** final status used by another workflow.
- **F — Data warehouse/reports:** historical raw tables and weekly statistics.
- **G — Search/RAG:** document index, chunks, embeddings, retrieval cache.
- **H — Queues/CDC:** source events, retries, DLQs, outbox.
- **I — Logs/backups/tests:** APM, SQL traces, snapshots, QA datasets.
- **J — External processors:** OCR provider, notification vendor, and subprocessors.
- **K — Exports/share links:** CSVs/PDFs, object links, email attachments.
- **L — Retention metadata:** policies, holds, deletion manifests, and audit events.

### Scenario

1. A verification case finished, and C/D copies are past purpose with no retention duty left.
2. Status E still serves another approved activity with its own retention.
3. Ticket B for another dispute is under hold.
4. A still has active orders and tickets.
5. F still holds a raw snapshot of A+B+C+D.
6. G holds chunks of D and embeddings; a cache holds an old source version.
7. H delivers a late revision=5 update after tombstone revision=6.
8. K holds a PDF downloaded by a partner, and an old signed URL still works.
9. The OCR vendor acknowledged the delete request yet has not confirmed backups/subprocessors.
10. A production backup is restored before applying the deletion ledger.
11. A developer proposes `DELETE FROM all_tables WHERE email = ?` as a quick fix.
12. An unauthenticated user requests deleting data for "this email".

### Tasks

1. Build a **data inventory/retention matrix** for A–L, distinguishing keep, delete, restrict, and review.
2. Define scopes across **source, subject, tenant, case, asset, versions** to avoid wiping shared data.
3. Write a **deletion policy YAML** for C/D, covering triggers, holds, targets, processors, backups, and evidence.
4. Design a **deletion state machine** with pending, retry, verified, and closed-with-scope states.
5. Create a **manifest** for this case before deleting source metadata.
6. Describe deleting from primary DB and versioned object storage, plus checking caches/search/RAG.
7. Explain handling stale revision event H without reinserting.
8. Explain why E keeps separate retention, B stays under hold, and A is not deleted in full.
9. Propose contacting and reconciling J/K without claiming immediate deletion of all copies.
10. Design a backup restore gate, audit, and at least three positive / six negative tests.

### Reference solution guide

| Asset | Handling approach | Rationale |
| --- | --- | --- |
| **A — Profile** | Evaluate against active purposes | Do not wipe whole profile because one document C expired |
| **B — Ticket** | Keep held subset restricted | Scoped hold; does not grant general analytics rights |
| **C — Image** | Delete eligible copies per policy | Raw document past purpose/obligations |
| **D — OCR text** | Delete/restrict aligned with source and derivatives | Deleting C alone does not clean D |
| **E — Status** | Keep under separate purpose/retention if permitted | Status differs from original photo |
| **F — Warehouse/report** | Purge raw snapshot; keep reviewed aggregates if appropriate | Do not keep raw just because reports need COUNT |
| **G — Search/RAG** | Delete/reindex chunks, embeddings, caches by lineage | Never assume vectors are anonymous |
| **H — Queue/CDC** | Tombstone/version gate and retention/replay controls | Never resurrect older revisions |
| **I — Logs/backup/test** | Check raw logs, test snapshots, backup expiry/restores | May remain controlled pending |
| **J — Processor** | Deletion request + ACK/evidence/exception tracking | Partner has not confirmed every copy |
| **K — Export/share** | Revoke online, reconcile downloads/recipients | Revocation does not delete offline files |
| **L — Metadata** | Keep minimal audit per separate policy | Do not store deleted raw fields |

**Three positive tests:** eligible C/D handled per exact tenant and source version; E remains served for valid purpose; processor status accurately recorded pending until proven.

**Six negative tests:** deleting A by unverified email; deleting held B; treating soft-delete as erasure; treating object delete marker as all versions gone; stale CDC update recreating C/D; search/RAG returning deleted chunk; export K link lingering; audit storing raw OCR; restore serving before reconciliation.

**Restore test:** block APIs/indexes/exports from snapshots until current deletion ledger applies. **Multi-tenant test:** matching document ID in tenant B untouched when tenant A deletes.

### Self-check questions

1. Does `deleted_at != null` prove raw bytes are gone?
2. Does SQL `DELETE` on primary automatically wipe WAL, backups, and CSV exports?
3. Does deleting original photos automatically delete OCR text and embeddings?
4. Does a webhook deletion ACK prove subprocessors wiped backups?
5. May a held source be deleted against preservation obligations?
6. Is destroying an encryption key in one place enough when key backups/plaintext caches remain?
7. Does deleting training data prove the model completely forgot?
8. Can backup restores reintroduce deleted data if unreconciled?
9. Do idempotency, source revisions, and tombstones prevent stale reinserts?
10. Should deleted raw values be logged in audits to prove the outcome?
11. Is deleting across all tables by client-supplied email safe for shared/multi-tenant data?
12. Can `CLOSED_WITH_SCOPE` explicitly note pending backups/processors?

**Answers:** Questions 1–7, 10, and 11 are **no**. Questions 8 and 9 are **yes**. Question 12: **yes, potentially**, but only when policy closure criteria allow, pending targets are transparently recorded, and follow-up accountability remains; never present it as "all copies deleted".

## Key Takeaways

**Delete data is a scoped, justified, and evidenced technical and governance workflow**, not merely a `DELETE` command. Begin with **inventory, classification, processing purpose, retention, holds, owners, subject/tenant scope, and data lineage**. Distinguish **soft delete, primary hard delete, physical reclamation, cryptographic erasure, anonymization, and revocation**; each offers different assurance levels. Distributed systems require **versioned deletion manifests, idempotency, outbox, tombstones, replay protection, target-level verification**, and proper handling across **databases, object storage, caches, search, queues, BI, logs, OCR/AI/RAG, tests, processors, and backups**. Crucially, **backup restores must reapply current deletion decisions and permissions before serving data**. Outcomes must be reported honestly by scope — **requested, access blocked, primary verified, downstream pending, closed with scope** — and audits must never create a new raw copy. The goal is **removing unneeded data, narrowly preserving obligated parts, and proving systems stop using or sharing data outside approved scope**.
