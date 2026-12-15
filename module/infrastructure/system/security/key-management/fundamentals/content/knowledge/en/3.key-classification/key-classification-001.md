# Data Encryption Key (DEK)

> **Chapter:** Key Classification  
> **Module:** SECURITY_KEY_MANAGEMENT_FUNDAMENTALS — managing the complete cryptographic key lifecycle from generation, provisioning, storage, usage, and rotation to revocation and destruction; connecting symmetric cryptography, asymmetric cryptography, digital signatures, KMS/HSM, envelope encryption, access control, and auditing.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain what a **Data Encryption Key (DEK)** is, where it is used, and how it differs from a **Key Encryption Key (KEK)**.
2. Choose an appropriate DEK scope for your data: per-record, per-object, per-tenant, per-dataset, or per-volume.
3. Describe the **envelope encryption** flow with a KMS/HSM, including DEK generation, data encryption, DEK wrapping, metadata storage, and decryption.
4. Understand the security requirements for using AES-GCM: key randomness, nonce uniqueness, authentication tag verification, and AAD usage.
5. Design DEK lifecycle, rotation, revocation, backup, recovery, and destruction; distinguish between KEK rotation, DEK rewrapping, and data re-encryption.
6. Identify common mistakes such as storing plaintext DEKs in a database, nonce reuse, leaking keys via logs, or granting overly broad unwrap permissions.

## 2. What Is a Data Encryption Key?

A **Data Encryption Key (DEK)** is a cryptographic key used **directly to encrypt and decrypt data**. In most modern data storage systems, a DEK is a **symmetric key**: the same key is used for both encryption and decryption operations.

For example, an application holds a customer's shipping address. Before writing it to the database, the application uses a DEK and an authenticated encryption algorithm to transform the original data (**plaintext**) into encrypted data (**ciphertext**). Upon a legitimate read request, the application retrieves the DEK through the key management mechanism, decrypts the ciphertext, and returns the plaintext only to authorized components.

Conceptual formula:

```text
plaintext + DEK + nonce + AAD
             |
             v
     Authenticated Encryption
             |
             v
     ciphertext + authentication tag

ciphertext + tag + DEK + nonce + same AAD
             |
             v
     Authenticated Decryption
             |
             v
      plaintext or authentication error
```

Key point: **A DEK protects data, and the DEK itself is also a secret that must be protected.** If a system keeps the DEK right next to the ciphertext in plaintext, an attacker who reads the storage location obtains both the encrypted data and the decryption key; the security objective largely fails.

### 2.1. Distinguishing DEKs, KEKs, and Other Keys

| Key Type | Primary Purpose | Usage Examples | Key Considerations |
| --- | --- | --- | --- |
| **DEK — Data Encryption Key** | Directly encrypts/decrypts data | Encrypting files, records, objects, fields, or disk blocks | Must protect plaintext DEK and manage nonce/encryption mode |
| **KEK — Key Encryption Key** | Wraps/unwraps another key, typically a DEK | Key managed by KMS to protect DEKs | Rotating a KEK does not by default change the DEK or re-encrypt data |
| **Root / Master Key** | Protects one or more lower key tiers depending on architecture | Root key inside an HSM or key hierarchy | Protection level and administrative permissions are typically strict |
| **Signing Private Key** | Generates digital signatures | Signing documents, software, transactions | Not used as a symmetric DEK |
| **Public Key** | Verifies signatures, encrypts/establishes secrets under an appropriate scheme | Signature verification, key exchange | Can be used in a hybrid scheme to protect a DEK, but is not a DEK |

Therefore, **DEK and KEK are cryptographic roles**, not necessarily algorithm names. A system can use AES-256 for both the DEK and the KEK while the two keys still have different purposes, access permissions, and lifecycles.

In a hybrid encryption scheme, a symmetric DEK can be wrapped using the recipient's public-key mechanism instead of a symmetric KEK. The core principle remains that **the key that directly encrypts data must be protected by a separate mechanism**.

### 2.2. What a DEK Is Not

- **Ciphertext:** the encrypted output; knowing the ciphertext does not mean knowing the DEK.
- **Nonce/IV:** an input used alongside the DEK for each encryption operation. For many modes, the nonce can be stored publicly, **but it must satisfy non-reuse rules**.
- **Authentication tag:** a value used to verify ciphertext integrity and authenticity in AEAD; it is not a secret to be managed like a DEK.
- **Key ID or KMS alias:** a reference identifier to a key/resource. Knowing a key ID does not mean possessing the key's bytes.
- **Wrapped DEK:** a DEK that has been wrapped/encrypted; it can be stored alongside the data, but can only be unwrapped with the corresponding KEK/wrapping mechanism and valid permissions.
- **User password:** not a cryptographically strong random DEK. If a design derives a key from a password, a password-based KDF with vetted parameters must be used.

