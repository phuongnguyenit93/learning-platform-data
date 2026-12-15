# Vault Encryption at Rest

Encryption at rest is the encryption of data while it is stored on storage media. In a Privileged Access Management (PAM) credential vault, data requiring protection may include administrative passwords, API credentials, SSH private keys, secret versions, backups, and certain sensitive metadata.

The goal is to reduce the likelihood that someone obtaining a disk, snapshot, database dump, or backup file can immediately read the credentials inside. Achieving that goal requires managing algorithms, key usage, decryption authorization, auxiliary data, and recoverability.

Encrypting stored data does not by itself decide who can retrieve secrets via the vault API. When the vault is running, it or an authorized component may still need to handle plaintext data to issue credentials. Therefore, this lesson places encryption at rest within the overall PAM architecture: least privilege, separation of duties, audit, operations, and incident response.

## 1. Learning Objectives and Three Data States

After this lesson, learners will be able to:

- Distinguish disk encryption, database encryption, and vault application-layer encryption.
- Explain envelope encryption with data encryption keys and key encryption keys.
- Identify which people or components can decrypt and which evidence must be checked.
- Distinguish key version rotation, rewrapping data keys, and re-encrypting secrets.
- Design backup, recovery, and incident handling without confusing encryption with credential revocation.

| Data State | Example in PAM | Related Control Groups |
| --- | --- | --- |
| At rest | Secrets in storage, snapshots, backups | Storage encryption, key management, copy controls |
| In transit | Vault issuing credentials to gateways or workloads | Transport protection, mutual authentication, target verification |
| In use | Secrets processed in memory for usage or issuance | Process isolation, runtime protection, avoiding secrets in logs or dumps |

The three groups complement one another. A protected connection does not prove backups are encrypted; an encrypted disk does not stop an authorized account from calling the API to retrieve secrets.

## 2. Identifying Threats and Protection Boundaries

Before selecting mechanisms, identify what an attacker holds and what privileges they have.

| Scenario | How Can Encryption at Rest Help? | What Still Must Be Controlled |
| --- | --- | --- |
| Lost disk or storage device | Reduces ability to read data if keys are not taken alongside | Key-handling process, device lock state, and other copies |
| Exposed snapshot or database dump | Encryption at an appropriate layer keeps secrets as ciphertext | Whether the snapshot contains keys or key-service access rights |
| Database administrator reads the secrets table | Application encryption can separate table-read access from decryption rights | Privileges on vault application, runtime, and key service |
| Workload account granted overly broad secret reads | Storage encryption does not block valid decryption requests under a bad policy | Issuance policies, workload identity, and least privilege |
| Running vault process is compromised | Attackers can abuse decryption paths or in-memory data | Runtime protection, key-permission limits, detection, and response |
| Key-service admin grants extra decryption rights | Can undermine separation between datastore and keys | Policy change controls, separation of duties, and audit |
| Required key is lost or destroyed | Ciphertext can become unrecoverable | Availability, key retention, and recovery testing |

Having a copy of ciphertext and a wrapped DEK together does not necessarily break protection: the wrapped DEK still requires the appropriate wrapping key to unwrap. Conversely, very strong encryption helps little if the same backup directory also holds a usable decryption key and uncontrolled access instructions.

Distinguish permission to read stored data from permission to use keys. Two components running on two different machines do not prove they have independent authorization boundaries.

## 3. Encryption Layers That Can Be Combined

### 3.1. Disk or Volume Encryption

This layer protects storage device contents under appropriate conditions, such as when a device is detached without unlocking capability. Once a volume is unlocked and the operating system serves access, processes with read rights can still receive plaintext data per their privileges.

Snapshots, backups, or storage replication services may have separate encryption mechanisms and key permissions. Do not infer every copy is protected like the original volume without checking how copies are created and stored.

### 3.2. Database-Layer Encryption

Some systems encrypt data files, transaction logs, or backups at the database layer. This mechanism can protect storage media, yet does not necessarily prevent users with query privileges from retrieving plaintext data.

Verify the exact scope: temporary files, redo or transaction logs, replicas, exports, and backups may follow different paths. A "database encryption enabled" label is insufficient to conclude every data export is ciphertext.

### 3.3. Vault Application-Layer Encryption

