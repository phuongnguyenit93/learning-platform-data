# Do Not Put Passwords in Plaintext Backups

**Do not put passwords in plaintext backups** is the principle requiring every backup to be inspected so it does not contain passwords, tokens, private keys, or authentication secrets in directly readable form. An unencrypted backup can aggregate data from many systems into a single file or snapshot set; if that file is downloaded, misdelivered, stored on public object storage, or stolen by ransomware, an attacker can obtain credentials sufficient to log into databases, clouds, servers, applications, and key management systems.

This principle does not mean an organization must omit all secret data from recovery plans. Some systems must restore secrets or keys to resume operations. In such cases, secrets must be classified, encrypted with an independently protected key, restricted to authorized personnel, and restored via an audited workflow. **Plaintext backups must never contain directly usable password or secret values.**

This lesson falls under **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS**, chapter **Password and Cryptographic Key**. The content connects password protection with the cryptographic key lifecycle—creation, provisioning, storage, usage, backup, recovery, rotation, revocation, and destruction—while considering symmetric and asymmetric cryptography, KMS/HSM, envelope encryption, access control, and auditing.

## 1. Why are passwords in plaintext backups dangerous?

Passwords are usually directly usable authentication credentials. Unlike ordinary business data, an exposed password allows an attacker to bypass authentication and gain ongoing access to other resources.

A single backup file can concentrate:

- Database account and administrator account passwords.
- API tokens, access tokens, refresh tokens, and client secrets.
- Keystore, private key container, or device passwords.
- SSH private keys, TLS private keys, and service account credentials.
- Secrets in configuration files, environment variables, CI/CD pipelines, and infrastructure state.
- Password verifiers, salts, pepper references, and user identity data.
- Secrets used to connect to a KMS, HSM, secret manager, or backup system.

If these values are stored in plaintext, an incident at the backup storage location becomes a system-wide compromise. Attackers do not need to breach every server individually; obtaining one backup containing shared or high-privilege credentials suffices.

Potential consequences include:

- Unauthorized logins into databases or administrative consoles.
- Accessing multi-tenant data via a single service credential.
- Using API tokens to call cloud services or provision new resources.
- Decrypting other backups if the same password or key was reused.
- Logging into servers over SSH or accessing devices using private keys.
- Hijacking pipelines to release software or harvest additional secrets.
- Retaining access even after the source system rotates passwords if older backup copies remain valid.

## 2. What is a plaintext backup?

A **plaintext backup** is a backup whose sensitive contents can be read directly without decrypting via an independent key or protective secret. Dumps, archives, snapshots, exports, or logs can be plaintext backups if they contain unencrypted data.

Do not classify solely by file extension. Files ending in `.zip`, `.tar`, `.sql`, `.json`, `.yaml`, `.csv`, or `.bak` can still contain plaintext data. Base64, gzip, and other compression/encoding formats are not encryption.

| Backup form | Examples | Risks to consider |
|---|---|---|
| Database dump | SQL dump or config table export | May contain password verifiers, tokens, and sensitive data. |
| File archive | TAR/ZIP of application directories | May bundle `.env` files, configs, keystores, and private keys. |
| VM/container snapshot | Filesystem or image snapshot | May retain secrets in files, swap, caches, and logs. |
| Object storage version | Older object versions or manifests | Deleting the current object does not delete all versions. |
| Log/archive | Application logs, audit exports, support bundles | May contain `Authorization` headers, URLs with tokens, or command arguments. |
| CI/CD artifact | Build artifacts, caches, pipeline bundles | May inadvertently bundle credentials or environment configs. |
| Offline media | Tape, disk, or transfer media | Can be misplaced and falls outside rapid revocation capabilities. |

Disk or storage-volume encryption alone does not automatically prove an exported file is protected per policy. When a backup is created as a dump file and transferred to another storage tier, verify the encryption layer applied to the backup itself.

## 3. Distinguishing passwords, password verifiers, and cryptographic keys

These three data types carry different storage requirements:

| Type | Should original value be recoverable? | Appropriate handling |
|---|---|---|
| User password | Should not be recoverable from the authentication system | Store a password verifier via salted password hashing; never store plaintext passwords. |
| Service password / API secret | Applications may need to retrieve it to authenticate to other systems | Store in a secret manager or vault; if backup is needed, encrypt via an independent mechanism. |
| Password protecting a file/key entry | May be needed when restoring a keystore or using an entry | Manage in a secret manager/recovery vault separate from the protected backup. |
| Private key / secret key | Cryptographic material, not a login password | Keep in KMS/HSM or encrypted containers; back up per key management policy. |
| Password verifier | Used to validate user passwords, not the original password | Protect as sensitive data because it is vulnerable to offline password-guessing attacks. |

Password verifiers are typically created using a slow, uniquely salted password hashing algorithm such as Argon2id, scrypt, bcrypt, or PBKDF2 per policy. Never encrypt user passwords in a reversibly decryptable way merely for backup convenience.

Password verifiers remain sensitive data. An attacker can take a dump and attempt offline password guessing. If the system uses a pepper, keep the pepper separately in a secret manager/KMS/HSM; never put the pepper inside the same database dump or backup containing verifiers.

## 4. Never store user passwords in readable form

In an authentication system, the application only needs to verify whether the entered password matches. It does not need to recover the original password.

Correct flow:

1. User submits password over a protected transport channel.
2. Application runs password hashing with configured salt and parameters.
3. Application compares the verifier appropriately.
4. System stores the verifier, salt/metadata, and algorithm version.
5. During database backups, verifiers remain protected as sensitive data.

~~~mermaid
flowchart TD
    A["User enters password"] --> B["Password hashing + unique salt"]
    B --> C["Password verifier"]
    C --> D["Store verifier in database"]
    D --> E["Encrypted database backup"]
    F["Password pepper"] --> G["Secret manager / KMS"]
    G --> B
~~~

Example record structure:

~~~sql
CREATE TABLE account_credential (
    account_id       BIGINT PRIMARY KEY,
    password_hash    VARCHAR(512) NOT NULL,
    hash_algorithm   VARCHAR(40) NOT NULL,
    hash_parameters  VARCHAR(512) NOT NULL,
    password_updated_at TIMESTAMP NOT NULL
);
~~~

This example illustrates metadata to manage; real hash formats typically embed the salt and parameters inside the verifier string. Never keep a `password_plaintext` column for debugging or recovery convenience.

When a user forgets their password, use a reset workflow with identity verification, single-use tokens, and short lifetimes. Never resend old passwords from backups because the system should not be capable of reading them back.

## 5. Sources that accidentally put passwords into backups

Secrets can enter backups from many locations beyond the primary database:

- `.env` files or properties files placed alongside the application.
- YAML/JSON manifests containing inline passwords.
- Deployment or backup scripts with hardcoded credentials.
- Shell history, process arguments, or job log files.
- `.pgpass` files, credential helpers, or database client configs.
- Java keystores, PKCS#12/PFX files, and private key files.
- SSH directories, cloud CLI profiles, or credential caches.
- Terraform state, Kubernetes Secret exports, and pipeline variables.
- Crash dumps, heap dumps, swap files, temporary directories, and support bundles.
- Backups of home directories or developer workspace directories.

Before enabling backups for a directory or server, identify files and processes that could hold secrets. A directory named `config` or `backup` is not automatically safe; verify its contents and access permissions per policy.

## 6. Never place passwords next to the backup

A common mistake is encrypting a backup file with a password and then storing that password inside the same archive, in a directory with identical read permissions, or in the same handoff ticket.

Example of an insecure design:

~~~text
backup-2026-11-28.tar.enc
backup-password.txt
~~~

If both files share access permissions or are uploaded to the same location, an attacker gets both the ciphertext and the password. The encryption layer then provides no meaningful barrier.

Passwords protecting backups must be distributed through an independent channel, granted only to personnel or workloads tasked with restoration. Better yet, use a KMS/HSM or secret manager to manage key-encryption keys and decryption policies. Never put passwords into filenames, public metadata, logs, or operational docs stored next to backups.

## 7. Encrypt backups before they leave the data zone

Backups must be encrypted before moving to external storage, media, or another administrative account. Implementation depends on the system, but must define:

- What data is encrypted and when.
- Which algorithm/mode and parameters are used.
- Who owns the backup encryption key.
- Where the key is stored and who holds unwrap permissions.
- How integrity and provenance of the backup are verified.
- How recovery works if the primary KMS/HSM or data region experiences an outage.

