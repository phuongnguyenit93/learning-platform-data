# Hard delete — Permanent Data Deletion Within Controlled Scope and Lifecycle

## 1. What is Hard Delete?

**Hard delete** is the operation of removing a record or object from the active storage system, rather than merely marking it as "deleted" or hiding it from the user interface. In applications, this term usually refers to executing a `DELETE` statement in a database or deleting an object in storage.

Key point: **deletion from the active database does not mean the data has instantaneously disappeared from all physical copies, logs, backups, indexes, or other receiving systems**. A successful SQL statement is evidence within the scope of the corresponding transaction and table, not proof of universal physical erasure.

In the `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION` module, the **Data deletion** chapter links hard delete with data inventory, classification labeling, purpose limitation, retention, copy protection, test data, and data subject rights. Deletion must be **under valid conditions, for the right subject, at the right storage locations, and provable through evidence** without generating additional sensitive data in audit records.

For example, deleting `customers` in the DB while ignoring `support_tickets`, `search_documents`, `export_files`, `analytics_events`, and `backup_snapshots` is an incomplete deletion across the system as a whole. Conversely, deleting invoices as well just because a profile deletion was requested may also be wrong if invoices must be validly retained.

### 1.1. Learning Objectives

After this lesson, learners can:

1. Distinguish soft delete, hard delete, purge, anonymization, and crypto-erasure.
2. Determine deletion scope by subject, verified aliases, tenant, record, field, and data recipients.
3. Verify retention/hold/authorization before irreversible operations.
4. Delete relational rows accurately with guards, FKs/cascades, and transactions.
5. Explain why PostgreSQL MVCC, WAL, `VACUUM`, and replicas do not equate to secure wipe.
6. Handle object versions, indexes, caches, CDC, warehouses, logs, and file exports.
7. Evaluate the role of backups and restore gates when immediate erasure is infeasible.
8. Design distributed deletion workflows, outboxes, idempotency, and reconciliation.
9. Build audits and tests that truthfully prove per-target statuses.
10. Practice with policy YAML, SQL/pseudocode, and multi-tenant scenarios.

## 2. Comparing Deletion and Data-Reduction Concepts

| Mechanism | Behavior | Does Not Automatically Prove |
|---|---|---|
| **Soft delete** | Sets `deleted_at`/`is_deleted`; data remains in storage | Physical record deleted |
| **Hard delete** | Deletes row/object from logical active store | WAL, backups, and replicas are gone |
| **Purge** | Cleans up datasets/copies per retention and scope | Locations outside inventory are covered |
| **Tombstone** | Minimal marker preventing re-ingestion/recovery | No personally linkable data remains |
| **Crypto-erasure** | Removes decryption keys per design | No plaintext or other key backups exist |
| **Masking/redaction** | Removes/obscures values in an output | Source data deleted |
| **Pseudonymization** | Replaces direct IDs with references | Truly anonymized |
| **Anonymization** | Transforms data to reduce identifiability per threat model | Impossible to infer under all circumstances |
| **Archive** | Moves less-used data elsewhere for valid retention | Archiving is deletion |
| **Backup expiration** | Deletes snapshots on DR schedule | Active DB deleted the record at the same time |

### 2.1. Soft Delete Can Be a Step, Not the Final Result

~~~sql
UPDATE customer_profiles
SET deleted_at = CURRENT_TIMESTAMP
WHERE tenant_id = :trusted_tenant
  AND profile_id = :authorized_profile;
~~~

This is still **soft delete**. It can help temporarily stop serving the profile while reviewing dependencies and legal holds. While the record remains in the DB, **do not mark `hard_delete_verified`**.

### 2.2. "Permanent Deletion" Must Have Boundaries

Execution reports must specify:

- Which storage, keys/versions/record scopes were deleted?
- Which queries/APIs verified this?
- Which copies have separate lag/retention?
- Can backups/DR restore old copies and how is that blocked?
- Which vendors remain pending?
- Which holds or obligations require retaining part of the data?
- Which targets does the final conclusion cover?

A single `DELETE 1` or HTTP `204 No Content` is insufficient to claim "deleted everywhere."

## 3. Triggering Hard Delete Requests by Purpose and Retention

Valid triggers may include: retention expiry, purpose completion, verified data subject request, cleanup of mistakenly collected data, deletion of staging copies after ETL, export file cleanup, test environment teardown, termination of a provider integration, or removal of a copy no longer needed.

### 3.1. Questions Before Deleting

1. **Who is requesting?** Have identity and deletion authority been verified?
2. **What is being deleted?** Which subject/tenant/records/fields/copies?
3. **Why?** Has purpose ended or retention come due?
4. **Are there retention exceptions?** Legal hold, dispute, obligation, DR?
5. **Where does the data live?** Source, indexes, caches, analytics, queues, object versions, recipients?
6. **What are the dependencies?** Foreign keys, records containing multiple subjects?
7. **Could deletion hit the wrong target?** Unverified identity matches, unclear tenant scope?
8. **When is it done?** What is the evidence and status of each target?

**Classification defines protection**, not automatically a deletion schedule. Data labeled Restricted may still require scoped retention under active obligations; data labeled Internal should not be kept indefinitely once its purpose ends.

### 3.2. One Request Does Not Automatically Delete Every Field

For instance, profile contact info may qualify for hard delete while certain transaction details belonging to recordkeeping remain retained. Identify the **smallest subset** still needed, restrict permissions, and halt out-of-purpose use, rather than keeping the entire profile or deleting everything.

## 4. Scope: Subject, Tenant, Record, Field, and Copies

~~~text
verified subject identity
  +-- tenant A / profile / contact / sessions
  |      +-- orders / invoices / payment references
  |      +-- support tickets / messages / attachments
  |      +-- export objects / search / BI / telemetry
  +-- tenant B / independent memberships and rights
  +-- recipients / vendors
  +-- backups / replicas / archives / queue / DLQ
~~~

### 4.1. Identity Must Be Verified

One person may have multiple IDs/aliases. Distinguish:

- **Verified alias:** reliable grounds showing it belongs to the same subject.
- **Candidate alias:** similar name/email, not yet certain.
- **Shared ID/contact:** household, department, or shared account.
- **Business reference:** order/ticket ID containing data of multiple subjects.
- **Pseudonymous ID:** may still be linkable externally or internally.

Do not merge people merely by phone number or matching name to delete multiple profiles. Deleting another person's record is an integrity incident.

### 4.2. Tenant Isolation

A tenant A account does not automatically grant permission to delete records in tenant B, even with the same email. Scoping must use **trusted tenant context**, never taking `tenant_id` from the request body as proof. If data is shared across tenants, decide based on per-tenant authority and shared-resource policy.

### 4.3. Multi-Subject Records

A ticket can contain information about customers, staff, and third parties. Deleting an entire ticket for one subject may destroy another person's evidence or data. Determine the deletion granularity: field/excerpt, attachment, derived summary, or whole record, along with applicable retention exceptions.

### 4.4. Derived Copies Still Require Evaluation

Hashes, tokens, search documents, embeddings, BI aggregates, or masked data may remain linkable to the subject. Do not assume anonymity just because a name is absent. Determine scope based on linkability, purpose, lineage, and policy.

## 5. Legal Holds, Retention, and Exceptions

