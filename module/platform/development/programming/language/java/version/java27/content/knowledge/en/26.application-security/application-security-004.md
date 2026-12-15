# Authenticated Encryption and Nonce Management with JCA/JCE in Java 27

In the **Java Application Security** chapter, simply “encrypting a string into unreadable data” is not enough to protect information. Applications must also detect when ciphertext, metadata, or usage context has been altered. **Authenticated Encryption with Associated Data (AEAD)** solves both goals simultaneously: **plaintext confidentiality** and **integrity/authenticity for both ciphertext and associated data**.

Java 27 provides current **Java Cryptography Architecture (JCA)** and **Java Cryptography Extension (JCE)** APIs to implement AEAD: `Cipher`, `SecretKey`, `KeyGenerator`, `SecureRandom`, `GCMParameterSpec`, `AEADBadTagException`, and related mechanisms. Two viable options are **AES-GCM** and **ChaCha20-Poly1305**. This lesson focuses on AES-GCM because it has a clear API and broad JDK support.

**Most important message:** with AES-GCM, **never encrypt two messages using the same `(key, nonce)` pair**. Even a strong AES key and a long authentication tag cannot compensate for this mistake. Nonces may be stored publicly next to ciphertext, but **uniqueness within the scope of each key** is a mandatory security invariant.

> This lesson follows Java 27 and current cryptographic practice, without relying on `DES`, `RC4`, `ECB`, finalization, or outdated unauthenticated encryption guidance. Code snippets use standard JCA/JCE rather than hand-rolled cryptography. Examples that generate fresh keys in memory are for experimentation only; real storage systems need durable key management.

## 1. What Problems Does AEAD Solve?

Encryption that guarantees only **confidentiality** does not necessarily guarantee that ciphertext has not been tampered with. With AEAD, the receiver accepts plaintext only when the **authentication tag** verifies successfully under the correct key, nonce, and associated data.

```text
                       ENCRYPT
Key K ----------------------+
Nonce N --------------------+--> AEAD Encrypt ---> Ciphertext C + Tag T
Plaintext P ----------------+
AAD A ----------------------+

                       DECRYPT
Key K ----------------------+
Nonce N --------------------+--> AEAD Decrypt/Verify ---> P or FAIL
Ciphertext C + Tag T -------+
AAD A ----------------------+
```

Authentication results are meaningful only when **the secret key is managed securely** and nonce, length, and protocol constraints are obeyed.

| Component | Needs Secrecy? | Needs Integrity? | Role |
| --- | --- | --- | --- |
| `SecretKey` | **Yes** | **Yes** | Key used for encryption and authentication |
| Plaintext | Usually yes | Yes | Content to protect |
| Nonce/IV | **No** | Exact value must be used with ciphertext | Distinguishes each encryption under the same key |
| Ciphertext | No | **Yes, via tag** | Encrypted data |
| Authentication tag | No | **Yes** | Used to detect invalid messages |
| AAD | Not required to be secret | **Yes, via tag** | Binds metadata/context to ciphertext |

What AEAD **does not provide by itself**:

- Does not prevent **replay**: an attacker can resend an entire old valid packet unless the application checks message IDs, sequence numbers, or freshness.
- Does not by itself provide **digital signatures** or non-repudiation. When multiple parties share the same key, successful decryption does not prove which specific party created the message.
- Does not hide information leaked via **ciphertext length**, access timing, filenames, or unencrypted metadata.
- Does not replace **authorization**, tenant permission checks, key management, or device protection.

## 2. What Is AES-GCM? How Do Tags and Nonces Work?

**AES-GCM** combines AES in counter mode with Galois authentication. In JCE, the transformation is written explicitly:

```java
Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
```

The name `NoPadding` does not mean “no tag” or “no configuration required.” It simply specifies the transformation. The **tag** is still generated and verified as an essential part of GCM.

Commonly used parameters:

| Component | Illustrative Configuration |
| --- | --- |
| Algorithm | `AES/GCM/NoPadding` |
| AES key | 128 or 256 bits |
| Nonce/IV | **96 bits = 12 bytes**, unless the protocol requires otherwise |
| Authentication tag | **128 bits = 16 bytes** |
| AAD | Optional byte sequence; must match between encrypt and decrypt |

NIST SP 800-38D recommends a 96-bit IV for GCM for efficiency in internal computations and protocol design. In the examples below, the tag is 128 bits long to avoid weakening authentication security.

### 2.1. Ciphertext and Tag in Java

With standard JDK providers, `Cipher.doFinal(plaintext)` under `AES/GCM/NoPadding` returns:

```text
ciphertext bytes || authentication tag bytes
```

During decryption, `Cipher.doFinal(ciphertextAndTag)` **verifies the tag** before accepting the result. You **do not need to and should not** manually split the tag and compare with `equals()` or write a separate MAC check.

For example, if plaintext is 20 bytes long, with a 16-byte tag, GCM's `doFinal` output is typically 36 bytes. The nonce **is not included by default in the returned `byte[]`**, so the application must store/transmit the nonce alongside the ciphertext using a format with an explicit contract.

### 2.2. `GCMParameterSpec`: Tag in Bits, Nonce in Bytes