The vault encrypts payloads before writing them to storage. When properly designed, someone with read-only database access sees ciphertext instead of credential values.

This layer enables finer-grained boundaries between the application, datastore, and key service. However, it places responsibility on the application or trusted libraries for nonce management, integrity verification, context binding, and error handling.

Do not invent cryptographic algorithms or formats for a vault based solely on learning examples. In implementation, use provided, properly evaluated mechanisms, and verify configuration and operations.

### 3.4. Layers Do Not Replace One Another

A vault may combine volume encryption, database encryption, and application encryption. The value of combining them lies in the boundaries protected, not the count of encryption labels.

For example, application encryption protects secrets in a database dump, while volume encryption adds protection for auxiliary data on the device. If both depend on one admin account that can read data and unlock every key, that concentration of privilege still requires scrutiny.

## 4. Envelope Encryption: Separating Data from Wrapping Keys

Envelope encryption is a model that uses one key to encrypt data and another key to protect that data key. Naming, tier counts, and key-issuance granularity vary by product.

### 4.1. Components

| Component | Role | What Needs Protection |
| --- | --- | --- |
| Plaintext secret | Credential value before encryption or after decryption | Passwords, tokens, private keys |
| Data Encryption Key — DEK | Key encrypting the payload | Key value; may exist briefly in memory depending on architecture |
| Ciphertext | Encrypted payload | Protected against tampering and bound to the right object |
| Key Encryption Key — KEK | Key protecting or wrapping the DEK | Usage permissions, configuration, lifecycle, and recoverability |
| Wrapped DEK | DEK protected by a key-wrapping mechanism | Only unwrapped through permitted paths; still requires integrity and context |
| Key reference or version | Key reference used for operations | Not key material, but must be accurate and metadata may be sensitive |

A KEK may be managed by a Key Management Service (KMS), Hardware Security Module (HSM), or equivalent mechanism. A KMS is a service managing and providing key operations; an HSM provides a hardware boundary for cryptographic operations per its design. The two concepts may relate but are not identical.

In a model where the KEK is non-exportable, protecting or unwrapping a DEK executes inside the key service boundary. Even so, the plaintext DEK may be returned to the vault to encrypt or decrypt payloads if the architecture requires it. Do not conclude all plaintext stays inside the HSM simply because the system uses an HSM.

### 4.2. Reference Write Flow

```mermaid
flowchart LR
    SECRET[Secret to store] --> VAULT[Vault authorized to write]
    VAULT --> ENC[Encrypt payload with DEK]
    DEK[DEK] --> ENC
    DEK --> WRAP[Protect DEK with KEK]
    KMS[KMS or controlled key mechanism] --> WRAP
    ENC --> CT[Ciphertext and authentication data]
    WRAP --> WDEK[Wrapped DEK and key reference]
    CT --> STORE[Storage]
    WDEK --> STORE
```

Logical flow:

1. Authenticate and authorize the subject to write the secret to the target object.
2. Obtain an appropriate DEK per key-issuance design; do not assume every product mints a new DEK per record.
3. Encrypt the payload using a mechanism providing appropriate confidentiality and integrity checking.
4. Protect the DEK using the KEK or corresponding key system.
5. Store ciphertext, data required for decryption, and key reference; never store plaintext DEK alongside ciphertext.
6. Bound the lifetime and scope of plaintext secrets or keys in memory per implementation capabilities.

Some KMS platforms support generating data keys or other operations that alter how this flow executes. Read the product's actual documentation during implementation rather than treating the diagram as a mandatory API.

### 4.3. Reference Read Flow

Before reading, the vault authenticates the user or workload, evaluates object permissions, and logs events per policy. The vault then fetches ciphertext and key metadata, requests DEK unwrapping via an authorized service identity, verifies the data, and only then issues the secret or uses it on the user's behalf.

Decryption permissions in KMS and secret-retrieval permissions in the vault are two distinct layers. A vault service may use the same key permission across many objects while still enforcing policy checks per request. Conversely, restricting vault permissions is insufficient if a subject can grab ciphertext and call KMS directly out-of-band.

## 5. Cryptographic Integrity and Context Binding

### 5.1. Use Appropriate Authenticated Mechanisms

Encryption providing confidentiality alone cannot detect all unauthorized tampering. Modern designs typically employ authenticated encryption, such as a library- and product-supported AEAD scheme.

