# Backup rotation: securely rotating backups for password hashing systems

## 1. What is backup rotation?

**Backup rotation** is the policy for creating, rotating, retaining, and retiring backups on a schedule or upon events so a system can recover from faults, ransomware, accidental deletions, data corruption, or infrastructure outages. A backup rotation cycle defines **which backups are created, which are retained, which move to long-term archive storage, which expire, and how recoverability is proven**.

For password authentication systems, backup rotation carries special significance. Credential databases typically hold password hash records, salts, KDF parameters, and account metadata. Even without storing plaintext passwords, these records can still be used for **offline guessing** if a backup is stolen. Moreover, systems may rely on peppers, backup encryption keys, token signing keys, MFA state, recovery codes, audit logs, and login sessions. Restoring in the wrong order can resurrect old passwords, already-used tokens, or revoked factors.

The **"Backup Rotation"** lesson belongs to the **Backup and Recovery** chapter of the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module. The module focuses on storing and verifying passwords securely against offline guessing, distinguishing password hashing from general encryption; comparing Argon2id, bcrypt, scrypt, and PBKDF2; using salts, tuning computational cost, upgrading hashes, and protecting login flows. Within this scope, backup rotation must safeguard **both credential records and the keys and state needed to restore the service properly**.

### Learning outcomes

After this lesson, you will be able to:

- Distinguish **backup rotation**, **key rotation**, **password hash migration**, and **session/token rotation**.
- Schedule full/incremental backups, PITR, retention, archives, and immutable/offline copies.
- Protect backups holding Argon2id/bcrypt/scrypt/PBKDF2 records through encryption, access control, and copy governance.
- Manage relationships among backup encryption keys, KMS/KEKs, data encryption keys, and pepper versions.
- Restore databases alongside audit events, MFA/recovery state, and session policies without resurrecting revoked credentials.
- Set RPO/RTO targets, verify restores, drill key-loss scenarios, and dispose of expired backups.
- Build runbooks, tests, and evidence for every backup rotation cycle.

## 2. Four distinct rotations never to confuse

| Activity | What changes | Goal | Is plaintext password required? |
| --- | --- | --- | --- |
| **Backup rotation** | Backups, snapshots, archives, media, and retention schedules. | Maintain safe, verifiable recovery points over defined windows. | **No.** |
| **Backup encryption key rotation** | Backup encryption keys or DEK-wrapping keys (KEKs). | Limit key lifetime, handle compromise, and manage encryption lifecycles. | **No**, though decryption capability for old backups must be preserved. |
| **Pepper rotation** | Peppers/key versions used in peppered password verifier designs. | Rotate the supplemental secret protecting password hashes. | **Typically requires original password** to build new verifiers; architecture-dependent. |
| **Password hash migration** | Algorithm, version, or cost in credential records. | Upgrade Argon2id/scrypt/bcrypt/PBKDF2 profiles. | **Yes**, typically on valid login/change/reset. |
| **Session/token rotation** | Session IDs, refresh tokens, signing keys, or authentication epochs. | Revoke and bound lifetime of active access. | **Not necessarily**, though requires session authentication and policy. |

**Backup rotation does not automatically upgrade password hashes.** Taking a new backup of an old bcrypt database simply produces a fresh backup of old bcrypt records. Likewise, rotating backup encryption keys does not rotate peppers, and rehashing passwords does not erase older backups.

## 3. Why do credential database backups remain highly sensitive?

A credential record may use PHC/MCF format or an equivalent schema:

- Algorithm name and version, e.g., Argon2id or bcrypt.
- Memory/time/parallelism parameters or cost/iterations.
- Random salt.
- Digest / password verifier.
- Profile metadata, pepper key ID, or password version if used by the app.

**Salt is not secret**, yet the complete record remains sensitive because an attacker can extract records and test candidate passwords offline. Strict access controls on the primary database do not protect a dump downloaded to a laptop, an archive bucket, or a shared backup account.

Related data categories also require classification:

| Data in or near the authentication system | Sensitivity | Backup note |
| --- | --- | --- |
| Argon2id/bcrypt/scrypt/PBKDF2 password hash records | **High** | Encrypt backups; restrict readers and retention. |
| Salts and KDF parameters | Not independently secret, yet part of credential records | Never strip from records and publish; protect whole records. |
| Pepper or HMAC key | **System-level secret** | Never store plaintext with DB backups; manage separately via KMS/HSM/secret manager. |
| Backup encryption key / DEK / KEK | **Cryptographic secret** | Separate key recovery process and appropriate dual control. |
| TOTP seeds, recovery codes, reset-token verifiers | **High** | Back up under the same secret classification; protect used/revoked state. |
| Session signing keys, refresh-token verifiers | **High** | Recovery must coordinate session revocation and key versions. |
| Audit events for password resets, MFA revocations, account locks | Sensitive for privacy and security | Requires integrity, retention, and replay/reconciliation capability. |
| Application logs | May contain secrets if misconfigured | Never assume logs are clean; check policy before archiving. |
| User profiles and identity data | Sensitive per data policy | Access control, encryption, and purposeful retention. |

**A backup containing password hashes is not "harmless" just because the system stores no plaintext.** Enforce controls commensurate with credential material.

