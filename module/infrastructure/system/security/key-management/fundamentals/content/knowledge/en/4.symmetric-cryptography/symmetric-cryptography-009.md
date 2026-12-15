# Nonces in Symmetric Cryptography: Meaning, Uniqueness, and Safe Management

> **Chapter:** Symmetric Cryptography  
> **Module:** SECURITY_KEY_MANAGEMENT_FUNDAMENTALS

A **nonce** is a value used for a single invocation or context of a cryptographic operation (*number used once*). In many modern symmetric encryption algorithms, the nonce is supplied alongside the **secret key** into the operation to distinguish encryptions, even when the plaintext is identical. Nonces usually **do not need to be kept secret**, but must satisfy the algorithm's rules—above all, **never repeating under the same key** when the mode requires uniqueness.

For example, with **AES-GCM**, one AES key can encrypt many records as long as each encryption uses a valid, unique nonce within that key's scope. Reusing the same **(key, nonce)** pair severely breaks GCM's confidentiality and authenticity guarantees. A 256-bit AES key cannot rescue this design flaw.

A nonce is a small detail yet directly tied to the **key lifecycle**: generation, provisioning, storage, usage, rotation, revocation, and destruction. Even a system with KMS/HSM protecting its keys can suffer incidents if the application mismanages nonces.

After this lesson, learners will be able to:

- Distinguish a nonce from **keys, IVs, salts, counters, authentication tags**, and anti-replay tokens.
- Understand **uniqueness** and **unpredictability** requirements of nonces/IVs depending on the algorithm.
- Explain the consequences of nonce reuse in **AES-GCM, AES-CTR, and ChaCha20-Poly1305**.
- Choose an appropriate nonce generation approach: random, counter-based, or protocol-derived.
- Avoid nonce collisions in multi-node systems with retries, restarts, and key rotations.
- Design storage formats for ciphertext, nonce, tag, AAD, and key ID; use Java 17 JCA to illustrate.

## 1. What role does a nonce play in encryption?

An authenticated encryption with associated data (**AEAD**) operation can be expressed as:

\[
(C,T)=\operatorname{Encrypt}(K,N,P,A)
\]

| Symbol | Meaning | Must keep secret? |
|---|---|---|
| \(K\) | **Key** — symmetric key | Yes |
| \(N\) | **Nonce** — value distinguishing each invocation | Usually no |
| \(P\) | **Plaintext** — pre-encryption data | Usually yes |
| \(A\) | **AAD** — auxiliary data authenticated without encryption | Not necessarily |
| \(C\) | **Ciphertext** — encrypted output | Not necessarily |
| \(T\) | **Authentication tag** — value verifying authenticity/integrity | Can be stored with ciphertext |

To decrypt, the application must provide the **exact key, nonce, ciphertext, tag, and AAD** used. If authentication tag verification fails, **never accept the plaintext**.

A nonce is not a second key. Applications routinely **store the nonce alongside ciphertext and tag** without hiding it. The secrets requiring protection are the key and plaintext; other metadata depends on context.

### 1.1. Illustrating two encryptions of one plaintext

```text
Key K:        secret AES key
Plaintext P:  {"status":"PAID"}

Call 1: Encrypt(K, nonce N1, P, AAD) -> ciphertext C1 + tag T1
Call 2: Encrypt(K, nonce N2, P, AAD) -> ciphertext C2 + tag T2

For AES-GCM: N1 must differ from N2 if using the same key K.
Store: [keyId, N1, C1, T1] and [keyId, N2, C2, T2].
```

The goal is not making the nonce "secret," but ensuring each encryption has a **unique per-key context** per algorithm specification.

## 2. Two distinct properties: uniqueness and unpredictability

### 2.1. Uniqueness

With **AES-GCM** and many popular AEADs, the core rule is:

> Never execute two different encryption operations with the **same (key, nonce) pair**.

Uniqueness is scoped **per individual key**. The same nonce value may appear under two truly independent keys if the algorithm allows it. However, key ID or rotation bugs must never allow the same underlying key to reuse nonces while the system believes it is using two keys.

For AES-GCM, a **96-bit (12-byte) nonce** is the common, recommended choice. Some APIs allow other lengths, though processing/limits differ; avoid choosing arbitrary sizes.

### 2.2. Unpredictability

