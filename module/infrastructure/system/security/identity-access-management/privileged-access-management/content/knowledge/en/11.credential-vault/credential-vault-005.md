# Vault Key Hierarchy: Key Tiering for Protecting Credentials in PAM

## 1. What Problem Does a Key Hierarchy Solve?

In Privileged Access Management (PAM), a vault can store administrative passwords, private keys, service account tokens, and many other sensitive credentials. These data must be protected during storage, backup, version transitions, and recovery.

A **vault key hierarchy** is the organization of cryptographic keys by role and protection relationship. Instead of using one key for all data and all operations, a system may use data encryption keys, keys protecting those keys, and a higher-level protection mechanism.

A hierarchical model clarifies:

1. Which key directly protects credentials.
2. Which key protects other keys.
3. Which component is authorized to use each key.
4. What rotation at each tier changes.
5. Which keys and versions are needed for recovery.
6. The blast radius if a key is compromised or lost.

For example, rotating a key that protects DEKs may only require rewrapping the DEKs rather than re-encrypting all credentials. Conversely, if a DEK itself is compromised, changing only the outer wrapping layer does not make the old DEK secret again.

Names such as master key, root key, barrier key, or unseal key depend on the product. This lesson uses logical roles and does not assume every vault has the same number of tiers or identical terminology.

## 2. Distinguishing Credentials, Encryption Keys, and Access Rights

| Object | Role | Example |
|---|---|---|
| Stored credential | Secret data used to authenticate to external systems | Database administrator account password |
| Data Encryption Key — DEK | Key directly encrypting data | Key protecting an object or group of objects |
| Key Encryption Key — KEK | Key protecting other keys | Key wrapping DEKs within a scope |
| Higher-level protection mechanism | Protects or enables use of lower-tier keys | Key inside KMS/HSM per architecture |
| Vault admin credential | Authenticates or authorizes access to the vault | Administrator token or certificate |
| KMS access credential | Allows a workload to request key operations | Service identity authorized to call unwrap |
| Shares or recovery material | Supports unlocking or recovery actions per design | Secret-sharing fragments or recovery information |
| TLS key | Protects and authenticates transport channels | Vault endpoint private key |

An SSH private key stored as a secret in the vault does not become a DEK. A token with vault administrative privileges is also not necessarily a cryptographic key used to decrypt data.

Similarly, administrative rights over a key object in KMS do not implicitly grant permission to read all secrets. However, someone able to edit key policies or grant decryption rights may wield major indirect impact. Assess the practical capabilities of each role.

Key hierarchy and permission hierarchy are related but distinct structures:

~~~text
Key hierarchy:
  Which key protects which data or which key?

Permission hierarchy:
  Which subject may request which operation on which object?
~~~

Both must be designed properly. Strong cryptography does not compensate for overly broad secret-read permissions.

## 3. Envelope Encryption Model

**Envelope encryption** is a model that uses one key to encrypt data and protects the data key using another key.

Logical flow:

~~~text
Credential + DEK
  → encrypt data
  → credential ciphertext.

DEK + KEK
  → wrap or encrypt key via appropriate mechanism
  → wrapped DEK.

Store:
  ciphertext + wrapped DEK + necessary metadata.
~~~

On read:

~~~text
Authenticate and authorize request
  → identify appropriate KEK and version
  → unwrap DEK
  → decrypt and verify data
  → return or use credential per policy.
~~~

Plaintext DEKs should not be stored alongside ciphertext as an ordinary field. Storing a wrapped DEK with ciphertext does not undermine encryption, provided the KEK, wrapping mechanism, and usage rights are properly protected.

A two-tier model may look like:

~~~mermaid
flowchart TD
    I["Authorized vault identity"] -->|Requests key operation| K["KEK in KMS or key management mechanism"]
    K -->|Protects| W["Wrapped DEK"]
    W -->|Unwrap when conditions met| D["DEK within required processing scope"]
    D -->|Encrypt or decrypt| C["Credential ciphertext"]
    P["Secret access policy"] --> A["Vault decision"]
    A --> I
~~~

Another architecture may add tiers:

