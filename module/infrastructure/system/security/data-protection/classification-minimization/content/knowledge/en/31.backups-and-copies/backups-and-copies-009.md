# Cross-Region Copy: Controlling Data Copies Across Deployment Regions

**Cross-region copy** is the creation, transfer, synchronization, or restoration of **a copy of data from a source deployment region to another destination deployment region**. That data may be an object/file, database snapshot, backup, transaction log, replica, analytics dataset, or export artifact. Common drivers include **disaster recovery (DR), multi-region availability, protection against region-level failures, workload distribution, and fulfilling approved access needs**. However, each copy expands the **storage surface of sensitive information**, access permissions, legal/geographic scope, cost, and risk of data retained past its expiration.

This lesson belongs to the **Backups and Copies** chapter of the `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION` service. The module focuses on **designing data classification and minimization policies** from inventory and sensitivity labeling to defining purpose and sharing scope, practicing **masking, collection limitation, retention, data deletion, and protecting logs, copies, and test data across the entire lifecycle**. Therefore, cross-region copy is not merely a replication setting: it is **an act of processing, retaining, and potentially transferring data that must be governed at both the source and the destination**.

> **Principle:** A copy in another region may only be created when the **purpose, data, permissions, location, retention period, and recoverability are defined**. “Encrypted,” “backed up,” or “replication enabled” does not by itself prove that the copy is properly scoped, cannot be accessed without authorization, will be deleted on schedule, or can be safely restored.

**Learning objectives:** Distinguish region, zone, cross-region copy, replication, backup, and DR; select source/destination and data types by purpose; evaluate data residency, permissions, and transfer conditions; design payload minimization, IAM/KMS, and encryption boundaries; manage consistency, versioning, replication lag, RPO/RTO, and failover; synchronize deletion/retention/hold across copies; control logs, tests/restores, cost, and evidence; write policy-as-code, Java pseudocode, SQL examples, tests, case studies, and operational checklists.

**Illustrative scope:** The policy names, services, actions, durations, approval levels, and YAML/SQL/Java snippets here are **architectural examples**, not production configurations of any specific cloud provider. Actual regions, replica capabilities, encryption and key residency, lifecycle features, version deletion, or cross-border data transfer responsibilities depend on the provider, service version, contracts, and applicable regulations. Do not treat examples as legal conclusions for every jurisdiction.

## 1. The problem: why is cross-region copy different from a file copy operation?

A file containing customer contacts copied from region A to region B can simultaneously create:

- **A new data copy** carrying the same category/classification and many fields beyond region B's needs.
- **New permissions** from IAM, database roles, shared links, service accounts, or the provider.
- **A new encryption key** or a new decryption path in the destination region.
- **A separate retention schedule**, because a snapshot in B does not necessarily expire together with the data in A.
- **A new serving path**, if the copy is mounted, restored, or placed into an API/read pool.
- **A new processing region/location**, which may trigger legal, contractual, or internal policy requirements.
- **New costs and resources** such as traffic, storage, recovery tests, KMS operations, logs, and version history.
- **An additional deletion flow** when data in A is restricted, rectified, expired, or validly deleted.

If a backup has been copied to B without an accountable owner, metadata on source/version, decryption keys, and a restore test schedule, the organization may **lose the ability to recover** or **retain sensitive data without control**. The success of a copy command only proves a single transfer step; it does not prove the entire data lifecycle.

## 2. Region, Availability Zone, location, and data boundaries

| Concept | Technical meaning | What cannot be inferred automatically |
| --- | --- | --- |
| **Region** | Logical/geographic deployment region defined by the provider for resources. | Does not automatically equate to a country or an immutable legal boundary for every service. |
| **Availability Zone (AZ)** | Failure/deployment domain inside a region under the provider's model. | Multi-AZ is not synonymous with cross-region. |
| **Cross-region copy** | Transferring or creating a copy from region A to region B. | Not necessarily across a national border. |
| **Cross-border transfer** | Moving data across a relevant legal/national border. | Not every cross-region case is cross-border, and vice versa. |
| **Data residency** | Policy on where defined types of data are stored/processed. | Not guaranteed by default simply by placing the destination bucket in the right region. |
| **Data sovereignty/jurisdiction** | Legal authority, competence, and rights/obligations over data. | Cannot be concluded solely from a region name or DC address. |
| **Control plane** | Management of configuration/identity/keys/jobs/metadata. | Control plane data or metadata does not necessarily share the same locality as the data plane. |
| **Data plane** | Payload/backup/replica and actual transfer flows. | Payload location does not cover logs, telemetry, support, or failover operations. |

**Key check:** For location-restricted data, you must examine **payload, encryption key material, temporary staging, logs, audit, telemetry, metadata, disaster-recovery copies, snapshots, and provider support access**. Specific control levels depend on contracts and service capabilities.

### A common misconception

An enterprise places regions A and B in the same country. Copying A → B may **not be a cross-border national transfer**, yet it is still a new copy with its own keys/IAM and lifecycle. Conversely, support or partners outside the country **remotely accessing** data stored only in A may also require a transfer/processing policy assessment, even without creating a “cross-region bucket.”

## 3. Distinguishing cross-region replication, backup copy, snapshot copy, and export

| Mechanism | Objective | Relationship to source | Deletion/retention risk |
| --- | --- | --- | --- |
| **Cross-region replication (CRR)** | Continuous or near-continuous data copy. | System-dependent: object/version, logical records, WAL/log shipping. | May or may not replicate delete markers; retains old versions, lag, and failover drift. |
| **Cross-region backup copy** | Recovery after region loss or source failure. | Scheduled recovery point with retention. | Does not automatically delete historical records on source DELETE; separate chain and expiry. |
| **Cross-region snapshot copy** | Point-in-time capture of storage/database. | Immutable or versioned depending on the product. | May contain all sensitive data as of snapshot time. |
| **Multi-region read replica** | Local user reads, load distribution, or DR. | Follows replication with specific lag/consistency semantics. | Stale reads may serve deleted/restricted data. |
| **ETL/CDC to region B** | Analytics, event processing, or integration. | Data contract/consumer mapping is often independent. | New fields may automatically propagate via `SELECT *`; consumers may drop DELETEs. |
| **File/object export** | Sharing/exchanging an artifact for a task. | Detached file with recipients and download paths. | Link expiry does not delete the file; recipients may keep offline copies. |
| **Archive/tiered copy** | Long-term storage, cost optimization, or retention obligations. | Data retrieval may be slow/different format. | Separate retention and holds; hard to delete/restore quickly. |
| **Active-active multi-region** | Serving writes/reads from multiple regions. | Multiple writers and conflict resolution. | Deletion requires ordering/anti-resurrection guarantees across writers. |

**Replication does not replace backups.** If corruption or an accidental deletion command is replicated, region B can also become corrupted; independent recovery points matching RPO/RTO are needed. **Backups do not replace serving replicas**: a snapshot may exist yet remain unrestored and unverified, so it cannot automatically serve read traffic when region A fails.

## 4. Business case: why do you actually need to bring data to region B?

Before copying, answer these questions:

1. Do you need **application availability**, **data recovery**, or only **retaining a copy under an obligation**?
2. Do you need to recover the **entire system** or only a specific dataset/record type/tenant?
3. If using B for analytics, can you transfer only **aggregates/reduced fields** instead of raw PII?
4. Which data classifications are **permitted for copying** and which require an exception/are prohibited from transfer?
5. Is region B within the **approved geographic boundary** and processing purpose?
6. What are the acceptable RPO/RTO, and is there already testing capability for them?
7. Will the copy be **opened for regular reads** or only **restored in isolation**?
8. Does each copy have its own **owner, deadline/retention, access controls, and deletion path**?
9. Are the costs of storage, transfer, key ops, snapshots, restoration, and tests proportionate?
10. Can the goal be achieved with **zone redundancy or short-term backups** inside A instead of adding another region?

### Comparing two requirements

- **DR requirement:** “Even if region A is completely lost, essential record types can still be recovered within approved RPO/RTO.” A recovery copy in B containing valid sensitive data may be needed, but isolated, encrypted, and readable only under a runbook.
- **Reporting requirement:** “Region B needs a daily revenue dashboard.” This does not automatically justify copying all `customers`, addresses, support notes, and payment references; **daily aggregates** or a risk-assessed pseudonymized dataset can be transferred instead.

**An approved purpose does not replace individual user permissions.** A DR backup operator may need to restore storage without viewing customer information; a BI analyst may view aggregates without accessing database snapshots.

## 5. Data inventory and the cross-region copy map

To govern copies, the data map should answer **which source → which destination, by what mechanism, who is accountable, which fields/record types are included, how long it is kept, and how it is deleted/restored**.

| Inventory field | Example | Why it matters |
| --- | --- | --- |
| `copy_ref`, `source_asset_ref`, `source_version` | Snapshot A v17 → recovery copy B v17. | Prevents copy mix-ups and traces lineage. |
| `source_region`, `destination_region` | `region-a` → `region-b`. | Verifies geo-boundary matches target. |
| `source/destination_account_ref` | Production account → DR account. | Permissions and trust boundaries may differ. |
| `tenant/record_type` | Orders, invoice, shipping contact. | Deletion/retention scope per record type. |
| `category/classification/label` | Personal contact, financial, Restricted. | Destination must not silently downgrade labels. |
| `approved_purpose_ref` | Region-level disaster recovery. | Prevents using backups for out-of-purpose analytics/tests. |
| `recipient/consumer_refs` | DR operator, reporting service. | Checks authorization and external processing. |
| `replication_method` | Snapshot copy, object CRR, logical CDC. | Different update/delete/versioning semantics. |
| `encryption_key_ref`, `decrypt_domain` | Key A / key B, allowed identities. | Decrypt access cannot be inferred from storage ACLs. |
| `retention/hold_refs` | Recovery schedule + applicable hold. | Copy expiry timing may differ from source. |
| `copy_state/recovery_state` | Pending, copied, verified, restorable. | “Copied” does not equate to successful restore. |
| `deletion/restriction_cursor` | Source decision version, target apply state. | Prevents stale data from being served in B. |
| `last_test/owner_ref` | Restore drill and approver. | Reduces orphaned, unverified copies. |