**A unique nonce does not necessarily have to be random.** An incrementing counter can be unique when properly allocated, even though anyone can predict the next number.

- **AES-GCM:** uniqueness under the same key is the essential requirement; a properly managed counter-based nonce structure can be valid.
- **AES-CBC:** IVs have distinct requirements, typically **unpredictability** to an attacker in standard security models; predictable counters may be unsuitable.
- **Challenge-response:** a nonce proving request freshness may require both unpredictability and anti-replay tracking. This is a different context from GCM encryption nonces.

Never copy GCM's nonce rules verbatim over to CBC, ECDSA, or other protocols.

## 3. Distinguishing nonce, IV, salt, counter, and tag

| Term | Responsibility | Management requirement |
|---|---|---|
| **Nonce** | Distinguishes one invocation or context of a cryptographic operation | Unique or unpredictable per specification |
| **IV** (*initialization vector*) | Initializes encryption mode state | Can act as a nonce, though requirements differ between GCM/CBC |
| **Salt** | Differentiates inputs to password hashing/KDFs and reduces precomputation table usefulness | Usually random and stored with the hash/KDF output |
| **Counter** | Tracks blocks, records, or encryptions | Must not wrap around to repeat state under the same key |
| **Authentication tag** | Verifies integrity/authenticity of ciphertext and AAD | Must be verified before accepting plaintext |
| **Key ID / version** | Identifies which key decrypts | Does not replace a nonce; requires proper metadata binding |
| **Challenge nonce** | Binds a response to a fresh request | May require unpredictability and anti-replay tracking |

In Java, **AES-GCM** uses `GCMParameterSpec` taking a parameter named IV; this value serves as **GCM's nonce**. API parameter names do not override algorithm security rules.

**A PBKDF2/Argon2 salt does not replace an AES-GCM nonce.** Salts belong to password key derivation; once you hold the key, the application still must manage a nonce for **every encryption**.

## 4. Nonces and IVs across symmetric algorithms

| Algorithm/mode | Role of nonce/IV | Risk if misused |
|---|---|---|
| **AES-GCM** | Typically 96-bit nonce, unique per key | Repeating key/nonce leaks plaintext relationships and risks tag forgery |
| **AES-CTR** | Nonce/counter block defining keystream | Repeating keystream leaks XOR of plaintexts |
| **ChaCha20-Poly1305 (IETF)** | 96-bit nonce, unique per key | Repeating keystream and one-time Poly1305 key; breaks confidentiality/integrity |
| **XChaCha20-Poly1305** | 192-bit nonce per spec, convenient for random generation | Lower random collision risk, yet API limits must not be ignored |
| **AES-CBC** | IV requiring unpredictability in standard models | Improper IV leaks info; CBC alone lacks authentication |
| **AES-SIV/GCM-SIV** | Modes designed to tolerate some nonce-misuse scenarios better than GCM | Does not mean arbitrary nonce repetition is harmless; limits and leaks still exist |

For new applications, prefer **vetted AEAD implementations** rather than assembling encryption modes and MACs yourself. This table focuses solely on nonces and is not a full algorithm selection guide.

## 5. Why is nonce reuse dangerous?

### 5.1. AES-CTR: keystream reuse exposes plaintext relationships

CTR combines plaintext with keystream \(S\) using XOR:

\[
C_1=P_1\oplus S,\qquad C_2=P_2\oplus S
\]

If two messages accidentally use the same keystream due to key and nonce/counter collision:

\[
C_1\oplus C_2=P_1\oplus P_2
\]

An attacker knowing or guessing part of the first plaintext can deduce the corresponding part of the second plaintext. Knowing the AES key is unnecessary to exploit this relation.

### 5.2. AES-GCM: loses both confidentiality and authenticity

**AES-GCM** combines counter-based encryption with GHASH authentication. Reusing a nonce under the same key repeats the keystream and can leak information enabling **tag forgery** under certain conditions. The consequence is far worse than merely "two identical ciphertexts."

Once nonce reuse occurs, merely issuing fresh nonces from that point forward **does not restore** confidentiality of badly encrypted records. Assess scope, replace keys, and potentially re-encrypt affected data.

### 5.3. Cluster bug example

```text
Key K:       one AES-GCM key shared across order-service

Node A boots: counter = 0
Node B boots: counter = 0

Node A: Encrypt(K, nonce=0, order-123)
Node B: Encrypt(K, nonce=0, order-456)

=> Colliding (K, nonce), even though each node thought it had its own counter.
```

