# Credential retention: retaining credentials for the right duration and purpose

> **Chapter:** Compliance  
> **Scope:** The **SECURITY_AUTHENTICATION_FUNDAMENTALS** module explores identity authentication principles from credentials, passwords, MFA, passkeys, and certificates to tokens, sessions, identity linking, and account recovery. This lesson focuses on credential retention: determining which authentication data must exist, how long to keep it, who may access it, when it must be revoked or deleted, and how to prove handling complies with policy without retaining secrets longer than needed.

## 1. Learning objectives

After this lesson, learners can:

1. Distinguish retention period, credential validity, session lifetime, and legal hold.
2. Build an authentication data inventory by type, purpose, owner, and storage location.
3. Apply data minimization and retention schedules to passwords, MFA, passkeys, tokens, certificates, and API keys.
4. Distinguish secrets that must be deleted from metadata/audit evidence that must be retained.
5. Design revocation, deletion, archiving, and crypto-shredding across the data lifecycle.
6. Handle backups, replicas, caches, logs, and data in downstream systems.
7. Apply legal holds and incident preservation with defined scope, approvals, and auditing.
8. Design access controls, encryption, key management, and evidence for retention.
9. Implement retention workflows in Java/Spring and test deletion/expiry.
10. Establish governance, ownership, and periodic checks proving policy enforcement.

## 2. What is credential retention?

**Credential retention** is the set of policies and mechanisms defining which authentication data is stored, for what purpose, for how long, where, who may access it, and what conditions trigger revocation or deletion.

Retention does not mean keeping credentials until expiration. An API key may still be valid in the system yet no longer needed after an integration is removed. Conversely, an audit event recording that the key was revoked may need to be kept longer than the key itself for investigation or audit purposes.

Core questions:

- Is this data necessary for authentication or operations?
- Has the processing purpose been defined and approved?
- What is the maximum retention period?
- When a credential expires or is revoked, how are the secret and metadata handled?
- Are there copies in backups, replicas, caches, logs, or support bundles?
- Is there a valid legal hold or incident preservation?
- Who is responsible for deleting and proving deletion?

Proper retention reduces the volume of sensitive data exposed to theft, limits breach impact, and helps organizations fulfill privacy, security, and governance obligations.

## 3. Distinguishing retention from validity and lifetime

These concepts are related but cannot be used interchangeably:

| Concept | Meaning | Example |
|---|---|---|
| Credential validity | Period during which a credential is accepted | Certificate valid until expiration date |
| Session lifetime | Duration a session can be used | Maximum 8-hour session |
| Token lifetime | Validity period of a token | 10-minute access token |
| Retention period | Duration data is retained in a system | Audit metadata retained 1 year per policy |
| Revocation | Invalidating a credential before or at end of life | API key revoked immediately when integration is removed |
| Deletion | Removing data from storage per procedure | Deleting unneeded secret versions |
| Legal hold | Suspending deletion of data within a valid preservation scope | Retaining audit evidence for an active investigation |

An expired certificate does not necessarily get purged from the audit store immediately; issuance/revocation metadata may be needed for signature verification or investigations. However, a private key must not be retained merely because the certificate record is still needed for auditing.

## 4. Retention design principles

1. **Purpose limitation:** each data category has an explicit purpose.
2. **Data minimization:** collect and keep only what is necessary.
3. **Storage limitation:** do not retain beyond defined periods.
4. **Least privilege:** only personnel and workloads with a need may access.
5. **Secure deletion:** delete from primary storage and handle copies according to plan.
6. **Lifecycle consistency:** revoke, rotate, expire, and delete must have clear semantics.
7. **Accountability:** have owners, policy versions, evidence, and audit trails.
8. **Privacy by design:** avoid turning metadata into excessive tracking profiles.
9. **Recoverability with controls:** backups serve recovery without resurrecting revoked credentials.
10. **Exception governance:** legal holds and emergency retention have scope, approval, and expiry/review.