~~~text
Higher-level protection key
  → Management-domain or tenant KEK
  → Object- or scope-level DEK
  → credential data.
~~~

Adding tiers improves partitioning and lifecycle control, but also increases dependencies, metadata, and recovery complexity. More tiers do not automatically mean better security.

## 4. Choosing Scope for DEKs and KEKs

### 4.1. DEK Scope Shapes Blast Radius

DEKs may be issued per object, version, dataset, or storage unit depending on architecture.

| Scoping Approach | Potential Benefit | Trade-off |
|---|---|---|
| One DEK for a large scope | Fewer key objects and management operations | A compromised DEK can impact large amounts of data |
| Per-object DEK | Narrower impact and tighter lifecycle control | More keys and metadata |
| Per-data-version DEK | Separates lifecycles across versions | Higher history and backup management overhead |
| Per-data-group DEK | Balanced for deployment needs | Must clearly understand group boundaries and usage rights |

Do not infer blast radius from key length. A cryptographically strong DEK used across the entire vault still carries a massive blast radius if compromised.

### 4.2. KEK Scope Must Accompany Usage Permissions

KEKs can be separated by environment, tenant, or sensitivity domain. However, if one service identity holds permission to unwrap with every KEK and read every ciphertext, operational boundaries remain wide.

Examine simultaneously:

- The scope of data protected by each KEK.
- Which identities are permitted to use the KEK.
- Access to wrapped DEKs and ciphertexts.
- Rights to modify policies, aliases, or key configurations.
- Ability to separate backups and recovery.

Separating key names while keeping all privileges in one account does not achieve isolation equivalent to independent administrative domains.

### 4.3. Keys for Different Purposes Must Be Managed Separately

Do not arbitrarily reuse the same key material for encrypting credentials, signing audit logs, authenticating communications, and other purposes.

If a design uses key derivation, it must employ standard mechanisms, purpose separation, and proper cryptographic review. Never invent child-key derivation by concatenating or hashing strings intuitively.

This lesson focuses on the responsibilities of each tier, not implementing custom cryptographic algorithms.

## 5. Role of KMS, HSM, and Higher-Level Protection Layers

### 5.1. KMS and HSM Are Not Synonymous

A KMS is a system providing key management and key usage functions as a service. An HSM is a hardware component protecting keys and executing supported operations.

A KMS may rely on an HSM underneath, yet the two concepts are not interchangeable. Key exportability, backups, replication, operation restrictions, and recovery depend on implementation.

Determine:

- Where top-level keys are generated and held.
- Whether keys are exportable.
- Which identities can request decrypt, unwrap, or equivalent operations.
- Who has rights to disable, alter policies, or request deletion.
- Under which scenarios the vault depends on connectivity to the key service.

### 5.2. Non-Exportable Does Not Mean Unabusable

A key that disallows exporting plaintext material can still be used for decryption if the calling subject has sufficient privileges.

If an attacker compromises the vault identity, reads wrapped DEKs, and is allowed to invoke unwrap, non-exportability of the KEK does not eliminate data exposure.

Protect key material, key-usage APIs, workload identities, and ciphertext access paths alike.

### 5.3. Key Protection Does Not Eliminate Plaintext in the Usage Path

The vault may need to handle plaintext DEKs or credentials in memory to serve requests. Some architectures keep part of the operations inside hardware or another service, yet one should not infer all plaintext always stays inside an HSM.

Evaluate processes, memory, diagnostic dumps, agents, and mechanisms returning secrets to users or workloads. A key hierarchy protects stored data and key lifecycles; it does not stop abuse of a legitimate read or a compromised process.

## 6. Unseal, Recovery, and Quorum

### 6.1. Unsealing Is an Architecture-Dependent Function

A vault may have a locked or sealed state in which it cannot yet use keys needed for certain data operations.

Unsealing may rely on split secret shares, an external key service, or another mechanism. Do not assume unseal keys are DEKs or administrator login passwords.

Answer:

- Which material is reconstructed or unlocked for use?
- Which component holds the material after unlocking?
- Does losing KMS affect startup, failover, or every read?
- Which operations still function while the vault remains sealed?

Answers vary by product and deployment mode.

