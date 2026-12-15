# Hash backup: securely backing up password hashes and recovering credentials

An authentication system needs to retain **password hashes along with required metadata** to verify users when they sign back in. When a database is corrupted, accidentally deleted, or needs to be migrated across regions, a backup may be the only way to recover those records. However, credential backups also create a copy of data that can be stolen for **offline password guessing**, or restored at the wrong point in time, leaving authentication state inconsistent.

In this lesson, **hash backup** means **backing up password hash records and related data to recover an authentication service**. It is important to distinguish clearly:

- **Password hash:** the output of a password KDF such as Argon2id, bcrypt, scrypt, or PBKDF2-HMAC, used to verify a password.
- **Backup checksum/hash:** an integrity check value for a backup file, typically used to detect file corruption or tampering.
- **Backup encryption:** encrypting a backup file so that anyone without key access cannot read its contents.

These three mechanisms serve different purposes. **A checksum does not encrypt a backup; backup encryption does not replace a password KDF; and a password hash does not prove that a backup file is intact.**

This lesson belongs to the **Backup and Recovery** chapter of the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module. The overall goal of the module is to store and verify passwords securely against offline guessing threats, distinguish one-way password hashing from general-purpose encryption, compare Argon2id/bcrypt/scrypt/PBKDF2, use salts, tune work factors, upgrade hashes, and protect the login flow. This lesson focuses on **how to prepare, protect, verify, and restore backups containing password hashes** across a real-world operational lifecycle.

**Core principle:** a backup must retain enough data for the verifier to apply the exact algorithm, salt, cost, and encoding policy that created the hash; at the same time, the artifact must be encrypted, access-controlled, integrity-checked, stored according to retention rules, and periodically tested via restore drills. **Never back up plaintext passwords, never share hash backups as routine debug data, and never open login traffic immediately after a restore without checking credential state.**

## 1. Which password hashes need to be backed up?

A password hash is a verification record, not merely a standalone digest string. A verifier may require:

- **Algorithm name and format version:** for example, Argon2id, bcrypt, scrypt, or PBKDF2-HMAC.
- **Salt:** a random value unique to each hash generation, typically stored alongside the hash.
- **KDF parameters:** memory/time/parallelism, bcrypt cost, scrypt `N/r/p`, or PBKDF2 PRF/iterations/derived-key length.
- **Digest:** the stored KDF output.
- **Encoding/normalization policy:** the rule for converting a Unicode password into bytes, if the system versions this policy.
- **Pepper key version information:** only the identifier/version needed by the verifier, not the raw pepper.
- **Credential version and related state:** used to synchronize changes, detect stale records, and coordinate recovery.

Conceptual record example:

~~~json
{
  "account_id": "demo-104",
  "encoded_password_hash": "$argon2id$v=19$m=65536,t=3,p=1$...",
  "encoding_policy_id": "utf8_nfc_v1",
  "hash_policy_version": 4,
  "credential_version": 27,
  "pepper_key_version": "pepper-v3"
}
~~~

This is illustrative data, not a real credential or a complete Argon2id string. With a PHC string, the algorithm, certain parameters, salt, and digest typically reside inside the encoded hash; additional metadata such as encoding policy or credential version may live in separate columns.

### Why can't you back up only the digest?

If only the `digest` is backed up without the salt/algorithm/parameters, the system may not know how to verify it later. For example:

| Record | Missing information | Consequence |
|---|---|---|
| Hex digest only | KDF/format unknown | Cannot select the right verifier |
| Digest + algorithm, missing salt | Cannot reproduce the original computation | Credential cannot be verified normally |
| Salt present, cost missing | Parameters used are unknown | May verify incorrectly or use an incompatible cost |
| Hash present, encoding policy missing | Unicode/byte input may differ from creation time | Legitimate users are rejected after restore |
| Hash and cost present, pepper version missing | Key/protocol to use is unknown | Cannot verify peppered records |

**Never "fill in" missing parameters using the current policy and assume legacy hashes are compatible.** A cost change cannot be fixed by editing metadata in a record; the old digest was computed under the old parameters.

## 2. Distinguishing password hashes, backup checksums, and backup encryption

| Mechanism | Purpose | Can the original data be read back? | When to use? |
|---|---|---|---|
| **Password KDF** | Verify passwords, increase offline guessing cost | Cannot decrypt back to the password | Credential storage |
| **File checksum/hash** | Detect file errors or modifications | Cannot recover the file from the digest | Transfer/storage checks |
| **MAC/digital signature** | Authenticate origin/integrity via key or signing identity | Does not encrypt content | Verifying manifests/artifacts |
| **Backup encryption** | Keep backup contents confidential | Can be decrypted with a valid key | Protecting artifacts at rest/in transit |
| **Compression** | Reduce size | Provides no security | Storage/transfer optimization |
| **Base64** | Represent bytes as text | Easily decoded | Format compatibility, not security |

For example: computing SHA-256 of a backup file helps detect certain transfer errors if the reference value is trusted. However, if an attacker can replace **both the file and the checksum**, the checksum does not prove origin. Use signatures or MACs with protected keys, or a storage service with verified integrity guarantees.

**Do not use a backup's SHA-256 checksum as a substitute for backup encryption.** If a dump file contains password hashes, a public checksum does not prevent anyone from reading the hashes and guessing passwords offline.

## 3. Backup scope: what to include and what to exclude?

A good backup must be sufficient to recover the necessary data, without sweeping in unrelated secrets.