## 4. The 3-2-1-1-0 model and backup defense layers

A common formulation of backup strategy is:

- **3 copies of data:** production data plus at least two copies.
- **2 distinct media types or storage domains:** avoid a single failure wiping all copies.
- **1 copy in a separate/off-site location:** reduce single-site outage risk.
- **1 offline or immutable copy:** defend against ransomware and unauthorized deletion.
- **0 undetected errors in recovery testing:** backups must be verified for integrity and restorability, not just job-success flags.

This is a **reference model**, not a rigid mandate identical for every organization. Cloud architectures may use multiple accounts/regions and immutable object storage instead of offline tape, provided fault domains and admin privileges are genuinely separated.

### High-level architecture diagram

~~~mermaid
flowchart TD
    A["Production credential DB"] --> B["Snapshot / full + incremental / WAL"]
    B --> C["Encrypt with backup data key"]
    C --> D["Primary backup vault"]
    C --> E["Separate account / region"]
    C --> F["Immutable or offline copy"]
    G["KMS/HSM key hierarchy"] --> C
    H["Backup catalog + manifest"] --> D
    H --> E
    H --> F
    D --> I["Restore test in isolated environment"]
    E --> I
    F --> I
    I --> J["Integrity + credential + auth-flow validation"]
~~~

### Never place all copies inside one trust boundary

If a production administrator can delete the database, backups, KMS keys, and audit logs from the same account, ransomware or a compromised admin account can destroy everything. Consider:

- Separating backup accounts/projects/subscriptions from production.
- Separating backup creation rights from deletion or retention-modification rights.
- Immutable retention / Object Lock protecting against even standard administrators.
- Off-site/offline copies with independent credentials and access paths.
- Strong MFA, multi-person approval, and auditing for deletions and restores.
- Ensuring backups are never auto-mounted into production as writable volumes.

## 5. Scheduling backup rotation and retention

No single backup schedule fits every system. Schedules must derive from **RPO**, **RTO**, data change rates, cost, legal obligations, and real recovery capability.

- **RPO (Recovery Point Objective):** maximum tolerable data loss measured in time.
- **RTO (Recovery Time Objective):** target duration to restore service operations.
- **Retention:** how long each backup or archive tier is kept.
- **Expiration/deletion:** when a backup expires and is removed per policy.
- **Legal hold:** approved exception preserving data for legal/investigative obligations.

### Illustrative schedule example

| Copy type | Example schedule | Example retention | Purpose |
| --- | --- | --- | --- |
| Transaction log/WAL/binlog | Continuous or short intervals | Sufficient to satisfy RPO | Point-in-time recovery. |
| Incremental backup | Daily | 14–30 days | Fast recovery to recent points. |
| Full backup | Weekly | 4–8 weeks | Periodic standalone recovery points. |
| Archive backup | Monthly | Per data/legal requirements | Long-term recovery or audit. |
| Immutable copy | Every major backup cycle | Per anti-ransomware policy | Protection against deletion/overwriting. |

These timeframes are **design examples only**, not universal retention recommendations. For credential databases, keeping backups too long extends the window in which attackers could obtain older weak hashes; keeping them too short risks failing investigations, compliance, or recovery. Data owners and security/legal must approve retention durations.

### Scheduling must account for dependencies

A database backup alone may not suffice if service restoration also requires:

- Compatible application schema/version.
- KMS keys or key versions capable of decrypting backups.
- Valid pepper key IDs and access paths to historical key versions.
- Audit events generated after the snapshot timestamp.
- MFA, recovery code, session, and authentication epoch state.
- KDF writer/reader configuration and legacy allowlists.
- DNS, certificates, network policies, and secret manager permissions.
- Runbooks and authorized restore approvers.

Record these dependencies in the **backup catalog/restore manifest**. Never place secret values inside manifests.

## 6. Backup consistency: snapshots must reflect a recoverable state

Authentication systems often span multiple datastores. Snapshotting the credential DB at time A, audit logs at time B, MFA store at time C, and session state at time D can leave partial restores inconsistent.

Example:

1. User changes password at 10:05.
2. Credential DB records the new hash and new password version.
3. Session store revokes old refresh tokens.
4. MFA store updates factors after the user swaps devices.
5. Credential DB backup was taken at 10:00 while MFA/session backups were taken at 10:10.

Post-restore, the database reverts to the old password while sessions/factors reflect the new state. This is not merely a data bug; it can create **authentication paths inconsistent with user history**.

### Choosing a consistency strategy

| Backup approach | Characteristics | What to control |
| --- | --- | --- |
| Database-native snapshot/backup | Uses the DB's native transactional consistency. | DB version, transactions/WAL, and snapshot timing. |
| Point-in-time recovery (PITR) | Restores a base backup then replays transaction logs to a chosen point. | WAL/binlog continuity, timelines, and target timestamp. |
| Multi-datastore snapshots | Snapshots multiple services across a window. | Not automatically globally atomic; requires event reconciliation. |
| Event-log-based backup | Restores a snapshot then applies post-snapshot events. | Events must be durable, ordered/versioned, and idempotently replayable. |
| Application export | Saves data via API/exporter. | Must guarantee no missing records, metadata, or transactional invariants. |