```java
byte[] nonce = new byte[12];
secureRandom.nextBytes(nonce);

GCMParameterSpec spec = new GCMParameterSpec(128, nonce);
```

**`128` is the tag length in bits**, not 128 bytes. `nonce` has a length of 12 bytes. Mixing up units or using arbitrary IV lengths is a common mistake.

`GCMParameterSpec` supplies parameters for an operation, not a system-wide automatic nonce allocator. **The caller is responsible for uniqueness** of the nonce across every encryption with the same key.

## 3. Generating AES Keys with `KeyGenerator`

Never construct a key from a predictable string, a password hardcoded in source, or a fixed seed:

```java
// INSECURE:
// byte[] raw = "my-secret-password".getBytes(UTF_8);
// SecretKey key = new SecretKeySpec(raw, "AES");
```

Generate random keys properly via cryptographic APIs:

```java
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import java.security.SecureRandom;

KeyGenerator generator = KeyGenerator.getInstance("AES");
generator.init(256, new SecureRandom());

SecretKey key = generator.generateKey();
```

AES-256 is a common choice when long-term protection is required; AES-128 is also strong and supported by Java SE. Choose based on threat model, organizational policy, provider/HSM compatibility, and compliance requirements.

In this example, `key` lives only in memory. If the program **restarts and generates a new key**, ciphertexts encrypted with the old key **cannot be decrypted** without a key storage/recovery mechanism. **Do not generate a new key per request or per startup to protect data that needs long-term storage.**

### 3.1. SecretKey Does Not Mean the Key Is Protected

`SecretKey` is an abstraction supplying a key to JCE. In some providers, key material can be exported via `getEncoded()`; in non-exportable HSMs/keystores, this may differ.

Practical rules:

1. Never hardcode keys in repositories, container images, or documentation.
2. Never log `SecretKey`, `getEncoded()` output, passwords, or key material.
3. Prefer a KMS, HSM, vault, or keystore with proper access controls and auditing.
4. Grant encrypt/decrypt permissions only to components that genuinely need them.
5. Maintain plans for key rotation, secure backup/restore, and revocation.
6. Distinguish a **data encryption key (DEK)** from a **key encryption key (KEK)** when using envelope encryption.

## 4. `SecureRandom` and Nonces: Public Values That Must Be Unique

In a moderate-load application with managed key usage limits, you can generate a **96-bit random nonce** using `SecureRandom`:

```java
import java.security.SecureRandom;

SecureRandom random = new SecureRandom();
byte[] nonce = new byte[12];
random.nextBytes(nonce);
```

`SecureRandom` is an appropriate source of random bytes for cryptographic use. **Do not** use `java.util.Random`, `ThreadLocalRandom`, `Math.random()`, or a simple timestamp to generate nonces or keys for a custom AEAD protocol.

A nonce **is not a secret**: it can be placed at the front of the ciphertext so the recipient can decrypt. However, for the **same key**, encryptions must use distinct nonces under a policy guaranteeing uniqueness.

### 4.1. Is a 96-Bit Random Value Guaranteed Never to Collide?

**No.** There are `2^96` possible 96-bit nonce values; if generated independently and uniformly, the probability of at least one duplicate pair after `q` draws when `q` is sufficiently small is approximately:

\[
P(\text{collision}) \approx \frac{q(q-1)}{2^{97}}.
\]

This is a *birthday bound* estimate, not an absolute guarantee. As load and node counts grow, you must count **total encryptions under the same key**, not just those from a single JVM.

Per current NIST SP 800-38D guidance, with random nonce construction, **total GCM encryption invocations under a single key must not exceed `2^32`**, alongside other constraints on length and IV repetition risk. That is an **upper limit**, not a target to wait for before rotating keys. Systems typically set much lower practical thresholds based on threat model, organization, load, and risk.

### 4.2. Nonces Must Be Unique for Each **Encryption**

Bad example:

```java
byte[] nonce = new byte[12]; // All zeros
GCMParameterSpec spec = new GCMParameterSpec(128, nonce);

// Reusing spec + same key to ENCRYPT multiple messages is WRONG.
```

Using a nonce again to **decrypt an old ciphertext** is completely normal: the receiver must supply the exact nonce used when that message was encrypted. The strict constraint is **never producing multiple new ciphertexts using the same `(key, nonce)`**.

### 4.3. How Dangerous Is Nonce Reuse?

With AES-GCM, reusing a `(key, nonce)` can expose relationships between plaintexts via keystream reuse and shatter authentication security, potentially enabling message forgery. This is a **critical design-level flaw**, not a minor entropy reduction.

**You cannot fix it by increasing AES key size**, changing tag length, or adding arbitrary AAD while continuing to repeat nonces. You must fix the **nonce allocation strategy** and address any key that may have been misused.

## 5. Encrypting with AES-GCM in JCA/JCE

Standard steps:

1. Obtain a valid `SecretKey`.
2. Allocate a fresh, unique nonce within the key's scope.
3. Instantiate `Cipher` with the exact transformation.
4. `init(ENCRYPT_MODE, key, new GCMParameterSpec(128, nonce))`.
5. Call `updateAAD(...)` if associated data is present.
6. Call `doFinal(plaintext)` to obtain ciphertext plus tag.
7. Store **nonce + ciphertext/tag + format/key metadata** in an explicit format.

