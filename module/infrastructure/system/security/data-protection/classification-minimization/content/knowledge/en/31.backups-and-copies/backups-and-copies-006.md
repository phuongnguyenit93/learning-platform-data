# Snapshot classification – Classifying sensitivity of snapshots and all copies

**Snapshot classification** is the process of identifying, recording, verifying, and maintaining the **data classification level and corresponding handling requirements** for a snapshot at capture time and throughout storage, copying, sharing, restoration, and deletion. A snapshot can be a point-in-time capture of a database, volume, virtual machine, filesystem, object store, or dataset used for backup and analytics. **A snapshot does not automatically become less sensitive merely because it no longer resides in the active source system.**

For instance, a production database has an INTERNAL orders table, CONFIDENTIAL customer addresses, and RESTRICTED verification documents. A full-database snapshot holds all three groups. Labeling it INTERNAL because most tables are order data can lead to the backup copy being restored into QA, exposed to many engineers, and accidentally leaking RESTRICTED records. Conversely, exporting a **verified masked subset** containing only test-needed data allows that derivative set to be evaluated separately by scope, linkage risk, and recipients; never downgrade a label simply by renaming a file.

In the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module, **Backups and copies** chapter, this lesson connects **data inventory, classification and labeling, collection/processing/sharing minimization, masking, retention, data deletion, and protection of logs, copies, and test data** into one traceable chain of controls. The goal is not merely "adding a classification tag to a bucket", but ensuring **a snapshot is recognized as an independent data asset with origin, permissions, purpose, lifecycle, and classification evidence**.

> **Core principle:** when creating a snapshot containing multiple data types, **the default protection level of an untransformed/unverified copy is no lower than the highest sensitivity of data within its accessible scope**. If content or source labels cannot be fully established, apply a conservative protective state and route to review. Downgrade classification only based on **evidence of actual content, transformations, re-identification risk, and usage context**, never on names, formats, or the creator's intent.

## 1. What problem does snapshot classification solve?

In many systems, production access controls are tightly engineered, yet snapshots or restore tests sit in different cloud accounts, regions, backup vaults, or CI environments. If labels and policies fail to travel with copies, operations may **apply wrong permissions, share with improper recipients, retain longer than needed, or accidentally delete a snapshot carrying a preservation obligation**.

| Scenario | Common classification error | Consequence |
| --- | --- | --- |
| Full DB snapshot labeled by app name | Omits one RESTRICTED table | Copy easily ends up in improper QA/analytics |
| Volume snapshot holds hidden files & credentials | Inspects only visible folder names | Secrets migrate to DR accounts or restore environments |
| Object store snapshot has multiple versions | Classifies only the current version | Noncurrent versions holding sensitive data persist |
| VM image includes swap and disk cache | Treated as "just an OS backup" | Personal data or session tokens sit inside snapshot |
| Encrypted snapshot shared with partner | Labeled PUBLIC because encrypted | Principals with decrypt grants read plaintext |
| Source label upgraded INTERNAL → RESTRICTED | Fails to review already-taken snapshots | Old copies retain overly weak handling policies |
| Snapshot restored to QA | Skips classification before opening access | Testers read real production data |
| Backup retained for legal hold | Lacks scope/retention metadata | Violates hold or keeps all copies indefinitely |
| Replication drops labels | Region B copy lacks tags | DLP, IAM, and retention rules fail to enforce |

**Snapshot classification is an input to handling, not a replacement for handling.** A `RESTRICTED` label only helps when wired to corresponding controls such as IAM/ABAC, KMS, egress controls, restore gates, retention, and copy inventories.

## 2. How do snapshots differ from backups, replicas, and exports?

| Asset | Nature | What to classify |
| --- | --- | --- |
| **Database snapshot** | DB state at a timestamp/transaction boundary per product | Tables, rows, indexes, related logs, permissions, and sources |
| **Volume/block snapshot** | Block state of a volume, potentially copy-on-write | Filesystem, data in blocks, swap, secrets, deleted remnants per mechanism |
| **VM image/snapshot** | Disk state and sometimes memory/device state | OS config, app state, session tokens, memory dumps if included |
| **Filesystem snapshot** | Point-in-time file tree/metadata | Files, ACLs, hidden files, hardlinks, attributes, alternate streams per platform |
| **Object snapshot/version set** | Set of object versions at a timestamp or manifest | Current/noncurrent versions, file content, object metadata, linked documents |
| **Full backup** | Complete recovery set per backup engine | Source contents, restore scope, and keys/access |
| **Incremental/differential backup** | Deltas or changes against a base | Old and new data, base dependencies, and chain effective content |
| **Replica** | Near-real-time or batched synced copy | Data level at destination and receiving zone permissions |
| **Logical export** | CSV/SQL/Parquet or serialized dataset | Actual exported rows/fields and post-export copies |
| **Masked/synthetic fixture** | Transformed dataset for testing | Verified output, linkage risk, and required functionality |

Never equate **snapshots with complete backups**: a standalone volume snapshot may be insufficient to consistently recover a multi-volume DB, while a backup chain comprises multiple artifacts. Nevertheless, **both are data-bearing assets requiring classification**.

## 3. Core questions before assigning a label

1. **What:** which source produced the snapshot, what data does it hold, and what can be read/restored?
2. **When:** which point in time does the snapshot reflect? What were source data labels, schemas, and permissions then?
3. **Who:** who is the owner/custodian and subject/tenant scope? Who holds snapshot, export, restore, and share permissions?
4. **Why:** is the approved purpose recovery, DR, forensics, analytics, migration, or testing?
5. **Where:** which location/account/region/backup vault/media/recipient stores the snapshot?
6. **How:** what are the snapshot's encryption, scan coverage, metadata, provenance, restorability, and key custody?
7. **How long:** what are the asset's record classes/retention triggers/holds; what lifecycle governs copies?
8. **Changed what:** has source classification changed since capture, or how was the data transformed?
9. **What evidence:** is there a sufficient manifest to conclude, or only user-supplied assertions?

If a critical question cannot be answered in a high-impact scope, **never downgrade protection merely for deployment convenience**. Record an insufficient-evidence state and restrict risk-increasing actions like sharing, exporting, or restoring onto less-protected networks.

## 4. Threats to improperly classified snapshots

| Threat / failure mode | Example | Classification control |
| --- | --- | --- |
| **Mislabeling** | Full DB snapshot labeled INTERNAL | Inherit upper bound from trusted data inventory; review mixed classes |
| **Privilege escalation** | Backup operator grants QA plaintext read | Separate backup metadata access from data decrypt/restore |
| **Shadow copy** | Engineer downloads snapshot to laptop | Inventory/copy lineage, egress and endpoint controls |
| **Cross-tenant leakage** | Tenant A snapshot mounted in tenant B workspace | Tenant-scoped resource identities and restore authorization |
| **Cross-region policy drift** | Labels and ACLs fail to propagate to DR | Replication-aware policy reconciliation |
| **Restore resurrection** | Old snapshot holds deleted records | Apply deletion/correction/label ledger before serving |
| **Version mismatch** | Scans v2, shares v3 | Bind classification/scan results to immutable version/content identity |
| **Secret exposure** | VM snapshot holds live old credentials | Secret scanning/rotation and access reviews |
| **Unknown content** | Encrypted ZIP cannot be scanned | UNKNOWN coverage and protection floor per source/risk |
| **Excessive retention** | QA snapshot retained forever post-project | Purpose-specific retention/disposition with owner |
| **Invalid deletion** | Deletes base snapshot in recovery chain | Dependency graph and pre-disposal approval |

A snapshot can still **leak through legitimate backup accounts** if recipients hold overly broad restore or KMS grants. Classification must therefore govern **effective permissions and recovery paths**, not just a dashboard's Data Classification field.

## 5. Principle of inheriting labels from sources

For **full snapshots without verified data reduction**, the starting rule is typically **inheriting the highest protection level present in scope**. Also retain **component labels** so record classes, purposes, and retention details are not lost.

### Mixed example

| Dataset in same snapshot | Illustrative classification | Rationale |
| --- | --- | --- |
| `order.status` and public SKUs | INTERNAL | In-scope business metadata |
| `customer.contact`, `deliveryAddress` | CONFIDENTIAL | Contact and address data |
| `identityVerification.document` | RESTRICTED | May contain identity documents |
| `system.settings` | INTERNAL or higher depending on secrets | Configs may contain credentials requiring scans |

If the snapshot contains all of them, **the default snapshot protection level must cover RESTRICTED**. Never average sensitivity by row count; a single tiny file holding production secrets alters the policy for the whole snapshot.

### Why use protection floors instead of just one tag?

Systems may use a **single general label scale** or **multiple independent dimensions**: sensitivity, legal origin, residency, tenant, purpose, export controls, data subject categories. For instance, internal financial data and identity records may require distinct controls despite sharing the same sensitivity tier name. **Never assume every label vocabulary follows a linear total order.**

### Conservative rules

- **Full snapshot:** inherit protective constraints across every data scope included.
- **Partial snapshot:** consider lower labels only when actual scope is proven, leaving no out-of-scope blocks/files inside.
- **Derived/masked copy:** re-evaluate transformed outputs and recipient context; never downgrade solely because hashing was applied.
- **UNKNOWN data:** apply appropriate restricted handling until evidence arrives; never assume PUBLIC.
- **New highest-sensitivity component:** elevate snapshot handling unless that component can be cleanly isolated.

## 6. Multi-dimensional models and label composition

Suppose an organization defines a sensitivity ladder **PUBLIC < INTERNAL < CONFIDENTIAL < RESTRICTED**. This is an **internal illustrative example**, not a universal standard. Considering sensitivity alone among cleanly labeled components, one may take the maximum:

\[
L_{\text{snapshot}} = \max\{L_1,L_2,\ldots,L_n\}
\]

Across multiple policy dimensions, evaluate the **composite set of obligations and constraints**:

~~~text
snapshotHandling = {
  confidentialityFloor: RESTRICTED,
  allowedPurposeRefs: [RECOVERY, FORENSIC_REVIEW_IF_APPROVED],
  tenantScopeRefs: [TENANT_A, TENANT_B],
  requiredRegions: [APPROVED_STORAGE_REGIONS],
  exportState: RESTRICTED_BY_DEFAULT,
  retentionPolicyRefs: [SUPPORT_BACKUP_POLICY, REGULATED_RECORD_POLICY],
  legalHoldRefs: [HOLD_SCOPE_17],
  scanCoverage: PARTIAL
}
~~~