**Never assume simultaneous snapshots across multiple services form a global atomic transaction.** If an architecture requires cross-store recovery, establish a consistent checkpoint or an explicit reconciliation workflow.

## 7. Backup encryption: encrypting copies and managing keys

Credential database backups must be encrypted in transit and at rest. A common pattern is **envelope encryption**:

1. Generate a **data encryption key (DEK)** for a backup or backup group.
2. Encrypt backup data with the DEK using an approved AEAD algorithm.
3. Use a **key encryption key (KEK)** managed in KMS/HSM to wrap the DEK.
4. Store ciphertext, wrapped DEK, key ID/version, and non-secret metadata in the manifest.
5. On restore, authorized operators use KMS/HSM to unwrap the DEK and decrypt the backup.

~~~mermaid
flowchart TD
    A["Credential DB snapshot"] --> B["Backup encryption process"]
    C["Per-backup DEK"] --> B
    B --> D["Encrypted backup object"]
    E["KMS/HSM KEK version"] --> F["Wrap DEK"]
    C --> F
    F --> G["Wrapped DEK + key ID/version"]
    D --> H["Backup vault + manifest"]
    G --> H
    H --> I["Authorized restore workflow"]
    I --> J["KMS unwrap with approval"]
    J --> K["Decrypt and validate in isolation"]
~~~

### What never to do

- Never store plaintext DEKs/KEKs in the same bucket, database dump, or manifest file.
- Never hard-code keys into backup scripts, container images, repositories, or unprotected CI variables.
- Never reuse one key across backup encryption, peppers, session signing, and unrelated uses just to reduce key counts.
- Never grant backup writer accounts read access to peppers when they only need to encrypt ciphertext.
- Never log plaintext keys, unwrapped secret responses, or commands containing keys.
- Never assume KMS keys are "always available"; key disabling, deletion schedules, regional outages, or policy edits can break backup decryption.

**Backup encryption does not replace access control and integrity.** Verify checksums/signatures/manifests, authenticate backup provenance, prevent copy substitution, and control who can restore into production.

## 8. Distinguishing backup encryption key rotation from backup rotation

These two workflows are related yet independent.

| Change | Example | Impact on existing backups |
| --- | --- | --- |
| **Backup rotation** | Create new full backups, expire old ones per retention. | Adds/removes copies on schedule. |
| **KEK rotation** | Switch from KMS key version K1 to K2 for wrapping DEKs. | Old backups may still require K1 to unwrap DEKs unless DEKs are rewrapped. |
| **DEK rotation** | Generate fresh data keys for subsequent backups or re-encrypt data. | Existing ciphertext still needs the old DEK or a migration process. |
| **Re-encryption/rewrap** | Unwrap/retain DEK and rewrap under a new KEK, or re-encrypt backup data. | Must verify decryptability and integrity after conversion. |
| **Retention expiration** | Delete expired backups. | May be a prerequisite before retiring old key versions once nothing needs them. |

### Key lifecycle example

Suppose January–March backups use DEKs wrapped by KEK version K1; from April onward, new backups use K2.

- If old backups are **not rewrapped**, restores still require K1.
- If K1 is disabled or destroyed before old backups expire, the organization can **lose decryption capability**.
- You may rewrap old DEKs to K2 if KMS/architecture supports it, provided you test restores and update manifests.
- Some KMS platforms manage versions internally without permitting raw key export. In that case, keep old key versions usable under policy or run provider-supported re-encryption/rewrapping.
- Never delete a key solely because a new key was created; cross-check **every dependent backup, replica, archive, and legal hold**.

### Key lifecycle matrix

| Key | Used for | What backup/recovery needs | On rotation |
| --- | --- | --- | --- |
| Backup KEK | Wrapping DEKs | Keep unwrap access for all retained backups or rewrap beforehand. | Create new version, test old/new restores. |
| Backup DEK | Encrypting a backup or group | Store wrapped DEK and metadata alongside ciphertext per design. | Use fresh DEK for new backups; manage old copies per retention. |
| Pepper | Supplementing verifier protection | Old key versions may be needed to verify legacy credentials. | Rehash on login/password change or dedicated rotation workflow. |
| Session signing key | Signing tokens/sessions | Determine which tokens remain valid post-restore. | Key ID, overlap window, revocation, and session epochs. |
| TOTP encryption key (if seeds encrypted at rest) | Protecting seeds in DB | Recover key versions able to decrypt backed-up records. | Re-encrypt seeds or keep old versions during migration. |

## 9. Peppers and backups: do not bundle secret keys into database dumps

Some architectures use a **pepper** or external HMAC key outside the database as an extra layer protecting password verifiers. For example, an app might apply HMAC with a pepper after a KDF or follow a construct approved by security architecture/libraries. The exact design dictates verification and rotation; never naively concatenate peppers onto passwords without a clear cryptographic design.

### Backups must preserve verifiability without leaking peppers

- Credential database backups may store `pepper_key_id`/`version` if the design needs it.
- Pepper material is managed separately in KMS/HSM/secret manager; **never attach plaintext peppers to DB backups**.
- Disaster recovery procedures must verify service identities can access the required key versions.
- If KMS/HSM uses separate replication/backups, verify RPO/RTO, recovery permissions, standby regions, and approvers.
- Never copy peppers into a broadly accessible backup bucket just to "make sure everything is in one place."
- If keys are non-exportable, maintain a KMS/HSM or provider-backed recovery plan; never invent a new pepper and expect old hashes to verify.

