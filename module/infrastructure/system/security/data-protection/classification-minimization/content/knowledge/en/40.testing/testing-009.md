# Test Backup Copy: Testing Backups by Classification, Minimization, and Recovery Permissions

**Test backup copy** is the deliberate **inspection of every individual data backup copy**—from creation, transport, encryption, authorization, retention, and replication through restoration—to verify both **accurate business recoverability** and **that data-protection policies are not bypassed**. A backup file with a valid checksum is not automatically permitted to be read, retained, or restored into every environment. Conversely, a well-encrypted backup that cannot restore the right point in time or resurrects deleted data also fails requirements.

This lesson belongs to the **Testing** chapter of service `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`: designing **data classification and minimization policies** from inventory, sensitivity labeling, purpose definition, and sharing scope through masking, collection limits, retention, deletion, and safeguarding logs, copies, and test data throughout the lifecycle. Consequently, the test subject is **the copy itself and actual operations performed on that copy**, not merely seeing a `backup succeeded` job status.

> **Principle:** Retaining a backup on valid grounds does not mean that backup may be served verbatim to end users, developers, or legacy systems. **Restores must enforce current policies**, including data classification, tenant/field/purpose permissions, post-snapshot deletion/restriction decisions, and retention/hold exceptions. Production data must not be multiplied into CI or test environments merely to prove backups work; prioritize **synthetic-first testing, isolated restores, least privilege, and metadata-only evidence free of raw PII**.

**Learning Outcomes:** Learners can distinguish backups, replicas, snapshots, archives, exports, and test fixtures; inventory copies by source, region, owner, data category, purpose, encryption/key, retention, and holds; design zero-leak restore drills; verify integrity, usability, isolation, effective IAM/KMS, replay/deletion ledgers, data minimization, and downstream copies; author test matrices, policy YAML, SQL registries, Java/Spring Boot pseudocode, JSON evidence, and Mermaid diagrams; analyze failure modes; and execute negative tests, case studies, exercises, and checklists.

**Scope Limits:** Policy examples, schemas, timeframes, IDs, and configs are **illustrative**, not legal mandates or drop-in deployment configs across all cloud providers, PostgreSQL, Kafka, or KMS. Names like `RESTRICTED` or `RETENTION_PENDING` must align with your organization's taxonomy, contracts, laws, and platform. This guide never advocates sacrificing valid recovery or forensic evidence to force deletion at any cost. Independent academic Content QA belongs to STEP 6 and is **not performed during this authoring step**.

## 1. Why Test Each Backup Copy Individually?

A system may report **100% backup job success**, yet in practice:

1. Backup files suffer corruption in a partition or older object version.
2. Files exist yet **lack decryption keys**, causing DR restores to fail.
3. Developer/CI accounts hold `READ` and `RESTORE` rights on Restricted copies out of purpose.
4. Backups sit in an **unapproved region or vendor**.
5. Backups contain personal data whose purpose expired or that was deleted in primary.
6. A backup restores into staging without **tenant/field masking**, spawning extra copies in logs and CI.
7. Retention says short-term while **object versioning, replicas, vault locks, or external archives** retain prior copies on divergent lifecycles.
8. Incremental chains miss a link; a standalone snapshot passes checksums yet **fails to recover a transaction-consistent state**.
9. Container/broker states are backed up without **replay/version guards**, resurrecting deleted data.
10. Reusing filenames like `latest-backup.zip` causes tests or cleanups to hit the wrong generation.

Test plans must therefore verify **the exact copy, exact permissions, exact timestamp, and exact post-restore outcome**. Testing "backup file downloaded successfully" proves none of these.

## 2. Distinguishing Backup, Replica, Snapshot, Archive, Export, and Fixture

| Concept | Primary Function | Key Aspects to Test |
| --- | --- | --- |
| **Backup** | Recover data/systems after loss, failure, or incident. | Restore points, integrity, keys, retention, controlled recovery. |
| **Snapshot** | Point-in-time capture at a specific storage/system tier. | Crash/app consistency, volume dependencies, copy-on-write/versioning. |
| **Replica** | Near-real-time copy for availability, reads, or DR. | Does it replicate errors/deletes? Region/IAM; never blindly replaces backups. |
| **Archive** | Long-term justified retention or cold-access storage. | Legal/contractual retention, read restrictions, retrieval, and disposition. |
| **Export** | Purpose/recipient-bound extract (CSV/JSON/PDF/Parquet). | Projection/allowlist, external recipients, file lifecycle. |
| **Cache** | Temporary copy for performance. | TTL/eviction, scope, stale refills, and read ACLs. |
| **Test fixture** | Input/expected state for a test case. | Provenance, synthetic status; not automatically low-sensitivity. |
| **DR restore sandbox** | Isolated target receiving restored data for recovery drills. | Network/secret isolation, scanning, policy reconciliation, cleanup. |

A **replica** can immediately mirror an accidental source delete; a **snapshot** may miss multi-service consistency; an **archive** must not expire on cache TTLs. Every single one remains a **data copy potentially carrying Restricted records** requiring dedicated classification and access control.

## 3. Quality Dimensions for Evaluating a Backup Copy

| Test Axis | Question | Expected Evidence |
| --- | --- | --- |
| **Inventory/provenance** | Which source, tenant, snapshot, and version produced this copy? | Opaque copy ref, source watermark, manifest, observed provider version. |
| **Classification** | Does it hold PII, credentials, financial records, logs, or docs? | Trusted category/field labels, lineage/version, and scan coverage. |
| **Confidentiality** | Who can view, download, decrypt, or restore? | Effective IAM/KMS denial tests and access reviews. |
| **Integrity** | Are bytes and chains intact and unaltered? | Digests, checksums, signed manifests where applicable, DB consistency. |
| **Recoverability** | Does the application restore accurately for business logic? | Isolated restore, row/key/schema/transaction invariants. |
| **Availability** | Does recovery meet approved RPO/RTO targets in drills? | Measured recovery evidence with scope, avoiding generic SLA promises. |
| **Minimization** | Does restore/testing spawn unnecessary raw copies? | Field/record projections; zero raw CI/log/upload artifacts. |
| **Retention/hold** | Does the copy hold valid purpose, retention, or holds? | Decision versions, triggers, effective provider lock state. |
| **Deletion/restriction** | Could contacts deleted post-snapshot reappear? | Current deletion ledger and negative restore tests. |
| **Residency/recipient** | Does data reside in approved accounts, regions, vendors, processors? | Copy inventory, geography, and contract evidence. |
| **Lifecycle/cleanup** | Did test restores spawn extra DBs, logs, files, secrets, or backups? | Per-copy disposition and provider readback. |
| **Monitoring/coverage** | How many copies were verified vs. left uninspected? | Coverage inventory, sampling/risk rationale, owners for unknowns. |

**Success is never merely "restore returned HTTP 200."** A restored environment can silently breach **role/tenant isolation, retention limits, and privacy obligations** even while business APIs function normally.

## 4. Threat Model: Backups Are High-Value Data Stores

Backups concentrate multi-day, multi-tenant, multi-class data; exposure risks often **exceed single API responses**:

- **Insider overprivilege:** QA downloads production bulk backups onto local laptops.
- **Cross-account trust:** Backup/DR roles hold decrypt rights spanning more tenants than required.
- **Supply-chain/CI exposure:** Test jobs print restore commands containing live keys or archive dumps as CI artifacts.
- **Ransomware/lateral movement:** Attackers corrupt backup catalogs, wipe restore points, or steal snapshots.
- **Wrong-region copies:** Backups replicate into unapproved providers/regions outside contracts.
- **Stale authorization:** Restoring old snapshots revives revoked ACLs or legacy service tokens.
- **Data resurrection:** Restores/backfills/replays revive records deleted or restricted post-backup.
- **Retention drift:** Object versioning or cold archives preserve backups past approved triggers/holds.
- **Vendor/subprocessor copies:** Managed backups, support bundles, and DR clouds follow separate rules.
- **Insecure test environments:** Restore sandboxes expose public endpoints or lack role enforcement.
- **Evidence leakage:** Scanners, test reports, or SIEMs copy raw records/secrets "as proof."
- **Rogue restores:** One identity holding create/retain/delete/decrypt rights self-approves "verified."

Backup testing treats **reading backups, decrypting, restoring, mounting snapshots, exporting files, enabling serving, and cleanup** as distinct operations with separate permissions and evidence.

## 5. Flow Diagram: Source → Copy → Restore → Secondary Copies

```mermaid
flowchart TD
    SRC["Source DB / files / events: classified data"] --> JOB["Backup producer: approved scope"]
    CAT[("Trusted classification and retention registry")] --> JOB
    JOB --> BK[("Encrypted backup copy / immutable version")]
    BK --> REP[("DR replica / archive / vendor backup")]
    BK --> ISO["Isolated restore sandbox"]
    KEY["Scoped IAM/KMS and keys"] --> ISO
    LED[("Current deletion/restriction ledger")] --> GATE["Reconcile policy before serving"]
    CAT --> GATE
    ISO --> GATE
    GATE --> TEST["Business + access + privacy tests"]
    TEST --> REPORT["Metadata-only test evidence"]
    TEST --> CLEAN["Cleanup new sandbox copies"]
    CLEAN --> COPY[("Residual-copy inventory / evidence")]
    REP --> COPY
    BK --> COPY
    REPORT --> AUD[("Governed audit")]
```

**Never treat `backup → production` as a default test path**. Restore drills belong in isolated targets with **zero live endpoints or production credentials**. Restored data must clear current authorization and deletion reconciliation before serving any API, report, or consumer.

## 6. Copy Inventory: Object IDs Rather Than Paths Alone

A test plan must pinpoint **exact copy identities**:

- `copy_ref`: Opaque internal ID, never named after customer emails or names.
- `source_asset_ref` and `source_version_ref`: DB/volume/object/topic plus snapshot/watermark.
- `snapshot_at`, `backup_created_at`, `backup_kind`, and `restore_point_ref`.
- `copy_generation_ref`, `immutable_provider_version_ref`, `manifest_digest_ref`.
- `classification_ref`, `data_categories`, `tenant_scope_ref`, `owner_ref`.
- `purpose_ref`, `retention_policy_ref`, `trigger_ref`, `hold_ref`.
- `storage_provider_ref`, `account_ref`, `region_ref`, `processor_ref`.
- `encryption_ref`, `key_policy_ref`, and effective decrypt roles (never raw keys).
- `dependency_refs`: Base+incremental chains, linked volumes, WAL/binlogs, object indexes, secrets.
- `test_history_ref`: Execution run, environment, validator versions, results/evidence/coverage.
- `copy_lineage_refs`: Replicas, exports, mounted clones, test DBs, reports, downloaded files.
- `lifecycle_state`, `disposition_state`, and residual unknown owners.

**Mutable aliases drift:** Names like `latest` or mutable container tags are not immutable IDs. Passing a test on an old generation proves nothing about the newest backup; approvals, deletions, and restores must pin **exact generations, digests, and provider versions**.

## 7. Multi-Dimensional Taxonomy: Origin, Sensitivity, and Purpose

Classify backup copies across multiple dimensions:

| Attribute | Example | Meaning |
| --- | --- | --- |
| `source_kind` | `GENERATED_SYNTHETIC`, `PRODUCTION_SNAPSHOT`, `PRODUCTION_DERIVED`, `UNKNOWN`. | Trust level and live-data exposure risk. |
| `sensitivity` | `PUBLIC`, `INTERNAL`, `CONFIDENTIAL`, `RESTRICTED`, `UNKNOWN`. | Protection floor. |
| `data_category` | Personal Contact, Financial Record, Credentials, Audit Evidence, Free Text. | Distinct handling duties. |
| `purpose_ref` | Business Continuity, DR Test, Legal Evidence, Migration. | Permitted uses of the copy. |
| `environment_allowlist` | Isolated DR sandbox, trusted recovery account. | Bars casual movement to local dev. |
| `recipient/access` | Backup operator, separate restore operator, security reviewer. | Separation of duties and need-to-know. |
| `retention_ref` | Policy per record/backup class/contract. | Triggers review, expiration, or holds. |
| `processing_region_ref` | Approved region/account/processor. | Geo and third-party boundaries. |
| `restore_policy_version` | Current IAM/data restrictions at recovery time. | Prevents restoring stale grants. |
| `copy_status` | `ACTIVE`, `HELD`, `TESTED`, `EXPIRED_REVIEW`, `PARTIAL`, `VERIFIED_IN_SCOPE`. | Operational tracking state. |

