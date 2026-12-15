# Backup access control

**Backup access control** defines **who or which component is permitted to create, read, download, decrypt, copy, restore, delete, and modify retention policies for backups**. For authentication systems, backups typically contain password hashes, salts, KDF parameters, account metadata, MFA state, reset/recovery tokens, and data that could aid account takeover if leaked or restored to the wrong point in time. Consequently, protecting backups is part of protecting the **entire password lifecycle**, not merely a storage operations task.

This lesson belongs to the **Backup and Recovery** chapter of the `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING` module. The module focuses on storing and verifying passwords securely against **offline guessing** threats, distinguishing one-way password hashing from reversible encryption, comparing **Argon2id, bcrypt, scrypt, and PBKDF2**, using per-password salts, tuning costs, upgrading hashes, and protecting the login flow. Backups multiply the places where password hashes exist: beyond the primary database, there are snapshots, dumps, WAL/binlogs, object storage, multi-region copies, vendor backups, and temporary restore environments.

> **Principle:** every backup containing password hashes must be treated as an **asset holding sensitive authentication data**. Apply least privilege, encryption, separation of read/decrypt/restore permissions, independent administrative domains for key protection, tamper-resistant auditing, and restore testing in isolated environments. A copy labeled "read-only", "immutable", or "encrypted" still requires proper access control.

## 1. Why are authentication database backups sensitive?

Applications should never store user passwords in plaintext. Instead, when creating or changing a password, the server derives a password hash using a KDF with a random salt:

```text
Plaintext password (exists only transiently during processing)
        |
        v
Argon2id / bcrypt / scrypt / PBKDF2
        + unique salt from CSPRNG
        + cost/parameters
        |
        v
Encoded password hash + metadata
        |
        v
Primary database
        |
        +--> Snapshot / dump
        +--> WAL / binlog / PITR archive
        +--> Read replica / region copy
        +--> Object storage / backup vendor
        +--> Restore staging / DR environment
```

A password hash is **not plaintext**, yet neither is it public data. If an attacker obtains hashes and metadata, they can test password candidates on their own hardware without calling the login API. Salts prevent identical passwords across records from producing identical hashes and defeat some precomputation attacks; KDF costs increase CPU/RAM work per guess. **Application-level rate limiting does not slow down guessing against a stolen backup.**

### What can reside inside a backup

| Data | Why is it sensitive? | Protection |
| --- | --- | --- |
| **Password hash** Argon2id/bcrypt/scrypt/PBKDF2 | Subject to offline guessing | Restrict read access, encrypt backups, audit exports/restores |
| **Salt and KDF parameters** | Help the verifier reproduce derivation; usually non-secret but paired with hashes | Preserve integrity, do not publish full records |
| **Username/email/account metadata** | Enables targeting, credential stuffing, phishing | Classify data, restrict fields and readers |
| **MFA seed/recovery code digest** | Directly tied to authentication factors | Separate encryption/secret store, narrow access, one-time state |
| **Password reset token/session data** | Valid tokens may grant access | Avoid storing plaintext tokens, protect TTL/consume state |
| **Pepper or secret key** | Exposure can affect many accounts | Do not mix into DB backups; manage via KMS/HSM/secret manager |
| **Credential version/revocation state** | Needed to determine whether passwords/sessions were revoked | Consistent backup, point-in-time recovery, and reconciliation |
| **WAL/binlog/CDC** | May contain old/new password record values | Separate permissions, encryption, retention, and auditing like primary backups |

**Distinguishing salt and pepper:** salts are typically non-secret and stored alongside hashes for verifier reuse; a pepper is a server-side secret (when the architecture uses one) that must be protected independently. Never embed raw peppers in database dumps just to "restore everything from a single file."

## 2. Threat model: who can steal or alter backups?

External attackers are not the only risk. Backups often traverse more service accounts and operations teams than the production database itself.

| Actor/incident | Potential impact | Required control |
| --- | --- | --- |
| Attacker compromises cloud account | List/download/delete snapshots, alter retention, wipe copies | Strong MFA, least-privilege IAM, organization guardrails, immutable copies |
| Staff with overly broad ops permissions | Read or export credential data beyond job scope | Separation of duties, JIT access, approvals, auditing |
| Ransomware compromises production credentials | Delete online backups or encrypt copies | Separate backup account, immutable/WORM, offline/isolated copies |
| Compromised backup vendor/support account | Access or restore customer data | Contracts, tenant isolation, encryption/key ownership, access reviews |
| Leaked presigned URL / download link | Parties without direct IAM can still download backups | Short TTL, specific object scope, logging and revocation |
| Attacker tampers with backup/manifest | Restore forged data, drop recent records, or downgrade credential state | Integrity verification, signed manifests, immutable audits |
| Insider with log-deletion rights | Conceal unauthorized exports or restores | Audit sink in separate account/role, tamper-resistant retention |
| Restoring an old snapshot by mistake | Reintroduce old password hashes, disabled accounts, or consumed tokens | Restore staging, WAL/PITR, reconciliation, and credential version checks |
| KMS key deleted / access lost | Unable to decrypt backups during DR | Key lifecycle, key backup/recovery plan, periodic testing |

**The threat model must cover confidentiality, integrity, and availability**:

- *Confidentiality:* who can read/download/decrypt backups?
- *Integrity:* who can alter objects, manifests, retention, or restored contents?
- *Availability:* who can delete, lock, lose keys to, or destroy copies needed for DR?

A policy stating "backups are encrypted" only addresses part of confidentiality at rest. It does not specify who can pull ciphertext, who can call KMS decrypt, who can shorten retention, or who can restore stale data.

## 3. Separating permissions: create, read, decrypt, restore, and delete

Never bundle all backup actions under a single `backup_admin` permission. Each action carries distinct impact and should be separated by role.