| Condition | Handling Direction | Required Safeguard |
|---|---|---|
| Purpose ended and no retention basis remains | Hard delete exact scope | Verify targets |
| Partial retention obligation remains | Retain minimal data matching obligation | Restrict permissions/purpose, review |
| Approved hold | Prevent deletion of held scope | Owner, scope, effective date, release |
| Unverified identity | Pause or review | Avoid erroneous deletion |
| Record in valid active business processing | Defer per policy with review | Do not retain indefinitely |
| Raw staging no longer useful | Clean up early | Do not archive for convenience |
| Backups within DR window | Backup retention + restore gate | Do not claim backups deleted immediately |

### 5.1. Illustrative Hold Metadata

~~~yaml
hold:
  hold_ref: HOLD-TEST-004
  approving_authority: authorized-records-officer
  reason_category: active_case_investigation
  scope:
    asset_ref: commerce.orders
    record_refs: [opaque-order-42]
    evidence_part: approved_subset
  effective_at: 2026-11-30T00:00:00Z
  review_trigger: case_status_review
  release_condition: formal_authorized_release
  access_restriction: case_scoped
  status: active
~~~

This is an internal policy example and does not define any specific country's obligations. Reaching a review date **does not automatically expire a hold** if the workflow has not confirmed release. Upon release, recalculate disposition rather than defaulting to delete or permanent retention.

### 5.2. Do Not Use Holds to Keep an Entire Dataset

If only one document needs preservation, it is not necessarily required to keep every customer address, token, photo, or note. Separate retention units and minimize fields where legally/operationally permitted; store original evidence in an access-restricted zone rather than sharing originals across general systems.

## 6. Per-Target Deletion State Machine

~~~mermaid
flowchart TD
  A["Request / retention milestone"] --> B["Verify identity, scope and authority"]
  B --> C["Check current retention and hold"]
  C --> D{"Eligible?"}
  D -->|"No"| H["Retain/restrict affected scope<br/>with review"]
  D -->|"Yes"| E["Stop new processing and create case"]
  E --> F["Delete active source with guards"]
  F --> G["Propagate to indexes, blobs,<br/>caches, vendors, derived copies"]
  G --> I["Verify each target and reconcile"]
  I --> J{"All required targets verified?"}
  J -->|"No"| K["PARTIAL / PENDING / RETRY"]
  J -->|"Yes"| L["DISPOSITION_VERIFIED<br/>for declared scope"]
  K --> I
~~~

States may include:

~~~text
REQUESTED
IDENTITY_VERIFIED
SCOPE_RESOLVED
RETENTION_HOLD_REVIEW
ELIGIBLE
RESTRICTED_PENDING_DELETE
ACTIVE_DELETED
DOWNSTREAM_PENDING
PARTIALLY_VERIFIED
RETRY_REQUIRED
HOLD_ACTIVE
RETAINED_WITH_REASON
DISPOSITION_VERIFIED
REJECTED_OUT_OF_SCOPE
~~~

`ACTIVE_DELETED` refers only to the source; `DISPOSITION_VERIFIED` applies only to reconciled targets within scope. If a vendor has not confirmed deletion, keep `PENDING_VENDOR_CONFIRMATION` rather than transitioning to completed.

### 6.1. Recheck Before Irreversible Actions

Hold status, authorization, record version, and deletion restrictions can change after initial approval. If changed, pause/review to prevent unauthorized deletion. Do not treat a review from days ago as permanently valid.

## 7. Scoped, Guarded, Transactional SQL Hard Delete

### 7.1. Mistake: Trusting Client-Sent IDs

~~~sql
-- Dangerous example if ID is client-sent without authorization
DELETE FROM customer_profiles
WHERE profile_id = :request_profile_id;
~~~

A hard-to-guess UUID **is not authorization**. You must verify the actor–tenant–record relationship, purpose, and retention.

### 7.2. Safer Illustrative PostgreSQL SQL

~~~sql
BEGIN;

DELETE FROM customer_profiles AS p
WHERE p.tenant_id = :trusted_tenant_id
  AND p.profile_id = :approved_profile_id
  AND p.record_version = :expected_version
  AND EXISTS (
      SELECT 1
      FROM approved_deletion_targets AS t
      WHERE t.tenant_id = p.tenant_id
        AND t.profile_id = p.profile_id
        AND t.deletion_case_id = :authorized_case_id
        AND t.status = 'ELIGIBLE'
  )
RETURNING p.profile_id;

COMMIT;
~~~

`approved_deletion_targets` is an illustrative table populated by a workflow that already verified permissions, scope, holds, and retention. `RETURNING` should return only opaque refs needed for audit, avoiding raw PII. If `DELETE 0`, distinguish idempotent already-deleted, stale version, wrong scope, and hold; never auto-report success without reconciliation.

### 7.3. Transaction Boundaries

A DB transaction can be atomic across tables in the same DB; it **does not automatically roll back** object deletions in storage, indexes, or vendors. Outboxes and distributed orchestrators are needed. Restrict service account permissions to prevent accidental tenant-wide bulk deletion.

### 7.4. API Semantics

`DELETE /profiles/{id}` may return `204` under an idempotent contract even if already deleted, yet the backend must still hold accurate scoped evidence. Do not let error/status differences inadvertently disclose whether a profile exists in another tenant if the threat model requires preventing enumeration.

## 8. Foreign Keys, Cascades, and Dependencies

One schema diagram:

~~~text
customers
  +-- addresses
  +-- sessions
  +-- notification_preferences
  +-- orders
       +-- order_items
       +-- invoices
  +-- support_tickets
       +-- messages / attachments
~~~

| Relationship | Effect | Risk |
|---|---|---|
| `ON DELETE CASCADE` | Deletes children with parent | May delete evidence requiring retention |
| `ON DELETE RESTRICT/NO ACTION` | Blocks deletion while references remain | Needs handling plan |
| `ON DELETE SET NULL` | Clears FK | Child row may still contain identifying info |
| Explicit per-table deletion | Controls scope by asset | Easy to miss new schemas |
| Separate retained evidence | Preserves needed part | Mappings and permissions must be protected |
| Pseudonymize relation | Reduces identifiability in retained part | Not itself anonymization |

### 8.1. Deleting in Proper Dependency Order

Do not apply unconditional `CASCADE` to invoices/legal records when deleting only a profile. Build a per-asset deletion plan distinguishing deletable contacts/sessions from validly retained accounting evidence. Database FKs protect referential integrity, but **do not understand purpose and retention**.

### 8.2. ORMs and Bulk Deletes

In Spring/JPA, certain bulk operations/native SQL can bypass ORM-level entity callbacks/cascades. Therefore, do not place all object storage cleanup inside an entity callback assuming every deletion path invokes it. `@Transactional` guards a single DB transaction, not automatic synchronization with cloud/objects/queues. Test repositories against **real schemas and drivers**.

## 9. PostgreSQL MVCC, VACUUM, WAL, and Limits of "Physical Wipe"

### 9.1. DELETE and MVCC

PostgreSQL uses **Multi-Version Concurrency Control (MVCC)**. After a `DELETE` transaction commits, deleted rows are no longer visible to new transactions per visibility rules, yet old tuples may remain on heap pages until cleaned up and reused; long-open snapshots can delay reclamation.

### 9.2. VACUUM Is Not Universal Secure Erasure

`VACUUM` cleans dead tuples/reclaims reusable space inside the DB. `VACUUM FULL` rewrites the table with cost and locks; **neither should be treated as proof that all bytes in WAL, snapshots, backups, replicas, or underlying storage were overwritten**. Do not force `VACUUM` indiscriminately at the expense of availability just to claim compliance.