This example **does not allow** treating permitted purposes as an unbounded union across all fields. A mixed-purpose snapshot may require **intersection/deny-by-default** on exports, or partitioning so consumers access only authorized subsets. Equally, retention cannot blindly pick the shortest or longest date when a snapshot bundles records with conflicting obligations.

### Beware incomparable dimensions

If label A mandates storage in region X while label B mandates storage in region Y and the two conflict, **no single flat label resolves the contradiction**. You may need to split data, alter snapshot scope, pick another target, or block creating/sharing the combined snapshot.

## 7. Snapshot scope drives classification outcomes

**Technical scope** can differ from business naming:

| Requested name | Actual technical content it may contain | What to verify |
| --- | --- | --- |
| "Orders table only" | Indexes, temp tables, audits, transaction logs if full-DB capture | Logical or physical snapshot? Actual scope? |
| "Home directory only" | Hidden files, caches, SSH keys, symlinks | Filesystem semantics and excluded paths |
| "OS volume only" | Swap, local DB dumps, env files, secrets | Disk layout, mount points, and image contents |
| "Only 1,000 test customers" | Backup captures full DB before SQL filter | Does transform run pre-snapshot or post-snapshot? |
| "Current documents only" | Object versions and abandoned uploads | Which versions and manifests are included? |
| "November data only" | Incremental holds blocks with multiple/older records | Can the backup engine filter at record granularity? |

Never downgrade a label based on a **post-restore `SQL SELECT`** if the underlying snapshot still holds all rows and can be read via another route. Scope shrinks only when a **verified, isolated derived copy is produced without bundling the raw original**.

## 8. Capture time and classification versions

A snapshot preserves **historical content**, whereas data classifications and policies evolve over time. Record all of:

- **Snapshot time/consistent point:** when data was captured or the restore point took effect.
- **Source schema version:** which tables/fields/paths existed then.
- **Source label vocabulary version:** label definitions at capture time.
- **Observed label revision:** source classifications known at creation.
- **Current effective handling:** current protection requirements given real contents and approved changes.
- **Reassessment triggers:** newly discovered PII/secrets, label upgrades, purpose/recipient/region shifts.

### Label history example

~~~text
T0: 2026-11-01
  support database snapshot S1 is created.
  Field customerMessage is currently labeled INTERNAL.

T1: 2026-11-10
  Data owner discovers customerMessage can contain ID numbers.
  Field label is upgraded to RESTRICTED; label vocabulary updated.

T2: 2026-11-12
  A team requests restoring S1 into QA.

Right decision:
  S1 may still contain RESTRICTED content even though T0 metadata was lower.
  Re-evaluate S1 and enforce current handling prior to restore.
~~~

**Freezing historical capture labels for audit does not mean keeping stale permissions forever.** Catalogs should separate `classificationAtCapture` from `currentHandlingDecision` to explain both why a snapshot was once labeled one way and how it must be handled today.

## 9. Classification manifests and provenance evidence

A **snapshot classification manifest** records classification decisions separately from raw snapshots. It must never store plaintext personal data, secrets, or full object URLs.

| Group | Metadata to capture |
| --- | --- |
| **Identity** | `snapshotRef`, `artifactRef`, immutable version/generation, `createdAt` |
| **Source** | `sourceSystemRef`, `sourceDatasetRefs`, `sourceSchemaRef`, `sourceRevision` |
| **Capture** | `captureType`, `consistentPointRef`, included/excluded scopes, `snapshotMethodRef` |
| **Classification** | `labelVocabularyRef`, `labelsAtCapture`, `currentEffectiveHandlingRef`, owner |
| **Content evidence** | Registry coverage, scan policy/version, parser coverage, unresolved fields |
| **Context** | `PurposeRef`, `tenantScope`, `approvedRegion`, recipient scope, `dataCategories` |
| **Protection** | IAM `policyRef`, `encryptionKeyRef`, export/share restrictions, restore role |
| **Lifecycle** | `RetentionPolicyRef`, triggers, hold refs, copy lineage, and deletion state |
| **Audit** | `PolicyDecisionRef`, `reviewerRef`, `approvedAt`, evidence references |

### Strong vs. weak evidence

**Stronger:** source data from trusted registries, versioned snapshot provider APIs, verified schema inventories, tested scan coverage, chain manifests, and authoritative policy decisions. **Weaker:** files named `safe-snapshot`, user-selected `PUBLIC` tags, `encrypted=true`, scanners reporting zero findings while unable to decrypt, or outdated wiki descriptions.

**A manifest is a governance record**, not absolute proof of content when snapshots contain uninspected blocks/files. Explicitly record **coverage and unknowns**.

## 10. Classification workflow at snapshot creation

1. **Verify principal/action:** who is authorized to snapshot this source, under which tenant/purpose?
2. **Resolve sources and scope:** data inventory, data map, records, label vocabulary, source revision.
3. **Inspect destination:** account, region, vault, key, consumer class, allowed recipients.
4. **Compute protection floor:** compose labels and obligations; restrict access when UNKNOWN.
5. **Create snapshot privately:** never auto-publish/share immediately upon create API success.
6. **Bind artifact identity:** immutable snapshot ID, version/generation, capture point, manifest.
7. **Run inspection where appropriate:** authorized content scan on the exact version only.
8. **Review exceptions:** mixed classifications, secrets, unsupported files, external sharing, long retention.
9. **Evaluate export and restore policies:** open to roles/purposes/recipients only after sufficient evidence.
10. **Register lineage/retention:** replicas, incremental chains, test restores, expiry/holds.
11. **Monitor drift:** changes in source labels, ACL/IAM/KMS, schemas, regions, retention, and copies.
12. **End-of-lifecycle disposition:** delete per eligibility/holds/dependencies and verify each copy.

**Snapshot creation succeeded ≠ classification complete ≠ authorized to restore.** Store and enforce those states independently.

## 11. Snapshot classification reference architecture

~~~mermaid
flowchart TD
    A["Source SoR + data inventory"] --> B["Trusted label/purpose/owner registry"]
    A --> C["Snapshot creation gateway"]
    B --> D["Classification policy decision point"]
    C --> E["Private snapshot artifact + immutable identity"]
    E --> F["Metadata extractor / scoped scanner"]
    F --> G["Coverage + content findings"]
    B --> D
    G --> D
    E --> D
    D --> H{"ALLOW / RESTRICT / REVIEW / BLOCK"}
    H -->|ALLOW| I["Approved vault + scoped IAM/KMS"]
    H -->|RESTRICT| J["Private storage + restricted restore"]
    H -->|REVIEW/BLOCK| K["Quarantine / owner review"]
    I --> L["Copy and lineage registry"]
    J --> L
    K --> L
    L --> M["Retention/hold/dependency controls"]
    L --> N["Restore gate + current deletion/label decisions"]
    M --> O["Approved disposal + per-copy verification"]
    N --> P["Isolated recovery / QA environment"]
~~~

This diagram is a **logical model**, not claiming every cloud provider natively offers every node. Implementations combine backup catalogs, cloud IAM/organizations, event buses, scanners, label registries, approval workflows, and policy engines. What matters is that **actual export, copy, and restore paths pass through control points**, rather than merely showing labels on a dashboard.

### Trust boundaries

- **Data source:** SoR and authoritative classifications, never client-supplied label flags.
- **Snapshot creation:** narrow-privilege workloads permitted to create without blanket full-plaintext read access.
- **Inspection:** scanners scoped to read/decrypt without shipping payloads to unapproved AI/external vendors.
- **Distribution:** copies/regions/vaults accept snapshots only when label and recipient policies enforce.
- **Restoration:** restore rights differ from download rights, rechecking current classifications/deletions.

## 12. Database snapshots: schemas, tables, rows, and derived data

Database snapshots can capture far more than advertised tables:

- **Tables and materialized views:** source data and derivatives holding PII/secrets.
- **Indexes:** indexed values, keys, text fragments depending on DB/storage.
- **Transactions/WAL/PITR:** before-images prior to updates or deletions.
- **Temporary/internal tables:** imported data sitting at snapshot time.
- **Audit/history:** records edited in main tables still present in history.
- **Stored procedures/configs:** credentials, connection strings, or dynamic payloads.
- **Replication slots/logical changes:** queued events awaiting downstream consumers.

### Mixed DB snapshot example

| Data scope | Input classification | Present in physical full snapshot? | Governance direction |
| --- | --- | --- | --- |
| `orders` | INTERNAL | Yes | Lower tier does not set overall label |
| `delivery_address` | CONFIDENTIAL | Yes | Restricted read, encrypt, restore owner |
| `identity_document` | RESTRICTED | Yes | Raises protection floor for whole snapshot |
| `order_audit_log` | Potentially CONFIDENTIAL | Yes | Check pre-edit values and separate retention |
| `payment_service_tokens` | Secret category with own policy | If in same DB/vault | Address rotation and key handling, not just PII labels |

### When tests only need a subset

If QA needs only schemas and a handful of cases, **prefer synthetic fixtures** or **verified row/field-scoped logical extracts with static masking**. Never hand a full production snapshot to QA assuming they will "just SELECT a few columns". An unreduced snapshot keeps full-content protection requirements.

## 13. VM and block snapshots: data outside business tables

VM or volume snapshots can capture **filesystems, swap, crash dumps, temporary files, caches, application secrets, and deleted remnants depending on mechanics**. Never classify from a "system disk" description and assume zero customer data.

### Easily overlooked artifacts

| Artifact | Example | Risk |
| --- | --- | --- |
| **Environment/config** | API keys, DB URLs, TLS private material | Exposed credentials and lateral access |
| **Swap/pagefile** | Fragments of active plaintext in memory | Sensitive data outside primary app files |
| **Crash/core dump** | Memory holding tokens, emails, personal info | Exposed via debug restores |
| **Local database/cache** | SQLite, Redis dumps, search indexes | Uninventoried SoR data copies |
| **Logs** | Request bodies, signed URLs, session identifiers | Excess data from observability |
| **Hidden files** | Dotfiles, private keys, support exports | Missed if scanning only visible folders |
| **Container layers** | Build artifacts, caches on VM/container host | Data lingering from earlier environments |

### Content scanning limits

Block snapshots may not have **mountable filesystems** or be readable when encrypted/unsupported. Failing to match patterns on a block image **does not prove benign content**. Record parser coverage, decrypt rights, supported OS/filesystems, and uninspected regions. Without full evidence, preserve source- and risk-based protection floors.

### Image cloning and testing

If using a VM snapshot as a developer template, scrub or rotate **credentials, machine identities, logs, caches, local user data, and secrets**, verifying the derived image. Revoking/rotating credentials may still be necessary even when the snapshot stays private, because copies holding live secrets remain future liabilities.

