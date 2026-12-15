# Symmetric encryption

## 1. What is symmetric encryption?

**Symmetric encryption** is an encryption method in which **the same secret key** is used to encrypt data and decrypt data. The sender and the receiver, or the components that process the data together, must have authorized access to that key. If the key is exposed, anyone with the ciphertext and the key can decrypt the information protected by the algorithm.

In the **Symmetric Cryptography** chapter of the cryptographic key management module, symmetric encryption is not merely the operation of turning plaintext into ciphertext. Generating, provisioning, storing, using, rotating, revoking, and destroying keys determine whether data is truly protected throughout the entire lifecycle. Mechanisms such as **KMS/HSM, envelope encryption, access control, and auditing** help applications use keys properly.

For example, an e-commerce system needs to store customer addresses:

- **Plaintext:** The address before encryption.
- **Secret key:** For instance, a randomly generated AES-256 key.
- **Encryption algorithm:** The algorithm and mode of operation used, such as AES-GCM.
- **Ciphertext:** The encrypted data, which cannot be read directly without the key and required parameters.
- **Decryption:** Using the right key, nonce, and related parameters to recover the plaintext, while verifying authenticity when using an authenticated encryption mode.

~~~mermaid
flowchart LR
    P["Plaintext<br/>Original data"] --> E["Encrypt<br/>AES-GCM"]
    K["Secret key<br/>Shared with authorized components"] --> E
    N["Nonce + AAD"] --> E
    E --> C["Ciphertext + authentication tag"]
    C --> D["Decrypt & verify<br/>AES-GCM"]
    K --> D
    N --> D
    D --> R["Plaintext<br/>Only when tag is valid"]
~~~

The **primary goal** of encryption is to protect data **confidentiality**. However, plain encryption may not detect ciphertext tampering; therefore, new applications generally prefer **authenticated encryption (AEAD)** to protect both confidentiality and data integrity/authenticity within the scope of the cryptographic model.

## 2. How it works and basic terminology

Conceptual model of symmetric encryption:

~~~text
Encryption:
    ciphertext = Encrypt(key, plaintext, parameters)

Decryption:
    plaintext = Decrypt(key, ciphertext, parameters)

Authenticated encryption (AEAD):
    (ciphertext, tag) = Encrypt(key, nonce, plaintext, AAD)
    plaintext or error = DecryptAndVerify(
        key, nonce, ciphertext, tag, AAD
    )
~~~

Important components:

| Component | Role | Needs to be secret? |
| --- | --- | --- |
| **Secret key** | Secret controlling the encryption/decryption operation | **Yes**, except for authorized components |
| **Plaintext** | Original content to protect | Usually data that must be kept confidential |
| **Ciphertext** | Result of encryption | Can be stored with metadata, but still requires access control and lifecycle management |
| **Nonce/IV** | Per-encryption value required by the algorithm/mode | Usually **does not need to be secret**, but must follow the mode's uniqueness or randomness requirement |
| **AAD (Additional Authenticated Data)** | Context that is authenticated but not encrypted, e.g., tenant ID, record type | Not hidden by AEAD, so avoid placing secrets in AAD |
| **Authentication tag** | Value used to check whether ciphertext/AAD are valid under the corresponding key and parameters | Does not need to be secret; must be verified before accepting plaintext |

Two keys of the same length but **different values** are not interchangeable. Changing the key version without migrating dependent data can make old ciphertext undecryptable. Conversely, if a single key is used for too much data or too many independent domains, a compromise of that key can have a wide blast radius.

### 2.1. Key length and cryptographic strength

**Key length** is the number of bits representing a key; for AES there are three standard options:

| Algorithm | Key length | Size |
| --- | ---: | ---: |
| AES-128 | 128 bits | 16 bytes |
| AES-192 | 192 bits | 24 bytes |
| AES-256 | 256 bits | 32 bytes |

A truly randomly generated AES-256 key has a larger key space than an AES-128 key. Even so, increasing key length **does not fix** key leaks in logs, nonce reuse in GCM, overly broad Decrypt permissions, or using an unsuitable mode. When choosing, consider security requirements, how long the data needs protection, applicable policies, and library/KMS support.

