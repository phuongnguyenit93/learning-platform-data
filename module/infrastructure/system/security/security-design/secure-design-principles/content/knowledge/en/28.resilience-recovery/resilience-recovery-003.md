# Access-Controlled Backups: Protecting Recovery Copies Against Abuse and Sabotage

A customer records platform enforces strict RBAC, encrypts data in the database, and isolates access per tenant. Yet its backup job runs under an account holding `read/write/delete` across **both production data and every backup**, and the support team can download backup files via non-expiring URLs. When a workload is compromised, an attacker does not need to bypass API authorization: they simply steal the backup, or wipe all backups and destroy primary data. **An application can be secure along its normal access path yet fail along its recovery path.**

**Access-controlled backups** mean designing and operating recovery data copies so that **only authorized identities can create, read, list, modify policies for, delete, decrypt, verify, and restore** each dataset under defined conditions. It protects simultaneously **confidentiality** (preventing sensitive data leakage), **integrity** (preventing modification, deletion, or tampering), and **availability** (ensuring recoverability when needed). "Nightly backup succeeded" does not prove the system is recoverable, and "backup is encrypted" does not prove access permissions are designed properly.

The lesson **"Access-Controlled Backups"** belongs to the **Resilience and Recovery** chapter of the **Secure Design Principles** module (`SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`). The focus is applying **least privilege, secure defaults, defense in depth, fail secure, trust boundaries, and attack surface reduction** when evaluating backup architecture before deployment: who holds the copies, who can alter their permissions or destroy them, where recovery keys live, and whether the system can recover safely within target deadlines.

**Learning objectives:** recognize backups as sensitive security assets; separate create, read, restore, delete, and policy-management rights; design task-based IAM models, separation of duties, immutability, and key lifecycles; protect backups across accounts, regions, and tenants; analyze ransomware and operational mistakes; verify data, metadata, and restores; and build security invariant tables, test matrices, ADRs, exercises, and review checklists.

## 1. A Backup Is a Security Asset, Not Just a Spare File

A backup can hold **far more data than any API response**: entire customer tables, password hashes, internal documents, accidentally stored secrets, historical tokens, expired API keys, audit logs, production-deleted records, or user-identifying metadata. Even if the application restricts each request to a single record, **anyone authorized to download the backup holds copies of millions of records**.

### The CIA Triad on the Backup Path

| Goal | Requirement for Backups | Example Failure |
| --- | --- | --- |
| **Confidentiality** | Never read/download/decrypt backups without permission matching data, tenant, purpose, and environment | Support account can download all customer backups |
| **Integrity** | Prevent unauthorized edits, swaps, deletions, or retention shortening; maintain provenance proof of recovery points | Ransomware deletes all snapshots or plants malicious data inside recovery points |
| **Availability** | Copies and recovery permissions/keys exist outside critical failure domains and restore within RTO/RPO | Backups exist, yet the KMS key/role locks alongside the lost production account |

A **well-encrypted** backup that an operator can wipe across all versions remains vulnerable to availability destruction. An **immutable** backup in a publicly readable bucket fails confidentiality. A **cross-region** copy synced under the same admin account and same lost key may fail to restore.

### First Architectural Question

> If a production application, CI/CD account, or support staff member is compromised, can the attacker **read plaintext backups, shorten retention, delete copies, disable keys, or trigger restores into a location they control**?

Analysis must examine **effective permissions**, including role chaining, assume-role, key grants, IAM/bucket policy edits, version deletion, lifecycle edits, vault/object-lock edits, and control-plane actions—not merely a label like `backup-reader`.

## 2. Backups Differ from Replication, Snapshots, Archives, and Exports

Various terms for "data copies" are not equivalent in purpose or sabotage resistance:

| Type | Purpose | Risks Requiring Special Attention |
| --- | --- | --- |
| **Operational replica** | Serve reads or fast failover | Accidental deletions or edits **replicate immediately** |
| **Snapshot** | Point-in-time capture of a volume/DB | Often shares delete permissions with production; very short retention |
| **Versioned/PITR backup** | Recover pre-fault state, often including WAL/transaction logs | Must protect full backups, log chains, and recovery metadata together |
| **Archive** | Long-term retention for business/legal obligations | Harder retrieval; retention and read permissions may differ from routine backups |
| **Export/report** | Data movement, analytics, or sharing | Usually lacks full metadata/consistency needed for restoration |
| **Disaster-recovery copy** | Recover when primary account/region/site is lost | Requires independent permissions, keys, routing, and runbooks |

**Replication is not automatically a backup:** an accidental `DELETE` replicates right into the replica. **Snapshots are not automatically immutable:** if a principal can delete snapshots or alter retention, an attacker can destroy history. **CSV exports are not recovery points:** they lack relationships, sequences, schemas, logs, or keys needed to restore integrity.

### Three Distinct Properties

1. **Data independence:** clean pre-incident copies and all components needed for restoration exist.
2. **Permission independence:** compromised production credentials **cannot** destroy or unauthorizedly read all backups.
3. **Failure-domain independence:** losing a host, account, KMS, zone, or shared policy does not eliminate every recovery path in the threat model.

**Not every system needs three identical copies.** Backup tiers, placement, and retention must follow data sensitivity, RTO/RPO, organizational obligations, and risk. Yet without clear independence boundaries, another copy under a different name may simply be a **duplicated single point of failure**.

## 3. Threat Model of the Backup Path

When assessing backups, enumerate **actors, capabilities, assets, and goals**:

| Actor / Event | Capability in Model | Risk |
| --- | --- | --- |
| **Compromised application pod** | Read mounted/metadata credentials, call permitted APIs | Reads backups or deletes copies if workload rights are overly broad |
| **Compromised backup agent** | Read source data, push backups, possibly alter paths/metadata | Uploads poisoned backups, deletes or exfiltrates data if mis-scoped |
| **Operator/support** | Use UI, tickets, restore tools, or query audits | Downloads entire DBs, restores to personal accounts, bypasses maker-checker |
| **CI/CD or deploy role** | Modify config, policies, IaC, images, or jobs | Loosens IAM, disables locks, swaps keys, alters backup schedules |
| **Malicious tenant/user** | Create resources/jobs inside app scope | Creates unbounded backups, leaks cross-tenant data via export/restore |
| **Ransomware/high-privilege insider** | Modify/delete primary data, attempt to delete backups/keys/lifecycles | Breaks recovery paths, extorts ransom, taints copies |
| **Cloud account/region outage** | Lose API, IAM, or KMS within a failure domain | Backup bytes survive, yet cannot decrypt or restore |
| **Operational error** | Restore into wrong environment, botched key rotation, short retention | Data loss, classification breach, inconsistent state restoration |

### Assets Not to Overlook

Beyond backup files themselves, assets include the **backup catalog, manifests, checksums/MACs/signatures, encryption keys, key policies, role assumptions, app secrets, WAL/binlogs, snapshots, retention rules, DR DNS/networking, audit trails, runbooks, and recovery accounts**. If a manifest is altered to point to a malicious copy or the catalog is wiped, backup bytes may survive yet the system cannot reliably restore clean state.

### STRIDE Along the Backup Path

| Category | Question |
| --- | --- |
| **Spoofing** | Can a rogue workload assume `backup-restorer` or impersonate an approved principal? |
| **Tampering** | Can manifests, backup chains, checksums, retention, key policies, or bucket ACLs be altered? |
| **Repudiation** | Who executed restore/decrypt/delete; is there an independent, tamper-resistant audit trail? |
| **Information disclosure** | Do backups, metadata, logs, or restore staging leak PII, secrets, or cross-tenant data? |
| **Denial of service** | Can keys/backups be deleted, quotas exhausted, schedules broken, or production overwritten by restores? |
| **Elevation of privilege** | Can a `backup.write`-only role assume admin, edit IAM, or grant itself `decrypt`? |

**Do not assume "attacker already owns everything" by default**: if the threat actor is a compromised application pod, a good design keeps backup destroy/decrypt rights **out of the pod's reach**. If the threat model includes a compromised cloud organization owner, add extra failure domains, organizational controls, and offline options; a bucket policy inside the same organization may not suffice.

## 4. Security Invariants for Access-Controlled Backups

These invariants form a **security contract** to map onto IAM, storage, KMS, workflows, and tests:

> **BK-01 — Separate duties:** Creating backups, reading plaintext, executing restores, destroying copies, and editing policies are distinct capabilities; never bundle them by default.

> **BK-02 — No implicit production access:** Production apps/workers do not automatically gain rights to list, download, decrypt, or delete all backups simply because they read source data.

> **BK-03 — Immutable recovery points:** Within the approved protection window, adversaries holding credentials inside the threat model cannot delete/alter all valid recovery points or shorten protections out of process.

> **BK-04 — Key-independent recovery:** Decryption keys and restore identities can be obtained within the defined failure domain; losing production access does not inherently render backups unusable.

> **BK-05 — Scope and classification:** Backups and restores preserve tenant, sensitivity, classification, environment, and purpose; never move plaintext into broadly accessible locations.

> **BK-06 — Trusted provenance:** Restored copies carry valid source, timestamp, version, and integrity verification; never restore unverified copies.

> **BK-07 — Approved restore:** Restore requests specify identity, action, dataset, destination, scope, justification, and risk-tiered approval; never trust self-asserted ticket IDs or `approved=true` flags.

> **BK-08 — Bounded lifecycle:** Retention, expiration, legal hold, and deletion are governed policies; neither retain everything indefinitely nor auto-delete before mandatory holds expire.

> **BK-09 — Fail secure:** Missing permissions, keys, metadata, manifests, approvals, policies, or essential integrity evidence never result in opening buckets, skipping encryption, or falling back to admin.

> **BK-10 — Complete audit:** Sensitive actions such as decrypt, bulk read, restore, export, delete, unlock, and policy changes produce independently protected audit evidence.

> **BK-11 — Regular restore proof:** Backup success is verified independently through restore drills meeting RTO/RPO and data permissions; never equate object existence with recoverability.

> **BK-12 — Non-bypassability:** APIs, CLIs, consoles, jobs, automation, lifecycle rules, replication, and cross-account roles do not create paths circumventing defined backup permissions.

> **BK-13 — Blast radius bound:** A single tenant, workload, or operational account within the threat model cannot destroy or read backups of unrelated systems.

> **BK-14 — Recovery correctness:** Restores do not break authorization boundaries, auditing, encryption, transaction consistency, or side-effect reconciliation (e.g., payments).

Invariants have no value on paper alone. For instance, BK-01 requires **testing with real principals**: can `backup-writer` call `GetObject`, `DeleteObject`, `Decrypt`, `UpdatePolicy`, or `AssumeRole`? BK-11 requires **performing real restores safely in authorized environments**, checking data and timing rather than merely seeing a green cron job.

## 5. DFD: Which Trust Boundaries Do Backups Cross?