AEAD can protect payload confidentiality and verify integrity, including authenticated associated data. When verification fails, the system must never release a partial secret or try to parse data as if it were still valid.

With schemes like AES-GCM, a nonce must never be reused with the same key. Nonce generation and management must follow algorithm and library requirements; never use a fixed sample string as an actual value across records.

Designs must account for concurrent writers, restarts, and snapshot restores. If a nonce counter reverts to an earlier state while the key stays the same, the system could repeat nonces. Using random numbers also requires a proper randomness source and correct usage, not an automatic guarantee at every scale.

### 5.2. Additional Authenticated Data

Additional Authenticated Data (AAD) can bind ciphertext to a tenant, object ID, secret version, or intended purpose by design.

For example, ciphertext belonging to a development credential should not be accepted as a production credential just because someone copied a database row. Verification must use trusted context of the request and object; trusting both payload and metadata supplied by the same untrusted source may fail to achieve the binding objective.

AAD is not a secret and is not encrypted merely by being authenticated. Never place passwords or tokens in AAD. Some key services offer encryption context features with specific characteristics; treat them as equivalent to a specific constraint only after verifying how the service uses them.

### 5.3. Integrity Alone Does Not Prevent Replay of Old Versions

A valid old ciphertext can still pass verification if reintroduced into the system. AEAD does not by itself prove it is the latest version or remains permitted for use.

Preventing unauthorized rollback requires version management, state tracking, and an appropriate trusted reference source. If an attacker can restore both data and all version counters from the same old snapshot, a version field inside that snapshot alone is insufficient to detect it.

In PAM, restoring an old credential also does not prove that credential still matches the target system. Secret state stored in the vault and actual target account state must be reconciled.

## 6. Inventorying All Stored Data

Do not restrict assessment scope to the secret column. Sensitive data can appear across many components:

| Location | Risks to Consider |
| --- | --- |
| Primary secret store | Payloads, old versions, soft-deleted records |
| Database logs and replicas | Is data encrypted before entering logs or replication? |
| Snapshots and backups | Encryption mechanism, key references, read permissions, and restore zones |
| Temporary files and export areas | Do plaintext secrets appear in staging, exports, or support tools? |
| Logs, traces, and error messages | Do requests or responses contain passwords, tokens, or keys? |
| Crash dumps, swap, and memory images | Can plaintext data or DEKs be written to devices? |
| Gateway or workload caches | Issued secrets have separate lifecycles and protection requirements |
| Indexes and metadata | Do account names, targets, owners, or paths reveal infrastructure structure? |

A system may encrypt payloads while keeping account names, hostnames, or secret names in plaintext to support search. This does not automatically make the design flawed, but protection scope must be stated accurately and metadata still requires authorization.

Searching encrypted fields may involve trade-offs or additional design. Do not pick deterministic encryption solely for search convenience while ignoring that it can expose equality relationships or data patterns. For this lesson, the goal is recognizing search needs and limits, not building custom cryptography.

While the vault runs, avoid writing plaintext or keys to logs, technical support bundles, and unprotected dumps. Measures such as disabling core dumps, controlling swap, and memory management reduce risk, though one should not promise complete erasure of every memory copy across all runtime environments.

## 7. Managing Key Permissions and Vault Unlock State

### 7.1. Separating Duties by Practical Capability

| Role | Necessary Capability | Privileges Requiring Restriction or Extra Controls |
| --- | --- | --- |
| Storage operations | Maintain datastore, snapshots, backups | Must not inherently hold permission to unwrap all DEKs |
| Vault service | Use keys within scope to serve authorized requests | Must not arbitrarily administer key policies or export KEKs |
| Key administration | Maintain key lifecycle, status, and configuration | Control self-granting decryption, key destruction, or expanding principals |
| PAM policy administration | Manage who can use secrets | Control self-granting read access or bypassing approvals |
| Audit or investigation | Read authorized evidence | Must not modify events or alter keys under review |

Separation of duties must evaluate effective privileges. Someone lacking `decrypt` initially might still have permission to edit a policy to grant themselves that right. Identity systems, platform admin groups, and emergency access workflows also lie within the evaluation boundary.