## 14. Object stores, versions, and snapshot manifests

Object storage typically involves **buckets/containers, object keys, versions/generations, metadata, ACLs, lifecycles, and replication**. A "snapshot" may be a manifest listing object versions or a point-in-time bucket copy; exact semantics vary by system.

| Object | Classify by | Common error |
| --- | --- | --- |
| **Current object version** | Current version content + metadata | Labeling bucket without recording `versionRef` |
| **Noncurrent version** | Older content still restorable/accessible | Assuming DELETE key removed all versions |
| **Delete marker** | Logical state and remaining versions | Treating marker as proof bytes vanished |
| **Multipart/uncommitted object** | Incomplete parts and lifecycles | Sensitive temporary fragments |
| **Object metadata/EXIF** | Filenames, authors, GPS, tags, custom properties | Scanner reads body text only |
| **OCR/thumbnail/preview** | Text/images derived from PDFs/photos | Derived object protected more weakly than source |
| **Replication destination** | Actual contents, versions, ACLs, keys/regions | Copy labels fail to sync automatically |

### Watch access paths

A private snapshot at source does not ensure an old **presigned URL, CDN cache, or cross-account grant** lost access. Classification policies should govern **READ, SHARE, EXPORT, COPY, RESTORE** separately by identity and purpose. If immediate link revocation is required, verify provider mechanics; never assume updating a metadata tag invalidates already-issued bearer URLs.

## 15. Incremental and differential: artifact labels vs. restore points

**An incremental artifact may hold only changed blocks**, yet restoring the system at time T requires the base plus all chain artifacts. Distinguish:

- **Artifact classification:** actual data inside an individual file/segment at capture time.
- **Restore-point classification:** data recoverable when assembling the full chain up to T.
- **Backup-set handling:** permissions and lifecycles governing the whole chain/snapshot scope.

### Example

~~~text
F0 full snapshot:
  orders = INTERNAL
  customerContact = CONFIDENTIAL
  identityDocument = RESTRICTED
  effectiveRestoredLabel = RESTRICTED

I1 incremental:
  only orders.status changed
  contentOfI1 may be INTERNAL
  restorePoint(F0 + I1) remains RESTRICTED

I2 incremental:
  identityDocument record deleted at source
  I2 may store deletion metadata, not full record
  restorePoint at I2 requires actual content/engine verification
  F0 may still hold RESTRICTED content and remains protected
~~~

**Never lower permissions across an entire backup chain because a newer incremental adds no PII.** Base copies retain their labels and content even if a record was logically deleted in a newer restore point. Selective deletion requires separate assessment of chain dependencies and physical deletion capabilities; classification alone does not solve it.

### Snapshot merges/synthetic fulls

When engines merge incrementals into a synthetic full, the output differs from individual parts and must receive a **new manifest, verified sources/labels, and updated lineage**. Never copy a low label from a tiny incremental onto a synthetic full capable of restoring the whole DB.

## 16. Scanners, parsers, and coverage: detection does not equal complete classification

A DLP/content scanner helps spot emails, ID documents, secrets, data structures, or free text. Yet **no findings** does not prove a snapshot holds only PUBLIC data if contents went unread.

| Scan state | Meaning | Recommended handling |
| --- | --- | --- |
| **NOT_STARTED** | Content uninspected | Inherit protection floor from source; restrict export |
| **IN_PROGRESS** | Scanner incomplete | Never use partial results to downgrade labels |
| **COMPLETE_WITH_FINDINGS** | Meaningful data types detected | Review categories/labels and corresponding policies |
| **COMPLETE_NO_FINDINGS_WITH_COVERAGE** | Detector found nothing within readable scope | Still consider source, policies, and false negatives |
| **PARTIAL_COVERAGE** | Some files/blocks/versions unscanned | Never treat unread portions as non-sensitive |
| **UNSUPPORTED_FORMAT** | Format unreadable | UNKNOWN/review, maintain protection floor |
| **DECRYPT_UNAVAILABLE** | Lacks valid decrypt permissions/keys | Never loosen rights just because PII wasn't seen |
| **SCAN_ERROR/TIMEOUT** | Transient failure or resource cap | Bounded retries, never fail-open |
| **RESULT_STALE** | Scan result no longer matches version/policy | Re-evaluate or re-scan |

### Practical limitations

**Nested archives, password-protected files, huge tables, sparse blocks, proprietary databases, compressed pages, and encrypted filesystems** all cause incomplete inspection. When sampling, record **sampling coverage and statistical limits**; never report "100% snapshot clean".

### Scanners are also sensitive processing zones

Scanners may **mount snapshots or decrypt production data**. Grant strictly scoped read/decrypt access, isolated execution, restricted network egress, temp-file retention, metadata-only logs, post-scan workspace wiping, and reviewer protections. Never ship raw snapshots to unapproved AI models/vendors just for auto-labeling.

## 17. Free text, PDFs, images, OCR, and secrets in snapshots

Storage or application DB snapshots often hold rich unstructured data. Sensitivity cannot be determined from **PDF/JPEG extensions**.

### Inspection matrix

| Type | Components to check | Handling |
| --- | --- | --- |
| **PDF** | Text layers, attachments, annotations, form fields, hidden content | Extract via approved parser, track coverage; do not just render pages |
| **Images** | Pixels, EXIF GPS, thumbnails, metadata | OCR/metadata scan and risk-based review |
| **Free text** | Support notes, tickets, multilingual comments | Scanners + classification context, not a single regex |
| **ZIP/tar** | Nested files, archive bombs, encrypted members | Resource limits and UNKNOWN for unreadable members |
| **Audio/video** | Speech, people's faces, captions/transcripts | Specialized parsers or high protection until inspected |
| **Keys/secrets** | Tokens, private keys, password files | Secret handling and incident rotation; snapshot encryption does not replace secret hygiene |
| **Model data** | Embeddings, vector indices, feature metadata | May link individuals or encode inferences; review purpose |

### The double-protection issue

Suppose ID images sit in object storage while OCR text sits in a database. Object snapshots and DB snapshots **both hold linkable data**, despite differing formats. Bind **lineage** so label upgrades, corrections, restrictions, or deletion requests evaluate both copies, not just the original file.

## 18. Snapshots after masking, redaction, tokenization, or aggregation

A **derived snapshot** created via transformation may warrant a different protection level than the source, yet **never downgrade solely because a transform step exists in a pipeline**. Verify actual output data, recipients, re-identification risk, and linkage to original keys/mappings.

| Transformation | What it can reduce | What it does not resolve by itself |
| --- | --- | --- |
| **Drop fields/rows** | Strips out-of-purpose attributes/subjects | May persist in staging, raw snapshots, indexes, and logs |
| **Static masking** | Replaces email/phone/name with synthetic values | Quasi-identifiers and free text may still identify |
| **Redaction** | Removes sensitive text in a document copy | Hidden text/metadata/attachments remain if redaction fails |
| **Tokenization** | Hides plaintext from consumers | Token vaults, mappings, and cross-domain linkage stay sensitive |
| **Hashing identifiers** | Replaces raw strings | Low-entropy values guessable; identical hashes enable cross-linking |
| **Aggregation** | Reduces row-level data per purpose | Small groups, differencing, and multiple releases still leak |
| **Synthetic generation** | Builds test sets without raw records | Must verify against memorization, seeds/keys, real-person similarity, provenance |

### Requirements to re-evaluate labels

1. A **transform manifest** linking `snapshotRef` input to `artifactRef`/identity output.
2. Only **approved field/row scopes** used; no raw staging carried into output.
3. Verify **structured and unstructured content** within capability, marking UNKNOWN clearly.
4. Assess **uniqueness, linkability, inference, recipient auxiliary data**, and purpose.
5. Verify **schema/FK/utility** for test derivatives so teams don't revert to raw data.
6. Protect **mappings/token vaults, salts/keys, secrets** and keep them out of lower targets.
7. Bind a **new `classificationDecisionRef`** to the output while keeping source lineage.
8. Update IAM/retention/exposure rules accordingly; never alter source labels automatically.

### Two copies, two decisions

Raw snapshot S1 remains RESTRICTED; synthetic fixture S2 generated in a trusted zone and reviewed for QA may carry **distinct handling** aligned to S2's content and recipients. **S1 must never auto-downgrade**, nor should the S2 creation path grant QA permission to restore S1.

## 19. Multi-tenant snapshots and isolation

A snapshot may hold **one tenant, multiple tenants, or shared infrastructure data**. Overall sensitivity does not automatically grant **per-tenant access**.

### Snapshot types

| Type | Example | Risk |
| --- | --- | --- |
| **Single-tenant** | Dedicated DB for tenant A | Snapshot A accidentally shared to account B |
| **Multi-tenant shared DB** | One DB with per-row `tenantId` | Snapshot captures all tenants even if requester administers only A |
| **Shared services** | Logs, notification queues, auth caches | Snapshot holds identifiers and secrets across tenants |
| **Cross-tenant analytics** | Multi-tenant aggregates/exports | Recipients unauthorized for single-tenant breakdowns |

**A RESTRICTED label does not replace tenant binding.** A principal from tenant A cannot read a RESTRICTED snapshot holding tenant B simply by having equivalent clearance.

### Controls

- **Trusted `tenantScopeRef`** must derive from source inventories and authoritative resource links, not self-declared inputs.
- When snapshots mix tenants, **never hand the raw copy to a single tenant** without explicit processing controls.
- For tenant self-service backup/restore, prefer **verified tenant-scoped logical exports or isolated backups**.
- Every restored environment needs **network/IAM/secret isolation**, egress bounds, and current tenant ownership checks.
- Inspect **shared tables, logs, caches, metrics, and session state**, not just filtering `tenantId` columns.
- Cross-tenant reclassification/correction/deletion must trace via lineage; **never let one tenant delete a recovery copy holding multiple tenants' records** without evaluating other obligations.

### Scope mismatch example

Tenant A's admin requests a snapshot of "my account", yet the backup engine snaps the **entire shared database**. Publishing that full snapshot exposes tenants B/C. Verify **the real engine's scope**, not just API endpoint names.

## 20. Cross-region, cross-account, and third-party snapshots

When snapshots are shared or copied, classifications must be **preserved or re-evaluated** against the new trust boundary; destinations must satisfy source policies.