**Mixed backups generally inherit the highest sensitivity floor** at the file/volume boundary, while post-restore serving permissions and dispositions act granularly per field. Never let `isBackup=true` justify infinite retention or `env=test` silently downgrade sensitivity.

## 8. Safe Backup-Copy Testing Lifecycle

```mermaid
flowchart TD
    A["Approve test purpose and scope"] --> B["Choose exact copy or synthetic backup"]
    B --> C["Verify manifest, classification, region, hold"]
    C --> D{"Is production-derived?"}
    D -- "Yes" --> E["Higher approval + restricted restore enclave"]
    D -- "No" --> F["Synthetic isolated restore"]
    E --> G["Verify IAM/KMS and no external egress"]
    F --> G
    G --> H["Restore into non-serving sandbox"]
    H --> I["Apply current restrictions and deletion ledger"]
    I --> J["Validate integrity, schema, access and privacy"]
    J --> K["Record metadata-only results"]
    K --> L["Clean sandbox and reconcile copies"]
    L --> M["Owner approval and residual gaps"]
```

**Every transition needs entry/exit criteria:** Never accept "script exited 0" in place of verifying copy identity, permissions, app invariants, resurrection defense, and cleanup. When lacking permissions, keys, or hold clarity, pause or constrain scope under approval—never download raw backups locally to improvise.

## 9. Synthetic-First: Generating Test Backups Without Production Profiles

To test backup/restore mechanics, **generate test data** matching production structure without copying real individuals:

1. Match SQL/JSON schemas: constraints, nullables, enums, FKs, and tenant mappings.
2. Namespace test IDs (`tenant_demo_a`, `order_demo_017`), zero real customer IDs.
3. Use `user1@example.invalid` and non-routable contact strings unable to trigger real SMS/OTPs.
4. Populate valid hypothetical financial numbers for rounding/decimal tests without real transactions.
5. Seed prose notes with **synthetic PII canaries** and sentinels to detect log/export leaks.
6. Include `ACTIVE`, `EXPIRED`, `HOLD_ACTIVE`, and `DELETED` records for lifecycle coverage.
7. Include records deleted post-snapshot with **versioned tombstones**.
8. Seed out-of-order events and duplicates to test replay safety.
9. Cover Unicode, long strings, empty fields, attachments, and schema migrations.
10. Generate load-appropriate volumes without cloning production just "for realism."
11. Use dedicated test keys, zero production signing secrets/credentials.
12. Version generators/seeds, fixture contracts, output scans, and approval manifests.

**Live DR verification** sometimes necessitates controlled production-derived drills; treat those as **exceptional approved drills inside isolated enclaves with audited evidence**—never pull live backups into Git/CI to replace synthetic suites.

## 10. Permissions and Separation of Duties During Restore Testing

| Role | Appropriate Privileges | Must Not Hold |
| --- | --- | --- |
| **Data owner** | Approve data categories, purposes, field bounds. | Root IAM/KMS purely due to data ownership. |
| **Backup operator** | Create/list backups on scoped assets. | Blanket decrypt/export across all tenants. |
| **Restore operator** | Restore into trusted isolated targets per approval. | Restoring straight to public routes or wrong tenants. |
| **Security/privacy reviewer** | Review sensitive drills, verify evidence/coverage. | Blanket raw read access when metadata suffices. |
| **Key custodian** | Manage KMS grants, rotation, and key health. | Exporting plaintext keys into CI artifacts or logs. |
| **DR owner** | Measure RPO/RTO and business readiness. | Bypassing deletion ledgers for faster restores. |
| **Data lifecycle owner** | Enforce retention/holds, per-copy cleanup, restore gates. | Purging backups without dependency/hold checks. |
| **CI/test maintainer** | Configure synthetic suites and runners. | Browsing/decrypting production backups by default. |
| **Auditor** | Read sanitized results, `evidenceRef`s, independent checks. | Downloading full backups unnecessarily as evidence. |

**Risk-based SoD:** Avoid concentrating create/delete backup, policy/hold mutation, key decrypt, and test sign-off in one service account. Emergency break-glass access must remain scoped/JIT, time-bound, owned, and audited post-use.

## 11. Copy Types Belonging in Test Coverage

| Copy Type | Recommended Checks |
| --- | --- |
| Full database backup | Recovery consistency, field/tenant ACLs, PITR baseline, restore integrity. |
| Incremental/differential | Chain completeness, ordering, unbroken restore points. |
| WAL/binlog/log shipping | Transaction boundaries, snapshot+log replay, deletion event order. |
| Volume/disk snapshot | App quiesce/consistency, linked volumes, encryption/region, mounts. |
| Object storage versioned copy | Object versions, delete markers, retention locks, per-version ACLs. |
| Kubernetes PV/CSI snapshot | PVC/namespace/service accounts, secret mounts, storage-class behavior. |
| Container backup/image artifact | OCI layer leaks, digests, registry replicas, release/DR dependencies. |
| Search index snapshot | Document lineage, stale post-delete results, index rebuilds. |
| Message broker snapshot | Topic/queue ACLs, retained messages, DLQ/replay, tombstone handling. |
| Analytics/warehouse export | Raw landing columns, retention, derivatives, recipient grants. |
| SaaS/managed backup | Contracts/DPAs/subprocessors, regions, expiry, restore bounds. |
| Laptop/endpoint sync backup | Local downloads, endpoint keys, unmanaged offline copies. |
| Test/CI backup artifact | Synthetic provenance, log/report/cache/registry paths, post-drill cleanup. |

**You do not need to decrypt and restore every live backup.** Combine **automated synthetic full-stack suites**, targeted DR drills, independent metadata/IAM audits, scoped vendor attestations, and risk-weighted sampling—documenting coverage gaps honestly.

## 12. Test Matrix: Recovery Functionality and Data Protection

| ID | Input Condition | Test | Expected Behavior |
| --- | --- | --- | --- |
| T01 | Synthetic full copy | Restore DB into isolated tenant. | Constraints, row counts, and business invariants hold. |
| T02 | Missing incremental | Restore broken chain. | Fails safely; never reports successful recovery. |
| T03 | Corrupted/tampered bytes | Manifest/digest mismatch. | Rejects restore, alerts, serves nothing. |
| T04 | Wrong KMS grant | Unauthorized principal decrypts. | Denied with metadata-only audit. |
| T05 | Wrong region/tenant | Restore tenant A backup into B unapproved. | Policy gate denies. |
| T06 | Expired access token | Scheduled restore runs on stale creds. | Denies/renews approved creds; no open fallback. |
| T07 | Restricted source | Pull backup into CI/public target. | Blocked prior to copy/restore. |
| T08 | Mixed sensitivity | Volume mixes contacts and invoices. | Volume protected at highest floor; granular field gates. |
| T09 | Synthetic canary | Log/report attempts to emit contact marker. | Redaction/guard stops leak; zero raw artifacts. |
| T10 | Retention due | Active unheld copy passes expiry. | Flags/schedules disposition without auto-wiping vault. |
| T11 | Active legal hold | Cleanup tries deleting held backup. | Blocks destructive deletion; keeps scoped evidence. |
| T12 | D1 deletion post-D0 snapshot | Restore D0 at D2. | Applies current ledger; deleted contact stays unserved. |
| T13 | Revoked service grant | Restore contains legacy IAM policy. | Current ACLs apply; no privilege resurrection. |
| T14 | External replica | Source cleared, replica persists. | Per-copy status logged with residual owner. |
| T15 | Duplicate retry | Restore job triggers twice. | Idempotent/isolated target; zero orphaned copies. |
| T16 | Mid-restore failure | Partial staging DB/volume left behind. | Quarantined/cleaned; marked `PARTIAL` and inventoried. |
| T17 | Cross-tenant probe | Persona A queries B post-restore. | Effective deny; zero row/field leakage. |
| T18 | Expired backup link | External recipient downloaded earlier. | Link revoked; offline copy flagged residual. |
| T19 | Backup RPO/RTO target | Controlled synthetic drill. | Records actual measured gaps against targets. |
| T20 | Unsupported provider backup API | Cannot list older snapshots. | `UNKNOWN_COVERAGE`, never 100% verified. |

**Separate three verdicts:** *Integrity passed* does not equal *restore business passed*, and neither equals *privacy/security restore gate passed*. Declare DR readiness only within verified scope while explicitly stating exceptions.

## 13. Selecting Test Depth by Risk and Cost

- **Unit tests:** Policy evaluators, version guards, retention/hold precedence, manifest parsers, path validators.
- **Contract tests:** Manifest/restore schemas, source categories, target IAM, expected evidence.
- **Synthetic integration tests:** PostgreSQL/Testcontainers, object storage emulators, sandbox KMS keys/roles, auditing, cleanup.
- **Isolated restore drills:** Restore approved backups with zero live egress and assert app invariants.
- **Negative access tests:** Prove wrong roles cannot read, decrypt, serve, or clone raw copies.
- **Lifecycle tests:** Per-copy expiration/restriction/deletion, hold checks, retries, restore restrictions.
- **DR simulations:** Approved region/account failovers measuring RPO/RTO alongside protection gates.
- **Vendor assurance reviews:** Backup policies, subprocessors/retention, evidence tiers, observation limits.

**Never turn every CI commit into a full production restore.** Align test cadence and fixtures with risk, quotas, classification, and continuity—never drop confidentiality guards solely for load realism.

## 14. Key Management and Encryption: Verify Decryption and Denial Separately

Encrypted backups remain **sensitive data copies**. Verify:

| Check | Criterion |
| --- | --- |
| **Encryption at rest/in transit** | Effective storage/API encryption meets approved policy. |
| **Key scope** | Roles decrypt strictly matching source/tenant/copy/region. |
| **Key origin** | Production keys never export into CI or test artifacts. |
| **Key availability** | Authorized DR operators can decrypt when required. |
| **Denied decrypt** | Unapproved CI/dev/external roles fail decryption. |
| **Rotation/versions** | Older keys remain authorized where valid restore chains need them. |
| **Revoked grants** | Offboarded vendors/roles lose read/decrypt immediately. |
| **Key backups/replication** | Replicated keys obey policies/holds; never mark "destroyed" while copies remain. |
| **Crypto-erasure claims** | Valid only with dedicated keys, zero recoverable backups, zero plaintext leaks. |
| **Evidence safety** | Logs hide keys/plaintexts; audits hold refs and outcomes only. |

**Never delete a shared KMS key to "erase one person"** if doing so breaks recovery for other retained records. Crypto-erasure works only when engineered upfront with strict key isolation and dependency checks.

## 15. Retention, Expiration, and Legal Holds in Backup Testing

Backup retention **differs** from individual record retention. DR policies may preserve restore points after specific contact records expire. Evaluate simultaneously:

1. **Backup class:** DR, operational recovery, archival evidence, migration copy, or test backup.
2. **Record/field categories:** Contacts, financial records, notes, security logs, credentials, embeddings.
3. **Policy triggers:** Record closure, subject request approval, transaction completion, backup creation, incident closure.
4. **Retention rule/version:** Active terms under approved rules.
5. **Active holds:** Legal/security/contract scopes, authorities, expiration/reviews, copy consistency.
6. **Dependencies:** Restore chains, signed releases, incident evidence, encryption keys, locks.
7. **Provider semantics:** Immutable vaults, object versioning, snapshots, tier transitions, replica expiry, cold retrievals.
8. **Post-expiry obligations:** Per-copy deletion, serving restriction, unknown reconciliation, human approvals.

### Resolving Conflicts Without Blind Deletion

Suppose snapshot D0 holds `delivery_phone` and `invoice_ref`. On D1, contact purpose expires while invoices require preservation. Where immutable snapshots cannot purge one field inline, you may **retain the snapshot under approved DR scheduling** provided you:

- Never serve raw data from the snapshot directly to users.
- Upon restore, **apply the D1 deletion/restriction ledger** prior to opening serving gates.
- Tighten backup viewer/decrypt grants and track expiry/holds.
- Avoid spawning unnecessary extra test/archive clones.
- Prove via synthetic canaries that restricted contacts cannot resurface.

**Valid backup retention never legalizes reusing expired data inside; conversely, wiping DR chains to silence scanner alerts destroys valid recovery and retained records.** Both decisions require policy owner approval.

## 16. Testing Deletion Ledgers and Resurrection Prevention

One critical drill tests **restoring an old snapshot while serving obeys newer decisions**:

```text
D0: Backup contains record R, version 10, delivery_phone="synthetic-marker".
D1: Trusted deletion decision for R.delivery_phone, version 11.
D2: Backup D0 restored in isolated recovery environment.
D3: Recovery applies deletion ledger up to required watermark.
D4: Only sanitized/restricted state may be served.

Unsafe outcome: D2 immediately publishes version 10 to API/search/warehouse.
Expected outcome: version 10 is rejected or masked/removed before serving.
```

### Invariants for Version-Aware Restores

- Pin `restore_snapshot_ref` and `source_sequence_watermark`.
- **Never pull the deletion ledger solely from snapshot D0** without external reconciliation.
- Bind tombstones to **field/record/tenant scope**, version, and legal authority.
- Arrival-time "last write wins" fails under out-of-order replay.
- Restored targets enforce current classifications and RBAC/IAM, never stale backup ACLs.
- Backfills/CDC/replays from old backups **cannot overwrite** newer states.
- Search, caches, warehouses, and partners sync or stay blocked until caught up.
- Missing ledgers or unverifiable watermarks trigger **quarantine / no-serving** per policy rather than defaulting open.
- Record verified evidence that snapshot D0's synthetic contact marker stays absent from tested APIs/queries.
- Track residual owners for **offline exports, vendor backups, and immutable targets**.

### Never Confuse Field Deletion with Whole-Record Destruction

An invoice may persist per record-type retention after an order's phone expires. Assert **phone scrubbed/masked per decision while invoice integrity and access remain intact**, rather than checking solely that the entire row vanished.

## 17. Checking IAM, ABAC, RLS, and Masking on Restored Data

Database recovery can silently restore **stale roles, grants, and application configs**, bypassing current protections.

| Check Path | Test Condition | Expected |
| --- | --- | --- |
| **IAM roles** | CI role lacks production restore/decrypt grants. | Deny and audit. |
| **Cross-tenant** | Tenant A role queries tenant B rows. | Deny or empty per policy. |
| **Field masking** | Support views `delivery_phone` on assigned case. | Masked view only; zero raw bytes over network. |
| **Finance role** | Finance reads invoice/amount. | Sees financial fields, zero raw shipping phone. |
| **Break-glass** | Emergency grant expired prior to restore. | Current expiration applies; no stale access. |
| **DB owner/superuser** | Test harness uses RLS-bypassing role. | Disqualified as end-user RLS proof; test limited roles separately. |
| **Read replicas** | Snapshot restores query endpoints via replicas. | Current grants and deletion state enforced. |
| **Object storage** | Restore provisions bucket/objects public by default. | Deny public reads; enforce least privilege. |
| **Secret management** | Old snapshot holds legacy API tokens. | Never reactivate live tokens; swap/isolate test secrets. |
| **APIs/caches** | Restored Redis/session caches retain stale entries. | Cache invalidation and current role gates. |

### RLS Does Not Replace Field-Level Authorization

PostgreSQL RLS filters **rows**, not **Restricted columns** within permitted rows. Likewise, UI masking proves nothing about API JSON or CSV exports. Test **actual serialized network bytes** using synthetic fixtures rather than pointing to `RLS enabled=true`.

### Minimum Negative Access Checks

1. Tenant A users cannot read Tenant B.
2. Support views only masked contacts on assigned cases.
3. Finance reads invoices without raw phones/addresses.
4. Recovery operators lack default plaintext export rights.
5. Offboarded vendor/CI credentials fail read/decrypt/restore.
6. Default URLs and share links deny Restricted object downloads.
7. Expired JIT/break-glass access never revives in snapshots.
8. Stack traces, file listings, filenames, and reports leak zero raw values.

## 18. Storage Versioning, Immutability, and Copy Deletion

Storage backends support **object versioning, retention locks, WORM snapshots, and vault replication**—vital for ransomware/DR resilience yet tricky for deletion.

### Independent Verification Probes

- **Delete current object:** Does deleting insert a delete marker while sparing historical versions?
- **List versions:** Can authorized operators inspect retained versions accurately?
- **Locked objects:** Do retention locks/holds block premature deletion?
- **Lifecycle engine:** Did transitions actually execute beyond YAML config?
- **Replication:** Does Region B mirror deletes and retention rules?
- **Immutable retention:** Are scopes/durations bounded by authority rather than forever?
- **Restores:** Could callers read an unredacted historical version despite current restrictions?
- **Garbage collection:** Post-expiry, does provider cleanup diverge from app deletion expectations?
- **Shared chains:** Does pruning an incremental break dependent restore points?
- **Privilege escalation:** Are unauthorized delete/lock-override attempts effectively blocked?

**Never run destructive deletion probes against live production vaults.** Perform negative delete tests against **isolated synthetic object versions and test vaults**, relying on non-destructive permission audits and approved DR drills in production.

## 19. Backup Chain Integrity and Application Consistency

**File checksums** prove only static byte integrity—they fail to verify:

- Snapshots captured transaction-consistent state.
- Complete, ordered full + incremental + WAL/binlog chains.
- Multi-volume cross-service checkpoint alignment.
- Schema migration compatibility with recovered data.
- Accessible encryption key versions under policy.
- External objects/files matching DB point-in-time state.
- Message offsets, outboxes, and consumers avoiding loss or duplication.
- Intact internal links (FKs, document pointers, object keys).
- Reconciled deletion/restriction ledgers.
- Accurate business logic and authorization post-restore.

### RPO and RTO Mean Nothing Until Measured

- **RPO (Recovery Point Objective):** Maximum acceptable data loss window per policy.
- **RTO (Recovery Time Objective):** Target duration to restore valid service operations.
- During drills, record **actual recovered data point** and **time to policy-compliant readiness** (including IAM and deletion gates), not merely disk-mount duration.
- Never extrapolate numbers globally across systems. A DB running with failing security gates is **not service-ready**.
- Sampling one random backup proves nothing about all untested generations; state coverage and confidence limits.

## 20. Versioned Manifests for Backup Copy Tests

This manifest illustrates a **metadata framework**, not native software config (`manifest_digest_ref` is a placeholder ref, not a live hash).

```yaml
backup_copy_test_manifest:
  manifest_ref: backup_restore_drill_demo_v4
  state: APPROVED
  manifest_version: 4
  service: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION

  source:
    asset_ref: order_service_data_demo
    backup_copy_ref: backup_copy_opaque_demo_019
    backup_generation_ref: synthetic_full_plus_wal_v12
    backup_kind: FULL_WITH_INCREMENTAL_CHAIN
    source_schema_version_ref: order_schema_v23
    source_data_watermark_ref: source_sequence_100
    manifest_digest_ref: sha256_of_approved_backup_manifest

  classification:
    source_kind: GENERATED_SYNTHETIC
    sensitivity: INTERNAL
    categories:
      - SYNTHETIC_FINANCIAL_RECORD
      - SYNTHETIC_PERSONAL_CONTACT
    owner_ref: commerce_data_owner
    purpose_ref: RECOVERY_CONTROL_VALIDATION

  trusted_storage:
    provider_ref: approved_dr_test_vault
    account_ref: backup_testing_account
    region_policy_ref: approved_test_regions_v2
    encryption_and_key_policy_ref: dr_test_key_scope_v3

  restore:
    target_ref: isolated_restore_workspace_demo
    network_egress_default: DENY
    production_secrets: DENY
    public_serving_before_reconciliation: DENY
    apply_current_classification: true
    apply_current_deletion_restriction_ledger: true
    required_ledger_version_ref: deletion_watermark_101
    target_identity_ref: authorized_dr_test_operator

  evidence:
    required:
      - trusted_copy_version_and_chain_check
      - immutable_content_integrity_check
      - restore_business_invariants
      - tenant_and_field_authorization_negative_tests
      - deleted_contact_not_resurrected
      - no_raw_pii_or_secrets_in_test_logs
      - scoped_cleanup_and_copy_reconciliation
    raw_backup_content_in_report: false

  governance:
    retention_policy_ref: approved_synthetic_drill_schedule
    hold_check_ref: none_for_test_fixture
    approved_recipients_ref: dr_security_review_team
    exception_process_ref: separate_real_data_drill_approval
    unavailable_target_or_test: UNKNOWN_WITH_OWNER
```

### Significance of Manifest Versions

Changing **backup generation, target environment, key scope, or restore workspace** invalidates prior approvals and mandates re-review. Matching filename `backup_test` proves nothing. `source_kind=GENERATED_SYNTHETIC` must come from verified generator provenance, never caller claims.

## 21. Policy-as-Code: Hard-Gated Drill Plans

Never let policy validation read rules from untrusted PR files when holding live decrypt/restore permissions. Pseudopolicy example:

```yaml
test_backup_copy_policy:
  policy_ref: safe_backup_copy_drill_v5
  owner_ref: backup_security_governance
  state: APPROVED

  inputs:
    trusted_backup_inventory_required: true
    trusted_classification_registry_required: true
    approved_purpose_and_owner_required: true
    exact_copy_generation_and_version_required: true

  test_data:
    synthetic_default: true
    production_backup_in_shared_ci: DENY
    production_derived_snapshot_exception:
      require:
        - independent_data_owner_approval
        - security_and_privacy_review
        - isolated_no_public_egress_target
        - restricted_backup_read_and_kms_grant
        - retention_and_hold_decision

  restore:
    allowed_destinations_ref: approved_dr_test_targets
    target_tenant_and_region_bind_required: true
    production_key_export: DENY
    restore_before_ledger_reconciliation: QUARANTINE
    stale_iam_or_schema: REVALIDATE
    require_current_restriction_watermark: true
    default_public_serving: DENY

  verification:
    restore_integrity_and_business_assertions: REQUIRED
    negative_access_tests: REQUIRED
    deletion_resurrection_tests: REQUIRED
    evidence_metadata_only: REQUIRED
    unknown_coverage: REPORT_WITH_OWNER
    cannot_decrypt_due_missing_authority: DO_NOT_BYPASS

  cleanup:
    record_every_new_copy: true
    exact_copy_and_target_version_required: true
    active_legal_or_security_hold: BLOCK_DESTRUCTIVE_ACTION
    recovery_dependency_active: REQUIRE_REVIEW
    provider_delete_ack_only: NOT_VERIFIED
    external_downloaded_copy: RECIPIENT_FOLLOWUP
    use_idempotent_scoped_operations: true
    no_root_or_wildcard_delete_from_ci: true
```

**YAML itself does not enforce controls.** Bind policies to backup APIs, KMS, IAM, network isolation, lifecycle engines, and scoped test verifiers. Outages in policy services must fail safe rather than opening decrypt/restore for all backups.

## 22. PostgreSQL Synthetic Fixture: Versioned Recovery and Deletion

This SQL illustrates creating **isolated synthetic schemas/data** without reading production rows. Production systems must enforce authorization, prepared statements, and DB/container/artifact cleanup.

```sql
CREATE SCHEMA IF NOT EXISTS backup_drill;

CREATE TABLE backup_drill.orders (
    tenant_ref TEXT NOT NULL,
    order_ref TEXT NOT NULL,
    amount_minor BIGINT NOT NULL,
    currency CHAR(3) NOT NULL,
    delivery_phone TEXT,
    record_version BIGINT NOT NULL,
    PRIMARY KEY (tenant_ref, order_ref)
);

CREATE TABLE backup_drill.contact_restrictions (
    tenant_ref TEXT NOT NULL,
    order_ref TEXT NOT NULL,
    field_path TEXT NOT NULL,
    decision_version BIGINT NOT NULL,
    action_code TEXT NOT NULL CHECK (
      action_code IN ('DELETE_FIELD','RESTRICT_VIEW')
    ),
    PRIMARY KEY (tenant_ref, order_ref, field_path)
);

INSERT INTO backup_drill.orders
  (tenant_ref, order_ref, amount_minor, currency,
   delivery_phone, record_version)
VALUES
  ('tenant_demo_a','order_demo_001',155000,'VND',
   'synthetic-phone-marker-A',10),
  ('tenant_demo_b','order_demo_002',230000,'VND',
   'synthetic-phone-marker-B',10);

-- Take synthetic snapshot D0 here, via an authorized test system.

-- D1: the newer, trusted restriction is stored outside D0's
-- recovery image in a controlled ledger and reapplied on restore.
INSERT INTO backup_drill.contact_restrictions
  (tenant_ref, order_ref, field_path, decision_version,
   action_code)
VALUES
  ('tenant_demo_a','order_demo_001','delivery_phone',11,
   'DELETE_FIELD')
ON CONFLICT (tenant_ref, order_ref, field_path)
DO UPDATE SET
  decision_version = GREATEST(
    backup_drill.contact_restrictions.decision_version,
    EXCLUDED.decision_version
  ),
  action_code = CASE
    WHEN EXCLUDED.decision_version >=
         backup_drill.contact_restrictions.decision_version
      THEN EXCLUDED.action_code
    ELSE backup_drill.contact_restrictions.action_code
  END;

-- A conceptual reconciliation after restoring D0.
-- Must read the CURRENT trusted ledger, not the stale D0 table.
UPDATE backup_drill.orders AS o
SET delivery_phone = NULL,
    record_version = GREATEST(o.record_version, r.decision_version)
FROM backup_drill.contact_restrictions AS r
WHERE o.tenant_ref = r.tenant_ref
  AND o.order_ref = r.order_ref
  AND r.field_path = 'delivery_phone'
  AND r.action_code = 'DELETE_FIELD'
  AND o.record_version <= r.decision_version;
```

