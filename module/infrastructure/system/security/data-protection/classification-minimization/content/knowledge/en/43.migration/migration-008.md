# Post-migration cleanup – Safe Data and Access Cleanup After System Migration

**Post-migration cleanup** is the phase of verifying and handling **unneeded data, copies, permissions, configurations, jobs, and temporary resources** after a workload has migrated to a new system or architecture. In data protection, cleanup is not an operation to delete an old database to save costs: it must ensure **retained data stays aligned with its purpose, classification, and record class, does not leak through old access paths, does not leave redundant copies, does not violate retention/legal hold, and does not resurrect deleted data during rollback or restore**.

For example, a team migrates a CRM from a self-managed database to SaaS. The new application reads from SaaS and runs stably, yet **the legacy PostgreSQL database, ETL staging bucket, CSV reconciliation exports, CDC retry topic, test snapshot, access tokens issued to the migration vendor, and full database backups** still exist. The CSV file may contain **contactEmail, customerRef, and notes** that were never approved to enter SaaS. If the team simply shuts down the legacy VM and records "migration complete", those copies, accounts, and permissions can still cause data exposure or break lifecycle compliance.

In module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, chapter **Migration**, this lesson shows how to build a **cleanup manifest, decision matrix, runbook, control gates, and per-data-asset/copy evidence**. The topic connects **data inventory, classification/label propagation, minimization, purpose binding, masking/redaction, access, retention, deletion, logs, backups, testing, and third-party contracts** to practical post-cutover decommissioning.

> **Principle:** **Verified cleanup, never blind deletion.** A resource that is "no longer serving production" is not automatically eligible for destruction: it may belong to a rollback window, a valid hold, a regulated record class, or be required to prove reconciliation. Conversely, a copy retained as a backup is not automatically permitted for analytics, marketing, or testing. Every decision must state **what is kept, why, who has access, until when, how it is deleted/suppressed, and to what extent that can be proven**.

## 1. What is post-migration cleanup?

A typical migration has a **source system**, a **target system**, **mapping/transformation**, a period of **dual-write/dual-read or CDC**, along with **backups, temporary exports, and rollback procedures**. Cleanup starts once the target system meets cutover criteria, and ends only when **no-longer-valid data paths and permissions** are closed or governed under controlled retention.

| Objective | Required question | Example |
| --- | --- | --- |
| **Eliminate redundant copies** | Are staging tables, temp files, or old exports still present? | Delete temporary bucket after reconciliation and hold checks. |
| **Tighten permissions** | Do migration service accounts, shared tokens, or admin roles still exist? | Revoke write privileges on legacy. |
| **Prevent stale data replay** | Could CDC/replay/restore bring old values back? | Fence old producer and apply current deletion ledger. |
| **Preserve lawful obligations** | Are there record classes, valid holds, or audit evidence that must remain? | Restricted invoice archive; do not hard-delete the entire DB. |
| **Close dependencies** | Do jobs, queues, webhooks, DNS, or SDKs still point to source? | Remove old connectors and block outbound egress. |
| **Prove decisions** | Does each copy have an owner, disposition, and evidence? | Cleanup manifest with status per copy. |

**Cleanup is a workstream with its own acceptance criteria**, not something completed by default at the moment the target is deployed.

## 2. Distinguishing migration, cutover, cleanup, and decommission

| Phase | Objective | What cannot yet be inferred |
| --- | --- | --- |
| **Preparation** | Inventory, classify, map, assess purpose/retention | Data has been fully migrated. |
| **Migration run** | Copy/transform/verify data | Target is already the authoritative source of truth. |
| **Cutover** | Shift traffic/ownership to target | Legacy/copies have been deleted. |
| **Hypercare** | Observe correctness, performance, support, incidents | Permission to retain full datasets indefinitely. |
| **Post-migration cleanup** | Govern/remove temporary data, permissions, jobs, unneeded copies | Every asset can always be hard-deleted. |
| **Decommission** | Retire/destroy old assets after approval while preserving required evidence | Backups/vendor copies automatically disappear everywhere. |
| **Steady-state governance** | Verify retention, deletion, restore, drift post-migration | "Resurrection" risk is permanently gone. |

### Three milestones that can differ

**Traffic moved** does not mean **write authority removed**; **write authority removed** does not mean **data purged**; **data purged from primary** does not mean **all backups disposed**. Reports must record each milestone and its conditions.

## 3. Why does post-migration leave hard-to-see data behind?

Mechanisms that increase safety and recoverability during migration typically create **more copies than normal**.

~~~mermaid
flowchart TD
    A["Legacy source / SoR"] --> B["Snapshot / full extract"]
    A --> C["CDC and replay topics"]
    B --> D["Staging files / ETL transforms"]
    C --> E["Dual-write bridge"]
    D --> F["Reconciliation reports"]
    D --> G["New target / serving SoR"]
    E --> G
    G --> H["New API, search and analytics"]
    A --> I["Legacy backups / WAL / DR"]
    D --> J["Temporary QA clone / CI artifact"]
    F --> K["Support tickets / vendor exports"]
    L["Migration tools and privileged accounts"] --> A
    L --> G
    M["Deletion, hold, policy and classification registry"] --> G
    M --> N["Cleanup decision ledger"]
    A --> N
    B --> N
    C --> N
    D --> N
    F --> N
    I --> N
    J --> N
    K --> N
~~~

### "Temporary" data has no built-in expiration

A file named **migration-temp-final-2.csv** has no self-deletion semantics. It can be copied into cloud notebooks, developer downloads, or vendor support cases; every copy needs an **owner, label, purpose, retention decision, region, access controls, and disposition plan**.

### Another blind spot: logs and debug traces

Pipelines may log **SQL bind parameters, before/after values, API error bodies, or record hashes**; post-migration, log aggregators hold data outside the data inventory. Never inventory only databases and object storage.

## 4. Defining cleanup scope and units

A practical cleanup unit is **asset/copy + specific version/scope + disposition decision**, not simply a server name.

~~~text
CleanupTarget:
  assetRef, assetVersionRef
  sourceSystemRef, destinationRef
  copyRef / snapshotRef / jobRef
  tenantRef, dataCategoryRefs, recordClassRefs
  originalPurposeRef, currentPurposeRef
  sourceLabelVersion, effectiveClassification
  retentionPolicyRef, holdDecisionRef, deletionDecisionRefs
  currentWriter/reader/consumerRefs
  approvalRef, ownerRef, evidenceRef
  requiredAction = DELETE | RETAIN_RESTRICTED | DISABLE | REVOKE | REVIEW
~~~

**One database** can mix **CONTACT** eligible for deletion with **INVOICE** under a valid hold and **SECURITY_LOG** with independent retention. Never use the entire database as the atomic deletion target when decisions apply per record class.

### Copy provenance

Record **source snapshot time, transform version, content/classification scope, and migration runRef**. If an object's source cannot be determined or it was mistakenly imported, mark it **UNKNOWN/REVIEW_REQUIRED** instead of defaulting to internal-public and continuing sharing.

## 5. Data inventory must compare before and after migration

For safe cleanup, compare **pre-migration source inventory, migration artifact inventory, and post-migration target inventory**.

| Inventory | Must contain | Why |
| --- | --- | --- |
| **Before migration** | Source tables/fields/owners, labels, purposes, retention/holds, downstream consumers | Know the valid scope and who still depends on legacy. |
| **Migration-run** | Extracts, staging, transformations, logs, temp credentials, snapshots, CDC offset, exceptions | Find copies generated during transfer. |
| **After cutover** | Target fields, consumers, indexes, vendor copies, backup policies, application routes | Ensure data did not expand or proliferate endlessly. |
| **Cleanup manifest** | Per-copy action, review, gate, owner, evidence, remaining obligations | Prove closure. |

### Useful inventory deltas

Do not just count assets: compare **fieldset**, **row populations**, **purpose/tenant/recipient**, **sensitivity**, **retention class**, **effective permissions**, and **region**. A target with fewer tables where a JSON column holds more data than source can still violate minimization.

### Hidden copies

Scan within authorized scope for **ETL spill files, scratch partitions, notebook checkpoints, job stdout, incident screenshots, object versions, staged attachments, signed URLs, and CDC DLQs**. Never infer "does not exist" from "not found in the catalog".

## 6. Prerequisites before deleting legacy data

Before executing any hard-to-reverse deletion/destruction, lock down the **safety gates**.

| Gate | Expected evidence | If not yet PASS |
| --- | --- | --- |
| **Cutover accepted** | Target ownership, user journeys, event producers/consumers verified | Remain in restricted state; do not destroy source yet. |
| **Completeness and correctness** | Counts, keyed reconciliation, sampled semantics, referential checks | Investigate mismatches; never rely on aggregate count as sole proof. |
| **No unknown writers** | Write paths, CDC, jobs, webhook routes, service accounts discovered | Fence/disable each writer before decommission. |
| **Rollback/restore decision** | Rollback window ended or alternative plan has approvals | Keep authorized recovery copy with expiry; do not delete blindly. |
| **Retention/holds reviewed** | Record-class and subject-level restrictions | Quarantine/restrict if uncertain. |
| **Target security ready** | Classification/ACL/masking/tenant isolation, secrets, region checks | Block out-of-scope traffic/data exposure. |
| **Deletion/correction sync** | Current lifecycle decisions + restore reconciliation | Do not restore or replay data that was deleted without authorization. |
| **Ownership/evidence** | Data owner + platform/security approvers and per-copy plan | Do not declare cleanup complete. |

**Cutover validation** should include both **positive and negative tests**, especially verifying an actor from tenant B cannot read data A, unneeded fields are absent, export ACLs hold, and data subject restrictions are enforced.

## 7. Post-cutover source of truth and bidirectional write authority

After migration, define one **authoritative source of record** per domain/record class. If both legacy and target keep writing, backfill jobs can **resurrect old emails, overwrite labels, or break deletion decisions**.

### System states

~~~text
Before:
  legacy = authoritative writer
  target = candidate / shadow reader

During controlled cutover:
  legacy writes fenced or explicitly dual-write under versioned contract
  target becomes authoritative by approved domain

After:
  target = authoritative writer for approved records
  legacy = read-only/restricted recovery asset or planned for decommission
  old CDC producer = disabled / de-scoped
  old data must not republish without current-policy reconciliation
~~~

### No-resurrection test

1. Create a synthetic contact in legacy and migrate it to target.
2. Apply a correction/deletion restriction on target under a new decision version.
3. Inject a delayed legacy UPDATE or re-run import.
4. Expected: **old value is never served again**; the old event is suppressed/quarantined or re-evaluated under policy.
5. Check **conflict resolution/version fencing**, not just row count.

### Attaching generation/version

A reused customerRef/record ID may point to a **new lawful record generation**. Never accidentally delete the new record via an old deletion event; tests require **source generation, decision version, and exact record-class scope**.

## 8. Classification and label propagation must survive cleanup

Data that is moved, reformatted, or masked does not automatically become PUBLIC. Labels must reflect **content, linkability, purpose, constraints, and copy lifecycle**.

| Transform | Risk | Cleanup/label test |
| --- | --- | --- |
| **CSV extract** | Loss of column classification metadata | File protected according to readable sensitive fields. |
| **JSON/BLOB mapping** | Nested PII overlooked | Reclassify based on JSON paths/content. |
| **JOIN/denormalize** | Increased linkability, tenant mixing | Label effective output and check permissions. |
| **Mask/tokenize** | Mapping vault/identifiable output remains | Preserve provenance; review declassification. |
| **OCR/thumbnail** | Document metadata/text/PII leaks into previews | Inventory derived copies for cleanup. |
| **Aggregate** | Small-group inference | Do not automatically label PUBLIC. |
| **Encryption re-key** | Old keys/grants/backups remain | Trace keys and encrypted/unencrypted copies. |
| **Schema rename** | Stable fieldRef lost | Versioned lineage mapping; no unknown downgrade. |

### Labels for staging and backups

Staging containing raw contacts requires **controls equivalent to the content**, even in compressed files or snapshots. Backups of mixed databases generally must be protected for the **most sensitive restorable record class**, while maintaining per-backup-asset retention policies.

### In the closure report

Store **source labelRef, target/effective labelRef, transformation decisionRef, and copyRef**. Do not simply write "migration completed" when target purpose or sensitivity changed.

## 9. Purpose limitation and minimization post-migration

Migration does not grant a **new processing purpose**. That source once stored a full profile does not mean target needs every field, or that test/staging copies may be kept indefinitely.

### Three questions for every field/copy

1. Is it needed to serve the **current approved workflow**?
2. Must it be retained per **record class/retention/valid hold**, if no longer used in the service?
3. Is there an alternative with **less data/less precision/fewer recipients/shorter duration**?

| Use case | Common mistake | Better design |
| --- | --- | --- |
| Customer order status | Migrate full ID documents and fraud notes to status API DB | Project orderRef/status/ETA only. |
| Support SaaS | Copy entire customer_profile into workspace | Ticket-scoped contact relay/approved excerpt. |
| Analytics | Load raw addresses and exact timestamps into warehouse | Region/day buckets after privacy review. |
| QA migration validation | Clone production DB onto shared CI | Verified synthetic test fixtures; masked subset when approved. |
| Temporary reconciliation | Keep full raw diff CSV longer than needed | Store opaque keys + aggregate mismatch counts as restricted evidence. |