## 3. Choosing DEK Scope and Granularity

A crucial architectural question is **how much data a single DEK will encrypt**. Key scope affects performance, cost, recoverability, and **blast radius**—the amount of data at risk if a single DEK is compromised.

| Model | Usage | Benefits | Trade-offs and Risks |
| --- | --- | --- | --- |
| **Per-field / per-record** | Separate DEK for a single field or record | Strong data isolation, granular per-object key rotation | Increases metadata/wrapped DEK count and administrative overhead |
| **Per-object / per-file** | Separate DEK for a single file or object | Limits key exposure scope, suits object storage | Requires generating/unwrapping a DEK per object or batch |
| **Per-tenant** | One DEK or set of DEKs belonging to a tenant | Separates permissions and lifecycles across customers | One compromised DEK can affect a large portion of the tenant's data |
| **Per-dataset / per-partition** | DEK used for an entire dataset or partition | Reduces overhead, convenient for batch processing | Larger blast radius of affected data |
| **Per-volume / per-disk** | DEK encrypting a storage volume or database TDE | Transparent to applications, operationally efficient | Does not replace application-layer access control; data can be decrypted while the system is running |

**There is no "more DEKs is always better" rule for every system.** Every choice must balance data sensitivity, access latency, KMS operation costs, metadata storage volume, tenant isolation requirements, and recoverability.

For example, a confidential document storage system might generate a separate DEK for each document, whereas a disk encryption system usually lets the storage layer manage keys per volume or internal structure. An application with 100 million records must weigh the cost of managing 100 million wrapped DEKs before choosing a per-record DEK model.

### 3.1. Separating Keys by Purpose and Environment

Never use the same DEK across dev, staging, and production. Never use one DEK for incompatible cryptographic purposes—such as both encrypting data and acting as a MAC key—outside a vetted design.

In multi-tenant deployments, consider **isolating keys or access permissions per tenant** and binding the tenant ID in metadata/AAD. A system must prevent a tenant A workload from using unwrap permissions on a DEK belonging to tenant B.

### 3.2. When Can a DEK Be Reused?

Reusing a single DEK across multiple encryption operations may be acceptable if the algorithm, nonce management, key usage limits, and threat model all meet requirements. However, it increases the responsibility to guarantee non-overlapping nonces and expands the blast radius upon key compromise.

An easily controlled model is **a separate random DEK per object**; when an object changes, a new DEK can be generated by design. When a single DEK is shared across multiple objects, the system needs a reliable nonce/IV allocation mechanism across processes, hosts, and restarts, as well as a cap on the number of encryptions per key.

## 4. Protecting DEKs with Envelope Encryption

**Envelope encryption** is the practice of encrypting data with a DEK, and then protecting that DEK with another key or management mechanism—typically a KEK in a **KMS (Key Management Service)** or infrastructure backed by an **HSM (Hardware Security Module)**.

This separates two concerns:

- The DEK encrypts an arbitrary amount of data using an efficient symmetric algorithm.
- The KMS/HSM protects the upper-tier key and controls **who can generate, unwrap, use, or administer** keys.

A KMS is a service that manages keys, policies, and APIs; an HSM is a hardware module that protects key material and cryptographic operations within the device's security boundary. A KMS may be backed by an HSM, but that does not mean plaintext DEKs **always** stay inside the HSM: many APIs return a plaintext DEK to the application so the application can encrypt data.

### 4.1. Encryption Flow

Suppose an application `OrderService` needs to store a confidential object:

1. The application authenticates to the KMS using a **workload identity** authorized on the KEK for the corresponding service and environment.
2. The application requests a new DEK. A typical KMS API can return both a **plaintext DEK** and a **wrapped DEK** (wrapped under the KEK).
3. The application encrypts the plaintext with the DEK, using an approved AEAD algorithm, an appropriate nonce, and AAD bound to the data context.
4. The application stores the **ciphertext, authentication tag, nonce, wrapped DEK, and required metadata**. It does not store the plaintext DEK.
5. The application minimizes the lifetime of the plaintext DEK in memory and clears clearable buffers when no longer needed.

### 4.2. Decryption Flow