| Component | Common handling | Reason |
|---|---|---|
| Password hash + salt + KDF metadata | Back up as sensitive credential data | Needed to verify after restore |
| Credential version / hash policy version | Back up in sync with credentials | Detect versions and compatibility |
| Encoding policy ID | Back up with credentials | Preserve proper byte preparation |
| Raw pepper value | **Do not place inside DB backup** | Server-side secret, separated from the hash store |
| Pepper key version/reference | Store identifier if needed | Route the verifier to the right key |
| Raw backup encryption key / DEK | Do not store alongside the artifact | If both leak, encryption loses its effect |
| Raw reset token | Do not back up as a plaintext secret | May store digest/challenge state by design |
| Session/refresh token | Evaluate separately; usually has its own recovery/revocation strategy | Restoring old tokens can resurrect privileges |
| MFA seed/recovery code | If needed for DR, protect as a separate secret | Not at the same classification level as salt |
| Application logs/traces | Do not bundle wholesale into credential backups | May contain plaintext/tokens if logging is misconfigured |
| Temporary dump/export | Create only when needed, protect and delete per policy | Avoid creating uncontrolled copies |

**Backups are not a reason to store extra plaintext passwords.** Applications must not retain passwords "just in case recovery is needed"; password KDFs are designed so the verifier never needs to store plaintext.

### Minimizing scope

- Include only the tables/collections required for recovery in the appropriate artifact.
- Do not export raw requests, debug state, or environment secrets alongside credential dumps.
- Separate database backups from application configuration/key backups.
- Identify tables linked to credentials: account state, MFA enrollment, reset challenges, session/revocation, policy metadata.
- Inspect transaction logs/WAL/binlog because they can contain both old and new credential values.

Separating artifacts does not mean restoring individual tables arbitrarily. **Data must be captured at a consistent point**, or use a replay/reconciliation mechanism that guarantees state consistency.

## 4. Backup types and risks to password hashes

| Type | Contents | Benefit | Control points |
|---|---|---|---|
| **Full logical backup** | Schema-based table/record export | Easy to inspect and migrate | File is directly readable after decryption |
| **Full physical snapshot** | Database or volume pages/files | Fast recovery via provider mechanisms | Requires version, encryption, and consistency compatibility |
| **Incremental backup** | Only changes since the previous backup point | Saves storage/time | Requires the complete base + incremental chain |
| **Differential backup** | Changes since the most recent full backup | Restore usually takes fewer steps than a long incremental chain | Size grows over time |
| **WAL/binlog/PITR** | Change logs to recover to a point in time | Recovers close to the incident time | Logs also contain password hash/token updates |
| **Replica** | Live copy of data | Increases read capacity/failover | Deletions/corrupt updates can propagate; may lag |
| **Support export** | On-demand CSV/SQL/JSON | Convenient for debugging/migration | Easily shared outside formal backup workflows |

**Replicas do not replace independent backups.** An accidental delete statement, ransomware, or corrupting update can be replicated. Backups must be able to recover to a point before the fault and sit in a different failure domain/permission boundary from production.

### Full, incremental, and PITR must assemble cleanly

An incremental restore requires the exact base backup and every subsequent incremental part. A PITR restore requires continuous logs up to the chosen position/timestamp. Missing a single segment can render credential data unrecoverable or restore it to an earlier point than expected.

Do not pick a PITR target solely by the latest timestamp if that point lies **after a bad change** such as account deletion, corrupt hash writes, or a security incident. You must identify the last point with a trusted state.

## 5. Consistent snapshots across hashes and metadata

Suppose credentials are stored across multiple tables:

~~~text
account_credentials:
  password_hash
  encoding_policy_id
  credential_version

account_security_state:
  reset_required
  account_disabled
  security_epoch

password_reset_challenges:
  token_digest
  expires_at
  consumed_at
~~~

If tables are exported at different times, a restore can produce contradictory states:

- New password hash paired with an old credential version.
- Consumed token whose backed-up challenge still shows unused.
- Force-reset flag enabled, while an older state snapshot shows false.
- Hash generated under a new encoding policy, while metadata still reflects the old policy.

Therefore, you must use a **consistent snapshot** or a transaction/log backup mechanism ensuring all related records recover to the exact same consistent point.

### A credential-modifying transaction

~~~text
Verify current password / authorize reset
    |
    v
Generate new KDF hash (fresh salt)
    |
    v
Atomic database transaction:
  - replace encoded password hash
  - increment credential_version
  - update password_changed_at
  - update reset/security state
  - append durable event/outbox
    |
    v
Commit
~~~

**Backing up only the hash while omitting metadata/version** can break transactional semantics. Conversely, backing up security state without the corresponding hash is insufficient to restore login.

## 6. Password KDFs and metadata must live together in backups

### Argon2id

A PHC-formatted encoded hash can contain:

~~~text
$argon2id$v=19$m=65536,t=3,p=1$<salt>$<digest>
~~~

Example fields include algorithm, version, memory cost, time cost, parallelism, salt, and digest. These parameters are illustrative, not a default production configuration. When backing up, preserve the exact string/record; **do not modify cost values to "upgrade" a backup**.

### bcrypt

A bcrypt string typically contains prefix/version, cost, salt, and digest. Many traditional implementations only use the **first 72 bytes** of a password. When restoring old hashes, you must use a verifier compatible with the original hash-creation behavior; do not alter byte-handling rules during restore.

### scrypt

Self-managed records may require `N`, `r`, `p`, `dkLen`, salt, and digest. If parameters are missing, the verifier cannot reproduce the original computation. Parameters must be validated before execution to prevent a tampered record from forcing a node to allocate excessive RAM.

