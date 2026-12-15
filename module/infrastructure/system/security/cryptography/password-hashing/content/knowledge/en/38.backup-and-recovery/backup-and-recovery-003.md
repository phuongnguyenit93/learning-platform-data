# Backup encryption for password verifier data

## 1. Why do authentication database backups require encryption?

Backups enable service recovery after hardware failures, accidental deletions, ransomware, data corruption, or regional outages. However, authentication system backups typically contain **password verifiers**, emails/identifiers, MFA state, reset metadata, session-related data, and sometimes authorization records. If a copy is stolen, an attacker can take the data offline and analyze it **offline** without hitting the login API's rate limits.

The **"Backup Encryption"** lesson belongs to the **Backup and Recovery** chapter of the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module. The module focuses on storing and verifying passwords securely against offline guessing threats; distinguishing password hashing from general encryption; comparing **Argon2id, bcrypt, scrypt, and PBKDF2**; applying salts, tuning computational cost, upgrading hashes, and securing the login flow.

Key points to grasp upfront:

- **Password hashing** is an intentional one-way transformation used to verify candidate passwords. Verifiers should use a dedicated KDF with salts and work factors, such as Argon2id.
- **Backup encryption** protects data copies at rest; to protect data in transit, pipelines also need TLS or end-to-end encryption before upload. This provides a different access-control and data-confidentiality layer than a KDF.
- Backup encryption **does not replace** secure password hashing; password hashing **does not replace** backup encryption.
- Once a backup is decrypted for restore, verifiers become accessible again just like live DB data. Keys, restore permissions, and recovery environments must all be protected.

> **Principle:** Encrypt every backup containing credential data using managed mechanisms, keep decryption keys separate from backups, restrict read/restore permissions, verify integrity, and regularly drill recoveries. At the same time, continue applying slow/memory-hard password KDFs for every verifier.

### Learning objectives

After this lesson, you will be able to:

1. Identify sensitive data across full backups, snapshots, WAL/transaction logs, replicas, exports, and DR copies.
2. Distinguish **encryption at rest**, **encryption in transit**, password hashing, and application-level encryption.
3. Design **envelope encryption** using data encryption keys (DEKs) and key encryption keys (KEKs) managed by KMS/HSM.
4. Select appropriate authenticated encryption and understand nonces, tags, AAD, and key management.
5. Design key lifecycles, rotation, key disable/revoke procedures, and historical backup decryption capability.
6. Protect backups from unauthorized deletion/tampering via immutable/offline copies, integrity checks, and least privilege.
7. Execute controlled restores without rolling back credential epochs, resurrecting reset passwords, or reopening legacy verifiers.
8. Define RPO/RTO, validate restores, monitor operations, and respond to backup/key leak incidents.

## 2. Threat model: what can a backup expose?

A backup contains more than just the `users` table. It can include schemas, indexes, auxiliary tables, and change histories. Inventory scope:

| Component | Possible contents | Exposure risk |
| --- | --- | --- |
| **Full database backup** | User identifiers, password verifiers, salts, KDF metadata, MFA state, reset state | Offline password guessing, account takeover for weak/reused passwords |
| **Incremental/differential backup** | Modified rows, old/new verifiers, account states | Exposes recently reset credentials or sensitive history |
| **WAL/redo/binlog** | Changed column values, statements, or transaction metadata depending on config | May reconstruct updated verifiers or credential records |
| **Volume/storage snapshot** | Entire DB files, caches, temp files, or page data | Leaks data outside standard logical export scopes |
| **Read replica/DR replica** | Near-complete DB copy | Expands the footprint requiring protection |
| **Logical export/CSV/ETL** | Extracted tables or columns | Easily downloaded to laptops, analytics, or permissive object storage |
| **Application/config backup** | DB connection configs, key IDs, secret references, potentially misconfigured secrets | Combined with DB backups, may enable decryption or system access |
| **Support/debug dump** | SQL dumps, diagnostic bundles, crash data | Moves verifiers and personal data outside the backup platform |
| **Password history** | Legacy verifiers across multiple algorithms/costs | Expands material available for offline guessing |

### 2.1. What can an adversary do with a stolen backup?

If a backup contains password verifiers, an attacker can:

1. Parse formats and identify Argon2id, bcrypt, scrypt, PBKDF2, or fast legacy hashes.
2. Test common passwords, dictionaries, mangled variants, and passwords leaked from other breaches.
3. Run KDF computations on dedicated GPUs/CPUs/rigs unhindered by login rate limits, lockouts, or MFA challenges.
4. Prioritize accounts whose verifiers use fast hashes, weak salts, low costs, or no salts.
5. Reuse recovered passwords for **credential stuffing** against other services if users reuse passwords.

Argon2id with proper memory cost and work factors raises offline guessing costs, yet cannot turn a weak password into an unbreakable secret. **Backup encryption** adds a barrier preventing attackers from reading verifiers without decryption keys/permissions.

### 2.2. Backup encryption does not eliminate post-restore risk

Once decrypted for restore, the DB must operate and the application must access data. If the restore environment lacks isolation, grants overly broad permissions, or leaves temporary DB copies lying around, data can still leak. Therefore, the threat model must span **backup creation -> transfer -> storage -> key access -> restore -> cleanup**.

## 3. Distinguishing password hashing, backup encryption, and transport encryption

| Mechanism | Purpose | Reversible? | Example |
| --- | --- | --- | --- |
| **Password hashing/KDF** | Verify candidate passwords | No decryption back to original password | Argon2id, bcrypt, scrypt, PBKDF2 |
| **Backup encryption** | Protect files/DB copies from parties lacking keys | Yes, when granted valid key access | AES-256-GCM or managed backup encryption |
| **Encryption in transit** | Protect data over the network | Endpoints read plaintext after TLS termination | TLS between DB, backup agent, object storage |
| **Application-level encryption** | Protect specific fields even when DB/storage is accessed | Yes via authorized service/key | Envelope encryption for tokens or special fields |
| **Digital signature/MAC** | Authenticate data origin/integrity | Not encryption | HMAC or digital signatures on manifests |

An Argon2id password verifier **is not encrypted so the app can "decrypt" it back to the password**. During backup, the application or platform encrypts the files/volumes/streams holding verifiers. During restore, decrypting the backup yields the **verifier**, never the plaintext password.

### 3.1. Defense-in-depth model