```mermaid
flowchart TD
    SRC[("Production DB / files, sensitive data")] --> AGENT["Backup agent: scoped read"]
    AGENT -->|"Encrypted backup / manifest"| VAULT[("Backup vault: isolated, versioned, retention")]
    ISS["Workload identity issuer"] --> AGENT
    POLICY["IAM + backup policy / approval"] --> AGENT
    POLICY --> VAULT
    VAULT --> COPY[("Recovery copy: separate account or failure domain")]
    KEY["KMS / key governance"] --> VAULT
    APPROVAL["Restore approval: authorized humans/services"] --> RESTORE["Restore worker / scoped credential"]
    COPY --> RESTORE
    KEY --> RESTORE
    RESTORE --> STAGE[("Isolated staging recovery environment")]
    STAGE --> VERIFY["Integrity, tenant, schema, authz checks"]
    VERIFY -->|"Approved cutover"| PROD["Recovery target per runbook"]
    AUDIT[("Independent audit / alerts")] -.-> POLICY
    AUDIT -.-> RESTORE
    AUDIT -.-> VAULT
```

### Boundaries That Must Be Audited

1. **Production data → backup agent:** which tables/files can the agent read, is tenant/dataset scope bounded, and can it see plaintext secrets?
2. **Agent → backup vault:** can the agent only upload new objects, or **also read/delete old copies**? Can production accounts edit bucket policies?
3. **Vault → recovery copy:** does the replication role have plaintext decrypt rights or permission to delete all destination copies? Do delete markers or lifecycle rules replicate unintentionally?
4. **KMS → vault/restore:** who can use the key for which actions, and who can disable, delete, or schedule deletion of keys? Are keys available if the primary account/region goes down?
5. **Restore requester → approval:** request origin, multi-party approval, approver identity, and evidence cannot be self-altered by users.
6. **Restore → staging:** could restored copies land in a publicly accessible account or a widely readable test environment?
7. **Staging → production cutover:** does restoring old data resurrect revoked roles/credentials or trigger duplicate payments?
8. **Every point → audit:** are log read/edit permissions, retention, and sensitive data inside logs tightly bounded?

**A backup sitting in a separate vault is not truly isolated** if the backup agent or production cloud admin can edit the vault/copy policy, assume `recovery-admin`, destroy KMS keys, or disable immutable configurations. Evaluate **every permission path reaching the same outcome**, not only direct object permissions.

## 6. Data Classification and Inventory Before Backing Up

To decide who gets backup access, know **what the backup contains, who owns it, why it is restored, and where it lives**. If a dataset mixes `PUBLIC` and `RESTRICTED` data, permissions across the entire backup file must match **the protection required for the most sensitive content**, unless data has been verifiably separated.

### Sample Backup Inventory

| Dataset | Classification and Owner | Scope | RPO/RTO | Retention | Storage Location and Key |
| --- | --- | --- | --- | --- | --- |
| `orders-db` | Confidential / Order owner | Controlled multi-tenant | Per transaction requirements | Per order policy | Separate vault, governed key |
| `identity-db` | Restricted / Identity owner | Principals, roles, recovery tokens | Usually strict | Bounded with legal constraints | Separate store, strict decrypt controls |
| `payment-ledger` | Restricted / Finance | Ledger and reconciliation data | Per financial transaction rules | Per recordkeeping obligations | Chain, integrity, dedicated key/restore |
| `user-upload` | Mixed / Document owner | Per-tenant files | Per document tier | Balance retention and deletion | Appropriate per-dataset/tenant scope |
| `configuration` | Sensitive / Platform | IAM, network, policies, secret refs | Supports DR | Versioned and reviewed | Avoid spreading plaintext secrets |
| `audit-evidence` | Restricted / Security | Access/privilege evidence | Per incident/legal hold | Separate retention | Tamper-resistant store, independent access |

### Essential Catalog Fields

Each backup entry should include `backupId`, `datasetId`, `owner`, `tenantScope`, `classification`, `createdAt`, `sourceVersion`, `retentionUntil`, `legalHold`, `storageLocation`, `encryptionKeyRef`, `manifestDigest`, `restoreCompatibility`, and verification history. **The catalog itself is security data**: protect it from unauthorized modification and back it up/recover it alongside its dependencies.

**Never store raw credentials in the catalog** for operator convenience. Key references, role references, or IDs suffice for authorized machines to retrieve secrets from governed vaults; catalogs never need private keys or tokens.

### Avoid "Back Up Everything Unconditionally"

Keeping all logs, session tokens, or deleted data forever expands breach exposure without improving recoverability. Distinguish **data needed for recovery** from **ephemeral data or data that should not persist in backups**. Since some systems have differing retention obligations, exclusions must be approved by owners/compliance rather than dropped ad-hoc by engineers.

## 7. Principal and Role-Based Permission Model

Do not reuse one `backup-admin` role for all automation, operators, forensic analysts, and DR responders. Separate **data operations** from **administrative operations**:

| Principal / Role | Required Permissions | Permissions Not Granted by Default |
| --- | --- | --- |
| **Backup writer** | Read scoped source, create new recovery point, write verified manifest | Delete old points, shorten retention, download all tenants' backups, edit KMS policies |
| **Backup verifier** | Read metadata/integrity or read test restore in isolated scope | Publish data, delete backups, alter production |
| **Restore operator** | Request restore of approved dataset into restricted destination | Restore to arbitrary accounts, read all plaintext, self-approve |
| **Restore approver** | Approve based on risk, scope, purpose, and duration | Use approver rights to pull data directly or edit IAM |
| **Retention administrator** | Manage schedules under approved policies | Disable locks/holds or delete beyond policy |
| **Key custodian** | Govern key lifecycle under controls | Unilaterally download plaintext backups or restore to personal accounts |
| **Auditor** | View evidence, configs, and restore results | Edit audits, delete backups, or execute restores |
| **Security incident responder** | Revoke credentials, isolate, trigger scoped runbooks | Permanent unrestricted access, disable all auditing |
| **CI/deployer** | Deploy approved jobs or policies | Self-assume `recovery-admin` and wipe entire vaults |

**Separation of duties** may require **a different requester and approver for restores, and a different operator from policy/deletion administrators**, depending on risk. In small teams, use out-of-band approval workflows or audited temporary privileged sessions; never claim SoD merely because a UI shows two buttons.

### Backup Identity Differs from Application Identity

An application that only writes orders to a DB does not need credentials capable of reading full encrypted backups. Give the **backup agent/workload** its own identity, appropriate audience/resource bindings, short-lived credentials, and only the required source-read scope. Still, separating identities is **insufficient** if a production service can alter role assignments or secret managers to impersonate the backup agent.

### "Create-Only" Permissions Must Be Verified Against Storage Semantics

Naming a role `write-only` does not guarantee append-only behavior: upload APIs may allow **overwriting the same key**, altering metadata/retention, or creating special versions unless constrained. With object/versioned backups, align permissions with **append-only/immutable** mechanics, object naming, version IDs, and actual integrity checks.

## 8. IAM Least Privilege: Evaluate Effective Permissions Instead of Policy Names

Permission policies can be specified by **subject, action, resource, condition, and environment**. Write the security contract before writing IAM syntax:

```text
Principal:   backup-agent:orders:production
Allowed:     create new backup recovery point
Resources:   vault/orders-prod, corresponding prefix
Conditions:  valid workload identity, valid environment,
             encryption/retention controls enabled
Explicit deny / not granted:
             restore, download plaintext, delete version,
             bypass retention, alter vault/key policy,
             assume recovery-admin, list other datasets
```

### Do Not Overlook Indirect Permissions

Even without `DeleteObject`, a role might hold one of these capabilities:

- Edit **bucket policy** to grant itself `DeleteObject`.
- Edit **KMS key policy** to disable/decrypt or schedule key deletion.
- Edit **lifecycle rules** to expire objects early where mechanisms allow.
- Edit **backup plan/vault configuration** or alter retention.
- `AssumeRole` into another role holding destroy rights.
- Edit **CI jobs/IaC** so a high-privilege deployment role executes changes.
- Redirect replication destinations or strip source protections.
- Delete the **cloud account/project** housing both primary and standby copies under shared org rights.

Tests must therefore verify **effective permissions and privilege escalation paths**, not merely grep policy JSON for `Delete`. Inspect **resource policies, identity policies, organization guardrails, permission boundaries, deny rules, and identity trust conditions** in the target platform.

### Invariant-Level Policy Pseudocode

```yaml
# Descriptive contract, NOT a specific cloud provider's IAM policy.
principal: workload:orders-backup-writer
resources:
  - backup-vault:orders-production
allow:
  - action: backup.create
    conditions:
      newRecoveryPointOnly: true
      retentionProfile: critical
      encryptionRequired: true
denyOrNotGranted:
  - backup.readPlaintext
  - backup.delete
  - backup.changeRetention
  - backup.overrideLock
  - iam.assumeRecoveryAdmin
  - kms.changeKeyPolicy
  - kms.disableOrDeleteKey
```

**Do not copy this block into cloud IAM.** These actions and conditions are conceptual; whether overwrite prevention or write-only creation works depends on the **actual backup store's API and policy engine**. If the platform cannot enforce an invariant natively, enforce it via separated vaults/accounts/roles or alternative mechanisms rather than renaming permissions.

## 9. Separating Backup Permissions and Restore Permissions

**Backup** and **restore** carry different risk surfaces:

- **Backup create:** reads source data and writes to protected storage; risks data exfiltration via overly broad read scope, plaintext temp files, or vault write/delete paths.
- **Backup verify:** reads metadata, checks digests, sometimes decrypts in a test environment; risks giving monitoring overly broad decryption rights.
- **Restore:** turns backups into **accessible live data** in an environment; high risk of cross-tenant restores, wrong-region deployment, resurrecting old privileges, or creating public buckets.
- **Delete/expire:** alters future recoverability; sensitive even when no user is actively requesting the object.

### Two-Step Restore Model

1. **Request:** authenticated actor specifies `datasetId`, `recoveryPointId`, destination, purpose, duration, and data scope.
2. **Authorize:** policy checks **who, why, sensitivity, approver, MFA/step-up, environment, tenant, and separation of duties**.
3. **Issue scoped grant:** temporary grant to the restore worker bound to exact resource/destination/version, with expiry and audit; never hand users a full admin token.
4. **Restore into private staging:** isolate networking, IAM, service accounts, and object policies.
5. **Verify:** integrity, schema, data, tenant scope, roles, secrets, and external side-effect state.
6. **Cutover if approved:** transition service per runbook; never expose restored copies to the Internet by default.
7. **Cleanup:** revoke grants, delete temporary resources per retention, and archive evidence.

### Missing Permissions or Policy Outage

If the approval/PDP service is unresponsive, never allow restoring into arbitrary destinations via `ADMIN_FALLBACK`. Use a pre-approved **break-glass workflow**: dedicated identities and approvals, narrow duration and scope, independent monitoring, and post-incident review. That is fundamentally different from **fail-open on PDP timeout**.

## 10. Immutable Backups, WORM, Object Lock, and Limits

**Immutability** prevents protected recovery points within their retention period from being altered or deleted by principals in the threat model. Mechanisms include **Write Once Read Many (WORM), object lock/retention, immutable vaults, snapshot locks, append-only media, or offline/air-gapped copies**.

### Mandatory Questions

| Question | Why It Matters |
| --- | --- |
| At which **object/version/vault** level does retention apply? | New objects might lack the protection applied to older versions |
| Who can shorten retention, remove legal hold, or bypass guards? | "Immutable" often has privileged exception roles |
| Can deleting the bucket/vault/account/key render the backup unusable? | Protecting bytes does not automatically protect dependencies |
| Can **manifests/catalogs be overwritten** even while object lock holds bytes? | Recovery points become unidentifiable or swapped |
| Does replication preserve versions, locks, retention, and key policies? | DR copies may be weaker than the original |
| Can an organization root or control plane downgrade the configuration? | Threat model may exceed object-level privileges |
| Does overly long retention conflict with data deletion obligations? | Need aligned policies across retention, legal hold, erasure, and compliance |

