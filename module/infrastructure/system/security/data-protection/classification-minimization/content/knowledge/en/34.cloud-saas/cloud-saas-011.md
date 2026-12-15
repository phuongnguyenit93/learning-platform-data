# Cloud Deletion — Deleting Cloud and SaaS Data with Scoped Precision and Proof

## 1. What Is Cloud Deletion?

**Cloud deletion** is the process of **halting processing, deleting, or restricting access to data and copies across Cloud and SaaS services** under an authorized decision, while governing retention, legal holds, secondary copies, recovery paths, and verification state. In practice, an API delete call may erase only a **logical record** or create a **delete marker**, never automatically wiping physical copies across cloud infrastructure.

Within `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`, Cloud deletion fits into the chain **inventory -> classification -> purpose/recipient -> minimization -> retention -> deletion -> protection of logs, backups, copies, and test data**. Cloud environments make this uniquely hard because **data spreads across services with independent versioning, replicas, backups, soft deletes, archives, logs, and admin privileges**—partially controlled by customers and partially by providers.

A hypothetical customer profile might span:

~~~text
Customer request
  -> SaaS application / API
  -> Managed relational database
  -> Object storage: attachments + versions
  -> Search index / cache / CDN
  -> Queue / CDC / event archive
  -> Analytics warehouse / AI vector store
  -> Cross-region replicas / snapshots / backups
  -> External SaaS recipient and its subprocessors
~~~

**Disappearing from an application screen proves nothing about removal across all these locations.** Conversely, not every store should or can be wiped instantly: backups inside recovery retention, records under legal hold, or partner-held copies demand tailored workflows.

### 1.1. Learning Objectives

After this lesson, learners can:

1. Distinguish **application delete**, **logical deletion**, **provider delete**, **physical storage reclamation**, and **crypto-erasure**.
2. Build a data map and lineage across cloud resources and third-party processors.
3. Allocate **shared responsibility** across IaaS, PaaS, managed services, and SaaS.
4. Resolve **tenant, subject, account, region, resource version, purpose, and retention** before deleting.
5. Understand API deletion, async jobs, eventual consistency, object versioning, and snapshots.
6. Design cleanup across managed databases, object stores, caches, queues, analytics, serverless runtimes, logs, and exports.
7. Gate backups and restores so deleted records never reappear.
8. Govern legal holds, deletion windows, and confirmations from providers or SaaS recipients.
9. Build state machines, manifests, audits/evidence, and safe retry/reconciliation pipelines.
10. Write YAML policies, orchestration pseudocode, test matrices, and multi-tenant exercises.

### 1.2. Two Core Principles

- **Delete accurately:** never wipe out-of-scope tenants, records, retained items, or held evidence, and never break legitimate recovery paths.
- **Report truthfully:** claim deletion strictly per verified layer, copy, and proof; explicitly state limits whenever vendors stay pending or backups still persist.

## 2. Varying "Deletion" Tiers in the Cloud

| Tier | Example | What Can Be Claimed | What Remains Unproven |
|---|---|---|---|
| **Hidden in UI** | User no longer sees file | UI hides item | DB row / object erased |
| **Soft delete** | `deleted_at`, recycle bin | Record flagged | Underlying bytes removed |
| **Access revoke** | Revoke ACL/link | Access closed via that path | Copies vanished |
| **Logical delete** | Delete DB row / object key | Resource absent from active view | Snapshots / WAL / replicas wiped |
| **Delete marker** | Versioned object store | Default listing hides key | Noncurrent versions erased |
| **Purge** | Clean versions/expired rows | Eligible objects removed via API | Physical media overwritten |
| **Crypto-erasure** | Destroy domain encryption key | Ciphertext unreadable in key scope | Plaintext exports/logs gone |
| **Provider disposal** | Backend lifecycle aging | Provider executed per state/terms | Every disk sector overwritten |
| **Verified deletion for scope** | Cross-target reconciliation | Named targets passed verification | Zero uninventoried copies anywhere |

### 2.1. Never Rely on HTTP Status Codes Alone

HTTP `200`, `202`, or `204` from a `DELETE` endpoint only means whatever **that specific API contract** defines. `202 Accepted` may mean queued, not executed; `204` may mean hidden from active reads or idempotent acceptance. Consult actual service semantics rather than citing generic HTTP status codes as cloud-wide erasure proof.

### 2.2. Logical Absence Differs from Physical Erasure

In many storage backends, deleting a row or object updates metadata and visibility long before blocks, snapshots, logs, or replicas reclaim space. Customer readability ends sooner than physical reclamation—describe **what is directly verifiable** while tying unobservable layers to **provider mechanics and commitments**.

### 2.3. Deleting Data Is Not Wiping All Identity References

Deletion cases, audit events, and key metadata often keep opaque refs linked to individuals. Give these records explicit purpose, classification, access control, and retention instead of turning the deletion ledger into another full PII archive.

## 3. Shared Responsibility: Who Deletes and Who Proves?

Cloud deletion coordinates **controllers/owners, app teams, cloud platforms, SaaS providers, recipients, and subprocessors**. Exact boundaries depend on service model and contracts—never infer them from the word "cloud."

| Model | Customer Usually Controls | Provider Usually Controls | Must Inspect |
|---|---|---|---|
| **IaaS VM/storage** | Apps, volumes, files, configured keys/ACLs | Physical infra and hardware lifecycles | Disk snapshots, machine images, detached volumes |
| **Managed DB/PaaS** | Rows, schemas, config, supported backups | Storage engine, service ops, managed backups | PITR, snapshots, replicas, log retention |
| **Object storage** | Keys, API-exposed versions, lifecycles, ACLs | Backend storage and replication engines | Versioning, object lock, multipart, replicas |
| **Managed cache/search** | Entries/indexes, TTLs, config | Storage nodes and service snapshots | Persistence, snapshots, warm replicas |
| **SaaS CRM/support** | Records, settings, supported APIs | Internal storage, backups, subprocessors | Recycle bins, purges, exports, deletion terms |
| **Managed AI/analytics** | Datasets, indexes, requests, plan settings | Provider logs and internal retention terms | Prompt retention, training toggles, model outputs |

**Never assume "the provider handles it, so we do nothing."** Operators must identify sources, define scope, invoke proper APIs/clauses, track results, and report candidly.

### 3.1. Minimal RACI Table

| Role | Responsibility |
|---|---|
| Data owner | Decides purpose/necessity and retention scope |
| Privacy/legal/records reviewer | Evaluates retention, subject requests, holds, exceptions |
| Cloud/platform owner | Maps resources, API/backup semantics, IAM |
| Service owner | Halts new writes and purges active app stores |
| Security owner | Governs decrypt/admin rights, evidence, incidents |
| SaaS/vendor owner | Submits requests and tracks contracts/confirmations |
| Deletion orchestrator | Dispatches scoped manifest tasks, retries, reconciles |
| Auditor | Inspects outcomes and evidence within authorized scope |

### 3.2. SaaS Contracts Need Operational Detail

Clauses reading "data is secure" say nothing useful. Clarify **what APIs can delete, recycle-bin windows, backup expiries, subprocessors, retention exceptions, exports, confirmation formats, and contract-exit terms**. Document gaps and seek clarification instead of inventing timelines.

## 4. Multi-Account, Multi-Region, and Multi-Service Data Inventory

One DB record spawns many cloud copies. Prior to deleting, assemble a **scoped copy inventory**.

### 4.1. Questions to Answer

- Which cloud accounts, subscriptions, or projects hold data?
- What are exact resource IDs (not just display names) and owners?
- Which regions, replicas, cross-region backups, and DR accounts are involved?
- Does the data sit in raw, derived, cached, archived, or backup form?
- What classification and approved purpose apply?
- Did an app, pipeline, vendor, or end user spawn the copy?
- What deletion granularity exists: subject, row, object, version, table, or tenant?
- What encryption keys, key scopes, versions, retention rules, legal holds, or locks apply?
- Who holds authority to delete and verify completion?
- Do temporary, CI, test, or debug copies exist outside production?

### 4.2. Illustrative Asset-to-Copy Matrix

| Source Asset | Cloud Copy | Owner | Evidence Needed |
|---|---|---|---|
| `customer_profiles` | Managed DB primary/replica | App/DB owner | Scoped absence / replication state |
| `customer_attachments` | Object versions | Storage owner | Object and version listings |
| `customer_search` | Search index/snapshot | Search owner | Index absence and snapshot policy |
| `session_cache` | Redis/managed cache | App owner | Key invalidation and TTL |
| `customer_events` | Queues/DLQs/archives | Integration owner | Retention and replay barriers |
| `marketing_aggregates` | Warehouse/BI extracts | Analytics owner | Data-mart and export inventory |
| `support_transcripts` | SaaS CRM/exports | Vendor owner | Vendor workflow/confirmation |
| `profile_backup` | DR snapshots/archives | Recovery owner | Backup schedules + restore gate |
| `customer_rag` | Chunks/embeddings | AI owner | Corpus, vector, and cache checks |
| `api_access_logs` | SIEM and log archives | Security owner | Purpose-bound retention/field policy |

### 4.3. An Inventory Does Not Guarantee 100% Discovery

Catalogs, tags, bucket inventories, telemetry, billing, and lineage help uncover assets yet miss manual downloads, ad-hoc uploads, legacy accounts, or external recipients. Track **known vs. unknown scope**, audit blind spots, and avoid absolute claims from partial lists.

### 4.4. Use Safe References

An object key embedding an email or phone stays sensitive. Prefer opaque asset refs in registries and cleanup tickets—never paste signed URLs, full customer names, or raw query rows into tickets.

## 5. Cloud Deletion Varies by Purpose and Data Category

"Wipe everything matching `customer_id`" fails across real systems.

