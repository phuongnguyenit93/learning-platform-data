# Backup credential — Secure credential backup and controlled recovery

## 1. What is credential backup?

**Backup credential** (credential backup) is protecting the ability to recover the information and state needed for users or services to continue authenticating after a device, data store, or primary system is lost, damaged, or disrupted. Data requiring backup may include credential records, public keys, revocation status, authenticator configurations, recovery code verifiers, and secret keys permitted for backup by policy.

For example: an employee loses a phone containing a TOTP app. If the organization has prepared backup methods, the user can verify via a backup passkey or recovery code and then enroll a new TOTP secret. The system retains the old binding record for investigation and marks it as revoked. Recovery does not mean automatically copying the old secret to the new device.

Within the **Credential Storage** chapter of the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module, credential backup connects passwords, MFA, passkeys, certificates, tokens, sessions, identity linking, and account recovery. Learners need to distinguish backupable data from secrets that must never be exported, model backup trust boundaries, protect encryption keys, prevent rollback and replay, and test restore procedures.

**Backup does not mean cloning every private key or secret.** Some credentials are designed not to be exportable from an authenticator; others may sync across a protected ecosystem; and others should be revoked and reissued when lost. Backup decisions must depend on credential type, threat model, recovery requirements, and assurance level.

## 2. Why do we need credential backups?

Backups and recovery prepare for many scenarios:

- A user loses or breaks a phone, computer, or security key.
- An app is uninstalled or a device is replaced.
- A credential store, database, or deployment region suffers an outage.
- Systems are hit by ransomware or accidental data deletion.
- Backup encryption keys are lost or require rotation.
- An authenticator is compromised and must be replaced.
- An organization must restore services during disaster recovery.
- A user loses their primary MFA method yet still needs to regain access.

Lacking proper backups can lock users out long-term or prevent an organization from restoring services. However, backing up secrets too broadly creates another high-value target for attackers. Designs must balance recoverability against the risk of creating stealable copies.

## 3. Classifying credential data to protect

Not all data in a credential registry is a secret:

| Data | Can it be backed up? | How to protect |
| --- | --- | --- |
| Credential ID, principal, tenant, status | Yes | Access control, integrity, versioning, and retention. |
| Passkey/WebAuthn public key | Yes | Protect integrity and binding to the right credential/account. |
| Non-exportable private key | Do not export directly | Keep in authenticator/secure hardware; prepare backup credentials or re-enrollment. |
| TOTP secret | Possible, if policy permits | Strong encryption, restricted readers, separate wrapping key management. |
| Password hash | Yes | Encrypt backups, control access, and protect against offline cracking if backups leak. |
| Recovery code verifier/hash | Yes | Protect integrity/confidentiality; plaintext codes cannot be derived. |
| Plaintext recovery code | Usually not stored server-side | Display once for the user to store safely; issue a new set when needed. |
| Client/public certificate | Yes | Protect chain, status, and mapping to private key. |
| Certificate private key | Only when permitted | HSM/KMS or encrypted backup per PKI policy; many keys should be reissued rather than exported. |
| API key/client secret | Possible, per secret-management policy | Secret manager, envelope encryption, access auditing, and rotation. |
| Session cookie/access token | Should not be backed up to restore logins | Revoke/expire and issue new sessions/tokens via authentication. |
| Refresh token | Generally not backed up as recovery data | Manage token families; revoke or reauthenticate after incidents. |

Backing up public keys and metadata typically enables registry recovery. Backing up private keys or shared secrets creates additional copies capable of authenticating, demanding stricter protection standards.

## 4. Distinguishing backup, synchronization, escrow, and recovery

| Concept | Purpose | Example |
| --- | --- | --- |
| **Backup** | Creates recoverable copies after data loss or corruption. | Snapshot of the credential registry and encrypted backups of allowed secrets. |
| **Synchronization** | Syncs credentials across devices under a platform model. | Passkey sync via a vendor ecosystem. |
| **Escrow** | Deposits or holds keys in a controlled custody mechanism to fulfill defined needs. | Encrypted private key stored in an HSM backup domain per policy. |
| **Recovery** | Process to verify and restore control over an account/credential. | Using a backup passkey to register a new authenticator. |
| **Reissuance** | Issues a new credential and revokes the old credential. | Issuing a new certificate after the old private key is lost. |