| Action | Meaning | Recommended permission scope |
| --- | --- | --- |
| **Create/write backup** | Create snapshots, dumps, archives, or upload objects | Backup writer/service identity |
| **List metadata** | View names, timestamps, sizes, job statuses | Narrowly scoped backup operator |
| **Read/download object** | Retrieve ciphertext or backup payloads | Task-scoped restore operator |
| **Decrypt/use key** | Decrypt backup contents | Dedicated KMS decrypt role, JIT/approval |
| **Restore** | Write data from backup into an environment | Restore operator + target DB role |
| **Delete/expire** | Delete objects or alter retention | Retention administrator, dual control |
| **Change lifecycle/Object Lock** | Set or remove immutability policies | Independent security/storage administrator |
| **Audit/read logs** | Investigate who did what | Auditor/security role without default decrypt rights |
| **Manage keys/policies** | Create/rotate/disable KMS keys and policies | Dedicated key administrator |

### Principle of separation of duties

A single person or service identity should not by default simultaneously:

1. Create backups;
2. Download and decrypt all backups;
3. Delete copies or alter retention;
4. Manage decryption keys;
5. Delete audit logs recording those actions.

Separating permissions limits blast radius if a credential leaks or an insider abuses privileges. **Separation of duties does not necessarily require proliferation of sub-accounts**; task-scoped roles, short-lived sessions, approvals, and resource scoping can achieve it.

### Example permission matrix

| Role | Create | List metadata | Download | Decrypt | Restore | Delete/retention | Read audit |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Backup service | Yes, scoped bucket/prefix | Limited | No | No, or client-side encrypt only | No | No | No |
| Backup operator | Per job | Yes | Not by default | No | No | No | Scoped |
| Restore operator | No | Yes | Yes, per case | Via approval/KMS role | Yes on designated staging/target | No | Yes |
| Key administrator | No | Key metadata | No | Manages policy, does not auto-read DB | No | Manages key lifecycle | Yes |
| Retention administrator | No | Yes | No | No | No | Yes, dual control | Yes |
| Security auditor | No | Yes | Not by default | Not by default | No | No | Yes, read-only |
| Application runtime | No | No | No | No | No | No | No |

This matrix is a **reference template** that must be tailored to real architectures and responsibilities. A backup service may need database read access to take a snapshot, but that does not justify permissions to download all stored backups or decrypt historical archives.

## 4. Least privilege for backup services and operators

Least privilege means each identity gets only the **permissions, resources, time window, and data scope required for its task**.

### For service identities

- Use a dedicated identity for backup jobs, never a DB superuser or cloud administrator credential.
- Scope to specific buckets/containers, prefixes, databases/schemas, regions, and object types.
- If a service only uploads ciphertext, do not grant bucket-wide list/read/delete rights.
- Separate permissions to write new backups from permissions to modify retention or delete old copies.
- Use workload identities / short-lived credentials instead of long-lived access keys where supported.
- Restrict network egress and endpoints reachable by the backup agent.
- Never share the same identity between the application runtime and backup/restore operators.

### For human operators

- Require phishing-resistant MFA or strong authentication for cloud/backup admin accounts.
- Grant **Just-in-Time (JIT)** access scoped to one case, one backup, one environment, and a fixed duration.
- Require approval/dual control for credential data downloads, decryption, production restores, and retention deletion/reduction.
- Review access periodically; revoke permissions when staff change teams/leave and retire unneeded emergency accounts.
- Operate from managed admin workstations and controlled networks; restrict downloads to personal laptops.
- Separate the restore requester, approver, and executor for high-risk scenarios.

### Read-only does not mean harmless

A role with only `GET`/`SELECT` can **read every password hash** and download millions of records. It cannot modify the database, yet it enables offline cracking. Therefore, backup read access must be treated as **access to credential material**.

## 5. Backup encryption and independent key management

Database backups containing password hashes should be encrypted **in transit and at rest**. Distinguish storage-layer encryption from controlling access to keys that decrypt content.

### Encryption in transit and at rest

- **In transit:** use TLS between DB and backup agent, backup agent and object storage, replication links, and restore downloads; validate endpoints and certificates per platform standards.
- **At rest:** use platform storage/object/database backup encryption; for stronger boundaries, use envelope encryption or client-side encryption.
- **Integrity:** verify manifest checksums/signatures and object integrity; encryption alone does not prove a backup originated from a trusted source.
- **Access to decrypt:** KMS decrypt rights must be controlled separately from ciphertext list/download permissions.
- **Key lifecycle:** implement rotation, disable/revoke, recovery, and key-recovery testing; never delete a key version while backups still depend on it.

### Envelope encryption (conceptual model)

```mermaid
flowchart TD
    D["Backup plaintext in controlled pipeline"] --> DEK["Generate Data Encryption Key (DEK)"]
    DEK --> ENC["Encrypt backup with DEK"]
    DEK --> WRAP["KMS/HSM wraps DEK with KEK"]
    ENC --> OBJ[("Encrypted backup object")]
    WRAP --> META[("Wrapped DEK + key ID + manifest")]
    OBJ --> REST["Approved restore operator"]
    META --> REST
    REST --> KMS["KMS checks IAM / policy / audit"]
    KMS --> DEK2["Unwrap DEK"]
    DEK2 --> DEC["Decrypt into isolated restore environment"]
```

The DEK encrypts the backup payload; the KEK inside KMS/HSM protects the DEK. **Never store raw DEKs or KEKs alongside backups.** Manifests hold only key IDs/versions and wrapped DEKs by design. During restore, operators require both KMS authorization and object permissions.

### Do not confuse these three key types

| Key type | Purpose | Should it live inside DB backups? |
| --- | --- | --- |
| **Backup encryption key / KEK** | Decrypt backup files | Do not store raw key; store key ID / wrapped DEK per design |
| **Pepper** | Supplemental secret in password hashing if architecture uses it | No; manage independently |
| **Application/session signing key** | Sign tokens/sessions or internal auth | Do not put raw keys in DB dumps; back up keys separately per policy |

**Losing a KEK versus losing a pepper has different consequences:** losing a KEK renders backups undecryptable; losing a pepper breaks verification for peppered password records or forces resets. DR plans must address both **without placing them alongside database backups**.