```mermaid
flowchart TD
    A["User password"] --> B["Argon2id + unique salt + approved cost"]
    B --> C["Password verifier stored in credential DB"]
    C --> D["DB backup / snapshot / WAL"]
    D --> E["Backup encryption with DEK"]
    E --> F["DEK wrapped by KMS/HSM KEK"]
    F --> G["Encrypted backup object"]
    G --> H["Restore authorization + key access"]
    H --> I["Decrypt backup into isolated restore environment"]
    I --> J["Restore verifier DB; still one-way password verifier"]
```

**No step converts a password verifier back into the original password.** Post-restore login verification still runs the exact password KDF over user-supplied candidates.

### 3.2. Three common backup encryption layers

| Implementation | Where is data encrypted? | Protects well against | Key limitations |
| --- | --- | --- | --- |
| **Storage/server-side encryption (SSE)** | Storage service or volume encrypts when writing to media | Media theft, direct low-level storage access | Principals authorized to read objects via API typically receive plaintext; does not protect against compromised read credentials |
| **Database/backup-native encryption** | DB engine or backup tool encrypts file/stream before writing | Readers accessing backup files/objects without keys | Requires key/version management and restore-tool compatibility |
| **Client-side/envelope encryption** | Backup agent encrypts before sending ciphertext to storage | Storage accounts/object readers lacking KMS unwrap permissions | Backup process still handles plaintext and DEKs; requires proper nonce, manifest, restore, and key-lifecycle design |

These layers can be combined, provided you document **which layer mitigates which threat**. SSE is a useful baseline; client-side/envelope encryption introduces a stronger boundary when separating storage read access from decryption rights. Double encryption does not automatically double security and can complicate restores and key rotation without clear runbooks.

**TLS remains a separate layer:** SSE at the destination does not mean data was protected while traveling from the DB to the backup service. Use TLS across transit hops, or encrypt client-side before ciphertext leaves the trusted zone.

## 4. Which data must be encrypted in backups?

Policies should rely on **data classification and recoverability**, not whether a filename happens to say "backup."

### 4.1. Minimum scope for authentication systems

- **Credential tables:** current verifiers, formats, separately stored salts/costs, policy versions, key references, revisions/epochs.
- **Password history:** historical verifiers, timestamps, and policy metadata.
- **Account recovery:** reset token state, recovery code verifiers, recovery contacts, and necessary audits.
- **MFA:** TOTP secrets, recovery codes, authenticator device/status metadata, key references.
- **Session/security state:** refresh-token hashes, revocation states, credential epochs, security stamps.
- **Identity/profile:** emails, phone numbers, user identifiers, account status, SSO/passkey links.
- **Transaction logs:** WAL, redo, binlogs, CDC, and transaction archives that may contain column values.
- **Configuration/metadata:** schemas, backup manifests, key IDs, policy versions; verify they contain no raw secrets.

### 4.2. Do not overlook data generated outside full backups

Some systems encrypt full backups yet leave **WAL archives or logical exports** in unencrypted buckets. Others snapshot volumes while omitting encryption on temporary export directories or support bundles. Inventories must cover:

| Source | Checks |
| --- | --- |
| Full backup | Encryption enabled, key ID, retention, access policy |
| Incremental/differential | Same protection level as full backups; dependency on base backup |
| WAL/redo/binlog archive | Replayable and contains credential updates; separate encryption, integrity, and permissions |
| Volume snapshot | Encryption key, account/project, cross-region copies |
| Manual export | Approval workflow, file encryption, TTL, post-use deletion |
| Replication/CDC | TLS, auth, storage encryption, retention, and DLQs |
| Local staging | Disk encryption, directory permissions, cleanup, avoiding lingering temp files |
| Backup catalog/manifest | No key material; still restrict due to topology/metadata disclosure |

### 4.3. Password history backups can be more sensitive than current verifiers

Password history often retains verifiers for multiple prior passwords. An old backup may contain **old passwords users still reuse elsewhere**, or legacy verifiers weaker than current policy. Never treat history as lower-sensitivity internal policy data. Apply the same or stronger protection and explicit retention as the live credential DB backup.

## 5. Envelope encryption: recommended model

A widely adopted pattern is **envelope encryption**:

- **DEK (Data Encryption Key):** randomly generated data key encrypting a backup object or segment.
- **KEK (Key Encryption Key):** key managed in KMS/HSM used to wrap/unwrap DEKs.
- **Ciphertext:** backup payload encrypted under the DEK.
- **Wrapped DEK:** the DEK encrypted/wrapped by the KEK, stored in object metadata.
- **Manifest:** describes format, algorithm, nonce, tag, wrapped-key reference, checksums, and versions — without plaintext keys.

```mermaid
sequenceDiagram
    participant B as Backup service
    participant K as KMS/HSM
    participant S as Backup storage
    B->>K: GenerateDataKey / wrap DEK under KEK
    K-->>B: Plaintext DEK (controlled permissions) + Wrapped DEK
    B->>B: AEAD encrypt backup using DEK
    B->>S: Ciphertext + wrapped DEK + manifest
    Note over B,S: Never write plaintext DEK to logs or temp disk
    S-->>B: Encrypted backup on restore
    B->>K: Unwrap DEK under restore permissions
    K-->>B: Time-scoped plaintext DEK in memory
    B->>B: Authenticate/decrypt and verify manifest
    B->>B: Clean up DEK/buffers per runtime capability
```

**Note:** KMS APIs often generate data keys returning both plaintext and wrapped DEKs, or offer direct encrypt/decrypt primitives depending on the product. Whenever plaintext DEKs enter application memory, the process can access the key in RAM. Envelope encryption eliminates storing long-lived keys alongside data, though it does not magically make the backup process blind to keys.

### 5.1. Why not embed a static key in backup scripts?

If a key resides in scripts, images, repositories, or config files alongside backups, an attacker can steal both **ciphertext and key**. Envelope encryption separates **DEK generation/decryption permissions** from object-storage read access; KMS enforces policies by workload identity, environment, and action.

### 5.2. Essential components of a backup object