**Do not store raw PII in inventory merely for linking convenience.** Object names, paths, and IDs can contain names/addresses; when display is needed, use opaque refs, permission scoping, and metadata classification.

## 6. Architecture diagram: copy B must have its own control gates

```mermaid
flowchart TD
    OWN["Data owner: purpose + classification"] --> PAP["Copy policy + geo-boundary + retention"]
    PAP --> PLAN["Approved copy manifest"]
    SRC[("Region A: source DB / object / snapshot")] --> SCAN["Source content & scope checks"]
    PLAN --> SCAN
    SCAN --> TX["Scoped encrypted transfer"]
    TX --> DEST[("Region B: private destination copy")]
    KMSA["Key and workload identity A"] --> TX
    KMSB["Key and IAM boundary B"] --> DEST
    DEST --> CAT["Destination inventory + label + lineage"]
    CAT --> DR["Isolated restore / controlled read gate"]
    DR --> V["Restore drill + consistency verification"]
    SRC --> DEL["Deletion / restriction decisions"]
    DEL --> PROP["Replication cursor / tombstone / restore ledger"]
    PROP --> CAT
    CAT --> AUD["Minimal audit + owner / retention tracking"]
    AUD --> EXP["Expiry, approved cleanup, exception review"]
```

**Three essential gates:**

1. **Before copy:** decide **whether this field/record type is allowed to move** to the destination region.
2. **After copy:** verify whether the copy in B is properly **encrypted, tagged with owner/label/retention, access-locked, and recovery-tested**.
3. **Before serving from B:** check whether all **deletion/restriction/permission** changes after the recovery point have been reconciled.

If only a “Copy success” step exists, the system only knows that **a copy was created**—not whether its content is right, protected, or will be removed.

## 7. Data classification and minimization must happen before copying

A data map model may include these groups:

| Data group | During DR copy | During analytics copy | Notes |
| --- | --- | --- | --- |
| `ORDER_TRANSACTION` | May be needed per recovery scope. | Aggregates or strictly required fields. | Preserve consistency with invoice/payment refs. |
| `INVOICE_RECORD` | Per obligation/purpose/recoverability. | Do not transfer raw invoices automatically. | Do not delete accounting records because a contact's purpose ended. |
| `SHIPPING_CONTACT` | May appear in valid recovery points; restrict access and reconcile on restore. | Usually no raw phone/address needed. | Field-level retention; must not “borrow” invoice retention. |
| `SUPPORT_NOTES` | If needed to recover valid support records. | Avoid copying free text out of purpose. | May contain unstructured PII/secrets. |
| `PAYMENT_REFERENCE` | Per approved recovery scope. | Only fields/aggregates needed for reconciliation. | Do not assume pseudonymous is anonymous. |
| `DEBUG_LOGS` | Only logs needed for recovery/security, with separate TTL. | Do not copy raw request bodies. | Logs and traces may carry tokens/PII. |
| `INDEX/CACHE` | Evaluate rebuilding instead of copying. | Do not bring preview/OCR text out of scope. | Derived copies can still be sensitive. |
| `TEST_FIXTURES` | Do not use production clones for routine testing. | Synthetic by default. | Real copies require exception/expiry. |

### Purpose-based scoping does not mean ad-hoc deletions that break backups

When creating a DR backup, dropping a table that “looks unnecessary” can break **references, transaction consistency, or business recoverability**. Minimization must be designed from **data domain/partition/schema/record type and recovery requirements**, not by arbitrarily removing files inside a snapshot.

If a subset backup cannot be created while preserving recovery, choose the **necessary backup scope + tight access and retention**, while refactoring the source architecture in the future to separate data whose purposes have different lifecycles.

## 8. Geo-boundary policy: where may copies be created and served?

An approval policy may specify:

- **Allowed source/destination regions** per category, tenant, purpose, and environment.
- **Specific assets** permitted for copying: tables/fields/snapshots/object prefixes per registry.
- **Account/project/organization boundaries**; prevent copying to personal accounts or external tenants.
- **Processors/subprocessors and recipients** that may have access to data in B.
- **Data plane and control plane**, storage regions for metadata/logs/telemetry where the provider has distinct semantics.
- **KMS/data key policy**, where key material may reside and be used.
- **Retention, hold, and disposal methods** after expiration/exception.
- **Future region changes**: does adding a new location opened by the cloud provider require re-approval?
- **Special data categories**, which may be prohibited or allowed only through a separate approved workflow.
- **Monitoring** to detect out-of-allowlist copies and permission changes.

**Do not hardcode the allowed region list in application code as permanent legal truth.** Versioned data owner/compliance reviews are required, with effective dates, evidence, and change control.

### Do not infer national rules from examples

You cannot assert that “region X is always permitted to transfer every type of PII to region Y” based solely on location names. You must determine the **controller/processor, relevant data subjects, data types, contracts, applicable obligations, access risks, and transfer conditions** from authoritative sources. Some obligations may arise even without a physical cross-border copy.

## 9. Trust boundary: cross-region can also be cross-account

Copying A → B may occur between **two regions in the same account**, **two accounts within the same organization**, or **to a partner account**. These cases have different trust boundaries.

| Model | Benefit | Risk to mitigate |
| --- | --- | --- |
| Same account, different region | Simpler operations. | A compromised account/credential can delete both source and DR copy. |
| Separate DR account | Isolates roles and deletion blast radius. | Cross-account role trust, key grants, and logistics are more complex. |
| Separate organization/vendor account | Separates operations or processing under contract. | Limited control over recipient, contract, data residency, audit, and revocation. |
| Multi-tenant shared DR account | Shared recovery infrastructure. | Tenant isolation, metadata leakage, over-privileged DR operators. |
| Region B reporting account | Improves read capability in another region. | Copies more data than needed into a broader account than the source. |

**Separating accounts does not automatically create security.** If the same principal can modify policies, delete object versions, and destroy keys in both A and B, the DR copy still suffers the same blast radius. Conversely, absolute isolation without tested recovery permissions can render backups **unusable when needed**.

## 10. IAM and permissions on copies: do not inherit trust from the source

Permissions must be checked by **action + principal + asset + region + account + purpose**:

| Action | Who needs the permission? | What should not be granted by default |
| --- | --- | --- |
| `CREATE_CROSS_REGION_COPY` | Scoped backup/replication workload. | Every developer/service with source list permission. |
| `READ_SOURCE_FOR_COPY` | Copy agent with just-enough read access. | Entire namespace/tenant data outside the manifest. |
| `WRITE_DESTINATION_COPY` | Destination writer restricted to approved path/resource. | Creating public objects or modifying other backups. |
| `DECRYPT_SOURCE` | Copy service only when truly required by design. | Exporting plaintext into logs/temp or source code. |
| `ENCRYPT_DESTINATION` | Key principal under destination policy. | Attaching uncontrolled shared keys or keys outside approved regions. |
| `RESTORE_AND_MOUNT` | Authorized JIT/runbook DR workload. | Any backup operator viewing raw PII. |
| `DELETE_DESTINATION_COPY` | Scoped lifecycle controller with guards. | Deleting all recovery copies or releasing holds. |
| `SHARE/EXPORT_COPY` | Special permission with reviewed recipients. | Creating external links by default. |
| `MODIFY_KEY_OR_RETENTION` | Separated key/retention owner. | One copy service able to create and also delete keys and backups. |

**Read-only still carries risk:** a principal can read the DR copy and export all data. **Restore permissions**, **decrypt permissions**, **query permissions on restored copies**, and **permissions to promote restored copies into serving** must be controlled as independent actions.

### Blast-radius reduction measures

- Separate workload identities for **reading A**, **writing B**, **DR restore**, and **lifecycle cleanup**.
- Short-lived credentials / assume-role via trust policies instead of static admin secrets.
- Resource constraints with exact account/region/dataset refs; deny unintended destinations.
- Prevent copy workers from arbitrarily **lowering classification or enabling public sharing** in B.
- Maintain traceable audits of IAM grants, key usage, and copy control-plane events.
- JIT / step-up / dual approval for destructive actions and region/account trust changes.
- Govern security auditor access: audit metadata is sufficient; raw backups are not open by default.

## 11. Encryption in transit, at rest, and cross-region key management

Data may be encrypted in transit and in storage, yet the **copy path may still require decryption/re-encryption** depending on technology. You must specify precisely:

1. **At-source encryption:** is the object/DB/snapshot protected at rest in A?
2. **Transport encryption:** what protocol/security does the channel between A and B use? Are there plaintext/staging points?
3. **Destination encryption:** does the copy in B have the appropriate encryption policy/key?
4. **Key material locality:** do keys A/B have region constraints, replication, or provider dependencies?
5. **Decrypt permission:** does the copy agent actually need to decrypt raw content?
6. **Recovery key access:** during DR when A has an outage, does B have sufficient permissions/keys to restore?
7. **Rotation/revocation:** do disabled permissions and keys affect older copies?
8. **Audit and retention:** do key-operation logs require sanitizing metadata/secrets?

### Two common key strategies

- **Separate key for region B:** helps isolate permissions and recoverability, but requires designing re-encryption/key grants and testing decryption in B.
- **Shared/cross-region key material or key hierarchy:** can be convenient when supported by the provider, but requires additional evaluation of **geo-boundary constraints, permissions, and blast radius**.

**Do not assume a key in A can be used directly in B**, or that a “multi-region key” is automatically used properly by every service. Key copy/replication capabilities, aliases, grants, auditing, and residency are provider-specific features.

### Key loss is a distinct failure mode

A backup copy may still have all its bytes intact yet be **impossible to decrypt** because the key was destroyed or DR identities cannot reach KMS during a region A outage. Therefore, **restore drills must genuinely verify decryption, integrity, and authorization in B** within a synthetic/approved scope—not just check that a file exists.

## 12. Consistency: a copy existing does not mean it is recoverable

Cross-region copy options include:

- **Crash-consistent snapshot:** state equivalent to abrupt system power-off; the DB may need WAL/redo replay and consistency checks.
- **Application-consistent recovery point:** transactions/quiesce coordinated per the application model; requires orchestration and affects latency.
- **Physical log-based replica:** follows DB log order/mechanisms; requires ensuring log dependencies and apply.
- **Logical/event stream replica:** applies events by key/schema; may exhibit eventual consistency and missing deletes.
- **Multi-service recovery:** database, object attachments, queue offsets, keys, and config must be mutually compatible at a single recovery point.