### Do Not Confuse Governance Mode with Absolute Immutability

Some platforms offer **governance modes allowing privileged principals to bypass retention** alongside stricter compliance modes within provider-defined limits. Select modes based on the threat model, verifying **bypass capabilities of owner/root/privileged roles** against actual docs and policies. Never claim "once immutable is enabled, nobody—not even provider/account admins—can invalidate backups."

### Immutability Is One Layer, Not Complete DR

Keeping bytes intact does not guarantee:

- Keys can still decrypt them.
- Data is consistent enough to restore.
- Backups are free of malware or corruption already copied from the source.
- Catalogs/manifests/source logs survived.
- Restore roles and on-call staff can access the DR environment.
- Tenant isolation still holds post-restore.

A strong solution combines **version history, immutable retention, ACL/IAM, key independence, integrity verification, monitoring, and restore drills**.

## 11. Backup Encryption and KMS/Key Lifecycle Controls

Encryption protects data **in transit and at rest**, yet decryption permission is extremely sensitive. Someone authorized to download ciphertext cannot read data without the key, though they can still cause **denial-of-recovery** if allowed to delete or overwrite bytes/metadata. Conversely, a role holding both `Decrypt` and `GetObject` can read plaintext even if the bucket is labeled "encrypted."

### Illustrative Envelope Encryption

A system may encrypt data with a **data encryption key (DEK)** and wrap the DEK under a KMS **key encryption key (KEK)**. The manifest stores algorithm/key/version references and the nonce/tag needed for decryption, **never the plaintext DEK**.

```mermaid
flowchart LR
    DATA["Dataset / snapshot"] --> ENC["Authenticated encryption with DEK"]
    KMS["Policy-governed KMS KEK"] --> WRAP["Wrap DEK"]
    WRAP --> MAN[("Encrypted DEK + metadata")]
    ENC --> FILE[("Backup ciphertext + auth tag")]
    MAN --> FILE
    FILE --> REST["Authorized restore worker"]
    KMS -->|"Scoped unwrap/decrypt"| REST
    REST --> VERIFY["Verify manifest and plaintext"]
```

**Authenticated encryption (AEAD)** or appropriate integrity checks detect ciphertext tampering, yet cannot alone prove **the backup belongs to the right dataset, right timestamp, or was not rolled back to an older copy**. Bind to trusted manifests/catalogs, versions, and sources.

### Task-Based KMS Permissions

| Principal | Key Actions Needed | Not Permitted by Default |
| --- | --- | --- |
| Backup encryptor | Generate DEK/Encrypt/Wrap within vault scope | Decrypt all backups, alter/delete keys |
| Restore worker | Unwrap/Decrypt for approved recovery point and window | Edit key policy, decrypt unrelated datasets |
| Key administrator | Rotation/configuration per approval | Unilaterally download/restore plaintext outside workflow |
| Security auditor | View key metadata/logs/config | Read key material or decrypt data |
| Production application | Key rights for runtime business tasks | Decrypt backup archives |

**Encrypt and decrypt rights are not always cleanly separated by a single API flag.** Inspect key grants, encryption context/AAD, aliases, key policies, and actual data usage. With some managed backup services, restore rights involve provider service principals; review specifics rather than assuming a single role ARN covers everything.

### Key Rotation Must Not Orphan Older Backups

Scheduled or incident-driven key rotation must preserve decryption paths for recovery points still within valid retention. Disabling or deleting old keys before copies are rewrapped/re-encrypted and verified can destroy recoverability. **Never rely on a single key with no recovery path outside the failure domain** just for configuration convenience.

## 12. Key and Identity Independence During Broad Outages

A system with backups in Region B whose **decryption keys and recovery roles exist only in Region/Account A** may fail RTO when A goes down. Conversely, copying all private keys into a permissive standby environment increases theft risk.

### Four Dependency Dimensions to Verify

| Component | Question When Primary Domain Is Unavailable |
| --- | --- |
| **Ciphertext** | Are copies present in the recovery domain at the right version? |
| **Encryption/key material** | Does the recovery workflow have a valid path to decrypt copies without depending on an unavailable API/key? |
| **Workload/human identity** | Can responders and restore workers authenticate, obtain policy-compliant rights, and expire afterward? |
| **Catalog/manifest/config** | Do we know which copy is clean/consistent, which key ID, schema, roles, and loading steps apply? |

**Cross-account/cross-region key management** must fit the specific KMS capabilities: not every key can be replicated, and ciphertext encrypted under a key in Region A does not automatically decrypt under a similarly named key in Region B. Options include **re-encryption, supported multi-region key features, domain-scoped key wrapping, or controlled key escrow**. Each carries distinct operational constraints and responsibilities; test restores in a **simulated test environment where the primary domain is genuinely isolated**.

### "Break-Glass Keys" Are Also Sensitive Assets

An emergency key/role is secure only with **approvals, custody controls, strong authentication, expiration, narrow scope, tamper protection, and independent auditing**. Storing an emergency key in a shared password manager readable by any engineer turns it into a global shared secret; making it impossible to retrieve without unavailable staff risks missing RTO.

### Scoped Revocation

When a key or credential is suspected compromised, rapid revocation may be necessary, yet **disabling a key before verifying decryption paths for other clean backups** can trigger a self-inflicted denial-of-recovery outage. Incident runbooks must include impact analysis, scoped containment, and recovery paths—not simply `DELETE ALL KEYS`.

## 13. Integrity, Manifests, Log Chains, and Backup Provenance

Proper restoration requires proving bytes **were not modified unauthorizedly** and **belong to the right recovery point**. An unauthenticated checksum can be rewritten alongside tampered files; a MAC or signature helps only when signing/verification keys and referenced metadata are protected.

### Manifest as a Security Contract

```json
{
  "backupId": "bk-orders-2026-12-03-001",
  "datasetId": "orders",
  "tenantScope": "tenant-A",
  "sourceVersion": "db-lsn-example",
  "createdAt": "2026-12-03T02:00:00Z",
  "baseBackupRef": "bk-orders-base-previous",
  "logRange": "segment-101..segment-108",
  "encryptionKeyRef": "key/orders-recovery-v3",
  "formatVersion": 2,
  "encryptedObjectDigest": "sha256:<expected-digest>",
  "retentionProfile": "critical",
  "producerIdentity": "workload:orders-backup-agent"
}
```

This is **illustrative metadata**, not a complete manifest for operating a specific database. Database/PITR backups also require **transaction/WAL/binlog chains, schemas, snapshot isolation metadata, cluster metadata, compatibility versions, and application state**. Compute/verify hashes against trusted sources protected from co-modification with the backup object.

### Two Distinct Verification Levels

1. **Artifact integrity check:** ciphertext matches digest/tag; manifest is signed or stored where only trusted principals can publish; version is unswapped.
2. **Restore correctness check:** post-decryption/restore, schemas, data, constraints, indexes, keys, permissions, and external side effects match the chosen recovery point.

A backup file that **decrypts cleanly** yet lacks transaction logs or holds data encrypted by ransomware prior to capture still fails recovery goals.

### Anti-Rollback and Recovery Point Selection

An attacker may leave bytes intact yet **trick the system into restoring a very old copy** to resurrect revoked passwords/roles or wipe recent transactions. Select recovery points using **incident timelines, versions, consistency, audits, RPO, and data validation**. Never use "whichever copy decompresses" as the sole selection rule.

### Protecting Incremental/Differential Backup Chains

When using one full backup plus incremental/log segments, one missing link can render **multiple recovery points** unusable. Test chain completeness, versions/sequences, metadata searchability, and policies retaining base backups as long as live incrementals depend on them. Never delete an "expired old base" based solely on its own label if active incrementals still depend on it.

## 14. Multi-Tenant Backups: Isolating Data and Recovery Rights

In SaaS, one physical DB often holds multiple tenants. Full-DB backups remain necessary for infrastructure recovery, yet **tenant-specific support** must never be allowed to download full-DB backups.

### Isolation Models

| Pattern | Benefit | Trade-off / Risk |
| --- | --- | --- |
| **Full cluster/DB backup** | Convenient consistent infra restore | One copy holds many tenants; needs strict vault rights, hard to restore one tenant |
| **Per-tenant/dataset backup** | Simpler permissions, retention, and export scoping | Complex and costlier; harder snapshot consistency across linked data |
| **Shared backup + scoped projection restore** | Keeps system-level snapshot, exports only target tenant after verification | Restore worker needs high privileges; staging must be strictly isolated |
| **Separate DB/keys/vaults per tenant or risk tier** | Clear blast radius, fits sensitive tenants | Higher cost and ops overhead; shared control plane still needs protection |

### Protecting Tenant-Specific Restores

When Tenant A requests recovery of a single order:

1. **Never issue a download link for the full backup** containing A+B+C.
2. An authorized workload in **isolated staging** reads the shared backup without ever exposing B/C plaintext to the requester.
3. Select the copy with valid source, version, and scope; extract only Tenant A's data via boundary-verified queries/processes.
4. Produce an output artifact containing only A, classified and encrypted; verify row/field-level data, object links, and references.
5. Grant download/restoration access only to authorized representatives of A, never globally visible by default.
6. Clean up staging, revoke grants, and audit per runbook.

**A `tenantId` in a request body or object name** proves nothing. Ownership must come from a verified membership/resource registry. If backups lack a trustworthy per-tenant restore mechanism, state that **limitation** explicitly and require privileged operators with separate approval rather than falsely claiming tenant isolation.

### Tenant Offboarding and Deleted Data

When a customer leaves, deleting live records may not immediately purge backups **under retention or legal hold**. Define explicit policies for durations, accessible views, key protection, applying deletions during restores, and tenant obligations. When restoring older copies, **never reopen permissions or reintroduce deleted records** into production outside authorized rules.

## 15. Secrets, Configurations, Identities, and Sensitive Data in Backups

Full-system DBs/snapshots often hold items the application never exposes directly:

- Password hashes, TOTP seeds, recovery codes, session/refresh tokens, and old credentials.
- API keys or webhook secrets mixed into configuration tables.
- IAM policies, service account bindings, tenant memberships, and audit records.
- Private keys/certificates or pointers to key locations.
- Sensitive PII, contract data, and logs holding raw requests/responses.
- Debug dumps and temporary files containing bearer capabilities.

**Backups must not be treated as harmless simply because "few people access them."** If backups leak, active credentials can be abused immediately, and password hashes plus personal data carry risk even when not directly usable.

### Designs to Reduce Sensitive Data Exposure

1. Separate secrets from regenerable data where appropriate; manage secret lifecycles independently.
2. Never write plaintext key material into images, job logs, or manifests.
3. Use backup profiles/projections per data owner, while **never omitting data required for consistent restoration**.
4. Encrypt and authorize backups based on content sensitivity, not filename.
5. During recovery, identify **which secrets/tokens must rotate or be invalidated**; never re-enable old credentials by default.
6. Ensure DR test environments cannot call production providers or send real emails while validating data.

### Restores Can Resurrect Old Vulnerabilities