### Key rotation must not break restore capability

If yesterday's backup was encrypted under key version K1 and today's uses K2, restores still need K1 access per policy. Retain old key versions throughout the backup retention window, restrict usage permissions, and audit access. Never delete or disable an old key version solely because the current key rotated without checking every dependent backup.

**Do not share a single key across all tenants, backup types, and environments if separation is feasible.** Scope keys by risk tier, tenant/region, and purpose; avoid configurations where one KMS permission unlocks everything.

## 6. Immutable, WORM, and offline backups

Backups can be wiped or tampered with by ransomware if attackers compromise production credentials. **Immutability/WORM/Object Lock** mechanisms protect objects against modification or deletion for a set retention period.

| Mechanism | Benefit | Limitation to understand |
| --- | --- | --- |
| Versioning | Retains multiple object versions | High-privilege users may still delete versions without a retention lock |
| WORM/Object Lock | Prevents deletion/modification during the policy lock window | Does not prevent authorized readers from downloading; does not validate backup contents |
| Offline/air-gapped copy | Reduces attack paths from production networks | Requires media handling, access procedures, and periodic verification |
| Cross-account/cross-region copy | Separates failure domains | If the same IAM/control plane is compromised, multiple copies may still be affected |
| Vault with independent policy | Separates retention/deletion rights from production | Requires permission testing and break-glass procedures |

**Immutable does not mean confidential.** An object locked against deletion can still be downloaded by anyone with read access. WORM protects **integrity/availability**, whereas IAM, encryption, and auditing protect **confidentiality**.

### Retention modification permissions are especially sensitive

Attackers may not delete backups directly; instead, they may:

1. Shorten the retention period;
2. Disable Object Lock;
3. Delete lifecycle rules;
4. Disable replication;
5. Delete encryption keys;
6. Wait for backups to expire naturally before launching ransomware.

Therefore, permissions to alter retention, immutability, or key policies must be separated from backup writer permissions, guarded by approvals, audited, and alerted. Where platforms support organization-level guardrails, SCPs, or vault locks, enforce them so a lower-tier admin cannot unilaterally strip protections.

## 7. Backup scope: snapshots, dumps, WALs, CDC, and replicas

A "database backup" spans multiple artifact types, each with distinct permissions and risks.

| Artifact | Potential contents | Permissions to watch |
| --- | --- | --- |
| Full DB snapshot | Password hashes, salts, user metadata, MFA state | Snapshot list/copy/restore/decrypt |
| Logical dump | Exported rows, potentially including credential fields | Export rights, file download, temporary storage |
| WAL/binlog | Old/new credential changes, transaction metadata | Replication archive read, replay, and retention |
| PITR archive | Full backup + chronological transaction logs | Point-in-time selection and replay rights |
| Read replica snapshot | Copy of credential tables | Snapshot rights and potentially lagged data |
| CDC stream/DLQ | Password hash and account state change events | Broker ACLs, consumer, and dead-letter access |
| App config backup | DB connections, KMS key IDs, endpoints, secret references | Secret store and config repository |
| KMS/secret recovery material | Keys or key recovery shares | Custodian, HSM policy, dual control |

### Do not back up every piece of data the same way

Password hashes may need recovery alongside account state, whereas raw peppers, ephemeral tokens, session caches, and reset challenges have **different lifecycles**. Decide explicitly:

- Which fields must be backed up for account recovery;
- Which fields should **not** be backed up or should store only digests;
- Which secrets belong in a dedicated secret manager;
- Which ephemeral records expire and should be excluded from snapshots/exports;
- Which fields must restore alongside transaction logs to preserve ordering.

### Replicas do not replace backups

Replicas mirror updates and deletions from the primary; if ransomware drops tables or an attacker deletes credentials, replicas can **replicate that exact damage**. Independent backups with dedicated retention/immutability and separate failure domains are essential. Conversely, an old backup is never fresh enough for live auth decisions; restores must reconcile transactions occurring after the backup timestamp.

## 8. Access control across storage, databases, and backup vaults

Access controls must span backup creation, storage, download, decryption, and deletion.

### Layers to protect

1. **Database:** read-only backup role or minimal snapshot permissions; avoid broad superuser accounts unless strictly required.
2. **Backup agent:** dedicated workload identity scoped to specific databases, buckets, and regions.
3. **Object storage/vault:** private access, bucket policies, block public access, prefix/tenant isolation, versioning/retention.
4. **KMS/HSM:** separate encrypt/decrypt permissions from key administration via policy; audit every operation.
5. **Network:** private endpoints, TLS/mTLS, allowlists, and egress restrictions.
6. **Restore target:** isolated environment; grant DB writer rights only during authorized restores.
7. **Logs/audits:** stored in an independent account/project where application roles cannot modify or delete them.

### List permissions are valuable too

Even without object download rights, bucket listing reveals:

- Tenant, database, or environment names;
- Snapshot timestamps and backup schedules;
- Filenames that may disclose system details;
- Copy counts and region locations;
- Patterns that aid attacker targeting.

Grant metadata listing only to teams monitoring backup jobs; do not expose the entire namespace if only a single backup's status is needed.

### Account/project separation

A helpful pattern is storing backups in a **dedicated backup account/project** separate from production, with independent governance policies and approved access paths. Account separation mitigates production IAM compromise, though trust relationships, cross-account roles, replication targets, and KMS policies must be audited so they do not reintroduce a bypass.

## 9. Approval workflow for backup downloads and decryption

Downloading a backup containing password hashes should be a **purpose-specific operation**, not standing access for every developer.

Reference workflow:

1. Requester specifies the **incident/change ticket**, database/tenant, backup timestamp, purpose, and target environment.
2. System verifies the requester holds an eligible role and has completed MFA.
3. An independent approver confirms scope and time window.
4. Issue JIT access scoped to **one specific object or backup set**, never the entire bucket.
5. If decryption is needed, grant temporary, scoped KMS decrypt access; require dual control for highly sensitive data.
6. Download into a managed workstation or restore environment; prohibit local copies, USB drives, sync clients, and shell history leaks.
7. Audit logs record identity, ticket, object ID, key ID, timestamp, source, action, and outcome — **never backup contents or secrets**.
8. Upon completion, revoke sessions/roles, clean up staging per retention, and verify no temporary artifacts remain shared.

