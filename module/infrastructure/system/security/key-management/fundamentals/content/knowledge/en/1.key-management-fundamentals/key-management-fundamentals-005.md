# Cryptographic Key Lifecycle

In the **Key Management Fundamentals** chapter, the *cryptographic key lifecycle* is the lifecycle of a cryptographic key: from identifying requirements, generating, provisioning, storing, and using the key, to rotating, retiring, revoking, and destroying it. Data security does not rely solely on AES, RSA, or digital signature algorithms. If a key leaks, is used for the wrong purpose, cannot be recovered, or remains active after it should have been disabled, the system can lose confidentiality, integrity, or verifiability even though the algorithm itself is completely sound.

This lesson presents the key lifecycle from a systems design perspective: connecting symmetric cryptography, asymmetric cryptography, digital signatures, KMS/HSM, *envelope encryption*, access control, and auditing.

## 1. Learning Objectives

After this lesson, you will be able to:

- Describe key stages and states, distinguishing **stopping creation of new data with an old key** from **stopping permission to decrypt legacy data**.
- Identify where keys are generated, who is authorized to use them, and how keys are protected at rest and in transit between components.
- Explain how to rotate symmetric keys, asymmetric key pairs, and signing keys without losing the ability to read or verify historical data.
- Design flows using KMS/HSM and envelope encryption with authorization, audit logging, recovery plans, and incident response procedures for key compromise.

## 2. Keys Have Their Own Lifecycle Distinct from Data

A **cryptographic key** is a secret value or one component of a key pair used with an algorithm to encrypt, decrypt, generate/verify message authentication codes, sign, or verify signatures. There are many key types with different management characteristics:

| Key Type | Common Uses | Protection Requirements |
| --- | --- | --- |
| Symmetric key | AES-GCM for data encryption; HMAC for message authentication | Keep secret; limit authorized entities; control risk of nonce reuse with the same key. |
| Public key | Encrypting to a recipient; verifying digital signatures | Can be distributed widely, yet provenance and integrity must be authenticated. |
| Private key | Decryption or digital signing depending on the key pair's purpose | Keep secret, restrict export, prefer signing/decryption inside a protected boundary. |
| Data Encryption Key (*DEK*) | Encrypting records, files, objects, or a dataset | Typically short-lived or narrowly scoped; wrapped by another key when stored. |
| Key Encryption Key (*KEK*) | Wrapping/unwrapping DEKs or a subordinate key | Strict access control; typically managed by KMS/HSM. |
| Root/master key | Establishing root of trust or protecting a key hierarchy | Rarely used directly; governed by special administration, backup, and recovery policies. |

A **digital certificate** is not synonymous with a private key: a certificate binds a public key to an identity via a trust mechanism. Renewing a certificate, replacing a certificate, rotating a key pair, and revoking a certificate are related actions, not the same thing.

Example: a database stores customer information encrypted with AES-256-GCM. If the application leaks the DEK in logs, anyone with the logs can read the ciphertext even without knowing the database password. Conversely, if the system deletes the KEK before migrating all DEKs to a new key, the data remains present yet may be undecryptable.

## 3. Key Lifecycle Map

There is no single mandatory state diagram across all platforms. The breakdown below helps implementation teams define clear ownership, controls, and exception paths.

```mermaid
flowchart TD
    A["Define purpose and policy"] --> B["Generate key securely"]
    B --> C["Register, provision, activate"]
    C --> D["Store and use with controls"]
    D --> E{"Rotation due<br/>or risk detected?"}
    E -->|"Not yet"| D
    E -->|"Scheduled rotation"| F["Create new key version"]
    F --> G["Switch new operations to new key"]
    G --> H["Keep old key in restricted-use mode"]
    H --> I["Migrate data / retention period ends"]
    I --> J["Disable and destroy securely"]
    E -->|"Suspected key compromise"| K["Isolate usage rights and respond to incident"]
    K --> F
    K --> L["Investigate scope, handle affected data"]
    L --> I
```

