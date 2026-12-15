# AES – Advanced Encryption Standard in Symmetric Cryptography

**AES (Advanced Encryption Standard)** is the standard **symmetric block cipher** algorithm: the same secret key is used during both encryption and decryption. AES is a common foundation for protecting data at rest, data in transit over secure protocols, data keys in distributed systems, and many **envelope encryption** solutions.

In the **Symmetric Cryptography** chapter of module **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS**, this lesson focuses on how AES works at the level needed by system designers; how to choose encryption modes and manage keys and nonces/IVs; its relationship with asymmetric cryptography, digital signatures, and KMS/HSM; and risks across the key lifecycle from **generation, provisioning, storage, usage, rotation, to revocation and destruction**.

> **Key principle:** AES is a block cipher primitive and **does not by itself constitute a complete secure data encryption mechanism**. AES must be paired with an appropriate mode of operation, nonce/IV rules, and integrity checks. For new application data, **AES-GCM** is a common choice when the system guarantees its usage requirements.

## 1. What is AES and what problem does it solve?

AES is a symmetric algorithm standardized in **FIPS 197**. The algorithm transforms a 128-bit data block into a 128-bit ciphertext block under the control of a secret key. Decryption uses the same secret key to recover the original block.

AES has three standardized key sizes:

| Variant | Key length | Fixed block size | Number of transformation rounds |
| --- | ---: | ---: | ---: |
| **AES-128** | 128 bits (16 bytes) | 128 bits (16 bytes) | 10 |
| **AES-192** | 192 bits (24 bytes) | 128 bits (16 bytes) | 12 |
| **AES-256** | 256 bits (32 bytes) | 128 bits (16 bytes) | 14 |

**AES-256 does not have a 256-bit block size**: the AES block size is always 128 bits. The bit count in the name indicates only the **key length**. AES-128 still provides a very high level of security when implemented properly; choosing AES-256 is typically tied to policy requirements or long-term safety margins, and may affect performance depending on hardware.

AES is suitable when two communicating endpoints already share a secret key or when an application has a key management service ensuring key provisioning. Compared to asymmetric encryption, AES typically offers very strong performance when processing large data volumes.

**AES is not a hash function, digital signature algorithm, or key exchange mechanism.** AES-GCM authenticates ciphertext integrity based on a shared secret key, but does not provide publicly verifiable digital signature proof like Ed25519 or RSA-PSS. Asymmetric cryptography can be used to establish/protect AES keys; digital signatures can add signer authenticity per business requirements.

## 2. Inside AES: understanding enough to choose the right solution

AES is a **substitution–permutation network** operating on a 128-bit state, commonly represented as a 4 × 4 byte matrix. According to the AES round structure, the main transformations are:

- **SubBytes:** substitutes each byte using a non-linear lookup table (S-box).
- **ShiftRows:** cyclically shifts the rows of the state.
- **MixColumns:** mixes bytes within each column to diffuse data influence.
- **AddRoundKey:** combines the state with a round key derived from the original key.

The final round omits the MixColumns step per specification. These steps create **confusion and diffusion**, making the relationship among plaintext, ciphertext, and key difficult to exploit with known cryptanalytic techniques when used with proper parameters.

In Java applications, **never write SubBytes/MixColumns yourself or roll your own AES implementation**. Use vetted libraries and providers; the hardest operational problems usually lie in **encryption modes, nonces, key management, decryption permissions, and metadata**.

## 3. Why does AES need a mode of operation?

A single AES transformation processes only **one 16-byte block**. Files, records, and messages are usually of arbitrary length, so a **mode of operation** must be used to encrypt multiple bytes and, when needed, provide integrity authentication.

| Mode/mechanism | Key properties | Implementation choice |
| --- | --- | --- |
| **AES-GCM** | Authenticated encryption (**AEAD**), provides confidentiality and integrity verification for ciphertext/AAD. | Usually preferred for new application data when unique nonce management and key usage limits are enforced. |
| **AES-CTR** | Generates a keystream from AES; **does not self-authenticate** ciphertext. | Use only in designs with a separate, vetted authentication mechanism. |
| **AES-CBC** | Block encryption with chaining and appropriate padding; **does not self-authenticate**. | Mostly seen in legacy systems; if required, needs a proper authentication protocol and safe error handling. |
| **AES-ECB** | Encrypts identical blocks independently. | **Do not use to encrypt general data** because it leaks repeating plaintext patterns. |
| **AES-XTS** | Encryption mode oriented toward positional storage sectors/blocks; does not provide general-purpose authentication. | Suitable for certain disk encryption systems, does not replace AEAD at the record/message layer. |
| **AES-KW / AES-KWP** | Specialized mechanism for wrapping other key material. | Used for protecting DEKs/other keys per supported standards and scope. |