Do not set one uniform duration for every credential type. Password verifiers, TOTP seeds, passkey public keys, refresh tokens, private keys, and audit events carry different purposes and risks.

## 5. Data inventory and classification of authentication data

Before setting retention periods, know what data exists and where copies reside.

| Data group | Examples | Sensitivity and notes |
|---|---|---|
| Authentication secret | Password, TOTP seed, API key | Secret; minimize strictly and encrypt appropriately |
| Password verifier | Salt, hash, algorithm parameters | Sensitive; can aid offline guessing if leaked |
| Private key material | Client signing key, TLS key | Highly sensitive; prefer HSM/KMS, no export |
| Public credential material | Passkey public key, certificate | Not a secret, yet tied to identity and needs integrity/privacy protection |
| Token/session material | Refresh token, session handle, recovery token | Bearer material; can directly grant access |
| Credential metadata | Credential ID, type, created_at, status | Can identify users or system structure |
| Security/audit evidence | Issue, read, rotate, revoke events | Needs integrity, access control, and explicit retention |
| Diagnostic data | Errors, traces, dumps, support bundles | Can inadvertently contain secrets/PII |
| Backup/replica | Snapshots, archives, replica logs | Copies remain subject to protection and retention |

The inventory should record owner, system of record, purpose, classification, encryption, region, downstream copies, retention trigger, retention duration, deletion method, and evidence source.

## 6. Find every copy, not just the primary database

Credential data can appear in many places:

- Secret managers or vaults.
- Primary databases and read replicas.
- Caches, Redis, and local memory.
- Message queues and dead-letter queues.
- Backups, snapshots, and archives.
- Application logs, access logs, and distributed traces.
- APM, crash dumps, and heap dumps.
- CI/CD variables, build artifacts, and test reports.
- Browser storage, mobile secure storage, and local backups.
- Support tickets, incident attachments, and export files.
- Data warehouses or analytics pipelines.

A deletion process that only deletes rows in the primary database does not prove the data has been fully handled. Copies, TTLs, retention locks, backup expiry, and downstream processor responsibilities must be accounted for.

Do not copy secrets into analytics or data warehouses for reporting convenience. If you only need to know when credentials were created or revoked, store event metadata containing no secret values.

## 7. Retention schedule

A retention schedule defines data types, purposes, retention start triggers, durations, end-of-life handling, and exceptions.

Illustrative examples for policy design, not universal legal periods:

| Data | Trigger | Suggested handling policy |
|---|---|---|
| Plaintext password | Must not be stored | Do not create a retention period; eliminate from processing paths immediately |
| Password verifier | Account closure or verifier replacement | Delete when no longer needed for auth/recovery and no valid hold applies |
| TOTP seed | Factor revocation/re-enrollment | Delete secret after revocation; keep minimal metadata/audit |
| Passkey public key record | Credential removed | Disable and delete per policy; keep minimal evidence if required |
| API key secret | Key revoked/rotated | Never reveal again; delete old secret per workflow |
| Refresh token | Expiry/revocation/family termination | Reject after revocation; delete or tombstone metadata per policy |
| Session state | Logout/expiry/revocation | Invalidate immediately; clean up records per TTL |
| Private signing key | Key retirement/compromise | Disable/revoke; destroy per key management policy |
| Certificate metadata | Expiry/revocation | May retain metadata for validation/audit per schedule |
| Audit event | Event creation | Retain per purpose, legal/regulatory requirements, and approved schedule |
| Diagnostic bundle | Incident/support closure | Delete after approved investigation/retention period |

The retention schedule must be confirmed by Legal/Privacy/Security and data owners by jurisdiction, contract, and industry. Do not infer statutory retention durations solely from the data type.

## 8. Defining retention triggers and start times

A duration is meaningful only when you know when the clock starts:

- When the credential is created.
- From the last time it was used.
- When the credential is revoked.
- When the account closes.
- When an incident ends.
- When an audit event is created.
- When a legal hold is released.

