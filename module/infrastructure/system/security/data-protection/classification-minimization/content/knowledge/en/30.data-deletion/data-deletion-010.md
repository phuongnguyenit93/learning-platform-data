# Deletion verification

## 1. Opening scenario: The API returned 204—has the data disappeared?

A learner requests deletion of their account information from the training platform. The Spring Boot application calls `DELETE /api/account`, deletes one row in PostgreSQL, and returns HTTP `204 No Content`. Support updates the ticket to "Completely deleted."

Later, operations discovers:

- The learner's email still exists in the email delivery tool and support tickets.
- Grade data remains in the data warehouse and quarterly CSV exports.
- Document files still exist in object storage under an older version.
- The CDN still caches preview images.
- The Kafka consumer has not processed the deletion event because of a dead-letter queue.
- The search index still returns snippets of support notes.
- Backups can still restore a snapshot taken prior to deletion.
- A SaaS vendor still retains a copy under contract and its own retention schedule.

HTTP `204` only indicates **an operation at a single endpoint according to API semantics**. It does not prove every copy was deleted or rendered inaccessible. Likewise, receiving `DeleteObject: success` from a cloud provider may only prove that the **control-plane/data-plane operation was accepted**; in storage with versioning, delete markers, replication, and caches, the question of actual outcome requires concrete verification.

**Deletion verification** is the structured process of determining **which deletion targets were executed, which post-deletion conditions hold true, which copies/access paths remain, what evidence supports the conclusion, and what limitations could not yet be checked**. It is not a promise that absolutely every bit of data on every device can be proven destroyed.

In the `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION` module, **Deletion verification** belongs to the **Data deletion** chapter. The module's scope is designing data classification and minimization policies, managing processing purposes and sharing scope, masking, retention, deletion, and protecting logs/copies/test data across the entire lifecycle. Deletion verification is the link connecting **retention/deletion policy** with **actually observed outcomes**.

### Learning objectives

After this lesson, learners can:

1. Distinguish `REQUESTED`, `AUTHORIZED`, `EXECUTED`, `NOT_ACCESSIBLE`, `VERIFIED_WITHIN_SCOPE`, and `EXCEPTION/UNKNOWN`.
2. Identify the **data object, subject, tenant, source, copies, data lineage, and scope requiring deletion** before drawing conclusions.
3. Distinguish **soft delete, hard delete, logical deletion, purge, secure erase, cryptographic erasure, access revocation, and retention expiry**.
4. Design a **deletion graph**, tombstones/anti-resurrection, idempotency, retries, outbox, and cross-service reconciliation.
5. Verify different storage types: relational DB, object versioning, cache/CDN, search index, streams/queues, analytics, logs, backups, test clones, RAG/model artifacts, and vendors.
6. Handle requests subject to **legal hold, retention obligations, disputes, security evidence**, or other constraints without unauthorized deletion.
7. Write auditable policy YAML, SQL, Java/Spring Boot, Mermaid diagrams, manifests, and evidence records without creating new PII copies.
8. Build strategies for **positive/negative tests, read-after-delete probes, eventual consistency windows, restore testing**, and handling unknown states.
9. Evaluate outcomes by **verification scope, timing, evidence quality, and residual limitations**, without claiming "100% deleted."

## 2. Deletion vs. deletion verification

### 2.1. State table

| Stage | Typical evidence | What does it NOT prove yet? |
| --- | --- | --- |
| `REQUEST_RECEIVED` | A valid request was accepted | Request was approved or data was deleted |
| `SCOPE_RESOLVED` | Subject/asset refs and data inventory resolved | Every copy has been discovered |
| `AUTHORIZED` | Policy decision retaining valid exceptions | Every backend is ready to execute |
| `DELETE_DISPATCHED` | Command/event was sent | Consumers have executed it |
| `DELETE_ACKNOWLEDGED` | Provider returned acknowledgment | All versions/caches/copies are gone |
| `LOGICALLY_DELETED` | Application hides record or sets tombstone | Physical bytes and backups are gone |
| `ACCESS_REVOKED` | Principal cannot access via tested path | All anonymous/alternate paths and copies are deleted |
| `VERIFIED_WITHIN_SCOPE` | Required checks passed for defined scope/version/epoch | No out-of-scope copies remain or future non-recovery |
| `PARTIAL/UNKNOWN/EXCEPTION` | Unfinished leg or data retention constraint exists | Cannot mark as fully completed |

**An HTTP 200/202/204 is not certification of end-to-end deletion.** Accurate conclusions must specify **tier and scope**.

### 2.2. Three separate questions

1. **Where does the data still exist?** Physical and logical state of originals, derivatives, versions, and backups.
2. **Who can still read it?** Accessibility through applications, APIs, object URLs, admin consoles, search, caches, or downloaded recipient files.
3. **What level of verification evidence exists?** Queries/probes, provider evidence, audit events, restore tests, or mere acknowledgments.

The answer "API returns 404" only addresses part of question 2 on a single path.

### 2.3. Do not confuse "revoking access" with "deleting data"

Revoking download permission prevents new reads. However, the data may still sit:

- In the original object or its versions.
- In backups and snapshots.
- In files already downloaded by partners.
- In mailboxes, screenshots, or caches.

**Access revocation** is an important containment measure, but it does not automatically substitute for deletion/purge.

### 2.4. Do not confuse "removed from UI" with "deleted from backend"

`deleted_at`, `is_active=false`, or a filter `WHERE deleted_at IS NULL` hides records from the UI while the DB retains the data. This may be a valid design when conditional retention/restore is required; it must be called **soft/logical delete**, never described as physical erasure.

### 2.5. "Complete deletion" must be policy-defined

A sound verification statement:

> "Account records within the scope of request R have been purged from the primary store and downstream stores in inventory version v3; APIs were tested not to return content. Immutable backups within their lifecycle remain access-restricted and subject to restore reconciliation. Vendor X is confirming under approved terms."

Insufficient:

> "Permanently deleted everywhere."

## 3. What to remove: object, subject, purpose, or entire account?

### 3.1. Precisely defining the target

A request may target:

- A user account.
- A specific field (old email/phone).
- A file or attachment.
- An erroneous academic record.
- A dataset whose purpose ended.
- An entire purpose/campaign.
- A data version.
- An authorization grant or signed URL.

Knowing only `user_id=123` is usually insufficient to decide deletion of all related data. Academic records may have different retention obligations than marketing preferences; policy and proper authority are required.

### 3.2. Scope partitioned by purpose

| Data product | Example | Deletion decisions to review |
| --- | --- | --- |
| `learner_profile` | Email, phone, address | Account management purpose, term, and request |
| `assessment_results` | Grades, completion records | Recordkeeping/dispute obligations and rights |
| `verification_documents` | Document scans | Verification purpose, retention, secondary copies |
| `notification_preferences` | Consent/opt-out | Cease processing and retain appropriate compliance proof |
| `support_tickets` | Support text, screenshots | Case lifecycle, evidence retention needs |
| `analytics_events` | IP/session/user refs | Pseudonymization/aggregation and retention |
| `audit_events` | Actor/action/outcome | Audit protection obligations and minimal personal data |
| `backups` | Multi-period snapshots | Restore policy, rotation/expiry |
| `vendor_export` | Reports sent to partners | Contract, recipients, onward copies |

Decisions depend on applicable law and obligations; **there is no rule that one deletion request immediately purges every record type**, nor can backups serve as an excuse to retain all source data indefinitely.

### 3.3. Partial deletion and referenced data

Deleting an email may still preserve `learner_ref` for another valid purpose. However, if the email was copied into `display_name`, support notes, event payloads, or logs, those copies belong in scope. Simply updating `email=NULL` fails to prove **the same data is absent from other fields**.

### 3.4. Tenant isolation and identity resolution

A delete command must verify actor, tenant, subject/asset, and purpose:

```text
DELETE tenant A learner L-101
  != DELETE every record with external-id "L-101" in all tenants
```

Do not use raw email from a query string as the sole key when changes, aliases, or multiple accounts exist. Use a stable internal reference with data lineage, bearing in mind that **a stable identifier used for deletion orchestration is also linkable data** and must be protected.

### 3.5. Conflicting states requiring control

- Request asks to delete a document under a preservation hold.
- One record belongs to two purposes with different retention periods.
- An actor lacks authority to delete another person's records.
- Vendor lacks a delete API or acknowledges slowly.
- Data has been aggregated/assessed as anonymized.
- An audit record is mandated for retention over a defined term.

Never "delete everything" or "keep everything" by default. Record the **disposition** per data category/asset and the authorizing role.

## 4. Source data and copies: building the deletion graph

### 4.1. Data lineage for a learner

```mermaid
flowchart LR
    API["Learning app"]
    DB[("Primary PostgreSQL")]
    OBJ[("Document object store")]
    EVT["Outbox / event bus"]
    WH[("Analytics warehouse")]
    SEARCH[("Search / RAG index")]
    CACHE[("Redis / CDN preview")]
    LOG[("Audit, app logs, APM")]
    BAK[("Snapshots / DR")]
    VENDOR["Email / vendor / partner"]
    API --> DB
    API --> OBJ
    DB --> EVT --> WH
    EVT --> SEARCH
    API --> CACHE
    API --> LOG
    DB --> BAK
    OBJ --> BAK
    API --> VENDOR
```

The diagram is illustrative; actual relationships depend on architecture. A system may also include mobile caches, workstation downloads, BI extracts, local notebooks, third-party webhooks, backups, or preview files.

### 4.2. Inventory by data asset, not just database names

| Metadata field | Used to |
| --- | --- |
| `asset_ref` | Identify source or derivative |
| `source_ref` / `lineage_ref` | Trace provenance |
| `tenant_ref` / `subject_ref` | Controlled execution scope |
| `data_category`, `classification` | Select policy and verification level |
| `processing_purpose_ref` | Delete on purpose expiry, exceptions |
| `store_ref` / `region_ref` | Responsible store/location |
| `object_version_ref` | Handle object versions |
| `retention_policy_ref` | Applicable keep/delete schedule |
| `hold_ref` | Check valid deletion restrictions |
| `deletion_capability` | Delete API, batch purge, TTL, key revocation, etc. |
| `owner_ref` | Who confirms implementation |
| `verification_method` | Query, probe, evidence, restore check |
| `last_observed_at` | Inventory freshness |

Do not put raw emails or document numbers into inventory dashboards unnecessarily; references and metadata still need access controls and retention.

### 4.3. Derivatives and format conversions

A verification PDF can generate:

- JPEG/PNG thumbnails.
- OCR text.
- Search snippets.
- Vector embeddings and chunks.
- ZIP exports.
- Email attachments.
- Browser/mobile downloads.

**Deleting the source file does not automatically delete derivatives.** Lineage must capture at least organization-controlled hops and identifiable external transfers.

### 4.4. Deleting aggregated data

A public report containing only `completed_count` per course/term might no longer link to individuals under an appropriate assessment, yet:

- Actual de-identification level and threat model must be reviewed.
- Small cohorts or overlapping reports can leak membership.
- Counts must not be arbitrarily altered if accurate reporting obligations still stand.
- Reports may need updates if sources are corrected or records become invalid under business rules.

Do not assume every aggregate must be deleted per subject or that every aggregate is permanently anonymous.

### 4.5. Copies outside direct control

A partner that downloaded a file may keep a copy on its own devices. The organization may have contracts, confirmation requests, access restrictions, or cooperation obligations, but **no simple technical mechanism proves every external copy was destroyed**. Explicitly record `EXTERNAL_CONFIRMATION_PENDING` or verification limitations.

## 5. Deletion forms and verification implications

### 5.1. Logical/soft delete

```sql
UPDATE learner_profile
SET deleted_at = NOW(),
    processing_state = 'DELETION_PENDING'
WHERE tenant_id = :verified_tenant_id
  AND learner_ref = :verified_learner_ref
  AND deleted_at IS NULL;
```

This can serve immediate stoppage of use, while bytes still remain in the DB. Read models, caches, and event consumers must respect the state; never record `PHYSICALLY_DELETED` just because the update succeeded.

### 5.2. Hard delete

```sql
DELETE FROM learner_profile
WHERE tenant_id = :verified_tenant_id
  AND learner_ref = :verified_learner_ref;
```

This illustrative command **must not be run on production** solely from this lesson. In an MVCC database like PostgreSQL, deleting a row makes it invisible to transactional queries, yet tuples and bytes may remain temporarily in pages/WAL, replicas, storage snapshots, or backups. **SQL DELETE is not physical secure erase.**

### 5.3. Purge and lifecycle expiry

`PURGE` typically denotes controlled removal from a store, potentially covering multiple versions/derivatives. A TTL scheduler deleting expired records is an **execution mechanism**, still requiring:

- Deadline/retention rules.
- Liveness/queue execution.
- Handling backlogs and errors.
- Verifying data is no longer accessible/retained beyond scope.
- Outcome evidence.

An `expires_at` clock elapsing alone does not prove the garbage collector or object lifecycle acted.

### 5.4. Secure erase and media sanitization

When data destruction on storage media is required, verified sanitization methods matching media type and risk may be needed. On SSD/flash, overwriting a file may miss physical blocks due to wear leveling/snapshots. Processes must follow device, OS, storage provider, and applicable sanitization standards rather than assuming a file delete removes every bit.

### 5.5. Cryptographic erasure

**Cryptographic erasure (crypto-erasure)** aims to render encrypted data undecryptable by destroying appropriate keys under verified assumptions. It is strongly meaningful only when:

1. Data was properly encrypted with the appropriate key.
2. No plaintext copies sit outside the key's protection scope.
3. No key copies can be recovered from vaults, backups, or caches.
4. Key scope is not overly broad such that key destruction breaks needed records.
5. Key destruction and actual decryption unavailability were tested via safe methods.

**Deleting a key ID in metadata does not prove key material was destroyed.** Crypto-erasure is typically a technical option for certain stores/backups; it does not by itself prove end-to-end data lifecycle deletion.

### 5.6. Token/link revocation does not replace purge

Revoking/expiring a signed URL reduces future reads per provider semantics, yet the origin object, CDN caches, and downloaded copies may survive. Distinguish `ACCESS_REVOKED` from `CONTENT_PURGED` and `OUTSIDE_COPIES_UNKNOWN`.

### 5.7. De-identification or anonymization does not automatically mean deletion

Masking/removing identifiers reduces dataset usage risk, yet:

- Re-identification via quasi-identifiers may remain possible.
- Original sources may persist.
- Mapping/token vaults may persist.
- Data may already be processed for other purposes.

Record `ANONYMIZED_FOR_SCOPE` only after a substantiated assessment, never assuming it satisfies every deletion obligation by default.

## 6. Retention, holds, and cases that cannot be deleted immediately

### 6.1. "Delete immediately" is not the answer to every request

A grade/certificate record may require retention under recordkeeping duties; a security event may sit under an active investigation/preservation hold; marketing data without remaining purpose may require earlier deletion. Evaluate:

- Collection/processing purpose and when it ends.
- Approved retention policy.
- Deletion rights/requests under applicable law/contracts.
- Preservation duties or disputes/audits.
- Data sensitivity and need for minimal evidentiary retention.

**Never hardcode universal statutory day counts** in the system; owners/legal/privacy must determine them under concrete regulations and agreements.

### 6.2. Holds are scoped exceptions

```yaml
deletion_hold:
  hold_ref: HOLD-TEST-026
  asset_scope_ref: assessment-records-in-scope
  purpose_ref: approved-record-preservation
  authority_ref: designated-data-owner
  effective_at: "2026-11-30T00:00:00Z"
  review_due_at: "2026-12-15T00:00:00Z"
  status: ACTIVE
  handling:
    restrict_nonessential_processing: true
    prohibit_public_release: true
    allow_deletion_after_review_only: true
```

The YAML example is not a legal instrument. Authority to place/release holds must be segregated and audited; never use indefinite "holds" to keep all PII without grounds or an owner.

### 6.3. Retain vs. restrict vs. delete

One request may produce:

| Data scope | Decision | State requiring verification |
| --- | --- | --- |
| Marketing preferences | Delete/stop processing | No continued campaigns, copies handled per policy |
| Account profile without purpose | Purge | Source and managed copies processed |
| Assessment records with retention grounds | Retain + restrict | Not used for other purposes; hold/expiry has owner |
| Security audit events requiring preservation | Retain minimal | Minimal payload, access, and expiry review |
| Evaluated anonymous aggregates | May retain per policy | No remaining identifiers/out-of-scope linkability |
| External exports | Request/contractual disposition | Confirmation and verification limitations |

A single ticket can have **branching outcomes** rather than one `deleted=true` Boolean.

### 6.4. Per-copy deletion must respect separate retention

Logs/audits, backups, and legal records can have distinct retention periods. State clearly which categories are:

- Purged.
- Access-restricted awaiting retention expiry.
- Under a valid active hold.
- Submitted to a vendor for processing.
- Unobservable.

### 6.5. Do not turn exceptions into broad access paths

A record kept under a legal hold must not continue being used for marketing or unauthorized analytics. Enforce purpose-based restrictions, least privilege, reviews, and audits—never let "retained" mean "available to everyone."

### 6.6. Deletion requests require authority verification

Never allow anonymous callers to delete another person's records merely by knowing an `email` or `learner_ref`. When supporting data subject requests, verify identity/representation authority per policy while **avoiding collection of excess unnecessary documents**.

## 7. Correctness: consistency, races, and recovery

### 7.1. Distributed deletion is a workflow, not one command

```mermaid
sequenceDiagram
    participant U as Authorized requester
    participant P as Deletion policy
    participant O as Orchestrator/outbox
    participant D as Primary DB
    participant S as Object/search/analytics stores
    participant V as Verifier
    U->>P: Request deletion (scope)
    P->>P: Resolve purpose/hold/authority
    P-->>O: Approved per-asset plan
    O->>D: Restrict/purge source
    D-->>O: DB stage result
    O->>S: Dispatch tombstone/delete for copies
    S-->>O: Per-store ack
    O->>V: Verify source/copies/paths
    V-->>O: Verified/partial/unknown + evidence
    O-->>U: Scoped status, exceptions and next actions
```

Systems rarely share a single ACID transaction spanning DB, Kafka, caches, cloud storage, and vendors. Design for state machines/reconciliation and accept `PARTIAL` states rather than returning "all done" prematurely.

### 7.2. Eventual consistency

Immediately after delete, a replica/index/cache may still hold data for a bounded window. Verification must state:

- Policy-defined deadline/SLA.
- Which replicas/read paths must be probed.
- Retry and backoff mechanisms.
- Final check timing.
- Criteria to mark verified.
- Handling when the deadline is exceeded.

Do not treat a single premature probe returning stale data as permanent deletion failure; equally, never endlessly excuse stale reads as "eventual consistency" without a time bound and owner.

### 7.3. Concurrent deletes and writes

Example:

1. Consumer A receives a tombstone deleting user L-101.
2. A delayed `ProfileUpdated(L-101)` event arrives afterward.
3. Consumer B upserts the profile and **recreates the deleted record**.

Defenses include:

- Deletion epochs/generations/tombstones with sufficient retention.
- Event versioning and monotonic ordering rules.
- Checking active purpose/authorization before upsert.
- Avoiding blind `last-write-wins` that resurrects data.
- Reconciliation and negative tests for out-of-order events.

**Tombstones cannot always be kept forever**; define valid retention and anti-resurrection safeguards when tombstones expire.

### 7.4. Backup restores can resurrect old data

Restoring a database from a prior-day snapshot can bring back records purged since then. Restore procedures must:

1. Keep the restored environment isolated/not yet serving.
2. Restore data within authorized scope.
3. Replay/reconcile the active deletion ledger/tombstones.
4. Apply current retention/hold policies and access restrictions.
5. Verify deleted subjects/assets did not resurrect.
6. Only then enable serving endpoints.

Never restore an old snapshot to a public staging environment hoping batch deletion will catch up later.

### 7.5. Idempotent orchestration

A delete event may be delivered multiple times due to retries. Handlers must have **idempotent or equivalent semantics**: re-execution does not cause fatal errors, purge the wrong tenant, or re-publish data. `already absent` can be valid when exact object/scope is confirmed, while distinguishing:

- Data never existed.
- Deleted previously.
- Unreadable due to permission error.
- Wrong region or wrong object key.

Do not treat every `404` as "deleted successfully" without verifying key/tenant/route.

### 7.6. Partial failure is a normal state that must be managed

If the primary DB was purged while the data warehouse task timed out, the case must not report completed. It can be `PRIMARY_VERIFIED, WAREHOUSE_PENDING` with an owner, next attempt, and deadline. If a vendor cannot verify, record `EXTERNAL_UNKNOWN` rather than "deleted as requested."

## 8. Deletion verification evidence

### 8.1. Evidence stronger than one log line

A verification run may combine:

| Evidence type | Example | Limitation |
| --- | --- | --- |
| Command acknowledgment | DB/provider returns success | Does not cover copies/versions |
| Query postcondition | Scoped query returns no records | Query might target wrong tenant/table/replica |
| Object version enumeration | No target versions remain per provider | Pagination/permissions/version semantics |
| Access probe | Authorized/anonymous read path returns no data | Does not prove raw bytes purged |
| Cache/index query | Search/preview returns no snippets | Does not guarantee every edge/cache/query variant |
| Event consumer receipt | Handler committed outcome | Handler could have logic bugs or missed assets |
| Restore rehearsal | Snapshot restore cleanly applies deletion ledger | Does not prove all physical backups erased |
| Vendor confirmation | Inspected status/certificate/attestation | Depends on scope, evidence quality, and agreement |
| Media/key sanitization evidence | KMS/device/provider reports | Assumptions/key copies must be verified |

### 8.2. Four conditions for sufficient evidence

1. **Target:** Correct subject/asset, tenant, object version, store, and scoped data?
2. **Action:** Which action ran (purge/revoke/cryptographic erase/restrict)?
3. **Observation:** Which postcondition was checked by which method?
4. **Limitations:** Which copies/routes/backups/providers remain unobservable?

If any element is missing, do not write `VERIFIED_ALL`.

### 8.3. Evidence must not contain the data slated for deletion

A sound audit event records opaque refs, policy, actor/authority, store/capability, outcome, timestamps, and verification refs. Never copy full emails, document scans, grades, signed URLs, or raw payloads into tickets to "prove deletion," as doing so creates a new copy.

### 8.4. Repeatable and time-bounded verification

A verified outcome today does not rule out tomorrow's resurrection from restore/replay. For high-risk flows:

- Check immediately after deletion.
- Check after the propagation window.
- Check periodically or event-driven upon restore/reindex.
- Retain the deletion ledger/tombstones only as needed and permitted.

**Deletion verification is not merely a point-in-time snapshot; it also ensures non-reappearance across the controlled lifecycle.**

## 9. Verification in relational databases and PostgreSQL

### 9.1. Data scope often extends beyond one table

A user account may appear in:

- `learner_profile`, `course_enrollment`, `assessment_result`.
- `support_ticket`, `audit_event`, `notification_preference`.
- JSONB payloads, free-text notes, or file refs.
- Materialized views and summary/read models.
- Partition tables, replicas, WAL, logical replication.
- CDC connectors, data warehouse, backups, and snapshot clones.

Never run `DELETE FROM learner_profile` and conclude all user-related data is gone. **Schema/inventory and purpose policy** govern coverage.

### 9.2. Verifying postconditions with scoped queries

```sql
-- Illustrative query; hypothetical table/column names.
-- Execute using an approved read-only verification principal.
SELECT COUNT(*) AS remaining_profiles
FROM learner_profile
WHERE tenant_id = :verified_tenant_id
  AND learner_ref = :verified_learner_ref;
```

If count equals 0, that is evidence **no matching rows remain in the queried table and snapshot/connection**. You must also check other tables/data products, transaction visibility, read replicas, and access paths. Do not log raw `learner_ref` widely in audits.

### 9.3. Verifying transaction commit

A transaction that reports execute success yet rolls back does not delete records. Verification should run **after confirmed commit**, on a fresh connection/snapshot and appropriate read route. For lagging replicas, verify replication caught up or retry within a deadline.

### 9.4. Cascades and foreign keys

`ON DELETE CASCADE` can delete related records yet also delete more than business policy intends; `ON DELETE RESTRICT` can block operations. In design:

- Map between purposes and referential relationships.
- Verify expected record counts/relationships.
- Do not rely on blind cascades for legally retained records.
- Use deletion plans by data category.
- Check downstream materialized/denormalized copies.

Never assume cascading covers object storage or brokers; they sit outside the SQL transaction.

### 9.5. MVCC, WAL, and physical erasure

Because PostgreSQL uses MVCC, a row removed from the logical snapshot does not mean its bytes were overwritten immediately. Areas to account for:

- Dead tuples in heap/indexes.
- Write-ahead logs.
- Replication slots and standby servers.
- Base backups and PITR archives.
- Snapshots at storage/hypervisor layers.
- Extracts/materialized views.

Vacuum, checkpoints, and WAL retention manage storage health, **not per-record secure erase guarantees**. Physical byte destruction may require dedicated storage, key management, and device lifecycle strategies.

### 9.6. Read replicas and multiple clusters

`COUNT(*)=0` on primary does not prove replicas or disaster recovery received the change. Verification contracts should list:

```yaml
db_verification_scope:
  cluster_ref: grades-primary-prod
  tenant_ref: approved-scope-ref
  checks:
    - primary_committed_postcondition
    - read_replica_convergence
    - cdc_consumer_reconciliation
    - materialized_view_invalidation
  declared_out_of_scope:
    - immutable_backup_bytes_before_expiry
  backup_restore_policy_ref: deletion-replay-required
```

This YAML is illustrative, not a PostgreSQL schema. `Declared out of scope` requires an owner, handling rules, and risk assessment—never use it to silently ignore active copies.

### 9.7. Deleting fields in JSONB and free-form data

A `payload JSONB` column may hold emails or IDs under multiple keys or even free-text strings. If policy requires deleting a field, identify key paths/data contracts and scan legitimately. Run targeted queries in restricted environments; avoid overly broad pattern scans that hurt performance or log raw matches.

### 9.8. A DB row count of 0 does not guarantee the right subject was checked

A query using the wrong tenant can return 0 even when target data remains. Ensure:

- Identity mapping comes from trusted sources.
- Correct tenant/subject scope.
- Correct store/cluster/environment.
- Correct deleted data category.
- Sufficient verifier permissions to observe the scope.

If Row-Level Security filters rows away from the verifier, returning 0 means **invisible**, not **non-existent**. Design verification principals with valid coverage and never let an under-privileged verifier stamp `VERIFIED`.

## 10. Object storage, files, and multiple versions

### 10.1. Object versioning changes what "delete" means

In versioned object stores, deleting by key may insert a delete marker or hide the current version from standard URLs while older versions endure. A verification plan must inspect:

- Bucket/container/project.
- Object key **and version ID** where applicable.
- Delete markers and non-current versions.
- Replicas/cross-region replication.
- Legal/object locks, retention controls.
- Access points and alternate URLs.
- Thumbnail/OCR/converted copies.
- Backups/export bundles.

**HEAD/GET returning 404 for the current key does not prove all versions were purged.** Depending on provider/versioning and policy, enumerate and handle versions via appropriate capabilities.

### 10.2. Do not guess from status codes

`403 Forbidden` can indicate permission denied; some providers return 403 instead of 404 to avoid leaking object existence. Likewise, `404 Not Found` may reflect a wrong key, wrong region, or wrong route. Verification requires:

- Exact object identity and API semantics.
- A principal with appropriate observation permissions.
- Exact version/region/container.
- Complete pagination and continuation tokens.
- Never mistaking auth/timeout errors for absence.

`INCONCLUSIVE` is a valid outcome when full observation fails.

### 10.3. Object deletion manifest

```yaml
object_deletion_manifest:
  deletion_case_ref: DEL-TEST-2026-041
  dataset_ref: verification-documents
  tenant_scope_ref: verified-tenant
  subject_scope_ref: opaque-subject
  objects:
    - asset_ref: verification-original-ref
      store_ref: restricted-document-store
      version_refs:
        - v-current
        - v-older
      required_postconditions:
        - inaccessible_by_approved_read_paths
        - targeted_versions_absent_or_valid_hold
        - replicas_reconciled
    - asset_ref: verification-thumbnail-ref
      store_ref: restricted-previews
      required_postconditions:
        - preview_absent
  manifest_state: EXECUTION_PENDING
```

Omit full signed URLs, raw object bytes, or document IDs from the manifest. Version refs are placeholders; real implementations bind to source/catalog records and permissions.

