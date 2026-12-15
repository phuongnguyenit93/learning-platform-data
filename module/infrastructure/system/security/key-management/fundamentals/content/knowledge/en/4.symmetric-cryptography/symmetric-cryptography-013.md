# Choosing Key Size in Symmetric Cryptography

## 1. Why must the right key size be chosen?

**Key size (key length)** is the number of bits in a cryptographic key as defined by the algorithm. In symmetric encryption, authorized parties share the same secret key to encrypt and decrypt data. Choosing a key size is a design decision: the key must be strong enough against the expected threat model, match how long data requires protection, and be supported by practical components.

For example, AES permits three key lengths: **128, 192, and 256 bits**. All three are valid sizes defined by AES; there is no rule forcing every system to use 256 bits. A system with long-term data confidentiality requirements may prefer AES-256; a vetted protocol designed around a 128-bit security target may choose AES-128. What matters is understanding the **target security level** and reviewing the entire architecture rather than staring solely at the number in the algorithm's name.

In the **Symmetric Cryptography** chapter of module **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS**, choosing key size must connect to the full key management lifecycle: generation, provisioning, storage, usage, rotation, revocation, and destruction. An AES-256 key written into logs or granted decryption access for every service can pose greater risk than an AES-128 key generated and protected properly.

**Learning objective:** After this lesson, you will be able to distinguish key size from other cryptographic parameters, choose among AES-128/192/256 based on real requirements, implement proper key lengths in Java, and plan key-size upgrades without losing the ability to decrypt historical data.

## 2. Concepts to distinguish

### 2.1. Key size, key space, and security strength

For an \(n\)-bit secret key chosen **uniformly and independently** across the full value space, the number of possible keys is:

\[
|K| = 2^n
\]

Thus, a 128-bit key has \(2^{128}\) possible values, whereas a 256-bit key has \(2^{256}\) values. Considering pure brute-force key search in classical computing models, increasing key length increases candidate counts exponentially.

However, **key space** is the count of representable values, whereas **security strength** is the estimated attack difficulty under specific assumptions. For a strong symmetric cipher with properly generated keys, resistance against key search closely matches key length. In practice, effective security may be lower due to algorithm, mode, usage volume, key generation, or implementation bugs.

| Concept | Meaning | Common misconception |
| --- | --- | --- |
| **Key size** | Number of key bits accepted by the algorithm | Seeing a 32-byte string and assuming it is a strong 256-bit key |
| **Key space** | Set of representable candidate keys | Assuming the app necessarily picks uniformly across the full set |
| **Entropy** | Practical unpredictability of a key or its generation source | Padding a short password to 32 bytes and using it as an AES-256 key |
| **Security strength** | Estimated attack difficulty under a specific model | Assuming any algorithm with a 256-bit key matches AES-256 strength |
| **Key lifetime** | Duration or usage limit of a key | Assuming a longer key allows unlimited invocations |

For instance, an app takes the string `"123456"`, zero-pads it to 32 bytes, and passes it to AES-256. The API accepts a **256-bit** input, yet the key stays trivial to guess because the underlying secret is weak. **Representation size creates zero additional entropy.**

### 2.2. Key size differs from block size, nonce, IV, and tag

With AES, **block size is always 128 bits**, whether the key is AES-128, AES-192, or AES-256.

When using AES-GCM, we also manage **nonce/IV**, **authentication tag**, and optionally **AAD** (Additional Authenticated Data):

| Parameter | Example in AES-256-GCM | Function |
| --- | --- | --- |
| AES key | **256 bits = 32 bytes** | Secret controlling encryption/decryption |
| AES block size | **128 bits = 16 bytes** | Internal block processing size of AES |
| GCM nonce/IV | Typically **96 bits = 12 bytes** | Distinguishes encryptions under the same key |
| Authentication tag | Typically **128 bits = 16 bytes** | Verifies validity of ciphertext and AAD |
| AAD | Application-defined length | Authenticates context without encrypting AAD contents |

Nonces and tags **are not keys**. Nonces need not be secret, yet in GCM **you must never reuse a nonce for two encryptions under the same key**. Upgrading from AES-128 to AES-256 does not fix a colliding nonce; that flaw can severely impact both confidentiality and authenticity.

