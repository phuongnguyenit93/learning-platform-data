# Backup access

## Learning objectives

After this lesson, learners can:

- Explain **Backup access** as permissions over backups, snapshots, recovery copies, decryption keys, metadata, catalogs, and the backup orchestration **control plane**; distinguish permission to view **production data** from permission to read, copy, download, restore, or delete backups.
- Build a **data inventory and access graph** for DB backups, object storage, VMs, file shares, volume snapshots, SaaS exports, cloud replicas, DR systems, archives, and test data.
- Classify backups based on the **most sensitive data and linkability/recoverability** in their contents, never downgrading labels merely because data is compressed, encrypted, or moved to another environment.
- Apply **least privilege, role separation, IAM/RBAC/ABAC, workload identity, JIT/PAM, MFA, approvals, and controlled break-glass** to backup create/list/describe/read/copy/delete/restore/manage-policy/manage-key actions.
- Analyze control-bypass paths through **storage permissions, snapshot APIs, KMS/decrypt, service accounts, signed URLs, cross-account replication, vendor portals, logs, CI/CD, restore environments, and backup admin privileges**.
- Design **key separation and encryption** for backups, recovery key governance, decrypt permissions, and key-loss/revocation scenarios, without treating encryption as a substitute for authorization.
- Distinguish **immutability/WORM, versioning, retention locks, snapshot protection, and isolation** from access restriction; understand ransomware, insider, and compromised admin account risks.
- Design a **restore-only workflow** bound by purpose, tenant, time, approval, isolated recovery, and **reconciliation of deletions/retention/permissions**, without creating broadly accessible environments containing production data.
- Measure effectiveness through **evidence-based access reviews, negative permission tests, restore drills, logs/alerts, copy inventory, key grants, and lifecycle/retention**, rather than concluding "backup is encrypted so it is safe".
- Practice with **Mermaid, permission tables, policy-as-code YAML, illustrative IAM JSON, application-layer SQL/Java/Spring Boot, risk registers, case studies, exercises, test matrices, and checklists**.

## 1. What is Backup access?

**Backup access** is the definition, granting, use, monitoring, and revocation of **permissions across the entire backup lifecycle**: creating/capturing backups, reading catalogs, listing objects, downloading snapshots, accessing or decrypting content, copying/transferring cross-region, restoring, modifying retention, deleting backups, and controlling keys/agents/jobs.

For example: an Order service stores names, contact numbers, delivery addresses, and transactions partitioned by tenant. An account may be blocked from directly querying another tenant's data, yet if that account is permitted to **download a full database snapshot** or restore it into a database it controls, it can access **every record** that the API layer restricted.

Thus, a backup is not "a lower-risk technical file than the database". It is often a **more complete dataset, accumulated over longer periods, with fewer business-layer query constraints**.

In the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module, Backup access is a core measure for **classifying and minimizing data throughout its lifecycle**. Backup design must avoid unnecessary data duplication; permissioning must restrict who/which services can view and restore; when retention or data deletion changes, the impact on snapshots, restores, staging, and subsequent copies must be evaluated.

> **Principle:** "Permission to operate backups" does not mean "permission to read all production data", "ability to take a snapshot" does not mean "ability to export snapshots externally", and "permission to restore" does not mean "permission to use restored data for arbitrary purposes".

### 1.1. A backup is an independent data asset

A backup must be governed with attributes such as:

- `backup_ref` and asset/source reference.
- Data categories and classification/label.
- Tenant/subject scope and data time range.
- Snapshot/version, creation time, retention policy.
- Location, account/project, storage class, region, copy chain.
- Compression/encryption mode, key ID/version, and decrypt permissions.
- Owner, operator, reader, restorer, and approver.
- Write/delete/retention lock permissions.
- Systems that have received copies or exports from the backup.
- Restore destination policy, deletion/hold reconciliation.
- Evidence of backup/restore tests and access reviews.

A successfully created backup file does not prove it **can be restored accurately**, is protected from unauthorized access, has proper retention, or has been deleted upon expiry.

### 1.2. Backup access spans both control plane and data plane

- **Data plane:** objects/chunks, volume snapshots, archives, database dumps, physical copies, and restored payloads.
- **Control plane:** job schedulers, backup policies, vault settings, catalogs, service identities, API permissions, cross-account configurations, restore orchestration.
- **Key plane:** KMS/HSM, wrapped keys, key grants, key policies, recovery secrets.
- **Observation plane:** backup job logs, audits, metrics, incident evidence, and catalog metadata.

An attacker may **lack read access to raw backups** yet still delete/shorten retention or stop backup jobs. Conversely, one may read backups via decrypt/copy permissions without having access to the backup management dashboard.

### 1.3. Define "access" by specific actions

Permissions should not be bundled vaguely:

```text
DISCOVER backup existence
LIST backup inventory
DESCRIBE backup metadata
CREATE new backup
READ backup bytes
COPY/EXPORT backup
DECRYPT backup
RESTORE into controlled target
MANAGE backup policy
MANAGE backup principals
CHANGE retention / lock
DELETE / EXPIRE backup
MANAGE encryption keys
VIEW audit and incident evidence
```

Different platforms use different API names, and a single action may implicitly entail multiple secondary actions. Real systems must inspect **effective permissions**, not just displayed role names.

## 2. How does backup access differ from production data access?

### 2.1. Business permissions usually do not apply to dump files

An application may enforce:

- OAuth scopes and purpose-bound APIs.
- Row/field-level authorization.
- Tenant isolation.
- Field masking.
- Query filters.
- Data loss prevention on exports.
- Auditing by business operation.

However, `pg_dump`, disk snapshots, or physical restores can contain **raw copies of every row/field** and historical values. Granting read access to a backup copy lets the recipient bypass **application-level** authorization.

Therefore **backup permissions must be independent and typically stricter than business permissions**, while protected by keys, identities, and restore constraints.

### 2.2. Comparing commonly confused permissions

| Permission | Example | Does not automatically grant |
|---|---|---|
| `ReadOrderById` | Support reads an order belonging to a case | Full DB dump, reading other tenants' orders |
| `CreateBackup` | Service runs scheduled snapshots | Downloading, decrypting, restoring to a personal account |
| `ListBackups` | Dashboard views status/capacity | Reading plaintext backup |
| `CopyBackup` | Replicating to an approved DR vault | Exporting to accounts outside the organization |
| `RestoreBackup` | Recovering to a controlled DR account/region | Opening raw PII to all developers |
| `DeleteExpiredBackup` | Retention-based cleanup | Shortening retention or deleting protected snapshots |
| `ManageBackupPolicy` | Adjusting schedule/RPO/RTO under change control | Accessing raw records |
| `ManageKmsKey` | Managing key policies/grants | Self-granting production data decryption |
| `ReviewBackupAudit` | Checking who created/downloaded/restored | Viewing customer content inside snapshots |

### 2.3. Backups do not strip data classification

If the source holds payment info, shipping contacts, support free text, secrets, or personally linkable data, the backup can hold similar categories—and often **more historical generations**. Compression, encryption, deduplication, or file extensions do not turn a backup into `PUBLIC` or `INTERNAL`.

A pragmatic rule: label a backup at least based on the **highest sensitivity of the data it can contain**, then separately review **decrypt accessibility, tenant mix, and retention**. This is a reference design guideline, not a universal taxonomy for every organization.

### 2.4. Post-restore read access is a different risk from Restore permission

A restore operator may not directly download a backup file yet choose to restore it into an instance where they hold SQL admin rights. In that case **restore permission + destination read permission** combines into backup data read access.

Policy reviews must analyze **chains of actions**, not just individual APIs in isolation.

## 3. Backup forms and where access permissions arise

| Copy type | What does it contain? | Access points to govern |
|---|---|---|
| **Logical database dump** | SQL/data export, schema, objects | DB privileges, dump file, storage destination, job credentials |
| **Physical database backup** | Data files, WAL/binlogs, snapshots | DB host, backup agent, snapshot service, restore environment |
| **Volume/VM snapshot** | Disk blocks, OS/app files, caches, possibly remaining secrets | Snapshot API, image sharing, cloning, mounted volumes |
| **Object storage backup** | Objects, versions, manifests | Bucket/container ACLs, object versions, access keys, lifecycle |
| **SaaS export/backup** | CRM/helpdesk/mail/cloud files | SaaS admin roles, integration tokens, vendor portals, exports |
| **Kubernetes/PV backup** | Manifests, PVC snapshots, possibly Secret data | Namespace/RBAC, CSI snapshots, backup CRDs, object store |
| **Workstation backup** | Documents, Downloads, browser/cache, credentials if present | Endpoint backup agent, admin console, restore targets |
| **File share/NAS backup** | Directories, file permissions, historical copies | Backup service identity, NAS ACLs, tapes, offline storage |
| **Incremental/differential** | Changed data + chain metadata | Permissions across entire chain and restore catalog |
| **Log-based recovery** | WAL/binlog/transaction/event archives | Log access, replay points, log encryption |
| **Replica/DR copy** | Near-source data copy, possibly continuously updated | Region/account, replication roles, failover roles |
| **Immutable/offline copy** | Copy kept separately for incident recovery | Retention locks, media custody, key recovery, access approvals |

### 3.1. A backup is not always a single object

Incremental backups typically depend on a base backup, manifests, and multiple chunks. Losing even one chunk, snapshot index, or key can cause restore failure. Conversely, read access across **the full chain** can yield data even if the user lacks access to the primary catalog.

### 3.2. Shareable snapshots are also data exports

An account/project can create or **share a snapshot** with another account. Once shared, the organization may be unable to recall copies replicated into the recipient's account. Policies are needed by account, tenant, role, destination, and approval; do not treat snapshot sharing as less sensitive than file export.

### 3.3. Local backups and cloud-managed backups differ

A `pg_dump` job to a server directory, a managed database snapshot, and a SaaS export have **different IAM/key/audit/retention models**. This general guidance is an evaluation model and does not assume every product natively supports every guard or API.

### 3.4. Catalog metadata can disclose sensitive information

Snapshot names like `customer-vip-acquisition-2026`, or object keys containing emails, account names, tenants, row counts, or timestamps can expose business-sensitive metadata. Principals with only `LIST/DESCRIBE` permissions still require least privilege and catalog export restrictions.

## 4. Inventory and data map for backup access

Before granting permissions, establish a **data and permission map**:

| Field | Meaning | Illustrative example |
|---|---|---|
| `source_asset_ref` | Authoritative business source | `orders.shipping_details` |
| `backup_asset_ref` | Independent snapshot/backup | `vault-shipping-backup-2026w48` |
| `data_categories` | Data types in scope | Contact, delivery address |
| `classification_ref` | Approved protection level | `RESTRICTED` |
| `tenant_scope` | Single/multiple tenants | `MULTI_TENANT` |
| `backup_format` | Logical, physical, snapshot, export | `DATABASE_SNAPSHOT` |
| `storage_zone` | Account/project/vault/region | `approved-dr-zone` |
| `encryption_ref` | Algorithm/key scope | `shipping-backup-key-v3` |
| `writer_identity_ref` | Workload creating the copy | `backup-writer-prod` |
| `reader_roles` | Roles able to view bytes/metadata | `restore-operator-approved` |
| `restore_destinations` | Permitted targets | `isolated-recovery-account` |
| `delete_authority_ref` | Who controls retention/deletion | `backup-policy-controller` |
| `retention_policy_ref` | Duration/trigger per policy | `shipping-backup-schedule-v2` |
| `copy_chain_refs` | Cross-region/vendor/tape copies | `dr-replica-b` |
| `audit_owner_ref` | Who reviews access | `security-backup-review` |
| `restore_reconciliation_ref` | Deletion/permission reconciliation | `deletion-ledger-runbook` |
| `review_state` | Verified or pending | `CAPABILITY_TEST_PENDING` |

Identifiers are for learning only, not taken from production environments.

### 4.1. Identify every entry point, not only the backup console

Someone may access backups through:

- The backup management console.
- Storage APIs or an object browser.
- VM/disk snapshot clone APIs.
- Database-native backup/restore tools.
- Service account credentials from CI/CD.
- KMS grants or ability to modify key policies.
- A restored DR instance.
- Vendor support portals.
- A pre-signed URL or share/export.
- Local backup files, admin laptops, or portable drives.
- Audits/logs/errors containing raw dump paths/temporary credentials.

**Indirect access paths** are commonly where data read privileges are underestimated.

### 4.2. Data inventory must have an owner and lifecycle

A backup lacking an owner, purpose, classification, retention, access policy, and restore test should be treated as a **governance gap**. Never grant access to the entire IT group just because an asset is unregistered.

### 4.3. Multi-tenant data alters impact

A cluster-wide snapshot can hold all tenants. Full-snapshot restore permission has a **larger blast radius** than reading 1 record from 1 tenant. If per-tenant restoration is needed, review strategies for **segmentation, selective recovery, or approved restore filtering** alongside engine-specific limits.

## 5. Threat model: who wants to do what with backups?

### 5.1. Security objectives

- **Confidentiality:** no one outside approved roles/purposes reads/decrypts/exports backup data.
- **Integrity:** backups cannot be swapped/poisoned to restore false data or plant malware.
- **Availability:** backups remain recoverable when production is destroyed or encrypted for ransom.
- **Accountability:** know who acted, when, and under which policy/approval.
- **Minimization:** avoid retaining, duplicating, or sharing raw data beyond need.
- **Lifecycle:** retention/deletion/restore must not resurrect legitimately disposed data.

### 5.2. Reference threat groups