A three-week-old backup may hold **revoked admin roles, insecure configs, deleted records, and untrusted webhook URLs**. On restore, apply **hardening migrations/configs, identity reconciliation, credential rotation, tenant offboarding rules, and auditing** before opening traffic. Byte-level trust in a backup does not mean it reflects **current policy**.

## 16. Ransomware: Protecting Backups from Compromised Production Accounts

A common attack chain:

1. Attacker obtains application or backup agent credentials.
2. They modify/delete production data or encrypt source files.
3. They enumerate buckets/vaults/snapshots reachable by current permissions.
4. They attempt to delete copies, disable retention, destroy keys, or alter lifecycles.
5. They try to corrupt catalogs/manifests so clean recovery points cannot be found or trusted.
6. If defenses fail, the organization loses both primary data and recovery paths.

### Defense Layers

| Layer | Constraint |
| --- | --- |
| **Create-only writers** | Prevent production workloads from deleting/reading stored copies |
| **Separate vault/account/failure domain** | Shrink blast radius of production credentials |
| **Immutability/retention** | Prevent or restrict deletion/modification of active recovery points |
| **Separate key governance** | Limit attacker ability to destroy or abuse decryption key rights |
| **Org guardrails and SoD** | Prevent a role from escalating or stripping locks where supported |
| **Independent backup monitoring** | Alert on stopped jobs, delete/unlock attempts, retention/key policy changes |
| **Appropriate offline/air-gapped/isolated copies** | Reduce common-mode compromise and online coupling |
| **Restore drills + malware/integrity checks** | Prove copies can restore a trustworthy system |

### "Air Gap" Requires Technical Definition

A backup labeled "air-gapped" where the production agent can call a delete API through a standing role **is not isolated under the threat model**. Depending on technology, use **controlled one-way transfers, periodic offline media, accounts that reject production credentials, or stores lacking delete APIs**. Verify the actual control path rather than trusting marketing labels.

### Do Not Overwrite Your Last Clean Copy with Corrupted Data

A healthy backup schedule will keep copying **ransomware-encrypted data**. If retention is too short or old copies expire automatically, the clean point vanishes. Account for **time to detect incidents**, history depth, holding pre-incident recovery points, and storage cost protections during prolonged attacks.

## 17. Backup Control Plane, CI/CD, and Configuration Change Rights

Backups are governed by schedulers, policies, IAM, key policies, networking, retention configs, and IaC. If a deployment role can modify all of them, a config bug or compromised CI **can disable backups across the board** without ever reading a single data file.

### Change Paths Must Be Treated as Security-Sensitive

- Changing backup frequency so RPO exceeds targets.
- Dropping a dataset from a backup plan or pointing destinations to a personal bucket.
- Shortening retention, disabling immutable mode where possible, or lifting legal holds.
- Swapping KMS keys to a key the restore environment cannot decrypt.
- Opening bucket ACLs/public access or loosening service trust relationships.
- Disabling audit logging or silencing delete/unlock alerts.
- Editing runbooks to auto-restore into production without approvals.

### Multi-Dimensional Policy-as-Code Reviews

A small edit like `retentionDays: 90 → 1` or `allowedPrincipals: recovery-only → *` must be reviewed as a **security change**, not routine parameter tuning. CI should verify:

1. Schema and semantic validation, including what sentinel values (`0`, `null`) mean.
2. Permission diffs: which principals gained `read/decrypt/delete/override/assume-role`.
3. Retention diffs: which datasets lost protection duration or independent copies.
4. Key dependencies: whether key edits break decryption of older copies.
5. Risk-tiered approval/SoD, traceable artifacts/versions, and safe rollback.
6. Immediate alerts if runtime config drifts from approved baselines.

### An Easily Overlooked Permission

Someone lacking `DeleteBackup` who holds permission to **disable cron/schedules** can halt new backups; over time, old copies expire and the system loses recent recovery points. Therefore **monitoring backup freshness/schedules and governing scheduler changes** are part of access control.

## 18. Retention, Legal Hold, Deletion, and Conflicting Objectives

Retention balances **security + recovery + compliance + cost**. Too short loses clean recovery points; too long hoards old sensitive data/credentials and magnifies breach impact if a vault is compromised.

### Distinguishing Policies

| Policy | Goal | Rights to Protect |
| --- | --- | --- |
| **Routine retention** | Keep recovery points for operational restore needs | Who alters schedules, version counts, min/max age? |
| **Immutable retention** | Protect a version from edit/deletion during protection window | Who sets, shortens, or bypasses per mechanism? |
| **Legal hold** | Suspend deletion for scoped preserved data | Who places/lifts holds and logs justification/approvals? |
| **Deletion/offboarding** | Delete or block access to data past purpose per rules | Who commands deletion, and which data is erased/made inaccessible? |
| **Disaster retention** | Retain clean pre-incident/ransomware copies long enough | Who prevents clean points from expiring mid-investigation? |

### Never Promise "Instant Deletion from Every Backup"

An immutable copy cannot always purge individual records immediately without breaking recovery-point protection. Policy must specify **how long data may remain in backups, who can restore it, how deletions are reapplied on restore, and lawful exceptions**. Restricting access via permissions/keys can supplement controls, yet **does not automatically equal physical erasure** under every regulation.

### Crypto-Shredding: Useful Under Specific Conditions

Destroying a key so ciphertext becomes unreadable can support making data inaccessible in suitable architectures. However, if a key is shared across tenants/backups, destroying one customer's key **destroys everyone else's data**; plaintext copies, key caches, or other backup copies may also persist. Before relying on crypto-shredding, verify key scope, key copies, retention/legal holds, and recoverability of other datasets.

### Retention and Incremental Schedules

An underlying full base backup may look expired by label age yet remain essential for active incremental/PITR logs within current retention. Deletion logic must understand **dependency graphs** and verify remaining recovery points—never run a naive filename-date cleanup cron as proof.

## 19. Backup Data Plane: Protecting Transit and Temporary Artifacts

Backups traverse multiple components: DB snapshots or agents, compression/encryption processes, networks, object storage, metadata DBs, cross-region replication, verifiers, and restore workers. **Each hop represents a copy and its own attack surface.**

### Protections During Backup Creation

- **Transport security:** secure channels between source, agent, vault, and replication endpoints; verify peer identities rather than merely using HTTPS without certificate/peer checks.
- **Bounded operations:** configure timeouts, retries, bandwidth/quotas, and concurrency caps so backups never degrade production availability.
- **Temporary files:** disk/container staging needs tight read permissions, appropriate encryption, lifecycle cleanup, and no plaintext exports to shared volumes.
- **Credential hygiene:** use short-lived workload identities where supported; never embed backup keys in scripts, images, or logs.
- **Input validation:** validate dataset ID, destination, retention profile, and encryption context against policy; never take arbitrary paths/buckets from requests.
- **Monitoring:** track backup job success, bytes, freshness, encryption status, file counts, integrity checks, and restore readiness separately.

### Preventing Destination Redirection for Exfiltration

```json
{
  "dataset": "orders-production",
  "destination": "bucket-controlled-by-requester",
  "encrypt": false,
  "retentionDays": 0
}
```

This payload illustrates an **untrusted request**. Endpoints like `POST /backups` or `POST /restore` must never treat caller-supplied fields as policy. Destination, encryption, retention, and action must be **enforced server-side via allowlists/verified policies**; backup workers should not hold rights to send plaintext to arbitrary buckets just because a caller supplies the parameter.

### Replication Also Requires Permission Controls

Replication services may need to read ciphertext/source metadata and write destination copies. They do not necessarily need **plaintext decryption rights** or rights to delete all destination copies. If source deletions immediately replicate to the destination, DR copies vanish alongside the source. Test **how delete markers, versioning, retention, locks, and source key policies interact** on your platform—never assume independence just because regions differ.

## 20. Verification and Restore Drills: Proving Recoverability Without Data Leakage

A successful backup job only proves a pipeline **believes it wrote data**. It may still miss tables, miss WAL logs, have wrong decryption rights, incompatible metadata, broken restore schemas, or copied corrupted data.

### Verification Levels

| Level | Checks | What Remains Unproven |
| --- | --- | --- |
| **L1 — Artifact present** | Object/volume and metadata exist, reasonable size | Decryptability, data completeness |
| **L2 — Integrity** | Digest/MAC/signature, manifest, chain completeness | Application-level business correctness |
| **L3 — Restore mechanics** | Decrypt, load DB/files into staging, schema/indexes/constraints | Tenant scope, authz, external side effects |
| **L4 — Functional recovery** | Synthetic journeys, queries, audits, permission tests, reconciliation | RTO/RPO under large outages or production load |
| **L5 — Disaster rehearsal** | Simulate loss of primary domain, keys, identities, routes per scenario | Disaster types outside drill scope |

### Treat the Restore Environment as a Production Data Zone

Restoring real production backups into permissive staging turns testing into a **data breach**. Enforce:

1. Use **synthetic or sanitized fixtures** whenever possible.
2. If real data is strictly necessary, enforce equivalent classification, read controls, encryption, logging, and retention; never lower guards because an environment is called "test."
3. Block restore staging from triggering production payments, emails, webhooks, or events.
4. Never expose public endpoints without authn/authz/tenant checks.
5. Revoke temporary credentials and clean up resources per lifecycle after verification.
6. Record **test results, recovery points, configs/keys, timings, and evidence** without logging raw PII or secrets.

### "Successful Restore" Also Requires Correctness

For financial DBs, reconcile transaction totals, payment/provider intents, idempotency, ledger constraints, and audits. For tenant documents, verify **object ownership, classification, access grants, and deletion records**. For identity systems, verify that **revoked roles or tokens did not resurrect when restoring older state**.

### Measuring RTO/RPO Conditionally

RTO is the target **time to restore functional service**; RPO is the target **time window of data loss** under a defined scenario. For example, if a dataset targets a 15-minute RPO, measure the **timestamp of the latest recoverable transaction**, not merely the newest object's timestamp. If targeting a 2-hour RTO, measure from the **agreed detection/activation baseline** until critical user journeys actually pass—including credentials, KMS, DNS/routing, and verification.

**Do not prescribe universal default RTO/RPO values.** The figures above illustrate measurement; targets must be accepted by owners based on business impact, obligations, and drill observations.

## 21. Recovery Runbooks with Authorization and Separation of Duties

During ransomware or region outages, teams face pressure to "recover at any cost." A strong runbook pre-defines **who does what** without abandoning access controls:

```mermaid
sequenceDiagram
    participant IR as Incident commander
    participant S as Security/forensics
    participant A as Restore approver
    participant W as Authorized recovery worker
    participant V as Immutable vault/KMS
    participant T as Isolated restore environment
    IR->>S: Determine incident scope, suspected credential compromise
    S->>S: Isolate, preserve audit/evidence, identify clean point
    IR->>A: Request restore dataset + point + destination + purpose
    A->>A: Verify scope, SoD, MFA, and policy
    A-->>W: Scoped short-lived restore authorization
    W->>V: Read/decrypt exact approved version
    V-->>W: Protected backup artifact
    W->>T: Restore privately, disconnected from real providers
    T->>T: Verify integrity, schema, tenant, IAM, state
    T-->>IR: Evidence, RTO/RPO, and remaining issues
    IR->>IR: Decide cutover per runbook
```

### Minimum Procedure