### 6.2. Recovery Shares Are Not Copies of Credentials

In secret-sharing models, a threshold of shares can reconstruct a secret per the designed algorithm. An illustrative model might require three of five shares; that is not a universal default for every vault.

Quorums distribute responsibility only when shares are managed by independent actors or control domains. Keeping all shares under a single storage account undermines separation goals.

Multi-person approval for an operation is also not inherently equivalent to cryptographic secret sharing. Know which type of control the system actually enforces.

### 6.3. Recovery Does Not Inherently Replace a Lost KMS Key

Some recovery material may enable specific administrative or recovery actions without providing the ability to decrypt data if an external wrapping key is lost.

Therefore, never conclude "we have recovery shares, so KMS key lifecycle protection is unnecessary." Understand precisely what recovery can and cannot restore.

## 7. Metadata, Versioning, and Context Binding

### 7.1. A Record Needs More Than Ciphertext

A logical structure might include:

~~~yaml
encrypted_record:
  object_id: secret-payment-service
  tenant_id: tenant-payments
  payload_version: payload-v8
  crypto_profile: approved-aead-profile
  ciphertext_reference: encrypted-payload-008
  nonce_reference: payload-nonce-008
  dek_id: dek-object-008
  wrapped_dek_reference: wrapped-dek-008
  wrapping_key_id: kek-payments
  wrapping_key_version: key-version-3
  envelope_generation: 12
~~~

Values are illustrative only, not product syntax or directly runnable structures. Nonces must be stored or reconstructed per design mechanics, not left as unresolvable labels.

Metadata must suffice to pick the right mechanism, key, and version on read or restore. It can also contain sensitive system-structure information and must be protected accordingly.

### 7.2. Aliases Are Not Always Version Identifiers

An alias may point to a new key after rotation. Storing only an alias and always resolving its current target may prevent the system from locating the key needed for older records.

Retain identifiers or decryption information as required by the key service's mechanics. Some services embed version metadata inside the blob; other designs require separate metadata. Never assume all providers behave identically.

### 7.3. Binding Context with Appropriate Mechanisms

Authenticated encryption, such as a properly implemented AEAD scheme, protects confidentiality and detects tampering within the authenticated scope.

Associated data can bind data to tenant, object ID, or payload version. Associated data is authenticated rather than encrypted by the mechanism itself, so do not put secrets there expecting concealment.

Context must be checked against the request's trusted source. Trusting metadata that an attacker can alter alongside the record means adding `tenant_id` alone does not create complete tenant control.

Distinguish payload version from wrapping version. Rewrapping a KEK does not necessarily alter payload content; avoid arbitrarily binding mutable metadata into the same context and breaking migration capability.

## 8. Write and Read Flows for a Credential

### 8.1. Reference Write Flow

1. Authenticate the subject and verify write permission on the right object.
2. Determine tenant, object, and policy scope from trusted context.
3. Generate or retrieve a DEK per approved design.
4. Encrypt payload using supported libraries and crypto profiles.
5. Enforce nonce, context, and usage-limit requirements of the mechanism.
6. Wrap the DEK with the right KEK and version.
7. Persist ciphertext, wrapped DEK, and metadata consistently.
8. Log the outcome event without secrets or plaintext keys.

Never replace key generation with memorable passwords or values derived from account names. Use cryptographic random generators and appropriate platform key management.

### 8.2. Reference Read Flow

~~~text
Request to read or use credential
  → verify identity and PAM permissions
  → select right record within authorized scope
  → check metadata and version
  → request unwrap using vault service permissions
  → decrypt and verify integrity
  → return or use secret per policy
  → record event and outcome.
~~~

If integrity verification fails, never return partial plaintext or bypass checks to salvage data. Classify metadata, key, data, or deployment errors and handle per procedure.

### 8.3. Nonce Limits and Key Usage Are Part of Design

Certain encryption schemes forbid reusing a nonce under the same key. Violations can break security even when a strong algorithm is selected.

Consequently, manage nonce generation, usage counts, and data/counter recovery scenarios. Do not treat nonces as secrets to hide; correctness of nonce usage under the scheme is what matters.