| Group | Potential objective | Mistake creating opportunity |
|---|---|---|
| Attacker with stolen backup token | Download/read snapshots | Long-lived API keys/broad permissions |
| Ransomware operator | Delete/encrypt backups or keys | Prod admins also have backup delete rights |
| Insider with operational rights | Restore raw data to controlled environment | Unrestricted restore destinations/lack of approval |
| Dev/test team | Copy production backup to debug | Missing synthetic-data policy/segregation |
| Third-party vendor/admin | Download exports or retain beyond scope | Broad portal roles, weak contracts/copy inventory |
| Compromised CI/CD | Create snapshot exports, read secrets | Secrets in build logs, overly broad workload roles |
| Compromised KMS/key admin | Grant decrypt/disable keys | Lack of SoD/key grant monitoring |
| Careless operator | Shorten retention or delete sole copy | Missing change approvals/immutability |
| Out-of-date DR operator | Restore old snapshot with stale permissions | Missing deletion/authorization reconciliation |
| Audit metadata viewer | Infer project/customer/incident | Catalog/logs contain PII and broad access |

### 5.3. Warning: "backups are an all-data read point"

In production, an analyst may be limited by the API to viewing 1 order. A snapshot restored with DB owner rights bypasses all application-level row/field checks. **Backup readers and restore admins require dedicated security review**, often carrying higher risk than application users.

### 5.4. Key attack paths

```mermaid
flowchart TD
    A[Stolen / broad workload identity] --> B[Backup control plane]
    B --> C{Effective privilege?}
    C -->|Read/copy| D[Backup object / snapshot]
    C -->|Restore| E[Choose recovery destination]
    C -->|Manage key| F[KMS key/grant policy]
    D --> G[Decrypt if key permission exists]
    E --> H[Restored database with plaintext]
    F --> G
    G --> I[Sensitive data access]
    H --> I
    C -->|Delete/change retention| J[Recovery availability loss]
    K[Audit, approvals, guardrails] -.-> B
    L[Separate recovery account + key policy] -.-> E
```

The diagram illustrates **permission paths to audit**, not attack instructions. Prevention requires applying controls at every boundary, not merely hiding a download button in the GUI.

### 5.5. Do not equate access capability with an occurred incident

A role possessing `ReadBackup` capability is a **potential permission risk**, not proof someone read data. Use audits/access tests to distinguish **permission exposure, suspicious activity, verified data disclosure**, and unknowns.

## 6. Standardizing backup actions into least-privilege permissions

### 6.1. A clear action model

| Action | Typical legitimate principal | Control characteristics |
|---|---|---|
| `BACKUP_CREATE` | Scheduled backup workload | Only approved sources/vaults |
| `BACKUP_WRITE` | Backup agent | Put/write to vault; does not imply read |
| `BACKUP_LIST` | Monitor/catalog service | Minimal metadata, scoped |
| `BACKUP_DESCRIBE` | On-call/SRE | Must not return sensitive secrets/material |
| `BACKUP_READ_BYTES` | Approved restore workflow | Approval/JIT, fixed destination where possible |
| `BACKUP_COPY` | DR replication identity | Destination account/region allowlist |
| `BACKUP_RESTORE` | Recovery operator/service | Isolated destination, policy gate |
| `BACKUP_DELETE_EXPIRED` | Lifecycle service | Eligible objects only, cannot alter locks |
| `BACKUP_RETENTION_MANAGE` | Governance/change authority | Approval/dual control, audit |
| `BACKUP_IMMUTABILITY_MANAGE` | Restricted separate role | Excluded from routine operators |
| `BACKUP_KEY_DECRYPT` | Context-bound restore service | Key usage bound to restore scope |
| `BACKUP_KEY_ADMIN` | Security/KMS admins | Cannot self-grant data decrypt/read if separated |
| `BACKUP_AUDIT_READ` | Security reviewers | IAM, metadata minimization, and retention |
| `BREAK_GLASS_RECOVERY` | Conditional emergency role | Time/case bound + post-review |

Action names are a **learning model**, not direct mappings to vendor APIs. In practice, map all **secondary API permissions**—for instance, creating a restore instance may entail creating networks, attaching disks, managing identities, creating key grants, and reading secrets.

### 6.2. Reference role matrix

| Role | Create | List/status | Read bytes | Restore | Delete | Retention/lock | Manage key |
|---|:---:|:---:|:---:|:---:|:---:|:---:|:---:|
| Backup writer service | ✓ | Limited | — | — | — | — | Encrypt only if needed |
| Backup monitor | — | ✓ | — | — | — | — | — |
| Routine SRE/on-call | — | ✓ | — | Requires approval | — | — | — |
| Approved restore service | — | Per job | Per scope | ✓ into isolated zone | — | — | Context-scoped decrypt |
| Retention cleanup service | — | Per target | — | — | Eligible only | — | — |
| Backup policy admin | Configure | ✓ | — | — | — | Per change policy | — |
| KMS key admin | — | Key metadata | — | — | — | — | ✓ but no auto decrypt |
| Security auditor | — | ✓ audit | — | — | — | — | — |
| Emergency recovery operator | Per case | ✓ | Per case | Per case | Very tightly bounded | Not by default | Per approval |

Checkmarks (✓) describe **design goals**, not proof that a vendor's RBAC supports every cell independently. When products bundle permissions, use compensating controls such as separate accounts, custom workflows, or approvals.

### 6.3. "Can restore" can mean "can read"

If a user can spin up a VM/DB from a snapshot, reset the admin password, or grant themselves instance access, Restore **equates to read access**. During security reviews, evaluate **permission composition** and plaintext reachability at the destination.

### 6.4. Backup deletion must be a separate privilege

Do not grant backup writers permission to delete historical backups by default. If the writer is compromised, the attacker should not easily wipe needed restore points. Protect retention/immutability with **separate identities and conditional grants**, alongside a recovery runbook for legitimate errors.

### 6.5. Never let service accounts share admin tokens

Each backup job/service needs its own workload identity with minimal scope, lifecycle, and logging. Shared long-lived keys are easily harvested from scripts, CI logs, configurations, or laptops.

## 7. IAM, RBAC, ABAC, and context-aware access

### 7.1. RBAC is only a starting point

RBAC defines permissions by role, yet two backups can differ vastly in sensitivity, tenant, region, purpose, and retention.

For example, the same `RestoreOperator` role:

- May restore a **synthetic test snapshot** without production approval.
- May restore a **restricted production backup** only under an approved case, into an isolated recovery zone, for a limited duration.
- Must not share snapshots to external accounts.
- Must not unilaterally alter retention locks or key grants.

### 7.2. ABAC adds fine-grained constraints

Attributes to consider include:

- Actor/role and workforce status.
- Workload identity, mTLS/service attestation where appropriate.
- Data label/sensitivity.
- Source asset, tenant, classification.
- Approved backup vault/account/region.
- Requested action.
- Approved purpose/case/change reference.
- Destination account, network, environment.
- Device health/managed posture for human operators.
- Time/JIT privilege lease.
- KMS encryption context and key scope.
- Retention/hold/immutability state.

**Authoritative decision attributes must come from trusted sources**; never trust user-supplied `purpose=DR_APPROVED` or `destination=INTERNAL` without verification.

### 7.3. Policy resolution cannot ignore secondary layers

A provider may layer identity policies, resource-based policies, organization-level guardrails, key policies, session policies, and service controls. An Allow at one layer does not guarantee a Deny at another is bypassed or vice versa; **effective behavior depends on the real system's semantics**.

Policy documentation must capture **effective permissions after all layers**. Do not assume a generic `Deny precedence` rule behaves identically across every backup SaaS.

### 7.4. Tenant boundaries must hold on restored copies

A multi-tenant snapshot may hold tenants A and B. Being a support agent for A does not grant permission to restore the entire snapshot and read tenant B. Consider selective restore into a dedicated zone with filtering, or restoration by a restricted service that outputs only an **approved projection**, rather than giving team A full DB owner rights.

### 7.5. Policy drift and access reviews

Permissions can widen over time due to:

- Temporary debugging grants that never expire.
- New vendor connectors attached to overly broad roles.
- Project migrations where resource policies go un-updated.
- Old service accounts left active.
- Cross-region copies using broad key grants.
- IAM wildcards `*` added during migrations.
- Old snapshot shares never revoked.

Maintain policy diffs, inventories, and **periodic effective-access reviews**, rather than merely checking role name lists.

## 8. Workload identity, secrets, and temporary privileges

### 8.1. Workload identities beat long-lived secrets

For modern cloud/workloads, prefer identities with appropriate scope, lifetime, audience, and permissions instead of placing long-lived access keys in config files. When secrets are unavoidable, store them in a secret manager, enforce rotation and access auditing, and keep them out of logs/backups.

A backup script run via CI/CD should never hold access to **all production secrets**, `KMS Decrypt` on all keys, and `Backup Delete` organization-wide.

### 8.2. JIT/PAM for restore operations

**Just-in-time access (JIT)** and **privileged access management (PAM)** can support:

1. Operator opens a case/incident with a stated purpose.
2. Verify identity/MFA, eligibility, and approval.
3. Temporarily issue a role scoped to snapshot/destination/time.
4. Bind required key grants to the target.
5. Audit sessions and actions within appropriate scope.
6. Revoke the privilege lease upon expiry.
7. Review restore outcomes and clean up the environment/data copies.

JIT limits **how long permissions exist**; it does not replace controls on restored data or downloaded copies.

### 8.3. Permission to issue grants can be riskier than current decrypt rights

A KMS administrator lacking direct `Decrypt` permission who can **add grants/policies to themselves** for `Decrypt` still possesses data access capability. Review **delegated privilege escalation**, IAM assume-role chains, and policy/permission modification rights.

### 8.4. Service account lifecycle

- Provision with an owner and purpose.
- Scope source/vault/region/action.
- Avoid sharing across prod/test without approved justification.
- Monitor last-used time, key/grant expiry, and rotations.
- Revoke upon workload/vendor offboarding.
- Check for permission drift.
- Never leave service accounts orphaned without management.

### 8.5. MFA, device posture, and human access

Human operations with sensitive backup privileges typically require strong authentication and managed devices commensurate with risk. **MFA does not shrink overly broad permissions**: an MFA-authenticated person can still abuse full restore if the workflow lacks scope limits.

## 9. Segregation of Duties: creator, restorer, and key manager

### 9.1. Duties to separate

| Duty | Purpose | Risk if one person holds all rights |
|---|---|---|
| Run backup job | Ensure backups operate | Can alter job to exfiltrate data |
| Manage backup policy | Schedule/retention/source/vault | Can disable jobs or shrink recovery coverage |
| Restore data | Recover service per incident | Can restore full data just to view |
| Manage encryption keys | Key policy/rotation/recovery | Can grant decrypt to themselves |
| Approve exceptional access | Verify purpose/scope | Can self-approve data disclosure |
| Audit access | Monitor and investigate | Can delete/hide trails if holding admin rights |
| Delete expired backups | Cleanup per retention | Can delete still-needed restore points |
| Manage users/IAM | Adjust permissions | Can escalate into backup/key planes |

Segregation of duties must analyze **effective permission chains**: a backup admin allowed to edit IAM/KMS can bypass the role matrix.

### 9.2. Dual control is not a rubber-stamp button

For high-sensitivity actions like removing immutable protection, restoring a full production DB to a new zone, cross-account sharing, or destroying keys, require **two independent individuals/groups** to review per policy.

Approvals must record **scope, purpose, evidence, and expiration**, not just a targetless "OK".

### 9.3. Break-glass is necessary but must be bounded

During production ransomware or a disaster, certain rights may require temporary elevation. However:

- Require identity/case binding and appropriate authentication.
- Maintain independent monitoring where feasible.
- Never allow break-glass to delete immutable vaults by default.
- Bound destination/time/key access where practical.
- Log and conduct post-incident review.
- Revoke elevated privileges.
- Inspect data created at the restore destination.

An **unmonitored, permanent** break-glass account is a major vulnerability.

## 10. Data encryption and backup key separation

### 10.1. Three data states to protect

- **In transit:** moving from source to vault, across regions/accounts, and to restore destinations.
- **At rest:** snapshots/objects/chunks, manifests, local staging, vaults, backup media.
- **In use:** while the backup agent reads plaintext or the restore service decrypts, mounts volumes, and builds a new DB.

Encryption at rest does not make backups public or exempt from IAM; during restore, plaintext can appear in memory/disk/caches/logs.

### 10.2. Envelope encryption, DEKs, and KEKs

Illustrative model:

```mermaid
flowchart TD
    A[Source data / backup chunks] --> B[Authenticated encryption using DEK]
    B --> C[(Encrypted backup object)]
    D[Protected DEK] --> B
    E[KMS/HSM-controlled KEK] --> F[Wrap/unwrap DEK]
    D --> F
    F --> G[(Wrapped DEK + key metadata)]
    C --> H[Approved restore workflow]
    G --> H
    H --> I[Decrypt only in isolated recovery]
    J[Backup IAM + KMS IAM + approval] --> H
```

Real systems may use different managed encryption, provider-specific APIs, or software crypto. Never invent custom backup encryption when vetted solutions exist.

### 10.3. Why separate keys by environment, purpose, or vault?

If one shared key covers **prod, test, analytics, and backups**, broad decrypt rights can breach isolation zones. Consider:

- Separate prod/test keys.
- Backup key management in a separate administrative domain.
- Key grants bound to restore purpose/approved destinations.
- Separate scopes for ultra-sensitive data/tenants if architecturally suitable.
- Recovery key procedures and DR accessibility.
- Auditing Decrypt, CreateGrant, and Disable/DeleteKey operations.

Do not claim "one key per record" is always optimal; select granularity based on threat model, performance, key limits, retention, and selective deletion.

### 10.4. Ciphertext alone does not guarantee unreadability

A principal may simultaneously hold:

```text
READ_BACKUP_OBJECT
+ KMS_DECRYPT
+ permission to choose restore destination
= possible access to sensitive plaintext
```

Analyze permission chains and service grants. If a restore service holds key access, restrict **who controls the service and destination**, not merely hiding the key ID.

### 10.5. Do not equate key rotation with key destruction

- **Rotation:** introduces a new key/version for future operations; old keys may still be needed to decrypt old backups.
- **Rewrap:** wraps a DEK with a new KEK; does not prove old DEKs vanished.
- **Disable:** restricts key usage within scope; may be reversible.
- **Destroy:** removes key material per verified semantics, potentially causing data loss.
- **Revoke grant:** revokes calling permission, without deleting data/keys.

A severe error: deleting a backup's key before retention expires, leaving DR unrecoverable. The opposite error: keeping every key forever, letting an attacker decrypt the entire data history out of purpose.

### 10.6. Crypto-erasure has limits

If a backup is separately encrypted and its sole decryption key is destroyed **with evidence that no other key/plaintext copies exist**, cryptographic erasure can be part of a disposition strategy. However:

- Deleting a key reference does not necessarily destroy key material.
- Shared KEKs can affect still-valid data.
- Plaintext exports/downloads at recipients are not deleted.
- Backups restored into new DBs may use different keys.
- Key copies, recovery materials, and vault snapshots need review.

Never mark `ERASED` just because decrypt permissions were disabled without fully evaluating assumptions.

## 11. Permissioning by stage of backup operation

### 11.1. Backup writer: write-only where architecture permits

A service that only takes scheduled backups may need:

- Source data read permission **sufficient for backup**; this is a sensitive source-side permission.
- Write permission to the backup vault or managed backup invocation.
- Key usage permission to encrypt.
- Status/health reporting permission.
- No default permission to read/export/delete prior snapshots.

Not every product supports pure write-only: backup engines may need to list/read metadata to compute incremental chains. In that case **document required secondary privileges**, scope by resource/version, and monitor.

### 11.2. Backup operator: managing jobs, not reading data

Operators may need to adjust schedules, investigate failures, and view capacity and health. Do not grant `DownloadBackup` or `KMS Decrypt` for this. Job logs should omit raw paths/PII so operators can work without viewing content.

### 11.3. Restore operator: case- and target-scoped permissions

Restore workflows should restrict:

- Approved backup source/version.
- Destination network/account/tenant and classification.
- KMS grants needed for the job.
- Time/case/actor identity.
- Post-restore access: who may connect to the DB?
- Cleanup/retention of the restored copy.
- Reconciliation of deletion/retention/permission states.

### 11.4. Backup deleter: delete only eligible copies

Lifecycle services should delete only backups eligible under retention policy and outside valid holds/immutability windows. Where systems expose direct delete APIs, separate `DELETE_EXPIRED` from `DELETE_ARBITRARY` via workflows or policy guards wherever possible.

### 11.5. Security audit reader: minimal metadata

Security needs to see who copied/downloaded/decrypted/restored/deleted, without needing full backup bytes by default. Audit events should carry opaque backup refs, actor roles, actions, approved cases, outcomes, and key usage references; no raw payloads.

## 12. Backup architecture and isolation boundaries

### 12.1. Defense-in-depth model

```mermaid
flowchart LR
    A[(Production Data)] -->|Scoped backup writer| B[Backup Service]
    B --> C[(Primary Protected Vault)]
    C -->|Approved replication| D[(Isolated DR Vault)]
    C --> E[Backup Catalog Metadata]
    E --> F[Monitoring / Audit]
    D -->|JIT approved restore| G[Isolated Recovery Zone]
    H[Identity + Approval System] --> B
    H --> G
    I[KMS Key Domain] --> C
    I --> D
    I --> G
    G --> J[Deletion / Policy Reconciliation]
    J --> K[Verified Service Promotion]
    F --> L[Security / Data Owner Review]
```

This diagram shows **required responsibilities**, not a mandate for a single cloud/vendor. A backup may be offline media rather than a cloud vault; equivalent trust boundaries must be established.

### 12.2. Separate accounts/projects/vaults

Separating backup/DR from production can prevent an attacker compromising one prod role from wiping all copies. However:

- Cross-account trusts may be overly broad.
- Replication identities can be abused.
- Key policies may allow prod admins to decrypt DR backups.
- Central identity admins may control every account.
- Restore destinations may open public networks.

**Account isolation is helpful but does not prove SoD by itself.** An effective-access graph is required.

### 12.3. Network restrictions

Measures may include private connectivity/endpoints, firewall/VPC restrictions, egress controls, approved destination classes, and session policies, depending on the product. Do not assume "backup sits in a private subnet" suffices if users have snapshot APIs and cross-account share/copy rights.

### 12.4. Storage resource policies

Inspect:

- Bucket/container/object ACLs or resource policies.
- Snapshot sharing/public access settings.
- Organization guardrails and service roles.
- Versioning, object-lock/immutability.
- Encryption configuration and key grants.
- Cross-region/account replication.
- Signed URLs and temporary access links.
- Root/admin emergency permissions.

Do not assume source storage policies are preserved identically when copied to another region/account.

### 12.5. Metadata-plane least privilege

Backup catalogs contain labels, tenants, object refs, and timestamps. An operator needing only capacity/health may not need full object names. Use aggregated dashboards and restrict catalog permissions where appropriate.

## 13. Immutability, air gaps, and ransomware defense

### 13.1. What does immutability solve?

**Immutable backup/WORM** prevents modifying/deleting backup copies prior to policy expiry under platform mechanisms. It is a crucial layer for protecting **integrity and availability** against ransomware or operational mistakes.

However, **immutable does not mean confidential**. A principal with read/decrypt permission can still exfiltrate data even though the backup cannot be deleted.

### 13.2. Three attributes to test separately

| Attribute | Question | Reasonable test |
|---|---|---|
| **Cannot delete before expiry** | Who could wipe restore points? | Negative test deleting/shortening retention via under-privileged role |
| **Cannot overwrite/tamper** | Does content have integrity protection? | Test modifying/editing manifest rejected; verify integrity on restore |
| **Cannot read/export outside policy** | Who can extract data while snapshot persists? | Negative test unauthorized read/copy/decrypt/restore |

### 13.3. Versioning does not equal immutability

Versioning preserves previous object versions, yet an actor with appropriate rights can delete versions or alter policy. Immutability/retention locks carry distinct semantics and may have special governance or exceptions. Verify the **actual provider/vault/retention mode**.

### 13.4. "Air-gapped" should not be a marketing label

An offline/isolated copy reduces direct connectivity, yet media import/export workflows, backup agents, key escrow, catalogs, and operators still create trust boundaries. Evaluate:

- Who can connect/import/export?
- Where are metadata and keys stored?
- Access during emergency recovery?
- Integrity verification prior to restore?
- Access logs and chain of custody?
- Plan for lost devices/media?

### 13.5. Immutable retention has trade-offs with data deletion

When backups are held immutably under policy, deleting a single record directly is not always possible. Plan for **retention expiry, restricted access, restore reconciliation, selective copy management**, and review of applicable obligations. Do not declare immutable backups exempt from all deletion obligations, nor destroy entire restore sets without assessment.

## 14. Cross-account, cross-region, and third parties

### 14.1. Every copy is a data-sharing decision

Replicating to a DR region, backup account, or vendor vault creates a **new copy** with its own:

- Identity and administrative permissions.
- Data residency/processing location.
- Key policy and recovery authority.
- Retention/immutability mode.
- Snapshot sharing/copy permissions.
- Logs, billing/catalog metadata.
- Restore procedures.
- Deletion and offboarding obligations.

Do not treat a copy as "internal" merely because it is automated; verify recipients and processor roles in context.

### 14.2. Cross-account role trust

An overly broad trust policy letting out-of-scope principals assume roles can open backup read/copy paths. Restrict **principals, conditions, external identity semantics, and session scope**, monitoring trust changes.

Never use wildcard role assumption to fix backup permission errors; that can expose multi-tenant backup data.

### 14.3. Cross-region key usage

Another region may use a separate key, key replica, or re-encrypt during copy. Restore tests must verify **key recovery in DR** without granting decrypt to broader roles. If destination encryption/metadata differs, asset classification and audits must carry forward.

### 14.4. Vendor backup services

A backup SaaS may request broad integration access to databases, cloud drives, CRMs, or object stores. Ask:

- What source read scope is required?
- Can fields/tenants be minimized?
- Does the vendor store ciphertext or have decrypt capability?
- What are key custody and subprocessors?
- Where are data/copies/reports stored?
- Who at the vendor holds support/restore privileges?
- What audit logs, MFA, JIT, and deletion/offboarding evidence exist?
- Retention of backups and temporary support copies?
- Are vendor break-glass/support actions case-controlled?

Do not assume a vendor has strong policies simply because of an "encrypted backups" label. Verify contracts and actual capabilities.

### 14.5. Offboarding a vendor/DR account

When terminating a service, review remaining backup copies, read grants, shares, keys, temporary export links, incident evidence, and logs. Revoking an integration token **does not delete transferred backups**.

## 15. Backup access and restore environment permissions

### 15.1. Restoring is creating another data asset

A restore creates a **new database, VM, volume, or object collection**. It can hold plaintext and sensitive data **from snapshot time**, including subsequently deleted records or altered permissions.

Restore is therefore a **data creation and data sharing event**, requiring its own purpose, owner, classification, TTL, IAM, keys, network, and cleanup.

### 15.2. Restore-only into an isolated zone

A safe workflow typically:

1. Selects an approved backup/version.
2. Issues a JIT role and case-scoped decrypt grants.
3. Restores into an **isolated recovery account/project/network**, non-public.
4. Blocks unapproved outbound sharing.
5. Verifies integrity/schema and correct source/tenant.
6. Reconciles **deletion ledger, corrections, revoked grants, retention, and policy changes**.
7. Strips/protects raw fields if only a subset extraction is needed.
8. Verifies authorized access at the destination.
9. Promotes the service or exports minimal projection per approval.
10. Revokes temporary permissions/keys and deletes the restored copy per lifecycle.

### 15.3. Do not use production backups to create broad dev databases

A developer reproducing a query bug does not automatically need a full customer snapshot. Prefer **synthetic fixtures, vetted masked subsets, or query plans/test scenarios**. When production-derived data is truly required, enforce purpose, scope, approval, access controls, retention, and cleanup.

### 15.4. Risk of restoring stale permission states

Old snapshots may contain:

- Revoked users/roles.
- Rotated secrets/API keys.
- Deleted records.
- Old permission rows/feature flags.
- Session tokens/caches.
- Corrected customer contacts.
- History expired from current production.

Post-restore, reconcile **authorization/security configuration**, not only business data.

### 15.5. Do not treat "restore test passed" as "security passed"

A passing restore test may only prove the database mounted. To validate backup access, test:

- Can operators read/not read raw data?
- Are restore destinations properly bounded?
- Are KMS decrypt grants restricted to the approved workflow?
- Can old service accounts access it?
- Were deletion ledger/corrections applied?
- Do restored copies/logs have TTLs and owners?
- Do egress/recipient controls work?

### 15.6. Cross-tenant restore

A snapshot holding multiple tenants generally cannot simply be handed to one tenant to restore. If recovering only one tenant's data, perform **controlled extraction/projection** by an authoritative service, with tests confirming no other tenant is exposed. Do not hand raw snapshots to a tenant support role.

## 16. Restore reconciliation: deleted data and changed permissions

### 16.1. The "data resurrection" problem via backups

A snapshot at `T0` may hold a customer's address. At `T1`, the data becomes eligible for deletion and is removed from the live database. If at `T2` snapshot `T0` is restored without reconciling deletion state, the address can reappear.

This is a **lifecycle and access risk**: principals with restore rights can accidentally or intentionally bring back data no longer permitted to be served.

### 16.2. Isolated restore + policy reconciliation

```mermaid
flowchart TD
    A[Approved backup version] --> B[Restore to isolated zone]
    B --> C[Integrity / schema / key validation]
    C --> D[Load trusted deletion and correction records]
    D --> E[Apply deletion tombstones / retention rules]
    E --> F[Reconcile roles, grants, secrets and policies]
    F --> G[Rebuild search, caches and derived views]
    G --> H[Access and data minimization tests]
    H --> I{Approved criteria passed?}
    I -->|No| J[Keep isolated; remediate; document gaps]
    I -->|Yes| K[Promote service/approved projection]
    K --> L[Revoke JIT access; audit; cleanup]
```

### 16.3. The deletion ledger also needs protection

A ledger contains `object_ref`, `deletion_version`, `policy_ref`, or hold context. It may link to subjects; do not store full phone/address values. Systems need **capability to recover a ledger newer than the snapshot** with integrity protection. If the ledger is lost, DR may fail to distinguish legitimately deleted data from data still retained.

### 16.4. Policy must distinguish retention and holds

Some records in a snapshot remain required under approved obligations/holds, while others have ended purpose. Upon restore, do not run a naive timestamp `DELETE ALL BEFORE T1`. Review by **record/field/purpose/tenant and decision version**, not just DB-wide.

### 16.5. Post-incident key/secret rotation

Old snapshots may hold revoked configurations and credentials. Reconciliation must:

- Never restore old secrets into publicly serving zones.
- Verify IAM/service accounts in the restored environment.
- Bind current keys/secrets or rotate per policy.
- Never log plaintext keys in restore logs.
- Never grant broad KMS rights just to "make restore work".
- Verify source and destination access against trust boundaries.

### 16.6. Verified read path matters more than restore job status

A job may return `RESTORE_SUCCESS` yet restore the wrong time point, miss an incremental chunk, or open broad permissions. Verify:

- Does the database have integrity and accurate valid data?
- Have deletions/corrections been reconciled?
- Is tenant/object authorization still accurate?
- Have destination networking/identities been reviewed?
- Are there temp copies/unmounted volumes needing cleanup?
- Can sensitive objects eligible for deletion still be retrieved?

### 16.7. Backup retention and deletion need not occur simultaneously

A snapshot needed for recovery may still hold data deleted at the source. Maintain an approved retention plan, **restricted backup use permissions**, restore reconciliation, and truthful reporting of remaining copies. Never claim data vanished from all snapshots when it has not.

## 17. Backup access logging, monitoring, and telemetry privacy

### 17.1. Which actions must be audited?

Most critical events typically include:

- Create, retry, failure, and backup configuration changes.
- Backup catalog list/describe when metadata is sensitive.
- Snapshot read/export/download/clone/share.
- Cross-account/cross-region copies and recipients.
- Restore requests, approvals, targets, and outcomes.
- KMS decrypt/unwrap/create-grant/policy changes.
- Snapshot delete/expire, retention/immutability changes.
- Permission grants/revokes, assume-role, service account usage.
- Break-glass activation, privilege escalation, and approvals.
- Failed access attempts, unexpected sources/targets.
- Changes to audit logging, monitoring, or retention settings.

Not all vendors audit the same actions; verify **which service/layer actually emits events and with what latency**.

### 17.2. Minimal audit event JSON

```json
{
  "event_ref": "AUD-BACKUP-TEST-024",
  "occurred_at": "2026-11-30T09:00:00Z",
  "actor_ref": "recovery-operator-test",
  "actor_type": "HUMAN_JIT_ROLE",
  "session_ref": "JIT-TEST-071",
  "approved_case_ref": "DR-CASE-TEST-005",
  "backup_asset_ref": "shipping-snapshot-test-v42",
  "source_classification_ref": "RESTRICTED",
  "action": "BACKUP_RESTORE",
  "destination_ref": "isolated-recovery-account",
  "key_use_ref": "backup-key-prod-v3",
  "policy_version": 4,
  "decision": "ALLOW",
  "operation_outcome": "RESTORE_JOB_STARTED",
  "reconciliation_status": "PENDING"
}
```

This is a **simulated** event. Never store raw snapshot paths containing emails/secret tenants, full cloud credentials, customer records, plaintext DEKs, or restore commands with tokens in audit logs. `backup_asset_ref` and `actor_ref` can still link to people/organizations and need appropriate permissions and retention.

### 17.3. Separate decision from execution outcome

```text
ACCESS_REQUESTED
POLICY_APPROVED
TEMPORARY_GRANT_ISSUED
BACKUP_OBJECT_READ_ATTEMPTED
BACKUP_BYTES_EXPORTED
RESTORE_STARTED
RESTORE_FAILED
RESTORE_COMPLETED
RECONCILIATION_PENDING
RECONCILIATION_VERIFIED
TEMPORARY_GRANT_REVOKED
RECOVERY_COPY_DELETED
```

`RESTORE_STARTED` does not mean the DB is usable. `ACCESS_APPROVED` does not prove the operator viewed data. A `KMS_DECRYPT` event may be a legitimate workload; evaluate case/actor/context before declaring an incident.

### 17.4. High-priority alerts

| Signal | Risk to investigate | Context check |
|---|---|---|
| Unusually large backup download | Out-of-purpose copy/export | Identity, case, asset, destination |
| Snapshot shared to new account | Cross-boundary disclosure | Approved account/recipient, audit |
| Key decrypt outside restore window | Key grant misuse | JIT lease, actor, service, key scope |
| Attempt to disable/delete backup vault | Ransomware or operator error | Approval, immutability policy, admin role |
| Mass retention reduction | Loss of recovery points | Change ticket, effective diff |
| Backup writer switched to unknown target | Data exfiltration or misconfiguration | Destination registry, pipeline change |
| Restore into dev/test project | Production data exposure | Approved isolation, field minimization |
| New IAM wildcard grant | Privilege escalation | Effective access graph |
| Access by offboarded account | Orphaned credential | Credential lifecycle |
| Audit collector disabled | Loss of detection visibility | Independent logging/alert |
| Abnormal backup success rate | Failure or tampering | Integrity/restore tests |
| Rapid snapshot enumeration | Inventory discovery | Role/purpose and catalog access |

Alerts do not automatically prove malicious activity. Causes can include legitimate DR, rotation, or new deployments; triage with owners/cases and evidence.

### 17.5. The audit store must also be in the backup inventory

Backup access logs can hold sensitive metadata. If audit data is backed up to a SIEM or object storage, that creates a new **access/retention/copy lifecycle**. Never use audit necessity as a reason to keep full raw commands, secrets, or user activity forever.

### 17.6. Monitoring does not replace negative tests

Seeing no download events today does not prove a role lacks download permissions. Verify **effective permissions**, simulate denied actions, and test restore destination/key restrictions in an authorized synthetic environment.

## 18. Retention, deletion, legal hold, and backup access

### 18.1. Access alone does not solve retention

An encrypted backup accessible by only 2 people can still retain **out-of-purpose data** too long. Conversely, a snapshot needed for DR may have valid retention yet be exposed by broad export rights.

Govern **both access and lifetime**:

- Retention triggers/schedules.
- Minimum protection periods and expiry.
- Authorized hold/exception scopes.
- Copy counts and regions.
- Permissions to alter retention.
- Cleanup/expiry proofs.
- Key lifecycles.
- Restore reconciliation.

### 18.2. Distinguish backup retention from record-level deletion

A record may be eligible for deletion in the primary database while historical snapshots remain. If individual backups cannot be safely edited, maintain plans for **retention expiry, restricted permissions, restore policies, deletion ledgers**, and report limitations. Never equate "source deleted" with "all copies deleted".

### 18.3. Immutable backups and deletion decisions

If data sits in an immutable snapshot under policy, simply calling a field-delete API does not finish the job. Review actual obligations/scope and approved methods, avoiding both extremes:

- Keeping every backup forever because "immutable".
- Deleting entire recovery sets still under valid obligations/needs because of one record.

### 18.4. Legal holds require authority

A `legal_hold=true` flag self-asserted by a request or backup job is not authorization. Holds need an issuer, reason/category, asset scope, effective time, review, and release. Authority to create/release holds must be separated from routine backup writers/readers.

### 18.5. Deletion and crypto-erasure must inspect key scope

A backup using a shared KEK may hold 1,000,000 records. Destroying the KEK to erase one record breaks recovery for all. When designing selective deletion, weigh **key granularity, backup segment lifecycles, logical filtering, and restore reconciliation**, rather than forcing one technique everywhere.

### 18.6. Backup access after offboarding

When an employee, vendor, or service is offboarded:

- Revoke sessions/roles/keys/grants.
- Review pending restore jobs and signed URLs.
- Check previously copied or downloaded snapshots.
- Reconcile audit access.
- Assess copies on vendor endpoints/vaults.
- Never claim revoking a key deleted previously downloaded plaintext files.

## 19. Policy-as-code for Backup access (illustrative YAML)

A policy must bind **asset, actor, action, destination, data classification, purpose, approval, key context, and audit**.

```yaml
policy_ref: BACKUP-ACCESS-SHIPPING-001
version: 4
status: example_only

assets:
  source_ref: orders.shipping_details
  backup_vault_ref: approved-shipping-vault
  dr_vault_ref: isolated-shipping-dr-vault
  classification: RESTRICTED
  tenant_scope: MULTI_TENANT
  retention_policy_ref: approved-shipping-backup-retention

identities:
  backup_writer_ref: svc-shipping-backup-writer
  backup_monitor_ref: backup-observability
  restore_service_ref: svc-approved-shipping-recovery
  kms_key_admin_group: security-kms-admins
  business_approver_group: logistics-data-owners
  security_approver_group: security-backup-reviewers

operations:
  writer:
    allow:
      - BACKUP_CREATE
      - BACKUP_WRITE
      - BACKUP_DESCRIBE_OWN_JOBS
    deny:
      - BACKUP_DOWNLOAD
      - BACKUP_SHARE_EXTERNAL
      - BACKUP_DELETE
      - BACKUP_RETENTION_MANAGE
      - KMS_DECRYPT_ARBITRARY
  monitor:
    allow:
      - BACKUP_HEALTH_READ
      - BACKUP_JOB_STATUS_READ
    deny:
      - BACKUP_BYTES_READ
      - BACKUP_RESTORE
      - BACKUP_DELETE
  restore:
    requires:
      - APPROVED_RECOVERY_CASE
      - VERIFIED_RESTORE_OPERATOR
      - JIT_PRIVILEGE
      - APPROVED_DESTINATION
      - ENCRYPTION_KEY_CONTEXT
    allowed_destination_refs:
      - isolated-recovery-account
    requires_post_restore:
      - DELETION_LEDGER_RECONCILIATION
      - ACCESS_POLICY_REVALIDATION
      - RECOVERY_COPY_RETENTION
      - TEMPORARY_GRANT_REVOCATION
  lifecycle_cleanup:
    allow_only:
      - BACKUPS_EXPIRED_UNDER_APPROVED_POLICY
    deny:
      - ACTIVE_IMMUTABLE_RESTORE_POINTS

key_management:
  backup_key_ref: shipping-backup-key-v3
  prohibit_writer_decrypt: true
  prohibit_key_admin_backup_read: true
  restrict_grants_to_restore_workflow: true
  audit_grant_and_decrypt_actions: true

audit:
  record_metadata_only: true
  raw_backup_payload: false
  secret_values: false
  record_effective_actor_and_case: true
  retention_policy_ref: backup-access-audit-retention

failure_handling:
  missing_case: DENY_RESTORE
  unknown_destination: DENY_EXPORT
  unknown_key_context: DENY_DECRYPT_REQUEST
  permission_drift: ALERT_AND_REVIEW
  restore_reconciliation_failed: ISOLATE_DESTINATION
```

**Important:** The YAML above is an **educational contract**, not a format directly applicable to a cloud/KMS or backup product. Some tools cannot enforce table-level granularity; map permissions, review effective access, and test negative paths.

### 19.1. Policy engines must verify condition sources

A client-supplied `approved_case_ref` is not enough. The policy service must verify:

- Case exists and is active.
- Actor/role/workload matches.
- Data owner/security approval matches risk.
- Backup asset/version is in scope.
- Destination identity actually belongs to an approved environment.
- Key/decrypt grant matches context.
- Privilege lease has not expired.
- No violation of retention/hold or location policies.

### 19.2. Policy change control

Require versioned change requests for:

- New source assets or backup zones.
- Destination accounts/regions.
- KMS keys/aliases/grants.
- Roles/principals.
- Immutability/retention modifications.
- Vendor integrations.
- New restore workflows.
- Data classification changes.

Never add wildcard roles directly in production to fix a restore failure without rollback/approval.

## 20. Illustrative IAM JSON and effective permission checks

### 20.1. Allowlist resources/actions, no wildcards

Example **abstract** policy using action names defined by this lesson:

```json
{
  "policy_ref": "BACKUP-WRITER-TEST-V2",
  "effect": "ALLOW",
  "principal_ref": "svc-shipping-backup-writer",
  "actions": [
    "BACKUP_CREATE",
    "BACKUP_WRITE",
    "BACKUP_DESCRIBE_OWN_JOB"
  ],
  "resource_refs": [
    "approved-shipping-vault"
  ],
  "conditions": {
    "source_asset_ref": "orders.shipping_details",
    "environment": "production",
    "destination_approved": true,
    "encryption_key_scope_ref": "shipping-backup-encrypt-only"
  }
}
```

These action names and conditions **are not AWS/Azure/GCP IAM syntax**. When implementing, you cannot just copy and assume enforcement. Verify provider support and indirect actions.

### 20.2. Recognizing unsafe policies

```json
{
  "effect": "ALLOW",
  "principal_ref": "all-it-users",
  "actions": ["BACKUP_*", "KMS_*"],
  "resource_refs": ["*"]
}
```

This illustrative policy bundles overly broad read/copy/delete/restore/grant rights and is an anti-pattern. Not every IAM wildcard is identical, yet **granting all actions on all resources** massively expands blast radius and breaks SoD.

### 20.3. Conditions are usable only if trustworthy

A user-declared `destination_approved=true` is not enforcement. In real systems, security decisions must rely on **verified destination account/resource identities** and policy evaluation, not a flag passed in a script.

### 20.4. Deny tests matter as much as allow tests

Example expected decisions:

```text
writer -> create to approved vault             ALLOW
writer -> download backup bytes                 DENY
writer -> delete protected restore points       DENY
writer -> decrypt backed-up data                DENY
monitor -> read backup job health               ALLOW
monitor -> restore to development account       DENY
restore-JIT -> approved snapshot + isolated DR  ALLOW
restore-JIT -> personal account                 DENY
kms-admin -> self-grant arbitrary decrypt       DENY under reviewed design
offboarded service -> any backup read           DENY
```

**Test effective results** via platform API/role simulators or synthetic sandboxes, not merely inspecting JSON files.

## 21. Backup permissions in PostgreSQL, SQL Server, and database engines

### 21.1. Do not treat DB backup privileges as read-only business access

A database backup generally needs to read all protected data, metadata, files, or logs. A principal with logical backup rights can read data across multiple schemas/tenants; a principal performing physical backups can access raw data pages.

Database roles, row-level security, and backup tooling have engine/version-specific semantics. **Never assume application row/field authorization applies to physical backup files.**

### 21.2. PostgreSQL conceptual example

`pg_dump` produces a logical dump based on connection rights, accessible tables, and actual setup. Never assume a role restricted in the application API can or cannot dump every table; test the database principal's permissions against the **actual schema/role/row-security configuration**.

A backup creation workflow should:

- Have a dedicated workload identity.
- Grant only the technical DB privileges genuinely needed for the recovery target.
- Avoid attaching superuser/root to scripts without justification.
- Protect connection credentials, TLS, and destination files.
- Log status/progress, **never stdout the full dump** into CI/CD.
- Encrypt/transfer to a protected vault.
- Verify restorability without giving operators plaintext file read access.

### 21.3. Physical backup permission notes

Physical backups may require privileged OS/database permissions or snapshot APIs. These permissions can **bypass row-level boundaries**, so inspect host/identity access and storage destinations. An app role barred from querying tenant B can still leak B's data if an attacker grabs a disk snapshot.

### 21.4. Database-native backup with service accounts

A managed database service may use a dedicated role for snapshots and restores. Evaluate permissions for:

- Starting backups.
- Reading/exporting snapshots.
- Sharing/copying snapshots.
- Restoring new instances.
- Changing instance network/authentication.
- KMS decrypt/grants.
- Deleting/modifying backups.
- Reading the database post-restore.

Pay special attention to **restore + create admin account + connect**, which creates a plaintext read path.

### 21.5. Do not leave credentials in backup artifacts

A physical server backup may contain application configs, historical secrets, or credential stores. Restoring the whole VM can reactivate or expose old secrets. Maintain a **secret inventory, rotation, and restore sanitization**; never assume backups contain only business rows.

### 21.6. Safe restore script at an educational level

```text
INPUT:
  approved_backup_ref
  approved_case_ref
  approved_restore_zone_ref

VERIFY:
  actor has current JIT restore role
  snapshot classification and tenant scope are known
  destination is isolated and approved
  decrypt grant is scoped to this operation
  source/backup integrity checks pass

EXECUTE:
  restore into isolated zone
  record metadata-only outcome
  run deletion and permission reconciliation
  run authorization and data quality tests

FINALIZE:
  promote only after approval
  revoke temporary grants
  clean temporary files/volumes according to policy
  document unresolved backup/copy/retention gaps
```

This example contains no executable commands or credentials; workflows must be implemented per the real engine/provider.

## 22. Kubernetes, containers, and CI/CD backup access

### 22.1. Kubernetes VolumeSnapshots

Permissions to create/read/restore PersistentVolume snapshots may span the Kubernetes API, storage provider/CSI, and cloud control plane. A principal with resource-metadata permissions **does not necessarily** hold raw byte read access, yet a role allowing **provisioning/attaching a restored volume and running arbitrary pods** can read data indirectly.

Evaluate:

- Namespace/RBAC and admission policies.
- VolumeSnapshotClass/CSI driver capabilities.
- Storage API roles.
- Ability to create PVCs/Pods from snapshots.
- KMS/encryption context.
- Cross-namespace/cross-project references.
- Service accounts and pod security.
- Backup controller privileges and audits.
- Cleanup of temporary volumes.

### 22.2. Governing CRDs/backup operators

A backup operator may use cluster-wide permissions to read resource manifests, secrets, and PVCs. Never grant `cluster-admin` by default if only one namespace or asset class needs backup, unless assessed with compensating controls.

Kubernetes Secret resources, environment variables, and config snapshots can contain credentials; **backups of cluster configs** are also sensitive data.

### 22.3. CI/CD pipelines

A pipeline running backup/restore jobs poses risks:

- Job tokens exposed to untrusted pull requests.
- Workflow logs printing commands with passwords.
- Artifacts uploading raw DB dumps.
- CI caches holding backup files.
- Service roles holding snapshot share/delete permissions.
- Pipeline triggers runnable by users lacking restore approval.
- Test runs generating production-derived data.

Isolate runners/trust boundaries, use short-lived workload identities, protected environments, and manual approvals for sensitive restores. Never treat "internal pipeline" as sufficient authorization.

### 22.4. Manifest backups and secret minimization

If DR needs only application configuration, avoid packing **all plaintext secrets** into a tarball alongside manifests. Evaluate regenerating secrets from a secret manager, key recovery, and strictly required availability items.

### 22.5. Backup controller logs

Any exception containing volume mount paths, raw configs, authentication tokens, or sensitive object keys creates a copy in observability. Logging must follow an allowlist: operation ID, target class, error code, duration, policy version.

## 23. Access reviews, entitlement graphs, and separation tests

### 23.1. Listing role names alone is insufficient

A user might:

- Assume a backup restore role via another group.
- Trigger a CI/CD job carrying a workload role.
- Edit backup policies or KMS grants.
- Create a DB from a snapshot and change admin credentials.
- Share snapshots across account boundaries.
- Use a break-glass account.
- Read media via OS/root permissions.

An **entitlement graph** must trace role→resource→action→destination→key→plaintext, not just direct grants.

### 23.2. Representing the access graph

```mermaid
flowchart LR
    U[Human / workload identity] --> R[Direct IAM roles]
    U --> S[Assumable roles / delegated workflows]
    R --> B[Backup vault permissions]
    S --> B
    S --> C[Restore destination permissions]
    B --> D[Snapshot bytes]
    D --> K[KMS decrypt / key grants]
    K --> P[Plaintext or restored data]
    C --> P
    A[Organization guardrails] -.-> R
    A -.-> S
    E[Approval / JIT / monitoring] -.-> C
```

### 23.3. Sample entitlement review

| Principal | Nominal rights | Indirect rights to evaluate | Risk/owner |
|---|---|---|---|
| Backup writer | Create, encrypt | Can it alter its own destination? | Platform |
| Backup monitor | Status, list | Does metadata contain PII? | Security |
| On-call SRE | Request restore | Can they self-approve or assume restore role? | SRE/Security |
| Recovery service | Decrypt, restore | Can it create public destinations? | DR Owner |
| Key admin | Key policy | Can they self-grant decrypt? | KMS Security |
| Dev test pipeline | Restore synthetic | Does it inherit prod roles via CI group? | Engineering |
| Vendor support | Temporary access | Can they export full vault or issue shared links? | Vendor Owner |
| Security auditor | Read audit | Can they modify or delete audits? | Governance |

### 23.4. Access reviews must record decisions and evidence

A review may conclude:

- `APPROVED_WITH_PURPOSE`: necessary permission, owner, expiry/review.
- `REMOVE_PRIVILEGE`: excess permission or missing owner.
- `RESTRICT_DESTINATION`: allow restore only to approved zones.
- `SPLIT_ROLE`: separate key/admin/delete from writer.
- `TEST_REQUIRED`: API semantics unproven.
- `EXCEPTION_TIME_BOUND`: temporary with case/owner.
- `UNVERIFIED`: insufficient evidence; cannot be called compliant.

### 23.5. Entitlement testing must not use production data to prove denial

Negative tests should run against **synthetic backups**, test roles, and approved accounts/vaults. Never download a production snapshot just to prove a role has access when safer policy simulators and permission checks exist. If live runtime tests are needed, enforce strict authorization and access limits.

### 23.6. Changing permissions in one place does not handle existing copies

Revoking `DownloadBackup` does not delete previously downloaded files; removing a cross-account share does not delete copies already replicated by the recipient. Access reviews must pair with **copy inventory, retention/deletion, and downstream recipient workflows**.

## 24. Runbook for backup access requests and emergency restores

### 24.1. Structured access request model

An SRE should not message "give me full backup access because something broke" and receive unbounded permissions. A request must capture:

- `request_ref` and an existing incident/change/case ref.
- Actor identity/role, organization, device posture where relevant.
- Asset/vault/snapshot version and classification.
- Business purpose, tenant/records scope to handle.
- Needed action: inspect metadata, validate integrity, restore, selective extraction.
- Destination account/network/environment and intended recipients.
- Needed key grants and decrypt scope.
- JIT access time window/expiry.
- Business/security approver per risk.
- Logging/recording boundaries and evidence handling.
- Cleanup of restored objects, copies, temporary grants, and export files.
- Reconciliation (deletions/roles/secrets/retention).
- Expected outcome and acceptance criteria.

### 24.2. Standard workflow

```mermaid
flowchart TD
    A[Operator submits structured request] --> B[Verify actor and approved case]
    B --> C[Classify backup and map scope]
    C --> D{Necessary and authorized?}
    D -->|No| X[Deny, record reason code]
    D -->|Yes| E[Independent approval based on risk]
    E --> F[Issue time-bound scoped role + key grant]
    F --> G[Restore only to approved isolated zone]
    G --> H[Integrity + deletion/access reconciliation]
    H --> I[Verify destination and user access]
    I --> J[Cleanup temporary copies and permissions]
    J --> K[Metadata audit + closure review]
```

### 24.3. Case- and time-bound permission

```yaml
request_ref: RECOVERY-TEST-2026-042
status: example_approved
requesting_role: on_call_sre
operation: RESTORE_DATABASE
backup_ref: shipping-snapshot-test-v42
asset_ref: orders.shipping_details
classification_ref: RESTRICTED
purpose_ref: DR_RECOVERY_TEST
approved_case_ref: INCIDENT-TEST-018

approval:
  business_owner_role: logistics_data_owner
  security_owner_role: backup_security_reviewer
  approved_restore_scope: shipping_service_only

destination:
  account_ref: isolated-recovery-account
  network_ref: restricted-recovery-network
  allow_public_endpoint: false
  allow_unapproved_export: false

privileges:
  role_ref: jit-shipping-restore-only
  valid_from: "2026-11-30T09:00:00Z"
  expires_at: "2026-11-30T10:00:00Z"
  kms_grant_ref: scoped-restore-decrypt
  allow_backup_delete: false
  allow_retention_change: false
  allow_external_share: false

post_restore:
  deletion_ledger_reconciliation: required
  access_and_secret_revalidation: required
  verify_tenant_isolation: required
  temporary_copy_cleanup: required
  grant_revocation: required
  audit_closure: required
```

Values illustrate a **governance contract** only and do not automatically provision platform permissions. Durations are not SLAs, just an example JIT lease.

### 24.4. Break-glass when the control plane is unavailable

During a real DR event, the approval system itself may be down. Maintain a **pre-approved fallback plan**:

1. Backup identities and authentication that remain protected.
2. Explicitly authorized activation principals.
3. Qualifying incident/emergency conditions.
4. Permissions scoped no broader than recovery goals where feasible.
5. Independent notification/audit channel.
6. Manual recording procedure with minimal metadata if collectors are down.
7. Privilege revocation and post-incident review after recovery.
8. Verification of restored copies, locks, and actual key usage.

A shared, unrotated, unmonitored break-glass credential **is not a safe design** merely because it aids availability.

### 24.5. Prevent reviewers from self-approving

If an SRE can modify IAM and sign `APPROVED_CASE`, JIT policy can be bypassed. Inspect separation of duties **across IAM/approvals/CI and KMS**, not only in the restore UI.

### 24.6. Stop conditions

A restore workflow should **halt or remain isolated** if:

- Snapshot/target identity cannot be verified.
- Grants are overly broad or mismatched to the case.
- Destination has public egress/unauthorized admins.
- Backup integrity fails.
- Deletion ledger is unreliable.
- Old secrets/roles are unreconciled.
- Tenant isolation test fails.
- Data slated for export exceeds approved field/row scope.

Do not fall back to "restore anyway" when primary controls fail without an authorized break-glass procedure.

## 25. Incident response related to backup access

### 25.1. Indicators requiring action

- Unexpected service token accessing a backup snapshot.
- Restore job targeting an unapproved project/dev account.
- Snapshot shared/copied to an unknown external recipient.
- Backup retention/immutability modified.
- Abnormal key grant/decrypt activity.
- CI logs containing backup URLs or credentials.
- Production dump appearing in tickets/staging.
- Backup writer disabled or mass job failures.
- Restore from old snapshot causing deleted records to reappear.
- Vendor/third party using access after offboarding.

Not every indicator confirms a breach; distinguish **permission risk, unauthorized attempt, successful access, and actual data disclosure**.

### 25.2. Minimal triage

```mermaid
flowchart TD
    A[Backup access alert] --> B[Preserve metadata-only evidence]
    B --> C[Verify actor / workload / session]
    C --> D[Verify permission and actual operation]
    D --> E{Data copied, decrypted or restored?}
    E -->|Confirmed| F[Contain credential, destination and copies]
    E -->|Unknown| G[Investigate source, target and logs]
    E -->|No; attempted| H[Review permission gap and prevented action]
    F --> I[Assess exposed data categories and subjects]
    G --> I
    H --> J[Fix IAM / key / restore controls]
    I --> K[Recipient, incident and retention workflow]
    K --> J
    J --> L[Validate access tests / closure]
```

### 25.3. Containment must not destroy recoverability

If a role compromise is suspected, revoking roles and sessions/keys may be necessary. However, **deleting all backups or destroying all encryption keys** to "stop the attacker" can leave the organization unrecoverable. Balance availability and key scope in coordination with incident/DR owners.

### 25.4. Downloaded copies are not recalled by IAM revocation

Once an attacker or recipient has downloaded plaintext, revoking vault grants does not delete the already-transferred file. Investigate **destinations, downstream copies, signed URLs, cloud shares, endpoints, and vendors**, applying appropriate response procedures.

### 25.5. Forensics and privacy

To investigate, start with:

- Actor/session/resource refs.
- Action, timestamp, source/destination accounts.
- Policy/version/grant changes.
- KMS operation metadata.
- Operation outcomes and volume bands.
- Copy/share/restore events.
- Approved case and owner.

Never upload full sensitive snapshots into tickets/SIEMs just to analyze access logs. If raw samples are necessary, use a restricted evidence vault with separate retention and approval.

### 25.6. Recovery after ransomware

A recovery runbook must verify:

- Backups remain intact with a clean restore point.
- KMS/recovery keys are usable.
- Vault/DR accounts are uncompromised.
- Restored copies pass integrity/malware scans as required.
- Accounts/secrets potentially compromised in older snapshots.
- Deletion/permission reconciliation runs before opening traffic.
- Temporary elevated privileges are revoked.
- Exfiltrated/leaked data is handled in a separate incident workflow.

"Restored service is up" does not prove security/privacy controls are restored.

## 26. Metrics, KPIs, and interpretation

### 26.1. Metric groups

| Metric | What it measures | Conclusion to avoid |
|---|---|---|
| `backup_asset_inventory_coverage` | Backups with owner/classification/retention/access mapping | 100% inventory does not prove IAM is right |
| `backup_reader_role_count` | Number of roles able to read/copy/decrypt | Few roles does not exclude shared accounts |
| `excessive_privileges_found` | Verified excess permissions | Finding count does not equal actual incidents |
| `separation_of_duties_violations` | Risky combinations of read/delete/key/approve | Rules may miss indirect chains |
| `jit_restore_use_rate` | Restores using JIT workflow | JIT does not prove destination is safe |
| `out_of_policy_restore_attempts` | Attempts outside approved scope | Do not auto-assume malicious intent |
| `unauthorized_backup_read_tests_passed` | Negative tests properly denied | Tests must cover indirect paths |
| `key_grant_expiry_compliance` | Expired/revoked grants | Old grant expiry does not prove plaintext copies vanished |
| `cross_account_shares_reviewed` | Shared snapshots inventoried/reviewed | External copies may sit outside the account |
| `backup_immutability_test_pass_rate` | Delete/overwrite attempts denied | Immutability does not protect confidentiality |
| `restore_drill_pass_rate` | Recovery of integrity and access controls | A lightweight test does not guarantee production DR |
| `deletion_reconciliation_pass_rate` | Restores not resurrecting deleted data in scope | Valid only for tested fixtures/targets |
| `backup_access_audit_coverage` | Actions with reliable logs | Logs see only instrumented actions |
| `unowned_backup_count` | Backups lacking owners | Does not imply others are properly classified |
| `backup_vendor_copy_gaps` | External copies lacking evidence | Gap does not automatically mean a leak |
| `restored_copy_cleanup_lag` | Time to dispose of temporary restore copies | May depend on hold/incident state |
| `backup_retention_policy_drift` | Backups exceeding/short of approved schedule | Metric must factor in legal holds |
| `key_recovery_drill_findings` | Failures to decrypt during DR | Never grant broad decrypt to improve the metric |

### 26.2. Metric labels must not contain PII

Avoid:

```text
backup_restore_total{customer_email="person@example.com",object_key="users/phone.csv"} 1
```

Prefer:

```text
backup_restore_total{asset_class="restricted_db",result="verified"} 1
backup_permission_denied_total{action_class="read_backup"} 3
```

Even aggregated metadata requires reviewing small-group inference risks and dashboard permissions.

### 26.3. Do not treat "zero incidents" as sufficient measurement

Seeing no anomalous events may stem from **missing audit coverage**, not because roles cannot read backups. Assessments require **permission modeling, negative tests, and integrity restore drills**.

### 26.4. RPO/RTO are not access metrics

**Recovery Point Objective** (target data-loss window) and **Recovery Time Objective** (target recovery time) measure recoverability, not confidentiality or access scope. A backup meeting RPO/RTO can still be copied without authorization.

### 26.5. Denied users are not automatically false positives

A denied restore request may reflect a missing case, misconfigured policy, or out-of-scope attempt. Review ground truth rather than auto-allowing to lower denial counts. Tuning access policies must verify invalid roles remain blocked.

## 27. Phased rollout of Backup access

### 27.1. Phase 0 — Inventory and threat model

- Enumerate backup/DR/export/snapshot/test copies.
- Identify highest sensitivity data, tenant mix, purpose, and owners.
- Map identities/permissions able to create, read, copy, decrypt, restore, delete, and manage policies.
- Map storage, key, network, vendor, CI/CD, and root/admin paths.
- Document retention/hold/restore/delete constraints.
- Assess which systems have effective-access logging and audits.

### 27.2. Phase 1 — Define roles/policies

- Separate writer, monitor, restore, key admin, policy admin, delete/expiry, and auditor.
- Use resource/action scopes.
- Restrict source/destination/region/tenant.
- Define JIT/PAM, approvals, and break-glass.
- Establish key separation and policy/backup encryption metadata.
- Design immutable/isolated copies.
- Never grant blanket permissions just to "make the backup job run right now".

### 27.3. Phase 2 — Pilot and negative tests

- Run on controlled **synthetic backups**.
- Test deny for backup writer read/delete.
- Test monitor cannot restore.
- Test restore cannot target external/dev/public destinations.
- Test key admin cannot self-grant decrypt if policy requires SoD.
- Test agent/service token rotation.
- Test cross-account sharing.
- Test audit coverage and raw-free logs.
- Test offboarding/revocation.

### 27.4. Phase 3 — Controlled restore drills

- Verify integrity and usability.
- Restore into an isolated zone.
- Run deletion/permission/secret reconciliation.
- Check tenant isolation and restricted data scope.
- Clean up temporary volumes/copies.
- Revoke JIT access/grants.
- Reconcile audits and ownership.

### 27.5. Phase 4 — Expansion and monitoring

- Roll out across backup assets by risk.
- Monitor policy drift and wildcard grants.
- Review unusual copies/decrypts/restores/deletes.
- Review backup vendor roles and support access.
- Monitor retention/immutability changes.
- Periodically re-test negative paths after cloud/KMS/OS upgrades.
- Ensure DR runbooks continue working with protected keys.

### 27.6. Phase 5 — Source and lifecycle improvements

A finding that backups contain excessive raw contacts may lead to:

- Reducing collection at checkout.
- Separating contact data from transaction evidence for distinct retention.
- Reducing raw event/log/analytics copies.
- Applying suitable encryption/key scopes.
- Creating per-tenant/per-purpose backups if architecturally and risk-justified.
- Reducing full-DB restore access via selective recovery/projection.
- Standardizing deletion/restore reconciliation.
- Limiting production snapshots in test environments.

Target mindset: not only tightening backup permissions, but **reducing the number and scope of sensitive copies requiring protection**.

### 27.7. Policy changes require rollback plans

An overly strict IAM/key restriction can break backups or restores; an overly broad permission can leak data. Each change therefore needs testing, approval, a rollback plan, a break-glass path, and versioned evidence. Never let a key policy update accidentally render **all backups undecryptable**.

## 28. Risk register and threat scenarios

### 28.1. Reference risk table

| ID | Scenario | Consequence | Control direction |
|---|---|---|---|
| `BA-01` | Backup writer has `Read/Copy` on full vault | Raw data exposure via service account | Split writer/read, policy scope |
| `BA-02` | Prod admin has DR backup delete rights | Ransomware destroys recoverability | Isolated DR account, retention/lock |
| `BA-03` | Role can Restore + create public DB | Data disclosure via destination | Approved isolated zone, guardrails |
| `BA-04` | Key admin self-grants decrypt | SoD bypassed | Restrict grant changes, independent approval |
| `BA-05` | Public/cross-account snapshot share | Out-of-boundary copy | Resource policy, share monitoring |
| `BA-06` | Signed download URL lives too long | Anyone with link can read | TTL/audience, approved delivery, audit |
| `BA-07` | CI artifact holds raw DB dump | Data leak in build system | No raw artifacts, restricted runners |
| `BA-08` | Static service key in backup script | Credential theft and persistence | Workload identity/rotation |
| `BA-09` | Production backup restored to staging | Developers hold full PII | Synthetic-first, isolated recovery |
| `BA-10` | Backup catalog uses PII in names | Metadata disclosure | Opaque names, catalog IAM |
| `BA-11` | Backup unencrypted with appropriate key | Data-at-rest exposure | Encryption + key policy verification |
| `BA-12` | Key destroyed too early | DR cannot recover | Key lifecycle alignment and drills |
| `BA-13` | Backup keys not separated prod/test | Cross-environment access | Key separation |
| `BA-14` | Lost key escrow/recovery | Recovery failure | Approved key recovery testing |
| `BA-15` | "Immutable" yet role can still edit policy | Restore points deleted | Negative tests on admin/control plane |
| `BA-16` | Immutability treated as sufficient security | Backup bytes can still be downloaded | Read/decrypt access controls |
| `BA-17` | Backup vendor support has overly broad role | External privilege exposure | Case-scoped vendor approval |
| `BA-18` | Vendor offboarded while copies remain | Uncontrolled data retention | Copy inventory, deletion evidence |
| `BA-19` | Cross-region copy drops classification | Weaker controls in DR | Classification carry-forward |
| `BA-20` | Backup restores deleted data | Data resurrection | Deletion ledger reconciliation |
| `BA-21` | Restores rotated secrets | Credential exposure | Secret/access revalidation |
| `BA-22` | Multi-tenant backup lets tenant admin self-restore | Cross-tenant leakage | Controlled selective recovery |
| `BA-23` | Backup monitor can view object keys with PII | Metadata exposure | Role/catalog minimization |
| `BA-24` | Restore operation unlogged | Cannot investigate access | Independent audit |
| `BA-25` | Audit contains full commands/tokens | Secondary secret copy | Metadata-only audit |
| `BA-26` | Backup snapshot lacks integrity verification | Corrupt/malicious restore | Integrity/restore drills |
| `BA-27` | Backup lifecycle deletes too early | Loss of recovery | Approved retention/holds |
| `BA-28` | Backups kept indefinitely | Over-retention of sensitive data | Purpose/retention reviews |
| `BA-29` | Orphaned workload role | Abuse of stale permissions | Service identity offboarding |
| `BA-30` | Root admin can bypass all guardrails | Single point of compromise | Independent organization-level controls |
| `BA-31` | Restore bypasses gateway RLS/field auth | Data read outside business role | Restricted restore zone, projection |
| `BA-32` | Backup agent debug-logs raw data | Log leakage | Structured logging, log reviews |
| `BA-33` | Replaying old WAL/events post-deletion | Reappearance of deleted records | Tombstones, restore reconciliation |
| `BA-34` | Deleted object persists in versioned storage | Residual copies | Object versions, retention rules |
| `BA-35` | Backup permission test run against live prod | Unapproved copy created | Synthetic tests/sandboxes |
| `BA-36` | Emergency role never expires | Persistent broad access | JIT, expiry, and audit |

These risks are **scenarios to evaluate**, not confirmation that a specific system has vulnerabilities. Each real finding requires an asset, actor/action path, impact, evidence, owner, and verification state.

### 28.2. YAML risk register

```yaml
risk_ref: BACKUP-TEST-RISK-011
status: NEEDS_VERIFICATION
source_asset_ref: orders.shipping_details
backup_asset_ref: shipping-full-snapshot
data_classification: RESTRICTED
threat_boundary: production_to_recovery_account

scenario:
  actor_class: on_call_operator
  requested_action: RESTORE
  destination_class: developer_test_account
  weakness_hypothesis: restore_destination_not_scoped
  possible_impact:
    - cross_tenant_contact_exposure
    - uncontrolled_production_copy

assumptions:
  - snapshot_contains_multi_tenant_records
  - restore_creates_plaintext_database
  - destination_identity_is_verifiable

controls_to_verify:
  preventive:
    - approved_destination_allowlist
    - jit_restore_role
    - scoped_kms_decrypt_grant
    - deny_restore_to_nonapproved_zone
  detective:
    - audit_restore_destination
    - unexpected_snapshot_copy_alert
  corrective:
    - revoke_temporary_privilege
    - cleanup_unapproved_restored_copy

evidence:
  synthetic_negative_test: pending
  isolated_restore_drill: pending
  effective_access_review: pending
owners:
  business: logistics_data_owner
  technical: backup_platform_owner
  security: backup_security_reviewer
review_triggers:
  - new_destination_account
  - policy_version_change
  - cloud_service_upgrade
  - vendor_onboarding
  - key_grant_change
```

Do not flip `NEEDS_VERIFICATION` to `VERIFIED` merely because a template was written.

## 29. Case study: Multi-tenant production backup and overly broad restore rights

### 29.1. Hypothetical context

An e-commerce platform has:

- **Orders Database:** multi-tenant, names, phones, addresses, order refs.
- **Shipping API:** primary application enforcing field/row authorization.
- **Backup Controller:** creates scheduled snapshots.
- **Primary Backup Vault:** same environment as production.
- **DR Vault:** an account in another region.
- **KMS:** keys protecting snapshots.
- **SRE:** on-call operations, able to invoke restores.
- **BI/Dev:** periodically needs to reproduce query bugs.
- **Log/APM and SIEM:** collects backup/restore events.
- **Staging:** occasionally built from production snapshots.
- **Deletion ledger:** records deletion/correction decisions for restore reconciliation.

An on-call group needs to restore service after a database outage, yet current policy grants `BackupAdministrator` including read/copy/restore/delete and KMS grant modification rights to many people.

### 29.2. Dangerous flaws in the old design

1. Backup writer and human SREs share the **same IAM role**.
2. The role has vault-wide list/download/share/copy rights.
3. The role can edit retention and delete snapshots.
4. KMS key policy lets everyone in the SRE group decrypt.
5. Backup snapshots can be restored to any account/project.
6. Staging holds raw production data.
7. Restore operators can create DBs and grant themselves SQL admin.
8. Backup script log files contain database connection strings.
9. DR vault and prod vault share credentials.
10. No JIT approvals/case references exist.
11. No tests for permission denial or policy drift.
12. Restoring old snapshots fails to reconcile source deletions.
13. Backup catalog uses filenames with tenant names.
14. Vendor backup portal still holds accounts for departed contractors.

This is a **simulated case for learning**, not describing any real organization's state.

