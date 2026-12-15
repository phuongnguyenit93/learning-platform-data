# Backup retention

Backups enable service recovery after hardware failures, human mistakes, data corruption, or security incidents. Yet an authentication system backup can also contain **password hashes, salts, algorithm metadata, locked accounts, tokens valid at capture time, and extensive personal data**. Keeping backups too long, copying them uncontrollably, or failing to expire them on schedule leaves an organization holding a sensitive data store long after the primary database was cleaned and credentials upgraded.

The **"Backup Retention"** lesson belongs to the **Backup and Recovery** chapter of the `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING` module. It focuses on designing backup retention lifecycles for password management systems: defining data scope, RPO/RTO targets, retention periods, backup encryption, key and pepper management, handling immutable copies, expiring backups, restore testing, preventing resurrection of revoked credentials, and responding to backup leaks.

> **Principle:** Backups must be recent enough to restore service and old enough to provide clean recovery points when data corrupts, yet retained only for a **purposeful, approved duration**. Password hash backups remain sensitive data subject to offline guessing. Backup encryption, access control, retention, and restore workflows are all integral parts of password protection.

## 1. What is backup retention?

**Backup retention** is the policy defining:

- Which data enters backups.
- How often backups are taken and how long they are kept.
- How many full backups, incrementals, snapshots, or archives exist.
- Where backups live, who can access them, and under which keys.
- How backups and all copies are handled upon expiration.
- How restores ensure recent authentication state is never reversed.

Retention differs from **backup frequency** and **recovery objectives**:

| Concept | Question | Example |
| --- | --- | --- |
| Backup frequency | How often is a backup point created? | Daily snapshots, continuous WAL |
| Retention period | How long is each backup point kept? | Retain daily snapshots for 14 days |
| RPO (Recovery Point Objective) | How much recent data loss is tolerable? | At most 15 minutes of data |
| RTO (Recovery Time Objective) | How quickly must the service recover? | 2-hour target |
| Legal/security hold | Is there an approved reason to hold longer? | Incident investigation with defined scope and duration |

Example figures illustrate policy structure only and are **not mandatory durations for every organization**. Actual retention must reflect recovery needs, applicable regulations, contracts, data classification, cost, and risk.

### 1.1. Why does retention matter for password hashing?

Suppose an account upgraded from low-cost bcrypt to Argon2id. The live database now holds only Argon2id. Yet a snapshot taken prior to migration can still hold:

- The legacy bcrypt hash and its salt.
- Weaker cost metadata.
- Records for deleted or disabled accounts.
- Password hashes predating a post-incident user reset.
- Token/session metadata already invalidated in the live system.

If that old snapshot is stolen, adversaries can guess passwords from **historical hashes**. Rehashing in the primary database never alters backups already written.

### 1.2. Retention does not mean "keep everything forever"

Retaining backups indefinitely increases:

- The number of copies holding password hashes and personal data.
- How long weak historical hashes remain within organizational custody.
- The number of systems, service accounts, and vendors holding potential access.
- Costs for encryption, storage, inventorying, restore drills, and deletion requests.
- Complexity when proving expired data was properly disposed of.

Conversely, overly short retention risks losing clean recovery points before silent corruption or ransomware is noticed. The goal is **keeping enough for defined needs**, never extending arbitrarily.

## 2. Which data resides in authentication system backups?

An authentication DB backup contains more than a user table. Inventory by source:

| Component | Potential contents | Risks to control |
| --- | --- | --- |
| Credential table | Encoded Argon2id/bcrypt/scrypt/PBKDF2 hashes, salts, costs | Offline password guessing |
| Account table | Email, username, status, profile, MFA enrollment metadata | PII, account enumeration, security metadata |
| Credential history | Historical hashes, change/reset timestamps, credential versions | Restoring old passwords or leaking history |
| Reset/invitation table | Token digests, purpose, expiry, consumed/revoked state | Replay if stale state is restored |
| Session/refresh-token store | Session IDs, token digests, expiry, revocation metadata | Resurrecting revoked sessions or tokens |
| Audit/security events | Login failures, password changes, account disables, MFA changes | Leaking identity data or security state |
| Database WAL/binlog | Credential changes and transactions | May hold before/after column values |
| Search/cache snapshots | Account status, credential metadata, limiter state | Stale or inconsistent state |
| Configuration backup | Hash policies, pepper key references, KMS key IDs | Config disclosure or lost decryption capability |
| Application/log archive | Request/error events, debug logs | May contain secrets if logging was misconfigured |

### 2.1. Backups must never hold plaintext passwords

In a proper design:

- Passwords exist only transiently in memory during hashing/verification.
- The database stores encoded password hashes with scheme, salt, and parameters.
- Backups copy that database data, and therefore still contain **password hashes**.
- Backups must never become repositories for plaintext passwords, password-bearing CSV exports, or debug request bodies.

**Never create an "easy-recovery" backup by storing original passwords alongside hashes.** To restore user access, use password verification or reset workflows—never password decryption.

### 2.2. Salts and peppers in backups

**Salts** are typically stored inside encoded hashes, such as Argon2id PHC strings. They are not secret keys. When backing up credential tables, salts travel with the backup and must be protected alongside hashes.

**Peppers** (when used) are supplemental secrets kept outside the database, typically in KMS/HSM or secret managers. Database backups do not automatically preserve peppers; rather, config backups may hold **key ID references** without plaintext peppers.

On recovery, ensure:

- Required pepper/key versions remain reachable under approved permissions.
- Keys are not deleted before dependent backups expire or migrate.
- Peppers have separate controlled backup/escrow workflows if architecture requires recoverability.
- Plaintext peppers are never merged into database backup files.

Losing a pepper can leave the system **unable to verify** dependent credentials; key lifecycles must therefore align with backup retention. Conversely, retaining peppers indefinitely or granting overly broad access widens blast radius.

## 3. Backup lifecycles and copies

Backups routinely span multiple storage tiers:

```mermaid
flowchart TD
    A[Production credential database] --> B[Snapshot / logical backup]
    A --> C[WAL / binlog / PITR archive]
    B --> D[Encrypted backup object]
    C --> D
    D --> E[Primary backup region]
    D --> F[Cross-region copy]
    D --> G[Immutable / offline archive]
    E --> H[Lifecycle expiration]
    F --> H
    G --> H
    H --> I[Delete / crypto-erase per policy]
    D --> J[Restore environment]
    J --> K[Reconcile credential revocations]
    K --> L[Validate and return to service]
```

Retention must govern **every copy**: snapshots, incremental chains, WALs, replica backups, archives, object versions, manual exports, and vendor copies. Deleting an object from one bucket does not mean cross-region copies or vaults expired.

### 3.1. Full backups, incrementals, and point-in-time recovery

| Type | Purpose | Retention impact |
| --- | --- | --- |
| Full backup | Complete point-in-time dataset | Often serves as root of incremental chains |
| Incremental backup | Changes since the preceding point | Entire chain must be retained to restore |
| Differential backup | Changes since the latest full backup | Requires root full backup plus matching differential |
| WAL/binlog archive | Replay transactions to a specific point | Retention must span the committed PITR window |
| Storage snapshot | Volume/database point-in-time image | Must track copies, versions, and deletion rules |
| Logical export | Data exported as dumps/records | Directly readable if unencrypted |

You cannot arbitrarily delete an intermediate incremental if later points depend on it. Backup tooling must track **dependency graphs** and delete only when remaining recovery points stay complete.

### 3.2. Database backups and WALs must be consistent

If a credential table is snapshotted at time A while WALs are paired from an incompatible point, restores can produce inconsistent state. Use database-supported backup/PITR tooling, verify matching checkpoints/LSNs or transaction markers, and run periodic restore drills.

For auth systems, consistency matters because a single transaction may atomically:

- Replace a password hash.
- Increment `credential_version`.
- Revoke a reset token or invitation.
- Write an audit/outbox event.
- Update account status.

Restoring only a credential table without restoring or reconciling linked state tables creates **broken authentication paths**.

## 4. Deriving retention from RPO, RTO, and risk

Never pick retention just because "storage is cheap" or "another system keeps 90 days." Start by asking:

1. If the database is wiped or encrypted, how far back might we need to recover?
2. How many lost credential transactions are tolerable?
3. How long does restoring the database, WALs, and dependencies take?
4. How long might silent data corruption go undetected?
5. What legal, contractual, or legal-hold mandates apply?
6. Which data is needed for investigation versus lacking any valid purpose?
7. Are backups replicated to other regions or providers?

### 4.1. RPO and backup frequency

RPO is the maximum acceptable recent data loss during an outage.

| Illustrative requirement | Mechanism to consider |
| --- | --- |
| 24-hour RPO | Daily backups may suffice if workload and risk align |
| 1-hour RPO | More frequent snapshots/log backups |
| 15-minute RPO | Continuous or short-interval WAL/binlog/PITR |
| Near-zero RPO | Synchronous replication or suitable HA architecture; independent backups still needed |

Replication does not replace backups: accidental deletions or corrupt edits replicate across nodes. Independent recovery points remain necessary.

### 4.2. RTO and recoverability

RTO is the target duration to restore operations. A backup with long retention but missing restore instructions, decryption keys, or compute capacity **fails RTO**.

RTO must include:

- Provisioning infrastructure and recovery access.
- Fetching and decrypting backups.
- Restoring full/incremental/WAL segments.
- Restoring key references, peppers, and hash policy configurations.
- Reconciling credential revocations and account state.
- Testing logins, password resets, MFA, and session behavior.
- Shifting traffic and monitoring post-recovery.

### 4.3. Illustrative retention tiers

The following table is **a design example for discussion**, not a mandatory schedule:

| Recovery point type | Example frequency | Example retention | Purpose |
| --- | --- | --- | --- |
| PITR/WAL | Continuous | 7 days | Recover transactions close to fault time |
| Daily snapshot | Daily | 14 days | Fast operational recovery |
| Weekly full | Weekly | 8 weeks | Deeper historical recovery points |
| Monthly archive | Monthly | Per approved mandate | Substantiated investigation/compliance |
| Incident hold | Upon approved incident | Per hold decision | Preserve evidence within defined scope |

Tier retention must align **across dependencies**. Retaining WALs for 7 days while claiming 14-day PITR from daily snapshots is inconsistent. If monthly archives hold old credentials, require clear justification and tighter access controls.

### 4.4. Retention by data purpose

Tier backups into:

- **Operational backups:** routine recovery, short automated retention.
- **Disaster recovery copies:** regional/provider failure recovery, encrypted and governed independently.
- **Long-term archives:** kept only for approved purposes with tight access controls and access auditing.
- **Legal/security holds:** exceptions with named owners, justification, scope, review dates, and release workflows.

Never slap a vague "compliance" label on backups to keep everything forever. Document **the exact regulation/requirement**, scope, approver, and review cadence.

## 5. Designing a concrete retention policy

A strong policy answers **who owns it, what is retained, for how long, and what happens upon expiration**.

### 5.1. Fields to define

| Policy field | Meaning |
| --- | --- |
| `backup_class` | Full, incremental, WAL/PITR, archive, DR copy |
| `data_scope` | Database/table/objects and data categories |
| `created_at` | Backup creation timestamp |
| `expires_at` | Policy expiration timestamp |
| `retention_policy_id` | Applied policy version |
| `encryption_key_id` | Reference to backup encryption key |
| `immutable_until` | Immutability lock expiration, if enabled |
| `legal_hold_id` | Reference to approved hold, if applicable |
| `replica_locations` | List of copy locations/regions/vaults |
| `restore_point_id` | Recovery point ID and dependencies |
| `integrity_status` | Checksum/manifest check outcome |
| `deletion_status` | Pending, expired, deleted, crypto-erased, or held |

Never copy password hashes, salts, tokens, or user data into the backup **metadata catalog** needlessly. Catalogs describe backups and locations, never credential contents.

### 5.2. Example YAML policy

This is an **illustrative example**, not a production config:

```yaml
backup_policy:
  policy_id: auth-database-retention-v1
  scope:
    - credential_database
    - auth_metadata
    - transaction_log_archive
  encryption:
    at_rest: required
    envelope_encryption: required
    key_reference: managed-kms-key-id
  recovery:
    rpo_target: 15m
    rto_target: 2h
  retention:
    transaction_logs: 7d
    daily_snapshots: 14d
    weekly_snapshots: 8w
    long_term_archive: approved-exception-only
  expiration:
    automatic: true
    include_replicas: true
    include_object_versions: true
  restore:
    require_integrity_check: true
    require_credential_reconciliation: true
    require_security_signoff: true
```

Values `15m`, `2h`, `7d`, `14d`, and `8w` are examples. Each organization must verify its incremental, WAL, replica, and archive chains genuinely meet those RPO/RTO and retention targets.

### 5.3. Owners and approvals

At a minimum, define:

- **Data owner:** classifies data and justifies retention purpose.
- **Service owner:** sets recovery requirements and priorities.
- **Backup/platform owner:** implements lifecycle policies and restore drills.
- **Security owner:** governs encryption, access control, and incident response.
- **Compliance/legal owner:** validates holds and statutory retention limits where applicable.

No single person should hold broad authority to read password-hash backups, alter retention, and delete audit trails without independent oversight.

## 6. Backup encryption and key management

Salted and costed password hashes remain high-value targets for adversaries. Encrypt backups **before writing to untrusted storage** and protect them in transit.

### 6.1. Envelope encryption

A standard model:

1. Generate a random **Data Encryption Key (DEK)** per backup or object.
2. Encrypt backup contents using an approved AEAD algorithm.
3. Wrap the DEK under a **Key Encryption Key (KEK)** managed in KMS/HSM.
4. Store ciphertext, wrapped DEK, key ID, and required metadata.
5. On restore, an approved principal asks KMS to unwrap the DEK, then decrypts and verifies integrity.

```mermaid
flowchart TD
    A[Database backup bytes] --> B[Generate random DEK]
    B --> C[AEAD encrypt backup]
    D[KMS/HSM KEK] --> E[Wrap DEK]
    B --> E
    C --> F[Ciphertext + authenticated metadata]
    E --> F
    F --> G[Backup storage / replicas]
    G --> H[Authorized restore workflow]
    H --> I[KMS unwrap DEK]
    I --> J[AEAD decrypt + integrity verify]
    J --> K[Isolated restore environment]
```

### 6.2. Encryption does not replace retention and access control

If one service account can both read backups **and** unwrap DEKs, compromising that account yields plaintext backups. Enforce:

- Separation between object read rights and KMS key-use rights where appropriate.
- Scoped principals, roles, network paths, and restore time windows.
- MFA/approvals for sensitive operations.
- Auditing on every backup read, key unwrap, restore, and policy change.
- Equivalent protections across cross-region copies and offline backups.
- Never storing plaintext keys alongside backups or inside configs.

**Encryption at rest** defends against storage media theft without keys; it does not stop authorized decryptors or valid restore jobs from reading data.

### 6.3. Rotation and key retention

Changing KEKs does not require re-encrypting every backup if envelope encryption allows **rewrapping DEKs**. Ensure metadata and older copies are updated consistently.

A critical rule: **never delete decryption keys while backups remain within retention and still need recoverability**. Deleting keys early leaves backups orphaned and unusable. Keeping keys forever allows expired backups to remain decryptable. Key lifecycles must align with backup lifecycles and hold exceptions.

### 6.4. Backup keys differ from peppers

| Key | Purpose | Where managed |
| --- | --- | --- |
| Backup DEK | Encrypts backup payload | Generated per backup/object, wrapped by KEK |
| Backup KEK | Wraps/unwraps DEKs | KMS/HSM with restricted permissions |
| Password pepper | Supplemental secret in password verification (if used) | Secret manager/KMS/HSM, separate from credential DB |
| TLS private key | Protects transport channels | Dedicated PKI/secret management |

Never reuse one key across every purpose. Backup encryption keys do not replace peppers, and peppers do not decrypt backups. Losing each key produces distinct recovery failures.

## 7. Peppers and credential recoverability

Some systems add a pepper as a supplemental secret beyond salts. When using peppers:

- Never store peppers inside the same database holding password hashes.
- Explicitly track the key ID/version used by each credential.
- Maintain a rotation policy and legacy record verification path.
- Maintain controlled key backup/escrow procedures for KMS/HSM outages.
- Grant pepper usage strictly to required auth services, not arbitrary backup workers.

### 7.1. What happens if a pepper is lost?

If a pepper is a mandatory verification input and the corresponding key vanishes, the application **cannot verify** dependent password hashes. A complete DB backup lacking the pepper is insufficient to restore login.

Never work around missing peppers by skipping the pepper and testing passwords as if records were unpeppered. Track each record's scheme/key version and follow pre-designed recovery/migration procedures.

### 7.2. What happens if a pepper leaks?

Blast radius depends on how the pepper combines with the KDF, whether the attacker also obtained the database, and key revocation capability. Assess credential records, rotate keys per design, determine which accounts need password resets, and monitor anomalous logins. **Changing key references alone** without understanding record formats can lock out every user.

### 7.3. Key deletion and expired backups

Once an old backup expires, all copies are properly disposed of, and no recovery need remains, a backup-dedicated key can enter policy-driven destruction. However, if a shared KEK protects multiple active backups, never delete it just because one backup expired.

## 8. Retention of weak hashes and historical hashes

This is particularly critical for password hashing.

Suppose a system upgrades accounts from low-iteration PBKDF2 or legacy bcrypt costs to Argon2id. The live database is updated, yet:

```text
T0: Backup B0 holds legacy hash H0
T1: User logs in cleanly, rehashes to H1 (Argon2id)
T2: Primary DB now holds only H1
T3: Backup B0 remains within retention
T4: B0 was replicated to DR vault and archive
T5: B0 is deleted from primary bucket, yet DR copy hasn't expired
```