| Movement path | Risk | Required conditions |
| --- | --- | --- |
| **Same account, other vault** | Target vault has weaker IAM/retention | Verify vault/access/keys/owners and label inheritance |
| **Cross-account** | Broad KMS grants and external principals | Recipient identity, resource/action, key scope, owner approval |
| **Cross-region** | Residency, backup retention, access differ | Approved region, replication metadata, and lifecycle |
| **Vendor-managed backup** | Cannot inspect every object directly | Contract scope, attestations, copy inventory, disposal path |
| **DR rehearsal environment** | Raw dataset open to many testers | Isolated restore and data minimization/masking |
| **Offline media** | Hard to update labels after shipping | Media catalog, custody, labels/evidence, and review on restore |
| **External forensic support** | Vendor needs partial evidence access | Case/purpose-limited access, restricted extracts, retention |

### Source labels do not grant destination rights

A snapshot created for **DISASTER_RECOVERY** is not automatically allowed for **PRODUCT_ANALYTICS** when copied into a data lake. The two purposes entail different recipients and retention; an INTERNAL or CONFIDENTIAL label does not imply blanket reuse rights.

### Replication lag and updated labels

If a source upgrades to RESTRICTED after copying to DR, verify **destination label revisions** and effective IAM. Never assume asynchronous byte replication simultaneously carries security metadata, legal holds, or policy engine outcomes. **Out-of-band control-plane reconciliation** may be required.

### Never claim exported copies were recalled

If a vendor downloaded a snapshot, editing source tags or revoking links **does not delete the vendor's copy**. Copy lineage should track recipient, authorized location, `transferRef`, expected deletion/disposition, and recipient evidence.

## 21. IAM, KMS, and classification-driven access control

Encrypting snapshots at rest mitigates certain threats, yet **principals holding restore/decrypt rights still view data**. Separate **CREATE, LIST, COPY, SHARE, RESTORE, DECRYPT, EXPORT, and DELETE** permissions.

### Role matrix

| Role | Illustrative needed rights | Not granted automatically |
| --- | --- | --- |
| **Source data owner** | Approves scope, category, purpose, classification | Plaintext access to every org snapshot |
| **Backup creator workload** | Creates snapshots for exact source/vault | Public/cross-account sharing or broad KMS |
| **Classification scanner** | Temp scoped read/decrypt, writes safe findings | Raw exports or long-lived scan samples |
| **Backup operator** | Monitors jobs, schedules, recovery status | Downloading/decrypting all data for ops |
| **Recovery engineer** | Restores per plan into isolated environment | Opening traffic or skipping current deletion/ACL decisions |
| **QA engineer** | Approved synthetic/masked test copies | Raw snapshots and secret vaults |
| **Security auditor** | Metadata manifests, policies/evidence, access decisions | Backup payloads or key material |
| **Vendor** | Narrow contract/recipient-scoped copy | Entire snapshots or unlimited onward sharing |
| **Deletion executor** | Disposes eligible artifacts/versions | Bypassing holds, deleting shared KMS keys, or breaking chains |

### Creation rights do not grant sharing rights

Service A may hold `CREATE_SNAPSHOT` for operational recovery. Never infer `COPY_TO_EXTERNAL_ACCOUNT`. For RESTRICTED data, require **separate approvals, destination allowlists, narrow key grants, and audits** before crossing boundaries.

### Key scope and readability

`EncryptionKeyRef` belongs in manifests yet **does not determine classification**. Keys shared across backups create blast radius; manage DEK/KEK/rotation/key backups and KMS grants separately. Never destroy a shared key just to lower a snapshot's label or process one record, as doing so can break recovery for obligated data.

### Verify effective access

Intended tags/labels and IAM YAML can diverge from **actual effective permissions** due to inherited roles, bucket policies, object ACLs, KMS grants, break-glass accounts, or public URLs. Test under representative identities rather than reading YAML files alone.

## 22. Snapshot restore: protecting labels and purpose at recovery

A snapshot classified accurately at capture can still leak **when restored into a system with broad read paths**. Restore is a new data processing event requiring authorization, purpose, classification, and retention.

### Suggested workflow

~~~mermaid
flowchart TD
    A["Restore request with identity/purpose"] --> B["Resolve snapshot manifest and current policy"]
    B --> C{"Tenant, recipient, region & purpose allowed?"}
    C -->|No| D["Deny / owner review"]
    C -->|Yes| E["Restore to isolated private environment"]
    E --> F["Verify snapshot identity & integrity"]
    F --> G["Reapply deletion/correction/hold ledger"]
    G --> H["Reapply current label, IAM and secrets"]
    H --> I["Rebuild/restrict caches, indexes and derived copies"]
    I --> J{"Policy and access validation pass?"}
    J -->|No| K["Keep isolated; remediate"]
    J -->|Yes| L["Scoped promotion or masked extract"]
    L --> M["Register new copy lineage, owner & retention"]
~~~

### Post-restore checks

- **Snapshot time vs. present:** did users delete or correct data after the snapshot?
- **Source classification shifts:** were fields upgraded in label revision since capture?
- **Stale credentials/keys:** do revoked secrets/tokens exist in the image?
- **Tenant/account state:** were users disabled or assignments changed?
- **Indexes/caches/queues:** could stale derived copies be re-served?
- **Recipient/purpose:** production recovery differs from test/analytics; do permissions match?
- **Network egress:** could the restored system email/SMS/webhook real users?
- **New copies:** do restored backups, temp dumps, logs, and fixtures have owners/TTLs?

**Passing checksums on restore is not a privacy PASS.** Never open web/API/services to users until current data decisions apply or equivalent approved safeguards are active.

## 23. Reclassification when schemas, content, or labels change

Snapshot classification is a **lifecycle process**, not a one-time creation tag left untouched forever.

| Trigger | Example | Action |
| --- | --- | --- |
| **Source label upgrade** | Free text once INTERNAL, now found to hold RESTRICTED IDs | Locate snapshots covering field/period; elevate handling/review |
| **Schema drift** | Table adds `recipientIdentityNumber` | Update inventories, labels, and scan policies for new snapshots |
| **Detection discovery** | New scanner spots secrets in old VM dump | Re-evaluate existing snapshots, credential risk, remediate |
| **New consumer** | QA asks to restore production snapshot | Review purpose/least data/recipient; do not reuse old approval labels |
| **New region/vendor** | DR copy to another account | Check residency, trust boundary, key custody, retention, permissions |
| **Transform policy change** | Static masking missed a field | Quarantine derived copies, reassess output labels |
| **Deletion/correction event** | Record deleted at source | Assess restore safety and disposition/holds; never auto-downgrade |
| **Key rotation/incident** | Decryption key exposed or revoked | Assess access exposure and recovery; rotation is not classification |
| **Legal hold/retention change** | New hold on subset within snapshot | Review lifecycle; never use high labels to retain indefinitely |

### Locating affected snapshots

Answering "which snapshots hold a reclassified field?" needs a **data map/lineage across source datasets, `includedScope`, `snapshotId`, and copies**. If only bucket-level `snapshotRef`s exist without source schema or timeframe metadata, log the gap and run targeted discovery.

### Do not downgrade because current source is clean

Suppose the SoR deleted `identityDocument`, yet last month's snapshot still retains it. **Current source labels** may drop in some scopes, yet **historical snapshots reflect old data**. Base decisions on snapshot content/manifests and real constraints, rather than blindly syncing historical copies down to lower current labels.

## 24. Retention, legal holds, and deletion for snapshots

Sensitivity labels guide **protection levels**, while **retention triggers and eligibility** come from purpose, record class, backup/recovery policies, obligations, and authoritative business events. Never default to "RESTRICTED = keep long" or "INTERNAL = delete immediately".

| Snapshot/copy type | Lifecycle considerations |
| --- | --- |
| **Production recovery snapshot** | Backup retention, recovery objectives, restore chains, and owner |
| **Forensic snapshot** | Incident purpose, scoped hold, approval, and review schedule |
| **QA restore copy** | Test cycles, synthetic/masking reviews, TTLs, CI artifacts, and cleanup |
| **Migration snapshot** | Approved migration/rollback window; do not keep past need |
| **DR region copy** | Source snapshot dependencies, residency, synced lifecycle, and failover |
| **Vendor export** | Recipient contracts, onward sharing, disposal evidence, location |
| **Archived snapshot** | Dedicated recordkeeping/lifecycle if archive serves beyond backup |
| **Noncurrent object versions** | Version-aware access, retention/holds, and delete semantics |

### Legal holds do not align one-to-one with labels

A RESTRICTED snapshot may carry **no hold**, whereas an INTERNAL snapshot may contain one record under a valid hold. Decisions follow **scope, authority, and rules**, not a single label value.

### Deleting a snapshot does not delete records everywhere

When a snapshot holds data eligible for deletion, distinguish **deleting a snapshot set**, **selective record deletion** (unsupported by many engines), **restricting historical use**, **retention expiry**, and **reapplying the deletion ledger on restore**. Deleting the primary snapshot leaves replicas, noncurrent versions, vendor copies, or QA clones intact.

### Never break recovery chains

For full + incremental/PITR chains, deleting a base can invalidate still-required restore points. Prior to disposition, check dependency graphs, holds, legal conditions, and remaining recovery objectives, rather than merely comparing `createdAt` against TTL days.

## 25. Policy-as-data example for Snapshot classification

The YAML below is a **logical model for review and implementation**, not ready-made syntax supported directly by cloud providers. Map it into IAM, backup platforms, label registries, policy engines, scanners, and lifecycle APIs.