### 9.3. WAL, Replication, and Physical Backups

A deleted row can have historical data in:

- WAL within retention.
- Physical backups / base backups, database dumps.
- Lagging replicas or older snapshots.
- Replication/CDC sinks that already received the record.
- Block storage snapshots or recovery images.
- Downstream audit/logging and analytical tables.

Document **logical deletion** and **backup/physical retention** separately rather than conflating them.

### 9.4. Partition Deletion

`TRUNCATE` or dropping a partition can be efficient if **all data in the partition** is eligible and free of holds. A partition mixing tenants or records with different deadlines cannot be dropped simply because some records came due. Reconcile grain, partition boundaries, and retention policies.

### 9.5. Long Transactions

Long-running transactions or replica lag can affect visibility and cleanup. Monitor operational health and SLAs, keeping hard-delete conclusions strictly within verifiable bounds.

## 10. Object Storage, Attachments, and Versioned Data

### 10.1. Object Versions / Delete Markers

In a versioned bucket, deleting an object without specifying a version may **only add a delete marker**; noncurrent versions persist per policy. Understand storage provider semantics and reconcile each eligible version.

~~~text
resolve approved object references
  -> evaluate hold/retention per object version
  -> list current + noncurrent versions when supported
  -> delete eligible versions
  -> verify version status and replicas
  -> record result with evidence
~~~

If an object lock/WORM obligation applies, do not break the lock against policy; status must be `RETAINED_WITH_REASON` or `PENDING_HOLD_RELEASE`.

### 10.2. Object Keys and Metadata

Filenames, object keys, tags, URLs, and properties can contain emails/identifiers. Deleting payload while retaining metadata in inventory/search does not mean personal data is gone. Use opaque keys, clean up metadata when justified, and avoid recording sensitive raw object paths in audits.

### 10.3. CDNs, Links, Downloaded Files

Revoking a presigned URL or deleting the current object does not prove the file vanished from CDN/browser/device/vendor copies. Cache invalidation and recipient reconciliation may be needed; downloaded copies outside managed control have verification limits.

### 10.4. Deletion Permissions

Separate permissions for `list scoped versions`, `delete eligible objects`, `read sensitive contents`, and `modify retention lock`. A policy-driven deletion worker does not necessarily need to read all payloads, and a storage admin should not automatically have permission to lift legal holds.

## 11. Caches, Search Indexes, and Materialized Read Models

| Target | What May Remain | Mitigation |
|---|---|---|
| Redis/application cache | JSON profile/session | Targeted invalidation and TTL |
| CDN/browser | Downloaded files/API responses | Cache policy and link access |
| Search engine | Document fields, snippets, highlights | Scoped doc delete/update, verify index |
| Materialized view | Records or aggregates | Refresh/incremental cleanup |
| BI/warehouse | Raw or pseudonymous tables | Delete/restrict per lineage/purpose |
| RAG document store | Extracted text, OCR, chunks | Delete documents/chunks, attachments, and caches |
| Vector store | Embeddings and linked metadata | Delete vectors/refs per subject/document scope |
| Export registry | Issued CSV/PDF/XLSX files | Retention and recipient reconciliation |

An index may mark a document deleted and perform segment merges later; never promise immediate wipe of all index bytes. **Absence in search** is one verification layer—search snapshots/backups must also be checked.

### 11.1. Tenant-Scoped Cache Keys

A key `profile:{id}` is insufficient if the same ID can exist across tenants or multiple versions. Invalidation must be scoped appropriately to avoid missing entries or deleting the wrong ones; keys should not include email/phone unnecessarily.

### 11.2. Derived Aggregates

A monthly sum may not identify an individual; a very small group can allow identification via auxiliary data. Do not assume all aggregates can be kept forever or all aggregates must be deleted. Assess linkability, purpose, and source data.

## 12. CDC, Message Queues, DLQs, and Event Data

A row deleted from the DB can still exist in **CDC streams, message brokers, outboxes, dead-letter queues, replay logs**, or consumer read models. Some messages carry only IDs, while many systems transmit emails, phone numbers, JSON payloads, or attachment metadata.

| Target | Where Old Data Can Remain | Control |
|---|---|---|
| Outbox table | Create/update events with full payload | Minimize payload, TTL, and event cleanup |
| CDC snapshot | Pre-deletion subject snapshot | Retention, delete events, and consumer gates |
| Kafka/event log | Segments and compacted logs | Topic retention, tombstone semantics, backups |
| DLQ | Failed messages with raw profile | Quarantine, restricted access, retention |
| ETL staging | Temporary files on object storage | Cleanup and copy inventory |
| Consumer read model | Separate DB of another service | Propagate deletion and verify |
| Event archive | Long-term event history | Separate purpose/hold/label and deletion policy |

### 12.1. Deletion Events Do Not Need Raw Entities

~~~json
{
  "eventType": "customer_data.deletion_requested",
  "deletionCaseRef": "DEL-OPAQUE-0042",
  "tenantRef": "TENANT-TEST-A",
  "subjectRef": "OPAQUE-SUBJECT-0042",
  "policyVersion": "2026-11-30-v1",
  "effectiveScope": ["customer_profile", "search_index"],
  "eventVersion": 1
}
~~~

This is an illustrative event. Opaque refs can still be personally linkable and require retention. Do not resend the full customer profile just so consumers know what to delete.

### 12.2. Tombstones Do Not Automatically Erase All History

In log-compacted streams, tombstones tell consumers to delete records by key. However, compaction happens asynchronously and does not mean segments, backups, snapshots, or raw events vanished immediately. Know each topic's retention and whether consumers can handle deletion events.

### 12.3. Preventing Old Events from Recreating Data

A DLQ might replay a `CustomerCreated` event after the profile was deleted. Consumers must check a **deletion barrier and trusted order/version** before upserting:

~~~text
onCreateOrUpdate(event):
    if deletionBarrierBlocks(event.subjectRef, event.version):
        ignoreAndAuditMinimalMetadata()
    else:
        applyAuthorizedUpdate(event)
~~~

Do not use client-declared timestamps as the sole ordering source. The deletion ledger/tombstone must persist long enough to cover evaluated replay/restore windows, yet also have retention/ownership so linkable IDs are not kept indefinitely.

## 13. Backups and Restore: Active Hard Delete Does Not Erase Past Snapshots

Backups store full DB or object storage snapshots; deleting individual rows from a snapshot may be unsupported by the provider or break recovery integrity. Distinguish **active deletion**, **backup expiration**, and **restore-time exclusion**.

### 13.1. Questions to Answer

1. Which DR purpose, RPO/RTO, and retention apply to the backup?
2. Which snapshots could contain the deleted record?
3. Is selective deletion possible, or only backup expiry/crypto-erasure?
4. Do snapshots carry authorized immutability/holds?
5. Who can restore, and into which environment?
6. Is the deletion/restriction ledger available during restore?
7. How do we prevent re-serving old records during cutover?
8. What scope of responsibility applies to vendor backups/replicas?

### 13.2. Restore Gate

