# PAM with HSM

## 1. Objectives and context

A Privileged Access Management (PAM) system typically holds high-value secrets: administrative passwords, service account credentials, SSH keys, or automation tokens. If an attacker obtains a copy of the vault database along with sufficient key material to decrypt it, the blast radius can spread across many other systems.

A Hardware Security Module (HSM) provides a dedicated boundary to generate, store, and use cryptographic keys. When properly integrated, PAM can rely on an HSM to protect critical keys rather than keeping all key material in configuration files, disks, or long-lived memory on the PAM server.

However, placing keys in an HSM does not replace privileged access control. PAM must still manage identities, approvals, access durations, credential rotation, and audit evidence. The HSM protects cryptographic operations; PAM decides who may do what, with which resources, and under what circumstances.

After this lesson, learners should be able to explain:

- How PAM and HSM protect different objects.
- How envelope encryption protects credentials in a vault.
- Why non-exportable keys can still be abused.
- How to separate PAM administration, HSM administration, and recovery material management.
- How to design rotation, redundancy, auditing, and responses when the HSM is unavailable.

This lesson uses a product-neutral illustrative architecture. Login mechanisms, per-key permissions, protocols, and actual backup capabilities must be verified against the deployed HSM and PAM systems.

## 2. Distinguishing three types of objects to protect

Before selecting an integration approach, distinguish target credentials, vault encryption keys, and credentials allowing PAM to use the HSM.

| Object | Example | Role |
| --- | --- | --- |
| Target system credential | DBA password, SSH key, service account password | Allows access or operations on the target system |
| Vault data protection key | Data Encryption Key — DEK | Encrypts credential contents stored in the vault |
| DEK protection key | Key Encryption Key — KEK | Wraps or unwraps DEKs; may be held in the HSM |
| HSM access identity | Certificate, application credential, partition permission | Allows PAM components to invoke authorized HSM operations |
| Administrative and recovery material | Smartcards, shares, devices, or credentials per HSM design | Administers, recovers, or activates sensitive operations |

A database credential does not automatically become an HSM key just because PAM uses an HSM. In the common model, the credential remains vault data; the HSM protects the key used to decrypt that data.

Similarly, credentials used to log in to the HSM are not target system administrative credentials. The two groups need separate owners, lifecycles, and revocation policies.

A common design mistake is tightly protecting the KEK while storing the HSM application credential in a file readable by every PAM administrator. In that case, exporting the KEK may be blocked, yet using the KEK to unwrap data can still be abused.

## 3. What does an HSM add to PAM?

### 3.1. Key protection boundary

An HSM can be configured so that keys are generated and used inside the device boundary, while restricting or prohibiting plaintext key export. These attributes must be configured and verified per key type; do not infer them merely from "the key is in the HSM."

The main benefit is reducing the ability to directly copy key material from application servers, database copies, or ordinary backups.

That is different from guaranteeing no one can ask the HSM to decrypt. A valid but compromised identity can still invoke the operations it is authorized for.

### 3.2. Operation control and role separation

Depending on system capabilities, an HSM can enforce administrative roles, key usage rights, partition boundaries, or multi-party participation for certain operations.

Check specifically:

- Who can create, import, destroy, back up, or restore keys?
- Who can use keys to encrypt, decrypt, wrap, or unwrap?
- Do permissions apply at the device, partition, account, or individual key object level?
- Which operations genuinely require multiple people and which are still performed automatically by an application?
- What logs are generated for each group of operations?

Do not assume every HSM provides granular per-key permissions or that every decryption operation has dual control.

### 3.3. The HSM does not provide full PAM policy

An HSM does not inherently know about change tickets, manager approvals, JIT durations, or administrative session purposes.

If PAM lets an invalid request reach the decryption component, the HSM typically only sees an application calling a cryptographic operation under an authorized identity.

Therefore, controls such as least privilege, JIT/JEA, approval verification, and session monitoring must still be enforced in PAM and related layers.

## 4. Threat model and protection limits

An HSM integration cannot be evaluated solely by asking "is the key in hardware?" One must start from attacker behaviors.