**Complete cleanup sometimes requires modifying target** to strip unneeded fields rather than deleting only staging. If target ingested data outside its approved purpose, perform **remediation and incident/risk assessment as required**, rather than treating it as routine cleanup.

## 10. Retention and valid hold: no over-deletion, no indefinite retention

Retention is determined by **record class, purpose, trigger, applicable contract/obligation, and valid hold**, not simply classification level. A migration does not reset the retention clock unless policy has a clear basis.

| Object | Decision required |
| --- | --- |
| **Invoice/financial record** | May require retention even if legacy serving DB is decommissioned. |
| **Support ticket/contact** | Delete/suppress when purpose ends per policy; check vendor copies. |
| **Identity verification evidence** | Specific record class/hold; do not copy across test services by default. |
| **Migration reconciliation evidence** | Retain metadata sufficient to prove correctness; avoid raw personal data unless necessary. |
| **Legacy full backup** | Protect, restrict restore, apply expiry/hold-specific disposition. |
| **Security logs** | Independent retention/audit purpose; check for raw data inside logs. |
| **Subject deletion request** | Current deletion decision must apply to target, copies, and restore. |

### Valid hold is not a license for reuse

An invoice retained under hold must still have **restricted access and no secondary use**. Do not let the analytics team keep querying the entire legacy customer table because a hold exists. If a hold covers only one case/record class, avoid pulling the whole database into an indefinite hold when evidence can be cleanly segregated.

### Illustrative timeframes are not legal mandates

Rollback windows, retention periods, erasure deadlines, and review cadences must be based on **actually evaluated policies/contracts/jurisdictions**; this lesson does not prescribe a universal day count for all organizations.

## 11. Data subject correction/deletion and the migration ledger

When a customer record is deleted or corrected while migration is running, both the source snapshot and target may **hold stale versions**. Cleanup must reconcile **current subject lifecycle decisions** so sync or rollback does not restore stale data.

### States to verify

| Scenario | Expected |
| --- | --- |
| Contact deleted before source extract | Do not accidentally re-ingest from old snapshot. |
| Deletion decision arrives after extract before cutover | Propagate decision/ledger and suppress target accurately. |
| Customer correction during dual-write | Conflict resolution preserves the approved version. |
| Legal hold arises during cutover | Do not purge held record when old cleanup job runs. |
| Legacy backup restored post-cutover | Apply current restriction/correction/deletion before serving. |
| Vendor sync waiting in queue | Do not emit old PII outside purpose after current decision. |
| New record generation shares same ID | Old deletion event does not wrongly delete the new record. |

### Minimal ledger

~~~text
subjectRef / tenantRef / recordClassRef
decisionRef / decisionVersion / effectiveAt
purpose/retention/hold policy refs
sourceSystemVersion / targetSystemVersion
copiesAffected / propagationState / reconciliationEvidenceRefs
~~~

**The ledger stores metadata**, not copies of raw identity documents as deletion proof. It must also be protected from unauthorized tampering; a request from a user must never unilaterally forge an effective decision across another tenant.

## 12. Legacy database: revoke access first, purge conditionally later

A safe sequence is usually **read-only/restricted -> verify no consumers -> decide retention/holds -> archive/purge per scope -> decommission**, rather than dropping the database as soon as DNS points to target.

### Database checklist

- **Writers**: jobs, manual scripts, replication service accounts, app connections, triggers, CDC connectors.
- **Readers**: BI, support, fraud, backup, QA, reporting, external vendor credentials.
- **Data**: tables, JSON/BLOB columns, audit/history, triggers, materialized views, temp tables, partitions.
- **Metadata**: schema labels, row/tenant restrictions, owner/record class, legal holds.
- **Snapshots**: local backups, WAL, read replicas, transaction log archives, and DR copies.
- **Operations**: connection pools, metrics/debug queries, old maintenance scripts, and data repair tools.

### Never use DROP DATABASE by default

If a legacy DB holds **mixed record classes** or is the sole source for held invoices, a blanket DROP can cause **over-deletion**. Design **record-class-specific disposition** or move held records into an approved archive, verifying checksum/provenance and access controls before destroying the old asset.

### Principles for destructive SQL

Every SQL DELETE/TRUNCATE/DROP must bind to an **approved plan, exact target, trusted scoped parameters, preflight counts, hold exclusions, transaction/isolation behavior, verification, and recovery posture**. Never copy commands from learning materials and run them directly on production.

## 13. Migration staging: temporary tables, spills, and checkpoints

Staging often holds **unmasked/untransformed** data, making its risk higher than target. A temporary batch can contain **raw PII, temporary decryption keys, failed rows, and retry payloads**.

| Artifact | Risk | Cleanup action/evidence |
| --- | --- | --- |
| **Staging schema/table** | Raw fields, partial tenant scope | Validate ownership, drop/purge per decision, SQL metadata evidence. |
| **ETL intermediate CSV/Parquet** | Copy of raw contact/identity | Object inventory, version-aware purge, reader deny test. |
| **Spark spill/checkpoint** | Data in local/object storage outside catalog | Worker scratch lifecycle and tracked copy removal. |
| **Failed-rows quarantine** | Raw error records kept for debugging | Quarantine policy, minimal evidence, approved reprocessing. |
| **Migration manifest/diff** | Row identifiers/hashes may be linkable | Restrict, minimize, retain only required audit metadata. |
| **Temporary indices** | Searchable raw data | Remove/destroy index and verify query absence in scope. |
| **Notebook outputs** | Screenshots, variable snapshots, download copies | Workspace owner, artifact cleanup, and reporting. |
| **Migration VM ephemeral disk** | Unencrypted temp or swap | Asset/volume state, access/key controls, and disposal evidence. |

### "Temp" is only real when backed by an actual lifecycle

Writing a TTL in a README does not prove objects disappeared. Verify **applied expiry policy, versions, replication, WORM/hold, key access, actual download permissions, and success receipts**. Copies that cannot be observed must be marked **PARTIAL/UNKNOWN**.

### Keep minimal evidence

After reconciliation, keeping **migrationRunRef, schema versions, aggregate counts, exception/findingRefs, and approved evidence hashes** may suffice. Do not keep full raw CSVs purely for future debugging convenience without approved necessity.

## 14. Object storage: originals, versions, derived files, and signed URLs

Migrations frequently use temporary buckets to transport files/attachments. Deleting the current object may leave **previous versions, replicated copies, thumbnails, OCR text, or browser downloads**.

### Test cases

1. **Object inventory** identifies data category and owner for each key/prefix.
2. **Versioned storage**: handle versions per retention/hold policy, not just delete markers.
3. **Multipart/incomplete uploads**: abort or manage stale parts per provider semantics.
4. **Cross-region replica**: determine residency, access, and deletion/expiry status.
5. **Presigned URLs**: revoke/expire capability or disable object access when needed; never assume a URL is harmless.
6. **Derived files**: previews, OCR, thumbnails, compressed archives, content extraction.
7. **External copies**: cannot promise physical deletion of files recipients already downloaded; requires recipient/contract workflow.
8. **Evidence**: request success differs from verified effective access/content absence; record provider limitations.

### Encryption does not replace minimization

An encrypted bucket of raw data that **migration operators and analytics roles** can still read does not prove the copy remains valid. Cleanup should evaluate **necessity, reader grants, purpose, and retention** before even asking about encryption.

## 15. CDC, event bus, retry, and replay: closing old data paths

After cutover, an old CDC connector may continue publishing raw before/after images to a topic that no longer has an approved consumer. Retry/DLQs may retain values that were already corrected or deleted.

### Steps

| Data edge | Verification |
| --- | --- |
| **Legacy producer** | Disable/fence once target is authoritative; check no alternate producer exists. |
| **CDC snapshot** | Do not re-bootstrap raw source after a deletion policy change. |
| **Topic retention** | Classify by event content, consumer rights, deadline/hold. |
| **Before-image** | Old PII must not be republished via replay/debug connectors. |
| **Retry/DLQ** | Raw payload redaction/quarantine, copy owner, and disposition. |
| **Consumer offset** | Do not keep consumers reading stale topics to serve target. |
| **Tombstone/deletion event** | Current decision version applied, idempotent. |
| **Schema v1/v2** | Old fields/headers do not downgrade classification or open egress. |
| **Streaming checkpoints** | Do not restart old jobs and create new out-of-scope sources. |

### No-resurrection test

~~~text
1. Migrated synthetic record A v1 exists on target.
2. Target applies contact correction/deletion decision D v5.
3. Replay old legacy CDC update v2 and duplicate create.
4. Assert target serving, cache, search and exports
   never expose v1 beyond any valid hold.
5. Verify replay is rejected/quarantined or reconciled,
   evidence records decision/source versions without raw PII.
~~~

**Broker delivery guarantees** do not ensure correctness across DB, vendor, cache, and backup; **version-aware fencing and current policy reconciliation** are required.

## 16. Caches, search, materialized views, and AI artifacts

Even when target is accurate, caches and derived representations may continue pointing to legacy or retaining excess data.

| Asset | Action |
| --- | --- |
| **Redis/application cache** | Namespace/key/TTL, principal/tenant scope, invalidate old values and stale fills. |
| **CDN/browser/mobile** | Validate headers/cache keys, no-store where required, policy-aware offline sync. |
| **Search index** | Old source documents, aliases, archived indices, field/ACL mappings, reindex scope. |
| **Vector index** | Chunks/embeddings, source ACL/tenant/purpose, deletion/correction reconciliation. |
| **AI summary/prompt cache** | Raw contact in context, generated outputs, and provider telemetry. |
| **Materialized view** | Refresh/backfill from current authorized source; remove old fields. |
| **BI/report cache** | Historical CSVs and dashboard extracts; recipient restrictions. |

### Do not downgrade labels because it is "just an embedding"

Embeddings, previews, and summaries may retain inferable details or raw text. Inspect **actual content/capability and source linkage** before deciding long retention or deletion. If an index does not support granular deletion, establish a **restriction and replacement plan** instead of claiming all-copies-cleared.

### Cache invalidation is not always enough

An old import job may **repopulate the cache** after invalidation. Test **stale writers, current authorization checks, index alias switches, and rollback replay**, not merely a GET after a single key DEL.

## 17. Logs, telemetry, metrics, and security audits post-migration

During migration, verbose debugging is often enabled to investigate errors. If left on, raw payloads/SQL parameters can persist in **application logs, traces, APM SaaS, metrics labels, CI outputs, and vendor support tickets**.

### Artifact types to handle

~~~text
Gateway request/response logs
Database SQL statement and bound parameters
ETL error samples, failed-row dumps
Queue/DLQ body dumps
OpenTelemetry span attributes
Error tracking attachments and session replay
Migration script stdout/stderr
CI HTML/JUnit reports and screenshots
Support ticket snippets and exported diagnostics
~~~

### Two distinct actions

1. **Stop unnecessary future collection**: roll back verbose flags, disable body capture, narrow metrics labels, update redaction rules.
2. **Disposition existing copies**: decide retention/hold per record class, restrict access, delete/expire eligible records, and record vendor-specific evidence.

### Audit metadata still needs protection

Keeping **who/what/when/decisionRef/assetRef/verificationRef** may be necessary, without keeping full old customer profiles. Opaque refs can still be linkable; audit stores still require IAM/classification/retention and must never be public.

## 18. Backups, restore points, and rollback window

This area is easy to get wrong: **keeping a rollback option** for an approved window is necessary, yet **using recovery as an excuse to keep raw source indefinitely** is not.

### Three requirement categories

| Category | What must be verified |
| --- | --- |
| **Rollback operational copy** | Window/conditions of use, restore approver, labels, access, and expiry. |
| **Routine backup/DR chain** | Full/incremental/WAL/PITR, key scope, retention, region, provider. |
| **Valid hold/evidence copy** | Record classes/subjects, restricted access, disposition after hold. |

### Restore-from-before-cutover test

~~~text
T0: Legacy snapshot has contactEmail=synthetic-old@example.invalid.
T1: Migrate target, approve cutover.
T2: Customer correction/deletion decision D removes old contact.
T3: Restore legacy snapshot in isolated, non-public environment.
T4: Load current decision/hold/classification ledger.
T5: Reconcile old records, disable old connectors and vendor egress.
T6: Verify API/search/CDC/export cannot serve old value outside scope.
T7: Record restore-path evidence, version and limitations.
~~~

### Physical backup destruction requires provability

A provider statement "objects scheduled for expiry" differs from "all media wiped". Assign **RETENTION_ACTIVE, EXPIRED_PENDING_DISPOSITION, PROVIDER_ATTESTED, VERIFIED_RESTORE_SUPPRESSION, UNKNOWN** per evidence rather than asserting **DELETED_EVERYWHERE**.

### Do not restore entire production to rescue one small file

System-wide restoration can resurrect thousands of lawfully deleted subject records. Use **isolated recovery, narrow data extraction, current decision reconciliation, and authorization**.

## 19. Third-party vendors, SaaS, and subcontractors

Migration may involve specialized migration vendors, target SaaS, email/SMS gateways, or AI document parsers. **Revoking integration credentials** stops only new access; it does not handle data the provider already received.