### PBKDF2-HMAC

A record needs the PRF (e.g., HMAC-SHA-256), iteration count, salt, and output length. Do not verify old records with a new iteration count simply because the current policy has increased.

### Compatibility checklist

| Field | Backup must preserve | On restore |
|---|---|---|
| Algorithm | Exact name/format | Select an allowlisted verifier |
| Version | Format/KDF version | Support legacy versions as planned |
| Salt | Full bytes, untruncated | Use the exact original salt during verification |
| Cost/parameters | All KDF fields | Use stored parameters, validate bounds |
| Digest | Full bytes, encoding unchanged | Compare via verify/timing-safe API |
| Encoding policy | ID and version | Prepare candidate bytes under the matching policy |
| Pepper version | Required identifier | Use an allowed key version |
| Credential version | Committed version number | Reconcile freshness after restore |

**Public salts do not need separate encryption like secret keys**, yet inside a credential database backup they remain part of a sensitive artifact requiring access control. Never use salt in place of a pepper or backup encryption key.

## 7. Backup encryption and key management

Once created, an SQL dump file usually contains data already decrypted by the database. Encryption-at-rest on the source disk **does not automatically encrypt exported files** if the dump tool writes out a plaintext file.

### Envelope encryption model

~~~mermaid
flowchart TD
    A["Database snapshot / dump"] --> B["Backup job"]
    B --> C["Generate or obtain DEK"]
    C --> D["Authenticated encryption"]
    D --> E["Encrypted backup object"]
    C --> F["Wrap DEK with KMS/KEK"]
    F --> G["Store wrapped DEK + key version"]
    E --> H["Private versioned backup storage"]
    G --> H
    H --> I["Approved restore identity"]
    I --> J["KMS decrypt authorization"]
    J --> K["Restore in isolated environment"]
~~~

In this model, the **DEK** protects the backup data; the **KEK/KMS key** protects the DEK. Naming and details vary by platform, but the critical boundary is that **raw keys never sit alongside the artifact and decrypt permissions are managed separately**.

### Minimum controls

- Encrypt backups **at rest** and **in transit**.
- Use authenticated encryption or a backup service with verified integrity guarantees.
- Separate permissions for object read, key decrypt, retention administration, and restore.
- Version keys and retain recoverability for as long as backups remain under retention.
- Audit read/download/decrypt/restore operations without logging credential contents.
- Restrict public URLs, non-expiring share links, and cross-account grants.
- Maintain a procedure to revoke compromised keys and handle backups that can no longer be decrypted.

**Never place raw DEKs, KEKs, or peppers in the same directory/bucket as password hash backups.** If a reader can obtain both the file and the key, encryption ceases to be a barrier.

### Backup encryption does not replace password KDFs

If an adversary obtains only the backup ciphertext without the key, encryption protects the contents. If the key is leaked or a backup is mistakenly decrypted and shared, the adversary may obtain the hashes. At that point, **Argon2id/bcrypt/scrypt/PBKDF2 with proper salts and work factors** form the next line of defense.

## 8. Access control and separation of duties

Not everyone operating backups needs to read password hashes or decrypt every copy.

| Role | Appropriate permissions based on need | Should not have by default |
|---|---|---|
| Backup service account | Read designated source, write artifacts to backup repository | Download/decrypt all historical backups |
| Storage administrator | Manage object storage lifecycle/policies | Permission to call KMS decrypt |
| Restore operator | Request restore into an approved environment | Open production auth or export dumps |
| KMS/key administrator | Manage key policies/versions | Read credential data at will |
| Application runtime | Verify credentials under runtime permissions | List/download backups |
| Security auditor | View audits, policies, drill results | View plaintext or unnecessary real hashes |

In the cloud, verify **effective permissions**, including role assumption, service accounts, resource policies, inherited permissions, cross-account access, and presigned URL creation rights. Just because the UI hides a download button does not mean the API/IAM blocks downloads.

### Two-person approval

For sensitive operations such as restoring credentials into production, decrypting old backups, or exporting outside a trust boundary, require **dual control**: one requester and one approver. This reduces single-actor risk and supports auditing; it does not replace least privilege or technical integrity controls.

## 9. Immutability, offsite copies, and ransomware protection

Password hash backups must resist both **unauthorized reading** and **unauthorized deletion/tampering**.

- **Encryption + IAM** protect content confidentiality.
- **Immutable/WORM retention** restricts modification/deletion during the lock period.
- **Versioning** lets you revert to prior versions before destructive actions.
- **Offsite / separate failure domain** supports recovery when the production region is impacted.
- **Offline or isolated accounts** reduce the risk of ransomware compromising backup permissions.
- **Restore drills** prove that both data and keys actually work.

Synchronous replicas do not replace immutable backups: accidental credential deletions can propagate to replicas. An object with a retention lock whose **decryption key has been destroyed** can still become unrecoverable. Therefore, both object lifecycle and key lifecycle must be protected.

### 3-2-1 is only a starting point

The rule commonly known as **3 copies, 2 media types, 1 offsite copy** helps frame failure domains. However, if all three copies share the same admin account, the same key, and have never been restore-tested, the number 3 guarantees nothing. What matters is **permission separation, fault-domain isolation, and verified recoverability**.

## 10. Retention and historical backups

Old hashes do not vanish from every backup the moment a user changes their password:

~~~text
T0: Backup B1 stores hash(P_old, salt_1, cost_1).
T1: User changes password to P_new.
T2: Live database stores hash(P_new, salt_2, cost_2).
T3: Backup B2 stores hash(P_new, salt_2, cost_2).

