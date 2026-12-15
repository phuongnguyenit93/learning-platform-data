# Protecting Backups Containing Keys and Credentials

Backups of an identity system can contain login capability and the ability to mint trusted identities, not merely recovery data. If a backup holding realm signing private keys or client secrets is read without authorization, an attacker can affect the running system without ever accessing the live Keycloak server.

This lesson belongs to the **Keys and Secrets** chapter and covers inventorying sensitive data, designing storage and decryption permissions, verifying recoverability, and avoiding resurrecting revoked credentials. Content applies to Keycloak deployed on servers, containers, orchestration platforms, or cloud infrastructure, independent of integrated application languages.

After this lesson, learners can:

- Identify types of secrets and identity data that may appear in different backup forms.
- Distinguish encryption, integrity verification, immutability, and recoverability.
- Design permissions for creating, reading, decrypting, restoring, and deleting backups.
- Conduct restore drills without accidentally connecting to production environments.
- Handle leaked backup risks and risks of restoring previously revoked keys or permissions.

## 1. Why Do Keycloak Backups Require High Protection?

Keycloak centralizes users, clients, roles, groups, sessions, and trust relationships with external systems. Backups can aggregate data that during live operations is segmented across many accounts and components.

A normal application account cannot read another application's password hashes or client secrets. Yet a single database dump file can contain both. If realm signing private keys also sit inside backup scope, anyone obtaining that file can hold a core part of the trust domain.

Therefore, never classify backups merely as "operational files". Classify them according to the most sensitive data they actually contain.

### Distinct Security Properties of Data Fields

| Data that may appear | Consequence if read without authorization | Notes |
|---|---|---|
| Realm signing private key | Can forge signatures still trusted by recipients | Depends on key provider and actual private key storage location |
| Client secrets, related service account passwords | Can impersonate clients via configured methods and permissions | Rotating current secrets does not erase copies in old backups |
| Password hashes and hashing parameters | Enables offline password guessing | Hashes are not plaintext yet remain sensitive data |
| OTP seeds or secrets | Can compromise independence of that authentication factor | Do not equate with WebAuthn/passkey public keys |
| Server-side WebAuthn credentials | Exposes public keys, IDs, and related metadata | Authenticator private keys remain on authenticators, not in Keycloak backups |
| Identity provider, LDAP bind, or SMTP secrets | Can open access to systems external to Keycloak | Scope depends on configuration and provider type |
| User data, groups, roles, and attributes | Exposes PII, org structure, and access privileges | Can aid targeted attacks |
| Persisted sessions and token state | Can affect session checks, revocation, and post-restore refresh behavior | Depends on version, session storage mode, and backup scope |
| Provider or secret store configs | May hold inline secrets or external references | References alone do not provide material needed to recover |

Never conclude a backup "contains no passwords" and call it safe. Password hashes can be guessed offline; private keys, OTP secrets, and client secrets carry distinct risks beyond password hashes.

## 2. Distinguishing Backup Forms

A strategy may encompass multiple copy types with different scopes and consistency guarantees.

### 2.1. Database Backups

The database stores much of Keycloak's configuration and identity data. A consistent database backup is a core part of recovery plans, yet does not inherently include everything needed.

Verify separately:

- Whether keys live in the database or in external systems.
- Whether secrets are stored directly or looked up from external sources.
- Which sessions are persisted under the running configuration.
- Whether LDAP, identity providers, and external infrastructure need separate backups or recovery plans.

A Keycloak database backup does not automatically back up user stores in LDAP or external identity provider systems.

### 2.2. Realm Exports

Realm exports can assist migration or support certain recovery steps, yet must not be assumed equivalent to a full backup of a live system.

Export contents depend on export method, options, version, and data types. Inspect actual outputs for users, credentials, provider configurations, and sensitive fields. Never assume a JSON file is sanitized data.

A UI or API masking secrets as asterisks does not prove every export format strips secrets. Conversely, an export omitting some data does not prove database backups omit that data.

### 2.3. VM, Volume, and Container Host Snapshots

Snapshots can contain far more than the database:

- Config files, keystores, and mounted secrets.
- Uncleaned temporary dumps or exports.
- Logs, crash dumps, and diagnostic data.
- Credentials for accessing infrastructure services.
- Custom provider artifacts or deployment configs.

Even encrypted snapshots require controlling who can copy, share, attach volumes, or boot instances from those snapshots.

### 2.4. Backups of Secret Managers or Orchestration Platforms

If credentials reside in secret managers, orchestration platforms, or infrastructure configs, backups of those systems form part of the protection boundary.

For example, secret data inside control-plane manifests or backups can yield database passwords or service credentials. Encrypting only Keycloak database dumps leaves those credential retrieval paths unprotected.

### 2.5. Copies Used for Development and Support

A database copy taken to reproduce a bug remains a sensitive copy. Changing hostnames or deleting a few usernames does not remove private keys, password hashes, OTP seeds, and client secrets.

Prefer synthetic data or data de-identified through verified procedures. If real data must be used during investigation, apply access controls, encryption, and retention matching real data.

## 3. Start with a Backup Scope Inventory

Before selecting tools, build a clear inventory:

| Component | Source storage | Contains secrets/sensitive data? | Needed for restore? | Owner |
|---|---|---|---|---|
| Keycloak database | DBMS | Yes | Yes | Data and identity teams |
| Deployment configs | Config store | Possibly or references | Yes | Platform team |
| Database access secrets | Secret manager | Yes | Yes | Platform team |
| External private keys/keystores | Corresponding key store | Yes or references only | Design-dependent | Key management team |
| Custom providers | Artifact registry | May contain sensitive logic | Deployment-dependent | Development team |
| External LDAP/IdP | External systems | Yes | Needs dependency plan | External system owners |
| TLS/DNS/gateway configs | Infrastructure | Possibly | Yes | Infrastructure team |

For each copy group, also document:

- Classification level, retention period, and permitted storage locations.
- Who can create, read, decrypt, restore, delete, or alter retention policies.
- Which encryption keys are used and how key access is recovered.
- Backup schedule, verified RPO, and verified RTO.
- Integrity verification method and date of last successful restore.

**RPO** is the acceptable data-loss window in time. **RTO** is the target duration to restore service. Both metrics must cover identity data as well as retrieving necessary configs and keys.

## 4. Four Properties to Design Separately

### 4.1. Confidentiality

Prevent unauthorized reading of backup contents. Encryption is an essential tool, yet holds value only when paths to decryption keys are equally protected.

### 4.2. Integrity and Origin Authentication

Detect corrupted or tampered backups. A SHA-256 digest detects modification when the reference value is stored trustworthily. If an attacker can modify both backup and checksum file, a checksum sitting beside the backup fails to prove origin.

Use authenticated encryption formats, signed manifests, or appropriate origin-verification mechanisms. Do not stitch custom cryptography together when backup tools and platforms already offer tested built-in mechanisms.

### 4.3. Immutability and Tamper Resistance

Immutability, versioning, and separated storage permissions curb ransomware or accidental deletion risks. They do not block unauthorized reading if someone still holds read and decryption permissions.

Versioning also does not guarantee nobody can delete all versions. Check administrative privileges, policy-modification rights, protection locks, and privileged access paths.

### 4.4. Recoverability

A properly encrypted backup whose decryption key is lost is an unusable backup. A file with a matching checksum yet inconsistent data can still fail to restore the system.

Recoverability must be proven through test restores using matching software versions, schemas, and dependencies.

## 5. Designing Encryption and Key Management

A common architecture uses envelope encryption: each backup or dataset is encrypted with a data encryption key; data keys are protected by a key managed in KMS/HSM or equivalent key management system.

```mermaid
flowchart LR
    DB[(Keycloak data)] --> JOB[Least-privilege backup job]
    JOB --> ENC[Encrypt with verified tool]
    KMS[Key management system] --> ENC
    ENC --> STORE[(Encrypted backup store)]
    RESTORE[Scoped restore identity] --> STORE
    RESTORE --> KMS
    STORE --> ISO[Isolated recovery environment]
    KMS --> ISO
```