| Scenario | How HSM can help | Controls still needed |
| --- | --- | --- |
| Stolen vault database copy | Limits offline decryption if the copy lacks permissions or unlock material | Protect backups, metadata, keys, and copies outside the vault |
| PAM server disk read | Reduces chance of extracting plaintext KEK if properly held in HSM | Protect application credentials, configuration, and HSM access permissions |
| PAM runtime compromise | Reduces KEK export, but does not prevent all decryption calls under PAM's identity | Least privilege, network segmentation, monitoring, node isolation, application controls |
| Abuse of administrative privilege | Can separate roles and require multiple parties for some operations | Separation of duties, permission reviews, and independent evidence |
| Making the HSM unavailable | Not an automatic security benefit; vault may stop serving | Redundancy, capacity planning, recovery drills, and fail closed |

Three key conclusions:

1. Inability to export a key does not mean inability to use the key illegitimately.
2. Ciphertext safe at rest does not mean plaintext is safe during use.
3. An HSM tightens key protection while adding a critical availability dependency.

In PAM, many operations require plaintext or a usable form of credential at some point. The HSM does not eliminate the need to protect memory, connectors, logs, and transport paths at that moment.

## 5. Illustrative architecture: envelope encryption for the vault

Envelope encryption separates data encryption keys from key-wrapping keys.

- A DEK encrypts a secret or a group of data per design.
- A KEK protects the DEK.
- The vault stores the secret ciphertext, the wrapped DEK, and required metadata.
- In this lesson's model, the KEK is generated and kept in the HSM under a non-plaintext-exportable policy.

Relationship diagram:

~~~text
User / workload
          |
          v
PAM: authentication, approval, JIT, authorization check
          |
          v
Vault component / cryptographic service
          |                          |
          | read or write            | authenticate with application identity
          v                          v
Vault data store                   HSM
- secret ciphertext               - KEK and key versions
- wrapped DEK                     - key usage policy
- cryptographic metadata          - allowed wrap / unwrap operations
          |
          v
Connector or PAM session to target system
~~~

This is a functional diagram; each box need not be a separate server.

### 5.1. Flow to write a credential

A simplified flow may include:

1. PAM verifies permission to add or modify the credential.
2. The cryptographic component generates a DEK using a suitable cryptographic random source.
3. The credential is encrypted using authenticated encryption.
4. The DEK is wrapped with the KEK in the HSM via a supported mechanism.
5. The vault persists the ciphertext, wrapped DEK, and related metadata in a consistent transaction.
6. The processing component clears plaintext and temporary key material after completion.

In this model, the DEK may temporarily reside in application memory. If security requirements prohibit that, a different architecture capable of performing required operations inside the cryptographic boundary is needed. One cannot call the model above "every key always stays inside the HSM."

### 5.2. Flow to use a credential

~~~text
Valid request
  -> PAM verifies identity + policy + approval + duration
  -> read secret ciphertext and metadata
  -> verify key reference is within permitted scope
  -> request HSM to unwrap DEK
  -> decrypt and verify secret integrity
  -> use via connector or dispense per policy
  -> end usage, revoke, or rotate when needed
  -> write evidence with sensitive data removed
~~~

If ciphertext authentication fails, do not continue using partially decrypted data or attempt to "read provisionally" unauthenticated.

The HSM should not be used as an arbitrary decryption oracle accepting any key ID or ciphertext sent by a client. The PAM component must validate the legitimate record and permitted key scope itself.

### 5.3. The HSM need not process the entire payload

Calling the HSM for every byte of vault data can impose unnecessary performance limits. Envelope encryption keeps key protection operations in the HSM while data is processed by an appropriate application component.

In exchange, the DEK lifecycle in application memory must be protected. This decision must be documented in the threat model rather than generically stating "the vault is encrypted by HSM."

## 6. Designing metadata and context binding

A cryptographic record needs enough information to determine how to decrypt properly, without containing secrets in plaintext.

Conceptual example:

~~~yaml
record_id: cred-example-0042
tenant_id: tenant-example
secret_version: 7
crypto_format_version: 1
encryption_profile: approved-aead-profile
key_reference: pam-prod-vault-kek
key_version: 12
wrapped_dek: <opaque-bytes>
nonce: <nonce-or-iv-required-by-profile>
ciphertext: <opaque-bytes>
authentication_tag: <tag-if-stored-separately>
~~~