Never rewrite algorithms or invent custom cryptographic formats when properly evaluated, supported components exist.

## 9. Three Types of Rotation Commonly Confused

| Change | What Is Changed | Data That May Need Processing |
|---|---|---|
| Target credential rotation | Passwords, tokens, login keys, or related identities | Update target, vault, and consumers |
| DEK rotation | Key directly encrypting payloads | Decrypt and re-encrypt data with new DEK |
| KEK rotation | Key protecting DEKs or lower keys | May rewrap lower-tier keys, depending on design |
| Higher-layer protection rotation | Underlying key or protection mechanism | May only update wrapping of intermediate keys |

### 9.1. Credential Rotation Is Not Vault Encryption Key Rotation

Changing an administrative account password may create a new payload in the vault. It does not prove the KEK rotated.

Conversely, rotating a DEK or KEK does not automatically change administrative passwords on databases, servers, or network devices.

These two lifecycles must be tracked separately because they address different risks.

### 9.2. Rewrap Differs from Re-Encrypt

**Rewrap** replaces the wrapping layer of a DEK or lower-tier key. Both the payload and the DEK itself may remain unchanged.

**Re-encrypt payload** decrypts and re-encrypts data with the appropriate configuration, typically when replacing a DEK or changing cryptographic format. This operation must respect the mechanism's nonce and context rules.

~~~text
Before:
  KEK-v1 protects DEK-A
  DEK-A protects payload-P.

Rewrap:
  KEK-v2 protects the same DEK-A
  DEK-A still protects the same payload-P.

Rotate DEK:
  Appropriate KEK protects DEK-B
  DEK-B protects a new ciphertext of payload.
~~~

If the key service supports changing wrapping without exposing plaintext key material outside its boundary, leverage that capability per design. Do not assume every KMS or every migration path supports it.

### 9.3. Creating a New Key Version Does Not Prove Data Has Migrated

An automated rotation mechanism may generate a new version for future operations while keeping old keys readable for old data. That does not automatically mean all wrapped DEKs or ciphertexts have transitioned.

Distinguish:

~~~text
New key created
  ≠ new key used for writes
  ≠ old data migrated
  ≠ backups no longer need old key
  ≠ old key safe to delete.
~~~

Metrics and rotation evidence must state explicitly which step is being confirmed.

## 10. Controlled KEK or DEK Transitions

### 10.1. Preparation Phase

Before transitioning, inventory:

- Objects currently using each version.
- Retained payload versions.
- Related backups, replicas, and recovery environments.
- Usage permissions for old and new keys.
- Metadata formats, contexts, and readability.
- Recovery options if partial operations fail.
- Writers that may continue creating records.

Do not count current records only. Version histories or snapshots may still depend on the old key.

### 10.2. Supporting Reads and Writes During Transition

A transition flow might be:

~~~text
Prepare new key
  → verify permissions and usability
  → write new records using new version
  → keep reading still-valid versions
  → migrate old data incrementally
  → reconcile results
  → handle old key lifecycle.
~~~

Permitting reads with old keys must have clear purpose and scope. There is no need to let every workload use every version just because a migration is underway.

### 10.3. Handling Concurrent Writes

A rewrap task might read an old record just as another task updates the credential.

If the migration task overwrites without checking versions, it could restore stale metadata or clobber valid updates.

Generation checks, compare-and-swap mechanisms, or appropriate storage transactions may be needed:

~~~text
Read envelope generation g
  → produce migrated representation
  → publish only if record remains at generation g
  → if changed, re-read and re-evaluate.
~~~

This is a logical requirement. Atomicity of one database operation does not turn the entire KMS flow into a cross-system distributed transaction.

### 10.4. On Timeouts or Process Interruption

Determine which step a task reached: new wrap not yet created, created but unsaved, or saved but unverified.

Retries must rely on identifiers and state, avoiding blind overwrites. Retain enough state to identify records using old keys, failed migrations, or objects lacking a valid decryption path.

A job finishing does not equate to migration completing across the entire scope.

### 10.5. Rollback Is Not Just Pointing the Alias Back to the Old Key