## 3. Comparing AES-128, AES-192, and AES-256

AES is a standard block cipher supporting exactly these three key lengths:

| Criterion | AES-128 | AES-192 | AES-256 |
| --- | ---: | ---: | ---: |
| Key length | 128 bits | 192 bits | 256 bits |
| Key length in bytes | 16 | 24 | 32 |
| AES rounds | 10 | 12 | 14 |
| Block size | 128 bits | 128 bits | 128 bits |
| Classical brute-force strength, under standard assumptions | ~128 bits | ~192 bits | ~256 bits |
| Common considerations | Strong security, widespread, broad support | Intermediate option; verify interoperability | Larger long-term safety margin; often chosen to satisfy policies |

**AES-128 is not considered weak merely for having fewer bits than AES-256.** Brute-forcing a properly randomly generated AES-128 key remains far beyond the practical capabilities of classical computing systems today. AES-256 offers a larger key-search margin at a slight extra compute cost depending on hardware/provider. With hardware acceleration, the real-world latency difference can be tiny relative to total application processing time; measure on your actual infrastructure.

### 3.1. When might AES-128 be chosen?

AES-128 can be appropriate when:

- The system's target security level is around **128 bits** and policies permit it.
- The algorithm, mode, libraries, and entire protocol have been evaluated at that level.
- Data has no specific requirement mandating AES-256, and performance or interoperability is important.
- The system enforces **secure key generation, AEAD, nonce management, authorization, auditing, and rotation**.

For example, a platform handling short-lived sessions may use a protocol standardized at 128-bit security. In protocols like TLS, symmetric cipher suites are **negotiated and managed by the protocol library**; avoid overriding session keys externally outside the protocol.

### 3.2. When might AES-256 be chosen?

AES-256 is typically a candidate when:

- Organizational policies, contractual obligations, or product requirements mandate 256-bit symmetric keys.
- Data must stay confidential long-term and the architecture desires extra safety margin.
- Java, KMS/HSM, and peer systems support AES-256 well while meeting performance goals.
- The organization prefers higher symmetric strength when preparing for future compute risks, including certain post-quantum considerations.

**Note on quantum computing:** In theoretical models, Grover's algorithm can reduce brute-force search steps for symmetric keys; translating that into realistic attack cost depends heavily on quantum hardware resources and assumptions. One cannot claim AES-128 "is already broken" nor that AES-256 guarantees absolute security in every scenario. For long-term protection needs, track applicable cryptographic standards and policies.

### 3.3. Is AES-192 an optimal middle ground?

AES-192 is a valid algorithm with a 192-bit key and 12 rounds. It may fit when policies or compatibility require it. However, many real designs standardize on **AES-128 and AES-256** because ecosystems, deployment profiles, and libraries focus on those two options. Never assume AES-192 always offers a convenient "midpoint" in performance, practical strength, or support. Check your **Java providers, KMS/HSM, protocols, SDKs, and partners** before adopting it.

## 4. Do not compare bit counts directly across different algorithms

Algorithm names and key sizes can be misleading:

| Algorithm/mechanism | Associated size | What to understand |
| --- | --- | --- |
| AES-128/192/256 | 128/192/256 secret bits | The three key sizes supported by AES |
| ChaCha20 | 256-bit key | A stream cipher distinct from AES; commonly used in ChaCha20-Poly1305 |
| 3DES/TDEA | DES key components, often 2-key or 3-key | Legacy design with strength and data limits; avoid for new systems |
| HMAC-SHA-256 | Configurable HMAC key length and 256-bit SHA-256 output | SHA-256 **does not mandate** a 256-bit HMAC key; tag, key length, and security level are distinct quantities |
| RSA-3072 | 3072-bit RSA modulus | Not a 3072-bit symmetric key; classical strength is roughly 128 bits |
| ECC P-256 | ~256-bit curve parameter | Cannot compare bits directly to AES-256; classical strength is roughly 128 bits |

Signing keys and asymmetric key-exchange keys serve different purposes than data-encryption keys. Choosing **AES-256** for data encryption does not lift an RSA-2048 signature to 256-bit security. When systems combine multiple primitives, assess the **security strength of the entire cryptographic chain**, including public-key authentication, session key establishment, and private-key protection.