The critical design point is **who can combine ciphertext with decryption capability**. Storage-side encryption can protect stolen physical disks, yet an account permitted by active policy to download objects and decrypt can still read contents.

### Separation of Duties

Separate roles as follows:

- Backup job reads source data and writes backups to designated destinations.
- Monitoring account reads only metadata and backup job status.
- Restore account holds scoped read and decryption rights as needed.
- Key administrator manages key lifecycle with processes limiting arbitrary usage.
- Retention/deletion administrator does not automatically hold plaintext read rights.

Exact separation granularity depends on the platform. Not every tool enforces every boundary identically, so verify effective permissions rather than role names alone.

### Practices That Defeat Encryption

- Storing decryption passwords in the same directory or object metadata readable by backup downloaders.
- Using one broad-privilege account to take backups, decrypt, delete logs, and alter retention.
- Writing plaintext dumps to unprotected scratch disks and encrypting only after copying finishes.
- Passing decryption keys on command lines, pipeline logs, or easily accessed config files.
- Encrypting final archives while leaving partial uploads, temp files, or debug dumps publicly exposed.

If tooling requires temporary files, protect scratch locations, restrict permissions, and bound their lifetime. On SSDs, snapshots, or versioned storage, ordinary file deletion does not guarantee data is unrecoverable.

### Backup Encryption Key Lifecycle

Backup encryption keys differ from realm signing keys inside backups. Rotating realm signing keys does not rotate backup encryption keys; rotating backup encryption keys does not invalidate realm signing private keys stored inside backups.

When rotating encryption keys, ensure backups still within retention remain decryptable per policy. Do not delete a key merely because it is no longer used to write new backups.

Track precisely which backups depend on which key versions. Before destroying a key, check retention, recovery requirements, and copies of related keys. If relying on key destruction as data erasure, understand limits posed by key copies, exported plaintext, and unmanaged replicas.

## 6. Creating Consistent Backups and Limiting Scratch Data

Use backup methods supported by your DBMS that provide required consistency guarantees. Arbitrarily copying files of a running database can yield an unrecoverable backup.

With database snapshots or point-in-time recovery, understand transaction logs, recovery points, and dependencies. Never pair a database snapshot from one timestamp with incompatible configs or key stores from another timestamp and assume they form a valid state.

A sound pipeline progresses through:

1. Verify right source, environment, and sufficient capacity/permissions.
2. Capture a copy via a supported consistent method.
3. Encrypt, verify results, and write a secret-free manifest.
4. Transfer to a permission-restricted storage repository.
5. Verify storage success and active protection policies.
6. Clean temporary data per policy and record execution status.

If encryption or upload fails, the job must never report "backup succeeded" merely because the dump command finished. Success status must cover the final usable artifact.

### Manifest for Recovery

A manifest might contain:

```yaml
backupId: iam-prod-2026-11-30-0100
sourceEnvironment: production
createdAt: '2026-11-30T01:00:00Z'
backupType: database-consistent-backup
applicationVersion: '<recorded-version>'
databaseVersion: '<recorded-version>'
encryptionKeyReference: '<key-identifier-not-key-material>'
retentionClass: '<applied-policy>'
restoreProcedureVersion: '<procedure-version>'
integrityEvidenceReference: '<integrity-evidence-reference>'
```

Never write database passwords, client secrets, private keys, or bearer tokens into manifests. Metadata such as environment names or system topology can still be sensitive; read access to manifests must remain defined.

## 7. Authorizing and Monitoring Backup Repositories

Evaluate permissions by specific action:

| Action | Risk | Control to consider |
|---|---|---|
| Create or write backup | Exfiltrating data to wrong target or replacing good backups with fake ones | Restrict write targets, sources, and job identity |
| List metadata | Leaks structure, backup schedules, and environment names | Need-to-know metadata read access |
| Download backup | Creates offline ciphertext copies for later attack or abuse | Restrict principals, access conditions, and audit |
| Decrypt | Reads all embedded secrets | Dedicated permission, time-bounded access, context controls |
| Restore | Exposes data in target environment or revives old permissions | Isolated environments and verification workflows |
| Delete or alter retention | Destroys recoverability or retains data too long | Separated admin privileges, change locks |
| Share snapshots/objects | Expands read access to other accounts or orgs | Block out-of-scope sharing; monitor policies |