For example, if the same plaintext block appears multiple times, AES-ECB with the same key produces the exact same corresponding ciphertext block; this can expose data structure. Similarly, AES-CBC or AES-CTR used without an authentication mechanism will not reliably detect malicious ciphertext modifications.

**Do not evaluate an algorithm choice merely by checking for the string "AES".** Review the full combination: **algorithm + mode + padding + nonce/IV + tag + key usage rules**.

## 4. AES-GCM: encryption and authentication in one mechanism

**GCM (Galois/Counter Mode)** is an authenticated encryption mode using AES to protect data. It is a form of **AEAD (Authenticated Encryption with Associated Data)**.

The basic inputs to an AES-GCM encryption operation are:

1. **Key (K):** secret AES key, typically 128 or 256 bits long.
2. **Nonce/IV (N):** a value that does not need to be kept secret but must **not repeat with the same key** per mode rules; 96 bits (12 bytes) is the typical size.
3. **Plaintext (P):** data to encrypt.
4. **AAD:** additional data that is **authenticated but not encrypted**, such as a validated tenant ID, object ID, or schema version.

The output is **ciphertext (C)** and an **authentication tag (T)**. When decrypting, the system must supply the same key, nonce, and AAD; modified ciphertext/tag or wrong AAD must cause authentication verification to fail.

~~~mermaid
flowchart LR
    K["Secret AES key"] --> E["AES-GCM encrypt"]
    N["Per-key unique nonce"] --> E
    A["AAD: authenticated metadata"] --> E
    P["Plaintext"] --> E
    E --> C["Ciphertext + Tag"]
    C --> D["AES-GCM decrypt + verify"]
    K --> D
    N --> D
    A --> D
    D --> R{"Tag valid?"}
    R -->|Yes| O["Return plaintext"]
    R -->|No| X["Reject data"]
~~~

**AAD is not encrypted**: anyone inspecting the payload can still read AAD if the protocol stores it in plaintext. AAD ensures data is bound to its context **only if the decrypting side also validates that context from a trusted source**. Never trust a client-supplied tenant ID and treat tag verification as proof of client authorization.

### 4.1. How critical is the nonce?

With AES-GCM, **reusing the same nonce under the same key is a severe security flaw**: it can reveal relationships between plaintexts and break integrity. The nonce may be public and is typically stored right beside the ciphertext, but it must never repeat per key.

- For moderate ciphertext counts, the system can generate 96-bit nonces with a cryptographic random number generator (**CSPRNG**) and enforce an invocation limit per key to keep collision probability sufficiently low.
- For systems issuing very large numbers of ciphertexts or with multiple workers sharing a key, design **controlled unique nonces**, such as a counter safely partitioned per session/worker, alongside key usage limit policies.
- Never hardcode a fixed nonce like all zero bytes, never rely directly on timestamps for uniqueness, and never reuse nonces after restart if the allocator does not guarantee persistence.
- When multiple key versions exist, store the **key ID/version** with the ciphertext to locate the right decryption key. Configure separate key policies per purpose and environment.

In AES-GCM, tags are typically 128 bits long. Do not arbitrarily truncate the tag to save space without a specific assessment of security level, usage limits, and protocol requirements.

### 4.2. What does GCM check, and what does it not check?

AES-GCM provides **confidentiality and integrity authenticity** of ciphertext and AAD in a model where two sides know the same key. It **does not by itself solve** user authorization, signer identification, replay resistance, or data expiration management.

For example: an attacker copies an old ciphertext/tag/nonce verbatim and resends it. If the system only checks the tag, the old ciphertext may still authenticate successfully. To prevent **replay**, the application needs sequence numbers, verified timestamps, business nonces, or processed-state tracking depending on the protocol.

## 5. Java 17+ example: AES-256-GCM encryption/decryption

The following example illustrates JCA (**Java Cryptography Architecture**) with an AES-256 key generated via **KeyGenerator**, a fresh 12-byte nonce, AAD, and tag verification upon decryption. The key is kept in memory only to simplify the lesson; production systems should use KMS/HSM or an appropriate key protection mechanism.