These concepts are not interchangeable. Sync is not necessarily an independent backup; a backup does not prove the person requesting a restore is the account owner; escrow does not automatically grant permission to impersonate users. Recovery requires dedicated identity verification and policies.

## 5. Trust boundaries in backup architecture

A system may comprise a credential service, secret store, encryption/KMS, backup worker, isolated backup vault, and restore environment:

~~~mermaid
flowchart LR
    APP["Identity / credential service"]
    DB[("Credential registry")]
    KMS["KMS / HSM<br/>wrapping keys"]
    ENC["Backup worker<br/>encrypt + integrity"]
    VAULT[("Backup vault<br/>immutable/offline copy")]
    OPS["Restore operator<br/>dual control"]
    RESTORE["Restore environment"]
    AUDIT[("Audit / monitoring")]
    APP <--> DB
    APP --> ENC
    DB --> ENC
    KMS <--> ENC
    ENC --> VAULT
    OPS --> RESTORE
    VAULT --> RESTORE
    KMS --> RESTORE
    RESTORE --> AUDIT
    ENC --> AUDIT
~~~

The credential service decides which data is backed up. The backup worker reads data with least privilege, encrypts it, and records integrity metadata. The KMS/HSM manages wrapping keys. The backup vault stores copies isolated from operational systems. Restore operators may only restore under an approved runbook; the restore environment must check revocation status and versions before serving authentication.

Never allow a single admin account to read plaintext secrets, export wrapping keys, delete backups, and self-approve restores. Separation of duties reduces insider and compromised-admin risks.

## 6. Deciding which credentials should be backed up

Classify by exportability, impact of exposure, and replacement path:

| Credential type | Handling when lost |
| --- | --- |
| Synced passkey | Rely on platform sync/recovery mechanisms and policy; manage synced devices/accounts. |
| Device-bound passkey or non-exportable security key | Use backup authenticators or recovery; register a new key if lost. |
| TOTP secret | May be backed up encrypted per policy; if compromise suspected, revoke and create a new secret. |
| Password | Never back up plaintext; password hashes may reside in protected database backups. |
| Recovery codes | User stores the one-time set; server stores verifiers and consumption state. |
| Client certificate | Back up certificate/public metadata; private key handled per PKI policy or reissued. |
| API key/client secret | Secret manager with versioning/rotation; never place in uncontrolled backups. |
| Session/access token | Do not use backups to restore sessions; reauthenticate and issue fresh ones. |

If a credential cannot be backed up safely, design re-enrollment capabilities before users lose it: enrolling multiple independent authenticators, recovery codes, helpdesk procedures, or certificate reissuance.

## 7. Backing up passkeys and WebAuthn credentials

A WebAuthn credential typically stores credential ID, public key, and metadata at the relying party; the private key stays on the authenticator. The server usually only needs to back up the public key, credential status, user handle, RP ID, sign counter/relevant metadata, and principal mapping.

### Synced passkeys

Some platforms support passkey sync across devices via the provider's account/ecosystem. In this model, credentials can be recovered on another device through the platform's protection and authentication mechanisms. Relying party applications should not export private keys themselves or assume they control the sync process.

Evaluate:

- Does the platform account used for sync have sufficiently strong MFA/recovery?
- Does a new device require additional verification?
- Can the user revoke a lost synced device or sync session?
- Is the credential syncable or device-bound?
- Does the application's assurance policy accept that sync model?

### Device-bound passkeys

For non-exportable keys or keys bound to a specific authenticator, the server cannot reconstruct the private key from a public key backup. When the device is lost, use a backup credential or account recovery to register a new passkey. Never attempt to back up by reading private keys out of the authenticator.

### Counters and metadata

Some authenticators provide sign counters or metadata to help detect cloning under protocol semantics. Never arbitrarily roll back metadata during a restore. With synced passkeys, counters may carry different semantics; relying parties should follow WebAuthn guidance and never treat a single counter value as absolute proof of compromise.

