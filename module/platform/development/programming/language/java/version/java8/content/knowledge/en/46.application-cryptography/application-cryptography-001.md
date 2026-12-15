# AES-GCM and Authenticated Encryption in Java 8+

> **Parent topic:** Application Cryptography. AES-GCM (*Advanced Encryption Standard in Galois/Counter Mode*) is an **Authenticated Encryption with Associated Data (AEAD)** mode: it both encrypts data to preserve confidentiality and authenticates the ciphertext and associated metadata to detect tampering. In Java, the standard API is `Cipher` with the `AES/GCM/NoPadding` transformation, `GCMParameterSpec`, `SecretKey`, and `SecureRandom`. This lesson focuses on current usage, where nonce, tag, and key management principles matter more than a few lines of cipher-calling code.

## 1. Learning Objectives

After this lesson, you can:

1. Explain the difference between **confidentiality**, **integrity**, and **authentication**, and why encryption alone does not automatically protect integrity.
2. Understand AES-GCM as AEAD: ciphertext is encrypted and authenticated; AAD is authenticated while remaining in plaintext.
3. Choose the `AES/GCM/NoPadding` transformation and understand why GCM does not use CBC-style padding.
4. Use 128/256-bit AES keys, a 96-bit nonce/IV, and a 128-bit authentication tag in `GCMParameterSpec`.
5. Follow the rule of **never reusing the same key + nonce pair when encrypting**.
6. Use `SecureRandom` to generate nonces, and understand when multi-machine/multi-process systems require a unique counter-based or protocol-defined nonce.
7. Bind metadata into AAD to prevent ciphertext from being moved to a different tenant, record, or purpose.
8. Decrypt with the same key, nonce, tag, and AAD; handle `AEADBadTagException` when authentication fails.
9. Manage keys with a secret manager/KMS, rotate keys, and store an envelope with a version/key ID.
10. Avoid exposing unauthenticated plaintext, replay attacks, sharing `Cipher` across threads, and processing large files as a single giant GCM message.
11. Run a complete Java 8 program: round-trip, modified ciphertext/tag/nonce/AAD, wrong key, and empty plaintext are all tested.

## 2. Why Is Encryption Alone Not Enough?

Suppose an application encrypts a payment record. Encryption prevents anyone without the key from reading the contents. However, if the application does not authenticate the data, an attacker can modify the ciphertext or metadata in transit/storage. An application cryptography design needs at least two properties:

- **Confidentiality:** someone without the key cannot read the plaintext.
- **Integrity/authenticity:** data modification is detected; only a party holding the secret key can produce a valid ciphertext/tag.

AES-GCM provides both properties in a single AEAD operation. It produces ciphertext and an authentication tag. During decryption, the tag is verified; if the data, AAD, nonce, or key is incorrect, the entire operation fails.

### 2.1. What Are AEAD and AAD?

AEAD allows protecting two kinds of input:

| Component | Encrypted? | Authenticated? | Example |
| --- | --- | --- | --- |
| Plaintext | Yes | Yes | Order contents, token, payload |
| Additional Authenticated Data (AAD) | No | Yes | Tenant ID, record ID, version |
| Nonce/IV | No | Parameter of the AEAD operation | 96-bit nonce |
| Authentication tag | Not plaintext | Used for verification | 128-bit tag attached to ciphertext |

AAD is useful when metadata needs to be readable for routing but must not be altered. For example, a server needs to know the tenant or format version before decrypting; placing these fields in AAD causes tampering with them to fail tag verification.

**AAD is not secret.** Do not put passwords, private keys, or data that needs encryption into AAD. AAD must be supplied with the **exact same bytes in the exact same order** when decrypting; changing even a single field causes authentication to fail.

### 2.2. AES-GCM Is Not a Digital Signature

AES-GCM uses a **symmetric secret key**. Any party with the same key can encrypt and produce a valid tag. The tag confirms the data was created by a party holding the key, but it does not prove a specific individual identity and does not provide *non-repudiation*. If you need publicly verifiable signatures, use digital signatures with an asymmetric key pair under an appropriate design.

