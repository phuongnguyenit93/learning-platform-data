# Cipher, Keys, Nonces, and Additional Authenticated Data (AAD) in Java 8+

## 1. The Problem: Securing Data with Authenticated Encryption

An application must protect sensitive records at rest or in transit across an intermediary layer. Simply hiding the content **is not enough**: the receiver also needs to detect whether the data or associated metadata has been modified.

The current approach in Java is to use **AEAD (Authenticated Encryption with Associated Data)**. A common choice, supported by Java Standard Names, is **AES/GCM/NoPadding** with **javax.crypto.Cipher**:

- **AES** is a symmetric encryption algorithm using the same secret key for encryption and decryption.
- **GCM** is a mode providing content secrecy (**confidentiality**) and integrity/authenticity verification (**integrity/authenticity**) via an **authentication tag**.
- **Nonce/IV** is a value unique per encryption operation under the same key; it is not secret and must not be reused with the same key.
- **AAD (Additional Authenticated Data)** is additional data authenticated alongside the ciphertext but **not encrypted**.
- **Cipher** is the object performing encryption/decryption, configured with algorithm, mode, key, nonce, and AAD.

A successful operation looks like:

~~~text
Plaintext + Secret key + Unique nonce + AAD
            |
       AES-GCM encrypt
            v
    Ciphertext || Authentication tag
            |
Decryption using same key, nonce, AAD
            v
     Plaintext or authentication error
~~~

**Goal of this lesson:** learn how to properly use `Cipher`/`SecretKey`/`GCMParameterSpec`/`updateAAD`/`doFinal`, design packet formats, avoid nonce reuse, handle `AEADBadTagException`, and distinguish authentication from capabilities GCM **does not provide automatically** (replay protection, authorization, key lifecycle).

Only use APIs still supported in current Java SE. ECB, DES, unauthenticated encryption, or ad-hoc custom cryptographic constructions are not recommended for new designs.

## 2. Key, Nonce, AAD, and Tag Have Distinct Roles

| Component | Keep Secret? | Must Match on Decrypt? | Purpose |
| --- | --- | --- | --- |
| **AES key** | **Yes** | Yes | Central secret for both encryption and decryption |
| **GCM Nonce/IV** | No | Yes, the nonce belonging to that ciphertext | Ensures uniqueness across encryptions under the same key |
| **AAD** | **Not kept confidential by GCM** | Yes, exact byte sequence | Binds metadata/context to the ciphertext |
| **Plaintext** | Yes if confidentiality is needed | Recovered after authentication | Original sensitive content |
| **Ciphertext** | Does not need to be secret | Yes | Encrypted content |
| **Authentication tag** | Does not need to be secret | Yes, must be valid | Verifies ciphertext, AAD, and data bound to key/nonce |

**Two separate requirements:**

- **Keep the key secret:** anyone holding the key can decrypt and forge valid ciphertexts/tags.
- **Never reuse a key–nonce pair:** even if the key is not leaked, reusing a nonce with the same key under GCM can severely break cryptographic guarantees.

Do not use a password string or an ordinary timestamp as an AES key by arbitrarily slicing bytes. Do not generate nonces using **System.currentTimeMillis()**, usernames, predictable IDs, or an unsynchronized counter.

**AAD does not hide information.** If AAD contains a tenant ID, data type, or header, intermediaries can read it if the system transmits AAD in plaintext. **Do not put secrets in AAD** just because it is authenticated.

## 3. Java Cipher and Explicit Transformation Names

In JCA/JCE:

~~~java
Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
~~~

This is a transformation composed of **algorithm/mode/padding**. Specify all three components to avoid relying on default provider configuration.

**Do not write `Cipher.getInstance("AES")` and assume it means AES-GCM.** Some providers may pick a different default mode, including modes that provide no authentication tag. New code must choose the transformation explicitly.

**NoPadding does not mean the data is insecure.** In AES-GCM, this is the standard transformation name; GCM can encrypt inputs of arbitrary length without CBC-style block padding. The authentication tag is still generated and verified.

`Cipher` is stateful (mode, key, IV, AAD, processed data); **do not share the same `Cipher` instance across threads**. Create one instance per independent operation or manage its lifecycle strictly. Reusing an instance after `doFinal` has mode/implementation-specific restrictions; with GCM, do not expect an automatic reset to encrypt again with the same key/nonce.

**Safe pattern:** for each encryption, generate a fresh nonce, initialize `Cipher` with that nonce, supply AAD, call `doFinal`, and store/transmit the nonce alongside the result.

## 4. Choosing AES-256 or AES-128?

AES supports 128-, 192-, and 256-bit keys. For modern Java applications, **AES-256-GCM** is a popular strong choice; **AES-128-GCM** is also a widely used protection level when aligned with security policy.

Do not construct keys from literal strings. Use **KeyGenerator** and **SecureRandom**:

~~~java
SecureRandom random = new SecureRandom();
KeyGenerator generator = KeyGenerator.getInstance("AES");
generator.init(256, random);
SecretKey key = generator.generateKey();
~~~

This is an in-method snippet requiring imports for `java.security.SecureRandom`, `javax.crypto.KeyGenerator`, and `javax.crypto.SecretKey`.

**The Java 17+ version in this lesson uses AES-256. The Java 8 version uses AES-128** so it runs easily even on older JDK 8 environments that used to have key-length policy restrictions. Today, actual limits and capabilities must be verified against the deployed provider/JDK; do not assume every older JDK 8 supports AES-256 identically to newer JDKs.

**SecretKey** must be generated, stored, provisioned, revoked, and rotated according to application rules. Examples only generate random keys in RAM for testing; that is **not a durable key management pattern**. If you want to decrypt data after a process restarts, the key must be protected and recoverable.

## 5. SecureRandom Provides Entropy; Do Not Use Random for Keys/Nonces

**java.security.SecureRandom** is the current API for generating unpredictable bytes for cryptographic purposes:

~~~java
byte[] nonce = new byte[12];
SecureRandom random = new SecureRandom();
random.nextBytes(nonce);
~~~

**Do not use `java.util.Random`, `Math.random`, or `UUID.randomUUID().toString().getBytes(...)` as an undesigned substitute** for a 96-bit GCM nonce. UUIDs have their own format and representation; do not slice bytes from a UUID string and treat it as meeting the nonce contract.

**A random nonce does not equate to an absolute guarantee of zero collisions.** With 96-bit nonces generated from a good RNG, collision risk grows as the number of ciphertexts under the same key increases. A multi-instance, high-volume, or long-lived-key system needs **per-key encryption limits, nonce partition tracking, and a key rotation strategy** following an evaluated cryptographic policy.

In some protocols, nonces are designed using a durably allocated counter coordinated across writers. When using a counter, the top requirement is **never repeating values after restarts or across multiple machines**; do not design a counter without solving concurrency and crash recovery.

**Do not retry an encryption with the same key+nonce** even if an application request times out and you are unsure whether the previous write succeeded. Retry decisions and protocol formats must preserve key–nonce uniqueness.

## 6. Why a 96-Bit Nonce and 128-Bit Tag?

For GCM, the standard configuration is:

- Nonce/IV length **12 bytes = 96 bits**.
- Authentication tag length **16 bytes = 128 bits**.

Java represents these parameters with:

~~~java
int tagBits = 128;
byte[] nonce = new byte[12];
random.nextBytes(nonce);
GCMParameterSpec spec = new GCMParameterSpec(tagBits, nonce);
~~~

**`GCMParameterSpec` takes the tag length in bits**, not bytes. Writing `new GCMParameterSpec(16, nonce)` is not equivalent to a 128-bit tag. Providers may reject unsupported `tLen` values.

**A 12-byte nonce is the standard and convenient choice for GCM**, but **the security crux is nonce uniqueness per key**, not merely being 12 bytes long.

**A 128-bit tag** avoids unnecessarily lowering authentication strength; truncating the tag too short must be justified within an explicitly designed/reviewed protocol, not merely to shave a few bytes off the payload.

The nonce must be retained for decryption; it can appear in plaintext inside the packet. **Do not confuse a nonce with a secret key, and do not use a nonce as a key-derivation salt without a proper KDF/protocol.**

## 7. Initializing Cipher Properly

Encryption:

~~~java
Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
cipher.init(
        Cipher.ENCRYPT_MODE,
        key,
        new GCMParameterSpec(128, nonce));
~~~

Decryption:

~~~java
Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
cipher.init(
        Cipher.DECRYPT_MODE,
        key,
        new GCMParameterSpec(128, nonceFromMessage));
~~~

These are two illustrative **in-method** snippets with the corresponding key and nonce. A decryption session must take the **nonce of that specific ciphertext**, never generate a new nonce.

**`Cipher.ENCRYPT_MODE`** and **`Cipher.DECRYPT_MODE`** are distinct modes and cannot be swapped. **A valid `SecretKey` of the right algorithm and size** must be available at both ends.

**Do not call `Cipher.init(ENCRYPT_MODE, key)` and forget to persist the IV.** A provider may auto-generate an IV in some cases, but if the packet format does not save that IV, the receiver cannot decrypt reliably. For a transparent design, generate a fresh nonce explicitly with `SecureRandom` and pass `GCMParameterSpec` explicitly.

Every encryption of a new message needs a **new nonce**, even when the plaintext and AAD are identical to the previous one.

## 8. AAD: Authenticating Metadata Without Encrypting It

Suppose a record belongs to **tenant=blue** and **type=note**. The application wants to prevent an attacker from taking one tenant's ciphertext and attaching it to another tenant.

Contextual information can be authenticated:

~~~java
byte[] aad = "tenant=blue|type=note"
        .getBytes(StandardCharsets.UTF_8);
cipher.updateAAD(aad);
byte[] ciphertextAndTag = cipher.doFinal(plaintext);
~~~

When decrypting, **those exact AAD bytes** must be supplied before `doFinal`. If a different tenant is used, tag verification fails (`AEADBadTagException`).

**AAD is NOT encrypted.** If AAD is stored outside the ciphertext packet, every party that needs to read/decrypt must know or reconstruct it accurately. If it is sent alongside the ciphertext, observers can read AAD; therefore, do not put secrets in AAD.

**Do not confuse AAD with plaintext.** Metadata that must remain confidential belongs in the plaintext before encryption, not in the clear inside AAD.

**AAD helps bind context** but does not itself decide which user is allowed to view which tenant. Authorization, identity verification, and tenant↔key mapping remain separate application responsibilities.

## 9. Calling `updateAAD` Before `update`/`doFinal` Is Mandatory

Per the `Cipher` API and JCA guide, all AAD for GCM must be supplied **before processing ciphertext/plaintext** via `update` or `doFinal`:

~~~java
cipher.init(Cipher.ENCRYPT_MODE, key,
        new GCMParameterSpec(128, nonce));
cipher.updateAAD(headerBytes);
cipher.updateAAD(contextBytes);
byte[] ciphertextAndTag = cipher.doFinal(plaintext);
~~~

Do not write:

~~~java
cipher.update(plaintext);
// Wrong order in GCM: do not call updateAAD here.
// cipher.updateAAD(contextBytes);
~~~

If the API is uninitialized, has transitioned to the wrong state, or receives AAD after data processing has begun, **`IllegalStateException`** may be thrown per the `Cipher`/provider contract.

**Do not rely on `updateAAD` "appearing to work" out of order on a particular provider.** When there are multiple AAD parts, `updateAAD` can be called multiple times **before `update`/`doFinal`**, provided all parties combine them into the **exact same byte sequence in the exact same order**.

**Party A and Party B encoding AAD into different bytes is equivalent to wrong AAD.** Java strings that look identical can differ in encoding, normalization, or field concatenation, producing different AAD bytes and causing decryption to fail.

