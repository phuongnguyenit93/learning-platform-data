# Encryption key and decryption key

## 1. What are an encryption key and a decryption key?

An **encryption key** is cryptographic material used by an algorithm to transform **plaintext** into **ciphertext**. A **decryption key** is cryptographic material used to recover plaintext from valid ciphertext. These two names describe **roles in operations**, and do not necessarily imply two different secret values.

In **symmetric cryptography**, the encrypting side and the decrypting side normally use **the same secret key** `K`. With AES-GCM, for example, `K` can be a securely and randomly generated 128-bit or 256-bit AES key. The same material `K` serves both operations, even though algorithms and libraries may perform different internal computational steps during encryption and decryption.

```mermaid
flowchart LR
    P["Plaintext"] --> E["Encrypt"]
    K["Secret key K"] --> E
    E --> C["Ciphertext + authentication tag"]
    C --> D["Decrypt + verify tag"]
    K --> D
    D --> P2["Authenticated plaintext"]
```

Conversely, in **asymmetric encryption**, a public key may be used to encrypt and the corresponding private key used to decrypt, depending on the scheme. Never directly apply asymmetric encryption rules to AES keys.

This lesson belongs to the **Symmetric Cryptography** chapter of module `SECURITY_KEY_MANAGEMENT_FUNDAMENTALS`. It connects key usage to the full lifecycle of generation, provisioning, storage, usage, rotation, revocation, and destruction; while linking KMS/HSM, envelope encryption, access permissions, auditing, and the risks of poor key management.

After this lesson, you will be able to:

- Distinguish **encryption/decryption roles** from **key material identity**, especially in AES versus asymmetric schemes.
- Describe the components required for authenticated encryption and decryption: key, nonce/IV, ciphertext, authentication tag, and AAD.
- Explain why knowing ciphertext and algorithm is still insufficient to decrypt without the proper key.
- Separate **encrypt** and **decrypt** permissions in applications using KMS, even when both refer to one logical key.
- Design DEK/KEK flows, rotation, backups, and incident handling while preserving readability of older data.
- Read and implement a Java AES-GCM example illustrating safe encryption/decryption operations in principle.

## 2. Symmetric cryptography: one secret, two operations

In a symmetric encryption scheme, general notation:

\[
C = \operatorname{Enc}_{K}(P)
\]

\[
P = \operatorname{Dec}_{K}(C)
\]

where `P` is plaintext, `C` is ciphertext, and `K` is the secret key. When considering authenticated encryption (*Authenticated Encryption with Associated Data — AEAD*) like AES-GCM, a more accurate representation is:

\[
(C,T) = \operatorname{Encrypt}(K,N,P,A)
\]

\[
\operatorname{Decrypt}(K,N,C,T,A) =
\begin{cases}
P & \text{if authentication succeeds}\\
\bot & \text{if data or context is invalid}
\end{cases}
\]

Here:

| Symbol / term | Role | Is it secret? |
| --- | --- | --- |
| `K` — symmetric key | Secret used in both encryption and decryption | **Yes** |
| `P` — plaintext | Pre-encryption data, present only at authorized processing points | **Can be highly sensitive** |
| `C` — ciphertext | Encrypted data | **Not a key**, though it may still carry sensitive metadata |
| `N` — nonce/IV | Per-operation value; helps ensure uniqueness in the encryption mode | Usually **no**, but must obey generation/usage rules |
| `T` — authentication tag | Information verifying integrity and validity of ciphertext/AAD | Usually **no** |
| `A` — AAD | Associated data authenticated without encryption, e.g., tenant or record identifier | Not necessarily secret; must match on decryption |

**Successful decryption requires** not only "having the right key," but also the right algorithm/mode, right nonce/IV, intact ciphertext and tag, and exact AAD if used during encryption. With AEAD, applications must **reject decryption output if tag verification fails**.

### 2.1. Does an encryption key "turn into" a decryption key?