GCM also **does not automatically prevent replay**: a valid ciphertext can be re-sent intact. If the business logic requires replay protection, authenticate a sequence number, expiry, or transaction ID in AAD **and** check replay state in the application.

## 3. AES-GCM Parameters to Choose

### 3.1. Transformation: `AES/GCM/NoPadding`

```java
Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
```

The transformation name consists of AES (block cipher), GCM (authenticated mode), and NoPadding (no CBC-style block padding). Always specify the full transformation; avoid `Cipher.getInstance("AES")` and relying on the provider's default mode/padding. Standard JCA requires Java implementations to support `AES/GCM/NoPadding`; you should still verify the actual provider/runtime in your deployment environment.

### 3.2. AES Key: 128 or 256 Bits

AES supports 128-, 192-, and 256-bit keys by standard; standard JCA transformations explicitly specify support for AES-GCM with 128- and 256-bit keys. The example in this lesson uses **AES-128** for broad compatibility with Java 8 and older policies. AES-128 remains a strong standard choice; AES-256 can be chosen when security requirements or system policies demand it.

Generate keys using `KeyGenerator` and a secure random source:

```java
KeyGenerator generator = KeyGenerator.getInstance("AES");
generator.init(128, new SecureRandom());
SecretKey key = generator.generateKey();
```

Do not use `new SecretKeySpec(password.getBytes(...),"AES")` to turn an arbitrary password into a key. Passwords require a password-based KDF with a salt and appropriate work factor; for production systems, prefer keys generated/managed by a KMS/HSM or secret manager. Do not hard-code, commit, log, or send the key alongside the ciphertext.

### 3.3. Nonce/IV: 12 Bytes (96 Bits)

GCM uses an IV/nonce. NIST recommends that implementations support a 96-bit IV for compatibility, efficiency, and simplicity. In Java, use a **12-byte** array:

```java
byte[] nonce = new byte[12];
new SecureRandom().nextBytes(nonce);
```

The nonce is not a key, does not need to be kept secret, and is usually stored alongside the ciphertext. However, for the **same key**, the nonce must be unique for every encryption. This is the core security requirement of GCM.

### 3.4. Authentication Tag: 128 Bits

`GCMParameterSpec` takes the tag length in **bits**, not bytes:

```java
GCMParameterSpec parameters = new GCMParameterSpec(128, nonce);
```

128 bits = 16 bytes. `Cipher.doFinal` during encryption returns ciphertext with the tag appended at the end. When decrypting, pass both the ciphertext **and the tag** into `doFinal`; the provider verifies the tag before concluding that decryption succeeded.

**Choose a 128-bit tag** for new applications. Avoid truncating the tag to save a few bytes. NIST has announced a decision to revise SP 800-38D to remove tags shorter than 96 bits; the main publication still carries a planning note regarding the revision, so environments requiring FIPS/compliance must check the currently approved guidance version that applies.

## 4. The Most Important Rule: Never Repeat Key + Nonce

With AES-GCM, **never encrypt two different plaintexts with the same (key, nonce) pair**. Repeating a nonce under the same key can severely compromise confidentiality and authentication, enabling information-recovery or tag-forgery attacks. This is a security condition of the mode.

### 4.1. Nonce Does Not Need to Be Secret, But Must Be Unique Per Key

- The nonce can be stored alongside the ciphertext.
- When decrypting, you must reuse the **original nonce** of that ciphertext.
- When encrypting a new message with the same key, you must allocate a nonce **never previously used with that key**.
- Do not reuse default nonces such as all-zeros, a plain timestamp, or a counter that resets after a restart/restore.

**Do not confuse encryption and decryption requirements:** decrypting a ciphertext must reuse the original message's nonce. What is forbidden is reusing a key/nonce pair for **another encryption operation**.

### 4.2. SecureRandom and Collision Probability Limits

A random 96-bit nonce generated with `SecureRandom` is a common approach for applications with a controlled number of encryptions. However, randomness **does not provide an absolute guarantee against collisions**: the more times you generate under the same key, the higher the birthday collision probability becomes. Set a usage budget per key and comply with the limits of the applicable standard/profile.