| Data Category | Purpose | Potentially Deletable | Evaluate Preserving |
|---|---|---|---|
| Profile / contact | Account operations | Excess fields, active copies | Fraud/security/retention exceptions |
| Order / invoice | Fulfillment, accounting | Unneeded contact extras | Records under statutory retention |
| Support transcript | Customer care | Out-of-purpose copies/files | Active disputes or holds |
| Diagnostic logs | Security / ops | Excess raw bodies and PII | Minimal audit/security trails |
| Aggregates | Approved analytics | Out-of-scope small-group outputs | Unlinked active-purpose aggregates |
| AI / RAG corpus | Retrieval / model use | Source chunks and feature copies | Approved eval/model needs |
| Backups | DR | Active restore exposure, expired sets | Snapshots under DR/hold policies |
| Temporary exports | One-time transfers | Staging files and URLs | Valid recipient lifecycles |

### 5.1. Classification Does Not Dictate Retention Windows

`Restricted` sets security controls—it says nothing about deleting immediately vs. holding longer. Eligibility rests on purpose, retention, holds, copy types, and obligations; classification governs how data is protected meanwhile.

### 5.2. Strip Sensitive Fields While Keeping Required Records

An invoice under retention may not need detailed delivery addresses inside BI extracts. Keep strictly permitted minimal evidence while deleting excess copies—routing any edits on official retained records through authorized owners rather than altering history casually.

### 5.3. Multi-Tenant Scope Is Mandatory

Shared objects, databases, or encryption keys mix tenants. Deleting by client-provided names, emails, or bucket prefixes risks cross-tenant wipes. Bind deletions to verified tenant/subject mappings, target IDs, and version preconditions.

## 6. Cloud Deletion Workflow from Request to Outcome

~~~mermaid
flowchart TD
  A["Authorized deletion trigger"] --> B["Verify identity, scope and purpose"]
  B --> C["Retention / legal hold / eligibility review"]
  C --> D["Resolve cloud accounts, data map and copies"]
  D --> E["Freeze or reconfigure writers and exports"]
  E --> F["Create scoped, versioned target manifest"]
  F --> G{"Approved for irreversible action?"}
  G -->|"No / Unknown"| H["Restrict and review exceptions"]
  G -->|"Yes"| I["Delete eligible active resources"]
  I --> J["Reconcile object versions, indexes, SaaS and replicas"]
  J --> K["Manage backups and restore barriers"]
  K --> L["Verify per-target outcomes"]
  L --> M{"Required targets resolved?"}
  M -->|"No"| N["Partial / pending / retry"]
  M -->|"Yes"| O["Scoped completion and evidence"]
~~~

### 6.1. Milestones to Track Explicitly

1. **Requested:** intake logged, unverified/unexecuted.
2. **Authorized:** actor, subject, and scope verified.
3. **Eligibility decided:** purpose, retention, and holds evaluated.
4. **Targets enumerated:** known copies and unknown gaps mapped.
5. **Execution committed/acknowledged:** API calls ran per backend contract.
6. **Verification passed:** absence verified on declared targets/layers.
7. **Exceptions/pending:** blocked or unverified targets assigned owners and reasons.
8. **Scope closed:** aggregate state matches evidence without overclaiming.

### 6.2. Never Wipe Mappings Before Building Target Manifests

If a DB row stores blob IDs, SaaS contact refs, or vector keys, deleting that DB row upfront blinds downstream cleanup. Build an access-controlled minimal manifest with opaque refs first (no raw dumps), then execute deletes in dependency order.

### 6.3. While Deletions Execute

Cut off out-of-purpose reads, exports, and caching upfront. Still, **revoking access != deletion**—continue through all scoped copies per policy.

## 7. Managed Databases: Soft Delete, PITR, WAL, and Read Replicas

Managed RDBMS/NoSQL engines govern replication, point-in-time recovery (PITR), snapshots, and write-ahead logs. Logical deletes and physical provider storage lifecycles operate independently.

### 7.1. Tenant- and Case-Scoped SQL Delete Example

~~~sql
-- Illustrative PostgreSQL. Authorization tables/columns are pedagogical examples.
BEGIN;

DELETE FROM customer_profiles AS p
WHERE p.tenant_id = :trusted_tenant_id
  AND p.profile_id = :verified_profile_id
  AND p.record_version = :approved_record_version
  AND EXISTS (
      SELECT 1
      FROM deletion_case_targets AS t
      WHERE t.case_ref = :authorized_case_ref
        AND t.tenant_id = p.tenant_id
        AND t.profile_id = p.profile_id
        AND t.action = 'DELETE_PROFILE'
        AND t.eligible = TRUE
  );

-- In production, write metadata-only outbox/audit records inside the same transaction.
COMMIT;
~~~

This SQL **does not enforce legal holds, caller permissions, FK cascades, or broader policy alone**—reinforce with trusted service and DB controls. `record_version` helps only if monotonically maintained. Always parameterize queries without dynamic string concatenation.

### 7.2. `DELETE` Does Not Wipe Underlying Bytes Immediately

MVCC tuples, WAL logs, replication streams, snapshots, and managed backups retain copies by design. Vacuum/compaction reclaims storage engine space rather than acting as **guaranteed instant physical erasure**. Separate logical absence from storage/backup lifecycles.

### 7.3. Read Replicas and Eventual Consistency

Replicas lag primary commits. When verifying, track **replication lag, read endpoints, and consistency semantics**. Seeing a recently deleted row on a replica may simply indicate propagation delay—or **live leakage through stale read paths** requiring control. Never claim verified while active serving endpoints return data past allowed windows.

### 7.4. PITR, Snapshots, and Restores

PITR restores pre-deletion state. Keep a deletion ledger/checkpoint so restores replay post-snapshot deletions and restrictions before opening production traffic—never serve straight off a restored snapshot.

### 7.5. NoSQL TTLs and Secondary Indexes

NoSQL TTL expiry rarely deletes storage bytes instantaneously; background compaction and global/secondary index propagation follow service rules. Verify actual provider behavior instead of equating `TTL expired` with wiped replicas and indexes.

## 8. Object Storage: Keys, Versions, Delete Markers, Replicas

Object stores house photos, attachments, CSVs, Parquet sets, and model weights. With versioning or retention locks enabled, basic deletes touch only the **current listing**, leaving old versions untouched.

### 8.1. Three Distinct Operations

- **Delete logical key/current object:** hides from default listing or writes a delete marker per API contract.
- **Delete specific version:** targets a pinned version where policies, locks, and APIs allow.
- **Expire versions/replicas/lifecycle:** scheduled asynchronous purges executed by storage backends with independent timing and rules.

Never assume uniform behavior across cloud providers—check **version IDs, object locks, lifecycle rules, replication, multipart uploads, aliases, and snapshots**.

### 8.2. Object Deletion Manifest Example

~~~yaml
object_deletion_target:
  case_ref: DEL-OPAQUE-0042
  cloud_account_ref: approved-account-A
  region_ref: approved-primary-region
  bucket_ref: customer-attachments
  object_ref: opaque-object-42
  subject_ref: subject-opaque-42
  tenant_ref: tenant-opaque-A
  required_actions:
    - restrict_serving
    - enumerate_versions
    - delete_eligible_versions
    - reconcile_replicas
    - invalidate_dependent_caches
  eligibility:
    policy_version: attachment-retention-v3
    hold_review_ref: hold-check-42
    current_version_ref: version-opaque-7
  evidence:
    version_manifest_ref: protected/object-manifest-42
    raw_filename_and_payload_logged: false
~~~

### 8.3. Object Lock and Immutable Retention

Versions under active retention locks or legal holds must not be bypassed without authority. Revoke active serving rights and isolate within scope until lawful release rather than forcing deletion with root credentials.

### 8.4. Replication Follows Independent Rules

Delete markers and version purges replicate differently across clouds and configs. Primary deletion never proves replica cleanup—require target-level confirmation or approved replica inventory checks.

### 8.5. Object Metadata Leaks PII Too

Keys, tags, headers, versions, and access logs often contain emails, names, or paths. Wiping object bodies while leaving identifying metadata exposed violates minimization—use opaque naming upfront.

## 9. Temporary Cloud Resources, Detached Volumes, and Machine Images

Cloud deletion goes beyond DB tables and buckets.

### 9.1. Easily Overlooked Copies

- VM snapshots and machine images holding app secrets or cached DB dumps.
- Attached/detached block volumes and disk snapshots.
- Ephemeral disks, build artifacts, and CI/CD caches.
- Kubernetes PVs, PVCs, CSI snapshots, and container logs.
- Serverless `/tmp`, build layers, deployment bundles, and execution logs.
- Ad-hoc migration or incident DB exports.
- Archived disks from staging/QA runs.
- Data science workspace volumes, notebooks, and artifacts.

Terminating a VM may leave attached volumes, snapshots, or images intact depending on lifecycle flags—inventory at **disk/snapshot/image/workload** granularity.

### 9.2. Test Environments Are Not Exempt

Production snapshots cloned into QA preserve deleted records out of scope. Prefer synthetic data; any approved production-derived testing needs retention, masking, ACLs, copy registries, and deletion sync.

### 9.3. Never Auto-Delete Shared Infrastructure

Volumes, images, or shared stores serve multiple workloads. Deleting by `temporary` or `dev` tags risks data loss—verify owners, dependencies, retention, and expected versions first.

## 10. Managed Caches, Search Indexes, CDNs, and Edge Copies

Records deleted from databases keep serving through outer caching layers.

### 10.1. Caches and Materialized Views

