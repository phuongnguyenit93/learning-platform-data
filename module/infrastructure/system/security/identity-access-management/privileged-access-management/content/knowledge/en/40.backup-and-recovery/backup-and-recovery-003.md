# Encryption key backup: backing up encryption keys for PAM systems

## 1. Objectives and opening scenario

A Privileged Access Management (PAM) system backed up its database containing credentials, policy configurations, and privileged session recordings. When the primary datacenter failed, operations restored every file, yet the vault still refused to open: the backup contained encrypted data and wrapped data keys, while the key required to unwrap them existed only in the lost domain.

This scenario demonstrates that **backing up encrypted data is insufficient to guarantee data recovery**. The entire key chain, key usage permissions, and associated trust components must be recoverable.

Encryption key backup is the creation and safekeeping of key recovery material using system-supported mechanisms so authorized personnel can restore decryption capability during an incident. That material may be a wrapped key, a protected HSM backup, threshold secret shares, or a provider-managed recovery mechanism. A downloadable key file does not necessarily exist.

After this lesson, learners should be able to:

- Distinguish among data backups, key backups, and system unsealing mechanisms.
- Identify which keys protect credentials, session recordings, and PAM backups.
- Design backups sufficiently independent of the primary failure domain while preserving least privilege.
- Organize recovery with approvals, evidence logging, and credential state reconciliation.
- Prove recoverability through drills rather than relying solely on "backup succeeded" notifications.

## 2. Separating objects before backing up

### 2.1. Data, keys, and key usage permissions

These three objects are tightly coupled yet non-interchangeable:

| Object | PAM example | What must be recovered |
|---|---|---|
| Protected data | Admin passwords, service account secrets, session recordings | Content, versions, and metadata required for interpretation |
| Cryptographic keys | Data encryption keys, key-wrapping keys, backup repository keys | The exact key material or ability to use the exact key |
| Key usage permissions and environment | KMS policies, HSM security domains, workload identities | Authentication and authorization paths functioning in the recovery environment |

Having a key ID without key material makes decryption impossible. Having the key without being able to authenticate to KMS can likewise halt service. Having both yet using the wrong version or wrong encryption context can still fail.

An admin account password stored in the vault is **data to be protected**, not automatically the key used to encrypt the vault. The two types of secrets have separate lifecycles and recovery procedures.

### 2.2. DEK, KEK, and root of trust

In an illustrative envelope encryption model:

- **Data Encryption Key (DEK):** encrypts content, such as a group of credentials or a recording.
- **Key Encryption Key (KEK):** protects the DEK in wrapped form; the KEK may reside in a KMS or HSM.
- **Root of trust:** the component enabling use or recovery of the KEK, depending on architecture. It may involve an HSM security domain, a higher-level key, or a provider management mechanism.

~~~text
Credential / recording
        │ encrypted with
        ▼
       DEK
        │ wrapped with
        ▼
       KEK
        │ protected and used within
        ▼
KMS / HSM / platform trust mechanism
~~~

This is a conceptual model. Do not impose these exact names or layer counts on every PAM product. Some platforms also have barrier keys, unseal keys, recovery keys, and dedicated backup keys.

What must be inventoried is the actual relationship: **what is needed to decrypt what**, and whether that relationship exists in the recovery environment.

### 2.3. Backup, archive, replication, and recovery

| Concept | Primary purpose | Limitation to remember |
|---|---|---|
| Backup | Restore from a saved point | May lack keys or metadata if scope is wrong |
| Key archive | Retain ability to process historical data per policy | Must track which data still depends on each key |
| Replication | Maintain replicas for availability | Can propagate accidental deletions, bad edits, or permission faults |
| Recovery | Re-establish safe data usability | Encompasses keys, data, identities, policies, and verification |

NIST distinguishes key retention needs by key type and how long protected data must remain usable. Backup policies should therefore not treat all keys identically. See [NIST SP 800-57 Part 1 Revision 5](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-57pt1r5.pdf).

A highly available KMS cluster helps survive infrastructure faults, but it does not prove an organization can recover from key deletion or loss of management-account control.

## 3. Inventorying keys by data and dependencies