## 8. Backing up TOTP and authenticator secrets

A TOTP secret is a shared secret between authenticator and verifier. Anyone holding the secret can generate valid codes, so backing up secrets creates additional copies capable of authentication.

If policy permits backups:

- Encrypt secrets before writing to the backup vault.
- Use envelope encryption with dedicated Data Encryption Keys (DEKs) per object or appropriate group.
- Wrap DEKs with keys managed in a KMS/HSM.
- Restrict which people and services can decrypt.
- Audit export, decrypt, and restore operations.
- Never include secrets in logs, analytics, tickets, or notifications.
- Never redisplay provisioning QR codes simply because a database was restored.

If a device is lost or a secret is suspected copied, revoke the TOTP binding and enroll a new secret. Restoring an old secret is only appropriate when there is evidence the backup copy remained protected and policy allows it; evaluate replay state and binding status.

## 9. Backing up passwords and password hashes

Never back up or transmit plaintext passwords as part of account recovery.

Password databases typically store password hashes with salts and algorithm parameters. Database backups remain sensitive because attackers can perform offline guessing if they steal a copy:

- Encrypt backups with a dedicated key and manage keys separately.
- Preserve Argon2id, scrypt, or bcrypt configurations and necessary metadata.
- Never use MD5/SHA-1/SHA-256 directly as password hashes.
- Protect the pepper if the system uses one; never store the pepper alongside database backups.
- Control backup read permissions and cap retention duration.
- Monitor anomalous access and maintain procedures to rotate/upgrade hash parameters.

After a restore, if an older backup might hold password hashes predating a compromise incident, consider forcing password resets, bumping the security epoch, and revoking sessions/tokens issued after the untrusted point in time.

## 10. Recovery codes and user-side backups

Recovery codes are typically generated once when users configure MFA or manage accounts. Each code has sufficiently high entropy, is single-use, and the server stores verifiers/hashes alongside consumed status.

The system should:

- Display plaintext codes once after generation.
- Guide users to store them offline or in a protected password manager.
- Never send recovery codes via email or SMS.
- Never log codes or ask users to read codes to helpdesk staff.
- When generating a new set, consume/revoke the old set per policy.
- When a code is used, update status atomically to block concurrent race requests.

Backing up recovery codes is the user-side responsibility of protecting their copy. The server cannot recover plaintext codes from verifiers/hashes; if a user loses all codes, run a fresh recovery flow and issue a new set after verification.

## 11. Backing up certificates and private keys

Certificates can be backed up as public certificates, chains, metadata, and PKI status. Private keys are separate assets requiring strict policies:

- If a private key was created non-exportable inside an HSM/TPM/secure hardware, it usually cannot and should not be exported to regular backup files.
- HSMs may support key backup/replication via vendor-specific wrapping and quorum mechanisms.
- For certificates that do not require retaining the old private key, reissue the certificate and revoke the old one.
- If a key is compromised, never restore that key for continued use.
- Backups must retain certificate mappings, subject/SAN, issuer, serial, validity, and revocation state.
- CA/PKI signing keys require dedicated backup, custody, quorum, and disaster recovery procedures.

Never confuse certificate backups with private key backups. Public certificates alone cannot sign or decrypt; private key backups expand identity spoofing or data decryption capabilities.

## 12. Backing up API keys, client secrets, and workload credentials

API keys and client secrets are usually bearer secrets. Manage them in a secret manager with versioning, access policies, and rotation:

- Separate keys by workload, tenant, environment, and scope.
- Store secrets encrypted; only authorized workloads can retrieve them.
- Record metadata such as owner, purpose, created/expiry timestamps, version, and status.
- Old versions may be restored operationally if the key was not compromised and policy permits.
- Never restore a revoked or suspected-compromised secret.
- Post-restore, verify which consumers still use old versions.
- Maintain rapid rotation and revocation plans upon secret exposure.

Never put API keys into configuration files, source code, container images, or unencrypted backups. If a secret leaked, old backups are not the recovery path; create a new key and update consumers.

## 13. Encrypting backups: envelope encryption