~~~mermaid
flowchart TD
  A["Restore backup snapshot"] --> B["Isolated recovery zone<br/>no public serving"]
  B --> C["Load current deletion ledger<br/>and restrictions"]
  C --> D["Reapply eligible deletes,<br/>ACLs, labels and masks"]
  D --> E["Verify indexes, caches, records<br/>and data integrity"]
  E --> F{"Authorized cutover?"}
  F -->|"No"| G["Quarantine and review"]
  F -->|"Yes"| H["Controlled serving"]
~~~

Never restore an old snapshot to production and open APIs before reapplying deletions/restrictions newer than the snapshot.

### 13.3. Truthful Outcome Reporting

You may state: "Active rows and listed downstream targets have been deleted; backups follow the approved DR schedule with a restore gate preventing deleted data from being served again; snapshot expiration is reconciled per plan." However, this wording **is valid only when architecture and evidence match the description**; it does not replace assessing actual obligations.

### 13.4. DR Tests Must Include Deletion Fixtures

Restore drills should verify that synthetic profiles deleted after a snapshot do not reappear in DB, search, API, caches, or exports. Never copy raw production backups to ungoverned QA for testing.

## 14. Crypto-Erasure and Its Limits

**Crypto-erasure** aims to render ciphertext undecryptable by destroying/invalidating required keys under a defined encryption architecture. It can suit data hard to delete selectively, but **is not an operation that wipes every copy**.

| Check | Why Important |
|---|---|
| Was payload encrypted before every store/replication step? | External plaintext is unaffected by key deletion |
| Is key granularity per-object or shared? | Destroying shared keys loses other data |
| Is the DEK/KEK hierarchy clear? | Must destroy exact decryption capability |
| Do key backups, caches, or escrow exist? | Other key copies can keep decrypting |
| Do decrypted exports exist? | Ciphertext does not represent all copies |
| Are metadata/indexes encrypted? | Identifying info may still remain |
| Is data under a retention hold? | Must not destroy evidence required to be kept |
| Is there key lifecycle evidence? | A 2xx API call does not prove all key copies are gone |

Never crypto-erase a tenant key just to delete one customer if that key also protects invoices that must be kept. Design encryption domains matching deletion granularity from the outset and assess recovery/key escrow.

An accurate report states **crypto-erasure completed in domain X under verified assumptions**, not "hard-deleted all bytes" if ciphertext, metadata, or other plaintext copies remain.

## 15. Distributed Deletion: Outbox, Saga, and Reconciliation

A deletion case may need to handle:

~~~text
case DEL-42
  -> profile DB
  -> sessions DB/cache
  -> search index
  -> object attachments and versions
  -> warehouse/analytics
  -> exports and staging
  -> provider/vendor
  -> backup restore gate
~~~

Each target has its own action, scope, owner, eligibility, attempts, outcome, retries, and verification. There is no atomic transaction across all systems.

### 15.1. Transactional Outbox

~~~text
DB transaction:
  authorize deletion target
  hard-delete eligible source rows
  write minimal outbox event
COMMIT

outbox relay:
  publish event (may be delivered more than once)

target workers:
  idempotently delete scoped data
  verify target-specific outcome
  write status and evidence reference
  retry/reconcile failures
~~~

Do not assume "exactly-once" event delivery. Workers must handle duplicates, lost acknowledgments, and out-of-order events. Avoid calling vendor deletes inside a DB transaction assuming a rollback could undo cloud object deletions.

### 15.2. Prepare Target References Before Losing Mappings

If source rows are deleted before resolving object refs, file IDs, and recipient copies, cleanup references may be lost. Build a minimal **opaque target manifest** beforehand, without copying full raw entities into cases/audits for debugging convenience.

### 15.3. Partial Failure States

| Failure | Status | Handling Direction |
|---|---|---|
| DB commit, search timeout | `SEARCH_PENDING` | Retry/invalidate search serving |
| Object delete result unknown | `OBJECT_UNKNOWN` | Inspect exact version, reconcile |
| Vendor unresponsive | `VENDOR_PENDING` | Follow up per contract |
| New hold recorded | `HOLD_REVIEW_REQUIRED` | Do not delete held portion |
| Slow replica | `PROPAGATION_PENDING` | Wait for apply/check within SLA |
| Backup still retained | `BACKUP_CONTROLLED_RETENTION` | Restore gate and expiration |
| Unregistered copy discovered | `INVENTORY_GAP` | Open lineage review, do not close completed |

### 15.4. Saga Does Not Always Mean Compensation

Hard delete can be irreversible. Never implement a default "if downstream fails, restore the deleted profile"; that can violate the deletion decision. Prioritize preflight checks, idempotency, stop-serving, retries, and reviewing partial outcomes.

## 16. Idempotency, Concurrency, and Performance

### 16.1. Operation Keys

~~~text
delete_operation_key = (
    authorized_case_ref,
    target_system_ref,
    target_entity_ref,
    policy_version
)
~~~

Retries reuse the same operation key for the same target; do not generate a new ID per retry or reuse an ID for a new scope.

### 16.2. Already Absent Does Not Automatically Equal Success

If delete returns 0 affected rows, the target may already have been deleted, have the wrong tenant ID, changed record version, or wrong scope. Distinguish these via case authorization and target evidence; never accept an arbitrary ID and report completed simply because nothing was found.

### 16.3. Version Guards

A record whose owner/retention/hold changes while a worker runs must be re-evaluated. Use expected versions or appropriate locks to prevent TOCTOU; on mismatch, review rather than forcing deletion.

### 16.4. Batch Deletion

Deleting millions of rows can cause long locks, WAL growth, replica lag, and index bloat. Use batch sizes, checkpoints, idempotency, pacing, and monitoring. Never use `TRUNCATE`/drop partition when the range contains ineligible records or records under legal hold.

### 16.5. Dry Run

You can compute target counts/opaque manifests and compare against approval thresholds before deleting. However, matching counts **do not prove correct subjects**; tenant/relationship authorization is still required. Do not put full PII into dry-run CSVs or logs.

## 17. Deletion Ledger and Tombstones: Preventing Resurrection Without Retaining New PII

A deletion ledger should record **enough information to block replay/restore and reconcile**, not archive deleted raw records.

~~~yaml
deletion_barrier:
  case_ref: DEL-OPAQUE-0042
  tenant_ref: TENANT-TEST-A
  resource_ref: OPAQUE-SUBJECT-0042
  resource_type: customer_profile
  policy_version: 2026-11-30-v1
  effective_record_version: 21
  decision_ref: AUTHORIZED-DELETE-42
  status: active_deletion_barrier
  processed_at: 2026-11-30T08:15:00Z
  retention_ref: policies/deletion-barrier
  includes_raw_personal_data: false
~~~

Opaque IDs can still link to individuals; the ledger requires its own access controls, retention, and owner. Tombstone duration must account for the **max replay/backup restore window**, yet not default to permanent. Once all sources capable of re-ingestion expire or equivalent controls exist, review reducing/deleting the ledger.

### 17.1. Record Absence Differs from Deletion Decision

Seeing no row does not prove the record ever existed or was permitted to be deleted. Consumers must not treat absence as permission to recreate from old snapshots. Deletion barriers attach to trusted event versions/ordering.

## 18. Hard Delete Authorization and Separation of Duties