### Commonly forgotten cross-system dependencies

Suppose `orders` writes order v3 in the database, while invoice images live in object storage at v2 and events on the broker hold reference v3. A DB snapshot and object bucket at two different timestamps can restore **an order referencing a nonexistent attachment**. Thus, the DR plan must define a **recovery group, consistency checkpoint, and validation**, not merely per-asset copy success.

**Do not arbitrarily drop snapshots or transaction logs to “reduce PII”** if doing so breaks the recovery chain. Designing retention and separating data in the source architecture is a more sustainable minimization path.

## 13. RPO, RTO, and replication lag: determining whether recovery copies deliver value

**Recovery Point Objective (RPO)** is the acceptable amount of **time-based data loss** during recovery. **Recovery Time Objective (RTO)** is the target **time to restore service**. They are different:

| Metric | Question | Illustrative example |
| --- | --- | --- |
| **RPO** | Up to what point can we recover, and how much recent data at most can be lost? | Design assumes 15 minutes. |
| **RTO** | After an incident, how long until the service serves again? | Design assumes 2 hours. |
| **Replication lag** | How far behind source A is destination B at the time of observation? | Log/cursor trailing by 4 minutes. |
| **Copy age/freshness** | When did the latest recovery point complete? | Snapshot finished 30 minutes ago. |
| **Restore validation** | Can it be restored and verified logically? | DR drill boots up, verifies integrity and read permissions. |
| **Availability of keys** | Can B decrypt when A is unavailable? | KMS B usable by approved DR identity. |

Example numbers are not default SLAs. An hourly periodic copy **does not satisfy a 15-minute RPO**. Conversely, near-continuous replication does not automatically deliver a **short RTO** if it takes hours to restore, unlock KMS permissions, switch DNS, and reconcile data.

### RPO/RTO for multi-component systems

If a service has a DB, object attachments, key policies, and event queues, **DB RPO cannot stand alone**. Restoring the DB at T while attachments and streams reach only T−30 minutes can leave functionality broken even with up-to-date DB rows.

**Evaluate recovery points as an application/data group**, including consistency dependencies, schema migrations, secrets, infrastructure-as-code, DNS, IAM, and serving permissions.

## 14. Async copy and the risk window when the source changes

Many cross-region copy mechanisms are **asynchronous** or batch-based. Expected scenarios to plan for:

- Source created version v20, while B only has v18.
- A deleted/restricted a contact, and B has not received that event yet.
- A copy job reports `STARTED` and times out, yet B already created partial data.
- A `DELETE` event arrives before an older `PUT`/`UPSERT` due to concurrency or replay.
- Source updates ACLs/labels while destination still allows reads under the old policy.
- A file changes after the copy was approved: the manifest points to v7, while the service reads v8.
- A job pauses due to quota/region outage; monitoring still shows the last success from days ago.

### Behavior to define for each read path

- **Unopened DR backup:** valid historical state may exist per retention, but unauthorized principals must not decrypt/read it.
- **Serving read replica:** when a sensitive-data restriction/deletion decision occurs, use **read fencing, restriction, or routing** so stale states are not returned outside policy.
- **Warehouse/reporting in B:** consumers must apply deletes/field minimization; do not assume deletion in source A automatically propagates to B.
- **Export artifact:** do not expect replication to “auto-clean”; standalone files have their own ownership/expiry.

**Do not turn `replication status=healthy` into “all versions and permissions are synchronized.”** Health may only indicate that network/workers are running; check source markers, apply/replay cursors, target versions, and restored/serving copies.

## 15. Object replication: versions, delete markers, and destination permissions

Cross-region object copying typically involves **object keys, versions, metadata/tags, ACLs, delete semantics, and lifecycle**. Exact behavior varies by provider/configuration, so designs cannot rely on assuming a “replicate all” toggle covers every condition.

### Cases to test

| Source event | Risk at destination | What to verify |
| --- | --- | --- |
| Create new object | Copy fails, lags, or uses wrong key. | Target version, checksum/size, encryption, owner, and retries. |
| Overwrite object | B retains old version or multiple versions. | Version mapping, old versions, and legal holds. |
| Delete object | Destination does not delete, creates only a delete marker, or keeps old versions. | Separate delete-propagation policy; do not infer automatically. |
| Delete a specific version | Some mechanisms do not replicate version-specific deletes. | Versions in B need authoritative lifecycle rules. |
| Change tag/label | Classification and policy may drift. | Which metadata is copied and which rules update labels. |
| Change ACL/share | B remains public or keeps broad inherited grants. | Effective permissions at both source and destination. |
| Pre-existing source objects | Replication applies only to future writes or needs backfill. | Baseline inventory and cohort coverage. |
| Encrypted/unsupported files | Copied, yet recovery cannot decrypt. | Key access, integrity, and restore tests. |
| Duplicate/dropped provider events | Same key written with wrong version or missing. | Idempotency, reconciliation, and gap reports. |

### Do not treat “deleted on A” as “delete everywhere in B immediately”

Copy B may be a **recovery snapshot that must still be retained**, unlike a live replica that must apply deletions. Clearly define **retention class and data purpose**:

- Historical DR backup: may remain until approved expiry; restrict access and reconcile after restore.
- Active/serving read copy: must enforce deletion/restriction decisions before serving data.
- Temporary export copy: when purpose ends, artifacts and links may require deletion before backup expiry.

**Object versioning aids recovery but multiplies copies containing sensitive data**; cleanup must account for version history, immutable retention, legal holds, and explicit deletion permissions.

## 16. Database snapshots, log shipping, and DR restores differ

Databases can be deployed cross-region using **snapshot copies, continuous log replication, native read replicas, or logical replication**.

| Component | Completion signal | Risk to test |
| --- | --- | --- |
| **Snapshot copy** | Recovery point confirmed/restorable by provider. | Snapshot finished copying, yet schemas/keys/attachments are out of sync. |
| **Transaction log shipping** | Logs arrive at B sufficient to apply to target point. | Missing log segment or pruned chain prevents PITR to desired time. |
| **Physical replica** | Replay marker reflects corresponding commit state. | Standby lags during failover, causing stale reads and missing deletions. |
| **Logical/CDC replica** | Consumer applied version with query verification. | Publication/filter/replica identity drops DELETEs or new fields. |
| **Cross-region managed DB** | Provider reports healthy/copied. | Role grants, parameter groups, or encryption/key rules differ from source. |
| **Recovery clone** | Restored DB starts successfully. | Immediately upon startup serves data deleted before the snapshot. |

### Technically restorable yet still not ready to serve

A restored instance may pass DB startup checks yet **fail the privacy/security gate** because:

- It contains data with deletion/restriction decisions made after the recovery point.
- Database roles/ACLs from an older snapshot are broader than current policy.
- Newer application schema versions are incompatible.
- KMS/config/network routes expose destinations outside scope.
- Search caches, event queues, or exports hold out-of-sync data/versions.

**DR success = recovering the system with correct functionality and permissions**, not just “instance running.”

## 17. Consistency when copying multiple assets across regions

An application may require a backup set consisting of:

- `orders`, `invoices`, and `customer_shipping_contact`;
- object attachments in a bucket;
- event offsets/change streams for replay;
- encryption keys or key references;
- schema migrations and configuration;
- source/target recovery points, timestamps, and checksum metadata.

### Illustrative recovery manifest

```json
{
  "copy_manifest_ref": "dr_manifest_demo_031",
  "approved_purpose_ref": "REGION_OUTAGE_RECOVERY",
  "source_region_ref": "region-a",
  "destination_region_ref": "region-b",
  "data_domains": ["ORDERS", "INVOICE", "APPROVED_ATTACHMENTS"],
  "database_recovery_ref": "db_point_demo_118",
  "object_inventory_ref": "object_set_demo_118",
  "stream_checkpoint_ref": "event_cursor_demo_118",
  "schema_version": 14,
  "encryption_policy_ref": "region_b_key_policy_v3",
  "retention_policy_ref": "approved_dr_schedule_v2",
  "copy_state": "CONTENT_VERIFIED",
  "restore_test_state": "PENDING",
  "raw_customer_values_embedded": false
}
```

Do not let `copy_state=CONTENT_VERIFIED` automatically imply `RESTORABLE` or `SERVING_ALLOWED`. These are distinct assurance levels requiring policies, tests, and reviewers.

### Consistency markers

A cursor/log position/transaction ID helps relate components by version, but is **insufficient** if object storage or event sources maintain independent ordering. Design **global checkpoints, application quiescing, or recovery coordination** when business logic requires it, and measure acceptable skew.

## 18. Retention on cross-region copies: not inherited from source by default

A common mistake is leaving copies in B with no expiration schedule while A has lifecycle rules applied. Copies require:

| Attribute | Decision |
| --- | --- |
| **Copy class** | Operational replica, PITR backup, DR snapshot, archive, export, or test copy. |
| **Retention trigger** | Snapshot created, job completed, invoice finalized, or another trigger per record type. |
| **Duration/review date** | Policy-driven with an owner, not hardcoded identically across all sources. |
| **Hold/exception** | Scoped to the exact asset/record/snapshot, with authority and review date. |
| **Delete method** | Expire object versions, prune recovery chains, drop replica resources, or cryptographic controls when appropriate. |
| **Deletion proof** | Provider resource state, version list, inventory, and verification scope. |
| **Restoration risk** | If an older copy is restored, what prevents serving deleted data? |

### Three distinct types of TTL

1. **Source data retention**: keeping a record/field for a valid purpose or obligation.
2. **Recovery point retention**: keeping a historical copy to ensure availability over an approved window.
3. **Access grant lifetime**: how long an operator/recipient is authorized to access that copy.

**Expiring a download grant does not delete a backup.** **Deleting backups early can break recovery objectives.** **Retaining a recovery snapshot under policy does not authorize using raw contacts in analytics.**

### An unowned copy is a vulnerability

When a project shuts down or regions shift, recovery copies can continue incurring costs and storing Restricted data. Establish **owner succession**, inventory reconciliation, decommission approvals, and detection of **orphaned objects/snapshots/replicas** before they become unmanaged residual copies.