## 5. Practical workflow for selecting key size

A pragmatic process starts with **what the system must protect**, then chooses key length.

### Step 1 — Classify data and confidentiality duration

Determine whether data represents ephemeral sessions, customer records, financial records, multi-year backups, or information with long-term secrecy obligations. Assess the impact if data leaks today, years from now, or after the system is retired.

**Example:** Ephemeral session data has a different protection horizon than legal records retained for decades. Retention period alone does not dictate key size, but is vital for sizing safety margins.

### Step 2 — Define threat model and target security strength

Assess whether adversaries could reach ciphertext, metadata, backups, networks, KMS accounts, or the application itself. Select the minimum security strength the system must uphold, along with algorithm and environment assumptions.

If the chief risk is **data-at-rest theft**, a larger key size widens brute-force margin, yet keeping **DEKs/KEKs secret** remains decisive. If the risk is a **compromised workload holding Decrypt permissions**, tighten permissions and monitoring; upgrading AES-128 to AES-256 rarely alters that attack surface.

### Step 3 — Choose a safe algorithm and mode

For application data requiring both confidentiality and authentication, common choices are **AES-GCM** or another suitable AEAD. Avoid AES-ECB for application data. Raw AES-CBC or CTR alone lacks integrity protection; if maintaining legacy systems, design proper authentication, IV handling, and error mitigation.

Only after locking in the right algorithm/mode should you choose among **supported key sizes**. Never invent a "160-bit AES key" because "160 sits between 128 and 192."

### Step 4 — Cross-check policies, regulations, and protection horizon

Review organizational, contractual, industry, or regulatory standards active at deployment. When a policy mandates **AES-256**, satisfy it explicitly; if **128-bit security strength** is accepted, AES-128 may be valid. Verify precisely whether a rule specifies **key length**, **security strength**, or **approved algorithm suites**.

### Step 5 — Verify compatibility and performance

Inspect actual infrastructure:

- **Java/JCE provider:** Does it generate AES keys of the target size and support `AES/GCM/NoPadding`?
- **KMS/HSM:** Does it support the required key type, algorithm, key length, and wrap/unwrap APIs?
- **Protocols/partners:** Do peers accept the algorithm parameters and ciphertext, tag, nonce, and version format?
- **Performance:** Do read/write latency, throughput, CPU, KMS APIs, rate limits, and operational costs meet SLAs?
- **Operability:** Can key versions, backups, monitoring, and key replacement workflows be managed cleanly?

Never rely solely on raw AES microbenchmarks if production also runs network, database, authorization, KMS, and serialization work. Benchmark at the **full system workflow** level.

### Step 6 — Document the decision and change plan

Record the decision clearly in configuration and architecture docs: algorithm, mode, key size, key-generation source, purpose, key ID/version, data boundaries, usage policy, and review schedule. This enables future **rotation or migration** without guessing parameters of legacy ciphertexts.

~~~mermaid
flowchart TD
    A["Classify data and confidentiality duration"] --> B["Determine target security strength"]
    B --> C["Choose suitable algorithm/mode, preferring AEAD"]
    C --> D{"Policy mandates a specific key size?"}
    D -->|"Yes"| E["Use mandated size, confirm support"]
    D -->|"No"| F["Compare AES-128/192/256 per requirements"]
    E --> G["Check Java, KMS/HSM, protocols, performance"]
    F --> G
    G --> H{"Meets requirements and compatible?"}
    H -->|"Not yet"| I["Adjust design or supported configuration"]
    I --> G
    H -->|"Yes"| J["Record decision, key ID/version, and rotation plan"]
~~~

## 6. Key-size decision examples

| Scenario | Recommended evaluation | Rationale / conditions |
| --- | --- | --- |
| Internal API handling short-lived business data, policy accepts 128-bit | **AES-128-GCM may fit** | High classical strength; requires proper nonces, authentication, permissions, and key governance |
| Sensitive data backups needing long-term secrecy, ecosystem supports 256-bit well | **Prefer evaluating AES-256-GCM** | Larger key-search margin; check retention/restore policies |
| Regulations mandate AES-256 | **AES-256** | Meets policy requirement, while also reviewing mode and architecture |
| Legacy device supports only an insecure algorithm/mode | **Consider upgrading device or architecture** | Longer keys cannot cure severe mode flaws |
| App stores AES keys in Git or logs | **Fix key management first** | Key leakage nullifies any benefit of a larger key size |
| Data sits under envelope encryption, DEK is AES-128 and only KEK switched to stronger key | **Evaluate whether DEK needs replacement** | Changing KEK does not raise protection of ciphertexts encrypted by an AES-128 DEK |