Alerts are valuable when detecting changes such as:

- A new principal granted backup download or decryption rights.
- Bulk data downloads or decryption key usage outside expected schedules and contexts.
- Bucket policy, public access, retention, or immutability lock changes.
- Modifications or disabling of keys on which multiple backups still depend.
- Missed scheduled backups or consecutive failed restore tests.

Audit logs must be stored where they cannot easily be deleted alongside the backup store. Logs must never contain plaintext secrets used during backup or restore.

## 8. Test Restores Must Be Isolated Before Startup

A restored copy can contain real hostnames, client secrets, SMTP credentials, LDAP bind credentials, and identity provider configs. Booting it on a network able to reach production can cause it to accidentally connect to production databases, clusters, providers, or external services.

Therefore, isolation must be established **before booting** the restored instance. Never rely on "boot up and disable connections in the UI afterward" because side effects may already occur.

### Safe Drill Sequence

1. Prepare a target environment with dedicated identity, network, and storage.
2. Block paths into production and unnecessary outbound paths.
3. Verify database connection strings, cluster/cache parameters, DNS, and storage configs all point to the test environment.
4. Fetch and decrypt the backup using an authorized drill identity.
5. Restore database/configurations per compatible procedures.
6. Replace or disable external credentials and connections before opening corresponding network routes.
7. Start inside the isolated boundary and test functionality using authorized test accounts/clients.
8. Record recovery duration, data gaps, and encountered errors; then dispose of drill resources per policy.

Never expose a clone carrying the same production issuer at an address users, APIs, or partners might inadvertently trust. A clone holding production private keys must also receive protection equal to source data until keys and identities are swapped for testing.

### What Functionality to Check?

- Realms, clients, roles, and groups match expected state.
- Test accounts can log in via selected flows.
- Test clients authenticate and obtain tokens with proper claims.
- MFA and federation are verified using appropriate test dependencies.
- Key providers and secret providers fetch required material.
- Data/sessions match committed RPO.
- Recovery does not leak secrets into logs, dashboards, or temporary files.

If private keys reside in an external HSM/KMS and backups store only references, testing must include verifying the recovery workflow can actually use the right key. A successful database restore alone does not prove signing capability was recovered.

## 9. Special Risk: Resurrecting Revoked Secrets and Privileges

Suppose:

- Day 1: backup captures client secret S0 and signing key K0.
- Day 5: S0 leaks and is replaced by S1; K0 is also removed from trusted keys after a separate incident.
- Day 10: the system is restored from Day 1's backup.

Without a reconciliation step, the restored system could accept S0 again or re-publish K0 in JWKS. A previously blocked credential can regain validity.

Similarly, old backups can restore:

- Locked or deleted administrator accounts.
- Revoked role/group memberships.
- Untrusted identity providers.
- Problematic old redirect URIs or client policies.
- Revoked sessions or state, if included in restored data scope.

This is the security side of RPO: losing recent security changes can matter more than losing ordinary recent records.

### Maintain a Reconciliation Source Outside Restored State

Maintain a protected record of critical security changes, such as:

- Public-key fingerprints or key IDs removed due to key compromise.
- Clients/credentials that must be rotated before reopening service.
- Accounts and privileges that must remain disabled.
- Sessions or access scopes requiring re-handling.
- Security config baselines and mandatory changes post-backup timestamp.

This reconciliation source should not be rolled back alongside the very database it must audit. It needs appropriate access controls and integrity protection; not a public note containing old secrets.

Before returning a restored system to production service, re-apply mandatory revocations, verify configurations, and check recipients. Generating a new key on a restored instance must still be paired with proper trust distribution and old-key handling.

## 10. When a Backup Is Compromised

Classify incidents by what data could actually be read, not merely by filename.