Once writers use the new key, newly written data may require the new key to read. Pointing an alias back to the old key does not reverse already-written data and can render recent records unreadable.

Recovery plans must remain able to process newly generated versions or migrate via verified mechanisms. Never delete the new key simply to revert configuration to pre-migration state.

## 11. When Can a Key Be Retired or Destroyed?

### 11.1. Logical Lifecycle

A management model may distinguish:

~~~text
Prepared
  → active for new writes
  → read-only or restricted recovery only
  → retired once dependencies end
  → destroyed per approved process.
~~~

These are logical states, not exact state names of a specific provider.

Separate the decision to stop writing with a key from disallowing decryption and from destroying key material. Each decision affects recoverability differently.

### 11.2. Verify Dependencies Before Destruction

An old key may still be required for:

- Unmigrated records.
- Retained credential history.
- Backups or recovery copies.
- Data in standby environments.
- Audit records or other data if architecture uses the key there.
- Incomplete migration tasks.

Do not treat zero active records as sufficient proof of zero dependencies.

### 11.3. Conditional Crypto-Erasure

Destroying required keys can render encrypted data undecryptable under the corresponding model. Effectiveness depends on no usable key copies or plaintext remaining.

Evaluate exports, caches, memory, backups, recovery materials, and parties that already retrieved data. Never promise that destroying a KEK object erases every secret copy previously returned to users.

This is an operation capable of irreversible data loss. Responsibility, scope, and evidence must match actual lifecycle decisions.

## 12. Backup and Recovery Across the Full Dependency Chain

### 12.1. Backing Up Ciphertext Alone Is Insufficient

Restoring an object may require:

~~~text
Ciphertext
  + wrapped DEK
  + valid metadata and context
  + key or service authorized to unwrap
  + required identity and permissions
  + software understanding the format
  + related operational dependencies.
~~~

Losing any link can render a backup unusable even when the backup file itself is intact.

A KEK copy is likewise insufficient without corresponding metadata or wrapped DEKs. Recovery must test the full read path.

### 12.2. Recovery in Controlled Environments

Test backups using approved data and scopes while keeping access to recovery environments tight.

Do not open all KMS permissions or disable tenant-binding checks just to get a drill working. If the recovery environment has a different identity, design appropriate permissions and context.

Results must prove the specific backup can be decrypted and used within scope, not merely downloaded from storage.

### 12.3. Non-Exportable Keys Need Matching Recovery Plans

If key material cannot be exported, plaintext copies cannot be created via routine processes. Plans may rely on recovery, replication, or availability features supported by the key system.

Verify limitations of the chosen plan: shared failure zones, shared admin rights, deleted configurations, or disabled keys can create common points of failure.

Never assume recovery shares can always replace a lost KMS key.

### 12.4. Restoring the Vault Does Not Roll Back Target Credentials

An old snapshot may hold old service account passwords while target systems rotated multiple times since.

Post-restore, reconcile credentials, versions, and consumers by design. Key hierarchy enables reading backed-up data; it does not prove credentials inside that data remain valid on external systems.

## 13. Separation of Duties and Privileged Key Access

A responsibility model might include:

| Role | Assignable Responsibilities | Privileges Requiring Special Review |
|---|---|---|
| Vault application | Use keys within scope to serve data | Unwrap capabilities and cross-tenant access |
| Key policy manager | Administer subject and operation scopes | Ability to self-grant decryption permissions |
| Vault operator | Maintain service and configurations | Access to processes, memory, plugins, and service identity |
| Backup manager | Back up and restore data | Combining ciphertext with key-usage rights |
| Recovery principals | Execute recovery per authority | Recovery material or unlock privileges |
| Audit or monitoring | Inspect key changes and usage | Read evidence without needing plaintext secrets |

Role separation must be checked against effective permissions. If someone can edit policy to self-grant decrypt, hiding a secret-read button in the UI does not ensure they cannot reach data.

JIT can apply to sensitive operational rights and restrict admin tasks as needed. Enforcement must live in IAM, KMS, vault runtime platforms, or related layers; role names do not create restrictions by themselves.

Key governance and KMS access credentials also belong to PAM scope. They require owners, lifecycles, usage evidence, and response plans.