1. The application authenticates the user and checks access permissions **for the object** at the business layer.
2. The application reads the ciphertext, wrapped DEK, and associated metadata.
3. The authorized application calls the KMS to **unwrap/decrypt the wrapped DEK**, passing the exact context used during wrapping if required by the KMS mechanism.
4. The KMS verifies permissions and key state; if valid, it returns the DEK via the configured interface.
5. The application decrypts using the exact algorithm, nonce, tag, and AAD; if authentication verification fails, **it must not return plaintext**.
6. The application controls how long the DEK and plaintext remain in memory, caches, logs, and crash dumps.

```mermaid
flowchart TD
    A[Authenticated Application] -->|Request data key / unwrap| K[KMS Managing KEK]
    K -->|Session plaintext DEK and wrapped DEK| A
    A -->|DEK + nonce + AAD| E[AEAD encrypt]
    P[Plaintext] --> E
    E --> C[Ciphertext + tag]
    C --> S[(Data Store)]
    A -->|Wrapped DEK + nonce + metadata| S
    S -->|Ciphertext + wrapped DEK + metadata| D[Authorized Read Session]
    D -->|Unwrap wrapped DEK| K
    K -->|DEK after permission check| D
    D -->|AEAD decrypt and verify tag| R[Plaintext for Authorized Caller]
```

The diagram illustrates that **the KMS protects the ability to use the DEK**, while data encryption itself can occur within the application. Therefore, both KMS permissions **and** all places where the plaintext DEK appears must be controlled.

### 4.3. What Metadata Must Be Stored?

An encrypted object can be represented as follows (all string values are illustrative examples, not real secrets):

```json
{
  "formatVersion": 1,
  "algorithm": "AES-256-GCM",
  "keyScope": "object",
  "kekReference": "kms://prod/orders/kek-v3",
  "wrappedDek": "<base64-of-wrapped-DEK>",
  "nonce": "<base64-of-12-byte-nonce>",
  "ciphertextAndTag": "<base64-of-ciphertext-and-tag>",
  "aadSchema": "order-v1",
  "objectId": "order-4821",
  "tenantId": "tenant-27"
}
```

Explanation:

- `algorithm` and `formatVersion` tell the software **how to decrypt properly**, avoiding parameter guesswork.
- `kekReference` and `wrappedDek` identify the right key/mechanism to unwrap the DEK.
- `nonce` is a required input for decryption; with AES-GCM, it is typically stored publicly.
- `ciphertextAndTag` may be the ciphertext concatenated with the authentication tag, depending on format and library.
- `aadSchema`, `tenantId`, and `objectId` must have rules to convert into a **canonicalized AAD byte sequence** that stays consistent between encryption and decryption.

**Metadata must not be blindly trusted.** The application must obtain the authenticated identity/tenant from the request session, verify object read permissions, and bind the data to the correct context. Simply accepting a `tenantId` from client-modifiable JSON does not make AAD an access control mechanism.

### 4.4. Are Encryption Context and AAD the Same?

They may contain similar information such as tenant ID, object ID, and key purpose, but they apply at **two different layers**:

- **KMS encryption context / authenticated metadata:** information the KMS can bind to DEK wrap/unwrap operations and authorization policies, depending on the API/provider.
- **AEAD AAD (Additional Authenticated Data):** data that is not encrypted, yet is authenticated **together with the ciphertext** during data encryption.

If the KMS uses context when wrapping a DEK, the application typically must supply **the exact same context** when unwrapping. If AES-GCM uses AAD, the application must supply **the exact same AAD bytes** when decrypting. One layer does not automatically substitute for the other.

For example, AAD might contain `tenantId + objectId + schemaVersion` in a fixed byte layout. Changing field order, character encoding, or mutable values can render data undecryptable. Consequently, **AAD construction must be versioned**.

## 5. Cryptographic Requirements a DEK Must Satisfy

### 5.1. Key Generation Source and Key Length

A DEK requires sufficient randomness, generated via a **CSPRNG** (cryptographically secure pseudorandom number generator) or a trusted KMS/HSM key generation function. Never generate a DEK from `Math.random()`, timestamps, unvetted UUIDs, hardcoded strings, or user-memorized passwords.

For AES, valid key lengths are **128, 192, or 256 bits**. A common choice is **AES-256-GCM** with a 32-byte DEK and a 128-bit authentication tag; exact values must still comply with applicable standards, libraries, policies, and the system's threat model.

**Note:** Generating a high-entropy random DEK differs from **deriving** a key from another secret. If an architecture uses a KDF such as HKDF, it must explicitly specify the key material source, salt/info, purpose separation, and source rotation strategy. Never invent a custom key derivation scheme using arbitrary string concatenation or raw hashing.

### 5.2. Using Authenticated Encryption (AEAD)