| Role | Responsibility | Not Permitted by Default |
|---|---|---|
| Requestor | Submits in-scope request | Deleting arbitrary profiles |
| Identity reviewer | Verifies subject and aliases | Reading out-of-case data |
| Data owner | Reviews purpose/retention | Bypassing holds |
| Records/legal | Reviews holds and exceptions | Using payloads outside purpose |
| Orchestrator | Coordinates approved case | Expanding target list |
| DB worker | Deletes scoped rows | Unrestricted `TRUNCATE` |
| Blob worker | Deletes eligible object versions | Removing storage retention locks |
| Search/BI worker | Invalidates exact refs | Exporting full raw datasets |
| Auditor | Views evidence metadata | Viewing raw deleted records by default |
| Incident responder | Handles emergencies per authority | Permanent break-glass |

Verify permissions across requests, execution, retries, schedulers, and admin tools. Knowing `deletion_case_id` does not grant permission to view/delete. Break-glass requires reason, case, scope, expiry, audit, and post-event review.

## 19. Audit and Evidence: Proving Exact Scope

~~~yaml
deletion_event:
  event_ref: EVT-DEL-0042
  case_ref: DEL-OPAQUE-0042
  occurred_at: 2026-11-30T08:15:00Z
  actor_ref: authorized-db-deletion-worker
  tenant_ref: TENANT-TEST-A
  target:
    asset_ref: commerce.customer_profiles
    entity_ref: OPAQUE-SUBJECT-0042
    action: hard_delete_row
  policy:
    id: customer-profile-deletion
    version: 2026-11-30-v1
    approval_ref: APPROVED-DELETE-42
    hold_check_ref: HOLD-REVIEW-42
  execution:
    committed: true
    affected_rows: 1
    verification: absent_from_active_source
  downstream:
    search: pending
    blob_versions: pending
    vendor: review_required
    backup: controlled_retention_restore_gate
  evidence:
    raw_deleted_record_logged: false
    protected_manifest_ref: evidence/DEL-0042
  case_status: partially_verified
~~~

### 19.1. One Piece of Evidence Does Not Prove Everything

| Evidence | Supports Conclusion | Does Not Prove |
|---|---|---|
| DB transaction commit + row absence | Active DB handled | Backups/WAL are gone |
| Object delete/version listing | Targeted object versions handled | CDN/vendor copies are gone |
| Search query/ID check | Index does not serve that document | Search snapshots deleted |
| Backup expiry/restore test | DR control works within scope | Immediate erasure |
| Vendor confirmation | Vendor confirmed specific scope | All subprocessor copies |
| Key destruction evidence | Crypto-erasure within domain | Plaintext/logs outside domain deleted |

### 19.2. Do Not Audit by Copying Full Rows

Full request/response logs, SQL bind values, `RETURNING *`, or exception dumps can copy data meant to be deleted back into SIEMs. Prefer opaque references, counts, outcomes, and evidence pointers. If justified original evidence is required, use a separate access- and retention-restricted store, not default logs.

### 19.3. Truthful Statuses

Separate `ATTEMPTED`, `ACTIVE_DELETED`, `TARGET_VERIFIED`, `BACKUP_RETENTION_PENDING`, `VENDOR_PENDING`, `RETAINED_WITH_REASON`, and `NOT_VERIFIABLE`. Do not collapse everything into `COMPLETED` merely because HTTP returned 2xx.

## 20. Export Files, QA, Logs, and AI/RAG

### 20.1. Commonly Forgotten Copies

- Generated CSV/XLSX/PDF exports sent to recipients.
- Data mart / raw warehouse tables.
- QA/test snapshots from production.
- Search snippets, OCR/text extraction, RAG chunks, embeddings, vector metadata.
- AI tool prompt/response logs and evaluation datasets.
- APM traces, SIEM, debug logs, email/chat attachments.
- Temporary files, orphan staging, local downloads, and vendor backups.

### 20.2. AI "Forgetting Data" Cannot Be Inferred from Deleting One Vector

Deleting documents/chunks/embeddings from a retrieval store removes data from that RAG source. However, if information entered training/fine-tuning/model providers or logs, separate workflows and honest verification of true limits are needed. Do not claim a foundation model "unlearned" data just because a vector record was deleted.

### 20.3. QA/Test Uses Synthetic Data

A production dump copied to QA can retain records already deleted in production. Prefer synthetic fixtures; exceptions using real data require inventory/retention/access controls and deletion-decision synchronization. Never drop production backups into ungoverned QA to test deletion.

### 20.4. Partners and Received Copies

Valid recipients may have different retention schedules. When requesting deletion, maintain a recipient register, contract, confirmation, and onward transfer review. Never report deleted everywhere while a vendor is pending or holds copies beyond verifiable reach.

### 20.5. Logs May Carry Separate Obligations

Certain audit/security records must be kept under valid grounds, yet that does not permit retaining full raw request bodies/PII indefinitely. Define purpose, retention, redaction/field minimization, and real linkability per log type.

## 21. Policy as Code: Declaring Hard Deletion by Asset and Retention

A deletion engine needs policies explaining **what data to delete, when, what to exclude, who approves, and where to verify**. The YAML below is an **illustrative DSL** only, not ready-to-run product configuration.

~~~yaml
data_deletion_policy:
  id: customer-profile-hard-delete
  version: 2026-11-30-v1
  owner: privacy-data-governance
  asset_ref: commerce.customer_profiles

  purposes:
    - account_service
    - approved_customer_support

  triggers:
    - verified_data_subject_request
    - approved_retention_milestone
    - authorized_duplicate_cleanup

  authorization:
    require_verified_subject_scope: true
    tenant_isolation: required
    deletion_action: customer_profile.delete_scoped
    required_case_ref: true
    unverified_alias_behavior: withhold_for_review

  eligibility:
    purpose_review: required
    current_retention_check: required
    active_hold_check: required
    unresolved_ownership: review
    hold_effect: retain_affected_scope_only
    recheck_before_irreversible_action: true

  source_action:
    mode: hard_delete
    scoped_where_fields:
      - tenant_id
      - profile_id
    optimistic_version_check: required
    transaction_outbox: required
    raw_row_logging: prohibited

  related_data:
    delete_when_eligible:
      - customer_addresses
      - sessions
      - notification_preferences
    review_separately:
      - orders
      - invoices
      - support_tickets
      - payments

  downstream_targets:
    - target_ref: customer-search-index
      action: delete_scoped_document
      verify: authorized_query_absence
    - target_ref: customer-object-attachments
      action: delete_eligible_versions
      verify: version_inventory
    - target_ref: customer-warehouse-copies
      action: delete_or_restrict_as_applicable
      verify: scoped_row_and_copy_checks
    - target_ref: approved-recipients
      action: request_delete_or_restriction
      verify: recipient_confirmation_if_available

  backup:
    policy_ref: policies/production-dr-retention
    restore_gate: reapply_current_deletion_barrier
    instant_selective_backup_delete_claim: prohibited

  execution:
    idempotency_key_fields:
      - deletion_case_ref
      - target_ref
      - entity_ref
      - policy_version
    retries: controlled
    unknown_result: review_or_reconcile
    partial_failure_status: partially_verified
    batch_limit_ref: policies/scoped-deletion-batch

  audit:
    record_policy_version: true
    record_actor_and_approval_refs: true
    record_per_target_outcomes: true
    record_raw_deleted_payload: false
    ledger_retention_ref: policies/deletion-evidence

  completion:
    definition: all_required_targets_verified_or_explicitly_excepted
    unresolved_target_must_be_reported: true
    reviewer: authorized-data-protection-owner

  review_on:
    - source_schema_changed
    - new_derived_copy
    - new_recipient_or_processor
    - changed_retention_or_hold_policy
    - backup_or_storage_versioning_changed
    - new_search_or_ai_index