~~~yaml
snapshotClassificationPolicy:
  policyId: SNAPSHOT_CLASSIFICATION_BASELINE
  version: "3.0"
  approvalState: APPROVED
  ownerRole: data_protection_governance
  backupOwnerRole: recovery_platform_team
  labelVocabularyRef: DATA_LABELS@2.0

  trustedSources:
    inventoryRef: AUTHORITATIVE_DATA_INVENTORY
    sourceClassificationRef: TRUSTED_FIELD_LABEL_REGISTRY
    purposeRegistryRef: APPROVED_PROCESSING_PURPOSES
    tenantScopeRef: AUTHENTICATED_SOURCE_RESOURCE
    clientProvidedClassificationTrusted: false

  creation:
    requireSourceScopeManifest: true
    requireSnapshotTypeAndVersion: true
    createPrivateByDefault: true
    requireSnapshotOwner: true
    recordCapturedLabelRevision: true
    recordSourceSchemaRevision: true
    prohibitUnapprovedExternalCopy: true

  classification:
    confidentialityFloorRule: HIGHEST_INCLUDED_SENSITIVITY
    combineNonConfidentialityConstraints: true
    missingLabelAction: RESTRICT_AND_REVIEW
    mixedTenantDefault: DENY_TENANT_SCOPED_RAW_EXPORT
    requireEffectiveHandlingDecision: true
    preserveHistoricalAtCaptureLabels: true
    scannerCoverageRequiredForDowngrade: true
    prohibitDowngradeFromEncryptionAlone: true

  handling:
    highSensitivityLabels: [CONFIDENTIAL, RESTRICTED]
    requireApprovedVault: true
    requireScopedKmsPermissions: true
    prohibitPublicOrAnonymousRead: true
    separateCreateReadShareCopyRestoreDeleteActions: true
    protectManifestAndAuditMetadata: true
    denyUnverifiedRestoreToQa: true

  derivedSnapshots:
    requireTransformManifest: true
    requireSourceToDerivedLineage: true
    requireSensitiveContentReview: true
    requireReidentificationRiskReview: true
    requireRecipientPurposeSpecificApproval: true
    doNotAutoDowngradeMaskedOrTokenized: true

  replication:
    requireCopyRegistry: true
    requireApprovedAccountsAndRegions: true
    verifyEffectiveIamAndKeyAtDestination: true
    verifyLabelAndRetentionPropagation: true
    reclassifyOnNewRecipientOrPurpose: true

  restore:
    requirePrivateIsolatedRestore: true
    requireLatestApprovedHandlingDecision: true
    requireDeletionAndCorrectionReconciliation: true
    requireCurrentSecretsAndAccessReview: true
    preventServiceBeforeSecurityVerification: true
    registerNewRestoredCopy: true

  lifecycle:
    retentionRegistryRef: APPROVED_SNAPSHOT_RETENTION
    holdRegistryRef: APPROVED_SCOPED_HOLDS
    requireBackupDependencyCheckBeforeDelete: true
    requirePerCopyVersionAwareDisposalEvidence: true
    prohibitInfiniteRetentionByLabelAlone: true

  reviewTriggers:
    - source_label_or_schema_change
    - detection_of_previous_unknown_sensitive_content
    - scan_coverage_decrease
    - new_snapshot_type_or_version_semantics
    - recipient_tenant_region_or_kms_change
    - new_masking_transformation
    - restore_into_new_environment
    - deletion_correction_hold_or_retention_change
~~~

**Never use YAML to claim protection is enforced** without runtime checks. Rules only take practical effect when create/copy/share/restore/export/delete APIs, KMS permissions, and bypass paths are verified.

## 26. JSON example: snapshot manifest with classification and scan coverage

The manifest below illustrates a **mixed database snapshot**. Contents exclude raw records or key material; values are illustrative metadata examples for learners.

~~~json
{
  "snapshotRef": "snap-opaque-240",
  "snapshotArtifactVersionRef": "ver-opaque-18",
  "snapshotType": "DATABASE_FULL",
  "sourceSystemRef": "commerce-platform-db",
  "sourceManifestRef": "src-manifest-41",
  "sourceSchemaVersion": "18",
  "consistentPointRef": "db-lsn-opaque-81",
  "capturedAt": "2026-11-30T09:30:00Z",
  "ownerRef": "commerce-data-owner",
  "purposeRef": "DISASTER_RECOVERY",
  "tenantScopeRef": "MULTI_TENANT_APPROVED_RECOVERY",
  "includedScopes": [
    "orders",
    "delivery_address",
    "identity_document",
    "support_history"
  ],
  "labelVocabularyRef": "DATA_LABELS@2.0",
  "classificationAtCapture": {
    "observedSourceLabelRevision": 84,
    "confidentialityFloor": "RESTRICTED",
    "sourceRecordClassRefs": [
      "ORDER_RECORD",
      "CONTACT_LOCATION",
      "IDENTITY_DOCUMENT"
    ]
  },
  "currentHandlingDecision": {
    "decisionRef": "snapshot-handling-146",
    "decisionState": "RESTRICTED_PENDING_COVERAGE_REVIEW",
    "effectivePolicyRef": "SNAPSHOT_CLASSIFICATION_BASELINE@3.0",
    "prohibitExternalSharing": true,
    "prohibitGeneralQaRestore": true
  },
  "inspection": {
    "scanPolicyRef": "SNAPSHOT_CONTENT_SCAN@4",
    "scanState": "PARTIAL_COVERAGE",
    "unsupportedComponentCount": 2,
    "unresolvedCategoryCount": 1,
    "inspectionEvidenceRef": "scan-evidence-54"
  },
  "protection": {
    "storageRef": "primary-private-backup-vault",
    "encryptionKeyRef": "recovery-key-opaque-ref",
    "iamPolicyRef": "SCOPED_RECOVERY_ACCESS",
    "externalCopyPolicyRef": "DENY_BY_DEFAULT"
  },
  "lifecycle": {
    "retentionPolicyRef": "RECOVERY_SNAPSHOT_RETENTION",
    "retentionTriggerRef": "SNAPSHOT_CREATION_EVENT",
    "holdScopeRefs": [],
    "copyLineageRef": "backup-copies-240",
    "restoreDependenciesRef": "backup-chain-240",
    "dispositionState": "ACTIVE"
  }
}
~~~

### Reading the manifest accurately

- **RESTRICTED** is the illustrative protection floor due to RESTRICTED scope inside, not asserting every field shares that tier.
- **PARTIAL_COVERAGE** must not turn into CLEAN merely because scanners found no further items.
- **DecisionState** tracks current status and updates when source labels change.
- **ScopeRefs** are not automatic permissions: callers invoking restore/copy must still be authenticated and authorized per action.
- **RetentionPolicyRef** does not prove deletion eligibility today.
- **EncryptionKeyRef** is a reference, holding no key material or plaintext credentials.

### Manifests must bind to exact artifacts

Environments may handle mutable snapshots, re-tagging, or object versions with distinct semantics. Never rely solely on snapshot filenames; bind manifests to **immutable snapshot IDs, artifact versions/generations, and content identities/backup catalog refs**. When content/sources change, never reuse prior versions' scan/approval results for the new version.

## 27. SQL: building a catalog to reconcile labels and copies

The PostgreSQL example below models **catalog metadata**, never reading or altering raw snapshots. Primary keys and constraints are illustrative; production requires proper permissions, consistency, and references to authoritative registries.

~~~sql
CREATE TABLE snapshot_catalog (
    snapshot_ref              text PRIMARY KEY,
    artifact_version_ref      text NOT NULL,
    source_system_ref         text NOT NULL,
    source_manifest_ref       text NOT NULL,
    snapshot_type             text NOT NULL,
    captured_at               timestamptz NOT NULL,
    source_schema_version     text NOT NULL,
    label_vocabulary_ref      text NOT NULL,
    observed_label_revision   bigint NOT NULL,
    confidentiality_floor     text NOT NULL,
    current_handling_state    text NOT NULL,
    handling_policy_ref       text NOT NULL,
    scan_state                text NOT NULL,
    scan_policy_ref           text,
    purpose_ref               text NOT NULL,
    tenant_scope_ref          text NOT NULL,
    owner_ref                 text NOT NULL,
    retention_policy_ref      text NOT NULL,
    copy_lineage_ref          text NOT NULL,
    updated_at                timestamptz NOT NULL
);

CREATE TABLE snapshot_included_scope (
    snapshot_ref              text NOT NULL
        REFERENCES snapshot_catalog(snapshot_ref),
    source_dataset_ref        text NOT NULL,
    record_class_ref          text NOT NULL,
    label_at_capture          text NOT NULL,
    label_source_revision     bigint NOT NULL,
    PRIMARY KEY (snapshot_ref, source_dataset_ref, record_class_ref)
);

CREATE TABLE snapshot_physical_copy (
    snapshot_copy_ref         text PRIMARY KEY,
    snapshot_ref              text NOT NULL
        REFERENCES snapshot_catalog(snapshot_ref),
    artifact_version_ref      text NOT NULL,
    storage_ref               text NOT NULL,
    region_ref                text NOT NULL,
    account_ref               text NOT NULL,
    key_ref                   text,
    effective_access_state    text NOT NULL,
    effective_label_ref       text NOT NULL,
    retention_policy_ref      text NOT NULL,
    verified_at               timestamptz,
    copy_state                text NOT NULL
);

CREATE TABLE snapshot_classification_decision (
    decision_ref              text PRIMARY KEY,
    snapshot_ref              text NOT NULL
        REFERENCES snapshot_catalog(snapshot_ref),
    policy_ref                text NOT NULL,
    source_revision_checked   bigint NOT NULL,
    decision_state            text NOT NULL,
    review_reason_code        text,
    reviewer_ref              text,
    evidence_ref              text,
    decided_at                timestamptz NOT NULL
);
~~~

### Inventories do not replace sources of truth

Catalog tables cannot prove by themselves which files actually sit inside a snapshot or whether region B dropped old objects. Reconcile **periodically against backup provider/cloud APIs**, source schema/label registries, and copy lineage. Stale catalog timestamps must be treated as potentially outdated, never used directly to open public access.

### Multi-record-class handling

A snapshot can hold record classes with varying retention; `snapshot_included_scope` preserves details for auditing yet **decisions cannot naively pick the shortest or longest day count**. Eligibility engines must evaluate source scopes, holds, and purposes alongside backup engine capabilities.

## 28. Queries to detect classification drift and under-protected copies

These SQL statements produce **worklists for investigation**, never changing labels or permissions directly. Ordinal values follow the PUBLIC/INTERNAL/CONFIDENTIAL/RESTRICTED example; production must pull mappings from trusted versioned vocabularies.

~~~sql
-- Snapshots holding sensitive scope with lower floor or unreviewed handling.
SELECT DISTINCT s.snapshot_ref,
       s.confidentiality_floor,
       s.current_handling_state,
       i.source_dataset_ref,
       i.label_at_capture
FROM snapshot_catalog AS s
JOIN snapshot_included_scope AS i
  ON i.snapshot_ref = s.snapshot_ref
WHERE i.label_at_capture = 'RESTRICTED'
  AND s.confidentiality_floor <> 'RESTRICTED';

-- Snapshots created where scanner coverage is insufficient for downgrade.
SELECT snapshot_ref, scan_state, current_handling_state
FROM snapshot_catalog
WHERE scan_state IN (
    'NOT_STARTED',
    'PARTIAL_COVERAGE',
    'UNSUPPORTED_FORMAT',
    'DECRYPT_UNAVAILABLE',
    'SCAN_ERROR'
);

-- Physical copies of RESTRICTED snapshots with improper exposure.
SELECT s.snapshot_ref, c.snapshot_copy_ref,
       c.storage_ref, c.region_ref, c.effective_access_state