In multi-node, multi-process, high-volume systems, or where verifiable uniqueness is needed, consider a deterministic IV following an evaluated protocol, such as a fixed part partitioned by node/session plus a monotonically increasing invocation counter. The counter must:
- Be allocated without duplication across all processes sharing the key;
- Never revert to an old value after a restart/backup restore;
- Never race when multiple workers encrypt concurrently;
- Never reset while the key remains unchanged;
- Stop or rotate the key before exhausting the counter space.

Do not invent your own `hostname + timestamp + counter` concatenation without analyzing collisions, cloning/restoring, multiple datacenters, and rotation. If you cannot control the IV lifecycle, use an appropriate protocol or key store that manages nonces.

### 4.3. Current NIST Guidance to Read Alongside Profiles

NIST SP 800-38D (GCM/GMAC) remains the foundational document, but on March 5, 2024 NIST announced a decision to revise the publication, including proposing to drop support for tags shorter than 96 bits and clarifying IV construction. The NIST/CCCS FIPS 140-3 Implementation Guidance updated on April 9, 2026 has a dedicated section on key/IV pair uniqueness and IV generation scenarios.

Do not take a limit meant for **one specific validation scenario** and apply it mechanically to every system. If a product requires FIPS 140-3, TLS/IPsec, or other compliance, it must follow the exact protocol, module, invocation limits, and key/IV restoration procedures required. For this hands-on lesson, use a 96-bit nonce and 128-bit tag, and never reuse key/nonce.

## 5. AAD: Authenticating Metadata Without Encrypting It

Suppose ciphertext is stored in a database. The tenant, record ID, and version columns are kept in plaintext for querying/routing. If an attacker moves the ciphertext from record A to record B, the application **context** must be authenticated, not just the payload.

```java
byte[] aad = (
    "v1|key=orders-key-2026|tenant=42|record=order-123"
).getBytes(StandardCharsets.UTF_8);
```

When encrypting, call `cipher.updateAAD(aad)` **after init and before processing ciphertext**. When decrypting, construct the exact same canonical string and call `updateAAD` before `doFinal`.

AAD can include the format version, key ID (a public identifier, not the key), tenant/account ID, record ID, message type, sequence number, or business context. Include only fields that need authentication and standardize the encoding/ordering/separator. For complex formats, use length-prefixed binary encoding or canonical serialization. AAD is not secret, so do not use it to hide metadata.

## 6. Java 8 JCA: Encrypt and Decrypt

Encryption flow:

1. Obtain the AES key from the key management source.
2. Generate a new nonce according to the key's uniqueness policy.
3. Create a `Cipher` with `AES/GCM/NoPadding`.
4. Initialize `ENCRYPT_MODE` with the key and `GCMParameterSpec(128,nonce)`.
5. Supply AAD before data.
6. Call `doFinal(plaintext)` to get ciphertext + tag.
7. Store version, key ID, nonce, and ciphertext/tag.

```java
Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
cipher.init(
        Cipher.ENCRYPT_MODE,
        key,
        new GCMParameterSpec(128, nonce));
cipher.updateAAD(aad);
byte[] ciphertextAndTag = cipher.doFinal(plaintext);
```

Decryption uses the **original nonce** and the same AAD:

```java
Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
cipher.init(
        Cipher.DECRYPT_MODE,
        key,
        new GCMParameterSpec(128, nonce));
cipher.updateAAD(aad);
byte[] plaintext = cipher.doFinal(ciphertextAndTag);
```

### 6.1. The Tag Is Appended to the Ciphertext

With a single `doFinal`, the encrypt output is:

```text
ciphertextAndTag = encryptedBytes || authenticationTag
```

With a 128-bit tag, the output is exactly **16 bytes** longer than the plaintext (excluding nonce/AAD/header). When decrypting, do not manually strip the tag before calling `doFinal`. The API needs the entire sequence to perform authentication verification.

### 6.2. `updateAAD` Must Run Before Ciphertext