**Authenticated Encryption with Associated Data (AEAD)** protects both plaintext confidentiality and detects unauthorized tampering with the ciphertext or AAD. AES-GCM and ChaCha20-Poly1305 are common AEAD examples in appropriate contexts.

With **AES-GCM**:

- The **nonce/IV** must be managed properly; a common example is a 96-bit (12-byte) nonce.
- **Never reuse the same nonce with the same DEK.** This is a critical flaw that can break both confidentiality and authenticity.
- The nonce does not need to be secret, but it must be stored and retrieved accurately.
- The authentication tag must be **successfully verified by the library before accepting the plaintext**.
- If the tag or AAD is invalid, decryption must fail; never ignore errors or return "partially decrypted" data.

Using a 96-bit random nonce reduces collision probability within a bounded usage scope, but **does not guarantee absolute uniqueness** across many encryptions under the same DEK. The system must enforce per-key encryption limits per design/applicable standards and implement a cross-host nonce generation strategy that avoids collisions. When fresh data gets a dedicated per-object DEK, nonce management is typically simpler.

Never use **AES-ECB** to protect sensitive data because it leaks repeating structure. Likewise, never hand-roll AES-CBC combined with a MAC without a vetted design and implementation.

### 5.3. Authorization Workflow Before Using a DEK

Merely having permission to call KMS does not imply permission to read all data. The application must still check user access permissions on the record/object. Similarly, permission to read ciphertext in a DB must not implicitly grant permission to unwrap the DEK.

A typical policy separates roles:

- **Key administrator:** manages KMS resource configuration, permissions, rotation schedules, and state.
- **Workload identity:** allowed to call only required operations such as generate data key or unwrap within its assigned prod/tenant scope.
- **Data owner / application authorization:** decides which user is allowed to view which object.
- **Auditor:** reads logs and configurations for auditing without permission to decrypt data.

Even a **non-exportable** KEK can be abused if an attacker compromises an identity authorized to call unwrap/decrypt arbitrarily. Protecting DEKs requires permission scoping, monitoring, and response procedures for compromised identities.

## 6. Java Example: Encrypting Content with an Existing DEK

The following snippet demonstrates the **data encryption portion using a DEK**, leveraging the Java Cryptography Architecture (JCA) with AES-256-GCM. It assumes each object has a **fresh DEK generated by a KMS or approved key-provisioning mechanism**; the code **does not implement a KMS**, does not persist the DEK, and does not replace authentication/authorization design. This is a minimal example to illustrate data flow.

```java
import java.security.GeneralSecurityException;
import java.security.InvalidKeyException;
import java.security.SecureRandom;
import java.util.Objects;
import javax.crypto.Cipher;
import javax.crypto.spec.GCMParameterSpec;
import javax.crypto.spec.SecretKeySpec;

public final class DekAesGcm {
    private static final int DEK_BYTES = 32;      // AES-256
    private static final int NONCE_BYTES = 12;    // 96-bit nonce
    private static final int TAG_BITS = 128;
    private static final SecureRandom RANDOM = new SecureRandom();

    private DekAesGcm() {}

    // Illustrative record; in production, defensively copy byte arrays.
    public record Payload(byte[] nonce, byte[] ciphertextAndTag) {}

    public static Payload encrypt(byte[] dek, byte[] plaintext, byte[] aad)
            throws GeneralSecurityException {
        validateKey(dek);
        Objects.requireNonNull(plaintext);
        Objects.requireNonNull(aad);

        byte[] nonce = new byte[NONCE_BYTES];
        RANDOM.nextBytes(nonce);

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(
                Cipher.ENCRYPT_MODE,
                new SecretKeySpec(dek, "AES"),
                new GCMParameterSpec(TAG_BITS, nonce));
        cipher.updateAAD(aad);

        // JCA returns ciphertext and tag in a single byte array.
        return new Payload(nonce, cipher.doFinal(plaintext));
    }

    public static byte[] decrypt(byte[] dek, Payload payload, byte[] aad)
            throws GeneralSecurityException {
        validateKey(dek);
        Objects.requireNonNull(payload);
        Objects.requireNonNull(aad);
        if (payload.nonce() == null || payload.nonce().length != NONCE_BYTES) {
            throw new IllegalArgumentException("Invalid nonce");
        }

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(
                Cipher.DECRYPT_MODE,
                new SecretKeySpec(dek, "AES"),
                new GCMParameterSpec(TAG_BITS, payload.nonce()));
        cipher.updateAAD(aad);

        // Wrong key, nonce, AAD, ciphertext, or tag => authentication failure.
        return cipher.doFinal(payload.ciphertextAndTag());
    }

    private static void validateKey(byte[] dek) throws InvalidKeyException {
        if (dek == null || dek.length != DEK_BYTES) {
            throw new InvalidKeyException("This example requires an AES-256 DEK (32 bytes)");
        }
    }
}
```