| Layer | Risk | Control |
|---|---|---|
| App in-memory cache | Stale data lingers in other instances | Key/scope invalidation, bounded TTL |
| Managed Redis/cache | Persistence, replicas, snapshots | Scoped invalidation, backup governance |
| Search index | Separately indexed documents | Scoped delete-by-ID + verification |
| Search snapshots | Retains historical indexes | Retention and restore gate |
| CDN edge cache | Files linger across global edges | Purge/invalidation, `Cache-Control`, signed access |
| Browser/mobile cache | Saved on user devices | App logout/wipe controls + honest claim bounds |
| BI/dashboard cache | Stale SaaS extracts | Refresh/invalidation and copy audits |

### 10.2. CDN Purge Differs from Origin Delete

Purging a CDN cache clears edge nodes after propagation while leaving **origin objects** intact; deleting origin objects leaves **edge caches** serving until expiry. Combine **origin deletion + edge invalidation + URL/token revocation** matched to exact architecture.

### 10.3. Scope Cache Keys to Tenants

Never fire unchecked wildcard purges that degrade or disrupt sibling tenants. Derive cache keys with subject IDs from trusted mappings and verify namespace/version isolation.

### 10.4. Never Promise Device Erasure for Downloaded Files

Once a user saves a CSV or image locally, server/CDN wipes cannot guarantee offline device deletion. Managed mobile/client apps may clear local app caches on sign-out per policy, yet **public claims must reflect technical limits**.

## 11. Queues, CDC, Event Archives, and Dead-Letter Queues

Event-driven systems store and replay records after database rows vanish. Include **transit buses and buffers** in deletion designs.

### 11.1. Where Raw Records Persist

| Source | Risk During Deletion | Control |
|---|---|---|
| Transactional outbox | Raw profiles/chunks in events | Payload minimization, retention, cleanup |
| Change Data Capture | Before/after-images hold PII | Retention, downstream deletion maps |
| Message broker/topic | Events sit in topic retention | TTL, compaction, replay policies |
| DLQ | Failed payloads hold intact records | Quarantine, tight ACLs, cleanup |
| Retry store | Scheduled retries reuse old payloads | Cancel or revalidate current authority |
| Event archive | Replays historical state | Restore/replay deletion barriers |
| Stream checkpoints | Offsets/state stores hold data | Version and retention controls |
| Managed event sync | Pushes to SaaS/third parties | Recipient inventory and confirmations |

### 11.2. Keep Deletion Events Minimal

~~~json
{
  "event_type": "data.deletion.requested",
  "event_version": 1,
  "case_ref": "del-case-opaque-42",
  "tenant_ref": "tenant-opaque-A",
  "subject_ref": "subject-opaque-42",
  "resource_types": ["profile", "attachments", "search"],
  "policy_ref": "customer-deletion-v3",
  "effective_record_version": 17,
  "raw_profile_included": false
}
~~~

This event announces a deletion decision without **copying the raw profile**. Opaque IDs stay linkable and require access and retention governance.

### 11.3. Replays Resurrect Deleted Data

~~~text
T0: CustomerCreated(version=1) stored in event archive
T1: CustomerUpdated(version=2)
T2: CustomerDeletionApproved(version=3)
T3: Active profile and search documents deleted
T4: DLQ replay CustomerCreated(version=1)
Risk: consumer writes old profile back into DB
~~~

Consumers require **deletion barriers/tombstones** paired with trustworthy version/causal checks—never rely solely on client timestamps. Retain barriers across evaluated replay/restore horizons without leaving linkable refs unowned indefinitely.

### 11.4. Tombstones and Compaction Differ from Physical Wipe

Log compaction notifies consumers and cleans older segments on schedule, yet older segments, snapshots, and archives can persist meanwhile. Understand exact broker retention, compaction, and backup rules.

### 11.5. Never Drop Shared Topics Blindly

Multi-tenant/multi-purpose topics hold legitimate data for other subjects. Replace blunt topic drops with **scoped consumer suppression, minimal event schemas, retention lifecycles, and policy-aware reprocessing**.

## 12. Logs, Audits, Metrics, Traces, and Control-Plane Records

Cloud deletions often leave traces inside **request logs, APM spans, SIEM indexes, error trackers, provider access logs, and audits**.

### 12.1. Common Exposure Points

- HTTP request paths/queries carrying emails, profile IDs, or signed URLs.
- Diagnostic request/response body dumps.
- SQL bind values, error payloads, `RETURNING *`, or ORM `toString()`.
- Serverless invocation payloads and retry buffers.
- Trace baggage/attributes embedding stable user IDs or contacts.
- Storage access logs capturing identifying object keys.
- Audit records logging actor/resource/region/timestamp.
- Incident tickets/alerts quoting raw matched PII.
- Cold log archives in object storage.

### 12.2. Do Not Blindly Wipe Security Audits

Security/compliance logs serve legitimate purposes and sometimes holds—but never justify hoarding raw request bodies, secrets, or contacts forever. Keep **minimal action-proving fields**, scrub extras upfront or in lifecycle pipelines, and lock down SIEM permissions.

### 12.3. Provider Audit Logs vs. Application Audits

Cloud logs track API calls and IAM principals; application audits track verified subjects, policies/recipients, targets, and outcomes. A cloud `DELETE` log never proves search, backups, or SaaS cleared records. Correlate via opaque **`case_ref`/`operation_ref`** instead of injecting PII into trace tags.

### 12.4. Logging Deletions Without Spawning New PII Copies

Use structured events like:

~~~yaml
cloud_deletion_audit:
  event_ref: EVT-DEL-0042
  case_ref: DEL-OPAQUE-0042
  target_ref: object-opaque-42
  cloud_account_ref: approved-account-A
  tenant_ref: tenant-opaque-A
  action: delete_eligible_object_versions
  policy_version: customer-deletion-v3
  api_result: acknowledged
  verification_state: version_reconciliation_pending
  raw_object_payload_logged: false
  credentials_logged: false
~~~

When provider APIs echo sensitive details in exceptions, **scrub before logging**, saving safe error codes, operation refs, and restricted evidence links.

## 13. SaaS Deletion: Recycle Bins, Retention, and Vendors

SaaS deletes via UI/API frequently interact with recycle bins, audit trails, scheduled exports, search indexes, backups, tenant retention, and subprocessors—many hidden from customers.

### 13.1. Mandatory SaaS Questions

1. Is UI/API delete a soft delete, archive, purge, or async job?
2. Are there recycle bins, recovery windows, or scheduled purges?
3. When does data disappear from tenant search and reporting?
4. How do backup retention, immutability, timelines, and restore gates work?
5. Which subprocessors or cross-region replicas hold copies?
6. Did customer users create exports, BI syncs, or API tokens?
7. How does single-record deletion differ from user/workspace/tenant deletion?
8. What confirmation/certificate/evidence covers the requested scope?
9. What valid retention exceptions apply (holds, security logs, billing)?
10. What blocks deleted records from returning via restores or imports?
11. What contractual terms govern copies and backups upon termination?
12. How do identity mappings/aliases prevent deleting the wrong person's data?

### 13.2. SaaS Deletion Is More Than One API Call

~~~text
Customer's approved deletion case
  -> resolve SaaS tenant and record identifiers
  -> verify right SaaS integration/account scope
  -> disable approved sync/re-import flows
  -> invoke product-specific deletion workflow
  -> poll status / review recycle bin as authorized
  -> verify application-visible absence
  -> record provider confirmation/retention exceptions
  -> manage downstream exports and other vendors
~~~

Never guess vendor behavior from generic names or examples—inspect live product docs, tenant settings, and contracts.

### 13.3. Deleting an Entire SaaS Account Differs from Record Deletion

User accounts often own shared team files, tickets, or invoices. Deleting a user/tenant blindly wipes others' assets; simply revoking login leaves the data untouched in SaaS. Scope **user identity, owned items, shared items, workspaces, and tenants** cleanly.

### 13.4. Provider Confirmation States

| Status | Meaning |
|---|---|
| `REQUEST_SENT` | Dispatched request to provider |
| `PROVIDER_ACKNOWLEDGED` | Provider confirmed receipt |
| `ACTIVE_RECORD_NOT_VISIBLE` | Scoped app/API stops serving record |
| `PROVIDER_DELETE_CONFIRMED` | Provider confirmed delete per terms/scope |
| `BACKUP_RETENTION_EXCEPTION` | Backups age out per published policy |
| `SUBPROCESSOR_PENDING` | Onward processor lacks evidence |
| `NOT_VERIFIABLE` | Layer cannot be directly inspected |
| `RETAINED_WITH_REASON` | Grounded exception preserves subset |
| `CLOSED_FOR_DECLARED_SCOPE` | Transparent disposition reached across targets |

A provider receipt gives contractual/operational assurance—**never physical proof over every disk sector**. State exact boundaries.

## 14. Egress, Exports, BI, and Data Outside the Cloud

Deletions frequently touch copies that already left the active system.

### 14.1. Flows Requiring Review

| Flow | Lingering Copies |
|---|---|
| CSV/XLSX/PDF export | Object staging, email, downloads, SaaS files |
| Scheduled BI report | Reports in BI caches/inboxes |
| Data warehouse unload | Buckets or partner SFTP |
| Webhooks | Downstream consumer storage |
| Batch syncs | CRM, marketing automation, support SaaS |
| AI providers | Prompts, responses, vendor logs per terms |
| Shared links | Downloads completed pre-revocation |
| CDNs | Edge caches or offline client copies |

### 14.2. Revoking Access Does Not Recall Downloaded Files

Disabling signed URLs or share links blocks future grabs while prior downloads persist on endpoints or external tenants. Track **recipient registries, approved exports, TTLs, DLP, deletion notices, and confirmations**, never claiming external erasure absent proof.

### 14.3. Partners May Hold Independent Retention Duties