## 19. Legal hold and immutable backups: separate preservation from use

A backup/snapshot may be under a **retention lock, legal/dispute hold, or anti-ransomware immutability policy**. That does not mean anyone is allowed to use the data inside it for other purposes.

- **Preservation:** keep the copy under approved conditions.
- **Access restriction:** lock down IAM, KMS, network, and restore paths.
- **Usage restriction:** do not feed into analytics/tests; do not export raw copies without purpose.
- **Hold review:** scope, owner, justification, effective/review date, and release condition.
- **When obligation ends:** delete using provider-aware lifecycle rules without missing old versions/child copies.
- **During investigation:** record evidence refs, integrity, and chain of custody; do not duplicate payloads into tickets.

**Do not use “on hold” as an excuse to keep every data copy forever**, and do not use a single-field deletion request to break an immutable backup still required for recovery. Decide according to the specific record type and policy.

## 20. Deletion propagation: when data is deleted in A, what must B do?

The answer depends on **what B is serving**.

| Destination copy type in B | When A deletes or restricts | Appropriate verification |
| --- | --- | --- |
| **Active read replica** | Apply delete/update and read-fence if lagging. | Replay marker + no stale serving within scope. |
| **Logical subscriber** | Consume DELETE/tombstone, prevent late UPSERTs. | Applied ack + query verification + ledger. |
| **Warehouse/reporting** | Delete/remove fields or transform per purpose. | Output checks on field/record versions and raw landing. |
| **Search/index/cache** | Invalidate/delete derived entries. | No snippets/chunks remaining on serving paths. |
| **Export artifact** | Revoke grants, clean up files if permitted; partners follow separate workflows. | Artifact/version/link state, recipient exceptions. |
| **Historical cross-region backup** | Retain under recovery policy; do not open serving with old state. | Retention/hold checks and restore reconciliation gate. |
| **Non-production restore** | Synthetic only or scoped exception; reconcile/delete. | Approval, expiry, data scans, and access review. |

**Delete propagation should not mean “delete every snapshot immediately.”** An approved DR copy may need to remain for recovery, but it must be **isolated from serving and required to reapply post-snapshot deletion/restriction decisions**.

### Version-aware deletion

A `DELETE v103` already processed in B must not be overwritten by a late-arriving `UPSERT v101` restoring old PII. Consumers should rely on **source-of-truth version/record key/tombstones** and an authoritative deletion ledger, rather than event timestamps alone. This applies to CDC, warehouses, cache rebuilds, and restores.

## 21. Cross-region restore and the risk of data resurrection

Suppose:

- **D0:** Source A backup is copied to B.
- **D1:** `shipping_phone` is validly deleted in A; read replicas, search, and the deletion ledger are updated.
- **D2:** Region A fails; DR restores from D0 in B.

If B opens APIs immediately after database startup, data **deleted at D1 can be served again**. Therefore, **restore reconciliation is part of the go-live condition**, not post-incident cleanup.

### Process to prevent serving stale data

```mermaid
flowchart TD
    OLD["Region B: backup before deletion"] --> ISO["Restore isolated, external serving disabled"]
    LED[("Durable deletion + restriction ledger")] --> RECON["Find decisions since recovery point"]
    ISO --> RECON
    RECON --> APPLY["Apply removals, restrictions, label and access changes"]
    APPLY --> STREAM["Reconcile CDC, cache, search, exports and streams"]
    STREAM --> TEST["Synthetic deleted-record + permission tests"]
    TEST --> GATE{"Recovery and privacy gates passed?"}
    GATE -- "No" --> BLOCK["Keep serving closed, investigate gaps"]
    BLOCK --> RECON
    GATE -- "Yes" --> OPEN["Authorized cutover to region B"]
```

**Protecting the deletion ledger:** If the ledger itself was only backed up at D0 and gets rolled back on restore, all D1 decisions disappear. A **separate durability/recovery boundary or a complete recovery mechanism for post-D0 decisions** is required, complete with identity/key/access reviews.

**If source A does not recover immediately, do not bypass the deletion ledger** merely because it is a DR event. Designing a restricted recovery path can keep the system safe while awaiting evidence, without exposing raw PII outside policy.

## 22. Failover/switchover: more than changing DNS and restoring data

A **planned switchover** can synchronize markers and verify read paths prior to cutover. An **unplanned failover** during a region A outage may leave B missing recent transactions. For sensitive data:

- Evaluate the **last copied/replayed marker** against recovery objectives and deletion/restriction state.
- Ensure **IAM, KMS, networking, service endpoints, secrets, and policies** in B match approved versions.
- Mitigate **split-brain/multi-writer conflicts**, preventing a returning region A from sending stale UPSERTs.
- Prevent background ETL/backfills from restoring deleted PII from snapshots.
- Verify **data residency/contracts** before routing new user traffic into B.
- Verify **post-failover backup/copy lifecycles**, avoiding new unowned/unexpired DR copies.
- Test **failback**: returning to A must not create shadow copies out of scope or resurrect records.

### Failback can be harder than failover

Once B has accepted new writes, copying data back to A requires determining the **new authoritative source, conflict resolution, transaction ordering, and policy scope**. Do not merge solely on `updated_at` when clock skew or differing deletion semantics exist. Reconcile the deletion ledger, permissions, and data catalog bidirectionally before returning to active-primary.

## 23. Monitoring: alerting at both source and destination

Monitor not only successful copy counts, but also:

- **Unapproved destination regions/accounts** or sudden new replication rules.
- **Sensitive classification/label drift** between source and destination.
- **Copy job failures**, retries, queue lag, stale recovery points, and missing snapshots.
- **IAM/public ACL drift** or external shares from region B.
- **Key access/decrypt failures** that surface only during restore.
- **Retention expiry backlogs** and orphaned old versions.
- **Unapplied delete/restriction events** on active replicas/warehouses.
- **RPO/RTO violations** observed in drills or real incidents.
- **Cost anomalies** tied to replication loops, versioning, or large egress.
- **Unscanned/unreadable copies** due to encryption or unsupported formats.
- **DR restore attempts** outside approved change/incident windows.
- **Unexpected restores into non-production** or real data used for testing.

### Coverage is its own metric

An audit job that has permission to list buckets in A but lacks permission to list snapshots in B will undercount copies. The conclusion must be **COVERAGE_GAP/UNKNOWN**, never claiming that no sensitive copies exist in B.

### DLP discovery at the destination

Some content can become more sensitive after transformation: workbooks with hidden sheets, PDFs with text layers/OCR, metadata containing customer names, logs containing tokens, or aggregate datasets with small groups. If B is used for analytics/sharing, **scan and classify the final artifact** with proper permissions rather than merely copying the source label and assuming all outputs stay safe.

## 24. Evidence and audit: proving what was copied

Evidence should use **metadata/opaque refs** so the audit system does not become a centralized PII store.

| Field | Purpose |
| --- | --- |
| `operation_ref`/`job_ref` | Idempotency and retry traceability. |
| `source_ref/version`, `destination_ref/version` | Exact asset and recovery point. |
| `source_region/account`, `destination_region/account` | Proof of staying within the allowlist. |
| `decision_ref/policy_version` | Under which purpose/label the copy was approved. |
| `classifications/data_domains` | Expected data categories without storing raw values. |
| `copy_method`/`state` | Snapshot, object CRR, CDC; PENDING/COPIED/VERIFIED. |
| `bytes_transferred`/`content_digest_ref` | Scoped volume/integrity signal without storing payloads. |
| `encryption_key_refs` | Key domain for restore auditing. |
| `retention/hold refs` | Retention schedule, expiry, and exception checks. |
| `last_verified_at`/`restore_test_ref` | Proves copy B works under defined conditions. |
| `deletion_reconciliation_ref` | Deletion decisions applied prior to serving. |
| `coverage_and_gaps` | Observation limitations from provider and source. |

**A hash/digest is integrity verification evidence when used in context**; it does not by itself prove the copy belongs to the right owner, is authorized for sharing, or that the snapshot restores cleanly. Protect hashes/refs as well if they can link data or infer customers.

### Do not log secret paths

Never put **raw KMS credentials, key material, signed download URLs, full object paths containing PII, or SQL parameters** into event logs. A token or bearer URL can allow downloading data simply by viewing logs; audits should use target refs and permission decisions instead of copying secrets.

## 25. Lifecycle model of a copy job

To separate actions from outcomes, use a state machine:

```mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> REVIEWING
    REVIEWING --> REJECTED: purpose/geo/scope/hold invalid
    REVIEWING --> APPROVED: owner and policy passed
    APPROVED --> COPYING
    COPYING --> PARTIAL: quota/network/key failure
    PARTIAL --> COPYING: approved idempotent retry
    COPYING --> COPIED
    COPIED --> VALIDATING
    VALIDATING --> PARTIAL: integrity/permission mismatch
    VALIDATING --> VERIFIED_CONTENT
    VERIFIED_CONTENT --> RESTORE_TEST_PENDING
    RESTORE_TEST_PENDING --> RESTORABLE: drill passed
    RESTORABLE --> ACTIVE_WITH_POLICY
    ACTIVE_WITH_POLICY --> EXPIRY_REVIEW
    EXPIRY_REVIEW --> RETAINED: valid obligation/hold
    EXPIRY_REVIEW --> DECOMMISSION_APPROVED: no remaining purpose
    DECOMMISSION_APPROVED --> DELETED_VERIFIED
    RETAINED --> EXPIRY_REVIEW: hold/retention review
    DELETED_VERIFIED --> [*]
    REJECTED --> [*]
```

**Copying does not automatically imply immediate restoration**: a backup may be `VERIFIED_CONTENT` while awaiting a drill; when assessing DR readiness, distinguish it from `RESTORABLE`. An operational replica may use a different pipeline and not wait for a backup restore drill state under the exact diagram above; adapt the state machine to the actual **copy class**.

**Do not allow automation to jump directly from `REQUESTED → DELETED_VERIFIED`** or `COPYING → RESTORABLE` on an HTTP 200. Every critical state must attach **verification scope, evidence, and an accountable owner**.

## 26. Policy-as-code: do not allow copying solely because storage permissions exist

A policy can combine **category/label, purpose, source/target, IAM identity, retention, and restore restrictions**. The YAML example below is a **design language**, not production syntax for any provider.