Real systems may name states differently. What matters most is distinguishing **key state** from **key version**, and distinguishing *still permitted to protect new data* from *still needed to process legacy data*.

| Logical State | Expected Behavior |
| --- | --- |
| `PENDING` | Key exists but is not yet permitted to serve applications. |
| `ACTIVE` | Permitted for its authorized purpose, such as new encryption or new signing. |
| `DECRYPT_ONLY` / `VERIFY_ONLY` | Does not create new ciphertexts or signatures; old key may still read or verify historical data per policy. |
| `SUSPENDED` / `DISABLED` | Temporarily blocks operations during investigation or pending decision. |
| `REVOKED` | Usage rights are revoked per procedure; for certificates, also involves CRL/OCSP or PKI revocation publication mechanisms. |
| `DESTROYED` | Key material has been removed per specified scope and assurance level; backups must also be addressed. |

These states are an architectural model for cross-team communication; not every KMS supports these exact names or state transitions.

## 4. Stages and Corresponding Controls

### 4.1. Defining Purpose and Policy

Before creating a key, answer:

1. Is the key for **encryption**, **decryption**, **signing**, **signature verification**, **HMAC**, or **key wrapping**? Do not reuse one key across incompatible purposes without explicit design and controls.
2. Which system, environment, and tenant does the data belong to? Who is the *owner* responsible for approving permissions and handling incidents?
3. Do the algorithm, key length, and mode match the threat model and security policy? For instance, AES-256-GCM is a common choice for authenticated encryption; an Ed25519 pair serves signing, and must never be used as an AES encryption key.
4. How long does the key live, when does it rotate, how long must data be retained, how is it recovered, and when may it be destroyed?
5. What are the redundancy and availability requirements for KMS/HSM? If the key management service goes down, should software fail closed or temporarily use a bounded-time, bounded-scope cache?

Policies must clearly specify permissions to **create**, **use**, **rotate**, **disable**, **delete**, and **recover** keys. These are usually separate permissions, not granted wholesale to an application account by default.

### 4.2. Key Generation

Keys must be generated using a **cryptographically suitable randomness source** (CSPRNG) or a properly designed/evaluated key generation mechanism of the KMS/HSM; do not derive them from guessable strings, system time, arbitrary UUIDs, or `java.util.Random`. For asymmetric key pairs, the key generation algorithm must produce valid parameters per the algorithm standard.

Decisions at generation time include:

- **Algorithm and length:** tied to operation type, e.g., AES-256 for symmetric keys; use trusted libraries for RSA/ECC instead of rolling custom cryptographic primitives.
- **Origin and generation location:** an HSM can generate and retain private keys/KEKs inside the device, reducing the need to bring raw key material into application memory.
- **Metadata:** record `keyId`, version, purpose, owner, scope, creation timestamp, planned rotation/destruction dates; never record secret key values in administrative systems.
- **Environment separation:** production keys are never reused in test/dev; depending on requirements, separate keys by tenant, application, or data region.

If a key is generated or seeded from weak randomness, storing it in an HSM afterward does not make the key stronger.

### 4.3. Registration, Distribution, and Activation

The key is registered in the management store with a stable identifier and access policy. Applications receive **permission to invoke cryptographic operations** or a protected wrapped key; they do not by default receive the root key in plaintext.

Example provisioning flow:

1. `payment-service` authenticates to the KMS using a workload identity (not static credentials hardcoded in source code).
2. The KMS evaluates roles and conditions such as environment, key identifier, action type, and encryption context.
3. The KMS permits `Encrypt` or `GenerateDataKey` within the granted scope while generating an audit record.
4. The application stores only the key identifier/version alongside the ciphertext; every subsequent usage request still passes through access checks.

If a secret key must be exported or exchanged, the transport channel requires confidentiality, mutual authentication where appropriate, key wrapping operations, and anti-substitution protections. **Public key distribution** also requires authenticity verification: an attacker could substitute a public key to intercept data or subvert verification.