### 3.1. Start from assets needing recovery

Do not start with "which keys can we export?". Start with the assets:

1. Human administrator account credentials.
2. Service account and automated task secrets.
3. Vault database, configuration, and metadata.
4. Session recordings, transcripts, and audit indices.
5. Backups and archives of PAM itself.
6. Components needed to bootstrap the recovery environment.

For each asset, trace the DEK, the key wrapping the DEK, where keys reside, and the identities authorized to use them.

Illustrative inventory table:

| Asset | Dependent key or mechanism | Metadata to retain | Owner |
|---|---|---|---|
| Credential database | Vault DEK and KEK | Key version, snapshot format, tenant | PAM service owner |
| Session recordings | Recording store key | Object ID, key reference, encryption context | Session operations team |
| Database backup | Backup encryption key, in addition to vault keys | Backup set, algorithm, tool version | Backup team |
| HSM backup | HSM backup mechanism | Security domain, compatibility, quorum | Cryptography admin team |
| Archive store | Historical keys still needed for retained data | Dependent data and retention period | Data owner and audit |

This table contains no key values, passwords, or secret shares. Metadata also requires access control because it can expose infrastructure structure.

### 3.2. Drawing the recovery dependency graph

Suppose:

~~~text
Vault snapshot
  ├─ needs vault KEK-V to unwrap DEK
  └─ resides in backup package needing KEK-B to decrypt

KEK-V
  └─ needs HSM recovery package and custodian quorum

KEK-B
  └─ needs independent KMS and recovery identity

Recovery identity
  └─ needs an authentication method working when primary PAM is down
~~~

If the recovery identity's sole password lives inside the locked vault, the graph has a circular dependency. If the HSM recovery material lives only inside the backup package while KEK-B resides in that same HSM, another circular dependency exists.

Every recovery path must terminate at a root of trust usable when the primary domain is lost. This point may be hardware, sealed documents, or a controlled backup authentication mechanism; it need not be a long-lived, broadly privileged credential.

### 3.3. Do not assume every key can be exported

Some keys cannot be exported outside their cryptographic boundary. In such cases, inspect official platform backup, cloning, or recovery mechanisms.

Do not substitute unsupported attempts to dump keys from memory, capture debug output, or copy internal files. A file that appears to contain a key is not guaranteed to be a recoverable copy, and extracting it may break designed protection boundaries.

For signing keys, authentication keys, or ephemeral session keys, the recovery goal may be issuing new keys, revoking old ones, or preserving verification evidence. Do not infer from data-decryption needs that every private key must be stored forever.

## 4. Threat model for key backups

Key backups are a privileged access path. If protected more weakly than the primary system, attackers can target backups to extract credentials while bypassing PAM approval workflows.

Consider at least five simultaneous scenarios:

| Scenario | Risk | Design measure |
|---|---|---|
| Device or datacenter loss | No keys remain to open data | Keep recovery copies in a separate failure domain |
| Backup account compromise | Theft or deletion of recovery material | Separate read, restore, delete, and key administration rights |
| Insider admin abuse | Uncontrolled self-recovery of vault | Independent approvals, dual control, evidence |
| Ransomware or accidental deletion | Simultaneous loss of data and backups | Backups with tamper/delete protection, independent admin rights |
| Package or manifest substitution | Restoring wrong data, wrong keys, or tampered data | Authenticity, integrity, and provenance checks |

No single location automatically solves all five scenarios. An offline device can still be lost, damaged, or copied. An immutable store still requires protecting whoever can alter policies and manage store encryption keys.

The goal is not merely "having an extra copy". The goal is a backup that remains usable after defined incidents without creating an unchecked bypass for a single individual.

## 5. Protecting keys during backup

### 5.1. Keep keys in protected form

Implementations may include:

- Native HSM backups with cryptographic protection and HSM recovery conditions.
- Key export in wrapped form to a platform-supported target domain.
- KMS-managed replication or service-supported recovery mechanisms.
- Threshold recovery material officially implemented by the product.

Do not treat Base64, QR codes, or file compression as encryption. A file holding a raw key in a directory with restricted read permissions is still a raw key.