```yaml
cross_region_copy_policy:
  id: commerce_recovery_copy_v5
  status: APPROVED
  owner_ref: security_data_governance
  service: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION

  source:
    account_ref: commerce_prod_a
    region_ref: region-a
    asset_scope_ref: approved_recovery_group_v2

  destination:
    account_ref: isolated_dr_b
    region_ref: region-b
    allowed_purposes:
      - REGION_DISASTER_RECOVERY
    default_public_access: DENY
    allow_unapproved_external_share: false
    serve_before_restore_reconciliation: false

  classification_and_minimization:
    required:
      - trusted_asset_owner
      - verified_data_category
      - approved_purpose_and_region
      - exact_copy_manifest
      - record_type_retention_mapping
    allowed_data_domains:
      - ORDER_TRANSACTION
      - INVOICE_RECORD
      - APPROVED_RECOVERY_ATTACHMENTS
    restricted_data_review:
      - SHIPPING_CONTACT
      - SUPPORT_NOTE
    analytics_raw_export: DENY
    schema_drift: REQUIRE_REVIEW

  access_and_encryption:
    source_reader_identity_ref: scoped_backup_reader
    destination_writer_identity_ref: scoped_dr_writer
    destination_encryption_policy_ref: dr_key_policy_v3
    allow_plaintext_staging: false
    separate_restore_approval: true
    audit_key_use: true

  consistency:
    recovery_group_manifest: REQUIRED
    source_version_marker: REQUIRED
    checksum_or_integrity_validation: REQUIRED
    restore_drill_policy_ref: approved_dr_drills
    replication_lag_monitoring: REQUIRED

  retention:
    destination_schedule_ref: dr_recovery_point_schedule
    legal_hold_ref: trusted_hold_registry
    old_versions: INCLUDE_IN_LIFECYCLE_REVIEW
    immutable_lock_override: DENY
    orphan_copy_review: REQUIRED

  deletion_and_restore:
    live_replica_delete_propagation: REQUIRED
    preserve_approved_immutable_backup_window: true
    restored_data_serve_gate: APPLY_DELETION_RESTRICTION_LEDGER
    no_client_read_until_verified: true

  failure_handling:
    unknown_region_policy: DENY_AND_REVIEW
    missing_destination_key: FAIL_WITHOUT_PLAINTEXT_FALLBACK
    missing_owner_or_purpose: REQUIRE_REVIEW
    unable_to_verify_copy: MARK_PARTIAL
    unauthorized_resource_version: DENY
```

**Note:** `region_ref` and allowlists are only one part. Policies must be **enforced at both the control plane and data plane** through real checkpoints, not merely exist in a repository. Never accept arbitrary caller-supplied `purpose=DR` or `classification=PUBLIC` values to bypass approval.

### Rules and exceptions must be time-bounded

An exception for a temporary project copying Restricted data to B should specify **owner, justification, exact dataset/tenant scope, destination, expiration/review date, allowed consumers, and cleanup method**. Once an exception expires, do not treat the copy as permanently valid merely because it already exists.

## 27. Java/Spring Boot: copy orchestrator enforcing scope before execution

The following example is **architectural Java pseudocode**, not an immediately runnable implementation. It illustrates separating **evaluation → scoped copy → verification → lifecycle management**, without picking regions/fields from client requests.

```java
CopyOperationResult createApprovedRecoveryCopy(
        VerifiedWorkloadIdentity caller,
        ApprovedCopyRequest approvedRequest) {

    // ApprovedCopyRequest is created by a trusted workflow, not raw JSON.
    if (!authz.canCreateCrossRegionCopy(caller, approvedRequest.scopeRef())) {
        return CopyOperationResult.denied("UNAUTHORIZED_COPY_SCOPE");
    }

    TrustedCopyManifest manifest = manifestRegistry.loadApproved(
        approvedRequest.manifestRef(),
        approvedRequest.expectedManifestVersion()
    );
    if (manifest == null || !manifest.isActive()) {
        return CopyOperationResult.needsReview("UNKNOWN_MANIFEST_VERSION");
    }

    GeoAndPurposeDecision decision = copyPolicy.evaluate(
        caller,
        manifest.dataCategories(),
        manifest.recordTypes(),
        manifest.purposeRef(),
        manifest.sourceRegionRef(),
        manifest.destinationRegionRef(),
        manifest.destinationAccountRef()
    );
    if (!decision.isPermit()) {
        return CopyOperationResult.denied(decision.reasonCode());
    }

    // Recheck source identity/version at the source boundary.
    VersionedSource source = sourceCatalog.resolveExact(
        manifest.sourceAssetRef(), manifest.sourceVersionRef()
    );
    if (source == null) {
        return CopyOperationResult.partial("SOURCE_VERSION_UNAVAILABLE");
    }

    DestinationKeyPolicy keyPolicy = kmsPolicyRegistry.resolveForDestination(
        manifest.destinationAccountRef(),
        manifest.destinationRegionRef(),
        manifest.encryptionPolicyRef()
    );
    if (keyPolicy == null || !keyPolicy.isApprovedFor(caller, manifest)) {
        return CopyOperationResult.denied("DESTINATION_KEY_POLICY_INVALID");
    }

    CopyJob job = operationStore.createIdempotent(
        approvedRequest.operationRef(),
        manifest.reference(),
        source.versionRef(),
        manifest.destinationRef()
    );

    // The adapter enforces exact destination and encrypted transfer.
    ProviderCopyOutcome outcome = copyAdapter.copyScoped(
        job.reference(),
        source.opaqueResourceRef(),
        source.versionRef(),
        manifest.destinationRef(),
        keyPolicy.reference(),
        decision.scopedActionGrant()
    );

    // Provider success is only the start of validation.
    VerificationReport report = copyVerifier.validate(
        outcome.providerJobRef(),
        manifest.expectedIntegrityRefs(),
        manifest.expectedDataClassification(),
        manifest.destinationAccessPolicyRef()
    );

    operationStore.recordMinimalEvidence(
        job.reference(),
        report.result(),
        report.coverageAndLimitations()
    );

    return report.contentAndAccessVerified()
        ? CopyOperationResult.copiedAndValidated(job.reference())
        : CopyOperationResult.partial(job.reference());
}
```

### Additions needed for a real implementation

1. `VerifiedWorkloadIdentity` and `ApprovedCopyRequest` must come from trusted IAM/approval workflows, not self-declared fields.
2. `manifest.sourceVersionRef()` and `destinationRef()` require **exact resource IDs**, region/account scope, and concurrency guards—not just bucket names.
3. `copyAdapter` must distinguish **copy job accepted** from **content transferred**, return timeout/partial states, and never silently fall back to plaintext storage.
4. Encryption/key semantics vary by provider: you may need `decrypt+reencrypt`, key grants, copying the snapshot before re-encrypting, or specialized APIs.
5. `expectedIntegrityRefs` must be generated/checked from a trusted source; digests do not replace restore consistency validation.
6. `copyVerifier` should verify **classification, destination IAM, public access, retention/hold, and version**, not just byte counts.
7. `copiedAndValidated` **is not yet RESTORABLE**; actual restore drills and key/permission recovery are still needed.
8. `operationStore` should hold only opaque refs/decisions/results, never full customer payloads, bearer links, or secrets.
9. Retries/idempotency, quotas/rate limits, cancellation, partial destination cleanup, and event ordering are required.
10. If source/target versions change before execution, revalidate or require new approval; never copy `latest` outside the manifest.
11. `DELETE_DESTINATION_COPY` and `RESTORE_AND_SERVE` permissions must be separated from the writer identity.
12. A read-only copy worker does not replace authorities authorized to decide **record retention**, **geo-policy**, or **external disclosure**.

## 28. PostgreSQL: illustrative schema for cross-region copy governance

A system can store **metadata about copy authorization and permissions** without storing payloads. The SQL sample below omits full production constraints and does not target a specific provider directly.

```sql
CREATE TABLE cross_region_copy_registry (
    copy_ref UUID PRIMARY KEY,
    source_asset_ref TEXT NOT NULL,
    source_version_ref TEXT NOT NULL,
    source_account_ref TEXT NOT NULL,
    source_region_ref TEXT NOT NULL,
    destination_asset_ref TEXT NOT NULL,
    destination_account_ref TEXT NOT NULL,
    destination_region_ref TEXT NOT NULL,
    copy_class TEXT NOT NULL CHECK (
        copy_class IN ('BACKUP','SNAPSHOT','REPLICA',
                       'DERIVED_DATASET','EXPORT')
    ),
    classification_ref TEXT NOT NULL,
    approved_purpose_ref TEXT NOT NULL,
    approval_ref TEXT NOT NULL,
    policy_version BIGINT NOT NULL,
    retention_policy_ref TEXT NOT NULL,
    encryption_policy_ref TEXT NOT NULL,
    owner_ref TEXT NOT NULL,
    copy_state TEXT NOT NULL CHECK (
        copy_state IN ('REQUESTED','REVIEWING','REJECTED',
                       'APPROVED','COPYING','PARTIAL','COPIED',
                       'VALIDATING','VERIFIED_CONTENT',
                       'RESTORE_TEST_PENDING','RESTORABLE',
                       'ACTIVE_WITH_POLICY','EXPIRY_REVIEW','RETAINED',
                       'DECOMMISSION_APPROVED','DELETED_VERIFIED')
    ),
    provider_job_ref TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    last_verified_at TIMESTAMPTZ
);

CREATE TABLE copy_verification_events (
    event_ref UUID PRIMARY KEY,
    copy_ref UUID NOT NULL
        REFERENCES cross_region_copy_registry(copy_ref),
    verification_kind TEXT NOT NULL,
    target_version_ref TEXT,
    outcome TEXT NOT NULL CHECK (
        outcome IN ('PASS','FAIL','PARTIAL','UNOBSERVABLE')
    ),
    evidence_ref TEXT,
    verified_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX cross_region_copy_by_target
    ON cross_region_copy_registry (
        destination_region_ref, destination_account_ref, copy_state
    );
```

**Limitations to address:**

