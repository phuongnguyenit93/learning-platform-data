# Password Hash Backups: Protecting Credential Copies and Restoring Without Reviving Old Passwords

**Password hash backups** refer to the controlled backup and recovery of records used to verify passwords: **password KDF algorithms, salts, work factors, digests, and associated metadata**. This topic goes beyond asking "should we back up the password hash table?" to solve two independent problems: **if a backup is stolen, how can the data be guessed offline; and if restoring from an older backup, how do we avoid bringing back revoked credentials or permissions**.

An organization can store password hashes properly with Argon2id and individual CSPRNG salts, yet accidentally leave SQL dump files in an unpermissioned object storage bucket. Attackers copy that dump and test passwords on their own hardware; **login rate limits and MFA are never invoked during offline hash testing**. Conversely, an organization may encrypt backups thoroughly, yet upon restoring last week's snapshot accidentally **restore old passwords, already-used reset tokens, or pre-enrollment MFA flags**. That is an authentication-state integrity failure, distinct from a data-confidentiality breach.

This article belongs to the **Database** chapter of the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module. The module covers storing and verifying passwords safely against offline guessing, distinguishing one-way password hashing from standard encryption, comparing Argon2id, bcrypt, scrypt, and PBKDF2, and using salts, work factors, hash upgrades, and login protections. This article connects those foundations to **backups, disaster recovery (DR), point-in-time recovery (PITR), encryption key management, access control, and post-restore credential correctness**.

**Central principle:** **password hashes inside backups remain sensitive security data**, even though salts are non-secret and password hashes are one-way. Backups must be protected independently of the live database; restores must verify the **latest credential state and security policies**, rather than assuming an old snapshot is sufficient truth to grant access.

## 1. Is Backing Up Credential Tables Necessary?

If a product still lets users log in with passwords, the database must have a way to preserve or recover **verification records**. Losing all password hashes can force every user through an expensive recovery workflow or cause a service outage. Therefore, **backing up credentials properly is normally part of recovery planning**, not a prohibited practice.

However, **never back up plaintext passwords** "just in case users forget" or use a shared encryption key to mass-decrypt passwords on restore. What should be backed up are **one-way password hashes with metadata**, alongside related state records permitted by policy.

| Data Type | Needed in Backups? | Protection Model |
|---|---|---|
| Formatted password hashes | **Yes**, if login recovery is required | Backup encryption, IAM, retention, tamper protection |
| Salt, algorithm, KDF cost | **Yes**, to verify accurately post-restore | Salt is non-secret, yet resides inside sensitive backups |
| Encoding policy, credential version | **Yes**, for compatibility and stale-state prevention | Schema/version integrity and migrations |
| Plaintext passwords | **No** | Must never reside in DB for backup |
| Pepper or backup encryption keys | **Never place alongside credential backups** | Isolate key management and usage permissions |
| Raw reset tokens, plaintext OTPs | **No** | Typically store digests/HMACs or suitable challenge state |
| Session/refresh tokens and MFA secrets | May live in separate stores per DR requirements | Protect per secret nature; restores follow dedicated policies |
| Credential/session revocation events | **Must preserve validity** across DR | May require an independent control plane or ledger outside snapshots |

Not every system shares the same layout. Some store credentials in a transactional database, others in dedicated identity services or third-party providers. **Identify the true source of truth and restore authority**, rather than assuming an application dump file suffices.

## 2. Two Distinct Goals: Confidentiality and State Integrity

### 2.1. Confidentiality

Attackers can find backup files in buckets, engineer laptops, VM snapshots, or support systems. If a backup contains salted password hashes, they can guess candidates **offline**. The faster the hash and more common the password, the greater the risk.

Protective layers include **strong password KDFs**, **backup encryption with independently managed keys**, **RBAC/least privilege**, transit leak prevention, and bounded retention. These layers reinforce one another rather than substituting for each other.

### 2.2. Integrity and State Freshness

Attackers or flawed operational procedures can reintroduce **older** credential records into the database. For example, a user changes their password after suspecting account takeover; a week later, operations restores a snapshot created before the change.

If the application treats the snapshot's old hash as current state, **the revoked password can verify again**. Restoring older session/MFA/recovery tables widens the impact even further.

A backup can be fully **encrypted and untampered**, yet **too stale for current authentication decisions**. Signatures or checksums prove only that the copy was not corrupted unexpectedly; they **do not prove the data inside remains authorized to grant access**.

### 2.3. Availability

Backups fail recovery needs if they cannot be decrypted, lack compatible schemas/formats, miss key versions, lack WAL/binlogs, or restore slower than RTO allows. Conduct controlled restore drills rather than merely counting "backup job succeeded."

**Three properties must all hold:** **confidentiality, integrity/freshness, and recoverability**.

## 3. Types of Backups That Can Contain Password Hashes

| Artifact | Typical Contents | Risks to Evaluate |
|---|---|---|
| **Full logical dump** | Tables and records at SQL/row level | Easy to read/extract hashes, easy to copy and mis-share |
| **Incremental/differential backup** | Data changed since a prior checkpoint | Must manage complete backup chains and every copy |
| **Database physical snapshot** | Database pages/data files | May retain deleted hashes, tokens, and remnants inside pages depending on engine |
| **WAL/binlog/transaction logs** | Changes needed for point-in-time recovery | Can contain old/new credential values and intermediate updates |
| **Storage/volume snapshot** | Disk images holding DB or app files | May include key material, temp files, or unexpected artifacts |
| **VM/container backup** | Disks and workload configs, per product | May hold config secrets, dumps, logs, and cached credentials |
| **Read replica** | Live lagging copy | Not a substitute for immutable backups; accidental deletes replicate |
| **Analytics/support exports** | CSV/SQL/JSON extracted from production | Often lack protections enforced on formal backups |

**Replicas are not full backups.** If a bad delete or ransomware attack replicates to a replica, the corruption propagates too. Backups must restore to a point before an incident and **be isolated from accounts/systems involved in the compromise**.

### Credential Data May Live Outside the Main Table

Do not inspect only `users.password_hash`. Salts/costs, challenges, session tokens, key-version metadata, or password-change logs may live in other tables, caches, WAL, or analytics datasets. Conversely, avoid **copying every secret from every service** into one giant consolidated backup just for "completeness"; concentrating secrets in one artifact magnifies breach impact.

## 4. Why Does Password Hashing Still Matter When Backups Are Encrypted?

Both defensive layers target different failures:

~~~text
        Backup artifact
        +----------------------------------------+
        | Encrypted full/incremental DB snapshot |
        |   password_hash + salt + parameters    |
        +----------------------------------------+
             |
             | If backup encryption/key is broken
             v
        Attacker obtains stored password hashes
             |
             | Tests candidates on private hardware
             v
        Offline password guessing (KDF per guess)