### Pepper rotation differs from backup rotation

If legacy credential records depend on pepper version K1, creating K2 **does not automatically migrate legacy records to K2**. Depending on design, the verifier needs K1 until records transition. Losing K1 prematurely prevents legitimate users from signing in with valid passwords.

Rehash-on-login can migrate records when users supply valid plaintext passwords. Inactive accounts, however, won't transition automatically. Choose between retaining legacy keys under strict control, forcing resets/recovery for remaining cohorts, or executing a tailored migration workflow. **Never delete pepper K1 simply because backup key K2 rotated.**

## 10. Restores can resurrect old passwords and revoked state

This is a critical risk specific to authentication systems.

Example:

1. Database backup at 09:00 stores the hash of an old password.
2. User changes password at 10:00; new hash is stored.
3. Account compromise is detected and sessions are reset/revoked at 10:15.
4. Database outage strikes at 10:30.
5. Operations restores the 09:00 snapshot.

Restoring only the credential DB reverts to the **old password hash**. Without reconciling post-09:00 events, the old password can authenticate again. Likewise, redeemed recovery codes, consumed TOTP time-steps, removed MFA factors, locked accounts, or revoked sessions can roll back to stale states.

### States to reconcile post-restore

| State | Risk when restoring an old snapshot | Required control |
| --- | --- | --- |
| Password hash / password version | Old passwords become valid again. | Replay post-snapshot audit/event logs; force reset for scopes where latest state cannot be proven. |
| Account disabled/compromised | Locked accounts reopen. | Reconcile account state and incident actions. |
| Session/refresh token revocation | Revoked tokens work again if state rolls back. | Advance authentication epoch, revoke sessions, or rotate signing keys per design. |
| Pending MFA challenges | Expired or completed challenges reappear. | Cancel pending flows before restore; issue fresh challenges after verification. |
| TOTP replay markers | Previously used OTP codes may be accepted again. | Restore markers or advance MFA epoch / re-enroll per policy. |
| Recovery/backup codes | Used codes become unused again. | Reconcile consume events; if uncertain, revoke and issue fresh code sets. |
| Password reset tokens | Used/expired tokens reappear. | Revoke old tokens and initiate fresh flows. |
| Rate-limit/lockout state | Counters reset, allowing extra guessing attempts. | Initialize limiters conservatively and enforce source/global limits. |
| Pepper/key version | Old verifiers lack keys or use wrong keys. | Restore exact key versions; never fall back to skipping peppers. |
| KDF policy | Writers/readers revert to weak or incompatible profiles. | Reapply current policy post-restore; never trust stale snapshot config. |

### Post-snapshot source of truth

A safe workflow can maintain an **append-only audit/event log** or credential-change store independent of primary snapshots. During restore:

1. Pinpoint the exact snapshot/PITR timestamp.
2. Collect trusted security events generated after that point.
3. Reconcile password resets/changes, account disables, MFA factor updates, token consumptions/revocations, and incident actions.
4. Verify ordering, versions, and idempotency for each event.
5. Never replay events whose provenance or ordering cannot be verified.
6. If latest credential state cannot be proven, **revoke sessions and mandate controlled resets/recovery** rather than silently accepting stale state.

Reconciliation audit logs must themselves have integrity protection, separate write/read permissions, adequate retention, and independent backups. If audit events can also roll back or be altered by attackers, they cannot serve as a trusted source of truth.

## 11. Synchronized recovery of databases, audits, MFA, and sessions

A generalized recovery sequence:

~~~mermaid
flowchart TD
    A["Declare incident + isolate restore environment"] --> B["Select verified backup and timestamp"]
    B --> C["Restore credential DB + schema"]
    C --> D["Restore/recover KMS access and key versions"]
    D --> E["Validate hash format, pepper IDs and integrity"]
    E --> F["Replay trusted audit/security events after snapshot"]
    F --> G["Reconcile account/password/MFA/recovery state"]
    G --> H["Advance auth epoch or revoke stale sessions"]
    H --> I["Initialize conservative rate limits"]
    I --> J["Apply current KDF and security policy"]
    J --> K["Run authentication tests in isolation"]
    K --> L{"Security and integrity checks pass?"}
    L -- "No" --> M["Keep service isolated; investigate or require reset"]
    L -- "Yes" --> N["Controlled traffic restore and monitoring"]
~~~

This sequence is illustrative; in practice, KMS access must precede DB decryption, or schemas/secret managers may recover earlier. Runbooks must specify exact dependencies.

### Sessions and tokens after restore

If session state lives in a separate database or Redis instance, never assume it aligns with the credential DB. Options include:

- Revoking all sessions post-restore and requiring re-authentication.
- Incrementing a **global authentication epoch** so older tokens fail if the system enforces epochs.
- Rotating session signing keys when security warrants it and a transition plan exists for active tokens.
- Revoking refresh tokens and pending MFA/recovery challenges created prior to or during uncertain windows.

Not every restore mandates rotating every signing key. Base the decision on **whether keys leaked, whether token state is reconcilable, and session verification architecture**. Avoid blind key rotations that break verification across services.