| Component | Purpose | Sensitivity |
| --- | --- | --- |
| Ciphertext file/stream | Encrypted DB contents | Sensitive, unreadable if AEAD and keys are properly protected |
| Wrapped DEK | Enables DEK unwrapping via KEK | Sensitive, not a plaintext key |
| KMS key ID/version | Identifies wrapping key | Usually non-secret, though limit metadata exposure |
| Nonce/IV | Input required for AEAD decryption | Usually non-secret, must meet algorithm uniqueness rules |
| Authentication tag | Verifies ciphertext/AAD | Not a key |
| AAD/context | Binds ciphertext to backup ID/tenant/version | Non-secret, must be authenticated |
| Manifest/checksum | Verifies structure and integrity | May leak topology/metadata; sign or MAC if needed |
| Backup timestamp/sequence | Restores the exact chain | Operationally sensitive |

## 6. Choosing authenticated encryption

Backups require both **confidentiality and integrity/authenticity**. A common choice is **AES-256-GCM** (AEAD) with a unique nonce per key, or an AEAD approved by the organization or backup platform. Never design custom cipher modes or roll ad-hoc AES-CBC + hash combinations.

### 6.1. AES-GCM concepts to understand

- **Key:** data encryption key; never hard-code or log.
- **Nonce/IV:** under GCM, must strictly remain unique per key; nonce reuse compromises confidentiality and breaks integrity.
- **Ciphertext:** encrypted payload.
- **Authentication tag:** verifies ciphertext and AAD; tag mismatch must fail decryption.
- **AAD (Additional Authenticated Data):** authenticated but unencrypted metadata, such as backup ID, tenant ID, schema version, and object sequence.

### 6.2. Never consume partial plaintext before tag verification

With AEAD, applications must use APIs properly so plaintext is used **only after tag verification succeeds**. Some streaming APIs emit tentative plaintext bytes before checking the final tag; never parse, restore, or promote that data into production before final authentication succeeds.

### 6.3. Manifest example

```json
{
  "format_version": 2,
  "backup_id": "demo-backup-2026-11-29-001",
  "database_scope": "credential-store",
  "created_at": "2026-11-29T00:00:00Z",
  "cipher": "AES-256-GCM",
  "kek_key_id": "kms-backup-key-v4",
  "wrapped_dek": "<base64-wrapped-key>",
  "nonce": "<base64-unique-nonce>",
  "tag": "<base64-authentication-tag>",
  "schema_version": 12,
  "sequence": 1042
}
```

These values are **illustrative placeholders**, not real keys, nonces, or backups. Real designs require canonical encoding/serialization so AAD values remain deterministic; never write untested ad-hoc canonicalization. If manifests can be tampered with, authenticate manifests via AEAD AAD or separate signatures/MACs by design.

### 6.4. AAD prevents cross-tenant or cross-environment swaps

For instance, bind `backup_id`, `tenant_id`, `database_scope`, `schema_version`, and `sequence` in AAD. If an attacker swaps tenant A's ciphertext into tenant B's restore slot, tenant B's restore checks AAD/context and rejects it. AAD is not secret, yet any modification invalidates the tag.

## 7. Do not roll your own backup encryption when the platform provides it

Prefer **managed database backup encryption** or vendor/organization-supported backup encryption with established KMS, rotation, restore, and audit workflows. Custom crypto wrappers commonly introduce bugs:

- GCM nonce reuse after process restarts or worker cloning;
- Keys written to disk/logs during crashes;
- Tags left unverified prior to restore;
- Manifests and ciphertexts swapped across sequence/tenants;
- Streaming chunk encryption lacking sequence/AAD binding;
- Key rotation breaking decryption of older backups;
- Restore scripts letting under-privileged callers invoke KMS decrypt.

If custom implementation is unavoidable, use vetted cryptographic libraries, reviewed protocols/versions, test vectors, key management, threat modeling, and error handling. **Never use demo snippets below as production backup encryption.**

## 8. KMS/HSM permissions and key separation

### 8.1. Role separation

Never allow a single identity to hold all permissions:

1. Read every backup object;
2. Call KMS decrypt on every key;
3. Delete backups/alter retention;
4. Modify audit logs or key policies.

A reference role split:

| Role | Permissions to grant | Permissions to restrict |
| --- | --- | --- |
| **Backup writer** | Read DB backup stream, generate data keys, write ciphertext/manifests | KMS decrypt historical backups, delete retention, alter key policies |
| **Restore operator** | Request restores via approval workflow, read scoped backups, unwrap needed keys | Modify/delete source backups, administer KEKs |
| **KMS key administrator** | Manage policy/rotation/disable per workflow | Read DB/backup plaintext |
| **Storage administrator** | Manage object lifecycle/replication | No automatic KMS decrypt |
| **Security auditor** | Read audit/key-use logs, verify controls | No need for plaintext credential data |
| **Application runtime** | Access credential DB for business logic | No backup decryption permissions |

This separation is a reference model; actual permissions depend on cloud/on-prem platforms and operating structures.

### 8.2. Least privilege for KMS

- Writers may only **generate/wrap** keys for their backup scope/policy.
- Restore workloads may only **unwrap/decrypt** within approved environments and time windows.
- Never allow developer laptops or routine CI jobs to decrypt production backups.
- Use workload identities/roles rather than long-lived access keys embedded in files.
- Scope by key, account/project, environment, region, backup tag, and operation.
- Audit which identity/role calls encrypt/decrypt, when, from which workload, and for which backup scope.
- Alert on decryption calls outside approved restore windows or from unexpected principals.

### 8.3. Keep keys and backups in separate security domains

If a storage admin can download ciphertext and simultaneously read keys from a bucket/config/secret file, encryption loses its boundary. Separate **storage** permissions from **KMS key-use** permissions, and protect KMS policies and audits independently. Compromising the backup storage account should not automatically grant decryption across all backups.

## 9. Key lifecycle: creation, usage, rotation, disabling, and recovery

Backups may be retained for years, making **future decryptability** just as critical as present confidentiality.

### 9.1. Key lifecycle

1. **Create:** KMS/HSM creates a KEK using approved algorithms/standards with clear owner and purpose.
2. **Use:** fresh DEKs are generated per backup object or defined scope; encrypt backups with AEAD.
3. **Wrap:** KEK wraps the DEK; backups store ciphertext alongside the wrapped DEK.
4. **Rotate:** rotate KEKs per policy, risk, vendor support, and compliance needs.
5. **Retain old key versions:** if historical backups still need old keys to unwrap, never delete those versions prior to rewrap/re-encryption and verified restore tests.
6. **Disable/revoke:** keys can be disabled upon suspected compromise, paired with recovery plans and scope assessment.
7. **Destroy:** permanently destroy keys only after retention expires, approvals are granted, and zero valid backups remain dependent on them.