Contracted processors can retain subsets under valid legal/contractual bases. Verify authority and scope rather than demanding impossible instant wipes or allowing indefinite vendor hoarding. Log confirmed, retained-with-reason, and pending items clearly.

## 15. Backups and DR: Active Deletion Does Not Wipe Historical Snapshots

Cloud backups span volume snapshots, DB PITR, file archives, object versions, cross-region DR replicas, and vendor-managed SaaS backups.

### 15.1. Separate Layered Retention Lifecycles

- **Application/source retention:** operational business lifespan.
- **Backup retention:** approved recovery snapshot lifetime.
- **Key retention:** DEK/KEK versions needed for live backups.
- **Legal holds:** authorized scoped exceptions with periodic reviews.
- **Deletion barrier retention:** suppresses re-import upon recovery.
- **Audit retention:** metadata proving governance decisions—never bulk payloads.

Deleted rows persist legitimately in valid recovery snapshots. Where selective purge is unsupported, combine **controlled retention, tight ACLs, natural backup expiry, and restore gates** rather than claiming instant erasure.

### 15.2. Mandatory Restore Gate for Deleted Records

~~~mermaid
flowchart TD
  A["Old backup/snapshot selected"] --> B["Restore to isolated recovery zone"]
  B --> C["Fetch current deletion, retention<br/>restriction and ACL state"]
  C --> D["Reapply authorized deletes<br/>and held/restricted processing rules"]
  D --> E["Rebuild caches/indexes<br/>under current permissions"]
  E --> F{"Recovery validation passed?"}
  F -->|"No"| G["Quarantine and review"]
  F -->|"Yes"| H["Approve controlled cutover"]
  H --> I["Revoke temporary decrypt grants<br/>and clean staging"]
~~~

Never open production APIs or BI over restored snapshots before reapplying post-snapshot deletions and holds—recovery must never bypass erasure rights.

### 15.3. Synthetic-Data DR Drills

Include **synthetic subject A** in a T0 snapshot, delete A at T1, and restore T0 at T2. Expected: barriers suppress/restrict A prior to opening serving paths, and indexes/exports omit A. Keep raw production dumps out of unapproved QA labs.

### 15.4. Bounded Status Reporting

Accurate statement: "Active DB and listed copies handled/verified; backups inside DR retention remain protected behind restore gates with expiry tracked." Use only where architecture/evidence backs it—never claim "permanently erased from every device" unverified.

## 16. Encryption and Crypto-Erasure in the Cloud

Encryption protects confidentiality when keys stay absent; **it never substitutes for deletion workflows, access control, or minimization**.

### 16.1. Key Hierarchy Layers

- **DEK:** encrypts data/backup objects or domains.
- **KEK:** wraps/protects DEKs inside KMS/HSM.
- **Key ID/version:** tracked in manifests for decryption.
- **Key policy/roles:** govern decryption principals.
- **Key backup/escrow/recovery:** shapes whether decryption can truly be ended permanently.

### 16.2. When Does Crypto-Erasure Apply?

In tightly segmented, verified key designs, destroying a key can render ciphertext unreadable. Even then, verify:

| Requirement | Reason |
|---|---|
| Zero surviving plaintext copies | Destroying keys leaves plaintext exports/logs readable |
| Key unshared with retained records | Avoids breaking availability and valid retention |
| Key backups/caches/escrow covered | One surviving key copy restores full decryption |
| Key destruction confirmed | Disabled or pending-delete != destroyed |
| Matched to exact object/tenant/domain | Granularity determines erasure blast radius |
| Surviving metadata reviewed | Keys, tags, and indexes still leak identity |
| No conflicting legal hold | Avoids destroying preserved evidence |
| Scoped evidence documented | Never claim "physical wipe everywhere" |

### 16.3. Cloud KMS Key Deletion Is Asynchronous

Cloud KMS platforms enforce pending-deletion waiting windows, key version states, and recovery periods. Scheduling key deletion does not wipe key material immediately—track actual terminal key states and vendor escrow behavior.

### 16.4. Never Destroy Shared Keys to Erase One Individual

A single tenant key often encrypts thousands of records, including held invoices. Wiping it destroys unrelated data. Granular crypto-erasure must be engineered into **key segmentation upfront**, never improvised mid-deletion request.

## 17. Retention, Object Lock, Legal Holds, and Exceptions

### 17.1. States to Keep Distinct

| Condition | Action to Consider |
|---|---|
| Eligible, no hold, deletion supported | Delete in scope and verify |
| Eligible, async provider | Mark pending and reconcile per contract |
| Active legal hold | Preserve held scope and restrict access |
| Backup in DR retention | Controlled retention + restore gate |
| Retention status unknown | Restrict/review; never assume eligible |
| Selective delete unsupported | Evaluate purge window, redesign, or contract |
| Multi-subject shared document | Retain valid basis; review redaction/splitting |
| Expired resource, zero obligations | Clean up checking versions and replicas |
| Vendor pending | Owner follow-up; never claim global verified |

### 17.2. Holds Arriving Mid-Workflow

An async delete queued yesterday can collide with a legal hold issued today. Workers must **re-evaluate immediately prior to irreversible deletion** where supported, pausing on version/state shifts rather than blindly trusting stale approvals.

### 17.3. Narrow Holds to True Scope

Holds bind to specific subjects, cases, types, windows, regions, or copies. Freezing an entire data lake forever over one case violates minimization unless strictly warranted—preserve narrow scope and dispose of the rest.

### 17.4. Design Immutability Together with Deletion

When configuring WORM/object locks on backups or audits, plan upfront for stray PII or valid deletions rather than setting blind decade-long locks—never promise lock overrides forbidden by platform or law.

## 18. Data Residency, Replication, and Cross-Region Deletion

Cloud architectures replicate across regions for DR, read latency, analytics, and search. Deletion workflows must trace **data-flow locations** and **cross-border recipients** within scope.

### 18.1. Regional Copy Footprint

~~~text
Region A:
  primary database
  object origin storage
  search index

Region B:
  read replica
  backup snapshots
  analytics warehouse extract

Provider/SaaS region C:
  export recipient / application-managed backups
~~~

Log all applicable locations in the copy inventory—never assume Region A deletes automatically propagate to Regions B and C under identical SLAs.

### 18.2. Async Replication and Stale Serving

When primary deletes commit while replicas or edge indexes lag, monitor propagation and block stale serving. Do not mark `VERIFIED` off primary absence alone—use `REPLICA_PROPAGATION_PENDING` until targets confirm per policy.

### 18.3. Locality Exceeds Region Labels

Files emailed to vendors or saved on laptops leave primary residency boundaries. Link all detected/permitted destinations and recipients in the data map rather than relying on cloud account region tags.

## 19. Delete-by-Policy in Infrastructure as Code and Resource Lifecycles

Tools like Terraform, Pulumi, and CloudFormation create/destroy infra—yet **destroying infrastructure** differs fundamentally from **deleting datasets cleanly**.

### 19.1. Resource Destruction vs. Data Disposition

- Terminating VMs can leave snapshots, images, and detached volumes.
- Deleting deployments skips externally managed object stores.
- Deleting DB instances often writes final snapshots or keeps auto-backups.
- Deleting SaaS tokens leaves synced vendor records intact.
- Deleting Kubernetes namespaces may keep retained persistent volumes.
- Closing cloud projects affects multiple tenants/purposes with lingering provider retention.

**Never destroy whole infrastructure stacks to erase one subject's profile.** Match granularity to authorization scope.

### 19.2. Expressing Controls via IaC Contracts

~~~yaml
cloud_data_lifecycle_contract:
  asset_ref: customer-attachments
  owner_ref: commerce-data-team
  classification: restricted
  storage:
    versioning_review_required: true
    replication_destinations_registered: true
    retention_policy_ref: policies/attachment-lifecycle
    object_lock_review_ref: records/object-holds
  deletion:
    approved_manifest_required: true
    tenant_scope_guard: true
    version_aware_cleanup: true
    restore_barrier_required: true
    api_credential_scope: delete_only_eligible_targets
    avoid_unlogged_force_destroy: true
  changes:
    new_replica_requires_data_map_update: true
    backup_policy_change_requires_approval: true
    new_external_egress_requires_review: true
~~~

This is an architectural DSL, not directly executable IaC code.

### 19.3. Separate Service Credentials by Duty

Backup writers do not need rights to purge all versions; deletion workers do not need full bucket export or bulk decryption rights; infra admins do not automatically read raw PII. Enforce **least privilege, time-boxed grants, case approvals, and audits**.

## 20. Multi-Tenant Deletion and Cross-Tenant Exposure

Multi-tenant apps use shared DBs, per-tenant schemas, per-tenant buckets, or shared prefixes—each carrying distinct mis-deletion risks.

### 20.1. Never Trust Client-Supplied Tenant IDs

Dangerous pattern:

~~~text
DELETE /admin/delete-everything?tenant_id=42
~~~

Trusting query parameters allows cross-tenant destruction. Derive tenant, subject, and resource scope from **authenticated identities, trusted mappings, policy decisions, and case approvals**, checking versions, owners, and holds.

### 20.2. Multi-Subject Shared Records

A ticket involves Customer A and Employee B; an invoice involves corporate and personal fields; shared docs hold multiple owners. Never wipe the entire object for A's request while B's obligations stay active—evaluate selective redaction, field disposition, restricted holds, or record splitting per policy.

### 20.3. Guard Manifests Against Out-of-Scope Wildcards

A `tenant-1/` prefix breaks under misfiled uploads or prefix collisions like `tenant-1` vs. `tenant-10`. Verify object-to-subject mappings, run reviewed dry-runs for bulk deletes, and parameterize SQL and cloud IDs safely.

### 20.4. Tenant Offboarding Differs from Individual Erasure