```java
import java.nio.charset.StandardCharsets;
import java.security.SecureRandom;
import javax.crypto.Cipher;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

byte[] nonce = new byte[12];
new SecureRandom().nextBytes(nonce);

Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
cipher.init(
    Cipher.ENCRYPT_MODE,
    key,
    new GCMParameterSpec(128, nonce)
);

byte[] aad = "invoice:42".getBytes(StandardCharsets.UTF_8);
cipher.updateAAD(aad);

byte[] plaintext =
    "Total = 1200".getBytes(StandardCharsets.UTF_8);
byte[] sealed = cipher.doFinal(plaintext);
```

`sealed` contains the ciphertext and tag, **not `nonce`**, in this call. This short snippet focuses on a single encryption; the complete lesson in section 15 packages the nonce with a header so the recipient can decrypt.

### 5.1. Never Reuse the Same `Cipher` for a Subsequent Encryption While Keeping the Old IV

Per the Javadoc, an AEAD `Cipher` may not automatically reset into a state allowing another encryption after `doFinal` completes, to guard against breaking uniqueness requirements. Even if a provider allows resetting in some manner, a **new nonce** must still be used.

For server applications, create or reinitialize `Cipher` per operation with fresh parameters. Never share a mutable `Cipher` instance across threads without proper thread-safety design.

## 6. Decrypting and Checking Tags via `AEADBadTagException`

Decryption requires the **same key**, the **nonce used for encryption**, the **same AAD** (if any), and the intact ciphertext/tag.

```java
import javax.crypto.AEADBadTagException;
import javax.crypto.Cipher;
import javax.crypto.spec.GCMParameterSpec;

Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
cipher.init(
    Cipher.DECRYPT_MODE,
    key,
    new GCMParameterSpec(128, nonce)
);
cipher.updateAAD(aad);

try {
    byte[] recovered = cipher.doFinal(sealed);
    // Process plaintext only after authentication succeeds.
} catch (AEADBadTagException ex) {
    // Reject data; never return partial plaintext.
    throw new SecurityException("Unable to authenticate encrypted data", ex);
}
```

In cases of configuration, format, or provider errors, other exceptions under `GeneralSecurityException` may occur. Therefore:

- Classify **malformed envelopes** (invalid data format) before calling JCE.
- Classify **authentication failures** when tag verification fails.
- Never pass unauthenticated data to the business layer.
- Never log sensitive ciphertext/plaintext/keys/AAD merely for diagnostics.
- Never expose overly detailed error messages to untrusted callers.

### 6.1. Tag Failure **Does Not Tell You Exactly Why**

Possible causes include:

- Ciphertext or tag was altered.
- Wrong nonce.
- Wrong, missing, or reordered AAD bytes.
- Wrong key or wrong key ID selected.
- Payload truncated or corrupted in transit.
- Format/encoding mismatch between parties.

Do not assert “tampered by a hacker” solely from an `AEADBadTagException`. Report a generic authentication failure and investigate the cause via appropriate logs/telemetry.

### 6.2. Streaming Decryption Must Control Unauthenticated Plaintext

If you use `Cipher.update(...)`, a provider may return partial plaintext **before reaching the final tag verification step**. For untrusted data, never emit or commit those bytes to downstream systems as if they were authenticated.

Choose APIs/buffering strategies that **release plaintext only after `doFinal` verifies successfully**; for large files, design temporary/quarantine storage and promote to the final file only after the tag is valid. Do not assume every crypto stream wrapper automatically guarantees “no plaintext escapes before authentication.”

## 7. AAD: Binding Ciphertext to Context

**Additional Authenticated Data (AAD)** is data included in authentication that **is not encrypted**. It fits metadata needing integrity protection, such as:

- `tenantId` or permitted principal scope.
- `recordId`, `documentId`, or record type.
- Format version, algorithm name, and key identifier.
- Intended purpose (*domain separation*), e.g., `"user-profile"` versus `"payment-token"`.

If the same ciphertext is taken and attached to a different record and decrypted with the new record's AAD, the tag must fail verification.

```java
// When encrypting:
cipher.updateAAD(recordContextBytes);

// When decrypting:
cipher.updateAAD(theSameRecordContextBytes);
```

**AAD must have the exact same byte sequence** on both sides. Ambiguous string concatenation can break domain binding:

```java
// AMBIGUOUS if length-delimiting is missing:
// tenant + ":" + recordId
```

If inputs contain `:` or fields have differing encoding/normalization, multiple pairs of values can produce the same string. Use **versioned serialization with explicit field boundaries**: length-prefixing, canonical formatting, or a tested standard encoding.

### 7.1. AAD Is Not Secret

If AAD contains `tenantId` or `documentId`, those values are not hidden simply by passing them to `updateAAD`. If that metadata also requires confidentiality, place it inside **plaintext** before encrypting; if external binding is still needed, combine with appropriate AAD.

### 7.2. API Call Order Matters

With AES-GCM, **supply all AAD before calling `update` or `doFinal` to process plaintext/ciphertext**:

```java
cipher.init(Cipher.ENCRYPT_MODE, key, params);
cipher.updateAAD(header);
cipher.updateAAD(context);
byte[] sealed = cipher.doFinal(plaintext);
```