JCA requires all AAD to be supplied before `update`/`doFinal` calls that process ciphertext in GCM. Do not send part of the ciphertext and then call `updateAAD`; the wrong order can throw `IllegalStateException` or be rejected by the provider.

### 6.3. Each Operation Uses a Cipher Initialized with the Right Nonce

Do not share the same `Cipher` object across multiple threads encrypting/decrypting concurrently. `Cipher` is stateful: mode, key, IV, AAD, and processed data all belong to a single operation. Create/init a separate cipher per operation. Do not reuse an IV for a new encrypt operation just because the `Cipher` object was reset.

## 7. Authentication Failure: Handling `AEADBadTagException`

When the ciphertext, tag, nonce, AAD, or key does not match, the provider cannot verify the tag. Java throws `AEADBadTagException` (a subclass of `BadPaddingException`).

```java
try {
    byte[] plaintext = cipher.doFinal(ciphertextAndTag);
    // Only use plaintext after doFinal succeeds.
} catch (AEADBadTagException invalidTag) {
    // Reject the message: do not parse, store, or execute business logic.
}
```

**Do not treat decrypted data before authentication as trusted data.** With a single `doFinal` call, plaintext is returned only when the tag is valid. With multi-part APIs, `Cipher.update` during decryption can produce output before the final tag is verified; do not send/write/parse that output as authenticated data before `doFinal` succeeds. For large files, use independent records/chunks or temporary staging and commit only after the tag has been checked.

At a network/API boundary, it is generally best to return a generic "invalid message" error rather than letting an attacker distinguish whether the key, tag, or AAD failed. Do not log plaintext, keys, raw secrets, or sensitive contents when authentication fails.