Backups containing secrets must be encrypted before leaving trusted data boundaries. A common model is **envelope encryption**:

1. Generate a random DEK for an object or backup set.
2. Use an AEAD algorithm like AES-GCM or ChaCha20-Poly1305 to encrypt the payload.
3. Use a KMS/HSM wrapping key (KEK) to wrap the DEK.
4. Store the ciphertext, wrapped DEK, algorithm, nonce, tag, and version metadata.
5. Upon restore, an authorized service asks the KMS to unwrap the DEK and verifies AEAD before using the data.

~~~mermaid
flowchart TD
    P["Credential payload"]
    D["Random DEK"]
    E["AEAD encrypt"]
    C["Ciphertext + nonce + tag"]
    K["KMS/HSM KEK"]
    W["Wrapped DEK"]
    V["Backup vault"]
    P --> E
    D --> E
    E --> C
    K -->|"Wrap"| W
    C --> V
    W --> V
~~~

Important metadata such as backup ID, object type, schema version, tenant reference, and purpose should be authenticated via associated data or an appropriate integrity mechanism. Without metadata protection, attackers can swap ciphertexts across tenants or credential types.

Never invent encryption algorithms or reuse a nonce under the same AEAD key when the algorithm requires uniqueness. Use maintained libraries and key management services.

## 14. Encryption key management and separation of duties

Secure backups depend on protecting encryption keys:

- Wrapping keys reside inside a KMS/HSM or isolated key management system.
- Encrypt, decrypt, rotate, and destroy permissions are separated.
- Backup operators do not implicitly hold permission to decrypt contents.
- Restores require independent approval or dual control for high-risk secrets.
- Key rotation includes versioning and plans to decrypt older backups.
- Key copies/escrow follow tested disaster recovery procedures.
- Audit all key usage and alert on anomalous access.
- Never store plaintext KEKs beside ciphertexts or inside the same backup vault.

If the KEK is lost, ciphertexts may become unrecoverable. If the KEK is exposed, attackers can decrypt many backups. Therefore, key recovery and custody must be designed alongside the backup strategy, not bolted on afterward.

## 15. Integrity, authenticity, and rollback protection

Confidentiality encryption does not guarantee a backup is the latest version or came from a trusted source. Backups require integrity/authenticity and rollback detection:

- AEAD tags or manifest signatures protect contents and metadata.
- Manifests record backup ID, source, timestamp, schema version, object counts, and hashes/checksums.
- Versions or monotonic epochs detect unauthorized restoration of stale snapshots.
- Manifest signatures use dedicated, protected signing keys.
- Restore validates the manifest and provenance before importing data.
- Restore audits record snapshot, version, approver, and outcome.

### Rollback attacks

An attacker may replace the current registry with an older snapshot in which revoked credentials appear active again or consumed recovery codes revert to unused. Checking only snapshot checksums allows an old snapshot to pass integrity verification.

Countermeasures:

- Maintain a revocation log or security epoch outside the backup snapshot.
- Never let a restore roll back revoked/consumed states.
- Merge tombstones and events occurring after the snapshot timestamp.
- If the latest state cannot be proven, invalidate uncertain credentials/sessions and require reauthentication/re-enrollment.
- Verify snapshot sequence/version against an independent source or immutable log.

## 16. Backup consistency and transaction boundaries

A credential registry changes continuously while backups run. Taking snapshots of tables at different timestamps can produce inconsistent states:

- A new credential is backed up before its account mapping exists.
- A session was revoked, yet the refresh token family remains active in the snapshot.
- A recovery code was consumed, yet the verifier snapshot still marks it unused.
- A certificate was revoked, yet its revocation state sits outside the backup set.

Use consistent snapshots or watermarked capture workflows:

1. Define transaction boundaries and version/watermark checkpoints.
2. Snapshot related tables at the same consistent point.
3. Capture post-watermark event logs/outboxes to replay during restore.
4. Preserve event ordering and idempotent processing.
5. Validate relationships among principals, tenants, credentials, sessions, and token families post-restore.

Never restore a credential table in isolation while ignoring related revocation states or account lifecycles.

## 17. Immutable/offline backups and ransomware defense