The bug originates from **nonce allocation and key management design**, without any bug in the AES library itself. KMS can protect the root key yet cannot automatically know two nodes reused a nonce when the application encrypts locally with a DEK outside KMS.

## 6. Three nonce generation strategies

### 6.1. Random nonces from CSPRNG

With AES-GCM, a common approach is generating **12 fresh bytes** from a **CSPRNG** for each encryption:

```java
import java.security.SecureRandom;

SecureRandom random = new SecureRandom();
byte[] nonce = new byte[12];
random.nextBytes(nonce);
```

Pros: simple, no durable per-key counter needed when total invocations stay within proper bounds. Cons: random nonces still carry a **collision probability**. Cap invocations per key, adhere to provider/standard bounds, and rotate keys on time.

Assuming independent, uniformly distributed 96-bit nonces, after \(q\) invocations under the same key, the probability of **at least one collision** is approximately:

\[
p_{\mathrm{collision}}\approx\frac{q(q-1)}{2^{97}}
\]

For instance, at \(q=10^6\), probability is roughly \(6.3\times10^{-18}\) under an ideal model. This is only a probabilistic estimate, **not an absolute uniqueness guarantee**; RNG bugs, snapshot state cloning, or misconfiguration can raise risks dramatically.

### 6.2. Nonces from a unique counter

A monotonically increasing counter avoids random collisions, provided it solves:

- **Restarts:** never revert to previously spent values under the same key.
- **Multi-node:** writers must never claim overlapping nonce values per key.
- **Rollbacks/restores:** old snapshot states must never re-issue previously allocated nonces.
- **Overflow:** never let the counter wrap past its allocated space.
- **Retries:** never return a spent nonce to a pool just because a transaction timed out.

Designs can dedicate **part of the nonce to a uniquely assigned writer ID** and **the remainder to a counter**. For example, 96 bits = 32-bit writer ID + 64-bit counter, if algorithm rules permit that construction. Each writer ID must be uniquely governed under the key, and each counter persisted durably across restarts. This is a partitioning pattern, not a template to copy blindly into every system without review.

### 6.3. Protocol-derived nonces

Not every record generates a random nonce. In **TLS 1.3**, record nonces can be constructed from the **traffic key's static IV** XORed with the **padded sequence number per specification**. Crucially, protocol rules guarantee nonces never repeat within a traffic key's lifetime and enforce key updates.

**Never override TLS or JSSE nonce formulas yourself.** Let the protocol library manage sequence numbers, nonces, key schedules, and key updates. Applications generate nonces directly only when performing application-layer encryption like AES-GCM for data storage.

### 6.4. Selection guidance

| Case | Approach |
|---|---|
| Service encrypting records with AES-GCM, bounded operation count | 96-bit CSPRNG nonce, tracking per-key usage budget |
| High-throughput system with reliable allocation state | Standard counter construction with durable state control |
| Multiple writers sharing one key | Partition nonce spaces or isolate keys per writer to guarantee no overlap |
| TLS/QUIC or protocols with defined nonces | Use proper protocol/library APIs instead of custom generation |
| Need to reduce risk of accidental nonce reuse | Consider suitable misuse-resistant AEADs alongside their limits |

## 7. Nonces in distributed systems, retries, and restarts

### 7.1. Multiple writers sharing one key

If node A and node B share key K and both start counters at 0, nonce collisions are guaranteed. Viable approaches:

1. **Separate keys per node/tenant/writer** with metadata locating the right key on decrypt.
2. **Disjoint nonce domains:** each writer holds a uniquely allocated prefix + non-repeating counter.
3. **Centralized allocator or leases:** preserves non-overlapping allocation while handling network partitions, leases, and failovers.

Every approach requires handling backups, restores, node migrations, and key rotation. No design is automatically safe if real operational state is ignored.

### 7.2. Retries: re-encrypting vs. re-storing

Suppose ciphertext was generated, yet the storage request timed out:

- **Resending the exact saved ciphertext/nonce/tag to storage** can retry the write without running a new AES-GCM encryption.
- **Calling encrypt again** under the same key requires a fresh nonce, even for identical plaintext.
- **Re-encrypting with the old nonce but altered plaintext/AAD** creates a severe security flaw.

