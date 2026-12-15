# Why Strong Algorithms Still Need Key Management

## 1. The Problem: Strong Encryption, Yet Data Can Still Leak

Suppose a service storing customer invoices uses **AES-256-GCM**, a modern symmetric encryption algorithm, to encrypt every record before writing it to the database. An attacker obtains a copy of the database without the key: with a proper implementation, recovering plaintext from ciphertext is practically infeasible. However, if a developer wrote that same AES key into a configuration file pushed to Git, the attacker only needs to read the key and call the exact decryption function the application uses. There is no need to break AES.

Similarly, a service can use digital signatures with a strong algorithm and still issue forged signatures if the **private key** is stolen; or encrypt data securely today yet be unable to recover it tomorrow because an old key was accidentally deleted.

**Core message:** a system's security does not depend solely on the algorithm. It depends on how **cryptographic keys are generated, provisioned, stored, used, rotated, revoked, and destroyed** throughout the lifecycle of the data and application.

After this lesson, learners will be able to:

- Explain why using a strong algorithm is not enough to preserve data confidentiality, integrity, and accessibility.
- Distinguish the purposes and protection requirements of symmetric keys, public/private keys, signing keys, and key-wrapping keys.
- Identify risks at each stage of the key lifecycle.
- Describe how KMS/HSM, envelope encryption, access control, and audit logging work together to protect keys.
- Analyze key rotation, disabling, and destruction without losing the ability to read valid data.

## 2. Algorithm, Key, and Key Usage Permissions Are Three Different Layers

In symmetric encryption, an encryption operation can be visualized as follows:

```text
plaintext + secretKey + nonce/IV + (AAD) --Encrypt--> ciphertext + authenticationTag
ciphertext + secretKey + nonce/IV + (AAD) + authenticationTag --Decrypt--> plaintext
```

`AAD` (Additional Authenticated Data) is data that is authenticated but not encrypted, such as a tenant identifier or record type. `nonce/IV` is a per-encryption value required by the cipher mode; in AES-GCM, **a nonce must never repeat under the same key**. The nonce is not a secret key and is normally stored alongside the ciphertext.

Algorithms can be public and widely vetted. Secrecy resides in the key and in which people or processes can use that key. Therefore, the exact same algorithm can yield completely different security outcomes:

| Scenario | Is AES-256-GCM Broken? | Practical Outcome |
| --- | --- | --- |
| Attacker only has ciphertext, no key, nonce used properly | No | Data is protected against unauthorized reading or tampering. |
| AES key leaked from source code, logs, or config backup | No | Anyone with the key decrypts the data using the legitimate algorithm. |
| Application reuses the same nonce with the same AES-GCM key | Not an algorithm break | Confidentiality and integrity can be severely compromised even if the key did not leak. |
| Key is held in KMS, but the application account has overly broad `Decrypt` permission | No | Someone compromising the account can ask the service to decrypt on their behalf. |
| Old key is deleted before legacy data is migrated | No | Data may permanently lose decryptability. |

At the system level, we must simultaneously address:

1. **Confidentiality:** only authorized principals can read the plaintext.
2. **Integrity and authenticity:** detect data modification, and know that the data or signature comes from the right trusted principal.
3. **Availability:** maintain access to valid data when a key, KMS, or device experiences a failure.
4. **Accountability:** determine who created, used, changed policy on, or requested destruction of a key.

**Cryptography protects the data transformation; key management determines who has the capability to perform that transformation and for how long.**

## 3. Which Keys Are Managed?

The word *key* refers to many types of cryptographic material with different purposes. Lumping all keys into a single storage location or access policy often creates vulnerabilities.