Calling `updateAAD` after starting data processing can throw `IllegalStateException` per contract. Encryption and decryption must supply the exact same sequence of AAD in the same order.

## 8. Designing a Ciphertext Storage Format (Envelope)

Ciphertext **does not carry all decryption parameters on its own**. A long-lived storage system should define a versioned format:

```text
+-----------+----------+----------+----------+---------------------+
| magic     | version  | keyId    | nonce    | ciphertext || tag   |
+-----------+----------+----------+----------+---------------------+
```

Components:

| Field | Purpose |
| --- | --- |
| Magic/version | Detect unsupported formats and route parsers |
| Algorithm ID | Identify AEAD suite if the system supports multiple algorithms |
| Key ID | Select the right decryption key from keyring/KMS |
| Nonce | Restore the parameters used during encryption |
| Ciphertext + tag | Authenticated content |
| External AAD | Bind to external tenant/record/context |

Magic/version/key ID/nonce **are not secrets**. If they represent semantically important metadata, include them in AAD so that after parsing they are **authenticated**, preventing format confusion or cross-protocol attacks.

### 8.1. Do Not Let Senders Drive Unbounded Key Lookups

A key ID from an envelope is unauthenticated before decryption; it is only a **hint for selecting a key**. Therefore:

1. Validate key ID length and structure before looking it up.
2. Only allow key IDs belonging to configured keyrings/domains.
3. Rate-limit requests to prevent key-lookup amplification.
4. Authenticate the envelope/AAD with the selected key before accepting data.
5. Never pass paths/URLs from a key ID into arbitrary network requests.

If a key has been retired from decryption privileges by policy, seeing its ID in ciphertext does not re-grant access.

## 9. Managing Nonces with Counters and Node Identifiers

When encryption volume is high or deterministic collision avoidance is required, you can use a **96-bit deterministic nonce** with explicit partitioning. Illustrative architecture:

```text
96-bit Nonce = 32-bit fixed field || 64-bit invocation field
               node/namespace        counter
```

Per NIST SP 800-38D, deterministic construction has a fixed field distinguishing device/context and an invocation field that must not repeat within that context. This is **protocol design**, not merely concatenating `nodeId` with a `long` and assuming automatic safety.

Implementation requirements:

- Fixed fields must be **unique across instances sharing the same key**, with no duplicate assignments during autoscaling or backup restoration.
- Counters must be **monotonic and never reused**, even after crashes, rollbacks, or failovers.
- If a counter value may have been issued/potentially used, it must not be reissued after recovery.
- A single key must never be shared by two nonce-allocation schemes without provably disjoint partitioning.
- Prevent **overflow** and rotate keys/namespaces before exhaustion.
- Distributed systems need a counter-range allocator with durable transactions/leases or an equivalent provable uniqueness mechanism.

### 9.1. Why an In-JVM `AtomicLong` Alone Is Insufficient

```java
// ILLUSTRATION MISSING SAFETY GUARANTEES, DO NOT USE IN PRODUCTION:
static final java.util.concurrent.atomic.AtomicLong COUNTER =
    new java.util.concurrent.atomic.AtomicLong();
```

Although `AtomicLong` prevents race conditions **within one process**, after a restart it resets to 0. Two instances sharing the same key can also simultaneously issue nonces 0, 1, 2...

If choosing a counter approach, you must **manage allocation state across processes and restarts**. Use vetted libraries/protocols or a KMS/encryption service with explicit nonce policies instead of writing a custom nonce generator based on `System.currentTimeMillis()`.

### 9.2. Random Nonce vs. Deterministic Nonce: Choose One Consistent Policy

NIST SP 800-38D sets requirements for **IV construction schemes** per key, IV lengths, and invocation limits. Never improvise by mixing “some random nodes and some counter nodes” under the same key without proving global disjointness.

| Strategy | Advantages | Risks to Control |
| --- | --- | --- |
| 96-bit random from CSPRNG | Simple, no per-message counter state | Probabilistic collision; per-key invocation budget; multi-node sharing |
| Deterministic fixed-field + counter | Provable uniqueness if state is correct | Node ID assignment, crash persistence, restore, overflow |
| Centralized nonce service | Can manage global sequence | Availability, throughput, atomicity, key scope |
| Fresh data key per message/batch | Reduces nonces used per DEK | More complex key lifecycle / DEK wrapping and metadata |

No single option is optimal for every system. Scale, infrastructure, durable storage, recovery capabilities, and key rotation models determine the implementation.

## 10. Multi-Instance, Backups, Restores, and Security Consequences

Many nonce bugs emerge during **system operations**, not inside a single `Cipher` call.

### 10.1. Service Restarts

With counter-based nonces, if state lives only in heap memory, a restart can cause old nonces to be reused with the same key. The solution must live in durable state management or controlled key rotation.

### 10.2. Database Restores

Restoring a database backup can roll a counter back to values **lower than previously used ones**, while ciphertexts sent externally or backed up elsewhere still exist. Design against rollback: durably allocate higher ranges, manage epochs/keys separately, or define explicit recovery policies.

### 10.3. Horizontal Scaling

If 10 service instances share one data encryption key, “96-bit random per instance” must be counted against a **single shared nonce budget**, not 10 separate budgets. With deterministic nonces, fixed fields must be unique per instance/context sharing a key.