## 12. RPO/RTO for credentials and dependencies

Password hashing RPO/RTO should never measure database restore time alone. A service might restore the DB in 30 minutes yet spend hours recovering KMS, peppers, MFA seeds, or audit state.

| Component | RPO question | RTO question |
| --- | --- | --- |
| Credential database | How many password changes/resets can be tolerated as lost? | How long to restore and validate hash records? |
| Audit/security event store | Can post-snapshot revoke/reset events be lost? | How long to replay/reconcile? |
| KMS/HSM/secret manager | Can any key versions or metadata be lost? | How long to restore unwrap/pepper access? |
| MFA state | Can enrollment/replay/used-code state be lost? | How long to recover or safely enforce re-enrollment? |
| Session/refresh state | Can revoked sessions return? | How long to revoke/advance epochs and re-issue sessions? |
| Backup catalog/manifest | Can location/key ID/checksum metadata be lost? | How long to locate the right backup and verify chains? |
| Application config | Could old writer/reader profiles accidentally return? | How long to deploy compatible configs and active policies? |

**Zero RPO** cannot be claimed merely by turning on replication; verify transaction scope, acknowledgements, failover semantics, and durability guarantees. **Meeting RTO** must be proven through timed restore drills.

## 13. Example backup rotation configuration

The YAML below shows a hypothetical policy. Values illustrate structure only; organizations must tailor them to RPO/RTO, regulatory mandates, scale, and storage providers.

~~~yaml
backup_policy:
  name: credential-store-prod
  classification: restricted
  schedule:
    transaction_logs: continuous
    incremental: daily
    full: weekly
    archive: monthly

  retention:
    incremental_days: 21
    full_weeks: 8
    archive_months: 12
    legal_hold: external_approval_required

  copies:
    primary_vault: separate_backup_account
    offsite_copy: separate_region
    immutable_copy: enabled
    offline_copy: required_for_critical_tier

  encryption:
    mode: envelope
    dek_scope: per_backup
    kek_reference: kms/backup-key/versioned
    plaintext_key_in_manifest: false

  restore:
    test_frequency: quarterly
    isolated_environment: required
    verify_integrity: true
    reconcile_security_events: required
    invalidate_stale_sessions: true

  credential_controls:
    password_hash_records_classification: restricted
    pepper_material_in_database_backup: false
    preserve_legacy_key_versions_until_migration_or_expiry: true
~~~

### How to interpret the policy

- **`classification: restricted`** is an illustrative internal label; map it to your organization's taxonomy.
- **`transaction_logs: continuous`** does not automatically guarantee zero RPO; verify collection, replication, and log restoration.
- **`immutable_copy: enabled`** requires verifying that retention locks genuinely block deletion by normal production admins.
- **`kek_reference`** is an identifier reference only; **it contains no key material**.
- **`pepper_material_in_database_backup: false`** indicates peppers are managed separately, never bundled in plaintext inside DB dumps.
- **`preserve_legacy_key_versions_until_migration_or_expiry`** must be backed by inventories of backups and credential records still depending on each key.

## 14. Manifests: record recovery metadata, never secrets

A backup manifest may record:

~~~json
{
  "backup_id": "credential-prod-2026-11-29T010000Z",
  "dataset": "credential-store",
  "snapshot_time_utc": "2026-11-29T01:00:00Z",
  "database_schema_version": "schema-v12",
  "application_compatibility": ["auth-reader-v7", "auth-reader-v8"],
  "backup_format": "encrypted-snapshot-v3",
  "encryption": {
    "algorithm": "approved-aead-profile",
    "kek_id": "backup-kek",
    "kek_version": "v4",
    "wrapped_dek_present": true
  },
  "integrity": {
    "checksum_algorithm": "sha256",
    "manifest_signature_present": true
  },
  "recovery_dependencies": [
    "credential-db",
    "security-audit-events",
    "kms-access",
    "mfa-state"
  ]
}
~~~

IDs, timestamps, and versions in this JSON are **synthetic example data**. Manifests never contain password hashes, salts, peppers, plaintext DEKs, recovery tokens, or personal identity data.

Manifests should be signed or integrity-protected by design, stored independently enough to locate backups, and never trusted solely because they sit next to backup files. If an attacker alters ciphertext, checksums/manifests and signatures must detect tampering. Plain checksums do not replace origin-authenticating signatures when attackers can modify both files and checksums.

## 15. Periodic backup rotation workflow

A cycle can be divided into these steps:

1. **Preflight:** check DB health, capacity, replication lag, KMS access, backup quotas, retention windows, and incident status.
2. **Choose consistency point:** establish snapshot transaction boundaries, WAL/binlog positions, or export points.
3. **Create backup:** full/incremental/PITR per schedule; never pass plaintext passwords in job metadata or CLI arguments.
4. **Encrypt:** use an appropriate DEK wrapped under an approved KEK version.
5. **Verify integrity:** checksums, signatures, catalog entries, object sizes, and upload completion.
6. **Replicate copies:** primary vault, separate region, and immutable/offline storage per tier.
7. **Restore test:** select both a new backup and an older retained backup, restore in isolation, and test dependencies.
8. **Confirm retention:** expire old backups only after newer backups are verified and policy permits.
9. **Audit:** record outcomes, versions, timestamps, actors/roles, alerts, and exceptions.
10. **Cleanup:** delete expired backups per policy, verify related replicas/exports/caches, and log deletions.