### 4.4. Storage, Backup, and Recovery

Keys *at rest* require a protection boundary independent of the data they encrypt. For KEKs and sensitive private keys, the common architecture is having KMS/HSM manage storage and execute operations; key export rights can be prohibited altogether. If an application must hold a key, it requires a secrets store or commensurate protection mechanism and restricted system access.

- **Never embed keys** in source code, container images, config files committed to Git, logs, crash dumps, or telemetry payloads.
- **Separate failure domains:** avoid placing all ciphertext, wrapped DEKs, and every key capable of unwrapping them inside the same access control domain.
- **Controlled backup:** you must know which keys are needed to restore backups; key backups also require authorization, encryption, inventory tracking, and destruction policies.
- **Rehearsed recovery:** designate approvers, integrity verification mechanisms, cross-region accessibility, and how to confirm data can be decrypted after recovery.

Not all keys should be backed up the same way. For example, some private keys dedicated to signing inside an HSM are deliberately designed to be non-exportable; instead, you rely on HSM redundancy architectures and key re-issuance procedures. Backup and recovery must match actual provider capabilities.

### 4.5. Key Operation

Applications use keys only for the permitted **purpose**, **data**, and **timeframe**. Important measures:

- Check permissions by workload identity rather than sharing administrative accounts; apply least privilege and separation of duties.
- With authenticated encryption modes like AES-GCM, ensure **nonces/IVs never repeat under the same key**. The IV is a public parameter, not a second key; it can be stored with the ciphertext. Also use *associated authenticated data* (AAD) to bind contexts like `tenantId` and `recordId`.
- Never place plaintext keys, sensitive plaintext, or authentication data into logs. Memory still poses risks: shorten the lifetime of key material, zero buffers when feasible, and avoid storing them in immutable `String` objects.
- Rate-limit cryptographic API calls, monitor unusual access patterns, and handle authentication/tag failures in a way that does not leak information.
- Grant **signing** and **decryption** permissions separately from public-key **verification**-only permissions.

KMS/HSM reduces key exposure surface, yet does not replace IAM, cryptographic design reviews, or runtime host protection: a compromised workload can still abuse the APIs its identity is permitted to call.

### 4.6. Rotation and Version Management

**Rotation** transitions to a new key or key version on a schedule, due to risk, or when environments/access rights change. It is an orchestrated process, not just a "rotate" button.

1. Create the new key/version and verify readiness state.
2. Switch all **new encryption** or **new signing** operations to the new key.
3. Maintain a restricted path to decrypt/verify legacy data while legitimate need remains.
4. Migrate data or rewrap DEKs if policy requires; verify success rates and integrity.
5. Once the required usage window ends, disable, then destroy per policy after verifying no dependencies remain.

Two strategies often confused:

| Strategy | What Changes? | Consequences to Control |
| --- | --- | --- |
| **Rewrap** DEK | Data ciphertext still uses the old DEK; only the DEK is rewrapped under the new KEK. | Suitable when rotating a KEK while the DEK remains trusted. Must preserve the DEK ciphertext and corresponding metadata during transition. |
| **Re-encrypt** data | Generates a new DEK and re-encrypts plaintext (or equivalent design). | Necessary when the old DEK leaked or algorithm/scope must change. Incurs read/write cost and requires a data-loss prevention plan. |

Some KMS platforms retain old versions automatically for decryption and do not automatically re-encrypt application data. **Automatic KEK rotation does not mean automatic DEK rotation or resolution of a DEK compromise incident**.

**Cryptoperiod** is the time span a key is authorized for its defined cryptographic function, which may differ from the duration the key must be retained to decrypt or verify historical records. Rotation schedules should be based on sensitivity, data volume, usage volume, algorithmic risk, retention obligations, and migration capability; there is no fixed number of days suitable for every system.

### 4.7. Suspension, Revocation, and Key Compromise Response