| Area | What must be checked |
| --- | --- |
| **Migration processor** | Staging exports, support cases, diagnostics, contract end, disposal evidence. |
| **Target SaaS** | Approved fields/purposes, tenant, region, subprocessors, retention/deletion controls. |
| **Legacy SaaS** | Offboarding/return/delete, archived workspaces, logs, AI features, backups. |
| **Remote support accounts** | JIT/admin grants, sessions, tokens, vendor workspace membership. |
| **AI/OCR services** | Prompts/docs/extracted text, inference retention/training terms, downstream copies. |
| **Integration connectors** | OAuth scopes, webhook URLs, background sync, API keys, retry queues. |

### Evidence outcomes have tiers

**REQUEST_ACCEPTED** does not mean **COMPLETED**; **VENDOR_REPORTED_COMPLETION** does not mean directly observed physical erasure; **INDEPENDENT_ASSESSMENT** supports only the controls/period in scope. Reports must retain **provider limitations, unknown backups, and outstanding recipients**.

### Contracts do not replace live flow checks

A vendor having a DPA/assurance report does not automatically prove new features/AI subprocessors are in scope. Cleanup requires **service/feature/recipient/data category mapping** and verification of the actual fieldset.

## 20. QA, development, CI, and production-derived fixtures

Migrations are often rehearsed repeatedly across **QA clones, dev snapshots, notebook datasets, screenshots, container volumes, and artifact stores**. Every copy derived from production retains the classification/retention of its actual content until **approved transformation and proof** are established.

### Fixture source classification

| Type | Handling |
| --- | --- |
| **Verified synthetic** | Suitable for testing logic; still check test credentials and side effects. |
| **Production-derived masked subset** | Keep provenance/review; evaluate linkability/residual risk. |
| **Production DB clone** | Restricted copy with owner, fields, retention, and access; not open to all CI by default. |
| **Recorded API/HAR/cURL** | Quarantine/redact headers, tokens, bodies before publishing. |
| **Screenshots/PDF/OCR** | Scan visible/hidden text and metadata, plus copy locations. |
| **CI/JUnit artifacts** | Logs/diffs/test reports may replicate raw sensitive data. |

### QA cleanup test

Seed synthetic fixtures in a test DB, run a migration dry-run, verify **cleanup of temp schemas, reports, queues, and volumes**, and confirm **no production egress**. Real customer data is never required to prove zero leftover temp files.

### Synthetic data is not automatically safe if wired to live endpoints

A fake email sent through a webhook/SMS/payment integration pointing to production can still trigger side effects. Test environments need **network isolation, separate credentials, and outbound allowlist/deny rules**.

## 21. IAM, service accounts, API tokens, and network egress

Post-migration, **temporary access** is often more dangerous than a powered-off server: an operator might use an old token to read both legacy and target, or a vendor connector may still hold read-all privileges.

### Access/assets to revoke or narrow

| Privilege/asset | Cleanup/verification |
| --- | --- |
| **Database users/roles** | Revoke unneeded grants; check sessions/connection pools and service principals. |
| **Cloud IAM roles/policies** | Narrow/delete migration policies; review wildcard S3/KMS/secret grants. |
| **OAuth grants/app registrations** | Revoke unused refresh tokens/scopes; inspect connected SaaS apps. |
| **API keys/service credentials** | Rotate/revoke source and migration tokens, not merely remove from code. |
| **SSH/bastion/remote access** | Remove temporary users, MFA bypasses, privileged sessions. |
| **Secrets vault grants** | Remove migration job identity access; review old secret versions. |
| **Firewall/private links/VPN** | Close migration egress paths and inbound allowlists. |
| **Storage bucket policies** | Restrict object list/read/export and presigned capabilities. |
| **Temporary break-glass** | Close approved sessions, audit privileged actions, restore baseline. |

### Lock down privileges before full deletion

If a **restricted recovery asset** is still required, revoke broad read/write and switch access to **break-glass with approvals** before reaching retention expiry. Never leave an **orphan archive** with no owner while granting broad access to the platform team.

### Live verification

Test with the **revoked principal** that object/DB reads, SaaS API calls, CSV exports, and cloud role assumptions are **all denied**. A screenshot of an IAM policy post-revoke does not prove **refresh tokens/active sessions** expired under provider semantics.

## 22. Encryption keys, secrets, and crypto-erasure

Migration may re-encrypt target data under a new key, while **legacy backups, staging files, and offsite copies** retain old keys or alternate plaintext copies. Deleting a shared key cannot selectively erase a single subject.

### Decision matrix

| Scenario | Decision required |
| --- | --- |
| **Staging encrypted with migration-only key** | Is that key still used by copies that must be retained? |
| **Shared KMS key across record classes** | Would key destruction break valid holds/invoices/DR assets? |
| **Old key versions rotated** | Do decrypt grants, backups, or escrow/recovery keys remain? |
| **Unencrypted intermediate dumps** | Key crypto-erasure does not affect plaintext copies. |
| **Rewrap target encryption** | Must the old data key be kept for approved restore windows? |
| **Vendor-managed key** | What evidence exists for disablement, destruction, scope, and alternate copies? |

### Verification differs from deletion claims

**Key disabled** may only temporarily block decryption; **key scheduled for deletion** differs from destroyed; **key destroyed** supports crypto-erasure only within **verified encryption coverage**. Reports must distinguish **KEY_ACCESS_REVOKED, KEY_DESTROY_SCHEDULED, KEY_DESTROY_CONFIRMED, PLAINTEXT_COPIES_UNKNOWN**.

### Secrets in logs/CI

A migration key/DB password leaked in CI logs must be **rotated/revoked**, not merely deleted from dashboard text. Synthetic secret canary tests help detect log sinks, whereas if a real secret leaks, follow the incident playbook.

## 23. Analytics, derived datasets, and exports

Warehouses may keep **old source data** as raw layers, intermediate views, derived metrics, or downloaded CSVs. Cleanup must separate **still-linkable raw data** from **privacy-reviewed aggregates**, never using the "analytics" label to justify indefinite retention.

| Asset | Risk | Option |
| --- | --- | --- |
| **Raw landing table** | Repeated full customer export | Retention/hold-aware purge or restricted archive. |
| **Curated dimension** | Unneeded contact/identity fields | Drop unnecessary columns; rematerialize target model. |
| **Fact/aggregate** | Small groups/differencing risk | Reassess disclosure risk and output purpose/recipients. |
| **Materialized view** | Old value persists after source correction | Refresh/recompute with current restrictions. |
| **BI dashboard cache** | Saved filters/exports and snapshots | Invalidate/dispose copies; restrict historical access. |
| **External CSV export** | Recipient may retain downloaded file | Recipient follow-up/contract; record limitations. |
| **Notebook temporary table** | Untracked source data in data scientist workspace | Discovery, approval check, and deletion/TTL. |

### How to identify unneeded columns

Compare **target consumer queries, API contracts, purpose inventory, field classification, and actual field usage**. Columns without approved consumers or kept "just in case for later" belong in **cleanup review**, though before dropping you must still check **valid holds, audits, foreign keys, and recovery**.

## 24. Legacy applications, routes, DNS, scheduled jobs, and webhook cleanup

Even after data moves, old endpoints may still **accept logins, read legacy data, send webhooks, emit events, or accept uploads**.

### What to shut down

- Old API routes/service deployments, **admin consoles**, direct database endpoints, port forwards.
- **DNS aliases and routing rules**; avoid old URLs resolving to weaker environments.
- No-longer-authorized scheduled tasks/backfills/reconciliation jobs.
- CDC connectors, queue consumers, webhook endpoints/callback subscriptions.
- Application configs, feature flags, environment variables pointing to source.
- OAuth clients, service mesh policies, VPN/private connections.
- Monitoring dashboards, alert rules, and on-call runbooks pointing to old jobs.
- Container registries/artifact repositories holding migration builds and debug outputs needing disposition.

### Do not delete endpoints needed for lawful retrieval

If audit/record retrieval must still serve **valid rights/purposes**, design **restricted archive retrieval** with IAM, logging, and retention instead of leaving a legacy read-all admin UI running. Good cleanup preserves lawful access requirements.

### Dependency tests

Send **synthetic requests** through old routes post-cutover; expect **safe redirects, denies, or controlled decommission responses** per contract, without auto-falling back to a stale source. Check background retries and webhook callbacks too.

## 25. Schemas, catalogs, data contracts, and post-migration documentation

Data cleanup does not stop at bytes. If schemas/catalogs still mark source as authoritative, other teams may accidentally **spin up new jobs from the old source**.

| Metadata artifact | Required work |
| --- | --- |
| **Source-of-record registry** | Update domain ownership and effective cutover version. |
| **Field/label vocabulary** | Preserve stable field refs; review new JSON/derived categories. |
| **Lineage edges** | Mark old producer disabled and target consumers current. |
| **API/event schema registries** | Mark deprecated/removed versions; define safe compatibility. |
| **Data catalog/search** | Remove misleading active availability; preserve audit history. |
| **Retention/hold inventory** | Assign ownership for archived records and backup copy refs. |
| **Deletion/correction propagation** | Repoint subject/record lookups to target and copies. |
| **Runbooks and emergency procedures** | Remove restore instructions using legacy commands that bypass current controls. |
| **Vendor register** | Update processors/subprocessors/recipient scope/offboarding evidence. |

### Removing active status does not mean deleting audit history

An old catalog entry may still need **lineage evidence** for historic data disclosure, correction, or incident response. Set **active=false/decommissionedAt** while keeping permitted metadata in a restricted governance store, instead of erasing provenance and losing backup traceability.

## 26. Cleanup workflow: per-copy state machine and approver gates

A workflow can define distinct states for data and infrastructure:

~~~text
DISCOVERED
  -> CLASSIFIED_AND_OWNED
  -> DEPENDENCY_CHECKED
  -> RETENTION_AND_HOLD_REVIEWED
  -> DISPOSITION_APPROVED
  -> ACCESS_RESTRICTED
  -> ACTION_IN_PROGRESS
  -> ACTION_REPORTED
  -> VERIFIED_IN_SCOPE
  -> CLOSED_WITH_LIMITATIONS_OR_FULL_SCOPE

Exception paths:
  UNKNOWN_COPY / UNKNOWN_OWNER
  ROLLBACK_HOLD
  VALID_LEGAL_HOLD
  RETRY_REQUIRED
  PROVIDER_ATTESTED_ONLY
  DELETION_NOT_SUPPORTED
  MISMATCH_OR_RESURRECTION_FOUND
  FAILED_REQUIRES_REMEDIATION
~~~

### Assurance levels

- **ACTION_QUEUED**: job queued, not proven.
- **ACTION_ACCEPTED**: external API accepted request.
- **ACTION_REPORTED_COMPLETED**: job reported done, not independently verified.
- **VERIFIED_ACCESS_DENIED**: tested read/export paths no longer serve data.
- **VERIFIED_CONTENT_DISPOSITION**: store/content state observed within scope.
- **PROVIDER_ATTESTED_WITH_LIMITATIONS**: vendor stated completion within specified bounds.
- **RETAIN_RESTRICTED_UNDER_HOLD**: data lawfully retained but unusable outside purpose.

**Never collapse all states into a single clean=true boolean.** A backup can be **RETAIN_RESTRICTED** while target is **LIVE_ACTIVE** and legacy staging is **PURGED**; that is a valid state when each asset carries the proper decision.

## 27. RACI and separation of duties in cleanup

| Role | Responsibility |
| --- | --- |
| **Migration lead** | Timeline, cutover acceptance, rollback strategy, and dependency list. |
| **Data owner** | Field/record necessity, source/target mapping, classification, purpose. |
| **Records/privacy governance** | Retention/hold/deletion/correction scope and decision authority. |
| **Platform/DB owner** | Executing restricted access, DB/staging/backup controls, and evidence. |
| **Security owner** | IAM/secrets/network, encryption/key impact, and runtime negative tests. |
| **Integration/vendor owner** | SaaS/CDC/webhook/subprocessor offboarding and attestation. |
| **Test/reconciliation owner** | Synthetic E2E, checksum/key parity, no-resurrection, rollback/restore tests. |
| **Independent approver/auditor** | Reviewing destructive plans and risk-based exceptions/closure evidence. |

### Never let a "Purge all" button replace approvals

An operator running commands may have technical access without the **authority** to destroy a record class under hold. Require a **change ticket/ref, exact target inventory, staged operations, approval, and post-action verification**; production operator privileges do not replace data owner/legal review.

### Ownership of unknown artifacts

If an artifact lacks an owner, **do not auto-assign it to "every team"** and ignore it. Assign an accountable owner, quarantine/restrict it, use discovery to trace provenance, and finalize only once a decision is approved.

## 28. Cleanup decision matrix: retain, delete, quarantine, or re-evaluate?

| Condition | Candidate action | Required evidence |
| --- | --- | --- |
| Staging file no longer needed, no hold | PURGE in the right store/versions | Owner approval, object/state/read probes. |
| Legacy row under valid hold | RETAIN_RESTRICTED or migrate to governed archive | Hold scope and restricted access. |
| Rollback window still valid | QUARANTINE_RESTRICTED_RECOVERY | Approved expiry, break-glass, restore test. |
| Backup within approved retention | RETAIN_CONTROLLED_UNTIL_TRIGGER | Backup policy, key scope, restore reconciliation. |
| Old OAuth token unused | REVOKE/ROTATE | Token/grant status, failed unauthorized access tests. |
| Unknown staging object contains PII | RESTRICT_AND_REVIEW | Classification/provenance, no egress. |
| Vendor received full export | OFFBOARD/DISPOSITION_REQUEST | Vendor receipt, attestation scope, unknown copies. |
| Derived AI prompt/embedding | EVALUATE_AND_PURGE_OR_RESTRICT | Source refs, provider retention/deletion capabilities. |
| Duplicate analytics data lacking purpose | DELETE/RECREATE_MINIMAL | Consumer approval and no-serving tests. |
| Security evidence under lawful hold | RETAIN_EVIDENCE_ONLY | Class/hold/owner/review date; no broad raw access. |
| Suspicious exposure during migration | CONTAIN/INCIDENT_REVIEW | Exposure scope, recipients, evidence, safe remediation. |