| Key Type | Typical Role | What Must Be Protected |
| --- | --- | --- |
| **Symmetric key** (e.g., AES key) | Same key used to encrypt and decrypt | Keep secret; restrict decryption permissions; avoid sharing one key across all systems when scopes can be separated. |
| **Asymmetric private key** | Decrypts, digitally signs, or performs key agreement depending on protocol | Do not export if architecture permits; restrict sign/decrypt operations; control ownership. |
| **Asymmetric public key** | Encrypts to recipient or verifies signatures | Does not need secrecy, but its **authenticity** must be verified to prevent substitution. |
| **DEK (Data Encryption Key)** | Directly encrypts records, files, or data objects | Keep secret; separate keys can be used per object or data group. |
| **KEK (Key Encryption Key)** | Encrypts/wraps DEKs (key wrapping) | Protect strictly because one KEK can unwrap very many DEKs. |
| **Root/master key** | Sits at the top of a key hierarchy, protecting lower-tier keys | Protect with high-trust mechanisms, separation-of-duties policies, and controlled backup/recovery. |

A signing key is not equivalent to an encryption key. If an invoice-signing private key leaks, an attacker can create signatures that appear valid; if an AES key leaks, an attacker can read the contents. Therefore, **separate keys by purpose** (*key separation*): a key used for signing should not double as a decryption key, and development keys must not be used in production.

In asymmetric cryptography, knowing the public key does not allow deriving the private key when the algorithm and parameters are properly chosen. However, if a public key comes from an unverified source, an application might encrypt data to an attacker's key or trust signatures from a forged identity. Certificates, PKI, and public key distribution processes are part of the key management problem.

## 4. Key Lifecycle: One Flawed Stage Can Undermine the Entire System

**Terminology note:** **Cryptoperiod** is the time span during which a key is authorized for its defined cryptographic purpose. The time allowed for creating new ciphertexts and the time a key is retained to decrypt legacy data can differ. **Rotation** means transitioning to a new key according to policy or incident response. **Revocation/disable** terminates or temporarily blocks key usage rights; **destruction** removes key material under a controlled procedure.

| Stage | Required Practice | If Done Wrong |
| --- | --- | --- |
| **1. Key generation** | Generate using a cryptographic random number generator (CSPRNG/appropriate DRBG), approved size and algorithm; assign ID, owner, purpose, environment, and lifetime. | Predictable keys, duplicate keys from weak seeds, wrong algorithm or wrong purpose. |
| **2. Provisioning/distribution** | Grant permissions to the right workload, transport over authenticated and protected channels; prefer calling KMS/HSM instead of manually copying keys. | Leakage via email, chat, deployment scripts, CI/CD configs, or unintended recipients. |
| **3. Storage and backup** | Store keys in KMS/HSM or an appropriate secret store; encrypt/wrap exportable keys; protect backups with independent permissions. | Anyone reading the database also reads the key in the same place; key loss on hardware failure. |
| **4. Activation and use** | Allow only necessary operations; use proper mode, nonce/IV, and AAD; never log keys; limit how long keys exist in plaintext in memory. | Abuse of decrypt/sign operations; leakage via logs or crash dumps; nonce reuse breaking security. |
| **5. Rotation and re-encryption** | Move new data to the new key; define how legacy data is read, rewrapped, or re-encrypted; track key versions. | Old data becomes unreadable, or remains exposed under a compromised key. |
| **6. Revocation/disabling** | Block the affected principals or versions; assess dependent data, copies, tokens, and services. | Attackers continue using the key, or services break due to unplanned revocation. |
| **7. Retention and destruction** | Keep legacy decryption keys long enough per retention policy; destroy securely when no data or copies require access. | Unable to restore backups or retained records; old keys linger too long and increase attack surface. |

### 4.1. How Are Keys Generated?

Do not create keys from guessable passwords, timestamps, order IDs, general-purpose `Random`, or hardcoded strings in source code. For an AES-256 key, the system needs 256 bits of properly randomly generated key material. For RSA/ECC, use a trusted cryptographic library to generate the key pair and select appropriate parameters; do not implement key generation algorithms yourself.

Every key should have manageable metadata: `keyId`, type, purpose, ownership, environment, status, creation date, authorized usage window, rotation policy, and dependencies. **Metadata must not expose key material**. Knowing `keyId` generally does not allow decryption if access policies are properly configured.

### 4.2. Where Do Keys Live and Travel?

Storing a key in config files, container images, source repositories, or a database sharing access permissions with the ciphertext is a major risk. Safer mechanisms depending on scale are a secret manager, a managed KMS, or a dedicated HSM. Key distinctions:

- **Secret manager** helps store and distribute secrets like API keys, passwords, or exportable keys; applications may receive secrets in plaintext depending on design.
- **KMS (Key Management Service)** provides APIs for key lifecycle management, policies, versions, and cryptographic operations; some keys are held in a hardware-protected layer.
- **HSM (Hardware Security Module)** is a hardware device or service dedicated to protecting keys and executing cryptographic operations. **Non-exportable** keys can be used inside the HSM boundary without bringing the private key into the application process.

Not every KMS or HSM has the same features, assurance levels, or key export capabilities. In particular, **using an HSM does not mean every operation requested by an application is safe**: an account with unrestricted `Sign` or `Decrypt` permissions can still be abused to sign or decrypt unauthorized data. IAM design and access control remain essential.

### 4.3. Lifetime and Legacy Data Readability

Key rotation is the activity of **changing the key currently used to encrypt new data**, but usually the old key cannot be deleted immediately if old ciphertexts still need to be decrypted. For example, a system retaining invoices for seven years must design decryption capability for old invoices matching that retention period, even if the key for new writes changes more frequently.

Key distinctions to remember:

| Operation | What Changes? | Legacy Data |
| --- | --- | --- |
| **Rotate KEK** | Changes the key used to wrap new DEKs or increments the KEK version. | Old DEKs must still be unwrapped with the corresponding KEK/version, unless rewrapped. |
| **Rewrap DEK** | Unwraps and rewraps the same DEK using the new KEK through a secure process. | Content encrypted with the old DEK **does not change**; if the DEK leaked, rewrapping does not fix the leak. |
| **Re-encrypt data** | Decrypts and re-encrypts data with a new DEK, a new nonce, and appropriate metadata. | Ciphertext changes; must be done safely with integrity verification and a recovery plan. |
| **Disable/revoke key** | Blocks key usability or revokes a principal's permissions. | Decryption capability may be lost until restored or data is migrated. |
| **Destroy key** | Destroys key material and copies slated for destruction per procedure. | Corresponding ciphertexts may never be readable again. |

When **key compromise is suspected**, simply creating a new key for new data is not enough. You must identify which data and copies were protected by the compromised key, which accounts used it, whether re-encryption or signing-key replacement is needed, and how to disable usage rights for the old key. An attacker may have already copied both the ciphertext and the key before rotation occurred; copies outside your control cannot be "revoked".

## 5. Envelope Encryption: Separating Data Keys from Key-Protecting Keys

A system with millions of invoices should not be forced to put a fixed master key into every data-processing process. **Envelope encryption** solves this by using two layers of keys:

1. **DEK**: a symmetric encryption key used directly for content. A DEK can be generated per file, record, or bounded data scope.
2. **KEK**: a key used to wrap DEKs, usually managed by KMS/HSM and used only via authorized operations.

A conceptual flow:

```mermaid
sequenceDiagram
    participant A as Application
    participant K as KMS/HSM
    participant S as Data Store
    A->>K: Request new DEK by keyId and context
    K-->>A: Temporary plaintext DEK + wrappedDEK
    A->>A: AES-GCM encrypt content with DEK and unique nonce
    A->>S: ciphertext, tag, nonce, wrappedDEK, keyId, version, context
    A->>A: Clear/drop plaintext DEK reference as soon as possible
    Note over A,S: When reading data back
    A->>S: Fetch ciphertext and wrappedDEK
    S-->>A: ciphertext + metadata
    A->>K: Request unwrap DEK (with permission/context check)
    K-->>A: Plaintext DEK if permitted
    A->>A: Verify tag and AES-GCM decrypt
```

The diagram illustrates a type of KMS API capable of returning a plaintext DEK to the application; individual providers may have different APIs and protection boundaries. In this approach, the DEK should remain in plaintext in trusted memory only long enough to process the record; in Java, clearing sensitive memory is only a best-effort measure to reduce exposure time and **does not guarantee** complete removal of copies created by the JVM or libraries.

Example storage record structure:

```json
{
  "ciphertext": "<base64 bytes of ciphertext and authentication tag>",
  "nonce": "<base64 12-byte unique nonce>",
  "wrappedDek": "<base64 encrypted data key>",
  "kekId": "kms-key-invoices",
  "kekVersion": "v3",
  "algorithm": "AES-256-GCM",
  "tenantId": "tenant-42",
  "documentId": "invoice-981"
}
```

The values in the example illustrate structure, not a decryptable ciphertext. `nonce`, `kekId`, `kekVersion`, and `wrappedDek` are normally stored alongside the ciphertext; `wrappedDek` must be wrapped with an appropriate key wrapping algorithm or mechanism. Contextual data such as `tenantId`/`documentId` should be bound into the authentication process (e.g., AES-GCM AAD and KMS encryption context if supported) using a stable encoding convention. Context can appear in KMS audit logs, so **do not put secret information into encryption context**.

**Benefits:** compromising the ciphertext store does not automatically expose DEKs; the application does not need to bring the KEK out of the KMS; DEK scope can be partitioned and the KEK rotated procedurally. **Limitations:** if an attacker compromises permissions to call KMS to unwrap DEKs, or compromises a process holding a plaintext DEK, envelope encryption does not by itself block obtaining plaintext. This is why access control, separation of permissions, and monitoring layers are indispensable.

## 6. Access Control Decides Who Can Use a Key

An account with permission to decrypt every record is a direct path to plaintext, even when the KEK cannot be exported from the KMS. Permissions must be designed around **principal (person or workload), operation, key, data scope, and context**:

- **Least privilege:** a service that only writes invoices gets `Encrypt`/DEK generation rights, not blanket decryption rights across all data; a reading service may only decrypt data within its required scope.
- **Separation of duties:** the person managing key policies should not simultaneously have permission to read all application data; key deletion or sensitive policy changes may require multi-party approval.
- **Environment and tenant isolation:** production and non-production keys must be separated; restrict `Decrypt` permissions by resource, role, and tenant context when infrastructure supports it.
- **Workload authentication:** use short-lived, verified, and rotated identities instead of embedding long-lived credentials in images or source code.
- **Protect the usage path:** encrypt the connection channel to KMS, avoid accidentally logging plaintext DEKs, plaintext data, access tokens, or decryption results; avoid passing keys via shared directories.
- **Emergency access:** have an approved, time-bounded, and logged *break-glass* procedure for incident recovery without leaving standing broad permissions open.

For example, with three components `invoice-writer`, `invoice-reader`, and `key-admin`, a reasonable policy might be:

| Identity | Primary Operation | Important Restrictions |
| --- | --- | --- |
| `invoice-writer` | Request DEK to encrypt new invoices | Does not automatically get permission to decrypt all invoices or delete the KEK. |
| `invoice-reader` | Unwrap required DEKs to read authorized invoices | Application authorization on the invoice and KMS permissions must both be checked. |
| `key-admin` | Manage key lifecycle, policies, rotation | Not automatically permitted to access invoice contents. |
| `security-auditor` | Read metadata and audit logs | Does not need `Decrypt`, `Sign`, or key export permissions. |

Do not rely solely on a client-supplied `tenantId` to grant decryption access: the server must determine the tenant from the authenticated identity and verify resource authorization. Otherwise, a user could spoof a valid context to request decryption of another tenant's data.

## 7. Auditing and Monitoring: Knowing How Keys Are Used

Audit logs should capture key creation, permission grants, policy changes, usage, rotation, disabling, recovery, and destruction events. For each event, depending on security and privacy policies, you may need: timestamp, identity or workload, key ID and version, operation, outcome, request ID, request source, and non-sensitive context.

Several signals warrant alerting:

- Sudden spikes in `Decrypt` or `Sign` requests compared to normal behavior.
- A workload that previously only encrypted begins requesting decryption.
- KMS requests from an identity, deployment region, or environment that has never used that key.
- Access policies broadened, key disabled, deletion requested, or deletion schedule altered abnormally.
- Repeated failed decryption requests, especially with mismatched context/tenant.

Do not log **plaintext keys, private keys, plaintext DEKs, passwords, tokens, data plaintext, or contexts containing secrets**. Logs and alerts themselves also require read access control, bounded retention, time synchronization, and tamper-prevention measures. Auditing provides detection and forensics; it does not replace upfront prevention through permission policies.