### 10.4. A New Key Is a New Namespace Boundary

Nonces may repeat values across **two independent keys** without causing a “same key, same nonce” incident. However, the application must ensure keys are generated independently and key ID mappings are accurate; never treat renaming a `keyId` while keeping the old raw key as cryptographic rotation.

## 11. Per-Operation Data Limits and Key Lifecycle

AES-GCM is not an encryption scheme that accepts infinite plaintext or lets a key run forever without accounting.

Limits to track:

- **Plaintext and AAD length** per invocation.
- **Total data encrypted under one key**.
- **Number of encryptions/nonces** per key.
- **Authentication tag length** and anti-forgery requirements.
- **Nonce strategy** and collision probability.
- **Key lifetime and access permissions**.

NIST SP 800-38D specifies concrete limits per mode/construction; do not infer usage limits solely from AES key or tag sizes. Production systems must **enforce** budgets via metrics/configuration and rotate keys before safety thresholds.

For very large data, use an analyzed **chunked AEAD** protocol with distinct nonces/sequences per chunk, binding positions and preventing truncation or reordering. **Never simply** split plaintext into chunks and encrypt all chunks with the same nonce and same key.

## 12. Do Not Use Unauthenticated Encryption Modes by Default

For new applications, prefer AEAD instead of writing:

```java
// DO NOT USE FOR NEW DESIGNS:
// Cipher.getInstance("AES/ECB/PKCS5Padding");
```

ECB reveals data patterns and provides no authentication. Standalone CBC/CTR also fails to authenticate content; without proper encrypt-then-MAC, attackers can alter ciphertext without the application safely detecting it.

Other mistakes:

- “AES-encrypt then hash plaintext” is not a valid AEAD protocol.
- Using `String.hashCode()` or CRC32 as an authentication tag.
- Comparing custom tags via `String.equals`.
- Sharing a single mutable `Cipher` across all requests.
- Ignoring tag verification failure to “recover partial data.”

Never invent a new cipher mode when standard AEAD is available from JCE.

## 13. ChaCha20-Poly1305: An Alternative AEAD to AES-GCM

Java SE 27 also supports the transformation:

```java
Cipher.getInstance("ChaCha20-Poly1305");
```

ChaCha20-Poly1305 is an AEAD using a 256-bit key, 96-bit nonce, and 128-bit tag per standard profile. It can be useful in environments lacking strong AES hardware acceleration or when a protocol mandates it.

Basic API pattern:

```java
import java.security.SecureRandom;
import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.IvParameterSpec;

SecretKey key = KeyGenerator.getInstance("ChaCha20").generateKey();

byte[] nonce = new byte[12];
new SecureRandom().nextBytes(nonce);

Cipher cipher = Cipher.getInstance("ChaCha20-Poly1305");
cipher.init(Cipher.ENCRYPT_MODE, key, new IvParameterSpec(nonce));

cipher.updateAAD("context".getBytes(java.nio.charset.StandardCharsets.UTF_8));
byte[] sealed = cipher.doFinal(
    "hello".getBytes(java.nio.charset.StandardCharsets.UTF_8)
);
```

**Important notes:**

- `IvParameterSpec` supplies the nonce for the `ChaCha20-Poly1305` transformation in this example; **do not** mistakenly use `ChaCha20ParameterSpec` (nonce + counter), which is for the plain `ChaCha20` transformation.
- You still must enforce **unique nonces per key**. Switching from AES-GCM to ChaCha20-Poly1305 does not fix nonce reuse bugs.
- Ciphertext/tag and algorithm need proper metadata; you cannot “guess” how to decrypt a byte array without knowing suite, nonce, and key.
- Algorithm choice also depends on compliance, FIPS providers, receiving systems, and measured performance.

## 14. Authentication Failure, Replay, and Key Separation

### 14.1. Ciphertext Authentication Is Not User Authentication

If both service A and service B hold the same symmetric key, a valid ciphertext only proves some party able to use the key created it. It does not prove a specific actor signed or authorized a transaction.

When non-repudiation or sender-identity attestation is needed, use digital signatures or appropriate identity-authentication protocols.

### 14.2. AEAD Does Not Prevent Replay Automatically

An old valid ciphertext/tag can be replayed intact; the tag will still verify. When the application needs replay protection:

1. Include a message ID/sequence/time-window in AAD or authenticated payload.
2. Maintain processed state or a monotonic sequence in the appropriate scope.
3. Enforce the anti-replay policy before applying side effects.
4. Handle clock skew, legitimate retries, and business idempotency.

Do not treat “unique nonce on encrypt” as a substitute for a replay cache: nonce uniqueness ensures cryptographic safety when **creating** messages, whereas replay prevention is a policy when **receiving** messages.

### 14.3. Domain Separation and Key Separation

Do not reuse one key across indistinct purposes without security design: ciphertexts for user profiles, payment tokens, and session tokens have different contexts and lifetime policies.

Separate keys by tenant, purpose, or version via separate KMS/DEKs, or use a standard KDF with domain labels if architecture requires. **Never slice substrings from passwords or unstructured hashes** to derive multiple keys.

## 15. Complete Example: AES-GCM Envelope with AAD and Tamper Detection