**Never create an AES key by padding a short password to 16 or 32 bytes.** System keys should come from a cryptographically secure random number generator (**CSPRNG**) or KMS/HSM. If deriving from a user password is required, use a **password-based KDF** with a salt and appropriate parameters such as Argon2id or PBKDF2; this increases the cost of password guessing but does not turn a weak password into a high-entropy secret.

### 2.2. Comparing symmetric and asymmetric cryptography

| Criterion | Symmetric | Asymmetric |
| --- | --- | --- |
| Key | Authorized parties share the same secret key | A public key/private key pair with distinct roles |
| Typical tasks | Bulk data encryption, protecting DEKs, protecting messages | Key exchange/establishment, wrapping keys in appropriate schemes, digital signatures |
| Performance | Usually well suited for large data volumes | Many public-key operations are more resource-intensive; large data is not typically encrypted directly with asymmetric operations |
| Management challenges | Distributing secrets to the right parties and limiting key exposure scope | Protecting private keys and verifying that a public key belongs to the right subject |
| Signer origin protection | Does not by itself provide publicly verifiable digital signatures | Digital signatures allow verification with the corresponding public key |

In modern protocols such as TLS, asymmetric cryptography typically supports authentication and session secret establishment; afterward, **symmetric cryptography** protects session data because it is suited for high throughput. This is an example of the two algorithm families **complementing** each other.

## 3. Symmetric encryption algorithms and modes

### 3.1. AES is a block cipher

**AES (Advanced Encryption Standard)** is a block cipher with a block size of **128 bits (16 bytes)**, regardless of whether the key is AES-128, AES-192, or AES-256. AES alone processes fixed-size blocks; to encrypt messages of arbitrary length securely, an appropriate **mode of operation** is required.

The name **AES-256** indicates a 256-bit key length, **not** a 256-bit block size. Choosing the mode and managing the nonce/IV is just as important as choosing the key length.

### 3.2. Modes to distinguish

| Mode / AEAD | Properties | Usage notes |
| --- | --- | --- |
| **AES-GCM** | Authenticated encryption (AEAD), efficient and widely supported | Nonce must never be reused under the same key; verify tag and AAD |
| **AES-CCM** | AEAD, common in certain protocols/devices | Follow configuration limits for size, nonce, and tag |
| **ChaCha20-Poly1305** | AEAD using a stream cipher and authentication mechanism | Also requires strict nonce management; not a mode of AES |
| **AES-CBC** | Provides encryption only in standard usage | Not self-authenticating; requires a proper MAC and padding oracle protection if used in legacy systems |
| **AES-CTR** | Turns AES into a keystream | Not self-authenticating; counter/nonce must never repeat with the same key |
| **AES-ECB** | Encrypts each block independently | **Should not be used to encrypt application data** because it leaks identical block patterns |
| **AES-XTS** | Designed for data units on storage devices | Does not replace AEAD for records, APIs, or messages requiring authenticity |

Prefer **AEAD** in new designs if the environment supports it. If compatibility with legacy systems using CBC/CTR is required, evaluate a proper standard ciphertext authentication scheme, IV management, and error handling; never invent custom algorithm combinations by intuition.

### 3.3. Why is ECB dangerous?

ECB encrypts identical plaintext blocks into identical ciphertext blocks under the same key. Therefore, repeating patterns in the data can remain visible in the ciphertext. Choosing a longer key alone does not eliminate this property. For application data, choose an appropriate mode, especially AEAD when both confidentiality and integrity are needed.

### 3.4. GCM requires a unique nonce and valid tag

In AES-GCM, common parameters include:

- **Key:** A 128- or 256-bit AES key (AES also supports 192 bits).
- **Nonce/IV:** Commonly **96 bits (12 bytes)**. The nonce can be stored publicly alongside the ciphertext.
- **Tag:** Commonly **128 bits (16 bytes)**, to detect invalid ciphertext/AAD.
- **AAD:** Additional data that is authenticated but not encrypted. AAD can bind ciphertext to a **tenant ID, record ID, schema version**, or business purpose.

~~~text
key = AES-256 DEK
nonce = unique value for the current encryption operation
AAD = "tenant:42|record:invoice-7|version:1"
(ciphertext, tag) = AES-GCM-Encrypt(key, nonce, plaintext, AAD)

Store: ciphertext, tag, nonce, wrapped-DEK, keyId, AAD metadata