Do not choose a trigger merely because it is easy to implement. For example, measuring session retention from creation differs from measuring from session end; audit evidence is typically measured from when the event was recorded.

For rolling retention, specify which events reset the clock. If every secret read extends retention indefinitely, data may never be deleted. Reset only when policy has a clear, approved purpose.

## 9. Passwords and password verifiers

Plaintext passwords must never be stored. Systems should retain only verifiers produced by an appropriate password hashing scheme with unique salts and managed cost parameters.

Retention considerations:

- Verifiers remain needed while the account is active.
- When a password changes, the old verifier is no longer used for login.
- Password history should be retained only if policy has a valid purpose; storing historical verifiers also increases sensitive data exposure.
- Reset tokens have short lifetimes, are single-use, and are deleted/marked consumed after use.
- Account closure must delete verifiers once purpose ends and no valid hold applies.
- Peppers/KMS keys have their own lifecycles and access policies.

Do not retain old passwords in plaintext for support. Do not log full verifiers in error or debug output. If password history is needed to prevent reuse, bound the count, duration, and access rights; do not retain indefinitely.

## 10. MFA seeds, recovery codes, and passkeys

### TOTP seeds

A TOTP seed is a secret capable of generating authentication codes. It must be encrypted at rest, decrypted only within the verification boundary, and deleted or rendered unusable when the factor is revoked.

When a user replaces an authenticator:

1. Verify the user per policy.
2. Enroll the new seed in a pending state.
3. Verify proof from the new authenticator.
4. Activate the new factor and revoke the old factor transactionally.
5. Delete or disable the old seed.
6. Record audit metadata without recording the seed or provisioning URI.

### Recovery codes

Recovery codes are typically displayed once. Systems should store appropriate verifiers/hashes, mark them consumed atomically, and delete/disable them when used or replaced.

Do not keep plaintext copies in emails, tickets, logs, or support databases.

### Passkeys

Passkeys/WebAuthn typically store public keys and credential metadata on the server; private keys stay on the authenticator/platform. Public keys are not secrets like private keys, yet credential IDs, user handles, transports, and attestation metadata can still link to an identity/device.

When a passkey is removed:

- Stop accepting that credential for authentication.
- Unbind it from the account transactionally.
- Delete metadata no longer serving a purpose per retention policy.
- Retain minimal audit evidence of timestamp and actor.
- Never require the server to store the authenticator's private key.

## 11. API keys, client secrets, and workload credentials

API keys/client secrets are bearer credentials. If leaked, anyone holding the key can call APIs within its granted scope.

Retention/lifecycle:

- Issue keys with owner, purpose, scope, environment, and expiry/rotation policy.
- Reveal secret values only once by design.
- Metadata may retain key ID, `created_at`, `last_used_at`, status, and owner.
- During rotation, the new key must work before the old key is revoked if overlap is needed.
- Disable/revoke the old key as soon as overlap ends or on compromise.
- Delete old secrets per policy; rotation/revocation audit metadata may be kept longer.
- Workload offboarding must revoke related credentials, service identities, and permissions.

Do not keep old API keys around indefinitely for rollback. Rollbacks require an approved mechanism and safe replacement keys; if an old key was compromised, never reactivate it.

## 12. Tokens, sessions, and federation artifacts

Artifacts requiring dedicated policies:

- Access tokens: short-lived; no need to store plaintext longer than needed if validated statelessly.
- Refresh tokens: store verifiers or appropriately protected forms; rotation, reuse detection, and revocation.
- ID tokens: typically protocol transit artifacts; do not store long-term without a clear purpose.
- Authorization codes: one-time, short-lived, consumed atomically.
- OAuth state/nonce/PKCE verifiers: transaction-bound, deleted after callback or timeout.
- SAML assertions: do not log raw assertions; if stored as evidence, encrypt and restrict access and retention.
- Session handles: invalidate immediately upon logout/revocation; clean up per TTL.
- Recovery grants: one-time, narrow scope, and short expiry.