B1 may still exist in retention and contain hash(P_old).
~~~

If B1 was copied before T1, changing the password in the live database **does not erase copies of the old hash**. If `P_old` is cracked or reused elsewhere, risk persists.

### Retention must be purposeful

| Backup tier | Purpose | Must define |
|---|---|---|
| Short-term | Recover from recent operational errors | Days, frequency, cost |
| PITR/WAL | Recover to a pre-incident point in time | Continuous log retention window |
| Long-term/compliance | Substantiated legal/business requirements | Duration, access controls, deletion |
| Immutable/offsite copy | Ransomware/regional outage protection | Lock period, key recovery, approvers |
| Support export | Special investigation/migration | Short TTL, storage location, recipients, and deletion |

Do not retain credential backups indefinitely just because storage is cheap. Neither delete historical backups before checking whether they are the sole remaining piece of a PITR chain or retention obligation. Deletion schedules must coordinate with database logs, object versions, backup catalogs, and key lifecycles.

### Account deletion requests

When a user deletes an account, older backups may still retain records under permitted retention windows. A **tombstone/deletion event or post-restore reconciliation** is needed so deleted accounts do not reactivate. Never claim "all copies are immediately deleted" if valid snapshots/backups remain; at the same time, maintain clear expiration schedules.

## 11. Hash backup creation pipeline

A practical pipeline may include:

1. **Identify the authoritative source:** primary database or supported snapshot mechanism.
2. **Establish a consistent point:** transaction snapshot, LSN/SCN, or database-appropriate checkpoint.
3. **Define scope:** credential hashes, metadata, and security state needed for recovery; exclude plaintext and unrelated secrets.
4. **Create the artifact:** logical/physical/incremental/PITR aligned with RPO/RTO.
5. **Encrypt:** protect the file before it leaves the database trust boundary.
6. **Generate manifest:** backup ID, timestamp, schema, log position, key version, retention, and checksum/signature reference.
7. **Write to isolated storage:** private storage, least-privilege IAM, and policy-driven immutability/versioning.
8. **Run automated checks:** size, integrity, encryption status, catalog registration, and failure alerts.
9. **Inventory copies:** temporary exports, caches, local temp files, artifact mirrors, and offsite copies.
10. **Schedule restore drills:** verify not only that the file exists, but that it decrypts, restores, and verifies credentials.

### Pipeline diagram

~~~mermaid
flowchart TD
    A["Credential DB / transaction source"] --> B["Consistent snapshot point"]
    B --> C["Export selected credential data + metadata"]
    C --> D["Encrypt with approved backup key"]
    D --> E["Compute integrity manifest / signature"]
    E --> F["Private versioned storage"]
    F --> G["Immutable/offsite copy"]
    F --> H["Automated validation"]
    H --> I["Catalog + alert + restore drill schedule"]
~~~

Do not write a plaintext SQL file to a temporary directory and leave another job to "encrypt it later" without filesystem protection. If a tool must create an intermediate file, enforce strict permissions, volume encryption, short lifetime, cleanup on failure, and ensure core/heap dumps do not retain unnecessary data.

## 12. Backup manifests and checksums

A manifest should identify which artifact was created, from which source, at what time, and which components are required for recovery.

~~~yaml
backup_id: auth-credential-backup-demo-001
created_at: "2026-11-29T08:00:00Z"
source: credential-primary
backup_type: full
schema_version: 12
snapshot_position: "<database-native-log-position>"
encrypted: true
encryption_key_version: "backup-kek-v4"
integrity_algorithm: "sha256"
integrity_value: "<digest-of-encrypted-artifact>"
signature_key_id: "backup-signing-key-v2"
contains_password_hashes: true
contains_plaintext_passwords: false
retention_policy: "credential-backup-standard"
~~~

This is an illustrative example. A manifest must not contain password hashes, peppers, raw DEKs, or reset tokens. The `integrity_value` field is an example checksum; to prevent an attacker from altering both the artifact and the manifest, use a **signature/MAC protected by an independent key** or storage with appropriate integrity guarantees.

### Why is a backup hash not a password hash?

A backup checksum is typically computed over **all file bytes**, without the salt/cost of a password KDF. It serves artifact integrity checking. Never use a file checksum as a credential verifier, and never use a password KDF as a substitute for backup integrity mechanisms.

## 13. Restore workflow: verify first, open auth later

Restoring backups containing credentials must pass through an isolated staging zone or equivalent controlled workflow.

### Phase 1 — Select and verify the artifact

- Select the backup from the catalog and approved recovery point.
- Verify the signature/manifest/integrity before decrypting.
- Verify source, schema, key version, and completeness of the incremental/WAL/PITR chain.
- Check requester, approver, target environment, and data scope.

### Phase 2 — Decrypt and restore in isolation

- Use a temporarily scoped restore identity.
- Decrypt using the appropriate KMS/key version; do not export raw keys to files.
- Restore into an environment that does not receive production login traffic.
- Run schema validation and verify that credential data is structurally valid.

### Phase 3 — Inspect password hashes

- Identify the algorithms/formats present in the backup.
- Check metadata, salt/digest lengths, and cost bounds.
- Confirm the deployed verifier version can read those formats.
- Test verification using **synthetic accounts**, without collecting user plaintext passwords.
- Do not edit parameters inside encoded hashes and do not generate new hashes from old digests.

### Phase 4 — Reconcile security state