Constrain the vault service identity to the keys, purposes, and scopes the key service actually enforces. Enforce change control and collect audit logs for sensitive actions such as granting extra rights, changing key references, disabling keys, and requesting key destruction.

### 7.2. Seal, Unseal, and Auto-Unseal

Some vaults have a locked state where they are not yet ready to operate, often described as sealed, along with a corresponding unlock mechanism. Terminology and key models vary by product; do not assume all vaults share the same architecture.

Unsealing or auto-unsealing makes the system able to reach keys needed to operate. It is not identical to granting a user read permission for all secrets. API caller identities and vault policies still require separate evaluation.

When using an external key service for auto-unseal, determine how the vault obtains its platform identity and what happens if that identity is compromised. Do not store a broadly privileged credential right beside the datastore and treat auto-unseal as having solved key protection.

If using multi-party procedures or product-supported threshold schemes, separately manage share holders, storage locations, usage rights, and recovery testing. Do not manually split a key string into text fragments and call it a cryptographic threshold scheme.

### 7.3. KMS or HSM Unavailability

A vault may fail to read or write secrets if it cannot reach required keys. Exact behavior depends on DEK caching, unlock state, and product design.

Do not assume cutting KMS permissions immediately renders all secrets unreadable: a running process might retain DEKs or plaintext in memory. Conversely, systems without key caching may lose service immediately upon key-service disruption.

Predefine operating modes: reject operations that cannot be guaranteed, alert, specify permitted cache scope, and establish emergency procedures. Never fall back to storing plaintext or using a default key when the key service fails.

## 8. Distinguishing Types of Rotation

### 8.1. Four Distinct Changes

| Change | What Changes | What Is Not Automatically Guaranteed |
| --- | --- | --- |
| Target credential rotation | Passwords, tokens, or keys used to authenticate to target systems | Old ciphertexts or storage keys do not automatically vanish |
| KEK version rotation | New wrapping key may be used for new operations | Existing wrapped DEKs may not have moved to the new key |
| Rewrap DEK | Wrapping protecting a DEK with a new KEK | Payload ciphertext may still use the same DEK |
| Rotate DEK and re-encrypt | Payloads are encrypted with a new data key | Previously captured copies, backups, or ciphertexts are not automatically invalidated |

Enabling automatic key rotation in a KMS does not prove all existing ciphertexts have been re-encrypted. Some systems retain old key versions to read old data; others provide dedicated migration operations. Verify the product's actual behavior.

### 8.2. Rewrapping DEKs

In envelope encryption, the same DEK can be protected under a new KEK without decrypting and re-encrypting the entire payload. Depending on key-service capabilities, this step may execute inside the service boundary or require another controlled processing path.

After rewrapping, verify the new wrapped DEK can be unwrapped and remains bound to the right context. Track objects migrated, pending, and failed; avoid updating the key reference before the corresponding wrapped DEK is persisted properly.

Do not destroy an old KEK merely because active datastore records finished migrating. Immutable backups or old snapshots may still hold DEKs wrapped under that KEK.

### 8.3. Rotating DEKs and Re-Encrypting Payloads

Situations requiring DEK replacement include policy-driven key lifecycles or suspected DEK compromise. The process must produce valid new ciphertexts, preserve versions, and handle interruptions safely.

Designs must prevent two writers from updating an object concurrently or retries from overwriting a newer version with stale data. Version checks, atomic updates within system scope, and explicit migration states may be required.

Changing keys does not make an attacker forget decrypted data. If they already obtained ciphertext alongside plaintext DEKs, re-encrypting current data does not protect copies already stolen. Evaluate whether related credentials must be rotated on targets.

### 8.4. Reference Key-Transition Sequence

1. Inventory current records, old versions, replicas, and backups dependent on the old key.
2. Prepare the new key or version along with policies and recovery paths.
3. Test writes, reads, and context checks within an approved scope.
4. Direct new writes to the new configuration per design.
5. Migrate old data via rewrap or re-encryption if objectives require it.
6. Reconcile counts, errors, and decryption capability post-migration.
7. Verify recovery, including copies still within retention windows.
8. Only retire or destroy the old key after confirmed preconditions are met.

Do not treat reading one secret version after migration as proof every copy migrated. Verification depth must match scope and risk.

## 9. Backup, Recovery, and Key Destruction

### 9.1. Backups Require Both Data and Key Access Paths