## 14. Auditing and Monitoring Key Hierarchy

### 14.1. Meaningful Events

Consider collecting per system capabilities:

- Key creation, version changes, and state transitions.
- Policy, grant, or alias changes.
- Wrap, unwrap, decrypt, or equivalent operation requests.
- Authentication, authorization, or context-binding failures.
- Migration starts, progress, and outcomes.
- Usage of recovery or unseal material.
- Disabling, destruction requests, and destruction results.
- Changes to workload identities using keys.

Never record raw DEKs, KEKs, private keys, or plaintext credentials in events. Nor copy full encrypted payloads into logs just for correlation IDs.

### 14.2. Linking Key Events to PAM Decisions

A KMS unwrap allowance does not prove an end user was permitted to read a secret. It may simply reflect a call by a broadly scoped vault service identity.

Correlate using appropriate identifiers:

~~~text
Requesting user or workload
  → effective PAM policy
  → secret object and version
  → vault service key operation
  → read or usage outcome
  → target session or activity if applicable.
~~~

Some key-caching models mean multiple secret reads do not produce corresponding KMS calls. Never use unwrap counts as secret-read counts unless architecture guarantees that correspondence.

### 14.3. Transition and Lifecycle Evidence

Reports should distinguish keys created, actively used for writes, data migrated, and remaining dependencies.

Useful metrics include objects per version, migration errors, indeterminate records, backup dependencies on old keys, and sensitive permission changes.

Never mark rotation complete merely when a new key version is created.

## 15. Failure Scenarios and Control Limits

### 15.1. Scenario Matrix

| Scenario | Potential Impact | What to Verify |
|---|---|---|
| KMS or HSM unavailable | Cannot unseal, unwrap, or write new data | At which moments the vault must call the key service |
| Vault identity permissions revoked | New key operations denied | Whether keys or plaintext remain cached |
| KEK disabled | May lose ability to decrypt dependent objects | Which versions and copies still rely on that KEK |
| KEK destroyed | Potential unrecoverable data loss | Whether valid recovery mechanisms or materials exist |
| Wrapped DEK or metadata corrupted | Cannot select key or verification fails | Error scope and ability to recover from intact copies |
| Alias points to wrong key | New flows fail or use wrong configuration | Actual version and metadata stored in records |
| Migration halts partway | Multiple versions coexist | Per-group record status and resumability |
| Valid old record reintroduced | Stale data may be accepted | Whether current-version tracking mechanism is trustworthy |

### 15.2. Integrity Does Not Guarantee Freshness

A previously valid ciphertext can still pass cryptographic verification. If an attacker replaces the current record with an entire old envelope, AEAD does not inherently know it is a data replay.

Version management, current-state tracking, and anti-rollback mechanisms suited to the threat model are required. A version field inside the same dataset an attacker can swap wholesale is insufficient to prove freshness.

Never equate "valid authentication tag" with "this is the current credential the organization intends to use."

### 15.3. Caching Changes Revocation Effectiveness

If DEKs or lower keys reside in memory, disabling a KEK in KMS may not immediately block all decryptions in a running vault.

Know what data is cached, TTLs, invalidation methods, and behavior on policy changes. Also control secret access decisions directly rather than relying solely on KMS callbacks.

Once a credential has been returned to a user or workload, revoking KEK usage rights does not invalidate that copy at the target. Credentials and sessions must be handled through their own lifecycles.

### 15.4. Inability to Decrypt Does Not Prove Non-Exposure

A destroyed key may prevent the organization from reading data. That does not prove an adversary never captured plaintext or a key copy beforehand.

Availability, confidentiality, and integrity are separate objectives to assess during response.

## 16. Responding to Suspected Key Compromise

### 16.1. Determine Affected Tier and Conditions

Clarify:

- Was DEK material, KEK material, or only an API access credential exposed?
- Could the actor use the key without exporting it, or did they capture key material?
- Which ciphertexts, wrapped DEKs, and backups may have been taken?
- Which data scope did the key protect?
- Were any policies or trust configurations modified?
- Where could plaintext credentials have been read or used?