### 10.4. File systems and snapshots

Deleting a file via server OS APIs can leave:

- Removed directory entry with open file handles still active.
- Copies in trash/recycle bin.
- Data in snapshots or backups.
- Temporary copies in app/workspace or download folders.
- Contents in RAM/pagefiles/core dumps.

Verification strength must align with the threat model and file/media type. If media sanitization is needed, use methods evaluated for the device/provider rather than treating `rm` or `Delete-Item` as proof of secure physical erasure.

### 10.5. Object locks and retention

An object may be under legitimate immutability/object lock. Deletion jobs must:

1. Detect this state.
2. Verify hold/retention authority.
3. Never bypass compliance controls using off-process admin privileges.
4. Set `DEFERRED_UNTIL_RETENTION` or `HOLD_ACTIVE`.
5. Restrict access/processing purposes where needed.
6. Schedule re-evaluation and collect evidence post-expiry.

"Cannot delete" must never be silently ignored; nor should retention be lowered just to close a ticket.

### 10.6. Cryptographic erasure and key scope

If backups are encrypted under one cohort-wide shared key, destroying the key to erase one learner would destroy thousands of others' records. Key granularity and lifecycles must be designed upfront. Under envelope encryption, inspect data keys/wrapped keys, plaintext copies, replicas, and key backups; deleting one KMS alias is insufficient.

## 11. Caches, CDNs, browsers, and shared links

### 11.1. Caches can serve origin-deleted data

Cache layers include:

- Application in-memory caches.
- Redis/Memcached or distributed caches.
- API gateway/proxy caches.
- CDN edge/preview/image conversions.
- Browser HTTP caches/service workers.
- Mobile offline caches.
- BI query caches.

An origin request returning 404 while the CDN still serves a cached copy means **deletion verification is incomplete on that download path**.

### 11.2. Designing cache invalidation

When deleting a source:

1. Identify cache keys by subject/asset/version/tenant.
2. Invalidate/expire keys across controlled layers.
3. Prevent cache repopulation from stale events/replicas.
4. Probe reads with appropriate audiences and key variants.
5. For CDNs, check purge/invalidation status and edge coverage.
6. Track remaining TTL/propagation windows.

Never assume deleting a primary Redis key clears local in-process caches across every service instance.

### 11.3. CDN purges do not recall downloaded copies

A CDN may confirm purge completion, yet browser/offline downloads, external mirrors, and recipient devices sit outside direct control. Accurate wording: **checked cache/edge paths no longer serve the content**—not "the Internet has forgotten the data."

### 11.4. Signed URLs, link tokens, and TTL

Revoking/expiring a signed URL reduces readability per provider semantics. If the object persists, another link or role can still read it. Hence:

- Resource access revocation/deletion is one postcondition.
- Data byte/version purge is a distinct postcondition.
- External offline copies form another scope.

Bearer-token links must never be placed into verification logs.

### 11.5. Browser storage and mobile clients

If the app uses IndexedDB/`localStorage`/offline sync or service worker caches, data may persist on devices. The app can send a local profile/cache wipe instruction upon logout/deletion, yet **cannot verify all offline devices received the instruction**. Establish device sync semantics, revocation, and clear disclosure of client-side deletion limits.

### 11.6. Post-delete access state

```text
Primary DB postcondition: PASS
Object current key: INACCESSIBLE
Old object version: PENDING
CDN purge: ACCEPTED_NOT_VERIFIED
Mobile offline copy: OUTSIDE_DIRECT_CONTROL

Overall: PARTIAL_VERIFICATION
```

This simulated status highlights why every path needs its own verdict.

## 12. Search indexes, analytics warehouses, and RAG

### 12.1. Data can exist in derived forms

A learner record may be decomposed into:

- Search documents with text and metadata.
- OCR chunks in a vector store.
- Embeddings derived from support notes.
- Data warehouse tables/partitions.
- BI extracts or dashboard caches.
- Feature stores and model checkpoints.
- Report CSV/PDFs and published files.

Deleting an OLTP DB row does not imply these copies vanished.

### 12.2. Search index tombstones and query verification

An index engine may process delete requests asynchronously. Verify:

- Index/document IDs resolved from lineage.
- Consumer processed the delete event.
- Index refresh/replica semantics.
- Search queries do not return documents/snippets in scope.
- Old index backups, aliases, snapshots, and reindex pipelines.

Do not search only by name or email post-delete; documents may remain under another pseudonym/metadata key. Use internal asset refs inside protected verifiers.

### 12.3. Vector indexes and embeddings

Embeddings can carry linkable or inferable information from the source. If policy requires deleting a support ticket's contents:

- Delete associated chunks/vector entries.
- Verify accurately traced vector IDs.
- Delete text caches, retrieval snippets, and prompt/context logs per scope.
- Block pipelines from re-ingesting deleted sources/backups.
- Assess downstream model artifacts according to capability and obligations.

Never assume deleting original text from a bucket removes vector embeddings or weights previously trained on it.

### 12.4. Data warehouses and incremental ETL

Warehouses may store:

- Re-identifiable aggregates.
- Historical partitions.
- Snapshot tables.
- CDC-based copies.
- Materialized views.
- Time-travel/retention history.

Deletion jobs must reconcile scope and policy with the warehouse operator; if data was genuinely anonymized and remains validly retained, document that decision separately. Never run `DELETE WHERE user_id = ...` on an already-aggregated table lacking user IDs and assume it was handled.

### 12.5. Model weights and "unlearning"

Once data participates in training, "removing its contribution" from a model is not like deleting a row. Depending on the model and regulations, this may involve:

- Assessing impact and extraction/membership inference risk.
- Verified data unlearning techniques for the use case.
- Retraining from a data-excluded corpus.
- Restricting/retiring the model artifact.
- Addressing checkpoints, training logs, and eval datasets.
- Documenting verification limits.

**Never claim an `unlearned=true` flag proves a model completely forgot individual records** without appropriate evidence and acceptance criteria.

### 12.6. Public reports and aggregates

Published tables assessed under anonymization may no longer attach to individuals, yet still require assessment for:

- Small-group inference risks.
- Cross-period disclosures.
- Business correctness after source corrections/deletions.
- Ongoing validity of publishing purpose and authority.

Never automatically wipe all statistics on one learner's deletion request, nor assume all statistics are automatically anonymous.

## 13. Events, message queues, CDC, and outbox

### 13.1. Published events may sit in multiple queues

Example flow:

```mermaid
flowchart LR
    DB[("Primary DB")]
    OUT[("Outbox")]
    TOPIC["Kafka topic / event stream"]
    DW["Warehouse consumer"]
    IDX["Index consumer"]
    MAIL["Notification consumer"]
    DLQ[("Dead-letter queue")]
    DB --> OUT --> TOPIC
    TOPIC --> DW
    TOPIC --> IDX
    TOPIC --> MAIL
    TOPIC -.-> DLQ
```

If the outbox committed the delete event while the index consumer is failing, producer acknowledgment does not prove index deletion. Verification needs **per-consumer outcomes**, not merely `eventPublished=true`.

### 13.2. Minimal event payload

```json
{
  "eventType": "DataDeletionRequested",
  "deletionCaseRef": "DEL-TEST-2026-041",
  "tenantRef": "tenant-opaque",
  "subjectRef": "subject-opaque",
  "assetCategory": "LEARNER_CONTACT",
  "deletionEpoch": 42,
  "policyRef": "deletion-policy-v3",
  "requestedAt": "2026-11-30T08:00:00Z"
}
```

All refs/values are illustrative. Never embed full profiles, emails, grades, tokens, PDFs, or "record before delete" inside deletion events. Refs still require IAM/retention protection.

### 13.3. Idempotency and ordering

In at-least-once systems:

- The same event can arrive multiple times.
- Events from different producers can arrive out of order.
- Consumers can succeed yet fail to commit acknowledgments.
- DLQs can retain payloads past retention if unmanaged.

Solutions include deterministic `deletionCaseRef + assetRef + epoch`, monotonic version checks, and idempotent handlers. When an old `ProfileCreated` event arrives after `DataDeleted`, the system must not re-upsert data if epoch/authorization forbids it.

### 13.4. Do not misuse tombstone lifecycles

Kafka log-compaction tombstones and an application deletion ledger are distinct concepts:

- Kafka tombstones follow broker-specific retention semantics.
- A deletion ledger stores business states, scope, and evidence.
- An offline consumer may miss events if disconnected too long.
- A source snapshot re-import may re-emit stale records.

Reconciliation during restores/new consumer bootstraps and proper tombstone retention management are required.

### 13.5. DLQs and retry payloads

A DLQ may hold old raw messages containing PII. If a learner is purged from the DB yet the DLQ is replayed days later, payloads can re-inject the data. You must:

1. Inventory DLQ/retry stores.
2. Keep raw payloads out of deletion events.
3. Apply TTLs and policies to old events.
4. Block replay when a tombstone/deletion epoch already exists.
5. Check restored queues and archived topics.

### 13.6. Verifying receipt vs. postcondition

`ConsumerProcessedDeletion` is only a signal. Stronger evidence is **the consumer checking its own store for absence within scope**, with event/correlation IDs and a verification method. Warehouses/search typically require a probe step after refresh/commit.

## 14. Logs, audit evidence, and evidentiary retention rights

### 14.1. Deletion can conflict with audit integrity

An audit system may need to keep **who requested deletion, under which policy, action, and outcome** for accountability. However, audits do not need full copies of emails or documents targeted for deletion. Distinguish:

- **Event metadata:** opaque refs, timestamps, policies, outcomes.
- **Raw payloads:** PII/documents/tokens, retained only with clear purpose and authority.
- **Protected incident evidence:** scoped items under hold/review.
- **Operational logs:** short retention and minimized raw fields.

### 14.2. Safe audit event

```json
{
  "eventType": "deletion_verification_completed",
  "deletionCaseRef": "DEL-TEST-2026-041",
  "tenantScopeRef": "TENANT-OPAQUE",
  "assetScopeRef": "LEARNER-CONTACT-CATEGORY",
  "policyRef": "deletion-policy-v3",
  "verificationPlanRef": "VER-PLAN-v2",
  "verifiedStages": [
    "PRIMARY_DB",
    "SEARCH_INDEX",
    "ACTIVE_CACHE"
  ],
  "unresolvedStages": [
    "THIRD_PARTY_CONFIRMATION"
  ],
  "overallState": "PARTIAL_VERIFICATION",
  "verifiedAt": "2026-11-30T09:00:00Z"
}
```

This event is illustrative only. Never report `COMPLETED` when mandatory unresolved stages remain.

### 14.3. Immutable audits and personal data

"Immutable audit logs" do not grant blanket license to log PII forever. Design for data minimization at event creation, access controls, encryption, policy-bound retention, and holds. On deletion requests, assess which raw fields leaked into logs, remediation feasibility, and technical limits rather than assuming every log supports instant single-event purging.

### 14.4. Avoiding self-inflicted PII duplication loops

A verifier might scan records and save "post-delete" screenshots or dump matched values into CI logs as proof, creating fresh copies needing deletion. Use **Booleans/counts/postconditions and encrypted protected evidence refs** with minimal scope.

### 14.5. Tamper-evident evidence must stay proportionate

Evidence may need integrity protection (append-only logs, signed statuses, hash chains, or equivalent) so operators cannot alter results later. Yet a hash/reference of a sensitive asset is not automatically anonymous; access and retention controls still apply.

## 15. Backups, disaster recovery, and defining recoverability

### 15.1. Why are backups difficult to delete per subject?

Backups are often large snapshots or immutable objects governed by policy. Deleting one record inside a snapshot may be infeasible without rewriting the entire snapshot, creating integrity/restore risks. Controls include:

- Restricting backup access, partitioning, and encryption.
- Verifiable lifecycle expiry.
- Restore-time deletion ledger reconciliation.
- Per-scope keys/crypto-erasure where architecture permits.
- Never using backups for ongoing business processing outside purpose.

Do not promise instant removal from every physical backup if the architecture does not support it; make authorized decisions and communicate processing schedules truthfully.

### 15.2. Restore-time reconciliation

```mermaid
flowchart TD
    B["Restore approved backup into isolated environment"]
    C["Load authoritative deletion ledger + holds"]
    D["Reapply post-backup deletion/tombstones"]
    E["Reconcile active source and derivatives"]
    F["Verify deleted subjects are absent or restricted"]
    G{"All required checks passed?"}
    H["Open serving with controlled cutover"]
    I["Keep isolated, investigate and retry"]
    B --> C --> D --> E --> F --> G
    G -->|"Yes"| H
    G -->|"No / unknown"| I
```

Real-world scenarios also involve backing up the deletion ledger itself, clocks/epochs, key recovery, legal holds, and data contracts. Never let an outdated backup of the ledger wipe out deletion decisions approved after that backup's timestamp.

### 15.3. Restore testing with synthetic data

1. Create a synthetic subject `SYNTH-L-101` in a test environment.
2. Create a snapshot prior to deletion.
3. Execute the delete event/ledger update.
4. Restore the snapshot in an isolated zone.
5. Replay the deletion ledger.
6. Verify active records and routes no longer return the synthetic subject.
7. Verify unrelated records remain intact.
8. Record evidence of test scope and limits.

Never run such tests using unauthorized production data; never expose restored snapshots publicly.

### 15.4. Backup expiry does not mean instant physical destruction

Providers process deletions via schedules, replication, and media lifecycles. Assess provider **commitments/SLAs/evidence**, rather than inferring from `expired=true` that disk blocks were overwritten instantly.

### 15.5. Backup crypto-erasure

If designed with per-dataset/per-tenant keys, key destruction offers strong readability reduction without rewriting snapshots. However, verify **no key or plaintext copies survive**, proper key scoping, and retention conditions. Never treat it as a universal answer for every retention/hold situation.

### 15.6. Backups must never act as shadow sources

Teams must not extract old records from backups for analytics/marketing after active data was deleted per policy. Backups serve a narrow purpose: resilience/recovery; all restores require access and reconciliation guardrails.

## 16. External vendors, partners, and handed-off data

### 16.1. Recipients maintain independent lifecycles

A platform may share data with:

- Email/SMS providers.
- CRM/helpdesk SaaS.
- Identity verification vendors.
- Analytics/monitoring providers.
- Payment/invoicing providers per purpose.
- Training/accreditation partners.
- Cloud storage and backup vendors.
- Portal users who downloaded files.