- Review credential versions, password resets, MFA, session revocations, account disables/deletions, and recovery state.
- Apply events committed after the snapshot from an authoritative source or verified replay process.
- If current state cannot be proven, keep restricted mode or require recovery/reset per policy.
- Do not activate old reset tokens, recovery codes, or sessions simply because they still exist in the snapshot.

### Phase 5 — Open service and monitor

Open authentication traffic only after restore/integrity/security gates pass. Monitor login failures, KDF latency, MFA/recovery, KMS, replica lag, and credential errors. Never log raw passwords/hashes/tokens during checks.

~~~mermaid
flowchart TD
    A["Select approved backup"] --> B["Verify manifest / signature / integrity"]
    B --> C{"Artifact valid?"}
    C -->|No| X["Halt restore, investigate"]
    C -->|Yes| D["Decrypt with temporary KMS permission"]
    D --> E["Restore into isolated environment"]
    E --> F["Check schema + KDF formats/cost bounds"]
    F --> G["Reconcile latest security state"]
    G --> H{"All security gates pass?"}
    H -->|No| I["Restricted mode / recovery / reset"]
    H -->|Yes| J["Open auth in controlled manner"]
    J --> K["Monitor and audit post-restore"]
~~~

**A healthy database status does not mean authentication is ready.** A hash may verify mathematically yet belong to a password revoked after the backup point; this must be resolved before granting access.

## 14. Post-restore credential freshness

A backup can be **intact yet stale**. For example:

~~~text
T0: Backup stores password_hash(P_old), credential_version=10.
T1: User discovers account compromise and changes to P_new, version=11.
T2: An old reset token and refresh tokens are revoked.
T3: Database must restore to T0.
~~~

If the auth service treats snapshot T0 as current state, `P_old` can verify successfully and revoked tokens could be accepted again. Neither the salt nor the KDF is broken; **the flaw is that credential state rolled backward**.

### Need a post-snapshot source of truth

A `credential_version` field backed up alongside the hash **cannot prove by itself that it is the latest**, because both roll back together. You need a source of truth independent of the restored snapshot, or preserved logs/security events with guaranteed replay.

Architectural options may include:

- An append-only security-event ledger in a separate failure domain.
- A control plane holding committed high-water marks/versions with reliable synchronization.
- Protected WAL/PITR capable of recovering past credential changes.
- Reconciliation with an identity/session authority service.
- Restricted mode / forced recovery when reliable evidence is unavailable.

**Do not store the high-water mark inside the same backup and call it independent.** Neither rely on lossy asynchronous caches/events as the sole proof of whether a reset occurred.

### States requiring reconciliation

| State | Risk when an old snapshot is restored | Required guard |
|---|---|---|
| Password hash | Changed passwords may revert | Credential version/high-water mark |
| Reset token | Consumed token becomes unused again | Consume/revoke ledger or invalidate old challenges |
| Recovery code | Used code can be reused | Authoritative consume state |
| MFA factor | Revoked factor gets restored | Reconcile enrollment/revocation |
| Account disable/delete | Account gets reopened | Tombstone/deletion/security event |
| Session/refresh token | Stale sessions accepted | Security epoch/revocation enforcement |
| Pepper/key version | Verifier lacks key or restores revoked key | Separate key lifecycle/DR |

Not every backup setup needs a custom distributed ledger. However, the system must have a **way to preserve or verify security events occurring after the backup timestamp**. Otherwise, downgrade privileges or trigger recovery instead of pretending stale state is current.

## 15. Restoring hashes is not rehashing

**Restore** means putting back the exact backed-up record according to the chosen schema and point in time. **Rehash** means creating a new password hash from valid plaintext with a fresh salt and new parameters.

~~~text
RESTORE:
  recover exact stored hash + metadata from backup
  verify according to the original algorithm/parameters

REHASH:
  user supplies password
  verify old hash successfully
  create new KDF hash with fresh salt/current policy
  atomically update credential
~~~

You cannot convert `PBKDF2(password)` in a backup into `Argon2id(password)` from the PBKDF2 digest alone. When a user logs in successfully after restore, the system may rehash under the new policy **if the credential state is still current** and policy allows.

### Do not batch-rehash by hashing the digest

The following is not a standard migration:

~~~text
newHash = Argon2id(oldPasswordHash, freshSalt, currentParams)
~~~

It creates a hash of the **old digest**, not the plaintext password. A two-layer wrapping protocol can be designed for special cases, yet the verifier still has to retain legacy logic/metadata, and any previously leaked copy of the old hash remains attackable. Do not call this a complete credential migration.

## 16. Python example: creating and verifying credentials in a restore drill

The example below uses a synthetic password to demonstrate that an Argon2id record can be verified after hash/metadata recovery. It **does not perform backup file encryption, does not access KMS, and does not replace a restore runbook**.

~~~python
from argon2 import PasswordHasher, Type, exceptions

# Configuration for illustration only; must be benchmarked and approved for production.
hasher = PasswordHasher(
    type=Type.ID,
    time_cost=3,
    memory_cost=65536,  # KiB
    parallelism=1,
    hash_len=32,
    salt_len=16,
)

demo_password = "synthetic-demo-password-only"

# Credential created in a test environment prior to backup.
encoded_hash_before_backup = hasher.hash(demo_password)

# Simulate intact recovery of the encoded hash.
restored_encoded_hash = str(encoded_hash_before_backup)

try:
    valid = hasher.verify(restored_encoded_hash, demo_password)
except (exceptions.VerifyMismatchError,
        exceptions.VerificationError,
        exceptions.InvalidHashError):
    valid = False

assert valid

# Wrong password must fail verification.
try:
    hasher.verify(restored_encoded_hash, "incorrect-demo-password")