### Policy decides, not file names

Never decide "DELETE" just because a path contains **tmp**, or "RETAIN" just because a bucket is named archive. Base decisions on **asset content, copy lineage, approved purpose, retention/holds, usage, and risk**.

## 29. Policy-as-data YAML for post-migration cleanup

The example below is a **policy model for teaching and testing**; it does not execute directly in PostgreSQL, Kubernetes, cloud, or SaaS.

~~~yaml
postMigrationCleanupPolicy:
  policyRef: POST_MIGRATION_DATA_CLEANUP
  version: "3.0"
  approvalState: APPROVED
  scope:
    serviceRef: commerce-customer-platform
    migrationRunRef: migration-run-test-2026-11
    sourceRef: legacy-customer-db
    targetRef: customer-sor-v2
    environment: production
  registryRefs:
    dataInventory: DATA_ASSET_AND_COPY_CATALOG
    classifications: FIELD_CLASSIFICATION_REGISTRY
    purposes: PROCESSING_PURPOSE_REGISTRY
    retentionAndHolds: RECORD_LIFECYCLE_AND_HOLD_REGISTRY
    subjectDecisions: CURRENT_DELETION_CORRECTION_LEDGER
    lineage: SOURCE_TO_SINK_DATA_FLOW_GRAPH
    access: IAM_AND_SECRETS_INVENTORY
  preconditions:
    cutoverAccepted: REQUIRED
    reconciliationApproved: REQUIRED
    sourceOfTruthRegistered: REQUIRED
    unknownWritersBlocked: REQUIRED
    rollbackWindowApproved: REQUIRED
    validHoldReviewComplete: REQUIRED
    dataSubjectDecisionReconciliation: REQUIRED
    targetAuthorizationAndClassificationTests: REQUIRED
  discovery:
    include:
      - legacy_tables_views_history_and_partitions
      - database_replicas_and_backups
      - snapshots_extracts_staging_and_spill_files
      - cdc_topics_dlq_retry_and_replay
      - object_versions_previews_and_ocr
      - cache_cdn_search_and_vector_index
      - data_warehouse_exports_and_notebooks
      - logs_apm_incident_and_ci_artifacts
      - vendors_saas_subprocessors_and_ai
      - temporary_credentials_and_network_routes
    unknownCopyAction: RESTRICT_AND_REVIEW
  disposition:
    requireAssetCopyVersionAndOwner: true
    preserveRecordClassRetentionAndValidHolds: true
    prohibitBroadHardDeleteWithoutScopeApproval: true
    requireCopySpecificDecision: true
    preferMinimalAuditMetadataOverRawEvidence: true
    requireCurrentClassificationAndPurposeChecks: true
    requireIdempotentTasksAndStatusReconciliation: true
    requireActualReaderAndWriterDenyTests: true
  rollbackAndRestore:
    keepOnlyApprovedRestrictedRecoveryCopies: true
    requireExactRollbackExpiryOrReviewTrigger: true
    prohibitServingBeforeCurrentDecisionReconciliation: true
    prohibitOldCdcReplayReactivatingDeletedValues: true
    requireIsolatedSyntheticRestoreTest: true
  accessAndSecrets:
    revokeTemporaryServiceAccountsAndTokens: true
    recheckSessionsAndRefreshTokens: true
    restrictLegacyDatabaseAndObjectReaders: true
    closeMigrationNetworkPathsAndWebhooks: true
    reviewKmsKeyScopeAndOldDecryptGrants: true
  thirdParties:
    requireVendorDisposalOrRestrictedRetentionEvidence: true
    includeSubprocessorsAndOptionalAiFeatures: true
    separateAcceptedReportedAndVerifiedOutcomes: true
    doNotClaimPhysicalErasureWithoutAppropriateEvidence: true
  testing:
    useVerifiedSyntheticFixturesByDefault: true
    requireCrossTenantAndOverDeletionNegativeTests: true
    requireNoResurrectionAndStaleWriterTests: true
    requireNoUnapprovedRawFieldInTargetOrExports: true
    requireLogAndArtifactCanaryChecks: true
    requireBackupRestoreCurrentPolicyTests: true
    requirePerCopyEvidenceAndCoverageLimitations: true
  closure:
    requireOwnerApprovalAndEvidenceRefs: true
    allowVerifiedRestrictedRetentionForValidHolds: true
    doNotTreatUnknownCopiesAsDeleted: true
    preserveSourceTargetLineageAndDecisionHistory: true
    reportScopeVersionsAndOutstandingCopies: true
  reOpenTriggers:
    - newly_discovered_copy
    - vendor_subprocessor_or_region_change
    - new_legacy_writer_or_unexpected_cdc_event
    - subject_data_resurrection_on_restore
    - retention_or_hold_policy_change
    - credential_or_key_access_drift
    - audit_evidence_or_classification_gap
~~~

### Policy applies only with enforcement

A YAML stating requireNoResurrectionAndStaleWriterTests does not block old imports by itself. You need **workflows, IAM, consumer checks, outbox/version fencing, and executed tests**. Data owners and security must inspect **actual evidence** before accepting closure.

## 30. Cleanup manifest JSON and per-copy evidence

A manifest can link **cutover, scope, retention/holds, operations, and state** for each asset without embedding raw PII.

~~~json
{
  "cleanupRunRef": "cleanup-run-opaque-35",
  "migrationRunRef": "migration-run-test-2026-11",
  "policyRef": "POST_MIGRATION_DATA_CLEANUP@3.0",
  "sourceRef": "legacy-customer-db",
  "targetRef": "customer-sor-v2",
  "cutoverAcceptanceRef": "cutover-approval-opaque-6",
  "dataInventoryVersionRef": "ASSET_COPY_CATALOG@13",
  "classificationVersionRef": "FIELD_LABELS@6",
  "retentionAndHoldReviewRef": "record-class-review-opaque-12",
  "subjectDecisionLedgerVersion": 25,
  "summary": {
    "knownCopies": 5,
    "verifiedDisposed": 2,
    "retainedRestrictedWithApproval": 1,
    "verifiedAccessDisabled": 1,
    "providerAttestedOnly": 1,
    "unknownCopies": 0
  },
  "perCopy": [
    {
      "copyRef": "legacy-staging-bucket-v3",
      "action": "PURGE_APPROVED_VERSIONS",
      "state": "VERIFIED_DISPOSED_IN_SCOPE",
      "evidenceRef": "object-inventory-probe-opaque-1"
    },
    {
      "copyRef": "old-etl-temp-schema",
      "action": "PURGE_APPROVED_TABLES",
      "state": "VERIFIED_DISPOSED_IN_SCOPE",
      "evidenceRef": "sql-cleanup-probe-opaque-2"
    },
    {
      "copyRef": "legacy-invoice-hold-archive",
      "action": "RETAIN_RESTRICTED",
      "state": "HOLD_APPLIED_AND_ACCESS_VERIFIED",
      "evidenceRef": "hold-and-iam-opaque-3"
    },
    {
      "copyRef": "legacy-service-account",
      "action": "REVOKE",
      "state": "VERIFIED_ACCESS_DISABLED",
      "evidenceRef": "negative-auth-probe-opaque-4"
    },
    {
      "copyRef": "vendor-migration-backup",
      "action": "DISPOSE_OR_RESTRICT_AS_APPROVED",
      "state": "PROVIDER_ATTESTED_WITH_LIMITATIONS",
      "evidenceRef": "provider-letter-opaque-5",
      "limitations": ["NO_DIRECT_PHYSICAL_MEDIA_OBSERVATION"]
    }
  ],
  "overallState": "CLOSED_WITH_EXPLICIT_LIMITATIONS",
  "recordedAt": "2026-11-30T10:00:00Z"
}
~~~

### Numbers must match the data model

The illustrative manifest uses **knownCopies=5**, which includes a **principal**; in production, separate **data copies, credentials, jobs, and network routes** rather than mixing everything into the same copy count. Those action groups help reporting, while the primary metric needs a clear grain.

### Closing with limitations

**CLOSED_WITH_EXPLICIT_LIMITATIONS** is valid only if governance approves the outstanding/attested statuses within scope; it must not be interpreted as all physical bytes being destroyed. If an unknown copy with potential exposure exists, **REVIEW/CONTAIN** instead of closing the procedure.

## 31. PostgreSQL schema for cleanup registry, decisions, and verification

The schema below is a **governance metadata model**. It holds no customer records and performs no deletion on source tables. Production requires **foreign keys to registries, immutable audit/event history, row/tenant-level IAM, concurrency/version checks, deletion task leasing**, and separate approval workflows.

~~~sql
CREATE SCHEMA IF NOT EXISTS migration_cleanup;

CREATE TABLE migration_cleanup.migration_run (
    run_ref                  text PRIMARY KEY,
    source_asset_ref         text NOT NULL,
    target_asset_ref         text NOT NULL,
    data_inventory_ref       text NOT NULL,
    classification_ref       text NOT NULL,
    cutover_decision_ref     text NOT NULL,
    rollback_policy_ref      text NOT NULL,
    data_owner_ref           text NOT NULL,
    run_state                text NOT NULL,
    accepted_at              timestamptz
);

CREATE TABLE migration_cleanup.cleanup_asset (
    asset_ref                text PRIMARY KEY,
    migration_run_ref        text NOT NULL
        REFERENCES migration_cleanup.migration_run(run_ref),
    asset_type_ref           text NOT NULL,
    source_lineage_ref       text NOT NULL,
    asset_version_ref        text NOT NULL,
    data_category_ref        text NOT NULL,
    effective_label_ref      text NOT NULL,
    record_class_ref         text NOT NULL,
    approved_purpose_ref     text NOT NULL,
    retention_policy_ref     text NOT NULL,
    hold_decision_ref        text,
    owner_ref                text NOT NULL,
    current_state            text NOT NULL,
    last_discovered_at       timestamptz NOT NULL
);

CREATE TABLE migration_cleanup.cleanup_decision (
    decision_ref             text PRIMARY KEY,
    asset_ref                text NOT NULL
        REFERENCES migration_cleanup.cleanup_asset(asset_ref),
    decision_version         bigint NOT NULL,
    disposition_action_ref   text NOT NULL,
    approval_ref             text NOT NULL,
    approval_policy_ref      text NOT NULL,
    rollback_review_ref      text NOT NULL,
    decision_state           text NOT NULL,
    effective_at             timestamptz NOT NULL,
    UNIQUE (asset_ref, decision_version)
);

CREATE TABLE migration_cleanup.cleanup_task (
    task_ref                 text PRIMARY KEY,
    decision_ref             text NOT NULL
        REFERENCES migration_cleanup.cleanup_decision(decision_ref),
    target_ref               text NOT NULL,
    operation_ref            text NOT NULL,
    idempotency_ref          text NOT NULL,
    attempt_count            integer NOT NULL DEFAULT 0,
    task_state               text NOT NULL,
    reason_code              text,
    created_at               timestamptz NOT NULL,
    last_attempt_at          timestamptz,
    completed_at             timestamptz,
    UNIQUE (decision_ref, target_ref, idempotency_ref)
);

CREATE TABLE migration_cleanup.cleanup_verification (
    verification_ref         text PRIMARY KEY,
    task_ref                 text NOT NULL
        REFERENCES migration_cleanup.cleanup_task(task_ref),
    method_ref               text NOT NULL,
    evidence_ref             text NOT NULL,
    assurance_state          text NOT NULL,
    observed_asset_version   text NOT NULL,
    source_policy_version    text NOT NULL,
    verified_at              timestamptz NOT NULL
);

CREATE TABLE migration_cleanup.cleanup_dependency (
    dependency_ref           text PRIMARY KEY,
    migration_run_ref        text NOT NULL
        REFERENCES migration_cleanup.migration_run(run_ref),
    producer_ref             text NOT NULL,
    consumer_ref             text NOT NULL,
    action_ref               text NOT NULL,
    current_access_state     text NOT NULL,
    verified_at              timestamptz
);

CREATE TABLE migration_cleanup.cleanup_exception (
    exception_ref            text PRIMARY KEY,
    asset_ref                text
        REFERENCES migration_cleanup.cleanup_asset(asset_ref),
    exception_type_ref       text NOT NULL,
    authority_ref            text NOT NULL,
    scope_ref                text NOT NULL,
    review_due_at            timestamptz,
    resolution_state         text NOT NULL
);
~~~

### Data model needs separate dimensions

One asset can contain **multiple data categories/record classes/holds**; the single category/class per asset above only illustrates structure. Production must split **assetField/recordClass** or use **bridge tables** with scoped retention decisions; never infer from the sample table that one table holds only one data type.

### Avoid storing sensitive data in the registry

**assetRef/subjectRef** metadata can be linkable, so the registry requires controls, and never add full emails, addresses, document images, SQL result payloads, or access tokens to cleanup_task for debugging.

