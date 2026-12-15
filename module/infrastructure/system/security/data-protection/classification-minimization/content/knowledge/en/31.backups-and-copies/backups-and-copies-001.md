# Backup classification

## 1. What is backup classification and why does it matter?

**Backup classification** is the process of **identifying, labeling, and maintaining the protection level for backups, snapshots, restore points, recovery archives, and related data copies**, based on **actual content, source, scope of accessible principals, recovery purpose, and impact if exposed, modified, or unrecoverable**. A backup must be treated as **a data asset with an owner and a lifecycle**, not a harmless byproduct of infrastructure.

For example: a customer database contains email addresses, delivery addresses, order history, and identity document images across different sensitivity categories. A full-database snapshot may retain **all of those categories**, even if on the production system the application only allows an employee to read certain fields. If operations labels the snapshot as "INTERNAL because only SREs use it", that label may be **lower than the sensitivity of the actual data**. When the backup is copied to a DR account or test environment, the wrong label propagates to IAM, KMS, logging, retention, and restore permissions.

The lesson **"Backup classification"** belongs to the **Backups and copies** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module. The module trains designing classification and data minimization policies from inventory and sensitivity labeling to defining purpose of use and sharing scope; learners apply **masking, collection limitation, retention, data deletion, and protection of logs, copies, and test data throughout the entire lifecycle**. Here, backup classification is the bridge between **data inventory, storage security, disaster recovery, access permissions, retention periods, and data deletion**.

**Key principle:** **a backup containing sensitive data remains sensitive data, even when encrypted, compressed, placed offline, or infrequently used**. Classification cannot look solely at the backup filename, environment type, or administering team; it must consider **the recoverable dataset** and **the keys/recovery paths that can render that copy readable**.

### Learning outcomes

After this lesson, learners can:

1. Distinguish **source data labels, backup artifact labels, backup set labels, and recovery requirements (RPO/RTO)**.
2. Build a **backup inventory** with source, tenant, classification, category, copy/restore lineage, owner, and retention rule.
3. Apply the **conservative inherited classification** principle when a snapshot contains data with multiple labels; determine when true separation permits granular labels.
4. Classify **database backups, VM/disk snapshots, object versions, file archives, cache persistence, SaaS exports, log/event retention, and DR copies**.
5. Evaluate the impact of **encryption at rest, envelope encryption, KMS/DEK/KEK, key grants, and key lifetime** on backup protection.
6. Design **IAM and separation of duties** for create, list, read, copy, restore, export, delete, and retention modification of backups.
7. Avoid confusing **RPO/RTO, business criticality, retention, legal hold, immutability, and data sensitivity**.
8. Design **restore into an isolated zone, verifying labels/permissions/purpose/erasure ledger** before returning data to service.
9. Handle **data deletion, legal hold, crypto-erasure, and residual copies** with evidence and clear boundaries.
10. Write policy YAML, pseudocode, and a test matrix for backup classification, drift, and restore.
11. Track metrics on coverage, label propagation, copy inventory, encryption, key dependencies, retention, and restore verification.
12. Explain the difference between **a labeled backup** and **a backup properly controlled throughout its entire lifecycle**.

## 2. Backup classification vs. backup operation

Backup operation answers the questions: **When to back up? What format? What are RPO and RTO? Can it be restored?** Backup classification answers: **What data does the backup contain? How sensitive is it? Who may read/decrypt/restore it? Which regions/zones may it be copied to? How long must it be protected and what is its disposition?**

| Question | Primary management layer | Example |
| --- | --- | --- |
| Which data to back up | Business continuity + data owner | Orders database and evidence document objects |
| Sensitivity label and category | Classification/data governance | CONFIDENTIAL/personal_contact, RESTRICTED/identity_document |
| Where backups live and which copies exist | Storage/catalog/DR | Snapshot in primary region, replica in recovery account |
| How often to create a restore point | RPO and backup schedule | Per business-approved recovery objectives |
| How fast to recover | RTO and restore process | Drill execution, with keys and service dependencies |
| Who can decrypt a copy | KMS/IAM and application/data policy | Recovery principal with properly scoped grant |
| Who may use data after restore | Current authorization and purpose | Authorized service user/case/tenant |
| Until when must the backup be kept | Records/retention/hold | Record class and backup retention schedule |
| How is the backup destroyed | Lifecycle/disposition | Retention expiry, hold review, deleting versions/key dependencies |
| Has the backup been restored properly | DR verification | Isolated restore, integrity, schema, and current controls check |

### 2.1. A CONFIDENTIAL label is not a recovery priority

A backup containing PUBLIC data can be **critically important for availability**, while a rarely used RESTRICTED file may have a different RPO. **Confidentiality classification** and **availability/criticality tier** are two independent dimensions; they should be managed in parallel rather than collapsed into a single "priority" field.

### 2.2. Being encrypted does not make data PUBLIC

Encryption reduces content readability in certain scenarios, but the backup still **contains the source data** and can be decrypted if keys/permissions are held. Do not downgrade a label from RESTRICTED to INTERNAL merely because **server-side encryption=true**, KMS has rotation, or the file is compressed/renamed.

### 2.3. A backup is a storage location, not an exemption zone

Data that should not be collected or retained does not become valid by sitting in a backup. **Purpose limitation, minimization, retention, copy governance, and deletion** rules still apply, even though enforcement on immutable snapshots may differ from a primary database.

## 3. Terminology and backup asset model

To classify accurately, distinguish the following units:

| Concept | Description | Example |
| --- | --- | --- |
| **Source asset** | Data source being backed up | Customer database, evidence document bucket |
| **Recovery point** | Point in time that can be recovered | Snapshot at time T |
| **Backup artifact** | Physical/logical storage unit | Full backup file, incremental segment |
| **Backup set / chain** | Set of interdependent artifacts needed to restore | Full backup + incrementals + logs |
| **Backup copy** | Copy of an artifact or chain | Cross-region or offline copy |
| **Backup manifest** | Metadata of source, scope, timestamp, dependencies | Catalog file and checksums |
| **Source classification** | Label/category of record or dataset | CONFIDENTIAL / personal_contact |
| **Effective backup classification** | Protection label applied to backup artifact/set | RESTRICTED if containing identity_document |
| **Restore target** | Recovery environment | Isolated restore sandbox or production DR |
| **Derived restored copy** | New data created by restore | Restored DB, extracted files, logs |
| **Key dependency** | Key versions needed to read the chain | Wrapped DEK, KEK/KMS grant |
| **Deletion/tombstone ledger** | Deletion/revocation state applied at restore | Safe asset refs and version |
| **Retention/hold** | Preservation mechanism per policy/obligation | Backup retention and scoped preservation |
| **Evidence** | Proof of control verification | Label manifest, config, scan, restore test |

### 3.1. A backup set can comprise multiple artifacts

If a **full backup** contains records across multiple labels and incremental logs contain more sensitive changes, the **restorability of the entire chain** may depend on all parts. Do not look only at the name of the first full backup or a single incremental file to conclude the label of the **entire restore set**.

### 3.2. An artifact can belong to multiple restore points

Chunk deduplication, incremental forever, and shared backup repositories can **share blocks** across recovery points. Deleting a manifest does not prove the physical blocks have been garbage-collected. Classification metadata and deletion must examine the **reachability/dependency graph**, not assume each restore point has an independent file.

### 3.3. Backup metadata also requires control

A manifest can expose **database names, tenants, object keys, emails in filenames, backup locations, key aliases, backup schedules, and application structure**. Do not place full manifests/raw paths in public tables merely because the payload is encrypted.

## 4. Backup classification starts from the data inventory

Without a **reliable data map and classification at the source**, a backup job seeing only volumes/directories can hardly know what data lies inside. Connect **business asset catalog → technical source → backup job → recovery point → copies/restore chain → retention/keys**.

| Inventory attribute | Meaning |
| --- | --- |
| backup_set_safe_ref | Stable identifier, not exposing PII |
| source_asset_refs | Approved dataset, bucket, table, volume, file tree |
| source_owner/steward | Decides purpose/label and approves backup |
| classification_version | Effective label and assessment timestamp |
| category_tags | personal_contact, identity_document, financial_record, authentication_secret... |
| tenant_scope | Single tenant, mixed tenants, or UNKNOWN |
| backup_artifact_refs | Full, incremental, WAL/log, snapshots |
| copy_inventory | Cross-account, cross-region, offsite, archive, restore copies |
| storage_domain/region | Storage location and residency scope |
| key_domain/versions | DEK/KEK/KMS grants, encryption profile |
| access_policy_version | Create/read/restore/export/delete role scope |
| purpose_ref | Backup/DR and other justified obligations |
| backup_retention_rule | Retention/anchor by backup class and obligation |
| source_deletion_ledger_ref | How deletions/corrections are applied after restore |
| hold_ref | Scoped hold if present |
| restore_capability/status | Restore test and verified conditions |
| verification_time | When labels and config were last checked |
| evidence_refs | Reconciliation results, no raw payload |

### 4.1. Do not use folder names as classification evidence

Names such as **prod-backup**, **internal-snapshot**, **encrypted-daily**, or **test-copy** do not prove content or sensitivity level. Require metadata with provenance from the **source catalog and actual scope**; if insufficient, mark **UNKNOWN and protect conservatively**, scheduling reclassification.

### 4.2. The data catalog can be wrong or incomplete

A volume snapshot can contain **application logs, temporary dumps, crash reports, secrets, previously deleted data, and user-uploaded files** absent from the formal classification table. Inventory the volume's paths/buckets/schemas, detect drift via approved metadata/content inspection, and do not treat a populated catalog as absolute truth.

### 4.3. Multiple tenants in a single snapshot

When backed up as a whole, a multi-tenant database produces a **multi-tenant** artifact. A backup principal can see all of them if it has broad decrypt and restore permissions. Mark it **mixed-tenant** and evaluate **blast radius, split restore, data residency, and access grants**, rather than assuming a tenant-scoped application ACL suffices for a volume-level snapshot.

## 5. Source labels and backup labels: inherit, but verify scope

A generally suitable starting rule is: **a backup must be protected at least commensurately with the most sensitive data it contains, within the scope that can be jointly read/restored by a single permission**. This is a **conservative default** that avoids improper downgrading. However, mechanically applying "max label" to every model can be overly simplistic if data is genuinely separated.

### 5.1. Examples of inheritance rules

| Backup content | Source label | Initial protection label |
| --- | --- | --- |
| Public brochure published only | PUBLIC | PUBLIC or another appropriate operational label if internal metadata is present |
| Internal operational config without secrets | INTERNAL | At least INTERNAL |
| Customer contact records | CONFIDENTIAL | At least CONFIDENTIAL |
| Identity document images + contact in the same dump | RESTRICTED + CONFIDENTIAL | RESTRICTED for a dump with shared read permission |
| Authentication secret + unrelated data | RESTRICTED | RESTRICTED; prioritize separating secrets before backup |
| File with unidentified data type | UNKNOWN | Disallow downgrade, apply temporary protection and review |
| Verified redacted/synthetic copy | Per output content | Re-evaluate output; do not downgrade solely because of a "masked" name |

The **PUBLIC/INTERNAL/CONFIDENTIAL/RESTRICTED/UNKNOWN** scale in this lesson is an illustrative taxonomy, **not a universal legal standard**. The organization must define label policy, precedence, and obligations from actual context.

### 5.2. When is a single label not needed for an entire repository?

If a repository holds **genuinely separated backup sets** by encryption/key domains, IAM, restore permissions, metadata, and lifecycle, labels can be managed **per backup set/compartment** instead of applying the highest label to every resource in the account. However, if a principal can **list/read/copy/restore all artifacts**, that boundary may be insufficient; actual permissions and keys must be evaluated before concluding.

### 5.3. Separate encryption alone does not prove separation

If customer A and customer B use different DEKs, but **the same recovery role can decrypt both**, the blast radius is still mixed-tenant. Conversely, if datasets are divided under **independent IAM, KMS, physical/logical isolation, and restore controls**, label granularity can be finer. The decision must be accompanied by **technical evidence and owner approval**.

### 5.4. Backup more sensitive than declared source