### If Only Ciphertext Was Taken

Assess encryption algorithm/tooling, key protection, KMS permissions, decryption audits, whether keys also leaked, and any alternate plaintext copies. Neither assume "encrypted means no incident" nor assume all contents were automatically read.

### If Plaintext May Have Been Read

Investigation scope may include:

- Signing private keys: which realms, token/assertion types, and recipients still trust them.
- Client secrets: clients, grants, service accounts, and reachable resources.
- Password hashes: algorithms, work factors, weak passwords, and affected user scope.
- OTP secrets: MFA factors and appropriate re-enrollment workflows.
- LDAP/SMTP/IdP credentials: external systems and corresponding privileges.
- Personal data: users, attributes, and accessed records.

Never apply a single blanket action across all groups. Rotating client secrets does not stop forged tokens signed with leaked realm private keys; resetting user passwords does not revoke external credentials; deleting a public backup file does not recall downloaded copies.

### Core Response Actions

1. Block unauthorized access paths and preserve necessary evidence.
2. Audit both backup retrieval rights, decryption rights, and related admin accounts.
3. Determine backup contents, timeframe, and potentially affected systems.
4. Rotate/revoke credentials by category and address trust in compromised keys.
5. Investigate tokens, sessions, logins, and business changes that may have occurred.
6. Update backup, restore, and revocation reconciliation workflows to prevent recurrence.

Preserving incident evidence per procedure never justifies leaving sensitive data in broadly readable locations.

## 11. Retention, Deletion, and Copies Outside Direct Control

Longer retention extends recovery reach over time while multiplying copies containing old data and secrets. Retention should balance recovery objectives and organizational data requirements.

When retention expires, verify deletion scope includes:

- Object versions, snapshots, and cross-region replicas.
- Copies on secondary backup systems.
- Temp files, staging areas, and drill machines.
- Artifacts or attachments created during support cases.
- Encryption keys retained because other backups still require them.

Immutable copies may not be deletable before their lock period expires. When designing, understand this impact on erasure requests and incident handling; never promise instant deletion of every copy.

Destroying backups does not substitute for revoking credentials when exposure is possible. An attacker already holding a private key or secret keeps that capability even after source backup copies are erased.

## 12. Design Example for a Learning Platform

A platform runs Keycloak with a dedicated database, a secret manager holding database passwords, and a key provider using signing keys outside the database.

Backup design must protect three groups rather than just one dump file:

| Group | Protection and recovery dependency |
|---|---|
| Database backups | Encrypted, tamper-resistant storage, restricted read/decrypt rights, consistent restore |
| Configs and secret references | Secure versioning; no inline secrets; ability to recover secret manager access |
| External signing keys | Availability/recovery plan matching key provider; verify signing post-restore |

The backup job writes only to its designated target. Job monitors do not automatically hold decryption rights. Restores run under a dedicated identity in an isolated environment, with auditing on backup retrieval and key usage.

During a drill, the team finds the database restores cleanly yet the provider cannot access the signing key due to missing infrastructure permissions. That result is a recovery failure to fix; never declare completion merely because Keycloak's admin page loads.

In another drill, a backup contains client config predating a secret revocation. The security-change log forces the team to rotate the affected credential before opening service. Consequently, the system never re-accepts the leaked secret.

## 13. Evaluation Criteria for a Secure Backup Process

A trustworthy process needs evidence that:

- Sensitive data present in each copy type is known.
- Data is protected in transit, at rest, and during temporary staging.
- Backup read access and decryption capability are restricted by need.
- Backups cannot easily be deleted/modified alongside the source system.
- Integrity and origin of recovery artifacts can be verified.
- Encryption keys remain available for the entire required recovery window.
- Test restores have verified identity functions and dependencies in an isolated environment.
- Recent credential and privilege revocations are re-applied before serving traffic.
- Retention and cleanup of temporary copies execute under control.

Protecting Keycloak backups means protecting a copy of your trust domain. A design is complete only when it prevents unauthorized reading, preserves recoverability, and avoids re-introducing previously removed secrets and privileges back into the system.