If attackers gain production admin privileges, they may attempt to delete both primary data and backups. Defenses include:

- Immutable/WORM retention or object lock.
- Offline copies or isolated administrative accounts/regions.
- Separating backup identities from production identities.
- Phishing-resistant MFA and dual control for deletions or retention changes.
- Alerts on unusual object deletion spikes or retention policy modifications.
- Testing restores from independent copies, not just backups in the same account.
- Encrypting backups in transit and at rest.

Immutable backups can still contain compromised credentials or stale state. Never push a snapshot straight back into production without merging revocations and incident timelines.

## 18. Retention, deletion, and privacy

Backups may retain data longer than production records. Define:

- Purpose and retention period for each type of credential data.
- Data deletion/anonymization upon expiry per policies and applicable obligations.
- How deletion requests are handled while data remains inside immutable backups.
- Access rights and storage locations aligned with tenant/data residency.
- Never back up unnecessary device metadata or personal data.
- Never use backups as sources for analytics or user tracking.
- Upon restore, reapply deletions/tombstones recorded after the snapshot.

An immutable backup may have to wait for retention expiry before physical deletion, yet data flagged for deletion must be marked so it is never restored into an active system. Document timelines and tombstone enforcement mechanisms.

## 19. Secure restore workflow

Restoring credential data takes more than unpacking a database dump:

1. Open an incident/change record and define reason, scope, and RPO/RTO.
2. Select a snapshot with verified provenance, integrity, and version.
3. Verify approvers, operators, and KMS/HSM access permissions.
4. Restore into an isolated environment before admitting live traffic.
5. Verify schemas, checksums, AEAD tags, manifests, and data relationships.
6. Merge post-snapshot revocation logs, security epochs, tombstones, and events.
7. Revoke sessions/tokens/credentials whose current status cannot be verified.
8. Reconcile the credential registry with IdP, PKI, secret managers, and authoritative sources.
9. Run authentication, revocation, and recovery tests in the restore environment.
10. Approve cutover; monitor errors and keep a safe rollback plan.

Never allow operators to use an old snapshot to resurrect revoked accounts, passkeys, API keys, or refresh tokens.

## 20. RPO, RTO, and backup choices

Two key operational metrics:

- **RPO (Recovery Point Objective):** maximum tolerable data loss, typically expressed as a time interval.
- **RTO (Recovery Time Objective):** target duration to restore service operations.

A low RPO requires frequent snapshots/logs or appropriate replication. A low RTO requires runbooks, automation, key availability, and restore drills. However, replication does not replace backups: bugs or accidental deletions propagate directly to replicas.

| Data type | Considerations |
| --- | --- |
| Credential registry/status | Low RPO; durably preserve revocation events and versions. |
| Secret/TOTP bindings | Encrypted backups, restricted access, tested key recovery. |
| Public key/certificate metadata | Consistent snapshots and accurate principal/issuer mappings. |
| Password hashes | High confidentiality; control offline cracking risks and retention. |
| Session/refresh token state | Consider not restoring old sessions; force reauthentication after DR. |
| Recovery code verifiers | Preserve consumed states; enforce anti-rollback so codes are not reused. |

There is no need to preserve all sessions long-term in backups. After disaster recovery, requiring users to log in again can be safer and simpler than restoring uncertain sessions.

## 21. Testing backups and restores

| Scenario | Expected outcome |
| --- | --- |
| Credential registry backup | Snapshot includes manifest, version, integrity, and complete mappings. |
| Backup containing permitted TOTP secrets | Secrets encrypted with DEKs; DEKs wrapped by KMS/HSM. |
| Operator lacking decrypt permissions | Cannot read plaintext secrets. |
| Restore with invalid manifest or AEAD tag | Rejected; zero data imported. |
| Restoring old snapshot with revoked credentials | Revocation log/epoch preserves revoked state; credentials do not revive. |
| Restoring snapshot with consumed recovery codes | Consumed states are not rolled back. |
| KMS key rotation | Older backups still decrypt via approved procedures; key versions tracked. |
| KMS/HSM unavailable | Never fails open or skips integrity checks. |
| Restored table missing foreign relationships | Validation detects orphans/mismatches before cutover. |
| Ransomware wipes production | Independent immutable/offline copy available for recovery. |
| Restoring old sessions/tokens | Restored only if policy allows and revocation state verified; otherwise force reauthentication. |
| Confirmed compromised secret | Never restored for reuse; credential rotated/reissued. |
| Concurrent backup/updates | Snapshot consistent or paired with watermark/event replay. |
| Post-snapshot deletions | Tombstones applied so deleted data is not improperly restored. |
| Restore drill | Meets target RPO/RTO with full audit/approvals. |