### Presigned URLs and temporary links

Presigned URLs allow downloads without issuing long-lived storage credentials, yet the URL itself acts as a **bearer capability**: anyone holding it within its TTL and scope can use it. Therefore:

- Enforce short TTLs and single-object scopes;
- Never send URLs through public chat/email or log them;
- Keep URLs out of query strings logged in referrers/analytics where avoidable;
- Revoke access via underlying credential/policy invalidation or object controls per platform;
- Do not assume URL expiration deletes copies already downloaded.

## 10. Auditing: knowing who read, decrypted, restored, or altered retention

Backup audits must capture **actions and identities** without copying sensitive data into logs.

| Event to audit | Fields to record | Do not record |
| --- | --- | --- |
| Backup creation | Job ID, source, target, timestamp, status, policy | Plaintext or full rows |
| List/download | Principal, object ID, ticket, source network, outcome | Full presigned URL, contents |
| KMS decrypt/unwrap | Principal, key ID, context, timestamp, outcome | Raw keys/DEKs/secrets |
| Restore | Operator, approver, backup ID, target, recovery point, status | Password candidates or raw hashes |
| Retention/Object Lock change | Actor, before/after values, approval, reason | Credential secrets |
| Backup deletion | Object/version, retention check, approver, outcome | Backup contents |
| Key policy change / disable | Key ID, policy diff, principal, approval | Key material |
| Break-glass | User, reason, duration, ticket, actions | Tokens/session secrets |

**Audit logs must sit in a separate failure domain** from accounts authorized to delete backups. If a cloud admin can delete both snapshots and the logs proving they did so, auditing ceases to be an independent source of truth.

### Alerts worth configuring

- Downloads of large credential backups or outside operational hours;
- Bursts of object listings/reads in a short interval;
- A new identity calling KMS decrypt or unwrap DEK;
- Changes to retention, disabling Object Lock, vault deletion, or replication shutdown;
- Presigned URLs generated with unusually long TTLs;
- Restores targeting production or previously unused cloud accounts;
- Backups downloaded to unmanaged devices;
- Audit logging disabled or sinks dropping events.

Not every backup-job read is anomalous; alerts must distinguish scheduled service identities from human actions and out-of-baseline behavior.

## 11. Retention, deletion, and the right to recover

The longer backups are kept, the longer old password hashes persist across copies. This poses risk even when current password records have already been upgraded from low-cost bcrypt to Argon2id.

### Purpose-driven retention

| Copy type | Purpose | Retention considerations |
| --- | --- | --- |
| Daily/weekly full backup | Recover from data/operational faults | Driven by RPO/RTO and data policy |
| PITR/WAL/binlog | Point-in-time transaction recovery | Long enough to recover, with restricted permissions and lifecycle |
| Immutable ransomware copy | Recover if production is wiped/encrypted | Lock window aligned to threat model, never indefinite |
| Monthly/archive | Long-term storage requirements | Stricter data classification and access control |
| Temporary restore copy | Testing or staging | Delete after case window with verification |
| Investigation export | Specific incident analysis | Approval, custody, expiration, and secure deletion |

Never keep snapshots "forever just in case." Define purpose, owner, duration, storage location, and deletion method.

### Deleting a live password hash does not delete historical copies

When a user deletes an account or changes their password, the old hash may still reside in:

- Retained full backups;
- WAL/binlog or PITR archives;
- Read replica snapshots;
- Prior object versions;
- CDC topics, DLQs, and analytics exports;
- Backup vendor storage and restore staging.

Maintain a **data lifecycle map** tracking where copies exist and when they expire. Some immutable backups cannot delete individual rows immediately; in those cases, enforce approved retention windows, strict access controls, encryption, and post-restore processes that prevent deleted records from returning against policy.

### Cryptographic erasure: use within its true limits

If each backup object or dataset is encrypted with a dedicated DEK, deleting/disabling the key can render ciphertext unreadable. However, this is a **key-lifecycle measure**, not a magic "erase all data" button:

- Plaintext copies may already have been restored or downloaded;
- Wrapped DEKs or key versions might exist elsewhere;
- Keys may be backed up/escrowed for DR;
- Accidental key deletion can destroy legitimate recoverability;
- Every key-usage path must be proven disabled by design.

Never delete a key solely to satisfy a deletion request without assessing backup/DR impact and legal requirements.

## 12. Backup consistency and credential versions

A good backup requires **internal consistency**: password hashes, account status, MFA state, reset-token consumption state, and credential versions must reflect a recoverable transactional point.

### Example of an inconsistent backup

```text
Password change transaction:
  UPDATE password_hash = H_new
  UPDATE credential_version = 21
  COMMIT

Inconsistent snapshot:
  password_hash = H_new
  credential_version = 20

Or:
  password_hash = H_old
  credential_version = 21
```

Restoring such combinations breaks session validation, auditing, and revocation policies. Use database-consistent snapshot/backup mechanisms, coordinated transaction logs, and schema/foreign-key/version checks.

### Snapshots and point-in-time recovery

A full backup at time T combined with WAL/binlogs after T supports PITR to a transaction boundary. When restoring:

1. Select the full backup and matching log chain;
2. Verify checksums/manifests, source, and DB timeline/LSN/GTID;
3. Restore into an isolated environment;
4. Replay transaction logs to the **approved recovery point**;
5. Inspect credential state and reset/disable/revoke transactions;
6. Cut over to production only after necessary reconciliation completes.

Never declare "the 02:00 snapshot is the right state" if a password reset occurred at 02:01 and recovery stopped prior to that transaction.

## 13. Restoring an old backup can resurrect revoked credentials

An old backup holds more than stale password hashes; it can contain:

- Accounts that were later disabled;
- Pre-reset password hashes;
- MFA factors that were removed/revoked;
- Recovery codes already consumed that still appear "unused" in the backup;
- Stale session/revocation epochs;
- Pending reset tokens that were already redeemed.

Therefore, **restoring a database does not mean immediately serving login traffic**.

### Scenario

```text
T0: Backup records H_old, credential_version=7
T1: User resets password -> H_new, credential_version=8
T2: User revokes MFA factor -> version=9
T3: DB fails, ops restores backup T0
T4: If login opens immediately: H_old and old MFA may be accepted
```

To prevent restoring revoked access:

- Restore into **staging/isolation** with no user traffic;
- Replay WAL/PITR to a sufficiently recent recovery point if the chain is intact;
- Reconcile password resets, account disables, MFA revocations, and session revocations from an authoritative audit/credential event source;
- If latest credential state cannot be proven, enforce **password resets, MFA re-enrollment, or full session revocation** for affected scopes;
- Never restore consumed reset tokens or recovery codes back to reusable state;
- Verify monotonic versions or recovery epochs before opening login.

### Recovery epoch / revocation watermark

Systems may maintain a **recovery epoch or watermark** in an authoritative store independent of the main DB backup to detect when a database has rolled back to an older state. On startup/cutover, restored state is compared against durably stored epochs/revocation events.

This is an architectural pattern, not a mandatory standard schema field. Ensure the watermark store **cannot roll back with the backup**, has integrity protection, has its own backup/DR plan, and defines fallback procedures if unavailable. Never rely on a simple local machine clock as sole proof.

## 14. Phased safe restore workflow

Credential database restores can be structured into gated phases:

```mermaid
flowchart TD
    A["Incident / restore request"] --> B["Define scope, owner, RPO/RTO"]
    B --> C["Approval + JIT backup/KMS access"]
    C --> D["Select backup, manifest, key version"]
    D --> E["Verify integrity + decrypt in isolation"]
    E --> F["Restore to staging, no public traffic"]
    F --> G["Replay WAL/PITR and validate schema"]
    G --> H["Reconcile password resets, MFA, disables, revocations"]
    H --> I["Rotate/revoke secrets or reset affected accounts"]
    I --> J["Smoke/security tests + cutover approval"]
    J --> K["Open traffic with monitoring"]
    K --> L["Revoke JIT roles, clean staging, close audit"]
```

### Phase-by-phase checklist

**Before restore**

- Identify incident, owner, database/tenant, region, and recovery point;
- Confirm approvals, JIT identity, key versions, and required permissions;
- Verify backup manifest, checksum/signature, object lock, source, and WAL chain;
- Confirm the target is staging/isolated with no public access path.

**During restore**

- Decrypt inside a controlled zone, minimizing temporary copies;
- Ensure tool logs never record password hashes or raw tokens;
- Restore using a properly scoped DB role, avoiding superuser if unneeded;
- Replay logs in order and record the recovery point;
- Check table counts, row counts, constraints, and credential consistency.

**Before opening traffic**

- Verify all disabled/locked accounts, password resets, MFA revocations, and recovery-token consumptions;
- Confirm the verifier supports all active schemes: Argon2id, bcrypt, scrypt, PBKDF2;
- Confirm required pepper keys/KMS versions remain usable;
- Verify costs/salts/PHC records were not truncated or re-encoded;
- Revoke old sessions/tokens or enforce credential versions per policy;
- Run synthetic login, reset, MFA, and recovery tests;
- Obtain approver sign-off for cutover.

**After restore**

- Revoke JIT roles, temporary credentials, and presigned URLs;
- Clean up staging/exports per retention and verify no share links remain;
- Monitor login failures, account recoveries, KDF errors, and stale credential rejections;
- Archive audit logs, recovery point, approvers, checksums, and test results.

## 15. Backup access and KMS access must coordinate without merging

Decrypting an encrypted backup requires **both object read access and key access**. If one long-lived role holds both, compromising that role yields both data and decryption.

| Scenario | Backup storage permission | KMS permission | Desired outcome |
| --- | --- | --- | --- |
| Backup writer creates object | Write to scoped bucket/prefix | Encrypt/wrap with scoped key | Cannot download/decrypt historical backups |
| Operator checks job status | Limited metadata listing | No decrypt needed | Cannot read contents |
| Approved restore operator | Get specific object | Short-lived decrypt for specific key/context | Restores approved case only |
| Auditor reviews history | Read audit logs | No decrypt needed | Investigates without reading credentials |
| Key admin rotates policy | No default Get backup | Manage key lifecycle/policy | Cannot arbitrarily inspect backups |
| Application runtime | No backup object access | No backup decrypt access | Accesses runtime secrets only |

**Separating permissions does not eliminate the need for coordination:** restores may require dual-person/dual-role approval. Audit both storage access grants and KMS unwrap/decrypt calls, linking them via a correlation ID.

### Encryption context / associated data

Some KMS/envelope schemes bind metadata such as environment, tenant, backup ID, or purpose to encrypt/decrypt calls. This reduces the risk of keys/DEKs being misused across contexts. Metadata must be authenticated, canonicalized, and free of secrets; **never invent encryption contexts while assuming every KMS enforces identical semantics**.

## 16. Break-glass: controlled emergency access

When the primary database, IAM, or control plane fails, operations teams may need emergency backup access. Without pre-designed break-glass procedures, responders resort to shared admin accounts, downloading backups to laptops, and bypassing audits.

### Break-glass design

- Dedicated emergency accounts, unused day-to-day, secured with strong MFA and protected credentials.
- Activation requires incident ID, justification, scope, and approver where feasible.
- Grant **temporary** access scoped to specific backups and keys with automatic expiration.
- If an approval must be bypassed during a live outage, mandate a **post-incident review** and immediate alerts.
- Write audit logs to an independent sink; notify security/on-call whenever invoked.
- Prevent break-glass roles from deleting audit logs or stripping immutable retention without secondary controls.
- Post-incident, rotate/revoke emergency credentials, review all actions, close sessions, and inspect temporary copies.