## 10. Canonical Encoding of AAD and Preventing Context Confusion

The pattern:

~~~text
tenant=blue|type=note
~~~

is easy to learn, but **is only safe when values have a well-constrained character set and a defined encoding**. If `tenant` or `type` allows the delimiter character, `"a|b"`-style concatenation can become ambiguous across different field pairs.

In a production protocol, define:

1. The list of AAD fields (version, tenant ID, record ID, content type...).
2. Fixed field order and names.
3. Encoding, usually **UTF-8**, with explicit normalization/byte-conversion rules.
4. Lengths via length prefixes, schema-based binary encoding, or tested canonical serialization.
5. Handling of null/missing fields and versioning.
6. Length bounds, avoiding accepting unboundedly large AAD from clients.
7. How AAD is cross-checked against **trusted context** (logged-in user's tenant, validated route's record ID).

**An attacker can send both ciphertext and AAD from another tenant**, and the tag may still verify if both belong to a valid pair under a key the attacker is permitted to submit against. Therefore, the application must compare AAD's tenant against the authenticated tenant itself, rather than treating the tag as an authorization mechanism.

**Header version/key ID should also be included in AAD.** The Java 17 example authenticates the version byte alongside AAD, preventing undetected tampering with the header by design.

## 11. `doFinal` Returns Ciphertext Together with the Authentication Tag

After supplying key, nonce, and AAD:

~~~java
byte[] encryptedAndTag = cipher.doFinal(plaintext);
~~~

In GCM with Java `Cipher`, **the tag is appended to the output ciphertext on encryption**, and verified on decryption. If plaintext is **n bytes** long and the tag is 16 bytes, the returned array typically has length **n + 16 bytes**.

**Do not truncate the trailing 16 bytes** when persisting/copying the payload. Without the tag, the receiver cannot authenticate the ciphertext.

**Decryption also uses `doFinal` after supplying the same key, nonce, and AAD**:

~~~java
Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
cipher.init(Cipher.DECRYPT_MODE, key,
        new GCMParameterSpec(128, nonce));
cipher.updateAAD(aad);
byte[] plaintext = cipher.doFinal(encryptedAndTag);
~~~

If the tag does not match, `doFinal` throws **`AEADBadTagException`** (a subtype of `BadPaddingException` in the API). This can result from **wrong key, wrong nonce, wrong AAD, modified/truncated ciphertext or tag, or corrupted data**.

**Do not use decrypted results before authentication succeeds.** If very large streaming is needed, you must select a separately evaluated chunked-AEAD design and release chunk plaintext only after proper authentication. The examples in this lesson use single-shot `doFinal` to avoid exposing unauthenticated data.

## 12. Packet Format: Storing Version, Nonce, and Ciphertext/Tag

`Cipher` **does not itself define a portable file format across services**. You must specify byte layout, decoding, versioning, algorithm, nonce/tag lengths, AAD, and key references.

A minimal versioned example:

~~~text
[1 byte version=1]
[12 byte nonce]
[N byte ciphertext]
[16 byte authentication tag]
~~~

For an n-byte plaintext input, this packet totals **1 + 12 + n + 16 = n + 29 bytes**. For empty plaintext, version, nonce, and tag are still required, so the packet is **29 bytes**.

**Do not put the secret key into the packet.** In multi-key systems, you can include a **non-sensitive key ID** and bind that key ID into AAD; the key ID is solely for KMS/keystore lookup, not the key itself. If header fields are added, update the schema version, parser, authentication, and minimum length.

**The nonce is stored in plaintext** because the receiver needs it. AAD may be stored in separate metadata, reconstructed from context, or sent unencrypted alongside the packet. The Java 17 example below **does not serialize AAD into the packet**: the caller supplies the same AAD on encrypt and decrypt.

**Do not decode Base64 as arbitrary UTF-8 text and manually concatenate fields.** If transporting inside JSON, Base64-encode the entire byte packet and send it as a text string; upon receipt, Base64-decode and validate minimum size/version before decrypting.

## 13. Complete Java 17 Program: AEAD Envelope and Tampering Tests

This is a standalone program using **Java 17+**, requiring no external libraries. Each encryption generates a **fresh random nonce**. AAD consists of the version byte and context. On decryption, the program reads version/nonce from the packet, supplies AAD before `doFinal`, and verifies the tag.

**Filename: `AesGcmEnvelopeDemo.java`.**

~~~java
import java.nio.charset.StandardCharsets;
import java.security.SecureRandom;
import java.util.Arrays;
import javax.crypto.AEADBadTagException;
import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

public class AesGcmEnvelopeDemo {
    private static final byte VERSION = 1;
    private static final int NONCE_BYTES = 12;
    private static final int TAG_BITS = 128;
    private static final int TAG_BYTES = TAG_BITS / 8;
    private static final SecureRandom RANDOM = new SecureRandom();

    static SecretKey newKey() throws Exception {
        KeyGenerator generator = KeyGenerator.getInstance("AES");
        generator.init(256, RANDOM);
        return generator.generateKey();
    }

    static byte[] encrypt(SecretKey key, byte[] plaintext, byte[] context)
            throws Exception {
        byte[] nonce = new byte[NONCE_BYTES];
        RANDOM.nextBytes(nonce);

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.ENCRYPT_MODE, key,
                new GCMParameterSpec(TAG_BITS, nonce));
        cipher.updateAAD(new byte[] {VERSION});
        cipher.updateAAD(context);
        byte[] encryptedAndTag = cipher.doFinal(plaintext);