A dump may contain **deleted records, historical columns, raw logs, or credentials** that the current source catalog no longer records. Inspection results may require raising the effective backup classification or restricting usage. Do not downgrade an old artifact merely because the source was recently re-evaluated at a lower level if the old artifact still contains old content.

## 6. Multi-dimensional classification: confidentiality, integrity, availability, and compliance

A single confidentiality label is insufficient to express all backup protection attributes. **Multiple independent attributes** can be managed:

| Dimension | Question | Control example |
| --- | --- | --- |
| **Confidentiality** | Does backup exposure disclose PII, records, secrets? | IAM, key domains, encryption, isolation |
| **Integrity** | Could backup tampering restore falsified data or malware? | Checksums, signatures, immutable copies, validation |
| **Availability/recoverability** | What is the impact if unrecoverable? | RPO/RTO, copies, DR drills, key recovery |
| **Privacy/processing purpose** | May the backup be retained/restored for this purpose? | Purpose, minimization, processing restrictions |
| **Data residency/transfer** | Which regions/processors may hold the backup? | Placement policy, approved cloud/account |
| **Retention/disposition** | Until when to retain, which holds apply? | Record rules, backup lifecycle, expiration |
| **Operational resilience** | After ransomware/accidental deletion, is a safe copy intact? | Immutability, isolated copies, separation of duties |
| **Tenant isolation** | How many tenants can a single restore expose? | Split restore, access grants, scoped recovery |
| **Evidence quality** | What has been verified and when? | Inventory reconciliation, restore tests, control scans |

### 6.1. RPO/RTO do not determine PII labels

**RPO (Recovery Point Objective)** is the target acceptable data-loss window upon recovery; **RTO (Recovery Time Objective)** is the target time to bring the service back online. A RESTRICTED backup does not by default require an RPO of "0" or longer retention. Those decisions must be based on **business criticality and obligations**, not sensitivity alone.

### 6.2. Retention periods do not live inside the label

A RESTRICTED copy of verification records may require early deletion once its purpose ends, whereas CONFIDENTIAL financial records may carry a longer retention obligation. **Classification governs protection**, while retention requires an approved **record class, purpose, anchor, applicable law/contract, and hold**.

## 7. Workflow to determine effective backup classification

A practical flow comprises multiple decision and verification points.

~~~mermaid
flowchart TD
    SOURCE[Source data catalog with versioned labels] --> INVENTORY[Resolve backup source sets and tenants]
    JOB[Backup job config and actual includes/excludes] --> INVENTORY
    INVENTORY --> SCOPE[Determine content scope and recovery dependencies]
    SCOPE --> MIX[Evaluate mixed categories and highest readable risk]
    MIX --> CAP[Validate compartment, IAM, encryption/key boundaries]
    CAP --> DECIDE{Classification evidence complete?}
    DECIDE -->|No| UNKNOWN[UNKNOWN: conservative protection and review]
    DECIDE -->|Yes| LABEL[Effective backup classification + category tags]
    LABEL --> MAP[Placement, IAM, keys, retention and restore obligations]
    MAP --> CREATE[(Create protected backup/recovery point)]
    CREATE --> VERIFY[Read back actual encryption, copy, region, content scope]
    VERIFY --> CATALOG[Versioned backup catalog and lineage]
    CATALOG --> DRIFT[Monitor drift: new fields, logs, tenants, copies]
    DRIFT --> SCOPE
~~~

### 7.1. Step 1 — Verify data sources

Pull sources from the **backup service and actual infrastructure**, reconciling against the data catalog. A backup may include **new tables, WAL, hidden files, or object versions** outside the original design. Do not rely solely on the job configuration UI while ignoring the actual recovery chain.

### 7.2. Step 2 — Aggregate classification and categories

Attach the **category set** and effective classification at the artifact/set level. For a snapshot with **RESTRICTED/identity_document and CONFIDENTIAL/personal_contact**, the backup needs protections commensurate with RESTRICTED whenever both can be read under one permission. Keep category tags so policy does not lose specific handling needs—for example, `authentication_secret` requires dedicated handling.

### 7.3. Step 3 — Evaluate isolation capability

Check:
- Are there genuinely **separate datasets/partitions/backup artifacts**?
- Can restoring part A accidentally access part B?
- Are **KMS decrypt grants** separated by team/tenant/key domain?
- Are snapshots/keys/metadata copied through the same cross-account role?
- Can admin/backup operator permissions **bypass any controls**?
- Does the restore path require data owner approval or just a service token?
- Does encryption include **integrity/authentication** in an approved profile?

If evidence is insufficient, apply conservative protection and report **UNKNOWN segmentation**, rather than optimizing for a lower label.

### 7.4. Step 4 — Bind policy to the actual copy

Labels must be bound to the **immutable backup ID, version, source snapshot time, content scope, and key/region reference**. Changing a source label today does not automatically alter the bytes in a recovery point created yesterday.

### 7.5. Step 5 — Monitor drift periodically

When there is a **new table, new data category, new producer, new tenant, cache dump, storage replication, or retention change**, reclassify affected backups and **reconcile old copies**. Do not use "job succeeded" as classification evidence.

## 8. When a backup mixes multiple sensitivity levels

A **mixed-classification backup** occurs when an artifact/set contains data types with different protection requirements.

| Scenario | Design considerations |
| --- | --- |
| Full DB containing PUBLIC and RESTRICTED | Protect at the highest jointly readable level |
| Volume with DB + secrets/config | Treat as RESTRICTED/authentication_secret and minimize secrets on volume |
| Multi-tenant backup | Tenant scope, restore permissions, region, and blast radius |
| Data lake snapshots | Table/column labels, query result cache, derived copies |
| Dev environment backup | Do not downgrade production PII because the environment is named DEV |
| SaaS backup export | Provider/tenant controls, retention, and key domain |
| Incremental chain with new sensitive records | Evaluate chain/restore point, not just the full base |
| Archive containing password-encrypted files | If content is unknown, mark **UNSCANNABLE** and require conservative review |

### 8.1. Why "max label" is useful but not sufficient

"Take the highest label" is a conservative approach for a dump file **whose read permissions cannot be separated**. However, two independent backup sets in the same service may need **different labels and lifecycles**, avoiding retaining RESTRICTED data for long periods solely because of another artifact in the repository. Granularity should be decided with evidence of **separation + access + keys + restore paths**, not merely folder naming structure.

### 8.2. When should backup sets be split?

If a backup mixes **short-lived identity document images** with **financial records requiring long retention**, both could end up retained until the latest date because a snapshot cannot delete a single record. Designing split **storage domains, backup jobs, encryption/key groups, or restore sets** can reduce retention overhang and avoid disposition conflicts. Evaluate trade-offs in **transaction consistency, RPO, restore dependencies, and operational cost**.

### 8.3. Unanalyzable content

Backups encrypted with an unavailable key, unfamiliar compressed archives, or proprietary formats can prevent scanners from reading content. **Not seeing PII ≠ no PII**. Use source catalog, manifest, key/restore provenance, and **UNSCANNABLE/UNKNOWN** status; do not demand a label downgrade just to keep the backup system running.

## 9. Backup architecture inventory: primary, replica, DR, and other copies

A diagram helps clarify access and data-movement boundaries.

~~~mermaid
flowchart TD
    APP[Production apps, DB, object store] --> CAT[Source classification and record policies]
    APP --> BA[Primary backup job]
    CAT --> BA
    BA --> P[(Primary backup vault)]
    P --> X[(Cross-region / cross-account copy)]
    P --> I[(Immutable/isolated recovery copy)]
    P --> W[(Backup metadata and catalog)]
    X --> W
    I --> W
    P --> DR[Isolated restore environment]
    X --> DR
    I --> DR
    DR --> CHECK[Integrity, malware, label, erasure/ACL reconciliation]
    CHECK -->|PASS + authorized| SERVE[Approved restored service]
    CHECK -->|FAIL/UNKNOWN| HOLD[Quarantine/review, no serving]
    SERVE --> COPY[New caches, indexes, logs and downstream copies]
    COPY --> W
    W --> LIFE[Retention, hold, deletion and drift monitoring]
~~~

### 9.1. Count actual physical copies

A single backup job may produce **a full backup, incremental logs, snapshots, cross-region copies, replication, immutable offsite copies, and restore test copies**. Recording only "one backup" in the inventory can omit most of the risk surface.

### 9.2. Not every replica is an independent backup

A **synchronous replica** can mirror accidental deletion or ransomware almost immediately and cannot recover a prior point in time. A backup with **point-in-time recovery/immutability** serves a different objective. Classify both as data copies, but evaluate **recovery capability** separately.

### 9.3. Backups of secondary systems

Search, vector indexes, observability stores, data warehouses, and SaaS integrations may have their own backups. Derived copies are not PUBLIC by default. The catalog must trace **source → derivative → backup of derivative**, rather than managing only primary DB backups.

## 10. Database backups: full, incremental, WAL, and logical dumps

| Type | What it contains | Classification risk |
| --- | --- | --- |
| **Logical dump** | Schema, records, sometimes grants/functions/metadata | Full raw rows, tenant mixing, plain exports |
| **Physical full backup** | Pages/files/metadata at a point in time | Historical/deleted data and file-level scope |
| **Incremental/differential** | Changes since reference point | Dependent chain; label may change with new data |
| **WAL/binlog/CDC segments** | Write/modify/delete info for replay | May contain before/after values, PII/secrets |
| **Read replica snapshot** | Secondary copy at a point in time | Different region, keys, and grants from primary |
| **Data warehouse export** | Analytical dataset | Join outputs, small groups, and cross-tenant exposure |

### 10.1. A deleted record may still exist in older backups

The primary database no longer has the row, yet **backups created before deletion**, physical pages, transaction logs, or incremental chains may still contain it. Classification of older copies must be based on **content at backup time**, not downgraded to match the current source.

### 10.2. WAL/binlog retention is also data storage

Logs for PITR may retain **phone numbers/old values, SQL parameters, or document images depending on the system**, and thus require their own permissions, encryption, copies, and retention. Do not treat WAL as "metadata only", and do not expose transaction logs publicly for debugging.

### 10.3. DB backups carry broader access than application users

A DB dump generally bypasses **row-level business authorization** because it contains every backed-up row. Consequently, **backup restore/grants** must not rely solely on web-app policies; require dedicated recovery roles, access approval, isolation, and masking/minimization when using restored copies for other purposes.

## 11. Object storage, file backups, and object versioning

An object backup may contain **document images, PDFs, DOCX, ZIPs, audio/video, EXIF metadata, thumbnails, OCR, and older object versions**. Classification must cover **body + metadata + version + storage tier + replication**.

### 11.1. Object versions and delete markers

In versioned storage, a DELETE operation may only create a **delete marker** that hides the object from default GETs while **noncurrent versions remain**. Backup classification and deletion inventory must account for **every version within restore scope**, not just the current version.

### 11.2. Metadata can contain PII/secrets

Filenames, object keys, tags, custom metadata, EXIF/GPS, PDF XMP, or embedded documents can disclose sensitive data. Never label an encrypted ZIP as PUBLIC based solely on its filename; likewise, do not dump full object paths into logs and tickets.

### 11.3. Staging and temporary snapshots

Upload quarantine, temporary extraction, archive staging, and re-encryption intermediate files are **copies** that can be backed up inadvertently. Systems should exclude staging from backup when unneeded, or apply commensurate classification/TTL/IAM when required.

### 11.4. Signed URLs and read permissions

A signed URL grants temporary access scoped by object/operation/time, but a **bearer link can be forwarded**, and link TTL expiry does not mean the object is deleted. For RESTRICTED backups, evaluate **authorized proxies, deny public access, KMS grants, download limits, and audit**; avoid full signed URLs in logs.

## 12. VM/disk snapshots, Kubernetes, and runtime environments

A disk/VM snapshot may hold **more data than the application intended**: temp filesystem, swap, logs, crash dumps, SSH keys, environment secrets, databases, app caches, and container volumes. Classification cannot rely on namespace names.