~~~

### 21.1. Do Not Turn Policy Into "Delete Everything with the Same Customer ID"

Assets `orders` and `invoices` may have different retention than profiles. Applicable rules must be evaluated individually; `review_separately` is not indefinite delay—it must lead to a decision with an owner and deadline.

### 21.2. No Single Deletion Deadline Across All Countries/Industries

Retention, DSAR/subject-rights, and evidence obligations depend on applicable systems/jurisdictions. Do not invent "all customers must be hard deleted in X days" without an official policy source; YAML should reference approved policy registries.

### 21.3. Unknown/Error Does Not Equal Eligible

If the hold registry is offline, identity mapping is unclear, or a target cannot be verified, the engine should not fall back to "delete all" or report full success. Data serving can be restricted and flagged for review depending on obligations/risk.

## 22. Hard-Delete Orchestrator Pseudocode

### 22.1. Request and Verification Step

~~~text
function requestDeletion(request, authenticatedActor):
    assertAuthenticated(authenticatedActor)

    authority = authorizeDeletionRequest(
        actor=authenticatedActor,
        subjectOrAsset=request.targetRef,
        requestedAction=request.action,
        purpose=request.purpose
    )
    if authority.denied:
        return safeDeniedReceipt()

    subject = resolveVerifiedSubjectAndAliases(
        request.targetRef,
        trustedScope=authority.scope
    )
    if subject.hasUnverifiedCriticalMatches:
        return reviewRequiredReceipt()

    policy = loadEffectiveDeletionPolicy(subject.assetTypes)
    retention = evaluateCurrentRetention(subject, policy)
    holds = evaluateCurrentLegalHolds(subject, policy)

    case = createDeletionCase(
        actorRef=authenticatedActor.opaqueRef,
        subjectRef=subject.opaqueRef,
        approvedScope=authority.scope,
        policyVersion=policy.version,
        retentionDecision=retention,
        holdDecision=holds
    )

    if not eligibleForDeletion(case):
        markRetainedOrRestrictedWithReason(case)
        return minimalCaseStatus(case.id)

    manifest = enumerateKnownTargetsAndOwners(
        subject,
        approvedScope=case.scope,
        withoutCopyingFullSensitivePayload=true
    )

    attachProtectedTargetManifest(case, manifest)
    restrictNewProcessingAsApproved(case)
    enqueueDeletionOrchestration(case.id)
    return minimalCaseStatus(case.id)
~~~

This is **architectural pseudocode**, not Spring Boot/JPA code. `resolveVerifiedSubjectAndAliases` must rely on valid identity evidence, never merging candidates arbitrarily. `enumerateKnownTargetsAndOwners` requires a maintained data map/copy register.

### 22.2. Source Deletion with Revalidation and Outbox

~~~text
function deleteActiveSource(caseId):
    case = loadAuthorizedCase(caseId)

    revalidateCaseAuthorityAndScope(case)
    revalidateRetentionAndHold(case)

    with databaseTransaction():
        targets = lockApprovedEligibleTargets(case)
        assertRecordVersionsUnchanged(targets)

        result = deleteOnlyScopedRows(targets)

        writeMinimalOutboxEvent(
            caseRef=case.id,
            policyVersion=case.policyVersion,
            affectedResourceRefs=result.opaqueRefs
        )

        recordSourceOutcomeWithinTransaction(
            caseId,
            affectedCount=result.count,
            status="ACTIVE_DELETION_COMMITTED"
        )

    return sourceOutcomeReceipt(caseId)
~~~

Do not emit full deleted entities into outboxes/logs. Workers or relays process downstream after the transaction, with clear semantics and idempotency.

### 22.3. Per-Target Downstream Deletion

~~~text
function runTargetDeletion(caseId, targetRef):
    case = loadDeletionCase(caseId)
    target = loadTargetManifestEntry(case, targetRef)

    assertTargetStillWithinApprovedCaseScope(case, target)
    revalidateHoldBeforeIrreversibleAction(case, target)

    operationKey = stableIdempotencyKey(
        case.id, target.ref, target.entityRef, case.policyVersion
    )

    outcome = targetAdapter.deleteEligibleData(
        targetRef=target.ref,
        resourceRef=target.entityRef,
        operationKey=operationKey,
        expectedVersion=target.expectedVersion
    )

    if outcome.unknownOrRetryable:
        markPendingAndScheduleReconciliation(case, target)
        return

    verified = targetAdapter.verifyDeletion(
        targetRef=target.ref,
        scope=target.authorizedScope
    )

    recordTargetOutcome(
        caseRef=case.id,
        targetRef=target.ref,
        outcome=outcome,
        verification=verified,
        rawPayloadExcluded=true
    )

    if verified:
        maybeAdvanceCaseStatus(case.id)
    else:
        markTargetPending(case.id, target.ref)
~~~

### 22.4. Closing a Case Under Proper Conditions

~~~text
function finalizeDeletionCase(caseId):
    case = loadDeletionCase(caseId)
    all = fetchTargetOutcomes(case.id)

    if all.requiredTargetsVerified
       and all.retentionExceptionsExplicitlyRecorded
       and all.restoreGuardsActive
       and all.unknownTargetInvestigationsClosed:
        markVerifiedForDeclaredScope(case.id)
    else:
        keepPartialOrPendingState(case.id)

    return minimalScopedStatusReceipt(case.id)
~~~

Note: backup retention exceptions, pending vendors, and unknown copies can prevent confirming **total deletion**. If the business allows closing the active portion with documented exceptions, the status name must clearly reflect that distinction rather than using a misleading generic status.

## 23. Testing Hard Delete from Source to Copies

### 23.1. Test Matrix