When reading:
  select the correct keyId and DEK version
  reconstruct exact AAD from trusted context
  plaintext = AES-GCM-DecryptAndVerify(...)
  if tag is invalid: reject the record, do not return plaintext
~~~

**Never reuse the same nonce under the same GCM key.** Violating this can break both confidentiality and authenticity. A randomly generated 96-bit nonce can be suitable for a controlled number of encryptions; high-volume systems must manage collision probability, per-key usage limits, and unique nonce allocation strategies per algorithm requirements. A nonce can be public, but **uniqueness** remains mandatory.

AEAD **does not automatically prevent replay**. An attacker can resubmit an old valid ciphertext. If the application needs replay protection, it must add sequence numbers, versions, timestamps, idempotency controls, or appropriate state bound and verified at the protocol/business layer.

## 4. Java example: authenticated AES-256-GCM

Java supports AES-GCM via the Java Cryptography Architecture (JCA/JCE). The following example demonstrates a single encryption/decryption with a new key, a 12-byte random nonce, and AAD:

~~~java
import java.nio.charset.StandardCharsets;
import java.security.SecureRandom;
import java.util.Arrays;
import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

public class SymmetricEncryptionDemo {
    private static final SecureRandom RNG = new SecureRandom();
    private static final int NONCE_BYTES = 12;
    private static final int TAG_BITS = 128;

    static final class EncryptedRecord {
        final byte[] nonce;
        final byte[] ciphertextWithTag;

        EncryptedRecord(byte[] nonce, byte[] ciphertextWithTag) {
            this.nonce = nonce;
            this.ciphertextWithTag = ciphertextWithTag;
        }
    }

    static SecretKey newAes256Key() throws Exception {
        KeyGenerator generator = KeyGenerator.getInstance("AES");
        generator.init(256, RNG);
        return generator.generateKey();
    }

    static EncryptedRecord encrypt(
            SecretKey key, byte[] plaintext, byte[] aad
    ) throws Exception {
        byte[] nonce = new byte[NONCE_BYTES];
        RNG.nextBytes(nonce); // Fresh nonce for this encryption.

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.ENCRYPT_MODE, key,
                    new GCMParameterSpec(TAG_BITS, nonce));
        cipher.updateAAD(aad);
        byte[] ciphertextWithTag = cipher.doFinal(plaintext);

        return new EncryptedRecord(nonce, ciphertextWithTag);
    }

    static byte[] decrypt(
            SecretKey key, EncryptedRecord record, byte[] aad
    ) throws Exception {
        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.DECRYPT_MODE, key,
                    new GCMParameterSpec(TAG_BITS, record.nonce));
        cipher.updateAAD(aad);
        return cipher.doFinal(record.ciphertextWithTag);
        // If tag/AAD is invalid, doFinal throws an authentication error.
    }

    public static void main(String[] args) throws Exception {
        SecretKey key = newAes256Key();
        byte[] aad = "tenant:42|record:invoice-7|version:1"
                .getBytes(StandardCharsets.UTF_8);
        byte[] plaintext = "Noi dung can bao ve"
                .getBytes(StandardCharsets.UTF_8);

        EncryptedRecord record = encrypt(key, plaintext, aad);
        byte[] restored = decrypt(key, record, aad);

        System.out.println(new String(restored, StandardCharsets.UTF_8));

        // Verify: modifying ciphertext causes decryption to fail.
        byte[] corrupted = Arrays.copyOf(
                record.ciphertextWithTag, record.ciphertextWithTag.length
        );
        corrupted[0] ^= 1;
        try {
            decrypt(key, new EncryptedRecord(record.nonce, corrupted), aad);
            throw new AssertionError("Tampered ciphertext was accepted");
        } catch (javax.crypto.AEADBadTagException expected) {
            System.out.println("Tu choi ban ma da bi sua");
        }
    }
}
~~~

**Detailed explanation:**

1. **KeyGenerator.init(256, RNG)** generates an AES-256 key using a cryptographic random source; this key is a secret that must be managed.
2. **RNG.nextBytes(nonce)** creates a 12-byte nonce; in real designs, ensure **no nonce collision with the same key** within the expected usage volume.
3. **GCMParameterSpec(128, nonce)** sets a 128-bit authentication tag; the 128 here is **not the key length**.
4. **updateAAD(aad)** feeds in the context to be authenticated. During decryption, AAD must match exactly; build it from trusted business data and avoid blindly trusting attacker-supplied context.
5. **doFinal(...)** encrypts and generates the tag; during decryption it verifies the tag and throws an error if ciphertext/AAD mismatches. Do not return decrypted data if verification fails.