**These examples illustrate decision-making, not compliance claims for any specific standard.** Without knowing policies, environments, and data protection durations, no single key size is universally best for every case.

## 7. Java practice: generating AES keys by key size

In Java, **KeyGenerator** creates keys of sizes supported by the algorithm/provider; **SecureRandom** supplies cryptographic randomness. For AES, restrict inputs strictly to 128, 192, or 256 bits:

~~~java
import java.security.SecureRandom;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;

public final class AesKeySizeDemo {
    private static final SecureRandom RNG = new SecureRandom();

    private AesKeySizeDemo() {}

    public static SecretKey generateAesKey(int keySizeBits)
            throws Exception {
        if (keySizeBits != 128 && keySizeBits != 192 &&
                keySizeBits != 256) {
            throw new IllegalArgumentException(
                    "AES supports 128, 192 or 256-bit keys");
        }

        KeyGenerator generator = KeyGenerator.getInstance("AES");
        generator.init(keySizeBits, RNG);
        return generator.generateKey();
    }

    public static void main(String[] args) throws Exception {
        SecretKey key128 = generateAesKey(128);
        SecretKey key256 = generateAesKey(256);

        // Demo uses exportable software keys to inspect length.
        // Never print key bytes to console or write them to logs.
        System.out.println("AES-128 length: "
                + (key128.getEncoded().length * 8) + " bits");
        System.out.println("AES-256 length: "
                + (key256.getEncoded().length * 8) + " bits");
    }
}
~~~

Expected output:

~~~text
AES-128 length: 128 bits
AES-256 length: 256 bits
~~~

Here, `getEncoded()` works only for **exportable** software keys. Keys inside an HSM/KMS may be non-exportable, returning `null` or throwing unsupported errors. In production, rely on metadata/key specs provided by KMS or the provider instead of extracting key material to check its size.

### 7.1. Using the chosen key with AES-GCM

The example below shows **key size** and **nonce/tag size** configured at two distinct layers. For brevity, it encrypts one message; production code also needs a per-key unique nonce strategy and invocation limits.

~~~java
import java.nio.charset.StandardCharsets;
import java.security.SecureRandom;
import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

public final class AesGcmSizeDemo {
    private AesGcmSizeDemo() {}

    public static void main(String[] args) throws Exception {
        SecureRandom random = new SecureRandom();

        KeyGenerator generator = KeyGenerator.getInstance("AES");
        generator.init(256, random); // 256 bits is KEY size
        SecretKey dek = generator.generateKey();

        byte[] nonce = new byte[12]; // 96 bits is NONCE size
        random.nextBytes(nonce);     // Fresh nonce, used once with DEK

        byte[] aad = "tenant=42;record=9"
                .getBytes(StandardCharsets.UTF_8);
        byte[] plaintext = "Ho so can ma hoa"
                .getBytes(StandardCharsets.UTF_8);

        Cipher enc = Cipher.getInstance("AES/GCM/NoPadding");
        enc.init(Cipher.ENCRYPT_MODE, dek,
                 new GCMParameterSpec(128, nonce)); // 128-bit TAG
        enc.updateAAD(aad);
        byte[] ciphertextWithTag = enc.doFinal(plaintext);

        Cipher dec = Cipher.getInstance("AES/GCM/NoPadding");
        dec.init(Cipher.DECRYPT_MODE, dek,
                 new GCMParameterSpec(128, nonce));
        dec.updateAAD(aad);
        byte[] restored = dec.doFinal(ciphertextWithTag);

        System.out.println(new String(restored, StandardCharsets.UTF_8));
    }
}
~~~

In Java/JCE, if ciphertext or tag is wrong or AAD mismatches, GCM decryption fails verification. **Never accept or output plaintext if authentication fails.** AAD is authenticated data, **not encrypted**; keep confidential secrets out of AAD.