**Never delete an old backup immediately after uploading a new one.** The new backup may be corrupted, missing transaction logs, referencing the wrong key, or incompatible. Maintain at least one verified recovery point per policy before retiring prior backups.

## 16. Restore drills: proving recoverability

A backup job reporting **SUCCESS** proves only that the job script exited cleanly—not that data can be decrypted, parsed, and used for authentication.

### Minimum restore test checks

- Select one backup from the latest cycle and one older backup within retention.
- Verify manifest, signature/checksum, and provenance.
- Restore into an **isolated** environment with zero live user traffic routed.
- Confirm KMS/HSM can unwrap the DEK and decrypt data.
- Confirm schema and application reader compatibility.
- Verify credential records across schemes: Argon2id, bcrypt, scrypt, PBKDF2.
- Use test accounts and synthetic passwords to verify positive/negative matches; never pull real passwords from production.
- Check pepper key IDs/versions if the system uses peppers.
- Replay post-snapshot security events and verify password resets, account disables, MFA revocations, and recovery consumptions.
- Revoke stale sessions and pending flows per policy.
- Measure actual RPO/RTO and document any manual interventions.
- Destroy test data post-drill per procedure to avoid lingering credential copies.

### Layered restore verification

| Layer | Check | PASS criteria |
| --- | --- | --- |
| File/object | Presence, size, checksum/signature. | Matches manifest and provenance checks. |
| Encryption | DEK unwrap and backup decryption. | Uses exact expected key ID/version without unauthorized fallback keys. |
| Database | Schema, indexes, constraints, and transactional consistency. | DB boots and queries cleanly. |
| Credential | Hash formats, salts, costs, versions, pepper references. | Reader supports every profile still in scope. |
| Security state | Audits, account status, MFA, recovery, and token revocations. | Post-snapshot state reconciled cleanly. |
| Application | Login test, password mismatch, MFA, and reset flows. | Zero policy bypasses; zero resurrected revoked credentials. |
| Performance | Restore duration, KDF latency, and resource usage. | Meets approved RTO/SLOs. |
| Access control | Who can read/restore/export. | Enforced roles, auditing, and separation of duties. |

## 17. When restores fail: triage accurately, never weaken security to recover

| Symptom | Root cause to investigate | Remediation |
| --- | --- | --- |
| Backup fails decryption | Missing/disabled KEK version, corrupt wrapped DEK, wrong KMS rights. | Restore permissions/key version or rewrap per runbook; never substitute arbitrary keys. |
| Checksum/signature mismatch | Corrupt upload, tampered object, or manifest mismatch. | Quarantine broken copy, try another verified copy, investigate integrity. |
| DB restores, yet login fails | Incompatible reader version, schema, or KDF profile. | Deploy compatible reader, validate records; never fall back to fast SHA hashing. |
| Pepper key unreachable | Secret manager/KMS outage or deleted key version. | Fail closed; restore exact key version or trigger policy-driven resets. |
| Old passwords work post-restore | Old snapshot resurrected pre-reset hashes. | Keep traffic blocked, reconcile audit/security events, enforce resets/epochs if needed. |
| Used recovery codes work again | Consume state rolled back. | Revoke/reissue codes and check transaction/event logs. |
| TOTP replay succeeds | Used time-step markers lost. | Reconcile state or re-enroll/rotate factors per policy. |
| Revoked sessions still work | Old session store / auth epoch restored. | Revoke/advance epoch or rotate signing keys per architecture. |
| KDF latency/RSS spikes abnormally | Writer/reader profile or concurrency differs from production. | Reapply current policy, bound KDF concurrency, and benchmark. |
| Recent backup lacks WAL/binlog | Incomplete incremental/PITR chain. | Pick a valid target time or alternate full backup; never claim RPO was met. |

**Never downgrade KDFs to fast SHA-256/MD5, disable MFA, strip peppers, or accept already-used tokens just to "get the service back faster."** When a safe state cannot be restored immediately, hold the service in an isolated/restricted mode and execute approved reset/recovery workflows.

## 18. Backup deletion, crypto-erasure, and retention boundaries

Backup rotation eventually retires expired copies. Yet "deleting a file" may not remove every copy:

- Object storage may retain versioning, replicas, lifecycle transitions, or soft-deletes.
- Snapshots may share underlying blocks with other snapshots.
- Backups may sit on archive/offline media requiring separate disposal workflows.
- Exports, caches, queues, support attachments, and personal devices may hold copies.
- Legal holds or active investigations may bar immediate deletion.

**Crypto-erasure** renders data undecryptable by destroying required encryption keys, when supported by the encryption design and key lifecycle. It is reliable only when:

- Every copy of the data is encrypted under a scoped, known key hierarchy.
- Zero plaintext copies, raw DEKs, or extra key copies exist elsewhere.
- Keys are genuinely destroyed per KMS/HSM semantics with auditable proof.
- No other valid backups still needing recovery share that key.