This is a technical example for understanding the API, **not a production key storage mechanism**. Real applications must protect keys via KMS/HSM or envelope encryption, store nonce/ciphertext/tag and key ID/version in a well-defined format, handle errors, and restrict access. Never write plaintext or raw keys to logs; avoid keeping secret bytes in memory for long. With KMS/HSM, keys may be non-exportable and the application must use the appropriate cryptographic API instead of standard KeyGenerator/getEncoded.

## 5. Security goals and protection boundaries

### 5.1. Confidentiality

Symmetric encryption helps prevent parties without the key from reading data. However, if the key is hardcoded in source code or kept in the same datastore, an adversary obtaining both ciphertext and key can still decrypt it.

Areas to protect:

- **At rest:** Data, backups, logs, and exports must be classified; secret keys should be managed independently of ciphertext.
- **In transit:** Use appropriate TLS to protect both data and key provisioning/usage APIs during transmission.
- **In use:** Restrict which components receive plaintext DEKs, their lifetime in memory, crash dump access, and logging behavior.

**Encryption does not replace authorization:** A service with decryption permission can still expose plaintext if its account or application code is compromised.

### 5.2. Integrity and authenticity

AEAD modes such as AES-GCM can detect unauthorized modifications to ciphertext and AAD when the tag is properly verified. However, AEAD uses a **shared symmetric key**, so by itself it does not publicly prove **which of the principals knowing the key** created the ciphertext. When proving message origin or signer identity to a third party is needed, the system may require digital signatures and public/private key management.

Digital signatures, HMAC, and authenticated encryption solve related but **distinct** goals. Do not infer digital signature guarantees merely from data being encrypted.

### 5.3. Availability

Losing a key can render all dependent ciphertext undecryptable, even when data and servers remain operational. Design policy-compliant key backup/recovery, KMS/HSM availability, key version tracking, and periodic recovery testing.

**Never destroy old keys** before confirming that all records, backups, and historical data depending on them have been handled. Availability does not mean broadening Decrypt permissions; maintain redundancy within appropriate security boundaries.

## 6. Managing symmetric keys across the lifecycle

| Phase | What to do | Mistakes to avoid |
| --- | --- | --- |
| **Generation** | Choose AES-128/256 per requirements; generate keys with CSPRNG or KMS/HSM | Generating keys from timestamps, non-crypto random, or raw passwords |
| **Provisioning** | Provision to the right workload/tenant, authenticate destination, use secure channels | Sending plaintext keys via chat/email or baking them into container images |
| **Storage** | Manage key ID, algorithm, version, status; wrap DEKs when needed | Storing plaintext keys alongside ciphertext; logging keys while debugging |
| **Usage** | Check business permissions, use AEAD, follow nonce rules and proper AAD | Granting system-wide Decrypt; reusing GCM nonces |
| **Rotation** | Generate new key, select proper key version, migrate data or rewrap by tier | Changing only an alias while forgetting old data; destroying old keys prematurely |
| **Revocation/disabling** | Block usage of compromised keys/sessions, check caches and copies | Assuming changing an admin password revokes all copies of a key |
| **Destruction** | Confirm no remaining dependencies, then destroy key material and copies per policy | Deleting keys while recoverable data still exists |

### 6.1. Separating keys by purpose and scope

Use distinct keys for purposes or domains requiring isolation: production/development, tenants, data groups, retention policies, and access permissions. It is not always necessary to create a key per byte of data; reasonable boundaries depend on operational cost and acceptable blast radius.

For example: If a DEK for tenant A is exposed, separating DEKs and KEKs can help avoid directly impacting tenant B. If a single KMS account has permission to unwrap DEKs for **all tenants**, key separation alone is insufficient because permissions are overly broad.

### 6.2. Rotation does not mean immediate re-encryption

When changing a **DEK**, data encrypted by the old DEK must be migrated to the new key if you want to stop depending on the old key; this usually requires decrypting and re-encrypting the data under a protected workflow.