**H0 persists inside B0 and its copies** until every copy completes its lifecycle. If B0 is stolen, adversaries can crack H0 offline at legacy parameters.

### 8.1. What retention can and cannot do

| Action | Effect |
| --- | --- |
| Rehash accounts in primary DB | Strengthens current records; leaves existing backups untouched |
| Shorten old backup retention per approved policy | Shrinks how long and how many copies of legacy hashes persist |
| Delete primary bucket object | Does not guarantee replicas, versions, archives, or immutable copies are gone |
| Encrypt backups and restrict keys | Reduces risk if storage is accessed unauthorizedly |
| Destroy backup-specific encryption keys | Can render ciphertext undecryptable if no key copies remain; verify design |
| Force password resets after backup leak | Mitigates future abuse of passwords cracked/leaked from the backup |

### 8.2. Never extend legacy backups without purpose

Once a migration finishes:

1. Mark legacy policies/profiles as retired from creating new hashes.
2. Track how many accounts still hold legacy records in the primary DB.
3. Identify which backups still contain legacy records and their expiration dates.
4. Never tamper with immutable backups; preserve integrity and let lifecycles expire them.
5. After security incidents, evaluate credential resets/rotations immediately—do not wait for backups to expire to reduce user risk.
6. Upon retention expiry, confirm all copies and dependencies are deleted or crypto-erased as designed.

Never keep generating or holding backups indefinitely merely to preserve weak-hash history. If migration auditing is needed, keep **aggregate migration metadata** or events without encoded hashes/passwords under a separate policy.

### 8.3. Retention does not replace incident response

If a backup holding weak hashes is accessed unauthorizedly, the attacker may hold a copy outside organizational control. Deleting current backups does not erase stolen copies. Evaluate:

- Which password hashes, schemes, and costs the backup contained.
- Whether peppers or configs aiding cracking were present.
- Whether backups were decrypted or decryption keys accessed.
- Which accounts are affected and password reuse exposure.
- Whether forced resets, session/refresh-token revocations, and stronger MFA are warranted.

## 9. On expiration: deletion, immutable backups, and legal holds

Retention policies mean little unless **expiration triggers controlled action**.

### 9.1. Lifecycle states

```text
CREATED
  -> ENCRYPTED
  -> VERIFIED
  -> ACTIVE_RETENTION
  -> EXPIRED
  -> DELETE_PENDING
  -> DELETED / CRYPTO_ERASED

Exception:
  ACTIVE_RETENTION -> LEGAL_HOLD
  LEGAL_HOLD -> REVIEWED_RELEASE -> EXPIRED
```

Track states in audited catalogs/metadata. Never edit backup payloads to mark expiration; lifecycle state lives in the backup management plane.

### 9.2. Immutable/WORM backups

Immutable/WORM backups block unauthorized edits or deletions over a configured window. That means the system **intentionally blocks early deletion** before expiry or authorized hold release.

Benefits:

- Mitigates ransomware or compromised accounts wiping all recovery points.
- Protects evidence integrity during approved windows.
- Guardrails against accidental deletion/overwriting.

Trade-offs:

- Backups containing personal data cannot be purged immediately on arbitrary request during lock periods.
- Backups holding weak hashes or revoked credentials persist until lock expiration.
- Retention/immutability periods must be chosen **before writing**—never set infinite locks casually.

Immutability does not equal encryption, and encryption does not equal immutability. Each control protects a distinct property.

### 9.3. Object versioning and hidden copies

Deleting an object in versioned storage may only insert a delete marker while prior versions persist. Inspect:

- Object version history.
- Replication targets and backlogs.
- Archive/cold storage tiers.
- Volume snapshots or backup catalogs.
- Operator-downloaded exports.
- Log/telemetry backups containing overlapping data.
- Caches or temporary restore workspaces.

Retention jobs must honor exact platform deletion semantics across dependencies rather than issuing a single delete on the current object name.

### 9.4. Crypto-erasure

In a properly designed hierarchy, destroying the dedicated key protecting a backup can render ciphertext undecryptable. Yet it qualifies as **crypto-erasure** only when:

- Keys are scoped granularly enough to target specific backups/datasets.
- Zero wrapped keys, replicas, escrows, or key exports remain recoverable.
- Encryption schemes and metadata were implemented soundly.
- Key destruction is confirmed and audited per procedure.
- Zero restored plaintext copies or out-of-band dumps remain.

If multiple backups share a KEK, destroying it breaks recovery across all of them. If a backup was decrypted into temp files, destroying the key never deletes those plaintext files.

### 9.5. Legal/security holds

Holds are scoped exceptions with named owners. Record:

- Justification and approval authority.
- Exact backups/objects/time ranges held.
- Accountable owner and authorized access groups.
- Start date, review schedule, and release criteria.
- Integrity/evidence preservation requirements.
- Path back to deletion lifecycle once the hold lifts.

Never use holds to postpone all deletions indefinitely without review dates.

## 10. Restores can resurrect revoked credentials

Old snapshots can bring back **old password hashes**, unused reset tokens, disabled accounts, old MFA state, or unrevoked sessions. This is a domain-specific risk for authentication systems.

### 10.1. Example of state rollback

```text
Day 01:
  password hash = H_old
  credential_version = 4
  reset token R unused
  account = ACTIVE

Day 10:
  user resets password -> H_new
  credential_version = 5
  R consumed
  old sessions revoked

Day 12:
  Restore Day 01 snapshot

Dangerous state without reconciliation:
  H_old returns
  version rolls back to 4
  R appears unused again
  old account/session state restored
```

Merely verifying the database starts up leaves the service accepting old passwords or redeemed reset tokens. Restores must **reconcile post-backup security events** before reopening traffic.

### 10.2. Using a security event ledger or fresher state source

Architectures can persist critical events in an append-only store or independently protected repository:

- Password changes/resets and new credential versions.
- Account disables/deletions/locks.
- Reset/invitation token consumptions or revocations.
- Session/refresh-token revocation epochs.
- MFA resets/enrollment changes.
- Pepper/key version updates.