Separate the **encryption step** from the **storage step**. Never assume a fixed transaction ID is a safe nonce across all retries.

### 7.3. Rollbacks, restores, and key rotation

If an application restores a snapshot holding an old counter while ciphertexts created after that snapshot still exist, the counter can reuse nonces. Ensure allocation state never rolls backward or **rotate to a fresh key** before resuming encryption.

When rotating keys, uniqueness resets relative to the new key. Old ciphertexts must still store **key ID/version and nonce** to decrypt with the old key. Updating only key ID metadata does not re-encrypt data.

## 8. Designing ciphertext records for storage and decryption

An authenticated encrypted record can have the structure:

```text
EncryptedRecord {
  formatVersion: 1
  keyId: "orders-dek-v17"
  algorithm: "AES-256-GCM"
  nonce: <12 bytes>
  ciphertext: <encrypted bytes>
  tag: <16 bytes>
  aadContext: <metadata to authenticate>
}
```

Applications must persist **nonce, tag, ciphertext, algorithm, and key identifier** properly. Some libraries return **ciphertext and tag combined** in one byte array; document serialization clearly to parse properly.

**AAD** (*additional authenticated data*) protects integrity of **unencrypted** metadata such as tenant ID, record type, or format version. Decryption must reconstruct the **exact same AAD bytes**; ideally bind critical metadata from trusted sources and avoid relying on arbitrarily mutable fields for authorization.

```mermaid
flowchart LR
    P["Plaintext"] --> ENC["AEAD Encrypt"]
    K["Secret key K"] --> ENC
    N["Fresh nonce within K"] --> ENC
    A["AAD: tenant, version"] --> ENC
    ENC --> CT["Ciphertext C + tag T"]
    N --> OUT["Stored record"]
    CT --> OUT
    ID["Key ID / version"] --> OUT
    A --> OUT
    OUT --> DEC["AEAD Decrypt + verify tag"]
    KEY["Exact key per key ID"] --> DEC
    DEC -->|Valid tag| RESULT["Accept plaintext"]
    DEC -->|Invalid tag| FAIL["Reject record"]
```

If data must remain readable years later, losing the nonce also renders the record **undecryptable**, even if the key is intact. Consistency, backup, and migration of metadata are vital parts of key management.

## 9. Java 17 example: AES-GCM with a fresh nonce per encryption

This Java example uses JCA/JCE. Each `encrypt()` call generates a **12-byte** nonce using `SecureRandom`. `GCMParameterSpec(128, nonce)` specifies a **128-bit** authentication tag. Records are packed sequentially: version (1 byte), nonce (12 bytes), and ciphertext combined with tag.

```java
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.SecureRandom;
import java.util.Arrays;
import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

public final class AesGcmNonceDemo {
    private static final SecureRandom RANDOM = new SecureRandom();
    private static final int NONCE_BYTES = 12;
    private static final int TAG_BITS = 128;
    private static final int TAG_BYTES = TAG_BITS / 8;
    private static final byte FORMAT_VERSION = 1;

    // Demo uses constant AAD; real systems must bind per-record
    // metadata with canonical encoding from trusted sources.
    private static final byte[] AAD =
            "orders:v1|tenant=demo".getBytes(StandardCharsets.UTF_8);

    public static byte[] encrypt(SecretKey key, byte[] plaintext)
            throws GeneralSecurityException {
        byte[] nonce = new byte[NONCE_BYTES];
        RANDOM.nextBytes(nonce); // Generate fresh for EVERY encrypt call.

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(
                Cipher.ENCRYPT_MODE,
                key,
                new GCMParameterSpec(TAG_BITS, nonce)
        );
        cipher.updateAAD(AAD);
        byte[] ciphertextAndTag = cipher.doFinal(plaintext);

        // With JCA GCM, ciphertext and tag are in the same byte array.
        return ByteBuffer.allocate(1 + NONCE_BYTES + ciphertextAndTag.length)
                .put(FORMAT_VERSION)
                .put(nonce)
                .put(ciphertextAndTag)
                .array();
    }

    public static byte[] decrypt(SecretKey key, byte[] packed)
            throws GeneralSecurityException {
        if (packed.length < 1 + NONCE_BYTES + TAG_BYTES) {
            throw new IllegalArgumentException("Encrypted record too short");
        }

        ByteBuffer input = ByteBuffer.wrap(packed);
        if (input.get() != FORMAT_VERSION) {
            throw new IllegalArgumentException("Unsupported format version");
        }

        byte[] nonce = new byte[NONCE_BYTES];
        input.get(nonce);
        byte[] ciphertextAndTag = new byte[input.remaining()];
        input.get(ciphertextAndTag);

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(
                Cipher.DECRYPT_MODE,
                key,
                new GCMParameterSpec(TAG_BITS, nonce)
        );
        cipher.updateAAD(AAD); // Must match AAD used during encrypt.
        return cipher.doFinal(ciphertextAndTag);
        // Invalid tag -> GeneralSecurityException (typically AEADBadTagException).
    }

    public static void main(String[] args) throws Exception {
        // Demo holds key inside one process only. Real systems
        // need KMS / envelope encryption to decrypt later.
        KeyGenerator generator = KeyGenerator.getInstance("AES");
        generator.init(256);
        SecretKey key = generator.generateKey();

        byte[] plaintext =
                "don-hang-123".getBytes(StandardCharsets.UTF_8);
        byte[] record1 = encrypt(key, plaintext);
        byte[] record2 = encrypt(key, plaintext);
        byte[] recovered = decrypt(key, record1);

        System.out.println("Giai ma dung: " +
                Arrays.equals(plaintext, recovered));
        System.out.println("Hai record khac nhau: " +
                !Arrays.equals(record1, record2));
    }
}
```