~~~java
import java.nio.charset.StandardCharsets;
import java.security.SecureRandom;
import java.util.Arrays;
import java.util.Base64;
import javax.crypto.AEADBadTagException;
import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

public class AesGcmDemo {
    private static final int NONCE_BYTES = 12;
    private static final int TAG_BITS = 128;

    public static void main(String[] args) throws Exception {
        KeyGenerator generator = KeyGenerator.getInstance("AES");
        generator.init(256);
        SecretKey dek = generator.generateKey();

        byte[] nonce = new byte[NONCE_BYTES];
        new SecureRandom().nextBytes(nonce);

        byte[] aad = "tenant=shop-a;record=order-123;v=1"
                .getBytes(StandardCharsets.UTF_8);
        byte[] plaintext = "Thong tin don hang nhay cam"
                .getBytes(StandardCharsets.UTF_8);

        // Encrypt with a fresh nonce for this encryption operation.
        Cipher encryptor = Cipher.getInstance("AES/GCM/NoPadding");
        encryptor.init(Cipher.ENCRYPT_MODE, dek,
                new GCMParameterSpec(TAG_BITS, nonce));
        encryptor.updateAAD(aad);
        byte[] ciphertextAndTag = encryptor.doFinal(plaintext);

        // Can store nonce + ciphertextAndTag + AAD/metadata + key ID.
        // Never log or print secret key bytes.
        System.out.println("Nonce (Base64): " +
                Base64.getEncoder().encodeToString(nonce));
        System.out.println("Ciphertext + tag (Base64): " +
                Base64.getEncoder().encodeToString(ciphertextAndTag));

        Cipher decryptor = Cipher.getInstance("AES/GCM/NoPadding");
        decryptor.init(Cipher.DECRYPT_MODE, dek,
                new GCMParameterSpec(TAG_BITS, nonce));
        decryptor.updateAAD(aad);
        byte[] recovered = decryptor.doFinal(ciphertextAndTag);
        System.out.println(new String(recovered, StandardCharsets.UTF_8));

        // Modifying one byte of ciphertext causes tag verification to fail.
        byte[] tampered = ciphertextAndTag.clone();
        tampered[0] ^= 1;
        try {
            Cipher check = Cipher.getInstance("AES/GCM/NoPadding");
            check.init(Cipher.DECRYPT_MODE, dek,
                    new GCMParameterSpec(TAG_BITS, nonce));
            check.updateAAD(aad);
            check.doFinal(tampered);
            throw new IllegalStateException("Tampering was not rejected");
        } catch (AEADBadTagException expected) {
            System.out.println("Rejected modified ciphertext");
        }

        Arrays.fill(plaintext, (byte) 0);
        Arrays.fill(recovered, (byte) 0);
    }
}
~~~

In real implementations, pay attention to:

- In JCA, the string **AES/GCM/NoPadding** selects AES with GCM mode; GCM does not use PKCS#5-style padding like CBC.
- Java's **doFinal** typically returns ciphertext combined with the tag and verifies the tag on decryption. Never trust or process plaintext before verification completes; be especially cautious with streaming designs.
- The nonce must be generated **fresh for each encryption with the same DEK**. The example generates a random nonce, which is suitable for illustration but **not yet a large-scale nonce manager**.
- **AES-GCM does not encrypt AAD**. When recovering ciphertext, supply the exact AAD value and enforce access control based on the caller's real identity.
- Array clearing zeroizes only the specified arrays, and **does not guarantee that every copy of the key or plaintext in the JVM has been erased**.
- In real decryption, handle verification errors by **rejecting the data**, without leaking sensitive details through error messages, logs, or API responses.
- The example holds the key in RAM to teach JCA syntax; persistently stored ciphertext needs **key ID, version, nonce, tag, and metadata** for future decryption.

## 6. AES and key management: DEK, KEK, KMS/HSM

In a secure design, distinguish between a **DEK (Data Encryption Key)** used directly on data and a **KEK (Key Encryption Key)** used to protect the DEK. A KEK can be a symmetric AES key managed by **KMS**; wrapping uses AES-KW/KWP or provider-supported wrap/encrypt APIs.