~~~

**Backup encryption** lowers the chance an adversary reads hashes from a stolen file. **Password KDFs** raise their cost once they hold the hashes. Neither layer can replace the other.

### A Well-Formed Record

~~~text
Credential record:
  algorithm: "argon2id"
  encoded_hash: "$argon2id$v=19$m=...$...$..."
  encoding_policy: "utf8_nfc_v1"
  credential_version: 42
~~~

This is an illustrative format, not a verifiable hash string. For Argon2id, libraries commonly embed version, memory cost, time cost, parallelism, salt, and digest inside the PHC string.

### Comparing KDFs When a Backup Is Leaked

| KDF | Meaning in a Backup | What Must Be Preserved Accurately |
|---|---|---|
| **Argon2id** | Memory-hard; usually fits new systems when feasible | Salt, `m/t/p`, version, digest |
| **bcrypt** | Has work factor, though many implementations cap input at **72 bytes** | Salt, cost, prefix/version, legacy encoding |
| **scrypt** | Memory-hard with CPU/RAM settings | Salt, `N/r/p`, `dkLen` |
| **PBKDF2-HMAC** | Scales CPU cost via iteration count | Salt, PRF, iterations, `dkLen` |
| **Direct SHA-256** | Far too fast for human-chosen passwords | **Never use for new credentials** |

Backups must preserve the **KDF parameters originally used**, never inferring them from current policy. Restoring an old PBKDF2 record and verifying it with a newer iteration count rejects valid passwords.

### Salt Is Not a Backup Encryption Key

Salt is public data stored alongside each password hash; **it does not require secrecy for password verification to work**. Never use salt as an encryption key or claim salts protect backup confidentiality. **Pepper**, if used, is a server secret with a different management model.

## 5. Threat Model: Who Can Reach Backup Files?

Consider not just an attacker inside the database, but all roles and copy paths:

1. **Compromised cloud account:** permitted to list/read backup objects or generate presigned URLs.
2. **Overbroad backup read permissions:** many staff or CI tools able to download every copy.
3. **Vendors/partners:** handed dumps for troubleshooting and keeping them past retention or unencrypted.
4. **Engineer workstations:** holding SQL snapshots for debugging, synced to personal drives/backups.
5. **Storage snapshots and offsite copies:** living in different regions/lifecycles than the primary bucket.
6. **Internal operators permitted to run backups yet unauthorized to read credentials**.
7. **Ransomware:** adversary deletes, encrypts, or corrupts both live databases and online backups.
8. **Operational errors:** restoring the right backup file into the wrong environment or tenant.
9. **Automation bugs:** scripts exporting full `users` tables into CI artifacts or public logs.
10. **Network interception:** backup transfers crossing unprotected internal links.

### Defensive Layer Matrix

| Risk | Primary Defense | What Is Not Enough |
|---|---|---|
| Theft of encrypted backup | Encryption and independent key management | Password-protecting a ZIP and emailing the key alongside |
| Hash exposure after decryption | Strong password KDF, individual salts | MFA or login rate limiting |
| Insider reading dumps without auth | Least privilege, approvals, auditing | Merely hiding UI links |
| Deleting/modifying backups for ransom | Immutability, versioning, permission separation | Ordinary replicas |
| Restoring stale credential state | Security-state reconciliation, epochs, event history | Checking backup checksums alone |
| Un-decryptable backups | DR key recovery and restore drills | Checking only that backup files exist |
| Pepper leaked alongside backup | Separate trust boundaries and KMS permissions | Per-account salts |

## 6. Backup Encryption: Protecting from Creation to Deletion

**Production database disk encryption** does not guarantee every logical dump/export is encrypted. An export tool can read decrypted rows and emit a plaintext file.

Common envelope encryption flow:

~~~text
Backup data
    |
    v
Random data-encryption key (DEK) per backup or backup group
    |
    v
Approved authenticated encryption / storage encryption
    |
    +--> encrypted backup object

DEK protected by KMS/key-encryption key (KEK)
    |
    +--> wrapped DEK + key version / metadata
~~~

Provider-managed backup encryption may automate several steps. Verify **which key protects the object, who can call decrypt, whether keys are stored next to artifacts, and which roles can shorten retention or delete keys**.

### Protection Requirements

- **Encryption at rest:** every backup—including snapshots, logs, and incrementals—must be encrypted per policy.
- **Encryption in transit:** transfer backups over TLS or equivalent secure channels with endpoint verification.
- **Separation of duties:** reading an object must not automatically grant decryption; backup creators do not necessarily get production restore rights.
- **Key versions and metadata:** sufficient metadata to recover across rotations without relying on unpersisted ephemeral keys.
- **Authenticated integrity:** tamper detection, not unauthenticated encryption alone.
- **Key backup/recovery:** losing the KEK/KMS renders backups unusable; tightly control key recovery rights.
- **Decrypt auditing:** log who, when, and why artifacts were read/decrypted without logging secrets.

**Never invent backup encryption using XOR, Base64, or filename hashing.** Base64 and compression **are not encryption**. Use vetted, organization-approved data protection mechanisms.

### Never Store Keys Alongside Backups

If a backup is encrypted while the **raw key** sits in the same bucket or an adjacent `config.env` file, anyone reading both decrypts everything. Isolate environments, key vaults, and permissions—yet not to the point where **nobody can decrypt during DR**. Rehearse and audit key recovery workflows.

## 7. Pepper, Secret Managers, and Restorability

**Pepper** is a secret that can be incorporated into password hashing protocols. It reduces exposure when **only the hash database is leaked**, provided the pepper is protected independently.

| Component | Belongs in Credential Backup? | Notes |
|---|---|---|
| Salt | **Yes** | Public, used during verification |
| Password hash + cost | **Yes** | Sensitive data, protect backup |
| Raw pepper value | **No** | Isolated from DB and DB backup paths |
| Pepper key/version identifier | **May be needed** | Key-free metadata for routing verifiers |
| Non-exportable KMS/HSM keys | **No** | Maintained via separate key management and DR |
| Key service recovery procedure | **Yes**, access-controlled and safely stored | Never put raw pepper into runbooks |

**Hashes requiring pepper cannot be verified if that pepper/key is permanently lost**, unless the protocol specifically designed an alternative path beforehand. During rotation, keep verification working for older key versions per policy or enforce verified recovery resets.

### Common DR Failure

~~~text
Credential backup: encrypted, intact.
Disaster: secret manager loses pepper version 2.
DB restore: succeeds.
Login: every hash using pepper v2 fails verification.
~~~