**Note:** Generating nonces via `SecureRandom` above illustrates one encryption only. High-volume systems must account for nonce collision odds, algorithm usage limits, cross-process coordination, and unique nonce allocation. Security does not automatically improve by changing `generator.init(128, ...)` to `generator.init(256, ...)` if nonces still collide.

## 8. Choosing key size with KMS/HSM and envelope encryption

In **envelope encryption**, applications typically use two key roles:

1. **DEK (Data Encryption Key):** symmetric key directly encrypting data, e.g., AES-128-GCM or AES-256-GCM.
2. **KEK (Key Encryption Key):** key wrapping/unwrapping DEKs; can be managed inside **KMS/HSM**. KEK algorithm or length depends on key type and service capabilities.

~~~mermaid
flowchart TD
    C["Requirement: protect sensitive records"] --> P["Select AES-128 or AES-256 DEK per policy"]
    P --> E["Encrypt data with AEAD, valid nonce"]
    P --> W["Wrap DEK with KEK protected by KMS/HSM"]
    E --> S["Store ciphertext, nonce, tag, keyId/version"]
    W --> S
    S --> R["On read: authenticate user and record rights"]
    R --> U["KMS unwraps DEK per identity/context"]
    U --> D["Decrypt and verify AEAD"]
~~~

**Never infer KEK key size from DEK key size.** A system can hold AES-128 or AES-256 DEKs protected by varying wrapping mechanisms. Check actual API documentation and configuration rather than assuming "every key in the hierarchy is AES-256."

KMS/HSM helps **protect key material, govern permissions, and log events**. Yet if an application account holds `Decrypt`/unwrap permissions across all data, an attacker compromising that account can abuse valid permissions regardless of key length. Apply **least privilege**, separate environments/tenants, verify business access rights, and monitor anomalies.

### 8.1. What needs to be stored alongside ciphertext

A ciphertext record may need:

- Algorithm and mode identifier (e.g., `AES-256-GCM`).
- **Key ID and key version** referencing the appropriate DEK or wrapped DEK.
- Nonce/IV and authentication tag in an agreed format.
- Wrapped DEK plus KEK info or encryption context needed for unwrapping.
- Metadata sufficient to reconstruct AAD and verify record/tenant context.

**Never** store plaintext DEKs right beside ciphertext in storage. Non-secret metadata still requires appropriate integrity protection or validation to prevent tampering.

## 9. Upgrading key size and rotating keys properly

Suppose a system currently uses **AES-128-GCM DEKs** and decides to migrate to **AES-256-GCM DEKs**. This changes key material and potentially metadata; simply editing a number in a config file does not convert old ciphertexts to AES-256.

### 9.1. Distinguishing KEK rotation from changing DEK key size

| Action | What changes | Impact on data ciphertext |
| --- | --- | --- |
| **Rotate KEK** | New KEK protects/rewraps DEKs | Ciphertext can remain unchanged if DEK does not change |
| **Rotate DEK with same key size** | Generate new DEK of same length | Dependent data must be re-encrypted to drop reliance on old DEK |
| **Migrate DEK from AES-128 to AES-256** | Generate AES-256 DEK and re-encrypt | Must decrypt and re-encrypt target data; update algorithm/key ID/version |
| **Change algorithm/mode** | Change primitive or AEAD config | Requires analyzing format, nonce, tag, AAD, compatibility, and dedicated migration plan |

### 9.2. Controlled migration workflow

1. **Inventory:** Identify records/files, DEKs, KEKs, algorithms, and versions currently in use, including backups.
2. **Generate new keys:** Use CSPRNG/KMS/HSM to create properly random AES-256 DEKs; configure permissions and policies.
3. **Write new data with new keys:** From cutover onward, new data uses the new key ID/version and algorithm.
4. **Migrate legacy data:** Use the old AES-128 key to decrypt and verify tag/AAD; then encrypt with the AES-256 DEK and valid nonces, persisting new ciphertext and metadata.
5. **Test:** Verify reads of old and new records, decryption error paths, controlled rollbacks, multi-service versioning, backups, and replicas.
6. **Retire old keys:** Disable/destroy old DEKs only after confirming no data or legal obligations still require decrypting with them.
7. **Audit:** Record decision, cutover timestamp, key ID/version, and outcome without logging key material or plaintext.