Do not keep raw bearer tokens for auditing. Record token ID/reference, issuer, audience, scope, timestamps, and lifecycle events at the required level.

## 13. Certificates and private key retention

Certificates and private keys have different lifecycles:

- Certificates are public artifacts with validity, issuer, serial, and status.
- Private keys are secret material requiring strict protection.
- Public keys/certificate metadata may be needed to verify historical signatures or investigate.
- Retired private keys may require destruction or archiving per key management policy; do not export arbitrarily merely to keep backups.

When a key is compromised:

1. Disable/revoke the key per incident policy.
2. Issue a new key through the trust process.
3. Update verifiers/consumers and trust bundles.
4. Assess tokens/certificates/signatures issued under the old key.
5. Retain metadata and evidence for investigation.
6. Destroy private key material once valid legal/technical preservation needs are met.

Do not delete public certificate metadata prematurely if historical signature checks are needed; equally, do not use metadata retention as an excuse to retain private keys still capable of signing.

## 14. Credential lifecycle and retention state machine

A credential may transition through these states:

~~~mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> ACTIVE: approved and issued
    REQUESTED --> REJECTED
    ACTIVE --> ROTATING: rotation requested
    ROTATING --> ACTIVE: new credential activated
    ACTIVE --> REVOKED: revoke / compromise / offboarding
    ACTIVE --> EXPIRED: validity ended
    REVOKED --> RETENTION_PENDING: preserve required metadata
    EXPIRED --> RETENTION_PENDING
    RETENTION_PENDING --> DELETED: retention elapsed
    RETENTION_PENDING --> HOLD: approved legal hold
    HOLD --> RETENTION_PENDING: hold released
    DELETED --> [*]
    REJECTED --> [*]
~~~

The state machine must separate credential authentication state from data retention state. For example, a credential can be `REVOKED` while its metadata remains `RETENTION_PENDING`. Do not use a single status column to represent validity, revocation, and deletion simultaneously.

## 15. Revoke, delete, archive, and tombstone

These actions have distinct meanings:

- **Revoke:** credential is no longer accepted.
- **Disable:** temporarily suspended, potentially re-activatable if policy allows.
- **Delete:** remove data from storage.
- **Archive:** move to archival storage with restricted access.
- **Tombstone:** retain a minimal marker that a record was deleted/revoked, preventing imports or restores from resurrecting it.
- **Crypto-shredding:** destroy the data encryption key so remaining ciphertext cannot be decrypted by design.

The typical order is revoke first, then delete or archive once the purpose ends. Never wait until the deletion date to stop accepting a credential.

Tombstones should hold only minimal metadata such as opaque ID, status, timestamp, and reason code. Do not store secret values or unnecessary PII.

## 16. Secure deletion and crypto-shredding

Logical deletion from a database does not mean data has vanished from all media:

- Database pages may linger in free space.
- Replicas may not have received the delete yet.
- Backup snapshots may contain old copies.
- Caches or local disks may still hold records.
- Queues/dead-letter queues may contain payloads.
- Logs/traces may have copied secrets.

Approaches:

- Lifecycle deletion with downstream confirmation.
- TTL/expiration for caches and ephemeral records.
- Purge/compaction per storage engine capabilities.
- Key destruction when data is encrypted with per-record/per-tenant keys and designed for crypto-shredding.
- Scheduled backup expiration.
- Secure media sanitization per platform and threat model.

Crypto-shredding is effective only if all ciphertext copies depend on the destroyed key and no uncontrolled recovery copies of that key exist. Inspect the key hierarchy, wrapped key backups, replicas, and exports. Never claim physical destruction merely because an application deleted a row.

## 17. Backups, replicas, and disaster recovery

Backups may need to outlive primary data under recovery policies, creating the risk that revoked credentials reappear upon restore.

Controls:

- Encrypt backups and restrict restore authority.
- Separate retention for full/incremental backups and snapshots.
- Maintain a backup catalog, owner, and expiry.
- Restore into an isolated environment before opening traffic.
- Reconcile account status, credential revocations, and security epochs after restore.
- Never restore compromised private keys.
- Have procedures to purge expired backups and verify.
- Monitor replica lag and delete propagation.