For large backups, **envelope encryption** is commonly used: generate a DEK to encrypt the backup, then use a KEK inside a KMS/HSM to wrap the DEK. The backup holds ciphertext, the wrapped DEK, and required metadata; the KEK remains inside an independent protective boundary.

~~~mermaid
flowchart TD
    A["Source data"] --> B["Generate DEK for backup"]
    B --> C["Encrypt backup with DEK"]
    B --> D["Ask KMS/HSM to wrap DEK"]
    D --> E["KEK in KMS/HSM"]
    C --> F["Backup ciphertext"]
    D --> G["Wrapped DEK + key ID/version"]
    F --> H["Backup storage"]
    G --> H
    E --> I["Kept outside backup storage"]
~~~

The wrapped DEK can be stored alongside ciphertext because it is wrapped by the KEK. The critical condition is that the KEK and unwrap permissions do not reside in the same access domain as the backup. If an attacker can read the backup and invoke the KMS through an overly broad identity, wrapping the DEK is not enough to protect the data.

## 8. Choose independent backup protection keys

Never use a database password, administrative account password, or operational private key as the backup encryption key.

A sound design distinguishes:

| Key / credential | Purpose | Principle |
|---|---|---|
| Database credential | Authenticate to database | Do not use as backup encryption key. |
| Application secret | Service-to-service authentication | Keep in secret manager, scoped per workload. |
| Backup DEK | Encrypt one backup or backup set | Randomly generated, narrow scope, explicit version. |
| Backup KEK | Wrap backup DEKs | Managed in KMS/HSM or an independent protective domain. |
| Recovery credential | Unlock emergency recovery workflow | Separated permissions, quorum control, and auditing. |
| Password pepper | Harden password verifiers | Stored outside database backups and never placed inside the same backup. |

Backup protection keys need their own owner, purpose, algorithm, version, expiration, policy, and backup/restore workflow. If the KEK is compromised, have a plan to replace it and rewrap DEKs; if a DEK is leaked, assess affected backups and create fresh ones.

## 9. Password-based encryption: when is it appropriate?

Some backup tools support password-based encryption. This can fit offline backups or controlled exchanges when a KMS is unavailable, but must be managed carefully:

- Use a long, random, unique passphrase per backup scope.
- Use an appropriate KDF to derive the encryption key from the passphrase, with a unique salt and strong parameters.
- Use an authenticated encryption mode (AEAD) or standardized integrity mechanism.
- Never invent custom encryption algorithms or manually assemble hashes/ciphers.
- Store the passphrase via an independent channel, never with the backup.
- Test restore capability before placing backups into long-term retention.

Salts are not secret and can be stored with ciphertext. Passphrases must be kept separate. If a tool uses a weak KDF or cipher, merely lengthening the passphrase does not resolve all risks.

Never use an ordinary user password directly as a DEK. If a passphrase must protect a backup, use an approved KDF such as Argon2id or PBKDF2 per compatibility/compliance rules, with parameters recorded in metadata.

## 10. Secret managers and secret backups

A secret manager centralizes credential management, typically supporting policies, auditing, versioning, and secret delivery to workloads. Backing up a secret manager requires its own protection model because it may hold many high-privilege credentials.

Principles:

- Back up the vault using vendor-supported native mechanisms.
- Encrypt the backup with a key belonging to a separate administrative domain.
- Separate permissions for exporting secrets, administering the vault, and restoring the vault.
- Audit who created, downloaded, read, or restored backups.
- Restrict workload permissions; never grant read access to the entire vault.
- Preserve versions and metadata to restore exact secrets.
- Maintain a recovery plan when the secret manager itself is unavailable.

If credentials can be regenerated after restore, prefer reissuing or rotating secrets rather than keeping many long-lived password copies. Secret backups should exist only when recovery requirements and the threat model justify them.

## 11. Configuration files and environment variables

Configuration files are frequent sources of password leaks because they are placed into repositories, container images, deployment bundles, or application directory backups.

Instead of storing values directly:

~~~yaml
database:
  host: db.internal
  username: orders-service
  passwordRef: secret://production/orders/database-password
~~~