Thus credential backups and **key-service recoverability** are coupled dependencies that must be tested together—which **never means stuffing pepper into the DB backup file**.

### When Both DB Backup and Pepper Are Compromised

If adversaries acquire both hashes and pepper, pepper's extra defense degrades or disappears. The KDF remains relevant, yet rotation/forced resets and historical backup copies must be evaluated. **Never claim an encrypted backup is safe when decryption rights or the key service were compromised simultaneously.**

## 8. Access Control: Backup Operator Does Not Mean Credential Reader

Effective IAM/RBAC separates actions:

| Conceptual Role | Permissions Needed | Permissions Withheld by Default |
|---|---|---|
| Backup job | Read snapshots from designated sources, write objects to backup vault | Downloading and decrypting arbitrary historical backups |
| Restore operator | Request approved restores, read targeted artifact | Picking arbitrary production targets unchecked |
| Security approver | Review metadata, approve high-risk decryption/restores | Receiving raw passwords or pepper |
| KMS key administrator | Manage key lifecycle per workflow | Reading backups and decrypting user data |
| Application runtime | Verify passwords from credential store | Listing/downloading all backups and decrypting backup keys |
| Auditor | Inspect action logs, policies, and test results | Viewing unnecessary real credential dumps |

In practice, cloud permissions are not always cleanly separated. Check **effective permissions**, including role assumption, service accounts, inherited policies, resource policies, cross-account grants, and temporary elevation paths.

### Isolate Backup Administrative Accounts

If one cloud credential can **delete databases, delete backups, shorten retention, and schedule KMS key destruction**, compromising it destroys both production and DR. Separating production workloads, backup storage, and key management prevents single-point total loss.

Combine:

- **Least privilege** and time-bound grants.
- Two-person approval for restores capable of reverting credentials or exporting backups outside the trust domain.
- Tamper-resistant auditing of create, read, decrypt, restore, export, and delete actions.
- Restrictions on network egress, endpoints, and public URL creation.
- Controls for third parties, offboarding, and revoking temporary privileges.

## 9. Immutable, Offline Backups and Ransomware Defense

**Immutable/WORM backups** help block edits or deletions during the retention window, even if a write-privileged account is compromised. Yet an "immutable" flag matters only when retention locks are truly enforced and compromised accounts **cannot shorten retention or destroy decryption keys**.

A sound architecture can combine:

- Short-term copies for rapid recovery.
- Copies **permission-isolated** from production.
- Offsite/cross-region or offline copies suited to the threat model.
- Object versioning or immutable retention configured and rehearsed.
- Independent key management and key recovery so ransomware cannot encrypt data and kill keys together.
- Periodic integrity checks and restore drills.

**Preventing backup deletion does not prevent adversaries from reading backups.** Immutability targets integrity/availability; encryption and IAM remain mandatory for confidentiality.

### 3-2-1 Is Only a Starting Heuristic

Operators often cite **3 copies, 2 media types, 1 offsite**, yet copy counts provide no safety if every copy shares one admin account, one key, and zero restore drills. Use the heuristic to design **diverse failure domains**, not as a security certification.

## 10. Retention and "Old Hashes Never Vanish Immediately"

This subtle issue is frequently overlooked.

Suppose an account password changes at time `T2`:

~~~text
T0: User uses password P_old.
T1: Backup B1 contains hash(P_old, salt_1, cost_1).
T2: User switches to P_new; DB stores hash(P_new, salt_2, cost_2).
T3: Backup B2 contains hash(P_new, salt_2, cost_2).
~~~

**B1 still contains the hash of `P_old`** until retention expires and it is purged per policy. If B1 was copied without authorization, changing the password at T2 **does not erase copies held by the adversary**. If `P_old` is reused on other services, risk persists.

### Impact on KDF Upgrades

An application migrating from low-iteration PBKDF2 to Argon2id can report **zero legacy hashes in the live database**. Yet pre-migration backups still hold low-cost hashes. You must:

- Review retention and access rights on older backups.
- Protect legacy backups with encryption/IAM until end-of-life.
- Plan how to handle restores containing **legacy algorithms**.
- Never compute `Argon2id(oldHash)` and claim passwords were properly migrated.
- When evidence shows old hashes leaked, evaluate **changing real plaintext passwords** rather than rehashing the same password.

### Account Deletion and Historical Backups

Data erasure requests can conflict with immutable/retained backups. Legal and technical policies must define:

- When data is deleted from production.
- Which backups remain retained for bounded windows.
- Whether those backups are isolated from routine operations.
- How to prevent **re-creating deleted accounts** during restores.
- To what extent periodic purging, crypto-erasure, or post-restore reconciliation is feasible.

**Never promise all copies are permanently erased immediately** while backups/replicas/provider storage still retain them. Equally, never use retention as an excuse to hoard backups forever. Balance with justified policies, metadata, and controlled restore procedures.

## 11. Designing a Credential-Safe Backup Pipeline

~~~mermaid
flowchart TD
    A["Credential authoritative database"] --> B["Consistent snapshot / PITR backup job"]
    B --> C["Encrypt + protect DEK via KMS"]
    C --> D["Versioned, private backup storage"]
    D --> E["Immutable/offsite copy per policy"]
    C --> F["Signed manifest / integrity metadata"]
    F --> G["Catalog: time, schema, KDF formats, key versions"]
    D --> H["Controlled restore / isolated validation"]
    G --> H
    K["Independent security-event / revocation authority"] --> I["Credential/security reconciliation"]
    H --> I
    I --> J{"State safe to serve authentication?"}
    J -->|Yes| L["Enable auth after epoch/token checks"]
    J -->|No| M["Keep restricted; investigate/reset"]
~~~

**Critical detail at the end of the diagram:** restored backups must never go straight to production and **open logins immediately**. Verify **artifact integrity** and **freshness of authentication state**, especially for older snapshots.

### Reference Manifest

~~~yaml
backup_id: sample-backup-2026-11-29
created_at: "2026-11-29T09:00:00Z"
source_cluster: auth-db-primary
schema_version: 14
snapshot_lsn: "<database-log-position>"
encrypted: true
encryption_key_version: "<approved-kms-key-version>"
manifest_signature_id: "<signer-version>"
contains_credential_records: true
contains_live_passwords: false
credential_algorithms:
  - argon2id
  - bcrypt
  - pbkdf2-hmac
retention_class: "<approved-retention-policy>"
~~~

This is an **example format**, not a specific tool's output. Manifests must exclude raw password hashes, pepper, backup keys, or reset tokens. Fields like `snapshot_lsn` must come from the database's consistent backup mechanism, never synthesized from timestamps.

## 12. Snapshot Consistency and Point-in-Time Recovery

Applications span multiple tables:

~~~text
account_credentials
password_reset_challenges
account_security_state
sessions_or_refresh_tokens
security_events
~~~

If tables are exported at **different timestamps** without a consistent snapshot, restoring creates contradictory state:

- Hash updated while credential version failed to increment.
- Reset token consumed in the challenge table while the account still holds the old hash.
- Account flagged reset-complete before the password hash committed.
- Session epoch mismatched against credential version.

A database **consistent snapshot** or PITR captures transactionally consistent state at a point in time. Still, **internal consistency at an earlier timestamp** does not guarantee that state is safe to authorize access **right now**.

### RPO and RTO

- **RPO (Recovery Point Objective):** acceptable data loss measured in time.
- **RTO (Recovery Time Objective):** target time to restore service.

For instance, a 15-minute RPO **does not permit** reviving all password resets, session revocations, or forced locks from those 15 minutes. For authentication state, specify **extra safety invariants**: must revocation events survive regardless of business-data RPO?

A design may apply **different RPOs to business data and the security control plane**, provided real enforcement mechanisms exist beyond policy documents.

## 13. Biggest Restore Hazard: Reviving Replaced Passwords

Consider this timeline:

~~~text
Day 1:
  backup holds hash(P_old), credential_version=17

Day 3:
  user notices ATO
  changes to P_new, version=18
  revokes refresh tokens and bumps security_epoch

Day 5:
  database failure; operations restores Day 1 backup

If auth service uses snapshot as-is:
  P_old can verify successfully again.
  Old tokens/reset challenges may regain validity.
~~~

This is a **security state rollback**, not "Argon2id was broken." Salt/work factor still work properly on the restored hash; **choosing the stale record** creates the vulnerability.

### Three Pre-Conditions Before Re-Enabling Authentication

1. **Never accept an older credential** if a newer credential version or post-snapshot revocation is known to have existed.
2. **Never reactivate used or revoked tokens/recovery challenges**, even if the backup records `consumed=false`.
3. **Never accept old sessions** when post-snapshot security epochs/revocations must remain active.

### Is `credential_version` Inside the Snapshot Enough?

**No.** Restoring an older database rolls both the hash and `credential_version` back to 17. Authentication nodes see version 17 and have no idea version 18 ever existed.

You need a **trusted authority independent of the restored snapshot**, or a guaranteed replay/synchronization process from logs/events preserved outside the rollback domain. Lacking trustworthy evidence, the application must **restrict access or require recovery/reset**, never pretending stale credentials are still valid.

## 14. Independent Security-Event Ledger or High-Water Mark

One pattern uses a **security-event ledger**, append-only log, or separate store in a distinct failure domain recording the **highest committed security versions** per account:

~~~text
Credential DB backup (stale):
  account_id = u-101
  credential_version = 17
  password_hash = hash(P_old)

Independent security authority:
  account_id = u-101
  latest_credential_version = 18
  latest_security_epoch = 24
  reset_tokens_revoked_through = ...
  account_state = RESET_REQUIRED / ACTIVE / DISABLED

Restore guard:
  restored.version < latest_credential_version
  => DO NOT accept restored hash for full authentication
~~~

**Independence** must be genuine: the ledger/control plane cannot roll back with the database restore, must have isolated administration, and must be auditable. You cannot place the ledger inside the **same snapshot** and call it independent.

### A More Complete Design Must Address

- **Atomicity across credential and event writes:** never commit a new password in the DB while permanently dropping the ledger update so old versions still look valid.
- **Idempotency on replay:** events replayed after failures must never move state backward.
- **Ordering/fencing:** multi-region deployments need reliable ordering or versioning rather than trusting individual node clocks as sole truth.
- **Token revocation:** downstream APIs must actually enforce security epochs.
- **Account deletions:** disable/delete events must reapply post-restore to avoid resurrecting accounts.
- **Key versions:** pepper and backup encryption keys may need separate policy-driven recovery.
- **Fail closed:** if latest state cannot be verified to required guarantees, never issue full sessions from old hashes.

A ledger **does not create** consistency automatically if dual-store writes are poorly designed. You may need a **single authoritative store with protected WAL/PITR**, transactional outboxes with acknowledged replay, or a stronger control plane. Match the architecture to RPO, RTO, and risk.

## 15. Never Restore Reset Tokens and MFA State Blindly

Password reset and MFA states often carry steeper risks than a restored old password hash.

| Restored Object | Risk from Old Snapshot | Handling to Evaluate |
|---|---|---|
| Password hash | Revoked password verifies again | Compare version/ledger; may force reset |
| Reset token/challenge | Consumed/revoked token reverts to "unused" | Reconcile events or **invalidate all pre-restore tokens** per policy |
| Recovery codes | Used codes become reusable | Version/consume ledger or force issuing fresh codes |
| TOTP enrollment | Revoked device accepted again | Reconcile factor state; re-enroll when uncertain |
| Passkey/WebAuthn credential | Deleted credential returns to account | Check enrollment/revocation source of truth |
| Recovery email/phone | Attacker-controlled old channel restored | Compare post-snapshot edits; restrict recovery |
| Refresh tokens/sessions | Old tokens accepted again | Security epochs, token revocation/rotation |
| Disabled/locked accounts | Investigated account re-opens | Reconcile lock/restriction state |
| API keys/service tokens | Rotated secrets return | Revoke and sync with key authority |

**A clean DR policy may invalidate all active reset challenges present in a snapshot**, requiring users to request new challenges once safe. This trades minor UX friction for stronger assurance than trusting ambiguous consumption states.

For MFA and passkeys, re-enrollment/reset decisions must follow account assurance policies; never **disable MFA** automatically to work around restore inconsistencies.

## 16. Phased Safe Restore Workflow

### Phase 0 — Isolate and Verify the Backup

Never open login endpoints the moment the DB finishes restoring. Check:

1. Artifact originates from an approved catalog/source.
2. Manifest signature and integrity checks pass.
3. Decryption key version matches, with KMS logs and approved authorization.
4. Backup matches required DB/schema and WAL/PITR chain.
5. Recovery environment is isolated, without live production traffic.

### Phase 1 — Restore Data and Schema

- Restore snapshot and logs to a **consistent checkpoint**.
- Verify schema/integrity across credential, challenge, MFA, and account state tables.
- Never alter `algorithm`, `cost`, or `salt` just to make legacy verifiers run.
- Identify actual versions/policies present in the snapshot.

### Phase 2 — Reconcile Security State

- Fetch security events/high-water marks from non-rolled-back trusted sources, or replay durable logs.
- Flag credentials in the snapshot **older than** the last committed version.
- Invalidate/reset challenges, sessions, and factor states that cannot be proven current.
- Reapply disable/delete/revocation/force-reset actions and updated recovery channels from trusted authorities.
- Lacking verification proof, keep **restricted mode** or mandate appropriate reset/reauth instead of trusting stale data.