### 9.2. Rotation does not require re-encrypting every terabyte immediately

With envelope encryption, you can **rewrap DEKs** from the old KEK to the new KEK without decrypting/re-encrypting entire backup payloads, provided the platform and protocol support it. Rewrapping still requires controls:

- Confirm the current wrapped DEK is valid and matches the backup ID/tenant;
- Ensure the new KEK is active and restore-tested;
- Update manifests atomically/with versioning;
- Maintain audit trails and safe rewrap rollback;
- Prove older backups remain restorable before retiring old wrappers/keys.

Rewrapping does not change the underlying ciphertext; it updates DEK protection. If a key compromise may have leaked DEKs or plaintext, rewrapping alone cannot "revoke" knowledge attackers already gained. Evaluate **re-encrypting from a clean source**, rotation, and incident response.

### 9.3. Never delete an old KEK just because a new KEK was created

If last month's backup holds a DEK wrapped by K1, restores still require K1 or a properly rewrapped DEK under K2. **Key destruction is irreversible.** Destroying K1 before checking all retained backups can permanently destroy data recoverability.

### 9.4. Recovery during KMS/HSM outages

Runbooks must address:

- KMS region/account outage: are key replicas/DR configured with clear policies?
- HSM appliance failure: how are vendor key backups/cluster quorums managed under dual control?
- Deleted principal/role: who can restore identities/policies?
- KEK disabled due to false positive: what is the approval workflow to re-enable?
- Genuine key compromise: how to provision new keys, re-encrypt/rewrap, assess exposed backups, and rotate credentials?

**Never store plaintext KEKs in offline files alongside backups** "in case KMS dies." Key recovery material requires dedicated procedures, separated permissions, dual control, periodic drills, and auditing.

## 10. Password hashing policy rotation is not backup key rotation

Two distinct lifecycles are often conflated:

| Operation | Target | How it works |
| --- | --- | --- |
| **Rotate KEK** | Key wrapping backup DEKs | KMS rotation/rewrap/re-encrypt; preserve historical restore capability |
| **Rotate DEK** | Data key per backup object/scope | Generate fresh DEKs for new backups or re-encrypt per policy |
| **Rotate pepper** | Secret used in password verification | Scheme/versioning, rehash-on-login or reset, key access |
| **Upgrade Argon2id cost** | Work factor of password verifiers | Verify old hash under stored params, rehash after MATCH |
| **Rotate TLS certificate** | Backup/DB transport channel | Certificate lifecycle, trust stores, rollout |

Rotating KEKs does not raise Argon2id costs. Raising Argon2id costs does not protect downloaded backup files. Rotating peppers does not encrypt backups. **Each layer requires independent goals and testing.**

## 11. Encryption in transit and protecting backup pipelines

Backup encryption at rest does not protect data in flight if pipelines transmit plaintext files over the network. Enforce **TLS** or approved encrypted channels between:

- DB/backup agent -> backup coordinator;
- Backup coordinator -> object storage;
- Primary region -> DR region;
- Backup archive -> offline/vault storage;
- Restore storage -> isolated restore environment;
- KMS/HSM client -> key management service.

### 11.1. Proper TLS validation

- Verify certificate chains, hostnames, and trust policies; never disable certificate validation to "fix a backup error."
- Never place tokens, credentials, or secrets in URL query parameters prone to logging.
- Use workload identities / short-lived credentials when platforms support them.
- Configure timeouts/retries with backoff to avoid duplicate exports or dangling uploads.
- For large files, use protocol-supported multipart uploads; verify object completion, checksums, and manifests before marking backups successful.

### 11.2. Backup pipelines must not spill plaintext to staging

A frequent mistake is dumping the DB to `/tmp/credential.sql` and encrypting it afterward. If the host is snapshotted, infected with malware, or readable by local users, plaintext sits exposed. Prefer **streaming encryption**, encrypted temp volumes, minimal directory permissions, and verified cleanup. Even with streaming, verify tags/integrity before restoring/consuming data.

### 11.3. Secondary copies need identical protection

If pipelines use retry queues, multipart temp objects, failed uploads, local spools, DLQs, or diagnostic archives, define policies for every location. **Never let failed uploads sit in an unencrypted staging bucket** while the final bucket is well secured.

## 12. Integrity, authenticity, and anti-rollback protection

AEAD encryption provides payload authenticity when used properly, yet systems must also protect **manifests, backup ordering, incremental chains, and provenance**.

### 12.1. Verifying manifests and sequences

Manifests should record:

- Unique backup ID;
- Database/tenant/scope;
- Timestamp and database-authoritative **sequence/LSN**;
- Schema version and backup format version;
- Cipher/algorithm, nonce, tag;
- Wrapped DEK and KMS key reference;
- Checksums/chunk metadata;
- Base backup ID for incrementals/differentials;
- Completion status and originating source.

Do not rely solely on host timestamps due to clock skew or manipulation. Database/backup-authoritative sequences/LSNs establish stronger ordering proof.

### 12.2. Preventing file swapping and rollback

A backup with a valid AEAD tag may still be an **old backup**. AEAD authenticates contents, not whether a snapshot is the latest one intended for recovery. You need:

- Signed/MACed manifests or metadata authenticated by the backup control plane;
- Catalogs storing sequences/retention and audits outside the storage domain if the threat model demands;
- Verification of base/incremental chains and prevention of cross-tenant/cross-DB file mixing;
- Procedures confirming the **recovery point** with owners prior to promotion;
- Post-restore reconciliation of password changes, credential epochs, revoked sessions, and reset-token state from trusted sources.

### 12.3. Hashes/checksums alone do not prove origin

SHA-256 checksums detect accidental corruption if the expected digest is protected, yet attackers able to edit both file and checksum can recompute it. To prevent tampering, use **AEAD tags, MACs, or signatures** with independently protected keys/manifests.

## 13. Immutable, offline, and cross-account copies

Encryption is one layer; backups also require protection against **deletion or tampering** by ransomware, compromised admins, or human mistakes.

### 13.1. Immutable/WORM storage

- Object Lock / WORM or immutable retention prevents deletion/modification before policy expiry.
- Backup writers should not hold rights to shorten retention or delete written objects.
- Storage admins and KMS admins should be separate roles.
- Retention should be long enough to catch corruption/compromise without retaining data past obligations.
- Maintain audited workflows for legal holds and retention exceptions.