The application fetches the password at runtime using an authorized identity. Configuration backups need only retain secret references, service names, versions, or non-sensitive metadata.

Environment variables can appear in process inspection, diagnostic dumps, or crash reports depending on the platform. If using environment injection, restrict process read permissions and avoid dumping environments to logs. For sensitive credentials, prefer secret files/agents/sockets or secret manager APIs per platform.

Never put real `.env` files into repositories, container images, or general backups. If backing up configuration templates, keep only placeholders and secret references.

## 12. Database backups and password verifiers

Database dumps may contain user tables, password verifiers, reset tokens, API keys, session tokens, and identity attributes. Even without plaintext passwords, dumps remain high-value targets for attackers.

For user accounts:

- Store only password verifiers produced by appropriate password hashing.
- Use a unique salt per verifier.
- Keep peppers in a secret manager/KMS separate from the database.
- Do not retain password reset tokens longer than required.
- Purge or invalidate expired tokens/sessions per policy.
- Protect database backups with encryption and access control.

For service accounts:

- Prefer short-lived credentials or workload identities if supported by the platform.
- Never store service passwords in plaintext configuration tables.
- If the application requires the raw secret, keep it in a vault and back it up only through approved workflows.
- Plan to rotate after a restore or exposure incident.

Password verifiers can be attacked offline if a dump is leaked. Treat them as sensitive authentication data, apply sufficiently strong password hashing, and monitor for credential stuffing or anomalous resets after an incident.

## 13. Keystores, certificates, and private keys in backups

PKCS#12/PFX files, JKS files, or private key files are secret-bearing assets. A keystore backup may be required for disaster recovery, yet the password protecting the keystore must never be placed next to the backup file.

Requirements:

- Classify keystores by entry type and sensitivity.
- Restrict who can export, read, or restore private keys.
- Encrypt backup files with a mechanism independent of the keystore password.
- Record key IDs, aliases, certificate fingerprints, and versions in an appropriate inventory.
- Never store passwords/PINs in manifests or logs.
- Test restoration on compatible providers/backends.
- For HSM non-exportable keys, use the HSM's official backup/cloning workflow.

Public certificates are not private keys, yet certificate chains and metadata can still disclose infrastructure topology. Private keys and secret keys must be protected under key management policies.

## 14. Backups of cloud credentials and tokens

Cloud CLI profiles, access keys, service account JSON files, refresh tokens, and API tokens can grant broad access. If bundled inside home directory or workstation backups, they can become entry points into cloud accounts.

Preferences:

- Workload identities or short-lived credentials instead of long-lived access keys.
- Secret managers or vaults instead of static credential files.
- Scope permissions strictly to required resources and operations.
- Separate development, staging, and production environments.
- Do not back up token caches or credential files if safe re-authentication is possible.
- If recovery credentials must be stored, encrypt them separately with quorum controls.
- After an incident, revoke tokens and issue new credentials.

Never assume an expired token has invalidated all copies. Refresh tokens, client secrets, or long-lived access keys may remain valid and must be revoked at the issuing system.

## 15. Access permissions on backup storage

Encryption is one protective layer; storage access permissions must still be controlled.

| Control | Purpose |
|---|---|
| Least privilege | Only backup services may write; only approved restore operators may read/restore. |
| Account/project separation | Reduces the chance that one production credential reads or deletes all backups. |
| MFA and strong authentication | Protects storage and KMS administrative accounts. |
| Dual control / quorum | Requires multiple people for sensitive restore or export actions. |
| Immutable retention / Object Lock | Prevents modifying or deleting backups during the protection period. |
| Offline / air-gapped copies | Reduces ransomware ability to reach production and backups simultaneously. |
| Network restrictions | Allow backups/restores only from approved networks or workloads. |
| Auditing and alerting | Detects anomalous downloads, policy changes, or bulk deletions. |

Accounts permitted to read backups should not automatically hold permission to read KEKs in the KMS. Accounts administering the KMS should not automatically hold permission to download all backups. Separating these two permission domains reduces the chance a single identity obtains both ciphertext and decryption keys.

## 16. What backup metadata should be stored?

Metadata enables restoring the exact backup and key version without putting passwords into manifests.

Example:

~~~yaml
backupId: orders-prod-2026-11-28T020000Z
dataSet: orders-production
formatVersion: 3
encryption:
  algorithm: AES-256-GCM
  keyId: backup-kek-prod-v4
  keyVersion: 4
  wrappedDekLocation: embedded
createdAt: 2026-11-28T02:00:00Z
integrity:
  manifestSignature: detached
  checksumAlgorithm: SHA-256
~~~

This is illustrative metadata; field names and algorithms must match the actual system. Never put passphrases, plaintext DEKs, KEK bytes, tokens, or private keys into manifests.

Metadata must be authenticated so an attacker cannot swap key IDs, versions, or data locations to redirect a restore. Manifests can be signed with an independently managed signing key or protected by the backup platform's integrity mechanism.

## 17. Pre-backup checks

A pre-backup workflow can execute:

1. Identify data and systems in scope.
2. Classify passwords, verifiers, tokens, certificates, private keys, and other secrets.
3. Determine which secrets can be omitted from backups because they can be regenerated or reissued.
4. Scan files/configs/logs/artifacts per policy to catch potential plaintext secrets.
5. Verify backup encryption is enabled and the key reference is valid.
6. Verify storage destination, permissions, retention, and immutability policies.
7. Record metadata and audit logs without secret values.
8. Run integrity checks after creation.

Secret scanning is only a supporting control; regexes or scanners can miss unusual formats and produce false positives. Combine it with asset classification, configuration controls, and backup workflow reviews.

## 18. Post-backup verification

After creating a backup, do not merely check that the file exists or has non-zero size. Verify:

- The backup was encrypted with the expected algorithm and key reference.
- No plaintext passwords/tokens/private keys exist in the archive, manifest, logs, or temporary files.
- The wrapped DEK and metadata are readable, yet cannot be unwrapped without KMS/HSM permissions.
- Manifest checksums/signatures are valid.
- The backup reached the target storage with proper retention/immutability.
- Temporary copies, staging copies, and upload caches are cleaned up per policy.
- Audits recorded the job, workload identity, key ID, and outcome.

Verification must never print secret values to terminals or logs. If a scanner detects a secret, report only the finding type, location, and masked fingerprint—never display the full value.

## 19. Secure restoration

Restoration is when data must be opened and secrets may be materialized in memory or on filesystems. The workflow must restrict personnel, machines, and execution window.

~~~mermaid
flowchart TD
    A["Restore request"] --> B["Verify approval and scope"]
    B --> C["Fetch backup ciphertext"]
    C --> D["Verify manifest/integrity"]
    D --> E["KMS/HSM checks unwrap permission"]
    E --> F["Decrypt in isolated environment"]
    F --> G["Inspect data and secrets"]
    G --> H["Reissue/rotate credentials if needed"]
    H --> I["Bring system into operation"]
    I --> J["Audit and close restore session"]
~~~

The restore workflow should:

1. Verify request, owner, approvers, and target environment.
2. Fetch the exact backup ID, version, and signed manifest.
3. Verify checksums/signatures before decrypting.
4. Obtain DEK unwrap permission via a narrowly scoped temporary identity.
5. Decrypt in an isolated environment with restricted access and logging.
6. Inspect data, key versions, and certificate chains.
7. Rotate/reissue credentials if the backup may hold stale or exposed secrets.
8. Clean up temporary plaintext per procedure and verify cleanup.
9. Record audit logs, revoke temporary permissions, and close sessions.

Never restore a production backup directly into a development environment without sanitizing data and credentials. Production copies can carry live tokens, password verifiers, personal data, and valid secrets.

## 20. Ensuring decryption keys remain recoverable

Backup encryption is futile if the KEK or recovery path is lost. Before enabling it, plan how to preserve unwrap capability across the entire retention window:

- Retain required key IDs/versions and policies.
- Maintain KMS/HSM backups/replication per vendor guidance.
- Separate failure domains and administrative accounts.
- Use quorums or M-of-N recovery for critical keys if required by policy.
- Keep recovery procedures in a controlled documentation store, never inside the backup itself.
- Test restores when the primary KMS is unavailable.
- Never delete older KEK versions while backups still depend on them.