### Phase 3 — Test in Isolation

Test with **synthetic accounts and passwords**, never real user plaintexts:

- Argon2id/bcrypt/scrypt/PBKDF2 hashes verify using stored historical metadata.
- Revoked old passwords are rejected.
- MFA and account restrictions are enforced.
- Consumed reset tokens cannot replay.
- JWTs/refresh tokens carrying older epochs are rejected downstream.

### Phase 4 — Controlled Service Opening

Open auth traffic only after security gates pass, all instances recognize compatible verifiers, and session revocation holds. Record test evidence, approvers, and remaining caveats. Never equate "DB is up" with "login is safe."

### Phase 5 — Post-Restore Monitoring

Monitor login failures, rehash progress, recovery spikes, KMS errors, token revocations, replica lag, and account takeover indicators—**without logging passwords or raw tokens**.

## 17. Credential Restore Decision Diagram

~~~mermaid
sequenceDiagram
    actor OP as Restore operator
    participant BK as Encrypted backup store
    participant KM as KMS / key authority
    participant DB as Isolated restored DB
    participant SEC as Independent security authority
    participant AUTH as Authentication service

    OP->>BK: Select artifact from catalog
    BK-->>OP: Backup + signed manifest
    OP->>KM: Request approved decrypt
    KM-->>OP: Appropriate decrypt grant
    OP->>DB: Restore snapshot + PITR logs
    OP->>DB: Verify schema, hash formats, integrity
    OP->>SEC: Read credential/security high-water marks
    SEC-->>OP: Post-snapshot committed states
    OP->>DB: Reconcile versions, reset tokens, MFA, revocations
    alt Cannot prove safe state
        OP->>AUTH: Hold restricted / fail closed
        AUTH-->>OP: Never issue full session from stale state
    else Gates and tests pass
        OP->>AUTH: Enable auth with freshness/epoch enforcement
        AUTH-->>OP: Recovery criteria satisfied
    end
~~~

This is a **conceptual model**, not exact commands for one DBMS. Real boundaries depend on KMS design, event storage, and session protocols.

## 18. Pseudocode: Safety Checks Before Using Restored Credentials

The goal of this pseudocode is **preventing stale credentials from serving as current login proof**, not building a full DR system.

~~~text
function evaluateRestoredAccount(accountId, restored, securityAuthority):
    highWater = securityAuthority.getCommittedSecurityState(accountId)

    if highWater is UNAVAILABLE:
        return RESTRICT_AND_REQUIRE_APPROVED_RECOVERY

    if restored.accountWasDeletedButLedgerSaysDeleted(accountId, highWater):
        return DO_NOT_REACTIVATE_ACCOUNT

    if restored.credentialVersion < highWater.latestCredentialVersion:
        # Snapshot hash was replaced after the backup timestamp.
        # Cannot reconstruct new plaintext from old hash alone.
        return RESET_REQUIRED_OR_RECOVER_NEWER_CREDENTIAL

    if restored.securityEpoch < highWater.latestSecurityEpoch:
        return RECONCILE_AND_REVOKE_STALE_SESSIONS

    if not challengeConsumptionStateCanBeProven():
        revokeAllPreRestoreRecoveryChallenges(accountId)

    if not mfaEnrollmentStateCanBeProven(accountId):
        return REQUIRE_APPROVED_FACTOR_RECOVERY

    if not validatedStoredHashFormatAndCost(restored.encodedHash):
        return REQUIRE_APPROVED_RECOVERY

    return ELIGIBLE_FOR_AUTHENTICATION_WITH_CURRENT_POLICY
~~~

**Warning:** never casually turn `RESET_REQUIRED_OR_RECOVER_NEWER_CREDENTIAL` into "let them log in with the old hash and change later" if policy forbids exploitation of revoked passwords. Some accounts may require independent identity proofing through recovery, prioritizing assurance over instant restoration.

### Guaranteeing Security Authority Atomicity

If credential version 18 committed on primary yet the event/ledger reached only version 17 before crashing, **an incomplete ledger errs dangerously**. Ensure commit/event durability via transactions, reliable log replication, or trustworthy reconciliation. Never rely on a lossy asynchronous cache as sole proof that version 17 remains safe.

## 19. Illustrative SQL: Versions and Restore State

Conceptual schema:

~~~sql
-- Illustrative structure, not production-ready migration SQL.
CREATE TABLE account_credentials (
  account_id           BIGINT PRIMARY KEY,
  password_hash        TEXT NOT NULL,
  encoding_policy_id   VARCHAR(64) NOT NULL,
  hash_policy_version  INTEGER NOT NULL,
  credential_version   BIGINT NOT NULL,
  password_changed_at  TIMESTAMP NOT NULL
);

CREATE TABLE account_security_state (
  account_id             BIGINT PRIMARY KEY,
  session_security_epoch BIGINT NOT NULL,
  reset_required         BOOLEAN NOT NULL DEFAULT FALSE,
  account_disabled       BOOLEAN NOT NULL DEFAULT FALSE
);
~~~

Incrementing version on password change:

~~~sql
UPDATE account_credentials
SET password_hash = :new_encoded_hash,
    hash_policy_version = :new_policy_version,
    encoding_policy_id = :new_encoding_policy_id,
    credential_version = credential_version + 1,
    password_changed_at = :trusted_server_time
WHERE account_id = :account_id
  AND credential_version = :expected_version;
~~~

**Note:** both tables above reside in the **same database** and roll back together when restoring an old snapshot. Hence `credential_version`/`session_security_epoch` here **only provide CAS during normal operation**—they **do not stop restore rollbacks on their own**. You still need security high-water evidence **preserved outside the restore domain** or reliably replayed events.

### Version Does Not Replace the Password

You cannot derive a new digest from a higher credential version number. If version 18 hash bytes are truly lost while the ledger recorded only "latest version = 18," the application **cannot compute the hash of `P_new`**. Either recover version 18 from a newer backup/log or **require the user to set a new password via verified recovery**.

## 20. Exercise Template: Testing Restores with Synthetic Accounts

In drills, use strictly **synthetic test data**:

~~~text
Demo account:
  T0: hash(P_old), version=5, epoch=8
  T1: backup snapshot
  T2: change password to P_new, version=6, epoch=9
  T3: revoke old reset tokens, old refresh tokens
  T4: restore T1 snapshot in isolated environment