        byte[] envelope = new byte[1 + NONCE_BYTES + encryptedAndTag.length];
        envelope[0] = VERSION;
        System.arraycopy(nonce, 0, envelope, 1, NONCE_BYTES);
        System.arraycopy(encryptedAndTag, 0, envelope, 1 + NONCE_BYTES,
                encryptedAndTag.length);
        return envelope;
    }

    static byte[] decrypt(SecretKey key, byte[] envelope, byte[] context)
            throws Exception {
        if (envelope.length < 1 + NONCE_BYTES + TAG_BYTES) {
            throw new IllegalArgumentException("invalid envelope length");
        }
        byte version = envelope[0];
        if (version != VERSION) {
            throw new IllegalArgumentException("unsupported version");
        }

        byte[] nonce = Arrays.copyOfRange(envelope, 1, 1 + NONCE_BYTES);
        byte[] encryptedAndTag = Arrays.copyOfRange(
                envelope, 1 + NONCE_BYTES, envelope.length);
        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.DECRYPT_MODE, key,
                new GCMParameterSpec(TAG_BITS, nonce));
        cipher.updateAAD(new byte[] {version});
        cipher.updateAAD(context);
        return cipher.doFinal(encryptedAndTag);
    }

    @FunctionalInterface
    interface Attempt { void run() throws Exception; }

    static void expectInvalidTag(String label, Attempt attempt)
            throws Exception {
        try {
            attempt.run();
            throw new AssertionError("expected AEADBadTagException: " + label);
        } catch (AEADBadTagException expected) {
            System.out.println(label + ": rejected");
        }
    }

    public static void main(String[] args) throws Exception {
        SecretKey key = newKey();
        byte[] aad = "tenant=blue|type=note".getBytes(StandardCharsets.UTF_8);
        byte[] text = "Xin chao, Java AES-GCM!".getBytes(StandardCharsets.UTF_8);

        byte[] packet = encrypt(key, text, aad);
        byte[] plaintext = decrypt(key, packet, aad);
        System.out.println("round trip: " + Arrays.equals(text, plaintext));
        System.out.println("nonce bytes: " + NONCE_BYTES);
        System.out.println("tag bytes: " + TAG_BYTES);
        System.out.println("envelope length valid: " +
                (packet.length == 1 + NONCE_BYTES + text.length + TAG_BYTES));
        System.out.println("AAD visible in packet: " +
                (new String(packet, StandardCharsets.ISO_8859_1)
                        .contains("tenant=blue")));

        byte[] tamperedCiphertext = packet.clone();
        tamperedCiphertext[1 + NONCE_BYTES] ^= 1;
        expectInvalidTag("ciphertext tampering", () ->
                decrypt(key, tamperedCiphertext, aad));

        byte[] tamperedTag = packet.clone();
        tamperedTag[tamperedTag.length - 1] ^= 1;
        expectInvalidTag("tag tampering", () ->
                decrypt(key, tamperedTag, aad));

        byte[] tamperedNonce = packet.clone();
        tamperedNonce[1] ^= 1;
        expectInvalidTag("nonce tampering", () ->
                decrypt(key, tamperedNonce, aad));

        expectInvalidTag("wrong AAD", () ->
                decrypt(key, packet,
                        "tenant=red|type=note".getBytes(StandardCharsets.UTF_8)));

        SecretKey otherKey = newKey();
        expectInvalidTag("wrong key", () -> decrypt(otherKey, packet, aad));

        byte[] badVersion = packet.clone();
        badVersion[0] = 2;
        try {
            decrypt(key, badVersion, aad);
            throw new AssertionError("expected invalid version");
        } catch (IllegalArgumentException expected) {
            System.out.println("unsupported version: rejected");
        }

        byte[] empty = encrypt(key, new byte[0], aad);
        System.out.println("empty plaintext packet bytes: " + empty.length);
        System.out.println("empty plaintext decoded bytes: " +
                decrypt(key, empty, aad).length);
    }
}
~~~

Compile and run:

~~~bash
javac AesGcmEnvelopeDemo.java
java AesGcmEnvelopeDemo
~~~

**Observed stdout when compiled with `javac --release 17` and executed on a modern JDK:**

~~~text
round trip: true
nonce bytes: 12
tag bytes: 16
envelope length valid: true
AAD visible in packet: false
ciphertext tampering: rejected
tag tampering: rejected
nonce tampering: rejected
wrong AAD: rejected
wrong key: rejected
unsupported version: rejected
empty plaintext packet bytes: 29
empty plaintext decoded bytes: 0
~~~

**How to read the output:**

- **round trip: true**: with the right key, nonce, and AAD, decryption recovers the plaintext.
- **nonce bytes / tag bytes**: reflects the 96-bit nonce and 128-bit tag configuration.
- **envelope length valid**: the packet holds version+nonce+ciphertext/tag in the constructed format.
- **AAD visible in packet: false** is merely a *single-run illustrative* string check: this code does not serialize AAD context into the packet. **Do not use substring searches in ciphertext as a security test**; AAD is still not encrypted by GCM and will be visible if you actively transmit it externally.
- **ciphertext/tag/nonce tampering: rejected**: modifying one byte causes tag verification to fail.
- **wrong AAD / wrong key: rejected**: the tag no longer validates when context or key changes.
- **unsupported version**: the application rejects an unknown envelope format before calling `Cipher`; valid versions are also included in AAD.
- **empty plaintext**: AEAD still generates a tag and verifies empty data; minimum packet size is 29 bytes.

**Do not assert specific ciphertext/Base64 values**: the nonce is randomly generated on each encryption, so packet bytes differ across runs. The stdout lines above verify behavior without exposing keys or ciphertexts.

## 14. Standalone Java 8 Example: AES-GCM, AAD, and Ciphertext Modification

On Java 8, the `Cipher`, `SecureRandom`, `SecretKey`, `GCMParameterSpec`, and `AEADBadTagException` APIs already exist. The example below uses only Java 8-compatible syntax and APIs, with a randomly generated AES-128 key.

**Filename: `AesGcmJava8Demo.java`.**

~~~java
import java.nio.charset.StandardCharsets;
import java.security.SecureRandom;
import java.util.Arrays;
import javax.crypto.AEADBadTagException;
import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