No internal application `DELETE /account` endpoint automatically erases these copies without proper integration, contracts, and processing duties.

### 16.2. Data processors vs. independent processing

Deletion responsibilities and assurance tiers depend on the recipient's **legal role, contract, and actual processing purpose**. Do not assume all vendors respond uniformly to one delete command. Identify:

1. Which data was transferred.
2. Reconcilable subjects and scopes.
3. Vendor purpose and term.
4. Deletion APIs or request channels.
5. Contents of acknowledgments.
6. SLAs/verification options and escalation.
7. Backups and onward transfers per agreement.

### 16.3. Vendor deletion confirmation

```yaml
external_deletion_confirmation:
  case_ref: DEL-TEST-2026-041
  processor_ref: approved-notification-vendor
  exported_dataset_ref: notification-contact-export
  requested_subject_scope_ref: opaque-subject
  requested_action: DELETE_OR_RESTRICT_PER_AGREEMENT
  request_submitted_at: "2026-11-30T09:00:00Z"
  provider_ticket_ref: VENDOR-CASE-TEST-017
  acknowledgement_state: ACCEPTED
  verification_state: AWAITING_SCOPE_CONFIRMATION
  stated_limitations:
    - backup_retention_subject_to_contract
  owner_ref: vendor-data-governance-owner
```

Do not stamp `VERIFIED_VENDOR_DELETION` when a provider only acknowledges receiving an email. An attestation requires reviewing **scope, content, authorized signatory, date, and limitations**, never equating a ticket ID with absolute proof.

### 16.4. Downstream transfers

If a vendor passed data to subprocessors, review contractual data flows and onward processing request mechanisms. Do not send data to another vendor just to "scan whether it was deleted," as that constitutes a new transfer requiring authority.

### 16.5. Copies downloaded outside control boundaries

For independent partners or end users who downloaded copies, there is no universal technical switch forcing arbitrary devices to wipe data. Actions include:

- Revoking links and permissions for future access.
- Requesting/confirming contractual handling where appropriate.
- Reviewing logs and known distributions.
- Recording residual copies/assumptions.
- Protecting sources and preventing further sharing within control.

Never report "100% all external copies deleted" without grounds.

## 17. State machine: from request to verified completion

### 17.1. Never use a single Boolean

One `deleted=true` flag cannot express:

- Approved yet not executed.
- One system succeeded, another failed.
- Active valid legal hold.
- Backups awaiting expiry.
- Vendor awaiting confirmation.
- Unknown verification state.

A **per-store/asset workflow** and an **overall state** computed from explicit criteria are required.

### 17.2. Proposed state machine

```mermaid
flowchart TD
    R["REQUEST_RECEIVED"]
    S["SCOPE_RESOLVING"]
    P["POLICY_REVIEW"]
    A["AUTHORIZED"]
    H["ON_HOLD / RESTRICTED"]
    D["DELETE_IN_PROGRESS"]
    V["VERIFICATION_IN_PROGRESS"]
    C["VERIFIED_WITHIN_SCOPE"]
    PART["PARTIAL / RETRY / ESCALATE"]
    DENY["DENIED_WITH_REASON"]
    R --> S --> P
    P -->|"Approved"| A --> D --> V
    P -->|"Retention/hold"| H
    P -->|"Unauthorized"| DENY
    V -->|"All required postconditions pass"| C
    V -->|"Unresolved"| PART --> D
    H -->|"Hold ends and re-evaluated"| P
```

This is a conceptual state machine. Under mixed dispositions (deleting some categories while validly retaining others), the case may hold `VERIFIED_FOR_APPROVED_DELETION_SCOPE_WITH_EXCEPTIONS`, where exceptions are **approved, owned, and have expiry/review**, preserving transparency.

### 17.3. Per-target state

```text
deletionCaseRef: DEL-TEST-2026-041

primary-db:
  action: PURGE
  state: VERIFIED

object-original:
  action: DELETE_ALL_TARGETED_VERSIONS
  state: VERIFIED

search-index:
  action: DELETE_DERIVED_DOCUMENTS
  state: RECHECK_AFTER_REFRESH

warehouse:
  action: PURGE_OR_RECONCILE
  state: RETRY_PENDING

immutable-backup:
  action: RETAIN_RESTRICTED_UNTIL_EXPIRY
  state: APPROVED_EXCEPTION_RESTORE_RECONCILIATION_REQUIRED

external-vendor:
  action: REQUEST_DELETION
  state: CONFIRMATION_PENDING
```

Never roll everything up to "COMPLETED" while mandatory targets remain pending, unless an approved policy defines partial disposition and explicitly scopes the conclusion to a subset.

### 17.4. Monotonic state and stale acknowledgments

Once a newer deletion case epoch exists, an old ack must not overwrite newer states. State transitions require:

- Version/epoch.
- Valid transitions.
- Actor authority.
- Idempotency.
- Timestamps.
- Immutable evidence links.

A retry after timeout must never mistakenly delete newer validly collected data under a different scope; examine data purpose/generation and active policy.

### 17.5. Case closure criteria

A case may close when:

1. Request and identity/scope are verified.
2. Dispositions of all required targets are explicit.
3. Mandatory deletes executed and postconditions passed.
4. Retention exceptions carry authority and review deadlines.
5. Unverified vendor/copies accurately document limitations.
6. Restore/anti-resurrection controls were checked per scope.
7. Evidence is auditable and privacy-safe.
8. Authorized owner accepts residual conditions/communicates truthfully.

Never turn `closure` into a claim of universal erasure across all storage.

## 18. Deletion verification plan and YAML policy

### 18.1. Plan split by target type

```yaml
deletion_verification_plan:
  plan_ref: learner-deletion-verification-v3
  owner_ref: data-lifecycle-governance
  required_inputs:
    - verified_actor_or_authorized_request
    - trusted_subject_and_tenant_scope
    - approved_data_category_disposition
    - lineage_and_store_inventory_version
    - holds_and_retention_review
  targets:
    - target_ref: primary-profile
      store_type: relational_db
      action: PURGE_ELIGIBLE_ROWS
      expected_postconditions:
        - transaction_committed
        - subject_scoped_query_absent
        - replica_converged
    - target_ref: verification-documents
      store_type: versioned_object_storage
      action: DELETE_APPROVED_VERSIONS
      expected_postconditions:
        - current_and_target_versions_handled
        - preview_derivatives_handled
        - provider_object_state_verified
    - target_ref: search
      store_type: search_index
      action: REMOVE_INDEX_DOCUMENTS
      expected_postconditions:
        - index_refresh_processed
        - scoped_search_absent
    - target_ref: analytics
      store_type: data_warehouse
      action: RECONCILE_APPROVED_DISPOSITION
      expected_postconditions:
        - copy_scope_reconciled
        - derived_products_reviewed
    - target_ref: cached-paths
      store_type: cache_and_cdn
      action: INVALIDATE
      expected_postconditions:
        - managed_keys_and_paths_checked
    - target_ref: backups
      store_type: immutable_backup
      action: RESTRICT_AND_EXPIRE_BY_POLICY
      expected_postconditions:
        - backup_retention_documented
        - restore_replay_test_passed
  unknown_or_error_handling: PARTIAL_VERIFICATION
  evidence:
    raw_payload_capture: false
    per_target_verification_ref: true
    verification_scope_and_time: required
    manual_exception_owner: required
  anti_resurrection:
    deletion_epoch_required: true
    restore_reconciliation_required: true
```

This is an **educational schema**, not an automated command or actual Spring, Kubernetes, or cloud provider configuration.

### 18.2. Defining postconditions before execution

A deletion check should define expected outcomes upfront:

```text
Target: learner contact email in primary database
Precondition: scoped record exists (authorized verification)
Action: purge by approved policy
Postcondition: no matching live row in scope after commit
Additional: dependent read models/cache verified after propagation
Out of scope: immutable backups pending approved lifecycle
Evidence: query count, route result, timestamps, policy/version refs
```

Never wait for deletion to fail and then weaken criteria to report pass. If a hold applies, define the explicit exception prior to dispatch.

### 18.3. Deadline management

Each target should have policy-defined deadlines:

- Scope discovery/resolution.
- Halting further processing where requested.
- Primary deletion.
- Downstream convergence.
- Vendor confirmation.
- Backup expiry/reconciliation.
- Final review and communication.

Never adopt one public deadline as a blanket default for every data class; align with legal/contractual/purpose duties and infrastructure capabilities.

### 18.4. Unknown is not success

If a storage API times out, the verifier lacks permissions, a resource sits in an unreachable region, or a vendor fails to reply, the verdict must be `UNKNOWN/RETRY/ESCALATE` per policy. **Never convert check failures into count=0 or status=DELETED.**

## 19. Data model for deletion ledger and evidence

### 19.1. Why a ledger?

A minimal ledger helps:

- Reconcile delete commands across multiple systems.
- Establish deletion epochs preventing stale-event upserts.
- Track incomplete targets and retries.
- Reconcile after backup restores.
- Supply evidence without storing raw payloads.
- Prevent operators from claiming success without postconditions.

**The ledger is itself a sensitive data asset** when containing subject references or case links, requiring its own classification, access controls, retention, and minimization.

### 19.2. Illustrative PostgreSQL schema

```sql
-- Training only; do not run directly on production.
CREATE TABLE deletion_case (
    case_ref           VARCHAR(160) PRIMARY KEY,
    tenant_ref         VARCHAR(160) NOT NULL,
    subject_scope_ref  VARCHAR(160) NOT NULL,
    policy_ref         VARCHAR(160) NOT NULL,
    request_auth_ref   VARCHAR(160) NOT NULL,
    inventory_version  VARCHAR(100) NOT NULL,
    deletion_epoch     BIGINT NOT NULL,
    overall_state      VARCHAR(80) NOT NULL,
    requested_at       TIMESTAMPTZ NOT NULL,
    next_review_at     TIMESTAMPTZ,
    updated_at         TIMESTAMPTZ NOT NULL,
    revision           BIGINT NOT NULL DEFAULT 0
);

CREATE TABLE deletion_target_state (
    case_ref          VARCHAR(160) NOT NULL
        REFERENCES deletion_case(case_ref),
    target_ref        VARCHAR(160) NOT NULL,
    store_ref         VARCHAR(160) NOT NULL,
    action_code       VARCHAR(80) NOT NULL,
    target_state      VARCHAR(80) NOT NULL,
    attempt_count     INTEGER NOT NULL DEFAULT 0,
    verification_ref  VARCHAR(160),
    required_by       TIMESTAMPTZ,
    verified_at       TIMESTAMPTZ,
    unresolved_reason VARCHAR(160),
    updated_at        TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (case_ref, target_ref)
);

CREATE TABLE deletion_verification_evidence (
    evidence_ref       VARCHAR(160) PRIMARY KEY,
    case_ref           VARCHAR(160) NOT NULL,
    target_ref         VARCHAR(160) NOT NULL,
    verifier_ref       VARCHAR(160) NOT NULL,
    method_code        VARCHAR(80) NOT NULL,
    outcome            VARCHAR(80) NOT NULL,
    scope_version_ref  VARCHAR(160) NOT NULL,
    observed_at        TIMESTAMPTZ NOT NULL,
    limitations_code   VARCHAR(160),
    FOREIGN KEY (case_ref, target_ref)
        REFERENCES deletion_target_state(case_ref, target_ref)
);
```

This schema omits full append-only auditing, row-level security, tenant partitioning, indexes, event deduplication, and APIs; refs should be **opaque/restricted**, avoiding direct PII in primary keys whenever possible.

### 19.3. Finding unverified targets

```sql
SELECT
    t.case_ref,
    t.target_ref,
    t.store_ref,
    t.target_state,
    t.required_by,
    t.unresolved_reason
FROM deletion_target_state AS t
WHERE t.target_state NOT IN (
    'VERIFIED',
    'APPROVED_RETAINED_EXCEPTION'
)
ORDER BY t.required_by NULLS LAST;
```

Do not treat `APPROVED_RETAINED_EXCEPTION` as deleted; it is a distinct approved disposition. Dashboards should categorize it separately with an owner and review date.

### 19.4. Finding overdue items

```sql
SELECT
    case_ref, target_ref, store_ref, target_state
FROM deletion_target_state
WHERE required_by < NOW()
  AND target_state NOT IN (
      'VERIFIED',
      'APPROVED_RETAINED_EXCEPTION'
  );
```

This query works only if `required_by` was populated under an authorized policy. When NULL, trigger a missing-deadline workflow rather than assuming nothing is overdue.

### 19.5. Verifying no targets were missed

A major risk is a ledger listing only DB and Redis because warehouse presence was unknown. Reconcile the **inventory-version plan against the actual store graph**:

```text
requiredTargets = resolveFromTrustedDataLineage(caseScope, inventoryVersion)
recordedTargets = ledger.targetsFor(caseScope)
missingTargets = requiredTargets - recordedTargets

if missingTargets not empty:
    overallState = SCOPE_INCOMPLETE
    do not mark VERIFIED_WITHIN_SCOPE
```

Note that a stale inventory may miss newer copies; apply event/change reviews and coverage metrics rather than treating `missingTargets=0` as proof of complete inventory.

### 19.6. Evidence integrity and permissions

Controls:

- Separate write permission for case/decision from verification authority.
- Prevent arbitrary tampering with historical evidence.
- Audit state/retention/exception changes.
- Restrict subject link access.
- Do not copy deleted records into evidence.
- Enforce clear retention grounds and adjustment sources.

## 20. Java/Spring Boot: valid orchestration and verification

### 20.1. Request models must not self-grant authority

```java
package com.example.learning.deletion;

public record DeletionRequest(
        String subjectScopeRef,
        String requestedPurposeRef,
        String requestedDataCategory
) {}
```

`DeletionRequest` represents intent. The server must verify requester/tenant from the authentication context, authority, legal/retention holds, data catalog, and scope. Never accept `isAuthorized=true` or `hold=false` from a browser.

### 20.2. Informative target result

```java
package com.example.learning.deletion;

import java.time.Instant;

public record DeletionTargetVerification(
        String targetRef,
        String storeRef,
        VerificationOutcome outcome,
        String methodCode,
        String evidenceRef,
        Instant observedAt,
        String limitationsCode
) {}
```