When rotating a KEK, stored DEKs can be rewrapped or old key versions retained in decrypt/unwrap-only status. Delete old versions only after all dependent backups expire or have been re-encrypted/rewrapped and verified.

## 21. Backup passwords and handoff procedures

If forced to use a passphrase instead of a KMS:

- Generate a long, random, non-reused passphrase.
- Store the passphrase in a dedicated password manager/vault with restricted access.
- Deliver the passphrase via a channel separate from the backup delivery channel.
- Require recipient identity verification before issuance.
- Set an expiration and revoke after restoration completes if retention is unnecessary.
- Audit who created, issued, and used the passphrase.
- Never place the passphrase in tickets, chat logs, or restore guides stored alongside backups.

If passphrase escrow is needed for DR, use a recovery vault with access control, MFA, dual control, and periodic audits. Never distribute one shared password to multiple teams or keep uncontrolled printed copies.

## 22. Ransomware and immutable backups

Ransomware frequently attempts to delete or encrypt backups to block recovery. If production credentials hold write/delete access to backup storage, an attacker compromising a server can destroy backups too.

To reduce risk:

- Use a separate account/project for backup storage.
- Separate backup write permissions from delete and retention-modification permissions.
- Enable immutable retention or object lock for specified durations.
- Keep offline/air-gapped copies per recovery requirements.
- Never share administrative credentials between production and backups.
- Monitor policy modifications, bulk deletions, and anomalous downloads.
- Run periodic restore drills to detect corrupted or encrypted backups.

Immutable storage does not replace encryption. If a backup is immutable yet plaintext, an attacker can still read the data if they gain download access.

## 23. Handling discovery of passwords in plaintext backups

If usable passwords or secrets are found in an unprotected backup:

1. Isolate access to the backup and associated storage.
2. Identify which backups, versions, replicas, and consumers accessed it.
3. Classify the secrets: user passwords, service credentials, tokens, private keys, keystore passwords, or recovery secrets.
4. Revoke or rotate active credentials; invalidate sessions/tokens if needed.
5. Assess password verifiers at risk of offline cracking and apply resets/rehashes appropriately.
6. If private keys were exposed, revoke related certificates, generate new keys, and remediate old keys per incident response.
7. Inspect logs, download histories, access policies, and indicators of unauthorized use.
8. Dispose of all plaintext copies per retention/legal hold and destruction procedures.
9. Create fresh encrypted backups and verify them before resuming cycles.
10. Document scope, root cause, actions taken, and audit evidence.

Merely deleting the backup file from its current location is insufficient if object versions, replicas, snapshots, offline media, or downloaded copies still exist. Identify all replication paths and retention obligations before closing the incident.

## 24. Controls in backup scripts and tools

Backup scripts often run with elevated privileges and can leak secrets via command lines, shell history, process listings, or logs.

Avoid:

- Hardcoding passwords or tokens in scripts.
- Passing secrets directly via command-line arguments.
- Printing the entire environment or config on error/debug.
- Enabling shell tracing on variables holding secrets.
- Writing secrets into temporary files without restricted permissions.
- Bundling credential files into archives via overly broad globs.

Prefer:

- Workload identities or short-lived credentials.
- Secret manager APIs/agents with least privilege.
- Prompts or tightly permissioned secret files if required by the platform.
- Disabling tracing or applying redaction around secret-handling steps.
- Isolated temporary directories, cleanup, and post-job verification.
- Separating operational logs from backup payloads and keeping secret contents out of logs.

With PostgreSQL, for example, a `.pgpass` file can avoid putting passwords on command lines; that file remains a credential, must have strict filesystem permissions, and must never accidentally enter home-directory backups. Follow database documentation and deployment-environment practices for credential retrieval.

## 25. Retention and deleting copies containing secrets

Backups can outlive source data. Even after secrets are rotated or revoked, older backups can still hold prior values.

Retention policies must define:

- How long backups are retained by data category.
- Which copies are immutable and when locks expire.
- How legal holds or investigation requirements are handled.
- How backups and associated versions/replicas are deleted.
- How offline media and third-party copies are handled.
- When credentials must be rotated solely because an older backup was accessed.
- When backups must be re-encrypted or rewrapped under new key versions.

Never delete a KEK merely because credentials rotated if valid backups still need it to restore. Conversely, do not keep old secrets indefinitely solely for an obsolete backup. Retention and key lifecycle must be managed together.