FROM snapshot_catalog AS s
JOIN snapshot_physical_copy AS c
  ON c.snapshot_ref = s.snapshot_ref
WHERE s.confidentiality_floor = 'RESTRICTED'
  AND c.effective_access_state = 'PUBLIC_OR_ANONYMOUS';

-- Copies showing differing effective labels (requires evaluation).
SELECT snapshot_ref, count(DISTINCT effective_label_ref) AS distinct_labels
FROM snapshot_physical_copy
GROUP BY snapshot_ref
HAVING count(DISTINCT effective_label_ref) > 1;

-- Catalog rows missing recent effective verification.
SELECT snapshot_copy_ref, snapshot_ref, storage_ref, verified_at
FROM snapshot_physical_copy
WHERE verified_at IS NULL
   OR verified_at < now() - interval '30 days';
~~~

**The 30-day threshold is query illustration only**, not a mandatory audit interval. High-risk snapshots or active sharing incidents may demand immediate verification. Moreover, **differing copy labels can be valid** for transformed derivatives: reconcile artifact identities and transform manifests rather than flagging violations solely from `COUNT DISTINCT`.

### Detecting post-capture source label upgrades

Join against a **trusted versioned source classification registry** rather than comparing only fields inside the snapshot catalog. If the registry lacks historical label snapshots per data scope or the snapshot lacks `includedScope`, record a lineage gap and conduct manual review.

## 29. Pseudocode: classification decisions at snapshot creation

~~~text
function classifyNewSnapshot(request, principal):
    actor = trustedIdentity.authenticate(principal)
    source = trustedSourceRegistry.resolve(request.sourceRef)

    assertAuthorized(
        actor,
        action = "CREATE_SNAPSHOT",
        source = source,
        purpose = trustedPurposeRegistry.verify(request.purposeRef)
    )

    inventory = trustedInventory.resolveSourceAndIncludedScopes(
        source, request.captureMode, request.requestedScope
    )
    if inventory.incomplete:
        return DENY_OR_PRIVATE_REVIEW("SOURCE_SCOPE_UNKNOWN")

    labels = trustedLabels.resolveEffectiveLabels(
        inventory.includedDatasets,
        inventory.schemaRevision
    )
    if labels.unknownOrUnresolvable:
        protection = trustedPolicy.conservativeProtectionFloor(source)
        labelDecision = "REVIEW_REQUIRED"
    else:
        protection = trustedPolicy.combineSensitiveLabelsAndObligations(labels)
        labelDecision = "PROVISIONAL"

    destination = trustedDestinationRegistry.verify(
        request.storageRef, request.regionRef, request.accountRef
    )
    if not trustedPolicy.canStore(protection, destination, request.purposeRef):
        return DENY("DESTINATION_POLICY_VIOLATION")

    snapshot = trustedSnapshotEngine.createPrivate(
        source = source,
        captureMode = request.captureMode,
        artifactVersionBinding = true
    )
    manifest = trustedManifest.buildFromActualSnapshotAndSource(
        snapshot, inventory, labels, protection,
        purpose = request.purposeRef,
        owner = source.ownerRef
    )

    if requiresContentInspection(manifest):
        scan = trustedScopedScanner.inspectExactVersion(
            snapshot.ref, snapshot.versionRef,
            policy = trustedScannerPolicy.getCurrent()
        )
        manifest = trustedManifest.attachCoverageAndFindings(manifest, scan)

    decision = trustedClassificationEngine.evaluate(
        snapshot, manifest, destination,
        currentHandlingPolicy = trustedPolicy.getCurrent()
    )

    trustedCatalog.registerAtomicOrCompensated(
        snapshot, manifest, decision,
        retentionRef = trustedRetention.resolve(source, request.purposeRef)
    )
    if decision.allowsApprovedStorageOnly:
        trustedPublisher.enableScopedAccessForExactVersion(
            snapshot.ref, snapshot.versionRef, decision
        )
    else:
        trustedPublisher.keepPrivateAndCreateReviewTask(snapshot, decision)

    return returnMetadataWithoutRawSnapshotOrSignedUrl(snapshot, decision)
~~~

### Assumptions not to overlook

**Successful Create API responses do not guarantee snapshot completion**: many providers return pending states. Await completion, bind version/content identity, and handle timeouts/retries. If **manifest registration fails after the snapshot exists**, keep the snapshot private and ensure verified compensation/cleanup; never leave uncataloged readable copies.

### Never trust client-provided labels

Fields like `label=PUBLIC`, `purposeRef`, `tenantRef`, or `storageRef` in requests are merely **caller claims**. The policy engine must validate via inventories/identities/registries rather than accepting them as clearance proof. Most importantly, **block copy/share/restore until an authoritative decision exists**.

## 30. Pseudocode: controlling copy and restore using snapshot classification

~~~text
function authorizeSnapshotTransfer(snapshotRef, exactVersionRef, recipient, purpose):
    snapshot = trustedCatalog.loadVersion(snapshotRef, exactVersionRef)
    currentLabels = trustedLabels.resolveNow(snapshot.includedSourceScopes)
    decision = trustedClassificationEngine.reEvaluate(
        snapshot.classificationAtCapture,
        snapshot.currentHandlingDecision,
        currentLabels,
        recipient,
        purpose
    )

    if not decision.allows("COPY_OR_EXPORT"):
        return DENY("RECIPIENT_OR_LABEL_POLICY")
    if not trustedDestinationRegistry.isAllowed(recipient.destination, decision):
        return DENY("DESTINATION_NOT_APPROVED")
    if not trustedAccessVerifier.canEnforcePolicyAtDestination(decision):
        return DENY("DESTINATION_CONTROLS_UNAVAILABLE")

    copy = trustedCopyGateway.copyExactArtifactVersion(
        snapshot, recipient.destination,
        enforcedLabel = decision.label,
        enforcedAccess = decision.accessScope,
        approvedKeyRef = decision.destinationKeyRef
    )
    if not trustedVerifier.validateTransferredVersionAndControls(copy):
        return RESTRICT_AND_REVIEW("COPY_VERIFICATION_FAILED")

    trustedLineage.registerCopyWithOwnerPurposeAndRetention(copy, decision)
    return APPROVED_SCOPED_COPY(copy.opaqueReference)


function authorizeSnapshotRestore(snapshotRef, versionRef, restoreRequest):
    snapshot = trustedCatalog.loadVersion(snapshotRef, versionRef)
    assertAuthorizedIdentityActionPurpose(restoreRequest, "RESTORE_SNAPSHOT")

    handling = trustedClassificationEngine.reEvaluateForRestore(
        snapshot,
        destination = restoreRequest.destination,
        currentLabels = trustedLabels.getCurrent(),
        currentHoldAndDisposition = trustedLifecycle.getCurrent()
    )
    if not handling.canRestoreToDestination:
        return DENY_OR_REVIEW("RESTORE_POLICY")

    restored = trustedRestoreService.restoreToPrivateIsolation(snapshot)
    if not restored.integrityAndIdentityChecksPass:
        return BLOCK_PROMOTION("RESTORE_INTEGRITY")

    trustedDataDecisionLedger.reapplyEligibleCorrectionsAndDeletions(restored)
    trustedAccessControls.reapplyCurrentRestrictions(restored)
    trustedSecrets.revokeOrReplaceDeprecatedSecrets(restored)
    trustedDerivedCopies.reconcileCacheAndSearch(restored)

    if not trustedVerifier.verifyCurrentHandlingAndTenantIsolation(restored):
        return BLOCK_PROMOTION("DATA_PROTECTION_GATE")

    trustedLineage.registerRestoreCopy(
        restored, owner = restoreRequest.owner,
        purpose = restoreRequest.purpose,
        retention = restoreRequest.approvedRetention
    )
    return AUTHORIZE_SCOPED_PROMOTION(restored.reference)
~~~

This is **boundary-illustrating pseudocode**, not an executable cloud API. Real implementations must manage **transactions/outboxes**, races between label upgrades and publication, replication lag, idempotent operations, failed copy cancellation, and failed lineage registration. If any obligation cannot be guaranteed, **never release the copy outside private isolation**.

## 31. Classification states and sufficient evidence to grant access

A snapshot should not carry just `classification=RESTRICTED`. Use **two status layers**: sensitivity/handling level and verification status.

| State | Meaning | Action |
| --- | --- | --- |
| **CAPTURED_PRIVATE** | Newly created artifact, incomplete metadata | Staging/private only; no share/export |
| **SOURCE_INHERITED** | Protection floor derived from source inventory | Protect at floor; disallow auto-downgrade |
| **INSPECTION_PENDING** | Awaiting scan/content reconciliation | Keep private, with owner and deadline |
| **INSPECTION_INCOMPLETE** | Parser/scan lacked full coverage | REVIEW/RESTRICT per policy |
| **CLASSIFICATION_REVIEW_REQUIRED** | Conflicting label/purpose/tenant obligations or missing source | Grant no permissions above floor |
| **CLASSIFIED_APPROVED_FOR_STORAGE** | Eligible to reside in a specific vault | Does not permit sharing/restoring anywhere |
| **APPROVED_FOR_SCOPED_RESTORE** | Approved plan/recipient/purpose for specific restore | Restore solely to approved target |
| **CLASSIFICATION_STALE** | Label/scan/manifest out of sync with current state | Reassess prior to sensitive operations |
| **RESTRICTED_DUE_TO_INCIDENT** | Exposure, secret, or under-classification found | Tighten effective access and investigate copies |
| **PENDING_DISPOSITION** | Entered deletion/retention review stage | Check holds/dependencies; no auto-delete against policy |
| **DISPOSED_WITH_EVIDENCE** | Artifact/copies handled within defined scope | Record scope/limits; never claim all bytes across org vanished |

### Decision evidence to capture

**Snapshot identity/version**, source and capture time, label/policy version, source scopes, scan coverage, owner, destination, tenant/purpose, `reasonCode`, `approvalRef`, effective access verification, and timestamp. Never put plaintext samples or credentials in decision logs.

### Distinguishing PASS types

- **Source inventory PASS:** retrieved data map/labels from registry.
- **Inspection PASS:** scanner checked defined coverage; does not prove zero PII absolutely.
- **Classification PASS:** determined protection floor/obligations for artifact version.
- **Destination PASS:** vault/region/IAM/KMS satisfy decision.
- **Restore PASS:** recovered data reflects accurate current deletions/corrections/ACLs.

Never collapse all of these into a **single boolean `verified=true`**.

## 32. Exceptions, incident response, and under-classification