except exceptions.VerifyMismatchError:
    pass
else:
    raise AssertionError("Unexpected password verification success")

# Restore does not generate a new hash; rehashing is a separate operation.
needs_upgrade = hasher.check_needs_rehash(restored_encoded_hash)
print("restore_verify_ok =", valid)
print("needs_upgrade =", needs_upgrade)
~~~

**Limitations of the example:** it only tests a single encoded hash on one compatible runtime. A real restore must also verify backup encryption/integrity, schema, KMS key availability, multiple generations of hash formats, credential freshness, MFA/session state, and cross-node/cross-region execution.

### Testing legacy algorithms

If a backup contains bcrypt/PBKDF2/scrypt, a verifier compatible with stored records is required. Tests should cover:

- A valid legacy hash and its matching synthetic password.
- An incorrect password.
- Malformed formats / missing fields.
- Costs outside the allowlist.
- Legacy Unicode/byte policies.
- bcrypt 72-byte behavior.

Do not convert all legacy records to Argon2id by merely running a script over the backup. Rehash only after verifying plaintext or setting a new password via an authorized recovery flow.

## 17. SQL illustration: storing sufficient metadata for backup and verification

A conceptual schema:

~~~sql
CREATE TABLE account_credentials (
    account_id             BIGINT PRIMARY KEY,
    encoded_password_hash  TEXT NOT NULL,
    encoding_policy_id     VARCHAR(64) NOT NULL,
    hash_policy_version    INTEGER NOT NULL,
    credential_version     BIGINT NOT NULL,
    password_changed_at    TIMESTAMP NOT NULL
);

CREATE TABLE account_security_state (
    account_id              BIGINT PRIMARY KEY,
    security_epoch           BIGINT NOT NULL,
    reset_required           BOOLEAN NOT NULL DEFAULT FALSE,
    account_disabled         BOOLEAN NOT NULL DEFAULT FALSE
);
~~~

This is an example schema, not a production-ready SQL migration. Backups must capture related data at the same consistent point. During a password change, a conditional update might use:

~~~sql
UPDATE account_credentials
SET encoded_password_hash = :new_hash,
    encoding_policy_id = :encoding_policy,
    hash_policy_version = :hash_policy,
    credential_version = credential_version + 1,
    password_changed_at = :trusted_server_time
WHERE account_id = :account_id
  AND credential_version = :expected_version;
~~~

**CAS protects normal updates**, yet restoring both tables from the same old snapshot rolls back both version and epoch. Therefore, restores require an independent security state source or guaranteed log replay; never rely solely on version numbers inside the backup.

## 18. Restore drill: scenario-based exercise

Set up an isolated test environment and synthetic accounts:

~~~text
Account A:
  T0: Argon2id hash(P_old), credential_version=10, epoch=20
  T1: Backup snapshot B1
  T2: Change password -> hash(P_new), version=11
  T3: Revoke old sessions/reset challenges, epoch=21
  T4: Restore B1 in isolated environment

Expected:
  - B1 integrity and decrypt succeed.
  - Hash format and KDF metadata are readable.
  - Reconciliation detects restored version 10 < committed version 11.
  - P_old is NOT accepted for full authentication.
  - Old reset/recovery/session state is not reactivated.
  - If newer credential cannot be recovered from trusted logs:
      account enters approved recovery/reset path.
~~~

### Questions every drill must answer

1. Where is the backup file stored and who can download it?
2. Who holds decrypt permissions and which key version is used?
3. To what exact point does the snapshot/PITR recover?
4. Are all WAL/binlog segments available to complete the chain?
5. Do all password hash formats in the backup have compatible verifiers?
6. Are the encoding policy and pepper key version still available?
7. Can credential version/security epoch be reconciled against a post-snapshot source?
8. Have reset tokens, MFA, sessions, and account deletions been reconciled?
9. Have login and recovery tests run against synthetic data?
10. Who approves opening auth and who monitors post-restore?

**Never use real user passwords to test restores.** Use synthetic fixtures that accurately reproduce KDFs, Unicode handling, and credential state without creating additional secret copies.

## 19. Runbook for a leaked backup containing password hashes

Exposing a decrypted backup or decrypt permissions is a credential data incident, even without proof that plaintext passwords leaked.

### Step 1 — Containment

- Revoke public access/presigned URLs and inappropriate read permissions.
- Halt automated export pipelines creating uncontrolled artifacts.
- Preserve audit logs/access evidence per incident procedures.
- Do not erase traces before scoping the exposure, while stopping ongoing access.

### Step 2 — Scope assessment

- Backup ID, backup type, timestamp, and retention.
- Was a decrypted file copied, or only ciphertext?
- Were keys/KMS/peppers accessed?
- Are there downloads, object versions, workstation copies, or ticket attachments?
- Which account groups, algorithms, and costs apply to the credentials?

### Step 3 — Impact evaluation

| Evidence status | Meaning |
|---|---|
| Only encrypted object copied, no sign of key exposure | Investigate key/IAM and decryption possibility; do not conclude hashes leaked yet |
| Plaintext/decrypted backup stolen | Attackers can guess password hashes offline |
| Backup and pepper/key leaked | Additional protection layer may be compromised |
| Raw reset/session/MFA secrets present | Direct takeover paths may exist; revoke/rotate by type |

### Step 4 — Response

- Evaluate KDFs, salts, work factors, credential age, and password cracking risk.
- Rotate/revoke actually exposed keys/tokens.
- Consider forcing password resets when hashes are weak or plaintext exposure is plausible.
- Enforce MFA and revoke sessions according to risk.
- Notify based on obligations and evidence; do not claim all plaintext passwords leaked solely because a backup contained hashes.