| Test | Scenario | Expectation |
|---|---|---|
| Authorized | Subject verified, profile eligible | Exact active row deleted |
| Unauthorized | Actor requests deletion of another's profile | Denied, no metadata leaked |
| Cross-tenant | Tenant A user submits Tenant B ID | Tenant B untouched |
| Shared contact | Two users share one phone number | No wrong deletion |
| Candidate alias | Uncertain name/email match | Review, no auto-merge |
| Multi-subject record | Ticket involves multiple people | Decided by scope and retention |
| Active hold | Invoice under hold | Held portion not deleted |
| Hold just changed | Worker runs after stale review | Revalidates, pauses if needed |
| Hold released | Hold lifted | Recalculates disposition per policy |
| Retention not due | Record still has retention obligation | Restrict/retain, no hard delete |
| No remaining purpose | Staging data past TTL | Cleaned up and verified |
| Soft vs. hard | `deleted_at` set while row remains | Not reported as hard delete verified |
| WHERE missing tenant | SQL scope test | Test must block/fix |
| Optimistic version mismatch | Record changed between request and delete | Record of different version not deleted |
| FK cascade | Child invoice has retention | Not deleted outside authority |
| FK restrict | Parent delete blocked by FK | Case pending/review, no falsified success |
| SQL transaction rollback | Mid-transaction failure | Source not marked committed |
| ORM bulk operation | Native/bulk delete bypasses callback | Downstream cleanup still gets event/outbox |
| DB row absence | Deletion succeeds | Row not served in active source |
| PostgreSQL WAL | DELETE committed | Does not claim WAL bytes wiped |
| Replica lag | Replica has not applied event | Propagation pending status |
| Partition mixed scopes | Partition contains held records | Entire partition not dropped |
| Object current version | Storage versioning on | Noncurrent versions reviewed |
| Object lock | File under retention lock | Hold not bypassed |
| Object deletion timeout | Result unknown | Reconciles exact object/version |
| Cache key | Multiple tenants/versions | Invalidation matches scope |
| Search index | Document deleted in DB | No longer appears in authorized search |
| Search snapshot | Index backup still has old version | Separate restore gate/retention |
| CDC replay | Old event arrives after delete | Deletion barrier prevents recreate |
| DLQ | Raw message replayable | Cleanup and replay authorization |
| Warehouse | Raw tables still hold subject | Delete/restrict per lineage |
| Analytics aggregate | Small group allows inference | Output linkability reviewed |
| Vector store | Document chunks + embeddings | In-scope components deleted |
| AI model training | Data previously sent to provider | Does not claim unlearning from vector deletion alone |
| Production copy in QA | Old test snapshot | QA enforces deletion/lifecycle controls |
| Backup restore | Pre-deletion snapshot | Barrier reapplied before production serving |
| Backup expiry | Snapshot within DR window | Status reported accurately |
| Crypto-erasure shared key | Key used across many records | Out-of-case data not broken |
| Crypto-erasure key copies | Key backup remains | Not reported irrevocably erased |
| Vendor pending | Recipient has not confirmed | Not reported disposed everywhere |
| Concurrent deletion | Two workers on same target | Idempotent, no wrong scope |
| Failed outbox publish | DB committed, event unsent | Relay/reconciliation completes |
| Audit raw content | Error deleting fake PII | Logs contain no synthetic secrets |
| Deletion after restore | Old snapshot re-ingests record | Gate blocks before serving |
| Tombstone expiry | Event retention considered | Barrier not deleted prematurely |
| Performance | Large batch deletion | Does not lock system past threshold |
| Case closure | Target remains unknown | Does not confirm full verified |

### 23.2. Invariant Tests

~~~text
for each deletion_case:
    assert requester_and_scope_were_verified()
    assert current_retention_and_holds_checked()
    assert target_manifest_is_scoped_and_versioned()

for each deleted_source_row:
    assert tenant_and_record_guard_were_enforced()
    assert transaction_outcome_is_recorded()
    assert no_full_deleted_payload_in_audit()

for each downstream_target:
    assert target_has_explicit_state()
    assert absence_is_verified_for_claimed_scope()
    assert unknown_or_pending_is_not_marked_verified()

for each backup_restore:
    assert current_deletion_barriers_applied_before_serving()
    assert current_acl_classification_restored()

for each deletion_response:
    assert claimed_completion_matches_evidence()
~~~

These are desired invariants, **not directly executable code**. A single integration test cannot prove every copy on the internet; verification scope and limits must be documented.

### 23.3. Test with Synthetic Fixtures, Never Production PII

~~~yaml
fixture:
  tenant_a:
    subject_ref: SYNTHETIC-SUBJECT-A
    profile_ref: PROFILE-A-001
    orders:
      - ORDER-A-001
    attachment_ref: synthetic-attachment-a
  tenant_b:
    subject_ref: SYNTHETIC-SUBJECT-B
    profile_ref: PROFILE-B-001
  test_conditions:
    - active_hold_on_order_a
    - old_backup_contains_profile_a
    - dlq_contains_old_create_event_a
    - search_document_for_profile_a_exists
    - vendor_response_pending
  expected:
    - tenant_b_untouched
    - profile_a_deleted_when_eligible
    - held_order_a_preserved_restricted
    - delete_barrier_blocks_old_event
    - backup_restore_gate_excludes_profile_a
    - vendor_pending_reported_truthfully
~~~

Fixtures contain fake data only. If a test genuinely requires real data per business need, obtain separate approval and protection; never put raw production dumps in repositories/CI.

### 23.4. Concurrency and Idempotency Tests

Run two deletion workers on the same case; only one logical outcome takes effect, no out-of-scope deletions occur, and outbox/retries create no extra targets. Test real transaction isolation, expected versions, and idempotency stores rather than mocking a single process.

### 23.5. Time Boundary Tests

Evaluate timezones/UTC, retention deadlines, legal hold reviews, late-arriving events, backup windows, periodic cleanup, and duplicate requests. Do not let workers compute "expiration" using differing local clocks and delete records prematurely.

## 24. Case Study: Deleting an Account in a Multi-Tenant Commerce Platform

A commerce platform has:

~~~text
customers(
  customer_id, tenant_id, full_name, email,
  phone, address, profile_status
)

orders(
  order_id, tenant_id, customer_id,
  status, completed_at, order_total,
  payment_reference
)

invoices(
  invoice_id, tenant_id, order_id, issued_at,
  invoice_payload_ref
)

support_tickets(
  ticket_id, tenant_id, customer_id,
  description, attachment_ref, assigned_agent_id
)

search_documents(
  document_ref, tenant_id, customer_ref,
  extracted_text, vector_ref
)

export_registry(
  export_ref, tenant_id, purpose_ref,
  recipient_ref, file_object_ref
)
~~~

The platform also has Redis caches, Kafka/DLQ, versioned object storage, a warehouse, DR backups, and shipping partners. A customer has two verified aliases in tenant A and an unverified candidate with the same email in tenant B.

### 24.1. Eight Scenarios

**A — Profile deletion:** Verified subject requests deletion of tenant A profile. Service runs only `UPDATE deleted_at` and reports hard-deleted.

**B — Invoice retention:** An invoice falls under approved retention, while the shipping address no longer needs to be stored.

**C — Cross-tenant alias:** System uses email as the key and intends to delete all matching profiles in tenant B.

**D — Object versions:** Current attachment was deleted, yet a noncurrent version still holds an ID image.

**E — Queue replay:** A create-profile message in the DLQ replays after the active row was deleted.

**F — Backup restore:** DR restores a snapshot predating profile deletion and immediately serves API traffic.

**G — Warehouse/AI:** Search index and RAG document store still contain extracted text and chunks/embeddings linked to the profile; warehouse also holds raw contact rows.

**H — Vendor copy:** An old report was sent to a partner; recipient has not confirmed deletion, yet internal staff plan to close the deletion case as "deleted everywhere."

### 24.2. Learner Tasks

1. For A–H, identify **data category, subject, tenant, purpose, retention/hold, target, and action**.
2. Distinguish soft vs. hard delete outcomes and verifiable scope.
3. Write SQL deleting the profile with trusted tenant and approved case guards.
4. Build the dependency graph for profile–orders–invoices–tickets–attachments.
5. Propose which parts of the invoice must stay and which contact parts can be deleted/restricted per policy.
6. Explain why the candidate alias in tenant B must not be deleted.
7. Design object-version deletion logic, hold reviews, and evidence.
8. Design a deletion barrier blocking CDC/DLQ replays.
9. Describe the restore gate for old backups.
10. Build target manifests for search, RAG, warehouse, exports, and vendors.
11. Write policy YAML covering holds/retention, idempotency, and per-target verification.
12. Propose 12 tests, including at minimum wrong tenant, CASCADE, object versions, retries, backups, and vendor pending.
13. Design audit metadata and a status API containing no raw PII.
14. Write a short ADR comparing row deletion, crypto-erasure, and backup expiry per data store.
15. Propose metrics for backlogs, verified targets, pending copies, and deletion-gated restores.