**Break-glass is not "uncontrolled superuser."** Its purpose is restoring service when normal paths fail while preserving traceability, scope, and accountability.

## 17. Example access policy: illustrative, not copy-paste config

Conceptual JSON illustrating how to confine a backup writer to a prefix and restrict a restore role to a single scoped object. Real syntax depends on your cloud/storage/KMS provider:

```json
{
  "role": "backup-writer",
  "allow": [
    {
      "action": ["object:create", "object:multipart-upload"],
      "resource": "backup-vault/auth-prod/daily/*"
    }
  ],
  "deny": [
    "object:delete",
    "object:retention:change",
    "key:decrypt",
    "key:policy:change"
  ],
  "credential": {
    "type": "workload-identity",
    "lifetime": "short"
  }
}
```

This is a **conceptual permission description**, not valid AWS/Azure/GCP or vendor IAM policy syntax. Production deployments must evaluate **implicit/explicit denies**, inherited permissions, bucket policies, cross-account trusts, service control policies, KMS grants, and role chaining. One allow statement does not guarantee other policies aren't granting broader access.

### Pseudocode for restore authorization checks

```python
def authorize_backup_restore(request, principal, policy, audit):
    # PSEUDOCODE: real IAM/KMS/audit adapters must be implemented.
    if not principal.mfa_verified:
        return False
    if not principal.has_role("restore-operator"):
        return False
    if not request.incident_id or not request.approval_id:
        return False
    if request.environment not in policy.allowed_restore_targets:
        return False
    if request.backup_id not in policy.approved_backup_ids:
        return False
    if request.expires_at <= policy.current_time():
        return False

    # Issue short-lived access; never log URLs, secrets, or key material.
    grant = policy.issue_jit_grant(
        principal=principal.id,
        backup_id=request.backup_id,
        target=request.environment,
        ttl_seconds=policy.max_jit_ttl,
    )
    audit.record(
        event="BACKUP_RESTORE_AUTHORIZED",
        principal_ref=principal.audit_ref,
        incident_id=request.incident_id,
        backup_id=request.backup_id,
        target=request.environment,
        grant_ref=grant.id,
    )
    return grant
```

This snippet illustrates **control conditions** only, not deployable code. It omits approval signature checks, incident status verification, real IAM policy enforcement, KMS encryption context binding, race conditions between grant and expiry, and post-restore revocation. Those must be implemented in appropriate identity/access and audit systems.

## 18. Password hash backups: defending against offline cracking

If a backup is stolen, attackers extract password hashes alongside salts/costs and test passwords **offline**. Assess exposure by KDF:

| KDF | Common metadata | Impact on backup leak |
| --- | --- | --- |
| **Argon2id** | PHC version, `m/t/p`, salt, tag | Memory-hard; higher per-candidate cost when properly tuned |
| **bcrypt** | Prefix, cost, salt, encoded output | Scales CPU work by cost; watch historical 72-byte limit |
| **scrypt** | `N/r/p`, salt, `dklen`, digest | Memory-hard; forces attacker memory/compute investment |
| **PBKDF2-HMAC** | PRF, iterations, salt, `dklen`, digest | Scales iterated HMAC work; not memory-hard like Argon2id |

**No algorithm makes a leaked hash backup harmless.** Weak or reused passwords remain crackable, especially under older schemes/costs. Login-server rate limiting cannot cap the guesses an attacker runs against a stolen dump.

### Do not lower costs to shrink backups

Password hashes are small; changing KDF cost primarily alters **compute cost**, not backup compression ratios significantly. Never reduce Argon2id memory/time cost, bcrypt rounds, or PBKDF2 iterations just to speed up backups or shrink objects.

### Do not rehash backups by hashing encoded hashes

To migrate an old bcrypt record to Argon2id, you cannot take `$2b$...`, pass that string into Argon2id, and claim user passwords are upgraded. You need the **verified candidate password** or an authenticated reset flow. Backups do not contain plaintext to perform valid batch rehashing.

### Does a pepper help if a DB backup leaks?

An independently managed pepper can add a layer of defense in an evaluated design. However:

- If an attacker steals both the backup and the pepper, that extra benefit disappears;
- If the backup contains the pepper, secret separation has already failed;
- If KMS decrypt permissions are overly broad, one compromise may reach both domains;
- If the pepper is lost, legacy hashes may fail verification until key recovery or password resets occur.

Therefore, **separate backup encryption keys from password peppers**, restrict principals, tighten key policies, and audit access. Never use one secret for every purpose.

## 19. Incident response: unauthorized download of a credential backup

Upon detecting unauthorized access/download of a backup containing password hashes, do not merely delete the object or rotate access keys and consider the incident closed. The attacker may already hold a copy and be cracking offline.

### Reference response workflow

1. **Containment:** identify objects/versions, tenants, timestamps, principals, presigned URLs, KMS decrypt events, and data regions.
2. **Preserve evidence:** retain audit logs in an independent sink, metadata, hashes/checksums, and network events; avoid modifying/deleting artifacts under investigation.
3. **Cut off access:** revoke sessions/roles/URLs, disable compromised credentials, and fix IAM/KMS/bucket policies under change control.
4. **Determine exposed contents:** were password hashes, salts/costs, MFA state, tokens, PII, or pepper/key material taken?
5. **Assess cracking exposure:** evaluate legacy schemes/costs, weak/reused password risk, account scope, and whether peppers or decryption keys were exposed.
6. **Credential remediation:** consider forced resets for high-risk/weak-hash cohorts, revoke sessions, re-enroll MFA if secrets leaked, and heighten login monitoring.
7. **Fix root causes:** least privilege, JIT access, backup account isolation, immutable retention, KMS separation, and audit coverage.
8. **Check secondary copies:** replica snapshots, WAL/CDC, vendors, local restore staging, exports, and secondary backups.
9. **Notifications / legal assessment:** follow internal policies, contracts, and applicable regulatory obligations.
10. **Verify recovery:** confirm exposed roles/URLs are gone, audits are intact, and DR restores still work after changes.