## 32. SQL queries to inventory pending assets, missing proofs, and live dependencies

The queries below **read governance metadata only**; they are investigative signals, not comprehensive proof of data deletion.

~~~sql
-- Copies/artifacts lacking a complete disposition decision.
SELECT
    a.migration_run_ref, a.asset_ref, a.asset_type_ref,
    a.record_class_ref, a.current_state, a.owner_ref
FROM migration_cleanup.cleanup_asset AS a
WHERE a.current_state IN (
    'DISCOVERED', 'UNKNOWN', 'REVIEW_REQUIRED',
    'RETAIN_RESTRICTED', 'PENDING_DISPOSITION'
)
ORDER BY a.migration_run_ref, a.asset_ref;

-- Tasks reported completed without separate verification.
SELECT
    t.task_ref, t.decision_ref, t.target_ref, t.operation_ref
FROM migration_cleanup.cleanup_task AS t
WHERE t.task_state = 'COMPLETED'
  AND NOT EXISTS (
      SELECT 1
      FROM migration_cleanup.cleanup_verification AS v
      WHERE v.task_ref = t.task_ref
  );

-- Legacy dependencies not yet disabled or verified.
SELECT
    migration_run_ref, dependency_ref,
    producer_ref, consumer_ref,
    action_ref, current_access_state
FROM migration_cleanup.cleanup_dependency
WHERE current_access_state NOT IN (
    'DISABLED_AND_VERIFIED', 'RESTRICTED_WITH_APPROVAL'
)
   OR verified_at IS NULL;

-- Cutover migrations with unknown/pending assets remaining.
SELECT
    m.run_ref, m.source_asset_ref, m.target_asset_ref,
    COUNT(a.asset_ref) FILTER (
        WHERE a.current_state IN ('UNKNOWN', 'PENDING_DISPOSITION')
    ) AS outstanding_assets
FROM migration_cleanup.migration_run AS m
LEFT JOIN migration_cleanup.cleanup_asset AS a
  ON a.migration_run_ref = m.run_ref
WHERE m.run_state = 'CUTOVER_ACCEPTED'
GROUP BY m.run_ref, m.source_asset_ref, m.target_asset_ref;

-- Exceptions with open reviews or upcoming due dates per business policy.
SELECT
    exception_ref, asset_ref, exception_type_ref,
    scope_ref, resolution_state, review_due_at
FROM migration_cleanup.cleanup_exception
WHERE resolution_state <> 'CLOSED'
ORDER BY review_due_at NULLS FIRST;
~~~

### COUNT = 0 does not guarantee zero remaining copies

Queries inspect only assets **entered into the registry**. If a notebook export or SaaS telemetry lacks an assetRef, query results cannot detect it. Use **independent discovery/diff and a coverage denominator**; never treat 0 outstanding as certification that all copies are destroyed.

## 33. Sample SQL to verify per-field cleanup without overly broad deletion

The example below illustrates **read-only preflight checks** when legacy contact fields are slated for deletion/suppression while held invoices remain retained. It assumes parameters come from **trusted context**, never taking an unverified tenantRef from a user.

~~~sql
-- Count contact fields in the exact scope needing review.
SELECT
    tenant_ref,
    COUNT(*) AS eligible_contact_rows
FROM legacy_customer_profile
WHERE tenant_ref = :trusted_tenant_ref
  AND record_class_ref = 'CUSTOMER_CONTACT'
  AND lifecycle_state = 'ELIGIBLE_FOR_DISPOSITION'
GROUP BY tenant_ref;

-- Check count of held records that must be excluded from broad destructive actions.
SELECT
    COUNT(*) AS valid_hold_records
FROM legacy_record_holds
WHERE tenant_ref = :trusted_tenant_ref
  AND hold_state = 'VALID'
  AND subject_scope_ref = :approved_scope_ref;

-- Verify application target fields are minimized after transform.
-- Avoid SELECT * on mixed tables; select only approved field paths.
SELECT
    order_ref,
    status,
    updated_at
FROM target_order_status
WHERE tenant_ref = :trusted_tenant_ref
  AND order_ref = :synthetic_test_order_ref;
~~~

### Why not show direct DELETE FROM commands?

A destructive command on a live table must know the environment's **schema, constraints, triggers, holds, isolation, exact per-row authority, and rollback strategy**. Documentation cannot know those details. Sample SQL stops at **scope preflight/verification**, while execution needs an **approved migration cleanup service/procedure**, negative tests, and per-copy evidence.

### Testing for over-deletion

Beyond confirming eligible contact records are no longer used, assert that **other tenants and held invoices remain intact**, retained account references are not orphaned, and target still satisfies approved business workflows.

## 34. Pseudocode: safe cleanup orchestrator and decision gates

An orchestrator must **block destructive actions when scope/holds/dependencies are unclear**; it must **track each copy**, rather than committing a single migrationClean boolean.

~~~text
function planPostMigrationCleanup(migrationRunRef, actor):
    run = trustedMigrationRegistry.get(migrationRunRef)
    if not trustedAuthorization.canManageCleanup(actor, run):
        return DENY("CLEANUP_ACTION_NOT_AUTHORIZED")

    gates = validateCutoverAndRollbackGates(run)
    if not gates.passed:
        return BLOCK_AND_REVIEW(gates.failedRefs)

    assets = trustedCopyInventory.discoverAndReconcile(run)
    if assets.hasUnknownOwnersOrSensitiveCopies:
        restrictUnknownCopiesAndOpenOwnerFindings(assets)

    for asset in assets:
        classification = trustedClassificationRegistry.current(asset)
        lifecycle = trustedRetentionAndHoldEngine.current(asset)
        subjectDecisions = trustedSubjectDecisionLedger.current(asset)

        if classification.unknown or lifecycle.unknown:
            registerDecision(asset, "RESTRICT_AND_REVIEW")
            continue

        if lifecycle.hasValidHold:
            registerDecision(asset, "RETAIN_RESTRICTED", lifecycle.holdRef)
            continue

        if run.rollbackWindowStillOpen and asset.requiredForRecovery:
            registerDecision(asset, "RESTRICTED_ROLLBACK_COPY", run.rollbackPolicy)
            continue

        if asset.unneededForCurrentApprovedPurpose:
            registerDecision(asset, "PURGE_OR_DISABLE", lifecycle.policyRef)
        else:
            registerDecision(asset, "CONTINUE_CONTROLLED_USE")

    return PLAN_WITH_OWNERS_DECISIONS_AND_EVIDENCE_REQUIREMENTS

function executeAndVerifyCleanup(plan, actor):
    requireApprovedPlanAndExactAssetVersions(plan, actor)
    enforceLegacyWriteAndEgressRestrictions(plan)

    for decision in plan.approvedDecisions:
        if decision.isStaleAgainstCurrentPolicyOrHolds():
            quarantineTaskAndReplan(decision)
            continue
        if decision.action == "RETAIN_RESTRICTED":
            verifyRestrictedAccessAndRecordReviewSchedule(decision)
        else:
            result = runIdempotentScopedAction(decision)
            evidence = verifyWithApprovedMethod(result, decision)
            recordMetadataOnlyEvidence(decision, evidence)

    verifyNoLegacyWritersOrUnexpectedConsumers()
    verifyRestoreWouldApplyCurrentDeletionAndHoldDecisions()
    verifyTenantIsolationAndNoResurrectionWithSyntheticProbes()
    outstanding = discoverNewCopiesAndFindUnverifiedDecisions(plan)
    return reportVerifiedScopeAndOutstandingLimitations(outstanding)
~~~

### One point requiring adjustment for real workflows

The pseudocode above prioritizes a hold when it is **currently valid for the right scope**. Production must handle **multi-record-class assets, partial holds, record generations, owner approvals, and cross-system races**; never apply a mechanical `if hold then retain entire database`.

### Do not self-grant authority from migrationRunRef

An actor knowing a migration ID cannot run a purge unilaterally. Authorization must verify **operation, asset, environment, tenant, role, approval decision, and change window**.

## 35. Java reference model: cleanup decisions based on hold/rollback/necessity

To separate **decision logic** from actual destruction, you can write a pure function. The example below uses Java 17 and inputs supplied by **trusted governance services**. It does not connect directly to databases, vendors, or KMS.

~~~java
package com.example.dataprotection.migration;

import java.util.Objects;

enum CleanupAction {
    PURGE_ELIGIBLE,
    RETAIN_RESTRICTED_HOLD,
    RETAIN_RESTRICTED_ROLLBACK,
    CONTINUE_APPROVED_USE,
    RESTRICT_AND_REVIEW
}

record CleanupContext(
    String assetRef,
    String migrationRunRef,
    long decisionVersion,
    boolean classificationVerified,
    boolean lifecyclePolicyVerified,
    boolean validHoldInScope,
    boolean requiredForApprovedRollback,
    boolean rollbackWindowOpen,
    boolean neededForCurrentApprovedPurpose
) {
    CleanupContext {
        Objects.requireNonNull(assetRef);
        Objects.requireNonNull(migrationRunRef);
    }
}

record CleanupDecision(
    String assetRef,
    CleanupAction action,
    long decisionVersion
) {}

final class PostMigrationCleanupPolicy {
    private PostMigrationCleanupPolicy() {}

    static CleanupDecision decide(CleanupContext input) {
        Objects.requireNonNull(input);
        CleanupAction action;
        if (input.decisionVersion() <= 0
            || !input.classificationVerified()
            || !input.lifecyclePolicyVerified()) {
            action = CleanupAction.RESTRICT_AND_REVIEW;
        } else if (input.validHoldInScope()) {
            action = CleanupAction.RETAIN_RESTRICTED_HOLD;
        } else if (input.requiredForApprovedRollback()
                   && input.rollbackWindowOpen()) {
            action = CleanupAction.RETAIN_RESTRICTED_ROLLBACK;
        } else if (input.neededForCurrentApprovedPurpose()) {
            action = CleanupAction.CONTINUE_APPROVED_USE;
        } else {
            action = CleanupAction.PURGE_ELIGIBLE;
        }
        return new CleanupDecision(
            input.assetRef(), action, input.decisionVersion()
        );
    }
}
~~~

### Limitations of the model

The model accepts **asset-level booleans** and cannot express **partial holds within a database**, record-class-specific expiries, source-to-sink ownership, or backup key hierarchies. Production needs **per-field/record-class decomposition or scoped decisions**; never trigger PURGE_ELIGIBLE based solely on booleans from a client.

### Why is the fallback RESTRICT_AND_REVIEW?

If classification/lifecycle or decision version is unclear, immediate deletion could break a hold, whereas keeping and broadly sharing it could violate privacy. **Restricting for review** is a governed intermediate state, not indefinite raw data retention.

## 36. JUnit 5: negative tests preventing accidental deletion

These tests illustrate the logic in Section 35; they **have not been executed in a repository** and are not proof of backup/vendor disposal.

~~~java
package com.example.dataprotection.migration;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;

class PostMigrationCleanupPolicyTest {
    private static CleanupContext fixture(
        boolean verified,
        boolean hold,
        boolean rollback,
        boolean needed
    ) {
        return new CleanupContext(
            "synthetic-asset-opaque-1",
            "synthetic-migration-run-1",
            3,
            verified, verified,
            hold, rollback, rollback, needed
        );
    }

    @Test
    void noPurposeNoHoldNoRollbackIsEligibleToPurge() {
        CleanupDecision result = PostMigrationCleanupPolicy.decide(
            fixture(true, false, false, false)
        );
        assertEquals(CleanupAction.PURGE_ELIGIBLE, result.action());
    }

    @Test
    void validHoldPreventsAssetPurge() {
        CleanupDecision result = PostMigrationCleanupPolicy.decide(
            fixture(true, true, false, false)
        );
        assertEquals(
            CleanupAction.RETAIN_RESTRICTED_HOLD, result.action()
        );
    }

    @Test
    void authorizedRollbackCopyRemainsRestricted() {
        CleanupDecision result = PostMigrationCleanupPolicy.decide(
            fixture(true, false, true, false)
        );
        assertEquals(
            CleanupAction.RETAIN_RESTRICTED_ROLLBACK, result.action()
        );
    }

    @Test
    void currentApprovedUseIsNotDestroyed() {
        CleanupDecision result = PostMigrationCleanupPolicy.decide(
            fixture(true, false, false, true)
        );
        assertEquals(
            CleanupAction.CONTINUE_APPROVED_USE, result.action()
        );
    }

    @Test
    void unverifiedClassificationFailsSafely() {
        CleanupDecision result = PostMigrationCleanupPolicy.decide(
            fixture(false, false, false, false)
        );
        assertEquals(
            CleanupAction.RESTRICT_AND_REVIEW, result.action()
        );
    }
}
~~~

### Additional tests needed at the integration layer

- Actor A has no permission to purge tenant B resources.
- Rollback window has expired while a **hold remains**: do not delete held records.
- One database containing multiple record classes: process only the **eligible subset**.
- Legacy writer reappears post-cutover: deny/quarantine.
- Event v2 arrives after deletion v5: **no-resurrection**.
- Vendor API returns accepted but not yet completed: do not close task.
- Backup restore must not serve restricted data without prior reconciliation.

### Purpose of unit tests

They verify **local state logic**, without containers, real data, or cloud permissions. Integration tests are what verify **actual SQL/actions/recipients/evidence**.