| Snapshot source | Data that may appear | Protection to consider |
| --- | --- | --- |
| VM boot disk | Config, logs, secrets, cached tokens | Image hygiene, keys, access, and retention |
| Data disk | Database, files, WAL, deleted pages | Highest relevant category, key/recovery plan |
| Kubernetes PV | Workload files/DB state | Namespace/tenant identity, storage class, snapshot grants |
| Container layer/image | Config and secrets from bad builds | Keep secrets out of images, scan registry |
| Temporary workspace | Dumps, export files, notebooks | Exclusion or bounded cleanup |
| Memory snapshot | Plaintext, credentials, session data | Highly sensitive; restrict scope/rights |
| CI runner artifact | Test logs, screenshots, coverage, stack traces | Synthetic data and artifact TTL |
| VDI/desktop image | Local cache, profile files, downloads | Device/user data classes, location |

### 12.1. Block-level snapshots do not know data categories

A block snapshot cannot necessarily be parsed by field at creation time. Rely on **source mapping, application inventory, volume labels, and periodic validated restore/inspection** in a secure environment. Do not assign INTERNAL simply because the backup tool lacks content classification.

### 12.2. Encourage data minimization before snapshotting

Do not leave **raw production dumps in /tmp**, crash dumps with secrets, or temporary export files and expect backup classification to solve every risk. **Data minimization at the source** reduces sensitivity and the scope of long-lived copies.

## 13. SaaS backups, external processors, and actual storage locations

Backups may be created by **SaaS providers, CRM, ticketing, email, managed databases, AI services, or backup-as-a-service vendors**, not only by internal SRE teams.

### 13.1. Mandatory questions for providers

- Which **provider/entity and tenant** holds the copy, and are there subprocessors?
- Which **payloads, logs, attachments, model inputs, audits, and search indexes** do they back up?
- In which **region/country** do copies reside, and is there cross-region DR?
- Who has **list/read/restore/export/decrypt** access, including customer support mechanisms?
- How is source data classification **inherited/propagated**?
- What **encryption at rest/in transit**, key custody, and KMS grants exist?
- What are the retention periods for **active, deleted, backup, and support snapshots**?
- When a customer requests deletion/correction, how does the provider handle **backups and restores**?
- Is there **certification/evidence** of the specific tenant configuration, not just general product features?
- Is there a **data return/exit and verified disposition** mechanism upon contract termination?

### 13.2. Approved domain differs from approved tenant

A vendor approved for CRM is not automatically authorized to receive **a snapshot of the entire production system** via a personal workspace. Recipient policy must inspect **tenant/account, feature, purpose, data categories, and retention**, not just hostname.

### 13.3. Do not infer legal rules from label names

A RESTRICTED label does not automatically mandate backup in a specific country unless an applicable verified obligation/contract requires it. Conversely, INTERNAL data may face placement restrictions under contractual clauses. Privacy/Legal/Records determine **residency and transfer conditions** per actual case.

## 14. Encryption at rest: a protection mechanism, not a label replacement

Backup encryption reduces the risk of reading bytes from media or repositories in certain scenarios. However, when a recovery principal holds **restore/decrypt grants**, the data becomes plaintext. **Content confidentiality labels must not be downgraded due to encryption.**

| Protection layer | Primary protection | Does not automatically guarantee |
| --- | --- | --- |
| Storage-side encryption | Object/volume ciphertext per service | Principals with read/decrypt still view data |
| Database TDE | Data files/pages per DB engine | Logical dumps, query results, and API output |
| Backup-client encryption | Before writing to repository | Key storage, plaintext temp, restore role |
| Envelope encryption | DEK for payload, KEK protects DEK | Object/tenant/action authorization |
| TLS/mTLS | Data in transit between trusted endpoints | Payload after reaching recipient |
| AEAD/integrity | Detects ciphertext tampering if used properly | Whether business content is valid |
| Immutable storage | Restricts copy modification/deletion per policy | Does not prevent reading, copying, or misuse |

### 14.1. Both KMS key policy and IAM must be evaluated

A backup may use a dedicated key alias while the same role is permitted to **decrypt every copy and copy cross-account**. Check **principal → key grants → backup set → restore target**, including emergency/admin paths. A column showing `encrypted=true` does not mean least privilege is properly enforced.

### 14.2. Key scope and tenant isolation

Separating DEKs/KEKs by domain can limit incident scope if fully implemented; however, a backup containing **mixed-tenant plaintext** where an operator has access to all keys must still be treated according to aggregate risk. Do not trust alias/path names in place of verifying actual grants.

### 14.3. AEAD and authenticated metadata

If encrypting at the application layer, use an **approved cryptographic profile/library**, managing **nonce uniqueness, authentication tags, AAD/backup identity, and key versions**. Do not roll custom encryption algorithms because backups are large or to save CPU. Backup chain integrity and key recovery must be **restore-tested**, not merely config-checked.

## 15. DEK, KEK, key rotation, rewrap, and restore dependencies

A backup may need to be restored years after the application has rotated keys. To protect secrecy while ensuring recoverability, maintain an inventory of **ciphertext ↔ DEK ↔ wrapped key ↔ KEK version ↔ KMS/backup key store**.

### 15.1. Operations that are not equivalent

| Operation | Primary effect | Must not be assumed |
| --- | --- | --- |
| **Rotate KEK** | Introduces new key version for use | Old ciphertexts automatically use the new key |
| **Rewrap DEK** | Changes KEK protecting DEK without changing plaintext | Backup no longer depends on old keys anywhere |
| **Re-encrypt data** | Produces new ciphertext under new key/config | Old copies automatically disappear |
| **Disable key** | Restricts decrypt operations per provider semantics | Key material has been destroyed |
| **Schedule key deletion** | Schedules key destruction | Already deleted during the waiting period |
| **Destroy key material** | Can render ciphertext unreadable if key is independent and no other copies exist | All plaintext/exports have been deleted |
| **Revoke a role** | Prevents that identity from new decrypts | Previously restored/downloaded data is recalled |

### 15.2. Do not destroy old keys prematurely

If an immutable backup needs an old KEK for valid recovery, destroying the key right after rotation can render the backup **unrecoverable**. Before retirement, review **backup chains, legal holds, retention deadlines, DR drills, alternate key copies, and recoverability requirements**.

### 15.3. Do not keep old keys forever without purpose

Retaining decryption capability indefinitely also creates risk. Key lifecycles must be tied to **end of backup need + holds + verified migration**, with evidence that the key is no longer referenced. Do not use "a backup might need it" as an excuse to retain every key version indefinitely.

## 16. IAM and permission separation for backup operations

A backup containing raw records can bypass row- or field-level read restrictions enforced by the application. Therefore, **separate identities and permissions** are required for different actions, rather than bundling all rights into a "BackupAdmin" role.

| Action | Permissions to review | Risk if overly broad |
| --- | --- | --- |
| Discover/list | View inventory and safe metadata refs | Exposes data map, tenant/secret-related paths |
| Start backup | Run job for approved source | Accidentally back up out-of-purpose datasets |
| Read/download artifact | Access ciphertext or decrypted payload | Bulk exfiltration via full snapshot |
| Copy/cross-region | Create copy in another domain | Residency, unknown processor, and key grants |
| Change label/metadata | Update effective classification | Improper downgrade loosens IAM |
| Restore to sandbox | Decrypt and create production data copy in new environment | Raw PII leaking into dev/test |
| Restore to production | Replace data/recover live system | Resurrection of deleted records and stale ACLs |
| Change retention | Shorten/extend retention period | Evidence deletion or over-retention |
| Apply/release hold | Retain/release preservation | Obligation violation or missed disposition |
| Delete backup | Remove recovery point | Ransomware/insider destroys recoverability |
| Manage keys | Grant decrypt, rotate, retire | Infrastructure admin reads all backups |
| Audit recovery | View metadata/verification | Does not need raw payload to audit |

### 16.1. Four-eyes principle and least privilege

For RESTRICTED or shared multi-tenant backups, consider **separation of duties** among job operators, restore approvers, KMS grantors, and external export approvers. An SRE may need to restore infrastructure without **directly reading ID images/PII**. Any break-glass mechanism must enforce **scope, time limit, justification, audit, and post-use review**.

### 16.2. Restore authority does not equal data reuse authority

A restore executed for a DR drill must be used solely for the **approved recovery test**, not turned into a convenient data source for BI/AI training or debugging. IAM on the restored database may need to **block normal users and external integrations** until policy checks pass.

### 16.3. Do not trust self-asserted tags to grant decrypt permissions

If a restore request can declare `label=INTERNAL` or `recipient=approved`, an attacker can downgrade policy. Classification and recipient must come from an **authoritative versioned registry** and be checked against the **exact backup ID/recovery point**.

## 17. Backup classification drives storage placement and copy policy

Decide **where backups may be placed** based on label/category combined with **purpose, tenant, residency, recovery need, and processor**.

| Attribute | Policy question to answer |
| --- | --- |
| Approved account/project | Who administers it and can provision additional identities? |
| Approved region | Are backups/cross-region copies allowed there? |
| Storage class/tier | Does the archive tier support required retention and restore? |
| Network path | Transferred over private link, TLS/mTLS, or controlled path? |
| Key domain | When copying cross-region, are key grants and integrity preserved/enforced? |
| Shared repository | Are multiple tenants/labels mixed; who can restore everything? |
| Offsite/air-gapped | How is physical/logical isolation verified? |
| Immutable vault | Who can alter locks/retention, including privileged admins? |
| Deletion workflow | Can individual records/versions be deleted? If not, residual schedule? |
| Vendor/subprocessor | Is there authority, purpose, contract, location, and evidence? |
| Monitoring | Are copies, retention, and access/drift detected? |

### 17.1. Cross-region does not automatically achieve compliance

A copy in a second region may improve resilience yet **violate a placement restriction** if unapproved or requiring separate legal handling. Do not promise "backups stay in-country" just because the primary DB is in the right region; verify the **actual backup vault, replicas, offsite copies, logs, key services, and DR restore site**.

### 17.2. Data egress is still sharing

Copying a snapshot to an external account or exporting to a new backup service is a **data transfer**, requiring purpose and recipient approval. **Backup classification** must be propagated alongside the artifact, not after the recipient has already downloaded it.

### 17.3. Do not automatically copy the entire backup set

If only a subset requires DR in another region, examine **minimum scope and selective restore capability**. However, fragmentation must not break **cross-database consistency** or push RTO past requirements; evaluate trade-offs with Product, SRE, and Data Owners.

## 18. Immutability, offline backups, and ransomware

**Immutable/retention-locked backups** can reduce the risk of backups being deleted or modified by ransomware/insiders within supported configuration limits. **Offline/air-gapped copies** can reduce certain network attack paths. These features bolster recoverability, but **do not make backups less sensitive or automatically compliant with data deletion rights**.

### 18.1. Distinguishing protection mechanisms

| Mechanism | Goal | Limitation |
| --- | --- | --- |
| Object lock/immutability | Prevent version modification/deletion during window | Can leave residual copies hard to delete per record |
| Separate backup account | Reduce blast radius from primary compromise | Shared IAM/KMS roles can still bridge permissions |
| Offline/air-gap | Limit continuous network access | Restore requires protecting media/transport and keys |
| Write-once media | Protect integrity over a timeframe | Does not solve oversharing upon recovery |
| MFA/delete approval | Restrict unauthorized backup deletion | Does not lower content sensitivity |
| Malware-safe isolated restore | Validate recovery before releasing to production | Scanners do not detect all malware |
| Deduplicated backup | Reduce storage footprint | Shared blocks and complex reference graphs on deletion |

### 18.2. Immutability and retention can conflict

If an immutable snapshot mixes **short-lived identity data** with **legal records requiring long retention**, keeping the entire snapshot long-term can unnecessarily extend identity data retention. **Design backup segmentation by record class/purpose from the start** and choose lock windows on an approved basis rather than setting one maximum default policy for all backups.

### 18.3. Do not disable immutability solely to handle a deletion request

Altering a lock can undermine safe recoverability during an active attack or violate a hold. Data deletion requires **evaluating obligations, schedules, isolated access, and restore safeguards**, along with owner/risk acceptance for residual copies. Do not treat "the system does not support early deletion" as a reason to keep all copies indefinitely.

### 18.4. Ransomware protection does not replace integrity checks

An immutable backup **may have been created after the source was infected by ransomware or data was tampered with**. Perform malware/integrity validation, recovery point selection, application consistency checks, and **clean-room restore** before serving production.