Impact scope depends on both keys and accessible data and privileges. Never assume all objects were read, nor treat missing logs as certainty of no exposure.

### 16.2. If a DEK Is Compromised

Examine the data protected by that DEK, copies, and related access activity.

Rotating the DEK and re-encrypting data protects future stored copies. It does not invalidate known plaintext or old ciphertexts an adversary can decrypt with the old DEK.

If the data includes usable passwords or tokens, handle target credentials per incident scope.

### 16.3. If a KEK or Unwrap Privilege Is Abused

Restrict access paths, remediate compromised identities, verify policies, and evaluate which DEKs may have been unwrapped.

**Rewrapping under a new KEK does not revoke decryption capability for old copies** when an adversary already holds the old KEK and corresponding wrapped DEKs. For potentially exposed DEKs, evaluate DEK replacement and handling affected data or credentials.

If the issue lies in an identity authorized to call KMS, rotating the KEK version while leaving the compromised privilege intact may not close the abuse path.

### 16.4. Restoring a Trusted State

Actions may include isolating components, revoking permissions, restoring configurations, generating keys in a trusted environment, and migrating data within identified scopes.

Preserve evidence before and during handling, verify recovery dependencies, and limit disruption. Never destroy old keys reflexively if doing so risks losing data or evidence without achieving security goals.

Incident closure requires verifying key state, permissions, data, target credentials, and active sessions. A single successful rotation job cannot replace those checks.

## 17. End-to-End Scenario: Transitioning KEK for a Production Domain

### 17.1. Context

A vault manages credentials for payment services in a production domain. The assumed model uses:

~~~text
KEK payments-v1
  → per-object DEKs
  → credential payloads.

Backups hold:
  ciphertext + wrapped DEK + metadata.
~~~

The organization wants to transition to `payments-v2` for key lifecycle hygiene. In this scenario, there is no evidence the old KEK was compromised.

### 17.2. Transition Plan

The deployment team identifies current records, retained versions, and backups still depending on `payments-v1`.

The new key is prepared with properly scoped permissions. Writers begin using the new version per configuration, while the read path continues handling still-permitted versions.

A rewrap task transitions DEK wrapping. Payloads do not change merely because the KEK changed. Updates check generation numbers to avoid overwriting credentials concurrently rotated by another task.

### 17.3. Mid-Task Timeout

A request to create a new wrap times out. The system must not assume all objects remained unchanged or all finished transitioning.

The task reconciles published records, generation values, and readability under proper permissions. When retrying, it acts on verified state rather than blindly overwriting metadata.

Progress reports distinguish:

- Objects using the new version.
- Objects still using the old version.
- Objects with errors or indeterminate status.
- Backups still requiring the old key.

### 17.4. Acceptance

Current-data transition can be accepted once that scope is thoroughly verified and no indeterminate states remain.

However, `payments-v1` must not yet be destroyed if backups or history still need it. Usage permissions for the old key can be restricted to recovery purposes consistent with mechanisms and policy.

A restore test must follow the exact dependency chain of the chosen backup. Reading current data successfully does not prove every backup remains restorable.

### 17.5. If the Old Key Is Later Found Compromised

Incident assessment must incorporate the possibility an adversary held old wrapped DEKs. Never treat the earlier rewrap as proof all historical data is safe.

Evaluate potentially exposed DEKs, captured ciphertexts, still-valid credentials, and target usage. Response scope may extend beyond routine KEK rotation.

## 18. Verifying Design and Operability

| Verification Group | Expected Observation |
|---|---|
| Authorization | Unauthorized subjects cannot read or use secrets |
| Partitioning | An identity of one scope cannot unwrap keys outside approved scope |
| Metadata and context | Swapped objects or mismatched contexts are rejected |
| Integrity | Tampered data is not returned as valid plaintext |
| Versioning | Correct record is read per actual identifier and version |
| KEK rotation | Distinguishes key creation, key usage, and data migration |
| DEK rotation | New ciphertexts generated properly and remain readable |
| Concurrent writes | Migration does not overwrite valid updates |
| Timeouts | Partial states can be identified and resumed |
| KMS loss | Startup, write, and read behavior match design |
| Caching | Impact of policy edits or revocations is understood and measured |
| Backup | Restorable with right keys, metadata, and permissions |
| Key destruction | Dependency scope verified before decision |
| Audit | Correlates subject, policy, object, and key operations |