Tenant contract termination spans all assets, copies, integrations, user logins, vendor syncs, and retention holds; subject deletion stays narrower. Keep their playbooks separate.

## 21. Cloud Deletion Manifests and Policy-as-Code

Complex deletion cases cross multiple cloud accounts, resource versions, and SaaS vendors. Drive irreversible actions through an **approved manifest** paired with **just-before-execution eligibility checks**.

### 21.1. Scoped Per-Target Manifest

~~~yaml
cloud_deletion_case:
  case_ref: DEL-CLOUD-OPAQUE-0042
  requested_at: 2026-11-30T08:00:00Z
  requester_ref: verified-subject-or-owner-opaque
  authorization_ref: approved-deletion-scope-42
  purpose_ref: customer-profile-deletion
  policy_version: cloud-deletion-v3

  subject_scope:
    tenant_ref: tenant-opaque-A
    subject_ref: subject-opaque-42
    verified_alias_set_ref: protected-alias-graph-42
    candidate_unverified_aliases: review_only

  eligibility:
    active_purpose_review_ref: purpose-review-42
    retention_review_ref: retention-check-42
    hold_review_ref: hold-check-42
    decision: eligible_for_specified_targets
    revalidate_before_delete: true

  targets:
    - ref: managed-db-profile
      service_type: managed_relational_database
      cloud_account_ref: cloud-account-A
      region_ref: primary-region
      resource_ref: profile-row-opaque-42
      action: delete_scoped_active_row
      expected_record_version: 17
      status: pending

    - ref: attachment-object-versions
      service_type: object_storage
      cloud_account_ref: cloud-account-A
      region_ref: primary-region
      resource_ref: attachment-object-opaque-42
      action: enumerate_and_delete_eligible_versions
      version_manifest_ref: protected-version-list-42
      status: pending

    - ref: customer-search-index
      service_type: managed_search
      region_ref: primary-region
      action: remove_scoped_document
      status: pending

    - ref: support-saas-contact
      service_type: external_saas
      recipient_ref: approved-support-provider
      remote_contact_ref: saas-contact-opaque-42
      action: provider_specific_delete_request
      status: vendor_pending

    - ref: disaster-recovery-backups
      service_type: managed_backup
      action: controlled_retention_and_restore_guard
      retention_policy_ref: policies/approved-dr-retention
      status: retention_governed

  execution:
    freeze_unapproved_writers: true
    idempotency_scope:
      - case_ref
      - target_ref
      - resource_ref
      - action
      - policy_version
    unknown_api_result: reconcile_not_success
    target_verification_required: true
    skip_hold_without_authority: prohibited

  audit:
    raw_personal_payload_in_logs: prohibited
    individual_target_status: required
    evidence_store_ref: protected/deletion-evidence-42
    completion_claim: scoped_verified_only
~~~

This YAML **illustrates** orchestrator-to-adapter contracts—no single cloud API parses this schema natively; implement per-service adapters and verifiers.

### 21.2. Per-Target State Definitions

| State | When Used | Exit Criteria |
|---|---|---|
| `DISCOVERED` | Copy/resource identified | Resolve owner, scope, classification |
| `ELIGIBILITY_REVIEW` | Purpose/hold/retention under check | Authoritative decision reached |
| `APPROVED_FOR_ACTION` | Eligible in scope | Revalidate pre-execution |
| `REQUEST_SENT` | Provider API invoked | Result or operation ID received |
| `ACKNOWLEDGED` | Provider accepted action | Track progress and absence |
| `ASYNC_PENDING` | Async job or replication lagging | Poll/reconcile per policy |
| `ACTIVE_ABSENT_VERIFIED` | Active APIs no longer return item | Verify versions/copies as needed |
| `COPY_RETENTION_CONTROLLED` | Backup/hold persisted behind gate | Track expiration or hold release |
| `VENDOR_CONFIRMATION_PENDING` | Recipient hasn't confirmed | Follow up per contract |
| `RETAINED_WITH_REASON` | Subset legitimately retained | Review triggers and access locks |
| `NOT_VERIFIABLE` | Lacks rights or evidence | Escalate / state limits explicitly |
| `CLOSED_FOR_SCOPE` | All required targets resolved | Never claim beyond verified scope |

### 21.3. Pin Both Policy Version and Resource Version

An object key may be overwritten after approval. Deleting strictly by logical name without checking `expected version`/`ETag`/`generation` risks destroying newer unrelated data. Revalidate policy, holds, and versions together.

## 22. Permission Model for Deletion Workers and Provider APIs

Deletions require privileged APIs, yet a **single worker able to wipe all buckets/accounts** invites catastrophic accidents and abuse.

### 22.1. Permission Separation

| Role | Needed Permissions | Not Granted by Default |
|---|---|---|
| Requester | Request deletion within verified scope | Self-approve or delete sibling tenants |
| Identity/scope verifier | Confirm subject and aliases | Bulk-export profiles |
| Policy reviewer | Check retention, purpose, holds | Override immutable holds |
| Cloud inventory service | Read scoped resource metadata | Decrypt or delete buckets |
| Deletion orchestrator | Dispatch manifest tasks | Expand targets arbitrarily |
| DB deletion worker | Delete scoped rows, write outbox | Unconstrained schema drops |
| Object deletion worker | Delete eligible versions | Strip retention locks without authority |
| SaaS deletion adapter | Delete scoped remote refs | Pull full CRM exports |
| KMS operator | Reviewed key lifecycle edits | Wipe shared keys ignoring dependencies |
| Auditor | Inspect event/evidence metadata | Read raw deleted payloads |

### 22.2. Credential Isolation and Short-Lived Grants

Use scoped short-lived workload identities wherever supported—never hardcode admin keys in cron scripts, notebooks, or deletion tickets. Deletion workers never need permissions to mint public links or download raw datasets.

### 22.3. SaaS Admin Is Not Blanket Erasure Authority

Workspace admins should not unilaterally purge shared records or audit trails across tenants without **data-owner, purpose, retention/hold, and action-level** checks.

### 22.4. Bounded Break-Glass

Emergencies may require cutting off leaking endpoints urgently, yet irreversible destruction of evidence still demands proper authority. Bind break-glass to cases, justifications, expiries, audits, and post-reviews—never leave standing admin post-incident.

## 23. Idempotency, Retries, Race Conditions, and Consistency

### 23.1. Repeated `DELETE` Calls Differ Across APIs

One API returns success deleting an absent item while another returns `404` or fails on version mismatch. On retry, **resource absence never proves the original call matched the right tenant and approval**. Persist case/operation state and verify separately.

### 23.2. Stable Idempotency Key

~~~text
operation_key = (
  approved_deletion_case_ref,
  target_system_ref,
  target_resource_ref,
  approved_action,
  policy_version
)
~~~

Keep the same `operation_key` across retries of an action, and never reuse it across different scopes. Use provider idempotency tokens where offered, paired with state reconciliation.

### 23.3. Eventual Consistency Means Pending—Neither Failure Nor Success

Listings lag behind deletes while cached reads may appear empty pre-convergence. Define **consistency-matched verification policies**, probing live serving paths and staying `pending` until settled.

### 23.4. Unknown Outcomes After Timeouts

~~~text
invoke delete(target)
  -> connection timeout after request sent
  -> cloud API may have executed action
  -> never blindly recreate or retarget resource
  -> query operation state / target version / audit
  -> retry with same operation key only if safe
  -> leave UNKNOWN_NEEDS_RECONCILIATION otherwise
~~~

Understand provider semantics for irreversible operations before firing retries.

### 23.5. TOCTOU and Shifting Holds

New legal holds, object versions, tenant transfers, or approvals can arrive between approval and execution. Revalidate pre-delete using optimistic concurrency preconditions, halting on mismatch rather than forcing deletes.

### 23.6. Parallel Workers and Throttling

Deleting millions of objects hits rate limits, throttling, costs, and lag. Tune batch sizes, bounded backoff, checkpoints, retries, and scope guards instead of firing unbounded admin-key fan-outs.

## 24. Pseudocode: Multi-Adapter Cloud Deletion Orchestrator

### 24.1. Preflight and Approval

~~~text
function requestCloudDeletion(request, actor):
    authenticate(actor)
    authority = authorizeRequestAndVerifiedSubjectScope(
        actor, request.tenantRef, request.subjectRef, request.action
    )
    if authority.denied:
        return safeDeniedReceipt()

    decision = evaluateEffectivePurposeRetentionAndHolds(authority)
    if decision.unknownOrNotEligible:
        return createScopedReviewOrRetentionCase(decision)

    inventory = discoverKnownCloudAndSaaSCopies(authority.scope)
    if inventory.hasCriticalOwnershipOrIdentityGaps:
        restrictProcessingAsApproved()
        return createReviewCase("INVENTORY_GAP")

    manifest = buildMinimalVersionedTargetManifest(
        authority.scope,
        inventory,
        decision,
        omitRawCustomerPayload=true
    )
    case = persistApprovedCaseAndManifest(manifest)
    scheduleAuthorizedDeletion(case.id)
    return minimalReceipt(case.id)
~~~

### 24.2. Freezing Re-Imports and Executing Per Target