~~~mermaid
flowchart TB
    APP["Application"] --> DEK["Generate AES DEK for data"]
    DEK --> ENC["AES-GCM: encrypt data"]
    ENC --> C["Ciphertext + nonce + tag"]
    DEK --> WRAP["Wrap DEK"]
    KMS["KMS/HSM holds KEK"] --> WRAP
    WRAP --> W["Wrapped DEK + key ID"]
    C --> STORE["Store ciphertext and wrapped DEK"]
    W --> STORE
    STORE --> READ["Authenticated & authorized read request"]
    READ --> UNWRAP["KMS: unwrap DEK"]
    KMS --> UNWRAP
    UNWRAP --> DEC["AES-GCM: decrypt + verify tag"]
    STORE --> DEC
~~~

This is **envelope encryption**: symmetric encryption handles bulk data efficiently, while KMS/HSM centralizes KEK protection, access control, and key usage logging. Some systems use asymmetric mechanisms (e.g., key exchange via ECDH or wrapping keys with a public key) to provision or protect AES keys; that does not change the symmetric role of AES when encrypting data.

**KMS (Key Management Service)** manages key lifecycle and usage APIs. An **HSM (Hardware Security Module)** is dedicated hardware with mechanisms to protect key material, which may serve as a component inside a KMS platform. Some KEKs are marked **non-exportable** so raw key material cannot be exported outside.

However, **an unexportable KEK does not mean safety if decrypt/unwrap permissions are granted too broadly**. An attacker authorized to call the unwrap API can obtain plaintext DEKs in certain designs. Therefore, enforce access controls by workload/tenant/environment, separate administrative duties from key-usage duties, and monitor unusual calls.

### 6.1. Can AES be used directly with a password?

**A user password is not a random AES key with sufficient entropy.** Never take the UTF-8 bytes of a password and pad/truncate them to 16 or 32 bytes as an AES key. When deriving an encryption key from a password is truly needed, use a properly configured **password-based KDF** (such as Argon2id, scrypt, or PBKDF2 depending on environment and requirements) with a dedicated salt and evaluated cost parameters.

For **login authentication**, normally **store a dedicated password hash** via an appropriate password hashing algorithm rather than encrypting the password with AES for later decryption. That is a different problem from application data encryption.

## 7. AES key lifecycle

| Phase | Required work | Risk if done wrong |
| --- | --- | --- |
| **Generation** | Generate with **CSPRNG** or KMS/HSM; choose AES-128/256 per requirements. | Predictable keys, or unintended reuse of the same key across multiple places. |
| **Provisioning** | Assign key ID, version, owner, tenant, purpose, environment, and usage limits. | Using the wrong key or cross-tenant decryption. |
| **Storage** | Protect DEKs with KEK/envelope encryption; restrict export and logging; control backups. | DEK/KEK leakage from repositories, caches, dumps, or storage. |
| **Usage** | AES-GCM with unique nonce per key; verify AAD/tag; authorize decrypt. | Nonce collision, tampered ciphertext, or unauthorized parties reading data. |
| **Rotation** | Generate new key version, switch new writes, migrate old data when needed. | Unable to decrypt historical data or retaining a compromised key for too long. |
| **Revocation/disabling** | Stop using key for new data, block APIs per policy, handle cached DEKs. | Application keeps using old key or continues unauthorized decryption. |
| **Destruction** | Inventory data, backups, replicas, and all key copies; verify retention requirements. | Permanent data loss or unintended key recovery remains possible. |

**KEK rotation** may only require **rewrapping DEKs** without re-encrypting all data. Conversely, when an **AES DEK is actually compromised**, changing only the KEK does not protect ciphertext already encrypted with that DEK: evaluate replacing the DEK and re-encrypting affected data.

**Crypto-shredding** is a strategy for cryptographic deletion by destroying the keys needed to decrypt. It is effective only when all DEK/KEK copies and alternative recovery paths are handled and no unintended plaintext remains. Destroying a shared KEK can render multiple data groups unreadable, so design key scope to match data deletion requirements.

## 8. Design example: invoice encryption in a multi-tenant system

Suppose a sales system stores invoices for tenant A and tenant B. Proposed design:

1. Each invoice or policy-defined group of invoices has its **own AES DEK**, generated by CSPRNG/KMS.
2. Invoice data is encrypted with **AES-256-GCM** and a non-repeating nonce for that DEK. AAD includes tenant ID and object ID obtained from the application's authenticated context.
3. The DEK is **wrapped under the appropriate KEK**, with key ID and version; ciphertext, nonce, tag, wrapped DEK, and authenticated metadata are stored consistently.
4. When tenant A requests to read an invoice, the API checks access rights for the exact tenant/object, then calls unwrap/decrypt only for authorized data.
5. KMS logs wrap/unwrap operations per policy; the application logs invoice access without logging plaintext DEKs/KEKs.
6. During key rotation, the application supports reading old-version data during a controlled transition window. Before destroying old keys, verify backups and recovery capability.