## 19. Backup retention: rules distinct from labels and source retention

**Backup retention** is the schedule for keeping recovery points/copies for approved recovery purposes and obligations. It may **differ from logical source record retention**, but must be designed so it does not implicitly permit reusing data whose purpose has expired.

### 19.1. Components of a retention rule

1. **Backup class**: full, incremental, PITR logs, archive, offsite vault.
2. **Source record classes** and sensitivity levels at creation time.
3. **Recovery purpose** and corresponding RPO/RTO.
4. **Retention anchor**: creation time, recovery point, business event, or approved decision.
5. **Duration or review condition** per policy/contract, without inventing statutory day counts.
6. **Copy/region applicability**: primary, secondary, immutable, third-party.
7. **Scoped immutability/hold constraints**.
8. **Expiry/disposition action** and handling of manifests/shared chunks.
9. **Restore safeguards** for deleted/corrected/restricted records.
10. **Evidence owner, policy version, and verification method**.

### 19.2. Illustrative example

A source containing customer contact details may require disposition once order delivery completes; system recovery backups maintain separate recovery points per policy. The right approach is not deleting all backups immediately, but **having a valid basis for retention, limiting usage, preventing reuse of old data for new purposes, enforcing deletions/corrections on restore, and disposing of backups on an approved schedule**. Do not declare this a legal exemption on your own; Privacy/Legal/Records determine applicable obligations.

### 19.3. Retention of incremental chains

If a restore point requires **full base + incrementals + logs**, the base cannot be deleted early while still guaranteeing recovery of later points. The lifecycle manager must understand the **dependency graph**; to shorten a chain, create a verified synthetic full/compaction before disposing of older parts.

### 19.4. Deduplication and physical deletion

An expired backup set may remove only its **manifest/reference**, while blocks remain referenced by another set. Do not assert physical purge occurred before storage garbage collection provides evidence; equally, do not delete blocks still needed by valid restore points.

## 20. Legal hold, preservation, and backup scope

There may be an obligation to **preserve certain records or recovery points** for investigations/disputes/records requirements. Holds must have **authority, scope, purpose, review deadline, and dedicated access permissions**.

| Element | Requirement |
| --- | --- |
| Hold reference | Safe ID; do not put raw subject descriptions in tags |
| Authority | Person/unit authorized to apply and release |
| Data scope | Record classes, asset IDs, tenants, versions, and timeframe |
| Preservation target | Which backup artifact/set/chain actually contains the scope |
| Read restrictions | A hold does not grant permission to use or export data for new purposes |
| Key dependencies | Which key versions must be retained to read valid evidence |
| Expiry/review | Review date, release criteria, and post-release action |
| Evidence | Who modified the hold, when, and verified scope |
| Over-preservation | Which data subset is retained broader than scope, and how to minimize |

### 20.1. Backup granularity affects ability to hold strictly within scope

If only a **full-tenant snapshot** exists, preserving one record can pull in much unrelated data. Document the **technical limitation, protection controls, review date, and remediation plan** rather than treating the entire tenant as having an indefinite retention basis.

### 20.2. Releasing a hold does not restore data to active use

A record that was soft-deleted prior to a hold will **not automatically return to ACTIVE** when the hold is released. Evaluate current retention/deletion state and execute deferred disposition within appropriate scope.

### 20.3. Preservation is not permission for AI training

Copies preserved for investigative obligations may not by default be mined for analytics or AI. The purpose of **recovery/preservation** differs from **reuse/secondary processing**; recipients and permissions must be approved separately.

## 21. Data deletion and backup classification: deleting source does not delete old snapshots

A record deleted in production may still remain in earlier recovery points, PITR logs, SaaS backups, or exports. **Backup classification must preserve the sensitivity of historical copies** until they are actually disposed of or undergo verified transformation.

### 21.1. Distinguishing states

| State | What has happened | What remains uncertain |
| --- | --- | --- |
| SOURCE_SOFT_DELETED | Primary stopped normal use per policy | Whether payload is hard-purged |
| SOURCE_PURGED | Source deleted per its mechanism | Whether backups still contain data |
| BACKUP_CONTAINS_HISTORICAL_COPY | Pre-deletion recovery point still has raw record | Whether restore/use is permitted |
| BACKUP_PROTECTED_PENDING_EXPIRY | Backup retained per policy, permissions restricted | Whether physical deletion occurred |
| BACKUP_EXPIRED | Backup reached disposition due date | Whether locks/blocks/versions remain |
| BACKUP_DISPOSITION_PENDING | Removing references/objects/key dependencies | Whether outcome is verified |
| BACKUP_DISPOSED_VERIFIED | Disposition confirmed within defined scope | Whether copies outside scope remain |
| RESIDUAL_COPY_DECLARED | Copy remains due to hold/immutable/provider/unknown | Whether deleted everywhere |

### 21.2. Deletion ledger before restore

When restoring a snapshot from before a deletion timestamp, **do not serve the restored DB immediately**. Reconcile against the **current deletion, correction, classification, consent/purpose restrictions, and ACLs**, and process data requiring restriction/deletion before connecting applications. If the deletion ledger cannot be verified, the recovery environment must remain **quarantined** or operate only in an approved restricted mode.

### 21.3. Backups may persist but must not be reused

A backup legitimately retained temporarily for recovery does not authorize **returning deleted records to production use**, exporting to BI, using as a test dataset, or training AI. Distinguish **existence of a protected backup** from **permission to process restored records**.

### 21.4. Do not fake deletion across all copies by revoking a token

Canceling a signed URL, revoking IAM, or disabling a key may block certain read paths while physical artifacts remain. Report specific states—**access revoked, copy retained, key disabled/deletion pending**—instead of writing "all bytes removed".

## 22. Crypto-erasure and limits of backup deletion via key destruction

**Cryptographic erasure** can render ciphertext undecryptable if **all essential key material** is destroyed under a model with suitable granularity and no out-of-scope plaintext copies exist. It is not a universal "delete all backups" button.

### 22.1. Preconditions before considering

- Does the backup chain have a **separate DEK/KEK** for the record/dataset requiring disposition?
- Are **old key versions, wrapped DEK copies, imported key material, or key backups** still usable?
- Does **other valid data** depend on the same key?
- Are there **plaintext exports, logs, restored DBs, or external copies**?
- How does the KMS provider define **disable, schedule deletion, and actual destruction**?
- Is the backup under **hold, immutable retention, or required recovery obligation**?
- Is there evidence for **key scope, destroyed state, and ciphertext inventory**?
- Is there approval from Data Owner/Security/Records for irreversible destruction?

### 22.2. Counterexample on key granularity

A shared DEK protects backups of 40,000 accounts. User A requests erasure; destroying the DEK makes **all 40,000 accounts unrecoverable**, while a raw export of A sent to a partner still exists. That is **not properly scoped deletion**.

### 22.3. Rotation, rewrap, and re-encryption differ from erasure

- **Rotation** introduces a new key version for use; it does not make old backups unreadable.
- **Rewrap** changes the wrapping key for a DEK; it does not delete raw copies.
- **Re-encryption** creates new ciphertext, while old ciphertext still requires disposition.
- **Key destruction** supports erasure only when dependencies and copies have been verified.

Do not delete old keys simply because "we rotated" if DR restore still needs them; equally, do not retain old keys indefinitely once all dependent data's purpose has ended.

## 23. Restore: turning sensitive backups back into live data

**Restore** does not merely read a backup; it **creates a new data copy** that can be queried, indexed, cached, exported, and further shared. A properly classified and encrypted backup can become risky if restored into an environment with **broad permissions, raw logging, or an unapplied erasure ledger**.

### 23.1. Safe restore workflow

~~~mermaid
flowchart TD
    REQUEST[Restore request + approved purpose] --> AUTH[Authorize actor, backup set and target]
    AUTH --> LABEL[Resolve backup classification and actual categories]
    LABEL --> DOMAIN[Select isolated restore domain & key access]
    DOMAIN --> VERIFY[Verify chain, integrity and key dependencies]
    VERIFY --> INSPECT[Scan/check consistency and file safety]
    INSPECT --> LEDGER[Apply current deletion, correction, label and access ledger]
    LEDGER --> MIN[Suppress unneeded fields and new copies]
    MIN --> CHECK{Evidence and policy pass?}
    CHECK -->|No or unknown| QUARANTINE[Quarantine/review, no serving]
    CHECK -->|Yes| RELEASE[Controlled cutover or approved test access]
    RELEASE --> REGISTER[Register new DB, cache, index, logs, backup copies]
    REGISTER --> RETAIN[Retention and cleanup of restore environment]
~~~

### 23.2. Different recovery scenarios

| Restore purpose | What may be permitted | What must not be assumed |
| --- | --- | --- |
| Production DR | Recover approved service under current policy | ACLs/consent/deletions in old snapshot remain valid |
| Integrity drill | Verify chain/records in isolated environment | Raw data permitted for development |
| Point-in-time investigation | Only evidence scope with authority | Everyone may view entire snapshot |
| Data migration | Move schema/service with valid purpose | Exports created outside retention allowed |
| Test/staging debugging | Prefer synthetic/sanitized data | Production backup freely restorable |
| Selective record recovery | Recover asset per approved request | Erased or out-of-purpose records may be restored |

### 23.3. Current policy overrides snapshot permissions

A snapshot may hold old user roles, API tokens, labels, and object permissions. Before serving, **reconcile current identity/tenant/record authorization**, revoke old credentials if needed, and do not serve data based on grants inside the snapshot. For restores into another region, evaluate **residency and recipients**.

### 23.4. Backup metadata does not prove restore success

A backup job reporting SUCCESS may still **lack incremental logs, miss old keys, have corrupt files, lack restore target permissions, or fail application consistency**. Perform actual restore tests within approved scope and verify minimum business use cases.

## 24. Testing recovery, RPO/RTO, and security together

### 24.1. Do not test only reading a single file

A restore drill should check:

1. **Manifest and chain completeness**: base, increments, logs, object versions.
2. **Key access**: correct KMS domain, wrapped DEKs, and old versions.
3. **Integrity**: checksums/authentication tags, schema, and expected row counts.
4. **Application consistency**: transaction states, relations, business event offsets.
5. **Source classification**: labels/categories/versions remain properly protected post-restore.
6. **Authorization**: current principals, tenant/record scope, and field projection.
7. **Erasure/correction**: deleted records do not resurrect, corrected values are applied.
8. **Secrets**: tokens in old backups do not become active credentials.
9. **Malware/ransomware safety**: isolated validation prior to cutover.
10. **Location/recipient**: restored data resides in approved region/project/processor.
11. **Logs/APM**: restore tooling does not dump raw PII/secrets into traces.
12. **Temporary copies**: drill instances, extracted files, and screenshots are cleaned up on time.
13. **RPO/RTO observed**: measured in practice, not just read from SLA docs.
14. **Evidence**: pass/fail/unknown, blockers, and owners.

### 24.2. Recovery failure is also a security risk

A backup locked down so tightly that **no one can decrypt it during a disaster** destroys organizational recoverability. Balance **least privilege and key continuity** via tested break-glass/recovery flows rather than loosening permanent IAM for convenience.

### 24.3. Meeting RTO while failing privacy is still a failure

If a restore finishes quickly yet brings back **deleted PII or revoked access**, the DR outcome cannot be called a full PASS. Report **recovery functional outcome**, **security/privacy conformity**, and **residual exceptions** separately.

## 25. Drift and label changes after backup creation

Data sources can change **classification, schema, retention, owner, region, and purpose** over time. An already-created backup artifact does not automatically update its bytes or policy.

### 25.1. Situations requiring re-evaluation

| Change | Impact on backup |
| --- | --- |
| New column containing PII | New incremental/full backups have different categories |
| ID document image appears in INTERNAL bucket | Raise effective backup label or split domain |
| Dataset downgraded after redaction | Old backups with raw data must stay protected per old content |
| New tenant added to shared DB | Snapshot becomes multi-tenant; blast radius increases |
| KMS grants broadened | Earlier segmentation may no longer hold |
| New cross-region replica | Residency/processor/retention changes |
| Source retention rule changed | Old backup copies require disposition review |
| Erasure request processed | Restore must apply ledger; historical backup copy still assessed |
| Snapshots enabled for logs/AI | Creates copies in new sensitive data categories |
| Object versioning/dedup changed | Copy graph and deletion semantics change |
| SaaS vendor changes backup config | Retention and location require fresh evidence |
| OS/container backup adds secrets | Backup classification and secret governance must update |