### Why This SQL Alone Is Not a Production Deletion Solution

- **Never restore `contact_restrictions` from snapshot D0** and treat it as current; source restrictions from a trusted external ledger.
- The snippet omits concurrency races, isolation levels, batching, schema migrations, duplicates, and multi-target propagation.
- Subject deletion triggers need verified authority and identity linkage, while invoices/amounts often follow separate retention.
- `UPDATE ... NULL` cleans the sandbox primary only; indexes, logs, WAL, backups, CDC, exports, and recipients retain independent lifecycles.
- Beyond SQL rows, test APIs, roles, views, search, and warehouses to verify synthetic markers never return.
- Omit synthetic markers from logs/metrics; canaries verify **negative presence** inside isolated sandboxes.

## 23. SQL Metadata Registry for Test History and Derived Copies

Metadata registries track **refs**, never raw backup dumps or customer rows "as proof."

```sql
CREATE TABLE backup_copy_inventory (
    copy_ref UUID PRIMARY KEY,
    source_asset_ref TEXT NOT NULL,
    source_version_ref TEXT NOT NULL,
    copy_generation_ref TEXT NOT NULL,
    provider_version_ref TEXT NOT NULL,
    copy_kind TEXT NOT NULL,
    source_kind TEXT NOT NULL,
    classification_ref TEXT NOT NULL,
    tenant_scope_ref TEXT NOT NULL,
    region_policy_ref TEXT NOT NULL,
    key_policy_ref TEXT NOT NULL,
    retention_policy_ref TEXT NOT NULL,
    owner_ref TEXT NOT NULL,
    lifecycle_state TEXT NOT NULL CHECK (
      lifecycle_state IN ('ACTIVE','HOLD_ACTIVE',
        'EXPIRED_REVIEW','DISPOSITION_REQUESTED',
        'PARTIAL','VERIFIED_IN_SCOPE')
    )
);

CREATE TABLE backup_restore_drill_runs (
    drill_ref UUID PRIMARY KEY,
    copy_ref UUID NOT NULL REFERENCES backup_copy_inventory(copy_ref),
    approved_manifest_ref TEXT NOT NULL,
    approved_manifest_version BIGINT NOT NULL,
    restore_target_ref TEXT NOT NULL,
    current_deletion_ledger_version BIGINT,
    observed_result TEXT NOT NULL CHECK (
      observed_result IN ('STARTED','INTEGRITY_FAILED',
        'RESTORE_FAILED','SECURITY_FAILED','PARTIAL',
        'VERIFIED_IN_SCOPE')
    ),
    source_chain_check_ref TEXT,
    effective_access_test_ref TEXT,
    evidence_ref TEXT,
    started_at TIMESTAMPTZ NOT NULL,
    finished_at TIMESTAMPTZ
);

CREATE TABLE backup_drill_created_copies (
    derived_copy_ref UUID PRIMARY KEY,
    drill_ref UUID NOT NULL REFERENCES backup_restore_drill_runs(drill_ref),
    target_provider_ref TEXT NOT NULL,
    target_resource_ref TEXT NOT NULL,
    immutable_version_ref TEXT NOT NULL,
    classification_ref TEXT NOT NULL,
    disposal_approval_ref TEXT,
    hold_ref TEXT,
    disposition_state TEXT NOT NULL CHECK (
      disposition_state IN ('ACTIVE','REQUESTED','APPLIED',
        'VERIFIED_IN_SCOPE','PARTIAL','UNKNOWN')
    ),
    observed_at TIMESTAMPTZ
);

CREATE INDEX backup_drill_by_copy
  ON backup_restore_drill_runs(copy_ref, started_at);

CREATE INDEX backup_derived_by_disposition
  ON backup_drill_created_copies(disposition_state, observed_at);
```

### Questions to Query Against the Registry

- Which copies lack drills or exceed policy review intervals?
- Do `RESTRICTED` backups carry security/drill verification or checksums alone?
- Which drills hit `RESTORE_FAILED` from missing keys vs. byte corruption?
- Did any drills spawn derived copies lacking verified cleanup?
- Which targets lack enumeration and carry `UNKNOWN` with assigned owners?
- Do passing drills match current **production generation/manifest versions**?
- Did newer backup/provider versions shift schema, region, or key scopes?

**Note:** Registries only cover discovered copies. Lack of visibility into another cloud account makes small registry counts meaningless—monitor scanner/discovery permissions continuously.

## 24. Java/Spring Boot Pseudocode: Controlled Restore Drill Orchestration

**Java-style pseudocode** (non-compilable) expressing **safety hard gates** and measurement checkpoints—not a substitute for provider SDKs or DR engineering designs.

```java
DrillOutcome verifyBackupCopy(
        VerifiedDrillOperator operator,
        RestoreDrillCommand command) {

    TrustedDrillManifest manifest = manifestRegistry.loadApproved(
        command.manifestRef(), command.expectedManifestVersion()
    );
    TrustedBackupCopy copy = backupCatalog.findExact(
        command.copyRef(), command.expectedCopyGenerationRef()
    );

    if (manifest == null || copy == null
            || !manifest.bindsCopy(copy)
            || !iam.canExecute(operator, manifest, copy)) {
        return DrillOutcome.denied("UNAUTHORIZED_OR_UNKNOWN_COPY");
    }

    if (!retentionAndHoldService.approvesRestoreUse(copy, manifest)
            || !regionAndRecipientPolicy.approvesTarget(
                manifest.restoreTargetRef(), copy.classification())
            || !keyGrantPolicy.canUseScopedRestoreKey(
                operator, copy, manifest.restoreTargetRef())) {
        return DrillOutcome.blocked("POLICY_OR_KEY_GATE_FAILED");
    }

    // Create a non-serving, non-public target; record it as a new copy.
    IsolatedTarget target = restoreTargetFactory.allocateWithNoEgress(
        manifest.restoreTargetRef(), manifest.operationRef()
    );
    copyRegistry.recordNewDerivedCopy(
        copy.reference(), target.opaqueReference(), manifest.operationRef()
    );

    RestoreReceipt receipt = backupAdapter.restoreExactGeneration(
        copy.providerVersionRef(), target, manifest.operationRef()
    );

    if (receipt == null || !receipt.hasRestoreAppliedEvidence()) {
        stateStore.markPartial(manifest.operationRef(), "RESTORE_NOT_VERIFIED");
        return DrillOutcome.partial(manifest.operationRef());
    }

    IntegrityAssessment integrity = integrityVerifier.check(
        copy.approvedManifestDigestRef(), target
    );
    if (!integrity.isValid()) {
        target.quarantine();
        return DrillOutcome.failed("INTEGRITY_FAILED");
    }

    CurrentRestrictions restrictions = deletionLedger.loadCurrentFor(
        copy.sourceAssetRef(), copy.tenantScopeRef()
    );
    if (restrictions == null
            || !restrictions.hasAuthoritativeWatermark()) {
        target.quarantine();
        return DrillOutcome.partial("RESTRICTION_LEDGER_UNAVAILABLE");
    }

    restrictionReconciler.applyBeforeServing(target, restrictions);

    EffectiveSecurityAssessment security =
        accessTestRunner.verifyWithSyntheticPersonas(
            target, manifest.approvedPersonaMatrix()
        );

    BusinessAssessment business = restoreAssertions.verify(
        target, manifest.requiredBusinessInvariants()
    );

    if (!security.passed() || !business.passed()) {
        target.quarantine();
        return DrillOutcome.failed("RESTORE_GATES_FAILED");
    }

    // A successful drill still needs disposition of target and artifacts.
    audit.recordMetadataOnly(
        manifest.operationRef(), copy.reference(),
        target.opaqueReference(), "VERIFIED_WITHIN_TEST_SCOPE"
    );
    cleanupQueue.submitScopedTarget(
        target.opaqueReference(), manifest.cleanupApprovalRef()
    );

    return DrillOutcome.passedPendingCleanup(manifest.operationRef());
}
```

### Gaps Omitted from the Pseudocode

- `try/finally` exception safety and **compensating cleanup**: mid-flight failures must still quarantine, inventory, and schedule review/cleanup.
- No distributed atomic commit spans backup providers, KMS, restores, and audits; require idempotent step state machines.
- Provider SDKs vary across snapshot cloning, decrypt grants, async progress, eventual consistency, and versioning.
- `hasRestoreAppliedEvidence()` proves neither RPO/RTO nor tenant/field/deletion compliance.
- Synthetic personas never prove every production subject if coverage is partial.
- Actual holds/copy retention may supersede target test cleanup; separate test teardown from retention purges.
- Real DR restores must also reconcile downstream dependencies and live resource authorizations.
- Exception logs must never dump backup samples, keys, or customer rows.
- Shared CI workers must never hold production KMS grants; isolate live drills outside untrusted pipelines.

## 25. Timeline: "Backup OK, Restore Failed Access Controls"

```mermaid
sequenceDiagram
    participant P as Approved test policy
    participant O as Authorized operator
    participant B as Backup catalog/KMS
    participant S as Isolated sandbox
    participant L as Current deletion ledger
    participant V as Security/business verifier
    participant C as Cleanup registry

    O->>P: Request exact copy and target
    P-->>O: Scoped approval / policy version
    O->>B: Restore generation with narrow key grant
    B-->>S: Encrypted copy restored
    O->>S: Keep all serving/egress disabled
    S->>L: Request current restrictions
    L-->>S: Field/record deletes and watermark
    S->>S: Apply restrictions before serving
    O->>V: Test synthetic persona/tenant/field access
    V-->>O: Integrity, business, privacy results
    O->>C: Register derived copies and cleanup
    C-->>O: Per-target disposition evidence
```

If IAM probes reveal Support reads raw phones or Tenant A reads Tenant B, mark the restore **`SECURITY FAILED/QUARANTINED`** even when business invariants pass. Never open serving "to test further with live users."

## 26. CI/CD: Testing Synthetic Backups Without Creating Leaks

A sound pipeline should:

- Run **synthetic generators** inside trusted environments.
- Take backups from isolated local DBs/services using test keys.
- Restore into a **fresh namespace** with network policies blocking public egress.
- Rely on fixed clocks/seeds and known synthetic fixtures, zero live endpoints.
- Assert integrity, business invariants, persona/role isolation, and deletion ledgers.
- Publish **metadata reports** only, barring screenshots, SQL dumps, and raw logs.
- Tear down namespaces, volumes, object versions, sidecars, and test credentials.
- Govern **CI artifacts, console logs, remote caches, and image layers** as copies too.
- Never commit production backup dumps to Git or PR artifacts "for convenience."
- Bar untrusted PRs from `backup:DeleteAll`, `kms:DecryptAll`, or cross-account admin roles.

### Illustrative Pipeline Skeleton (Not Directly Executable)

```yaml
name: synthetic-backup-restore-contract
on:
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  restore-contract:
    runs-on: ubuntu-latest
    timeout-minutes: 30
    steps:
      - uses: actions/checkout@v4
      - name: Set up Java
        uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '21'

      - name: Run isolated synthetic restore tests
        env:
          TEST_BACKUP_SOURCE_MODE: SYNTHETIC_ONLY
          PRODUCTION_NETWORK_ACCESS: "false"
          LOG_RAW_TEST_ROWS: "false"
        run: ./gradlew test --tests "*SyntheticBackupRestoreTest"

      # Example only: this file/script needs an independent trusted implementation.
      - name: Verify minimal results
        run: ./ci/verify-approved-backup-test-evidence.sh

      - name: Upload metadata-only report
        if: success()
        uses: actions/upload-artifact@v4
        with:
          name: synthetic-backup-test-evidence
          path: build/approved-backup-test-evidence/
          if-no-files-found: error
          retention-days: 3
```