```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.SecureRandom;
import java.util.Arrays;
import javax.crypto.AEADBadTagException;
import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

public class AesGcmDemo {
    private static final String TRANSFORMATION = "AES/GCM/NoPadding";
    private static final int KEY_BITS = 128;
    private static final int NONCE_BYTES = 12;
    private static final int TAG_BITS = 128;
    private static final int TAG_BYTES = TAG_BITS / 8;

    static final class Envelope {
        final byte[] nonce;
        final byte[] ciphertextAndTag;

        Envelope(byte[] nonce, byte[] ciphertextAndTag) {
            this.nonce = nonce.clone();
            this.ciphertextAndTag = ciphertextAndTag.clone();
        }
    }

    private static SecretKey newKey(SecureRandom random)
            throws GeneralSecurityException {
        KeyGenerator generator = KeyGenerator.getInstance("AES");
        generator.init(KEY_BITS, random);
        return generator.generateKey();
    }

    private static Envelope encrypt(SecretKey key, byte[] plaintext,
                                    byte[] aad, SecureRandom random)
            throws GeneralSecurityException {
        byte[] nonce = new byte[NONCE_BYTES];
        random.nextBytes(nonce);

        Cipher cipher = Cipher.getInstance(TRANSFORMATION);
        GCMParameterSpec parameters =
                new GCMParameterSpec(TAG_BITS, nonce);
        cipher.init(Cipher.ENCRYPT_MODE, key, parameters);
        cipher.updateAAD(aad);
        byte[] ciphertextAndTag = cipher.doFinal(plaintext);
        return new Envelope(nonce, ciphertextAndTag);
    }

    private static byte[] decrypt(SecretKey key, Envelope envelope,
                                  byte[] aad)
            throws GeneralSecurityException {
        if (envelope.nonce.length != NONCE_BYTES) {
            throw new IllegalArgumentException("Invalid GCM nonce length");
        }
        if (envelope.ciphertextAndTag.length < TAG_BYTES) {
            throw new IllegalArgumentException("Missing GCM tag");
        }

        Cipher cipher = Cipher.getInstance(TRANSFORMATION);
        GCMParameterSpec parameters =
                new GCMParameterSpec(TAG_BITS, envelope.nonce);
        cipher.init(Cipher.DECRYPT_MODE, key, parameters);
        cipher.updateAAD(aad);
        return cipher.doFinal(envelope.ciphertextAndTag);
    }

    private static boolean rejects(SecretKey key, Envelope envelope,
                                    byte[] aad)
            throws GeneralSecurityException {
        try {
            decrypt(key, envelope, aad);
            return false;
        } catch (AEADBadTagException expected) {
            return true;
        }
    }

    public static void main(String[] args) throws Exception {
        SecureRandom random = new SecureRandom();
        SecretKey key = newKey(random);
        SecretKey otherKey = newKey(random);

        String text = "Đơn hàng 123: tổng tiền 1.250.000 VND";
        byte[] plaintext = text.getBytes(StandardCharsets.UTF_8);
        byte[] aad = ("v1|key=demo-key-1|tenant=42|record=order-123")
                .getBytes(StandardCharsets.UTF_8);

        Envelope message = encrypt(key, plaintext, aad, random);
        byte[] recovered = decrypt(key, message, aad);
        boolean roundTrip = Arrays.equals(plaintext, recovered);
        boolean tagAppended = message.ciphertextAndTag.length
                == plaintext.length + TAG_BYTES;

        byte[] changedCiphertext = message.ciphertextAndTag.clone();
        changedCiphertext[0] ^= 1;
        Envelope tamperedMessage =
                new Envelope(message.nonce, changedCiphertext);

        byte[] changedTag = message.ciphertextAndTag.clone();
        changedTag[changedTag.length - 1] ^= 1;
        Envelope tamperedTag =
                new Envelope(message.nonce, changedTag);

        byte[] changedNonce = message.nonce.clone();
        changedNonce[0] ^= 1;
        Envelope wrongNonce =
                new Envelope(changedNonce, message.ciphertextAndTag);

        byte[] changedAad =
                "v1|key=demo-key-1|tenant=42|record=order-999"
                        .getBytes(StandardCharsets.UTF_8);

        boolean tamperedCiphertextRejected =
                rejects(key, tamperedMessage, aad);
        boolean tamperedTagRejected = rejects(key, tamperedTag, aad);
        boolean changedNonceRejected = rejects(key, wrongNonce, aad);
        boolean changedAadRejected = rejects(key, message, changedAad);
        boolean wrongKeyRejected = rejects(otherKey, message, aad);

        Envelope empty = encrypt(key, new byte[0], aad, random);
        byte[] emptyRecovered = decrypt(key, empty, aad);
        boolean emptyRoundTrip = emptyRecovered.length == 0
                && empty.ciphertextAndTag.length == TAG_BYTES;

        System.out.println("Transformation: " + TRANSFORMATION);
        System.out.println("AES key bits: " + KEY_BITS);
        System.out.println("Nonce bytes: " + NONCE_BYTES);
        System.out.println("Tag bits: " + TAG_BITS);
        System.out.println("Round trip: " + roundTrip);
        System.out.println("Ciphertext includes tag: " + tagAppended);
        System.out.println("Tampered ciphertext rejected: "
                + tamperedCiphertextRejected);
        System.out.println("Tampered tag rejected: " + tamperedTagRejected);
        System.out.println("Changed nonce rejected: " + changedNonceRejected);
        System.out.println("Changed AAD rejected: " + changedAadRejected);
        System.out.println("Wrong key rejected: " + wrongKeyRejected);
        System.out.println("Empty plaintext round trip: " + emptyRoundTrip);

        if (!roundTrip || !tagAppended || !tamperedCiphertextRejected
                || !tamperedTagRejected || !changedNonceRejected
                || !changedAadRejected || !wrongKeyRejected
                || !emptyRoundTrip) {
            throw new AssertionError("AES-GCM verification failed");
        }
        System.out.println("Checks passed.");
    }
}
```

Compile with JDK 17+ targeting the Java 8 API, or use a JDK 8 compiler:

```bash
javac --release 8 AesGcmDemo.java
java AesGcmDemo
```

**Stdout run and verified on OpenJDK 24:**