When key compromise is suspected, treat it as an incident affecting the **trustworthiness of all data/operations that used that key**. Replacing a key can block future use, yet it cannot retract plaintext or forged signatures an attacker already extracted/created.

A typical response sequence includes:

1. Isolate relevant identities/sessions; block new operations with the suspected key if appropriate for urgency and availability requirements.
2. Scope affected ciphertexts, signatures, tenants, services, and backups based on `keyId`, version, timestamps, and audit logs.
3. Provision replacement keys, switch new write/sign flows, and replace related certificates or trust material as needed.
4. For compromised encryption keys, assess the risk that data **was already** read; re-encrypt still-sensitive data and follow policy response steps. For compromised signing keys, address the risk of **forged signatures** and trust-revocation/notification mechanisms.
5. Verify system recovery, confirm migration progress, and close the incident with an audit record.

Revoking a **digital certificate** is typically published via appropriate PKI mechanisms; deleting a private key on one machine does not automatically notify relying parties that the certificate is no longer trusted.

### 4.8. Archival and Destruction

Some keys must be kept in a restricted mode to **decrypt archived data**, **restore backups**, or **verify historical evidence**. Do not retain the ability to create new ciphertexts/signatures with those keys. For asymmetric signatures, in many cases only the public key/certificate and signing-time verification evidence need to be kept for verification; the old private key does not need to remain active.

Once all dependencies are gone, execute destruction using the procedure appropriate to where the key lives: securely erase exportable material, delete versions per KMS/HSM policy, handle backups/replicas, and check managed copies. **Cryptographic erasure** (*crypto-shredding*) relies on the assumption that every copy of a key capable of opening the ciphertext has been destroyed; if KEK backups remain or plaintext was previously exported, you cannot claim the data is undecryptable. With some KMS services, deletion operations also involve a waiting period and recoverability per provider policy.

Destroying a key too early can cause unrecoverable data loss; destroying too late increases exposure duration. Therefore, require evidence that usage permissions have ended and no dependent data remains before deciding.

## 5. Envelope Encryption: Connecting KEK and DEK Lifecycles

*Envelope encryption* splits responsibilities:

- **DEK** encrypts the actual data using a symmetric algorithm such as AES-GCM.
- **KEK** managed by KMS/HSM wraps the DEK. The application stores the **wrapped DEK** next to the ciphertext, without persisting the plaintext DEK long-term.

```mermaid
sequenceDiagram
    participant App as Application
    participant KMS as KMS/HSM
    participant DB as Data Store
    App->>KMS: GenerateDataKey(keyId, context)
    KMS-->>App: plaintext DEK + wrapped DEK + version
    App->>App: AES-GCM encrypt(plaintext, DEK, nonce, AAD)
    App->>DB: ciphertext + tag + nonce + wrapped DEK + metadata
    Note over App: Clear DEK from memory when possible
    App->>DB: Read record
    DB-->>App: Envelope + ciphertext
    App->>KMS: Decrypt(wrapped DEK, context)
    KMS-->>App: plaintext DEK (if authorized)
    App->>App: AES-GCM decrypt and verify tag/AAD
```

This is **illustrative pseudocode**, not an off-the-shelf API of a specific provider:

```text
encryptRecord(tenantId, recordId, plaintext):
    context = { "tenantId": tenantId, "recordId": recordId }
    (dek, wrappedDek, keyVersion) = KMS.generateDataKey(kekId, context)
    try:
        nonce = secureRandomBytes(12)              // 96-bit for AES-GCM
        aad = canonicalEncode(context)             // Consistent context encoding
        ciphertextAndTag = AES_GCM.encrypt(dek, nonce, plaintext, aad)
        database.save({
            keyId: kekId, keyVersion: keyVersion,
            wrappedDek: wrappedDek, nonce: nonce,
            aadVersion: 1, ciphertextAndTag: ciphertextAndTag
        })
    finally:
        bestEffortWipe(dek)

decryptRecord(tenantId, recordId):
    envelope = database.load(recordId)
    context = { "tenantId": tenantId, "recordId": recordId }
    require envelope.belongsTo(tenantId, recordId)
    dek = KMS.unwrap(envelope.wrappedDek, context)
    try:
        aad = canonicalEncode(context, envelope.aadVersion)
        return AES_GCM.decryptAndVerify(
            dek, envelope.nonce, envelope.ciphertextAndTag, aad
        )
    finally:
        bestEffortWipe(dek)
```