A backup file may be intact yet unusable if keys are lost, policies are missing, the key-service tenant is wrong, or the service identity cannot be restored.

Recovery profiles should specify:

- Which data, configurations, and cryptographic metadata must be restored together.
- Which key references and key versions serve each backup generation.
- How keys are retained, replicated, or kept available per system capabilities.
- Who is authorized to restore identities, grant key usage rights, and verify outcomes.
- Whether the recovery environment is allowed to connect to real targets or issue secrets.
- How audit trails are preserved throughout recovery.

Exporting a KEK to a file is not always necessary for a recovery plan. For non-exportable keys, rely on availability and recovery features supported by the key service while understanding limits when losing platform accounts or deployment regions.

### 9.2. Test Restores Must Verify Usability

In a suitably isolated environment, verify decrypting a representative dataset using proper policies; test missing-permission cases; reconcile metadata and audit logs. Successful recovery must include the key path, not merely starting the database.

Never automatically connect a vault restored from an old snapshot to production targets to rotate credentials. The snapshot may hold old values while passwords on targets rotated after snapshot time.

Before reopening issuance or automated credential management from a restored instance, reconcile actual target state. Restoring stored data and restoring credential consistency are related but distinct tasks.

### 9.3. Disabling and Destroying Keys

Disabling a key can block certain operations, yet does not equal irreversible key destruction. Destroying a key can render dependent data unrecoverable; impact assessment must include backups and records still under retention.

Cryptographic erasure is meaningful only under matching assumptions: required keys genuinely become unusable and no plaintext copies, DEKs, or other keys remain capable of unlocking the data. Do not call deleting a key reference in a database cryptographic destruction of data.

If one KEK protects data across many objects, destroying that KEK can affect all of them. Key-issuance granularity and dependency structure determine destruction granularity, not the desire to delete a single secret.

## 10. Evidence and Acceptance Testing

An "encryption enabled" indicator is only a starting point. You must demonstrate scope, key usage paths, and recoverability per design.

| Test Area | Required Evidence or Outcome |
| --- | --- |
| Encryption scope | Data diagram showing primary store, logs, replicas, backups, temp files, and plaintext metadata |
| Privilege separation | Subjects with datastore-read only cannot decrypt; effective rights and policy-edit rights reviewed |
| Cryptographic mechanism | Configuration docs and how the product manages nonces, authenticated data, keys, and versions |
| Context accuracy | Data or wrapped DEKs moved to the wrong object are rejected if design commits to that binding |
| Integrity | Ciphertext modified during approved tests is not issued as a valid secret |
| Key-service failure | Behavior on permission loss or disconnect matches design without falling back to plaintext |
| Key transition | Data readable post-transition; failure states and unmigrated records tracked |
| Backup | Both data and key paths restorable in an appropriate environment |
| Auxiliary data | No plaintext secrets or keys in logs, exports, or support tools outside accepted scope |
| Audit | Evidence exists for policy edits, key config changes, decryption errors, and key admin actions |

Tests modifying ciphertext, cutting KMS, or restoring backups can be disruptive. Execute within approved environments and scopes; never corrupt production data to prove a feature.

File-read checks should not create another unmanaged plaintext dump. Favor product-appropriate test methods and tools, protect test data, and document result limitations.

### Audit Must Distinguish Layers

KMS events may show which service identity performed a key operation. They do not necessarily identify the end user requesting a secret or the specific task on a target.

Vault audits must retain correlation to users or workloads, object IDs, secret versions, and appropriate request IDs. Correlate with KMS as practical; caching or batching may eliminate a one-to-one mapping between secret reads and key-service calls.

Do not log plaintext, DEKs, or KEKs in audit records. Even encryption contexts and resource names must be reviewed as they can reveal sensitive information.

## 11. Responding to Suspected Data or Key Exposure

Classify the exposed asset before selecting actions:

| Exposed or Compromised Asset | Questions to Resolve |
| --- | --- |
| Encrypted data copy only | Are keys and decryption rights independent, was encryption used properly, what metadata leaked? |
| Identity capable of calling decrypt | Which keys and ciphertexts could that identity reach; are there caches or issued secrets? |
| DEK | Which payloads used that DEK; were corresponding versions, copies, or backups taken? |
| KEK or key admin privileges | Which DEKs could be unwrapped; were unexpected policies or new keys added? |
| Vault process | Which secrets and keys might have resided in memory or been retrieved through the application? |