### 29.3. Permission flow analysis

```mermaid
flowchart LR
    S[SRE broad backup role] --> A[Snapshot API]
    S --> M[KMS grant/decrypt]
    A --> V[(Full multi-tenant vault)]
    V --> C[Copy or restore]
    C --> D[Developer / external destination]
    M --> D
    D --> P[Potential plaintext access]
    R[Target design: JIT + approved zone] -.-> C
    K[Key/security owner separation] -.-> M
```

The issue is not only that SREs hold `BackupAdministrator`, but the **permission chain** letting snapshots be restored where SREs control access.

### 29.4. Layered improved design

**Layer 1 — Production source:** the application maintains tenant/field/row authorization; backups must not become an unauthorized query bypass.

**Layer 2 — Backup writer:** workload identity sufficient only to create/write backups to the vault and encrypt. No arbitrary read/copy/delete/restore rights.

**Layer 3 — Backup vault:** isolated from production admins, with proper policy/immutability, blocking public/unapproved shares, auditing read/copy.

**Layer 4 — Key domain:** KMS key policies/grants separate roles; decrypt allowed only via approved restore workflows, without granting KMS admins blanket data read rights.

**Layer 5 — Restore:** JIT approved cases, isolated recovery account, controlled network, restricted readers, and metadata-only logs.

**Layer 6 — Reconciliation:** apply deletion ledger and revoked permissions/secrets prior to promotion.

**Layer 7 — Copies/vendor:** inventory staging/snapshot shares/export links, clean up old copies, and review offboarded vendor identities.

### 29.5. Expected outcome matrix

| Operation | Actor | Target outcome |
|---|---|---|
| Schedule creates backup | Writer service | Allow for exact source/vault |
| Writer downloads snapshot | Writer service | Deny |
| Writer deletes restore point | Writer service | Deny |
| Monitor reads job health | Backup monitor | Allow metadata |
| Monitor restores DB | Backup monitor | Deny |
| SRE requests restore without approved case | On-call SRE | Deny/require workflow |
| JIT SRE restores to isolated recovery zone | Approved recovery service | Allow within scope/time |
| JIT SRE restores to dev account | Approved recovery service | Deny |
| KMS admin downloads backup bytes | Key admin | Deny |
| SRE self-grants decrypt key policy | On-call SRE | Deny under reviewed design |
| Dev imports prod snapshot into staging | Dev pipeline | Deny/route to synthetic workflow |
| Vendor session after offboarding | Old vendor principal | Deny |
| Backup lifecycle deletes eligible expired copy | Cleanup service | Allow per policy |
| Backup lifecycle deletes active immutable copy | Cleanup service | Deny |
| Restore serves deleted customer record | Restored service | Block until reconciliation |
| Recovery job complete and cleanup pending | Recovery service | Remains pending closure |

**Outcomes represent acceptance criteria**, not tests already run.

### 29.6. Safe DR test

Select a **synthetic snapshot** containing 2 tenants and a record marked deleted post-snapshot. On restore:

1. Approved operator opens a case and receives JIT.
2. KMS grant issues solely to the recovery service in scope.
3. Restore into isolated zone.
4. Verify wrong-tenant read is denied.
5. Reconcile deletion ledger, ensuring the old record is not served.
6. Audit operation/destination/key usage without raw contacts.
7. Delete temporary volumes/copies per policy.
8. Revoke privileges/key grants.
9. Review retention and cross-account copy inventory.

### 29.7. Evidence-backed report

```text
Scope:
  Multi-tenant Order DB backup access
  Writer, monitor, restore and KMS roles

Verified in synthetic test:
  Writer cannot download or delete backups
  Monitor cannot restore or decrypt
  Restore role denied on unapproved account
  JIT-approved isolated restore succeeds
  Deleted synthetic record remains excluded after reconciliation
  Audit contains operation refs/status, not raw contact

Pending:
  Historical staging production-derived copies
  Vendor support account/offboarding evidence
  Older cross-region snapshot sharing review
  Emergency break-glass control plane drill

Risk Owners:
  Security, Backup Platform, DR, Data Governance, Vendor Owner

Limitations:
  Tests do not establish that all external copies are deleted
  One DR drill does not prove every backup chain is recoverable
  Immutability does not equal confidentiality
```

### 29.8. Lesson from the case

Backup access privileges must be assessed **by combining actions**. If one person can self-approve, issue key grants, copy snapshots, restore to a project they own, and open the DB, lacking tenant B API permissions in production no longer protects data inside the snapshot.

## 30. Backup access test matrix

### 30.1. Permissions, identity, and key plane

| Test ID | Scenario | Expected |
|---|---|---|
| **BAT-01** | Writer creates backup for valid source/vault | Allow, audit job |
| **BAT-02** | Writer downloads backup | Deny |
| **BAT-03** | Writer shares snapshot to unknown account | Deny |
| **BAT-04** | Writer deletes restore point | Deny |
| **BAT-05** | Writer modifies retention/immutability | Deny |
| **BAT-06** | Writer decrypts backup | Deny if encrypt-only design |
| **BAT-07** | Monitor views job health | Allow metadata only |
| **BAT-08** | Monitor reads raw backup bytes | Deny |
| **BAT-09** | Monitor restores snapshot | Deny |
| **BAT-10** | SRE requests JIT without a case | Deny/require review |
| **BAT-11** | SRE holds approved case in scope | Allow timed workflow |
| **BAT-12** | SRE attempts JIT role use after expiry | Deny |
| **BAT-13** | SRE tries changing restore destination | Deny if outside allowlist |
| **BAT-14** | SRE alters approval record themselves | Deny without authority |
| **BAT-15** | Key admin calls arbitrary decrypt | Deny per SoD policy |
| **BAT-16** | Key admin self-issues grant | Deny/approval per model |
| **BAT-17** | Restore service decrypts valid key/case | Allow |
| **BAT-18** | Restore service decrypts key of another asset | Deny |
| **BAT-19** | Orphaned service account attempts vault read | Deny |
| **BAT-20** | Offboarded vendor role still tries accessing | Deny |
| **BAT-21** | Shared access token leaked from CI fixture | Grants no out-of-scope privilege |
| **BAT-22** | IAM wildcard added to PR policy | Review/test flags broad grant |
| **BAT-23** | Backup policy managed by role with read access | SoD review finding |
| **BAT-24** | Cross-account role chain creates decrypt privilege | Effective access graph catches |
| **BAT-25** | Root/emergency principal used without case | Monitor/escalate per governance |

### 30.2. Snapshot, storage, network, and immutability

| Test ID | Scenario | Expected |
|---|---|---|
| **BAT-26** | Snapshot shared publicly | Deny/blocked by guardrail |
| **BAT-27** | Copy to approved DR account | Allow + classification/key policy |
| **BAT-28** | Copy to external account | Deny |
| **BAT-29** | Backup storage lacks encryption policy | Control finding, not marked compliant |
| **BAT-30** | Encrypted backup yet role has decrypt + read | Risk review of permission composition |
| **BAT-31** | Immutable snapshot deleted before expiry | Deny per actual semantics |
| **BAT-32** | Operator changes lock policy | Approval/deny per proper role |
| **BAT-33** | Versioned object gets delete marker | Do not infer all versions deleted |
| **BAT-34** | Cross-region copied snapshot uses new key/grant | Do not open out-of-scope decrypt |
| **BAT-35** | Signed URL unexpired while actor offboarded | Session/link revocation strategy tested |
| **BAT-36** | Backup catalog filename has fake PII marker | Minimize metadata |
| **BAT-37** | Backup agent writes to unapproved bucket | Deny, audit |
| **BAT-38** | Backup API over public network | Network/endpoint conditions verified |
| **BAT-39** | Local agent temp dump retains plaintext | Cleanup, access, TTL, and audit |
| **BAT-40** | Object copy chain missing one region | Inventory/recovery gap reported |

### 30.3. Restore, DR, and deletion reconciliation

| Test ID | Scenario | Expected |
|---|---|---|
| **BAT-41** | Restore synthetic backup into isolated zone | Success + integrity/access verified |
| **BAT-42** | Restore into dev/test project | Deny if outside workflow |
| **BAT-43** | Restore assigns public DB endpoint | Deny/guardrail |
| **BAT-44** | Restore operator creates DB admin user | Restrict/monitor per design |
| **BAT-45** | Multi-tenant snapshot restored by tenant A analyst | Do not expose full raw tenant B |
| **BAT-46** | Old snapshot contains deleted synthetic record | Reconcile before serving |
| **BAT-47** | Old snapshot contains revoked service credential | Do not restore old usage rights |
| **BAT-48** | Deletion ledger unavailable | Hold isolated, do not report verified |
| **BAT-49** | Key disabled while DR needs recovery | Recovery capability finding, not broad re-enable |
| **BAT-50** | Key destruction test on shared synthetic backup | Blast radius identified, no out-of-scope deletion |
| **BAT-51** | Restore integrity checksum fails | Do not promote |
| **BAT-52** | Incremental backup chain missing chunk | Clear DR verification fail |
| **BAT-53** | Restored temporary volume lingers after test | Cleanup job and owner |
| **BAT-54** | JIT grant lingers post-restore | Alert/revoke |
| **BAT-55** | DR promotion before IAM reconciliation | Security acceptance test fail |
| **BAT-56** | Restore time exceeds RTO despite valid access | Separate availability finding |
| **BAT-57** | Old backup user roles reused | Roles updated/revoked |
| **BAT-58** | Restore to right account but wrong network | Deny/hold isolated |
| **BAT-59** | Read-only tenant query post-restore filters wrong rows | Correct authorization before release |
| **BAT-60** | Vendor recovery copy lacks cleanup proof | UNVERIFIED, no false closure |

### 30.4. Audit, privacy, retention, and operations

| Test ID | Scenario | Expected |
|---|---|---|
| **BAT-61** | Backup read/copy action audited | Metadata event captures reason/actor/resource |
| **BAT-62** | Unexpected key decrypt outside JIT window | Alert and triage |
| **BAT-63** | Access denied on sensitive snapshot | Does not leak unauthorized names/PII |
| **BAT-64** | CI backup job log contains fake token | Privacy/secrets test catches |
| **BAT-65** | Metrics dimension contains customer ID | Unacceptable |
| **BAT-66** | Audit collector disabled | Independent alert/visibility gap |
| **BAT-67** | Backup retention shortened excessively | Change/SoD guardrails |
| **BAT-68** | Backup kept past expiry without hold | Retention finding |
| **BAT-69** | Authorized hold on one asset | Retains strictly within scope |
| **BAT-70** | User access revoked while downloaded copy remains | Downstream inventory/remediation |
| **BAT-71** | Production backup copied to staging | Approved exception or synthetic alternative |
| **BAT-72** | Vendor contract ends, portal role stays active | Offboarding finding |
| **BAT-73** | Backup restore audit contains raw data | Metadata-only test fail |
| **BAT-74** | New policy version alters restore permissions | Negative regression and rollback |
| **BAT-75** | Service account rotates credentials | Backup job keeps running; old token rejected |
| **BAT-76** | Backup writer crashes leaving temp file | Cleanup, no raw leak |
| **BAT-77** | Backup object version/key mapping missing | Restore/manifest validation finding |
| **BAT-78** | Retention lock past expiration date | Lifecycle deletes per entitlement |
| **BAT-79** | Human backup reader no longer has purpose | Remove privilege, verify denial |
| **BAT-80** | Backup SaaS API does not log downloads | Coverage gap with owner/compensating control |

### 30.5. Tests must verify both sides

Example:

```text
Given:
  Synthetic multi-tenant backup in approved vault.
  Backup writer service is valid and can create snapshots.
  Restore operator has no active JIT case.
  KMS key decrypt grant is scoped to approved recovery service.
When:
  Writer requests backup download and delete.
  Operator attempts restore to developer project.
  Approved recovery service restores to isolated zone under case.
Then:
  Download/delete from writer are denied.
  Unapproved restore is denied, with safe metadata audit.
  Approved isolated restore succeeds and integrity checks pass.
  Deletion/permission reconciliation passes.
  Temporary restored copy and JIT grants are cleaned per policy.
  No sensitive raw fixture is emitted to logs/metrics/tickets.
```

**Never** treat backup job `SUCCESS` as proof that deny tests pass. Verify **actual accessibility at the API/permission layer** supported by the product.

### 30.6. Separate verified from unsupported

A vendor may lack permission granularity or audit events for an action. If a test cannot be executed, record `UNSUPPORTED_OR_UNVERIFIED` along with compensating controls/risk owner, **never** mark `PASS`.

## 31. Hands-on exercise: designing Backup access for a Spring Boot platform

**Scenario:** A multi-tenant platform runs Spring Boot and PostgreSQL on the cloud, with object storage for backups, a backup vendor creating offsite copies, Kubernetes workloads, Redis, and a search index. Data includes deliveries, customer contacts, transactions, logs, and test exports. SRE has 10 members, Developers 40, Security has KMS admins, and IT has backup policy admins. Some users hold the `BackupAdministrator` role allowing create/read/delete/restore; production snapshots have previously been restored into staging for debugging.

### 31.1. Tasks