### Periodic testing

- Conduct scheduled restore drills and drills after major changes.
- Verify KMS/HSM permissions and key recovery procedures.
- Test immutable/offline copies from an independent admin account.
- Measure actual restore time, not just backup creation time.
- Verify revoked credentials, invalid sessions, and consumed recovery codes post-restore.
- Rehearse encryption key loss, regional outages, and ransomware scenarios.

## 22. Pseudocode: backing up and restoring credential data

The pseudocode below illustrates principles and does not replace tested backup systems, KMS/HSM services, or cryptographic libraries:

~~~text
createCredentialBackup(snapshot):
    require backupJobAuthorized()
    require snapshotHasConsistentWatermark()

    payload = collectAllowlistedCredentialData(snapshot)
    manifest = buildManifest(
        backupId = randomId(),
        source = trustedSourceId,
        watermark = snapshot.watermark,
        schemaVersion = currentSchemaVersion,
        objectCounts = countObjects(payload)
    )

    dek = generateRandomDataEncryptionKey()
    aad = canonicalize(manifest)
    ciphertext, nonce, tag = AEAD_Encrypt(dek, payload, aad)
    wrappedDek = KMS_Wrap(dek, approvedBackupKeyVersion)

    signedManifest = signManifest(manifest, backupSigningKey)
    writeImmutableBackup(ciphertext, nonce, tag, wrappedDek, signedManifest)
    appendAudit("backup_created", manifest.backupId)
    destroyInMemory(dek)

restoreCredentialBackup(backupId, approval):
    require restoreApprovalValid(approval)
    backup = loadBackupFromVault(backupId)
    require verifyManifestSignature(backup.manifest)
    require verifyBackupProvenanceAndVersion(backup.manifest)

    dek = KMS_Unwrap(backup.wrappedDek, approvedRestoreRole)
    payload = AEAD_Decrypt(
        dek,
        backup.ciphertext,
        backup.nonce,
        backup.tag,
        canonicalize(backup.manifest)
    )
    destroyInMemory(dek)

    validateSchemaAndRelationships(payload)
    restoreIntoIsolatedEnvironment(payload)
    mergePostSnapshotRevocationAndDeletionEvents()
    enforceCurrentSecurityEpochAndCredentialStatus()
    revokeUnverifiableSessionsAndTokens()
    runAuthenticationAndRecoveryTests()
    require cutoverApproval()
    cutoverAndMonitor()
    appendAudit("backup_restored", backupId)
~~~

In real implementations:

- Payloads must be allowlisted; never blindly back up every secret in the database.
- KMS unwrapping executes only under authorized roles and approvals.
- Manifests and associated data must be canonical, versioned, and authenticated.
- DEKs must be handled as safely as possible in memory and never logged.
- Restores must run in an isolated environment prior to cutover.
- Revocations/tombstones/security epochs newer than the snapshot must override stale data.
- If current state cannot be proven, invalidate uncertain credentials/sessions and require reauthentication.

## 23. Practical scenario: recovering after losing a credential store

An organization suffers an outage in its primary storage region. The credential registry database and secret store are unreachable. The backup vault holds a recent snapshot, but after that snapshot several credentials were revoked and an employee reported a lost device.

### Risks of restoring directly

- Revoked credentials may become active again.
- Used recovery codes may revert to unused.
- Old sessions/tokens may be accepted again.
- Compromised TOTP secrets or API keys may be restored.
- Deprovisioned accounts may reappear as active.

### Handling procedure