This is an illustrative structure, not a production-ready schema or configuration.

Design decisions that must be specified:

- Which fields are authenticated alongside the ciphertext?
- Is metadata encoding consistent and unambiguous?
- Can a wrapped DEK from record A be attached to record B?
- Can a key reference be swapped to force the application to call a different key?
- How is unauthorized restoration of an older secret version prevented?

Authenticated encryption and Additional Authenticated Data (AAD) can bind ciphertext to context such as tenant, record ID, and version. AAD must be deterministically reproducible; it is authenticated, not kept secret by the AAD mechanism itself.

Do not arbitrarily put every mutable metadata field into AAD. If key version or wrapped DEK changes during a rewrap process, the design must determine which parts are bound by which mechanism and how integrity is updated. Changing an already-authenticated field may require regenerating authentication data, not just editing YAML or database rows.

Authenticated encryption also does not solve rollback by itself: an older but valid ciphertext can still pass cryptographic verification. Rollback prevention requires trusted version state and dedicated verification policies.

## 7. Choosing how to connect PAM to the HSM

Common integration types include:

| Integration type | Meaning | Points to verify |
| --- | --- | --- |
| Provider or cryptographic library | PAM uses an interface like PKCS#11 or a runtime-appropriate provider | Supported mechanisms, session management, compatibility, and error handling |
| Intermediary cryptographic service | PAM calls a service responsible for accessing the HSM | Service becomes a trust boundary; needs authentication, authorization, and auditing |
| HSM-backed key management service | PAM uses a service's key management API | HSM boundary, usage permissions, admin permissions, backups, and party responsibilities |

A service using an HSM underneath does not mean PAM directly manages that HSM. Distinguish permissions on the service API from permissions on the underlying hardware and keys.

Interfaces like PKCS#11 describe how applications interact with cryptographic objects and operations; they do not inherently provide PAM approval policies. Similarly, protocol support does not mean a product automatically supports all desired integration flows.

When evaluating a specific connection, answer:

1. How does PAM authenticate the HSM or cryptographic service?
2. How does the HSM or service authenticate the PAM component?
3. Which keys and operations is that identity allowed to use?
4. How can a single PAM node's permission be revoked while other nodes keep operating?
5. How are connection errors, authentication errors, and cryptographic errors distinguished?
6. When misconfigured, does the system fail safely or fall back to another decryption path?

For network-attached HSMs, protect the transport channel using supported integration mechanisms. Even with local providers, access to processes, libraries, devices, and related credentials must be controlled.

## 8. Application identity and the bootstrap problem

PAM needs a valid way to identify itself before asking the HSM to unwrap keys. You cannot break the startup loop by storing the sole HSM credential inside the very vault that needs that credential to open.

A bootstrap design must clearly define:

- Which identity is issued to each PAM node or workload.
- How initial identity issuance and valid node verification occur.
- Where startup credentials are stored or how they are delivered.
- Least-privilege permissions of the identity after connecting.
- How to replace, revoke, and recover the identity when a node is lost.

Depending on environment capabilities, you can use workload identities, certificates issued through a trusted workflow, or a credential provisioning mechanism protected outside the vault. There is no single option right for every HSM.

Practices to avoid include using an untraceable shared credential for the entire cluster, placing credentials in repositories, passing them via observable command lines, or letting them appear in startup logs.

Distinguish two events:

- Rotating HSM access credentials: changing how an application proves its identity or access rights.
- Rotating the KEK: changing the key protecting vault DEKs.

These two events may be coordinated in a plan, yet they are not synonymous. Rotating an HSM credential also does not automatically invalidate active sessions; verify actual behavior and terminate sessions or isolate nodes when needed.

## 9. Separation of duties and dual control

Someone may administer PAM infrastructure without implicitly having the ability to open every secret, alter policies, and erase usage trails.

Illustrative role matrix:

| Role | Responsibility | Permissions to restrict |
| --- | --- | --- |
| PAM policy administrator | Configure approval flows and access scopes | Cannot self-approve or grant read access to the entire vault |
| PAM runtime identity | Execute cryptographic operations to serve valid requests | Cannot administer or destroy KEKs |
| HSM administrator | Administer HSM configuration, accounts, and platform | Does not implicitly have permission to read PAM credentials |
| Key custodian | Participate in designated key lifecycle operations | Cannot simultaneously hold all recovery material and operational privileges |
| Auditor | Cross-check policies, key operations, and PAM activities | No permission to decrypt or alter evidence |

This is a role-separation target. Check whether the product actually enforces this separation or merely creates differently named accounts with overlapping effective permissions.

Dual control requires two or more people to participate in an operation. An M-of-N quorum mechanism is one implementation, requiring at least M shares out of N total shares to perform the designed operation.

Do not infer that having a quorum for key recovery means every runtime decryption request needs a quorum. Nor should you blindly put humans in front of every unwrap call; that could make system operation unfeasible.

Points commonly worth considering for multi-party involvement include initializing root administrative authority, recovering key material, destroying critical keys, or making broad-impact policy changes. Actual scope must be validated and rehearsed.

## 10. Key and credential lifecycle

### 10.1. Creating and activating keys

Every KEK needs an owner, purpose, environment, data scope, permitted mechanisms, export policy, and recovery plan.

Avoid sharing one key across production, test, and development. Separating environments limits the impact of leaked credentials, misconfigurations, and accidental deletions.

Before activating a key for real data:

1. Create the key under a controlled procedure.
2. Record stable identifiers and versions.
3. Verify permissions of the runtime identity and administrative roles.
4. Test wrap, unwrap, and unauthorized-access denial on test data.
5. Verify redundancy or recovery capability per design.
6. Only then allow creating production records with the key.

### 10.2. Rotating the KEK

In envelope encryption, rotating a KEK can often be accomplished by rewrapping DEKs. This does not necessarily require decrypting and re-encrypting all credentials, if the cryptographic format and supported mechanisms allow.

A workflow may include:

1. Generate a new KEK version.
2. Direct new records to use the new version.
3. Retain ability to read older versions during an approved transition period.
4. Rewrap each DEK to the new KEK in controlled batches.
5. Verify post-transition integrity and readability.
6. Update metadata consistently, with checkpoints and safe retry capability.
7. Inventory active data, history, and backups still dependent on the old key.
8. Retire or destroy the old key per verified policy.

Rewrap may be supported directly within the cryptographic boundary or require another processing flow. If DEKs must enter application memory, record that difference in the protection design.

Do not delete the old wrapped DEK before the new record is successfully written and verified. For concurrently updated data, appropriate version control or transactions are needed so a newly rotated secret is not overwritten.

### 10.3. Rotating DEKs and rotating target credentials

Three distinct operations must be managed separately:

| Operation | Which data changes? | Not automatically guaranteed |
| --- | --- | --- |
| Rotate KEK | Wrapping key and possibly wrapped DEKs | Target credential changed |
| Rotate DEK | Data encryption key and related ciphertexts | Target credential changed |
| Rotate target credential | Password, token, or key accepted by target system | Vault protection key changed |

If an administrative password has been exposed, merely rewrapping the DEK does not invalidate that password. You must rotate the credential on the target system and handle related sessions, tokens, or access mechanisms as appropriate.

### 10.4. Retiring and destroying keys

Irreversible key destruction can render data still dependent on that key unreadable. Before destroying, verify dependencies of active data, historical records, backups, and recovery environments.

Do not claim that destroying a key has erased all data if copies of the key, plaintext, exports, or other decryption paths still exist. The effectiveness of cryptographic erasure depends on the entire data and key lifecycle.

## 11. Availability, performance, and caching

### 11.1. The HSM is a serving-path dependency

If unwrapping DEKs sits on the credential access path, HSM failures can disrupt administrative sessions, automated applications, and incident response workflows.

The design must distinguish:

- HSM or cryptographic service unavailable.
- Network failure between PAM and HSM.
- Application credential expired or revoked.
- Key reference nonexistent or unauthorized.
- Session, queue, or throughput limits reached.
- Invalid ciphertext or metadata.