- The tables do not yet model tenant-level scope, row-level security, many-to-many source/target versions, hold decision history, policy transitions, billing, or ownership transfers.
- Indexes/unique constraints and idempotency are needed for `source/destination/version/job` with real semantics, not just UUIDs.
- If the provider copies a version multiple times, use a manifest–versions relation rather than overwriting `source_version_ref`.
- `copy_state` needs **state transition guards and auditing** so admins cannot arbitrarily set `DELETED_VERIFIED`.
- Metadata can contain customer info inside object paths; use opaque refs or apply access review/retention.
- Having a `RESTORABLE` row does not replace an actual **restore drill** under DR conditions.
- Never use this registry table to automatically delete databases/snapshots without owner/hold/DR dependency confirmation.

### A source–destination inventory query by policy

```sql
-- Reads copy metadata only; returns no source payloads.
SELECT
    destination_region_ref,
    copy_class,
    copy_state,
    COUNT(*) AS registered_copies
FROM cross_region_copy_registry
WHERE approved_purpose_ref = :approved_purpose
GROUP BY destination_region_ref, copy_class, copy_state
ORDER BY destination_region_ref, copy_class, copy_state;
```

A report based on `registered_copies` does not prove the inventory covers **every snapshot/replica in the cloud**; reconcile against provider inventory/IAM within authorized permissions and scope.

## 29. Idempotency, retries, and partial copies

A copy job can **fail at the client** while **succeeding at the provider**. Retrying with a new ID can leave region B holding 3 equivalent snapshots with no owner or retention.

### Principles

- Use `operation_ref`, exact source version, target account/region/resource, and manifest version.
- On retry, **query the provider job status first** rather than immediately creating a new copy.
- Use provider idempotency/conditional writes where supported; otherwise reconcile via manifest and target inventory.
- When copying multiple assets, a **partial recovery group** can occur: the DB snapshot arrived in B while the attachment bucket is incomplete.
- A partial copy **is not restorable**; preserve evidence and handle/cancel/clean up per approved policy.
- Never open traffic/analytics on half a dataset just because copy job reporting succeeded.
- When the source version changes, never silently replace `v17` with `latest` without updating the approval/consistency point.
- Destination cleanup may encounter immutable locks/holds, requiring a reason/status rather than endless delete retries.
- Never let a retry fall back to **writing temporary plaintext** outside the allowlist.
- Assign an owner/SLA to `PARTIAL` and `UNKNOWN` states rather than counting them as copied and verified.

### Divergent state across layers

```text
ORCHESTRATOR:  COPY_REQUESTED
PROVIDER:      TRANSFER_STARTED
DESTINATION:   OBJECT_VERSION_CREATED
VERIFIER:      CONTENT_PARTIAL
RECOVERY:      NOT_TESTED
DELETION:      NOT_APPLICABLE_YET
RESULT:        PARTIAL; do not mark RESTORABLE
```

Differences must remain visible rather than being “normalized” into a single `is_success=true` boolean.

## 30. Cost and carbon/operational footprint: what impact does minimization have?

Cross-region copies can generate costs across:

- **Network egress / inter-region transfer** per provider pricing.
- **Storage and multiple versions/snapshots**, including historical objects or incremental dependencies.
- **KMS/key requests** and cryptographic operations.
- **API GET/LIST/PUT calls, replication workers, logs, and metadata scans**.
- **Restore drills**, temporary compute/IO, network routing, and DR standby.
- **Audit/monitoring/backup metadata**.
- **Excessive retention** or orphaned replicas.
- **Failures/retries/backfills** creating duplicate copies and redundant storage.

### Mental model, not a price quote

```text
monthly_cross_region_footprint =
    billed_destination_storage_and_versions
  + billed_transfer_and_retries
  + provider_operations_and_key_usage
  + restore_validation_cost
  + monitoring_audit_and_retained_artifacts
```

Do not simply multiply full backup size by snapshot count when the provider uses incremental/shared blocks; **actual costs depend on billed metrics and copy class**. Cost optimization must respect **recovery objectives and approved retention**, avoiding deletion of required DR data to shrink a short-term cost dashboard.

### Options for reducing redundancy

- Minimize fields in reporting; avoid transferring raw PII out of purpose.
- Do not replicate rebuildable caches/indexes if the DR plan can rebuild them within RTO.
- Use retention tiers aligned with recovery requirements and dependencies.
- Eliminate duplicate retries and shadow exports.
- Decommission finished project copies after ownership/hold review.
- Move data minimization upstream into producers/ETL rather than endlessly creating and deleting excess files.
- Track growth by label, record type, tenant, and region using minimal metadata.

**Carbon/energy usage** varies by infrastructure and provider; do not extrapolate specific emissions from copied gigabytes without a proper measurement methodology.

## 31. Negative tests: verifying geo-boundaries, permissions, keys, and lifecycles

Test using **synthetic records and snapshots**; avoid real production data. Assert **actual permissions and outcomes**, not merely that an API returned success.

| Scenario | Simulated input/fault | Mandatory outcome |
| --- | --- | --- |
| **Unapproved region** | Copy Restricted data to a region outside the allowlist. | Deny prior to copy and audit the reason. |
| **Unknown geographic policy** | Asset carries a new unreviewed label. | Require review/deny; never default to PUBLIC. |
| **Wrong cross-account role** | Destination is a personal account or unknown external tenant. | Deny; never pick a fallback destination. |
| **Misleading region name** | Caller provides an alias instead of a trusted resource region ID. | Resolve/validate trusted region; distrust self-declared names. |
| **Missing owner/purpose** | Snapshot lacks owner or justification. | Do not auto-copy; queue for review. |
| **Incorrect data label** | Source tagged INTERNAL yet contains Restricted contacts. | Discovery/owner review; do not downgrade classification in B. |
| **Excess analytics fields** | ETL `SELECT *` includes `shipping_phone`. | Output allowlist blocks excess fields from transfer. |
| **Tenant isolation** | Operator A attempts to restore tenant B's data. | Deny scoped access and leak no metadata. |
| **Public ACL at destination** | Copy job creates object in B with external share. | Fail verification, block grant, contain. |
| **Destination key missing** | KMS B unavailable. | Copy fails/partial; no plaintext fallback. |
| **Wrong key scope** | DR identity can decrypt every tenant. | Least-privilege/approval review. |
| **Key destroyed early** | Shared key deleted before recovery retention ends. | Prevent recoverability loss; destructive guard. |
| **Key unusable in DR** | Region A outage and B cannot unwrap keys. | Restore drill fails; do not mark restorable. |
| **Transfer interrupted** | Partial bytes or missing objects copied. | Validate manifest, PARTIAL, no serving. |
| **Provider retry duplicate** | Orchestrator times out while provider created copy. | Reconcile/idempotent; no orphaned duplicates. |
| **Wrong source version** | Manifest expects v17 while file became v18. | Expected-version guard; do not copy `latest` arbitrarily. |
| **Schema change** | DB adds a new sensitive column. | Contract/purpose review before replicating/reporting. |
| **Multi-asset mismatch** | DB copied at T, attachments at T−30 min. | Recovery consistency check fails/flags. |
| **Replication lag** | B has not yet received deletion D1. | Do not return old contacts via read paths. |
| **Object delete marker** | Deleted in A while B retains old versions. | Report exact disposition semantics; separate cleanup/retention. |
| **Retention mismatch** | Lifecycle in B exceeds DR policy. | Drift alert, approved cleanup plan. |
| **Immutable hold** | Worker tries to delete snapshot under hold. | Reject destructive delete; owner/legal review. |
| **Orphaned copy** | Project closed while snapshot in B remains. | Inventory owner escalation; do not silently retain. |
| **Restore pre-deletion** | Snapshot D0, deletion D1, restore D2. | Reapply ledger before serving in B. |
| **Ledger restored stale** | Ledger itself rolled back to D0. | Detect missing post-snapshot decisions; keep gate closed. |
| **Old event replay** | UPSERT v98 arrives after DELETE v100. | Tombstone/version guard prevents resurrection. |
| **Failover permissions** | Role in B broader than A or stale ACL from snapshot. | Access review/gate; no raw serving. |
| **Failback conflict** | A returns with older writes after B was active. | Authorized merge/ordering; do not overwrite deleted state. |
| **Cross-border remote access** | Support outside approved processors accesses B. | Evaluate recipient/location/access, not just bucket region. |
| **Control-plane metadata drift** | Provider audits/logs stored in another region. | Coverage/geo-policy review; do not claim guaranteed residency. |
| **Log secret leak** | Signed URL/KMS token appears in trace. | Reject log content; metadata-only audit. |
| **Hidden Office content** | XLSX export contains hidden PII sheet. | Scan final artifact within scope. |
| **Snapshot used for dev** | DR copy mounted in staging. | Deny/isolated exception workflow; synthetic default. |
| **Cleanup wrong instance** | Lifecycle targets primary instead of DR copy. | Exact resource/account/region guard. |
| **DR cold standby** | No read traffic, triggering delete proposal. | DR owner reviews keeping if needed for RPO/RTO. |
| **Unknown provider coverage** | Connector cannot list snapshots in B. | UNKNOWN; do not report zero copies. |
| **Access link expired** | Grant expires while file still exists. | Do not mark artifact deleted; follow retention. |
| **Restore without validation** | DB boots while attachments are missing. | Not RESTORABLE until group validation passes. |
| **Source corruption replicated** | Corruption from A spreads immediately to B. | Independent recovery backup/restore path remains valid. |
| **Disaster simulation** | Region A completely unavailable. | Run DR from B with KMS, IAM, deleted-record gates, and measured RTO. |

### Invariants to protect

```text
A. Cross-region copies require approved scope, purpose and destination.
B. Classification and restrictions cannot be silently lowered at B.
C. A copy service does not gain blanket decrypt, export and delete powers.
D. Copy completion is not the same as restore-tested recovery readiness.
E. Replication does not automatically replace independent recovery points.
F. Every active serving copy enforces current deletion/restriction decisions.
G. Backup retention and legal holds govern historical recovery copies.
H. No restore exposes records deleted after the recovery snapshot.
I. A destination unknown to inventory is not assumed to contain no data.
J. Copy metadata, telemetry and evidence never require raw customer payloads.
K. Source and destination versions/keys must be checked before approval and use.
L. Decommission cannot remove a needed cold DR asset without review.
M. A failback cannot resurrect stale PII from the previously failed region.
N. Unverified provider states remain PARTIAL/UNKNOWN with an accountable owner.
```