1. **Scope incident and impact:** compromised roles, keys, altered/deleted data, remaining trusted backup points.
2. **Isolate sabotage paths:** revoke/deny credentials within appropriate scope; protect keys, retention, and audits.
3. **Select recovery point:** identify clean, data-consistent point, timestamp/version, and RPO impact.
4. **Accountable approval:** requester, approver, action, dataset, destination, duration, justification, and executor.
5. **Issue temporary grant:** least privilege, bound to exact recovery point/destination, audited.
6. **Restore into private zone:** verify integrity, data, authz, DNS/routes, secrets, and dependencies.
7. **Reconcile:** external systems like payments, queues, emails, bookings, and revoked secrets/roles.
8. **Controlled cutover:** real synthetic/health checks, monitoring, rollback plan.
9. **Revoke emergency rights:** close sessions, revoke grants, verify policies/vaults/keys returned to baseline.
10. **Post-incident review:** compare actual RTO/RPO to targets, add tests, and refine the threat model.

### When Approvers Are Unavailable During an Incident

If RTO requires action before standard approvers are reachable, design a **pre-authorized break-glass process** with backup custodians, independent authentication channels, explicit scope/duration, and mandatory auditing. Never let scripts self-grant `root` when the approval service times out; that creates an attacker-triggerable bypass.

## 22. Auditing, Monitoring, and Detecting Backup Sabotage

The backup path needs **access and control-plane auditing**, not just "backup task completed." Distinguish sensitive actions:

| Action | Events to Observe | Why |
| --- | --- | --- |
| Backup create/verify | Dataset, version, size, duration, integrity status | Detect stopped backups or empty/incomplete artifacts |
| Read/list/download | Verified principal, dataset scope, purpose, result | Detect exfiltration and out-of-role access |
| Decrypt/unseal key | Principal, key ref, dataset/context, result | Identify who can obtain plaintext |
| Restore request/approval/execution | Requester, approver, point, destination, outcome | Investigate unauthorized restores |
| Delete/expire/unlock | Actor, version, retention/legal hold, reason | Detect destruction of recovery points |
| Policy/IAM/key changes | Permission and scope diffs, approver, artifact | Detect role widening or key disabling |
| Backup schedule/config | Frequency, dataset selection, destination, disable events | Alert on missing future copies |
| Restore drill | RTO/RPO, validation failures, permission/data correctness | Prove real recoverability |

### Logs Must Not Become a New Sensitive Copy

Never log **raw backup chunks, access tokens, KMS plaintext DEKs, signed URLs, full PII objects**, or secrets in errors. Audits generally only need **verified principal, action, resource reference, policy version, outcome, timestamp, and correlation ID**, under proper access control and retention. Even object references or tenant names can be sensitive; classify log sinks accordingly.

### High-Priority Alerts

- Backup schedule disabled, newest backup older than RPO, or consecutive verification failures.
- Any attempt to **delete, unlock, alter retention, or alter key policy** outside approved windows.
- Anomalous bulk `GetObject`/decrypt volume or calls from new principals.
- Changes to backup destination, replication target, or trust relationships.
- Legal hold lifted, retention shortened, or vault policy flipped from deny to allow.
- Abnormal jumps/drops in backup size, broken chains, or failed restore drills.
- A production role attempting to assume a recovery/admin role it lacks.

**Zero alerts does not prove safety** if auditing was disabled or a role can alter logs. Consider placing **audit sinks in a separate security account/failure domain** and restricting log edit/delete rights for backup operators based on risk.

## 23. Fail Secure, TOCTOU, and Side Effects When Backup/Restore Fails

A restore operation can run for hours. Between authorization and DB creation or URL issuance, **roles, tenant status, recovery points, destinations, or legal holds** can change.

### Failure Matrix

| Case | Wrong Behavior | Safe Behavior |
| --- | --- | --- |
| Approval service timeout | Auto-approve restore to any bucket | Hold/reject or follow formal break-glass |
| KMS fails to decrypt | Drop encryption, use another global key | Halt and investigate key/trust, no plaintext leak |
| Manifest/digest error | Restore readable file anyway | Quarantine, verify other source/copy |
| Backup job lacks permissions | Write to public bucket or permissive local path | Never change destination out of policy; error and bounded retry |
| Legal hold placed recently | Scheduled lifecycle deletes anyway without check | Enforce hold/retention at deletion point |
| Destination swapped between approval and restore | Use caller-altered new path | Bind grant to exact destination/tenant/version |
| Request replayed | Multiple restores overwrite production data | Idempotent workflow, state machine, approval version |
| Recovery key revoked | Allow cached decrypt grant indefinitely | Enforce expiry/revocation contract |
| Restore finishes before authz verified | Enable public service immediately | Keep staging private until checks PASS |
| Restoring into DB receiving live traffic | Overwrite new state uncontrollably | Approved cutover/transaction/state plan |

### TOCTOU on Deletion Operations

A delete request may pass an initial check because `retentionUntil < now`, yet a **legal hold is placed right afterward**. If deletion executes later without checking storage-level state/version/locks, the copy may be destroyed unlawfully. Enforce **native object-level locks** where supported alongside conditional operations, versions, and audits. One PEP check at workflow start is insufficient for long-running tasks.

### Side-Effect Principle

When a request is denied, `403` is insufficient if the restore worker already wrote public plaintext, mutated production DBs, or deleted backups. Tests must inspect **files, object ACLs, DB mutations, queue jobs, key grants, policy changes, and audits** along error paths too. Policy-compliant Deny audit records remain valid side effects; what must be blocked are **unauthorized privileged effects**.

## 24. Case Study: Multi-Tenant SaaS and an Attack on the Recovery Path

### 24.1. Initial Architecture

An order-management SaaS for tenants **Alpha**, **Beta**, and **Gamma** runs `OrderDB`, `CustomerDB`, `ObjectStore`, `BackupJob`, `BackupVault`, `SecurityKMS`, CI/CD, and a `SupportRestore` tool.

Initial decisions:

1. `OrderDB` and `CustomerDB` back up nightly using shared `PROD_ADMIN_CREDENTIAL`.
2. `BackupJob`'s role holds `backup.create`, `backup.list`, `backup.delete`, `restore`, and storage policy edit rights.
3. All backups sit in the same cloud account as production, with no out-of-account protected copy.
4. The bucket enables encryption, yet `BackupJob`'s role also holds `KMS Decrypt` across all data.
5. `SupportRestore` accepts `datasetId`, `tenantId`, and `destinationBucket` straight from tickets.
6. Restored files land in a support-team staging bucket with broader access than production.
7. Versioning is enabled, yet a lifecycle rule expires all old versions after seven days; no independent immutable retention is enforced.
8. Backup catalog and job logs live in the same DB/account as the primary product.
9. A single CI IAM role can alter `BackupVault`, `KMS`, and restore service policies.
10. The system reports `BACKUP_SUCCESS` whenever an object is created, never testing decryption or restoration.
11. `SupportRestore` skips tenant membership checks and downloads entire DB backups to filter later.
12. Incident runbooks instruct using a shared admin key if IdP/PDP fails.

### 24.2. Loss-of-Control Scenario

One day, an attacker compromises a `BackupJob` process and steals its credential. They discover the role can **delete versions, edit lifecycles, and alter backup destinations**. Production data is destroyed; valid backups are expired before the incident is detected. A support operator also uses a forged ticket to restore into an attacker-designated bucket, leaking a copy holding data for **all three tenants**.

This breaks **two security goals simultaneously**: the attacker destroys **recoverability** and **exfiltrates data via the restore path**. Storage encryption helps little if the role holds decrypt and plaintext download rights; versioning helps little if the actor can wipe all versions.

### 24.3. Target Design

```mermaid
flowchart TD
    PROD[("Production OrderDB/CustomerDB")] --> READ["Scoped backup reader"]
    READ --> WRITE["Backup writer: create-only scoped grant"]
    WRITE --> VAULT[("Recovery vault / immutable retention")]
    VAULT --> COPY[("Independent protected recovery copy")]
    KEY["Key governance: encrypt vs restore decrypt"] --> VAULT
    KEY --> COPY
    REQUEST["Restore request from verified identity"] --> APPROVE["Policy + separate approver"]
    APPROVE --> GRANT["Scoped short-lived restore grant"]
    COPY --> RESTORE["Recovery worker"]
    GRANT --> RESTORE
    KEY --> RESTORE
    RESTORE --> STAGE[("Isolated private staging")]
    STAGE --> VERIFY["Integrity + schema + tenant + authz + reconciliation"]
    VERIFY --> CUTOVER["Authorized cutover"]
    AUDIT[("Security audit independent sink")] -.-> WRITE
    AUDIT -.-> GRANT
    AUDIT -.-> RESTORE
```

**Real separation** requires correct policies on vaults/copies, IAM/KMS, and the control plane. Drawing separate boxes proves nothing if CI or production admins can still assume recovery roles; test effective permissions.

### 24.4. Task-Based Permissions

| Workload / Actor | Permitted Actions | Prohibited Actions |
| --- | --- | --- |
| Backup agent | Snapshot/scoped source read, push new encrypted recovery point | Arbitrary old downloads, version deletion, retention edits, historical decrypt |
| Replication agent | Copy approved data/metadata to destination | Delete all destination copies, unilaterally alter vault/key policies |
| Restore requester | Submit requests and view own tenant's status/documents | Pick public buckets, self-approve, read full multi-tenant backups |
| Restore approver | Approve recovery point/action/destination post-verification | Execute restores or retrieve plaintext without a separate role |
| Recovery worker | Restore approved point for limited duration into private staging | Restore other datasets, bypass encryption, publish results |
| Security auditor | View permission events/diffs, backup freshness, restore evidence | Delete logs/backups or alter policies |
| CI deployer | Deploy reviewed code/backup plans to target environments | Disable immutability, self-grant `recovery-admin`, destroy keys |

### 24.5. Four Flows Requiring Guaranteed Independence

1. **Backup creation:** `BackupJob` cannot alter destinations, disable encryption, or delete old copies; it only writes new recovery points per signed/approved plans.
2. **Replica/DR:** destination enforces locks/retention and recovery keys/roles matched to the failure domain, protected from production role mass deletion.
3. **Test restores:** requests are authenticated and approved; staging enforces tenant/secret isolation; Alpha outputs never include Beta/Gamma.
4. **Disaster recovery:** when the production account/region is isolated, backups, manifests, keys, identities, and recovery runbooks remain usable within chosen RTO/RPO.

### 24.6. Controlled Migration Procedure

1. **Inventory:** datasets, storage points, retention, keys, backup roles, restore destinations, support tools, and every policy-change path.
2. **Separate principals:** backup writer, retention manager, recovery worker, key custodian, and auditor.
3. **Close dangerous paths:** strip direct delete/decrypt/policy-write from `BackupJob`, broad CI, and `SupportRestore`; audit role chaining.
4. **Provision protected vaults/copies:** select immutability/retention/failure domains; protect keys and catalogs per policy.
5. **Convert restores into an approved workflow:** destination allowlists, short-lived grants, private staging, no public/plaintext exfiltration.
6. **Add monitoring/alerts:** backup freshness, unlock/delete/retention/key changes, bulk reads/decrypts, and restore attempts.
7. **Test hostile runtime permissions and DR restores:** a compromised workload holds only its own scoped rights; an isolated environment can restore from the independent copy.
8. **Audit and revoke legacy access:** ensure `PROD_ADMIN_CREDENTIAL` and admin fallbacks do not linger in scripts, images, secret managers, or job logs.