**Important points to note:**

1. **The nonce is stored in the record.** During decryption, reuse the **exact nonce from encryption**—do not generate a new nonce.
2. **The tag is part of JCA's output.** Any wrong key, nonce, ciphertext, tag, or AAD causes decryption to fail with overwhelming probability. In Java, failures typically raise `AEADBadTagException`; never swallow errors and use plaintext.
3. **AAD needs canonical byte encoding.** Multi-tenant apps must build stable AAD from trusted context rather than hardcoding a single constant for all records.
4. The example keeps **one key in memory**, without key IDs, rotation, KMS/HSM, or invocation budgets. Production projects must manage all of these.
5. Seeing two distinct records **does not prove** nonces cannot collide. Random nonces carry collision odds and require per-key invocation limits.
6. When persisting real data, validate format, size limits, access rights, and storage errors; never print keys or sensitive plaintext to logs.

## 10. Connecting nonces to KMS/HSM and envelope encryption

In **envelope encryption**, a **KEK** (*key-encryption key*) is protected by KMS/HSM. Applications generate or receive a **DEK** (*data-encryption key*) to encrypt actual data. Typical workflow:

1. **KMS/HSM** manages the KEK, IAM policies, and wrap/unwrap or GenerateDataKey APIs.
2. The application obtains an appropriate **DEK** for the data scope to protect.
3. The application encrypts with **AES-GCM**, allocating a **suitable fresh nonce for each encryption under that DEK**.
4. The DEK is wrapped with the KEK, while the datastore stores **ciphertext, nonce, tag, wrapped DEK, key ID, and metadata**.
5. On read, KMS unwraps the DEK per valid permissions; the application supplies the matching **DEK, nonce, ciphertext, tag, and AAD** to decrypt.

```mermaid
flowchart TD
    KMS["KMS/HSM manages KEK"] --> WRAP["Wrap / Unwrap DEK"]
    DEK["Dataset DEK"] --> WRAP
    DEK --> ENC["AES-GCM Encrypt"]
    NONCE["Fresh nonce within DEK scope"] --> ENC
    DATA["Plaintext"] --> ENC
    ENC --> OUT["Ciphertext + tag"]
    WRAP --> W["Wrapped DEK"]
    NONCE --> STORE["Data Store"]
    OUT --> STORE
    W --> STORE
    META["Key ID, version, AAD"] --> STORE
```

**KMS does not automatically enforce nonce uniqueness** if the application receives a plaintext DEK and encrypts outside KMS. Nonce allocation belongs to the **component directly executing encryption**, unless the service's direct encryption API manages nonces under an explicit contract.

**Rotating the KEK** does not fix **nonce reuse under a DEK**. If a DEK was used with duplicate nonces, rewrapping that DEK under a new KEK leaves the flawed ciphertexts unchanged. Assess impact scope and potentially **generate a new DEK and re-encrypt data**.