Expectations:
  - T1 backup has valid format and salt/cost.
  - Reconciliation detects restored version 5 < committed version 6.
  - Auth DOES NOT accept P_old to issue a full session.
  - Pre-T3 tokens DO NOT revive on restore.
  - If v6 credential recovered from trusted log:
       verify(P_new) succeeds.
    Otherwise:
       account routes through appropriate recovery/reset.
~~~

### Python Example Illustrating Hash/Verify Before and After Change

The snippet below verifies only **password hashing behavior with synthetic inputs**, not a DR system:

~~~python
from argon2 import PasswordHasher, Type, exceptions

hasher = PasswordHasher(
    type=Type.ID,
    time_cost=3,
    memory_cost=65536,  # KiB; illustrative only
    parallelism=1,
    hash_len=32,
    salt_len=16,
)

demo_old_password = "example-old-password--NOT-REAL"
demo_new_password = "example-new-password--NOT-REAL"

# Record that may exist in T1 snapshot.
old_encoded_hash = hasher.hash(demo_old_password)

# Credential created during password change at T2.
new_encoded_hash = hasher.hash(demo_new_password)

assert old_encoded_hash != new_encoded_hash
assert hasher.verify(old_encoded_hash, demo_old_password)
assert hasher.verify(new_encoded_hash, demo_new_password)

try:
    hasher.verify(new_encoded_hash, demo_old_password)
except exceptions.VerifyMismatchError:
    pass
else:
    raise AssertionError("Old password unexpectedly accepted")

# Note: old_encoded_hash still verifies old password.
# Rejecting it after restore depends on version/epoch/policy,
# which cannot be guaranteed by Argon2id alone.
~~~

**Never test against real user passwords or copy production password hashes into QA reports.** Passing Argon2id tests proves KDF creation/verification works; it **does not prove backups are encrypted properly or old credentials are blocked from unauthorized restoration**.

## 21. Post-Restore: Hash Upgrades and Legacy Handling

Multi-year-old backups may hold hashes older than current policy. Upon reopening authentication:

1. **Validate format, algorithm, and cost** for every supported record class.
2. **Never edit the cost field inside a hash**; old digests do not become new digests by rewriting metadata.
3. If old records remain eligible, verify using the **stored legacy salt/cost/encoding**.
4. After valid verification and MFA/account policy checks, **rehash from the verified plaintext** with a fresh salt.
5. Use CAS/credential versions so concurrent password resets are never overwritten.
6. If old hashes are untrusted or retired, route to **safe reset/recovery**.
7. Never reintroduce legacy verifiers permanently just because a backup was old; enforce timelines and retirement policies.

### Difference Between Rehash and Changing Plaintext

~~~text
Old: PBKDF2(P, oldSalt, oldIterations)
New: Argon2id(P, newSalt, currentParameters)
~~~

This is a **rehash of the same plaintext `P`**. If the old PBKDF2 hash was stolen from a leaked backup, adversaries can still guess against that copy. When `P` itself may be compromised, evaluate **forcing a different password**, MFA, and revocation; raising KDF cost does not erase stolen copies.

### Pepper Key Versions and Legacy Restores

Do not delete all old key/pepper versions while valid backups remain restorable, **yet never retain old keys indefinitely without control**. Align key lifecycles, migrations, and post-DR handling for unverifiable credentials with retention policies. Compromised or incident-revoked keys may **not be allowed back into service** merely because an old snapshot needs them.

## 22. Impact on MFA, Sessions, and Recovery

In many architectures, credential backups are one piece of an identity system. Restores can impact:

- **MFA enrollment:** factors enrolled post-snapshot vanish; revoked factors return.
- **Passkeys/WebAuthn:** credential public keys/metadata revert to older states.
- **Session revocation:** self-contained access tokens/JWTs remain accepted unless downstream checks epochs.
- **Refresh token rotation:** already-used or revoked tokens become usable again if older state returns.
- **Recovery email/phone:** older attacker-controlled channels reappear.
- **Force-reset/account locks:** post-backup security flags disappear.

**MFA must never silently disappear due to a DB restore**, and password resets **do not automatically invalidate** all sessions without token/epoch enforcement. DR policies must audit both **primary and recovery paths**, since attackers target the weaker path.

### Previously Issued Sessions and Historical Truth

A node that issued a session when an old password was valid may leave a signed JWT valid until expiry. Post-restore, if services check only the signature, that session stays active. To enforce revocation, downstream services must inspect **security epochs, token revocation state, or equivalent controls**.

**Restoring a session store without reconciliation** can either resurrect old sessions or drop legitimate ones—plan explicitly for both.

## 23. Responding to Exposed Backups: Different from Disaster Recovery

**Hardware-failure DR** and **backup breach response** follow different playbooks.

### System Broken, Backups Uncompromised

Prioritize artifact integrity, consistent recovery, security-state reconciliation, KMS/pepper checks, session testing, and controlled reopening.

### Evidence of Unauthorized Backup Access

1. **Containment:** revoke public URLs/read grants, halt automated exports, preserve access evidence.
2. **Scope:** which backups, which timestamps, were decryption keys accessed, were copies downloaded?
3. **Classify contents:** salted hashes/KDF params, pepper, recovery secrets, session tokens, PII, business data.
4. **Assess cracking risk:** algorithms, costs, salts, credential ages, password strength, and adversary dwell time.
5. **Take action:** close leak vectors, rotate keys/API tokens/pepper as needed, evaluate forced password resets, MFA, and session revocations.
6. **Notification and compliance:** follow legal duties and evidence; never claim "all plaintext passwords leaked" merely from seeing password hashes.
7. **Remediate root causes:** IAM, KMS policies, object access, retention, pipelines, and dump sharing.
8. **Post-incident monitoring:** anomalous logins, credential stuffing, key usage, download logs, and reset abuse.

### Distinguishing Three Incident Tiers

| Evidence | Valid Conclusion | Response Direction |
|---|---|---|
| **Only encrypted backup object copied**, keys verified protected | Future risk if encryption/keys ever break | Audit encryption/keys/IAM, scope, incident handling, obligations |
| **Plaintext or decrypted backup leaked**, holding salted password hashes | Adversary can run offline guessing | Assess KDF/costs/passwords, risk-based resets, MFA |
| **Backup plus active keys/pepper/tokens leaked** | Direct abuse paths or easier cracking | Rotate/revoke per secret class, protect accounts, deep investigation |

Never conclude "the backup was encrypted so we're definitely safe" without checking key exposure. Equally, never claim **all plaintext passwords were stolen** solely because "a backup held password hashes."

## 24. Backups in Staging, CI, and Support Channels

A common mistake is securing production backups tightly while spawning **weakly protected test copies**:

~~~text
Production DB:
  Tight IAM, encrypted backups, proper retention

Developer staging:
  full production SQL dump
  accessible to many engineers
  attached to tickets or synced to laptops