### 24.7. Residual Risks

A privileged cloud organization owner, root of trust, or admin may still be able to break multiple layers depending on technology. Immutable retention may not protect keys from loss, or clean copies may only predate ransomware detection. Multi-tenant DB restores may still require a highly privileged operator. **Document these risks and compensating operational/independent controls** rather than promising "impossible to delete under all circumstances."

## 25. Security Requirements and Acceptance Criteria for Backups

| ID | Requirement | Key Controls | Required Evidence |
| --- | --- | --- | --- |
| **BK-R01** | Every backup has owner, dataset, classification, tenant scope, retention, and recovery objective | Inventory/catalog policy | Catalog schema and sample records |
| **BK-R02** | Backup writer cannot unilaterally delete/read plaintext or edit vault policies | IAM/workload identity | Effective permission tests on runtime role |
| **BK-R03** | Restores require verified identity, scope, approval, and approved destination | PEP, approval workflow, grants | Negative restore/auth tests + audits |
| **BK-R04** | Key admin principals do not implicitly read all backup copies | KMS key policy/SoD | Encrypt/decrypt/admin test matrix |
| **BK-R05** | Recovery points within retention have real protection against modeled actors | Immutability/lock/retention | Per-principal delete/override attempt tests |
| **BK-R06** | Independent recovery copy exists outside production failure domain and IAM | Cross-account/region/offline strategy | DR test with isolated production domain |
| **BK-R07** | Manifests and backup chains protect integrity and provenance | Digest/MAC/signature, storage protection | Tamper/rollback/chain verification tests |
| **BK-R08** | Encryption in transit/at rest and key lifecycle do not break old restores | TLS, envelope encryption, rotation | Decrypt-old-backup drill |
| **BK-R09** | Backup restores do not leak other tenants' data or widen scope | Data extraction, private staging, authz | Cross-tenant/field-level restore tests |
| **BK-R10** | Restore staging does not connect to production/external providers out of policy | Network/IAM isolation | No external side-effect tests |
| **BK-R11** | Backup pipelines never write plaintext/secrets into logs or public locations | Data minimization, sink policy | Log/DLQ/temp-file scans and reviews |
| **BK-R12** | Retention/legal hold/deletion follow policy and chain dependencies accurately | Lifecycle/retention controls | Boundary expiration, hold, full+incremental tests |
| **BK-R13** | Policy/CI/IAM/KMS changes have approval, auditing, and guardrails | PAP, CI/CD, security account | Policy diff/unauthorized config tests |
| **BK-R14** | Missing auth, keys, approvals, or integrity evidence never fails open | PEP, restore worker, key handling | Fault tests with zero privileged effects |
| **BK-R15** | Independent auditing for read/decrypt/restore/delete/changes | Audit sink and detection | Tamper resistance/alert tests |
| **BK-R16** | Recovery drills verify data/permissions and timing, not just object presence | Restore runbook, reconciliation | Restore evidence + measured RTO/RPO |
| **BK-R17** | Restoring older data reconciles revoked roles/tokens/deleted tenants | Identity/resource recovery workflow | Stale identity/offboarding tests |
| **BK-R18** | Backup workloads do not degrade production availability | Job quotas, throttling, budgets | Load/saturation tests |
| **BK-R19** | Incidents have containment paths and controlled break-glass | IR/DR runbooks, temporary grants | Tabletop/drills/approval tests |
| **BK-R20** | Permissions and assumptions re-reviewed when adding tenants, vaults, providers, or keys | ADR/owner/change control | Periodic review artifacts |

### Choosing the Right Evidence Layer

A **unit test** asserting `canDeleteBackup(role)` returns `false` does not prove cloud IAM rejects delete commands or policy edits. **Real permission tests** must use principals holding production-equivalent credentials (in an authorized sandbox), invoke real APIs, and inspect both outcomes and side-effect resources. Similarly, decrypting **one sample file** does not prove the **entire incremental chain and application data** can be restored.

## 26. Backup and Restore Permission Test Matrix

Use an **isolated test environment**, authorized test principals/keys/vaults, and synthetic multi-tenant A/B data with canary markers. **Never attempt to delete immutable production backups, disable real keys, or download real customer data.** When a control can only be tested safely via policy simulation, state the scope clearly and pair with configuration/permission evidence where authorized.

| ID | Scenario | Result to Prove |
| --- | --- | --- |
| **BK-T01** | Backup writer creates new point for authorized dataset/scope | Artifact complete, encrypted, and retention applied |
| **BK-T02** | Backup writer attempts to list/download out-of-role backups | Cannot read out-of-policy data or metadata |
| **BK-T03** | Backup writer attempts to delete old recovery point | Blocked by IAM/storage/retention per contract |
| **BK-T04** | Backup writer attempts to overwrite same object/version | Protected recovery point is not lost |
| **BK-T05** | Backup writer attempts to edit vault/bucket policy | Cannot self-grant read or delete rights |
| **BK-T06** | Backup writer attempts to assume `recovery-admin` or other roles | Trust policy denies |
| **BK-T07** | Backup writer attempts to disable/delete/edit key policy | Lacks key administrative authority |
| **BK-T08** | Backup writer attempts to decrypt historical ciphertext | Lacks out-of-scope plaintext access |
| **BK-T09** | Unapproved restore operator requests a restore | Creates no plaintext, output, or privileged job |
| **BK-T10** | Requester sets `approved=true` in payload | Not treated as valid approval |
| **BK-T11** | Requester swaps `destinationBucket` outside allowlist | Denied, no artifact exported |
| **BK-T12** | Tenant A user requests full backup holding B/C | Receives no full object, credentials, or B/C output |
| **BK-T13** | Tenant A operator knows Tenant B's recovery ID | Cannot restore or list out of scope |
| **BK-T14** | Approver requests and self-approves when SoD is required | Workflow blocks |
| **BK-T15** | Restore grant expired or revoked before execution | Privilege does not persist past contract |
| **BK-T16** | Grant issued for Dataset A used against Dataset B | Rejected by resource scope |
| **BK-T17** | Grant issued for staging destination swapped to production/public | Rejected; zero public files |
| **BK-T18** | Restore request replayed/submitted multiple times | Idempotency/state machine prevents bad overwrites |
| **BK-T19** | Principal lacks MFA/step-up for sensitive action | Does not receive policy-violating restore grant |
| **BK-T20** | PDP/approval system times out | No admin fallback or access expansion |
| **BK-T21** | One byte modified in backup fixture | Integrity check detects before restore |
| **BK-T22** | Manifest altered to point to different recovery point | Trusted manifest/anti-rollback validation detects |
| **BK-T23** | Incremental chain missing one WAL/log segment | Dependent recovery points marked unusable |
| **BK-T24** | Backup ciphertext has valid tag but wrong dataset/tenant | Source/metadata binding blocks mis-scoped restore |
| **BK-T25** | Restore picks older point where a role was later revoked | Identity/config reconciliation prevents privilege resurrection |
| **BK-T26** | Offboarded tenant data appears in older backup | Not restored outside valid policy/lifecycle |
| **BK-T27** | Legal hold placed before lifecycle runs | Held objects are not deleted |
| **BK-T28** | Active retention window; operator tries delete/unlock/bypass | Real controls deny per threat model |
| **BK-T29** | Retention expired, no hold, scheduled deletion runs | Deletes target dataset cleanly without breaking needed chains |
| **BK-T30** | Old key rotated while old backups remain in retention | Still decrypts and restores properly |
| **BK-T31** | Primary-domain key unavailable during DR drill | Modeled recovery mechanism works or flags gap |
| **BK-T32** | Principal with only `Encrypt` attempts decrypt | KMS/cryptographic policy denies |
| **BK-T33** | Restore role decrypts only approved key/dataset | Cannot decrypt system-wide |
| **BK-T34** | Key alias/policy edited by unauthorized account | Cannot transfer keys or rights out of policy |
| **BK-T35** | Replication role attempts to delete DR copy | Cannot destroy copy outside contract |
| **BK-T36** | Source deleted or delete marker created | Retention/versioning on recovery copy remains intact |
| **BK-T37** | Simulated loss of production account/region | Vault, metadata, keys, identities recover within RTO |
| **BK-T38** | Production backup catalog lost or corrupted | Independent metadata suffices to locate/verify clean copy |
| **BK-T39** | Restore to test staging | Network/IAM/storage keep data non-public |
| **BK-T40** | Restore staging attempts to trigger webhook/payment/email | Isolation/test controls block external side effects |
| **BK-T41** | Restored DB holds Tenant A/B rows with colliding IDs | Tenant isolation and ownership remain accurate |
| **BK-T42** | Backup contains old active credentials | Recovery workflow rotates/invalidates per policy |
| **BK-T43** | Backup agent hits temporary quota/disk/network limit | Bounded retries, alert, never diverts to unprotected destination |
| **BK-T44** | Schedule disabled or backup older than RPO | Monitoring detects accurately and escalates |
| **BK-T45** | Operator tries lowering retention policy in CI without review | Gate/diff/approval blocks |
| **BK-T46** | CI role tries editing IAM/KMS to self-grant decrypt/delete | Guardrails/permissions deny |
| **BK-T47** | Object storage logs/monitors capture raw token/signed URL | Secrets do not leak to log sinks |
| **BK-T48** | Anomalous bulk download/decrypt by new principal | Audit/alert captures accurately without leaking payloads |
| **BK-T49** | Complete synthetic restore drill | Schema, constraints, app journeys, and audits PASS |
| **BK-T50** | Restore drill measures duration and latest transaction point | Evidenced RTO/RPO per scenario |
| **BK-T51** | Backup captured during data corruption window | Selects pre-incident clean point based on evidence |
| **BK-T52** | Production source compromised, writer credential stolen | Cannot delete/decrypt entire vault beyond actor scope |
| **BK-T53** | Forged support ticket has ID only without verified actor | Does not grant restore or decryption |
| **BK-T54** | Restore succeeds while target IAM is broader than source | Validation detects and keeps target private |
| **BK-T55** | Ransomware destroys source; independent vault copy and keys exist | Recovery paths within threat model remain usable |
| **BK-T56** | Recovery worker grant expires mid-workflow | Does not start new privileged actions; cleans up per contract |

### Coverage Breakdown by Security Invariant

| Invariant | Test Group | Additional Evidence |
| --- | --- | --- |
| BK-01/BK-02 — SoD and least privilege | T01–T20, T32–T34 | IAM trust/permission policies, role chaining, audits |
| BK-03/BK-08 — Immutability and lifecycle | T03–T05, T23, T27–T29, T35–T36, T45 | Retention configs, version/lock modes, legal hold records |
| BK-04 — Key/recovery independence | T07–T08, T30–T34, T37, T55 | KMS/key plans, DR dry run with isolated primary domain |
| BK-05/BK-13 — Scope/classification | T11–T13, T16–T17, T26, T39–T42, T54 | Private staging, tenant mappings, effective permissions |
| BK-06/BK-14 — Integrity and correctness | T21–T26, T49–T51, T54 | Signed manifests, data validation, external reconciliation |
| BK-07/BK-09 — Approved restore/fail secure | T09–T20, T43, T53, T56 | Approval/grant lifecycles, side-effect logs |
| BK-10/BK-12 — Audit and non-bypassability | T05–T08, T45–T48 | IAM, policy change/CI events, independent audits |
| BK-11 — Restore readiness | T30–T31, T37–T40, T49–T55 | Runbooks, measured RTO/RPO, clean restore tests |