In standard AES, there is no need to generate an independent secret for decryption: the same **key material** is fed into the algorithm in encrypt or decrypt mode. Libraries may compute *round keys* or a different internal **key schedule** for each direction, yet those intermediate structures are not a public/private key pair and need not be stored as two separate business secrets.

In some key management systems, **the same logical key** can support both `Encrypt` and `Decrypt` calls. IAM policies can still allow one identity to **only call Encrypt**, another to **call Decrypt**, or both. The distinction lies in **operation permissions**, not necessarily two separate key materials.

### 2.2. Four cases to avoid confusing

| Case | Encryption key | Decryption key | Notes |
| --- | --- | --- | --- |
| **Symmetric AES-GCM** | Secret `K` | Same secret `K` | One key, two operations; requires nonce and tag management. |
| **Asymmetric encryption** | Usually recipient's public key | Corresponding private key | Two mathematically related key values per scheme. |
| **Data encrypted with DEK and DEK wrapped with KEK** | DEK directly encrypts data; KEK wraps DEK | DEK decrypts data; KEK unwraps DEK | Two **key tiers with two purposes**, not a public/private pair. |
| **HMAC authentication code** | Shared secret to compute MAC | Shared secret to verify MAC | This is a MAC, **not data encryption/decryption**. |

## 3. Is keeping the key secret enough?

Key secrecy is critical for **confidentiality**, yet encryption design must also address **integrity** and binding data to the right context.

If an application uses an unauthenticated encryption mode and an attacker modifies ciphertext, decryption can yield altered plaintext silently in some scenarios. Therefore, for application data encryption, prefer approved **AEAD** modes like AES-GCM with authentication tag verification.

A proper processing scheme should:

1. Select an algorithm and key length from an approved list.
2. Generate keys from a cryptographically secure random source.
3. Generate nonces/IVs per the exact rules of the encryption mode.
4. Use identical context-binding AAD/metadata during encryption and decryption.
5. Accept plaintext only after authentication succeeds.
6. Never log, leak, or retain plaintext/plaintext keys beyond necessary scope.

**Note:** AEAD provides message authentication **relative to parties holding the secret key**. If multiple services all have permission to encrypt with one key, a ciphertext with a valid tag does not prove *which specific service* created it. Principal attribution requires IAM, write workflows, digital signatures, or audit trails depending on requirements.

### 3.1. Nonce/IV is not an encryption key

In AES-GCM, every encryption using **the same key** must use a **non-colliding** nonce per mode requirements. A securely generated 96-bit random nonce is common for examples and many workloads, but when data volumes grow or collision margins matter, use a vetted nonce-generation strategy and per-key usage limits.

```text
Call 1: Encrypt(K, nonce-001, plaintext-A, AAD) -> ciphertext-A, tag-A
Call 2: Encrypt(K, nonce-002, plaintext-B, AAD) -> ciphertext-B, tag-B
Do not: Encrypt(K, nonce-001, plaintext-C, AAD) -> ...
```

**Reusing a nonce with the same AES-GCM key can severely impact both confidentiality and integrity.** Changing a nonce is not rotating a key; rotating a key does not mean you can ignore nonce control in subsequent encryptions.

Do not confuse a nonce with a *salt*. Salts typically protect inputs to key derivation (especially from passwords); nonces are per-encryption parameters. They serve different purposes and follow different management rules.

### 3.2. AAD binds ciphertext to business context

Suppose a system encrypts two customers' account numbers using the same mechanism. If encrypted data can be copied across records without the application verifying context, there is a risk of **swapping valid ciphertexts**.

You can put `tenantId`, `recordId`, data type, or format version into AAD. During decryption, the application provides the **exact AAD bytes** tied to the encrypted record; if AAD differs, tag verification fails. AAD is normally unencrypted, so **never place sensitive data in AAD** unless exposing that metadata is acceptable.

Standardize byte representation and versioning of AAD to avoid bugs when one service is written in Java and another in a different language.

## 4. Key material, key identifier, key version, and key alias

To use keys correctly, distinguish:

| Component | Function | Example |
| --- | --- | --- |
| **Key material** | Secret bits directly participating in cryptography | 256-bit AES key |
| **Key ID** | Identifier of a logical key resource | `keys/customer-prod` |
| **Key version** | Identifier of a key material generation | `v3` |
| **Key alias** | Indirect reference name pointing to a key or version depending on system | `alias/customer-data-current` |
| **Cryptoperiod** | Time span a key is permitted for one or more operations | Validity window for new encryptions |
| **Key policy / IAM** | Defines which identities can perform what actions on a key | Service A gets `Encrypt`, service B gets `Decrypt` |

Never treat `keyId` or `version` as a copy of the secret key. They are typically lookup and audit metadata; **they cannot decrypt data without authorized access to key material or a valid cryptographic service**.

A logical key can have multiple generations of key material. An application encrypts new data with `v3` while still needing `v1` to read historical records. Changing the default version does not alter old ciphertexts. Some KMSs embed version info inside ciphertext blobs; others require the application to store additional metadata. Follow the specific provider's API.

## 5. DEK and KEK: two key tiers in envelope encryption

In data-heavy applications, a common architecture is **envelope encryption**:

- **DEK — Data Encryption Key:** symmetric key directly used to **encrypt and decrypt data**.
- **KEK — Key Encryption Key:** key used to **wrap/unwrap DEKs**, typically protected by KMS/HSM.

This separation is **by purpose**, not meaning every encrypt operation uses a KEK or every decrypt operation happens inside KMS. A DEK still both encrypts and decrypts **data**; the KEK protects the **DEK material**.

```mermaid
flowchart TB
    K["KEK in KMS/HSM"] -->|"Wrap / unwrap"| W["Wrapped DEK"]
    D["Short-lived plaintext DEK in authorized process"] -->|"AES-GCM encrypt / decrypt"| C["Data ciphertext + tag"]
    D -.->|"Wrapped"| W
    S[("Data Store")] --- W
    S --- C
    S --- M["Key ID, version, nonce, allowed metadata"]
```

### 5.1. Data encryption flow with envelope encryption

1. An authorized application asks KMS to **generate a DEK** or retrieve one via an approved flow.
2. KMS may return an ephemeral **plaintext DEK** and a **KEK-wrapped DEK**, or support a different cryptographic execution model depending on the service.
3. The application uses the plaintext DEK **in memory only as needed**, picks proper nonce/AAD, and applies AES-GCM to the data.
4. Store **ciphertext + tag + nonce + wrapped DEK + metadata**. Never write plaintext DEKs into databases, files, logs, or error reports.
5. Restrict plaintext DEK lifetime in memory and harden process protection; in Java, complete erasure of all secret copies created by the runtime/libraries cannot be guaranteed.

### 5.2. Decryption flow

1. The application authenticates identity and **business read permissions** before retrieving data.
2. Read ciphertext, wrapped DEK, and metadata; reject key references outside permitted scope.
3. Send wrapped DEK to KMS/HSM to **unwrap** via an appropriately authorized API; bind encryption context/AAD if supported.
4. Use the unwrapped DEK to perform AES-GCM decryption with the exact nonce and AAD.
5. **Accept plaintext only if tag verification passes**, then return data to the authorized principal and clean up sensitive memory within runtime capabilities.

### 5.3. What envelope format should be stored?

**Illustrative** example, not a mandatory contract for every KMS:

```json
{
  "envelopeFormat": 1,
  "dataAlgorithm": "AES-256-GCM",
  "kekId": "customer-data/prod",
  "kekVersion": "v3",
  "encryptedDek": "<base64-wrapped-DEK>",
  "nonce": "<base64-12-byte-nonce>",
  "ciphertextAndTag": "<base64-ciphertext-with-auth-tag>",
  "aad": {
    "tenantId": "tenant-42",
    "recordId": "record-123"
  }
}
```

**Not every field is mandatory** if the KMS API already packages versions or metadata into its blob. When passing `kekId` from a record to KMS, validate against an allowlist, environment, and tenant scope; never let untrusted data choose an arbitrary key that the service identity happens to have access to.