When changing only a **KEK**, the system can unwrap/rewrap DEKs previously wrapped under the old KEK, depending on API capabilities. The DEK-encrypted data ciphertext can remain unchanged. However, some policies and incidents require replacing the DEK as well; rewrapping alone should not be treated as sufficient in every case.

## 7. Envelope encryption with KMS/HSM

Symmetric encryption is commonly implemented using **envelope encryption** to avoid keeping a static plaintext AES key in source code or databases.

A **DEK (Data Encryption Key)** is the symmetric key that directly encrypts data. A **KEK (Key Encryption Key)** is the key used to wrap/unwrap DEKs. KMS/HSM manages the KEK and permissions to invoke operations; many systems also have internal root key layers.

~~~mermaid
sequenceDiagram
    participant App as Java Application
    participant KMS as KMS/HSM
    participant DB as Database
    App->>KMS: GenerateDataKey(KEK, encryptionContext)
    KMS-->>App: Ephemeral plaintext DEK + Wrapped DEK
    Note over App: AES-GCM encrypt with fresh nonce, record-specific AAD
    App->>DB: Store ciphertext, tag, nonce, wrappedDEK, keyId, version
    Note over App: Minimize lifetime of plaintext DEK
    App->>DB: Read ciphertext and metadata
    DB-->>App: Ciphertext + wrappedDEK + nonce + tag
    App->>KMS: Unwrap DEK per identity and context
    KMS-->>App: Plaintext DEK if authorized
    Note over App: Decrypt, verify tag/AAD before use
~~~

**Key points:**

1. The database holds ciphertext and the **wrapped DEK**, and does not need to store the plaintext DEK.
2. If the KMS design returns a plaintext DEK to the application, that plaintext key still appears **temporarily in RAM**; minimize its lifetime and control memory/dumps/logs.
3. KMS policies restrict operations on the KEK; **the application must still verify that the user is authorized to read the record** before requesting DEK unwrapping.
4. Key ID/version, encryption context, and AAD help select the right key, match the right record, and verify context binding; this metadata must be appropriately protected and validated.
5. Using a KEK in an HSM does not mean every decryption operation happens inside the HSM. Whether DEKs are exportable and where execution occurs depend on the specific API/architecture.

## 8. Access control and auditing

An application that knows how to use AES-GCM can still be insecure if every service account has decryption permission.

Apply **least privilege**:

- Writing services only have permission to generate DEKs/encrypt within their required scope.
- Reading services can only unwrap DEKs after identity authentication and record-level authorization checks.
- KMS administrators cannot implicitly view plaintext or export key material.
- Sensitive operations such as policy creation, key export (if supported), permission changes, and deletion require appropriate approval workflows.

Audit logs should record **who**, **did what**, **to which key ID**, **when**, **outcome**, and non-sensitive context. Alert on anomalies such as spikes in Decrypt frequency, new workloads accessing keys, policy changes, or unscheduled key deletions.

**Do not log** plaintext, raw DEKs, secret/private keys, credentials, or key copies. Auditing supports detection and investigation; it does not replace authorization checks at request time.

## 9. Design scenario: multi-tenant customer record encryption

Suppose a platform has tenants A and B, each storing sensitive data. The goal is that if A's data is exposed at the storage layer, an attacker cannot read the plaintext, and granting access to A does not grant decryption access to B's data.

**Conceptual design proposal:**

1. Separate key domains by tenant or data group requiring isolation; clearly identify KEK/DEK and attach versions.
2. For new records, generate/obtain a DEK per policy and encrypt using **AES-GCM** with a non-repeating nonce under the same DEK.
3. Set AAD to bind ciphertext with **tenant ID + record ID + schema version**; when reading, verify context from the authenticated request and actual data permissions.
4. Store ciphertext, nonce, tag, wrapped DEK, key ID, version, and required metadata. Keep plaintext keys outside the data store.
5. Authorize service access on KMS per tenant/namespace; log operations without logging secret data.
6. Periodically test recovery and implement a rotation plan for DEKs/KEKs; assess impact on backups and historical data.

**Testing failure cases:**

