# Secret Key

> **Chapter:** Core Terminology  
> **Module:** SECURITY_KEY_MANAGEMENT_FUNDAMENTALS — Cryptographic Key Management Fundamentals

## 1. What Is a Secret Key?

A **secret key** is a cryptographic value that authorized parties must keep confidential to perform one or more cryptographic operations. In the context of **symmetric cryptography**, the secret key is usually the **symmetric key** itself: the encrypting party and decrypting party use the same key or equivalent keys derived according to deterministic rules.

Example: an application uses an AES secret key to encrypt account numbers before saving them to a database. When reading is needed, the application must have permission to use the appropriate key to decrypt. Even if the database contains all the ciphertexts, anyone without the key cannot feasibly decrypt them provided the algorithm, mode of operation, and implementation are all secure.

A secret key should not be viewed merely as a configuration string to hide. It is **cryptographic material with a usage purpose, length, access scope, version, and lifecycle**. Whether a strong algorithm actually protects data depends heavily on how the secret key is generated, stored, authorized, used, rotated, and destroyed.

### Three Things to Remember

1. **Confidentiality:** Anyone with the secret key and sufficient related data can perform the operations designed for that key; therefore, who and which systems can use it must be restricted.
2. **Purpose alignment:** A data-encrypting key should not be arbitrarily used as an HMAC key, key-wrapping key, or reused across environments.
3. **Governance:** You must know who manages the key, which version it belongs to, what data it protects, when it expires, and the impact if it is exposed or lost.

## 2. Distinguishing Secret Key from Closely Related Concepts

The term **secret key** is sometimes used broadly for any key that must be kept secret. However, when discussing **symmetric versus asymmetric** models, use exact names to avoid confusion:

| Concept | Nature | Who Needs to Know or Have Usage Permission? | Example |
| --- | --- | --- | --- |
| **Secret key / symmetric key** | A secret key used for symmetric algorithms | Parties authorized to encrypt/decrypt or generate/verify MACs by design | AES-256 key, HMAC key |
| **Private key** | The secret component of an asymmetric key pair | The key-owning subject or authorized signing/decryption service | RSA, Ed25519 private key |
| **Public key** | The public component of an asymmetric key pair | Can be distributed publicly, but true ownership must be authenticated when needed | Public key for signature verification |
| **Password** | A secret chosen or supplied by a user | User; authentication systems should store specialized password hashes | Login password |
| **API key / access token** | Authentication or authorization credential for an API | Issued client and verifying service | Service call token |
| **DEK** | A secret key used to encrypt data directly | Permitted encryption/decryption service | AES key for customer records |
| **KEK** | A key used to wrap or protect other keys | KMS/HSM or component authorized to use the KEK | Top-level key in KMS |

**A private key is also a key that must be kept secret**, yet that term typically refers to the component of an asymmetric system. For AES or HMAC, use **secret key/symmetric key**; for RSA or Ed25519, say **private key and public key**.

**A secret key differs from a password:** human passwords typically have low entropy and are unsuitable for direct use as AES keys. When deriving a key from a password is unavoidable, use an appropriate password-based key derivation mechanism with a salt and carefully chosen cost parameters, such as Argon2id or scrypt per system design. Taking raw password bytes directly as a key is insecure.

**A secret key differs from an API key:** an API key normally identifies or authorizes API calls; it is not necessarily cryptographic material for AES, HMAC, or other cryptographic algorithms to compute on. Even so, an API key remains a secret requiring management.

## 3. What Is a Secret Key Used For?

### 3.1. Encrypting and Decrypting Data

With symmetric encryption algorithms such as AES or ChaCha20, applications use a secret key to transform plaintext into ciphertext and recover the data when authorized.

Prefer **Authenticated Encryption with Associated Data (AEAD)**, such as **AES-GCM** or **ChaCha20-Poly1305**, to simultaneously protect confidentiality and detect unauthorized tampering with ciphertext.

~~~text
Encrypt:
  (ciphertext, tag) = Encrypt(secretKey, nonce, plaintext, AAD)

Decrypt:
  plaintext = Decrypt(secretKey, nonce, ciphertext, tag, AAD)
  If key/nonce/AAD/tag/ciphertext mismatch: reject decryption.
~~~

Here:

- **Secret key:** must be kept secret and granted only for authorized operations.
- **Nonce/IV:** usually does not need to be kept secret, but must obey the uniqueness rule of the algorithm and mode; specifically **never reuse the same nonce with the same key in AES-GCM**.
- **AAD:** data that does not need encryption yet is authenticated alongside the ciphertext, such as tenant ID and record ID.
- **Authentication tag:** verification data to detect modifications to data or context.