### 13.2. Offline or logically isolated copies

Offline/air-gapped copies or separate accounts/projects defend against attackers compromising production and wiping online backups. Enforce:

- Separate storage accounts sharing no admin credentials with production;
- Short-lived access credentials and approvals for restores;
- Copy inventories, checksum/manifest checks, and sync timestamps;
- Periodic restore tests from genuinely independent copies, not just the latest online copy;
- KEK/DR keys protected in a distinct administrative domain while remaining recoverable.

### 13.3. Immutability does not mean data is clean

An immutable backup may preserve data altered by attackers **prior to backup time**, or already-corrupted data. Maintain anomaly detection, integrity checks, malware/ransomware indicators, and multiple historical recovery points. **An immutable copy of compromised data is still compromised data.**

## 14. Read permissions, retention, and data minimization

### 14.1. Least privilege

Not every DBA, developer, or support engineer needs to download credential DB backups to personal laptops. Separate permissions for:

- Who can **create** backups;
- Who can list metadata;
- Who can download ciphertext;
- Who can request KMS unwrap/decrypt;
- Who can restore into isolated environments;
- Who can promote restores to production;
- Who can delete/expire per retention;
- Who can read audits.

Sensitive actions should require **approval/dual control** based on risk, especially restoring credential data and destroying keys.

### 14.2. Sensible retention

Keeping backups forever expands the pool of historical verifiers exposed to offline guessing if leaked. Deleting too early destroys recoverability/compliance. Policies must cover:

- Full/incremental/WAL retention;
- Separate password history retention;
- Backup immutability/legal holds;
- Expiration of staging objects and failed uploads;
- KMS key retention aligned with restorable backups;
- Secure deletion aligned with storage capabilities and policy;
- Verification that expired backups do not linger in replication/versioning/archives.

### 14.3. Data minimization prior to backup

If debug/export columns aren't needed for recovery, avoid sweeping them into every archive by default. However, **never strip essential password verifiers or credential state** and assume users can log in after restore. Restore designs must explicitly define mandatory fields versus safely regenerable data.

## 15. Encrypted backup creation workflow

A reference workflow:

1. Define **backup scope**, database, tenant, schema version, point-in-time/LSN, and retention.
2. Authenticate workload identity and DB read permissions; invoke the DB's consistent snapshot/backup API.
3. Request KMS to generate a DEK or wrap a DEK under an approved KEK.
4. Stream data through **AEAD encryption**; bind AAD to backup ID, scope, schema version, and sequence.
5. Upload ciphertext, wrapped DEK, and manifest to encrypted/immutable storage.
6. Verify completion, checksums/tags, sequence, and catalog records.
7. Write audit entries **excluding passwords, verifiers, plaintext DEKs, or key material**.
8. Clean up staging/temp files and key buffers per runtime capability; verify no unprotected failed-upload objects remain.
9. Register the backup in inventory/retention and schedule restore validation.

### 15.1. Illustrative pseudocode

```text
PSEUDOCODE — not a production backup command:

backup = database.consistent_snapshot(scope="credential-store")
metadata = {
    backup_id, tenant, schema_version, sequence, created_at
}

dek, wrapped_dek = kms.generate_data_key(
    key_id=approved_backup_kek,
    encryption_context=metadata
)

nonce = secure_unique_nonce_for_this_key_use()
ciphertext, tag = aead_encrypt_stream(
    key=dek,
    nonce=nonce,
    plaintext=backup.stream,
    aad=canonical(metadata)
)

manifest = authenticated_manifest(
    metadata, cipher, nonce, tag, wrapped_dek, checksums
)

storage.put_immutable(ciphertext, manifest)
catalog.record_committed_backup(manifest_reference)
audit.record("backup.completed", safe_metadata_only)

cleanup_plaintext_staging_and_key_buffers_best_effort()
```

**Do not copy this pseudocode into production as a crypto implementation.** Real implementations require concrete DB/KMS/storage APIs, nonce-uniqueness guarantees, chunk sequencing, tag verification, manifest signing, crash consistency, and key lifecycles. Use managed backup encryption if it satisfies your threat model.

## 16. Secure backup recovery

Restores are high-privilege operations. Never let operators decrypt backups straight into production merely because decryption succeeded.

### 16.1. Restore steps

1. **Approval:** confirm incident/change, backup ID, tenant/database, point-in-time, requester, and approver.
2. **Source selection:** verify manifest, sequence, incremental chain, provenance, and integrity.
3. **Key verification:** confirm key ID/version availability and restore workload unwrap permissions.
4. **Isolation:** restore into a segregated environment/network with no public login and no live email/SMS providers.
5. **Decryption:** verify AEAD tag/manifest before using any plaintext.
6. **DB checks:** schema, migration version, referential integrity, row counts, and application consistency.
7. **Credential checks:** current verifier formats/costs, password history, MFA/recovery state, credential epochs, and post-backup resets/revocations.
8. **Reconciliation:** reapply non-rollbackable credential/security state changes, or require recovery/reset when current state cannot be proven.
9. **Application tests:** synthetic login, MFA, session, password reset, key availability, auditing, and critical flows.
10. **Controlled promotion:** shift traffic only after sign-off, monitoring readiness, and rollback plans.
11. **Cleanup:** delete/expire temporary restored data, revoke temporary roles/key access, finalize audits, and close the incident/change.

### 16.2. Prevent restores from sending real emails/resets

Restored test environments may hold real user records, unexpired reset tokens, MFA state, or notification outboxes. If connected to production SMTP/SMS/webhooks, the environment can send spurious notices or activate unintended reset tokens. **Disable side effects**, use fake sinks, and isolate networks until verification concludes.

### 16.3. Restores must not resurrect revoked credentials

Example:

- Backup at T1 holds password P1 and `credential_epoch=5`.
- User resets to P2 at T2; system increments epoch to 6 and revokes old sessions.
- An incident at T3 forces DB restore back to T1.

If the app immediately uses the restored DB, **P1 could become valid again** and session/revocation state could regress. This is a security-state rollback flaw, even though the backup itself was intact and decrypted cleanly.