~~~text
function executeCloudDeletionCase(caseRef):
    case = loadAuthorizedCase(caseRef)
    assertCaseStillValid(case)

    currentPolicy = revalidatePurposeRetentionHoldsAndTenants(case)
    if currentPolicy.changedInCriticalScope:
        markReviewRequired(case, "POLICY_CHANGED")
        return

    stopOrReconfigureWritersWithinApprovedScope(case)

    for each target in case.approvedTargets:
        revalidateTargetIdentityVersionAndEligibility(target, case)

        key = stableIdempotencyKey(
            case.id, target.systemRef, target.resourceRef,
            target.approvedAction, case.policyVersion
        )

        result = target.adapter.executeApprovedAction(
            target.authorizedScope,
            expectedVersion=target.expectedVersion,
            operationKey=key
        )

        if result.pendingOrUnknown:
            recordPendingTargetAndScheduleReconciliation(case, target)
            continue

        verification = target.adapter.verifyTargetOutcome(
            approvedScope=target.authorizedScope,
            consistencyContract=target.backendContract
        )

        recordMinimalTargetEvidence(
            case.id,
            target.ref,
            result,
            verification,
            noRawPersonalData=true
        )

    ensureBackupsHaveRestoreGates(case)
    reconcileVendorTargetsAndExceptions(case)

    if allRequiredTargetsResolvedForDeclaredScope(case):
        markClosedForDeclaredScope(case)
    else:
        keepCasePartialWithOwnersAndFollowUps(case)

    return minimalCaseStatus(case.id)
~~~

This is **architectural pseudocode**, not an off-the-shelf SDK. Real systems require DB transactions/outboxes, object version cleanup, vendor adapters, schedulers, error handling, and IAM.

### 24.3. Resolve Dependencies Before Losing Mappings

Build protected manifests prior to wiping source rows that hold blob/SaaS refs—without dumping whole profiles into evidence.

### 24.4. Never Resurrect Legitimately Deleted Data as Saga "Rollback"

If a vendor delete fails after DB erasure succeeds, leave the case `pending` rather than re-inserting validly deleted data. Restoring accidental deletions demands separate authorization passing active deletion/restriction checks.

## 25. Evidence: Proving Each Tier Without Overclaiming

Match **per-target evidence** strictly to what adapters genuinely observe.

### 25.1. What Each Evidence Type Proves

| Evidence | Supports | Does Not Prove |
|---|---|---|
| DB commit + read absence | Active DB handled scoped row | WAL/PITR backups cleared |
| Object delete API response | API accepted/ran per contract | All object versions gone |
| Post-delete version listing | Observable versions removed | Replicas/offline exports cleared |
| Search index absence | Target index stops serving doc | Search snapshots cleared |
| CDN purge status | CDN invalidated per contract | Origin or local downloads gone |
| SaaS API missing record | Scoped API hides record | Provider backups purged |
| SaaS deletion confirmation | Vendor confirms per terms/scope | Every physical sector wiped |
| Backup expiry evidence | Listed snapshots aged out | Zero unknown shadow backups |
| Key destruction evidence | Crypto-erasure inside key domain | Plaintext copies wiped |
| Restore drill | Barriers/ACLs suppressed stale rows | Every restore path tested |
| Auditor case review | Process evidenced within scope | Zero unknown copies exist |

### 25.2. Minimal Security Event

~~~json
{
  "event_type": "cloud.data_deletion.target_status",
  "event_version": 1,
  "event_ref": "evt-opaque-42",
  "case_ref": "del-case-opaque-42",
  "tenant_ref": "tenant-opaque-A",
  "actor_ref": "scoped-cloud-deletion-worker",
  "cloud_service_ref": "object-store-primary",
  "target_ref": "attachment-object-opaque-42",
  "approved_action": "delete_eligible_versions",
  "policy_version": "cloud-deletion-v3",
  "api_result": "acknowledged",
  "verification_status": "replica_pending",
  "evidence_ref": "protected/evidence/42",
  "raw_payload_logged": false
}
~~~

### 25.3. Keep Raw PII and Credentials Out of Evidence

Cloud errors, object keys, signed URLs, KMS contexts, and SQL params leak PII. Log opaque refs, metadata, scopes, and protected pointers—never dump full objects as "proof of erasure."

### 25.4. Aggregate Case Completion States

`ACTIVE_TARGETS_VERIFIED_WITH_BACKUP_RETENTION_EXCEPTION` applies strictly when backups sit under real retention/restore gates and reviewed exceptions. Never report "fully deleted everywhere" while vendors lag, unknown copies exist, or holds persist.

## 26. Quality Controls, Monitoring, and Alerting

### 26.1. Useful Metrics

| Metric | Purpose | Misinterpretation Risk |
|---|---|---|
| Eligible requests | Count qualified cases | Not all incoming requests |
| Active delete latency | Approval to active absence | Excludes backup/vendor windows |
| Pending provider ops | Async jobs in flight | Incomplete verification |
| Object version reconciliation | Version check coverage | Unproven vendor backups |
| Replica propagation lag | Convergence latency | Single endpoint != all replicas |
| Pending SaaS confirmations | Unanswered vendor deletes | Does not automatically mean breach |
| Restore barrier test passes | Suppression confirmed in drills | Does not cover untested snapshots |
| Dataset recreation alerts | Deleted items reappearing | May be valid new creation |
| Inventory coverage | Known copies with owners/controls | Shadow copies may still lurk |
| Retention/hold exceptions | Preserved under obligations | Never count as deleted |
| Unauthorized deletes blocked | Denied out-of-scope deletes | Separate attacks from client bugs |
| Evidence completeness | Granular per-target tracking | Receipts != physical wipes |

### 26.2. Cross-Service Correlation

Propagate stable opaque `case_ref` and operation refs across apps, DBs, buckets, SaaS, and SIEMs—avoiding emails/phones as keys while keeping IAM/retention on IDs.

### 26.3. Monitor Silence

Stalled deletion queues emit few errors unless monitored for backlog age, heartbeats, retry rates, unknown targets, stale approvals, and unfinished copy reconciliations. Zero alerts never mean zero backlogs.

### 26.4. Never Measure Success by Terabytes Deleted

Wiping 20 TB of live backups can cause an outage, while purging 10 MB of out-of-purpose PII matters far more. Measure **accuracy, tenant safety, obligations, and verified outcomes**, not raw bytes.

## 27. Cloud Deletion Test Matrix

Specify **scope, timeframe, resource version, authority source, expected result, and expected evidence** per test—relying on synthetic fixtures in isolated environments rather than production accounts or real data.

### 27.1. Authorization and Data Scope

| Test | Scenario | Expected Result |
|---|---|---|
| Authorized subject | Verified user deletes own eligible profile | Reviewed and processed in scope |
| Wrong tenant | Tenant A supplies Tenant B resource ref | Denied without leaking existence |
| Unverified aliases | Two profiles share unverified email | Neither auto-deleted blindly |
| Shared ownership | Ticket holds multi-subject records | Reviewed by field and retention |
| Role escalation | Analyst invokes admin delete | Denied |
| Expired approval | Case permission lapsed | Requires re-authorization |
| Wrong cloud account | Case in A; worker targets B | Denied/halted |
| Wrong region | Same resource name in another region | Scope stays strictly bounded |
| New object version | Object modified post-approval | Precondition mismatch / review |
| New legal hold | Hold lands prior to delete | Blocks held scope |
| Held invoice | Eligible profile tied to held invoice | No out-of-scope cascade |
| Missing classification | Resource lacks trusted label | Restricted/reviewed |
| Provider IAM drop | Worker loses permission mid-case | Escalated; never falls back to root |

### 27.2. Managed DBs and Data Platforms

| Test | Scenario | Expected Result |
|---|---|---|
| Soft delete only | Row sets `deleted_at` | Not reported hard-deleted |
| Scoped SQL delete | Tight `WHERE` on tenant/subject/version | Removes strictly approved row |
| Missing tenant filter | Unsafe bulk SQL `DELETE` | Blocked by contract/tests |
| FK cascade | Customer links to held invoice | Invoice stays preserved cleanly |
| Transaction rollback | Error mid-transaction | Nothing committed as deleted |
| WAL/PITR | Active row gone; old snapshot remains | Backup exception documented |
| Replica lag | Read replica still returns row | Pending / stale-read control |
| NoSQL TTL | TTL expired; compaction pending | Not reported physically wiped |
| Search index | DB row gone; index lags | Search target stays pending |
| Time travel | Dropped table keeps history | History lifecycle reviewed |
| Materialized view | Cached view keeps old data | Invalidated and verified |

### 27.3. Object Storage and Edge

| Test | Scenario | Expected Result |
|---|---|---|
| Current object delete | Versioning active | Noncurrent versions inspected |
| Delete marker | Default listing hides key | Never assumes all versions erased |
| Object lock | Version under retention lock | Cannot bypass |
| Replica mismatch | Primary gone; secondary stays | Marked pending replica |
| Incomplete multipart upload | Lingering unmerged parts | Handled per provider lifecycle |
| Prefix collision | `tenant-1` vs. `tenant-10` | Zero wildcard collateral |
| Object key contains email | Audit captures key | Scrubbed/opaque in logs |
| CDN purge only | Origin survives | Never marked source deleted |
| Origin delete only | Edge keeps serving | CDN invalidation stays pending |
| Signed URL revoked | Prior download sits on laptop | Device copy not claimed wiped |
| Secondary account export | Copy in separate account | Reconciled in copy inventory |

### 27.4. SaaS, Integrations, and Recipients

| Test | Scenario | Expected Result |
|---|---|---|
| SaaS UI delete | Contact moves to recycle bin | Marked soft-deleted |
| SaaS async job | API returns accepted | Polled and reconciled |
| Vendor acknowledgment | Receipt only | Not marked internal purge verified |
| Subprocessor pending | Vendor asks third party to wipe | Pending/contract tracking |
| SaaS user deleted | Shared team docs persist | User-data claim stays bounded |
| Sync still live | CRM connector recreates contact | Re-import barrier blocks |
| Vendor legal hold | Retained under vendor obligation | Marked `retained-with-reason` |
| Contract exit | Full tenant offboarding | Accounts, copies, recipient checklist |
| No selective API | Vendor lacks granular delete | Escalated/mitigated/terms checked |
| Unknown recipient | Exports spot unrecognized target | Logged as gap / incident triage |