### Step 5 — Long-term remediation

- Separate storage/KMS/restore permissions.
- Fix encryption, retention, immutability, and auditing.
- Clean up secondary copies per policy, checking object versions and backup mirrors.
- Re-run restore and incident response drills.

## 20. Common mistakes

| Mistake | Consequence | Correct approach |
|---|---|---|
| Thinking password hashes aren't sensitive because they aren't reversible | Backups can be used for offline guessing | Classify as sensitive credentials |
| Backing up only the digest | Loses salt/cost/algorithm needed for verification | Store full encoded hash and metadata |
| Computing backup SHA-256 and leaving the file public | Checksum is not encryption | Encrypt artifacts and enforce access control |
| Using ZIP/Base64 instead of encryption | Content remains readable | Use verified encryption |
| Placing the backup key next to the file | Anyone with both can decrypt | Separate KMS/keys and storage permissions |
| Using replicas instead of backups | Deletions/corrupt updates propagate | Independent/immutable/offsite backups |
| Backing up tables at different timestamps | Hashes, versions, and state diverge | Consistent snapshots/PITR |
| Omitting encoding/pepper version metadata | Records fail verification after restore | Version required metadata |
| Modifying cost inside a backup | Digest no longer matches | Keep old cost; rehash from verified plaintext |
| Restoring and immediately opening login | Stale credentials or old tokens may resurrect | Isolated restore + reconciliation |
| Trusting `credential_version` inside a snapshot as current | Snapshots roll back the version too | Use an independent security authority/log |
| Rehashing old digests into Argon2id | Produces a hash of a digest, not the password | Rehash after verification or reset |
| Sharing dumps in tickets/laptops | Creates uncontrolled copies | Synthetic data or approved channels |
| Retaining backups indefinitely | Widens exposure window for historical hashes | Purposeful retention and policy-driven deletion |
| Deleting backups while forgetting WAL/keys | Restore chain breaks | Catalog and verify dependencies |
| Treating backup job success as DR readiness | Keys, logs, or schema may be missing | Realistic restore drills |
| Dropping pepper on KMS outage | Silently downgrades security | Fail closed / approved fallback procedure |
| Claiming all accounts are compromised when a dump leaks | Overstated conclusion | Classify by artifact and evidence |

## 21. Ten practical scenarios

### Scenario A — Backup contains only hash and salt

A team exports `password_hash` and `salt` while omitting algorithm and work factor, assuming all accounts use the current Argon2id policy.

**Analysis:** Legacy records may use bcrypt/PBKDF2/scrypt or older Argon2id costs. Backups must preserve self-describing formats/schemas and versions; never infer algorithms from current policy.

### Scenario B — Checksum mistaken for encryption

A dump file has a SHA-256 checksum, yet object storage allows public downloads.

**Analysis:** Downloaders can read password hashes and guess offline. Backup encryption, IAM, and auditing are required; checksums only help detect errors/changes within a trust model.

### Scenario C — Volume encrypted, but plaintext exported

Database disk encryption is enabled, yet the dump tool writes plaintext SQL to a temp directory before uploading.

**Analysis:** Source disk encryption-at-rest does not protect exported files unless those files are encrypted separately. Protect temp storage, encrypt before leaving the trust boundary, and clean up artifacts.

### Scenario D — Restoring a backup taken before a password change

A user changed their password after an incident, but DR restores an older backup. The old password works again.

**Analysis:** Freshness/security-event reconciliation or recovery/reset is needed. A valid backup checksum does not prove credentials are still current.

### Scenario E — Pepper missing in DR

Restored records require pepper key version 5, but the KMS key was deleted unintentionally.

**Analysis:** The DB restores, yet the verifier fails. Key lifecycle/DR must be tested alongside credential backups; never embed raw peppers in DB backups to bypass this.

### Scenario F — Missing WAL segment

The full backup succeeded, yet a log segment is missing; PITR stops before a batch of password resets.

**Analysis:** Restoring to an earlier point than planned can resurrect credentials. Identify the last restorable point, reconcile security events, and do not open auth on an untrusted point.

### Scenario G — Legacy backup with bcrypt 72-byte behavior

After restore, a newer library handles long passwords differently from the older library.

**Analysis:** Legacy behavior must be tested by byte length, not just character count. If uncertain, use recovery/reset instead of silently truncating or pre-hashing.

### Scenario H — Snapshot restore brings back MFA disabled

An account enabled MFA after the backup, yet the old state shows disabled.

**Analysis:** Reconcile latest enrollment and policy. Never downgrade MFA requirements due to an older snapshot.

### Scenario I — Staging receives a full production dump

A dev team copies the real database to test backup restores and shares the file in a broad workspace.

**Analysis:** Password hashes remain vulnerable to offline cracking. Use synthetic fixtures; if real data is unavoidable, access controls/retention/encryption must match its sensitivity.

### Scenario J — Immutable backup cannot be decrypted

Artifacts are preserved under retention, yet the KMS key was destroyed.

**Analysis:** Immutability only protects objects from tampering/deletion; it does not guarantee recoverability. Key versioning/recovery and restore drills are essential.

## 22. Acceptance test suite