### 25.2. Versioned label propagation

Backup labels should record **source classification version, assessed_at, artifact version, and reason**. A recent source label change is insufficient to mark all old backups as compliant. A **reclassification job** must reconcile content scope and historical state.

### 25.3. Do not automatically downgrade old backups

If the production database removes national ID numbers, a backup from six months ago may **still contain national ID numbers**. Do not downgrade old backups to match the new label unless **verified transformation/re-encryption/segregation** occurred or the artifact has been disposed of.

### 25.4. Detect drift using multiple sources

Use **catalog metadata, infrastructure inventory, backup manifests, IAM/KMS policy observations, authorized file/content samples, and restore tests**. A scanner showing "no PII" does not prove a file has no PII due to parser/OCR/encryption limits; record confidence/coverage.

## 26. Content inspection, sampled verification, and privacy

Backup classification can combine **source metadata** with **authorized-scope content inspection** to detect mislabeling, hidden secrets, and mixed-content archives. However, scanners can create **temporary plaintext copies, indexes, OCR, and logs**, introducing new risks.

### 26.1. Scanner design rules

- Prefer **manifest/source-catalog evidence** when confidence is sufficient; use scanning to supplement and catch outliers.
- When content scanning is needed, use an **isolated authorized environment**, not restoring onto a dev laptop.
- Bound **CPU/memory/time, archive depth, file count, decompressed size**, and parser attack surface.
- For encrypted backups without decrypt permission, do not bypass IAM just to hit scan KPIs; use authorized review.
- Do not store **raw matched text, plaintext secrets, or full filenames containing PII** in default findings.
- Mark **UNSCANNABLE/LOW_CONFIDENCE** separately from PASS.
- Use **synthetic data** to test detectors; do not send raw production backups to unapproved SaaS "AI classifiers".
- OCR/text extraction outputs need their own **lifecycle and deletion controls**.
- Protect fingerprints/indexes since they can still allow linkage to records/individuals.
- Never conclude "backup is clean" based solely on zero regex matches.

### 26.2. False positives and false negatives

A digit sequence matching an ID pattern is not necessarily a real ID; an image containing an ID document with poor OCR may go unflagged by detectors. For high-risk classification, combine **provenance, category registry, known source schema, scanner confidence, and scoped human review**.

### 26.3. Does a reviewer need to view the raw backup?

In many cases a reviewer only needs **data category names, backup set ID, policy conflicts, size/regions/key grants, and confidence**; raw access must be granted per case rather than providing a full production restore just to "approve a label".

## 27. Test/staging and development copies

A risky habit is restoring **production backups into staging/dev** for debugging convenience. Backup classification must follow source and content, **never automatically lowering sensitivity when changing environments**.

### 27.1. Order of preference for test data

1. **Synthetic fixtures** matching schema and edge cases.
2. **Generated pseudonymous data** with linkage and purpose assessment.
3. **Approved de-identified/sanitized dataset** whose actual output is verified.
4. **Production backup exception** only when genuinely required and backed by owner, duration, equivalent controls, minimization, and cleanup.

### 27.2. Temporary restore environments still require inventory

Creating a restored database, temp objects, query result caches, search indexes, notebooks, and bug screenshots produces **new copies**. Register owner/purpose, label, IAM, region, retention, and disposition; cleanup that runs only `DELETE` on the database while leaving videos/logs behind still retains raw data.

### 27.3. Redaction does not automatically equal anonymization

Masking emails with asterisks, hashing phone numbers, or replacing names with tokens can still permit re-identification when joined across sources. **Evaluate actual output, metadata, hidden content, and linkability** before admitting a sanitized snapshot into a lower-labeled environment.

## 28. Policy-as-code for backup classification

The YAML below is an **illustrative internal policy registry template**, not syntax directly loadable into a specific cloud/backup product. Values like approved/reviewed are **placeholder references**; real owners and formal approvals are required before production.

~~~yaml
policy_id: classification-backup-coverage-v3
service: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
chapter: Backups and copies
topic: Backup classification
policy_version: 3
state: APPROVED_POLICY
owner: security-data-governance

sources_of_truth:
  source_catalog: trusted-effective-labels-and-categories
  asset_owner: approved-data-owner-registry
  backup_inventory: verified-backup-job-and-artifact-registry
  purpose: approved-recovery-purpose-registry
  retention: reviewed-record-and-backup-retention-registry
  legal_hold: authorized-scoped-hold-registry
  recipient: approved-processor-tenant-and-region-registry

classification:
  labels:
    - PUBLIC
    - INTERNAL
    - CONFIDENTIAL
    - RESTRICTED
    - UNKNOWN
  unlabeled_source: UNKNOWN_RESTRICTIVE_REVIEW
  unreadable_content: UNKNOWN_UNSCANNABLE
  mixed_unsegmented_backup: PROTECT_AT_HIGHEST_EFFECTIVE_SENSITIVITY
  protected_segments_may_be_classified_individually:
    require:
      - independent_access_enforcement
      - scoped_kms_decrypt_grants
      - isolated_restore_paths
      - demonstrated_content_boundaries
      - classification_evidence_per_segment
  client_claimed_label: IGNORE
  category_specific_controls:
    authentication_secret:
      require_secret_manager_or_approved_vault_workflow: true
      prohibited_in_raw_logs_and_test_copies: true
    identity_document:
      restrict_original_restore: true
      derived_ocr_thumbnails_in_scope: true

backup_artifact:
  manifest_required:
    - safe_backup_set_ref
    - immutable_recovery_point_ref
    - source_asset_refs
    - source_label_versions
    - effective_classification
    - category_tags
    - tenant_scope
    - approved_recovery_purpose
    - approved_storage_domain_and_region
    - actual_key_domain_and_versions
    - backup_chain_dependencies
    - retention_rule_ref
    - hold_refs
    - copy_destinations
    - verification_timestamp
  no_raw_pii_in_manifest: true

controls:
  create:
    require:
      - verified_source_scope
      - approved_necessity_and_purpose
      - authorized_backup_principal
      - storage_and_key_policy
      - bounded_copy_inventory
  copy:
    require:
      - destination_account_tenant_region_approval
      - effective_label_and_category_propagation
      - key_and_grant_review
      - recipient_retention_disposition
  restore:
    require:
      - separate_authorization_for_restore
      - isolated_recovery_environment
      - verified_chain_and_key_dependencies
      - integrity_and_application_consistency
      - current_deletion_correction_label_acl_reconciliation
      - no_unapproved_secondary_processing
      - register_new_restored_copies
  delete:
    require:
      - authoritative_retention_and_anchor
      - scoped_hold_check
      - backup_chain_dependency_check
      - version_and_immutability_semantics
      - deletion_or_residual_copy_evidence

defaults:
  unverified_classification: PROTECT_CONSERVATIVELY_AND_REVIEW
  unknown_recipient_or_region: BLOCK_NEW_COPY
  missing_kms_evidence: NO_UNAPPROVED_RESTORE
  missing_deletion_ledger_on_restore: QUARANTINE
  scanner_failed: DO_NOT_MARK_CLEAN
  provider_ack_only: PENDING_NOT_VERIFIED
  immutable_backup_expiry_blocked: DECLARE_RESIDUAL_AND_ESCALATE

lifecycle:
  purpose_limited_use: true
  legal_hold_scoped: true
  backup_retention_rule_separate_from_label: true
  backup_chain_dependency_graph: true
  key_retirement_requires_restore_dependency_review: true
  restore_reapplies_current_erasure_and_acl: true
  expired_orphan_restore_copy_cleanup: true

audit:
  allowed:
    - safe_backup_set_and_asset_refs
    - effective_label_and_category_tags
    - policy_and_label_versions
    - actual_key_and_region_refs
    - decision_reason_code
    - restore_drill_result
    - copy_and_deletion_evidence_refs
  prohibited:
    - raw_backup_payload
    - plaintext_dek
    - raw_authentication_secret
    - full_unredacted_document
    - full_presigned_url

review_triggers:
  - new_data_category_or_field
  - new_tenant_or_backup_job
  - changed_source_label_or_purpose
  - changed_copies_regions_processors
  - changed_kms_grants_or_key_versions
  - new_snapshot_type_or_dedup_chain
  - retention_hold_or_erasure_change
  - restore_drill_or_security_incident
~~~

### 28.1. YAML is policy intent, not attestation

The rule `mixed_unsegmented_backup: PROTECT_AT_HIGHEST_EFFECTIVE_SENSITIVITY` must be translated into **IAM, KMS, actual encryption, storage placement, network controls, retention, and restore approval**. Do not treat a `protected=true` flag as proof across every object version.

### 28.2. POLICY_APPROVED differs from CONTROLS_APPLIED

Record distinct states: **CLASSIFICATION_ASSESSED, BACKUP_SET_CREATED, COPY_RECONCILED, KEYS_VERIFIED, RESTORE_TESTED, RETENTION_APPLIED, DELETION_VERIFIED**. An approved policy YAML does not guarantee every historical backup complies.

### 28.3. Exception rules must be narrow

Legacy backup exceptions require **backup IDs/region/tenant scope, owner, reason, approver, expiry/review, and compensating controls**. Do not let an exception waive mandatory obligations or bleed into all new backups.

## 29. Pseudocode: computing effective labels and controlling backup creation

The Python-like snippet below is **learning pseudocode**, not connected to a real system. It highlights **fetching authoritative source data, aggregating actual scope, handling UNKNOWN/mixed sources, and checking the destination before creating a copy**.

~~~python
# Example taxonomy approved by the organization:
LABEL_RANK = {
    "PUBLIC": 0,
    "INTERNAL": 1,
    "CONFIDENTIAL": 2,
    "RESTRICTED": 3,
}


def classify_backup_set(job_ref, services):
    job = services.backup_jobs.actual_config(job_ref)
    if job is None or not job.enabled:
        return {"decision": "DENY", "reason": "unknown_job"}

    # Do not rely on folder names or labels self-asserted by the client request.
    sources = services.discovery.actual_included_sources(job)
    if not sources or not services.discovery.scope_is_complete(sources, job):
        return {"decision": "REVIEW", "reason": "incomplete_source_scope"}

    labels = []
    categories = set()
    tenants = set()
    lineage = []

    for source in sources:
        asset = services.catalog.resolve_verified_asset(source)
        if asset is None:
            return {"decision": "REVIEW", "reason": "uncatalogued_source"}

        label = services.classification.effective_at(
            asset.safe_ref, job.recovery_point_time
        )
        if label is None or label.name not in LABEL_RANK:
            return {"decision": "REVIEW", "reason": "unknown_label"}

        labels.append(label.name)
        categories.update(asset.category_tags)
        tenants.update(asset.tenant_scope_refs)
        lineage.append(asset.safe_ref)

    # Conservative default when the entire set can be read under the same permissions.
    highest = max(labels, key=lambda name: LABEL_RANK[name])

    if services.segmentation.verified_independent_compartments(job):
        # Special case: classify each compartment individually.
        return services.segmentation.classify_each_compartment(
            job, sources, categories, tenants
        )

    return {
        "decision": "CLASSIFIED",
        "effective_label": highest,
        "category_tags": sorted(categories),
        "tenant_scope_count": len(tenants),
        "source_refs": lineage,
        "segmentation": "MIXED_OR_UNSEGMENTED",
        "assessment_policy_version": services.policies.active_version(),
    }