Preserve evidence, restrict affected access paths, and coordinate with target system owners. Rotating storage keys may need to accompany target credential revocation or rotation, handling issued tokens, and checking privileged sessions.

Do not immediately destroy keys just to render data unreadable without assessing recovery impacts and evidence-retention needs. Also do not treat revoking KMS permissions as having revoked previously issued secrets.

Conclusions about impact must rest on actual privilege and data scope. Do not assume stolen ciphertext means every secret was read, nor assume encryption means no investigation is needed.

## 12. Scenario: Exposed Credential Vault Snapshot

A team discovers that a vault database snapshot was mistakenly granted read access. The vault uses application encryption with envelope encryption; the snapshot holds ciphertext, wrapped DEKs, and metadata. KEKs are managed via KMS, and the vault service holds an identity authorized to perform key operations.

### Step 1: Determine Scope

The team identifies affected snapshots, timestamps, and privileges of the accessing party. Check whether they held KMS privileges, policy-edit capabilities, or access to the vault service identity, rather than looking solely at snapshot read rights.

If metadata is plaintext, account names and resources may have leaked even if payloads remain undecrypted. Incident scope must reflect that portion too.

### Step 2: Check Decryption Paths

The team cross-checks key policies, privilege changes, and audit logs. An absence of unusual KMS events is evidence to consider, yet insufficient to guarantee nobody obtained plaintext: inspect caches, key copies, application logs, and alternative access paths.

### Step 3: Select Actions Based on Findings

If independent keys and permissions remained protected, the team remediates snapshot permissions, exposed metadata, and related controls. If potential decryption abuse is discovered, the team widens investigation scope and handles target credentials per risk assessment.

Rotating the KEK and rewrapping current data does not erase the stolen snapshot. If that snapshot remains decryptable with an existing old key, evaluate and manage that dependency explicitly.

### Step 4: Verify Recovery Before Irreversible Changes

Before destroying old keys, the team reviews retained backups and tests recovery per plan. For immutable backups that cannot be rewrapped, retaining recoverability may still depend on the old key; disposition decisions must weigh all requirements and have an accountable owner.

The scenario shows encryption at rest provides value when key boundaries are protected, while still requiring verification through permissions, data flows, and operational evidence.

## 13. Common Misconceptions

| Misconception | More Accurate Understanding |
| --- | --- |
| Enabling disk encryption prevents DBAs from reading secrets | Runtime read rights still depend on application and database layers |
| Using an HSM means plaintext never leaves the HSM | Processing scope depends on architecture; vault or consumers may still receive plaintext |
| Rotating KEK version re-encrypts all old data | Distinguish new versions, rewrap, and DEK replacement |
| Authenticated encryption prevents restoring old records | Valid old records may still verify; trusted version management is needed |
| Deleting a secret in the vault makes all copies undecryptable | Backups, old versions, caches, and key copies have separate lifecycles |
| KMS outage guarantees nobody can read secrets | DEKs or plaintext may remain cached or already issued |
| Extracting a backup proves recovery succeeds | Keys, policies, identities, and target-state reconciliation are needed |
| Rotating storage keys changes admin passwords | Target credentials have an independent lifecycle |

## 14. Design Practice Exercise

Design a hypothetical vault storing admin passwords and API credentials, using a datastore separated from the key service.

1. Diagram plaintext, ciphertext, DEK, wrapped DEK, and KEK; mark where plaintext may be processed.
2. Build a permission matrix for storage admin, vault service, key admin, and audit.
3. Specify which encryption layers protect snapshots, logs, backups, and metadata.
4. Describe how ciphertext is bound to tenant, object ID, and version; note anti-replay limits.
5. Plan a KEK rotation and explain which data needs rewrapping versus re-encryption.
6. Explain why an older backup still needs an old key and how to verify recovery.
7. Describe behavior when KMS is disrupted or the service identity loses permissions.
8. Contrast responses when only a snapshot leaks versus when DEKs or decryption paths are compromised.

A design meets requirements when it explains who can read credentials, via which path, and under which conditions. For a PAM credential vault, encryption at rest delivers full value only when key lifecycles, usage rights, and recoverability are managed together.