A useful pattern is storing a revocation/security journal or epoch in an appropriately durable data domain so post-backup security changes can be reapplied after a restore.

## 18. Legal hold and incident preservation

Legal holds may require suspending deletion of certain records related to a matter. Incident response may also need to preserve evidence prior to rotation or purging.

A valid hold requires:

- Approving authority/owner.
- Matter/incident reference.
- Clear dataset/resource scope.
- Purpose and start time.
- Authorized accessors.
- Review date and release conditions.
- Auditing of all access/exports.
- Resuming the retention schedule once the hold is lifted.

Do not place an indefinite hold on the entire credential store just because of a single incident. Holds must apply strictly to necessary scope and undergo periodic review.

If a private key is compromised, preserving evidence does not mean continuing to accept that key. Keep an encrypted, isolated forensic copy per approved procedure while revoking the operational key immediately.

## 19. Privacy and the data subject lifecycle

Credential metadata can constitute personal data or data linkable to an individual:

- User ID, email, phone.
- Passkey credential IDs and device metadata.
- MFA enrollment history.
- Last-used timestamps.
- IP/device/location context.
- Recovery events.
- Account linking records.
- Session history.

When an account closes or a valid deletion request arrives, determine:

- Which credentials must be revoked immediately.
- Which secrets must be deleted.
- Which metadata must be kept for fraud/security/legal purposes.
- Which audit evidence carries separate retention.
- Which downstream copies must be deleted or restricted.
- Whether any legal holds or mandatory obligations apply.

Do not indiscriminately delete audit evidence required under valid obligations; equally, do not invoke a vague "security purpose" to hoard all data indefinitely. Analyze purpose, legal basis, and retention per category.

## 20. Access control during retention

The longer data is retained, the more strictly access by people or systems must be limited.

Role separation:

- Runtime workloads: read only active credentials within exact scope.
- Credential owners: manage lifecycle within assigned scope.
- Security operators: revoke/rotate per approval.
- Auditors: read metadata/evidence, never read secrets.
- Backup operators: operate backups without default ability to decrypt contents.
- Privacy/legal roles: manage holds and retention decisions per authority.
- Database administrators: do not automatically hold plaintext secret access when encryption boundaries are separated.

All privileged reads/exports/restores require auditing. Permission to read metadata does not imply permission to reveal secrets.

## 21. Encryption and key management for retained data

Credential material and sensitive metadata must be protected at rest and in transit:

- TLS for network transfers.
- Encryption at rest for databases/object storage.
- Envelope encryption with KMS/HSM where appropriate.
- Key separation by environment/tenant/data class.
- Rotation and access policies for encryption keys.
- Auditing key usage, decryption, and exports.
- Independently protected backup keys.
- No hard-coded encryption keys in source/config.

Encryption does not replace retention. Encrypted data kept indefinitely still creates risk; keys may be compromised or decryption permissions misassigned.

When using crypto-shredding, key lifetimes must tie to data lifecycles with policy-compliant destruction evidence. Verify no wrapped keys or key backups remain recoverable.

## 22. Retention in logs, metrics, traces, and audits

Telemetry can inadvertently capture credential metadata or secrets:

- Access logs capturing query parameters containing tokens.
- Traces capturing `Authorization` headers.
- Exceptions capturing connection strings.
- Audit events capturing secret values.
- Metric labels containing user/session IDs.
- Support bundles containing heap dumps.

Separate retention by telemetry type:

| Telemetry | Retention design |
|---|---|
| Security audit | Per evidence policy and applicable requirements; high integrity/access control |
| Application logs | Shorter or per operational need; redacted at source |
| Metrics | Aggregated, identifier-free; retained per monitoring use |
| Traces | Sampled and shorter retention when containing sensitive request context |
| Diagnostic dumps | Incident-scoped only, strictly restricted access, explicit expiry |
| Immutable archives | Retention-locked per policy and legal holds |