public class AesGcmJava8Demo {
    private static final int NONCE_SIZE = 12;
    private static final int TAG_BITS = 128;
    private static final SecureRandom RANDOM = new SecureRandom();

    static byte[] encrypt(SecretKey key, byte[] plaintext, byte[] aad)
            throws Exception {
        byte[] nonce = new byte[NONCE_SIZE];
        RANDOM.nextBytes(nonce);
        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.ENCRYPT_MODE, key,
                new GCMParameterSpec(TAG_BITS, nonce));
        cipher.updateAAD(aad);
        byte[] ciphertextTag = cipher.doFinal(plaintext);
        byte[] packet = new byte[NONCE_SIZE + ciphertextTag.length];
        System.arraycopy(nonce, 0, packet, 0, NONCE_SIZE);
        System.arraycopy(ciphertextTag, 0, packet,
                NONCE_SIZE, ciphertextTag.length);
        return packet;
    }

    static byte[] decrypt(SecretKey key, byte[] packet, byte[] aad)
            throws Exception {
        if (packet.length < NONCE_SIZE + TAG_BITS / 8) {
            throw new IllegalArgumentException("invalid encrypted packet");
        }
        byte[] nonce = Arrays.copyOfRange(packet, 0, NONCE_SIZE);
        byte[] ciphertextTag = Arrays.copyOfRange(
                packet, NONCE_SIZE, packet.length);
        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.DECRYPT_MODE, key,
                new GCMParameterSpec(TAG_BITS, nonce));
        cipher.updateAAD(aad);
        return cipher.doFinal(ciphertextTag);
    }

    public static void main(String[] args) throws Exception {
        KeyGenerator generator = KeyGenerator.getInstance("AES");
        generator.init(128, RANDOM);
        SecretKey key = generator.generateKey();
        byte[] aad = "tenant=team-a".getBytes(StandardCharsets.UTF_8);
        byte[] text = "Dữ liệu của tôi".getBytes(StandardCharsets.UTF_8);
        byte[] packet = encrypt(key, text, aad);
        System.out.println("AES key bits: " + (key.getEncoded().length * 8));
        System.out.println("round trip: " +
                Arrays.equals(text, decrypt(key, packet, aad)));
        System.out.println("packet bytes correct: " +
                (packet.length == NONCE_SIZE + text.length + TAG_BITS / 8));

        try {
            decrypt(key, packet,
                    "tenant=team-b".getBytes(StandardCharsets.UTF_8));
            throw new AssertionError("wrong AAD accepted");
        } catch (AEADBadTagException expected) {
            System.out.println("wrong AAD rejected: true");
        }

        byte[] changed = packet.clone();
        changed[NONCE_SIZE] ^= 1;
        try {
            decrypt(key, changed, aad);
            throw new AssertionError("tampered ciphertext accepted");
        } catch (AEADBadTagException expected) {
            System.out.println("modified ciphertext rejected: true");
        }
    }
}
~~~

Compile with a JDK supporting target Java 8:

~~~bash
javac --release 8 AesGcmJava8Demo.java
java AesGcmJava8Demo
~~~

If compiling directly with **JDK 8 itself**, use `javac AesGcmJava8Demo.java` because `--release` is an option in newer `javac` versions.

**Verified stdout when compiled with `--release 8` and executed:**

~~~text
AES key bits: 128
round trip: true
packet bytes correct: true
wrong AAD rejected: true
modified ciphertext rejected: true
~~~

**Why have a separate Java 8 version?** It demonstrates that the GCM/AAD APIs in this lesson have been part of the standard API since Java 8 without needing newer syntax, while being used in a manner compliant with modern security practices. This does not mean every old Java 8 runtime still receives security updates from vendors; production systems should run on an organization-supported JDK/runtime.

## 15. When the Tag Is Wrong: `AEADBadTagException` and Safe Handling

When `Cipher` is in **`DECRYPT_MODE`**, if the tag does not match, `doFinal` throws **`AEADBadTagException`**.

~~~java
try {
    byte[] plaintext = cipher.doFinal(ciphertextAndTag);
    // Use plaintext only after doFinal succeeds.
} catch (AEADBadTagException invalid) {
    // Reject the packet; do not pass unauthenticated data to the caller.
}
~~~

This is an inside-method snippet where `Cipher` has already been initialized for decryption and `updateAAD` has been called if applicable.

**Reasons that commonly lead to a bad tag:**

- Wrong `SecretKey` (for example, using a different key version).
- Wrong nonce/IV.
- Wrong AAD, AAD ordering, encoding, or context.
- Modified, truncated, or corrupted ciphertext.
- Modified authentication tag.
- Mismatched protocol parameters/format.

**Do not return detailed messages to clients distinguishing "wrong key" from "wrong AAD" when that leaks sensitive information.** You can return a generic error like `"invalid encrypted payload"` and record safe metrics/logs for operations. Do not log keys, plaintext, or sensitive raw ciphertext for debugging.

**A valid tag does not prove the sender is a specific identity.** It only indicates the data authenticated under the key used by the receiver. If multiple actors share a key, application-level authentication/authorization and identity binding are still required.

## 16. Never Reuse Key + Nonce Pairs: A Mandatory Condition

GCM has a strict requirement: **the same AES key must never be used with the same nonce in two different encryptions**. Even with different plaintext or different AAD, reuse is a serious design flaw.

**Do not write sample code that intentionally re-encrypts with the same key–nonce pair just to compare ciphertexts.** That does not teach safe GCM usage. Verify nonce uniqueness by reviewing the nonce generation policy, synchronization across writers, and rotation procedures.

Two common approaches:

1. **Random 96-bit nonce** from `SecureRandom`. You must enforce per-key message limits and evaluate collision risk per NIST and workload. Never run indefinitely under a single key.
2. **Partitioned counter-based nonce** (node/epoch/sequence) governed by a carefully designed protocol. You must guarantee no reuse across crashes, backup restores, rollbacks, or scale-out.