Addressing this requires a state source more authoritative than the old snapshot: a protected transaction/event ledger, identity/security control plane, revocation registry, or forced reset/re-authentication for the affected scope. Without a fresher source, you cannot assume knowledge of post-T1 credential changes; follow a **fail-safe recovery policy**.

## 17. RPO, RTO, and historical backup decryptability

- **RPO (Recovery Point Objective):** acceptable data loss measured in time, i.e., recovering within a defined boundary of recent state.
- **RTO (Recovery Time Objective):** target duration to restore service operations.
- **Restore success rate:** percentage of restore drills meeting all requirements.
- **Key recovery readiness:** ability to retrieve required keys/permissions during an actual disaster, not only during normal business hours.

### 17.1. Encrypted backup without keys = unrecoverable

If a KEK is deleted or unwrap permissions are lost, ciphertext may remain intact yet **impossible to restore**. Backup plans must track key ID/version metadata, owners, regions, recovery dependencies, and retention windows.

### 17.2. RPO depends on more than backup frequency

Nightly full backups plus continuous WAL archiving can beat full-backup-only RPO, but only if WAL segments are stored **completely, consistently, encrypted, and replayable**. Missing one segment can make certain PITR targets unreachable.

### 17.3. RTO can be gated by KMS and key approvals

During a disaster, dual-control approvers or recovery-role custodians may be unavailable. Drill:

- Whether authorized staff can reach KMS in the DR region;
- Whether policies/identities recover if the production IdP is down;
- Whether KMS rate limits/quotas support unwrapping all needed backups;
- Total time to rehydrate objects, decrypt, restore DBs, and replay WALs;
- Integrity verification and credential state reconciliation time.

**Never measure file download time alone** and declare RTO met.

## 18. Incident response when backups or keys are exposed

### 18.1. Incident classification

| Scenario | Implication | Core response |
| --- | --- | --- |
| Ciphertext-only exposure, keys protected, AEAD sound | Metadata/retention risk; plaintext exposure unproven | Revoke storage access, audit access, verify key/audits |
| Ciphertext + wrapped DEK exposed, KEK untouched | Attacker still needs key authority | Inspect KMS permissions/logs, restrict principals |
| Unauthorized principal called KMS decrypt/unwrap | DEK/plaintext potentially exposed | Disable/revoke principal, investigate scope/backups/time |
| Plaintext DB backup exposed | Verifiers and PII may be extracted | Credential data incident; assess offline cracking/reuse |
| KEK/key material exposed | Multiple backups wrapped by that key may be decryptable | Key compromise response, rewrap/re-encrypt, audit historical backups |
| Old backup with SHA-1/MD5/low-cost verifiers exposed | High offline cracking risk | Evaluate credential resets/rotations and cross-service reuse |
| Backups deleted/tampered/ransomware | Loss of availability or integrity | Switch to immutable/offline copies, verify manifests |

### 18.2. Response checklist

1. Preserve audit logs, backup catalogs, KMS key-use events, and identity events.
2. Identify affected **backup IDs, schemas/data scopes, timestamps, tenants, key versions, and principals**.
3. Revoke compromised access/storage credentials and KMS permissions; avoid knee-jerk key deletion that breaks legitimate restores.
4. Determine whether exposure was ciphertext-only or genuine plaintext/DEK/KEK compromise; never assume safety just because an object is named `encrypted`.
5. Evaluate password verifier algorithms/costs in the snapshot, affected account counts, and password reuse risks.
6. Assess forcing password resets, rotating peppers, revoking sessions/refresh tokens, and notifications based on impact.
7. Create clean new backups using fresh keys/policies from a trusted source; verify restore before retiring old keys.
8. Audit staging, logs, ETLs, DLQs, exports, and secondary copies; delete/expire per incident/legal policy.
9. Document decisions, evidence, owners, recovery outcomes, and lessons learned.

**Rotating keys does not revoke information attackers already decrypted.** If plaintext backups were stolen, re-encrypting current backups does not remove old password verifiers from an adversary's hands; handle credential remediation separately.

## 19. Testing and drilling backup encryption

### 19.1. Test matrix

| Scenario | Expected outcome |
| --- | --- |
| Backup writer creates full backup | Ciphertext stored, manifest valid, key wrapped |
| Backup writer lacks KMS permission | Fails safely; never falls back to plaintext |
| One byte tampered in object | AEAD tag/integrity check fails |
| Wrong nonce/tag/AAD | Restore rejected before consuming plaintext |
| Cross-tenant backup swap | AAD/manifest binding catches scope mismatch |
| Restore with valid legacy key version | Decrypt/restore succeeds in isolated environment |
| Disabled KEK | Clear restore error; recovery/approval flow triggered |
| Premature KEK destruction | Readiness checks catch dependency before production key deletion |
| Interrupted multipart upload | Incomplete object never marked backup completed |
| Missing WAL segment | PITR stops at valid point; never claims wrong target achieved |
| Backup contains legacy hashes | Inventory notes formats/costs; data remains encrypted |
| Restored DB snapshot older than password reset | Epoch/revocations reconciled; old passwords/sessions not resurrected |
| Restore test with outbox/reset tokens | Zero real notifications/reset side effects fired |
| Admin attempts backup object deletion | Protected by immutable retention or offline copy |
| Key usage by unfamiliar principal | Audits/alerts and incident workflow trigger |
| Backup past retention | Lifecycle cleanup and key retention handled consistently |

### 19.2. Periodic restore drills

A strong program does more than take daily backups. Actually **restore them**:

- Pick a backup from independent/immutable storage;
- Obtain keys via formal role/approval flows, not personal developer keys;
- Restore into an isolated environment;
- Verify tags, manifests, schemas, WAL chains, row counts, and app integration;
- Test login with synthetic accounts, MFA, reset flows, and credential epochs;
- Measure elapsed time from request to usable service;
- Document manual steps, key-approval delays, and unautomated gaps;
- Clean up restored data and temporary permissions.

Drills must include **historical backups encrypted under old KEKs**, not just the latest backup. If key rotation occurred while drills only tested recent backups, you may discover too late that old backups cannot be decrypted.

### 19.3. Testing recovery across failure domains

Test at least these scenarios:

1. Production account access lost;
2. Primary region/KMS region unavailable;
3. Object storage account locked or deleted;
4. A KEK disabled;
5. Credential control plane unavailable;
6. Backup catalog corrupted while objects remain intact;
7. Restore into a clean environment from offline copies.