**Failure scenario:** If the API accepts an arbitrary tenant ID from the request and uses that value as AAD without verifying ownership, a user allowed to call unwrap or able to swap records could access another tenant's data. The AES-GCM tag still validates against the matching AAD, **but does not replace business authorization**.

**Another scenario:** If two workers issue nonces using the same counter that resets to 0 after every restart while still sharing the same DEK, nonce collision risk can break AES-GCM security. Design per-worker nonce or key allocation to prevent collisions while ensuring persistence across restarts.

## 9. Controls and auditing when operating AES

A system using AES securely must control not only how encryption is performed, but also access permissions and incident detection capabilities:

- **Data and key classification:** define purpose, sensitivity, tenant boundaries, retention period, and DEK/KEK sharing scope.
- **Identity management:** grant encrypt/decrypt/unwrap permissions by workload identity rather than sharing one secret across all services.
- **Usage policy:** enforce safe algorithms/modes, cap encryption counts per key, and prevent nonce collisions.
- **Metadata management:** store algorithm, key ID, version, nonce, tag, and required AAD; validate integrity and origin of metadata.
- **Audit logs:** record actor, timestamp, key ID, action, outcome, and relevant context; never write raw keys, plaintext, or secrets into logs.
- **Operational defense:** control backups, KMS/HSM permissions, minimize DEK lifetime in RAM, and alert on anomalous unwrap behavior.
- **Recovery and incident response:** maintain restore plans, rewrap/re-encrypt procedures, key revocation/rotation, impact investigation, and destruction proof when required.

Never verify only whether calling the encrypt method succeeded. The design must prove the application uses the right key, right permissions, right context, and does not leave retained data unrecoverable.

## 10. Common mistakes

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Using **AES/ECB** for structured data | Leaks repeating patterns and block relationships. | Use a proper AEAD like AES-GCM. |
| Using CTR/CBC without ciphertext authentication | Inputs can be altered or error-handling flaws exploited. | Use AEAD or a standard encrypt-then-MAC protocol when required for compatibility. |
| Reusing a **GCM nonce with the same key** | Can break confidentiality and integrity. | Design unique nonce allocation and monitor key usage limits. |
| Picking AES-256 and assuming the system is secure | Risks in keys, nonces, AAD, authorization, and operations still remain. | Evaluate the overall solution and key lifecycle. |
| Hardcoding AES keys in source or broadly readable env vars | Key exposed via Git, images, logs, or config read access. | Use KMS/HSM or secret stores, restrict permissions, and rotate on incident. |
| Truncating/padding passwords into AES keys | Weak keys, easy to guess or brute-force. | Use random keys or a proper dedicated password KDF. |
| Omitting key ID, nonce, tag, or required AAD | Data becomes undecryptable or bound to the wrong context. | Define a versioned envelope/record format. |
| Rotating only KEK when DEK was compromised | Old ciphertext can still be opened with the leaked DEK. | Evaluate re-encrypting data with a new DEK. |
| Believing a GCM tag suffices for anti-replay | Valid old ciphertext can be accepted multiple times. | Add sequence numbers, expirations, and business-level replay checks. |
| Deleting KEK before migrating wrapped DEKs/backups | Data becomes unrecoverable. | Inventory dependencies, test restore, and destroy only after retention conditions are met. |

## 11. Self-check questions

1. How do AES-128 and AES-256 differ? Does the AES block size change?
2. Why is using AES-ECB to encrypt an image or many similar records insecure?
3. Which components must AES-GCM store alongside ciphertext to decrypt and verify authenticity?
4. When multiple workers encrypt with the same DEK, what ways exist to guarantee nonces do not collide?
5. Is AAD encrypted? Can AAD/tags serve as tenant authorization replacing ACLs?
6. What is the practical difference between rotating a KEK, rewrapping a DEK, and replacing a DEK?
7. When an AES DEK is compromised, which data is potentially affected and is changing the KEK sufficient?

**Key takeaway:** AES is a strong, efficient symmetric primitive, but application security depends on **the right mode, proper nonces, ciphertext authentication, protected secret keys, access control, and auditing**. Use AES-GCM to protect data, combine DEK/KEK and KMS/HSM when appropriate, and design rotation, revocation, recovery, and destruction paths from the start.