Example service-layer invocation (pseudocode):

```text
# Step 1: Authenticate workload and authorize object write.
# Step 2: KMS issues plaintext DEK + wrapped DEK for the specified KEK.
aad = encodeCanonical(tenantId, objectId, aadSchemaVersion)
payload = DekAesGcm.encrypt(plaintextDek, plaintextObject, aad)

store(
  ciphertextAndTag = payload.ciphertextAndTag,
  nonce = payload.nonce,
  wrappedDek = kmsResult.wrappedDek,
  keyReference = selectedKek,
  aadSchemaVersion = aadSchemaVersion
)

# Step 3: Minimize plaintext DEK lifetime in memory.
# On read: authorize -> fetch metadata -> KMS unwrap -> decrypt -> return data.
```

**Limitations of the example:**

1. `SecureRandom` generates a random nonce; real programs must control invocation counts per DEK and nonce collision risk. The example assumes **each object has its own DEK**, avoiding unbounded reuse of one key.
2. `Payload` holds mutable arrays for brevity; a production API model must control copying, mutation, and access permissions to those arrays.
3. Plaintext DEK bytes can be zeroed out of application-managed buffers when finished (e.g., `Arrays.fill`), **but full erasure of all copies** created by the JVM, JCA, native libraries, or the OS cannot be guaranteed. Never store DEKs in `String`s, logs, or long-lived objects.
4. JCA itself **does not** handle IAM, tokens, KMS policies, auditing, key inventory, wrapped DEK storage, backup, and recovery. Those must be designed at the system level.
5. AAD data must follow a consistent encoding rule, such as a length-prefixed format or canonicalized structure, avoiding ambiguous concatenation across fields.
6. **Never** expose keys, plaintext, or internal buffers in exceptions/logs upon authentication failure.

## 7. DEK Lifecycle

A DEK does not merely have an "in use" state. The full lifecycle—creation, activation, provisioning, storage, rotation, revocation, and destruction—must be managed.

| Stage | Secure Operational Practice | Evidence to Retain |
| --- | --- | --- |
| **Generate** | Generate DEK via CSPRNG or approved KMS/HSM function; bind purpose and key scope | Key generation configuration, key issuance logs |
| **Provision** | Bind DEK to the object/tenant and corresponding KEK; deliver plaintext DEK only to needed workloads | Key catalog or object metadata, request logs |
| **Use** | AEAD with valid nonce/AAD; restrict decrypt permissions and plaintext DEK memory lifetime | Access logs, authorization tests |
| **Store** | Store only wrapped DEK or equivalently protected form; separate DB and KMS permissions | Data schema, KMS policy, backup checks |
| **Rotate** | Generate new DEK for new data or re-encrypt existing data when policy/risk requires | Migration plan, decryption verification results |
| **Suspend / Revoke** | Block workloads from obtaining DEKs or using new keys; assess existing plaintext DEK copies | Access revocation logs, disable/revoke events |
| **Retain / Recover** | Maintain ability to read valid data within retention period, including backups/snapshots; practice restores | Retention records, DR test results |
| **Destroy** | Confirm no remaining data needs decryption, no lingering copies or retention obligations; delete/deactivate key material via supported mechanism | Approval tickets, destruction logs, dependency confirmation |

### 7.1. DEK Cryptoperiod

A **cryptoperiod** is the time span during which a key is authorized for specific cryptographic operations. Distinguish between:

- **Encrypt-active period:** the DEK is permitted to encrypt new data.
- **Decrypt-only period:** no new data is encrypted with it, but the old DEK may still be needed to read historical ciphertext.
- **Retention period:** protected key copies or recovery capability are still kept per retention policy, even if unavailable for routine business application use.

There is no mandatory universal number of days for DEK rotation across all systems. The right interval depends on DEK scope, data sensitivity, encryption count, exposure risk, algorithm type, contractual requirements, and re-encryption feasibility.

With per-object DEKs, a key can be generated **once when writing the object** and never used to encrypt any other new object. When the object needs to be rewritten or an incident occurs, the application can generate a new DEK and re-encrypt the corresponding object.

### 7.2. Distinguishing Three Commonly Confused Operations