## 26. Auditing and evidence

A secure backup process must retain trails sufficient to answer:

- Who or which workload created the backup?
- Which backup ID, dataset, environment, and timestamp?
- Which algorithm, provider, and key ID/version were used?
- Who may read ciphertext and who may unwrap the DEK?
- Were there any anomalous exports, downloads, or restores?
- Has the backup passed integrity checks and restore drills?
- Was temporary plaintext cleaned up?
- Which credentials were rotated after an incident?

Audit logs must be tamper-protected and retained per policy. Never log passwords, tokens, private key bytes, plaintext DEKs, or sensitive contents. Log key IDs, principals, operations, timestamps, outcomes, and request IDs.

## 27. Real-world example: e-commerce application backup

An e-commerce application has a database, API services, TLS certificates, and payment-gateway integrations. Nightly backups must restore data and configs during a data-center outage.

Design:

1. The database stores user password verifiers, never plaintext passwords.
2. Service credentials and API tokens are managed in a secret manager; configuration backups retain only secret references.
3. TLS private keys reside in an HSM or protected keystore; DR follows the backend's official backup workflow.
4. The backup job authenticates via a workload identity with read permission strictly for required data.
5. Backups are encrypted using a dedicated backup-set DEK; the KMS/HSM wraps the DEK using a backup KEK.
6. Ciphertext and wrapped DEKs are stored in a separate backup account with immutable retention.
7. KMS policies permit only approved restore roles to unwrap DEKs.
8. Restores run in an isolated environment, verifying integrity and reissuing/rotating needed credentials before opening traffic.
9. Audits record backup ID, key version, principal, operation, and outcome.

If an employee accidentally downloads a backup file, they receive only ciphertext and password-free metadata. If an attacker compromises the storage account, they still lack unwrap permissions in the separate KMS domain. If the primary KMS fails, DR uses rehearsed replica/recovery quorums.

## 28. Pre-production backup checklist

Before enabling backup schedules, confirm:

- [ ] Passwords, verifiers, tokens, private keys, secret keys, and credentials are classified.
- [ ] No usable passwords or secrets exist in plaintext backups.
- [ ] User passwords are stored as verifiers via appropriate password hashing.
- [ ] Peppers and secret manager credentials are kept outside database backups.
- [ ] Configuration files contain only secret references or placeholders.
- [ ] Logs, shell history, environment dumps, and temporary files do not leak secrets.
- [ ] Keystores/PFX files/private keys are classified and backed up under separate policies.
- [ ] Backups are encrypted before leaving the source data zone.
- [ ] DEKs and KEKs are separated; KEKs reside in a KMS/HSM or independent protective boundary.
- [ ] Passwords protecting backups are never stored alongside backups.
- [ ] Storage accounts, IAM, MFA, dual control, and immutable retention are configured.
- [ ] Metadata includes key ID/version and integrity protection, with no secrets.
- [ ] Restores have been tested alongside the key recovery path.
- [ ] A rotate/revoke plan exists if a backup is exposed.
- [ ] Retention and destruction policies cover all versions, replicas, and media.
- [ ] Audits capture principal, operation, key version, and outcome without exposing secrets.

## 29. Restore checklist

Before and after every restore:

- [ ] Restore request has an owner, reason, scope, and approval.
- [ ] Backup ID, version, manifest, and checksums/signatures are verified.
- [ ] Operator uses a dedicated identity, MFA, and temporary permissions.
- [ ] KMS/HSM unwraps only the exact key version and backup scope.
- [ ] Data is decrypted inside an isolated environment.
- [ ] No passwords, tokens, or key bytes are written to logs.
- [ ] Secrets are inventoried; stale credentials are revoked/rotated.
- [ ] Production data is never placed into dev/test environments unsanitized.
- [ ] Temporary plaintext and sessions are cleaned up.
- [ ] Temporary permissions are revoked and audit records finalized.

Keeping passwords out of plaintext backups protects both data and system entry points. Store user passwords as verifiers, keep service secrets in vaults, encrypt backups with independent keys, and enforce controlled restore permissions. A backup is truly useful only when it both protects secrets during retention and has a tested key recovery path when restoration is needed.