For **compromised keys**, additionally handle affected data scope, compromised access rights, key copies, and data possibly already decrypted. Increasing the new key's size **does not revoke plaintext** that was already copied.

## 10. Common mistakes when choosing key size

| Mistake | Why dangerous? | Remediation |
| --- | --- | --- |
| Picking AES-256 but deriving keys from timestamps or weak passwords | Low-entropy, guessable keys | Generate system keys via CSPRNG/KMS; use a proper password KDF for passwords |
| Increasing key size while keeping ECB | Mode leaks plaintext patterns regardless of key size | Pick an appropriate AEAD with integrity checks |
| Reusing nonces under the same AES-GCM key | Can break confidentiality and authenticity | Enforce unique nonces, cap invocations, and rotate |
| Thinking AES-256 needs a 256-bit nonce | Confuses key size with nonce size | Pick nonce per GCM rules (commonly 96 bits); enforce uniqueness |
| Using a key size unsupported by AES/JCE/KMS | Runtime failures or last-minute redesigns | Use strictly 128/192/256 bits; verify provider and key specs |
| Printing Base64 keys to logs for "debugging" | Base64 is merely encoding, not encryption | Never print key material; log key IDs and safe metadata |
| Picking AES-256 yet granting all workloads Decrypt rights | Abused permissions yield valid plaintext | Restrict permissions by identity, tenant, purpose, and audit |
| Rotating KEK and claiming data upgraded from AES-128 to AES-256 | Data-encrypting DEK is still AES-128 | Replace DEK and re-encrypt when raising data key size |
| Deleting AES-128 keys right after enabling AES-256 config | Old records and backups become unreadable | Retain key ID/version, test migration, and inventory dependencies before deletion |
| Always picking the largest size without testing | Can hit provider, HSM, or protocol limits | Verify compatibility and real-architecture performance |

## 11. Checklist for reviewing key-size decisions

Before deploying to production, answer:

1. **Assets:** Which data is protected, how long must it stay confidential, and what is the breach impact?
2. **Security target:** Do policies specify an exact key size or a minimum security strength?
3. **Algorithm:** Are safe primitives/modes selected, avoiding leaky or unauthenticated modes?
4. **Sizes:** Does AES use strictly **128, 192, or 256 bits**? Any confusion with nonces, tags, block sizes, or RSA/ECC sizes?
5. **Generation:** Do keys have sufficient entropy from CSPRNG/KMS/HSM rather than raw passwords?
6. **Usage limits:** Are nonces unique per key? Do invocation counts and lifetimes respect algorithm limits?
7. **Permissions:** Where are DEKs/KEKs kept, and who can Encrypt, Decrypt, Wrap, Unwrap, Rotate, and Delete?
8. **Compatibility:** Do Java providers, KMS/HSM, protocols, and partners support the configuration? Has performance been measured?
9. **Versioning:** Do ciphertexts carry key ID/version and metadata to read historical data post-migration?
10. **Recovery/auditing:** Are restores tested, rotation/revocation/destruction planned, and safe investigation logs in place?

## 12. Key takeaways

- **AES-128, AES-192, and AES-256** are the three valid AES key lengths—**16, 24, and 32 bytes** respectively. AES always has a **128-bit block size**.
- **AES-128** delivers strong classical security for many systems; **AES-256** increases brute-force margin and often suits long-term protection or policy mandates. Verify full-stack support before adopting AES-192.
- **Key size does not equal entropy, security strength, or overall system security**. Mode, nonces, KDFs, access controls, KMS/HSM, auditing, and protecting plaintext keys all matter equally.
- **Envelope encryption** separates data-encrypting DEKs from key-wrapping KEKs. Switching KEKs does not upgrade a DEK's key size; upgrading data from AES-128 to AES-256 normally requires **generating a new DEK and re-encrypting**.
- Key-size choices must remain **verifiable, operable, and safely changeable** throughout the entire key lifecycle.

When asked "should we pick AES-128 or AES-256?", start with **the data to protect, confidentiality duration, policies, threat model, and deployment feasibility**, then choose the key size. A long key only matters when it is **generated properly, used properly, and managed properly**.