| Operation | What Changes? | Is Old Data Re-encrypted? | When to Use? |
| --- | --- | --- | --- |
| **Rotate KEK** | Switches to a new KEK or KEK version for wrapping future DEKs | **Not automatically** | KEK management cycle, key hierarchy changes |
| **Rewrap DEK** | Keeps the same DEK, replaces the wrapper from old KEK to new KEK | **No** | KEK migration, wrapping policy change, KMS provider change |
| **Rotate DEK and re-encrypt** | Generates a new DEK and re-encrypts plaintext or existing data | **Yes** | Suspected DEK compromise, algorithm change, data isolation scope change |

If an attacker has already obtained the **plaintext DEK**, rewrapping that same DEK under a new KEK **does not invalidate** the copy the attacker holds. Re-encrypting with a new DEK and assessing related ciphertexts/backups must be evaluated.

If an attacker only obtained the **wrapped DEK** without unwrap permissions or the KEK, the risk profile differs; configuration, IAM permissions, and potential KMS API abuse must still be assessed.

### 7.3. Revoking a DEK vs. Revoking KMS Permissions

Some systems do not manage DEKs as standalone resources and only store **wrapped DEKs**. In that case, "revoking a DEK" can involve a set of actions:

- Revoking unwrap permissions on the KEK or locking compromised workload credentials.
- Discontinuing use of the associated ciphertext/wrapped DEK or migrating the object to a new DEK.
- Clearing clearable DEK copies in memory/caches and terminating service sessions holding them.
- Reviewing logs of when the DEK was unwrapped prior to revoking permissions.
- Assessing dependencies of historical data, backups, and recovery requirements.

**Disabling a KEK cannot remotely erase plaintext DEKs already copied out of KMS.** "Cryptographic erasure" requires proving that no usable key copies remain outside the destruction scope and that the associated data truly can only be decrypted by that key.

## 8. DEK Backup, Recovery, and Availability

Losing a DEK can result in permanent data loss, even when ciphertext and disks remain intact. Therefore, confidentiality goals must be balanced against controlled recoverability.

### 8.1. What Must Be Kept Alongside Ciphertext?

To decrypt data in the future, a system typically needs:

- Complete, unmodified ciphertext and authentication tag.
- Nonce/IV, algorithm, schema version, and AAD or the exact way to reconstruct AAD.
- Wrapped DEK along with how to identify the KEK/unwrapping mechanism.
- Operational KMS/HSM permissions and infrastructure, or a tested recovery plan.
- Owner/tenant/object metadata to bind decryption to authorized requests.

For example, if a database backup contains ciphertext and wrapped DEKs **but the KEK is unrecoverably lost**, the backup can become useless. Conversely, if a backup also contains plaintext DEKs, data exposure risk increases sharply. Backup and DR must be designed for **both data and key usability**, following the KMS/HSM provider's model.

### 8.2. Multi-Region and Migration Considerations

Each KMS service has its own multi-region key, replication, or recovery mechanisms. Never assume a wrapped DEK from region A can be unwrapped by a KEK with the same alias in region B. **Identical aliases do not prove identical key material**; compatibility must be verified against the architecture and provider.

When changing KEKs or migrating clouds/providers, establish a structured process:

1. Inventory objects, wrapped DEKs, versions, key references, and backups.
2. Prepare the new KEK, API permissions, and rollback plan.
3. Pilot rewrapping on sample data; verify decryption on the target system.
4. Migrate in checkpointed batches; record state, never log plaintext DEKs.
5. Verify reading historical data, new data, and DR before disabling permissions on the old KEK.
6. Destroy the old KEK only when no dependent wrapped DEKs or backups remain that the organization must read.

If migrating regions or providers by **unwrapping into a plaintext DEK and rewrapping**, the intermediate node must fall within a trusted boundary, be hardened, and be clearly audited.

## 9. Typical Risks and Controls