~~~

That is still a copy of real credentials. If leaked, adversaries guess offline even though staging lacks production connectivity.

**Prefer synthetic data** for testing schemas, KDFs, and restores. Where real data is strictly justified, require approval, matching sensitivity controls, and field stripping wherever feasible. Replacing emails/usernames while **keeping production password hashes** does not eliminate password-guessing risk.

### Sanitizing Test Data

A DR test fixture can generate Argon2id/bcrypt/scrypt/PBKDF2 credentials from **dummy passwords** and deliberately include legacy records to test migrations. Never copy real user passwords/hashes merely to test verification code or restore scripts.

## 25. Observing and Auditing Backups Without Exposing Credentials

| Metric / Event | Purpose | Never Record |
|---|---|---|
| Backup job succeeded/failed | Monitor availability | Raw credential table rows |
| Backup age and last restorable point | Verify RPO | Detailed password hashes |
| Restore drill duration | Measure actual RTO | Real reset tokens or plaintext |
| Encryption/key version | Track decryptability | Raw KMS/pepper keys |
| Backup integrity result | Detect corrupted/altered artifacts | Secrets inside payloads |
| IAM access/decrypt audit | Investigate who read artifacts | User content |
| Restored credential version conflicts | Detect stale state | Account passwords |
| Reconciliation pending count | Identify accounts needing recovery | Raw tokens/challenges |
| Immutable retention status | Verify deletion protection | Unnecessary info |
| Backup/KDF algorithm distribution | Estimate legacy risk | Full hash exports to analytics |

**Never use full encoded password hashes as metric labels or correlation IDs.** Hashes remain sensitive for offline guessing; telemetry should record only algorithm names, cost bands, policy versions, and aggregates.

### Do Not Confuse Checksums with Secrecy

A file checksum detecting transfer errors or corruption **provides no confidentiality**. To resist tampering by adversaries able to replace both file and checksum, use keyed/signed integrity verification within proper trust boundaries or storage services enforcing those guarantees.

## 26. Twelve Practical Scenarios

### A — Public Bucket Holding SQL Dumps

An automated job exports `account_credentials` as a SQL dump to a bucket downloadable by anyone knowing the URL. The DB uses Argon2id and unique salts.

**Analysis:** Argon2id raises offline guessing costs yet **does not erase backup exposure risk**. Revoke public access, audit downloads, assess data/algorithm scope, secure export pipelines, and respond per evidence.

### B — Encrypted Backup and Key in Same Folder

Operations encrypts backups yet leaves a file with the raw encryption key in the same directory under the same read permissions.

**Analysis:** Anyone reading both decrypts the backup. Isolate keys via KMS/envelope encryption, separate decrypt permissions, and test DR key recovery. Never mistake Base64 or renaming keys for security controls.

### C — Restore Reactivates Old Passwords

A user changed from `P_old` to `P_new` after an incident. Next day, an old backup is restored and `P_old` logs in again.

**Analysis:** Freshness/authorization failure. Restores require security-event reconciliation or forced recovery when validity cannot be proven, instead of opening logins immediately post-restore.

### D — Old Reset Token Reverts to Unused

A reset token was already consumed, yet an older backup had `consumed_at=NULL`. After restore, the old link is replayed and succeeds again.

**Analysis:** Needs high-water/revocation tracking or policy invalidation of all restored challenges; check TTL/single-use at commit without trusting old snapshots.

### E — DB Backup Intact but Pepper Was Deleted

The DB holds salted hashes and pepper version 3 metadata. After a disaster, KMS no longer holds key 3.

**Analysis:** Verifying those hashes is impossible without a designed recovery path. Maintain independent DR key lifecycles and fall back to safe forced resets if needed; never embed raw pepper in DB backups for simplicity.

### F — Old Backup Contains Low-Cost Bcrypt

Production migrated to Argon2id, yet a snapshot from months ago holds low-cost bcrypt.

**Analysis:** Enforce strong encryption/IAM/retention on old backups. Upon restore, never treat legacy hashes as meeting current policy; use bounded legacy verifiers or force resets, rehashing only from valid plaintext.

### G — Deleted Account Unintentionally Resurrected

A user closed their account and primary data was deleted. Restoring an earlier backup brings the account back.

**Analysis:** Maintain deletion ledgers/tombstones or post-restore reconciliation; separate retention duties from account reactivation rights. Never allow logins solely because rows existed in a snapshot.

### H — Object Storage Immutable, Yet Keys Destroyed

Backups cannot be deleted for 90 days, yet one operator account could schedule destruction of all decryption keys early.

**Analysis:** Object immutability does not guarantee recoverability; key lifecycles and destruction rights form a separate failure domain. Require approvals, key recovery plans, and drills.

### I — Staging Snapshot Downloaded to Laptop

An engineer takes a production copy (including password hashes) to test schema upgrades, then syncs it to a personal drive.

**Analysis:** That is a credential backup inside a weak trust domain. Use synthetic data or approved access-controlled environments; purge and inventory spawned copies.

### J — Concurrent Restores Across Two Regions

East and West regions restore backups from different timestamps and both begin serving logins.

**Analysis:** Credentials split-brain and epochs diverge. Enforce authoritative writers/fencing/quorum or equivalent coordination; never use node-timestamp last-write-wins to pick valid passwords.

### K — Backups Report Success Without Ever Testing Restore

Dashboards show 100% backup success, yet during a real outage operations lacks KMS decrypt rights or WAL logs for PITR.

**Analysis:** Backup success **does not equal restore readiness**. Test decryption, schemas, log chains, reconciliation, and real RTO/RPO inside isolated environments.

### L — MFA Disabled After Restore

An account enabled MFA last week, yet an older snapshot restores MFA disabled. The auth service permits password-only login.

**Analysis:** Reconcile MFA enrollments/security policies with trusted sources; when uncertain, block full login and require high-assurance recovery. Never treat stale snapshots as authorization to drop MFA.

## 27. Acceptance Test Suite