## 37. CI/CD gates and staged execution plan

Cleanup can be destructive, so separate **planning** from **execution**. CI checks schemas/contracts and synthetic scenarios, whereas production actions run only with the **proper approved plan and change window**.

~~~mermaid
flowchart TD
    A["Cutover accepted + data inventory diff"] --> B["Discover copies, rights, jobs and vendors"]
    B --> C["Classify purpose, retention, holds and rollback"]
    C --> D{"Unknown asset/owner or critical gate failed?"}
    D -->|Yes| Q["Restrict and open review finding"]
    D -->|No| E["Generate scoped cleanup manifest"]
    E --> F["Dry-run dependency and per-class impact"]
    F --> G["Independent approval for destructive operations"]
    G --> H["Revoke legacy write/egress paths"]
    H --> I["Execute idempotent per-copy actions"]
    I --> J["Verify data, IAM, replay, restore and vendor evidence"]
    J --> K{"Coverage and exceptions acceptable?"}
    K -->|No| Q
    K -->|Yes| L["Close with explicit scope and limitations"]
    L --> M["Continuous discovery and drift alerts"]
    M -->|New copy or writer| B
    Q --> N["Fix gap or obtain scoped decision"]
    N --> C
~~~

### Separate safety and liveness

**Safety:** while cleanup is pending, data must never be served outside current policy; over-deletion must be blocked. **Liveness:** eligible copies are eventually disposed or have a transparent exception/owner/status. Never treat slow liveness as justification to fail-open sensitive egress.

### Dry runs do not replace verification

Dry runs produce **planned targets/expected impact**, not proof that cleanup executed. During execution, compare actual **assets/versions/affected counts/evidence** with the plan; unexpected drift must **stop/re-review**, rather than continuing to purge against an old wildcard target.

## 38. Post-migration end-to-end test matrix

| Scenario | Expected |
| --- | --- |
| Target schema contains new field lacking classification | RESTRICT/REVIEW; do not default to public. |
| Cutover not yet accepted by owner | Do not drop legacy DB or backups. |
| Target matches row count only while missing relationships | Reconciliation FAIL; cleanup blocked. |
| Source still has an unknown writer | Fence/restrict; raise dependency finding. |
| Legacy endpoint still returns raw contact | Deny/decommission/control path. |
| Old dual-write continues writing emails post-cutover | No-resurrection gate detects/fails. |
| Target moves contactEmail into nested JSON | Field label and minimization test. |
| JOIN migration causes tenant mixing | Cross-tenant negative test DENY. |
| Staging temp CSV holds identity document refs | Sensitive copy label; restricted purge plan. |
| Object key deleted while versions remain | Per-version lifecycle/evidence. |
| Multipart orphaned uploads | Stale parts cleanup within approved policy. |
| Staging table contains invoices under valid hold | No broad DROP; segregate held records. |
| Analytics raw table keeps unneeded fields | Purpose review; minimize/restrict before closure. |
| BI aggregate has group size 1 | Inference review; never auto-anonymous. |
| Legacy CDC continues on topic | Producer disabled; topic/copy lifecycle measured. |
| Old UPDATE replay after target deletion | Reject stale data reactivation. |
| DLQ contains raw before-image | Restricted copy + retention/disposal decision. |
| Retry consumer uses legacy credentials | Revoke + negative auth test. |
| Redis key still holds raw customer contact | Invalidate and prevent stale refill. |
| CDN caches target response for wrong tenant | Tenant-aware negative test. |
| Search index still holds old document/preview | Query and object-version probes. |
| Vector chunks derived from deleted ticket | ACL-aware retrieval invalidation. |
| AI summary logs raw support content | Provider/feature/copy lifecycle review. |
| Production QA clone remains open to access | Restrict/remove; synthetic replacement. |
| CI logs contain connection password | Secret revoke/rotate and log cleanup. |
| Migration service token still active | Revoke and assert denied grant. |
| OAuth refresh token valid post-cutover | Revoke actual token session, not config-only. |
| Vendor API returns 202 accepted deletion | Task PENDING, not verified complete. |
| Vendor backup only attested | Explicit assurance limitation. |
| Cloud bucket in unapproved region | Contain region/recipient issue. |
| Old KMS key shared with held records | No unilateral crypto-shred. |
| Target re-keyed while raw CSV plaintext remains | Alternate plaintext copy finding. |
| Backup from before subject deletion restored | Apply current decision before serving. |
| PITR WAL contains historical PII | Controlled retention and restore test, not "deleted all". |
| Rollback window valid and approved | Restricted recovery copy, timed review. |
| Rollback expired with no other obligation | Eligible purge with scoped approval. |
| Valid hold newly applied during task | Replan/pause based on current decision. |
| Subject correction occurs during dual-read | Target and indexes reflect approved latest value. |
| Deleted customerRef reused for new generation | Old cleanup event does not delete new record. |
| Shared CI report retains synthetic token | Check effective capability and revoke if needed. |
| Old DNS endpoint routes to stale database | Safe deny/redirect, no fallback. |
| Cron job restarts old ETL | Job/credential/network gate prevents publish. |
| Source-of-record registry still points legacy | Metadata drift detected; no closure. |
| Data map omits APM logging vendor | Unknown copy discovery opens finding. |
| Copy removed while audit proof stores raw payload | Evidence minimization failure. |
| Migration team deletes valid invoice | Over-deletion test FAIL; incident/recovery review. |
| Another tenant's data modified by cleanup | Cross-tenant containment and negative assertion. |
| One source table used by unregistered consumer | Dependency inventory incomplete; no destructive action. |
| Vendor export downloaded externally | No physical deletion claim outside control; follow-up. |
| Provider states storage expires eventually | Retention/attestation state, not verified purge. |
| Exception record closed while tokens active | Closure validation FAIL. |
| Migration pipeline runs new version after closure | Continuous drift reopens cleanup. |
| Data retention trigger wrongly reset at migration | Timeline audit; no arbitrary reset. |
| Legacy copy labeled PUBLIC due to metadata loss | Effective source content label preserved/reviewed. |
| Registry unavailable during cleanup | Safe restricted fallback and no broad deletion. |
| Source deleted while target missing critical fields | Cutover/reconciliation issue; targeted recovery under policy. |

### Test levels

**Unit** tests verify decision mapping/holds, **integration** tests verify SQL/queues/object stores/credentials, **E2E** tests verify serving/exports/tenant scope, **restore** tests verify historical data gating, and **governance** tests verify owner/evidence/copy completeness. Use **synthetic data**, never placing production PII in shared test logs.

## 39. Metrics/KRIs to track whether cleanup is truly complete

A **"100% tasks completed"** figure is insufficient if undiscovered copies remain or a task reports success while an old API can still read the data.

| Metric | Unit/meaning | What to investigate |
| --- | --- | --- |
| **Discovered assets/copies** | Count per migrationRun/assetType | Inventory does not yet cover all sinks. |
| **Unknown owner/lineage count** | Unassigned copies | Orphan copies; cannot approve disposal. |
| **Approved disposition coverage** | Copies with current decision per scope | Missing retention/hold decision. |
| **Verified disposed copies** | Copies proven handled per method | Never equate accepted with verified. |
| **Retained restricted with valid hold** | Count per record class | Hold scope and overdue reviews. |
| **Rollback-restricted copies** | Copies still within approved recovery window | Expiry/review gating and IAM restrictions. |
| **Vendor-attested-only copies** | Assurance evidence not directly observed | Scope/backups/subprocessor limitations. |
| **Pending cleanup tasks** | Jobs incomplete or indeterminate | Retries and connector failures. |
| **Overdue disposition** | Copies past policy due date | Retention exposure and owners. |
| **Active legacy writers** | Writers still emitting data | Resurrection/bypass risk. |
| **Legacy readers/grants** | Effective IAM privileges still open | Unauthorized data access. |
| **Unexpected egress destinations** | Observed flows absent from inventory | Shadow services, logs, SaaS, AI. |
| **Legacy replay attempts** | Old updates blocked/reconciled | Missing version fencing. |
| **Restore suppression pass** | Recovery paths do not serve old restricted records | Backup/DR drift. |
| **Raw PII canary in logs/CI** | Forbidden test values in sinks | Logging/telemetry failure. |
| **Target excess field count** | Fields lacking approved purpose/necessity | Data minimization remediation. |
| **Cross-tenant negative test pass** | Data isolation post-cleanup | Incorrect mappings/permissions. |
| **Migration-specific credentials revoked** | Secrets/roles disabled & tested | Stale tokens and active sessions. |
| **Evidence quality by tier** | Verified/observed/attested/unknown | False completion reporting. |
| **Source-of-truth mapping drift** | Old domain ownership still active | Backfill/consumer confusion. |

### The denominator must reflect the inventory

If you report **5/5 copies handled** and then discover 3 unknown exports, the ratio only reflects the 5 known copies. Dashboards must display **known, newly discovered, unknown, excluded with approved reason, and verification coverage**, rather than calling it 100% compliance.

### Avoid leaking data in metrics

Use **assetRef, copyRef, serviceRef, labelRef, recordClassRef, reasonCode**, never attaching emails, identity documents, or passwords to metric labels. If tenantRef is linkable, the dashboard requires appropriate permissions and aggregation.

## 40. Operational runbook: from cutover accepted to closure

A runbook clarifies a **safe execution order** so operators do not destroy things still needed. Every step emits **evidence or a finding**, not an unverified checkbox.

### Phase A – Preparation

1. **Confirm acceptance:** cutover owner confirms functional correctness, schema mapping, and target security.
2. **Lock inventory version:** enumerate source, target, staging, copies, credentials, jobs, and vendor recipients.
3. **Read current lifecycle:** purpose, record class, retention trigger, valid hold, deletion/correction decision.
4. **Assess rollback:** define approved recovery horizon, isolated restore procedure, and who can authorize it.
5. **Review impact:** preflight row/field/copy counts and consumers, especially held records/mixed tenants.

### Phase B – Reduce risk before destructive action

6. **Fence old writers** and prohibit old CDC/backfill from republishing automatically.
7. **Restrict legacy read/export**, service accounts, OAuth tokens, KMS grants, and egress.
8. **Turn off verbose logging**, reducing raw payload collection in gateway/APM/CI.
9. **Quarantine unknown assets** that may hold sensitive data; open an owner finding.
10. **Verify target**: authorized read/write, no cross-tenant exposure, approved fields only.

### Phase C – Execute per manifest

11. **Generate per-copy disposition tasks** with idempotency/version/owner and expected evidence.
12. **Proceed via canary/sample subset** when the action supports it and risk/approvals fit.
13. **Execute scoped purge/disable/revoke**; never wildcard unknown prefixes/tables.
14. **Record receipts and actual impact**; if preflight diverges, stop and re-evaluate.
15. **Handle valid holds/backups** with restricted retention and review triggers.

### Phase D – Verify and close

16. **Verify actual access/content state**, negative actors/tenants, and old API routes.
17. **Run no-resurrection/replay tests**, confirming target stays accurate after correction/deletion.
18. **Test isolated restore** through the current decision ledger, without production webhooks.
19. **Reconcile vendor/copy evidence**, without turning attested statements into physical proof.
20. **Publish scoped closure report**, assign outstanding exceptions, and enable continuous drift monitoring.

### Emergency handling

If **exposure** is detected or an old writer resurrects deleted data, prioritize **containing egress and incident triage**. If **over-deletion** is detected, halt the job, preserve metadata evidence, and evaluate recovery under current legal/retention decisions; never blindly restore the whole DB.

## 41. Fault injection and resilience to cleanup failures

Cleanup spans multiple stores; mid-flight failures are realistic. Tests should use **synthetic fault injection** to distinguish **safe partial progress** from data accidentally reopening.

| Simulated fault | Expected |
| --- | --- |
| **DB transaction rollback** | Task does not report verified; current access restriction stays safe. |
| **Vendor DELETE timeout** | INDETERMINATE; query status or idempotent retry. |
| **Partial object version purge** | Unhandled versions logged as pending/restricted. |
| **KMS unavailable** | Do not blindly delete shared keys or skip proof. |
| **Registry outage** | Do not drop unknown record classes/holds; restricted fallback. |
| **Old CDC producer restarts** | Fencing/credentials block republish. |
| **DLQ replay post-cleanup** | Old data is never re-served on target. |
| **Redis stale fill race** | Old contact cannot repopulate accessible cache. |
| **Snapshot restored to QA** | Quarantined network; current deletion/hold ledger applied. |
| **New vendor AI feature enabled** | Reopen scope/recipient review; no implicit approval. |
| **Concurrent subject correction** | Latest authorized data wins; no stale overwrite. |
| **Decision/hold changes during purge** | Stop/recheck/version lock and scoped remediation. |

### Separate safety and liveness

**Safety**: prevent over-deletion or unauthorized serving while jobs retry. **Liveness**: eligible copies eventually reach disposition or escalate with an owner. A slow job never authorizes a **temporary external egress bypass**, and a job reporting completed does not prove downstream is clean.

### Evidence data quality

A failure that drops the response does not mean the action never occurred. If an external delete API times out, record **UNKNOWN/INDETERMINATE** and query status before retrying to avoid acting on the wrong object. Never use raw data dumps as a reconciliation mechanism.

## 42. Closure report: claim-to-evidence mapping

Reports should separate **directly testable claims** from **provider attestations** and **unobservable external copies**.