## 32. Tabletop: questions when region A disappears

A tabletop exercise may simulate:

1. Region A completely fails right after B's latest backup is created.
2. Data in `shipping_contact` was validly deleted **after** B's recovery point.
3. Key management in A is unavailable, and DR key B only grants access to an old workload identity.
4. A migration altered A's schema, while B's backup metadata has not updated.
5. Search indexes in B hold snippets and previews built from deleted data.
6. A DR operator wants to turn on the API immediately to meet RTO before reconciling the deletion ledger.
7. `orders` restores, but attachments and event offsets do not align.
8. Account B still has an erroneously granted `READ_ALL_CUSTOMERS` role from last month.
9. Backups in B contain an object version under legal hold that must not be deleted.
10. After failover, A recovers and wants to sync writes from B for failback.

**Test questions:** Who authorizes serving in B; can keys/roles/geo-policies be verified without A; where does post-snapshot deletion state live; who validates consistency; is there a temporary aggregate/minimal-data serving mode while source consistency is unresolved; how will failback avoid resurrection; how will unverified gaps be reported?

**Tabletops vs. integration tests:** tabletops test authority and coordination, whereas integration/restore drills must actually exercise copying, decrypting, restoring, logs/cursors, sources of truth, and read paths. Use synthetic data to avoid introducing new risk.

## 33. Case study: the DR copy in region B holds more data than its purpose

**Hypothetical scenario:** A multi-tenant commerce platform runs production in `region-a`, a DR account in `region-b`, and a reporting system in region B. Data includes `orders`, `invoice_records`, `shipment_contacts`, `support_tickets`, object attachments, event/CDC streams, logs, and a warehouse.

**Approved business requirements:**

- When region A goes down, the organization must be able to recover **essential transactions/invoices and attachments** within internal RPO/RTO.
- Reporting in B only needs **daily revenue by region and order counts**, not raw contacts.
- Some invoices are under hold; delivery contacts have different retention from invoices.
- DR backups must be encrypted, IAM-isolated from account A, and inaccessible to regular users by default.
- Each data copy has an owner, policy/exception, deletion path, and restore-verification evidence.

### What the audit discovered

1. Backup copy jobs A → B are configured and report daily success, yet **no restore drill** has verified keys and attachment dependencies.
2. BI datasets in B are built from `SELECT * FROM orders`, including `delivery_phone` and `delivery_address`.
3. Region B has an object bucket holding exports whose legacy ACL grants access to a broader engineering group than region A.
4. One snapshot in B has **undefined retention**; the project creator left the team.
5. The copy job uses a single service identity permitted to **read source, write B, decrypt, and delete backups**.
6. When A deleted phone numbers under decision D1, analytics in B **did not process DELETEs** because the CDC sink only handles inserts.
7. A D0 DR copy was restored into a sandbox without applying the **D1 deletion ledger**, causing deleted data to reappear.
8. An XLSX file generated in B contains a **hidden sheet with contacts**, even though the visible report shows only revenue.
9. A 1 TB copy reported completed, yet restoring lacked object attachments from the same checkpoint.
10. A proposal suggested deleting “every snapshot in B with no access for 90 days,” inadvertently targeting **cold DR recovery points**.

### Data map

```mermaid
flowchart LR
    O["Order API / fulfilment"] --> DB[("Region A: order DB")]
    DB --> INV[("Invoice records")]
    DB --> DR[("Region B: isolated DR backup")]
    DB --> CDC["CDC / ETL"]
    CDC --> DW[("Region B: analytics raw landing")]
    DW --> REP["Report XLSX / BI exports"]
    O --> ATT[("Region A: attachments")]
    ATT --> BATT[("Region B: recovery attachment copy")]
    DB --> DEL["Deletion + restriction ledger"]
    DEL --> DR
    DEL --> DW
    DR --> REST["Isolated restore + serving gate"]
    BATT --> REST
```

The diagram depicts the **intended governance paths**, not an assertion that every connection/consumer is already implemented properly; reconcile against provider inventories and data contracts.

### Learner tasks

1. Distinguish the three goals—**DR backup, read replica, and analytics export**; which require raw rows and which only need aggregates?
2. Build a **classification/field-purpose matrix** for invoices, shipping contacts, support notes, and transaction data.
3. Design a **cross-region policy** restricting source/destination accounts, regions, data domains, recipients, IAM, and keys.
4. Explain why **replication success ≠ recoverability**, and specify which consistency/KMS tests are required.
5. Propose how to split service identities for reading A, writing B, restoring, and cleanup.
6. Explain why **data residency** cannot be inferred from region names alone, and list auxiliary data that must be reviewed.
7. Audit source/target labels and effective ACLs in B; remediate overly broad engineering group permissions.
8. Trace the **phone/address** paths across CDC/raw landing/exports/hidden sheets and identify where cleanup is needed.
9. Propose a **field allowlist** for the revenue report; consider small-group re-identification risk.
10. Design **restore reconciliation** so data deleted at D1 is never served when restoring backup D0.
11. Write a lifecycle policy for historical DR backups separated from live analytics copies.
12. Draft a runbook for evaluating **orphaned snapshots** without accidentally deleting cold DR assets.
13. Define copy evidence and how `COPIED`, `VERIFIED_CONTENT`, `RESTORABLE`, and `SERVING_ALLOWED` differ.
14. Propose KPIs for replication lag, recovery testing, IAM drift, unapproved regions, data minimization, and retention.
15. Design at least 10 negative tests covering geo-policy, keys, stale copies, hidden content, legal holds, and failover.

### Reference solution guide

| Finding | Remediation | Required evidence |
| --- | --- | --- |
| BI ingests all of `orders` | Update data contract to daily aggregates and drop contacts; handle legacy raw landing per policy. | Output schema, final artifact scan, field minimization tests. |
| Broad destination ACL | Revoke mis-scoped permissions in B; inspect external/public/inherited grants. | Effective-permission tests and audit refs, not just ticket closure. |
| Unowned snapshot | Trace DR dependencies/successor owner, retention, and holds; decommission only after review. | Inventory/topology/approval and provider state. |
| Over-privileged service account | Split read/write/restore/delete, narrow KMS grants, apply JIT/SoD. | Effective IAM/KMS permission tests. |
| Delete D1 missing from BI | Add CDC deletes/tombstones, authoritative ledger, anti-replay, and reconciliation. | Applied version + query verification. |
| Restore D0 resurrects D1 | Isolated restore, reapply deletion/permission changes, test before serving. | Ledger cursor, synthetic tests, and cutover approval. |
| XLSX hidden sheet | Inspect final artifacts, strip hidden data, address prior shared copies. | Scanner/parser report covering worksheets/metadata. |
| Missing attachments | Align recovery group/checkpoint, fix copy job, execute DR drill. | Restore consistency and functional integrity. |
| Unknown if B key works | Verify key policy and decrypt/restore in B while A is unavailable. | Drill run under scoped DR identity. |
| Copy cost rising | Eliminate raw reporting feeds, curb retries/duplicates, review retention. | Billed usage + copy inventory without hurting RPO/RTO. |

**Target outcome:** The architecture preserves **sufficient backups for recovery and active obligations**, without turning DR into an out-of-purpose PII access channel; analytics retains only necessary outputs; each copy maintains distinct IAM/KMS/retention; deleted data is not re-served upon restore; and unverified copies are never falsely labeled successful.

## 34. Runbook: stopping replication and deleting unneeded cross-region copies

When an analytics project or DR policy changes, **deleting a copy in B** must be orchestrated differently from deleting a record in source A.

### Phase A — confirm eligibility

1. Identify exact `copy_ref`, destination account/region/resource ID, version, and owner.
2. Determine the **copy class**: backup recovery, live replica, CDC dataset, export, or test clone.
3. Verify **remaining purpose**, consumers, contracts, retention, and legal/dispute holds.
4. If used for DR/HA, assess the **recovery plan, RPO/RTO, and alternative recovery options**.
5. Check whether the copy has **child replicas, dependent snapshots, object versions, keys, or PITR chains**.
6. Inventory **access grants, links, applications, BI jobs, and data pipelines** reading from it.
7. Choose the approved disposition: delete, restrict, archive, expire on schedule, or retain with a deadline.
8. Record approval/change ticket, expected version, operator JIT scope, and rollback/availability plan.

### Phase B — block recreation and revoke access

1. Stop/update **producer replication/ETL/exports**, otherwise files will reappear after deletion.
2. Cut over read traffic or wait for consumers to stop depending on it per a tested plan.
3. Close external shares and narrow IAM/KMS grants **per exact resource**; avoid destroying shared keys protecting valid assets.
4. If the copy must remain for evidence/holds, **do not delete**; transition to restricted retention.
5. Re-verify target identity/version immediately before destructive deletion.
6. Execute via provider control plane with idempotency; log provider job refs and intermediate states.

### Phase C — verify and close

1. Query provider inventory to verify resource/version per true semantics: deleted, pending, partial, or retained.
2. Inspect **old versions, snapshots, derived exports, child copies, recovery points, and replication slots** if applicable.
3. Verify **serving paths/endpoints** no longer grant out-of-purpose access.
4. Reconcile **continuing costs**, without using billing alone as proof of physical erasure.
5. Update data catalog/lineage, owner registry, retention schedule, restore plan, and exception history.
6. Record **validly retained or unverifiable copies**, accountable owners, and review dates.
7. Close as `DELETED_VERIFIED` **only within the verified scope**; never claim global deletion everywhere.
8. Run regression checks so old producers do not recreate region B artifacts.

### Do not use broad destructive commands

Examples like `delete-all-snapshots-in-region-b` or `destroy-shared-kms-key` carry massive blast radii and can destroy DR/retention. Runbooks require **exact resource allowlists, dry-run/impact previews, approvals, and provider-specific ordering**—never scripts that bulk-delete by name patterns.

## 35. Hands-on exercises

### Exercise A — RPO/RTO and recovery ordering

An enterprise requires a short internal RPO yet copies snapshots only hourly. It also has a near-real-time DB replica without copying file attachments. Evaluate whether the goal is met and design a **recovery group test**. **Hint:** consistency across DB/objects/events, restore time, key availability, and serving permissions are separate concerns.