When restoring old snapshots, replay or reconcile post-snapshot events through a verifiable workflow. This ledger also requires its own backups, retention, and access controls; never assume ordinary app logs are trustworthy enough.

### 10.3. Credential epochs and session invalidation

Accounts can carry a monotonically increasing `credential_version` incremented on password changes. Sessions/tokens bind to the issued version/epoch and are validated against current server state.

Post-restore, ensure versions/epochs **never regress** relative to an authoritative state source. Options include:

- A protected security event ledger.
- Version counters in a store independent of the restored snapshot.
- Incrementing a global/session revocation epoch post-recovery.
- Revoking all sessions/refresh tokens and forcing re-authentication when continuity cannot be proven.

Never rely on a counter inside the same old snapshot to detect whether that snapshot rolled back in time.

### 10.4. Reset tokens and invitations must be reconciled

Reset or invitation tokens redeemed after a snapshot look unconsumed upon restore. If endpoints merely check `consumed_at IS NULL` in the restored DB, tokens can be replayed.

Mitigations:

- Persist consume/revoke state durably and recover consistently.
- Increment credential generations/versions and bind tokens to their issuance generation.
- Post-recovery, invalidate tokens with uncertain state.
- Revoke all tokens/sessions falling inside rollback-exposed windows.
- Withhold full sessions until reconciliation completes.

## 11. Safe restore workflow for password hashing systems

Recovery doesn't end when the database reports "healthy." Enforce a **recovery gate** before opening authentication traffic.

```mermaid
flowchart TD
    A[Declare recovery event] --> B[Select verified restore point]
    B --> C[Check manifest, checksum, backup key]
    C --> D[Restore into isolated environment]
    D --> E[Replay WAL / verify transaction consistency]
    E --> F[Restore key references and pepper access]
    F --> G[Reconcile password changes / revocations]
    G --> H[Invalidate uncertain sessions and reset tokens]
    H --> I[Verify hash formats, account state, MFA]
    I --> J[Security sign-off and functional smoke tests]
    J --> K[Shift traffic in controlled manner]
```

### 11.1. Practical steps

1. **Declare recovery:** log incident/change ID, owner, scope, and approver.
2. **Select restore point:** based on fault time, RPO, integrity status, and independent backup catalogs.
3. **Verify backup:** manifest, checksum/auth tag, signature if present, key ID, and incremental/WAL dependencies.
4. **Isolated restore:** prevent user traffic or automated outbound emails/tokens from running against unverified data.
5. **Replay transactions:** bring the DB to a consistent PITR boundary.
6. **Restore key access:** verify KMS/KEK/pepper versions under approved permissions; never export keys to temp files.
7. **Security reconciliation:** apply post-snapshot password resets, account disables, token consumptions/revocations, MFA updates, and session revocations.
8. **Inspect credentials:** check scheme/format/cost allowlists, untruncated PHC strings, metadata, and input profiles.
9. **Functional testing:** test account login, password mismatch, resets, MFA, session revocation, rate limiting, and rehash-on-login.
10. **Open traffic:** canary/regional rollout while monitoring error rates, latency, unexpected login successes, and audits.

### 11.2. Never dispatch emails or tokens automatically from restored data

Outbox tables in old backups may hold unsent "send reset link" events. Starting workers immediately after restore can resend expired or revoked emails/tokens.

Before enabling workers:

- Reconcile outbox events by operation ID and delivery status.
- Check token expiry, purpose, and generation.
- Drop or invalidate uncertain side effects.
- Ensure idempotent retries never re-issue old credentials.

### 11.3. Restoring peppers and backup encryption keys

Restores must verify two distinct key layers:

- **Backup keys:** needed to decrypt backup files.
- **Pepper keys:** needed if password verification depends on peppers.

Decrypting a backup does not guarantee password verification will work. Neither can you skip peppers when key services fail and test passwords differently. If keys are missing, stop at the recovery gate and follow approved key-recovery procedures.

## 12. Integrity, authenticity, and backup testing

A backup file existing on disk does not make it a valid backup. Verify **integrity, authenticity, decryptability, and restorability**.

### 12.1. Integrity checks

- Use checksums/manifests to catch corruption in transit and storage.
- Use AEAD authenticated encryption to catch tampered ciphertext or metadata.
- Sign manifests or use independent authentication mechanisms when required by the threat model.
- Verify incremental/WAL chains are complete and ordered.
- Track integrity check results in catalogs, not scattered logs.

Checksums do not stop intentional tampering if attackers can rewrite both data and checksums. Use independently protected **authentication/integrity keys** matching your threat model.

### 12.2. Restore drills

Run periodic test restores:

| Check | Pass criteria |
| --- | --- |
| Exact restore point | Manifest/ID, timestamps, and dependencies match |
| Backup decryption | Valid key access, authenticated decryption succeeds |
| Database restore | Schemas, indexes, and transactional consistency valid |
| Credential records | Encoded hashes untruncated, metadata preserved |
| Pepper access | Required versions reachable via KMS/HSM under permissions |
| Password verify | Synthetic test credentials match/mismatch accurately |
| Revocation reconciliation | Password resets, account disables, and token revocations do not resurrect |
| Session state | Stale sessions handled per recovery policy |
| Retention | Test backups and temporary data purged per lifecycle |
| RTO/RPO | Measured results recorded and compared to targets |

### 12.3. Never use real passwords in restore drills

Use dedicated synthetic test accounts and passwords. Never ask staff for production passwords, never export real credentials to "test login," and never place production encoded hashes in under-controlled test environments.

### 12.4. Testing cadence

Cadence depends on criticality, rate of change, RPO/RTO, and governance mandates. Verify:

- Backup job completion and reasonable sizes.
- Integrity/manifests.
- Decryptability under current key lifecycles.
- Full restores and PITR.
- Credential/revocation reconciliation workflows.
- Cross-region recovery capability.

A green **"backup job succeeded" report never replaces a restore test**.

## 13. Retention, deletion, and user data erasure requests

When users delete accounts or request data erasure, primary databases update promptly while backups remain within retention. Policies must state transparently:

- Whether backed-up data deletes immediately or ages out with backup retention.
- Whether individual records can be removed from immutable backups.
- Which tombstone/deletion ledger applies when restoring backups holding deleted records.
- How copies, object versions, WALs, and archives are handled upon expiration.
- Which legal holds delay deletion and who approves them.

### 13.1. Restores must honor deletion tombstones

If an account was deleted after backup time, restoring an old snapshot can reintroduce it. An independent **deletion ledger/tombstone** or authoritative deletion events can be reapplied post-restore so deleted accounts never resurrect unintentionally.

Never treat deletion from the primary DB as sufficient while old snapshots remain. Check which backups are restorable and ensure restores **reapply valid deletion decisions**.

### 13.2. Never promise instant deletion when immutable storage forbids it

If immutable retention locks objects until a set date, never claim backups vanished immediately upon account deletion. Communicate retention policies and access controls accurately while deleting from live systems and unlocked copies per rules.

### 13.3. Cleaning up temporary restore data

Restore environments routinely generate extra copies:

- Temporary databases and volume snapshots.
- Decrypted dump files.
- WAL staging and scratch storage.
- Local caches/indexes.
- Test accounts/credentials.
- Recovery tool logs.

These temporary plaintext copies require tight access controls and **short, explicit deletion deadlines**. Never let a restore test turn into an ungoverned shadow backup.

## 14. Backup retention and password KDF types

Retention does not alter how each algorithm verifies, yet it governs **how long old hashes remain stored** and recoverability.

| Algorithm | Common metadata in backups | Risk if old backup leaks |
| --- | --- | --- |
| **Argon2id** | PHC string, version, `m/t/p`, salt, digest | Offline guessing at stored cost |
| **bcrypt** | Prefix/version, cost, salt, digest | Offline guessing; watch legacy 72-byte behavior |
| **scrypt** | `N/r/p`, salt, `dklen`, digest, scheme format | Offline guessing and risk of cost metadata abuse on restore |
| **PBKDF2-HMAC** | PRF, iterations, salt, digest length | Offline guessing at historical iterations/PRF |
| **Legacy MD5/SHA-1/raw SHA-256** | Scheme marker, salt if any, digest | Extremely fast offline cracking; prioritize incident/migration review |

### 14.1. Backups do not upgrade hashes

A backup is a **point-in-time snapshot**, not a password KDF execution. If a snapshot holds `m=32768,t=2`, restoring it brings back that exact record unless post-restore migration/reconciliation updates it.

Never edit hashes directly inside backup files to change parameters. Preserve backup integrity, restore per workflow, and upgrade credentials from verified passwords or forced resets.

### 14.2. Never slash retention in ways that break recoverability

Upon discovering weak legacy hashes, shortening retention reduces lingering copies, yet deleting needed restore points before replacement points are restore-tested can destroy recoverability. Follow sequence:

1. Create and verify new policy-compliant backups.
2. Check incremental/WAL dependencies.
3. Shift operations or transition as planned.
4. Only after new points are validated let lifecycles expire old copies.
5. Handle credential compromise separately if old hashes were accessed.

## 15. Monitoring and auditing retention

Track backup lifecycles via metrics and events using a **bounded schema**.

### 15.1. Metrics to collect

| Metric | Meaning |
| --- | --- |
| `backup_job_success_total` / failure | Backup completion rate |
| `backup_age_seconds` | Age of newest recovery point |
| `backup_size_bytes` | Storage volume by backup class |
| `backup_restore_test_duration_seconds` | Restore drill execution time |
| `backup_integrity_failure_total` | Checksum/authentication/manifest failures |
| `backup_expired_pending_delete` | Expired objects awaiting deletion |
| `backup_replica_lag_seconds` | Cross-region replication lag |
| `backup_key_unavailable_total` | Inability to reach keys required for restore |
| `backup_restore_reconciliation_conflict_total` | Credential/revocation conflicts on restore |
| `backup_legal_hold_count` | Active holds, grouped by controlled type/owner |

Never use emails, usernames, password hashes, salts, or tokens as metric labels. Emit backup IDs / restore point IDs only in access-controlled audit logs with bounded cardinality; keep metrics aggregated by class/region/outcome.

### 15.2. Audit events

Synthetic event example:

```json
{
  "event": "backup.retention.expiration",
  "backup_class": "daily_snapshot",
  "outcome": "deleted",
  "policy_id": "auth-database-retention-v1",
  "region": "example-region",
  "correlation_id": "example-operation-204"
}
```

Audits must record:

- Who created, read, restored, deleted, or placed holds.
- Principals/roles and approval references.
- Backup class, policy ID, timestamp, and outcome.
- KMS unwrap/rewrap and key lifecycle events.
- Integrity/restore outcomes.

**Never write backup contents, password hashes, peppers, or decryption keys** into audit events. Protect audit logs from alteration or deletion alongside backups.

### 15.3. Alerts to configure

- No successful backup within the RPO threshold.
- Latest backup too old or WAL gap detected.
- Integrity checks failing.
- Keys needed for restores scheduled for disabling/deletion.
- Expired backups with lingering replicas/versions.
- Restore drills exceeding RTO.
- Unexpected legacy record ratios or credential state anomalies post-restore.
- Backup reads or key unwraps outside approved schedules/roles.

## 16. If a backup containing password hashes leaks

Backup breaches can expose hashes even when the production database remains untouched. Well-encrypted backups where attackers acquired only ciphertext without keys require a different assessment than decrypted backups or exposed keys.

### 16.1. Scenario classification

| Scenario | Initial risk assessment |
| --- | --- |
| Ciphertext-only exposure, keys safe, integrity intact | Audit key separation, KMS access, and whether attacker can obtain keys |
| Plaintext backup with Argon2id/bcrypt/scrypt/PBKDF2 hashes exposed | Offline password guessing possible |
| Backup with MD5/SHA-1/raw SHA-256 hashes exposed | Substantially faster cracking risk |
| Both DB and pepper/key material exposed | Expanded impact; assess exact scheme |
| Decrypted restore dump exposed | Equivalent to dumping live contents including PII and credential hashes |
| Logged request bodies inside backup exposed | Plaintext passwords/tokens may leak; treat as secret compromise |