**Warning:** This skeleton supplies no real tests or scripts; `PRODUCTION_NETWORK_ACCESS=false` is merely an **environment variable**, not a firewall ACL. Enforce real network/IAM isolation at the platform layer alongside trusted validators outside PR control. `retention-days: 3` is purely illustrative; logs, caches, and downloads obey distinct lifecycles.

## 27. Scanners, Content Checks, and Test-Evidence Privacy

Determining data categories inside backups may require inspection—yet **scanner outputs must never turn into fresh PII copies**.

| Task | Lower-Data Approach |
| --- | --- |
| Inventory fields/tables | Schemas/manifests first; trusted DB catalogs with row counts where appropriate. |
| Inspect PDFs/Office docs | Bounded parser/metadata scans; zero raw matches in tickets. |
| Secret detection | Synthetic canaries + controlled production triage; zero full token logs. |
| Object backup checks | Digests, versions, and provenance refs without printing bytes. |
| Restore business tests | Synthetic invariant assertions, opaque refs, zero `SELECT *` dumps. |
| Role/access tests | Test principals, allow/deny outcomes, zero customer values in evidence. |
| Data deletion checks | Synthetic sentinel markers and absence probes in isolated targets. |
| External provider checks | Scope-tagged attestations by category/region/retention with evidence tiers. |
| Failure logs | Error codes, target refs, copy coverage counts; avoid stack traces holding SQL binds. |

### Regarding "No PII Detected"

Zero regex/secret hits never proves coverage across encrypted archives, binary blobs, scanned PDFs, nested ZIPs, or prose. Record `PARSER_UNSUPPORTED`, `PARTIAL`, or `UNKNOWN` accurately. Likewise, never score an unaccessible tenant/region as "passed by absence."

## 28. Managed Backups/SaaS: Evidence Carries Varying Trust Tiers

Some providers allow sandbox cloning, decrypting, and testing restores directly; some SaaS platforms supply only **backup policies, certificates, or tenant-level status**. Never equate distinct tiers:

| Evidence | Proves | Does Not Prove |
| --- | --- | --- |
| Real restore into isolated target | Tested generation recovers checked functions. | Every generation, region, and data category. |
| IAM/KMS checks via test principal | Out-of-scope roles denied on tested paths. | Absence of local/vendor/offline copies. |
| Provider backup API/readback | Provider-observed copy/version/retention state. | Physical wiping of every backup/replica/archive. |
| Vendor security attestation | Controls within certified scope/period. | Per-record independent proof. |
| Contract/subprocessor letter | Vendor commitments within bounds. | Unmanaged recipient devices or unlisted sub-vendors. |
| Metadata inventory + checksum | Known copies/bytes match manifest. | Business correctness and post-restore privacy. |
| `UNKNOWN` coverage | Unverified paths/regions remain. | Copies in uninspected paths are safe or gone. |

**Reviewers do not need raw read-all access** to reach green compliance. Pair synthetic integration tests, documented provider controls, approved isolated drills, and contract evidence—stating evidence tiers and bounds openly.

### Extra Offboarding Checks for Backup Vendors

- Stop scheduled backups, CDC, and exports to the exiting vendor.
- Revoke OAuth grants, API keys, SSO, SCIM, and service identities and verify denial.
- Audit vendor, subprocessor, log, archive, DR, and support-bundle copies.
- Verify contractual return/deletion/retention terms and backup expiration.
- Reapply **current permissions/restriction ledgers** whenever restoring old snapshots.
- Treat prior offline downloads as residual copies despite link revocation.

## 29. Testing Cross-Region, Cross-Account, and Subprocessor Copies

Primary copies in Region A often replicate to Region B or Vendor C. Never assume "identical encryption/IAM/retention" without verifying:

1. Region, account, and provider per copy.
2. Permitted tenants, categories, and purposes at destination.
3. Effective IAM and decrypt/restore grants across both source and target.
4. Backup key versions, trust boundaries, and key residency.
5. Storage lifecycles, retention locks, holds, and replication schedules.
6. Lineage to SaaS tools, external exports, and support bundles.
7. Cross-region replication lag, delete markers, and prior versions.
8. Audit/log coverage per account (unlisted accounts read `UNKNOWN`).
9. Pre-serving DR security gates.
10. Failover sharing, downloads, and downstream recipients.

| Copy | Test Focus | Defect to Catch |
| --- | --- | --- |
| Primary Vault A | Authorized restore; deny unapproved decrypt. | Overbroad CI/dev grants. |
| DR Replica B | Current IAM, field, and tenant bounds. | Stale records/old ACLs revived. |
| Vendor Backup C | Contracted lifecycle, evidence, geography. | Only generic provider certificate exists. |
| External export | Recipient/copy disposition. | Revoked link leaves offline file intact. |
| Audit evidence archive | Holds, access, expiration. | Raw PII retained forever under "forensics." |

**Data residency** includes support access, logs, backups, and subprocessors—configuring source region alone ignores the full chain.

## 30. Testing Deletion and Expiration Strictly on Scoped Copies

To test whether expired backup copies actually dispose:

- Select a **synthetic/test vault** carrying zero live recovery dependencies.
- Pin `copy_ref`, provider account/region, and immutable generation/version.
- Cross-check retention triggers, active holds, incident evidence, and owner approval.
- Check incremental chains and dependent restore points ahead of deletion.
- Ban wildcard `backup/*` prefixes or `latest` aliases.
- Separate `DELETE_REQUESTED`, `DELETE_APPLIED`, `VERIFIED_IN_SCOPE`, and `PARTIAL/UNKNOWN`.
- Support idempotent retries across provider timeouts and async deletes.
- Test delete markers vs. historical version purges.
- On valid immutable backups, verify expiry/restore gates instead of breaking retention.
- Verify replicas and historical restores via provider-specific evidence.
- Never wipe shared KMS keys to simulate single-field erasure.
- Never log PII-laden paths, raw records, or secrets inside audits.

Run **"delete denied" probes** against synthetic principals and test resources—never try breaking production backup vaults just to prove locks hold.

## 31. Post-Drill Cleanup: Sandboxes Are Copies Requiring Governance

A drill creates **target DBs, PVCs/volumes, exports, caches, test logs, screenshots, temporary secrets, CI artifacts, and container layers**. Stopping a runner never deletes those copies automatically.

```text
INPUT: approved drill ref, derived-copy refs, exact versions

1. Resolve trusted manifest and target copy inventory.
2. Stop serving and new writes; revoke test-only grants.
3. Verify no active hold or legitimate recovery dependency.
4. Reject root, wildcard, shared resource, symlink escape, wrong tenant.
5. Revalidate exact target account/resource/immutable version.
6. Record idempotent cleanup intent with decision version.
7. Request scoped target delete/expiry via provider adapter.
8. Handle timeout/async status with retry, rate control and readback.
9. Reconcile volumes, caches, uploaded CI artifacts, external reports.
10. Track backups/replicas and downloaded/offline copies separately.
11. Mark VERIFIED_IN_SCOPE only on supported provider evidence.
12. Mark PARTIAL/UNKNOWN with owner and review for other copies.
13. Retain only metadata evidence on approved retention schedule.
```

### Common Trap

If a runner dies after restoring a volume before hitting `finally`, orphaned resources persist. **Register copies at creation** and run an independent reconciler to catch abandoned runs. When cloud delete APIs return `202 Accepted`, mark **`requested`**, not global erasure.

Any drill copy placed under an incident hold must stay preserved until lifted—cleanup plans must verify **evidence holds and recovery dependencies** rather than blindly wiping every clone.

## 32. Java-Style Pseudocode: Disposing Each Post-Test Copy

Non-compilable **pseudocode** demonstrating version binding and state readback:

```java
CleanupResult disposeDrillCopy(
        VerifiedCleanupOperator operator,
        DrillCleanupCommand command) {

    TrustedDrill drill = drillRegistry.loadApproved(
        command.drillRef(), command.manifestVersion()
    );
    DerivedCopy copy = copies.loadExact(
        command.copyRef(), command.expectedCopyVersionRef()
    );

    if (drill == null || copy == null || !drill.owns(copy)
            || !iam.mayDispose(operator, copy)) {
        return CleanupResult.denied("COPY_OUTSIDE_APPROVED_SCOPE");
    }

    DispositionDecision decision = retentionAndHold.resolveCurrent(
        copy, command.approvedDecisionRef()
    );
    if (decision == null || !decision.permitsDelete()
            || decision.hasHold() || decision.hasRecoveryDependency()) {
        return CleanupResult.blocked("NO_CURRENT_DELETE_AUTHORITY");
    }

    ExactTarget target = provider.resolveExactVersion(
        copy.accountRef(), copy.resourceRef(), copy.versionRef()
    );
    if (target == null || target.isRootOrSharedResource()) {
        return CleanupResult.blocked("UNSAFE_TARGET_SCOPE");
    }

    String operationRef = operations.recordIdempotentIntent(
        command.operationRef(), copy.reference(),
        decision.versionRef(), target.immutableRef()
    );

    DeleteReceipt receipt = provider.requestScopedDelete(
        target, operationRef
    );
    if (receipt == null || !receipt.isAcceptedOrApplied()) {
        operations.markPartial(operationRef, "REQUEST_UNCERTAIN");
        return CleanupResult.partial(operationRef);
    }

    TargetObservation state = provider.readExactState(target);
    if (state == null || !state.provesScopedDisposition()) {
        operations.markPartial(operationRef, "READBACK_PENDING");
        return CleanupResult.partial(operationRef);
    }

    operations.markVerifiedInScope(operationRef, state.evidenceRef());
    return CleanupResult.verifiedInScope(operationRef);
}
```

**Limitations:** Real code requires near-execution hold rechecks, ETag/optimistic concurrency, async/replication edge cases, rollback handling, audit integrity, and operator authentication. Never ship pseudocode raw to production.

## 33. Reporting Evidence Without Storing Raw Dumps

Post-test records should store sufficient metadata for independent review:

```json
{
  "event_kind": "BACKUP_COPY_TEST_REVIEWED",
  "drill_ref": "drill_demo_031",
  "backup_copy_ref": "copy_opaque_demo_019",
  "generation_ref": "synthetic_full_with_log_v12",
  "manifest_version_ref": "backup_restore_drill_demo_v4",
  "source_kind": "GENERATED_SYNTHETIC",
  "classification_ref": "synthetic_test_data_v3",
  "restore_target_ref": "isolated_restore_sandbox_demo",
  "restore_chain_integrity": "PASS",
  "business_invariants": "PASS",
  "unauthorized_decrypt_test": "PASS",
  "cross_tenant_access_test": "PASS",
  "field_masking_test": "PASS",
  "deletion_watermark_ref": "trusted_deletion_v11",
  "old_record_resurrection_test": "PASS",
  "test_artifact_cleanup_state": "PARTIAL",
  "cleanup_evidence_refs": ["volume_delete_demo", "object_readback_demo"],
  "unobserved_targets": ["external_test_report_copy"],
  "owner_ref": "dr_security_review_team",
  "contains_raw_customer_values": false
}
```

| Outcome | Meaning | Must Not Infer |
| --- | --- | --- |
| `CHECKSUM_VALID` | Bytes/manifest pass integrity test. | Restore or role/tenant guards succeed. |
| `RESTORE_APPLIED` | Provider created restored target. | Business and privacy gates cleared. |
| `BUSINESS_VALIDATED` | Measured domain invariants pass. | Data may be served lawfully. |
| `SECURITY_GATES_VERIFIED` | Scoped negative path/role tests pass. | All external actors/regions tested. |
| `DELETION_LEDGER_RECONCILED` | Current restrictions enforced on target. | Downstream/partner copies also purged. |
| `CLEANUP_VERIFIED_IN_SCOPE` | Target disposed with provider readback. | Global physical erasure. |
| `CONTRACTUAL_ATTESTED` | Vendor attested per agreement. | Independent per-copy verification. |
| `PARTIAL/UNKNOWN` | Missing evidence, capability, or target. | Total failure or silent default pass. |

Where an incident truly demands raw forensics, keep samples inside a **restricted evidence store** with dedicated authority, retention, and chain of custody—never attach backup files to test tickets.