**Rotate keys before hitting policy thresholds.** Every key has a lifetime, a maximum encryption count, a rotation mechanism, and a way to access old versions for decryption. There is no universal "one-size-fits-all" threshold based solely on age in days while ignoring encryption count.

If a request is retried after a network error, **do not reuse the key–nonce pair to create a new ciphertext**. If idempotency is needed, store a successfully generated packet alongside the operation ID, or apply an evaluated nonce/commit management protocol.

## 17. Key Lifecycle: Generation, Storage, Identification, Rotation

Demo code generates a `SecretKey` in RAM for testing, but real applications must have **key management**:

- Generate keys with **`KeyGenerator` + `SecureRandom`** or an evaluated key management system.
- Protect keys in an appropriate **KMS/HSM/secret manager/keystore**, restricting access and enabling auditing.
- Never hard-code keys, commit keys to source control, or emit them in telemetry/logs.
- Include a **non-secret key ID/version** to look up the right key during decryption. Bind the key ID into AAD if it affects protocol semantics.
- Apply rotation, old ciphertext handling, policy-based revocation, and secure backup/restore.
- Avoid reusing the same key indiscriminately across multiple purposes; apply **key separation** when multiple protocols/tenants/functions are involved.
- Do not assume "zeroing out `byte[]`" definitely erases secrets from the entire JVM/heap/provider; Java manages memory, so strict key erasure requirements need appropriate design and libraries/providers.

**A password string is not an AES `SecretKey` with suitable entropy.** If the input is a user password, use a salted KDF with evaluated parameters (such as `PBKDF2WithHmacSHA256` in JCA or a dedicated policy-compliant solution), rather than calling **`new SecretKeySpec(password.getBytes(), "AES")`**.

**KDF salts**, **GCM nonces**, and **key IDs** have distinct functions and cannot substitute for one another.

## 18. AAD Does Not Replace Replay Protection or Authorization

GCM guarantees that a packet and AAD **have not been tampered with undetected** under the corresponding key, but **does not know whether a packet has appeared previously**. An attacker can copy **an entire valid ciphertext**, nonce, tag, and AAD verbatim; the tag remains valid.

If the application needs replay protection, additionally design:

- **Record ID / message ID / request nonce** in the protocol and a duplicate-detection store.
- **Sequence number/counter** or timestamp with an appropriate acceptance window.
- Persistent anti-replay state across restarts, if required by the threat model.
- Binding of relevant fields into **canonicalized AAD**, followed by freshness and authorization checks at the application layer.

**An authentication tag is not an access token.** Do not allow reading another tenant's data just because the packet is valid: cross-check the AAD tenant ID against the caller's identity/authorization.

**AEAD encryption does not replace TLS in transit**, does not prevent metadata traffic analysis, does not prevent accidental plaintext logging, and does not protect once an attacker gains access to the key.

## 19. Untrusted Input and Envelope Validation

Before decrypting, input packets may arrive from clients, files, or message queues. Check:

1. Does the packet meet the **minimum length** for version+nonce+tag?
2. Is the **version** supported, and is there a deprecation policy for older versions?
3. Are header/length fields consistent?
4. Is the **algorithm/key ID** in the allowed set and bound into AAD if it affects protocol semantics?
5. Does the packet exceed the application's maximum allowed payload size?
6. Are AAD bytes derived from a trusted context or cross-checked against user permissions?
7. Is input handled safely before allocating large buffers or expensive resources?
8. When authentication fails, does the program **avoid** using partial plaintext and return a consistent error?

**Do not allocate arrays using lengths read directly from an untrusted packet** without bounds checking; prevent memory exhaustion.

**Version checks occur before decryption in the demo.** The header version is also fed into AAD to cryptographically bind the context to a valid version.

**Byte-level note:** Java `String` holds Unicode text, whereas `Cipher` takes **`byte[]`**. Convert plaintext and AAD explicitly using UTF-8, and verify normalization and serialization. Do not assume visually identical strings always yield the same bytes.

## 20. Common Mistakes When Using Cipher/AES-GCM

1. **`Cipher.getInstance("AES")`** instead of an explicit transformation. Risks relying on an incorrect default provider/mode.
2. **Choosing `AES/ECB`** for sensitive data. ECB does not provide authenticated encryption and leaks patterns.
3. **Encrypting with CBC without authentication**, assuming data cannot be altered. New designs should prefer appropriate AEAD modes.
4. **Using the same key and nonce for two encryptions.** Severe violation of GCM requirements.
5. **Deriving nonces from timestamps or `java.util.Random`**, or regenerating a nonce after a restart without managing uniqueness.
6. **Treating the nonce as a secret** and omitting it from storage alongside ciphertext; the receiver loses required decryption parameters.
7. **Embedding the AES key in the packet.** Defeats security completely.
8. **Confusing `GCMParameterSpec(16, nonce)` with a 16-byte tag.** The `tLen` parameter is in bits, so it must be 128.
9. **Calling `updateAAD` after `update`/`doFinal`.** Invalid GCM order.
10. **Assuming AAD is encrypted.** It is only authenticated and can be public.
11. **Failing to supply identical AAD on decryption.** Tag verification will fail.
12. **Ambiguous AAD string concatenation**, allowing sender/receiver byte mismatches or schema collisions.
13. **Discarding the tag when storing ciphertext.** Integrity cannot be verified.
14. **Treating `AEADBadTagException` as ignorable** and returning plaintext anyway. Must reject the packet.
15. **Exposing detailed wrong-key vs wrong-tag errors to clients** when that leaks information.
16. **Sharing a `Cipher` across multiple threads.** `Cipher` is stateful and not thread-safe by general assumption.
17. **Reusing a `Cipher` after `doFinal` with an old nonce.** A fresh `Cipher`/nonce is needed for a new encryption.
18. **Using raw password bytes as an AES key.** Lacks a KDF and entropy control.
19. **Never rotating keys or limiting ciphertexts per key.** A random 96-bit nonce is not an unlimited ticket.
20. **Lacking a key ID or old-version decryption policy.** Key rotation renders old data unreadable.
21. **Assuming AEAD authenticates user identity or prevents replay.** Separate identity/ACL/sequence mechanisms are required.
22. **Treating Base64 as security encryption.** Base64 only represents bytes as text.
23. **Not bounding packet/AAD size.** Untrusted payloads can cause denial of service.
24. **Logging plaintext, AES keys, or nonce+key together** in debug logs or exception traces. Nonces can be public, but keys must remain secret.
25. **Writing an ad-hoc binary protocol without versioning/cross-testing.** Byte order, field lengths, AAD schema, and versioned test vectors must be specified.