```text
Transformation: AES/GCM/NoPadding
AES key bits: 128
Nonce bytes: 12
Tag bits: 128
Round trip: true
Ciphertext includes tag: true
Tampered ciphertext rejected: true
Tampered tag rejected: true
Changed nonce rejected: true
Changed AAD rejected: true
Wrong key rejected: true
Empty plaintext round trip: true
Checks passed.
```

### 8.1. Reading the Output

- `Round trip: true` proves that decrypting with the right key, nonce, and AAD returns the exact original plaintext bytes.
- `Ciphertext includes tag: true` confirms that the output is 16 bytes longer than the plaintext because the 128-bit tag is appended at the end.
- When one bit of the ciphertext, tag, nonce, or AAD is modified, `doFinal` rejects the message.
- Using a different key also causes authentication to fail; no valid plaintext is returned.
- Empty plaintext is still authenticated: the ciphertext output in this case consists solely of the 16-byte tag.
- `Checks passed` is printed only after all conditions hold; the program throws `AssertionError` explicitly so the `-ea` JVM flag is not needed.

**Demo limitations:** keys are generated in memory for illustration. A real application must retrieve keys from a key management system, store the nonce with the ciphertext, and enforce a system-wide per-key nonce uniqueness policy. The `Envelope` class is an in-demo data transfer structure; a production storage format needs versioning, a key ID, length limits, and validated serialization.

## 9. Storing Ciphertext: What Should an Envelope Contain?

An encrypted record typically needs to store the public parameters required for decryption. A simple format might include:

```text
+----------------+------------------+------------------+-----------------------+
| format version | key identifier   | 12-byte nonce    | ciphertext || tag     |
+----------------+------------------+------------------+-----------------------+
                         \_________ AAD context _________/
```

- **Version:** allows controlled evolution of the format or algorithm.
- **Key ID:** routes to the current key or an older key during rotation; this is an identifier, not a secret.
- **Nonce:** required for decryption; not secret data.
- **Ciphertext + tag:** encrypted data with the tag appended per JCA.
- **AAD:** can bind version, key ID, tenant, and record ID; must be reconstructed identically during decryption.

Do not store the key next to the ciphertext in the same table/file readable by everyone. Do not log plaintext or keys. If Base64 is used to transport bytes over JSON, Base64 is merely an encoding, **not encryption**.

### 9.1. Version and Key ID Should Be Authenticated

If version/key ID sit outside the ciphertext, an attacker could alter them to trigger selection of the wrong algorithm or key. Bind critical fields into AAD so modifications are detected. Before selecting a key, the parser must still verify that the version and key ID belong to an allowlist/registry; AAD does not replace structural validation.

### 9.2. Key Rotation

A system may have a current key for encrypting new records, one or more old keys used only to decrypt stored records, a public key ID in the envelope to select the right key, and a plan to re-encrypt old data or retire keys. When rotating keys, each key must still maintain its own nonce uniqueness. If a key is compromised, revoke/rotate it, assess affected data, and handle records according to policy.

## 10. Common Security and Implementation Pitfalls