When discovering a snapshot holds more sensitive content than labeled, prioritize **cutting exposure before expanding investigation**. Never rashly delete snapshots while recovery dependencies or holds may exist.

### Handling workflow

1. **Triage:** verify snapshot ID/version, source, current label, findings/scan coverage, and confidence.
2. **Restrict access:** block public/export/shared links, tighten roles/KMS grants, and pause new restores in scope where appropriate.
3. **Discover copies:** primary vault, DR, archive, cross-account, vendor, offline media, QA restores, and manual downloads.
4. **Classify impact:** identify exposed data types, source shifts, tenant mix, or secrets.
5. **Assess actual access:** distinguish public misconfiguration, read/download evidence, and confirmed exfiltration; absent logs do not prove zero access.
6. **Reclassify/propagate:** update `currentHandlingDecision` and copies without erasing capture label history.
7. **Remediate:** adjust permissions, rotate exposed credentials where needed, replace raw test copies with synthetic/approved masked ones.
8. **Review lifecycle:** scope retention/holds/deletions; never use an incident as an excuse for indefinite retention.
9. **Verify:** effective permissions, version bindings, DR metadata, restore gates, and vendor scope.
10. **Postmortem:** add test cases, detectors, registry/lineage links, and owner/action thresholds.

### Example of a valid exception

A forensic team needs to restore a snapshot holding RESTRICTED data for incident investigation. Issue a **time-, caseRef-, purpose-, scope-, role-, isolated-zone-, restriction-, and disposal-bound exception**. Never downgrade the snapshot label to INTERNAL just to push an operation through policy. **Exceptions authorize a conditional action; they do not erase data classification.**

### When scanners cannot read content

An encrypted filesystem snapshot returns `DECRYPT_UNAVAILABLE`. If the data owner verifies the source is RESTRICTED, it may still be **stored privately in a RESTRICTED-compliant recovery vault** per approved decision, yet **must never be released to QA as clean**. Document the inspection gap and future conditions for use.

## 33. Monitoring and metrics for Snapshot classification

| Metric | Meaning | What to investigate |
| --- | --- | --- |
| **Inventory coverage** | Share of snapshots/copies with manifests, owners, and `sourceRef` | Orphaned snapshots/vaults outside registry |
| **Label coverage** | Share of snapshots with current handling decisions | Assets holding only default tags or unknown labels |
| **Source scope completeness** | Included/excluded datasets verified | Full DBs misdescribed as subsets |
| **Unknown or incomplete scan share** | Snapshots lacking full content coverage | Unsupported formats, scanner outages, KMS access |
| **Mixed-label handling violations** | Mixed copies with effective permissions below floor | Under-classification or inheritance policy bugs |
| **Source-to-snapshot label drift** | Snapshots stale relative to source classification | Label upgrades failing to propagate |
| **Snapshot-to-copy label drift** | Region/account copies differing in effective handling | Replication metadata/ACL/KMS mismatches |
| **Unapproved restores** | Restores to out-of-purpose tenants/QA/regions | Policy gate bypasses, overly broad roles |
| **External share exposure** | Sensitive copies with unapproved links/recipients | Public buckets/presigned URLs/cross-account access |
| **Stale approval count** | Share/restore decisions using outdated label/policy versions | Missing pre-operation re-evaluation |
| **Derived reclassification evidence** | Masked outputs with scan/risk reviews and lineage | Unverified auto-downgrades |
| **Key grant risk** | RESTRICTED snapshots with overly broad decrypt grants | Secret/key privilege creep |
| **Cross-tenant snapshot exposure** | Multi-tenant snapshots exposed to wrong tenant | Tenant isolation gaps |
| **Restore reapplication pass rate** | Post-restore deletions/corrections/labels/ACLs accurate | Resurrection of stale data or permissions |
| **Retention/hold coverage** | Copies with rules, triggers, and owners | Backup/test copies lacking lifecycle end |
| **Orphaned temp copy age** | Restore/scan staging lingering past schedule | Cleanup/compensation failures |
| **Incidents from snapshot leaks** | Incidents traced to snapshot copies/restores | Root causes and preventive controls |

### Choosing suitable thresholds

Avoid one fixed day count or metric target across all snapshot classes. A RESTRICTED snapshot intended for vendor sharing may require checks immediately **prior to granting access**. A private, immutable DR artifact with a complete manifest may follow policy-approved periodic reviews.

**Fast scanning does not equal strong protection** if snapshots release prior to scans or replicate to out-of-scope regions. Measure **coverage, pre-release exposure windows, effective access, label drift, and correction/deletion restore safety** simultaneously.

## 34. Test matrix from snapshot creation to disposition

| Test scenario | Expected outcome |
| --- | --- |
| Full snapshot mixing INTERNAL + RESTRICTED tables | Protection floor covers RESTRICTED |
| Snapshot marked INTERNAL yet inventory omits a table | UNKNOWN/REVIEW; never default whole copy to INTERNAL |
| Client sends `label=PUBLIC` | Client label ignored for loosening access |
| Logical subset containing only approved data | Lower tier considered only after scope/transform verification |
| Volume snapshot holding swap/core dumps | Handled per source/risk; scan coverage gaps respected |
| VM image containing production credentials | Secret category detected/handled per policy |
| Object snapshot with sensitive noncurrent versions | All versions assessed, not just current object |
| Incomplete multipart upload | Single-chunk scan never marked complete snapshot |
| Incremental I1 changes INTERNAL status, base has RESTRICTED | Restore-point classification stays RESTRICTED |
| Synthetic full merged from incremental chain | Receives new manifest/label reflecting restorable content |
| Schema adds ID document field | New snapshots classified under current schema revision |
| Scanner cannot read encrypted archive | Zero findings never turns into CLEAR/PUBLIC |
| DLP scan `PARTIAL_COVERAGE` | Downgrade blocked due to incomplete scan |
| Parser misses PDF hidden layer | Coverage gap logged; protection level retained |
| Static masking leaves free-text PII | Privacy review blocks auto-downgrade |
| Identical hash tokens across snapshots | Linkability and key/mapping scope evaluated |
| Customer data deleted in SoR post-snapshot | Historical snapshot keeps classification and restore suppression |
| Source label upgraded post-capture | Current handling elevated/reassessed without erasing audit history |
| QA requests restore of multi-tenant full snapshot | Denied or routed to scoped synthetic/approved masked output |
| Tenant A user requests A+B snapshot copy | Tenant policy blocks unauthorized data |
| Cross-region copy drops tags | Reconciliation detects label/ACL drift |
| Cross-account copy has broad KMS grants | Destination enforcement fails; release blocked |
| Backup operator holds CREATE without SHARE | Share action DENIED |
| Presigned download link still works post-upgrade | Revocation semantics tested; read paths blocked per policy |
| Old snapshot restored into production | Reapply deletion/correction/ACL/current labels before serving |
| Snapshot restored into CI | Production secrets/outbound endpoints and raw profiles blocked from CI |
| Scan ledger/manifest records raw PII | Privacy control rejects/alerts |
| Retention expires yet base still needed by incrementals | Chain preserved; dependency review runs |
| Active legal hold on one record | Scoped disposition review; whole set not blindly wiped |
| Vendor downloaded snapshot before revocation | Never mark vendor copy gone; track lineage/attestation |
| Backup file changes artifact version mid-scan | Scan result invalid for new version |
| Source label registry unavailable | RESTRICT_AND_REVIEW, never fail-open |
| Restore attempted while ledger unavailable | Promotion blocked when current decisions unproven |
| Scan staging cleanup fails | Alert/owner/retention enforced; permissions stay narrow |

### Three testing levels

**Unit tests:** label composition, unknown handling, purpose/tenant predicates, version checks, retention decisions. **Integration tests:** snapshot APIs, metadata extractors, IAM/KMS, replication, scanners, restore/quarantine gates, catalog lineage. **End-to-end drills:** use **synthetic sources** to verify effective identities, restore safety, copy reconciliation, and cleanup.

Never create a public snapshot holding real records just to verify DLP/ACL blocking. Use synthetic fixtures carrying simulated classifications along equivalent workflows, avoiding creating risk via testing itself.

## 35. Case exercise: classifying snapshots for DR and QA

An e-commerce platform uses the following architecture:

~~~text
customer-db (multi-tenant shared database):
  accountRef, tenantRef, email, phone, address
  accountContact: CONFIDENTIAL
  identityDocuments: RESTRICTED

order-db:
  orderRef, customerRef, orderStatus, shippingZone
  order records: INTERNAL / selected fields CONFIDENTIAL

support-service:
  ticketRef, customerRef, message, attachmentRefs
  message was initially labeled INTERNAL
  later review found ID numbers and sensitive free-text content

VM and storage:
  support VM has a local PDF cache, crash dumps and old API keys
  PDFs stored in versioned object storage bucket
  OCR text and thumbnails stored in derived bucket

backup platform:
  weekly full backup F0 of shared customer database
  daily incremental backups I1 through I6
  snapshot S1 of support VM volume
  object-version snapshot O1 of the attachment bucket

copy targets:
  primary vault in region A
  asynchronous DR replication to region B
  separate analytics account
  vendor-managed archive vault
  QA restore environment

key/access:
  backup operator has CREATE, COPY and RESTORE
  KMS grants differ between region A and region B
  a broad service account can read DR vault

changes after initial backup:
  support.message label raised from INTERNAL to RESTRICTED
  one customer contact record was legitimately deleted
  identity document noncurrent version remains in bucket
  CI team requests a snapshot to regression-test ticket search

observed issue:
  F0 tagged INTERNAL because orders are the largest table
  I6 tagged INTERNAL because it contains only status changes
  team assumes F0 + I6 restore point is safe for QA
  S1 marked SYSTEM_IMAGE and excluded from data classification
  DR copy kept the old tag but did not inherit source IAM policy
  OCR derived bucket is broadly readable
  the team wants to keep the QA snapshot indefinitely

proposed quick fix:
  encrypt all snapshots;
  set every tag to INTERNAL;
  grant QA restore access;
  delete snapshots after the project only when storage is full
~~~

**Learner task:** design a snapshot classification approach driven by actual data, purpose, and permissions rather than manual tag edits.

### Practical requirements