The following program uses a **small format for learning and testing**, not a production file format. It stores:

```text
4 bytes magic = "AGCM"
1 byte version = 1
12 bytes random nonce
N bytes ciphertext || 16 bytes tag
```

**Magic, version, and nonce are all included in AAD**, alongside an application-supplied `context`. The context data in the example is a fixed stable string; in real systems use versioned canonical encoding rather than ambiguous input concatenation.

Save the code below as `AesGcmEnvelopeDemo.java` to run standalone:

```java
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.SecureRandom;
import java.util.Arrays;
import java.util.Objects;
import javax.crypto.AEADBadTagException;
import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

public final class AesGcmEnvelopeDemo {
    private static final byte[] MAGIC = { 'A', 'G', 'C', 'M' };
    private static final byte VERSION = 1;
    private static final int NONCE_BYTES = 12;
    private static final int TAG_BITS = 128;
    private static final int TAG_BYTES = TAG_BITS / 8;
    private static final int HEADER_BYTES = MAGIC.length + 1 + NONCE_BYTES;
    private static final SecureRandom RNG = new SecureRandom();

    private AesGcmEnvelopeDemo() { }

    static SecretKey newDemoKey() throws GeneralSecurityException {
        KeyGenerator generator = KeyGenerator.getInstance("AES");
        generator.init(256, RNG);
        return generator.generateKey();
    }

    static byte[] encrypt(SecretKey key, byte[] plaintext, byte[] context)
            throws GeneralSecurityException {
        Objects.requireNonNull(key, "key");
        Objects.requireNonNull(plaintext, "plaintext");
        Objects.requireNonNull(context, "context");

        // A FRESH nonce for every encryption with the same key.
        // Only use a random-nonce policy within a managed GCM budget.
        byte[] nonce = new byte[NONCE_BYTES];
        RNG.nextBytes(nonce);

        byte[] header = ByteBuffer.allocate(HEADER_BYTES)
            .put(MAGIC)
            .put(VERSION)
            .put(nonce)
            .array();

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(
            Cipher.ENCRYPT_MODE, key,
            new GCMParameterSpec(TAG_BITS, nonce)
        );
        cipher.updateAAD(header);
        cipher.updateAAD(context);

        byte[] ciphertextWithTag = cipher.doFinal(plaintext);

        return ByteBuffer.allocate(header.length + ciphertextWithTag.length)
            .put(header)
            .put(ciphertextWithTag)
            .array();
    }

    static byte[] decrypt(SecretKey key, byte[] envelope, byte[] context)
            throws GeneralSecurityException {
        Objects.requireNonNull(key, "key");
        Objects.requireNonNull(envelope, "envelope");
        Objects.requireNonNull(context, "context");

        if (envelope.length < HEADER_BYTES + TAG_BYTES) {
            throw new IllegalArgumentException("Envelope too short");
        }

        byte[] header = Arrays.copyOfRange(envelope, 0, HEADER_BYTES);
        byte[] magic = Arrays.copyOfRange(header, 0, MAGIC.length);

        if (!Arrays.equals(magic, MAGIC) || header[MAGIC.length] != VERSION) {
            throw new IllegalArgumentException("Unsupported envelope format");
        }

        byte[] nonce = Arrays.copyOfRange(
            header, MAGIC.length + 1, HEADER_BYTES
        );
        byte[] ciphertextWithTag = Arrays.copyOfRange(
            envelope, HEADER_BYTES, envelope.length
        );

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(
            Cipher.DECRYPT_MODE, key,
            new GCMParameterSpec(TAG_BITS, nonce)
        );
        cipher.updateAAD(header);
        cipher.updateAAD(context);

        // doFinal returns plaintext only after the tag is verified.
        return cipher.doFinal(ciphertextWithTag);
    }

    public static void main(String[] args) throws Exception {
        SecretKey key = newDemoKey();
        byte[] context =
            "purpose=invoice;record=42".getBytes(StandardCharsets.UTF_8);
        byte[] plaintext =
            "Amount: 1200".getBytes(StandardCharsets.UTF_8);

        byte[] envelope = encrypt(key, plaintext, context);
        byte[] recovered = decrypt(key, envelope, context);

        System.out.println(new String(recovered, StandardCharsets.UTF_8));
        // Amount: 1200

        // Flip one byte in the ciphertext/tag section.
        byte[] tampered = envelope.clone();
        tampered[tampered.length - 1] ^= 1;

        try {
            decrypt(key, tampered, context);
            throw new AssertionError("Tampered ciphertext accepted");
        } catch (AEADBadTagException expected) {
            System.out.println("Tampering detected");
        }

        // Same ciphertext with a different context is also rejected.
        try {
            decrypt(
                key, envelope,
                "purpose=invoice;record=43".getBytes(StandardCharsets.UTF_8)
            );
            throw new AssertionError("Wrong AAD accepted");
        } catch (AEADBadTagException expected) {
            System.out.println("Context mismatch detected");
        }
    }
}
```

Sample output:

```text
Amount: 1200
Tampering detected
Context mismatch detected
```

### 15.1. What Is Guaranteed in the Example?