AAD fields must serialize to **identical** bytes during encryption and decryption; if storing a JSON object, define canonical serialization or versioned AAD-derivation data. KMS verification context and application AES-GCM AAD can be **two distinct mechanisms** and must be passed to their respective APIs properly.

## 6. Generating and deriving encryption/decryption keys safely

### 6.1. Cryptographically random keys

Symmetric keys used directly for AES should be generated by a **CSPRNG** or trusted KMS/HSM key generation. For example, AES supports **128-, 192-, and 256-bit** key lengths; choose a level matching standards and deployment environment.

Never use directly as a key:

- Constant strings such as `"1234567890123456"` or `"secret-key"`.
- Timestamps, customer codes, order numbers, standard UUIDs, or random numbers from `java.util.Random`.
- Plain hashes of guessable passwords without a password-hardened derivation process.
- Keys hardcoded in source code, broadly shared unprotected environment variables, container images, or deployment docs.

**String length does not equal key randomness.** A predictable 32-character string does not have the security strength of a securely randomly generated 256-bit key.

### 6.2. Keys derived from root material

If an application holds a **high-entropy** input secret and needs multiple keys for distinct purposes, use an approved KDF such as HKDF with dedicated context per application/purpose. This separates keys for encryption, MAC, or other services cleanly.

If the input source is a **user password**, use a password-dedicated KDF such as Argon2id or an internally approved standard with a salt and appropriate cost parameters; never treat plain HKDF as sufficient against password guessing. Whenever possible, let KMS/HSM generate DEKs rather than asking users or developers to construct keys manually.

### 6.3. Never reuse one key for every purpose

One secret key can be used for **encrypt and decrypt operations within a single scheme**, yet that does not permit reusing that key for **HMAC, multiple algorithms, multiple environments, or multiple tenants** arbitrarily.

For example, enforce clear separation:

```text
customer-data/prod/encryption-key
customer-data/staging/encryption-key
billing/prod/encryption-key
billing/prod/hmac-key
```

Separating keys by purpose and scope limits blast radius on secret exposure, reduces IAM mistakes, and allows independent rotation schedules. Granularity must balance threat model, regulations, and operational overhead.

## 7. Using KMS/HSM and separating encrypt/decrypt permissions

A system can use the same key material while **separating permissions by operation**:

| Illustrative role | Key permissions | Rationale |
| --- | --- | --- |
| **Writer/producer** | Encrypt or data-key creation within approved scope | Write new data without necessarily reading historical plaintext. |
| **Reader/consumer** | Conditional decrypt after data permission check | Read valid records when business logic requires. |
| **Key administrator** | Create, configure, manage key lifecycle | Not implicitly allowed to decrypt customer data. |
| **Security auditor** | Read metadata, policies, logs | Not implicitly allowed to encrypt or decrypt data. |
| **Incident responder** | Conditional, time-bound emergency access | Contain incidents, control recovery, with post-incident review. |

For instance, an **ingest** service may only need permission to encrypt and write ciphertext, whereas a **fulfillment** service needs to decrypt to process orders. Both identities can be granted different API action sets on the same KMS key, while **data read access must still be enforced at the business layer**. `Decrypt` permission on a KEK does not mean the caller may read every record protected by that KEK.

In practice, APIs like `Encrypt`, `Decrypt`, `GenerateDataKey`, `ReEncrypt`, and `Sign` are named and governed differently across providers. Do not assume encrypt/decrypt permissions can be split at the raw key-material level if a KMS only enforces resource-level access, nor assume all services enforce policies per key version.

### 7.1. How does KMS differ from HSM?

- **KMS (Key Management Service)** provides key lifecycle management, cryptographic usage APIs, access policies, metadata, and product-specific auditing.
- **HSM (Hardware Security Module)** uses dedicated hardware to protect key material and execute cryptographic operations within a defined security boundary.

A KMS may rely on HSMs underneath, yet assurance levels, exportability, permission sharing, deployment regions, and governance models differ across providers. Never assume the label "uses KMS/HSM" suffices: **an identity granted overly broad decryption access can still abuse the API** even when raw keys cannot be exported.