| Test case | Expected result |
|---|---|
| Backup containing password hashes | Includes salt, algorithm, cost, digest, and required metadata |
| Backup containing plaintext passwords | Flagged as a scope violation |
| Backup checksum | Detects byte errors as designed; not treated as encryption |
| Tampered manifest | Detected by signature/MAC/integrity validation |
| Unauthorized backup object read | Denied by IAM |
| User with object read but no decrypt permission | Cannot decrypt when permissions are properly separated |
| Backup transferred over network | TLS/protected channel verified |
| Raw DEK/pepper in bucket | Absent |
| KMS key rotation | Artifacts under retention have a valid decrypt path |
| Revoked KMS key | Restore does not bypass key policy |
| Full + incremental chain | Restores in order; missing parts detected |
| PITR/WAL | Recovers to the declared log position |
| Synchronous replica accidentally deleted | Independent backup still recovers |
| Consistent snapshot | Hash, credential version, and security state match transaction point |
| Argon2id record restore | Verifies under stored m/t/p/salt |
| bcrypt record restore | Verifies under stored prefix/cost/salt and legacy byte policy |
| scrypt record restore | Includes N/r/p/dkLen/salt |
| PBKDF2 record restore | Includes PRF/iterations/salt/dkLen |
| Record missing metadata | Cost/algorithm not guessed |
| Anomalous record cost | Blocked before KDF resource allocation |
| Legacy encoding policy | Verifies under the exact record policy |
| Pepper key version | Verifier resolves permitted key version |
| Old hash restored after password reset | Freshness guard blocks full auth from stale credential |
| Consumed reset token | Cannot be replayed after restore |
| MFA enabled after snapshot | Not disabled by old snapshot |
| Revoked session | Not accepted downstream against policy |
| Deleted/disabled account | Does not reactivate automatically |
| Restore without security ledger | Restricted/recovery mode per policy |
| Restore drill in isolated environment | No real user plaintext used |
| Legacy rehash after valid login | Creates new hash with fresh salt and CAS |
| Rehash from old digest | Rejected as a standard migration |
| Backup retention expiry | Deletes/expires versions per policy without breaking active chains |
| Restore manifest schema mismatch | Halts before opening auth |
| Backup job success with missing key | Dashboard does not report DR-ready |
| Restore drill measuring RTO/RPO | Records timings and security freshness conditions |
| Backup leak incident | Executes containment, scope, key/token rotation, and password reset evaluation |

Tests must use **synthetic accounts and passwords**. Never include production password hashes in test reports, tickets, or analytics. A successful restore test on one database version does not prove other KDF/library versions remain compatible; re-verify during schema/runtime upgrades.

## 23. Hash backup operational checklist

- [ ] Password hashes are classified as sensitive credential data.
- [ ] Plaintext passwords are never stored or backed up.
- [ ] Backups preserve full algorithm, format/version, salt, cost, digest, and encoding policy.
- [ ] Raw pepper values and backup encryption keys are separated from database backups.
- [ ] All artifacts that may hold credentials are identified: logical dumps, physical snapshots, WAL/binlog, incrementals, exports, and volumes.
- [ ] Consistent snapshot/PITR points ensure hashes and metadata stay transactionally aligned.
- [ ] Backups are encrypted at rest and in transit.
- [ ] Integrity manifests are authenticated; checksums are not mistaken for encryption or signatures.
- [ ] KMS/key versions and decrypt permissions are managed separately with a DR plan.
- [ ] IAM separates backup, storage, decrypt, restore, and audit roles.
- [ ] Immutable/offsite/failure-domain separation aligns with the threat model.
- [ ] Retention has clear purpose, duration, and historical copy handling.
- [ ] Production backups are never placed in CI artifacts, tickets, chat, or unprotected workstations.
- [ ] Catalog records backup ID, source, schema, log position, encryption key version, and retention.
- [ ] Full/incremental/PITR restore chains are drilled and RTO/RPO verified.
- [ ] Restores start in an isolated environment without opening auth immediately.
- [ ] Verifiers support all algorithms/costs in backups with resource bounds.
- [ ] Costs are not altered and old digests are not rehashed during restore.
- [ ] Credential freshness, reset tokens, MFA, session revocations, and account deletions are reconciled.
- [ ] An independent security state source exists that cannot roll back with snapshots, or restricted recovery applies when evidence is missing.
- [ ] Backup/key loss is treated as a recoverability failure with its own runbook.
- [ ] Backup leak playbooks distinguish exposed ciphertext, plaintext hashes, peppers, and tokens.
- [ ] Metrics/audits exclude passwords, raw tokens, peppers, and unnecessary encoded hashes.
- [ ] Restore drills use synthetic data and re-run after KDF/schema/KMS changes.

## 24. Conclusion

**Hash backups** are essential to authentication service resilience, yet copies of password hashes are also prime targets for offline guessing attacks. Backups must retain **exact encoded hashes and metadata** so verifiers can reproduce computations; never store plaintext passwords, never confuse checksums with encryption, and never store peppers/backup keys next to artifacts. Layers of **strong password KDFs, backup encryption, IAM, key management, immutable retention, and auditing** complement each other to reduce risk.

During restore, you must verify **integrity, schema, KDF compatibility, and latest security state** before opening login. An old snapshot can restore mathematically valid hashes that are wrong from an access-control standpoint because passwords changed, reset tokens were consumed, MFA was enabled, or sessions were revoked after the backup point. A credential version stored in the same snapshot does not prove freshness on its own; preserved logs/security authorities or restricted recovery when evidence is missing are essential.

**Bottom line:** back up password hashes as **sensitive authentication data**, encrypt and access-control backups, preserve full salt/cost/metadata, manage peppers and keys independently, and test restores regularly. **Open authentication only after verifying artifacts and reconciling credential state**, so data recovery never inadvertently restores revoked passwords or access.