### 24.3. Reference Solution Guide

| Case | Finding | Decision |
|---|---|---|
| **A** | Soft delete does not equal hard delete | When eligible, delete actual row and verify; report exact source scope |
| **B** | Retaining invoice does not mean retaining excess contact info | Retain minimal evidence, restrict access, delete unneeded fields/copies |
| **C** | Email does not verify cross-tenant identity | Do not delete tenant B; perform identity review |
| **D** | Delete marker does not delete noncurrent versions | Manage all eligible versions and object holds |
| **E** | Data can resurrect on replay | Versioned deletion barrier/tombstone |
| **F** | Backups contain deleted data | Restricted restore + reapply deletion before serving |
| **G** | Derived copies remain linkable to subject | Target-level cleanup and scoped verification |
| **H** | Vendor pending; overstated claim | Keep pending, follow up, and do not report complete deletion |

### 24.4. Recommended Deliverable

A strong submission includes a deletion scope matrix, schema dependency graph, guarded delete SQL, workflow/outbox, backup restore diagram, YAML policy, test matrix, audit event, and **per-target completion table** with truthful statuses.

## 25. Common Mistakes When Implementing Hard Delete

| Mistake | Consequence | Improvement |
|---|---|---|
| Setting `is_deleted=true` and calling it hard delete | Original data remains in DB | Define soft/hard clearly |
| Deleting only in UI | APIs/indexes still serve | Source + downstream reconciliation |
| DELETE by client-supplied ID | Cross-tenant/object unauthorized deletion | Trusted authorization, tenant guards |
| Merging aliases by email | Deletes wrong person | Verified identity graph |
| Unreviewed CASCADE | Deletes invoices/records requiring retention | Dependency + retention review |
| Checking holds only at request time | Mid-job new holds ignored | Revalidate before irreversible action |
| Holding one record holds entire tenant | Over-retention | Exact hold scope |
| Deleting profile loses blob refs | Orphaned attachments remain | Build opaque target manifest first |
| DB transaction = global deletion | Search, blobs, vendors remain | Outbox/saga and verification |
| `DELETE n` = physical wipe | WAL/MVCC/backups remain | Report exact scope, manage retention |
| VACUUM treated as secure erasure | Misstates technical limits | Understand physical storage threat model |
| Deleting only current object | Noncurrent versions persist | Version-aware deletion |
| Removing object lock arbitrarily | May delete evidence under obligation | Hold/retention controls |
| Clearing cache only on frontend | Server/caches/indexes remain | Scoped invalidation |
| Deleting vectors but forgetting raw chunks | AI/RAG retains extracted text | Complete data lineage |
| Deleting active then replaying old message | Profile resurrects | Deletion barrier |
| Tombstones containing full PII | Creates a new sensitive store | Opaque refs and retention |
| Tombstones without expiry | Indefinite identifier retention | Lifecycle review |
| Deleting DR backups arbitrarily | Loss of recoverability | Backup policy and restore gate |
| Restore opens API before reapplying delete | Deleted data reappears | Restricted recovery zone |
| Crypto-erasure on shared key | Loss of out-of-case data | Granular key architecture |
| Deleting key while forgetting plaintext copies | Misstates status | Crypto threat model and copy inventory |
| Non-idempotent retries | Duplicate/wrong deletions and skewed audits | Stable operation keys |
| Skipping record version checks | Deletes data whose policy changed | Version/hold recheck |
| Returning full deleted entity in logs | SIEM re-stores PII | Metadata-only audits |
| QA using production snapshots | Copies ignore deletions | Synthetic data/copy controls |
| Closing case while vendor pending | False completion claim | Per-target evidence |
| Testing only API 404 | Unverified storage/copies | Multi-layer tests |
| TRUNCATE for speed | Out-of-scope deletion | Partition/cohort preflight |
| Ignoring scheduled exports | Old data gets regenerated | Cancel/revalidate jobs |
| Using encryption instead of minimization | Unneeded data persists | Scoped deletion |
| Reporting "deleted all" without inventory | Exceeds provable bounds | Scope-aware completion statements |

## 26. Hard Delete Implementation Checklist

- [ ] Defined deletion goals and distinguished soft/hard, purge, and crypto-erasure.
- [ ] Maintained relevant asset inventory, data map, recipients, and lineage.
- [ ] Verified requester, actor authority, tenant/record scope, and subject identity.
- [ ] Distinguished verified aliases from unverified candidates.
- [ ] Reviewed retention/purpose/holds before confirming eligibility.
- [ ] Holds have authority, scope, review triggers, and release workflows.
- [ ] Not keeping every field just because one piece of evidence remains under obligation.
- [ ] Built minimal target manifest before deleting references.
- [ ] Separated deletions of profiles, orders/invoices, attachments, and sessions by dependency.
- [ ] SQL includes trusted tenant, approved case guard, and expected version where needed.
- [ ] Reviewed FK cascades/restricts and ORM bulk operations.
- [ ] DB transactions are not treated as atomic across storage/vendors.
- [ ] Implemented outbox and idempotent downstream workers/reconciliation.
- [ ] Every target has owner, action, status, evidence, and retries.
- [ ] Handled PostgreSQL MVCC/WAL/VACUUM within exact scope; no instant secure wipe promises.
- [ ] Implemented version-aware object deletion without breaking immutable retention.
- [ ] Caches/search indexes/materialized views invalidated and verified.
- [ ] CDC, queues/DLQs, and event stores have deletion barriers against replay.
- [ ] Warehouses, analytics, and derived data reviewed for linkability/purpose.
- [ ] AI/RAG raw docs, chunks, OCR, embeddings, and prompt logs inventoried.
- [ ] File exports/staging and production copies in QA have lifecycles.
- [ ] Vendor/recipient copies have follow-up workflows and truthful statuses.
- [ ] Backups retained under DR policy have restore gates and tests.
- [ ] Crypto-erasure chosen only after evaluating domain/key copies/plaintext.
- [ ] Batching, long transactions, WAL growth, and replica lag monitored.
- [ ] Deletion cannot be broadened by client-supplied IDs/tenants.
- [ ] Workers lacking context/hold policies pause/review rather than auto-deleting.
- [ ] Tombstones/ledgers store minimal metadata and have retention.
- [ ] Audits contain no full deleted rows, credentials, or raw PII.
- [ ] `404`/`204` or `DELETE` counts are not treated as system-wide proof.
- [ ] Tested cross-tenant, FKs, holds, idempotency, retries, versions, and backup restores.
- [ ] Tested downstream search/BI/AI/caches/vendors within permitted scope.
- [ ] Statuses separate active deletion, pending, retained, and verified.
- [ ] Full deletion cases never closed while mandatory targets stay unknown/pending.
- [ ] Owner reviews triggered when policies, schemas, recipients, backups, or storage change.

**Key takeaway:** *Hard delete* is **a deletion outcome within a defined technical and policy scope**, not merely a `DELETE` statement or an "Delete account" button. A safe design must **verify subject and authority, evaluate retention/legal holds, delete exact records/fields/copies, prevent replay/restore resurrection, and reconcile every target**. In particular, **logical deletion in a database differs from physical erasure in WAL/backups**, crypto-erasure is conditional, and vendor copies or prior downloads have verification limits. The system's responsibility is to **protect the exact scope, report status truthfully, and avoid generating new sensitive copies while proving deletion**.