## 21. Test Matrix for AEAD Functionality

| Test Case | Modified Input | Expected Result |
| --- | --- | --- |
| Round-trip | None | Decrypted plaintext matches original plaintext |
| Modify ciphertext | One byte in ciphertext | `AEADBadTagException` |
| Modify tag | One byte in tag | `AEADBadTagException` |
| Modify nonce | One byte of nonce | `AEADBadTagException` for that packet |
| Wrong AAD | Different tenant/type | `AEADBadTagException` |
| Wrong key | Another random key | `AEADBadTagException` |
| Unsupported version | Different version byte | Rejected by parser |
| Empty plaintext | 0 bytes of content | Packet still has tag and decrypts to 0 bytes |
| UTF-8 plaintext | Unicode text | Round-trip preserves exact bytes |
| Truncated packet | Missing header/tag | Rejected by parser before `Cipher` |
| Multiple messages | Multiple encryptions under same key | Distinct nonces allocated and per-key usage limits enforced |
| Crash/restart | Nonce manager restarts | No key+nonce repetition |
| Wrong context | AAD from another context | Plaintext not released |
| Tampered metadata | Header/key ID/tenant modified | Bound into AAD and detected or format-rejected |
| Replay | Re-sending a valid packet | Anti-replay layer detects per policy; standalone GCM does not |
| Scale-out | Two nodes encrypting concurrently | System-wide coordinated nonce uniqueness |
| Rotation | Key changes version | Old data read with appropriate key version per policy |

**Do not assert fixed ciphertext when nonces are randomly generated.** Primary tests should verify round-trip, tag authentication, tamper rejection, and packet format. To test a nonce manager, inject an interface supplying controlled nonces and assert zero duplicates within policy bounds; do not turn a unit test into a mathematical proof that an RNG never collides.

**Do not test security by checking whether plaintext or AAD strings appear in the ciphertext.** A single random sample does not prove cryptographic security; rely on algorithm contracts, configuration, threat modeling, and tamper testing.

## 22. Streaming/Large Files Implementation: Never Release Unauthenticated Plaintext

This lesson's examples use `doFinal(byte[])` for an in-RAM message. When handling large files, several issues arise:

- A ciphertext+tag is authenticated **after processing the data**; never release unauthenticated decrypted content to end consumers.
- Some streaming APIs may return partial decrypted chunks before the final tag is verified; the application must not publish or commit plaintext prior to authentication.
- Large data requires respecting GCM message size limits and NIST nonce/key policies rather than streaming infinitely inside a single message.
- For efficient streaming, use an **independently encrypted/authenticated chunked format**, where each chunk has an explicit key/nonce/sequence/AAD and prevents reordering/truncation/replay by evaluated design.

**Do not implement chunked-GCM yourself by repeating the same nonce across chunks** or merely tweaking positions arbitrarily without an analyzed protocol. For large-scale sensitive data, use a trusted library/format with proper documentation and interoperability.

**Do not mix AES-GCM with arbitrary GZIP/padding when sensitive data and attacker-controlled text share a size-leaking channel** without evaluating side channels. Length privacy, traffic patterns, and metadata are concerns beyond AEAD itself.

## 23. Error Categorization: Parsing, Crypto Setup, Authentication, Domain

Applications should classify issues at the proper layer:

| Layer | Example Error | Policy |
| --- | --- | --- |
| Format | Envelope too short, unsupported version | Reject before decrypting, enforce memory bounds |
| Configuration | Missing transformation/provider or wrong key size | Fail fast, never fall back to weak algorithms |
| Parameters | Invalid nonce/tag spec | Fix configuration/protocol, do not guess arbitrarily |
| Authentication | `AEADBadTagException` | Reject, do not release plaintext |
| Domain | Tenant record unauthorized | Block via authorization, do not rely on tag |
| Replay | Old packet re-sent verbatim | Block via anti-replay/idempotency |
| Storage | Cannot fetch key from KMS | Do not generate a new key and pretend to decrypt old data |

**Wrong key, wrong nonce, and wrong AAD all typically surface as a tag mismatch**; do not infer a single exact cause from `AEADBadTagException` alone. For debugging, check key version, payload parameters, and secure server-side logging without exposing secrets.

**Never use unauthenticated fallbacks** such as trying ECB/CBC decryption when GCM fails. That creates a downgrade path weakening security policy.

## 24. Practice Exercises with Answers

**1.** Does AES-GCM encrypt AAD? — **No**. AAD is authenticated, not hidden.

**2.** Is a nonce an AES key? — **No**. The key is secret; the nonce is a parameter that must be unique for every encryption under the same key.

**3.** Given the same key, plaintext, and AAD, can you reuse the same nonce for a second encryption? — **No**, strictly avoid key–nonce reuse.

**4.** What does `GCMParameterSpec(128, nonce)` mean? — **A 128-bit tag**, paired with the nonce/IV; 128 is not the byte count.

**5.** How many bits is a 12-byte nonce? — **96 bits**.

**6.** Does `Cipher.getInstance("AES")` guarantee GCM is used? — **No**. You must specify `"AES/GCM/NoPadding"`.