You do not need to destroy production to test these. Use controlled DR/test environments, keys, and synthetic datasets.

## 20. Common design mistakes

| Mistake | Consequence | Correct approach |
| --- | --- | --- |
| Thinking Argon2id alone makes backup encryption unnecessary | DB backup thieves still crack offline | Use both strong KDFs **and** backup encryption |
| Thinking AES-256 backups make password storage safe | Live DB or other verifier exports can still leak | Dedicated password KDF + backup controls |
| Storing KEKs in the same bucket as ciphertext | Anyone reading backups grabs the key too | KMS/HSM, separate domains and permissions |
| Hard-coding DEKs in scripts | Secrets get committed/logged/copied | Generate/wrap through key management |
| Reusing GCM nonces | Breaks confidentiality/integrity | Proper nonce lifecycle, vetted libraries/platforms |
| Accepting plaintext before AEAD tag verification | Forged data may be processed | Consume only after authentication succeeds |
| Encrypting full backups while ignoring WALs/exports | Updated verifiers leak through secondary paths | Inventory all copies and logs |
| SHA-256 checksums without a trust anchor | Attackers alter both files and checksums | AEAD/MAC/signatures + protected manifests |
| Same principal reads storage and calls KMS decrypt | Compromising one role yields plaintext | Separation of duties, least privilege |
| Deleting old KEK immediately after rotation | Historical backups become undecryptable | Rewrap/re-encrypt + restore test before destruction |
| Rewrapping after key compromise without investigation | Fails to revoke already-leaked data | Incident response, re-encrypt from clean source |
| Restoring straight into production to test | Fires side effects, broken resets/sessions/notifications | Isolated restore, fake sinks, sign-off |
| Restoring old snapshots without epoch reconciliation | Old passwords/revoked sessions resurrect | Reconcile security state or recovery/reset |
| Keeping backups indefinitely | Expands exposed verifiers and PII | Owner-backed retention/legal holds |
| Downloading production backups to dev laptops | Creates uncontrolled copies | Synthetic test data, isolated restore workspaces |
| Logging plaintext DEKs or credential verifiers | Creates unauthorized secret archives | Safe audit metadata, redact at source |
| Treating successful upload as usable backup | Objects/manifests/WAL/keys may be incomplete | Verify completion and run restore drills |
| Testing only new backups after key rotation | Older backups may fail recovery | Test across multiple/historical key versions |

## 21. Worked scenario exercises

### Exercise 1 — With Argon2id, do we still need backup encryption?

**Prompt:** A DB stores all password verifiers using Argon2id, so the team argues backups can stay plaintext in an internal bucket. Is this correct?

**Solution:** No. Anyone obtaining the backup can guess passwords offline without login rate limits. Argon2id increases per-guess cost yet does not replace backup encryption, storage access controls, immutable copies, and auditing.

### Exercise 2 — Encrypted backup with the key in the same bucket

**Prompt:** Ciphertext and `backup.key` sit side by side in the same object bucket with identical read permissions. What does encryption protect?

**Solution:** Very little against an attacker with bucket read access; they grab both ciphertext and key. Separate keys into KMS/HSM, enforce independent policies and workload identities, and audit key usage.

### Exercise 3 — KEK rotation

**Prompt:** A team creates K2 and immediately deletes K1. Last month's backup holds a DEK wrapped under K1. Can it be restored?

**Solution:** Not without a rewrapped DEK or K1 availability. Inventory retained backups, rewrap/re-encrypt per protocol, test historical restores, and only then retire K1.

### Exercise 4 — Rotating peppers vs. backup keys

**Prompt:** When rotating the KMS key protecting backups, an engineer also changes the pepper version in password verifiers. Is that required?

**Solution:** Not automatically. The KEK protects backup DEKs; the pepper participates in the password verification scheme. Their lifecycles are independent and may change on separate schedules with their own migrations and tests.

### Exercise 5 — One byte modified in a backup

**Prompt:** A file partially decrypts before the parser reports a tag error. Can the plaintext already parsed before the error be used for restore?

**Solution:** No. Under AEAD, tag verification must succeed before consuming any plaintext. Unauthenticated output must be discarded; recover from another valid backup.

### Exercise 6 — Checksum altered alongside the file

**Prompt:** An object has a SHA-256 checksum; an attacker alters the file and recomputes the checksum. Why wasn't it caught?

**Solution:** Without a secret key or trust anchor, attackers can recompute plain checksums. Use AEAD tags/MACs/signatures and protect manifests/catalogs separately from object write access.

### Exercise 7 — Restoring a backup taken prior to a reset

**Prompt:** A backup holds P1/epoch 4; the user later reset to P2/epoch 5. After restoring the old backup, logging in with P1 succeeds. What went wrong?

**Solution:** Restoring **stale security state**. Reconcile credential epochs/revocations from a more authoritative source or mandate resets/recovery when state cannot be proven; never promote restores blindly.

### Exercise 8 — Encrypting only full backups

**Prompt:** Full backups use AES-GCM, while WAL archives and failed exports sit in a plaintext bucket. Does this satisfy backup encryption?

**Solution:** No. WALs and exports can contain credential updates and verifiers. Inventory full/incremental/WAL/snapshots/staging/replicas/DLQs and apply uniform protection.

### Exercise 9 — KMS outage

**Prompt:** KMS suffers a transient outage, so a script falls back to writing plaintext dumps to keep backups on schedule. Is this reasonable?

**Solution:** No. Never fall back to plaintext. Report backup failures/delays, invoke approved DR/key recovery, protect source data, and alert; never sacrifice confidentiality to hit a schedule.

### Exercise 10 — KMS decrypt from laptops

**Prompt:** Developers have permission to read buckets and decrypt any production backup on their laptops to debug logins. What is the risk?

**Solution:** Overly broad access and a direct exfiltration path. Restrict restore roles through approvals, scoping, TTLs, and isolated environments; developers should use synthetic data or policy-minimized datasets.

### Exercise 11 — Immutable copy holding infected data

**Prompt:** Ransomware modified DB contents before backup ran, and the backup was then locked immutable. Is it safe to restore?

**Solution:** Immutability prevents tampering/deletion after write, not prior compromise. Maintain multiple restore points, anomaly/malware checks, integrity verification, and incident timelines.

### Exercise 12 — Rewrapping after compromise

**Prompt:** K1 may have been used by an attacker to decrypt a backup. The team merely rewraps DEKs under K2 and declares old data safe. Correct?