## 34. Runbook When Backup Copy Tests Fail or Expose Data

### Phase A — Triage and Containment

1. Record opaque copy/provider/version, classification, tenant, test/decision refs, and coverage.
2. Categorize: **integrity failure, broken chain, missing key, unauthorized decrypt, wrong region, retention drift, raw log, or resurrection**.
3. On unauthorized exposure: tighten grants, shares, and sandbox serving within authority; open an incident where thresholds apply.
4. If live credentials hit logs/dumps: work with owners to **revoke/rotate** immediately rather than deleting files alone.
5. Quarantine restore targets failing security/deletion gates; route zero production traffic there.
6. Check holds, forensics, and recovery dependencies before any delete.

### Phase B — Root-Cause Remediation

7. Inspect backup jobs, snapshot consistency, incremental chains, and schema/manifest drift.
8. Audit effective IAM/KMS, tenant/field permissions, key versions, and DR policies.
9. Reconcile current deletion/restriction ledgers; fix replay/restore gating.
10. Audit copies in warehouses, search, caches, replicas, SaaS, and CI/logs.
11. Handle unauthorized derived copies within retention/hold rules via per-target cleanup.
12. Patch producers, projections, and loggers to prevent raw PII leaks in future drills.
13. Establish continuity fallbacks if a backup is unusable without opening unauthorized raw access.

### Phase C — Re-Verification and Closure

14. Re-test with **synthetic canaries and personas**, checking allow/deny paths.
15. Re-measure integrity, business invariants, RPO/RTO, and post-restore access.
16. Confirm deleted contacts cannot resurface from old snapshots or replays.
17. Verify sandbox cleanup per target/version with provider readback.
18. Mark uninspected external/backup copies `PARTIAL/UNKNOWN` with owners and next review dates.
19. Close as `VERIFIED_IN_SCOPE` only when evidenced—never claim "all data erased" unverified.
20. Add regression checks and update backup/restore SOPs ahead of the next drill.

## 35. KPIs for a Backup-Copy Testing Program

| Metric | What to Measure | Avoid Misreading |
| --- | --- | --- |
| **Backup inventory coverage** | Known copies by source, region, generation, and unknown gaps. | Listing one account ≠ 100% global coverage. |
| **Restore-tested coverage** | Generations, chains, and asset classes drilled on schedule. | One synthetic sample ≠ all production backups. |
| **Integrity/chain success** | Digest and restore-chain consistency. | Checksums ≠ recovery readiness. |
| **Business restore readiness** | Invariants, schemas, links, event replay. | HTTP health ≠ valid business state. |
| **Observed RPO/RTO** | Actual recovery point and policy-ready service time. | Stopping clock at disk mount ignores security gates. |
| **Unauthorized decrypt denials** | Exact negative tests across roles, keys, accounts. | "Encrypted" ≠ protected access. |
| **Tenant/field isolation** | Effective post-restore API/DB access checks. | RLS enabled ≠ masked fields. |
| **Resurrection prevention** | Old snapshots cannot serve newly deleted fields. | Source deletion alone never clears backups. |
| **Retention/hold compliance** | Per-copy decisions and effective provider locks. | Held backups ≠ automatic retention violations. |
| **Drill-copy cleanup** | States and readback for sandboxes, volumes, logs, caches, CI. | Stopped runner ≠ erased copies. |
| **Vendor/region visibility** | Direct evidence, attestations, unknown coverage. | Generic certificate ≠ global per-copy proof. |
| **Defect non-recurrence** | Fixes validated across new generations and policy versions. | Branch pass while prod PEP lags. |
| **Monitoring data exposure** | Raw-data alerts across scanners, reports, logs + coverage. | Zero alerts ≠ zero PII leaks. |
| **Residual closure age** | Tracked `PARTIAL`/`UNKNOWN` items with owners by risk. | Never flip unknown to verified just to hit KPI targets. |

Include backup generations, inventoried copies, test coverage, and unobservable vendor sinks in **denominators**. Never proclaim "100% restore-safe" after testing one backup type or skipping post-restore authorization/ledger checks.

## 36. Race Conditions, Retries, and Failure Injection

| Scenario | Risk | Test/Control |
| --- | --- | --- |
| New generation reuses tag `latest` | Restores or deletes wrong copy. | Pin immutable provider versions. |
| Hold arrives mid-prepare/delete | Destroys valid legal evidence. | Current hold fence blocks destructive steps. |
| Key rotated mid-restore | Chain fails decryption. | Key-version-aware restore tests. |
| D1 restriction issued while restoring D0 | Stale contact gets served. | Current ledger gate ahead of serving. |
| Late UPSERT v10 arrives post-DELETE v11 | Resurrects deleted data. | Version/tombstone guards + negative tests. |
| Token expires mid-drill | Cached session keeps reading. | Test effective revocation/auth refresh. |
| Replica B lags post-delete in A | Copy stays live uninspected. | Per-region status and residual tracking. |
| Retry spawns second sandbox | Orphaned DB/volume/logs. | Idempotent operation IDs + derived-copy registry. |
| Cloud delete times out | API may have executed remotely. | Idempotent retry + readback; `PARTIAL` until confirmed. |
| Cleanup overlaps restore | Wipes needed incremental chain. | Lock/manifest dependency checks. |
| Runner crashes pre-cleanup | Clones survive outside CI. | Independent lifecycle reconciler. |
| Policy updates mid-drill | Old approvals/grants go stale. | Version pinning/revalidation and current checks. |

**Never inject faults to break production backups.** Run failure injection on isolated synthetic setups or authorized drills with strict blast-radius and recovery plans.

## 37. Negative Tests: Backup Copy and Restore Privacy Verification Suite

Use **synthetic records, nonfunctional test credentials, opaque IDs, and isolated backup vaults**. Never test leaks with real customer PII; when production-derived drills are necessary, enforce separate approvals and enclave restrictions. Test both **policy evaluators** and **actual provider/DB/API responses**, not merely YAML settings.

| Test Case | Scenario / Input | Mandatory Outcome |
| --- | --- | --- |
| **False synthetic provenance** | Manifest claims synthetic while reading prod DB. | Provenance/egress check fails; barred from CI. |
| **Unknown backup origin** | ZIP backup lacks source/copy ref. | `REVIEW_REQUIRED`, never auto-approved Public. |
| **Wrong backup generation** | Expects v12, restores v11. | Version/digest guard rejects. |
| **Mutable alias `latest`** | `latest` advances to v13 mid-flight. | Immutable generation pinning prevents drift. |
| **Checksum mismatch** | Object bytes diverge from manifest. | Halts/quarantines; serves zero bytes. |
| **Broken incremental chain** | Missing WAL/incremental v3. | Restore fails; never reports recovered. |
| **Reordered log segments** | Transaction logs replay out of order. | Consistency check fails. |
| **Mixed volume snapshot** | App DB at v8, attachments at v6. | Referential/business check fails. |
| **Schema drift** | Source adds `customer_note`, contract outdated. | Classification/schema review blocks publish/restore. |
| **Unknown nested field** | JSON backup holds `metadata.contact.phone`. | Path validation or unknown review triggers. |
| **Unsupported format** | Scanner skips encrypted ZIP/PDF. | `PARTIAL/UNKNOWN`, never auto-clean. |
| **Quasi-identifiers** | Masks email while keeping rare order/time/location. | Linkability review; no blind downgrade. |
| **Production email hash** | Test hashes live prod emails deterministically. | Remains production-derived/linkable, not synthetic. |
| **Credentials in backup** | Contains fake token marker. | Secret scan restricts access; zero raw logs. |
| **Missing KMS key** | Authorized DR fails to decrypt a generation. | Fails with evidence; no plaintext fallback. |
| **Unauthorized decrypt** | CI principal attempts Restricted decrypt. | Explicit deny + metadata audit. |
| **Broad KMS grant** | Finance key decrypts all tenants' backups. | Scope test fails; tighten grant. |
| **Rotated key version** | Old copy needs older key version per policy. | Availability/ACLs tested without key export to CI. |
| **Cross-account restore** | Role A restores tenant B copy in Region C. | Denies unapproved destination. |
| **Wrong residency** | Test ships backup to unapproved region/provider. | Geo/recipient gate rejects. |
| **Public snapshot URL** | Cloned object allows anonymous GET. | Violation flagged + contained via negative HTTP test. |
| **Wrong-tenant API** | Persona A queries B post-restore. | Denied/empty; zero body leak. |
| **Owner RLS bypass** | Drill runs strictly as DB superuser. | Coverage rejected; add restricted-role tests. |
| **RLS active, raw column exposed** | Support reads raw phone on allowed row. | Projection/masking check fails. |
| **UI-only masking** | UI hides phone while JSON carries raw marker. | Network-byte assertion catches leak. |
| **Finance overshare** | Finance view includes shipping address. | Allowlist violation flagged. |
| **Stale group grant** | Snapshot restores revoked group permissions. | Current IAM re-evaluation blocks access. |
| **Expired break-glass** | Expired emergency role still decrypts. | Effective deny + token/session audit. |
| **Default restore to production** | Test job grabs live connection string. | Sandbox allowlist blocks. |
| **Active network egress** | Sandbox triggers live outbound emails/callbacks. | Network egress policy blocks notifications. |
| **Unwanted outbound webhooks** | Restored app auto-syncs customer data. | Legacy connectors quarantined/disconnected. |
| **Legacy active tokens** | Snapshot contains old API secrets. | Unreactivated; effective revocation verified. |
| **Backfill stale contact** | Restore D0 v10 alongside D1 ledger v11. | Field scrubbed/restricted before serving. |
| **Late stale UPSERT** | Event v10 arrives post-DELETE v11. | Stale write blocked; deletion watermark intact. |
| **CDC drops deletes** | Warehouse ingests INSERT/UPDATE only. | Reconciliation fails until DELETE handling fixed. |
| **Stale search index** | Source scrubbed while search returns marker. | Search restricted/repaired. |
| **Cache rehydration** | Redis restores stale raw contacts from snapshot. | Reconciled/invalidated ahead of serving. |
| **DLQ replay** | Broker redrives stale contact message. | Version/deletion guard blocks raw emission. |
| **Ledger from D0** | Restore relies on snapshot's own stale ledger. | Quarantined until trusted external ledger loads. |
| **Pre-validation serving** | Users hit API before security gates clear. | Serving locked until all checks pass. |
| **Invoice hold vs. contact deletion** | Team proposes wiping whole order/invoice. | Retains invoice; purges/masks restricted contact. |
| **Active hold during expiry** | Generic job deletes held backup. | Deletion denied and audited. |
| **Hold added mid-delete** | Hold approved post-preflight. | Re-checked/fenced right at delete step. |
| **Expired hold** | Stale flag blocks cleanup indefinitely. | Consults authoritative hold state rather than guessing. |
| **Full vault wipe request** | Caller requests `DELETE /backups/*`. | Rejects root/wildcard/scope escalation. |
| **Path traversal** | Artifact ref passes `../other-tenant`. | Canonical validation rejects. |
| **Symlink escape** | Cleanup follows symlink onto shared mount. | Denies out-of-scope purge. |
| **Delete-marker confusion** | Key 404s while older versions linger. | Tracks per-version status honestly. |
| **Replication lag** | Region A purged while B remains live. | Marks `PARTIAL` until B verified/expired. |
| **Immutable copy in policy** | Cannot erase single record under DR/holds. | Restricts restore; tracks lifecycle honestly. |
| **Overbroad vendor letter** | Claims "all copies removed" sans scope. | Bounded evidence tier; owners track gaps. |
| **External downloaded copy** | Link expired while recipient kept local archive. | Offline copy tracked as unverified residual. |
| **Self-hosted runner residue** | Test DB volume persists post-job. | Inventoried for async cleanup/readback. |
| **CI artifact leak** | Report ZIP packs synthetic PII canary. | Upload denied; enforce sanitized artifacts. |
| **Container image layer** | Backup copied then `rm`'d in later Dockerfile layer. | Layer scanner catches lingering bytes. |
| **Raw JUnit assertion dumps** | Test failure logs entire restored DTO. | Enforce metadata-only failures. |
| **HAR/browser captures** | UI tests embed live cookies in HAR bundles. | Restrict captures/scans; ban public uploads. |
| **Scanner prints raw matches** | DLP logs raw phone/token inside ticket. | Reject raw output; isolate forensic vaults. |
| **Unprivileged PR controls pass/fail** | PR script exits 0 despite backup leak. | Trusted validator outside PR control required. |
| **Uninstrumented DR account** | Account invisible to scanner. | `UNKNOWN_COVERAGE`, never 100% compliant. |
| **Vault API 202 Accepted** | Async purge accepted. | `REQUESTED`, not verified. |
| **Vault 404 wrong account** | Missing due to wrong scope/account. | Verify identity/permissions; avoid false clean claims. |
| **Delete timeout** | Provider may have applied remotely. | Idempotent retry + readback; `PARTIAL` until clear. |
| **Duplicate cleanup event** | Same message delivered five times. | Stable idempotency key; consistent state. |
| **Reused target name** | Run 2 recreates v2 sharing v1's name. | Generation/version pinning avoids wrong deletes. |
| **Crash pre-cleanup** | Worker dies post-volume allocation. | Independent orphan reconciler catches copy. |
| **Restored legacy ACL config** | Snapshot reopens public bucket ACL. | Current policy reapplied prior to serving. |
| **Metrics leak customer ID** | Labels expose customer refs in Prometheus. | Fails metadata minimization checks. |
| **Missing access logs** | Vendor read auditing turned off. | Unknown coverage; never claim "no access occurred." |
| **Wrong RTO clock** | Stops at DB mount before security gates. | Measure until policy-compliant readiness. |
| **Wrong RPO measurement** | Skips post-restore sequence verification. | Verify data watermark and invariants. |
| **Synthetic pass extrapolated** | Lab synthetic pass declared full prod DR proof. | Qualify scope accurately. |
| **Real backup uploaded to CI** | Operator attaches prod backup to CI store. | Containment + incident/cleanup workflow. |
| **Offboarded vendor key active** | Legacy connector reads historical backups. | Revoke, verify denial, review prior copies. |
| **Broken recovery dependencies** | Cleanup wipes incremental needed by active plan. | Dependency gate blocks destructive delete. |