With the same secret key, reusing a nonce in AES-GCM can break security guarantees. **Secrecy of the key does not compensate for nonce misuse.** A 96-bit random nonce is a common choice, yet collision risk and per-key encryption limits must still be controlled; under high throughput, a non-repeating nonce allocation mechanism may be required.

### 3.2. Generating and Verifying Message Authentication Codes (MAC)

**HMAC** uses a secret key and a cryptographic hash function to produce a **Message Authentication Code (MAC)**. The verifying party also needs the corresponding secret key.

~~~text
tag = HMAC(secretKey, message)
valid = VerifyMAC(secretKey, message, tag)
~~~

HMAC helps verify **message integrity and authenticity among parties sharing the key**. HMAC **does not encrypt** content; the message remains readable. HMAC also **does not provide non-repudiation like asymmetric digital signatures**, because any party knowing the shared secret key can produce a valid MAC.

Example: two internal services use a dedicated HMAC key to verify webhook payloads. The recipient must verify the MAC using a timing-attack-safe comparison and also check timestamp, nonce, or event ID to mitigate replays. Do not use this same secret key as an AES data-encryption key.

### 3.3. Key Derivation and Key Wrapping

A high-entropy root key can be used with a **Key Derivation Function (KDF)** like HKDF to create subkeys **distinct per purpose**. For example:

~~~text
rootSecret --HKDF(context="encryption")--> encryptionKey
           --HKDF(context="authentication")--> macKey
~~~

Here, the derivation context must be designed to separate purposes and match the protocol. **HKDF does not turn a weak password into a key stronger than the input entropy**; deriving from passwords must use a password-dedicated KDF.

A **KEK (Key Encryption Key)** is a key used to wrap or protect a **DEK (Data Encryption Key)**. Both DEKs and KEKs can be symmetric secret keys, but their management roles and sensitivity levels differ.

## 4. Properties That Determine Secret Key Security

| Property | Meaning | Design Decision Example |
| --- | --- | --- |
| **Randomness / entropy** | Hard to guess, hard to brute-force | Generate via CSPRNG or KMS rather than from timestamps |
| **Key length** | Size of the key space, appropriate to the algorithm | AES permits 128-, 192-, or 256-bit keys |
| **Usage purpose** | Avoids using one key across multiple mechanisms | Separate AES and HMAC keys |
| **Blast radius** | Which data is impacted upon key compromise | Separate keys by environment, service, or tenant when needed |
| **Usage permissions** | Who can encrypt, decrypt, wrap/unwrap | Least-privilege IAM/KMS policies |
| **Lifecycle and versioning** | When created, activated, replaced, retired, and destroyed | Attach key ID/version to ciphertext |
| **Recoverability** | Ability to read data still within retention periods | Controlled key backup/recovery |

**Key length is not the whole story:** AES-256 with a key generated from a predictable string or leaked in logs can be less secure than AES-128 with a properly generated and managed key. Specific algorithm choices should rely on security requirements, applicable standards, performance constraints, and current policies.

**A long key does not guarantee integrity on its own either.** For instance, AES is a block cipher; choosing the wrong mode of operation may fail to provide ciphertext authentication. Do not use ECB to protect general data. For application data, prefer AEAD and handle authentication errors properly.

## 5. Lifecycle of a Secret Key

Key management protects a secret key from creation until it no longer exists in any usable location.

~~~mermaid
flowchart LR
    A[Define purpose and permissions] --> B[Generate key]
    B --> C[Provision and activate]
    C --> D[Store and use]
    D --> E[Rotate / replace]
    E --> D
    D --> F[Retire / disable]
    F --> G[Retain if needed for old data decryption]
    G --> H[Securely destroy]
~~~

### 5.1. Generation

Symmetric keys must be generated from a **cryptographically secure random source (CSPRNG)** or through an appropriate KMS/HSM. Avoid:

- Using general-purpose random numbers of a programming language;
- Using timestamps, UUIDs not designed as keys, or predictable identifiers;
- Concatenating strings and hashing predictable info then claiming you have a strong key;
- Designing your own key generation algorithm or key derivation protocol when vetted libraries exist.

For example, in Java, `KeyGenerator` generates AES keys using the provider's cryptographic mechanism; `SecureRandom` serves to generate nonces and appropriate random material. In production environments, consider letting KMS create DEKs and protect higher-tier key versions.

### 5.2. Provisioning and Storage