### 7.2. Never turn ciphertext records into an arbitrary decryption oracle

Before calling KMS, verify whether the application is authorized to read the record, which system/environment the key belongs to, whether metadata is valid, and whether encryption context matches. If anyone can edit a `keyId` field to pick a key, they may abuse the service as a *decryption oracle* or decrypt out-of-scope data.

Controls include: allowlisting key IDs, IAM restrictions by resource/identity, binding tenant/record via AAD/encryption context, database/storage permissions, auditing, and rate limits.

## 8. Java: AES-GCM encryption and decryption example with the same SecretKey

The following example uses Java 17+ with **Java Cryptography Architecture (JCA)** to illustrate the principle. In it:

- `KeyGenerator` creates a 256-bit AES key using JCA's cryptographic RNG.
- `Cipher` uses `AES/GCM/NoPadding`, a 12-byte nonce, and a 128-bit tag.
- `encrypt` and `decrypt` accept the **same `SecretKey`**.
- AAD is supplied on both sides. Data is returned only if verification succeeds.
- A fresh random nonce is generated per encryption, suitable for **demonstration**; high-volume services require nonce caps and uniqueness strategies per policy.

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.SecureRandom;
import java.util.Base64;
import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

public class SymmetricKeyDemo {
    private static final String TRANSFORMATION = "AES/GCM/NoPadding";
    private static final int NONCE_BYTES = 12;       // 96-bit nonce
    private static final int TAG_BITS = 128;
    private static final SecureRandom RNG = new SecureRandom();

    // Simple example; production requires a versioned envelope format.
    record EncryptedData(byte[] nonce, byte[] ciphertextAndTag) {}

    static SecretKey generateAesKey() throws GeneralSecurityException {
        KeyGenerator generator = KeyGenerator.getInstance("AES");
        generator.init(256, RNG);
        return generator.generateKey();
    }

    static EncryptedData encrypt(
            SecretKey key, byte[] plaintext, byte[] aad)
            throws GeneralSecurityException {
        byte[] nonce = new byte[NONCE_BYTES];
        RNG.nextBytes(nonce);

        Cipher cipher = Cipher.getInstance(TRANSFORMATION);
        cipher.init(
            Cipher.ENCRYPT_MODE,
            key,
            new GCMParameterSpec(TAG_BITS, nonce)
        );
        cipher.updateAAD(aad);
        byte[] ciphertextAndTag = cipher.doFinal(plaintext);

        return new EncryptedData(nonce, ciphertextAndTag);
    }

    static byte[] decrypt(
            SecretKey key, EncryptedData encrypted, byte[] aad)
            throws GeneralSecurityException {
        Cipher cipher = Cipher.getInstance(TRANSFORMATION);
        cipher.init(
            Cipher.DECRYPT_MODE,
            key,
            new GCMParameterSpec(TAG_BITS, encrypted.nonce())
        );
        cipher.updateAAD(aad);

        // If key, nonce, AAD, or ciphertext/tag is wrong,
        // doFinal() must fail during authentication tag verification.
        return cipher.doFinal(encrypted.ciphertextAndTag());
    }