1. Open an incident and lock write access to the restore environment.
2. Select a snapshot with a valid manifest and integrity checks.
3. Restore into an isolated environment using an approved KMS/HSM role.
4. Reconcile against immutable audit/revocation logs and post-snapshot events.
5. Apply tombstones, security epochs, and the latest account statuses.
6. Revoke or rotate suspected compromised credentials; never restore exposed private keys.
7. Do not restore sessions/refresh tokens if state cannot be verified; require re-login.
8. Reconcile with IdP, HR/SCIM, PKI, and secret managers.
9. Run login, MFA, revocation, recovery, and authorization tests.
10. Approve cutover, monitor anomalies, and notify users per incident plan.

Backups only recover data; they do not replace verifying timelines and security states arising after the snapshot.

## 24. Credential backup design checklist

- [ ] Classify credential data and decide which items are backed up vs. reissued.
- [ ] Never back up plaintext passwords or session cookies/access tokens for reuse.
- [ ] Distinguish backup, sync, escrow, recovery, and reissuance.
- [ ] Identify authoritative sources and snapshot consistency/watermarks.
- [ ] Encrypt backups with AEAD and envelope encryption.
- [ ] Manage KEKs in KMS/HSM; use dedicated DEKs and versioned wrapping.
- [ ] Protect manifests, metadata, tenant mappings, and provenance.
- [ ] Separate backup operators, decrypt roles, restore approvers, and key custodians.
- [ ] Maintain immutable/offline copies isolated from production accounts.
- [ ] Maintain revocation logs, security epochs, and tombstones against rollbacks.
- [ ] Never restore compromised credentials; rotate/reissue when needed.
- [ ] Preserve consumed state of recovery codes and tokens.
- [ ] Enforce retention, deletion, data residency, and privacy controls.
- [ ] Restore into isolated environments and verify integrity/schemas/relationships before cutover.
- [ ] Reconcile account, credential, session, token, PKI, and federation states post-restore.
- [ ] Define RPO/RTO and measure them in real restore drills.
- [ ] Test KMS key loss, ransomware, replica lag, stale snapshots, and event replay.
- [ ] Audit backups/restores without logging secrets or key material.

## 25. Self-check questions

**Q1.** Why does backing up a public key not recover the private key of a device-bound passkey?

**Hint:** Public keys only verify signatures; private keys may be non-exportable and require backup authenticators or re-enrollment.

**Q2.** Why must TOTP secrets be encrypted separately in backups?

**Hint:** The secret can generate valid authentication codes; backups create additional copies capable of authenticating if decrypted.

**Q3.** Why should plaintext passwords never be backed up?

**Hint:** It creates a directly usable secret store. Systems store dedicated password hashes and must still protect backups against offline guessing.

**Q4.** How does envelope encryption help credential backups?

**Hint:** A DEK encrypts the payload while a KEK inside KMS/HSM wraps the DEK; access permissions and rotation are managed separately.

**Q5.** Why can an old snapshot resurrect revoked credentials?

**Hint:** The snapshot may reflect an active state prior to revocation; newer revocation logs, epochs, and tombstones must be merged.

**Q6.** Should refresh tokens be restored after disaster recovery?

**Hint:** Only if policy and token family state can be verified. It is usually safer to revoke them and require reauthentication.

**Q7.** Do immutable backups guarantee safe restores on their own?

**Hint:** No. They protect copies from tampering/deletion, but may contain stale data or compromised credentials; integrity, provenance, and reconciliation are still required.

## 26. Takeaway

**Credential backup must protect recoverability without creating another easily compromised secret store.** Classify public metadata, password hashes, TOTP secrets, passkeys, certificates, API keys, recovery codes, and sessions to apply appropriate storage mechanisms; never export non-exportable private keys or restore compromised credentials. Secret backups require AEAD/envelope encryption, KMS/HSM, separation of duties, immutable/offline copies, and auditing. Restores must verify provenance/integrity, preserve revocation/consumed/deprovision states newer than the snapshot, reconcile sessions/tokens, and run in an isolated environment before cutover. Backups are only complete when restore procedures are rehearsed, meet RPO/RTO, and prove they do not resurrect revoked credentials or sessions.