Not every error should be retried. Authentication failures, authorization errors, or integrity check failures require different handling from a transient network error.

Retries must have limits and backoff; if every node retries aggressively together, a minor blip can become prolonged overload.

### 11.2. Measuring performance with real flows

Useful metrics include unwrap latency, end-to-end vault access latency, error counts by cause, active sessions, and queue depth.

Do not take an HSM's advertised throughput as PAM's actual throughput. Results also depend on cryptographic mechanisms, calls per request, network paths, providers, session pooling, and application behavior.

Test peak load periods as well: simultaneous startup of many nodes, applications fetching credentials en masse, or failover to backup resources.

### 11.3. Caching DEKs is a risk decision

Caching DEKs can reduce HSM calls but extends how long key material resides in application memory.

If caching is permitted, define:

- Which data is cached and for how long at maximum.
- Process, node, and tenant boundaries.
- Cache invalidation conditions upon permission revocation or version changes.
- Behavior when a node is isolated or the HSM is unavailable.
- Guarantees and limits of the runtime regarding memory erasure.

In runtimes with garbage collectors or multiple native layers, do not promise every plaintext copy is erased immediately merely by nulling a variable.

Revoking HSM access rights does not automatically erase DEKs already cached on a compromised node. Response plans must include isolating or stopping the node and considering rotating target credentials based on exposure scope.

## 12. Fail closed and emergency access

Fail closed means the system denies operations requiring cryptography when mandatory conditions cannot be fulfilled properly. An example is denying decryption if the HSM is unavailable and no clearly designed, controlled fallback exists.

Do not automatically create a "software fallback key" on disk to bypass HSM connection errors. If a backup path exists, that path is part of the key protection model and must be evaluated equally with the primary path.

Break-glass must also solve the startup problem:

> When PAM or the HSM is down, where does the operations team get permissions to fix the system?

An emergency access mechanism may need to sit outside the failing dependency chain. The design must specify who can activate it, how it is approved, duration, where evidence is logged, and how it is revoked after use.

Emergency access should not implicitly allow exporting the KEK or disabling all audit layers. Depending on the architecture, this might be a separately managed target system recovery credential rather than a shortcut opening the entire vault.

After a break-glass event, reconcile actual activity, close emergency permissions, and rotate involved credentials when policy or exposure levels require.

## 13. Backup and recovery

Backing up the PAM database does not guarantee recoverability if keys or key access permissions are lost.

A recovery plan must cover:

- Vault data, historical records, and cryptographic metadata.
- Keys or key recovery mechanisms per the HSM used.
- Permissions, roles, and policies needed to use keys.
- Connection configuration and ability to recover application identities.
- Material required for quorum if that mechanism is used.
- Format versions and compatibility of integrated components.

HSM backups do not implicitly mean plaintext key export. Depending on design, backup material may be protected and restorable only within a specific scope or procedure.

Distinguish replication for high availability from backups: if accidental destruction or bad changes replicate to standby components, synchronous replicas do not necessarily allow rolling back to a pre-incident state.

A recovery drill should demonstrate:

1. Restoring data in an isolated environment.
2. Restoring or accessing the exact required keys and versions.
3. Issuing the proper runtime identity without using overly broad administrative permissions.
4. Reading records across multiple key versions.
5. Rejecting tampered records or unauthorized requests.
6. Recording sufficient evidence of participants, timestamps, and outcomes.
7. Measuring actual RTO and RPO on recovered data.

Do not use target times written in documentation as proof of meeting RTO. Accessibility of quorum material, certificate reissuance workflows, and compatibility can all lengthen recovery times.

## 14. Audit and evidence correlation

PAM needs to know which request was approved and which credential was used. The HSM or cryptographic service provides evidence of key operations to the extent supported by its audit mechanism.

Both data sources should be linked in a chain:

~~~text
Ticket / approval
      -> PAM request
      -> policy decision
      -> vault operation
      -> key operation
      -> connector or admin session
      -> termination and revocation / rotation
~~~

Useful fields include:

| Field | Purpose |
| --- | --- |
| Synchronized timestamp | Correlate event sequences |
| Request ID or correlation ID | Link processing layers when supported |
| Requester identity and runtime identity | Distinguish business principal from the application calling the HSM |
| Record identifier and secret version | Identify accessed data without logging plaintext |
| Key reference, key version, operation type | Identify cryptographic dependencies |
| Standardized outcome and error codes | Investigate successes, denials, and errors |
| Policy or approval reference | Prove conditions permitting access |

Not every HSM records PAM request IDs or audits every individual cryptographic operation separately. If the HSM layer lacks support, intermediary service logging and correlation via runtime identity, time, key, and operation type may be necessary. Document attribution limits, avoiding claims of per-secret traceability if evidence is insufficient.

Do not log passwords, tokens, PINs, plaintext DEKs, recovery material, or credential contents. Even wrapped DEKs and ciphertexts should not be logged arbitrarily, as that creates additional sensitive data copies and storage dependencies.

Notable alerts include unexpected unwrap spikes outside normal call paths, new runtime identities appearing, key usage permission changes, key destruction attempts, or consecutive authentication failures.

Metrics and logs must suffice for investigation without leaking secrets during incident handling.

## 15. Incident response

### 15.1. Loss of application credential to access the HSM

Sequence to consider:

1. Identify potentially abused identities, nodes, keys, and operations.
2. Revoke or restrict the compromised identity, isolating nodes as needed.
3. Handle active sessions and cached material.
4. Cross-check PAM, HSM, and infrastructure logs within the affected window.
5. Reissue a clean runtime identity following the bootstrap procedure.
6. Rotate target credentials at risk of having been decrypted.
7. Assess whether to replace vault protection keys based on evidence and the threat model.

Rotating only the KEK does not invalidate plaintext copies already obtained by an attacker. Nor can credentials be deemed safe solely because the KEK was not exported from the HSM.

### 15.2. Accidental destruction or loss of key access

First distinguish whether the key is truly gone, permissions changed, the key reference is wrong, or connectivity failed. These scenarios carry different levels of recoverability.

Halt further destructive actions, preserve evidence, and execute rehearsed recovery procedures. Do not create a new key with the same name expecting to decrypt the old key's data: identical names do not generate identical key material.

### 15.3. Suspected abuse of HSM administrative privileges

Inspect changes to accounts, permissions, policies, backups, restores, key creation, and key destruction across available audit logs.

Separate evidence from the suspected system, use independent response roles, and verify continued trustworthiness of the environment. Decisions to rekey, restore, or rebuild the platform must rest on incident scope, not merely on a message that "the HSM is still operational."

## 16. Enterprise deployment example

An enterprise runs a PAM cluster serving production database administration and issuing credentials for several automated workloads.

The initial design stored the vault database and unlock material in the same administrative domain. The HSM integration goal is to reduce offline decryption risk if backups are lost and separate key administration from application administration.

Illustrative solution:

- Production KEKs are generated within an HSM scope dedicated to production.
- The vault uses DEKs to encrypt credentials; the HSM protects DEKs under envelope encryption.
- Each PAM node has an individually revocable identity.
- The runtime identity may use only required keys and mechanisms.
- Permission changes and key recovery involve participants independent of PAM administration.
- Vault backups and key recovery material are protected under separate procedures.
- PAM validates approvals before invoking unwrap and credential usage flows.
- Key operations and administrative sessions are correlated via appropriate evidence.

A DBA request approved for 30 minutes does not mean the HSM itself grants the DBA 30 minutes of permission. PAM enforces the access window, while PAM's runtime identity performs required cryptographic operations.

If a PAM node is compromised, the enterprise revokes the node's identity and isolates that node. It must then assess decrypted secrets, caches, and open sessions; revoking HSM identity is only one part of the response.

If the HSM loses connectivity, PAM denies operations that cannot proceed safely, fails over to backup resources as designed, and uses break-glass only via controlled procedures. Do not automatically place plaintext keys onto nodes to keep the service running.

## 17. Integration acceptance testing

The following tests should run using test data, within authorized scope, with a recovery plan. These are integration design tests, not instructions to run destructive actions in production.