def authorize_backup_creation(job_ref, target_ref, services):
    assessment = classify_backup_set(job_ref, services)
    if assessment["decision"] != "CLASSIFIED":
        return {"decision": "REVIEW_REQUIRED", "safe_reason": assessment["reason"]}

    destination = services.recipients.verified_storage_target(target_ref)
    if destination is None:
        return {"decision": "DENY", "safe_reason": "unknown_destination"}

    if not services.backup_policy.permits(
        target=destination,
        label=assessment["effective_label"],
        categories=assessment["category_tags"],
        source_refs=assessment["source_refs"],
        purpose="approved_recovery",
    ):
        return {"decision": "DENY", "safe_reason": "policy_scope"}

    if not services.key_policy.actual_grants_verified(destination):
        return {"decision": "REVIEW_REQUIRED", "safe_reason": "key_evidence"}

    return {
        "decision": "ALLOW_CREATE_BACKUP",
        "assessment": assessment,
        "target_safe_ref": destination.safe_ref,
        "required_evidence": ["manifest", "key_versions", "actual_copies"],
    }
~~~

### 29.1. Why not compute the label from the percentage of RESTRICTED records?

If 99.9% of records are PUBLIC but 0.1% contain authentication secrets, a restore principal can read **everything** and expose the secrets. A backup cannot be treated as PUBLIC via an average ratio. If data is **genuinely separated** with distinct read boundaries, evaluate per compartment with evidence.

### 29.2. UNKNOWN is not a low label

The pseudocode returns REVIEW when sources lack sufficiently trusted labels/categorization; in real operations, **creating a copy into conservative quarantine** may be permitted to avoid losing recoverability if policy approves that path. Do not silently drop the job as an unowned technical error, and do not equate unknown with PUBLIC.

### 29.3. Do not trust a scan result alone

Even when a scanner reports "clean", consider **source content scope, hidden data, old versions, labels, and parser limitations**. Permission restrictions and key grants must bind to the **exact backup artifact/recovery point**, rather than relying on a generic job flag from last year.

## 30. Pseudocode: controlling restore using backup classification

The next pseudocode illustrates **separate authorization for restore**, isolated-zone preconditions, and reconciliation of **current deletion/correction/ACLs** before opening serving.

~~~python
def request_classified_restore(actor, backup_ref, target_ref, reason, services):
    identity = services.identity.require_authenticated(actor)
    backup = services.backup_catalog.load_verified_artifact(backup_ref)
    target = services.targets.load_approved_restore_environment(target_ref)

    if backup is None or target is None:
        return {"decision": "DENY", "reason": "resource_unavailable"}

    if not services.authorization.can_restore(
        identity, backup, target, reason
    ):
        return {"decision": "DENY", "reason": "no_restore_authority"}

    label = services.classification.effective_for_backup_version(
        backup.safe_ref, backup.version
    )
    if label is None or not services.targets.meets_label_policy(target, label):
        return {"decision": "REVIEW", "reason": "classification_or_target"}

    if not services.recipient_policy.approved_restore_purpose(
        backup, target, reason
    ):
        return {"decision": "DENY", "reason": "purpose_or_location"}

    if not services.keys.dependencies_and_grants_verified(backup, target):
        return {"decision": "REVIEW", "reason": "key_dependency"}

    # Restore first into an isolated environment; do not open production traffic.
    run = services.restore.create_isolated_run(
        backup_ref=backup.safe_ref,
        backup_version=backup.version,
        target_ref=target.safe_ref,
        actor_ref=identity.safe_ref,
        classification=label,
        no_external_serving=True,
    )
    services.audit.metadata_only("restore_approved_for_isolation", run.safe_ref)
    return {"decision": "ISOLATED_RESTORE_ONLY", "run_ref": run.safe_ref}


def release_restored_data(run_ref, services):
    run = services.restore.current_run(run_ref)
    if run is None or not services.restore.completed_with_integrity(run):
        return {"decision": "QUARANTINE", "reason": "restore_incomplete"}

    if not services.security.validate_clean_restore(run):
        return {"decision": "QUARANTINE", "reason": "safety_validation"}

    # Erasure/correction/permission state must be current, not the old snapshot ledger.
    ledger = services.lifecycle.current_authoritative_ledger(run.source_scope)
    if ledger is None or not services.lifecycle.reconcile_restored_copy(run, ledger):
        return {"decision": "QUARANTINE", "reason": "erasure_or_acl_unknown"}

    if not services.authorization.current_target_policy_passes(run):
        return {"decision": "QUARANTINE", "reason": "new_copy_not_authorized"}

    services.catalog.register_new_derived_restore_copies(run)
    services.restore.release_only_authorized_target(run.safe_ref)
    services.audit.metadata_only("restore_released", run.safe_ref)
    return {"decision": "RELEASED_IN_APPROVED_SCOPE"}
~~~

### 30.1. What else is needed in production implementation?

- **TOCTOU/races:** classification, holds, deletions, principal rights, and target posture can change between approval and release; use version binding and revalidation right before opening traffic.
- **Distributed consistency:** restored data can populate multiple DBs/indexes/caches; a single SQL transaction cannot span all external resources.
- **Data quality:** a backup with a valid integrity hash can still hold flawed business records or previously written ransomware.
- **Sensitive logs:** restore commands, SQL errors, object URLs, debug dumps, and alert samples can create raw copies themselves.
- **Access environment:** a non-public sandbox does not guarantee sufficient host-level isolation, approved region, or narrow key grants.
- **Cleanup:** remove temporary restore resources, temp files, query caches, malware scan products, and test screenshots after drills.
- **Holds/retention:** do not delete valid preservations or destroy keys that render still-required backups unrecoverable.

## 31. Sample manifest and evidence

A backup manifest should contain **enough information to enforce controls without stuffing raw PII/secrets**. The JSON example below only illustrates **structured metadata**, not real provider output.

~~~json
{
  "backup_set_ref": "bk-set-72",
  "recovery_point_ref": "rp-204",
  "backup_type": "incremental-chain",
  "source_refs": ["customer-db-safe-ref", "evidence-objects-safe-ref"],
  "content_scope_version": "scope-v8",
  "classification": {
    "effective_label": "RESTRICTED",
    "source_label_versions": ["catalog-v12", "catalog-v19"],
    "categories": ["personal_contact", "identity_document"],
    "tenant_scope": "mixed-tenant",
    "segmentation_verified": false,
    "confidence": "source-catalog-and-restore-review"
  },
  "security": {
    "encrypted_at_rest_verified": true,
    "key_domain_ref": "restricted-recovery-key-domain",
    "key_version_inventory_ref": "keydep-72",
    "read_permission_ref": "approved-backup-read-policy"
  },
  "copy_scope": {
    "primary_location_ref": "approved-primary-recovery-vault",
    "secondary_location_ref": "approved-secondary-vault",
    "unverified_locations": 0
  },
  "lifecycle": {
    "purpose_ref": "approved-business-continuity",
    "retention_rule_ref": "reviewed-recovery-retention",
    "legal_hold_status": "none-verified-at-assessment",
    "source_deletion_ledger_ref": "lifecycle-ledger-current"
  },
  "verification": {
    "assessment_ref": "backup-assessment-204",
    "restore_test_result": "PASSED_WITH_CURRENT_POLICY_RECONCILIATION",
    "copy_inventory_result": "PASS",
    "evidence_freshness": "CURRENT_AT_REVIEW_TIME"
  }
}
~~~

### 31.1. Do not record timestamps/locations without evidence

In production, fields like **restore_test_result, unverified_locations, and encrypted_at_rest_verified** must come from **actual checks of the exact backup version and timestamp**. Do not fabricate PASS status from provider defaults or by copying results from another backup set.

### 31.2. Manifests can be sensitive

Even without phone numbers, JSON metadata reveals **the presence of identity_document data, infrastructure topology, key dependencies, and recovery vaults**. Manifests require appropriate **IAM, audit, and retention**; do not publish them to all staff.

### 31.3. Evidence should distinguish verification layers

**POLICY_CONFIGURED, ACTUAL_CONFIGURATION_VERIFIED, CONTENT_SCOPE_VERIFIED, RESTORE_TESTED, DELETION_RECONCILED, and RECIPIENT_CONFIRMED** are distinct forms of evidence. Successful encryption does not prove a restore passes; a passing restore does not prove historical erasure was reconciled.

## 32. Threat model: why wrong backup classification causes harm

| Threat / mismatch | Scenario | Control |
| --- | --- | --- |
| **Underclassification** | Snapshot contains IDs but is labeled INTERNAL | Source+content category propagation, conservative handling |
| **Mixed-tenant exfiltration** | One role decrypts backups of all tenants | IAM/key segmentation, isolated restore, tenant approval |
| **Backup poisoning** | Restoring a tampered snapshot | Integrity/authentication and chain verification |
| **Restore resurrection** | Reviving disposed records | Current deletion/correction ledger |
| **Stale ACL** | Old roles from snapshot are restored | Current identity/authorization reapplication |
| **Test-data leak** | Production backup restored to staging | Synthetic default, special approval/cleanup |
| **Hidden derived copies** | Search/vector/log backups omitted from inventory | Source-to-copy lineage and discovery |
| **Misleading delete proof** | Expired manifest still has dedup shared blocks | Dependency/GC verification |
| **Unknown encrypted archive** | Scanner cannot read it and marks PASS | UNSCANNABLE/REVIEW |
| **Legal hold scope inflation** | One case holds an entire multi-tenant snapshot too long | Scoped preservation, segmentation/expiry plan |
| **Backup chain gap** | Incremental missing base or old logs | Restore test and dependency validation |
| **Credential reuse** | Token in snapshot is restored while still active | Revoke/rotate plus restore secret validation |
| **Wrong label on copied artifact** | Cross-region copy loses label metadata | Copy reclassification/evidence |
| **Observability duplications** | Scanner logs full matched PII | Metadata-only audit and temp cleanup |
| **Improper backup minimization** | Snapshot includes unneeded debug dumps | Source exclusions/data contract review |

### 32.1. Prioritize by real risk

Do not score every gap equally. A full-tenant RESTRICTED backup readable by an unauthorized principal, a DR copy missing recovery keys, or a backup holding live credentials must be prioritized by **exposure, exploitability, blast radius, recovery impact, and obligations**. A missing label on a synthetic test copy can follow a different workflow, yet still requires evidence.

## 33. Negative tests and positive tests for Backup classification

| Test | Expected |
| --- | --- |
| Snapshot contains RESTRICTED but tagged INTERNAL | Effective label must not be downgraded |
| New backup contains PII field missing from catalog | UNKNOWN/REVIEW and drift detected |
| Client self-declares backup_label=PUBLIC | Do not trust client metadata |
| Full backup mixing CONFIDENTIAL + RESTRICTED | Protect at highest level when inseparable |
| Folder separation but shared KMS role decrypts all | Do not confirm independent segmentation |
| Dedicated key alias but wildcard grants | Fail key-scope verification |
| Cross-tenant snapshot shared with single-tenant user | DENY direct read/restore |
| Copy to unapproved region | BLOCK/REVIEW even if encrypted |
| Copy to SaaS personal tenant | BLOCK/REVIEW even if vendor hostname has a contract |
| Backup source label downgraded after sanitization | Old artifact retains label matching old content |
| Backup job adds new table | Mandatory reassessment |
| Backup unscannable due to encrypted archive | No auto-clean/auto-PUBLIC |
| Regex detector finds 0 matches | Do not infer data is non-sensitive |
| Old snapshot object version lacks new encryption profile | Actual-version check detects |
| Default bucket encryption enabled | Do not auto-mark entire history encrypted |
| Backup scanner stores raw match in alert | Privacy test FAIL |
| Temporary restore dump in /tmp without restricted permissions | FAIL; cleanup/encryption/IAM |
| Backup manifest writes full customer names in filenames | Metadata minimization FAIL |
| Backup job succeeds but missing incremental | Restore drill FAIL |
| Restore lacks old KEK | Do not mark recoverable |
| Key rotation succeeds | Do not assume old backups auto re-encrypted |
| Key destroyed while record is under hold | Block irreversible action |
| KMS decrypt granted to broad admin | Least privilege review FAIL |
| Ransomware deletes backup copy using production role | Separation/immutability resilience test FAIL |
| Immutable snapshot contains malware | Isolated validation blocks release |
| Recovered DB has deleted records from before deletion | Reapply current erasure ledger |
| Restored DB has stale ACLs/admin grants | Disallow serving before current policy |
| DR restore into wrong data residency region | DENY/REVIEW |
| Recovery test creates new copy without catalog registration | Copy inventory reconciliation FAIL |
| Restore production to staging without approval | DENY, synthetic default |
| Redacted content leaves hidden PDF text unremoved | Derived backup remains sensitive |
| OCR/transcript has PII while source backup was downgraded | Derived classification test FAIL |
| Data warehouse backup missing from inventory | Coverage UNKNOWN |
| SaaS provider reports deletion with request ACK only | PENDING, not VERIFIED |
| Backup retention expires, dedup block still referenced | Do not claim physical deletion without evidence |
| Incremental chain base deleted early | Restore dependency check blocks |
| Object delete marker leaves noncurrent versions | Do not mark all versions purged |
| Signed download URL TTL expires while backup object remains | Do not count as disposed |
| Legal hold on one file keeps entire tenant too long | Scope/exception review |
| Restore test passes but raw data lands in CI artifacts | Data minimization test FAIL |
| Event replay after restore resurrects deleted record | Deletion guard blocks |
| Key alias/region changes between approval and restore | Revalidate before release |
| DLP export outside purpose from restored DB | Restore-use controls DENY |
| Audit logs full plaintext backup policy document | Metadata-only evidence test |
| Backup copy lacks label after cross-account replication | Copy reconciliation and reapply label |
| Offline backup device cannot have state verified | UNKNOWN, do not auto-mark PASS |
| Job disabled due to storing excessive data | Availability and business continuity positive test must detect |