| Test Case | Expected Outcome |
|---|---|
| Full backup containing credentials | Holds complete encoded hashes, salts/costs, metadata; zero plaintext |
| Backup taken after password change | Restores newer credential at matching recovery point |
| Logical dump/export | Separately encrypted/protected, never public |
| Incremental/WAL backups | Cataloged and protected at matching sensitivity |
| Volume snapshot containing temp files | Classified/checked to prevent unplanned secret leaks |
| Unauthorized access to backup object | Blocked by IAM/encryption or surfaced by auditing |
| Object read without decrypt permission | Cannot extract backup plaintext when duties are separated |
| Backup operator role | Cannot unilaterally restore production or read raw keys |
| Backup encryption key rotation | Older-key backups still have approved recovery paths |
| KMS unavailable during DR | Does not skip encryption/pepper; documented runbook handles it |
| Unapproved key destruction/revocation | Restricted by permissions and workflows |
| Immutable snapshot inside retention | Cannot be altered/deleted prematurely |
| Corrupted artifact or bad manifest | Rejected prior to serving authentication |
| Restore missing WAL or mismatched schema | DR is not declared complete |
| Argon2id password hashes from backup | Verify accurately with stored salt/`m/t/p` |
| Legacy bcrypt/scrypt/PBKDF2 hashes | Bounded verifier/cost checks or controlled recovery |
| Cost metadata tampered to huge values | Backend does not allocate abnormal RAM/CPU |
| Public salt inside backup | Not treated as pepper; overall backup remains protected |
| Creating new hash post-restore | Fresh CSPRNG salt and current KDF policy |
| Verifying stored hash | Does not generate a new salt during verify |
| Rehashing old digest without plaintext | Rejected as invalid migration |
| Restoring snapshot prior to password change | Older credential version caught; full session withheld |
| Ledger/high-water mark also rolled back | Tests detect missing independent authority and fail closed |
| Committed event missing from ledger | Consistency/handoff drills catch gaps; async events not blindly trusted |
| Restoring consumed reset token | Token cannot replay |
| Restoring used recovery code | Code cannot revive |
| Restoring MFA state before factor change | Revoked factor does not regain validity |
| Restoring deleted/disabled account state | Account never re-opens inadvertently |
| Session/JWT with older epoch | Rejected downstream per revocation policy |
| Validly signed yet revoked access token | Signature alone does not bypass state checks when revocation applies |
| Restore finished prior to reconciliation | Auth service remains restricted / withholds full sessions |
| Multi-region restore with conflicting records | Authoritative writer/fencing prevents split-brain |
| Retention of old backups holding old hashes | Lifecycle policies protect and retire them |
| Post-restore data deletion | Tombstones/reconciliation preserve erasure per policy |
| Staging restore | Uses synthetic data; no production hashes sent to weaker envs |
| Auditing decrypt/download/restore | Logs required metadata, never full passwords/hashes |
| Post-restore KDF/API verification | Rate limits, MFA, input bounds, and KDF concurrency remain active |
| Backup integrity checksum | Public checksum never mistaken for authenticated integrity |
| RTO/RPO during drills | Measured alongside security freshness checks |
| Exposed backup response | Containment, scoping, rotation/revocation, and proper notification |

**Testing must use synthetic accounts and credentials**, never asking users for real passwords. Passing one restore test proves behavior only for that snapshot and environment; repeat regularly after schema, KDF, KMS, session service, or retention changes.

## 28. Implementation and Operations Checklist

- [ ] Back up only **one-way password hashes and required metadata**, never plaintext passwords.
- [ ] All new credentials use suitable Argon2id/bcrypt/scrypt/PBKDF2, unique CSPRNG salts, and benchmarked work factors.
- [ ] Backups retain full algorithm/cost/salt/digest, `encodingPolicyId`, and credential versions for accurate verification.
- [ ] Maintain an inventory of full/incremental/PITR/WAL/snapshot/export stores potentially holding credentials.
- [ ] Distinguish replicas from backups capable of pre-incident point-in-time recovery.
- [ ] Encrypt backups at rest and in transit using approved mechanisms.
- [ ] Manage decryption keys separately with versioning, rotation, auditing, and DR procedures.
- [ ] Never store raw backup keys/pepper next to dump files or grant broad unnecessary decryption rights.
- [ ] IAM separates backup creation, object reads, decryption, restores, and key administration.
- [ ] Require approvals/audits for restores capable of modifying production credentials.
- [ ] Backup vaults enforce finite retention, tamper/delete protection, and isolated failure domains from production.
- [ ] Maintain appropriate offsite/independent copies and test access/decryption.
- [ ] Never leave SQL dumps containing production hashes in CI logs, tickets, laptops, or unprotected staging.
- [ ] Backup manifests/metadata verify integrity and trustworthy schema/PITR positions.
- [ ] Define separate RPO/RTO **and** security-state freshness criteria.
- [ ] Before opening auth post-restore, verify credential state is not older than committed events.
- [ ] Maintain a security-event ledger/log/high-water mark **genuinely immune to snapshot rollback**, or restrict access when proof is missing.
- [ ] Protocols writing credentials and security events must not silently drop committed events.
- [ ] Never trust `credential_version` restored from the same snapshot as proof of "latest."
- [ ] Used or revoked reset tokens/recovery codes cannot revive after restore.
- [ ] Reconcile MFA enrollments, passkeys, recovery emails, and account disables/deletions.
- [ ] All downstream APIs enforce session/security epochs per policy.
- [ ] Never issue full sessions while security state remains unverified.
- [ ] Legacy KDFs from backups use bounded verifiers with clear upgrade and safe reset paths.
- [ ] Never rehash old hashes as plaintext; rehash only from verified passwords or recovery resets.
- [ ] Plan for cases where legacy pepper/KMS keys cannot or must not be recovered.
- [ ] Assess historical backups retaining old hashes after migrations and password changes.
- [ ] Enforce deletion/retention policies and post-restore reconciliation for deleted accounts.
- [ ] Maintain a backup-exposure incident runbook distinguishing encrypted objects from plaintext hashes or compromised keys/pepper.
- [ ] Run isolated restore drills using synthetic data, validating hashes/MFA/sessions/epochs and real RTO/RPO.
- [ ] Monitor backup age, restore drills, encryption status, KMS/decrypt audits, and reconciliation failures without leaking secrets.

## 29. Key Takeaways

**Password hash backups** sit at the intersection of **cryptography, operations, and access consistency**. Strong salted one-way password hashing with proper work factors defends when adversaries acquire credential records; backup encryption, key isolation, restricted access, and retention reduce the chance they reach that data. Yet **a valid backup is not automatically a valid authentication state to restore into production**.

Whenever accounts have changed passwords, revoked tokens, enabled MFA, or been disabled, **restoring an older snapshot must preserve the force of security changes made after that snapshot**, via guaranteed logs/ledgers or restricted recovery when proof is incomplete. Fresh salts, rehashing, checksums, or replicas alone cannot solve that.

**Conclusion:** **Encrypt and restrict backups containing password hashes**, isolate keys/pepper, drill real recoverability, and defend historical backups against offline guessing. During restores, **never open authentication from stale credentials**: reconcile credential versions, reset challenges, MFA, session revocations, and account states against authoritative sources of truth. **Secure backups are not merely about recovering stored bytes, but recovering data the system is still allowed to trust.**