Destructive checks need not run on production data. Drills must match defined scope and objectives.

Never build a custom-crypto demo and treat it as proof of a secure vault deployment. What requires verification are the actual mechanisms, effective permissions, and operational chains in use.

## 19. Common Mistakes

| Mistake | Consequence | Remediation |
|---|---|---|
| Calling every secret a master key | Confuses admin rights, credentials, and crypto material | Describe by concrete role and object |
| One key serving all purposes | Huge blast radius, hard lifecycle management | Separate purposes and scopes by design |
| Assuming an HSM eliminates vault-process controls | Misses decrypt abuse or plaintext in memory | Protect APIs, workloads, and usage flows |
| Treating new key version creation as complete rotation | Old data still depends on old keys | Track new writes, migrations, and dependencies |
| Treating rewrap as DEK rotation | Fails to remediate compromised DEKs | Distinguish wrapping layers from payload keys |
| Treating KEK rotation as target password rotation | Compromised credentials remain usable | Manage credential lifecycles separately |
| Storing only aliases | Cannot find right versions on read or restore | Retain info per actual decryption mechanism |
| Assuming AEAD stops all replays | Valid old envelopes may be accepted | Track current state and version authoritatively |
| Treating KMS revocation as instant invalidation of all copies | Caches or exported credentials remain usable | Address caches, policies, credentials, and sessions |
| Assuming backup ciphertext guarantees recovery | Missing keys, metadata, or permissions | Verify the entire recovery chain |
| Assuming recovery shares replace any lost key | Misunderstands recovery capability | Verify exact recovery scope |
| Destroying old keys based solely on active records | Backups or history become unreadable | Fully inventory all dependencies |
| Logging raw keys for easy debugging | Creates another key-material leak path | Log identifiers and necessary metadata only |
| Separating KEKs while one account holds all permissions | Admin boundaries remain overly broad | Evaluate effective permissions and control domains |

## 20. Applied Exercise

A vault uses per-object DEKs and a KEK in a key service. After creating `KEK-v2`, the operations team switches the alias to the new version and wants to delete `KEK-v1`.

Current situation:

~~~text
Some wrapped DEKs still use KEK-v1.
Last month's backup contains old envelopes.
The vault caches DEKs in memory.
The vault identity has unwrap permissions on both versions.
Some users exported administrative passwords previously.
~~~

Answer:

1. What did switching the alias prove, and what did it not prove?
2. Does rewrapping require changing administrative passwords on targets?
3. Which data could deleting `KEK-v1` affect?
4. Does disabling `KEK-v1` immediately block all reads in the running vault?
5. If `KEK-v1` was compromised alongside old wrapped DEKs, is rewrapping enough?
6. What evidence is required before retiring the old version?
7. Can people who already know a password still use it after KEK rotation?

Analysis guide:

- Switching an alias updates key-selection configuration per the mechanism; it does not prove old data migrated.
- Rewrapping addresses DEK protection; target passwords have an independent lifecycle.
- Current data, history, and backups may still depend on the old version.
- Caching can alter revocation timing relative to expectations, so understand the actual read path.
- Adversaries holding old keys and envelopes can still decrypt corresponding copies; evaluate DEK replacement and credential handling.
- Evidence must cover records, backups, permissions, caches, and in-scope recoverability.
- Rotating vault encryption keys does not invalidate known passwords on target systems.

## 21. Key Takeaways

A vault key hierarchy divides responsibilities among data-protecting keys, key-protecting keys, and higher-level protection mechanisms. The model's value lies in blast radius control, usage rights, verifiable transitions, and tested recovery.

Rewrapping, DEK replacement, credential rotation, unsealing, and recovery are distinct operations. Each has its own purpose and limits.

When evaluating a design, trace a credential from ciphertext through metadata, wrapped DEK, upper-tier keys, authorized identities, and recovery paths. Only by knowing the entire dependency chain can you make properly scoped decisions about rotation, revocation, or key destruction.