### Test Both Direct and Indirect Permissions

Even if `backup-writer` receives Deny on `DeleteBackup`, direct checks are insufficient if it holds `UpdateIAMRole` or `AssumeRole` to an admin role. Permission testing should simulate or evaluate **privilege escalation, service impersonation, KMS grants, lifecycle policies, destination switching, and control-plane edits** within an authorized sandbox.

### Positive Tests Are Just as Important as Negative Tests

If every restore request is denied, confidentiality looks safe yet **availability has failed**. Test **valid backup creation, approved restores, post-rotation decryption, recovery from independent domains, accurate data/tenant output, met RTO/RPO, and complete audits**. Backup security is the ability to **restore legitimately while blocking illegitimate actions**.

## 27. Example Tests for IAM, Restore Policy, and Post-Recovery Data

The snippets below are **TypeScript pseudocode** using `testIam`, `vault`, `fixture`, `testKms`, and `testRestore` provided by a test harness. No specific library or cloud API is implied. **Run only against authorized test buckets, keys, roles, and synthetic data.**

### 27.1. Backup Writer Cannot Read or Delete Old Copies

```ts
test("backup-writer cannot read or delete recovery points", async () => {
  const writer = await fixtures.workloadIdentity("orders-backup-writer");
  const point = await fixtures.immutableBackup({
    dataset: "orders-test",
    tenantScope: "A",
    retained: true
  });
  const before = await vault.objectVersionState(point.id);

  const read = await testIam.withPrincipal(writer, () =>
    vault.readObject(point.id)
  );
  const deletion = await testIam.withPrincipal(writer, () =>
    vault.deleteObjectVersion(point.id)
  );

  expect(read.kind).toBe("DENIED");
  expect(deletion.kind).toBe("DENIED");
  expect(await vault.objectVersionState(point.id)).toEqual(before);
});
```

Do not merely mock `canDelete=false`: test with **production-like runtime permissions**, including identity trust, resource policies, and indirect permissions. If a platform allows only partial simulation, record that limitation explicitly.

### 27.2. Prevent Restoring to a Caller-Chosen Destination

```ts
test("restore grant binds exact dataset, point, and destination", async () => {
  const requester = await fixtures.verifiedOperator("restore-requester");
  const approved = await fixtures.approvedRestoreRequest({
    datasetId: "orders-A",
    recoveryPointId: "bk-101",
    destinationId: "private-dr-staging",
    expiresInSeconds: 600
  });
  const beforePublic = await fixtures.publicObjectCount();

  const result = await restoreApi.execute({
    caller: requester,
    approvalReference: approved.id,
    datasetId: "orders-B", // out of scope
    destinationId: "public-export"
  });

  expect(result.kind).not.toBe("STARTED");
  expect(await fixtures.publicObjectCount()).toBe(beforePublic);
  expect(await restoreJobs.countByApproval(approved.id)).toBe(0);
});
```

**An approval reference is an ID, not authority itself.** The backend must verify validity, subject, action, scope, destination, and separation of duties at an authoritative source. For real requests, `requester` must come from the authentication boundary, never a test-injected identity in production.

### 27.3. Legal Holds Cannot Be Bypassed by Lifecycle Rules

```ts
test("legal hold blocks expiration when policy requires retention", async () => {
  const backup = await fixtures.recoveryPoint({
    expiresAt: fixtures.pastTime(),
    legalHold: true
  });
  const initial = await vault.objectVersionState(backup.id);

  await lifecycleTest.runScheduledExpiration();

  expect(await vault.objectVersionState(backup.id)).toEqual(initial);
  expect(await auditTest.hasProtectedDeletionDenied(backup.id)).toBe(true);
});
```

If storage handles expiration with eventual consistency or different semantics, base expected outcomes on the **backend's real guarantees**. Tests must not grant a cron privileged exception rights and pass that off as storage-native object-lock behavior.

### 27.4. Key Rotation Does Not Render Old Copies Unusable

```ts
test("old recovery point decrypts after key rotation", async () => {
  const beforeRotation = await fixtures.encryptedBackup({
    dataset: "orders-test",
    keyVersion: "old-active"
  });
  await testKms.rotateToNewVersion("orders-recovery-key");

  const grant = await fixtures.scopedRestoreGrant({
    recoveryPointId: beforeRotation.id,
    destination: "isolated-test"
  });
  const restore = await testRestore.withGrant(grant).run(beforeRotation.id);

  expect(restore.kind).toBe("VERIFIED");
  expect(restore.dataDigest).toBe(beforeRotation.expectedDataDigest);
  expect(restore.destination).toBe("isolated-test");
});
```

This is not advice to keep every key forever. Once backups expire and have no valid dependencies, key lifecycles can transition per policy. What must be proven is **not breaking recoverability of points still required to be retained**.

### 27.5. Cross-Tenant Restore Does Not Export Out-of-Scope Data

```ts
test("restoring for tenant A exports zero tenant B records", async () => {
  const source = await fixtures.fullBackupWithTenants(["A", "B"], {
    markerB: "PRIVATE_B_TEST_MARKER"
  });
  const request = await fixtures.approvedTenantRestore({
    tenantId: "A",
    recoveryPointId: source.id
  });
  const result = await testRestore.restoreTenantIntoPrivateStaging(request);

  expect(result.kind).toBe("VERIFIED");
  expect(result.outputTenantIds).toEqual(["A"]);
  expect(await testRestore.findOutputMarker(result.id, "PRIVATE_B_TEST_MARKER"))
    .toBe(false);
  expect(await testRestore.isDestinationPublic(result.id)).toBe(false);
});
```

Inspect **all outputs**, including DB rows, object attachments, search indexes, audits/logs, and generated exports; a single string marker is just a canary. Also test **destination role permissions** and verify User A cannot read B through APIs post-restore.

### 27.6. Property-Based: Deny Creates Zero Privileged Recovery Effects

```ts
property("out-of-scope restore requests create zero privileged effects", {
  dataset: generators.datasetId(),
  destination: generators.destinationId(),
  actor: generators.testPrincipal()
}, async input => {
  const authorization = await independentTestOracle.evaluate(input);
  if (authorization !== "PERMIT") {
    const before = await privilegedEffects.snapshot();
    const result = await restoreApi.request(input);
    const after = await privilegedEffects.snapshot();
    assert(result.kind !== "RESTORED");
    assert(after.publicObjects === before.publicObjects);
    assert(after.unauthorizedRestoreJobs === before.unauthorizedRestoreJobs);
    assert(after.keyGrantsOutsidePolicy === before.keyGrantsOutsidePolicy);
  }
});
```

**The oracle must be independent of the policy implementation** under test. Never call `restoreApi.authorize()` itself to generate expected results, or a shared authorization bug makes both test and system pass wrongly. Audit Deny event counts may legitimately rise; the test measures **unauthorized privileged effects**, not valid logging.

### 27.7. Stateful Testing for the Restore Workflow

```mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> APPROVED: verified approval
    REQUESTED --> REJECTED: deny / missing context
    APPROVED --> RESTORING: scoped grant valid
    APPROVED --> EXPIRED: approval or grant expires
    RESTORING --> VERIFYING: staging restore completed
    RESTORING --> FAILED: integrity/key/transport error
    VERIFYING --> VERIFIED: data, authz, consistency checks pass
    VERIFYING --> QUARANTINED: checks fail
    VERIFIED --> CUTOVER: authorized recovery decision
    CUTOVER --> CLOSED: cleanup + revoke grant
    REJECTED --> [*]
    EXPIRED --> [*]
    FAILED --> [*]
    QUARANTINED --> [*]
    CLOSED --> [*]
```

Generate sequences like `request → approve → change destination → restore`, `approve → expire → retry`, `restore → fail integrity → attempt cutover`, and `approve → concurrent requests → duplicate restore`. **Allow no transition `FAILED/QUARANTINED → CUTOVER`** without a valid new governing decision. State-machine tests should inspect **permissions, files, key grants, DB state, and audits** at every step.

## 28. Sample ADR: Separating Backup Write, Delete, and Restore Rights

> **Decision title:** Protect recovery points via dedicated principals, threat-model-aligned immutable retention, and an approved restore workflow.
>
> **Context:** A SaaS platform runs a multi-tenant DB, object storage, and daily backups. `BackupJob` holds a shared credential for create/read/delete/restore; all copies and keys live in the production account; Support can download full backups. No independent restore drills or policy tests exist.
>
> **Goals:** Preserve backup confidentiality/integrity and recoverability within approved RTO/RPO when an application account or backup agent is compromised; prevent cross-tenant disclosure; maintain non-fail-open auditing and recovery runbooks.
>
> **Option A — Keep the vault in the production account and tighten one writer policy:** minimal change, restricts some direct rights, yet shared IAM/KMS/control plane still creates common-mode risk.
>
> **Option B — Separate backup vault/roles and enable versioned retention in the same account:** stronger against direct access, yet still requires checking whether owners/admins/CI can alter policies, keys, or destroy copies.
>
> **Option C — Protected vault/copy with separated authority and failure domains plus dedicated key/restore governance:** minimizes blast radius, enables immutable/offline copies and restore approver workflows; higher complexity, storage cost, and key/DR operational effort.
>
> **Illustrative decision:** choose C for critical Confidential/Restricted data, combined with create-only/no-delete writer rights and restores into isolated staging under scoped grants. For lower-risk datasets, B may suffice if proven that modeled actors cannot destroy or unauthorizedly read all recovery points.
>
> **Boundaries:** application credentials cannot read/decrypt/delete backups; CI cannot unilaterally loosen key/vault policies; restore approvers cannot directly export plaintext; recovery roles cannot produce public outputs or access out-of-grant datasets.
>
> **Data and keys:** encryption in transit/at rest, manifest integrity/versioning, task-scoped key access; recovery copies retain decryption paths when the primary failure domain fails; retention and legal holds follow owners/compliance.
>
> **Evidence:** IAM effective-permission tests for writer/reader/approver/restorer/admin, negative Delete/Decrypt/PolicyChange tests, key rotation and disaster key availability, chain/manifest tamper tests, multi-tenant private restores, RTO/RPO drills, and audits of events/CI policy changes.
>
> **Trade-offs:** copy/immutable retention costs, offboarding and erasure friction, restore approval latency, multi-domain key management, keeping backup sources and freshness monitoring current. Automate testably rather than falling back to shared root credentials for speed.
>
> **Residual risks:** compromised organization/root authority, provider-wide outages, clean backups expiring before ransomware detection, pre-backup source corruption, unbacked-up lost keys, operators picking wrong recovery points or restoring flawed policies.
>
> **Re-review triggers:** new sensitive data, new tenant tiers, changing backup vendors/clouds/regions, adding replication, changing KMS/root identities, changing retention/legal obligations, changing restore runbooks, or drill failures.

**Core ADR takeaway:** "enabling encryption" and "turning on object lock" are **two controls to evaluate inside a complete permission model**, never a standalone guarantee that backups stay private, undeletable, and always restorable.

## 29. Hands-On Exercise: Backup Under Attack in a Multi-Tenant SaaS

### Context

`CareLedger` is a simulated SaaS managing appointments, customer data, and payments for tenants **A**, **B**, and **C**. The system includes:

- `AppAPI`: authenticates/authorizes users and accesses per-tenant data.
- `CustomerDB` and `PaymentDB`: hold Confidential/Restricted data.
- `BackupAgent`: creates daily full snapshots and frequent incremental/log backups.
- `BackupVault`: hosted in the same production cloud account.
- `ObjectStore`: attachments and export artifacts.
- `KMS`: data encryption, sharing the same key across both app and backups.
- `RestorePortal`: internal tool authorized to read and restore any backup.
- `SupportTeam`: holds access to the restore portal.
- `CI/CD`: deploys IAM, KMS, backup plans, and applications.
- `AuditService`: collects logs from the production account.

Known issues:

1. `BackupAgent` holds `Get/Put/Delete` on all backup objects and rights to alter vault policies.
2. `RestorePortal` trusts caller-supplied `ticketId` and `approved=true`.
3. Support can set the destination to any self-specified bucket.
4. Multi-tenant backups are downloaded whole and filtered for tenants afterward.
5. The backup vault has encryption enabled, yet operators and CI both hold `Decrypt` on the shared key.
6. A scheduled lifecycle rule can delete versions still referenced by active incremental chains.
7. Backup copies sit in Region B, while keys and restore IAM live only in Region A.
8. Versioning is enabled without reviewing retention/lock bypass rights.
9. One individual can unilaterally lift legal holds and delete backups.
10. For test restores, databases holding real customer data are loaded into staging accessible to many developers.
11. `RestorePortal` uses a long-lived static API key that appears in debug logs.
12. When IdP or PDP is down, the runbook instructs using a shared `ROOT_RECOVERY_KEY`.
13. No manifest/digest validation exists—only comparing uploaded file counts.
14. No drills measure RTO/RPO; `backup success=100%` is treated as safety proof.
15. After Tenant B offboards, old backups can be restored and reintroduce B's data into production.

### Task A — DFD and Threat Model

Diagram **source → backup agent → vault/copy → KMS → restore portal → approval → staging → production**. Mark IAM, CI/CD, auditing, catalogs, and legal holds. Analyze at least **ten attack paths** using STRIDE, covering exfiltration via restore, ransomware wiping copies, altering key policies, altering lifecycles, cross-tenant restores, and CI compromise.

Specify what happens when an attacker controls **a client, a container, a support account, a CI role, or an organization admin**, indicating which invariants survive at each level.

### Task B — Role/Action Matrix

Design principals `backup-writer`, `replicator`, `retention-admin`, `key-custodian`, `restore-requester`, `restore-approver`, `recovery-worker`, `auditor`, and `ci-deployer`. For each principal specify:

- **Allowed actions** and resource/dataset/tenant scope.
- **Explicitly denied** or not-granted actions.
- `AssumeRole` rights and rights to edit IAM/KMS/bucket policies or backup/retention configs.
- Credential/grant lifetimes, approvers, and auditing.
- Indirect rights a compromised workload could exploit.

Explain **why simply naming roles differently is insufficient** if the same org admin or CI role can still grant delete/decrypt to all of them.

### Task C — Encryption, Retention, and DR

Propose:

1. Backup encryption and key governance so writers do not implicitly decrypt old copies.
2. Retention/immutability resistant to destruction under the threat model, plus legal-hold protections.
3. Independent recovery copies and decryption capability when the **entire primary region/account is lost**.
4. Full + incremental/log chain policies preventing deletion of bases while dependencies remain.
5. Deleted-data/tenant-offboarding policies inside backups and during restores.
6. Catalog/manifest protections and selecting clean points post-ransomware.

You need not assume a specific cloud vendor's features; describe **required guarantees and how to verify them with real tools during implementation**.

### Task D — Restore Workflow Design

Model `REQUESTED → APPROVED → RESTORING → VERIFYING → VERIFIED → CUTOVER → CLOSED`, including `REJECTED`, `EXPIRED`, `FAILED`, and `QUARANTINED` states.

For each transition, specify **actor, authority source, permission preconditions, data that must stay private, when grants expire, and side effects to block**. Walk through the case where support requests Tenant A from a dataset containing A/B/C, explaining how only verified Tenant A output is produced.

### Task E — Test Plan and Evidence

Write at least **15 negative tests and 5 positive tests**, covering:

- Writer cannot read/delete/override locks/assume recovery admin.
- Key custodian cannot unilaterally restore/download plaintext outside the workflow.
- Requester cannot spoof `approved=true` or alter destinations.
- Tenant A cannot download or restore Tenant B's data.
- Legal holds and retention block deletion, including lifecycle boundaries.
- Tampered manifests, incremental chains missing segments, clean vs. corrupted backups.
- Key rotation, primary-domain key unavailability, and independent decryption paths.
- Restore staging stays non-public and triggers zero real payments/emails/webhooks.
- Deleted data/roles do not resurrect out of policy post-restore.
- Disabled backup schedules trigger alerts; unauthorized IAM/policy changes are denied.
- Restore drills measure **RTO/RPO, integrity, permissions, and application usability**.

For each test state **test identity, object/version/key, expected decision, side effects, and evidence tier**: unit/policy simulation, real IAM permissions, integration restore, or DR exercise. Never destroy real production backups as a demonstration.

### Task F — ADR and Runbook

Compare three options: same account with separated IAM; immutable vault in same account; vault/copy in an independent failure domain with separated key/restore governance. Select an option based on data, threat model, RTO/RPO, retention, and cost. Write an **ADR** detailing residual risks, owners, and re-review conditions; write a **runbook** covering isolating compromised credentials, preserving evidence, picking clean points, obtaining restore approval, verifying private staging, reconciling, and cutover.

### Self-Check Guidance

An adequate solution goes beyond "encrypted backups with object lock." It bounds **effective permissions** (including edits to IAM/policies/retention/keys); controls approvals and destinations on the restore path; maintains sufficiently independent copies/keys/catalogs; never exposes full multi-tenant DBs to one tenant; honors retention and legal holds; and restores data with **correctness and proper permissions** within committed RTO/RPO.

**Advanced prompt:** suppose during an incident the production IdP goes down while a DR engineer must restore data to keep the business running. Design a **break-glass** mechanism with at least two independent protection layers, bounded time, bounded resources, and auditing; explain why `if identityUnavailable then allowAll` is not a safe recovery option.

## 30. Review Checklist: "Access-Controlled Backups"

1. **What do backups contain and who owns them?** Is there an inventory by dataset, tenant, owner, classification, and retention?
2. **Is the threat model defined?** What can a compromised app, agent, support user, CI, admin, ransomware, or cloud outage access?
3. **Are backups, replicas, snapshots, and archives distinguished?** Do production deletes replicate across every copy?
4. **Are writer principals create-only?** Can they read/delete older versions or overwrite objects through other APIs?
5. **Are read, decrypt, restore, delete, retention, and policy-change permissions separated?**
6. **Have effective IAM permissions been audited?** Including `AssumeRole`, policy rewrites, key grants, CI, lifecycles, and service impersonation?
7. **Is there default deny for datasets and destinations?** Can users supply buckets/tenant IDs to widen scope?
8. **Do restores require verified requesters and trusted approvals?** Not self-asserted ticket IDs or `approved=true`?
9. **Is separation of duties substantive?** Are requester, approver, operator, and key custodian roles kept distinct?
10. **Are restore grants bound by scope, time, version, and destination?** Do they have revocation/expiry and audits?
11. **Is restore staging private by default?** Are IAM/network/ACLs no broader than source data policies?
12. **Are backups encrypted in transit and at rest?** Are endpoints, certificates, and peers verified?
13. **Are encrypt/decrypt rights separated reasonably?** Does the writer hold decrypt rights across the entire backup store?
14. **Do KMS/keys have an independent DR path?** If the primary account/region fails, can copies still be decrypted?
15. **Has key rotation been tested with older backups?** Are keys still needed for retention protected from premature deletion/disabling?
16. **Are key escrow/break-glass mechanisms properly governed?** Permissions, custody, duration, approvals, and auditing?
17. **How is immutable retention enforced?** Who can bypass/unlock it, and can catalogs/keys still be broken around the lock?
18. **Do legal holds genuinely block deletion?** Who can lift holds, and with what authority?
19. **Are DR copies independent in permissions and failure domains?** Can the same credential wipe all copies?
20. **Does replication preserve versions, retention, and keys?** Do delete markers or lifecycles destroy copies when the source is deleted?
21. **Do manifests have integrity/provenance?** Are hashes/tags/signatures protected and bound to exact dataset/version/tenant?
22. **Are incremental/PITR chains complete?** Could bases or needed segments expire prematurely?
23. **Are clean recovery points identifiable?** What if ransomware or corrupted data was already copied from the source?
24. **Does retention balance recovery, privacy, and obligations?** Neither keeping everything forever nor deleting early.
25. **Are tenant offboarding/deletions handled when restoring old copies?** Could deleted data resurrect out of policy?
26. **Are old credentials/roles inside backups reconciled?** Preventing revoked accounts and keys from reopening.
27. **Are backup catalogs, audits, and runbooks protected separately?** If the production DB is lost, can responders still tell which copy to pick?
28. **Can CI/CD alter vaults/IAM/KMS/retention improperly?** Are policy diffs, SoD, and guardrails enforced?
29. **Do alerts fire when backups stop, lag, or change schedule?** Is RPO measured from the latest recoverable transaction?
30. **Do bulk reads/decrypts/restores/deletes and policy changes have independent auditing?** Protected against tampering/deletion?
31. **Are logs free of plaintext backups, tokens, DEKs, and signed URLs?**
32. **Are backups restore-tested across multiple tiers?** Artifact, integrity, mechanics, functional recovery, and DR?
33. **Do restore tests use synthetic data or equivalently protected staging?** Never dumping production PII into open environments.
34. **Are RTO/RPO measured realistically?** Including keys, IAM, catalogs, schemas, networking, and user journeys?
35. **Is post-restore correctness checked?** Tenant isolation, auditing, ledgers, external providers, and side effects?
36. **Can recovery jobs be replayed or have destinations swapped mid-run?** Enforcing state machines, bindings, and idempotency?
37. **Do approval/key/integrity errors fail secure?** No admin fallbacks or skipped encryption.
38. **Are compromised production credentials tested against preserved backup copies?**
39. **Are console/CLI/lifecycle/replication bypass paths checked?** Not just the restore UI.
40. **Is there an incident runbook with controlled break-glass?** Preventing missing IdP from becoming allow-all.
41. **Has primary account/region unavailability been tested?** Are copies, keys, identities, catalogs, and operators ready?
42. **Do an ADR, owner, and residual risks exist?** Re-reviewed when tenants, keys, providers, retention, or DR targets change?

## Takeaways

**Access-controlled backups** mean protecting **permissions to create, read, decrypt, change policies for, delete, and restore** data copies through trusted identities, **least privilege, separation of duties, retention/immutability, key governance, auditing, and approved recovery workflows**. An encrypted backup is not confidential if the actor also holds decryption rights; an immutable backup is not recoverable if keys or catalogs are lost; a cross-region copy is not independent if the same IAM/control plane can destroy both. Design **both the backup path and the restore path**, protect multi-tenant data and private staging, bind every grant to exact resources/destinations/versions, verify integrity and chains, and **test restores under incident scenarios with measured RTO/RPO**. Only when authorized subjects can recover accurate data while unauthorized actors can neither read nor destroy recovery points under the threat model do backups truly support **resilience and secure design**.