In a Java system, `generateDataKey`/`unwrap` operations must be backed by the specific SDK and a vetted cryptographic library. `bestEffortWipe` only shortens the lifetime of the byte array; it does not guarantee erasing every copy in the heap, registers, crash dumps, or execution environment. Never convert a plaintext DEK into a `String` or output it to logs.

To decrypt later, the record needs sufficient information: **key identifier/version or mechanism for KMS to choose the right key, wrapped DEK, algorithm, nonce, authentication tag, AAD format**. Public details like IV and key ID can be stored with the ciphertext, whereas altering AAD or losing the tag causes authenticated decryption to fail.

When rotating a KEK, the system can batch **rewrap** wrapped DEKs without re-encrypting all content. When a DEK is compromised, merely rewrapping under another KEK does not resolve the risk from that DEK; a new DEK must be generated and the related data re-encrypted. With multi-tenant data, KMS permissions and AAD must prevent using a wrapped DEK from tenant A in tenant B's context.

## 6. Design Scenario: Encrypting Payment Profiles

Suppose a platform has `payment-service`, a database, and a KMS. Each payment profile contains sensitive data; each profile is encrypted with its own DEK.

| Timing | Action | Key Rule |
| --- | --- | --- |
| System setup | Security team creates KEK `payments-prod` in KMS. | Attach owner, algorithm policy, environment, permissions, and rotation schedule; application lacks permission to delete the KEK. |
| Write profile | Service is permitted to call DEK generation; encrypts profile with AES-GCM and stores wrapped DEK. | Each record records `keyId`, version, and nonce; never write plaintext DEK to database/logs. |
| Read profile | Service authenticates, KMS checks `Decrypt` and context, application verifies tag. | Both business data read permissions and KMS call permissions must be controlled. |
| Rotate KEK | Switch new operations to new KEK version; handle rewrap per policy. | Old read path must keep working during transition. |
| DEK compromise detected | Scope affected profiles, generate new DEKs, and re-encrypt records. | Simply changing the KEK does not make a leaked DEK safe. |
| Retire profile storage | Confirm access needs and retention constraints have ended before destroying related DEKs/KEKs. | Must account for backups, copies, and recoverability. |

If an old KEK version must be retained to read backups, restrict its usage permissions and set specific decryption conditions. If incident response mandates immediately deleting a compromised KEK, the team must accept and handle the impact on backups that are no longer decryptable, or have previously prepared backups rewrapped ahead of time.

## 7. Access Control, Separation of Duties, and Auditing

The key lifecycle should be enforced by **technical policies** rather than documentation alone:

| Operation Group | Appropriate Principal | Typical Controls |
| --- | --- | --- |
| `CreateKey`, policy configuration | Security team / platform administration | Dedicated permissions, change approval, MFA for admin accounts. |
| `Encrypt`, `GenerateDataKey` | Data-writing workload identity | Scoped by key, environment, tenant/context if supported by service. |
| `Decrypt`, `UnwrapKey` | Data-reading workload identity | Least privilege, purpose control, and frequency monitoring. |
| `Sign` | Authorized signing service | Non-exportable private key when feasible; log purpose and transaction identifier. |
| `RotateKey`, `DisableKey`, `ScheduleKeyDeletion` | Authorized operational roles/personnel | Approval commensurate with risk, separation of duties, restricted deletion operations. |
| Audit viewing and investigation | Monitoring/audit team | Tamper-resistant logs, synchronized time, queryable by key/version. |