| Claim | Acceptable evidence | Phrasing |
| --- | --- | --- |
| **Legacy write disabled** | Identity/service/connector negative tests | Writers blocked on tested paths. |
| **Staging removed** | Object version inventory + authorized read probes | Verified scope of bucket/prefix/versions. |
| **QA clone disposed** | Environment/volume deletion receipts and access tests | Verified within controlled QA scope. |
| **Old token revoked** | Auth token/refresh/session deny tests | Principal cannot perform tested operations. |
| **Target field minimization** | Exact serializer/API/warehouse query tests | Approved fieldset under tested actor/purpose. |
| **No old-data resurrection** | Old CDC and isolated restore replay tests | No-resurrection verified on tested paths. |
| **Valid hold retained** | Hold decision + restricted IAM tests | Restricted archive, not general-purpose use. |
| **Vendor processed data disposition** | API result/provider attestation, scope | Vendor-reported/attested with limitations. |
| **All physical copies destroyed** | Only with relevant complete evidence | Never claim when unknown/third-party/backup gaps remain. |

### Closure states should be explicit

**CLOSED_VERIFIED_IN_SCOPE, CLOSED_WITH_APPROVED_RESTRICTED_RETENTION, CLOSED_WITH_ATTESTED_LIMITATIONS, PARTIALLY_VERIFIED, BLOCKED_BY_CRITICAL_UNKNOWN, FAILED_REQUIRES_REMEDIATION**. A CLOSED state should not mask **outstanding liability** or imply privacy/legal compliance across all jurisdictions.

### Versions and timestamps

Record **migrationRunRef, as-of, source/target schema versions, data inventory version, policy/label versions, current subject-decision ledger version, tested environments, and vendor assurance period**. A PASS on connector v2 does not prove v3 with newly enabled telemetry is clean.

## 43. Case study scenario: migrating CRM to SaaS while old data remains uncleaned

An enterprise migrates a **self-managed CRM** to a **support SaaS** and analyzes customer interactions in a **warehouse**. The old system ran **Spring Boot + PostgreSQL** with CDC over Kafka. The migration team switched traffic over to SaaS and verified basic ticket read/update flows, but has not produced a cleanup manifest.

### Source inventory and target needs

~~~text
Legacy CRM:
  customer_profile:
    tenantRef
    customerRef
    contactEmail
    contactPhone
    birthDate
    identityDocumentRef
    marketingPreferences

  support_ticket:
    tenantRef
    ticketRef
    customerRef
    message
    attachmentRefs
    assignedAgentRef

  invoice:
    tenantRef
    invoiceRef
    customerRef
    financialEvidence

Approved target support SaaS fields:
  ticketRef, topic, status, restricted contact relay,
  assigned team and approved minimal excerpt

Separate warehouse approved output:
  dayBucket, regionBucket, approved ticket counts
  no raw contact/identity documents

Retention and hold facts:
  expired marketing contact is eligible for deletion
  invoice evidence for a specific case has valid scoped hold
  temporary migration recovery copy has approved rollback review window
  other raw legacy exports have no approved ongoing purpose
~~~

### Migration tasks already executed

~~~text
M1: full extraction of customer_profile and support_ticket to CSV
M2: transform fields into SaaS connector payloads
M3: CDC backfill source -> Kafka -> SaaS
M4: support SaaS is now serving agents
M5: warehouse receives daily aggregates
M6: temporary migration VM / operator credentials remain
M7: nightly backups from legacy database still run
M8: QA snapshot and HTTP capture were used for testing
M9: vendor migration partner retained diagnostic package
~~~

### Findings on review day

1. **Data minimization:** target SaaS raw import still includes **birthDate** and **identityDocumentRef** even though no support use case was approved for them.
2. **Staging:** bucket **crm-migration-tmp** still holds full-profile CSVs, object versions, and a failed-records archive; no expiry enforcement is in place.
3. **Legacy database:** application traffic moved, yet user **legacy_read_all** and two support scripts still access it.
4. **CDC:** an old connector continues pushing **full before/after images** to a Kafka topic; the DLQ holds raw ticket messages.
5. **Logs:** migration VM logs record **SQL bind values**, CI artifacts contain real ticket screenshots, and the APM SaaS receives raw HTTP bodies.
6. **Backups:** business requires valid rollback capability within an approved window; backups outside that window and read replicas remain unreviewed.
7. **Hold:** a group of invoices is under valid hold; the platform team proposed DROPping the legacy database to save costs.
8. **Subject deletion:** subject A has **approved contact deletion decision version 7**, while an earlier snapshot still contains the old email; the old CDC job could re-import it.
9. **Vendor:** the migration partner emailed "all files deleted" without specifying services/buckets/subprocessors; a new SaaS AI support summary feature was enabled.
10. **Keys:** the migration KMS key is shared with the archive holding invoices under hold; the vendor token has not been revoked.
11. **Target labels:** a nested JSON path containing phone and birthDate is absent from the field classification registry.
12. **QA:** test restore has network access to production webhooks even though the fixture includes a real contact sample.
13. **Catalog:** the source-of-record register still marks legacy as primary; an analytics notebook still queries the old table.
14. **Manager report:** the dashboard displays "Migration completed 100%, old assets removed" because all application health checks are green.

### Learner tasks

1. Draw a **source-to-sink data-flow graph** covering staging/CDC/backups/logs/QA/vendor/AI/copies.
2. Distinguish **cutover accepted, rollback retained, cleanup in progress, and decommission verified**.
3. Create a **copy inventory** recording data category, record class, owner, classification, purpose, hold, current state, and expected action.
4. Determine whether target **birthDate/identityDocumentRef** meets minimization; propose fieldset and downstream copy fixes.
5. Propose **prerequisites before deleting the legacy DB** and how to handle invoices under hold.
6. Write **IAM/network cleanup** covering legacy_read_all, support scripts, vendor tokens, and debug endpoints.
7. Design a **CDC/replay no-resurrection test** for subject A decision version 7.
8. Specify how **bucket object versions, multipart uploads, DLQ, and QA clones** must be handled.
9. Classify **legacy backups** inside the rollback window vs backups outside the window; do not pick an arbitrary expiry.
10. Evaluate the **shared KMS key** and why it must not be deleted immediately.
11. Identify what vendor evidence is missing to accept disposition, especially for the new SaaS AI feature.
12. Design checks for **OCR/previews/AI summaries** if ticket attachments contain identity info.
13. Replace **real CI screenshots and QA restore side effects** with safe test fixtures.
14. Write **SQL metadata queries** to find missing proofs/live dependencies and negative tenant tests.
15. Design a per-copy **cleanup manifest JSON** with status/evidence/limits.
16. Identify which **actual incidents** require incident/privacy assessment rather than routine cleanup handling.
17. Propose **metrics** and reporting that never claim all physical copies deleted while vendor remains unverified.
18. Define event-driven **reopen triggers** if the vendor enables a new subprocessor or an old CDC producer restarts.

## 44. Reference solution approach for the scenario

### Step 1 – Reject a 100% dashboard as closure proof

Application health checks prove only that **target works on tested paths**. Reports must separate **cutover accepted** from **data copy cleanup, access revocation, lifecycle reconciliation, and vendor evidence**. The appropriate current status is **CLEANUP_IN_PROGRESS / BLOCKED_BY_CRITICAL_GAPS** for the affected assets.

### Step 2 – Restore an accurate data map and source-of-record ownership

Update the **source-of-record registry** for migrated domains, recording **effective cutover version**, consumer dependencies, and legacy write prohibition. Build a **copy graph** spanning legacy DB/replicas/WAL, buckets/versions, failed rows, Kafka+DLQ, warehouse/notebooks, SaaS/core AI, migration partner artifacts, logs/APM, CI screenshots, QA snapshots, and target caches/indexes.

### Step 3 – Remove excess target data before closing migration

**birthDate** and **identityDocumentRef** have no approved support purpose. Review target source and derived copies; **stop ingesting/exposing those fields**, remediate stored copies per current retention/hold policy, and ensure ticket APIs/AI model tools never receive out-of-scope raw data. Label the nested JSON phone/birthDate and test **actual output paths**. That data was migrated does not legitimize a new purpose.

### Step 4 – Fence writers and narrow privileges

Fence the source CDC connector, disable support scripts, revoke legacy_read_all if no valid purpose remains, rotate/revoke vendor tokens, and review sessions/OAuth refreshes, KMS grants, network routes, and source DB reader/export permissions. You may keep a **break-glass restricted rollback principal** within the approved window, without keeping permanent broad IAM.

### Step 5 – Handle staging and logging per copy

The bucket containing full CSVs, object versions, and failed-rows archive requires **copyRefs/data categories/approved disposition**; never blindly delete a prefix if valid holds are mixed in. Stop SQL bind logging and raw HTTP tracing, investigate APM/vendor logs per retention policy, and delete or quarantine eligible old artifacts. CI screenshots showing real tickets require a **data exposure assessment** and replacement with **synthetic screenshots**; never paste real images into change tickets.

### Step 6 – Do not DROP the whole legacy database while invoices are held

Invoices under valid hold are **retained restricted** or moved to a governed archive with appropriate chain-of-custody/ACL/labels/retention. Eligible contact rows undergo disposition per separate decision and purpose. Only after segregation, review of remaining record classes, and verifying rollback posture can unneeded legacy assets be destroyed.

### Step 7 – Rollback and KMS

Retain **minimal recovery copies** within the approved window with restricted access/expiry, avoiding full DB storage across out-of-scope QA/vendor environments. A key shared with the invoice archive cannot be destroyed to erase one contact subset; implement **key/data dependency mapping and re-encryption/segregation** if scoped crypto-erasure is desired. During recovery, source snapshots must **reconcile deletion/correction decision version 7** before serving.

### Step 8 – No-resurrection and restore tests

Seed synthetic subject A in legacy, migrate, apply decision D(v7) deleting contact at target, replay an old CDC UPDATE, and test restoring a snapshot into isolated QA. Verify **no API/search/warehouse/SaaS/AI serves the old contact outside valid scope**, while held invoices remain properly restricted. QA restores must lack credentials or network routes to production webhooks; audit metadata-only.

### Step 9 – Vendors and AI

Require the migration partner to supply **deletion scope, assets/services/features, subcontractors, backup retention/disposition, timestamps, responsible owner, exceptions/limitations, and attestation**. With only a generic email, record **PROVIDER_ATTESTED_WITH_LIMITATIONS / INCOMPLETE_SCOPE**, never ALL_COPIES_DELETED. The new SaaS AI summary feature needs an **independent recipient/purpose/data flow review**, blocking unapproved raw sensitive input.

### Step 10 – Verify legacy resources are genuinely inactive

Verify legacy UI/API/DNS, scheduled jobs, CDC producers, warehouse notebooks, and tokens using **negative calls and config inspection**. If a notebook still queries legacy or a script still holds read-all rights, the dependency remains active and is not decommissioned. Update the catalog/schema registry and move audit history into a governed metadata store.

### Step 11 – Per-copy conclusions

| Asset | Target state | Evidence |
| --- | --- | --- |
| Target SaaS excess fields | MINIMIZED_AND_VERIFIED | Actual API/connector/AI fieldset tests. |
| Eligible legacy source contacts | DISPOSED_IN_SCOPE | Record-class decision + SQL/access probes. |
| Invoice hold records | RETAIN_RESTRICTED | Hold approval, archive integrity, and IAM. |
| Staging bucket and versions | VERIFIED_DISPOSED | Object inventory + permission/content probes. |
| Kafka old producer/replay | DISABLED_AND_NO_RESURRECTION | Negative writer test + D(v7) replay. |
| Old tokens/scripts | REVOKED_AND_VERIFIED | Auth rejection, scheduler/integration states. |
| Debug logs/APM/CI screenshot | CLEANED_OR_RESTRICTED_WITH_FINDINGS | Sink scan, retention/incident decisions. |
| Rollback backup in window | RESTRICTED_RECOVERY | Window approval, restore reconciliation test. |
| Vendor backup/SaaS AI | ATTESTED_OR_PENDING | Specific provider evidence/limitations. |
| QA clone | DISPOSED_OR_RESTRICTED_TEST_ASSET | Synthetic fixture/volume/network tests. |
| Catalog and lineage | CURRENT_WITH_HISTORY | Authoritative source/version and closed edges. |

### Step 12 – Final owner review and ongoing monitoring

Grant **CLOSED_VERIFIED_IN_SCOPE** only to assets whose required gates and evidence pass; keep **PARTIALLY_VERIFIED, PROVIDER_ATTESTED, or HOLD_APPLIED** where true. Owners accept limitations if policy permits, without hiding unknown sensitive copies. Enable monitoring for **old writer/CDC reactivation, new vendor subprocessors, stale privileges, restored old data, and untracked new artifacts**.

**Takeaway:** A migration meets data protection goals only when **target data is sufficient and minimal, other locations are handled per purpose/record class, no out-of-scope privileges are created, valid holds are never mistakenly destroyed, and restricted data is never resurrected**.

## 45. Anti-patterns and common mistakes