Do not copy raw credentials into audits to "keep evidence." Retain event metadata, key IDs, versions, actors, actions, and outcomes.

## 23. Deletion workflow and evidence

A deletion workflow must be traceable:

1. Identify the record and data class.
2. Check owner, purpose, retention deadline, and legal holds.
3. Revoke the credential first if still usable.
4. Create a deletion job with an idempotent operation ID.
5. Delete the primary record and secret material.
6. Emit deletion events to replicas, caches, queues, and downstream processors.
7. Confirm online copies have been processed.
8. Place backups into expiry schedules or apply crypto-shredding if supported by design.
9. Record audit evidence of outcome, timestamp, and system acknowledgements.
10. Reconcile failed jobs and retry safely.

Evidence should prove the action occurred without containing secrets. Record opaque resource references, data class, policy version, deletion method, acknowledging systems, and result.

Do not claim complete erasure if immutable backups remain within their retention window. State status accurately: operational access revoked, primary deleted, replicas processed, backup expires on date, or hold remains.

## 24. Java/Spring: retention metadata and policy

Example metadata model separated from secrets:

~~~java
record CredentialRecord(
    UUID id,
    String ownerId,
    String credentialType,
    Instant createdAt,
    Instant expiresAt,
    Instant revokedAt,
    Instant deleteAfter,
    String status,
    String policyVersion
) {}
~~~

Do not include secret values in audit/retention records. Secrets can reside in a vault or separate encrypted store; the record above is illustrative metadata only.

### Computing deletion eligibility

~~~java
class RetentionPolicy {
    private final Clock clock;
    private final Duration revokedMetadataRetention;

    RetentionPolicy(
            Clock clock,
            Duration revokedMetadataRetention) {
        this.clock = clock;
        this.revokedMetadataRetention = revokedMetadataRetention;
    }

    Instant deleteAfter(Instant revokedAt) {
        return revokedAt.plus(revokedMetadataRetention);
    }

    boolean eligibleForDeletion(
            Instant deleteAfter,
            boolean legalHold) {
        return !legalHold
            && !clock.instant().isBefore(deleteAfter);
    }
}
~~~

This is a simplified example. Production must evaluate policy versions, jurisdictions, data owners, legal holds, dependency copies, and revocation state. Do not compute retention solely from a hard-coded duration in application code.

## 25. Java/Spring: idempotent deletion job

~~~java
@Service
class CredentialDeletionService {
    private final CredentialRepository repository;
    private final SecretVault vault;
    private final RetentionPolicyService policies;
    private final DeletionAuditPublisher audit;

    void deleteIfEligible(UUID credentialId) {
        CredentialRecord record = repository.findById(credentialId)
            .orElse(null);
        if (record == null) {
            return;
        }

        RetentionDecision decision = policies.evaluate(record);
        if (!decision.eligible()) {
            audit.skipped(record.id(), decision.reasonCode());
            return;
        }

        vault.deleteSecret(record.id());
        repository.markDeleted(record.id(), decision.policyVersion());
        audit.deleted(record.id(), decision.policyVersion());
    }
}
~~~

This is pseudocode. Production requires a transactional outbox or workflow orchestration because vaults and databases typically do not share an ACID transaction. Handle retries/idempotency so re-running the job neither fails nor marks deleted while the secret remains unhandled. If vault deletion succeeds but the database update fails, the workflow must reconcile.

### Legal hold checks

Legal holds must be checked close to actual deletion execution, not only when the job is queued. A hold may be placed while a job is pending. For destructive operations, use versioning/locking or compare-and-set to avoid races between hold placement and deletion.

## 26. Governance and ownership

Each data class needs:

- Business/data owner.
- Security owner.
- Privacy/Legal contact where needed.
- System of record.
- Approved purpose.
- Retention schedule/version.
- Deletion method.
- Backup/replica owner.
- Legal hold authority.
- Evidence location.
- Review cadence.