## 8. Real-World Scenario: Designing Invoice Protection End-to-End

Consider a multi-tenant Java service `InvoiceService`. Every invoice must be encrypted at rest, readable within the permitted retention period, and protected against ciphertext swapping between two tenants.

**Controlled design:**

1. Identify the application via workload identity; enforce invoice access authorization at the business layer before cryptographic operations.
2. KMS holds the production KEK and issues new DEKs for the appropriate scope; accounts hold only required operations.
3. `InvoiceService` encrypts content with AES-256-GCM. Each encryption uses a unique nonce under the DEK, authenticating `tenantId` and `documentId` via stably encoded AAD.
4. The data store holds only ciphertext, tag, nonce, wrapped DEK, and required key metadata. Never store plaintext DEKs in the database, logs, message queues, or backups.
5. On read, the application authorizes the user for the invoice, asks KMS to unwrap the DEK with the right context, verifies the AES-GCM tag, and only then returns plaintext.
6. A rotation schedule defines which key is used for new data and which keys are kept to read old data. Logs and alerts are monitored for both application operations and KMS operations.

The following Java snippet illustrates **one application-layer encryption step**, assuming `dataKey` is securely provisioned and DEK/KEK management policies are implemented outside this snippet:

```java
import java.nio.charset.StandardCharsets;
import java.security.SecureRandom;
import javax.crypto.Cipher;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

byte[] nonce = new byte[12];                   // 96-bit nonce for GCM
new SecureRandom().nextBytes(nonce);           // Must be unique per use with same key

Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
cipher.init(Cipher.ENCRYPT_MODE, dataKey,
    new GCMParameterSpec(128, nonce));         // 128-bit tag

// Authenticated metadata. Both sides must produce the exact same AAD byte sequence.
String aad = "tenant=" + trustedTenantId + ";document=" + documentId;
cipher.updateAAD(aad.getBytes(StandardCharsets.UTF_8));
byte[] ciphertextAndTag = cipher.doFinal(plaintextBytes);

// Store nonce + ciphertextAndTag + wrapped DEK + keyId/version.
// Never store dataKey in plaintext.
```

This is an illustrative example, not a complete program: `dataKey`, `trustedTenantId`, `documentId`, `plaintextBytes`, and key provisioning/storage workflows must be supplied by trusted components. In a real implementation, you need an unambiguous AAD encoding standard, management of encryption-count limits per key, guaranteed non-repeating nonces (especially in distributed or high-throughput systems), handling of authentication errors during decryption, and clearing of sensitive data as far as possible. Do not write your own AES implementation or custom key wrapping mechanism.

**Three incidents for comparison:**

| Incident | Why Doesn't a Strong Algorithm Save You? | Key-Management-Level Remediation |
| --- | --- | --- |
| Database copy is stolen, but wrapped DEKs can only be unwrapped via KMS with proper permissions | Attackers do not yet have the DEK or permission to use the KEK | Verify logs, assess exposure scope, maintain separation of duties, and monitor abnormal behavior. |
| `invoice-reader` identity is compromised with `Decrypt` permissions across all tenants | KMS executes technically valid requests on behalf of the attacker | Revoke credentials/sessions, narrow IAM policies, investigate decryption calls, assess exposed data, and plan key replacement if needed. |
| KEK/DEK leaked from operational processes; application only rotates KEK without handling old ciphertexts | Attackers can still use the leaked DEK or KEK to decrypt earlier copies | Identify affected keys and ciphertexts; issue new DEKs, re-encrypt data requiring protection, block old permissions, inspect backups and dependencies. |

## 9. Common Misconceptions

**"A longer key is always more secure."** Key length must match the algorithm and threat model, but a 256-bit key exposed in logs is no safer than a shorter key that is properly protected. Selecting a standard algorithm and length is only the starting point.

**"Data is encrypted, so we don't need to control who reads the database."** Database read permissions still matter. Ciphertext, metadata, query traffic, and unencrypted fields can contain sensitive information; moreover, many systems accidentally place keys or decryption permissions close to where ciphertext resides.