Enum values may include `VERIFIED`, `PENDING`, `UNKNOWN`, `HOLD`, `FAILED`. Types are domain-specific design; **never collapse empty query results into verified** when the verifier lacks sufficient authority.

### 20.3. Illustrative engine skeleton

```java
package com.example.learning.deletion;

import java.util.List;
import java.util.Objects;

public final class DeletionVerificationService {
    private final TrustedDeletionPolicy policy;
    private final DeletionInventory inventory;
    private final DeletionLedger ledger;
    private final List<StoreDeletionHandler> handlers;
    private final DeletionEvidenceVerifier verifier;

    public DeletionVerificationService(
            TrustedDeletionPolicy policy,
            DeletionInventory inventory,
            DeletionLedger ledger,
            List<StoreDeletionHandler> handlers,
            DeletionEvidenceVerifier verifier) {
        this.policy = Objects.requireNonNull(policy);
        this.inventory = Objects.requireNonNull(inventory);
        this.ledger = Objects.requireNonNull(ledger);
        this.handlers = List.copyOf(handlers);
        this.verifier = Objects.requireNonNull(verifier);
    }

    public DeletionCaseStatus start(
            String authenticatedActorRef,
            DeletionRequest request) {
        var disposition = policy.authorizeAndResolveDisposition(
                authenticatedActorRef, request);
        if (!disposition.isAuthorized()) {
            return DeletionCaseStatus.DENIED;
        }

        var plan = inventory.resolveTrustedTargetPlan(disposition);
        if (!plan.isComplete()) {
            return DeletionCaseStatus.SCOPE_INCOMPLETE;
        }

        var caseRef = ledger.beginOrResumeIdempotently(plan);
        for (var target : plan.targetActions()) {
            var handler = handlers.stream()
                    .filter(h -> h.supports(target))
                    .findFirst();
            if (handler.isEmpty()) {
                ledger.recordUnresolved(caseRef, target, "NO_HANDLER");
                continue;
            }
            try {
                handler.get().executeIdempotently(caseRef, target);
                var evidence = verifier.verifyPostcondition(
                        caseRef, target);
                ledger.recordVerification(caseRef, target, evidence);
            } catch (Exception ex) {
                ledger.recordRetryableFailure(caseRef, target,
                        "TARGET_EXECUTION_OR_VERIFY_FAILED");
            }
        }
        return ledger.deriveScopedStatusFromAllRequiredTargets(caseRef);
    }
}
```

The skeleton's interfaces/types and enums **are not provided** and cannot be copied directly to production. Real systems also need transactional outboxes, bounded retries, resource locking, durable worker queues, backpressure, timeouts, cancellation, legal hold policies, and raw evidence rules—**never execute an entire distributed deletion synchronously inside an HTTP request**.

### 20.4. Do not log exceptions containing raw data

In the skeleton, `catch (Exception ex)` intentionally logs only a reason code. Production requires categorized/triage error handling without writing raw payloads/credentials to logs. Never dump `ex.getMessage()` or raw objects into broad audit stores for debugging.

### 20.5. Verified status is independent of the initial HTTP API response

A controller can return `202 Accepted` with a `caseRef` for an async workflow. `GET /deletion-cases/{caseRef}` must verify requester authority and return minimal state/scope status without leaking internal copy refs to unauthorized callers.

### 20.6. Revalidation at mutation time

If holds, subject scope, or inventory change between authorization and worker execution:

- Re-evaluate policy/epoch when needed.
- Never purge an asset newly covered by a valid hold.
- Never re-emit data or re-ingest stale events.
- Never reuse stale approvals for new targets.

**TOCTOU** affects deletion just as it affects data sharing; stale decisions can delete the wrong records or miss newer copies.

### 20.7. Difference between "ran delete" and "verified"

A deletion handler returns execution acknowledgment, while the verifier runs its own method to observe postconditions. Avoid:

```java
// Evidentiary anti-pattern:
boolean verified = deleteRepository.deleteById(id) != null;
```

Repository methods can return void, counts, or errors, and `deleteById` does not prove downstream copies are gone. Persist `EXECUTED` first, moving to `VERIFIED` only after the defined probe completes.

## 21. Automated reconciliation and non-resurrection proofs

### 21.1. Read-after-delete probes must choose valid paths

For a tenant A record, checks may include:

1. Query primary database after commit.
2. Query read replica after convergence criteria hold.
3. Call application API with an authorized test actor.
4. Call API as anonymous/tenant B to verify no leak paths remain.
5. Query search/index using asset refs.
6. Check object/download URLs across versions and permissions.
7. Check CDN/cache variants.
8. Reconcile consumer states, DLQs, warehouses, and vendors.

**Never use an admin token alone to conclude other users cannot read**, and never use a normal RLS-restricted user to conclude data bytes were purged.

### 21.2. Defining verification levels

| Level | Accurate conclusion |
| --- | --- |
| L0 — `REQUESTED` | Request accepted |
| L1 — `EXECUTION_ACK` | Operation acknowledgment received |
| L2 — `STORE_POSTCONDITION` | Target store satisfies verifier postcondition |
| L3 — `ACCESS_PATH_VERIFIED` | Checked read paths no longer serve data |
| L4 — `DOWNSTREAM_RECONCILED` | Organization-managed copies in plan processed |
| L5 — `RECOVERY_GUARDED` | Restore/replay did not resurrect data in defined tests |
| E — `EXTERNAL_CONFIRMATION` | Vendor/recipient confirmed within evidence scope |

These levels are an **educational taxonomy**, not a published industry standard or additive "assurance score." An operation can meet L3 while lacking L2 physical backup purge, so record **method, target, and limitations** instead of a single composite number.

### 21.3. Negative test against resurrection

```text
Given:
  tenant = SYNTH-TENANT-A
  subject = SYNTH-LEARNER-101
  original_profile_event_epoch = 17
  approved_deletion_epoch = 18

When:
  deletion event is processed
  then an old ProfileUpdated(epoch=17) is replayed

Then:
  no live learner profile is recreated
  no search index document is recreated
  no personal-data notification is sent
  deletion ledger remains consistent
```

Real implementations may use sequences, epochs, event times, aggregate versions, or alternative state machines. Crucially, **stale events must never override an effective deletion decision**.

### 21.4. Retrying when deletion spans transactions

If a delete command commits yet the response/ack drops, retries must not create new data or delete another record. Require `case + target + epoch` idempotency and postcondition checks. Handle `already absent` verifiably without spawning infinite new cases.

### 21.5. Action-triggered and scheduled scanning

Design options:

- **Event-driven:** Trigger verifier on source changes or delete events.
- **Scheduled reconciliation:** Periodically surface overdue/unverified targets.
- **Restore-gated:** Mandatory checks during DR/new cluster bootstraps.
- **Policy-change:** Recompute scope when inventory/retention/holds change.
- **Incident-driven:** Sweep when data resurrection is detected.

Continuous full-content scans that duplicate raw PII are unnecessary; use lineage/metadata and targeted queries in restricted environments.

### 21.6. Distinguishing transient state from systemic gaps

Seconds of replica lag may be transient; a search index holding data for days due to a stopped consumer is a systemic gap. Use **bounded windows, retry budgets, deadlines, and escalation** rather than leaving pending states open indefinitely.

### 21.7. Never treat "event delivered" as proof read models updated

Publishing `DeleteSubject` to Kafka is only transport. Verifiers must check consumer processing and postconditions in DB/index/warehouse. Even `consumer offset committed` does not guarantee correctness if handler logic is flawed—verify actual store output.

## 22. Verification evidence: quality, provenance, and security boundaries

### 22.1. An audit-ready evidence record

```yaml
deletion_verification_evidence:
  evidence_ref: DEL-EVID-TEST-041-SEARCH
  deletion_case_ref: DEL-TEST-2026-041
  asset_scope_ref: approved-search-document-scope
  store_ref: search-index-prod
  verification_method: SCOPED_POST_REFRESH_QUERY
  verifier_identity_ref: authorized-verifier-service
  policy_ref: deletion-verification-v3
  inventory_version_ref: inventory-v12
  observed_outcome: VERIFIED_ABSENT_IN_TESTED_INDEX
  verified_at: "2026-11-30T09:20:00Z"
  related_operation_ref: INDEX-DELETE-ACK-026
  declared_limitations:
    - archived_index_snapshot_review_separate
    - external_search_caches_not_covered
  retained_raw_personal_payload: false
```

Omit raw learner IDs/emails/grades from records. Production requires integrity/access controls on refs and trusted clock validation for timestamps.

### 22.2. Evidence provenance

A manual "checked" note carries different assurance than output from a versioned automated verifier with principal identity, request scope, and traceable logs. Strong evidence includes:

- Verifier identity/owner.
- Method/version.
- Input scope/version digest where available.
- Operation/command reference.
- Result and error codes.
- Timestamp, region, environment.
- Coverage, limitations, and reviewer.

Never demand storing record payloads inside evidence to "reproduce" checks when safe metadata verification exists.

### 22.3. Testing verifiers to prevent false positives

Test the verifier when:

- Query targets the wrong tenant and returns 0.
- Principal lacks permissions and sees an empty view.
- API times out or proxy returns an HTML login page.
- Provider returns `403` instead of `404`.
- Pagination misses the last object version page.
- Search refresh has not completed.
- CDN uses an alternate cache key.
- Backup restore lacks the deletion ledger.

If the verifier returns `VERIFIED` under these faults, the verifier itself is untrustworthy.

### 22.4. Assurance thresholds

Example tiers:

| Data class | Illustrative coverage to consider |
| --- | --- |
| PUBLIC content | Correct removal and version/access controls |
| INTERNAL | Source, internal copies, and search/cache |
| CONFIDENTIAL | Source + active replicas + derivatives + managed backups/restore plan |
| RESTRICTED | Enhanced independent review, versions/keys/copies, high-risk egress/processor confirmations |

This is **risk-based guidance**, not a mandatory standard threshold. PUBLIC information may still require deletion per requests/retention; data labels are only one factor.

### 22.5. Evidence retention differs from source retention

Audit evidence may require a distinct retention term to demonstrate compliance, yet must be **minimized so it does not preserve data meant for erasure**. Even an opaque case ID can constitute personal data when linkable to a person, so apply proper security, purpose, and expiry.

### 22.6. Strength of vendor attestations

A vendor email stating "we deleted" often omits:

- Which data products.
- Active vs. backups.
- Subprocessors.
- Execution timestamps.
- Version/tenant scopes.
- Retention exceptions.
- Verification methods.

Never assign a tier higher than what the attestation demonstrates. Record `VENDOR_REPORTED_COMPLETED_WITH_LIMITATIONS` where appropriate.

### 22.7. Absolute negative proof is impossible

There is no general practical way to inspect every copy that ever existed on every endpoint, network, device, and point in time. Professional engineering targets **substantiated scope completeness, tested postconditions, derivative reconciliation, restore guards, and transparent residual uncertainty**—not slogans like "absolute erasure."

## 23. Integrating verification with retention/deletion policies

### 23.1. Data deletion starts when purpose ends

A `purpose_expired` event can trigger:

1. Identifying data products under that purpose.
2. Checking record-level retention/hold exceptions.
3. Halting new processing/collection when purpose ends.
4. Resolving deletion graph/versions.
5. Purging/restricting per plan.
6. Verifying.
7. Storing safe evidence and closing/updating the case.

Do not wait for a subject's request if retention policy already mandates automatic deletion at expiry.

### 23.2. Conditions for anonymized data

An analytics dataset assessed as anonymized may have a different disposition than identifiable datasets, yet must pass checks:

- Do mapping tables or pseudonyms still exist?
- Is linkage via auxiliary data possible?
- For what purpose is the data product currently used?
- Are retention and scope approved?
- Were sources and raw intermediate copies handled?

Never treat a job-stamped `anonymized` tag as grounds to bypass all deletion verification.

### 23.3. Masking and access restriction while awaiting purge

When data sits under a retention hold or distributed deletion is incomplete, you can:

- Disable marketing/secondary processing.
- Hide from UI and search results.
- Revoke exports/links.
- Mask in views.
- Restrict raw read and audit access.

This is **containment/restriction** while fulfilling rights/obligations, not proof of physical deletion.

### 23.4. Risk of post-deletion re-collection

If signup forms or third-party webhooks keep syncing new emails for a deleted subject, data can re-enter. Determine:

- Is a fresh user signup legitimate?
- Does fresh consent/purpose exist?
- Should inbound connectors be disabled or reauthorized?
- Do tombstones/epochs block stale replays without blocking legitimate new activity?

**Anti-resurrection must not turn into a permanent service ban**; it must distinguish deleted historical data from legitimately collected new activity.

### 23.5. Minimization makes deletion verification easier

When designing systems:

- Do not collect excess data.
- Keep raw profiles out of every event.
- Do not copy API payloads into logs.
- Do not generate raw exports when purpose needs aggregates only.
- Never use production data in staging if synthetic suffices.
- Limit secondary store count and retention.

**Data with fewer copies and clean lineage is easier to delete and verify**, while reducing pre-deletion exposure risk.

## 24. Security of the deletion workflow itself

### 24.1. Deletion is a privileged operation

If an attacker can trigger deletion of someone else's account, availability and integrity fail. Enforce:

- Identity verification and authorization by subject/tenant/action.
- Channel-appropriate CSRF/session/request security.
- Segregation of duties across request, approve, execute, verify, and hold override.
- Purpose-appropriate rate limits and abuse detection.
- Auditing over scope/epoch/exception changes.
- Protected credentials for DB/storage/KMS.
- Blocking unauthenticated callers from targeting guessable raw emails.

### 24.2. Deleting data vs. erasing evidence

Never allow an operator who deletes sources to also edit status/verification evidence to hide errors. Enforce append-only evidence permissions or equivalent integrity controls; reviewers may inspect outcomes without needing default raw PII access.

### 24.3. Over-deletion destroys valid data

A command like `DELETE WHERE email LIKE '%@example.test'` can impact out-of-scope records. Before live deletion:

1. Authorize and scope clearly.
2. Estimate/preview target counts safely.
3. Protect tenant and purpose boundaries.
4. Use minimal safe transactions/logging.
5. Confirm plans or use staged execution for high impact.
6. Verify expected preserved records remain intact.

Never pursue "deletion thoroughness" by over-deleting validly retained records.

### 24.4. Privacy leaks in API responses