1. **Data map:** enumerate customer DB, order DB, support VM, object versions, OCR, F0/I1–I6, DR, archive, vendor, and QA.
2. **Classification manifest:** define source, `includedScope`, snapshot version/capture point, capture-time and current labels, owner/purpose/retention.
3. **Mixed-sensitivity:** explain why F0 cannot be tagged INTERNAL when containing RESTRICTED data.
4. **Backup chain:** distinguish I6's artifact label from the effective label of restore point F0+I1+...+I6.
5. **Under-classification:** handle `support.message` being upgraded after capture.
6. **Unstructured/VM:** assess S1, PDFs, OCR text, thumbnails, API keys, crash dumps, and noncurrent versions.
7. **Cross-region/access:** address label drift and broad IAM/KMS grants in region B.
8. **QA purpose:** decide if tests need raw snapshots; design synthetic/masked options.
9. **Restore safety:** handle legitimately deleted records and stale secrets/permissions post-restore.
10. **Lifecycle:** design retention around purpose, legal holds, recovery dependencies, and copies.
11. **Evidence/verification:** specify tests, metrics, and closure criteria.
12. **Exceptions:** if forensics needs raw S1, establish scope/time/approvals instead of downgrading labels.

## 36. Guided solution for the scenario

### Step 1 – Determine each artifact's scope

F0 mixes multiple categories including RESTRICTED identity documents; floor is RESTRICTED. I6 holds only status updates and may carry a **different artifact-specific label**, yet assembling the F0–I6 restore point still requires covering RESTRICTED data readable in the recovered state or chain artifacts. S1 cannot be auto-labeled `SYSTEM_IMAGE=SAFE` because it holds file caches, crash dumps, and secrets.

Object snapshot O1 must cover **all versions referenced by the manifest**. If a noncurrent version holds an ID document, include it in the protected scope. OCR text and thumbnails are distinct derived copies that never auto-downgrade based on their destination bucket.

### Step 2 – Attach verifiable metadata

Build manifests for F0/I6/S1/O1 capturing `sourceRef`, `includedScopes`, capture time, source schema/label revisions, content coverage, `keyRef`, owner, purpose, tenant scope, `policyRef`, retention, and copies. Store `classificationAtCapture` and `currentHandlingDecision` separately, auditing the `support.message` label change.

### Step 3 – Enforce protection floors and block bypasses

Place under-inspected snapshots in private vaults with restricted restore/export. Never allow backup operators to leverage CREATE permissions into `COPY_TO_ANALYTICS` or `RESTORE_TO_QA`. Reconcile region B IAM/KMS and run **effective access tests**, not merely tag syncing.

### Step 4 – Minimal-data option for QA

If QA needs only to test ticket search, use a **synthetic ticket corpus** or a curated masked subset verified for free text, metadata, linkability, and test utility. Never hand full F0/S1/O1 to QA. If a masked snapshot is still justified, **give the output its own manifest/decision without transferring source snapshots or mapping vaults**.

### Step 5 – Update historical labels and derived sources

`support.message` was upgraded; inventory S1, DB backups containing support text, OCR indexes, and other snapshots via provenance/timeframes. Not every snapshot necessarily holds that field, so **trace by lineage + coverage** before setting scope. Where unverifiable, retain conservative protection and owner review.

### Step 6 – Design the restore gate

When DR genuinely requires restoration, verify snapshot/version, recovery plan, IAM/KMS, and integrity; restore into an isolated zone. Load the current deletion/correction/label ledger from an authoritative source independent of old backups, reapplying deletions/contact restrictions, secrets, tenant isolation, and derived index access before opening traffic.

### Step 7 – Retention and copies

Production DR snapshots stay per recovery/record policies and legal hold scopes rather than raw label names. QA fixtures expire with the test cycle; scan staging and debug dumps carry separate TTLs. Region B, vendor archives, and object versions require a **copy registry, owners, verified label/IAM/retention checks, and disposition evidence**.

### Step 8 – Acceptance evidence

Testing should prove: **F0 floor RESTRICTED**, I6 never lowers restore-point labels, S1 remains inventoried, DR copies lack broad access, the OCR bucket is access-restricted, QA runs on synthetic/masked data, restored deleted contacts stay unserved, every copy has an owner/retention, and UNKNOWN states never convert to APPROVED. Never reuse old versions' scan results to authorize new versions.

## 37. Anti-patterns and common mistakes

| Anti-pattern | Why it is dangerous | Improvement |
| --- | --- | --- |
| Snapshot takes application's overall label | Apps bundle data across diverse sensitivity tiers | Included scopes and composite protection floors |
| Taking the most common label in the DB | One sensitive record shifts whole snapshot policy | Never average/majority-vote protection floors |
| One label ladder for every obligation | Residency/tenant/hold/purpose do not reduce to one tier | Multi-dimensional handling obligations |
| Encrypted snapshot treated as PUBLIC | Key/restore grant holders still read plaintext | Classify by content; encryption is a control |
| Backup operator with CREATE gets RESTORE/EXPORT | Expands blast radius and bypasses review | Separate actions and enforce least privilege |
| Applying label tags means IAM updated | Permissions/KMS do not auto-enforce tags on all platforms | Reconcile effective access |
| Looking only at current DB schema | Old snapshots hold dropped fields | At-capture scopes + current reassessment |
| Source currently lacks PII so downgrade old backups | Historical snapshots may retain pre-deletion data | Snapshot content/lineage/period review |
| Latest incremental is INTERNAL so chain is INTERNAL | Full base may hold RESTRICTED | Separate artifact and restore-point classification |
| Post-restore SQL SELECT proves source reduced | Raw snapshot remains readable via other routes | Create verified scoped derived copies before sharing |
| Auto-downgrade masked dataset copies | Quasi-IDs, free text, and mappings still link | Scan and risk/utility review per recipient/purpose |
| Hashing email/phone equals anonymous | Low entropy and global linkability | Drop unneeded identifiers; scope-aware controls |
| VM system image needs no classification | Holds swap, dumps, logs, credentials | Volume/VM content inventory and protection floor |
| Scanner finds nothing means clean | Unsupported parsers or KMS failures | Record coverage and explicit UNKNOWN states |
| Running DLP on filenames suffices | Hidden/embedded files and metadata still leak | Content + metadata + source context |
| Classifying only current object versions | Noncurrent versions retain old contents | Version-aware manifests/lifecycles |
| DR copy auto-propagates IAM/tags/holds right | Propagation depends on engines/providers | Copy-level verification and reconciliation |
| One tenant reads same-labeled data of another | Labels do not replace tenant isolation | AuthN/ABAC tenant/object ownership |
| One shared KMS key across regions/vendors | Key grants can over-expose reads | Least privilege, key scoping, recipient validation |
| Labeling backups low to save QA costs | Raw production leaks outside trust boundary | Synthetic/approved static masked extracts |
| Restoring, checking checksums, and going live | Resurrects deleted data and stale rights | Isolated restore + current decision ledger |
| Labeling snapshots then keeping forever | Labels do not determine expiry | Purpose/record class/retention triggers + holds |
| Deleting base snapshots solely by `createdAt` | Breaks backup chains or record retention | Dependency/eligibility reviews |
| Deleting primary object means all copies gone | DR/vendor/archives/versions survive | Per-copy lifecycles and evidence |
| Treating policy YAML as enforcement proof | Actual permissions may bypass controls | Test storage/COPY/RESTORE/KMS APIs |
| Scanners keeping raw samples for findings | DLP becomes a second sensitive datastore | ReasonCodes/metadata evidence and strict scoping |
| Granting exceptions by downgrading general labels | Opens access to out-of-exception actors | Action/recipient/time-bound exceptions |

## 38. Self-assessment checklist

- Can I explain how **snapshot classification** differs from backup scheduling, encryption, masking, and retention?
- Do I know what snapshots actually hold: **database tables, indexes, logs, object versions, filesystems, swap, OCR, caches**?
- Can I distinguish **full snapshots, partial extracts, incremental artifacts, and restore points**?
- Do I know why **one RESTRICTED field raises the protection floor of an entire untransformed snapshot**?
- Do I evaluate **tenant, purpose, residency, recipient, legal hold, and record class** dimensions beyond one label?
- Do I avoid using **majority labels, filenames, `encryption=true`, or PII-free current sources** to justify downgrades?
- Do snapshots carry **sourceRef, sourceSchemaVersion, labelVocabularyVersion, capturedAt, includedScope, and owner**?
- Are **classificationAtCapture** and **currentEffectiveHandling** separated?
- When source labels/schemas shift, are **reclassification triggers and copy lineage** able to locate affected snapshots?
- Are new snapshots created **private** before manifest/approval rather than auto-published to consumers?
- Do scanners expose clear **coverage, parsers/versions, errors, and UNKNOWN states**?
- Do I avoid equating **zero PII findings** with proven anonymity?
- Are PDFs/images/free text/archives/VM caches evaluated against real scanner capabilities?
- Are **secret/credential exposures** and scanner read/decrypt rights addressed?
- Do multi-tenant snapshots enforce trusted **tenant binding and separation**?
- Are CREATE, READ, COPY, SHARE, RESTORE, EXPORT, DELETE, and KMS decrypt separated?
- Are effective IAM/ACL/KMS permissions verified on **every copy/region/account**?
- When sending snapshots to vendors, are **recipient contracts, purpose, lineage, permissions, and disposal** set?
- Are synthetic/masked copies **reclassified only after verified transform/risk/utility reviews**, never auto-downgraded?
- Do QA restores enforce **approved purpose, isolation, masking, and TTLs** rather than arbitrary production raw dumps?
- Is there a **restore gate** applying current deletions/corrections/labels/permissions and revoked secrets?
- Since source-deleted records can survive in old snapshots, do I prevent **data resurrection**?
- For incremental chain dependencies, are both **artifact labels and restore-point handling** tracked?
- Are copies across **DR, archives, vendors, tests, offline media, and snapshot versions** inventoried?
- Do retention/disposition rules follow **record classes, purposes, triggers, holds, and recovery dependencies**?
- Are **schema drift, label upgrades, unsupported parsers, cross-tenant access, version mismatches, and KMS grant drift** tested?
- Is distinct evidence kept for **classification, scans, destinations, restores, and disposition**?
- Do metrics monitor **coverage, stale labels, unauthorized copies, effective access, and restore safety**?
- Can I explain why **accurate labeling at capture and reassessment upon use** are prerequisites for lifecycle data control?

**Expected learning outcome:** learners can **design and operate Snapshot classification** grounded in data sources, capture points, and actual scope; inherit and compose sensitivity labels and handling obligations; distinguish backup-chain artifacts from recoverable content; verify scanner coverage and masking limits; protect DB/VM/object-version snapshots across IAM/KMS, copies, regions, and tenants; track reclassification, retention, and deletion; and build **manifests, policies, SQL catalogs, restore gates, and tests/evidence** so every snapshot is stored, shared, restored, or processed **with the right data types, right purpose, right recipients, and right protection level**.