Only authenticated workloads with a valid purpose may use a key. When available as an option, **higher-tier keys do not leave the KMS/HSM**; applications call the service to request operations or receive authorized temporary DEKs.

Do not store plaintext secret keys in source code, repositories, configuration variables baked into images, committed files, logs, or tracing. Environment variables are not inherently safe either: they can leak via process access permissions, diagnostic tools, or deployment configs. If key material must be transmitted, protect the transport channel and authenticate both endpoints.

Keys in **RAM** still face risks via memory dumps, debuggers, application bugs, or compromised hosts. Minimize plaintext DEK lifetime, restrict process permissions, and avoid unnecessary key copying/serialization. In Java, attempting to zero out sensitive byte arrays is only risk reduction because the runtime and libraries may make copies beyond your control.

### 5.3. Use and Audit

Permissions should be split by operation: a write service may only need **Encrypt/GenerateDataKey**, a read service is granted **Decrypt/Unwrap** when genuinely needed; deleting keys or modifying policies belongs to a separate administrative role.

Each KMS usage request should be linkable to **service identity, key ID, operation, timestamp, outcome, and request/correlation ID**, depending on platform support. Monitor anomalies such as sudden spikes in decrypts, out-of-process policy changes, attempts to use another environment's key, or unexpected deletion requests. Do not write key contents or plaintext data into audit logs.

### 5.4. Rotation and Replacement

When scheduled for key replacement or upon signs of leakage:

1. Generate and activate a new secret key version.
2. Switch **new data encryption** to the new version.
3. Maintain decryption capability for old ciphertexts using the old key for as long as required.
4. Decide whether old data needs re-encryption or merely DEK rewrapping, depending on key type and risk model.
5. Narrow permissions on the old key, retire it, and eventually destroy it per policy.

**Rotation does not automatically resolve a key compromise.** If a DEK was stolen, an attacker may still decrypt previously collected ciphertexts. You must assess the affected data scope, replace the appropriate keys, re-encrypt affected data when necessary, and address remaining key copies.

### 5.5. Disablement, Revocation, and Destruction

**Disable** typically prevents a key from being used while remaining reversible; **retire** stops usage for new data; **destroy** destroys key material so it can no longer be used. "Revocation" must be understood by specific mechanism: symmetric keys are controlled via policy, state, and key replacement; digital certificate revocation has its own mechanisms for asymmetric systems.

Before destroying, you must know whether **backups, snapshots, long-term archives, cross-region replicas, and dependent systems** still need the key. Destroying every usable copy of a secret key can render data encrypted by that key **unrecoverable**—known as **cryptographic erasure** under appropriate conditions. Deleting a key record in KMS is insufficient to claim data is erased if the key remains elsewhere or plaintext copies still exist.

## 6. Secret Keys in KMS, HSM, and Envelope Encryption

**KMS (Key Management Service)** is the service layer managing keys, versions, usage permissions, and auditing. **HSM (Hardware Security Module)** is a device providing a hardware boundary for key material and cryptographic operations; KMS can use HSMs as its protective foundation. KMS does not by itself replace business authorization, application security, and end-to-end data protection.

To encrypt large volumes of data, **envelope encryption** designs typically use:

- **DEK:** a temporary AES secret key to encrypt data directly.
- **KEK:** a key wrapping the DEK, usually protected and access-controlled by KMS/HSM.
- **Wrapped DEK:** the DEK protected by the KEK, which can be stored alongside ciphertext.

~~~mermaid
sequenceDiagram
    participant App as Application
    participant KMS as KMS/HSM
    participant DB as Database
    App->>KMS: GenerateDataKey / request DEK creation
    KMS-->>App: Temporary plaintext DEK + wrapped DEK
    App->>App: AES-GCM encrypt data with DEK
    App->>DB: Ciphertext + nonce + tag + wrapped DEK + key ID
    Note over App: Minimize plaintext DEK retention time
    App->>DB: Read encrypted payload
    DB-->>App: Ciphertext and wrapped DEK
    App->>KMS: Decrypt/Unwrap wrapped DEK
    KMS-->>App: DEK (if authorized)
    App->>App: AES-GCM decrypt, verify tag/AAD
~~~

**Distinguishing KEK rotation from DEK rotation:** if replacing a KEK and the mechanism supports it, the system can **rewrap** DEKs without re-encrypting all data. If a DEK must be replaced because it was exposed or exceeded usage limits, data encrypted under the old DEK typically must be **decrypted and re-encrypted** under a new DEK.