Audit logs should show **who**, **when**, **which API was called**, **with which key ID/version**, **outcome**, and permitted context attributes. Never log plaintext, plaintext keys, secrets, or AAD containing unnecessary personal data. Anomalous signals warranting alerts include: spikes in decryption, operations from unfamiliar workloads, unapproved policy changes, repeated decryption errors, or out-of-process key deletion requests.

KMS provides the key management interface; HSM provides a hardware protection boundary and typically supports cryptographic operations. A KMS can use an HSM underneath, yet protection properties, exportability, backup mechanisms, and compliance evidence depend on the product and configuration. Do not assume every KMS offers the same hardware assurances.

## 8. Common Design Mistakes

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Sharing one key across all tenants and multiple purposes | Expands blast radius on compromise; hard to revoke selectively | Separate keys/DEKs by data, tenant, or role per threat model. |
| Committing keys, secret configs, or plaintext DEKs to Git | Secrets may remain indefinitely in repo history and clones | Provision keys via KMS/secrets manager, scan for secrets, revoke and replace exposed keys. |
| Reusing GCM nonces with the same key | Can break GCM confidentiality and integrity guarantees | Manage nonces properly, use new DEKs or mechanisms ensuring uniqueness. |
| Deleting a KEK while wrapped DEKs still need reading | Loss of decryption and recovery capability | Inventory dependencies, rehearse recovery, confirm data migration before destruction. |
| Rotating the KEK while keeping a compromised DEK | Data remains easy to decrypt if attacker holds ciphertext | Re-encrypt with a new DEK and address incident scope. |
| Protecting only the key while ignoring application IAM | Compromised workload can legitimately call KMS for bulk decryption | Limit permissions by workload/context, protect runtime, audit and alert. |
| Only renewing a certificate when the signing key was compromised | Third parties may still trust old signatures/key pair | Replace key pair, handle certificate revocation, and notify dependent systems. |
| Not managing key/ciphertext versioning | Rotation renders old data undecryptable | Store sufficient metadata to route to the right version and encryption format. |
| Backing up ciphertext while forgetting key recoverability | Backups exist but are useless on restore | Periodically test restoring both the KMS/HSM path and access permissions. |

## 9. Checklist for Evaluating a Key Lifecycle Design

Before taking an application to production, verify:

1. **Purpose:** each key type, owner, data scope, algorithm, and cryptoperiod is clear.
2. **Key generation:** keys are generated with an appropriate cryptographic mechanism, separated by environment, avoiding unnecessary secret export.
3. **Authorization:** workloads use dedicated identities; key usage rights are separated from administration, deletion, and policy change rights.
4. **Storage and operation:** KMS/HSM or equivalent measures are in place, no key leakage via logs/source, IV/nonce and AAD used properly.
5. **Rotation:** versioning, transition path for new operations, and historical data reading solution exist; rewrap vs. re-encrypt distinguished.
6. **Incidents:** ability to block keys, identify affected data, replace keys/key pairs/certificates, and assess prior damage.
7. **Recovery and destruction:** backups tested, deletion process accounts for copies, archived data, and service waiting periods.
8. **Auditing:** lifecycle events and required usage calls are logged; abnormal access detected without leaking secret data in logs.

## 10. Self-Check Questions

1. Why does changing a KEK not guarantee safety when a plaintext DEK has leaked? When is rewrapping alone sufficient?
2. What happens if an old key version is disabled or destroyed immediately after activating a new version?
3. What is the difference between rotating a signing key pair and renewing a digital certificate? Through which channels do verifiers need to learn revocation status?
4. If a pod is compromised yet can still call `KMS.Decrypt`, is an HSM enough to stop data exposure? How would you reduce the access scope?
5. To prove cryptographic erasure succeeded, what additional copies of keys and data must you inventory?

**Takeaway:** the key lifecycle is an operational and governance process tied to data, access control, and recovery. Generating a strong key is only the first step; long-term security depends on how keys are authorized, used, rotated, revoked, audited, and verifiably destroyed.