### If only password hashes leaked

Do not automatically claim every account is compromised, yet never treat hashes as harmless:

- Measure the share of records using weak or deprecated KDFs/costs;
- Assess low-entropy or reused password risk;
- Use login telemetry to spot credential stuffing, recognizing offline cracking leaves no login footprint beforehand;
- Consider targeted or broad password resets based on severity;
- Ensure MFA/passkeys and session revocation are enforced.

**If pepper/key material or backup encryption keys also leaked**, re-evaluate data access scope; that constitutes a significantly more severe breach than ciphertext/hash exposure alone.

## 20. Practical scenario: backup vault read compromise

**Hypothetical scenario:** a company's primary database stores Argon2id password hashes alongside legacy bcrypt/PBKDF2 accounts. Daily backups upload to object storage in the same cloud account as production. A developer role has `ListBucket` and `GetObject` across the entire vault; the bucket has default encryption enabled, yet the same role also holds KMS decrypt access. The backup writer has object-delete and lifecycle-policy modification permissions.

An access key leaks in a development environment. The attacker:

1. Lists all backup objects and locates the database dump;
2. Downloads the snapshot and decrypts it using KMS permissions;
3. Extracts password hashes, salts, KDF parameters, and emails;
4. Runs offline password guessing on their own hardware;
5. To cover tracks, deletes recent backups and shortens retention.

Operations only saw "bucket encryption enabled" and initially assumed data was unreadable without keys.

### Missing controls

| Gap | Impact |
| --- | --- |
| Developer role had Get across the whole vault | One leaked credential exposed multiple tenants/backups |
| KMS decrypt merged with object read | Attacker gained both ciphertext and decryption capability |
| Backup account shared with production | Production IAM compromise exposed backup copies |
| Writer allowed delete / retention changes | Ransomware/attacker could destroy recoverability |
| No independent audit sink | Events could be deleted/hidden within the same privilege domain |
| No JIT/approval | Downloads were not tied to incidents/tickets |
| Legacy hashes retained long-term | Dumps were easier to crack |

### Remediation plan

**Step 1 — Revoke and preserve:** revoke leaked access keys/sessions; preserve cloud audits, object versions, KMS events, and forensic traces. Do not delete accessed backups before investigation completes.

**Step 2 — Isolate backup account:** move the vault to a separate account/project, establish narrow cross-account trusts, and block production admins from altering retention.

**Step 3 — Separate permissions:** backup writer uploads only; restore operator gets JIT Get/decrypt per object; key admin manages KMS separately; retention admin requires dual control; auditors read logs independently.

**Step 4 — Immutable copies:** enable versioning/Object Lock or equivalent, maintain offline/isolated copies, and alert on any lifecycle, retention, replication, or key-policy changes.

**Step 5 — Assess credential exposure:** inventory hashes/KDFs/costs, pepper/key exposure, and high-risk accounts; execute resets/rotations/session revocations proportional to impact, without relying on login rate limits against offline cracking.

**Step 6 — Verify DR:** test restore from the new vault, verifying KMS key versions, WAL/PITR chains, credential versions, MFA state, and staging login.

**Step 7 — Monitor:** track object downloads, KMS decrypts, JIT grants, stale credentials, login anomalies, and remaining legacy hash counts.

### Discussion questions

1. Did default bucket encryption protect data against a role holding both `GetObject` and `kms:Decrypt`?
2. Why can a read-only/Get-only role still enable an offline cracking incident?
3. Which permissions must be separated among backup writers, restore operators, key administrators, and retention administrators?
4. Once an attacker has downloaded a backup, does revoking the URL or credential delete their copy?
5. If a leaked backup contained only low-cost bcrypt hashes, why must resets/sessions be evaluated rather than merely raising current KDF costs?
6. Why do separate backup accounts and immutable copies still require an independent audit sink?

## 21. Common misconceptions

**"Backups are just old data, less sensitive than production."** False. They can contain historical password hashes, MFA/recovery state, and valid tokens.

**"Read-only roles can't cause harm."** False. Reading/downloading hashes enables offline password guessing.

**"The bucket is encrypted, so GetObject holders can't read it."** Not necessarily. If the principal can invoke KMS decrypt or the service decrypts transparently, ciphertext becomes plaintext.

**"Immutable backups can't be stolen by attackers."** False. Immutability primarily prevents modification/deletion during retention, not reading/downloading.

**"A replica is a backup."** No. Replicas propagate accidental deletions and corrupt edits from primary; backups have independent retention, failure domains, and point-in-time recovery.

**"Having backups means having DR."** No. You must test restores, key recovery, WAL/PITR, consistency, RPO/RTO, and real access paths.

**"One `backup_admin` person makes operations faster."** This concentrates create/read/decrypt/delete/retention rights into one principal, maximizing blast radius.

**"We can back up raw peppers with the database for simpler restores."** False. Peppers must be managed independently; placing them in dumps defeats secret separation.

**"Passwords were rehashed in production, so weak hashes in old backups are harmless."** False. Attackers holding old backups can still crack them; password resets may be necessary based on risk.

**"We can batch-rehash the whole backup by hashing the old hash strings."** False. A new KDF must receive verified plaintext passwords or new passwords via reset.

**"Restoring an old snapshot and immediately opening login is safe."** False. Password resets, disables, MFA revocations, recovery-token consumptions, and session versions can roll back.

**"Low replication lag means WAL/PITR isn't needed."** False. Recovering to precise transaction boundaries and verified recovery points remains necessary.

**"Deleting an object removes all copies."** False. Versions, snapshots, WALs, CDC streams, vendor copies, local exports, and secondary backups may remain.

**"Deleting the KMS key is a simple way to delete backups."** Risky. Plaintext or alternate DEKs may persist, or legitimate DR may break; an evaluated cryptographic erasure workflow is required.

**"Storing audit logs in the same bucket is enough."** If the principal deleting the bucket can also delete the logs, evidence is not independent.