| Mistake | Risk | Mitigation |
| --- | --- | --- |
| Using the same key + nonce for two encryptions | Breaks GCM security assumptions | Ensure unique nonces per key |
| Using a fixed or all-zero IV | Every message under the same key repeats the IV | Generate/allocate IVs per protocol |
| Using `Random` or plain timestamps | Insufficient randomness/uniqueness | `SecureRandom` or counter protocol |
| Thinking the nonce must be encrypted | Unnecessary; the nonce is a public parameter | Store the nonce next to the ciphertext |
| Thinking random nonces can never collide | Birthday collision probability exists | Limit usage per key or use unique allocation |
| Using `AES/ECB` or unauthenticated CBC | No AEAD integrity | Use a standard AEAD mode like AES-GCM |
| Rolling your own AES + hash/MAC combination | Easy to get ordering/encoding/verification wrong | Use the standard JCA AEAD API |
| Using short tags to save bytes | Weakens authentication, may violate profiles | Use a 128-bit tag |
| Forgetting `updateAAD` during decryption | Tag mismatch | Supply the exact AAD used during encryption |
| Calling `updateAAD` after processing ciphertext | Invalid state / AEAD ordering violation | Supply AAD before `update`/`doFinal` |
| Sharing a `Cipher` across multiple threads | State/nonce/AAD can collide | Separate `Cipher` per operation |
| Trusting decrypt `update` output before final tag | Unauthenticated plaintext may be used | Commit only after `doFinal` succeeds |
| Checking only ciphertext length | Does not prove message validity | Always verify the tag |
| Letting different exceptions leak key vs AAD failure | Creates an oracle for attackers | Generic external error, safe internal logging |
| Turning a raw password into an AES key | Insufficient entropy/length | KDF with salt/work factor or KMS |
| Hard-coding keys in source code | Exposed via repo/build/logs | Secret manager/KMS/HSM |
| Storing the key alongside the ciphertext | Attacker obtains both | Separate access control and storage |
| Thinking AEAD automatically prevents replay | Valid messages can still be re-sent | Sequence/expiry/replay state |
| Thinking GCM hides message length | Length remains observable | Protocol-layer padding if needed |
| Encrypting large files in a single array | OOM / invocation limits | Chunk/record AEAD with per-chunk nonces |
| Inventing multi-node counter IVs yourself | Collisions on restart/clone/scale | Reviewed protocol/allocator |

## 11. Large Files and Chunked Encryption

Do not load a multi-GB file into a single `byte[]` just to call `doFinal` once. GCM has per-invocation size limits, and holding entire plaintexts/ciphertexts in RAM does not scale.

For large files, design **each chunk as an independent AEAD record**:
1. Split input into bounded-size chunks.
2. Each chunk uses a **unique nonce under the same key**; never reuse nonces just because sequence numbers repeat across files.
3. Bind file ID, chunk index, version, and final-chunk flag into AAD.
4. Write the chunk's ciphertext/tag along with necessary metadata.
5. When decrypting, verify each chunk's tag before emitting authenticated data.
6. Use an authenticated manifest/total chunk count/total length to detect missing, duplicated, reordered, or truncated chunks.

You can derive nonces from a unique per-file/per-session nonce prefix plus a chunk counter, provided the prefix is allocated uniquely per key and the counter never resets. This is **protocol design**, not just concatenating bytes for convenience; collisions, resume, and retries must be reviewed. The sequence/index in AAD detects chunks placed in the wrong position.

Do not emit plaintext from `Cipher.update` to the final destination file before verifying the chunk's final tag. Use temporary staging and commit the chunk after `doFinal` succeeds. If whole-file atomicity is required, also verify the manifest and all chunks before marking the file complete.

## 12. Replay, Ordering, and Application Context

GCM authenticates the integrity of **a single message**; it does not guarantee that the message is fresh or delivered in order. An attacker can record a valid envelope and send it again; the tag will still verify.

If replay protection is required:
- Bind a message ID/sequence number/epoch into AAD;
- Check used sequences/IDs in a store with proper synchronization and retention;
- Validate expiry or session context;
- Update replay state within the same business transaction;
- Do not rely on timestamps alone if clock skew can be manipulated.

AAD only ensures the sequence field cannot be modified undetected; **the application must still reject already-processed sequences**. A valid tag does not replace business-level deduplication.

## 13. Key Management in Production

### 13.1. Key Generation and Storage

Use `KeyGenerator`/KMS to generate random keys; do not pick predictable strings. Keys need a clear identifier and algorithm/length, least-privilege access control, rotation/revocation/backup policies, auditing, and rules against exporting raw keys when KMS can encrypt/decrypt directly.

### 13.2. A Password Is Not a Key

If an application must use a user-entered password, do not take the password bytes directly as an AES key. Use password-based key derivation with a random salt and an evaluated work factor; store the salt/parameters alongside the ciphertext. When possible, use dedicated secret/credential management mechanisms.

### 13.3. Key Separation

Do not use a single AES key for unrelated purposes just because "both are secrets." Use separate keys per purpose/protocol or a KDF with context separation according to standard design. AAD can bind key ID/purpose to prevent record confusion, but it does not replace key separation.