Never apply crypto-erasure casually to **peppers** or keys protecting active credential records. Destroying a pepper breaks verification for legitimate users; destroying a KEK makes still-retained backups undecryptable.

### Expiration checklist

- Check backup ID, timestamp, dataset, retention, and legal holds.
- Confirm an alternate verified recovery point exists.
- Account for all replicas, archives, offline copies, and exports in scope.
- Execute deletion under an authorized role with dual control if required.
- Write audits capturing target and deletion outcome without secrets.
- Verify lifecycle/soft-delete/versioning behavior per platform semantics.
- If using crypto-erasure, verify key dependencies and destruction evidence.
- Never delete old key versions before all dependent backups expire or safely migrate.

## 19. Practical scenarios

**Scenario A — Database backup succeeded, yet the bucket is public.** Dump files contain Argon2id PHC records, salts, and account metadata.

*Analysis:* Hashes remain crackable offline. Block public access, quarantine copies, investigate who accessed/downloaded them, handle credential exposure per incident policy, and check replicas/exports. Raising KDF work factors does not revoke already-leaked dumps.

**Scenario B — Rotating KEK and immediately deleting the old key version.** Last month's backups hold DEKs wrapped by the old version.

*Analysis:* DEKs cannot unwrap, breaking restores. Retain old key versions until old backups expire or DEKs are rewrapped/re-encrypted and restore-tested.

**Scenario C — Rotating peppers while backing up only the database.** DB records store `pepper_key_id=K1`; post-incident, the secret manager only holds K2.

*Analysis:* Legacy hashes fail verification. Enforce key-version lifecycles, independent KMS/HSM backups/recovery, transition plans upon valid plaintext login, and reset/recovery for remaining legacy accounts. Never generate a fresh pepper assuming equivalence with K1.

**Scenario D — Restoring a snapshot taken before a user changed their password.** The old password works again despite a confirmed reset.

*Analysis:* Restores must replay audit events or consult an independent state source to reapply resets. If latest state cannot be proven, revoke sessions and require controlled resets before opening traffic.

**Scenario E — Used recovery codes marked unused in an old backup.** Users or attackers attempt to reuse codes post-restore.

*Analysis:* Reconcile consume events and revoke/reissue recovery code sets whenever state cannot be guaranteed. Require atomic consume transactions and trustworthy audit state backups.

**Scenario F — DB backup and MFA store snapshots are out of sync.** Credential DB shows a new password; MFA store shows an older factor.

*Analysis:* Never open traffic simply because individual DBs started up. Select a consistent point, replay event logs, or mandate re-enrollment/step-up per policy; test the entire auth flow.

**Scenario G — Immutable backup encrypted by ransomware.** Object Lock preserves ciphertext, yet keys or manifests were altered or rendered unusable.

*Analysis:* Immutability protects objects against deletion/overwriting under certain threat models; it does not prove source data was clean or keys/manifests remain trustworthy. Maintain isolated copies, protected integrity manifests, independent key access, and restore drills.

**Scenario H — Latest full backup succeeded, yet transaction logs are missing.** Recovery is needed right before a mass password reset.

*Analysis:* Do not claim PITR succeeded if the WAL/binlog chain broke. Select a valid target time, restore from another backup, and report actual RPO; fix chain monitoring so breaks surface before incidents.

**Scenario I — Restored DB holds Argon2id records, yet rollback app version only understands bcrypt.** Previous rehash-on-login migrated accounts to Argon2id.

*Analysis:* Deploy a compatible reader before opening login. Never edit PHC prefixes/parameters and never fall back to fast hashes. Application rollbacks must retain capability to verify every written record format.

**Scenario J — Backup archive contains logs holding passwords due to a debug bug.** The team argues logs aren't the credential database and skips action.

*Analysis:* Logs can hold plaintext passwords/tokens. Reclassify the backup, restrict access, assess exposure, remediate leaked secrets, and fix logging pipelines; log retention is part of backup rotation.

**Scenario K — Primary KMS region loses connectivity.** The standby backup vault is intact, yet restore roles lack unwrap rights there.

*Analysis:* Drill cross-region key access, IAM policies, approvals, and key availability. Never place plaintext KEKs in standby buckets to bypass KMS outages.

**Scenario L — Restoring a snapshot resets rate limiters.** Online guessing counters drop to zero despite heavy attacks right before the outage.

*Analysis:* Post-restore, initialize rate limiters with conservative policies, source/global budgets, and cooldowns if warranted; never treat wiped counters as absence of attack. Keep independent metrics/audits to restore signals where possible.

## 20. Backup rotation and recovery test matrix