**7.** When supplying AAD, call it before or after `doFinal`? — **Before both `update` and `doFinal`**.

**8.** What typically happens when decrypting with the wrong AAD? — **`AEADBadTagException`**; no plaintext is returned.

**9.** If you lose the nonce but keep ciphertext/tag and key, can you still decrypt properly? — **No, you lack the required parameters to decrypt.** You must persist each packet's nonce.

**10.** Can a packet store the nonce in plaintext? — **Yes**, the nonce is not a secret.

**11.** Can you store the AES key alongside the ciphertext for convenient decryption? — **No**. Keys must be protected separately.

**12.** Does an authentication tag identify exactly who sent the packet? — **No**; it authenticates possession of the key, not user identity.

**13.** Does re-sending an intact valid packet get detected automatically as replay by GCM? — **No**. Anti-replay belongs in a separate layer.

**14.** If two writers on different machines encrypt under the same key, what is the nonce requirement? — **No collisions across all writers**, including across restarts or scale-out.

**15.** Why avoid `String.getBytes()` without specifying a charset? — The platform default encoding may differ from the protocol; use **`StandardCharsets.UTF_8`**.

**16.** Why does AAD need canonical serialization? — Both sides must produce exact identical bytes and avoid ambiguous metadata concatenation.

**17.** Can `updateAAD` be called after `cipher.update(plaintext)`? — **No**, GCM ordering prohibits it.

**18.** If the tag fails but the application already streamed partial plaintext to the client, what is that? — **A security design flaw**; never release unauthenticated data.

**19.** Is AES-128 automatically obsolete just because AES-256 exists? — **No**. Both are standard choices depending on requirements; use keys with proper entropy and proper nonces.

**20.** If an application needs a password-derived key, can it use UTF-8 password bytes directly as the AES key? — **No**; a KDF with salt and evaluated parameters is required.

## 25. Production Checklist: Before Releasing an Encryption API

- **Transformation:** use `AES/GCM/NoPadding` or a standard AEAD supported by the product and provider; do not depend on default modes.
- **Key:** generated with sufficient entropy, stored in a proper key management system; never hard-coded, never logged, with key rotation and key ID.
- **Nonce:** standard length/structure; unique across all encryptions under the same key; enforced quota, collision avoidance, and restart/scale-out policy.
- **Tag:** 128-bit if aligned with policy; serialized completely and verified at `doFinal`.
- **AAD:** clearly defined fields, encoding, version, canonicalization, size limits, trusted context; supplied before `update`/`doFinal`.
- **Envelope:** fixed byte format for version/nonce/ciphertext/tag, size bounds, no confusion between key and key ID; security-relevant metadata authenticated.
- **Key separation:** never reuse the same key for unevaluated distinct purposes; bind tenant, record, version, and protocol context.
- **Errors:** reject `AEADBadTagException`, never return unauthenticated plaintext, external messages reveal no secrets.
- **Threading:** never share `Cipher` instances across threads; each message encryption is a fresh operation with a fresh nonce.
- **Replay/authorization:** verify identity, permissions, and duplicates/sequences separately; do not mistake an authentication tag for proof of all of these.
- **Testing:** round-trip, ciphertext/tag/nonce/AAD/key tampering, versioning, empty input, Unicode, limits, concurrency, and key rotation.
- **Logging/ops:** never expose keys/plaintext; track metrics for tag mismatches, invalid formats, unavailable keys, and per-key encryption counts to drive rotation.
- **Dependencies:** keep JDK and crypto providers updated and supported; never fall back to weak configurations when the desired algorithm is unavailable.

## 26. Official Documentation and Conclusion

**Oracle Java SE 26 documentation (still-supported APIs):**

- **Cipher** — `AES/GCM/NoPadding`, `updateAAD` before `update`/`doFinal`, tag appended/verified, nonce reuse, and `AEADBadTagException`: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/javax/crypto/Cipher.html
- **GCMParameterSpec** — tag length `tLen` in bits and nonce/IV: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/javax/crypto/spec/GCMParameterSpec.html
- **AEADBadTagException** — AEAD authentication error: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/javax/crypto/AEADBadTagException.html
- **KeyGenerator** — generating a `SecretKey` with appropriate size and entropy source: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/javax/crypto/KeyGenerator.html
- **SecureRandom** — RNG for security: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/security/SecureRandom.html
- **Java Cryptography Architecture Reference Guide** — AES-GCM with AAD examples, rule to change IV between encryptions: https://docs.oracle.com/en/java/javase/26/security/java-cryptography-architecture-jca-reference-guide.html
- **Oracle JCA Guide for Java 8** — AES-GCM/AAD support and requirement not to reuse key–IV: https://docs.oracle.com/javase/8/docs/technotes/guides/security/crypto/CryptoSpec.html

**NIST SP 800-38D on GCM:** https://csrc.nist.gov/pubs/sp/800/38/d/final . This is the foundational specification for GCM, emphasizing IV/nonce uniqueness and usage-limit constraints; consult NIST revision notices/updates when designing new systems.

**Verification level of this lesson:** both `AesGcmEnvelopeDemo` on Java 17 and `AesGcmJava8Demo` with `javac --release 8` compiled and ran successfully. The Java 17 program tested round-trip, ciphertext/tag/nonce tampering, wrong AAD, wrong key, versioning, and empty plaintext; the Java 8 program confirmed round-trip, AAD mismatch, and tamper rejection. These results verify actual JDK `Cipher` API behavior, **not** a complete KMS, multi-node protocol, or production application.

**Core knowledge takeaway:** **the key must remain secret**, **the nonce must be unique per key**, **AAD is authenticated but not encrypted**, and **the tag must be preserved and verified**. Release authenticated data only after `Cipher.doFinal` in decrypt mode succeeds. Combine these practices with key management, authorization, and anti-replay to build a genuinely secure system.