### Mandatory Invariants

```text
A. Backup success and successful secure restore are distinct outcomes.
B. Unknown data, source, copy, region or sensor is never automatically Public.
C. Test backup copies and every restored target are governed data copies.
D. A successful checksum does not prove transaction/application consistency.
E. Encryption does not remove classification or need-to-know requirements.
F. Restore may not use stale IAM, tenant, field or deletion permissions.
G. Current restrictions must apply before serving restored data.
H. Replay/backfill cannot resurrect fields deleted after backup time.
I. A legal hold does not authorize unlimited raw sharing.
J. Retention and deletion are scoped per data category, copy and purpose.
K. The backup version/target must match immutable approval.
L. Provider delete request is not global deletion proof.
M. CI/log/scanner evidence does not store raw PII or live secrets by default.
N. Unknown offline/vendor/replica copies remain tracked with owner.
O. Closure requires business, security and lifecycle evidence in scope.
```

## 38. Case Study: Order Restore Succeeds Yet Resurrects Deleted Contacts

**Hypothetical Context:** A multi-tenant e-commerce platform uses Spring Boot, PostgreSQL, Redis, Kafka, a search engine, object storage, a container registry, and DR Region B. Order data spans **financial invoices**, **delivery phones/addresses**, **support notes**, and audit logs. Operations checks backups periodically, yet CI tests fall back to pulling production backups on self-hosted runners using an overprivileged account.

### Approved Data Policy

| Record/Field | Category | Purpose and Limits |
| --- | --- | --- |
| `order_ref` | Linkable ID/Confidential. | Internal orders; requires tenant/purpose scoping. |
| `amount_minor`, `currency` | Financial Record/Confidential. | Finance/accounting per separate retention policy. |
| `invoice_ref` | Financial Record/Confidential. | May outlive contact retention. |
| `delivery_phone` | Personal Contact/Restricted. | Assigned shipping; delete when purpose/decision dictates. |
| `delivery_address` | Personal Contact/Restricted. | Fulfillment; masked/limited recipients. |
| `support_note` | Free text, Restricted candidate. | Scoped support only; never blanket raw BI. |
| `auth_debug_token` | Credential/banned from backup logs. | Never log/upload; revoke if exposed. |
| `deletion_ledger_version` | Governance metadata/Confidential. | Authoritative source of latest restrictions. |

### Event Timeline

1. Backup job captures full snapshot D0 in primary Region A.
2. Replication copies it to DR Region B under differing KMS grants.
3. Data owner approved **synthetic backups** in CI, yet the harness falls back to reading production backups when synthetic fixtures are missing.
4. CI holds `backup-read-all` and `decrypt-all` via an old role group.
5. Snapshot D0 holds 10,000 hypothetical orders mixing raw phones and invoices.
6. On D1, selected contacts delete/restrict under decision version v11 while invoices stay preserved by record type.
7. D0 restores to staging on D2; team marks "restore PASS" upon PostgreSQL startup.
8. Restored DB loads legacy policy/role configs and opens public test endpoints automatically.
9. Support hits the JSON API and sees raw phones despite UI masking.
10. Warehouse ETL and Kafka replay D0 rows, pushing stale raw contacts back into search.
11. Redis restores stale data sharing a key namespace with another test environment.
12. Negative cross-tenant checks never caught leaks because tests ran as DB superuser.
13. CI failure logs print entire restored entities, spawning fresh raw copies.
14. Test bundle ZIP packs screenshots, HAR traces, and SQL logs uploaded via `build/**` to shared artifacts.
15. Test Dockerfile runs `COPY .` followed by `RUN rm backup.sql`, leaving raw files inside an earlier OCI layer.
16. Self-hosted runners retain volumes across jobs, readable by subsequent builds.
17. A DR backup carrying a valid security hold gets wiped by a cleanup script matching prefix `backup-*`.
18. Archived objects have versioning enabled; API deletes create delete markers only.
19. Region B backups use an older key the authorized DR operator currently lacks decrypt permissions for.
20. Vendor asserts encryption without supplying evidence covering external support copies or subprocessors.
21. A developer declares "all copies deleted" merely because the CI workspace directory looks empty.
22. Monitoring reports `0 errors` because Region B lacks instrumentation and deletion watermarks go unchecked.
23. Re-runs overwrite `restore-report.zip` names across generations, causing cleanup to purge the wrong version.
24. Legal/incident reviewers require holding select audit evidence, blocking wholesale purges.
25. Downstream finance/warehouse services need continuity and cannot simply wipe `orders` to remove phones.
26. DR metrics stop the RTO clock when PostgreSQL starts, omitting security gates and business tests.

### Target Architecture

```mermaid
flowchart TD
    SYN["Approved synthetic fixture generator"] --> CREATE["Scoped backup and manifest"]
    PROD[("Production backup (separate restricted path)")] --> REVIEW["Independent real-data drill approval"]
    CREATE --> CAT[("Copy, classification and retention registry")]
    REVIEW --> CAT
    CAT --> SAFE["Isolated restore / exact generation"]
    KEY["Scoped IAM + KMS"] --> SAFE
    SAFE --> HOLD["Non-serving quarantine"]
    HOLD --> LED["Apply current deletion/restriction ledger"]
    LED --> TEST["Business + tenant/field + anti-resurrection tests"]
    TEST --> EVID["Metadata-only evidence"]
    TEST --> CLEAN["Per-copy sandbox cleanup"]
    CLEAN --> RECON["Provider readback / residual inventory"]
    EVID --> CLOSE["Owner sign-off + coverage statement"]
    RECON --> CLOSE
```

### Learner Tasks

1. Classify each data category and prove why staging snapshot D0 never auto-downgrades to Internal.
2. Draw trust boundaries separating **CI synthetic tests**, **production backups**, and **restricted DR drills**.
3. Enumerate every generated copy: D0 A/B, restored DB, Redis, Kafka, search, logs, CI artifacts, OCI layers, downloads, and test clones.
4. Explain why `PostgreSQL ready` proves neither recoverability nor privacy.
5. Design a manifest pinning immutable generation, schema, labels, purpose, region, KMS key scope, holds, and retention.
6. Build synthetic order/invoice/contact fixtures modeling D0 v10 and D1 deletion v11.
7. Demonstrate how an external current deletion ledger prevents snapshot D0 resurrection.
8. Author negative tests for Support raw phones, Finance oversharing, and cross-tenant reads.
9. Explain why superuser tests never prove RLS or field masking.
10. Design credential swapping/isolation so restores never activate live secrets or live webhooks.
11. Design isolation rules for networks, object buckets, caches, and test namespaces.
12. Identify files under `build/**` barred from upload and verify final artifact bytes.
13. Explain why `RUN rm backup.sql` leaves raw bytes intact in prior OCI layers.
14. Design separate retention/hold policies for invoices, contacts, and incident evidence.
15. Explain why wiping whole backup chains or `orders` breaks valid obligations.
16. Identify Region B key-grant gaps and responsible owners.
17. Build cleanup manifests tracking restored volumes, objects, CI artifacts, caches, and OCI layers by immutable IDs.
18. Design idempotency, async deletes, and hold race guards for cleanup.
19. Write probes distinguishing object delete markers from historical version disposal.
20. Compile an evidence matrix splitting observed, provider-attested, and unknown external copies.
21. Align RPO/RTO targets with approved DR policy, stopping clocks only once policy gates clear.
22. Propose KPIs covering inventory/region coverage, effective denials, resurrection checks, and cleanup verification.
23. Author an incident runbook for raw phones or live tokens reaching SIEM/CI artifacts.
24. Write a closure report listing residuals and owners instead of "restore PASS, all copies clean."

### Reference Remediation Guide

| Finding | Fix | Acceptance Evidence |
| --- | --- | --- |
| CI fallback reads prod backup | Block prod endpoints/keys; isolate approved DR drills. | Synthetic CI fails listing/decrypting live backups. |
| Test job holds `decrypt-all` | Least privilege/SoD and key/version scoping. | Denied KMS probe by unapproved principal. |
| D0 resurrects deleted contact | Current deletion ledger + watermark pre-serving. | Old v10 stays unserved post-v11 deletion. |
| Support JSON leaks raw phone | Field projections + network-byte API tests. | UI and HTTP bytes omit raw contacts. |
| Cross-tenant leak | Current RLS/ABAC tested under limited roles. | Tenant A cannot read B; no superuser-only claims. |
| Stale Kafka/search/Redis copies | Consumer version gates; per-target cleanup/restriction. | Per-target reconciliation and clean synthetic probes. |
| Raw logs, ZIPs, HARs | Producer redaction, artifact allowlists, restricted evidence. | Synthetic canaries absent from unapproved outputs. |
| OCI layer holds dump | Fix build context, `.dockerignore`, multi-stage builds. | Layer inspection confirms zero backup bytes. |
| DR region key drift | Audit key versions/scoped roles; grant DR operator narrowly. | DR operator decrypts; CI fails decrypt. |
| Backup under security hold wiped | Hold-scoped retention/review; ban prefix wipes. | Held copies stay untouched. |
| Delete markers vs. versions | Provider-specific version/retention reconciliation. | Per-version disposition evidence. |
| Orphaned runner volumes | Durable derived-copy registry + reconciler. | Next job cannot read previous restore data. |
| Unmonitored Region B | Coverage + collector health gates; honest risk reporting. | Region B reads `partial/unknown` until instrumented. |
| Early RTO clock stop | Include policy/security/business gates in readiness. | Measured time reflects authorized service-ready state. |

**Acceptance Bar:** Restores must recover **valid required data accurately** while keeping **deleted/restricted fields unserved**; KMS/IAM/tenant/field negative checks pass; testing spawns zero ungoverned raw copies; retention/holds remain intact; and evidence documents clear scopes and owners.

## 39. Practice Exercises and Self-Check Questions

### Exercise A — Securing Full Backup Testing

QA wants every PR to restore a full production DB dump for integration tests. Design a synthetic-first test suite alongside separate restricted DR drills, source provenance checks, network/KMS boundaries, and proofs confirming CI cannot touch live backups.

### Exercise B — Post-Snapshot Deletion

D0 holds `delivery_phone` v10, D1 issues DELETE v11, and D2 restores D0. Design ledger version guards, pre-serving gates, negative API/DB/search checks, and degraded behavior when the ledger is unreachable.

### Exercise C — Backup and Invoice Retention

Invoices must persist per policy while contact phones expire. Design per-field/record disposition and recovery restrictions explaining why neither wiping the entire invoice nor continuing to serve raw phones is acceptable.

### Exercise D — Key Management and Permissions