**"Putting keys in an HSM means we're done."** An HSM primarily protects key material and operations inside its boundary. If clients are granted overly broad signing or decryption permissions, API abuse still causes harm. Workload authentication, authorization, appropriate quotas, monitoring, and incident response processes are still required.

**"Rotation makes old ciphertexts secure again."** Normal rotation only shifts new operations to a new key. Old ciphertexts remain tied to the old DEK/KEK unless properly rewrapped or re-encrypted within scope; if an attacker already copied the old key, rewrapping does not eliminate the risk from a compromised DEK.

**"Delete keys as early as possible."** Deleting keys too early can render data and backups unrecoverable. Establish a retention policy, inventory dependent data, use a waiting period before deletion, require approval, and test recoverability before destruction.

**"Public keys are public, so they don't need management."** Public keys do not need content confidentiality, but you must verify the rightful owner, certificate status, and trust policy; replacing a valid public key with an attacker's public key can defeat authentication goals.

## 10. Checklist When Designing a System Using Cryptography

Before taking a service to production, development and operations teams should be able to answer:

1. **Scope:** what data does this key protect, which tenant/environment does it belong to, and is it for encryption, decryption, or signing?
2. **Key generation:** who generates the key, with what randomness source, and are length and algorithm approved?
3. **Storage and distribution:** where do plaintext keys appear, can they be exported from KMS/HSM, and how are key backups protected?
4. **Permissions:** which identities are allowed `Encrypt`, `Decrypt`, `Sign`, policy changes, disable, or destroy? Are admin and data-reading roles separated?
5. **Usage:** is AEAD used properly, managing nonce/IV, tag, AAD, and ciphertext format versioning?
6. **Rotation:** when changing KEK/DEK, how are new and legacy data handled? Has decryption across versions been tested?
7. **Incidents:** if a key or credential leaks, do we know which keys, data, copies, and workloads are affected?
8. **Recovery:** if KMS/HSM goes down, a key is lost, or a key is accidentally deleted, is there a tested backup/restore plan that does not violate security policy?
9. **Auditing:** are key access logs captured, abnormal access detected, and the logs themselves protected against leakage/tampering/deletion?
10. **Destruction:** before destroying, have retention periods, backlogged data, and backups requiring decryption been checked?

### Self-Check Questions

**Question 1.** A service encrypts with AES-256-GCM and stores `APP_AES_KEY` in a private repository. The repository experiences unauthorized access. Why must this be treated as a data exposure incident even though no weakness in AES was found?

*Hint:* read access to the repository is a path to the key; if an attacker also has the ciphertext, they can decrypt without exploiting any algorithmic flaw. You must investigate the leak scope, replace the key, and remediate data encrypted with the compromised key.

**Question 2.** An enterprise replaces its KEK in KMS every quarter. Does that mean all invoices from last year have been re-encrypted with a new DEK?

*Answer:* no. KEK rotation, DEK rewrap, and data re-encryption are three different activities. You must check the system's exact mechanism and the key version used for each record.

**Question 3.** A signing private key is kept inside an HSM and cannot be exported. Why is it still necessary to restrict `Sign` permissions?

*Answer:* an attacker compromising a workload with `Sign` permission can ask the HSM to produce signatures on unauthorized content without extracting the private key.

**Question 4.** Why shouldn't a decryption key be deleted immediately when starting to use a new key?

*Answer:* old ciphertexts and backups may still depend on the old key; premature deletion can cause unrecoverable data loss. Destroy only after identifying all dependencies and completing retention/migration policies.

## Conclusion

Strong AES, RSA, ECC, or digital signature algorithms provide security properties **when keys and key usage satisfy their security assumptions**. In real systems, those assumptions are maintained only through a clear key management lifecycle: proper generation, provisioning to the right principals, storage inside a trusted boundary, proper modes of use, planned rotation, revocation during incidents, destruction when no dependencies remain, and auditing of all sensitive operations.

KMS/HSM and envelope encryption help reduce risk scope, but they do not replace IAM, business authorization, or disciplined operations. **Strong algorithms protect data from those without the key; key management decides who actually has the key or the permission to use it.**