- `newDemoKey()` generates a fresh AES-256 key for the demo program.
- Each encryption invokes the CSPRNG for a fresh 96-bit nonce under the **random nonce policy**.
- The format stores the nonce and metadata alongside ciphertext.
- Header and `context` participate in authentication via `updateAAD`.
- `decrypt` checks format and minimum length before initializing `Cipher`.
- If ciphertext/tag or AAD is modified, `doFinal` rejects it.
- Never calls `Cipher.update` to release unauthenticated plaintext.
- Each operation gets its own `Cipher`, avoiding shared mutable state across threads.

### 15.2. What Is **Not Yet Guaranteed** for Production?

1. **No durable key management:** the key disappears when the process exits.
2. **No key ID or key rotation:** the format only contains a version and does not select keys from a keyring.
3. **No cluster-wide nonce budget enforcement:** invocation limits, metrics, rotation, or a stateful deterministic nonce strategy are needed.
4. **No envelope size limit for untrusted input:** risk of memory exhaustion if receiving very large `byte[]`.
5. **No anti-replay:** old valid packets will still decrypt.
6. **Context is illustrative only:** real input-derived strings need canonical, field-delimited, versioned encoding.
7. **No key audit/access control** or incident-response procedures.
8. **No interoperability tests** across other implementations/providers/languages.

Do not copy the example and treat it as “a complete production encryption library.” It is designed to show the exact cryptographic steps and the remaining operational responsibilities.

## 16. Mandatory Tests for AEAD and Nonces

A minimal test suite needs both **happy path** and **negative cases**:

| Test | Expectation |
| --- | --- |
| Encrypt then decrypt with same key/nonce/AAD | Recovers exact plaintext |
| Empty plaintext | Valid encryption and decryption; tag still present |
| Non-UTF-8 binary payload | Byte data preserved exactly |
| Flip one ciphertext bit | Authentication failure |
| Flip one tag bit | Authentication failure |
| Wrong key used | Authentication failure |
| Wrong AAD used | Authentication failure |
| Stored nonce altered | Authentication failure |
| Wrong header format/version | Rejected prior to decryption or controlled failure |
| Truncated envelope | Rejected; no partial plaintext emitted |
| Multiple encryptions with same key | Nonces allocated under unique policy; race and limit checks |
| Concurrent encryption across threads | No shared non-thread-safe `Cipher`; no duplicate nonces |
| Restart/crash/restore | Previously issued deterministic nonces never reused |
| Multi-node/failover | No duplicate fixed fields/counters across nodes sharing a key |
| Key rotation | Old data still decrypts per key retention policy |
| Replay of valid packet | Blocked at protocol layer if business rules require |

### 16.1. Do Not Prove Nonce “Safety” with a Few Thousand Random Tests

A test generating 1,000 or 1,000,000 nonces without collisions **does not prove** the system will never collide. With random nonces, evaluate based on probability, invocation counts, random distribution, instance counts, and **key usage budget**.

With counters, **test crash/restart/rollback/multi-node scenarios** to verify uniqueness even when the system runs unfavorably. The allocator must detect/avoid reissuing old values rather than relying on an in-memory atomic counter alone.

### 16.2. Compatibility and Provider Tests

If ciphertexts must be decrypted years later or across languages, maintain fixed **test vectors** for each format version and algorithm. Test vectors may use fixed keys/nonces **only in tests carrying no sensitive data**—never carry those fixed nonces into production encryption.

Do not rely on `Cipher.getInstance("AES")` because default mode/padding depends on the provider. Use the **full transformation** and enforce key size/tag/nonce/encoding per contract.

## 17. Common Security Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Reusing a nonce with the same AES-GCM key | Breaks confidentiality/authenticity, enables forgery | Enforce unique nonce policy, rotate upon violation |
| Generating nonces with `Random`, timestamps, or per-restart counters | Collisions or predictability/clashes | CSPRNG within budget or durable counters |
| Forgetting to store nonce alongside ciphertext | Insufficient parameters to decrypt | Envelope format includes nonce |
| Using one nonce across multiple chunks | Repeats `(key,nonce)` in chunked encryption | Standard chunked AEAD protocol, per-chunk nonces and ordering |
| Mistaking `GCMParameterSpec(16, iv)` for a 16-byte tag | Tag parameter is in **bits**, wrong length | Use 128 for a 128-bit tag |
| Forgetting `updateAAD` during decryption | Tag verification fails | Exact same context and bytes on both sides |
| Supplying AAD after processing plaintext | Violates GCM AEAD contract | Supply AAD before `update/doFinal` |
| Trusting data from `Cipher.update` as authenticated plaintext | Can release forged data | Use only after `doFinal` verifies |
| Ignoring `AEADBadTagException` and parsing plaintext | Trusts unauthenticated data | Reject entire message |
| Hardcoding keys in code or public config | Compromises all ciphertexts | KMS/HSM/vault/keystore and rotation |
| Calling `KeyGenerator` per request when data must be re-read | Loses previous key | Manage DEKs with key IDs/lifecycles |
| Encrypting without binding record/tenant | Valid ciphertexts can be swapped across contexts | Canonical AAD binding purpose/tenant/record |
| Using `ECB`, unauthenticated CBC, or unkeyed hash as tag | Lacks valid AEAD authentication | Use AES-GCM/ChaCha20-Poly1305 |
| Assuming AEAD prevents replay or proves a specific sender | Replay/authorization bypass | Message ID/sequence + authn/authz |
| Logging keys, tokens, or plaintext on decryption errors | Sensitive data leakage | Generic errors, controlled telemetry |
| Treating each instance as having its own nonce budget for the same key | Exceeds key-wide limit | Meter per key system-wide |
| Keeping old keys indefinitely or deleting them too early | Increased exposure or inability to decrypt | Explicit cryptoperiod, retention, and re-encryption |