### 10.1. Key rotation and (key, nonce) pairs

In principle, the same nonce can appear **under two genuinely independent cryptographic keys** if the algorithm permits, since the (key, nonce) pairs differ. However, the system must guarantee the key **actually changed** and metadata always resolves the right key. Rotation does not replace accurate nonce allocation.

### 10.2. IAM and auditing

IAM/KMS policies must restrict who can invoke **GenerateDataKey, Encrypt, Decrypt, and Wrap/Unwrap** by role. Audits should record **key ID, workload, writer, encryption count, rotation events, counter rollovers, and nonce-allocator config changes**. Never log key material, plaintext DEKs, KEKs, or sensitive customer data.

Nonces are usually public, yet metadata linking a nonce to a sensitive record still warrants access controls and policy-compliant retention.

## 11. Nonces do not automatically prevent replay attacks

A common misconception is: "since the nonce is unique, messages cannot be replayed." **AEAD does not track history of processed messages.**

```text
packet = (nonce N, ciphertext C, tag T)

Server receives packet first time: tag verifies successfully.
Attacker resends identical packet N/C/T.
Without replay protection, the tag still verifies.
```

Nonces satisfy the safety assumption for the **encryption operation**, whereas anti-replay requires protocol or application mechanisms such as sequence numbers, replay windows, message IDs, TTLs, processed-state tracking, and idempotency. Anti-replay metadata can be bound via AAD, yet **merely putting a sequence number in AAD is insufficient** if the receiver never verifies freshness.

In **challenge-response**, a nonce plays a different role: proving a response answers a fresh challenge, where unpredictability may be required. Outside symmetric crypto, **ECDSA** also uses a per-signature value often called a nonce \(k\); reusing it can expose the private key. Never apply GCM's nonce rules/construction to ECDSA.

## 12. Incident response procedure when nonce reuse is detected

Nonce repetition under the same key of an AEAD like AES-GCM is a **cryptographic incident**, even without evidence that data was read or modified by an attacker.

### Step 1 — Halt further flawed ciphertexts

Pause or reroute the faulty encryption pipeline. Isolate **key ID/version, algorithm, writer, node, timestamps, and counter/RNG state**. If caused by a counter reset, duplicate writer ID, or static nonce config, fix the nonce allocator before resuming.

### Step 2 — Preserve evidence and locate affected records

Collect metadata for duplicate **(key ID, nonce)** pairs, creation times, request IDs, and ciphertext access logs. Never copy plaintext keys or customer data into tickets/logs just to verify. Distinguish **records at risk** from **records confirmed exploited**.

### Step 3 — Assess confidentiality and integrity

Determine which ciphertexts an attacker could access, which plaintexts might be known or guessable, and whether ciphertext forgery was feasible. If forged tags or tampering are suspected, reconcile against trusted sources/verified backups; never assume current ciphertext is automatically trustworthy.

### Step 4 — Rotate keys and migrate data

Stop using the affected key/DEK for **new encryptions**. Create a replacement key in a secure environment and fix nonce allocation. For long-lived data, assess **re-encrypting data with a new key and fresh nonces**, handling consistency, retries, and source verification before migration.

### Step 5 — Controlled revocation and monitoring

Monitor decryption errors, migration progress, key states, and anomalous counter alerts. Do not destroy old keys prematurely while recoverable data remains; simultaneously ensure no new encryptions are allowed on the compromised key. Add failover, restore, retry, key-budget, and replay tests to preventive controls.

## 13. Common anti-patterns