**Solution:** No. The attacker may already hold plaintext/DEKs. Rewrapping changes current DEK wrapping without revoking stolen knowledge. Assess exposure scope, generate clean backups/re-encrypt, and execute credential response.

### Exercise 13 — Missing WAL segment

**Prompt:** The full backup succeeded, yet one WAL segment in the PITR chain is missing. Can you report recovery up to the latest timestamp?

**Solution:** No. PITR only reaches the end of an intact WAL chain. Report the actual recovery point, RPO impact, and clearly communicate subsequent potential data loss.

### Exercise 14 — Restore test sending real emails

**Prompt:** Staging restores reset tokens/outboxes while connected to the production email provider; on startup, thousands of emails go out. How to prevent this?

**Solution:** Isolate networks and disable side effects; use fake mail sinks and block live SMS/webhooks. Reconcile/disable tokens and outboxes per runbook before starting the app.

### Exercise 15 — Legacy KDFs inside backups

**Prompt:** Production DB uses Argon2id, while a 2-year-old backup holds raw SHA-1 hashes. Must it still be managed if SHA-1 login is disabled?

**Solution:** Yes. Old backups still hold verifiers vulnerable to offline cracking. Maintain encryption/access/retention controls and assess password reuse and credential exposure; disabling the legacy reader does not delete historical backups.

### Exercise 16 — Key destruction

**Prompt:** A backup expired in the catalog, yet object versioning/archives still hold copies when the team destroys the KEK. Is this safe?

**Solution:** Not necessarily. Verify every remaining version/replica/archive/legal hold and restore need; key destruction is irreversible. Deleting a catalog entry does not prove all copies are gone.

### Exercise 17 — Fast file restore, slow key approval

**Prompt:** File restore takes 10 minutes, yet obtaining KMS recovery role approval takes 8 hours. Was RTO achieved?

**Solution:** No, if RTO measures from incident to operational service. Key access/approval, decryption, DB restore, WAL replay, validation, and promotion all count toward recovery timelines.

## 22. Backup encryption implementation checklist

- [ ] Inventoried full/incremental backups, WAL/redo/binlogs, snapshots, replicas, CDC, exports, staging, DLQs, and backup catalogs.
- [ ] Classified credential DBs, password history, MFA/recovery, and session security state as sensitive.
- [ ] Verified password verifiers still use appropriate KDFs (Argon2id/bcrypt/scrypt/PBKDF2 per policy), unique salts, and benchmarked costs.
- [ ] Enabled backup encryption for both storage at rest and pipeline/in-transit paths per threat model.
- [ ] Used approved AEAD/managed backup encryption; tags/manifests are verified before using plaintext.
- [ ] Managed DEKs/KEKs via KMS/HSM; never hard-coded or stored key material alongside ciphertext.
- [ ] Bound AAD/manifests to backup ID, scope/tenant, schema version, and sequence to prevent file/tenant swaps.
- [ ] Enforced algorithm-compliant nonce/IV lifecycles; zero GCM nonce reuse under the same key.
- [ ] Separated backup writer and restore operator permissions; storage admins lack default KMS decrypt access.
- [ ] Configured KMS workload identities, least privilege, TTLs, auditing, and alerts on unusual decrypts.
- [ ] Preserved historical restore capability across key rotation/rewrap; old KEKs never destroyed prior to testing and retention expiry.
- [ ] Documented KMS/HSM outage, key disable/compromise, and dual-control recovery procedures.
- [ ] Maintained immutable/WORM and offline/cross-account copies isolated from production.
- [ ] Synchronized retention policies across full/incremental/WAL/history/staging/replicas and keys.
- [ ] Executed restores in isolated environments; verified AEAD/integrity, schema, WAL, application, and credential state.
- [ ] Reconciled credential epochs, password resets, session revocations, and token state during DR; prevented old-password resurrection.
- [ ] Disabled live email/SMS/webhooks in restore tests and cleaned up temporary data post-test.
- [ ] Measured end-to-end RPO/RTO, including KMS approvals, decryption, replay, and promotion.
- [ ] Excluded plaintext passwords, encoded verifiers, DEKs, KEKs, peppers, tokens, and raw DB dumps from audits/logs/metrics.
- [ ] Differentiated ciphertext-only, plaintext, DEK/KEK compromise, and credential exposure in incident response plans.
- [ ] Conducted periodic restore drills covering old backups across key rotations and offline/immutable sources.

**Completion criteria:** You can design a **backup encryption** workflow that protects password verifier data from creation through retention expiry: inventorying all copies and logs, encrypting via authenticated/envelope encryption, managing DEKs/KEKs independently, preserving historical restores across rotations, enforcing integrity/immutability, restoring inside isolated environments, and reconciling credential state so **revoked passwords or sessions are never resurrected**. You also distinguish backup encryption from password KDFs: both are required, addressing distinct threats.

### References

- [OWASP Cryptographic Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cryptographic_Storage_Cheat_Sheet.html): selecting encryption algorithms, key management, and data-at-rest protection.
- [OWASP Key Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Key_Management_Cheat_Sheet.html): key lifecycle, rotation, backup/recovery, and access control.
- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html): password KDFs, salts, peppers, work factors, and migrations.
- [NIST SP 800-57 Part 1](https://csrc.nist.gov/pubs/sp/800/57/pt1/r5/final): key management recommendations and cryptographic key lifecycles.
- [NIST SP 800-38D](https://csrc.nist.gov/pubs/sp/800/38/d/final): Galois/Counter Mode (GCM), nonces, and authenticated encryption.
- [NIST SP 800-34 Rev. 1](https://csrc.nist.gov/pubs/sp/800/34/r1/upd1/final): contingency planning, backups, recovery, and testing.
- [PostgreSQL — Continuous Archiving and Point-in-Time Recovery](https://www.postgresql.org/docs/current/continuous-archiving.html): base backups, WAL archiving, and PITR.
- [AWS KMS — Envelope encryption](https://docs.aws.amazon.com/kms/latest/developerguide/kms-cryptography.html): data key and key encryption models.
- [Google Cloud — Customer-managed encryption keys](https://cloud.google.com/kms/docs/cmek): customer-controlled keys for stored data.
- [Azure Storage encryption](https://learn.microsoft.com/azure/storage/common/storage-service-encryption): storage encryption and key management.