## 14. Limits and How to Test

| Test | Expected Result |
| --- | --- |
| Encrypt then decrypt with same key/nonce/AAD | Byte-for-byte identical plaintext |
| Flip one bit of ciphertext | Authentication fails |
| Flip one bit of tag | Authentication fails |
| Modify nonce | Authentication fails |
| Modify AAD (tenant/record/version) | Authentication fails |
| Use a different key | Authentication fails |
| Empty plaintext | Still produces a valid tag and decrypts to empty |
| Binary data containing 0x00 and all byte values | Exact round-trip |
| Multiple encryptions under the same key | Nonce allocator does not repeat |
| Multi-node restart/restore | Counter/nonce namespace does not reset |
| Record from another tenant | AAD context prevents swapping |
| Replayed message | Application-level sequence/ID rejects it |
| Truncated ciphertext | Tag verification fails |
| Key rotation | Old records select the right key; new records use the new key |
| Oversized input | Size limits / streaming policy enforced |

In compliance-sensitive systems, use official test vectors and verify that the provider/module has been appropriately validated. A successful round-trip demo **does not prove** FIPS compliance, cluster-wide nonce safety, or proper key management.

## 15. Java 8 and Version Choices

The components in the hands-on program have been available since Java 8: `Cipher` and `AES/GCM/NoPadding`; `GCMParameterSpec`; `AEADBadTagException`; `KeyGenerator`, `SecretKey`, `SecureRandom`; `StandardCharsets.UTF_8`.

No external cryptographic library is needed for the basic example. In production, you can use an approved KMS/secret manager/provider to manage keys; that is supporting infrastructure and does not change GCM's AEAD contract.

AES-GCM is a current mode, but requirements on tag length, IV construction, key size, usage limits, and provider validation depend on the deployment standard/profile. Do not copy old configurations just because the code still compiles; check the JDK/provider and security profile your organization requires.

## 16. Official Current Documentation

- [Oracle Java SE 26 — Cipher](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/javax/crypto/Cipher.html): transformations, AEAD, AAD ordering, tag appending/verification, and `AEADBadTagException`.
- [Oracle Java SE 26 — GCMParameterSpec](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/javax/crypto/spec/GCMParameterSpec.html): IV and authentication tag length in bits.
- [Oracle Java SE 8 — Cipher](https://docs.oracle.com/javase/8/docs/api/javax/crypto/Cipher.html): AES-GCM, AAD, and the requirement not to repeat an IV with the same key in Java 8.
- [Oracle Java SE 8 — AEADBadTagException](https://docs.oracle.com/javase/8/docs/api/javax/crypto/AEADBadTagException.html): exception thrown when tag verification fails.
- [Oracle Java 8 JCA Reference Guide — AES with GCM](https://docs.oracle.com/javase/8/docs/technotes/guides/security/crypto/CryptoSpec.html): GCM encrypt/decrypt examples and AAD/IV rules.
- [NIST SP 800-38D — GCM and GMAC](https://csrc.nist.gov/pubs/sp/800/38/d/final): GCM specification, IV uniqueness, and AEAD; the NIST page currently notes the publication is under revision.
- [NIST — Decision to revise SP 800-38D](https://www.nist.gov/news-events/news/2024/03/nist-revise-special-publication-800-38d-galoiscounter-mode-gcm-and-gmac): planned updates to tag/IV and references.
- [NIST FIPS 140-3 Implementation Guidance, C.H](https://csrc.nist.gov/csrc/media/Projects/cryptographic-module-validation-program/documents/fips%20140-3/FIPS%20140-3%20IG.pdf): current guidance on key/IV uniqueness for validation.

**Takeaway:** AES-GCM provides confidentiality and authentication in a single AEAD operation. Choose `AES/GCM/NoPadding`, securely managed keys, a 96-bit nonce **never repeated under the same key**, a 128-bit tag, and canonical AAD. Only use plaintext after `doFinal` successfully verifies the tag. Treat key lifecycle, replay protection, multi-node nonce allocation, and storage format as parts of the same security design.