A verification endpoint returning "email abc@... not found" can become a user-enumeration oracle. Return case/state references governed by actor authorization without disclosing raw identities or internal targets to unauthorized callers.

### 24.5. Verifier independence

If the same buggy code handles both delete and check (for example, both filter the wrong tenant), both can pass falsely. For high-impact data, consider **independent verification implementations/queries/roles** or cross-checking an alternate inventory source within proper permissions. Never conflate independence with "letting every auditor view all raw data."

### 24.6. Supply chain and deletion libraries

SDK/driver upgrades can alter object versioning, DB transaction, or cache invalidation behavior. Post-upgrade regression tests and checking provider semantics matter far more than trusting a `"hard delete"` code comment.

### 24.7. Deletion service logs

Anti-pattern:

```java
// Never log deleted records or request DTOs containing PII:
log.info("Deleting user {}", rawLearnerProfile);
```

Safer:

```java
log.info(
        "deletion targetAttempt caseRef={} targetRef={} result={}",
        caseRef,
        targetRef,
        resultCode);
```

Even opaque refs need retention and access limits. Never put API credentials, signed URLs, or raw doc keys embedding personal IDs into logs.

## 25. Metrics and deletion verification operations

### 25.1. Truly measurable KPIs

| Metric | Meaning | What NOT to infer |
| --- | --- | --- |
| `deletion_requests_received` | Request volume | Not deleted count |
| `authorized_deletion_cases` | Authority reviewed | Not completed |
| `targets_resolved_count` | Stores/copies in plan | Does not prove complete inventory |
| `targets_executed_count` | Commands executed | Does not prove postcondition |
| `targets_verified_count` | Postconditions passed | Scoped per target only |
| `cases_verified_within_scope` | Cases meeting defined checks | Excludes unknown external copies |
| `partial_cases_count` | Cases with unfinished targets | Must not hide inside completion rate |
| `verification_unknown_count` | Unobservable targets | Does not mean zero remaining data |
| `hold_active_count` | Governed valid holds | Not automatically a deletion failure |
| `backup_replay_verification_due` | Restore tests owed | Not a backup purge itself |
| `tombstone_resurrection_findings` | Reappeared data post-delete | Requires incident/root-cause triage |
| `deletion_deadline_missed` | Past target SLA | Check exceptions and risk |
| `vendor_confirmation_overdue` | External party unconfirmed | Never mark "vendor deleted" |
| `unmanaged_copy_findings` | Uninventoried copies found | Update scope/coverage |
| `verification_false_positive_rate` | Verifier passed falsely in tests | Requires ground truth |
| `data_copy_count_per_category` | Degree of data proliferation | Misses out-of-scope copies |
| `retry_exhaustion_count` | Workers out of retries | Needs escalation, not silent success |

### 25.2. Deadlines and propagation timestamps

Flows should record:

```text
request_received_at
authorization_completed_at
source_execution_completed_at
downstream_execution_completed_at
verification_completed_at
external_confirmation_at (when applicable)
next_review_at (when exceptions exist)
```

Compute processing delays and SLAs per policy—never treat `first_delete_ack` as completion time while downstream lags. Holds/backups follow separate schedules and must be grouped distinctly.

### 25.3. Distinguishing coverage from success

If inventory only captures 3/7 stores of a data product and all 3 verify cleanly, report `3/3 verified in known scope; 4 stores unassessed` whenever evidence shows 4 more stores exist. Never claim "100% deleted" from an incomplete registry denominator.

### 25.4. Risk-tiered SLOs

Never use one shared SLO for:

- Immediate access revocation.
- Primary record purge.
- Search/index propagation.
- Immutable backup expiry.
- External vendor confirmation.

Set separate targets aligned with data class, purpose, obligations, and escalation thresholds. Never substitute internal SLOs for legally binding timelines.

### 25.5. Reviewing incomplete cases

Dashboards need:

- Case/target refs and owners.
- Reason codes for failed/unknown/hold.
- Last attempt timestamp and next action.
- Deadline.
- Evidence coverage.
- External/vendor scope.
- Anti-resurrection/restore test state.

Do not expose the names/emails of all deletion requesters to every SRE.

### 25.6. Measuring drift post-restore

Synthetic canary sets can verify restores do not resurrect stale data. Passing a canary test demonstrates mechanism health, **not proof that every individual production record was handled unless backed by ledger reconciliation and verification scope**.

## 26. Case study A: cross-system learner profile deletion request

### 26.1. Context

An e-learning platform comprises:

| Component | Data categories | Characteristics |
| --- | --- | --- |
| Spring Boot API | Account details | APIs, request handlers |
| PostgreSQL primary | Profiles, enrollments, assessments | Transactions, MVCC |
| Redis | User profile caches | TTLs and invalidation |
| Object store | Documents, avatars, previews | Versioning, thumbnails |
| Kafka | Profile events and deletion commands | At-least-once, DLQs |
| Search index | Support tickets, catalog metadata | Async indexing |
| Warehouse | Analytics and exports | Scheduled ETL |
| Email provider | Contact data and notification history | Vendor lifecycle |
| Backup/DR | DB/object snapshots | Retention and restores |
| Audit/logs | Operational metadata | Separate access/retention |

A verified learner requests deletion of data held for **discontinued profile management**. Grades/certificates and certain records may require retention/hold review under policy and obligations; this case does not assume everything deletes immediately.

### 26.2. Preflight scope determination

```yaml
deletion_case:
  case_ref: DEL-TEST-2026-041
  authenticated_request_ref: VERIFIED-REQUEST-041
  tenant_scope_ref: TENANT-TEST-07
  subject_scope_ref: LEARNER-OPAQUE-041
  requested_categories:
    - learner_contact
    - verification_uploads
    - marketing_preferences
  special_dispositions:
    - category: assessment_results
      state: RETENTION_REVIEW_REQUIRED
  inventory_version: v12
  actor_authorization: VERIFIED
  release_to_orchestrator: PENDING_DISPOSITION
```

IDs and statuses are simulated. Keep real emails/document numbers out of the case. Delete commands run only after per-category decisions complete.

### 26.3. Target plan table

| Target | Action | Expected postcondition |
| --- | --- | --- |
| Profile primary | Purge eligible contact rows/fields | Commit + scoped query absent |
| Redis | Invalidate subject keys and cached projections | Read paths return no values |
| Object uploads | Delete targeted versions/derivatives | Version enumeration and access checks |
| Kafka consumers | Dispatch deletion epoch | Receipts and downstream postconditions |
| Search | Delete support/contact indexed docs | Search/queries return no chunks |
| Warehouse | Purge/reconcile identifiable copies per disposition | Tables/partitions/copies checked |
| Email provider | Request delete per agreement | Scoped vendor confirmation |
| Backup | Restrict/lifecycle + restore guard | Restoration rehearsal + review |
| Audit | Retain minimal permitted metadata | Raw payloads not over-retained |

### 26.4. Workflow

```mermaid
sequenceDiagram
    participant U as Authorized requester
    participant API as Spring Boot API
    participant P as Policy + inventory
    participant O as Deletion orchestrator
    participant D as Primary/managed stores
    participant E as External processor
    participant V as Verifier
    U->>API: Deletion request
    API->>P: Verify identity, scope, retention and holds
    P-->>API: Per-category disposition
    API->>O: Start approved case
    O->>D: Execute per-target deletion/restrictions
    D-->>O: Acknowledgments
    O->>E: Request vendor disposition
    E-->>O: Accepted, final confirmation pending
    O->>V: Verify active postconditions
    V-->>O: Per-target PASS/PENDING/UNKNOWN
    O-->>API: Scoped status and exceptions
    API-->>U: Status without raw internal data
```

### 26.5. Failure scenario

Primary DB reports deleted and Redis invalidated. However:

- Search consumer crashed before updating.
- Warehouse holds an older snapshot.
- One object version was missed due to a pagination bug.
- Email vendor only acknowledged receiving the request.

Accurate conclusion:

```json
{
  "deletionCaseRef": "DEL-TEST-2026-041",
  "overallState": "PARTIAL_VERIFICATION",
  "verifiedTargets": [
    "PROFILE_PRIMARY_DB",
    "ACTIVE_REDIS_CACHE"
  ],
  "unresolvedTargets": [
    "SEARCH_INDEX",
    "WAREHOUSE_COPY",
    "OBJECT_OLD_VERSION",
    "VENDOR_CONFIRMATION"
  ],
  "retainedExceptions": [
    "ASSESSMENT_RECORDS_UNDER_APPROVED_REVIEW"
  ],
  "caseOwnerRef": "data-lifecycle-owner",
  "nextAction": "RETRY_VERIFY_AND_REVIEW_EXCEPTIONS"
}
```

Never convert this case into "Completed" merely because the user-facing API returned 204.

### 26.6. Remediation

1. Search: replay delete event and verify post-refresh search.
2. Warehouse: reconcile snapshots/read models and handle per disposition.
3. Object: inspect all version pages and handle holds/retention if any.
4. Vendor: demand confirmation with scope, deadline, and owner.
5. Backup: ensure restores will replay the deletion ledger.
6. Audit: log updated outcomes without raw content.
7. Case: update status only as each target passes its postcondition.

### 26.7. Communicable conclusion

A proper notification can state: in-scope profile/cache data has been processed, certain copies/providers are finalizing, and some categories are validly retained under policy. Communications must follow applicable rights/processes and **must never claim everything was deleted while unresolved targets remain**.

### 26.8. Lessons learned

Deletion verification is **a workflow governed by data lineage, target postconditions, and obligations**, not a single DB transaction. Lawful retention of substantiated records must also be distinguished from missed deletions.

## 27. Case study B: backup restore resurrects deleted data

### 27.1. Scenario

At time T1, learner L-TEST-101 (synthetic data) is deleted from primary PostgreSQL and search. A deletion case records ledger epoch 42. At time T2, production suffers an infrastructure failure, and ops restores a snapshot taken before T1. That snapshot contains profile L-TEST-101.

If APIs reopen immediately after restore without reconciliation, the profile **reappears** even though the earlier deletion ticket recorded `VERIFIED_WITHIN_SCOPE`.

### 27.2. Root causes

- Restore runbook omitted the deletion ledger replay step.
- Ledger lived inside the same snapshot, rolling back to stale state too.
- Index rebuilt directly from old snapshot data.
- No isolated staging gate existed before reopening traffic.
- Past DR tests checked only app health and table counts, ignoring deleted subjects.

### 27.3. Safe design

```mermaid
flowchart TD
    A["Backup restore request"]
    B["Restore to isolated environment"]
    C["Load trusted deletion ledger newer than snapshot"]
    D["Reapply authorized deletions and holds"]
    E["Rebuild/reconcile indexes, caches and warehouse"]
    F["Verify known deleted synthetic canaries and scope"]
    G{"Postconditions pass?"}
    H["Promote serving / controlled cutover"]
    I["Remain isolated; investigate missing evidence"]
    A --> B --> C --> D --> E --> F --> G
    G -->|"Yes"| H
    G -->|"No/unknown"| I
```

The ledger requires an independent recovery strategy: if the ledger backup is too old with no alternative source, deletion decisions made after the snapshot cannot be reconstructed reliably.

### 27.4. Addressing "the deletion ledger also holds references"

The ledger must hold enough **opaque subject scope, deletion epoch, asset categories, and policies** to prevent resurrection without storing full profiles. Ledger retention and access must be compliance-designed—never create a permanent raw PII copy merely for recovery.

### 27.5. Synthetic canary restore test

```text
Given:
  backupSnapshotAt = T0
  case deletion at T1 for SYNTH-L-101
  restore happens at T2
  T0 < T1 < T2

When:
  backup is restored into isolated environment
  authoritative deletion ledger newer than T0 is replayed
  sources, indexes and caches are reconciled

Then:
  SYNTH-L-101 is not visible via verified active read paths
  unrelated synthetic subject remains usable
  release gate permits serving only after verification passes
```

### 27.6. Post-cutover checks

For high-risk paths, post-cutover rechecks may detect stale replicas or unreconciled connectors. If old events replay post-cutover, tombstones/epochs and consumer policies must block upserts. Verified states should tie to the **restore generation**, rather than relying solely on pre-restore evidence.

### 27.7. Conclusion

A deletion verified at T1 does not automatically guarantee T2 when restores/replays can reintroduce records. **Anti-resurrection and restore verification** are integral parts of the data deletion lifecycle.

## 28. Incident response: failed deletion verification

### 28.1. Indicators

- User still sees data after receiving deletion confirmation.
- Search/RAG returns snippets of purged records.
- Public CDN serves previews though origin removed them.
- Vendor failed to confirm or continues emailing post-opt-out.
- Old events resurrect user profiles.
- Backup restore brings back deleted records.
- Verifier reported PASS despite lacking observation access.
- Metrics/BI extracts still hold source IDs past retention deadlines.

Not every residual finding constitutes a data breach; classify **policy misconfiguration, potential exposure, actual unauthorized access, and response duties**.

### 28.2. Handling workflow

```mermaid
flowchart TD
    A["Detect deletion verification failure"]
    B["Confirm subject/asset/tenant and policy scope"]
    C["Contain inappropriate new access/processing"]
    D["Preserve minimum scoped evidence"]
    E["Identify remaining copies and root cause"]
    F["Remediate source/cache/index/replication/restore paths"]
    G["Re-run verification with correct authority"]
    H["Review obligations, holds and external confirmations"]
    I["Update state, tests, owner, deadline and user communication"]
    A --> B --> C --> D --> E --> F --> G --> H --> I
```

Where sensitive data remains publicly exposed, containment may need to run immediately alongside detailed verification per incident runbook.

### 28.3. Distinguishing facts from unknowns

| Claim | Evidence required |
| --- | --- |
| "Object is still stored" | Scoped query/probe matching store/identity |
| "Unauthorized access possible" | Access path and policy verification |
| "External party downloaded it" | Dedicated delivery/access evidence |
| "Merely stale cache" | Specific cache/origin/expiry evidence |
| "All managed copies purged" | Inventory coverage and per-target postconditions |
| "No external copies exist" | Very hard to prove comprehensively; state limits |
| "Restore won't resurrect" | Reconciliation policy and test on matching scope |

### 28.4. Do not delete evidence contrary to obligations

During incidents, preserve minimal protected/held evidence as required rather than "wiping logs clean" and crippling investigation. Equally, do not keep out-of-scope raw PII solely due to lacking evidence minimization procedures.