| Mistake | Consequence | Fix |
|---|---|---|
| Hardcoding a 12-byte zero nonce and encrypting multiple records with one key | Guaranteed (key, nonce) repetition | Generate fresh nonces or allocate with unique counters |
| Using millisecond timestamps as nonces | Concurrent requests in the same millisecond or multiple nodes can collide | CSPRNG or guaranteed unique allocator |
| Using `java.util.Random` instead of CSPRNG for random nonces | Lacks cryptographic randomness guarantees | Use `SecureRandom` or protocol-required generator |
| Node resetting counter = 0 on every boot | Can reuse nonces already spent under an old key | Durable counters, partitioned nonce spaces, or key rotation |
| Retrying encryption with the same nonce | Risks repeating keystream, breaking GCM | Fresh nonce per new encryption; retry storing exact old ciphertext when appropriate |
| Storing ciphertext without nonce or tag | Cannot decrypt or authenticate record | Store format, key ID, nonce, ciphertext, tag |
| Treating nonces as secrets to hide while ignoring uniqueness | Does not prevent nonce collisions | Protect keys; manage nonces per algorithm rules |
| Using a password-KDF salt as a nonce for all records | Salts serve a different goal and do not ensure per-key non-repetition | Allocate distinct nonces per encryption |
| Rotating KEK while keeping a DEK that suffered nonce errors | Old ciphertexts remain impacted | Consider replacing DEK and re-encrypting |
| Assuming AEAD prevents replay automatically | Replayed valid messages still verify | Replay windows, sequences, TTLs, idempotency |
| Using counter IVs in CBC because GCM permits counter nonces | CBC has different IV rules and lacks built-in authentication | Pick appropriate AEAD, follow mode and specifications |

## 14. Checklist before taking AES-GCM to production

1. **Key scope:** which key encrypts records, is it scoped per tenant/writer, and are key ID/versions tracked for decryption?
2. **Nonce source:** how does every encryption receive a nonce, and do size/layout match mode and API?
3. **Uniqueness:** are invocation caps or uniqueness proofs enforced across multi-node, retries, failovers, snapshots, and restores?
4. **AEAD:** is the tag verified in full, invalid tags rejected, and unauthenticated plaintext never used?
5. **AAD:** do authenticated metadata fields (tenant, record type, version) use consistent byte encoding and trusted sources?
6. **Record format:** are nonce/tag/ciphertext/key ID stored, handling bad versions, truncation, or missing metadata?
7. **KMS/HSM:** where do KEK/DEK reside, who owns nonce allocation, and how does IAM restrict key usage?
8. **Rotation:** are key budgets, rotation plans, and historical decryption paths established?
9. **Auditing:** can anomalies in writers/counters, policy edits, and key rotations be detected without logging secrets?
10. **Incidents:** have duplicate nonce, replay, bad tag, counter rollback, and DEK migration scenarios been tested?

## 15. Self-check questions

**1. Does an AES-GCM nonce need to be kept secret like an AES key?**  
No. Nonces are typically stored alongside ciphertext; the core requirement is **never repeating under the same key**.

**2. Is having a zero nonce appear under two truly independent AES keys inherently wrong?**  
Not necessarily. For GCM, non-repetition applies per **(key, nonce) pair**. However, ensure the system genuinely uses two distinct keys without key ID/rotation bugs.

**3. Does generating 96-bit random nonces guarantee zero collisions?**  
No. It carries a collision probability. Use CSPRNG, cap encryptions per key, and obey standard budgets; to prevent collisions structurally, manage counters and writers accurately.

**4. Why is GCM nonce reuse worse than merely revealing two identical ciphertexts?**  
Because reuse breaks keystream and GHASH assumptions, risking plaintext exposure and tag forgery rather than only leaking data equality.

**5. Will resending an exact valid ciphertext, nonce, and tag be rejected automatically by AEAD?**  
No. AEAD can validate the identical packet again. Separate replay protection is needed.

**6. Once using KMS/HSM, can nonce management be ignored?**  
No. If the application encrypts locally using a DEK, it owns nonce management; if using direct service encryption APIs, understand how the service allocates and governs nonces.

**7. Does rotating a KEK fix data that suffered nonce reuse under an old DEK?**  
No. Rewrapping a DEK under a new KEK does not change ciphertexts created with a bad (DEK, nonce) pair. Assess scope and consider replacing the DEK and re-encrypting.

## 16. Key takeaways

**A nonce distinguishes key invocations; it is usually public yet must strictly obey algorithm rules.** In **AES-GCM, AES-CTR, and ChaCha20-Poly1305**, repeating a nonce under the same key can break confidentiality and integrity. In other modes, IVs/nonces may additionally require unpredictability.

In secure architectures, nonces are part of **key and encrypted-data lifecycles**: generate properly, guarantee per-key uniqueness, store alongside ciphertext/tag, handle multi-node/retry/restart edge cases, enforce usage limits, rotate keys, and monitor incidents. **KMS/HSM protects keys; the component executing encryption must use nonces properly.** Both are required to preserve confidentiality, integrity, and decryptability.