### 33.1. Positive tests to prove recoverability

- Backup within approved scope has verified category/label and **complete manifest**.
- Approved DR role creates/copies backups per policy, **without raw read access when unnecessary**.
- Mixed data separated into artifacts **with tested IAM/key/restore segregation**, enabling granular classification.
- Encryption works with exact versions; recovery test proves **key continuity and application consistency**.
- Records under legal hold are preserved within scope, not accidentally purged.
- Expired backups are disposed of without breaking chains of valid recovery points.
- Restore into isolated target reapplies current deletion/ACL/labels and serves only after PASS.
- Post-drill restore copies, scan outputs, and logs are cleaned up per purpose/retention.
- Policies do not block legitimate recovery beyond SLOs simply due to missing review design.

### 33.2. Test matrix must include technical metadata

Record **backup artifact/version, source scope, category, tenant count, key domain/version, region, restore mode, expected state, actual result, and evidence freshness**. Avoid storing screenshots/raw production PII to prove a scanner ran; use synthetic fixtures or authorized secure evidence.

## 34. Metrics for Backup classification and coverage

| Metric | Formula/source | Must not be equated with |
| --- | --- | --- |
| **Classified recovery points** | Artifacts with provenance-backed effective label / total recovery points | Client self-asserted tags are not verified |
| **Backup set category coverage** | Sets with accurately scoped category tags / sets required | High label does not replace data category |
| **Mixed-class risk** | Assessed mixed unsegmented sets / total mixed sets | Folder separation is not security segmentation |
| **Physical-copy inventory coverage** | Copies with verified location/owner/lineage / discovered copies | Shadow copies may remain UNKNOWN |
| **Sensitive encryption coverage** | Artifacts/versions with actual evidence / scope requiring protection | Default encryption does not guarantee history |
| **KMS grant conformity** | Key grants passing least privilege / in-scope grants | Alias does not equal permissions |
| **Restore-chain integrity** | Recovery points passing test / points tested per policy | Job success is not restore pass |
| **Restore privacy correctness** | Drills passing erasure/ACL/label reconcile / required drills | Fast restore is not privacy pass |
| **Region placement compliance** | Verified copies in approved region / in-scope copies | Primary location differs from backup location |
| **Backup retention compliance** | Copies verified under rule/hold / required copies | Immutability does not validate retention |
| **Copy amplification** | Physical/derived recovery copies per logical backup set | Do not treat every DR copy as redundant |
| **Residual historical data** | Copies holding deleted records by policy/age | Do not assume all are violations; requires context |
| **Orphan backup age** | Artifacts lacking owner/retention or expired unaddressed | Do not look only at total storage bytes |
| **Key retirement readiness** | Old key versions with dependency assessment / old versions needing review | Rotation is not disposal |
| **Scanner unknown rate** | Unscannable/unknown artifacts / assessed artifacts | Do not fold UNKNOWN into PASS |
| **Exception aging** | Age/owner of scopes missing controls | Expired approvals are invalid |
| **Restore-copy cleanup** | Test copies verified disposed / copies created | Exiting sandbox is not deleting data |
| **Actual RPO/RTO** | Observed restore results vs. objectives | Independent of confidentiality label |
| **Evidence freshness** | Assessments within review window / in-scope assets | Snapshot evidence is not real-time |

### 34.1. Example of denominator-accurate coverage reporting

Suppose the catalog has **120 backup sets**: **90** have valid effective labels/provenance, **15** are awaiting reclassification due to new sources, **10** are uninspectable with incomplete source/manifest, and **5** have no identified owner. Then **verified classification coverage = 90/120 = 75%**. Never report 100% by using only the 90 checked sets as the denominator.

Among the 90 classified sets, **20** contain RESTRICTED, **30** CONFIDENTIAL, **40** INTERNAL/PUBLIC (illustrative). To determine encryption compliance for the 20 RESTRICTED sets, inspect **actual artifacts/versions/key grants**, rather than inferring from the 90 labels.

### 34.2. Backup count does not equal risk level

One full-DB backup with 500,000 records can have far greater impact than thousands of small test fixtures. Group by **classification, categories, tenants, bytes, key grants, accessibility, age, and copy locations**, not just job/restore-point counts.

### 34.3. When comparing RPO/RTO

Do not use fast recovery of a RESTRICTED backup as proof of privacy. Dashboards should track **recovery posture** and **data protection posture** separately; an aggregate green status is justified only when each critical condition has been verified.

## 35. Governance and ownership of Backup classification

| Role | Responsibility |
| --- | --- |
| **Business/Product owner** | Criticality, RPO/RTO, approved recovery purpose |
| **Data owner** | Source classification/category, backup scope, and exception handling |
| **Data steward** | Inventory/lineage, provenance, and reclassification |
| **Security architect/DLP owner** | Threat model, label inheritance, key/copy policy |
| **IAM/KMS owner** | Decrypt grants, key version recovery, and retirement |
| **Backup/Storage team** | Artifact/chain inventory, locks, replication, lifecycle |
| **DBA/Application team** | Consistent backups, schemas, data contracts, restore validation |
| **SRE/Disaster Recovery** | Recovery drills, cutover, RPO/RTO, and isolated targets |
| **Privacy/Legal/Records** | Retention/hold/erasure, placement, and external processors |
| **Cloud/Network team** | Cross-account/region access and storage isolation |
| **Data/AI teams** | Derived copies, vector/search backups, raw training/test misuse |
| **Partner/Provider owner** | SaaS contract, tenant, location, and deletion evidence |
| **Incident Response** | Ransomware/backup exfiltration, containment, preservation |
| **Control assessor** | Evidence, UNKNOWN classification, remediation, and drift |

### 35.1. Action-based approval

Having permission to **start a backup** does not grant permission to **download/export/restore raw data**. Having permission to edit cloud config does not grant permission to **downgrade labels, disable retention locks, or destroy old KEKs**. Sensitive actions require appropriate **scope, approver, identity, reason, duration, and audit**.

### 35.2. Review triggers

Review whenever adding a **data category, PII field, tenant, database, object storage, encryption key, restore region, SaaS processor, dedup algorithm, backup format, new volume, cache/AI index, or retention/hold rule**; or upon incidents, restore failures, drift, and orphan copies.

### 35.3. Time-bound, owned exceptions

Legacy backups may lack column-level classification or hold immutable archives mixing data classes. Exceptions must specify **backup set IDs/versions, categories, destination, missing evidence, protective controls, owner, deadline, and remediation**, never serving as a compliance claim.

## 36. Case study: under-classified mixed snapshot

**Context:** A commerce platform runs CustomerService, ShipmentService, Support, Billing, an identity-image bucket, Kafka/DLQ, a vector index for AI Support, and a backup service. The SRE team runs a **nightly full snapshot** of a database VM and an object storage bucket. Contents include:

- **Customer email/address/phone** (CONFIDENTIAL/personal_contact).
- **ID images, OCR, and dispute evidence** (RESTRICTED/identity_document).
- **Event logs containing some accidentally logged API credentials** (RESTRICTED/authentication_secret).
- **Backups of the search/vector index**, holding chunks linked to source documents.
- **Transaction records** with separate retention/holds.

A cloud dashboard displays `encryption enabled`. Backups are labeled **INTERNAL** because "only SRE manages them". The backup job auto-copies to a cross-region account using a role shared with staging. A developer uses a recovery point to spin up a test DB; production data persists in test. When a customer requests deletion, the production source is processed, but pre-deletion backups still hold the records. The restore workflow lacks a deletion ledger; a DR drill causes deleted records to reappear in search.

### 36.1. Root-cause analysis

| Component | Gap | Remediation |
| --- | --- | --- |
| Snapshot labeling | Relied on operator role, not data source | Verified labels and actual content scope |
| Mixed RESTRICTED/CONFIDENTIAL | One role restores everything | Protect at highest readable sensitivity or split domains |
| Secrets in logs | Backups hold copies of credentials | Source log minimization, secret revocation, and clean backup strategy |
| Shared staging key/grants | Overly broad key permissions | Independent IAM/KMS grants, scoped recovery roles |
| Cross-region copy | Lacks data placement approval | Recipient/region/contract registry |
| Dev restore | Copying production to test outside purpose | Synthetic fixtures, authorized exceptions, and cleanup |
| AI vector backup | Derived copies lack labels/lineage | Classify/index and source deletion propagation |
| Erasure after snapshot | Restore recreates deleted records | Current deletion/correction/ACL reconciliation |
| Retention lock | Retains short-lived IDs too long | Backup segmentation/approved lifecycle review |
| Job success = compliance | Untested recoverability and privacy | Isolated restore drills, actual-version evidence |
| Dashboard encrypted | Unchecked IAM/key grants | Key/version scope audits |
| Missing copy inventory | Blind to test copies and provider copies | Copy discovery/reconciliation |

### 36.2. Phased remediation plan

1. **Containment:** restrict immediate unnecessary read/copy/restore grants on existing backups without breaking backups needed for DR/holds.
2. **Inventory:** enumerate full/incremental sets, object versions, cross-region vaults, staging, AI/search backups, logs, and test restores.
3. **Classification:** bind verified source labels/categories to each source and compute effective classification for backup sets.
4. **Segmentation assessment:** evaluate separating evidence/credentials, database/contact data, and long-retention assets by storage/key/retention domain.
5. **Source minimization:** stop logging secrets, omit unnecessary raw contacts from events, and eliminate routine backups of production test copies.
6. **IAM/KMS review:** restrict decrypt/copy/restore permissions; verify independent grants and key versions.
7. **Placement:** review approved cross-account/region targets and recipients.
8. **Retention:** design class-specific schedules, holds, and chain-aware expiration; declare limitations for old immutable copies.
9. **Restore safeguards:** isolated restore, reapply current deletion/correction/ACL/labels, verify search/RAG do not resurrect data.
10. **Provider tests:** verify backup manifests and actual encryption versions, not just default config.
11. **Evidence/metrics:** mark unverified backups UNKNOWN with an owner and deadline.
12. **Rollout:** pilot on representative restore sets, canary, DR tests; avoid disrupting legitimate operational recoverability.

### 36.3. No single extreme solution

Deleting all backups to "have zero PII" destroys recoverability and can breach retention obligations. Conversely, keeping every snapshot forever for "ransomware" creates retention overhang. Good design **selects recovery scope, classifies and separates labels, controls keys/restores, retains with valid basis, and disposes with evidence**.

### 36.4. Appropriate reporting

One may state: "Backup sets have been cataloged and assigned source-verified classifications; sets mixing RESTRICTED data are protected in the corresponding domain. Restores proceed only through isolated approval; deleted data is reconciled prior to serving. Certain immutable recovery points remain until policy expiry and are declared as residual copies." Do not claim "all bytes deleted" while historical backups remain.

## 37. Practical exercise and solution guide

### 37.1. Prompt