## 18. Response Procedure If Nonce Reuse Is Suspected

If there is evidence that the same `(key,nonce)` was used for multiple AES-GCM encryptions, **do not merely fix the generator and keep using the old key as normal**.

Process-level steps:

1. **Halt new encryptions under the affected key** or isolate the faulty flow.
2. Scope the incident: key ID, timeframe, nodes, messages, duplicate nonce pairs, and where ciphertexts went.
3. **Rotate to a fresh independent key**, with the fixed and tested nonce policy.
4. Assess impact on confidentiality and forgery risk; handle dependent data/actions per security playbook.
5. Re-encrypt still-trusted data where appropriate while maintaining access controls on old backups.
6. Add metrics, alerts ahead of nonce/key usage thresholds, and crash/failover tests.
7. Consult cryptography/security teams when assessing severity; never assume a single reuse is harmless.

Reason: with GCM, certain nonce mistakes can irreversibly break security guarantees, unrecoverable by merely changing IVs on future ciphertexts.

## 19. Java 27 Deployment Checklist

Before using AEAD to protect real data, confirm:

1. Has the **threat model** been defined: who are we protecting data from, where is it stored, and who is allowed to decrypt?
2. Has a standard supported AEAD (`AES/GCM/NoPadding` or `ChaCha20-Poly1305`) been selected?
3. Are keys generated by a CSPRNG/KMS at appropriate length?
4. Are keys properly managed, access-controlled, audited, backed up/restored, and rotated?
5. Is there a **unique nonce policy across all encryptions with a key**?
6. If using random nonces: have collision risk, invocation caps, and cluster-wide key budgets been calculated?
7. If using deterministic nonces: are fixed-field ownership, durable counters, anti-rollback, and overflow protections in place?
8. Does the envelope design properly include version, key ID, nonce, and ciphertext/tag?
9. Are important metadata and context (tenant, record, purpose) bound into canonicalized AAD?
10. Have you verified AAD is supplied before data in both encrypt and decrypt?
11. Does the application accept plaintext only after `doFinal` successfully verifies the tag?
12. Are oversized, malformed, or unsupported inputs rejected before large memory allocations?
13. Are there tests for tampering, wrong key, wrong AAD, truncated ciphertext, concurrency, and restart/failover?
14. Is there a separate replay-detection strategy if the domain forbids accepting old messages?
15. Is monitoring in place to alert before reaching key usage/nonce limits?
16. Is there an incident response procedure if nonces repeat or keys leak?
17. Are there compatibility tests across required providers/JDKs and format versions?
18. Have hardcoded secrets, unauthenticated cipher modes, and homemade cryptography been avoided?

**Conclusion:** in Java 27, `Cipher` and JCE enable authenticated encryption with a relatively concise API, yet **practical security lies in the end-to-end contract**: key management, unique nonce allocation, context-bound AAD, tag verification before data use, versioned storage formats, and system-wide rotation/monitoring. A syntactically correct `Cipher.doFinal()` snippet is not enough to constitute a secure encryption protocol.

## References

- [Java SE 27 — JCA Reference Guide](https://docs.oracle.com/en/java/javase/27/security/java-cryptography-architecture-jca-reference-guide.html): JCE mechanisms, AES-GCM, `updateAAD`, IV management, and encryption/decryption flows.
- [Java SE 27 API — `Cipher`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/javax/crypto/Cipher.html): transformations, AEAD, tag handling, and nonce reuse restrictions.
- [Java SE 27 API — `GCMParameterSpec`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/javax/crypto/spec/GCMParameterSpec.html): IV and tag length in bits.
- [Java SE 27 API — `AEADBadTagException`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/javax/crypto/AEADBadTagException.html): tag verification failure exception.
- [Java SE 27 API — `KeyGenerator`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/javax/crypto/KeyGenerator.html): generating symmetric keys.
- [Java SE 27 API — `SecureRandom`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/security/SecureRandom.html): cryptographically suitable random bytes.
- [Java SE 27 API — `SecretKey`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/javax/crypto/SecretKey.html): symmetric key abstraction.
- [Java SE 27 API — `IvParameterSpec`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/javax/crypto/spec/IvParameterSpec.html): IV parameters for applicable transformations.
- [NIST SP 800-38D — Recommendation for Galois/Counter Mode](https://nvlpubs.nist.gov/nistpubs/Legacy/SP/nistspecialpublication800-38d.pdf): IV uniqueness requirements, invocation limits, and GCM nonce construction.
- [OWASP Cryptographic Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cryptographic_Storage_Cheat_Sheet.html): algorithms, AEAD, key management, and stored data protection.
- [OWASP Key Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Key_Management_Cheat_Sheet.html): key management, storage, rotation, and lifecycle.