Periodic reviews:

- Find secrets lacking an owner or last-used metadata.
- Find expired credentials that remain active.
- Find keys lacking expiry/rotation policies.
- Find logs/traces containing secrets or PII.
- Inspect deletion job backlogs.
- Inspect backups exceeding retention.
- Inspect overdue legal hold reviews.
- Inspect read/export permissions.

Do not let each service set arbitrary retention without a unified policy registry and governance.

## 27. Common mistakes

| Mistake | Consequence | Remediation |
|---|---|---|
| Using one retention period for all credentials | Over-retained or prematurely deleted | Schedules by data class/purpose |
| Treating expiry as deletion | Old secrets persist and can be leaked | Revoke, delete, and handle copies |
| Keeping plaintext passwords for support | Severe credential exposure | Never store plaintext; use verifiers |
| Keeping old API keys indefinitely for rollback | Compromised keys can still be reused | Bounded overlap and revocation |
| Deleting primary rows, forgetting replicas/backups | Data persists in copies | Downstream inventory and backup expiry |
| Backup restore resurrects revoked keys | Old credentials accepted | Reconcile revocation journal/security epoch |
| Keeping private keys for certificate auditing | Retired keys can still sign | Retain public metadata, destroy private material per policy |
| Legal holds without reviews | Data retained indefinitely | Scope, authority, review date, and release |
| Using vague "security purposes" | Retention beyond purpose | Bind specific purpose and legal basis |
| Logging raw tokens for investigation | Logs become a bearer credential store | Token references and lifecycle metadata |
| Non-idempotent deletion jobs | Retries cause inconsistent state | Operation IDs, state machines, and reconciliation |
| Crypto-shredding while key backups remain | Data remains decryptable | Audit entire key hierarchy and backups |
| Not auditing reads/exports | Unknown who accessed retained data | Audit privileged access |
| Deleting evidence alongside secrets | Cannot prove revocation/rotation | Separate secret lifecycle from audit retention |

## 28. Credential retention test matrix

| Test | Expected result |
|---|---|
| Active credential within retention window | Stored and accessible only to authorized callers |
| Expired validity credential | Rejected for auth even while metadata remains |
| Revoked credential | Rejected immediately per revocation contract |
| Secret past retention | Deletion workflow executed |
| Account closed | Credentials revoked; data handled per schedule/hold |
| TOTP factor removed | Seed no longer verified; metadata handled per policy |
| Passkey removed | Public key credential record no longer accepted |
| API key rotated | New key works, old key revoked after overlap |
| Refresh token revoked | Cannot refresh; family state matches contract |
| Authorization code consumed | Cannot be reused |
| Private key retired | Cannot sign; key material handled per key policy |
| Certificate metadata retained | Historical verification/auditing possible without private key |
| Legal hold active | Deletion halted within exact scope |
| Legal hold released | Retention workflow resumes per schedule |
| Hold placed just before deletion | Job re-checks and avoids unintended deletion |
| Backup restore | Revoked credentials do not return active |
| Replica lag | Deletion/revocation status reconciled |
| Cache holding old secret | Cache invalidated/expired per policy |
| Queue holding secret payload | Payload processed/deleted per retention and never logged |
| Diagnostic log contains canary secret | Scanner detects; pipeline blocks or alerts |
| Deletion job run twice | Idempotent outcome |
| Vault delete succeeds, DB update fails | Reconciliation completes state |
| DB marked deleted while vault still holds secret | Test detects inconsistency and does not report complete |
| Crypto-shredding | All required key copies/wrapped keys destroyed by design |
| Auditor reads metadata | Cannot reveal secrets |
| Runtime workload reads secret | Scoped strictly to owner/environment |
| Retention schedule version changed | Records/jobs use traceable policy version |
| Deletion evidence export | Export audited and contains no secrets |

Test logical access, storage state, replicas, caches, backup workflows, and audit evidence. A successful HTTP response does not prove every copy has been handled.

## 29. Scenario analysis