    public static void main(String[] args) throws Exception {
        SecretKey key = generateAesKey();

        byte[] plaintext = "Khách hàng số 42".getBytes(
            StandardCharsets.UTF_8
        );
        byte[] aad = "tenant=42;field=profile".getBytes(
            StandardCharsets.UTF_8
        );

        EncryptedData encrypted = encrypt(key, plaintext, aad);
        System.out.println("Ciphertext + tag: "
            + Base64.getEncoder().encodeToString(
                encrypted.ciphertextAndTag()
            ));

        byte[] recovered = decrypt(key, encrypted, aad);
        System.out.println(new String(
            recovered, StandardCharsets.UTF_8
        ));

        // Decrypting with different AAD must fail.
        byte[] wrongAad = "tenant=99;field=profile".getBytes(
            StandardCharsets.UTF_8
        );
        try {
            decrypt(key, encrypted, wrongAad);
            throw new IllegalStateException("Unexpected verification success");
        } catch (javax.crypto.AEADBadTagException expected) {
            System.out.println("Sai AAD: từ chối giải mã");
        }
    }
}
```

In Java, `AES/GCM/NoPadding` puts the **authentication tag** into `doFinal`'s output; writing and reading `ciphertextAndTag` must follow the same framing. Some libraries return the tag separately. The record structure in this example is strictly educational; production requires checking field lengths, size limits, defending byte arrays from mutation, serialization, cache handling, and key ID/version management.

### 8.1. Why is the example code insufficient for production?

Steps missing in a real deployment:

- Do not generate a new key on every application startup if previously encrypted data must be read. Store and govern keys/DEKs via **KMS/HSM** or a dedicated workflow, with backup/recovery capabilities.
- Never reuse a nonce with the same key across encryptions. Monitor nonce allocation strategies, usage volume, and mode limits.
- Never keep keys as constants, plaintext config files, or logs. Java cannot guarantee complete erasure of every sensitive copy created in memory by the runtime and providers.
- If inputs and AAD span multiple languages, standardize **encoding and canonicalization**.
- Never return plaintext when the **AEAD tag fails**; never "try ignoring the tag" or fall back to an unauthenticated mode.
- Define key ID, version, algorithm, nonce, and format version on records; implement IAM policies, retries, timeouts, and data authorization.
- For large payloads, use properly designed and verified streaming/chunking schemes rather than splitting one GCM message into pieces with repeated nonces.

### 8.2. What happens when decrypting with a different key?

Encrypting with `K1` and attempting to decrypt with an independent `K2` causes AES-GCM to **reject due to an invalid authentication tag**. The same happens when nonce, AAD, or ciphertext/tag is altered. Applications must treat failure as a cryptographic authentication error and never proceed using the data as valid plaintext.

In production systems, `bad tag` errors must be investigated across causes: wrong metadata version, inconsistent AAD, environment/tenant mismatch, data corruption, or tampering. Never log keys or plaintext to diagnose.

## 9. Encryption/decryption key lifecycle

A secure key must be managed from before its creation until after its retirement:

```mermaid
flowchart LR
    A["Approve purpose, algorithm"] --> B["Generate key"]
    B --> C["Provision / authorize"]
    C --> D["Encrypt new data"]
    D --> E["Stop new encrypts; keep old decrypts"]
    E --> F["Migrate data / reach retention end"]
    F --> G["Destroy after confirming dependencies"]
    D --> H["Suspected key exposure detected"]
    H --> I["Revoke access, replace key, assess data"]
    I --> E