Using envelope encryption does not mean applications never see a secret key: in the common flow pattern, the application holds a **short-lived plaintext DEK**. For higher protection requirements, architectures can perform cryptographic operations within a trusted enclave or specially controlled service, trading off latency, data volume, and cost.

## 7. Java Example: Creating and Using a Secret Key with AES-GCM

The example below illustrates **AES-256 key generation, authenticated encryption, and decryption**. It is not a complete key storage system. In real deployments, obtain DEKs through a KMS/envelope encryption workflow, store necessary metadata, and control access permissions.

~~~java
import java.nio.charset.StandardCharsets;
import java.security.SecureRandom;
import java.util.Arrays;
import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

public class SecretKeyDemo {
    private static final SecureRandom RANDOM = new SecureRandom();
    private static final int GCM_NONCE_BYTES = 12;
    private static final int GCM_TAG_BITS = 128;

    public static void main(String[] args) throws Exception {
        // Generate an AES secret key from the provider's cryptographic random source.
        KeyGenerator generator = KeyGenerator.getInstance("AES");
        generator.init(256);
        SecretKey secretKey = generator.generateKey();

        // In a single-run example, generate a fresh 96-bit nonce.
        // Large systems must ensure non-repeating nonces on the same secret key.
        byte[] nonce = new byte[GCM_NONCE_BYTES];
        RANDOM.nextBytes(nonce);

        // AAD must be determined from a trusted context upon decryption.
        byte[] aad = "tenant-42|record-1001"
                .getBytes(StandardCharsets.UTF_8);
        byte[] plaintext = "Du lieu can bao ve"
                .getBytes(StandardCharsets.UTF_8);

        Cipher encryptor = Cipher.getInstance("AES/GCM/NoPadding");
        encryptor.init(Cipher.ENCRYPT_MODE, secretKey,
                new GCMParameterSpec(GCM_TAG_BITS, nonce));
        encryptor.updateAAD(aad);
        // With JCA, doFinal returns ciphertext combined with the authentication tag.
        byte[] ciphertextAndTag = encryptor.doFinal(plaintext);

        // Store nonce + ciphertextAndTag + key ID/version metadata.
        // DO NOT store plaintext secretKey alongside ciphertext.

        Cipher decryptor = Cipher.getInstance("AES/GCM/NoPadding");
        decryptor.init(Cipher.DECRYPT_MODE, secretKey,
                new GCMParameterSpec(GCM_TAG_BITS, nonce));
        decryptor.updateAAD(aad);
        byte[] restored = decryptor.doFinal(ciphertextAndTag);

        if (!Arrays.equals(plaintext, restored)) {
            throw new IllegalStateException("Data mismatch");
        }
        System.out.println("Giai ma va xac thuc thanh cong");
    }
}
~~~

**Points to check when turning this example into production code:**

1. **Do not reuse a nonce with the same key.** Every encryption needs a valid nonce; manage collision risks across multiple instances, restarts, and within algorithm limits.
2. **Store key ID and version.** After rotation, the application needs to identify the right key/DEK version to open old data.
3. **Use AAD from a trusted context.** For multi-tenant data, tenant ID/record ID values during decryption must tie to an authorized object rather than blindly trusting metadata supplied by untrusted callers.
4. **Handle authentication errors.** Invalid ciphertext/tag/AAD must be rejected; never ignore authentication exceptions or return partial plaintext.
5. **Minimize lifetime of plaintext and DEK.** Do not print real data or keys to console/logs; apply safe policies for memory, dumps, and tracing.
6. **Use KMS for key lifecycle.** Generating a key in memory merely demonstrates the API and does not address recoverability, authorization, auditing, and rotation management.

## 8. Common Risks and How to Prevent Them

| Mistake | Risk | Appropriate Practice |
| --- | --- | --- |
| Hard-coding secret keys or pushing them to Git | Anyone with source access can obtain the key | Use KMS/secret store, scan for leaks, replace compromised keys |
| Using one secret key for all services, tenants, and environments | Blast radius upon compromise is too large | Separate by purpose and appropriate data boundaries |
| Storing plaintext DEKs right next to ciphertext | Database compromise can also expose keys | Envelope encryption and permission separation with KEK |
| Granting decrypt permission to every service account | Compromised workload can decrypt data outside its duties | Least privilege by operation, identity, and scope |
| Using AES-GCM while repeating nonces | Can destroy confidentiality and integrity guarantees | Design unique nonce allocation, monitor usage limits |
| Losing keys or deleting old keys too early | Cannot decrypt data and backups | Map dependencies, recovery, and retention periods |
| Rotating keys without replacing affected data after compromise | Old ciphertexts remain threatened | Incident response, re-encrypt/rewrap per key type |
| Printing secret keys/DEKs/plaintext to logs or traces | Secrets spread into observability systems | Ban secret logging, apply redaction, and monitor access |
| Using the same key for encryption and independent MAC generation | Mixes purposes, creating protocol risks | Generate separate keys or derive keys by context |
| Assuming KMS Decrypt permission equals business data read permission | Privilege bypass at the application layer | Check both user permissions and workload permissions |