| Scenario | Required system outcome |
| --- | --- |
| Modify one byte of ciphertext or tag | AEAD verification fails, plaintext is not returned |
| Change tenant ID/record ID while keeping old ciphertext | With proper AAD binding, verification fails or authorization rejects |
| Use wrong DEK version | Decryption fails; clear error and mechanism to select valid key ID/version |
| Service A account requests unwrapping tenant B's key | KMS and/or authorization layer denies |
| Current KEK is disabled | Enforce per policy: deny key usage or use an approved recovery path; never silently bypass checks |
| Remove old key version before migrating data | Tests must detect records are no longer decryptable; do not destroy the key yet |

If application account A is compromised while holding valid permission to read A's data, **encryption at rest does not fully prevent** an adversary from reading plaintext through the application itself. Therefore, combine encryption with user authorization, query limits, monitoring, scoped keys, and incident response.

## 10. Common mistakes and how to avoid them

| Mistake | Risk | Remediation |
| --- | --- | --- |
| Using AES-ECB for application data | Leaks repeating data patterns | Use AEAD such as AES-GCM or an appropriate design |
| Using AES-CBC/CTR without ciphertext authentication | Ciphertext can be modified without proper detection | Use AEAD or a standard authenticated encryption scheme |
| Reusing a nonce in AES-GCM | Can break confidentiality and authenticity | Enforce unique nonces per key, limit invocations, and rotate |
| Thinking nonces must be secret | Complicates storage without addressing the main risk | Nonces can be public, but must satisfy the mode's uniqueness/randomness rules |
| Hardcoding keys in source code | Exposed via Git, builds, logs, workstations | Generate keys securely and use proper KMS/HSM/secret management |
| Padding a password to 32 bytes for AES-256 | Low entropy, easy to guess | Use a proper password KDF for passwords, prefer CSPRNG for system keys |
| Allowing Decrypt on all KEKs/tenants | One compromised workload affects multiple domains | Separate permissions, keys, environments, and restrict context |
| Not storing key ID/version | Cannot know which key decrypts old data | Versioned ciphertext envelope format with metadata |
| Destroying old keys immediately upon rotation | Loss of ability to decrypt old records or backups | Inventory dependencies, migrate, and test reads before destruction |
| Treating valid ciphertext as replay protection | Old ciphertext still has a valid tag | Bind state, sequence numbers/versions, and validate at the application layer |

## 11. Checklist when reviewing an application using symmetric encryption

Verify for yourself:

1. **Algorithm:** Are an appropriate algorithm and mode used, preferring AEAD and avoiding ECB and dangerous custom constructions?
2. **Key length:** Do AES key length and strength meet requirements and platform/policy support?
3. **Key generation:** Are keys generated by CSPRNG/KMS/HSM or a proper KDF, rather than raw passwords or predictable values?
4. **Nonce/IV:** Are there uniqueness/non-collision rules per key and appropriate encryption count limits?
5. **Authentication:** Are tag and AAD verified before returning plaintext, and is replay protection included if business logic requires it?
6. **Storage:** Does data store ciphertext, nonce, tag, key ID/version, metadata, and wrapped DEK in a well-structured format?
7. **Authorization:** Are users, workloads, and KMS scoped to actual tenant, environment, and purpose?
8. **Lifecycle:** Are key rotation, revocation, destruction, backup, and recovery planned, tested, and logged?
9. **Incident response:** If a DEK/KEK is compromised, can dependent data be identified, old keys disabled, and data re-encrypted when needed?
10. **Auditing:** Are key creation/usage/deletion events logged and anomalies alerted without leaking secrets?

## 12. Key takeaways

- **Symmetric encryption** uses the same secret key for encryption and decryption; strong in performance and protecting large amounts of data.
- **AES is a block cipher**, whereas **GCM is an authenticated encryption mode**. AES-256 refers to **key length**, not nonce or tag size.
- **Nonces do not need to be secret, but must never repeat under the same GCM key**. When tag/AAD is invalid, reject the plaintext.
- **Protecting keys is as critical as the algorithm:** use CSPRNG, KMS/HSM, envelope encryption, least privilege, key versioning, rotation, and auditing.
- **Symmetric cryptography does not replace digital signatures, data access control, or replay protection**. Combine protection layers properly to achieve system goals.

A secure symmetric encryption system does not end at the encrypt call. It must account for **where keys are generated, who is allowed to use them, how tampered ciphertext is detected, how data is read across multiple key versions, and what to do when a key is compromised or destroyed**.