Likewise, never invent custom key-wrapping flows with an unverified script. Use platform-supported cryptographic mechanisms and formats, including integrity protection where needed.

### 5.2. Distinguishing package encryption from key wrapping

Encrypting the entire backup package protects the storage medium. Key wrapping protects the key material itself and binds how it can be unlocked. A deployment may require both layers.

For example, a vault backup may contain DEKs wrapped by KEK-V, and the whole package encrypted by KEK-B. Recovery requires both the path to use KEK-B and the path to use KEK-V. Adding protection layers also adds dependencies that must be tested.

Do not collapse all layers into "backup is encrypted" and ignore who can decrypt, from where, and using which identity.

### 5.3. Quorum, dual control, and split knowledge

- **Dual control:** a sensitive action requires participation or approval from multiple people per policy.
- **Split knowledge:** key material is divided so no single share reveals the key.
- **Quorum:** a sufficient number of valid people, devices, or secret shares are needed to perform the action.

These three concepts can be combined, but they are not synonymous. Two people both knowing the full password is an operational control, not split knowledge.

An illustrative 3-of-5 threshold mechanism requires three valid shares to recover. Do not implement this by splitting a key string into five text chunks. [NIST's definition of split knowledge](https://csrc.nist.gov/glossary/term/split_knowledge) emphasizes that individual shares provide no knowledge of the key value.

Verify what mechanisms the product actually supports. Do not assume a product's "recovery keys" can replace an external KMS key or unlock data if the original key is completely lost.

Secret shares must be held in sufficiently independent locations and by sufficiently independent principals. Five shares inside the same password manager or the same safe may fail to provide intended fault tolerance.

### 5.4. Separating permissions by action

A possible authorization model:

| Role | Permitted | Not inherently authorized |
|---|---|---|
| Backup operator | Create and check backups per job | Decrypting all credentials |
| Recovery operator | Execute approved restores in designated environments | Self-approving own requests |
| Key custodian | Perform assigned cryptographic steps | Accessing vault data after restore on their own |
| Approver | Approve purpose, scope, and duration | Holding enough key material to self-recover |
| Auditor | View events, hashes, minutes, and outcomes | Reading actual keys or secrets |

Apply JIT/JEA to recovery privileges where supported: time-bound rights, environment restrictions, and specific actions. Emergency mechanisms must work when primary PAM is down while retaining strong authentication and independent evidence capture.

## 6. Ensuring key backups match data backups

### 6.1. New keys do not automatically decrypt old data

Suppose a vault rotates from KEK-V version 7 to version 8. Depending on the platform, two behaviors may occur:

1. New data uses new DEKs or new wrapping, while older data still depends on version 7.
2. Existing DEKs are re-wrapped with version 8, but prior snapshots still contain version 7 wrapping.

In both cases, historical backups may require the older key. Creating a new key with the same name or alias as the old key does not recreate the same cryptographic value.

Retiring a key from encrypting new data does not automatically mean the key can be deleted. Identify all data, snapshots, and archives that still require that key for decryption.

### 6.2. Building a recovery set

A recovery set is a collection of data, keys, and metadata proven capable of restoring together. This concept avoids randomly pairing "latest database" with "latest key".

Illustrative manifest containing only synthetic data:

~~~yaml
recoverySetId: pam-dr-example-042
environment: production
dataSnapshotId: vault-snapshot-example-042
snapshotFormatVersion: "vendor-format-example"
keyDependencies:
  - purpose: vault-data
    keyReference: "hsm-key-reference-example"
    requiredVersion: "7"
    recoveryArtifactId: "hsm-package-example-017"
  - purpose: backup-package
    keyReference: "kms-key-reference-example"
    requiredVersion: "3"
    recoveryArtifactId: "provider-recovery-reference-example"
encryptionContextReference: "context-manifest-example-042"
integrityManifestReference: "integrity-manifest-example-042"
restoreRunbookVersion: "rb-pam-dr-6"
lastRestoreTestId: "drill-example-021"
~~~

This is not a product configuration schema. Never include keys, secret shares, tokens, passphrases, or credentials in manifests.

Manifests must contain sufficient references to locate dependencies. Recording only a key alias may be insufficient if the alias is repointed to another key. Use stable identifiers and versioning rules matching the platform.

### 6.3. Integrity does not equal authenticity

Hashes detect tampering if a trusted reference value exists. If an attacker can replace both the package and the hash file, comparing those two files does not prove provenance.

Protect manifests and evidence using an appropriate authentication mechanism, such as digital signatures or repositories with controlled permissions and change history. The trust chain verifying the manifest must also be available in the recovery environment.

If encryption uses context or associated data, preserve required values such as tenant, object ID, and usage purpose. Do not arbitrarily alter metadata to "try to make decryption work"; errors may indicate the wrong dataset or substitution.

## 7. Backup creation and safekeeping procedure

### Step 1: Define scenarios and objectives

Specify which faults must be survived: single node loss, site loss, admin account loss, key deletion, or full primary-domain compromise. Each scenario demands a different level of independence.

Set targets:

- **RPO:** acceptable change loss, considering both data and corresponding key accessibility.
- **RTO:** time to re-establish service, including assembling quorum, building environments, restoring keys and data, and verification.

Do not treat file-copy duration as the entirety of RTO.

### Step 2: Prepare scope and permissions

Confirm key types, export/backup policies, target platforms, and operators. Grant exact permissions needed for the job; verify incident identities without pulling credentials from the locked PAM.

Prepare an environment that does not record raw keys in shell history, debug logs, tickets, or session recordings. Evidence should record actions and outcomes, not secret contents.

### Step 3: Create backups via supported mechanisms

Follow verified runbooks and product versions. Create or update manifests linking the data backup to its dependencies.

If rotations or security domain changes occur during backup, use platform consistency mechanisms or coordinated windows. Do not assume two jobs running close together in time are consistent.

### Step 4: Verify and store in an appropriate domain

Confirm artifacts are readable, complete, properly identified, and protected per policy. Transfer to the designated recovery location; record chain of custody when physical devices or materials are involved.

Independence may require evaluating geographic regions, administrative accounts, identity systems, backup-protection keys, and delete privileges. Storing in a different folder on the same host does not create a separate failure domain.

### Step 5: Test usability

Metadata checks or package validation commands are only preliminary steps. Perform restore tests on schedule and after major changes.

Mark a recovery set as usable only after technical procedure criteria are met. Record "backup job succeeded" and "restore verified" separately; never merge the two states into one.

## 8. Controlled recovery of PAM keys and data

### 8.1. Initiating a recovery session

A recovery request should record:

- Incident or drill purpose.
- Recovery set, tenant scope, and permitted data.
- Target environment with matching isolation level.
- Operators, approvers, and key custodians.
- Privilege validity window.
- Evidence storage location and termination criteria.

Determine whether the incident is an availability outage or suspected key compromise. If key compromise is suspected, restoring access does not restore trust; coordinate with incident response and plan migration to new keys.

### 8.2. Building a clean environment and checking compatibility

Prepare KMS/HSM, software versions, security domains, and authentication paths per runbook. An artifact created on one appliance is not automatically restorable onto every appliance of the same vendor or every version.

Network-isolate the recovery vault before opening data. Disable or block automated tasks capable of impacting live systems, such as rotation, discovery, connectors, and workload credential issuance.

If a backup is suspected of tampering, verify provenance and trust state before importing into the target environment.

### 8.3. Restoring in dependency order

Illustrative order:

~~~text
Independent approval and authentication
  → KMS/HSM trust foundation
  → backup key usability
  → package decryption
  → vault key usability
  → data opening and verification
  → credential, policy, and audit reconciliation
  → decision to return service online
~~~

Actual order is dictated by the dependency graph and product. Never export raw keys solely to make the workflow easier.

Key custodians participate in their required steps; never pass secret shares over chat so one operator can collect and retain them long-term. Revoke temporary privileges upon completion.

### 8.4. Verifying both cryptography and business function

Tests should prove:

1. The recovery set opens at the exact expected version.
2. Sample objects across multiple data groups and supported key generations decrypt properly.
3. Decryption fails when permissions are deliberately omitted or wrong context is used in designed negative tests.
4. Tenant policies and secret-read restrictions remain enforced.
5. Recovery actions and post-recovery accesses are audited.
6. Related recordings and metadata remain cross-referenceable.

Use synthetic data whenever possible. If real data checks are necessary, limit samples, viewers, outputs, and retention per approval.

Do not check only the PAM login page: a working UI can coexist with decryption failures for a credential group or historical recordings.

### 8.5. Reconciling credentials after opening the vault

An old snapshot may contain passwords prior to the most recent rotation, while target systems already use the new password. Successful decryption only proves the vault can read stored values.

Before reconnecting connectors and automation:

- Identify which accounts rotated after the snapshot timestamp.
- Reconcile via supported procedures with login-attempt limits to avoid account lockouts.
- Check revoked accounts, ownership changes, and recently updated policies.
- Preserve historical evidence, then plan appropriate reconciliation or rotation.

A vault restored from a snapshot must not automatically regain production-impacting rights merely because decryption succeeded.

## 9. Rotation, compromise, and key destruction

### 9.1. After rotation

Every key change must answer:

- Which data uses the new version?
- Which data or snapshots still require the old version?
- Do recovery artifacts already cover the new version?
- Do recovery permissions or runbooks change?
- Has the latest drill tested the new path?

Destroy old keys only after proving no data still depends on them, or under an approved data-destruction decision. Key retention must track data needs, not just the most recent backup schedule.

### 9.2. When key compromise is suspected

Restoring a key from backup does not make that key secret again. Assess potentially affected data scope and timeframe, distributed key copies, and at-risk credentials.

Depending on the compromised layer, it may be necessary to re-wrap DEKs, re-encrypt data with new DEKs, and rotate credentials on target systems. Re-wrapping DEKs does not undo prior extraction of DEKs or plaintext by an adversary.

Retain evidence and historical datasets per incident-response decisions. Do not immediately delete old keys when doing so could destroy forensic or needed recovery capability.

### 9.3. At end of retention

Destruction workflows must cover primary keys, wrapped copies, HSM artifacts, offline copies, and associated secret shares. If any valid recovery path remains, declaring "the key is destroyed" may be inaccurate.

Conversely, do not assume deleting an alias or a single local copy performs cryptographic erasure. Understand actual deletion mechanisms, remaining copies, and platform recovery capabilities.

Destruction requires authority, evidence, and cross-checks confirming which data is authorized to lose decryptability.

## 10. Drills and evidence for audit

### 10.1. Drill scenario suite

| Test | What to prove | Illustrative pass criterion |
|---|---|---|
| Primary site loss | Recovery path does not depend on that site | Sample data opens in DR environment within RTO |
| Primary IdP or PAM down | Recovery identity remains usable | Strong authentication and independent audit work |
| One custodian absent | Quorum is feasible in practice | Sufficient valid participants/shares within target time |
| Restore pre-rotation snapshot | Historical keys are preserved | Retained versions decrypt accurately |
| Tampered package | Checks detect modification | Blocked before untrusted data is used |
| Missing key or denied permission | Errors are classified and handled | Exact dependency identified without arbitrary privilege widening |
| Software or HSM upgrade | Backups remain compatible | Test restore passes on designated target config |
| Vault opens but secrets stale | Business validation works | Discrepancies caught before enabling automation |

Drill frequency depends on organizational risk, changes, and operational requirements. Changes to KMS/HSM, seal mechanisms, recovery identities, or backup formats are concrete triggers to re-test.

### 10.2. Evidence to retain

A useful drill report documents the recovery set, artifact IDs, tool versions, target environment, approvers, timestamps, key-usage events, and per-check results.

Never put plaintext credentials, raw keys, full secret shares, or screenshots containing tokens in reports. For decryption tests, record checks on synthetic data or managed expected digests instead of secret contents.

Metrics to monitor include:

- Percentage of in-retention recovery sets that have undergone restore testing.
- Actual duration of each stage, especially assembling quorum and re-establishing authentication.
- Number of dependencies lacking an independent recovery path.
- Number of historical keys that cannot be reconciled against dependent data.
- Production changes occurring after the latest drill.

A "100% backup job success" rate cannot replace these metrics.

## 11. Design example and exercise

### 11.1. Example: recovering PAM after losing the primary domain

An organization operates a production vault at site A. The vault uses an HSM for its root key layer, while backup packages are encrypted via KMS. The recording store has a separate key lifecycle. The requirement is recovery at site B when site A is unusable.

Illustrative design:

1. Vault and recording snapshots have separate manifests linked into a recovery set.
2. HSM recovery artifacts are stored outside site A using tested mechanisms and compatibility.
3. Quorum materials are distributed to custodians in locations aligned with the incident scenario.
4. Access paths for backup encryption keys and DR identities do not exist solely inside production PAM.
5. Backup-reader roles do not automatically hold key-recovery and secret-read rights.
6. The DR environment is isolated with connectors blocked before opening snapshots.
7. Drills test new data, older snapshots, and historical recordings.
8. Credential rotations occurring after the snapshot are reconciled before reconnecting live systems.

The design passes only when tests prove dependencies function. Buying additional HSMs or storing extra copies does not by itself create this evidence.

### 11.2. Analysis exercise

Current state:

- Vault database is backed up nightly.
- Wrapped DEKs reside inside the snapshot.
- The KEK resides in the KMS of the same infrastructure account.
- Permissions to delete backups and delete the KEK are held by the same admin group.
- DR account credentials exist only inside the vault.
- Operations tested restoring the database but did not unlock credentials.
- Since the last test, the KEK was rotated.

Propose an improvement plan and a drill with pass criteria.

Solution direction:

- Add key-version inventorying and identify which snapshots still require older keys.
- Establish a controlled independent DR authentication path to break the circular vault dependency.
- Separate privileges and failure domains for the compromised-admin scenario; test actual KMS recovery mechanisms.
- Bind data, metadata, and key artifacts into a recovery set.
- Restore into an isolated environment, test decryption, and run negative permission checks.
- Reconcile rotated credentials; keep connectors off until state is verified.
- Record actual RPO/RTO, key-usage evidence, and remaining remediation items.

This cannot be solved simply by increasing database backup frequency.

## 12. Common mistakes and how to recognize them

| Mistake | Symptom | Remediation |
|---|---|---|
| Have ciphertext but lack root key | File restore passes, opening vault fails | Inventory full key chain and recovery paths |
| Retain only current key | Old snapshots fail to decrypt | Manage versions according to retained data |
| Store everything in one admin domain | Single account can delete both data and keys | Design permissions and copies by failure domain |
| Misunderstand recovery keys | Sufficient recovery shares exist yet external KMS is missing | Read exact product mechanism and test dependency loss |
| Use hashes without trusted origin | Package and hash are altered yet still show "PASS" | Protect authenticity of manifests and artifacts |
| Expose keys in evidence | Tickets, logs, or recordings contain secrets | Record only required metadata and outcomes |
| Quorum exists only on paper | Cannot assemble enough people within RTO | Drill with absences and manage personnel turnover |
| Connect old vault to production too soon | Automated rotation causes account failures | Isolate and reconcile before enabling integrations |
| Test only happy paths | Wrong tenant or wrong privilege never tested | Add controlled denial tests |
| Destroy keys while data still needs them | Archive files exist yet become unreadable | Cross-check dependencies and approve before destruction |

## 13. Key takeaways

Encryption key backup in PAM is about ensuring a **controlled path to restore decryption capability**, not simply copying a secret file. That path must cover data, key versions, cryptographic context, identities, policies, and roots of trust.

A design is acceptable when proven that: the recovery set is accurate and complete, failure domains are addressed, recovery privileges are restricted, no key material is exposed during execution, and data unlocks in an appropriate drill. For PAM, add credential and permission reconciliation before returning the service to production.

### References

- [NIST SP 800-57 Part 1 Revision 5 — Recommendation for Key Management: General](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-57pt1r5.pdf): lifecycle principles and protection of key material.
- [NIST CSRC Glossary — Split knowledge](https://csrc.nist.gov/glossary/term/split_knowledge): distinguishing secret sharing from splitting character strings or mere multi-person approval.