### 27.5. Backups, Keys, Streams, and Recovery

| Test | Scenario | Expected Result |
|---|---|---|
| Pre-delete backup | Snapshot holds synthetic deleted user | Restore gate strips pre-serve |
| Missing ledger during DR | Deletion ledger unavailable | Cutover blocked |
| PITR/CDC replay | Backfill replays old profile | Barrier blocks resurrection |
| DLQ replay | Old create event retried post-delete | Rejected against tombstones |
| Tombstone expiry | Replay window still open | Barrier stays active |
| Crypto-erasure on shared key | Key still protects held invoices | Key kept intact |
| Key scheduled deletion | KMS reports pending deletion | Never claimed destroyed |
| Escrowed key copy | Backup key survives | Never claims irrecoverable |
| Provider backup aging | Window expires | Verified per vendor evidence |
| Wrong-tenant restore | Whole-tenant snapshot restored cross-tenant | Blocked by auth/tenant gates |

### 27.6. Reliability, Security Events, and Evidence

| Test | Scenario | Expected Result |
|---|---|---|
| `DELETE` timeout | Unclear if vendor ran request | Reconciled; never assumed success |
| Duplicate trigger | Case submitted twice | Idempotent |
| Parallel workers | Contend on same target/version | Safe preconditions prevent corruption |
| Policy change in queue | Hold/retention shifts pre-exec | Re-evaluated |
| Cloud throttling | HTTP 429 rate limits | Bounded backoff, no scope widening |
| Token in exception | Synthetic token in stack trace | Scrubbed before SIEM |
| PII in alert | Synthetic email in key | Minimal safe alert metadata |
| Audit blind spot | Bucket logging turned off | Coverage alert fires |
| Post-closure discovery | Unknown backup spotted later | Reopens/reconciles scope |
| Delayed replica check | Eventual consistency | Transitions pending -> verified |
| Privacy response | Vendor pending / backup retained | Candid reply, no overclaiming |
| Clock/timezone skew | UTC mismatch on retention cutoff | Policy clock rules enforced |

### 27.7. Illustrative Test Fixtures

~~~yaml
cloud_deletion_test_fixture:
  environment: isolated-test
  tenants:
    - TENANT-TEST-A
    - TENANT-TEST-B
  subject:
    ref: SYNTHETIC-SUBJECT-A1
    tenant_ref: TENANT-TEST-A
    verified_alias_ref: TEST-ALIAS-A1
    email: demo@example.invalid

  resources:
    db_profile_ref: synthetic-db-profile-A1
    object_current_version_ref: test-attachment-v3
    object_noncurrent_versions:
      - test-attachment-v2
      - test-attachment-v1
    search_index_ref: test-search-A1
    cdn_cache_ref: test-cdn-A1
    saas_remote_ref: test-crm-contact-A1
    backups:
      - snapshot_before_delete
      - snapshot_after_delete
    event_archive_contains_old_create: true

  constraints:
    hold_invoice_ref: SYNTHETIC-INVOICE-HOLD-A1
    tenant_b_must_remain_untouched: true
    vendor_confirmation: pending

  expected:
    active_profile_A1_removed_when_eligible: true
    held_invoice_preserved: true
    all_eligible_object_versions_reconciled: true
    cdn_and_search_serving_disallowed: true
    old_event_replay_blocked: true
    backup_restore_gate_applies_deletion: true
    tenant_b_unchanged: true
    vendor_pending_reported: true
    raw_email_not_in_deletion_audit: true
~~~

Keep fixtures strictly synthetic—never test live legal-hold bypasses or destroy production KMS keys.

### 27.8. Design Invariants

~~~text
for each deletion_case:
    assert verified_scope_and_authority()
    assert current_purpose_retention_holds_evaluated()
    assert cloud_accounts_regions_targets_are_approved()
    assert manifest_is_versioned_and_complete_for_known_scope()

for each irreversible_cloud_action:
    assert current_policy_and_resource_version_still_valid()
    assert tenant_and_subject_mapping_verified()
    assert no_unauthorized_shared_resource_or_hold_affected()
    assert action_uses_least_privileged_identity()
    assert retry_key_stable_and_evidence_minimal()

for each target:
    assert provider_contract_understood()
    assert async_pending_is_not_reported_as_completed()
    assert verification_supports_claimed_state()

for each restore_or_replay:
    assert current_deletion_barrier_applied_before_serving()
    assert current_tenant_ACL_and_classification_applied()
~~~

These pseudo-invariants must be translated into live platform test adapters, not treated as a standalone package.

## 28. Case Study: Multi-Tenant Customer Deletion Across Cloud and SaaS

### 28.1. Hypothetical System

An e-commerce platform runs customer, order, payment, support, and analytics services on cloud infrastructure spanning a managed RDBMS, versioned object storage, managed cache, search index, CDN, message broker, DR backups, and support/notification SaaS providers.

~~~text
Web/Mobile users (Tenants A/B)
   -> API Gateway + Customer service
   -> Managed DB (primary and replica)
   -> Versioned object store for attachments
   -> Search index + cache + CDN
   -> CDC/event broker/DLQ
   -> Data warehouse + BI extracts
   -> Support SaaS / Notification SaaS
   -> Backups and cross-region snapshots
~~~

Logical database tables:

~~~text
customer_profiles(customer_id, tenant_id, full_name, email,
                  phone, status, record_version)
orders(order_id, tenant_id, customer_id, payment_ref,
       amount, completed_at)
invoices(invoice_id, tenant_id, order_id, invoice_object_ref)
attachments(attachment_id, tenant_id, customer_id,
            object_ref, version_manifest_ref)
support_tickets(ticket_id, tenant_id, customer_id,
                saas_ref, attachment_ref)
deletion_cases(case_ref, tenant_ref, subject_ref,
               policy_version, status)
~~~

### 28.2. Ten Realistic Scenarios

**A — Soft-delete-only API:** account deletion returns `204`, yet `customer_profiles` retains rows with `deleted_at` readable by admin services.

**B — Object versions:** `identity-proof` deletes at the logical key while prior versions stay readable to admins.

**C — CDN and search:** origin files and DB rows vanish while CDN caches and search snippets keep serving.

**D — Cross-tenant prefix:** bucket mixes Tenants A and B; naive prefix matching risks colliding `tenant-1` with `tenant-10`.

**E — CRM SaaS recycle bin:** connector deletes contact into a recycle bin while last month's CSV exports linger with another team.

**F — Managed DB PITR:** pre-deletion snapshots survive inside DR windows as teams prepare immediate production restores.

**G — Event replay:** DLQ retains A's `CustomerCreated` and replays after A was deleted.

**H — Legal hold:** A's invoice carries an active legal hold while naive FK cascades attempt to wipe the invoice object.

**I — KMS shared key:** an engineer proposes deleting Tenant A's shared KMS key to "crypto-erase" one customer, breaking thousands of other customers' records.

**J — SaaS vendor pending:** support vendor received the request without confirming completion while internal dashboards want to show "all data permanently deleted."

### 28.3. Learner Tasks

1. Build a data map covering A–J across accounts, regions, replicas, and SaaS recipients.
2. Contrast app soft delete, DB hard delete, version purge, CDN purge, backup expiration, and crypto-erasure.
3. Write Tenant A deletion guards isolating Tenant B.
4. Design attachment version manifests handling object locks and holds.
5. Explain why wiping only CDN or origin fails.
6. Model SaaS deletion states capturing vendor ACKs and retention exceptions.
7. Build restore gates for DB PITR and data lakes.
8. Add tombstones/ledgers blocking DLQ replays from recreating profiles.
9. Resolve the invoice hold vs. FK dependency cleanly.
10. Analyze shared-key risks and prerequisites for granular crypto-erasure.
11. Design a per-target state machine covering async Cloud/SaaS APIs.
12. Draft YAML policy binding owners, auth, mappings, retention, and evidence.
13. Design metadata-only audit events prohibiting false "erased everywhere" claims.
14. Write at least 15 test cases covering wrong tenants, version races, timeouts, replicas, SaaS retention, and restores.
15. Build a RACI spanning app, cloud, security, data owner, records, and vendor teams.
16. Design requester status reports surfacing exact verified scope and pending targets.

### 28.4. Reference Solution Summary

| Case | Issue | Decision |
|---|---|---|
| A | UI/API leaves underlying rows | Execute policy-scoped source deletion and verify |
| B | Noncurrent versions linger | Enumerate and purge eligible versions; keep holds |
| C | Serving layers persist | Origin cleanup + cache/CDN/search invalidation |
| D | Prefix filter unsafe across tenants | Trusted resource mappings + explicit version guards |
| E | Recycle bin and prior exports | Provider purge/review + recipient copy ledger |
| F | PITR holds deleted data | Isolated restore applying deletion ledger pre-serve |
| G | Legacy replay recreates row | Versioned deletion barrier |
| H | Held invoice threatened | Preserve invoice; handle selective fields/copies |
| I | Shared key blast radius | Do not destroy; fix key-to-data design |
| J | Vendor confirmation incomplete | Mark `VENDOR_CONFIRMATION_PENDING`, avoid false claims |

### 28.5. Responsible Outcome Table Example

| Target | Action | Evidence | Status |
|---|---|---|---|
| Managed DB profile | Delete scoped row | Transaction + authorized read absence | Active verified |
| Object versions | Delete eligible versions | Protected version listing | Pending replica |
| Search/CDN | Invalidate docs/caches | Approved query/cache test | Verified |
| Invoice hold | Retain restricted | Hold review reference | Retained with reason |
| CRM SaaS | Vendor delete request | Acknowledgment only | Vendor pending |
| PITR backup | Retain under DR policy | Restore gate test reference | Controlled retention |
| Event archive | Block re-import | Replay test | Verified |