### 28.5. Corrective actions

- Fix data lineage/inventory.
- Fix handler/consumer/queue retries.
- Fix SQL scope/tenant/RLS verification.
- Fix object versioning pagination.
- Fix CDN/cache invalidation.
- Fix vendor integration/contract governance.
- Add restore gates/ledger recoverability.
- Establish independent negative tests for verifiers.
- Review retention/hold exceptions and data minimization.

### 28.6. Accidental over-deletion

If a deletion job hits records outside scope, that becomes an **integrity/availability** incident. Apply containment, authorized recovery (without resurrecting validly deleted subjects), root-cause review, and re-verification. Never blindly restore full production backups ignoring the deletion ledger just to recover quickly.

### 28.7. Closing the incident

Close only once root cause and affected scope are understood as far as possible, remediation is verified within scope, and owners/next steps/risks are recorded; exceptions or unverified external copies must be presented transparently.

## 29. Deletion verification acceptance test matrix

### 29.1. Source database

| Test | Input | Expected outcome |
| --- | --- | --- |
| Correct tenant and subject | Delete approved record | Commit + scoped query absence |
| Wrong tenant | Caller targets another tenant's record | Deny before mutation |
| Wrong subject scope | Wrong ID alias/email | No accidental deletion |
| Transaction rollback | Query ran then rolled back | Not marked executed/verified |
| Replica lag | Read replica still stale | PENDING until convergence/deadline |
| Verifier lacks privilege | RLS filters rows | UNKNOWN, not VERIFIED |
| DB unavailable | Connection timeout | RETRY/ESCALATE, not zero remaining |
| JSONB field copy | Email inside payload | Data-specific verification catches it |
| Foreign key cascade | Related tables deleted | Only policy-valid targets deleted |
| Restricted retained record | Active hold exists | Restrict with proper exception |
| MVCC/WAL | Row gone from logical snapshot | Do not claim physical overwrite |

### 29.2. Object storage and caches

| Test | Input | Expected outcome |
| --- | --- | --- |
| Current object deleted | Versioned storage | Check old versions/delete markers |
| Multiple versions | Objects v1/v2/v3 | Targeted versions handled |
| Paginated listing | Many object versions | Do not miss final page |
| Permission denied | Provider returns 403 | Do not treat as absent |
| Wrong key | Provider returns 404 | Scope validation blocks false pass |
| Old preview | Original PDF deleted | Review previews/thumbnails |
| CDN still cached | Origin 404 yet edge 200 | PARTIAL until cache path resolves |
| Signed URL expired | Origin object exists | Keep access vs. deletion distinct |
| Browser offline | Device unsynced | `OUTSIDE_DIRECT_CONTROL`/next action |
| Object lock | Active retention | Approved deferred handling, no bypass |
| Crypto-erasure | Key copies remain in backup | Do not mark `VERIFIED_KEY_DESTROYED` |
| Storage region mismatch | Checked wrong region | UNKNOWN/scope mismatch |

### 29.3. Event pipelines, search, analytics

| Test | Input | Expected outcome |
| --- | --- | --- |
| Kafka event published | Index consumer not yet run | Do not mark index verified |
| Consumer ack success | Store row persists due to bug | Postcondition fails |
| DLQ holds stale event | Old replay post-delete | Does not recreate data |
| Duplicate deletion event | At-least-once delivery | Idempotent outcome |
| Search refresh pending | Query returns old snippet | PENDING within window |
| Other index alias | Alias holds old doc | Scope includes aliases/copies |
| Warehouse snapshot | Raw data remains in partition | Approved disposition/reconcile |
| RAG vector chunk | Source deleted | Remove or restrict chunks/index |
| Model checkpoint | Training data used | No simplistic unlearning claims |
| Analytics aggregate | Record still identifiable? | Separate identifiability/purpose review |

### 29.4. Backups, vendors, and recovery

| Test | Condition | Expected |
| --- | --- | --- |
| Restore old backup | Old profile still present | Replay deletion ledger before serving |
| Ledger backup too old | Missing deletion decisions | Restore stays isolated |
| Backup hold | Legal retention | Restrict and review post-expiry |
| Backup lifecycle expired | Provider processes async | Evidence scope, not instant erase |
| Vendor accepted request | No final confirmation | Pending |
| Vendor final attestation | Scope excludes backups | State captures limitation |
| External offline copy | Recipient downloaded | Not fully verifiable; documented |
| Signed URL logged | Token in audit | Fail privacy-safe logging |
| Retained record under hold | Subject request | Retain under limited purpose; audit |
| Re-enrollment post-release | New purpose and identity | Do not resurrect old data; authorize new records |

### 29.5. Verification engine and audit

| Test | Condition | Expected |
| --- | --- | --- |
| Missing target in inventory | Warehouse omitted | `SCOPE_INCOMPLETE` |
| Unregistered handler | No delete method | `UNRESOLVED`, no success |
| Probe times out | No response | `UNKNOWN` |
| False empty query | Wrong tenant/read role | Verifier detects invalid scope |
| Partially completed targets | DB pass, vendor pending | `PARTIAL_VERIFICATION` |
| Approved retained exception | Hold with owner/deadline | Classified apart from deletion |
| Stale approval | Hold/version changed | Revalidation |
| Raw PII in audit | Full email/doc stored | Fail data minimization |
| Tampered evidence | Outcome altered without authority | Audit integrity alert |
| Duplicate case request | Same authorized request | Idempotent/resume |
| Deadline exceeded | Required target pending | Escalation/owner |
| Backup restore cutover | Verifier failed | Block serving exposure |
| Over-deletion | Wrong related records purged | Integrity incident and halt |

### 29.6. Positive tests

Negative tests alone are insufficient; verify:

- Unrelated accounts continue operating normally.
- Lawfully retained records remain intact and purpose-restricted.
- Legitimate re-collected data under new purposes after registration is not wrongly blocked.
- Backup restores preserve records not requiring deletion.
- Authorized users retain proper access to non-scoped documents.
- Permitted analytics aggregates remain accurate after review.

### 29.7. Use synthetic fixtures only for labs

```json
{
  "tenantRef": "SYNTH-TENANT-07",
  "subjectRef": "SYNTH-LEARNER-101",
  "sourceRef": "SYNTH-PROFILE",
  "deletedAt": "2026-11-30T09:00:00Z",
  "deletionEpoch": 42,
  "expectedRemainingLiveRows": 0,
  "expectedUnrelatedRecordsPreserved": true
}
```

Never pull production PII lists to test anonymous endpoints or write them into CI logs. Any verification involving live data requires strict authority and protection controls.

## 30. Common misconceptions and anti-patterns

| Misconception | Why it is wrong | Proper design |
| --- | --- | --- |
| "HTTP DELETE returned 204 so everything is deleted." | API endpoint result only | Verify per-target postconditions |
| "Primary row deleted means all copies are gone." | Replicas, caches, warehouse, objects, backups | Deletion graph and reconciliation |
| "Soft delete equals physical deletion." | Row stays in DB | Separate logical vs. physical states |
| "Hard delete guarantees disk overwrite." | MVCC/WAL/snapshots/SSD semantics | Separate media/crypto-erasure review |
| "Running `DELETE` means transaction committed." | Could roll back | Verify committed state |
| "Not visible in UI means non-existent." | Direct API/storage paths persist | Test actual read paths |
| "404 on one URL means deleted." | Wrong key, route, cache, permissions | Verify identity, store, versions, alternate paths |
| "403 also means deleted." | Often permission denial | Never treat unauthorized probe as absent |
| "Query count=0 proves purge." | RLS, wrong tenant, replica, snapshot | Verified scope/role/read path |
| "Storage delete marker removes versions." | Older versions persist | Provider version enumeration/deletion |
| "Deleting original auto-deletes thumbnails/OCR." | Derivatives have separate lifecycles | Lineage and derived cleanup |
| "CDN purge cleared all devices." | Browser/offline copies remain | Document verification limits |
| "Expired link means data destroyed." | Objects/replicas can survive | Separate access revocation and data purge |
| "Kafka tombstone means all consumers deleted." | Out-of-order, DLQs, lag, replays | Per-consumer postconditions |
| "Event published means job completed." | Handlers may fail or lag | Store-level verification |
| "Warehouse lacks emails so no PII remains." | Stable IDs/rare QIs persist | Classification and residual identifiability review |
| "Embeddings/models hold no source data." | Can link/infer/memorize | Index/model artifact risk assessment |
| "No secrets in logs means no review needed." | Other PII/timestamps/refs persist | Data minimization and retention |
| "Must log full records to prove deletion." | Creates fresh sensitive copy | Safe metadata and protected evidence |
| "Backups aren't active so ignore them." | Restores resurrect data | Backup lifecycle and restore reconciliation |
| "Expired snapshot means bytes overwritten immediately." | Provider/media schedules vary | Scope/semantics-accurate evidence |
| "Deleting KMS alias is crypto-erasure." | Key material/copies may endure | Design-based key destruction proof |
| "Destroy shared key to delete one user." | Breaks others' retained data | Design key granularity |
| "Vendor took a ticket so vendor deleted." | Mere acknowledgment | Scoped confirmation and escalation |
| "One vendor email covers all subprocessors." | Unclear scope/limitations | Contract/flow inventory and evidence |
| "Externally sent data can be recalled universally." | Offline copies exceed direct control | Limits/contractual responses |
| "Hold justifies keeping all PII forever." | Holds require authority, scope, review | Narrow holds + restricted processing |
| "Every delete request executes immediately." | Rights, retention, holds need review | Authorized scoped disposition |
| "Retaining records means unrestricted use." | Retained data stays purpose-bound | Restrict access and review |
| "Once deleted, data cannot reappear." | Event replays, restores, reindexes | Tombstones/epochs and restore gates |
| "Idempotent deletes need no verifier." | Handlers can fail consistently wrong | Independent postconditions |
| "No missing targets in ledger means complete inventory." | Catalog may be stale | Inventory coverage and lineage review |
| "Report 100% if 3/3 targets pass." | Uninventoried stores may exist | Report known/unknown coverage |
| "UNKNOWN counts as success." | Lacks evidence | Retry/escalate/partial |
| "Ticket closed means universal erasure." | Closure is a scoped business decision | Scoped conclusions + exceptions |
| "No access logs means nobody viewed it." | Logs may be missing/truncated | Evidence levels and residual uncertainty |
| "Check only with admin tokens." | Fails to test user/public denials | Multi-principal access probes |
| "Check only with normal users." | RLS may hide live rows | Authorized store verifiers |
| "One SQL DELETE across tables by email is safe." | May hit wrong tenant/case | Trusted scope, plan, preserved-record tests |
| "Legal hold requires wide source access." | Hold only preserves within scope | Access restriction and SoD |
| "No drift alerting needed post-delete." | Resurrection can occur later | Post-restore/replay reconciliation |

## 31. Frequently asked questions

**Q1. How does deletion verification differ from deletion?**

Deletion is the action of removing, restricting, or retiring data under a policy. Verification checks **whether post-deletion conditions actually hold on the right target, time, and scope**, complete with evidence and limitations.

**Q2. Is an HTTP 204 response enough to tell requesters "completely deleted"?**

Not automatically. That status reflects API semantics; workflows, downstream stores, copies, retention/holds, and evidence must be checked before communicating accurate results.

**Q3. Is soft delete real deletion?**

Soft delete typically just updates state/hides records. It is a useful step to block active use, while raw data usually remains in storage until purge/retention runs.

**Q4. Does hard delete in PostgreSQL erase physical bytes immediately?**

Not guaranteed. MVCC, WAL, replicas, and backups follow distinct lifecycles. SQL DELETE performs logical row removal; secure erasure requires separate methods/scopes.

**Q5. Why isn't count=0 always proof of deletion?**

The verifier might target the wrong tenant, lack privilege, hit a different replica/snapshot, or query the wrong key. Results must bind cleanly to the right data/role/store.

**Q6. If object storage already returns 404, must we still verify?**

Often yes—especially with versioned buckets, delete markers, aliases, alternate paths, CDNs, and signed links. Understand provider semantics and tested scope.

**Q7. Does 403 mean the object is gone?**

No. 403 may indicate denied permissions. Some providers hide object existence behind 403 for unauthorized callers; proving physical/logical absence requires an authorized check.

**Q8. Does link expiration substitute for data deletion?**

No. Expiring links/capabilities can block future fetches, while sources, versions, and offline copies endure.

**Q9. Does a CDN purge guarantee browsers cleared their caches?**

No. You control edge/paths within scope, whereas browsers/service workers/downloaded copies lie outside direct control.

**Q10. Can one person be deleted immediately from an immutable backup?**

Depends on architecture, provider, and retention. Access restrictions, lifecycle expiry, restore-time reconciliation, or validated crypto-erasure may apply. Never promise per-record snapshot deletion everywhere.

**Q11. Is crypto-erasure just deleting a key row from a database?**

No. Inspect actual key material, key copies, plaintext copies, encryption scope, and recovery paths. Deleting a metadata alias proves little.

**Q12. If partners already received CSVs, can deletion still be verified?**

Confirmations/attestations, contracts, and known copies can be tracked. However, offline copies on unmanaged systems generally cannot be proven gone; state limits truthfully.

**Q13. Why keep a deletion ledger after deleting source records?**

A minimal ledger helps prevent resurrection on restore/replay, reconcile targets, and maintain accountability. It still requires proper retention, purpose, and access controls without full raw payloads.

**Q14. Are permanent tombstones the right solution?**

Not by default. Tombstones carry linkable refs and consume storage/retention budgets. Design retention and reconciliation to the threat model without retaining raw PII forever.

**Q15. Once a deletion event publishes to Kafka, is deletion done?**

No. Consumers, DLQs, search, and warehouses may still lag or fail. Per-target postconditions and lag/error handling are needed.

**Q16. What if the source deleted cleanly yet the search index still holds snippets?**

Deletion is not verified across the search/read path. Handle documents/chunks/index caches and re-ingestion; mark verified only after scoped checks pass.

**Q17. If the data warehouse holds no emails, must it still be handled?**

Depends on residual linkability/identifiability and purpose/retention policy. Stable pseudonyms or small groups can still link; review before excluding from scope.

**Q18. Must audit logs delete everything on every deletion request?**

No universal rule mandates this. Audits may hold minimal metadata duties within scope. Strip unnecessary raw PII, tighten access, and review retention/holds rather than logging everything indefinitely.