### Scenario A: old API key still works after rotation

An integration was switched to a new key, yet the old key remained accepted for months "in case of rollback."

**Analysis:** unbounded overlap turns the old key into a permanent credential. Set a short overlap, monitor usage, revoke the old key, and retain audit metadata instead of the secret.

### Scenario B: account deleted yet TOTP seed kept

An account was closed, yet the seed remained in the database and could be exported by an admin.

**Analysis:** account closure must trigger the credential lifecycle. Revoke the factor, delete the seed per policy, bound backup retention, and keep minimal audit events.

### Scenario C: backup restore revives refresh tokens

A database was restored from a snapshot predating token family revocation.

**Analysis:** maintain an independent revocation journal/security epoch and reconcile before opening traffic. Do not treat a backup as a complete source of truth for current security state.

### Scenario D: legal hold locks the entire vault

An incident involved a single service, yet the organization placed an indefinite hold on the entire secret store.

**Analysis:** holds must be scoped by matter, resource, and purpose; include authority, review dates, and release criteria. Do not retain operational secrets if preserving metadata/evidence suffices.

### Scenario E: crypto-shredding while wrapped keys remain in backup

The application deletes a data key in the database, yet KMS backups still contain recoverable wrapped keys.

**Analysis:** crypto-shredding is incomplete. Inspect key hierarchies, wrapped key copies, KMS backups, and recovery workflows before confirming undecryptability.

## 30. Credential retention implementation procedure

Before taking a policy to production, verify:

1. Does the data inventory cover primary, replicas, caches, queues, logs, backups, and downstream?
2. Does every data class have a purpose, owner, classification, and system of record?
3. Are validity, revocation, retention, and deletion separated?
4. Do triggers and retention durations have documented rationale/approvals?
5. Do password verifiers, TOTP seeds, passkey metadata, API keys, tokens, and private keys have distinct policies?
6. Are revoked credentials rejected immediately even while records remain stored?
7. Does the deletion workflow include idempotency, auditing, and reconciliation?
8. Do legal holds have scope, authority, reviews, and release procedures?
9. Can backup restores resurrect old credentials?
10. Does crypto-shredding cover key hierarchies and backups?
11. Are logs/traces/metrics/support bundles free of secrets and PII?
12. Does access control distinguish runtime, owner, auditor, operator, and backup roles?
13. Are retention job backlogs/failures monitored?
14. Does evidence prove revocation, deletion, and downstream acknowledgements?
15. Are there periodic reviews for orphan credentials, expired keys, and overdue holds?

## 31. Key takeaways

- **Retention is not validity.** Expired or revoked credentials may still have metadata worth keeping; operational secrets must be disabled immediately when needed.
- **Each credential type has its own lifecycle.** Password verifiers, TOTP seeds, passkey records, API keys, tokens, certificates, and private keys do not share one schedule.
- **Data inventories must cover all copies.** The primary database is not the only place holding credentials.
- **Revoke first, delete on schedule.** Never wait until the deletion date to stop a credential from being used.
- **Separate secrets from audit evidence.** Retain actor, action, resource reference, version, and outcome; never retain raw secrets.
- **Backups must not resurrect revoked credentials.** Reconcile security epochs/revocation states after restores.
- **Legal holds have scope and reviews.** Never turn exceptions into indefinite retention.
- **Crypto-shredding requires destroying all key recovery paths.** While usable wrapped keys or backups remain, data has not been effectively rendered inaccessible as intended.
- **Deletion requires evidence and reconciliation.** Never report completion while replicas, caches, or vaults still hold secrets.
- **Retention is a governance responsibility.** Data owners, Security, Privacy/Legal, and platform operators must coordinate.

Credential retention responsibly preserves the right data needed for authentication, security, and evidence while eliminating secrets once their purpose ends. When lifecycles, schedules, access controls, backups, legal holds, and deletion evidence are designed cohesively, organizations reduce the risk of stale credential abuse and can prove data is handled under approved policy.