| Test | Expected outcome |
| --- | --- |
| Full backup of credential DB | Backup encrypted, manifest/checksum created, and catalog updated. |
| Incremental/PITR chain | Recovers to valid targets; missing log segments detected. |
| Restore latest backup | Decryption, schema, and credential records work in isolation. |
| Restore older retained backup | Old key version still unwraps DEK or copy was cleanly rewrapped. |
| KMS key rotation | Pre- and post-rotation backups both restore within supported windows. |
| Legacy pepper version | Verifiers reach the exact key version or accounts enter recovery plans. |
| Password reset post-snapshot | Old password cannot sign in after reconciliation. |
| Account disable/compromise event | Disabled accounts do not reopen when restoring old snapshots. |
| Recovery code consumption | Consumed codes never revert to unused. |
| TOTP replay marker | Already-accepted codes cannot replay outside policy. |
| Session revocation | Stale sessions/tokens invalidated or authentication epoch advanced per policy. |
| Backup object tampering | Checksum/signature/manifest validation catches edits. |
| Immutable retention | Normal production roles cannot delete or overwrite locked copies. |
| Cross-region restore | KMS permissions, networking, schemas, and key versions work per runbook. |
| Backup account compromise drill | Isolated copies and independent recovery workflows hold up. |
| RPO/RTO measurement | Real elapsed timings and exact data loss bounds documented. |
| Log backup canary | Zero synthetic passwords/tokens appear in log archives. |
| Expiration/deletion | Deletes per retention/legal hold, records audits, handles replicas. |
| Restore app compatibility | Readers support every existing KDF profile. |
| Restore after KDF policy upgrade | Writers apply current profile; readers still verify valid legacy hashes. |

## 21. Operational checklist

- [ ] Identified credential DB, audits, MFA, recovery, sessions, KMS, and configs as recovery dependencies.
- [ ] Classified password hash records as sensitive data even without plaintext passwords.
- [ ] Established full/incremental/PITR/archive schedules and retention approved by data owners.
- [ ] Defined RPO/RTO for every dependency, not just the primary database.
- [ ] Maintained account/region-separated and immutable/offline copies matching the threat model.
- [ ] Encrypted backups in transit and at rest; kept plaintext keys out of manifests.
- [ ] Tested envelope encryption DEK/KEK/key ID/version tracking and unwrapping workflows.
- [ ] Excluded plaintext peppers from database backups; maintained KMS/HSM/secret manager recovery plans.
- [ ] Retained old key versions until all dependent backups/credentials migrate or expire.
- [ ] Recorded timestamps, schema versions, formats, integrity metadata, and dependencies in backup catalogs.
- [ ] Avoided assuming multi-datastore snapshots form a global atomic transaction.
- [ ] Maintained a trusted independent audit/event source to reconcile password resets, account disables, MFA/recovery, and token revocations.
- [ ] Prevented old snapshot restores from resurrecting revoked passwords, recovery codes, TOTP steps, factors, or sessions.
- [ ] Reapplied current KDF writer policies post-restore while maintaining reader compatibility for valid existing records.
- [ ] Defined procedures to revoke sessions / advance authentication epochs when token state is uncertain.
- [ ] Initialized rate limiters conservatively post-restore to avoid counter rollbacks opening unlimited guessing windows.
- [ ] Executed periodic restore drills in isolated environments using synthetic passwords/tokens.
- [ ] Verified checksums/signatures, decryption, schemas, credential verification, MFA, recovery, and performance.
- [ ] Measured actual RPO/RTO; documented errors, manual steps, approvers, and remediations.
- [ ] Accounted for replicas, archives, immutable copies, legal holds, and crypto-erasure in expiration/deletion workflows.
- [ ] Maintained runbooks for KMS loss, pepper loss, vault loss, broken WAL chains, integrity failures, and credential rollbacks.
- [ ] Ensured backup job logs/telemetry exclude passwords, full hash records, peppers, DEKs, and tokens.

## 22. Key takeaways

**Backup rotation is not merely creating new copies and deleting old ones.** In password hashing systems, backups containing credential verifiers remain valuable for offline guessing; backup encryption keys, peppers, and MFA/session state follow separate lifecycles; and restoring an old snapshot can resurrect revoked passwords, recovery codes, or tokens.

A trustworthy workflow requires **approved retention, isolated/immutable copies, encryption with recoverable key versions, manifests/integrity checks, audit reconciliation, and realistic restore drills**. On recovery, open service only after verifying hash formats, key access, password/MFA/recovery/session state, and reapplying current policies. A backup holds value only when **you can restore the right data, the right permissions, and the right security state**.

### References

- OWASP, [Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — password KDFs, salts, peppers, work factors, and migration.
- OWASP, [Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html) — secret lifecycles, access control, and rotation.
- OWASP, [Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html) — keeping secrets out of logs and protecting logs.
- NIST, [SP 800-57 Part 1 Rev. 5: Recommendation for Key Management](https://csrc.nist.gov/pubs/sp/800/57/pt1/r5/final) — key lifecycle management, key versioning, and key material protection.
- NIST, [SP 800-34 Rev. 1: Contingency Planning Guide for Federal Information Systems](https://csrc.nist.gov/pubs/sp/800/34/r1/upd1/final) — contingency planning, RPO/RTO, and recovery.
- NIST, [SP 800-209: Security Guidelines for Storage Infrastructure](https://csrc.nist.gov/pubs/sp/800/209/final) — protecting storage infrastructure and backups.
- RFC 9106, [Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106) — Argon2id and password KDF parameters.
- PostgreSQL, [Continuous Archiving and Point-in-Time Recovery](https://www.postgresql.org/docs/current/continuous-archiving.html) — base backups, WAL, and PITR.
- AWS, [Backup and recovery approaches](https://docs.aws.amazon.com/prescriptive-guidance/latest/backup-recovery/) — cloud backup/recovery models; adapt to actual provider architectures.