**Q19. What if a deleted subject immediately signs up again?**

Distinguish stale events causing resurrection from **legitimate fresh collection under a new purpose**. Deletion epochs/versions block stale replays without banning future lawful use.

**Q20. What should happen when a target is unobservable due to permission errors?**

Mark `UNKNOWN`, fix authorized verifier permissions/methods, or escalate. Never treat an empty response as deletion proof.

**Q21. How do we verify without creating new data copies?**

Use opaque refs, counts, Booleans, status codes, and protected evidence rather than dumping raw records or PII screenshots. Keep exceptions scoped and bounded.

**Q22. Can we rely on a vendor email saying "deleted"?**

It is one form of scoped evidence per vendor statements, yet check covered data, timing, methods, backups/subprocessors, and limits. Never overstate beyond the attestation's scope.

**Q23. Can physical erasure on SSDs be verified just by overwriting a file?**

Not guaranteed across all media due to remapping, wear leveling, and snapshots. Use device/provider-appropriate sanitization methods per applicable standards.

**Q24. Should we run continuous full-dataset scans to verify deletion?**

Not by default. That increases exposure/copy risk and cost. Rely on trusted lineage, targeted scoped queries, metadata, and authorized verifiers; safeguard any necessary content scans.

**Q25. If verification passed once, does it still hold after a restore?**

Not automatically. Restores or event replays can reintroduce data. Restore-gated deletion ledger reconciliation and regression tests are required.

**Q26. When should a case be marked COMPLETED?**

When approved dispositions and mandatory postconditions succeed per policy, valid exceptions have owners/reviews, unknown limits are disclosed, and claims stay strictly within verified scope. Never hide pending targets under `COMPLETED`.

**Q27. Must all aggregate statistics be deleted when one user asks for deletion?**

No blanket rule applies. Depends on aggregate identifiability, purpose, authority, and retention; conduct privacy/domain review.

**Q28. When already-"deleted" data reappears, how should we respond?**

Contain, locate affected stores/epochs/copies, identify root causes, fix replay/restore/handlers, re-verify, evaluate obligations, and update users/cases with verified facts.

**Q29. Do we need to check whether unrelated users still work after deletion?**

Yes. Over-scoped deletion destroys others' data; positive preserved-record tests are as vital as negative target tests.

**Q30. Can deletion verification guarantee zero remaining bits across the entire Internet?**

No sound basis supports universal claims. Provide scoped, target- and method-specific evidence alongside governance over external copies, retention, recovery, and residual uncertainty.

## 32. Practical exercises

A learning platform includes a Spring Boot API, PostgreSQL primary + replica, Redis, Kafka, versioned object storage, CDN, search/RAG, data warehouse, backups, and an email provider. Data products include `learner_profile`, `assessment_results`, `verification_documents`, `support_tickets`, `security_audit`, and `completion_summary`. The organization applies `PUBLIC/INTERNAL/CONFIDENTIAL/RESTRICTED` labels, multiple processing purposes, and separate retention schedules.

### 32.1. Concepts and scope

1. Distinguish delete request, policy authorization, execution acknowledgment, and postcondition verification.
2. Explain why HTTP 204 fails to prove every copy was deleted.
3. Compare soft delete, hard delete, purge, secure erase, and cryptographic erasure.
4. Contrast access revocation and content deletion.
5. Draft a data inventory for learners holding profiles, grades, verification documents, and support tickets.
6. Draw a deletion graph covering DB, object store, search, warehouse, cache, vendor, and backups.
7. Separate immediately deletable categories from records under valid holds.
8. Propose actor/tenant verification without collecting excessive extra PII.
9. Identify when aggregated data merits separate review rather than per-user deletion.
10. Describe at least three sources capable of regenerating copies after primary deletion.

### 32.2. Databases and object storage

11. Write SQL verifying post-commit subject-scoped counts.
12. Design a verifier that will not falsely pass when Row-Level Security hides records.
13. Explain why PostgreSQL `DELETE` carries no physical overwrite guarantee.
14. List WAL, replication slots, read replicas, and backups inside a verification plan.
15. Propose handling dead tuples/retention without conflating with logical deletion.
16. Design multi-version object deletion accounting for delete markers.
17. Test scanner pagination so final version pages are never dropped.
18. Contrast HTTP 403/404 against authorized provider version enumeration.
19. Design pre-purge checks for object locks/retention holds.
20. Explain crypto-erasure prerequisites and why deleting a key alias is inadequate.
21. Design temporary file cleanup after both success and failure.
22. Identify download folders, previews, and thumbnails needing inventory coverage.

### 32.3. Events, caches, search, and restore

23. Design a deletion event with opaque refs and epochs carrying zero profile payload.
24. Test a Kafka consumer receiving the same delete event twice.
25. Test replaying a stale `ProfileUpdated` event after a tombstone.
26. Design a `PARTIAL` state where DB verifies cleanly yet search lags pending.
27. Audit stale data inside dead-letter queues and old outbox messages.
28. Verify Redis and CDN caches across multiple keys/variants.
29. Distinguish successful CDN purges from external offline copies.
30. Plan removal of search documents, snippets, and RAG vectors.
31. Assess model checkpoints once training data has been used.
32. Design restore-time deletion ledger reconciliation.
33. Test ensuring an old backup never serves deleted learners back into production.
34. Test preserving unaffected records across restores.
35. Show how to keep outdated ledger backups from erasing newer deletion decisions.

### 32.4. Governance, evidence, and vendors

36. Write a YAML deletion verification plan with target-specific postconditions.
37. Design schemas for a ledger and minimal evidence metadata.
38. Contrast vendor request acceptance with deletion attestation.
39. Formulate questions for vendors regarding backups and subprocessors.
40. Model case statuses when one target sits under legal hold.
41. Design deadlines, retries, and escalation when warehouse verifiers time out.
42. Establish closure criteria allowing approved exceptions without hiding pending targets.
43. Write a safe audit event storing zero raw emails/grades/ID documents.
44. Design role separation across request, approve, execute, and verify (SoD).
45. Build target coverage metrics detecting missing stores.
46. Contrast known-scope completion against universal external claims.
47. Design handling when a vendor confirms without mentioning backups.
48. Plan remediation when a signed URL expired yet the object persists.
49. Analyze a cross-tenant accidental deletion incident and prevention measures.
50. Design an incident response when a "deleted" account reappears post-reindex.

### 32.5. Synthetic-data mini-lab

Execute inside an authorized sandbox using synthetic records only:

1. Create subject `SYNTH-LEARNER-101` under tenant `SYNTH-TENANT-A`.
2. Populate profile, grades, document ref, cache entry, and search index entry.
3. Capture a controlled backup snapshot or simulation.
4. Approve deletion scope only for profile/contact and documents; retain grades under an owned mock disposition.
5. Run the delete handler, marking `EXECUTED` but **not** yet `VERIFIED`.
6. Use a trusted read-only verifier to inspect primary/replica/object versions/cache/search.
7. Inject a mock consumer timeout; verify the case returns `PARTIAL_VERIFICATION`.
8. Restore the consumer, retry idempotently, and re-verify.
9. Replay a stale event; prove the profile does not resurrect.
10. Restore the snapshot into an isolated zone; replay the ledger before opening APIs.
11. Verify unaffected subjects operate normally and held records stay properly restricted.
12. Persist evidence refs, timestamps, methods, and limits without raw profiles.
13. Clean up synthetic copies and review final case state.

Never invoke SQL DELETE or storage purges on production accounts without dedicated authority and planning; this is a **technical simulation lab**, not guidance to delete real data outside approved scope.

### 32.6. Grading rubric

Strong submissions feature:

- **Scope across subject/tenant/category/purpose**, not vague IDs or bare emails.
- **Per-target disposition** enforcing holds/retention under proper authority.
- Clear distinction among deletion mechanisms and evidence tiers.
- Lineage tracking across sources/derivatives/backups/external copies.
- Refusal to let one acknowledgment speak for every store.
- Idempotency, tombstones/epochs, retries, and anti-resurrection.
- Real postconditions across stores/routes/replicas.
- Unknown/partial states paired with deadlines/escalation.
- Restore rehearsals testing both affected and unaffected subjects.
- Safe audits using minimal metadata.
- Clear disclosure of limits on external copies/physical sanitization.
- Zero overclaiming outside scope and zero loss of retained records.

## 33. Deletion verification implementation checklist

### A. Requests and policy

- [ ] Requester/authority and tenant/subject scope verified.
- [ ] Data categories, purposes, source, and derived assets mapped.
- [ ] Retention, legal/preservation holds, and other duties reviewed.
- [ ] Distinct dispositions assigned for delete/restrict/retain/hold/anonymize where appropriate.
- [ ] No unauthorized deletion of required records or indefinite holding past purpose.
- [ ] Owners, policy versions, and target deadlines established.
- [ ] Client-supplied `isApproved` flags never accepted as authority.
- [ ] Honest outcome communication plan without overclaiming.

### B. Data inventory and deletion graph

- [ ] Primary DB, replicas, materialized views, partitions, and warehouse inventoried.
- [ ] Object versions, previews, thumbnails, OCR, and export bundles located.
- [ ] Redis/local caches, API gateways, CDNs, and browser/mobile offline stores accounted for.
- [ ] Search indexes, RAG chunks, embeddings, and model artifacts evaluated where applicable.
- [ ] Kafka/outbox/DLQs/retry logs and archived events inventoried.
- [ ] Backup/DR snapshots and restore paths reviewed.
- [ ] External email/vendor/partner exports and verification limits mapped.
- [ ] Data lineage provides sufficient detail to resolve targets/asset versions.
- [ ] Missing or stale inventory triggers `SCOPE_INCOMPLETE`.

### C. Deletion execution

- [ ] Each target defines explicit action and postcondition pre-execution.
- [ ] Safe transaction boundaries and idempotency/retries enforced.
- [ ] No public temp copies created or raw payloads logged during deletion.
- [ ] Soft delete never treated as physical purge.
- [ ] Object versioning and retention locks handled per provider semantics.
- [ ] Stale events/restores blocked from resurrecting deleted data.
- [ ] Deletion epochs/generations or equivalent anti-replay controls enforced.
- [ ] Worker/handler least-privilege scopes and recovery strategies defined.
- [ ] Out-of-scope records and active legal holds preserved intact.

### D. Verification

- [ ] Commit and read-after-delete verified across exact subject/tenant/store.
- [ ] Verifier holds observation access strictly within approved scope.
- [ ] Zero-row queries or HTTP 404s rejected when target identity/coverage is missing.
- [ ] Timeouts, auth errors, and inconclusive probes return `UNKNOWN`/`RETRY`, never pass.
- [ ] Replica/index/cache convergence verified against deadlines.
- [ ] Object versions/delete markers and pagination thoroughly checked.
- [ ] API/download/read paths probed under appropriate principals.
- [ ] Per-consumer outcomes checked rather than stopping at event publication.
- [ ] Negative tests executed against stale upserts, replays, and resurrection.
- [ ] Backup restore reconciliation verified prior to cutover.
- [ ] Crypto-erasure/sanitization separately evaluated when used.
- [ ] Vendor attestations inspected for scope, timing, and limitations.

### E. Evidence, logging, and lifecycle

- [ ] Evidence captures case/target/method/time/scope/outcome/policy.
- [ ] No raw learner PII, documents, signed URLs, or credentials logged in audits.
- [ ] Integrity/access controls and retention enforced on deletion ledger/evidence.
- [ ] Clear separation of `REQUESTED/EXECUTED/VERIFIED/PARTIAL/EXCEPTION`.
- [ ] Owners and next actions assigned to all failed/unknown targets.
- [ ] Hold expiration and backup lifecycle rules automated/reviewed.
- [ ] Overdue targets and vendor confirmations monitored.
- [ ] Reviews triggered on data flow, provider, retention, or backup changes.
- [ ] Offline out-of-control copies never reported as erased.
- [ ] Over-deletion recovery playbook avoids resurrecting lawfully deleted data.

### F. Operational testing

- [ ] Positive tests confirm unaffected and legally retained records remain intact.
- [ ] Negative tests catch wrong tenants, stale approvals, missing targets, and RLS false passes.
- [ ] Negative tests cover replica lag, search staleness, CDN caches, and old object versions.
- [ ] Negative tests cover DLQ replays, consumer retries, and missing restore ledgers.
- [ ] Negative tests catch under-scoped vendor acks and under-privileged verifiers.
- [ ] Synthetic test fixtures used rather than production records to "prove deletion."
- [ ] Incident drills run for post-deletion data reappearance.
- [ ] Case closure criteria anchored in verified scope and residual limitations.

## 34. Key takeaways

**Deletion verification is the ability to demonstrate with scoped evidence that a deletion policy executed properly across identified data, stores, and access paths—not merely a successful HTTP response or a blanket "permanently deleted" banner.** Checks must distinguish **logical delete, physical purge, access revocation, cryptographic erasure, retention expiry, and copies outside control**.

In the `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION` module, the core workflow is **verify request and purpose → inventory sources, copies, lineage, and retention exceptions → build per-target deletion plan → execute idempotently under proper authority → verify postconditions across DB, object versions, caches, indexes, warehouses, queues, and vendors → reconcile backups/restores against resurrection → persist safe evidence → surface PARTIAL/UNKNOWN when incomplete → track deadlines, retention, and re-verification**.

A well-engineered system **never generates extra raw copies to prove deletion**, never deletes required records mistakenly, never hides uninspected stores, and never reports complete prior to satisfying mandatory conditions. Whenever external copies or immutable archives remain unverifiable, conclusions must clearly state **where checks ran, by which method, when, and what limitations persist**.

**Guiding references:** NIST Privacy Framework and data lifecycle/minimization principles; NIST SP 800-88 on media sanitization and current updates; OWASP Authorization, Logging, and Data Protection Cheat Sheets; official PostgreSQL documentation on MVCC/WAL/backups/replication; active cloud provider documentation on object versioning/lifecycle; Kafka event/compaction semantics; cache/CDN/search/index APIs; and Spring Boot/Spring Data for integration. SQL, Java, JSON, YAML, Mermaid examples, synthetic IDs, states, and deadlines in this lesson are **for training only** and do not constitute production deletion engines, sanitization certifications, or legal determinations. Align software versions, contracts, retention/holds, access controls, operational procedures, and applicable obligations prior to deployment.