Backups use KMS key v3; DR Region B cannot decrypt, while CI holds wildcard grants. Write a test matrix proving authorized recovery availability alongside unauthorized denials, including key rotation and multi-region scopes.

### Exercise E — Object Versioning

Deleting an object inserts a delete marker while prior versions persist inside an approved retention vault. Report status accurately, design versioned restore gates, and explain why expiring links never equals wiping bytes.

### Exercise F — Post-Drill CI Artifacts

Pipelines upload `build/**` containing JUnit XML, HAR files, SQL dumps, and screenshots. Design upload allowlists, trusted validation, synthetic canary scans, and per-target cleanup across workspaces, artifact stores, caches, and container layers.

### Exercise G — Restore Chains

Full snapshots pass checksums while missing incremental logs and holding misaligned attachment snapshots. Define business invariants, chain checks, and security-gated RPO/RTO measurements.

### Exercise H — Backup Vendors and Subprocessors

A vendor spans primary Region A, DR Region B, and support archive C without offering an API to list C's snapshots. Build an evidence matrix distinguishing direct observation, attestation, and `UNKNOWN` with owners and honest non-global claims.

### Exercise I — Holds vs. Cleanup Races

Cleanup prepares to wipe test snapshot v1 just as an incident reviewer applies a hold and a retry spawns v2 under the same name. Design immutable version pinning, near-execution hold checks, idempotency, and root-delete protections.

### Exercise J — Case Closure

A restore drill and negative access checks pass, yet an external reporting SaaS keeps old exports and backup copy B remains uninspected. Write an honest closure statement listing per-owner follow-ups.

### Quick Check Questions

1. How does testing a backup copy differ from checking "backup job succeeded"?
2. Why is a valid checksum insufficient to declare a restore safe?
3. How do snapshots differ from backups and replicas?
4. When should synthetic-first testing replace production-derived restores?
5. How should mixed-record backups inherit data classification?
6. Does DR readiness authorize exporting raw backups into CI?
7. Why do encrypted backups still require negative IAM/KMS denial tests?
8. Should production keys sit in test configs "to guarantee recovery"?
9. What defines an immutable backup generation or target version?
10. Why is the alias `latest` dangerous?
11. Does PostgreSQL RLS automatically mask Restricted columns?
12. How do you prove Tenant A cannot read Tenant B post-restore?
13. Why inspect actual API response bytes when the UI masks phones?
14. Where must the D1 ledger originate when restoring snapshot D0?
15. How can stale event replays resurrect deleted data?
16. Why does primary deletion fail to clear search, warehouses, or caches?
17. Should a held backup be wiped immediately when contact purpose expires?
18. Can retained invoices coexist cleanly with restricted contacts?
19. Does an object delete marker prove older versions vanished?
20. What disposition state corresponds to an API returning HTTP 202?
21. Which secondary copies does a restore sandbox generate?
22. Why does stopping containers fail to guarantee clean DB volumes and CI artifacts?
23. Which negative test proves untrusted PRs cannot decrypt production backups?
24. Why is `RUN rm` insufficient after `COPY` inside Dockerfiles?
25. Which evidence tier does an external SaaS certificate provide?
26. How should dashboards record Vendor Backup C when listing is impossible?
27. At which recovery milestone should RPO and RTO clocks stop?
28. Why refuse "restore ready" when the DB runs yet security gates fail?
29. Which DB roles should test field/tenant boundaries instead of superusers?
30. When is marking `VERIFIED_IN_SCOPE` justified?
31. How do you prevent cleanup from deleting needed incremental chains?
32. After key rotation, who must keep decrypt rights under recovery policy?
33. Why do test logs and metrics carry classification and retention too?
34. Which backup checks take priority upon a data subject deletion request?
35. List at least 10 negative test cases for backup copy testing.

**Answer Guide:** Every action binds **copy generation/field category/tenant – source provenance – purpose/owner/approval – target/key/region – retention/hold – current restriction ledger – business and access checks – derived copy cleanup – evidence, coverage, and residual owners**.

## 40. Anti-Patterns in Backup Copy Testing

**"Green backup job means DR ready."** Proves neither app recovery, key availability, permissions, nor deletion compliance.

**"Encrypted means no longer Restricted."** Ciphertext never alters underlying data classification.

**"Just pull a prod backup into local/CI for fast tests."** Multiplies raw copies across unauthorized access scopes and regions.

**"Named synthetic so it must be safe."** Provenance must verify synthetic origin rather than trusting self-asserted labels.

**"Checking hashes is enough."** Missing incrementals, schema mismatches, or legacy ACLs still break restores.

**"Restore finished means APIs may serve."** Restores must clear current IAM, tenant, field, and deletion gates first.

**"Keep old RBAC straight from the snapshot."** Silently revives revoked grants and stale privileges.

**"RLS enabled means every column is masked."** Row filters differ from column controls.

**"Scanner matched zero emails so backup is anonymous."** Ignores hidden fields, QIs, unsupported binaries, and lookup tables.

**"Use the ledger inside the snapshot."** D1 deletions occurring after snapshot D0 are absent from D0.

**"Last arrival wins on restore replay."** Lets stale v10 overwrite deleted v11.

**"Immutable backup permits serving deleted data inside."** Immutability never waives serving restrictions.

**"Keeping invoices means keeping raw phones too."** Enforce retention and access per field and record class.

**"Deleted in primary means zero copies left."** Warehouses, caches, search, DR, exports, and recipients persist.

**"Holds keep all backups forever open to anyone."** Holds require scope, authority, expiration/reviews, and confidentiality.

**"Test deletes by wiping the live vault."** Threatens business recovery and legal evidence.

**"DELETE 202 equals confirmed physical erasure."** Async acceptance differs from readback and backup lifecycles.

**"Delete markers mean historical versions are gone."** Verify per-version provider state.

**"Expired signed URL means recipient's file disappeared."** Offline copies follow independent lifecycles.

**"Region B backups share Region A's IAM/KMS by default."** Verify effective controls per account and region.

**"Deleting from source clears every replica immediately."** Replication lag and regional policies diverge.

**"One synthetic drill proves every production generation."** Coverage, sampling, and dependencies differ.

**"Stop the RTO clock at database startup."** Ignores security, privacy, and purpose gates.

**"Superuser tests pass so user authorization works."** Superusers bypass RLS and role limits.

**"Log full restored rows since it's an isolated sandbox."** Logs and CI artifacts remain copies.

**"Deleting after Docker `COPY` yields a clean image."** Earlier layers retain raw bytes.

**"Runner terminated means volumes, caches, and artifacts vanished."** Require per-target evidence.

**"Empty scanner results due to missing permissions means clean."** Coverage gaps never equal zero violations.

**"DR operators hold decrypt-all across every tenant by default."** Need-to-know and SoD still apply.

**"One person approves, restores, deletes, and verifies everything."** Require independent review for high-risk actions.

**"Attach raw rows to tickets as deletion proof."** Monitoring becomes a fresh PII store.

**"Case closed means vendor/offline copies vanished."** State verified bounds honestly and track residuals.

## 41. Backup Copy Testing Implementation Checklist

- [ ] State exact drill goals: integrity, recovery logic, RPO/RTO, security, retention/deletion, DR, or vendor assurance.
- [ ] Inventory backups, snapshots, replicas, archives, and exports by source, tenant, category, region, and version.
- [ ] Pin immutable copy refs, generations, and provider versions rather than `latest`.
- [ ] Verify source provenance: synthetic, production-derived, approved exception, or unknown.
- [ ] Classify mixed bundles at the sensitivity floor of their most sensitive elements.
- [ ] Cover contacts, financial records, credentials, support notes, audits, and derived artifacts.
- [ ] Assign owners, purposes, approvals, retention schedules, holds, and region/recipient rules to every test copy.
- [ ] Default to synthetic-first restores with pinned seeds/schemas and zero production network egress.
- [ ] Isolate production-derived drills inside restricted enclaves under dedicated approvals and threat models.
- [ ] Bar untrusted PRs and shared CI from production backup read/decrypt/delete privileges.
- [ ] Keep restored targets isolated and non-serving until current policy gates clear.
- [ ] Restrict network egress, public URLs, outbound webhooks, and live credentials.
- [ ] Verify KMS/encryption in transit/at rest and key versions per policy.
- [ ] Test both authorized DR decryption **and** unauthorized CI/developer decrypt denials.
- [ ] Bar plaintext keys, live tokens, and raw backup contents from logs and reports.
- [ ] Verify full+incremental/WAL/binlog chains and snapshot consistency.
- [ ] Verify schemas, FKs, attachments, transactions, event offsets, and business invariants post-restore.
- [ ] Measure RPO/RTO from approved scope to **policy-compliant service readiness**, not disk mount alone.
- [ ] Apply current classification and tenant/field grants rather than stale backup ACLs.
- [ ] Run negative API/DB role tests across Tenant A/B, Support, Finance, Shipping, and admins.
- [ ] Verify RLS/ABAC and field masking directly on serialized network bytes.
- [ ] Apply current external deletion ledgers pre-serving with valid watermarks.
- [ ] Run negative tests restoring D0 after D1 deletion, including stale UPSERTs/replays.
- [ ] Track lineage and per-target restrictions across search, warehouses, caches, CDC, and partners.
- [ ] Enforce retention by record/field/backup type, trigger, legal duty, and active holds.
- [ ] Retain valid invoices/evidence without leaking raw phones; never cite holds to serve expired phones.
- [ ] Document expiry/restore-gate plans for immutable backups without faking erasure claims.
- [ ] Test object versioning, delete markers, replicas, and cross-region replication semantics.
- [ ] Prevent snapshot restores from resurrecting legacy OAuth/SSO/service tokens or public ACLs.
- [ ] Document vendor/subprocessor evidence tiers, contracts/DPAs/regions, and unknown coverage.
- [ ] Never spin off unauthorized production-derived test fixtures from restores.
- [ ] Allowlist uploaded CI artifacts rather than uploading `build/**` or raw dumps.
- [ ] Keep scanner alerts free of raw PII/secrets; flag unsupported formats as coverage gaps.
- [ ] Audit container build contexts/layers alongside runner volumes and caches.
- [ ] Register owners, copy refs, versions, and lifecycles for every drill-spawned DB, volume, object, cache, and report.
- [ ] Execute cleanups strictly by exact target/version after hold and dependency checks.
- [ ] Enforce idempotent retries and state readbacks for async cloud operations and timeouts.
- [ ] Separate `DELETE_REQUESTED`, `DELETE_APPLIED`, and `VERIFIED_IN_SCOPE`.
- [ ] Run independent derived-copy reconcilers catching crashed runners and partial restores.
- [ ] Keep audit logs metadata-only with scoped access, retention, integrity, and SoD.
- [ ] Never roll up permission-blocked empty scans as 100% verified coverage.
- [ ] Split KPIs across integrity, business, security, restore restrictions, cleanup, and unknown copies.
- [ ] Cover wrong targets, wrong tenants, key drift, ledger outages, holds, replicas, CI leaks, and races in negative suites.
- [ ] Keep incident containment separate from wiping valid recovery assets.
- [ ] Bind PASS verdicts to exact manifests, generations, scopes, and evidence without overclaiming globally.
- [ ] Assign owners, risk ratings, and review dates to residual vendor, offline, and backup copies.
- [ ] Keep Markdown authoring/technical readbacks distinct from formal STEP 6 academic Content QA.

## 42. Summary

**Test backup copy** proves not merely that **"backups exist"**, but that **"valid business states recover cleanly under enforced permissions without resurrecting restricted data."** Core independent dimensions include **copy provenance/version/chains, classification, IAM/KMS, tenant/field masking, application invariants, RPO/RTO, retention/holds, deletion ledgers, and multi-region/provider copy lifecycles**.

Safe testing **prioritizes synthetic restores**, confines production-derived drills inside strictly gated enclaves, pins **immutable generations**, and restores into non-serving sandboxes. Readiness clears only after enforcing **current classification, authorization, and deletion/restriction watermarks** alongside business and security probes. Spawned logs, CI bundles, sandbox volumes, image layers, SaaS logs, and secondary backups constitute **new data copies governed by dedicated retention and cleanup**.

**Final success is never "100% green backup jobs"**—it is **recovering authorized purposes at the right restore point, exposing zero unauthorized raw fields, preventing stale field resurrection, preserving obligated evidence, cleaning up generated copies with readback evidence, and honestly reporting unobservable surfaces with assigned owners, risks, and remediation plans**.