| Test scenario | Outcome to prove |
| --- | --- |
| Copy database without HSM usage permission | Secrets cannot be read from the data copy alone |
| Runtime identity calls key admin operation | Denied per designed permissions |
| PAM request lacks valid approval | Blocked before credential decryption |
| Node loses HSM usage permission | New operations denied; session and cache behavior documented |
| HSM unavailable | No out-of-design fallback path; bounded errors and alerts |
| Wrapped DEK or ciphertext tampered | Error detected; unauthenticated plaintext not used |
| Metadata altered to another tenant or record | Prevented per context-binding design |
| Rewrap interrupted mid-way | Can resume safely without losing key references |
| Read records still using old KEK | Readable during the approved transition period |
| Restore backup with multiple key versions | Restores and reads required records |
| Collect logs during integration errors | Evidence present without leaking secrets or key material |

Do not use a single passing test to conclude the entire threat model is solved. For instance, proving a database copy cannot be decrypted does not prove a compromised runtime node cannot read credentials.

## 18. Common design pitfalls

**"With an HSM, every PAM admin can be granted broad permissions."**  
An HSM does not replace least privilege. Administrators can alter policies, hijack runtime identities, or invoke valid decryption paths without separation of duties.

**"Keys cannot be exported, so secrets cannot be lost."**  
Secrets can still be decrypted using key usage rights or captured at connectors, administrative sessions, and application memory.

**"Rotating the KEK fixes an exposed admin password."**  
The old password may still work on target systems. You must rotate the target credential and handle related sessions.

**"Only the vault database needs to be backed up."**  
Backups are unreadable if corresponding keys, versions, permissions, or HSM recovery capabilities are lost.

**"Enable DEK caching so everything keeps running when the HSM fails."**  
Caching alters exposure windows and revocation effectiveness. Explicit policies are required rather than treating cache as a default escape hatch.

**"HSM audits prove who viewed each password."**  
The HSM may see only the application identity and key operations. User attribution requires PAM evidence and verified correlation.

**"One shared HSM means all environments are isolated."**  
Isolation depends on actual keys, partitions, identities, permissions, and governance. Sharing hardware does not automatically create sufficient isolation.

**"Renaming a key or creating a key with the same name will recover data."**  
Decryption capability depends on the exact key material and exact metadata, not merely the name.

## 19. Self-check exercises

### Scenario 1: Lost backup

The security team discovers a vault database backup was copied externally. The KEK resides in an HSM and is non-exportable in plaintext.

Identify what must be checked before concluding the data was not exposed.

Hint: did the backup include application credentials, plaintext DEKs, exported data, configurations, or HSM access paths? Are there abnormal key usage logs? Are there plaintext copies from the backup pipeline?

### Scenario 2: Compromised runtime

A PAM node was compromised for two hours. The node identity has permission to unwrap DEKs but no permission to export the KEK.

Explain why the blast radius cannot be described merely as "the key is still safe."

Hint: consider decryption call permissions, secrets used, caches, open sessions, logs, and potential credential abuse on target systems.

### Scenario 3: Interrupted rotation

A rewrap task completed half the records and stopped. New records use the new KEK version, while some older records still use the prior version.

Describe the data that must be persisted so the task can resume without losing readability.

Hint: key identifier and version, per-record state, concurrency control on updates, metadata integrity, and controlled retry mechanism.

### Scenario 4: HSM outage during a production incident

The HSM becomes unavailable precisely when the operations team needs administrative privileges to repair the system.

Design a recovery chain without circular dependence on the locked vault.

Hint: identify backup paths, emergency permissions, approvers, recovery material, evidence, and credentials requiring rotation after use.

## 20. Takeaways

PAM governs the use of special privileges; the HSM protects keys and performs cryptographic operations within a designed boundary. The value of integration lies in how the two layers coordinate, not merely in adding hardware.

A sound design must clearly document which data is encrypted, which keys reside in the HSM, whether DEKs enter application memory, which identities are permitted to use keys, and what evidence proves the operations.

Recoverability, revocation effectiveness, key rotation, and target credential rotation must be verified separately. Well-protected keys deliver value only when PAM access flows, operations, and incident response are equally well controlled.