```

| Phase | Mandatory concerns |
| --- | --- |
| **Creation** | Generate cryptographically random material; choose algorithm, size, and purpose per policy. |
| **Registration** | Attach owner, `keyId`, version, environment, data classification, creation time, and approval ID. |
| **Provisioning** | Grant only necessary actions; avoid distributing plaintext key material across services if KMS can provide controlled APIs. |
| **Usage** | Protect nonces, AAD, plaintext DEKs, ciphertext tags, IAM, and logs; monitor anomalies. |
| **Rotation** | Move new writes to new key material; maintain decryption for valid historical data. |
| **Suspension/revocation** | Block compromised identities or keys; assess impact on decryption availability. |
| **Retention/recovery** | Backups must recover **both data and valid key access**. |
| **Destruction** | Inventory all dependencies and copies, obtain approval, log; destroy only when no legal/read need remains. |

### 9.1. Cryptoperiod and historical decryption period

The period permitted for **new encryptions** under a key may be shorter than the period it must remain available for **decrypting** historical data. For instance, after rotation, `v2` is the default for new data while `v1` is still needed to read older records or restore backups.

Never automatically delete `v1` simply because `v2` exists. Snapshots, archives, queues, retry messages, and rarely accessed data may still depend on older versions.

### 9.2. Rotation does not equal re-encryption

In envelope encryption, distinguish:

| Operation | Which key changes? | What data gets rewritten? | Problem solved |
| --- | --- | --- | --- |
| **Switch active KEK for new writes** | Default KEK version | May affect only new records | Protects new DEKs under a new KEK. |
| **Rewrap DEK** | KEK wrapping the DEK | **Wrapped DEK**, usually leaving data ciphertext untouched | Replaces the key-protection layer. |
| **Re-encrypt data** | New DEK, possibly new KEK | **Data ciphertext + metadata + wrapped DEK** | Replaces the key directly encrypting data or switches algorithms. |

If a **DEK leaks**, rewrapping with a new KEK does not undo lost confidentiality of the old DEK. Assess data scope and re-encrypt appropriately. If a **KEK leaks** alongside stolen wrapped DEKs, data is at risk of decryption; remediation depends on what an attacker actually captured rather than simply rotation counts.

### 9.3. When a decryption key is accidentally destroyed

If only ciphertext remains and no valid key material or recovery path exists, data becomes undecryptable through normal means. That may be the goal of **cryptographic erasure**, or a catastrophic data loss incident if unintended.

Before destroying a key: inventory dependent ciphertexts/backups/snapshots, confirm retention, test recovery, record approvals, and understand KMS deletion waiting periods. Never spawn arbitrary extra secret copies just to avoid losing keys; use a pre-designed, controlled recovery plan.

## 10. Access policies and audit logging

The ability to call a **Decrypt** API can be just as dangerous as stealing key material, particularly if one service account can decrypt data across all tenants. Governance policies should require:

1. **Separation of duties:** key administrators, data readers, data writers, and auditors have distinct permission scopes.
2. **Resource scoping:** do not grant `Decrypt` across all keys or environments when only a small subset is needed.
3. **Identity/context scoping:** service accounts, workload identities, tenants, environments, and KMS encryption contexts.
4. **Change control:** approve new permissions, key policy edits, version creation, disabling, re-enabling, and destruction.
5. **Auditing:** record required metadata for key operations and alert on sensitive changes or anomalous behavior.
6. **Incident response:** establish paths for emergency permission revocation, key replacement, and data recovery without destroying evidence.

An adequate operational log may contain `timestamp`, `actor`, `keyId`, `keyVersion` if available, `operation`, `environment`, `requestId`, `result`. **Never store plaintext, raw keys, unnecessary wrapped DEKs, or personal data** in logs. If metadata logs could reveal sensitive information, control access and retention on logs too.

### 10.1. "Encrypt only" does not replace business access control

A user with encryption rights can produce valid new ciphertext under the same key; AES-GCM itself cannot distinguish whether that user is allowed to **overwrite a customer's record**. Thus systems need API, database, and business-layer authentication and authorization alongside KMS permissions.

Likewise, someone with `Decrypt` permission but lacking record access rights must not arbitrarily read others' records. Bind ciphertext to tenant/record when appropriate and check access permissions before calling decrypt.

## 11. Common risks and mitigations

| Mistake | Consequence | Approach |
| --- | --- | --- |
| Thinking AES has a public encryption key and private decryption key | Broken key distribution and IAM design | Understand AES uses the same secret key for encrypt/decrypt. |
| Using hardcoded strings as keys | Exposed via Git, container images, logs, backups | Generate securely; manage via KMS/HSM or approved stores. |
| Reusing AES-GCM nonces with same key | Can break confidentiality and integrity | Enforce unique nonces; limit invocations per key. |
| Using unauthenticated encryption modes and trusting ciphertext wasn't modified | Can accept manipulated plaintext | Prefer AEAD like AES-GCM; enforce tag verification. |
| Storing plaintext DEKs next to ciphertext | Attackers read both key and data | Store wrapped DEKs; minimize plaintext DEKs in memory. |
| Treating `keyId` as a secret or decryption permission | Metadata does not replace key-usage authorization | Use IAM/KMS and trusted key mappings. |
| All services sharing one `Decrypt` permission | One compromised service exposes all data | Least privilege, resource and tenant scoping. |
| Dropping old versions immediately after rotation | Historical data or backups become unreadable | Maintain transition periods and dependency inventories. |
| Only rewrapping KEK when DEK leaked | Does not remove old DEK risk | Assess/re-encrypt data with a new DEK. |
| Logging plaintext/keys while debugging | Secrets leak outside security boundary | Log safe metadata, restrict access and retention. |
| Ignoring authentication tag failures | Can process corrupted or tampered data | Reject decryption result, investigate root cause. |
| Destroying keys as soon as new-write period ends | Cannot recover still-valid historical data | Separate new-encryption period from old-decryption period. |

## 12. Case study: encrypting customer phone numbers

Suppose system `customer-profile-prod` needs to protect phone numbers. Each record has a randomly generated DEK, data is encrypted with AES-GCM, and a KEK in KMS wraps the DEK.

**Technical and policy requirements:**

- Service `profile-writer` has permission to generate DEKs and encrypt data for its exact purpose.
- Service `profile-reader` may unwrap DEKs/decrypt after the API confirms record read access.
- Each record binds `tenantId` and `recordId` via AAD to mitigate ciphertext swapping.
- The KEK is managed via KMS with key ID/version and operation logs.
- Records store only ciphertext, nonce, tag, wrapped DEK, and metadata per defined schema.
- Backups include a strategy maintaining valid decryption capability via KMS/controlled recovery keys.
- On KEK rotation, new writes use the new version; old data stays readable and is rewrapped if policy demands.
- On suspected DEK compromise, assess affected records and re-encrypt with a new DEK.

### 12.1. Cross-tenant read scenario

A user in `tenant-B` tries to access a record belonging to `tenant-A`:

1. **API authorization** must deny before decryption.
2. If a data-access bug sends the wrong ciphertext to the decryption module, AAD built from expected tenant/record catches the mismatch when properly bound.
3. Never let an attacker supply `tenantId` in AAD and trust it blindly; context must come from trusted identity and record checks.
4. Log access denials and forensic metadata per policy, avoiding logging plaintext phone numbers.

**Limitation note:** AAD strengthens cryptographic binding, but never replaces authorization, database access rules, or business identity checks.

### 12.2. KEK loss scenario

If backups hold ciphertext and wrapped DEKs but all valid KEK material is lost, backups can become **unrecoverable**. A proper restore strategy must test invoking KMS/HSM or an approved key recovery path; checking only that backup files exist is insufficient.

## 13. Encryption/decryption key design checklist

Before deploying a system using symmetric cryptography, verify:

- **Key purpose:** which keys directly encrypt/decrypt data, and which only wrap DEKs?
- **Key generation:** are keys generated by CSPRNG/KMS/HSM with approved strength and algorithms?
- **Secret handling:** is there any path writing keys or plaintext to logs, disk, Git, images, or uncontrolled caches?
- **Mode:** is AEAD used with proper tag verification? Do nonces/IVs obey per-key uniqueness?
- **Context binding:** are tenant, record, purpose, and format bound via AAD/encryption context when needed?
- **IAM:** are `Encrypt`/`Decrypt` permissions separated by identity, action, and resource?
- **Key identification:** are `keyId`, version, format/algorithm, and metadata tracked to decrypt old data?
- **Rotation:** do you know which ciphertexts still depend on old versions, and when rewrap vs. re-encrypt is required?
- **Backups:** have restores been rehearsed on historical data with corresponding key access?
- **Incidents:** if a key leaks or an identity with `Decrypt` is compromised, can blast radius be contained and remediated?
- **Auditing:** are key permission/lifecycle events traceable and alerted?
- **Destruction:** are all legitimate dependencies verified before destroying keys?

**Key takeaway:** In **symmetric cryptography**, the encryption key and decryption key are normally **the same secret key**, yet **encryption permissions** and **decryption permissions** can and should be governed independently when needed. Protecting data safely requires authenticated encryption modes, proper nonce/AAD handling, KMS/HSM protection of DEKs/KEKs, access controls, and preserving decryptability across the entire key lifecycle.