| Anti-pattern | Why dangerous or insufficient | How to improve |
| --- | --- | --- |
| Application traffic cut over so cleanup is done | Staging/backups/tokens/vendor remain | Per-copy/permission lifecycle manifest. |
| Shutting down legacy VM counts as deleting data | Disks/snapshots/backups remain readable | Asset/version disposition evidence. |
| DROP DATABASE immediately once smoke tests PASS | Holds, missing consumers, or rollback needs exist | Record-class/hold/recovery gates. |
| Matching row counts prove migration correctness | Mapping/owner/semantic links can be wrong | Keyed reconciliation and user journeys. |
| Copying all fields "just to be safe" | Unneeded data/purpose/recipient bloat | Source-side field necessity/allowlist. |
| Unlabeled target field means PUBLIC | Schema drift/unknown does not reduce sensitivity | RESTRICT_AND_REVIEW, stable fieldRef. |
| Masking emails makes all derived outputs anonymous | Tokens/hashes/linkability persist | Residual risk + independent review. |
| JSON blobs do not need classification | Nested PII goes unnoticed | JSON path/content scanning. |
| Old write path stays active for easy rollback | Can resurrect deleted data | Fence writes; isolated approved recovery. |
| Reimporting source snapshot after subject deletion | Old values return to target | Current decision reconciliation. |
| Kafka tombstone means all history is gone | DLQ/before-images/replays still hold bytes | Broker copy lifecycle and consumer tests. |
| CDC connector stopped while topic stays open to all | Existing sensitive payloads remain accessible | Topic ACL/retention/disposition. |
| Truncating staging schema holding mixed classes | Can erase held records | Scoped decomposition and approvals. |
| tmp folder cleans up automatically post-job | Object versions/spills may survive | TTL enforcement + actual scan. |
| Deleting current S3 object leaves zero bytes | Versioned/replicated backups remain | Version-aware inventory/provider evidence. |
| Skipping checks on multipart uploads | Raw incomplete parts remain | Provider-specific abort/disposition. |
| Logs are merely technical data | Requests/SQL binds contain PII/secrets | Content-based classification and minimization. |
| Keeping debug forever for troubleshooting | Accumulates raw copies outside purpose | Approved restricted evidence and expiry. |
| QA copy of production treated as synthetic T0 | Raw PII never becomes synthetic on its own | Provenance, masking/approval, test isolation. |
| Screenshots are not data records | Identity/contact may sit in pixels/metadata | Scan and restrict CI artifacts. |
| Disabling account suffices while tokens stay valid | Refresh sessions and external grants persist | Revoke/rotate and negative auth tests. |
| Deleting migration key for all data | Shared key may protect held invoices | Key-to-asset dependency graph. |
| Key disabled = crypto-erasure completed | Alternate decrypt/plaintext copies exist | Verify key state and coverage limits. |
| Vendor email "done" proves all copies gone | Scope/backups/subprocessors unclear | Scoped attestation and outstanding status. |
| Revoking OAuth means vendor loses data | Already ingested data remains | Data disposition/offboarding process. |
| SaaS AI add-on covered by default | New recipient/purpose/copy path | Independent feature review. |
| Search index alias switched so old index clean | Old docs/segments remain | Alias, old index, and access probes. |
| Embeddings are just vectors so insensitive | Linkability/semantic leakage possible | Source-based controls and lifecycle. |
| CDN invalidation deletes all offline copies | Mobile/browser/downloads beyond control | Limit claims and recipient workflow. |
| Warehouse aggregates all lack PII | Small groups/repeated queries allow inference | Inference review; controlled releases. |
| One hold freezes an entire database forever | Hold scope creep/excess retention | Per-record-class segregation. |
| Copying to new system resets retention timer | Lacks lifecycle basis | Preserve triggers/provenance. |
| Rollback window has no end date | Recovery copy becomes permanent shadow DB | Approved horizon and re-review gate. |
| Restoring backup directly into prod for quick test | Old data/webhooks trigger incidents | Isolated restore and current ledger. |
| Looking only at cleanup task success status | Reported done lacks independent proof | Per-copy verification/read deny. |
| Retried task logs raw payloads into DLQ | Creates new copies/PII leaks | Opaque identifiers and safe logs. |
| Counting 5/5 tasks means 100% of all copies | Inventory may omit SDK/cloud files | Discovery denominator and unknowns. |
| Purging an asset without an owner | Nobody verifies proper holds/purpose | Quarantine/assign accountable owner. |
| Decommission deletes data catalog history too | Loses audit provenance | Inactive metadata + restricted audit retention. |
| Communicating CLOSED to hide vendor unknowns | False assurance | Closure with explicit limitations. |
| Exception approval for user X applied to tenant B | Isolation/authorization breach | Scope and negative tenant tests. |
| Passing one no-resurrection test suffices forever | New schemas/connectors/features drift | Versioned ongoing regression tests. |
| Ticking checklists without evidence | Unauditable claims | EvidenceRef/method/time/owner/limitations. |
| Using real PII as log canaries | Injects new leaks into observability | Inert synthetic fixtures. |
| Cutting infra costs while ignoring retention/legal | Over-delete/under-delete compliance risks | Data/lifecycle decisions before cost cuts. |

## 46. Practical checklist for migration teams

### Before planning cleanup

- Have I confirmed **source/target, migrationRunRef, cutover acceptance, and domain ownership**?
- Did I distinguish **cutover, hypercare, cleanup, decommission, and steady-state governance**?
- Do I have **pre/mid/post-migration** data inventories and deltas by field/purpose/category?
- Do I know **which record classes each table/file/object holds**, avoiding a single classification level on mixed data?
- Do I have active **trusted retention/hold/deletion/correction decisions**?
- Did I classify **staging, snapshots, backups, DLQs, search indexes, logs, exports, QA, and SaaS**?
- Have I searched for **unknown consumers, writers, service accounts, tokens, keys, and network paths**?
- Did I verify which source is **authoritative SoR post-cutover**, preventing uncontrolled dual-writes?
- Do I know the **rollback window and approval** for recovery copies instead of keeping them forever?
- Did I define the **target field allowlist and purpose**, avoiding migrating extra PII "just in case"?
- Do I have **owner, approvalRef, and decisionVersion** before destructive operations?

### Executing within a safe scope

- Are old writes/CDC/replays **fenced or restricted** prior to purge?
- Is the legacy DB **restricted for readers/exports** while retained holds/archives remain needed?
- Are deleted/corrected subject records blocked from **reimport via old snapshots**?
- Am I avoiding dropping/truncating assets with mixed classes or valid holds indiscriminately?
- Do staging files, spills, failed rows, and object versions have a **copyRef/disposition owner**?
- Have OAuth, DB accounts, SSH, cloud roles, and secrets/vault grants been reviewed?
- Did I **revoke/rotate** tokens and verify live sessions/refresh grants?
- Are KMS keys mapped to **backups/held data/alternate plaintext paths**?
- Did I halt **unnecessary logging/telemetry** and process existing logs per policy?
- Did I separate **security audit metadata** from raw payloads no longer needed?
- Do the migration processor vendor and SaaS have **offboarding, subprocessor scope, and evidence**?
- Do QA/CI test assets use synthetic data with zero production egress?
- Have legacy APIs/DNS/cron/webhooks stopped serving data outside current policy?
- Am I recording **per-copy action, status, evidence type, and limits**, not just a completed flag?

### Verifying outcomes and failures

- Do I test **source vs target field-level reconciliation and business semantics**?
- Are negative tests included for **actor/tenant isolation** and over-deletion on held records?
- Do APIs/search/cache/BI/AI avoid returning unapproved raw fields?
- Does a v2 CDC replay after v5 deletion fail to resurrect data?
- Are stale cache refills after invalidation blocked?
- Does restoring old snapshots into an isolated environment enforce **current lifecycle reconciliation**?
- Are **backups/DR/PITR, object versions, and replicas** checked against current policy?
- Are task timeouts/retries/duplicates **idempotent and leak-free**?
- When the registry is unavailable, does the system **restrict/review** instead of failing open or blindly purging?
- Are **new copies/vendor features** detected post-closure to reopen review?
- Do reports separate **verified in scope, provider-attested, retained-restricted, and unknown**?
- Does the dashboard report **known copies/unknown coverage/evidence freshness** rather than a generic 100%?
- Can every result trace back to **decision, approval, version, method, and observedAt**?
- Do I recognize the limits of deleting files **already downloaded outside our control**?

### Four mandatory artifact groups for handoff

1. **Inventory and decision basis:** asset/copy graph, source/target schemas, data labels, purposes, retention/holds, subject decisions, owners, and cutover/rollback approvals.
2. **Cleanup execution plan:** ordered tasks, IAM/secrets/network gates, staged operations, per-copy disposition, and emergency stop/recovery strategy.
3. **Executable verification:** synthetic tests, SQL preflight/queries, no-resurrection, negative tenant/hold checks, vendor API, and isolated restore checks.
4. **Closure and monitoring evidence:** manifest, receipts, attestation limits, unknown copies, metrics, incident runbooks, and drift/reopen triggers.

Without **(1)** you cannot know what to keep or delete; without **(2)** you risk mis-deletion or lingering risky access; without **(3)** policy stays on paper; without **(4)** closure lacks proof and fails to catch post-migration resurrection.

## 47. Extended lab and grading criteria

To reinforce the lesson, learners can run a **migration mini-lab** using synthetic data with two tenants and three record classes:

~~~text
tenant-A:
  contact-1: CONTACT (eligible cleanup after purpose ends)
  order-1: ORDER_STATUS (target active)
  invoice-1: FINANCIAL_RECORD (valid hold)

tenant-B:
  contact-2: CONTACT (no deletion decision)

copy surfaces:
  legacy_db, staging_csv, test_object_versions,
  kafka_retry_topic, target_db, redis_cache,
  search_index, mock_vendor, isolated_backup

events:
  cutover approved
  contact-1 deletion D(version 5)
  stale legacy update event version 2
  valid invoice hold maintained
  vendor delete API returns accepted before completed
~~~

### Implementation requirements

- Draw the graph and define **assetRef/copyRef** without real PII.
- Author **YAML per-asset lifecycle rules** and a **JSON manifest**.
- Write SQL queries inspecting pending metadata/known dependencies (no destructive runs on production).
- Write Java/JUnit tests covering **hold, rollback, missing classification, and eligible purge**.
- Replay an old event and run an isolated restore to prove **no resurrection**.
- Ensure tenant B is unaffected when tenant A's contact undergoes cleanup.
- Mock vendor **ACCEPTED->REPORTED_DONE->VERIFIED** to distinguish proof levels.
- Measure **known/unknown/verified/retained/restricted copies** against a clear denominator.

### Evaluation criteria

| Area | Passing condition |
| --- | --- |
| **Correctness** | Target preserves approved workflows/fields, identities, and relationships. |
| **Safety** | No cross-tenant deletion/read; no valid hold destruction; no data resurrection. |
| **Minimization** | Unneeded PII removed from eligible API/target/copies. |
| **Security** | Legacy credentials/egress disabled; remaining archives restricted. |
| **Lifecycle** | Per-asset retention/hold/rollback; backup restore reconciles current decisions. |
| **Evidence** | Distinguishes observed, reported, attested, unknown; per-copy refs/timestamps. |
| **Operations** | Idempotency, retries, fault handling, and re-open triggers. |

### Critical thinking questions

If the team reaches **zero legacy VMs** while **a warehouse raw export and vendor diagnostic package still exist**, is cleanup complete? Why? If a **legal hold applies to one invoice**, must the whole CRM DB stay retained, or can the exact record move into a governed archive? If a **SaaS delete API returns 202**, can you report "data erased"? Answers must rest on **evidence, current policy, purpose/recipient, and observability**, never on state labels alone.

## 48. Methodology summary and learning outcomes

Post-migration cleanup follows this logical sequence:

~~~text
Inventory sources, targets and every copy
  -> Classify content, owner, purpose, retention and holds
  -> Validate cutover and define rollback horizon
  -> Fence legacy writers, restrict readers and revoke temporary rights
  -> Approve per-copy disposition with exact versions
  -> Execute safe, idempotent scoped actions
  -> Verify actual contents, negative access, replays and isolated restore
  -> Preserve necessary evidence and governed retained records
  -> Report scope, confidence, limitations and outstanding copies
  -> Monitor drift, unexpected egress and no-resurrection continuously
~~~

### What learners must be able to explain

1. Why **cutover success does not equal cleanup success**.
2. Which **asset/copy inventories** are needed to avoid missing staging, logs, backups, vendors, and QA.
3. How **classification, minimization, purpose/recipient, and record class** drive cleanup.
4. Why **valid holds and rollback windows** prevent blanket deletion without permitting out-of-scope data use.
5. How to revoke **old writers, IAM, tokens, keys, and network paths** without breaking required archives.
6. How to test **correction/deletion no-resurrection** when CDC/replay/restore introduce stale data.
7. How to distinguish **provider attestation, access-denied verification, and physical disposition proof**.
8. How to apply **policy YAML, manifest JSON, SQL governance queries, Java/JUnit, Mermaid, metrics, E2E matrices, and incident runbooks** to build real-world workflows.

**Conclusion:** Post-migration cleanup is not the final step of deleting files or shutting down old servers. It is a **verified data lifecycle governance process**: migrating the system accurately, keeping **only what must remain per purpose/retention/hold**, removing **excess copies and privileges**, protecting evidence, auditing vendors/backups, and **preventing data resurrection** via old writers, replays, or restores. You may declare **cleanup complete within verified scope** only when each asset carries an **authoritative decision, verified action, and any remaining limitations transparently disclosed in the report**.