### 16.2. Response steps

1. **Stop further access:** revoke public/share access and lock abused principals or paths.
2. **Preserve evidence:** retain needed audit/access logs per procedure; avoid pasting extra secrets into tickets.
3. **Identify the backup:** scope, timestamp, retention, regions, object versions, ciphertext/plaintext status, and key access.
4. **Identify contents:** hash schemes/costs, PII, reset/session tokens, pepper references, and log payloads.
5. **Assess offline risk:** KDF strength, account counts, password leaks/reuse risk, and key exposure likelihood.
6. **Revoke/rotate credentials as warranted:** reset passwords, revoke sessions/refresh tokens, recovery tokens, API keys, or peppers per plan.
7. **Control remaining copies:** lock down access, expire/purge per retention and legal holds; verify replicas/archives.
8. **Post-incident monitoring:** unusual logins, credential stuffing, reset spikes, and backup accesses.
9. **Notify and report:** fulfill internal, regulatory, and contractual duties where applicable.
10. **Fix root causes:** access policies, KMS, lifecycles, logging, restore drills, and operator privileges.

Never claim deleting current backups revokes copies attackers already stole. If plaintext passwords leaked, **rehashing the same password is insufficient**; secrets must be changed.

## 17. Common mistakes in retention and recovery

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Keeping all backups indefinitely | Expands hash/PII stores and breach scope | Purposeful retention with owners and expiry |
| Deleting backups too early | Leaves zero clean recovery points | Tie retention to RPO/RTO, restore tests, and dependencies |
| Deleting only primary objects | Replicas/versions/archives linger | Lifecycle covers all copies |
| Backing up DB without WAL or required metadata | PITR fails or restores inconsistently | Manage backup chains and manifests |
| Plaintext backups for "easy restore" | Storage breach leaks hashes/PII directly | Envelope encryption and key separation |
| Storing peppers alongside DB backups | Single leak compromises both layers | Manage peppers separately |
| Deleting KEKs while backups are still retained | Backups become undecryptable/unrestorable | Align key retention with backup retention |
| Keeping shared keys forever | Expired backups remain decryptable | Key separation, rotation, and lifecycles |
| Confusing immutable backups with encrypted backups | Contents remain readable | Encryption and immutability are distinct controls |
| Restoring old snapshots without reconciliation | Old passwords, used tokens, or disabled accounts resurrect | Security ledger, version/epoch, session revocation |
| Starting outbox workers immediately post-restore | Resends old emails/tokens or duplicates side effects | Reconcile outbox before starting workers |
| Checking only "backup job succeeded" | Unverified whether restores actually work | Restore drills and end-to-end tests |
| Rehashing hashes inside backup files | Breaks integrity, lacks plaintext passwords | Keep backups intact; migrate on verify/reset |
| Assuming live rehashing fixes old backups | Pre-migration snapshots still hold weak hashes | Separate retention and incident response |
| Leaving restore workspaces uncleaned | Plaintext dumps linger outside lifecycles | Controlled staging/temp deletion |
| Legal holds lacking owners/review dates | Indefinite retention exceptions | Holds require scope, approvals, and review dates |
| Logging overly detailed backup IDs/secrets | Introduces new leak paths | Minimal audit schema and tight permissions |

## 18. Scenario exercises

### Scenario A: hashes upgraded, yet backups still retain legacy bcrypt

An application migrates accounts to Argon2id. Operations sees zero bcrypt left in the live DB and assumes legacy-hash risk is gone, while last month's snapshot still sits in storage.

**Analysis:** The snapshot still retains bcrypt hashes and historical salts/costs. Inventory backups and replicas, hold within approved retention, lock down keys/access, and expire cleanly via lifecycle. If exposed, evaluate password resets; DB rehashing never alters existing copies.

### Scenario B: keeping backups for 10 years "just in case"

No legal requirement or recovery objective mandates 10 years, yet every credential snapshot is archived indefinitely.

**Analysis:** Retention must tie to purpose. Separate operational, DR, archive, and legal-hold tiers; assign expiries, owners, and replica cleanup. Never use cheap storage to justify keeping credential data forever.

### Scenario C: restoring database after a password reset

A user resets their password on Day 10. On Day 12, the system restores Day 01's snapshot, bringing back the old hash and an unused reset token.

**Analysis:** Restores must reconcile post-snapshot password changes and token consumptions, advance credential epochs or apply revocation ledgers, and invalidate uncertain sessions/tokens prior to opening traffic.

### Scenario D: KMS key deleted prior to backup expiry

A key cleanup job deletes a KEK after 90 days while monthly archives stay retained for 1 year.

**Analysis:** Backups still exist yet cannot be decrypted. Key lifecycles must cover all restorable backups; if rewrapping/rotating, verify all copies and manifests before destroying old keys.

### Scenario E: immutable backup contains a deleted account

A user deletes their account; the primary DB removes it, while WORM backups remain locked for 30 days.

**Analysis:** Never promise backups vanished immediately if retention locks forbid it. Restrict access, delete from primary, apply tombstones on restore, and let lifecycles expire objects/copies per policy.

### Scenario F: green backup dashboard, failed restore

Nightly backups report green, yet a restore drill fails because the matching pepper key is missing.

**Analysis:** Job success does not prove authentication recovery. Verify key lifecycles, pepper recovery, and KMS rights in restore drills; never skip peppers just to allow logins.

### Scenario G: backup deleted in one region only

An expired object is deleted from the primary bucket while cross-region replicas and object versions persist.

**Analysis:** Retention spans versions, replicas, archives, and dependencies. Verify deletion state across every location; never mark complete based on one bucket.

### Scenario H: restore replays reset emails

A snapshot outbox holds unsent events. Post-restore, workers start and mail old reset links even though tokens were redeemed post-snapshot.

**Analysis:** Pause side-effect workers, reconcile operation IDs and token states, and re-enable only after purging expired/processed events. Enforce idempotency so old credentials never replay.