## 9. Scenario Example: Multi-Tenant Data Storage System

A service stores personal information of multiple tenants. The system chooses AES-GCM, each record has a DEK generated by KMS or within an appropriate key scope, and the production KEK is protected in KMS.

**On write:** the service checks business permissions, obtains a valid DEK, generates a fresh nonce, encrypts the data with tenant ID and record ID as AAD, then stores ciphertext, tag, nonce, wrapped DEK, and key ID/version.

**On read:** the service checks record access permissions; only then does it ask KMS to unwrap the wrapped DEK. The service decrypts with AAD determined from the authenticated tenant and record. If ciphertext was swapped to another record where AAD mismatches, tag verification must fail.

**When a service account is compromised:** the security team must lock or narrow KMS permissions, review anomalous decrypt calls, identify affected DEKs/KEKs and data, and orchestrate rotation and re-encryption if needed. If only account permissions are revoked while the attacker already extracted DEKs or plaintext, the volume of potentially exposed data must be assessed separately.

**When preparing to delete an old KEK:** operations must confirm no wrapped DEKs or backups still depend on that version; if any remain, rewrap or keep the old key in an appropriate state during the retention period.

In this example, **a secret key is a cryptographic asset requiring management**. The database, business read permissions, KMS permissions, ciphertext metadata, auditing, and recoverability all directly affect its security.

## 10. Checklist for Engineers

- [ ] Clearly defined whether the secret key is used for encryption, MAC, or key wrapping?
- [ ] Key generated by CSPRNG or KMS, with length appropriate to the algorithm?
- [ ] Distinguished symmetric key from private key, password, and API key?
- [ ] Separated keys by purpose, environment, and appropriate blast-radius boundaries?
- [ ] Least-privilege IAM/KMS policies in place per operation and workload?
- [ ] No plaintext secret keys in source code, logs, images, or data records?
- [ ] For AES-GCM, nonces are never reused with the same key; AAD and tags are verified?
- [ ] Encrypted payload includes key ID/version, nonce, tag, and wrapped DEK when needed?
- [ ] Strategy exists for rotation, reading old data, rewrap/re-encrypt, and key compromise response?
- [ ] Verified data recoverability and dependencies before destroying a key?
- [ ] Audits contain sufficient forensic information without exposing keys or plaintext?

## 11. Self-Check Questions

**Question 1. Is a secret key in AES the same as a private key in RSA?**  
No. A secret key in AES is a symmetric key. A private key is the secret component of an asymmetric key pair; the corresponding public key can be made public.

**Question 2. Does HMAC protect message content confidentiality?**  
No. HMAC helps verify integrity and MAC generation origin among a group sharing the secret key; to protect content confidentiality, use an appropriate encryption mechanism.

**Question 3. Why should an arbitrary password string not be fed directly into AES as a key?**  
Because character length does not guarantee entropy and passwords can be guessed; deriving a key from a password requires an appropriate specialized KDF.

**Question 4. Can nonces and key IDs be made public?**  
Generally yes: nonces and key IDs are not secret keys. However, nonces must meet per-key uniqueness requirements and metadata must be handled properly, especially when binding AAD to a trusted context.

**Question 5. Why does rotating a KEK not necessarily require re-encrypting all ciphertext?**  
Because DEKs can simply be rewrapped under the new KEK. Conversely, replacing a DEK used to encrypt data typically requires re-encrypting the related data.

**Question 6. If a secret key is deleted, is the ciphertext definitely securely erased?**  
Not necessarily. You must confirm every usable copy of the key has been destroyed and account for remaining plaintext, backups, snapshots, and dependent systems.

## Remember

**A secret key is a key that must be kept confidential to perform cryptographic operations, typically a symmetric key in AES and HMAC.** Protecting a secret key requires more than hiding a string: you must generate keys securely, use the right algorithm and purpose, control permissions via KMS/HSM when appropriate, apply envelope encryption, manage nonces/metadata, record audits, and plan key rotation and destruction. A compromised or lost secret key can cause loss of **confidentiality** or **data recoverability**, even when the chosen cryptographic algorithm is strong.