| Mistake | What Can Happen? | Risk Mitigation |
| --- | --- | --- |
| **Storing plaintext DEK in DB, config, or source code** | Anyone who reads the data store can decrypt the data | Use wrapped DEKs; separate DB and KMS permissions; never hardcode secrets |
| **Reusing AES-GCM nonce with the same DEK** | Can break both confidentiality and authenticity | Design for unique nonces, cap encryptions per DEK, prefer per-object key isolation when appropriate |
| **Using weak random keys** | Attackers can guess or deduce the key | Use approved CSPRNG/KMS; avoid timestamps/passwords directly |
| **Ignoring authentication tag failures** | Risk of processing tampered or corrupted data | Fail closed; only use plaintext after AEAD authentication succeeds |
| **Granting overly broad unwrap permissions** | An attacker with valid credentials can mass-decrypt data | Dedicated workload identities, least privilege, encryption context, and monitoring |
| **Caching DEKs for too long** | Memory dumps or process compromise expose additional data | Bound cache TTL/entry count, protect memory and secrets, audit during incidents |
| **Logging DEKs, plaintext, or sensitive KMS requests** | Logs become a widespread secret exposure vector | Log only key ID, action, caller, outcome, and appropriate correlation IDs |
| **Rotating KEK and assuming DEKs changed** | Compromised DEKs still decrypt old data | Distinguish rewrap from re-encrypt; remediate the actually compromised key tier |
| **Deleting KEK/DEK before inventorying backups** | Loss of ability to recover legitimate data | Check dependencies and rehearse restores prior to destruction |
| **Sharing one DEK across multiple tenants** | One incident can spread across multiple customers' data | Isolate DEK/KEK scopes, authorization, and AAD per tenant |
| **Putting tenant ID in AAD without authorization checks** | Attackers can access unauthorized objects through a valid API | Business-layer authorization independent of cryptographic integrity checks |
| **Not versioning algorithms and AAD schemas** | After software upgrades, old data becomes undecryptable | Store `formatVersion`/`algorithm`/`aadSchema`; run compatibility tests |

### 9.1. Where Do the Biggest Risks Lie in Practice?

Not every DEK incident starts with hackers extracting KEK bytes from an HSM. More common paths that must be analyzed include:

- A workload is compromised, then calls KMS unwrap using the application's permissions.
- IAM/KMS policies mistakenly grant permissions to administrative accounts or development environments.
- Plaintext DEKs are written into debug logs, exceptions, crash dumps, or telemetry.
- Services cache DEKs indefinitely, expanding the window and scope of exploitation.
- Encryption reuses nonces, handles AAD inconsistently, or ignores authentication failures.
- Backups/replicas retain uninventoried older key copies.
- APIs grant overly broad ciphertext read and decrypt permissions without checking tenant/object ownership.

Advertising a system as "using an HSM" **does not automatically eliminate** these attack paths. You must trace **the entire path of the DEK** from generation until data use and key destruction.

## 10. Design Example: Encrypting Invoice Files

Suppose a SaaS service stores invoice files for multiple customers. Each file belongs to a tenant and contains sensitive information; the application stores files in object storage and uses a KMS to manage production KEKs.

**Illustrative requirements:**

- Tenant A must never decrypt tenant B's files.
- If one file's DEK is compromised, it must not directly compromise all other files.
- The system must be able to recover files from backups after KEK rotation.
- Operations must be able to determine who used unwrap capability and when.

### 10.1. Chosen Design

1. **Each new file has its own AES-256 DEK**, generated via an approved KMS mechanism.
2. Use **AES-GCM** with a fresh nonce for file encryption; the authentication tag is stored alongside the ciphertext.
3. The KMS wraps the DEK under a per-tenant or tenant-group KEK, with granular authorization depending on the key management model.
4. Store ciphertext in object storage; store wrapped DEK, nonce, tag, algorithm, key reference, and AAD schema in integrity-protected metadata.
5. Use AAD binding `tenantId`, `fileId`, and format version. On read, the API authenticates the user and checks file permissions against trusted server-side data.
6. KMS call permissions are restricted to the workload identity of the right environment; object storage reader accounts do not implicitly have unwrap permissions.
7. Log KMS operations, policy changes, and file access at metadata level; strictly never log DEKs or plaintext bytes.
8. When KEK rotation is needed, rewrap dependent DEKs and test historical data reads. When **a single DEK is suspected compromised**, generate a new DEK, re-encrypt the corresponding file, and assess backups.

### 10.2. Three Incidents Requiring Different Responses

**Incident A — DB/object storage is read without KMS permissions:** the attacker obtains ciphertext and wrapped DEKs, but lacks unwrap permissions. Assess metadata leakage, verify KMS policies remain intact, investigate other access paths, and remediate affected data based on risk level.

**Incident B — Workload credentials are compromised:** the attacker can call KMS with the workload's permissions and decrypt files accessible to that workload. Revoke credentials, lock permissions, correlate KMS/object access logs, determine exfiltration scope, and evaluate rotating DEKs/KEKs and tightening API restrictions.

**Incident C — One file's plaintext DEK appears in logs:** the wrapped DEK and an intact KEK do not mitigate this risk. Purge/contain the log entries, audit who read the logs and related file, generate a new DEK to re-encrypt the file content, review snapshots/backups, and prevent similar logging.

### 10.3. Pre-Production Design Review Checklist