### Scenario I: plaintext dump file left in temp directory

A backup is securely encrypted, yet an operator decrypts an SQL file into a shared directory for inspection and forgets to delete it.

**Analysis:** A plaintext restore workspace creates a new sensitive copy. Use isolated environments, restricted permissions, encrypted volumes, short TTLs, and verified post-restore deletion.

### Scenario J: backup holding MD5 hashes leaks

An old archive suffers unauthorized access. Current DB uses Argon2id, yet the archive contains MD5 password hashes for some accounts.

**Analysis:** Those MD5 hashes remain rapidly crackable. Identify affected accounts/credentials, mandate resets/password changes per risk assessment, revoke sessions, and secure/expire archives/replicas; never assume current Argon2id protects old copies.

## 19. Retention and recovery test matrix

| Scenario | Expected outcome |
| --- | --- |
| Newly created backup | Manifest, timestamp, policy ID, and encryption metadata complete |
| Tampered/corrupt backup | Integrity/authentication checks fail; never restore blindly |
| Expired backup | Lifecycle handles primary, replicas, versions, and archives per policy |
| Missing WAL chain segment | Restore blocks or picks another valid restore point |
| KMS key unavailable | Recovery halts safely and alerts; never substitutes arbitrary keys |
| Pepper key unavailable | Pepper never skipped; enters key recovery workflow |
| Restoring old snapshot | Post-snapshot password changes, revocations, and token consumptions reconciled |
| Disabled/deleted account | Never reactivates automatically when traffic opens |
| Used reset token | Never reappears as unused |
| Stale sessions | Revoked or forced to re-authenticate per policy |
| Stale outbox event | Does not resend processed reset/activation messages |
| Credential PHC string | Untruncated; format/cost allowlist valid |
| Legacy hashes in backup | Unmodified in place; retention and incident policies apply |
| Restore workspace | Temp plaintext files protected and deleted on short deadline |
| Legal hold | Holds only approved scope, owner, and review date |
| Key rotation | Unexpired backups decrypt via approved key paths |
| Crypto-erasure | Zero remaining wrapped keys/replicas/escrows out of scope |
| Restore drill | Measures RPO/RTO and completes auth smoke tests |
| Backup breach drill | Classifies ciphertext/plaintext and triggers credential response |

### 19.1. Recovery gate verification pseudocode

```text
GIVEN snapshot S restored into an isolated environment
AND S contains credential_version = 4
AND security ledger records a committed password reset at version = 5
WHEN recovery reconciliation runs
THEN credential must not roll back to version 4
AND consumed reset tokens must not become reusable
AND sessions from old epochs are revoked or forced to re-authenticate
AND traffic opens only after account/MFA/credential checks pass
```

### 19.2. Retention verification pseudocode

```text
GIVEN backup B expired under policy P
AND B has primary object, replicas, object versions, and WAL dependencies
WHEN lifecycle expiration runs
THEN delete only when the dependency graph permits
AND all in-scope copies are processed or marked with hold state
AND keys are destroyed only when zero backups still require decryption
AND audits store outcomes without backup contents or secrets
```

## 20. Backup retention implementation checklist

- [ ] Inventoried all backup sources: credential DB, account metadata, WAL/binlogs, snapshots, logs, exports, replicas, and archives.
- [ ] Identified which backups contain password hashes, salts, token digests, session metadata, PII, or legacy schemes.
- [ ] Excluded plaintext passwords from backups; avoided plaintext exports for restore convenience.
- [ ] Defined **RPO/RTO** and backup frequency aligned with real recovery capability.
- [ ] Established retention by backup class, purpose, owner, expiry, policy ID, and legal/security holds.
- [ ] Aligned full/incremental/WAL/PITR retention consistently across dependencies.
- [ ] Encrypted backups before storage and in transit using envelope encryption/AEAD where appropriate.
- [ ] Separated backup read, backup decrypt, and retention admin permissions; audited sensitive actions.
- [ ] Managed backup DEKs/KEKs independently from **password peppers** and TLS keys.
- [ ] Retained KMS/pepper keys as long as backups or credentials still require them for recovery/verification.
- [ ] Maintained rotation/rewrap plans and tested historical backups after key changes.
- [ ] Covered primary, replicas, object versions, archives, WALs, and exports in retention expiration.
- [ ] Bounded immutable/WORM retention by duration, scope, and owner; never confused immutability with encryption.
- [ ] Tracked approvals, scopes, review dates, and release criteria on legal/security holds.
- [ ] Left encoded hashes/costs untouched inside backups; rehashed only from verified passwords or via resets.
- [ ] Enforced isolated restores, integrity verification, WAL replay, and security reconciliation.
- [ ] Prevented restores from resurrecting old passwords, disabled accounts, consumed reset/invitation tokens, or revoked sessions.
- [ ] Maintained independent credential versions/epochs or security ledgers to detect state rollbacks.
- [ ] Paused outbox/notification workers until reconciliation finishes.
- [ ] Conducted periodic restore drills measuring RPO/RTO, testing peppers/KMS, and running synthetic auth smoke tests.
- [ ] Deleted restore workspaces, plaintext dumps, staging, and caches on short, verified lifecycles.
- [ ] Excluded passwords, hashes, salts, peppers, tokens, and backup payloads from metrics/audits.
- [ ] Maintained incident playbooks for leaked backup ciphertext, plaintext hashes, and request-body secrets.
- [ ] Mandated secret changes if plaintext passwords leak in backups; rehashing the same password is insufficient.

**Conclusion:** **Backup retention** in password hashing systems must balance recoverability against how long sensitive authentication data persists. Safe backups require **clear durations, sound encryption and key management, governance over all copies, integrity checks, and periodic restore drills**. In particular, restoring old snapshots must reconcile password changes, token consumptions, account disables, and session revocations so revoked credentials never resurrect. Combining purposeful retention with **Argon2id/bcrypt/scrypt/PBKDF2, salts, work factors, pepper/key lifecycles, and recovery gates** enables organizations to recover services while preserving authentication correctness and security.