**"Login rate limiting stops attackers from cracking hashes out of backups."** False. Guessing runs offline; strong KDFs/costs/passwords and backup protection are required.

## 22. Checklist, self-check questions, and exercises

### Backup access control checklist

- [ ] Are backups containing password hashes, salts, costs, MFA/recovery state, and metadata classified as **credential-sensitive**?
- [ ] Is there an inventory covering full snapshots, logical dumps, WAL/binlogs, PITR, replica snapshots, CDC, object versions, vendors, and restore staging?
- [ ] Are permissions **separated** across backup writers, operators, restore operators, KMS/key admins, retention admins, and auditors?
- [ ] Do service identities use workload/short-lived credentials scoped to exact buckets/prefixes/databases/regions?
- [ ] Do humans use strong MFA, JIT access, tickets, approvals, and dual control for sensitive downloads/decrypts/restores/deletions?
- [ ] Are read-only/Get-only roles treated as credential-material read access and tightly restricted?
- [ ] Are backups encrypted in transit/at rest, with decrypt rights separated from object read rights?
- [ ] Are KEKs/DEKs and peppers distinguished and managed independently, with legacy key versions retained throughout backup retention?
- [ ] Are versioning, immutable/WORM/offline copies, or separate failure domains enforced so production identities cannot strip all protections?
- [ ] Do retention edits, version deletions, replication disables, and key policy changes require approval and auditing?
- [ ] Are buckets/vaults private with private endpoints/network scoping, TLS, and tenant isolation?
- [ ] Are presigned URLs scoped to single objects with short TTLs and kept out of logs/chat/referrers?
- [ ] Do audit logs capture principal/object/key/action/outcome/ticket outside backup admin deletion rights?
- [ ] Are alerts active for anomalous downloads/decrypts, retention changes, KMS decrypts, production restores, and disabled auditing?
- [ ] Does retention have clear purpose, duration, data lifecycle mapping, and handling for copies/WAL/CDC/snapshots?
- [ ] Do restores always start in isolated environments, verify integrity/manifests, replay WAL/PITR, and validate schemas?
- [ ] Are password resets, account disables, MFA revocations, one-time tokens, and session/credential versions reconciled prior to cutover?
- [ ] Is there a procedure for when old restores resurrect revoked credentials?
- [ ] Do backups exclude plaintext passwords, and are peppers excluded from DB dumps?
- [ ] Have key recovery/rotation, KMS outages, failover, RPO/RTO, and end-to-end restores been tested?
- [ ] If a backup leaks, is there an incident plan covering offline cracking risk, password resets, session revocation, and notifications?

### Self-check questions

1. Why do password hashes still require protection as sensitive authentication data in backups even though they are not plaintext?
2. What risk does a read-only/Get-only backup role introduce if a database dump is downloaded?
3. What is the difference between permission to read ciphertext and permission to call KMS decrypt?
4. Why should backup encryption keys/KEKs and password peppers never be stored alongside password hashes?
5. Which properties does Immutable/WORM protect, and which does it not automatically protect?
6. Which artifacts besides full DB snapshots can contain password hashes or credential state?
7. Why do replicas not replace independent backups when ransomware wipes primary data?
8. What issue can occur on restore if a backup has `H_new` paired with an old `credential_version`?
9. Why must password resets committed after a recovery point be replayed/reconciled before opening login?
10. Which distinct goals can `password_record_version` and `credential_version` support?
11. When rehashing on login, why must the writer take the verified candidate password and apply CAS rather than hashing the old hash string?
12. If backups were encrypted with KMS key version K1, why can't K1 be deleted immediately after rotating to K2?
13. Presigned URLs act as bearer capabilities; what risks remain after a URL expires?
14. Why must the audit sink be separated from backup deletion permissions?
15. Which states require reconciliation after restore: password resets, account disables, MFA, recovery tokens, sessions?
16. Why does restoring in staging/isolation before cutover reduce risk?
17. If an attacker already downloaded a backup, does revoking IAM credentials erase their copy?
18. Does API rate limiting prevent attackers from testing Argon2id/bcrypt/PBKDF2 hashes on their own hardware?
19. When is cryptographic erasure applicable, and which plaintext copies can render it insufficient?
20. Which metrics/audit events prove backups were read/decrypted/restored by authorized principals for approved cases?

### Access control design exercise

Suppose a service has:

- A primary DB containing Argon2id password records and a legacy bcrypt cohort;
- Two read replicas;
- Daily full backups and 5-minute WAL archiving;
- Object storage in a dedicated backup account;
- KMS holding key versions K1 and K2;
- An SRE operations team and a Security audit team.

Design:

1. A backup writer role with permissions solely to create backups;
2. A restore operator role limited to reading one backup set and calling KMS decrypt over a JIT window;
3. A key administrator role that cannot automatically read backups;
4. A retention administrator role that cannot delete audits;
5. Audit events for downloads, decrypts, restores, retention changes, and key rotations;
6. A restore workflow recovering to a point past the latest password reset;
7. A rule for when latest credential versions/MFA state cannot be verified;
8. An incident playbook if a backup containing low-cost legacy bcrypt hashes leaks;
9. Tests verifying no plaintext passwords/peppers appear in dumps or audits;
10. RPO/RTO targets, approvals, and production cutover gates.

**Remember:** backup access control is part of credential governance. Backups holding password hashes enable **offline guessing**; read-only roles, encryption at rest, and immutability each address different parts of the risk. Separate create/read/decrypt/restore/delete permissions, manage KMS and peppers independently, protect snapshots/WAL/CDC/secondary backups, log audits in an isolated failure domain, and enforce purposeful retention. On recovery, use staging, verify integrity, replay logs, and reconcile **password resets, MFA, recovery tokens, credential versions, and session revocations** before opening traffic. Combine with properly salted/costed **Argon2id, bcrypt, scrypt, and PBKDF2**, MFA/passkeys, rate limiting, and incident response to protect the full account lifecycle.