This mixed outcome table represents **honest engineering transparency**, not reporting bugs—candidly separating verified, pending, and legitimately retained targets.

## 29. Runbooks for Mis-Deletion, Partial Deletion, and Exposure

### 29.1. Incident Categories

| Issue | Example | Response |
|---|---|---|
| **Wrong-target deletion** | Accidentally erased Tenant B object | Halt worker, save metadata, run recovery process |
| **Incomplete deletion** | DB erased while SaaS copy stays | Reconcile and follow up per case |
| **Unauthorized serving** | CDN still returns Restricted file | Purge/lock down, triage exposure |
| **Data resurrection** | Restore/replay revives profile | Quarantine, reapply barrier, fix source |
| **Retention violation** | Held invoice deleted | Escalate to records/legal and incident response |
| **Over-retention** | Raw PII sits in QA/logs out of purpose | Contain and run disposition review |
| **Provider uncertainty** | Zero verification mechanics for backups | Log contract/evidence gap; avoid overclaiming |
| **Key destruction error** | Shared key destroyed | Launch DR key-recovery incident; scope blast radius |

### 29.2. Responding to Accidental Wrong-Target Deletion

1. Stop workers/jobs capable of continuing deletes.
2. Pinpoint exact affected accounts, resources, versions, tenants, and scope.
3. Preserve metadata evidence tightly without dumping extra raw PII.
4. Evaluate recovery legitimacy against current purpose and authority.
5. Restore from valid backups inside restricted environments if warranted.
6. Reapply live deletion ledgers, ACLs, labels, and retention pre-cutover.
7. Reconcile consistency and update incident records.
8. Patch authorization, version guards, manifests, tests, and blast-radius caps.

Never use ad-hoc restores to bring back records validly erased under another subject request.

### 29.3. Incomplete Deletions and Exposure

If an object disappears from origin while CDNs or recipients still serve it, bound **actual exposure** (blocked, served, downloaded, unknown) with evidence, containment, and follow-up—neither assuming worst-case breach prematurely nor dismissing it simply because origin vanished.

### 29.4. When Providers Omit Full Confirmations

Leave targets `NOT_VERIFIABLE` or `PROVIDER_PENDING` with owners and follow-up dates, reviewing contracts, vendor architectures, and risk controls—never flip tickets to `success` just to close SLAs.

## 30. Common Implementation Mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| UI delete equals erased | DB rows and backups survive | Distinguish deletion tiers |
| HTTP `204` = wiped everywhere | Misreads API semantics | Verify per provider contract |
| `DELETE` row = physical wipe | WAL and snapshots linger | Scoped claims and lifecycles |
| Delete marker clears all versions | Prior versions survive | Version-aware reconciliation |
| Deleting origin omits CDN | Edge keeps serving | Execute both |
| Purging CDN omits origin | Object stays reachable | Delete origin too |
| Revoking IAM erases data | Stored copies persist | Separate access vs. data lifecycles |
| Single-region checks | Replicas stay alive elsewhere | Cross-region copy maps |
| Tenant prefix wildcards | Cross-tenant collateral wipes | Trusted refs and exact matches |
| Skipping legal-hold checks | Destroys preserved evidence | Revalidate holds pre-delete |
| Unknown retention -> auto-delete | Unlawful destruction | Restrict and review |
| Keeping all backups forever | Privacy/retention creep | Approved expiry + restore gates |
| Wiping all backups instantly | Destroys DR recovery | Balance recovery vs. retention |
| Disabling key = crypto-erasure | Keys stay recoverable | Verify terminal key states |
| Destroying shared keys | Unrelated customer outages | Segment key design upfront |
| Running scripts with root tokens | Massive blast radius | Least privilege and case scopes |
| Trusting client-supplied tenant IDs | Cross-tenant wipes | Server-verified tenant mappings |
| Leaving SaaS syncs active | Deleted contacts reappear | Re-import barriers |
| Retrying DLQs post-deletion | Deleted data resurrects | Versioned tombstones |
| Checking only primary DB | Replicas/caches keep serving | End-to-end serving probes |
| Vendor delete omits prior exports | Recipient CSVs persist | Recipient copy registries |
| Provider ACK = purge complete | Misleading closure claims | Distinct pending/verified states |
| Missing version preconditions | Deletes newly uploaded file | Bind `expectedVersion` |
| Minting new idempotency IDs on retry | Duplicate ops and skewed audits | Stable `operation_key` |
| Treating API timeouts as success | Silent lingering data | Reconcile explicitly |
| Auditing raw deleted payloads | SIEM turns into PII store | Metadata-only events |
| "Zero copies" from empty catalog | Uninventoried shadows remain | Acknowledge inventory limits |
| IaC destroy by resource name | Orphan volumes and snapshots | Asset dependency reviews |
| Loading prod dumps into QA for DR tests | Leaks test PII | Use synthetic enclaves |
| Untested restore gates | Deleted records return live | Run DR drills |
| Measuring bytes/objects deleted | Ignores accuracy and tenant safety | Track verification metrics |
| Promising permanent wipe of every byte | Claims exceed verifiability | Contract + scoped evidence |

## 31. Cloud Deletion Implementation Checklist

- [ ] Resolve subject, resource, tenant, and caller authority from trusted sources.
- [ ] Maintain data inventories, classifications, purposes, owners, and copy registers.
- [ ] Check retention obligations and legal holds within exact scope.
- [ ] Separate source retention, backup retention, and audit retention.
- [ ] Map multi-cloud accounts, regions, and cross-region replicas.
- [ ] Inventory IaaS volumes, VM snapshots, machine images, and detached disks.
- [ ] Inventory managed DB rows, replicas, PITR, snapshots, and indexes.
- [ ] Inventory object store current/noncurrent versions and delete markers.
- [ ] Govern object locks and immutable retention exceptions.
- [ ] Inventory CDNs, managed caches, search indexes, and BI caches.
- [ ] Implement replay barriers across CDC, queues, outboxes, DLQs, and event archives.
- [ ] Map integrations, SaaS recipients, and subprocessors.
- [ ] Document vendor-specific delete, recycle-bin, and purge mechanics.
- [ ] Track CSV, XLSX, PDF, and scheduled report exports in a registry.
- [ ] Never equate link revocation or user disabling with data erasure.
- [ ] Build protected target manifests and dependency graphs before deleting.
- [ ] Keep full personal data dumps out of deletion evidence.
- [ ] Freeze writers, syncs, and imports capable of recreating deleted records.
- [ ] Enforce versioned deletion barriers on restores and event replays.
- [ ] Revalidate holds, retention, ownership, and versions right before irreversible deletes.
- [ ] Separate IAM duties across owners, reviewers, deletion workers, and auditors.
- [ ] Scope deletion adapters strictly to needed targets and actions.
- [ ] Enforce stable operation IDs, idempotent retries, and bounded backoff.
- [ ] Assign owners and polling reconciliation to async provider deletes.
- [ ] Never treat timeouts or unknown results as success.
- [ ] Distinguish acknowledged, active-absent, and verified states per target.
- [ ] Handle read replicas and eventual consistency in verification checks.
- [ ] Reconcile object versions, snapshots, locks, and replicas.
- [ ] Enforce DR restore gates reapplying current deletions, ACLs, and holds.
- [ ] Never claim crypto-erasure while surviving key backups or plaintext copies exist.
- [ ] Verify key retirements never break unrelated held or retained records.
- [ ] Prevent wiping shared tenant infrastructure beyond approved scope.
- [ ] Handle multi-subject shared records via redaction/splitting/scoped holds.
- [ ] Exclude raw keys, tokens, signed URLs, and PII from SIEM/audits/logs.
- [ ] Report SaaS/vendor confirmations, gaps, and exceptions candidly.
- [ ] Test wrong-tenant, wrong-region, stale-version, and mid-flight legal holds.
- [ ] Test DB replicas, object versions, CDN caches, and SaaS recycle bins.
- [ ] Drill replay and restore data-resurrection blocks.
- [ ] Test KMS key dependencies and backup lifecycles.
- [ ] Test API timeouts, `202 Accepted`, retries, throttling, and concurrent workers.
- [ ] Verify legitimate authorized users keep working across active serving paths.
- [ ] Monitor backlog age, stalled pending targets, inventory gaps, and re-creations.
- [ ] Maintain incident runbooks for wrong-target wipes, missed targets, and exposure.
- [ ] Report status strictly within verified scope with owners for pending items.

## 32. Summary: Cloud Deletion Is Orchestration, Not One DELETE Call

Translating a deletion decision into **purpose- and scope-bound actions** spans assets, cloud accounts, regions, providers, versions, copies, and preservation obligations:

~~~text
Verified authorized request
  -> purpose / retention / legal hold review
  -> cloud/SaaS copy inventory and dependency map
  -> tenant-, subject-, resource-, version-scoped manifest
  -> stop unauthorized processing and re-import sources
  -> execute provider-specific delete/restrict actions
  -> reconcile active, versioned, cache, replica, SaaS targets
  -> control backups through retention and restore gates
  -> verify per-target outcomes, owners and pending exceptions
  -> truthful completion statement for declared scope
~~~

**Key takeaway:** *Cloud deletion* is never accomplished merely by hitting delete in a UI, dropping one managed DB row, calling an object-store `DELETE` endpoint, or disabling a KMS key. Each action holds meaning **strictly within that service's mechanics and scope**. Resilient systems **protect valid retained data, eliminate out-of-purpose records and eligible copies, stop restores and replays from resurrecting old state, and candidly report what is verified, legitimately held, awaiting vendor confirmation, or unverifiable**—uniting classification, minimization, cloud IAM, lifecycle engineering, backup/DR, and SaaS governance across the full lifecycle.