| Verification Question | Sign of Compliance |
| --- | --- |
| Where is the DEK generated? | Approved CSPRNG/KMS; not from timestamps or hardcoded values |
| Where does the DEK exist in plaintext? | Only in components that require processing, with bounded lifetime and access controls |
| What data does the DEK encrypt? | Clear scope; impact of single-DEK compromise is understood |
| What metadata does ciphertext require? | Complete nonce, tag, format, key reference, wrapped DEK, and AAD schema |
| How are nonces managed? | Never reused with the same DEK, with enforced usage limits |
| Who is permitted to unwrap? | Exact workload identity, exact environment, exact scope |
| Do object reads verify tenant and permissions? | Server-side authorization present, not relying solely on client-sent metadata |
| Does KEK rotation affect old data? | Rewrap/testing procedure and decrypt-only access when needed |
| What happens if DEK compromise is suspected? | Runbook for DEK rotation, re-encryption, and log/replica investigation |
| Can data be recovered? | Backup/restore tested together with the DEK unwrapping path |
| Can anomalous access be detected? | Tested KMS audit, business logs, and alerts |

## 11. Self-Check Exercises

**Question 1.** An application stores `ciphertext`, `nonce`, `wrappedDek`, and `kekReference` in the same database table. Is this a flawed design merely because everything sits side-by-side?

**Hint:** Not necessarily. Nonces and wrapped DEKs can be stored alongside ciphertext if the DEK wrapping mechanism is secure, the key reference grants no permissions, KMS permissions are properly scoped, and metadata is integrity-checked and authorized. What is dangerous is storing **plaintext DEKs** or granting overly broad unwrap permissions.

**Question 2.** An AES-GCM DEK is used to encrypt 50 million records across multiple instances. Each instance independently generates a random 12-byte nonce. Can we conclude the system definitely will not repeat a nonce?

**Hint:** No. Random nonces carry collision probability; the encryption volume and nonce generation/counting scheme must be evaluated and bounded. You can design unique nonce allocation across instances or reduce key-sharing scope with dedicated DEKs per object or small batch.

**Question 3.** The operations team rotates to a new KEK and rewraps all old DEKs. A plaintext copy of one DEK had previously been leaked. Is the risk eliminated?

**Hint:** Not yet. The leaked DEK can still decrypt ciphertext produced with it. You must evaluate replacing the DEK and re-encrypting data, handling backups/logs, and investigating the incident scope.

**Question 4.** To "increase security," the dev team deletes all older KEK versions immediately upon deploying a new KEK, without testing historical data restore. What is the problem?

**Hint:** Old wrapped DEKs or backups depending on the old KEK may become impossible to unwrap, causing data loss. You must inventory dependencies, rewrap appropriately, test decryption, and obtain approval before destruction.

**Question 5.** An API lets users supply `tenantId`, then the application puts that value into AES-GCM AAD and decrypts successfully. Is that sufficient proof that the user is authorized to view that tenant's data?

**Hint:** No. AAD protects context binding and integrity, not authentication and business authorization. The server must determine the tenant and file/object permissions from the authenticated identity and trusted data sources.

## 12. Key Takeaways

- **A DEK is a key that directly encrypts data**, typically symmetric. **A KEK protects DEKs** in envelope encryption, while KMS/HSM systems help manage permissions and key lifecycles.
- **A plaintext DEK is a sensitive asset.** Limit its residence in memory, never store it in plaintext alongside ciphertext, never log it, and never grant unwrap permissions broader than necessary.
- **AES-GCM requires non-repeating nonces with the same DEK** and authentication tag verification. AAD must be constructed and reconstructed accurately, while authorization must be enforced by the application.
- **DEK scope determines the blast radius upon compromise:** per-object reduces cross-impact but increases metadata and management operations.
- **KEK rotation, DEK rewrapping, and re-encryption with a new DEK are three distinct operations.** In particular, rewrapping cannot rescue data if the plaintext DEK was exposed.
- **Recoverability is part of key security:** metadata, wrapped DEKs, and corresponding unwrapping capability must be retained for data within its retention period; test before destroying.
- **Access control and auditing are as important as cryptography:** no DEK design is safe if a compromised workload can unwrap every key without restriction or detection.

### References for Further Study

- **NIST SP 800-57 Part 1:** cryptographic key management principles, key roles, cryptoperiods, and key lifecycles.
- **NIST SP 800-38D:** Galois/Counter Mode (GCM) authenticated encryption, including IV/nonce requirements.
- **NIST SP 800-130:** framework for designing cryptographic key management systems.
- **OWASP Cryptographic Storage Cheat Sheet:** practical guidance for data encryption, key management, and risk mitigation in applications.

These references help guide practice selection and evaluation; concrete implementations still depend on KMS capabilities, threat models, standards, and organizational policies.