### Exercise B — Does a different region always mean cross-border data transfer?

Two regions sit inside the same country according to provider documentation, yet out-of-country operators hold restore privileges and audit/telemetry data is stored elsewhere. List what legal/compliance must verify before concluding. **Hint:** payload location, metadata, keys, access, contracts, controller/processor roles, and data types.

### Exercise C — Source deleted while backup B remains

A contact was deleted in A per policy, while an older backup in B still holds the field. Should every backup in B be deleted immediately? **Hint:** distinguish serving/live replicas from recovery history, holds/retention, and restore reconciliation.

### Exercise D — Over-privileged DR role

A service account can create, read, decrypt, and delete backups in both A and B. Design principals, key grants, and approval scopes so a compromised account cannot simultaneously wipe recovery history or export raw data across all tenants.

### Exercise E — Copy succeeded but DR drill failed

DB snapshot B is reported successful by the provider, yet restoration fails due to missing KMS permissions and an unarrived attachment object. Determine workflow state, evidence, root cause, owner, and recurrence prevention.

### Exercise F — Orphaned copy

A shut-down project still has multiple versions in B, and its owner left the company. Propose a workflow to identify data classification, DR dependencies, retained snapshots, contracts, holds, and safe decommission options without relying purely on “no traffic.”

### Quick-check questions

1. Is cross-region copy always a cross-border transfer?
2. How does Multi-AZ differ from cross-region?
3. How do replication and backup differ during source corruption?
4. Why does encryption at rest not automatically authorize using data out of purpose?
5. Can KMS key B be unusable even if snapshot B is intact?
6. How does `COPY_COMPLETE` differ from `RESTORABLE`?
7. How do RPO and RTO differ?
8. Why do DBs and attachments need compatible recovery checkpoints?
9. Why must B's retention not default to unlimited?
10. Does a delete marker in A automatically delete old versions in B?
11. When must B apply deletions immediately versus via restore reconciliation?
12. Why is read-replica lag in B problematic right after A deletes PII?
13. How can deleted data be resurrected after failover?
14. Why is data residency more than just bucket location?
15. How can flawed copy-job retries multiply costs and PII?
16. Why does inventory/audit metadata also need classification?
17. What is the link between `SELECT *` and exceeding data minimization in analytics copies?
18. Why must orphaned-snapshot deletion check cold standby/DR?
19. Do expired download links and downloaded files share the same lifecycle?
20. How do you prove the right copy was decommissioned without deleting primary?

**General hint:** Every answer should address **data purpose, source/target geography, category/label, identity/key boundary, recovery need, deletion/retention path, evidence, and unknowns**.

## 36. Anti-patterns in cross-region copy

**“Choosing region B is enough for data residency compliance.”** You must evaluate processing/remote access, metadata, logs, key policies, and applicable obligations; a region is not by itself legal certification.

**“Encryption is on, so copy all fields.”** Encryption does not legitimize out-of-purpose collection, storage, or sharing.

**“Enabling replication gives an independent backup.”** Accidental deletes/corruption propagate along the stream; independent recovery points and verified recoverability are needed.

**“Provider copy success means DR will definitely work.”** Snapshots may lack keys, attachments, or schema/consistency dependencies.

**“Multi-AZ equals cross-region.”** These belong to different failure domains under provider definitions.

**“Read-only in region B cannot leak PII.”** SELECT/restore/export can expose data if IAM or APIs are overly broad.

**“Keep all B backups forever to be safe.”** Increases retention risk, cost, and orphaned copies.

**“Whenever source deletes, immediately delete all immutable DR snapshots.”** Can break recovery chains and holds; provider-aware retention plus restore gates are needed.

**“Deleted on A means unreadable from B.”** Replica B may lag, or an independent copy or older backup may exist.

**“Emitting a delete event means all consumers applied it.”** CDC, indexes, warehouses, and caches have separate acks and semantics.

**“Region B shares the source key, so it can still decrypt when A is out.”** Verify key policies and actual recoverability.

**“Destroying a shared key is how to delete one customer.”** The key may protect many valid records and have backups/escrow.

**“Expired download link means the artifact is deleted.”** Files/versions/snapshots or recipient-downloaded copies may still exist.

**“Any source version suffices for DR.”** Databases, objects, and event checkpoints may misalign, breaking business data.

**“Zero traffic for 90 days means delete the read replica.”** A cold DR standby may go unused until disaster strikes.

**“Just copy the data; IAM/labels will match source automatically.”** Target trust boundaries and effective permissions must be verified independently.

**“Retry the copy with a new ID to be sure.”** Can create multiple versions lacking owners/retention.

**“DLP reported nothing, so B has no PII.”** The connector may lack scan access or decryption ability at the target.

**“No need to scan final exports because the source is labeled.”** Hidden worksheets, PDF/OCR, logs, and output transforms can add data.

**“Once DB restores, open the API immediately.”** Deletion/restriction ledger, grants, keys, schemas, caches, and recovery-group checks are required first.

**“New copies in B do not need their own deletion policy.”** They need retention, exceptions, owners, and full-lifecycle handling.

**“Delete snapshots first to save money, then assess DR later.”** Never trade availability and retention obligations without reviewing dependencies.

## 37. Implementation checklist for cross-region copy

- [ ] Copying purpose is approved: specific DR, availability, backup, report, or archive need.
- [ ] Cross-region, cross-AZ, and cross-border/data residency are clearly distinguished.
- [ ] Inventory/owners exist for source–destination assets, accounts, regions, tenants, versions, and copy classes.
- [ ] Approved geo-boundary/purpose/data-category policies come from authoritative sources.
- [ ] Callers cannot self-declare `approved=true`, labels, regions, or destinations to bypass checks.
- [ ] Related data plane, control plane, metadata, logs, telemetry, keys, and remote access are mapped.
- [ ] Recipients/processors/contracts are evaluated per applicable rules; legal status is not inferred from region names.
- [ ] Source is classified and schemas/fields/record types to transfer are reviewed.
- [ ] Analytics outputs are minimized; raw phone/address fields are not transferred merely because source holds them.
- [ ] For DR, scope is reviewed so consistency and recoverability remain intact.
- [ ] Source–destination use separate IAM roles/resource conditions, least-privilege service identities, and separation of duties.
- [ ] Copy, decrypt, restore, raw view, export, retention modification, and delete permissions are separated.
- [ ] Destinations are private by default without public ACLs or unauthenticated links.
- [ ] TLS/transport and encryption at rest/backup match service, key policy, and region rules.
- [ ] Keys in region B are usable during a region A outage per tested restore runbooks.
- [ ] No plaintext temp/file staging occurs outside approved boundaries.
- [ ] Copy manifests preserve exact source/target versions, recovery groups, and consistency checkpoints.
- [ ] Checksum/integrity verification is not confused with functional restore validation.
- [ ] RPO/RTO and replication lag are measured system-wide across DB/object/event dependencies.
- [ ] Object versioning, delete markers, pre-existing source objects, and copy backfills are tested in practice.
- [ ] Physical/logical replication or CDC handles UPDATE/DELETE per policy when B is serving.
- [ ] Read fences or restrictions protect sensitive data while region B lags.
- [ ] Historical backups follow recovery retention/holds without automatically serving stale raw records.
- [ ] Restore reconciliation applies post-snapshot deletion/permission/label changes before cutover.
- [ ] The deletion ledger has durability/recovery independent of recovery-point rollbacks.
- [ ] Analytics/warehouse/raw landing/search/cache/preview/exports have separate lifecycles and owners.
- [ ] Record-type and field retention distinguish contacts, invoices, support notes, logs, and export artifacts.
- [ ] Legacy object/snapshot versions and retained legal holds are reviewed within exact scope.
- [ ] Non-production defaults to synthetic data; raw DR backups are not routine test data.
- [ ] Copy jobs enforce idempotency/expected versions so retries do not create shadow duplicates.
- [ ] Partial copies are tracked and never marked RESTORABLE until manifests/keys/validations pass.
- [ ] DR drills verify actual restore, application consistency, access controls, and zero data resurrection.
- [ ] Failover/failback include guards against split-brain, stale writes, and policy drift.
- [ ] Alerts monitor unapproved regions/accounts, public ACLs, over-privileged IAM/KMS, copy lag, and schema drift.
- [ ] Inventory reconciliation detects orphaned snapshots/replicas/exports.
- [ ] Lifecycle cleanup reviews DR dependencies, immutable snapshots, holds, and key scopes before deletion.
- [ ] Decommission targets only the exact destination resource/account/region/version without touching primary.
- [ ] Decommission is verified via provider inventory, endpoints, versions, child copies, and residual backups.
- [ ] Cost reviews rely on actual billed usage without trading off RPO/RTO or valid retention.
- [ ] Audits/findings store metadata/opaque refs without raw PII, bearer URLs, secrets, or key material.
- [ ] Negative tests cover wrong destination, missing key, partial copy, stale delete, restore, permissions, and drift.
- [ ] Owners, SLAs, and follow-up actions are assigned for PARTIAL/UNKNOWN/unobservable copies.
- [ ] Completion claims state clear scope rather than saying “deleted everywhere” when copies/backups/recipients remain unverified.
- [ ] Technical completion of articles/configurations does not replace legal approvals or Content QA in other workflows.

## 38. Summary

**Cross-region copy** is simultaneously a **scoped data-copying and processing decision** and a **recovery and availability strategy**. It must be designed alongside **classification, data minimization, approved region/account boundaries, IAM, key management, encryption, consistency, RPO/RTO, lifecycle, deletion/hold rules, and data lineage**. Do not turn a destination region into a raw PII warehouse merely because storage replication is easy to enable and inexpensive.

A strong operational program separates **source commit, copy accepted, content verified, restore tested, serving permitted, and disposition verified**. Actively serving copies must apply relevant permission/deletion updates; historical backups have distinct retention/holds yet **must never re-serve deleted data** upon restoration. Cleaning up out-of-purpose copies requires checking DR dependencies, versions, keys, IAM, and accounts/regions prior to destruction.

**The ultimate goal is not “more remote-region copies equals safer,”** but rather **creating only the right copies for approved purposes, in permitted locations, carrying just enough data, genuinely recoverable, protected and retired on clear lifecycles—while candidly reporting both what has been verified and what remains unverified**.