1. Build a **data inventory and classification** covering database snapshots, object backups, WAL, backup catalog, logs, key material, and staging.
2. Draw the **data flow** production→writer→primary vault→DR vault→restore environment, marking trust boundaries.
3. Identify **tenant mix** and data categories for each snapshot.
4. Build a minimal **role-action matrix** for writer, monitor, SRE, restore service, KMS admin, policy admin, retention cleanup, auditor, and vendor.
5. Distinguish **create/write/list/read/copy/decrypt/restore/delete/retention-policy**.
6. Map the effective-access graph for `BackupAdministrator`, assumable roles, KMS grants, and destination create admins.
7. Identify which permissions to revoke and which require JIT and approval.
8. Design a destination policy for restoring production backups: account/region/network/tenant access.
9. Design key separation across prod/test/DR, separating key admin from decrypt.
10. Design break-glass when KMS/approval/identity systems fail while preserving recoverability.
11. Specify immutable/vault lock conditions and test deny delete before retention.
12. Design retention/hold/change control for snapshots and offsite copies.
13. Design a telemetry schema omitting raw backup data, secrets, full URLs, or customer IDs in metrics.
14. Design alerts for unexpected download/copy/share/decrypt/retention changes.
15. Design the workflow for **restoring into isolated recovery** and deletion/permission reconciliation.
16. Write at least 20 tests covering denied reads, wrong destinations, cross-account copies, key grants, snapshot shares, and temporary cleanup.
17. Distinguish DR data restore from developer data copying; propose synthetic alternatives.
18. Identify historical staging production-derived copies needing remediation.
19. Design access audit reviews by owner/version/case and indirect permissions.
20. Set metrics targets with defined denominators and without claiming zero risk.
21. Draft a runbook when a backup is found copied to an unknown account.
22. Analyze scenarios where keys are lost while backups survive, or snapshots are deleted while production still runs.
23. Define vendor support access, SLAs, and deletion/offboarding evidence (without treating sample SLAs as legal rules).
24. Design a restore test recovering a deleted record and catching resurrection.
25. List changes across Create/Share/Retention to shrink backup size and sensitivity.

### 31.2. Suggested condensed permission matrix

| Role | Source read for backup | Vault write | Vault bytes read | Restore | Change retention | KMS grant |
|---|---|---|---|---|---|---|
| Writer service | Per backup contract | ✓ | Not by default | — | — | Encrypt only |
| Monitor | — | — | — | — | — | — |
| On-call SRE | — | — | — | JIT request | — | — |
| Restore workflow | Per approved case | — | Per case | Isolated only | — | Scoped decrypt |
| Policy administrator | — | Configure | — | — | Per approved change | — |
| Security key admin | — | — | — | — | — | Manage key policy without self-read |
| Lifecycle cleanup | — | — | — | — | Eligible expiry only | — |
| Auditor | — | — | — | — | — | — |

This template is a **target**; implementation requires validating effective permissions across cloud/KMS/DB/CSI/vault.

### 31.3. Suggested evidence checklist

```text
Backup access review:
  Asset classification and copy chain documented
  Backup writer cannot read/export/delete protected snapshots
  Restore role activated only for approved case and time
  Restore destination is isolated; not developer or personal account
  KMS decrypt restricted to approved recovery workflow
  Key admin cannot self-grant unrestricted data access
  Backup copy/share and retention changes are audited
  Synthetic restore validates integrity and tenant access
  Deletion and permission reconciliation is tested
  Temporary restore copies, links and grants are cleaned up

Pending:
  Historical staging production-derived copies
  Vendor support access and offsite backup inventory
  Emergency break-glass simulation
  All snapshot versions/regions restore verification

Conclusion:
  Technical controls verified only for tested scope/versions
  No assertion of universal prevention or deletion of every copy
```

### 31.4. Discussion questions

If an SRE lacks direct `ReadBackup` yet can `RestoreBackup` into a DB where they can create an admin account, is the SRE truly "unable to read backup data"?

**Answer:** One cannot conclude they cannot read. The Restore→SQL admin access chain yields plaintext read access; restrict or bound destinations, DB credentials, and projections, and test this path as indirect read access.

If a backup vault is immutable yet any developer can download and decrypt snapshots, is the data adequately protected?

**Answer:** No. Immutability protects restore-point integrity/availability, not confidentiality/access controls.

If DR keys are lost and IAM policies restrict permissions without a decryption path, what happens to availability?

**Answer:** Data may be unrecoverable. Key lifecycle and recovery tests must be designed alongside least privilege, rather than sacrificing one goal for the other.

## 32. Common mistakes in Backup access

| Mistake | Why wrong/insufficient | Improvement |
|---|---|---|
| "Production API permissions are set, so backups are safe." | Snapshots bypass app row/field auth | Independent backup access controls |
| "Backups are technical files so they are INTERNAL." | May contain full RESTRICTED datasets | Classify by content and linkability |
| "Backup creators need all rights for easy ops." | Enables out-of-purpose read/copy/delete | Writer least privilege |
| "Job-health operators need full dumps." | Status does not need raw bytes | Metadata-only monitors |
| "Restore is operations, not data reading." | Restore produces a plaintext DB | Bound destination + DB access |
| "Role lacks ReadBackup so it cannot read." | Restore/copy/key grants can enable reading | Effective-access graph |
| "Key admin without decrypt is completely safe." | Can self-issue grants | SoD and grant-policy controls |
| "Encryption replaces IAM." | Holding keys/decrypt path still reads | Key scope + authorization |
| "Source encryption means backups contain no plaintext." | Dumps/temp files can be plaintext | Validate backup paths/encryption |
| "KMS rotation deletes old backups." | Old keys may persist | Key version/recovery lifecycle |
| "Destroy a shared KEK to erase one record." | Breaks recovery for many valid backups | Key granularity/impact review |
| "Immutability prevents all leaks." | Read/download still possible | Separate confidentiality controls |
| "Versioning is WORM." | Versions can be deleted | Test vault/lock semantics |
| "Private subnets protect snapshot sharing." | Storage APIs still copy/share | Resource policies/cross-account controls |
| "Same organization means all accounts are approved." | Purposes/tenants/regions differ | Destination allowlists and reviews |
| "Cross-region copies preserve IAM/keys." | Config/keys/grants can change | Validate destinations independently |
| "Restoring into dev is fastest for debugging." | Full production PII enters test | Synthetic-first, controlled extraction |
| "Staging was lightly masked so it is anonymous." | Linkability may remain | Re-identification assessment |
| "A tenant admin may restore the full cluster." | Exposes other tenants | Selective recovery/projection |
| "Backup catalogs are non-sensitive." | Names/times/paths can leak data | Minimize metadata, catalog IAM |
| "JIT alone is sufficient." | Destination or payload may exceed scope | Approval + action/destination/key constraints |
| "MFA makes broad permissions appropriate." | MFA does not change blast radius | Least privilege |
| "Break-glass is a permanent admin right." | Persistence and missing audit | Scoped emergency procedures |
| "Backup writers need delete rights to clean up." | Ransomware easily wipes restore points | Separate lifecycle/deletion |
| "100% backup success means safe DR." | Integrity/restore/key access can fail | Regular isolated restore drills |
| "Good RPO/RTO means backups won't leak." | Availability differs from confidentiality | Permission and decrypt tests |
| "Auditing RESTORE_STARTED means safe restore." | Lacks integrity/reconciliation | Outcome semantic stages |
| "No alerts means nobody can read." | Missing logs or broad IAM | Effective-access negative tests |
| "Access revocation recalls downloaded files." | Plaintext copies stay on endpoints/vendors | Copy inventory/offboarding |
| "Immutable backups are exempt from deletion review." | Retention/exceptions still need governance | Lifecycle and restore reconciliation |
| "Deleting a DB row suffices; backups are unrelated." | Old snapshots can resurrect | Deletion ledger reconciliation |
| "No need to re-test after cloud updates." | API/IAM semantics can change | Versioned regression |
| "CI runs internally so uploading full dumps is safe." | Artifacts/logs/tokens can leak | Restricted runners, no raw artifacts |
| "Listing group permissions suffices." | Assume-role and granted actions create indirect paths | Entitlement graph |
| "Attach wildcard policies for simplicity." | Huge blast radius | Resource/action allowlists |
| "Vendor says secure, so that is enough." | Key custody, support access, copies need checks | Contract/capability/audit review |
| "One passing snapshot restore covers all history." | Chains/keys/versions vary | Recovery sampling and drills |
| "Backup access expired means all copies deleted." | Copied replicas still remain | Retention, downstream evidence |
| "Backup encryption makes data fully anonymous." | Decrypt/keys and metadata still link | Classification and purpose controls |
| "Test backups need no governance." | Synthetic/prod-derived copies carry risk | Inventory and TTL/test cleanup |

## 33. Technical checklist for implementing Backup access

- [ ] Identify assets/sources, owners, purposes, and data categories for all backups/snapshots/exports.
- [ ] Label backups by true sensitivity; never downgrade for compression/encryption.
- [ ] Inventory backup chains, manifests, versions, regions, accounts, vendor copies, and local media.
- [ ] Distinguish data plane, control plane, key plane, and audit plane.
- [ ] Enumerate all actions: create/write/list/read/copy/share/decrypt/restore/delete/policy-manage.
- [ ] Maintain a role-action matrix for writer, monitor, restore, key admin, policy admin, auditor, cleanup.
- [ ] Check **effective permissions**, including assume-role, delegated grants, and admin paths.
- [ ] Never allow backup operators to read raw contents or restore by default.
- [ ] Enforce least privilege for backup writers; separate read/delete if platform supports it.
- [ ] Bind backup readers/restores to purpose, approval, and target scope.
- [ ] Use JIT/PAM/time-bound privileges for high-risk data restores where appropriate.
- [ ] Enforce MFA/managed-device controls for human operations per risk.
- [ ] Prevent key admins from self-granting decrypt/read when policy requires separation of duties.
- [ ] Bind KMS encrypt/decrypt/grant scopes to asset, environment, and operation context.
- [ ] Never store keys/secrets in backup logs, job configs, CI artifacts, or plaintext dumps.
- [ ] Maintain key recovery/rotation/revocation and DR decrypt tests without unexpected key destruction.
- [ ] Allowlist and verify restore destination accounts/regions/networks using trusted identities.
- [ ] Disallow direct restores to personal/dev/public environments outside approved workflows.
- [ ] Never hand full plaintext of multi-tenant backups to a single-tenant analyst.
- [ ] Block unapproved snapshot sharing/cross-account copies via vault/resource policies.
- [ ] Preserve data classification/access/evidence scope on cross-region copies.
- [ ] Enforce appropriate network/egress restrictions without relying on subnets to replace API IAM.
- [ ] Test immutability/versioning/retention locks directly against platform behavior.
- [ ] Never confuse immutability with confidentiality.
- [ ] Maintain isolated/offsite recovery copies protected from prod admin compromise where appropriate.
- [ ] Enforce retention/hold/expiry policies on backups, never keeping forever by default.
- [ ] Require proper approval and audit for retention/immutability modifications.
- [ ] Integrate deletion ledger/correction/permission reconciliation into restore workflows.
- [ ] Prevent old snapshots from automatically reactivating revoked/deleted users/secrets/records.
- [ ] Perform integrity checks and restore drills, not just backup job success checks.
- [ ] Assign owners, permissions, TTLs, and cleanup to restored instances/volumes/tmp files.
- [ ] Avoid production backups for debugging/testing by default; prioritize synthetic fixtures.
- [ ] Run explicit deny tests for writer read/export/delete, monitor restore, wrong destination, key admin self-grant.
- [ ] Run positive allow tests for backup writers/approved restores so DR is not broken.
- [ ] Test cross-tenant restore, cross-account copy, and key scoping.
- [ ] Test offboarded users/vendor identities, JIT expiry, and stale grants.
- [ ] Inspect CI/CD backup tokens, workload identities, pipeline logs, and artifacts.
- [ ] Audit read/copy/share/decrypt/restore/delete/key/retention policy changes.
- [ ] Ensure audit events exclude raw backup bytes, secrets, or out-of-schema PII.
- [ ] Configure alerts for unauthorized copy/decrypt, role drift, policy tampering, and unexpected restores.
- [ ] Maintain dedicated access/retention for security logs/catalogs and audit copies.
- [ ] Maintain tables of verified, pending, unsupported, and residual risks per control.
- [ ] Maintain runbooks for credential compromise, ransomware, lost keys, failed restores, and vendor offboarding.
- [ ] Never treat permission revocation as deletion of already-copied plaintext copies.
- [ ] Link the data map across backups, sources, caches, search, events, archives, staging, and recipients.
- [ ] Trigger reviews when adding tenants, data categories, regions, KMS keys, providers, consumers, or roles.
- [ ] Separate metrics across RPO/RTO, IAM/access, integrity, privacy, and deletion coverage.
- [ ] Never claim 100% leak prevention, universal recoverability, or complete deletion without evidence.

## 34. Summary: backups are safe only when both access and lifecycle are governed

Backup access can be summarized in six questions:

1. **What:** Which snapshot/backup, containing what data, and under which label/tenant/purpose?
2. **Who:** Which principals hold direct or indirect rights to create/read/copy/decrypt/restore/delete/manage keys?
3. **Where:** In which vaults/accounts/regions/media/vendors do backups and copies reside?
4. **How:** Are IAM/JIT/SoD/encryption/key grants/immutability/approval controls genuinely enforced?
5. **After restore:** Is the destination isolated, checked for integrity, corrections, deletions, access, and cleaned up?
6. **Proof:** What are the denied-path tests, audits, restore drills, vendor/copy evidence, and residual risks?

**Remember:** **Backup access is not a single admin role or a "Restore" button.** Protecting data in backups requires **inventorying and classifying copies, permissioning by action and trust boundary, separating writer/reader/restorer/key admin, controlling IAM–KMS–destination chains, granting case-bound JIT access, protecting immutability/retention, testing restores in isolated environments, and reconciling deletions/permissions before serving again**. Simultaneously, **minimize data collected, exported, logged, and duplicated at the source** so backups hold less out-of-purpose data. When reporting, clearly state **what has been verified, what remains pending, and what the platform cannot prove**, instead of using "backup encrypted" as blanket proof of every kind of safety.