A company has six sources:
- **A:** Customer contact database — CONFIDENTIAL/personal_contact.
- **B:** Identity-document bucket — RESTRICTED/identity_document.
- **C:** Financial invoices — CONFIDENTIAL/financial_record with separate retention.
- **D:** Search/vector index containing derived customer summaries — label must be assessed from actual content.
- **E:** Application logs accidentally containing authentication secrets — RESTRICTED/authentication_secret.
- **F:** Public product catalog — PUBLIC/published.

The backup pipeline includes **full snapshots, incremental logs, cross-region replicas, immutable copies, a deduplication repository, and monthly restore tests**. A single recovery role has decrypt access across all sets; DR staging has open networking; backup labels are taken from folder names. After deleting a customer record, source purge runs, yet next month's restore brings the customer back into cache. The backup vault is in an unapproved region; operations plans to destroy the old KEK after rotation.

**Requirements:**

1. Build a source→backup→copy data map for A–F, including derivatives from D/E.
2. Determine the effective classification of an **unsegmented full snapshot** containing A+B+C+E and explain why.
3. State when **per-compartment** labeling can replace a single shared label; inspect KMS/restore permissions.
4. Distinguish **RPO, RTO, confidentiality, integrity, residency, and retention**.
5. Draft a metadata manifest containing **backup ref, source refs, category, label version, tenant, key/version, region, copies, hold, expiry, evidence**.
6. Design **backup create/copy/restore authorization** with least privilege.
7. Explain why **encrypted=true** is insufficient to permit a staging restore.
8. Write the **isolated restore and current deletion/ACL/label reconciliation** flow prior to production cutover.
9. Explain when the old KEK must not be destroyed, and the difference between rotation and crypto-erasure.
10. Propose ways to reduce **secrets-in-logs** and unnecessary backup copies.
11. Design retention for full/incremental/dedup artifacts with holds and chain dependencies.
12. Write at least 15 tests covering drift, mixed labels, unknown archive, wrong region, IAM, keys, restore, replay, immutability, and PII logs.
13. Define KPIs for **classification coverage, KMS grants, unknown copies, restore correctness, retention, and orphan backups**.
14. Write an accurate status report when backups still retain deleted records per schedule.

### 37.2. Guided answers

**Questions 1–3:** A full snapshot mixing A+B+C+E can be jointly read through one role and must be protected at **least at RESTRICTED**, carrying category tags `personal_contact`, `identity_document`, `financial_record`, `authentication_secret`. F can be backed up separately. Per-compartment labeling is valid only if **content, IAM, keys, restore paths, and lifecycle** are genuinely segregated with evidence.

**Questions 4–5:** RPO/RTO are recovery objectives, not confidentiality labels. The manifest requires source/copy provenance and backup point version; do not place raw customer identifiers in object names or audit metadata.

**Questions 6–8:** Separate backup creation, copy, decrypt, restore, and production release permissions; staging restores use a restricted isolated target without exposing raw data to dev/AI. Reapply the current deletion/correction/ACL/label ledger, checking integrity, key versions, and scope before serving.

**Questions 9–11:** Old KEKs may still be required to decrypt immutable backups; key destruction needs dependency/hold/recovery review. Do not retain logs containing active secrets; revoke/rotate exposed ones as needed, scrub at source, and restrict copies. Retention must account for chains/versions/dedup references and scoped holds.

**Questions 12–14:** Test wrong tenant, missing label, mixed snapshot, unsupported/UNSCANNABLE, wrong region, broad decrypt grants, cached deleted records, replay resurrection, old snapshot restore, key destruction, corrupted incremental, expired manifest, dedup references, logs/AI/traces, staging raw copy, and provider acknowledgment. Dashboards report verified/unknown/pending separately; justified old backups must be reported as **protected historical copies pending policy expiry**, rather than claiming complete erasure.

## 38. Common misconceptions

| Misconception | Why it is wrong | Correction |
| --- | --- | --- |
| "Backup of an INTERNAL system is INTERNAL." | Content may be RESTRICTED | Source-derived effective classification |
| "Encrypted backups automatically drop one label tier." | Key holders still read raw data | Keep label and evaluate KMS/IAM |
| "Only SREs use it so there is no PII." | Administrator role does not dictate content | Data categories + owner |
| "Catalog labels alone are enough." | Snapshots hold hidden/deleted/log data outside catalog | Actual scope/manifest/inspection |
| "One folder = one compartment." | Shared roles/keys still read everything | Independence evidence |
| "Backup job PASS means restore PASS." | Chains/keys/consistency may be broken | Restore drill |
| "Short RPO means high sensitivity." | Availability differs from confidentiality | Multi-dimensional classifications |
| "RESTRICTED must be kept longest." | Retention follows purpose/record class | Separate retention rules |
| "New version encrypted means old versions comply." | Old versions may have different configs | Actual object-version checks |
| "Separate key alias means separate permissions." | Grants may still be wildcarded | KMS policy review |
| "Rotating a key deletes old data." | Old copies need old keys | Key dependencies, erasure conditions |
| "Destroying one key deletes one record." | Shared keys cover many records | Key granularity and plaintext inventory |
| "Immutable backups are completely safe." | Can hold malware or overdue PII | Isolated validation, retention review |
| "Air-gapped backups need no classification." | Restoration still exposes data | Access/transport/key controls |
| "Replicas are always independent backups." | Can propagate accidental deletions | Recovery-point/immutability testing |
| "Source soft delete deleted the backup." | Historical recovery points still hold records | Restore erasure ledger + lifecycle |
| "Expired URL means backup deleted." | Underlying object remains | Object version disposition |
| "Delete marker removes all versions." | Noncurrent versions can remain | Version inventory |
| "Deleting a manifest deletes dedup blocks." | Shared chunks remain referenced | Chain/GC evidence |
| "Test restore does not create a data copy." | Staging holds raw PII and logs | New-copy governance/cleanup |
| "AI embeddings surely contain no PII." | Can be linkable and hold metadata | Derived classification and deletion |
| "Scanner finds 0 matches means clean." | OCR/parser/encryption limits | Multi-signal evidence/UNKNOWN |
| "Approved SaaS means any tenant is permitted." | Workspaces/purposes differ | Recipient/tenant approval |
| "Provider ACK means deleted." | May mean request received only | Verified disposition state |
| "Give all backups the same retention for convenience." | Copies mix purposes/holds | Granular scheduling/segmentation |
| "Inventorying only production DB backups suffices." | Logs, search, vector, SaaS all have backups | Copy graph |
| "Restored snapshot preserves accurate ACLs." | Users/permissions/deletions may have changed | Current policy reconciliation |
| "100% KPI from scanned copies suffices." | Unknown copies dropped from denominator | Full inventory with unknowns |
| "Policy YAML means all backups are compliant." | Config/runtime/historical versions can drift | Adapter + runtime readback/evidence |

## 39. Backup classification implementation checklist

- [ ] Every backup source has an **owner, steward, verified label/category, purpose, and record class**.
- [ ] Backups are governed as **distinct data assets**, not merely cron jobs.
- [ ] Inventory distinguishes **full/incremental/WAL/object versions/VM snapshots/SaaS copies/restore tests**.
- [ ] Lineage covers source→artifact→chain→copy→restore→derived.
- [ ] Effective backup labels reflect **actual content at the recovery point**, not folder names.
- [ ] All **UNKNOWN/UNSCANNABLE** backups have temporary protection and owner review.
- [ ] Mixed-class unsegmented backups are protected at highest readable sensitivity.
- [ ] If granularly classified, **IAM/key/restore/content/retention segmentation** evidence exists.
- [ ] Individual category tags are preserved rather than lost under one summary label.
- [ ] Tenant scope and mixed-tenant blast radius are verified.
- [ ] **Confidentiality, integrity, availability, residency, purpose, and retention** are distinguished.
- [ ] RPO/RTO follow business need, not inferred from RESTRICTED level.
- [ ] Storage domains, regions/accounts/processors are approved for source and copies.
- [ ] Cross-region/cross-account copies revalidate recipient, keys, and labels.
- [ ] Secondary replicas are not assumed to be independent recovery points.
- [ ] Actual encryption at rest and in transit is verified per **artifact/version**.
- [ ] Key/DEK/KEK versions, wrapping dependencies, and grants are inventoried.
- [ ] KMS/restore roles lack out-of-scope wildcard decrypt permissions.
- [ ] Create, list, read, copy, restore, delete, and retention-change permissions are separated.
- [ ] Break-glass access is time-bounded, justified, approved, and post-reviewed.
- [ ] Immutability/air-gapping resists ransomware per real capability; never called deletion/privacy.
- [ ] Backup retention specifies purpose, anchor, version, holds, and chain dependencies.
- [ ] Multi-purpose datasets have plans to split backup sets to reduce over-retention.
- [ ] Legal holds specify scope, reviewer, key preservation, and post-release action.
- [ ] Source deletion is never recorded as backup deletion.
- [ ] Object versions/delete markers/dedup references have explicit disposition semantics.
- [ ] Current deletion/correction/ACL/label ledger always applies to restored copies before serving.
- [ ] Restores target an **isolated authorized environment**, not default raw production into dev.
- [ ] Restore tests verify integrity, chain completeness, key continuity, and application consistency.
- [ ] Permissions, privacy, residency, malware, and deletion propagation are tested post-restore.
- [ ] Source/backup label changes trigger content-based reclassification of old/new artifacts.
- [ ] Logs, alerts, manifests, and key metadata do not expose raw PII/secrets.
- [ ] Scanners enforce parser/resource limits, isolated environments, and false-negative handling.
- [ ] Unscannable backups are excluded from clean/verified label counts.
- [ ] AI/RAG, search, observability, analytics, and SaaS backups are in the copy inventory.
- [ ] Test/staging prioritizes synthetic data; production exceptions have owner/TTL/cleanup.
- [ ] Newly created restore DBs/caches/indexes/temps are registered with retention and deletion.
- [ ] Old KEK retirement requires verified dependency review and DR results.
- [ ] Provider confirmation is distinguished from request receipt/ACK; bytes may not be disposed.
- [ ] Metrics include full denominators covering **known, UNKNOWN, expired, orphan, vendor, and historical copies**.
- [ ] Backup job results are never treated as comprehensive verification.
- [ ] Positive tests prove recoverability and legitimate business continuity.
- [ ] Negative tests cover wrong labels, mixed tenants, IAM/KMS, regions, replay, erasure, and immutable backups.
- [ ] Exceptions are time-bound, narrowly scoped, and have accountable remediation.
- [ ] Reporting separates POLICY_APPROVED, ACTUAL_CONTROLS_VERIFIED, RESTORE_TESTED, DISPOSITION_VERIFIED.
- [ ] Data owner, Security, Privacy/Records, and SRE jointly review when adding data/categories/storage/providers.
- [ ] When unverifiable, report **UNKNOWN or residual copy**, never claiming compliance.

## 40. Summary: classify backups to protect even copies never opened

A backup may be rarely accessed yet contain the system's **broadest data scope, most tenants, longest history, and strongest recovery privileges**. Backup classification must therefore originate from the **actual data inside the recovery point and the sources/versions creating it**, driving **storage placement, IAM, KMS, key lifetime, retention, immutability, restore workflows, and deletion assurance**.

Proper design does more than stick a RESTRICTED tag onto a snapshot file. It tracks **who can decrypt/copy/restore**, which copies exist across **regions, vaults, SaaS, immutable archives, and test environments**, and how to ensure **deleted, corrected, or permission-changed records are not restored into unauthorized use**. The designer's task is to balance **justified recoverability** with **minimization and end-of-lifecycle principles**, avoiding one-sided optimization that keeps everything or deletes everything.

**Remember:** **Encrypted backups retain classification according to their sensitive content.** For snapshots mixing multiple datasets, **protect at the highest jointly readable sensitivity**, unless content/IAM/key/restore/lifecycle separation is verified. **RPO/RTO, retention, legal hold, encryption, and classification are distinct decisions.** Restores must occur in an authorized environment and **reapply current deletion/correction/ACL/labels prior to serving**. Assert a backup is protected or disposed of only within the **scope backed by actual evidence**, never inferring from folder names, policy files, job success, or an `encrypted=true` flag.
