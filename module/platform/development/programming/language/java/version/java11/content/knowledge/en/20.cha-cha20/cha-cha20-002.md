# ChaCha20-Poly1305 and Authenticated Encryption (Java 11)

**ChaCha20-Poly1305** is an **Authenticated Encryption with Associated Data (AEAD)** algorithm. It combines **ChaCha20** to encrypt the content and **Poly1305** to verify authenticity and integrity. Its purpose is to protect both the **confidentiality** of the plaintext and **detect unauthorized modifications** to the ciphertext or authenticated metadata.

Since **Java 11**, the JDK supports ChaCha20 and ChaCha20-Poly1305 through the Java Cryptography Architecture/Extension (JCA/JCE), typically used via `javax.crypto.Cipher`:

```java
Cipher cipher = Cipher.getInstance("ChaCha20-Poly1305");
```

This is an **in-method code snippet**, with `javax.crypto.Cipher` imported and checked exceptions handled. Merely creating a `Cipher` **does not encrypt data yet**: you must initialize it with a key, nonce, and AAD, and call `doFinal`.

**Most importantly:** with a ChaCha20-Poly1305 key, **never encrypt two messages with the same nonce**. Reusing a **(key, nonce)** pair can leak relationships between plaintexts and break the security guarantees of the AEAD mode. Nor should you ever ignore authentication errors just to "recover the plaintext".

This lesson belongs to the Java 11 **ChaCha20** group and covers only mechanisms/APIs that remain valid on maintained JDKs today. Use a JDK with appropriate security updates and compile examples with `javac --release 11` if supported by the compiler. Examples use a JCE provider supporting the `ChaCha20-Poly1305` transformation; other providers/JVMs must be verified for actual support.

## 1. Learning Objectives

After completing this lesson, you will be able to:

1. Distinguish **raw ChaCha20 encryption** from **authenticated ChaCha20-Poly1305**.
2. Explain the standard AEAD ChaCha20-Poly1305 parameters: **32-byte key**, **12-byte nonce**, **16-byte authentication tag**, and arbitrary plaintext and AAD.
3. Use `KeyGenerator.getInstance("ChaCha20")`, `Cipher.getInstance("ChaCha20-Poly1305")`, `IvParameterSpec`, `updateAAD`, and `doFinal` in Java 11.
4. Design a storage/wire format comprising **version, nonce, ciphertext, and tag**, understanding that the nonce does not need to be kept secret.
5. Decrypt with the **same key, nonce, and AAD**; if `AEADBadTagException` occurs, reject the data.
6. Ensure AAD is supplied **before the payload** and reconstructed identically byte-for-byte on decryption.
7. Identify risks of nonce reuse, AAD tampering, key rotation, replay attacks, and releasing plaintext prior to authentication.
8. Write tests for tampering with ciphertext, tag, nonce, and AAD, wrong key, wrong version, truncated frames, and empty plaintext.
9. Verify results against the **RFC 8439 test vector** instead of relying solely on self-encrypt/decrypt round-trips.
10. Distinguish AEAD protections from external protocol requirements such as identity verification, authorization, and replay protection.

## 2. Why Is ChaCha20 Alone Not Enough?

ChaCha20 is a **stream cipher**: it generates a keystream from a key/nonce/counter and XORs it with the plaintext to produce ciphertext. Using raw ChaCha20 alone:

```text
plaintext    XOR keystream(key, nonce, counter) = ciphertext
ciphertext   XOR same keystream                 = plaintext
```

This **keeps content confidential** when the key and nonce are used properly. However, an attacker can flip certain ciphertext bits and cause predictable changes in the decrypted plaintext, because there is **no authentication tag to detect tampering**.

With ChaCha20-Poly1305:

```text
                  256-BIT KEY
                      |
         +------------+------------+
         |                         |
         v                         v
 ChaCha20 encrypts          Derive one-time Poly1305
 plaintext                  key from key + nonce
         |                         |
         v                         v
    ciphertext ---------+---- AAD (unencrypted)
                        |       |
                        v       v
                  Poly1305 authenticates
                        |
                        v
                  128-BIT TAG
                        |
                        v
               ciphertext || tag

DECRYPT:
  Verify tag for ciphertext + AAD under same key/nonce
  Accept plaintext only when authentication succeeds
```

In the standard RFC 8439 construction, **block counter 0** is used to generate the one-time Poly1305 key, while ChaCha20 data encryption starts at **block counter 1**. When calling Java's AEAD transformation, **the provider handles this automatically**—the application does **not** manually supply a counter for `ChaCha20-Poly1305`.

### Comparing the Two APIs

| Criterion | `ChaCha20` | `ChaCha20-Poly1305` |
| --- | --- | --- |
| Type | Stream cipher | AEAD |
| Content confidentiality | Yes when configured properly | Yes |
| Detect modified ciphertext | **Not built-in** | Yes, via Poly1305 tag |
| AAD support | Not in raw mode | **Yes** |
| Unique nonce per key required | Yes | **Yes, mandatory** |
| Output | Ciphertext same byte count as plaintext | Ciphertext same length as plaintext **+ 16-byte tag** |
| Common Java parameter | `ChaCha20ParameterSpec` (nonce/counter) | **`IvParameterSpec` (12-byte nonce)** |
| Recommendation for app data needing secrecy and integrity | Requires building separate secure authentication; do not roll by hand | **Prefer AEAD per contract** |

Do not manually glue "ChaCha20 + a hash" and treat it as authenticated encryption. Poly1305 in the AEAD construction has standardized rules for one-time key derivation, AAD/ciphertext ordering, padding, and length encoding; use a **tested implementation** from a provider rather than writing primitives yourself.

## 3. Five Key Inputs

RFC 8439 §2.8 defines the components:

| Component | Length / Type | Who manages it? |
| --- | --- | --- |
| **Secret key** | **32 bytes = 256 bits** | Keep secret; generate with a strong CSPRNG or approved key management mechanism |
| **Nonce (IV)** | **12 bytes = 96 bits** | **Unique per encryption under the same key**; may be stored/sent publicly |
| **Plaintext** | Data to keep confidential | Application input, before encryption |
| **AAD** | Metadata bytes to authenticate but **not encrypt** | Both sides must know the exact same bytes; may be empty |
| **Authentication tag** | **16 bytes = 128 bits** | Computed by provider on encryption and verified on decryption |

### Is the Nonce Secret?

**No.** The nonce can be placed in the message header alongside the ciphertext. However, the nonce must be **unique within the scope of a key** during encryption. An unpredictable nonce is **not sufficient** if it repeats.

- For small/bounded workloads, practice examples may generate a random 12-byte nonce using `SecureRandom`.
- For systems sending very high message volumes or multiple processes sharing a key, a more reliable **collision-free** policy is needed: e.g., a partitioned sender ID in the nonce + a persistently managed counter, or deriving separate session keys per sender/epoch.
- After a restart, **never** reset a counter to 0 and continue using the same key if doing so repeats a nonce.
- Rotating the key **does not** repair ciphertexts previously encrypted with a repeated key/nonce. When reuse is detected, perform incident response and assess affected data.

The collision probability of a 96-bit random nonce may be small on a bounded dataset, **but it is not zero**. Do not call that approach "guaranteed never to collide". The specification requires **uniqueness**, so the nonce design must match scale and operational topology.

### What Is AAD Used For?

Suppose the ciphertext holds account details, while metadata states:

```text
tenant=7;type=profile;v=1
```

If you want this metadata **not to be altered while still decrypting successfully**, pass its **exact bytes** into `cipher.updateAAD(aadBytes)` on both sides. AAD is authenticated **but not encrypted**, so AAD content is not confidential information.

Good examples to bind via AAD:

- Tenant ID or authorized principal.
- Record type / domain context to prevent ciphertext misuse across contexts.
- Schema/protocol version.
- Routing header fields requiring tamper protection.
- Object ID or version to bind ciphertext to a specific record.

**Do not put secrets into AAD** if it will be stored or transmitted in the clear, because AEAD does not conceal AAD. **Do not use AAD as a replacement for authorization**: the server must still check whether the user has permission to access the tenant/record.

### AAD Must Be Canonicalized

Two strings with "similar meaning" do not necessarily share the same bytes. For example:

```text
tenant=7;type=profile;v=1
type=profile;tenant=7;v=1
```

Changing character order produces different AAD bytes and a **tag mismatch**. For complex metadata, define a **versioned canonical format**, fix the charset (typically UTF-8), field types, and lengths/order, and test both ends. Do not rely on `Map.toString()`, unordered map iteration, or arbitrary JSON serialization to construct AAD.

## 4. Java 11 JCE API Essentials

Correct code for ChaCha20-Poly1305:

```java
Cipher cipher = Cipher.getInstance("ChaCha20-Poly1305");
cipher.init(Cipher.ENCRYPT_MODE, secretKey,
        new IvParameterSpec(nonce12Bytes));
cipher.updateAAD(aadBytes);
byte[] ciphertextAndTag = cipher.doFinal(plaintextBytes);
```

This is an **in-method snippet** assuming `SecretKey secretKey`, `byte[] nonce12Bytes`, `aadBytes`, and `plaintextBytes` exist; requires importing `Cipher`, `IvParameterSpec` and handling `GeneralSecurityException`.

**Key Java 11 distinctions:**

- `Cipher.getInstance("ChaCha20-Poly1305")` uses the exact AEAD transformation name.
- `KeyGenerator.getInstance("ChaCha20")` or `SecretKeySpec(key32, "ChaCha20")` supplies the 256-bit key.
- `new IvParameterSpec(nonce12)` is the appropriate nonce parameter for **ChaCha20-Poly1305** in JDK SunJCE.
- `ChaCha20ParameterSpec(nonce, counter)` is for **raw** ChaCha20 stream cipher, not the parameter you use to control the AEAD counter.
- `updateAAD` must be called **before** processing plaintext/ciphertext via `update` or `doFinal`.
- `doFinal` for AEAD encryption outputs **ciphertext concatenated with the 16-byte tag** under standard providers.
- On decryption, `doFinal` takes **ciphertext+tag**, the same nonce, and AAD; if the tag is invalid, it throws **`AEADBadTagException`**.

**Do not use `GCMParameterSpec` for ChaCha20-Poly1305.** `GCMParameterSpec` is for AES-GCM. Both AEADs serve similar protection goals, but use different transformations and parameter specifications.

### No Need to Compute the Poly1305 Tag Yourself

The Java provider handles Poly1305 one-time key generation, 16-byte padding, AAD/ciphertext length encoding, and tag comparison. Applications should not slice off the tag and compare it with `Arrays.equals` or hex strings. Pass the full ciphertext+tag to the provider for verification.

Do not truncate the tag to save transmission bytes; RFC 8439 requires using the **full 16-byte tag**.

## 5. Example 1 — Complete Program for Encryption, Decryption, and Tamper Rejection

The following program performs:

1. Generates a **256-bit ChaCha20 key**.
2. Creates a fresh nonce per encryption using `SecureRandom` within demo scope.
3. Frames `version (1 byte) || nonce (12 bytes) || ciphertext || tag (16 bytes)`.
4. Decrypts with the same key and AAD.
5. Deliberately modifies ciphertext, tag, nonce, AAD; tests wrong key and unsupported version to verify **fail-closed** behavior.
6. Tests empty plaintext: ciphertext has 0 bytes, but **still has a tag**.

Create **`AeadRoundTripDemo.java`**:

```java
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.SecureRandom;
import java.util.Arrays;
import javax.crypto.AEADBadTagException;
import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.IvParameterSpec;

public class AeadRoundTripDemo {
    private static final int NONCE_BYTES = 12;
    private static final int TAG_BYTES = 16;
    private static final int MAX_FRAME_BYTES = 1_048_576;
    private static final byte VERSION = 1;
    private static final SecureRandom RANDOM = new SecureRandom();

    static byte[] seal(byte[] plaintext, SecretKey key, byte[] aad)
            throws GeneralSecurityException {
        byte[] nonce = new byte[NONCE_BYTES];
        RANDOM.nextBytes(nonce);
        Cipher encryptor = Cipher.getInstance("ChaCha20-Poly1305");
        encryptor.init(Cipher.ENCRYPT_MODE, key,
                new IvParameterSpec(nonce));
        encryptor.updateAAD(aad);
        byte[] ciphertextAndTag = encryptor.doFinal(plaintext);
        return ByteBuffer.allocate(1 + NONCE_BYTES + ciphertextAndTag.length)
                .put(VERSION).put(nonce).put(ciphertextAndTag).array();
    }

    static byte[] open(byte[] frame, SecretKey key, byte[] aad)
            throws GeneralSecurityException {
        if (frame == null
                || frame.length < 1 + NONCE_BYTES + TAG_BYTES
                || frame.length > MAX_FRAME_BYTES) {
            throw new IllegalArgumentException("Invalid frame size");
        }

        ByteBuffer input = ByteBuffer.wrap(frame);
        if (input.get() != VERSION) {
            throw new IllegalArgumentException("Unsupported frame version");
        }
        byte[] nonce = new byte[NONCE_BYTES];
        input.get(nonce);
        byte[] ciphertextAndTag = new byte[input.remaining()];
        input.get(ciphertextAndTag);

        Cipher decryptor = Cipher.getInstance("ChaCha20-Poly1305");
        decryptor.init(Cipher.DECRYPT_MODE, key, new IvParameterSpec(nonce));
        decryptor.updateAAD(aad);
        return decryptor.doFinal(ciphertextAndTag);
    }

    static boolean tagRejected(byte[] frame, SecretKey key, byte[] aad)
            throws GeneralSecurityException {
        try {
            open(frame, key, aad);
            return false;
        } catch (AEADBadTagException ex) {
            return true;
        }
    }

    public static void main(String[] args) throws Exception {
        KeyGenerator generator = KeyGenerator.getInstance("ChaCha20");
        generator.init(256);
        SecretKey key = generator.generateKey();
        SecretKey otherKey = generator.generateKey();
        byte[] aad = "tenant=7;type=profile;v=1".getBytes(
                StandardCharsets.UTF_8);
        byte[] plaintext = "Sensitive payload".getBytes(
                StandardCharsets.UTF_8);

        byte[] frame = seal(plaintext, key, aad);
        System.out.println("Plaintext restored: " +
                new String(open(frame, key, aad),
                        StandardCharsets.UTF_8));
        System.out.println("Envelope version: " + frame[0]);
        System.out.println("Nonce length: " + NONCE_BYTES);
        System.out.println("Authentication tag length: " +
                (frame.length - 1 - NONCE_BYTES - plaintext.length));

        byte[] changedCiphertext = frame.clone();
        changedCiphertext[1 + NONCE_BYTES] ^= 1;
        System.out.println("Tampered ciphertext rejected: " +
                tagRejected(changedCiphertext, key, aad));

        byte[] changedTag = frame.clone();
        changedTag[changedTag.length - 1] ^= 1;
        System.out.println("Tampered tag rejected: " +
                tagRejected(changedTag, key, aad));

        byte[] otherAad = "tenant=8;type=profile;v=1".getBytes(
                StandardCharsets.UTF_8);
        System.out.println("Wrong AAD rejected: " +
                tagRejected(frame, key, otherAad));

        byte[] changedNonce = frame.clone();
        changedNonce[1] ^= 1;
        System.out.println("Wrong nonce rejected: " +
                tagRejected(changedNonce, key, aad));
        System.out.println("Wrong key rejected: " +
                tagRejected(frame, otherKey, aad));

        byte[] changedVersion = frame.clone();
        changedVersion[0] = 2;
        boolean versionRejected;
        try {
            open(changedVersion, key, aad);
            versionRejected = false;
        } catch (IllegalArgumentException expected) {
            versionRejected = true;
        }
        System.out.println("Unsupported version rejected: " +
                versionRejected);

        byte[] empty = new byte[0];
        byte[] emptyFrame = seal(empty, key, aad);
        System.out.println("Empty plaintext round-trip: " +
                Arrays.equals(empty, open(emptyFrame, key, aad)));
        System.out.println("Empty plaintext ciphertext+tag bytes: " +
                (emptyFrame.length - 1 - NONCE_BYTES));
    }
}
```

### Compiling and Running

With an up-to-date JDK and a compiler supporting Java 11 APIs:

```sh
javac --release 11 -encoding UTF-8 AeadRoundTripDemo.java
java AeadRoundTripDemo
```

**Exact stdout** (key and nonce differ on each run, but the program does not print them):

```text
Plaintext restored: Sensitive payload
Envelope version: 1
Nonce length: 12
Authentication tag length: 16
Tampered ciphertext rejected: true
Tampered tag rejected: true
Wrong AAD rejected: true
Wrong nonce rejected: true
Wrong key rejected: true
Unsupported version rejected: true
Empty plaintext round-trip: true
Empty plaintext ciphertext+tag bytes: 16
```

### Step-by-Step Analysis

**Key generation.** `KeyGenerator.getInstance("ChaCha20")` creates a key supported by the provider. `generator.init(256)` sets the 256-bit size per the algorithm. In the study program, the key lives only in memory at runtime; real applications need an organization-approved key storage, rotation, and backup solution.

**Fresh nonce generation.** `new byte[12]` followed by `SecureRandom.nextBytes` creates a fresh value for each encryption. This is a concise example suitable for a lesson. For high workloads, multi-writer systems, or long-lived shared keys, a **nonce allocation scheme guaranteeing uniqueness** is required rather than relying solely on random probability.

**Encryption.** `Cipher.ENCRYPT_MODE`, `IvParameterSpec(nonce)`, and `updateAAD(aad)` before `doFinal(plaintext)`. `doFinal` returns the encrypted bytes **plus the 16-byte authentication tag**.

**Framing.** The frame layout is:

```text
0             1                       13                       END
+-------------+-----------------------+-------------------------+
| version (1) | nonce (12)            | ciphertext || tag       |
+-------------+-----------------------+-------------------------+
                                             ...  | tag (16)
```

A version allows the parser to reject unrecognized formats. For a **production format**, also define an algorithm ID / key ID if rotating keys, message size limits, and **include protected headers (including the version) in AAD** or an authenticated structure. The demo binds `v=1` in externally supplied AAD, but **does not directly authenticate the frame's version byte itself**; changing the version to an unsupported value is rejected by the parser prior to decryption. If multiple versions are defined in the future, explicitly design against cross-version/cross-protocol confusion.

**Decryption.** `open` validates length and version, reads the nonce, extracts ciphertext+tag, initializes `Cipher.DECRYPT_MODE` with the same key/nonce, supplies the exact AAD, and calls `doFinal`. Do not split or compare the tag manually in an external function.

**Tamper testing.** Flipping a bit in the ciphertext or tag, or changing AAD, nonce, or key, causes the provider to detect authentication failure and throw `AEADBadTagException`. The test returns `true` only when receiving **the exact authentication error type**. When the version is unsupported, the parser returns a structural error rather than pretending it is an authentication tag failure.

**Empty plaintext.** AEAD still authenticates a 0-byte payload message: `doFinal(empty)` produces a **16-byte tag**. With this envelope, the total frame size is `1 + 12 + 16 = 29` bytes. Whether to accept empty plaintext is an **application rule**, not an unconditionally forbidden algorithm condition.

### Intentional Limitations of the Example

- `MAX_FRAME_BYTES` is an **input limit during decryption**; `seal` does not enforce an output limit. Production code must enforce limits **both before encryption and before allocation**.
- `SecureRandom` nonces in the demo carry an extremely small collision risk, **not a system-wide uniqueness guarantee**. Systems sharing a key across multiple processes need an appropriate nonce manager/counter.
- `key` is a transient per-run key. Long-lived encrypted data requires proper key lifecycle management and key ID/rotation.
- AAD in the demo is metadata passed by the caller, not stored inside the frame. In real systems, ensure the receiver reconstructs the **exact AAD bytes** for the target object; public fields can be sent alongside the message and authenticated.
- The demo uses `byte[]`, so the entire plaintext/ciphertext resides in RAM. Large files require bounded/record-framed streaming AEAD, never emitting plaintext before authentication succeeds.
- **No replay detection** if someone re-sends an identical valid frame/AAD: AEAD authenticates content, but does not distinguish a first transmission from a replay.

## 6. `AEADBadTagException`: Fail Closed Instead of Using Bad Plaintext

If decryption encounters an invalid tag:

```java
try {
    byte[] plaintext = decryptor.doFinal(ciphertextAndTag);
    // Only process plaintext when doFinal succeeds.
} catch (AEADBadTagException invalid) {
    // Reject the entire message; do not use unauthenticated plaintext.
}
```

This is an **in-method snippet** with `Cipher decryptor` already initialized and `byte[] ciphertextAndTag` available. It is not a standalone program.

Reasons `AEADBadTagException` can occur:

- Ciphertext was modified.
- Authentication tag was modified or truncated.
- Wrong key.
- Wrong nonce.
- Wrong AAD, or different field order/encoding.
- Payload decrypted under the wrong transformation/schema, or corrupted frame.

**Do not expose detailed messages like "right key, wrong ciphertext" to untrusted senders.** Error responses at API boundaries should be generic authentication/decryption failures, while internal diagnostics must restrict sensitive details to avoid oracles and metadata leaks. Do not arbitrarily log plaintext, raw keys, sensitive nonce mappings, or production tags.

**Do not catch `AEADBadTagException` and return empty plaintext, default data, or a success result.** That turns a security failure into seemingly valid data.

### Why `update` in AEAD Requires Caution

Some streaming usages may return **provisional data** from `Cipher.update` before `doFinal` verifies the tag. Never write or trigger irreversible side effects from unauthenticated plaintext. A simple safe approach for small messages is to **hold the full ciphertext+tag and release plaintext only after `doFinal` succeeds**, as in the demo.

If large data forces streaming, use a **record-based AEAD protocol** where each record has a unique nonce, AAD binds position/sequence, record sizes are bounded, missing/reordered/duplicate records are prevented, and **a record is published only after its own tag is verified**. Do not manually slice a large AEAD ciphertext into pieces and decrypt them independently using the same nonce.

## 7. Example 2 — Verifying Against the RFC 8439 Test Vector

Self-encrypting and self-decrypting in a round-trip **does not prove standard-compliant interoperability**: the same bug on both sides can accidentally "match". A **known-answer test (KAT)** comparing exact bytes against RFC 8439 vectors is much stronger.

RFC 8439 §2.8.2 provides:

- 32-byte key: hex `80` through `9f`.
- 12-byte nonce: `070000004041424344454647`.
- 12-byte AAD: `50515253c0c1c2c3c4c5c6c7`.
- **114-byte** ASCII plaintext.
- **114-byte** ciphertext, **16-byte** tag.
- Standard tag: `1ae10b594f09e26a7e902ecbd0600691`.

**The fixed key/nonce in this section are ONLY for standard conformance testing**, never for real data. The goal is vector comparison, not securely encrypting multiple real messages.

Create **`Rfc8439VectorDemo.java`**:

```java
import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import javax.crypto.Cipher;
import javax.crypto.spec.IvParameterSpec;
import javax.crypto.spec.SecretKeySpec;

public class Rfc8439VectorDemo {
    static byte[] hex(String text) {
        if ((text.length() & 1) != 0) {
            throw new IllegalArgumentException("Odd hex length");
        }
        byte[] result = new byte[text.length() / 2];
        for (int i = 0; i < result.length; i++) {
            int hi = Character.digit(text.charAt(2 * i), 16);
            int lo = Character.digit(text.charAt(2 * i + 1), 16);
            if (hi < 0 || lo < 0) {
                throw new IllegalArgumentException("Bad hex digit");
            }
            result[i] = (byte) ((hi << 4) | lo);
        }
        return result;
    }

    public static void main(String[] args) throws Exception {
        byte[] key = hex(
                "808182838485868788898a8b8c8d8e8f"
                + "909192939495969798999a9b9c9d9e9f");
        byte[] nonce = hex("070000004041424344454647");
        byte[] aad = hex("50515253c0c1c2c3c4c5c6c7");
        byte[] plaintext = ("Ladies and Gentlemen of the class of '99: "
                + "If I could offer you only one tip for the future, "
                + "sunscreen would be it.").getBytes(StandardCharsets.US_ASCII);
        byte[] expected = hex(
                "d31a8d34648e60db7b86afbc53ef7ec2"
                + "a4aded51296e08fea9e2b5a736ee62d6"
                + "3dbea45e8ca9671282fafb69da92728b"
                + "1a71de0a9e060b2905d6a5b67ecd3b36"
                + "92ddbd7f2d778b8c9803aee328091b58"
                + "fab324e4fad675945585808b4831d7bc"
                + "3ff4def08e4b7a9de576d26586cec64b"
                + "6116"
                + "1ae10b594f09e26a7e902ecbd0600691");

        SecretKeySpec secret = new SecretKeySpec(key, "ChaCha20");
        Cipher encryptor = Cipher.getInstance("ChaCha20-Poly1305");
        encryptor.init(Cipher.ENCRYPT_MODE, secret,
                new IvParameterSpec(nonce));
        encryptor.updateAAD(aad);
        byte[] produced = encryptor.doFinal(plaintext);

        Cipher decryptor = Cipher.getInstance("ChaCha20-Poly1305");
        decryptor.init(Cipher.DECRYPT_MODE, secret,
                new IvParameterSpec(nonce));
        decryptor.updateAAD(aad);
        byte[] recovered = decryptor.doFinal(produced);

        System.out.println("RFC 8439 vector matched: " +
                Arrays.equals(expected, produced));
        System.out.println("Ciphertext bytes: " +
                (produced.length - 16));
        System.out.println("Tag bytes: 16");
        System.out.println("Round-trip matched: " +
                Arrays.equals(plaintext, recovered));
    }
}
```

### Running and Verifying Output

```sh
javac --release 11 -encoding UTF-8 Rfc8439VectorDemo.java
java Rfc8439VectorDemo
```

**Exact stdout:**

```text
RFC 8439 vector matched: true
Ciphertext bytes: 114
Tag bytes: 16
Round-trip matched: true
```

This test confirms the implementation produces **114 ciphertext bytes + 16 tag bytes matching the entire standard RFC 8439 test vector**, not merely that two local methods are mutually compatible. If even a single byte of ciphertext or tag differs, `Arrays.equals(expected, produced)` returns `false`.

**When testing interoperability with other systems**, ensure both sides match on:
- The **IETF ChaCha20-Poly1305** variant with a 96-bit nonce.
- Identical ciphertext/tag ordering and lengths (tag appended after ciphertext per convention).
- Identical AAD bytes.
- Same key and nonce.
- Same format version, charset, encoding, and authenticated AAD fields.

Do not confuse this with **XChaCha20-Poly1305** (typically a 24-byte nonce, a different construction), or raw `ChaCha20` which takes a separate counter parameter. A format valid for one variant **does not automatically interoperate** with another.

## 8. Message Format, Versioning, and Key ID Management

An encrypted message containing only ciphertext does not tell the receiver the nonce, algorithm/version, or corresponding decryption key. You can design a versioned **envelope**.

Simple example from the demo:

```text
[ version: 1 byte ][ nonce: 12 bytes ][ ciphertext: N bytes ][ tag: 16 bytes ]
```

In a system with key rotation, you can consider:

```text
[ magic / format version ]
[ algorithm / key-id ]
[ nonce: 12 bytes ]
[ ciphertext: N bytes ]
[ tag: 16 bytes ]
```

**Every real format must have an explicit specification** covering field sizes, byte order, maximum payload, charset, nonce policy, AAD, key lookup, and header authentication.

### Which Headers Should Be Included in AAD?

Information affecting how ciphertext is interpreted should be **authenticated**, for example:

- Format version and algorithm identity, to prevent protocol/version confusion.
- Tenant/context or purpose string.
- Object ID, record type, schema version.
- Nonce domain/sender ID if tied to unique nonce generation.
- Sequence number if reordering/replay protection is required.
- Key ID if you want to protect the binding between metadata and ciphertext (while carefully handling the circular dependency when selecting the key).

One approach is to **canonically encode the header**, feed the exact header bytes as AAD, and append ciphertext+tag. On decryption, perform minimal header parsing in a safe parser, select the key per policy, reconstruct the exact AAD bytes from the header, and then call `doFinal`. Never trust an unauthenticated header to grant privileges, execute financial operations, or display confidential data.

### Is Key ID a Secret?

Usually a **key ID is metadata** and may appear in the clear, though it can still disclose operational details. Do not embed secret keys, passphrases, raw passwords, or unnecessary sensitive data in a key ID. Enforce access control and auditing on key lookups; do not leak internal key diagnostics to untrusted callers.

## 9. Nonce Reuse: The Most Severe Mistake

A **per-key unique** nonce is a security invariant, not just a parameter that makes the code run.

| Scenario | Assessment |
| --- | --- |
| Same key, **new nonce**, new plaintext | Meets basic condition if metadata/policy are valid |
| Same key, **old nonce**, different plaintext | **Critically wrong**; can leak plaintext XOR and enable forgery |
| Same key, **old nonce**, identical plaintext | Still **not a recommended encryption policy**; systems must not depend on nonce reuse |
| Different keys, same nonce value | Does not violate **per-key** uniqueness if keys are properly independent |
| Different processes using the same key and same counter 0 | **Wrong** if it causes nonce collisions |
| Crash/restart resets counter to 0 while old key remains active | **Wrong** if it reuses nonces |
| Re-sending an **already-encrypted** ciphertext without re-encrypting | Does not create a new encryption, but still requires **replay protection** at the protocol/application layer |
| Using 12-byte `SecureRandom` with very high message counts | Must evaluate birthday-bound collision and key lifetime; does not absolutely guarantee zero collisions |

### A Production-Grade Nonce Manager

You can design along these lines:

1. Every key has an explicit **nonce namespace**.
2. If multiple writers share a key, allocate distinct nonce domains (sender ID/partition) or separate keys.
3. Use a **persistent/atomic counter** that does not reset on process restart, with overflow prevention and crash consistency.
4. If using random nonces, **cap the number of messages per key**, evaluate collision probability, and enforce key rotation per applicable security standards.
5. Do not share keys more broadly than necessary; protect key IDs, issuance permissions, storage, and rotation.
6. Monitor to detect counter rollbacks and nonce allocation errors.

**Never use raw millisecond timestamps as nonces.** Multiple threads/processes can encrypt within the same millisecond; clocks can jump backward; and the same key can persist across restarts.

### Why Is Nonce Reuse Not Just "Two Identical Ciphertexts"?

Because ChaCha20 is a stream cipher, two messages encrypted with the **same key and nonce** use the same keystream. XORing the two ciphertexts reveals the XOR of the two plaintexts, severely degrading confidentiality. At the same time, the one-time Poly1305 key is also reused, with severe consequences for authentication. **Do not try to "fix" it by adding random AAD**: different AAD does not make the keystream or Poly1305 key independent when key/nonce repeat.

## 10. Keys: Generation, Storage, Rotation, and Access Control

### Key Generation

`KeyGenerator.getInstance("ChaCha20")` is supported by the corresponding JDK provider:

```java
KeyGenerator generator = KeyGenerator.getInstance("ChaCha20");
generator.init(256);
SecretKey secretKey = generator.generateKey();
```

This is an in-method snippet requiring `KeyGenerator`/`SecretKey` imports and checked exception handling. Keys must be generated from a trusted source; **do not** derive a key from a password by calling `password.getBytes()` and truncating/padding to 32 bytes.

If you must derive a key from a user-entered password, use an approved and properly configured **password-based key derivation function** with a salt and sufficiently high cost factor before using the key for AEAD. Do not write a single SHA-256 pass yourself and call it a secure KDF.

### Key Storage

- Prefer KMS/HSM, a secret manager, or a keystore appropriate for the system's protection level.
- Never hardcode secret keys in source code, repositories, production test fixtures, public configs, or logs.
- Never store the **secret key alongside the ciphertext** in a way that unauthorized readers can access both.
- Maintain versions/key IDs and a plan to decrypt older data after rotation.
- Explicitly enforce which applications may encrypt/decrypt under each key.
- Never print `secretKey.getEncoded()`, decrypted ciphertext, or full memory dumps upon exceptions.

### Key Rotation

Key rotation must ensure:

1. New keys are generated and allocated fresh nonce spaces per policy.
2. Older data that must still be readable maps to old keys (within retention limits).
3. The app does not mistakenly decrypt with the wrong key.
4. Old keys are revoked/retired once no retained data needs them or per policy.
5. An incident response process exists when nonce reuse or key compromise is detected, including impact assessment and potential re-encryption.

Distinguish **scheduled rotation** from **compromise response**: if a key is compromised, changing the key for new data does not restore the confidentiality of data already read by an attacker.

## 11. AAD and Identity: Encryption Is Not Authorization

An important example: an application serves tenant A and tenant B using the same backend ciphertext store. To prevent cross-context misuse, you can put `tenantId`, `recordId`, and `recordType` into AAD.

When reading:

1. The application **checks authorization** of the caller for the requested tenant/record.
2. Resolves the proper key per policy.
3. Constructs the exact canonical AAD from the **authorized** context.
4. Decrypts with the envelope's nonce/ciphertext/tag.
5. Returns plaintext only if `doFinal` succeeds and domain validation passes.

If an attacker swaps ciphertexts across tenants, the AAD will differ and the tag will mismatch, **provided keys and formatting are designed properly**. However, AEAD does not automatically verify login, roles, DB permissions, or record creation rights. Successful tag verification **does not** replace authorization.

### Replay Protection Lies Outside AEAD

An attacker can capture an entire valid `version||nonce||ciphertext||tag` and replay it. The tag will still verify. Therefore, if the protocol has side effects such as payments or inventory updates:

- Include an operation ID/sequence number inside a structure authenticated by AAD.
- The server checks **previously seen nonces/operation IDs** or monotonic sequences against a suitable replay window.
- Ensure atomicity between checking the replay ID and committing the business transaction.
- Do not rely solely on "a different nonce per encryption" to block **replaying old ciphertexts**.

AEAD protects **content authenticity**, not the **freshness** of a message within a business workflow.

## 12. Comparing ChaCha20-Poly1305 with AES-GCM

Both ChaCha20-Poly1305 and AES-GCM are **AEAD** algorithms used across many modern protocols. Neither is universally "better" on every platform.

| Criterion | ChaCha20-Poly1305 | AES-GCM |
| --- | --- | --- |
| Encryption | ChaCha20 stream cipher | AES block cipher in GCM mode |
| Authentication | Poly1305 | GHASH/GCM authentication |
| Common key size | 256 bits | 128 or 256 bits |
| Common nonce | 96 bits | Typically 96 bits; must follow contract |
| Typical authentication tag | 128 bits | Typically 128 bits; explicitly configured |
| Unique nonce per key required | **Critical** | **Critical** |
| JCE API | `ChaCha20-Poly1305` + `IvParameterSpec` | `AES/GCM/NoPadding` + `GCMParameterSpec` |
| AAD | Yes | Yes |
| Performance | Good on many systems, especially without AES hardware acceleration | Can be very fast when hardware supports AES/GCM |
| Compatibility | Check provider and peer protocols | Widespread; check provider, key policy, FIPS requirements |

In Java 11, **raw `ChaCha20` and `ChaCha20-Poly1305` do not offer the same level of protection**. When the requirement is data confidentiality and integrity checking, prefer an AEAD suited to the ecosystem, protocol, compliance, and nonce/key management. Never switch transformation names between the two without updating the framing and tag handling.

### What Does ChaCha20-Poly1305 in TLS Mean?

TLS 1.3 includes AEAD cipher suites such as `TLS_CHACHA20_POLY1305_SHA256`. However:

- TLS uses its own protocol **handshake**, key schedule, and nonce derivation.
- Applications **do not** manually call `Cipher.getInstance("ChaCha20-Poly1305")` to use HTTPS/TLS with this cipher suite; JSSE handles it underneath.
- Do not extract secret keys from a TLS session to encrypt arbitrary application records.
- If encrypting end-to-end at the application layer **over HTTPS**, that is a separate protection layer with an independent key/nonce/AAD/lifecycle.

This lesson covers **direct AEAD encryption via JCE**, which does not replace JSSE/TLS or HTTPS certificate management.

## 13. Minimum Recommended Test Suite

| Case | Expected |
| --- | --- |
| Normal UTF-8 plaintext | Decrypts to exact same bytes |
| Empty plaintext | Output contains only the tag in ciphertext+tag; decrypts to empty array |
| Single-bit tampered payload | `AEADBadTagException` |
| Single-bit tampered tag | `AEADBadTagException` |
| Wrong nonce | `AEADBadTagException` |
| AAD differing by one byte | `AEADBadTagException` |
| Wrong key | `AEADBadTagException` |
| Wrong key length | Rejected on cipher creation/init per provider |
| Wrong nonce length | Rejected on `Cipher` init |
| Frame too short for version/nonce/tag | Rejected before large allocations |
| Unknown format version | Rejected per parser policy |
| Moving ciphertext to another tenant/record | Tag mismatch when context is bound in AAD |
| Reusing a nonce in an allocation scheme | Test **must detect uniqueness violations** in the nonce allocator |
| RFC 8439 known-answer test | Ciphertext and tag match **all bytes** |
| Interop with another provider/vendor | Identical algorithm, nonce, key, AAD, tag ordering, version |
| User replays an intact old message | Replay policy/sequence check must detect if workflow requires |

**Round-trip tests alone are insufficient.** Combine known-answer tests with negative authentication tests, interop tests, and **nonce/key management** tests. Never use deterministic test vector nonces to encrypt real data.

## 14. Common Mistakes

**Mistake 1 — Using `Cipher.getInstance("ChaCha20")` and assuming it provides authentication.** Raw ChaCha20 does not create a tag; use `ChaCha20-Poly1305` when authentication is needed.

**Mistake 2 — Reusing a nonce with the same key.** This is a severe cryptographic risk; manage unique nonces and do not reset counters on process restarts.

**Mistake 3 — Treating the nonce as a secret to hide.** The nonce can travel with the ciphertext; what must stay secret is the key. Uniqueness matters more than nonce secrecy.

**Mistake 4 — Hardcoding test vector keys/nonces in real applications.** Test vectors are public and have no secrecy or fresh-nonce guarantees.

**Mistake 5 — Using `ChaCha20ParameterSpec` with the AEAD transformation.** Raw ChaCha20 takes a counter; standard ChaCha20-Poly1305 uses a 12-byte nonce via `IvParameterSpec`.

**Mistake 6 — Supplying AAD after processing the payload with `update`.** For AEAD, supply AAD before the payload so the provider computes the tag properly.

**Mistake 7 — Changing AAD field order or charset between sides.** Mismatched AAD bytes cause authentication failure. Use a versioned canonical encoding.

**Mistake 8 — Truncating the tag, computing the tag manually, or comparing tags ad hoc.** Use the full 16-byte tag and let `Cipher.doFinal` verify it.

**Mistake 9 — Catching `AEADBadTagException` and returning partial plaintext.** Never use unauthenticated data; fail closed with an error.

**Mistake 10 — Reading plaintext from streaming `update` and writing to DB before `doFinal`.** Irreversible side effects may occur before detecting a forged tag. Design buffered/record verification.

**Mistake 11 — Omitting frame size bounds before allocation.** An attacker can send oversized payloads to exhaust RAM. Enforce proper size budgets.

**Mistake 12 — Treating AAD as encrypted.** AAD is only authenticated; do not put confidential data in it when transmitted publicly.

**Mistake 13 — Treating a valid tag as caller authorization.** The tag proves the data matches the key/AAD context, not that the caller is authorized.

**Mistake 14 — Neglecting replay protection.** A valid ciphertext+tag can still be replayed; enforce sequence/operation IDs per protocol.

**Mistake 15 — Exposing raw keys in logs, URLs, or public configs.** Manage keys with a secret manager/keystore with access control and rotation.

**Mistake 16 — Using raw password bytes directly as a secret key.** Use proper key generation or a KDF.

**Mistake 17 — Believing 96-bit random nonces guarantee zero collisions forever.** Assess scale and design a controlled nonce allocator when strong uniqueness is required.

**Mistake 18 — Treating two encryptions with the same key/nonce as a "passing test".** Decryption may still succeed, yet cryptographic policy is violated; tests must verify nonce invariants.

**Mistake 19 — Sharing one `Cipher` object across multiple threads.** `Cipher` is not thread-safe; create a separate instance per operation/thread with its own nonce.

**Mistake 20 — Not versioning envelopes/AAD.** Algorithm changes, schema updates, or key rotations will easily cause format confusion and decryption errors.

## 15. Hands-On Exercises

### Exercise 1 — Explain AEAD

Draw a diagram of the inputs `key, nonce, plaintext, AAD` and outputs `ciphertext, tag`. Explain the difference between "content confidentiality", "data integrity", and "replay protection". Why is ChaCha20 alone insufficient to protect integrity?

### Exercise 2 — Run the Java 11 Example

Compile `AeadRoundTripDemo.java`, run it, and check the 12 lines of output. What does each `rejected: true` line prove? Why does the demo avoid printing the random nonce/ciphertext itself while still producing deterministic stdout?

### Exercise 3 — Modify AAD

Change AAD during decryption from `tenant=7` to `tenant=8`. Predict the exception and inspect the result. Try changing the charset or field order and explain why identical "meaning" is not enough if the bytes differ.

### Exercise 4 — Verify the RFC 8439 Vector

Run `Rfc8439VectorDemo.java`. Flip one byte of AAD in `hex`, observe `RFC 8439 vector matched: false`. Restore the vector and re-verify. Never use the test's fixed nonce for real-world messages.

### Exercise 5 — Frame Format with Key ID

Design `version || keyId || nonce || ciphertext || tag`. Determine:
- Which fields may be public?
- Which fields must go into AAD?
- How does the receiver pick the right key without trusting an unauthenticated header for authorization decisions?
- How does the application reject unknown versions and oversized frames before decrypting?

### Exercise 6 — Multi-Process Nonce Management

A service has 4 writers sharing one key. Propose a nonce space partition or separate keys per writer to prevent `(key, nonce)` collisions. If a writer restarts, what state must be persisted so the counter does not reset to the start? Write a test to detect collisions.

### Exercise 7 — Replay Protection

An API receives an AEAD message with a valid tag, but the same `operationId` is sent 3 times. Design a replay cache/idempotency store scoped by key/sequence, with TTL and atomic business updates. Why is `AEADBadTagException` not thrown on replay?

### Exercise 8 — Decryption Failures

Explain the differences between:
- Wrong frame version or frame too short;
- `AEADBadTagException`;
- Key missing from KMS;
- Cryptographically valid input whose business JSON/schema is invalid;
- Caller lacking permission to read the record.

Why should you never return all of these as "encryption succeeded" or fall back to a default value?

### Completion Checklist

- [ ] Understand that `ChaCha20-Poly1305` is AEAD, distinct from raw ChaCha20.
- [ ] Remember 32-byte key, 12-byte nonce, 16-byte tag, and that AAD is authenticated only.
- [ ] Know how to use `Cipher`, `KeyGenerator`, `IvParameterSpec`, `updateAAD`, and `doFinal` compatible with Java 11.
- [ ] Know how to frame version/nonce/ciphertext/tag and reconstruct AAD.
- [ ] Never encrypt twice under the same key/nonce.
- [ ] Know `AEADBadTagException` and the rule of rejecting unauthenticated plaintext.
- [ ] Run both Java programs and verify their outputs.
- [ ] Verify against the RFC 8439 test vector.
- [ ] Distinguish authentication from authorization and replay protection.
- [ ] Have a production-grade key lifecycle and nonce allocation scheme.

## 16. Still-Applicable References

1. [RFC 8439 — ChaCha20 and Poly1305 for IETF Protocols](https://www.rfc-editor.org/rfc/rfc8439) — §2.8 AEAD construction, §2.8.2 test vector, nonce uniqueness requirement, and 16-byte tag.
2. [Java SE 11 — Java Security Standard Algorithm Names](https://docs.oracle.com/en/java/javase/11/docs/specs/security/standard-names.html) — `ChaCha20-Poly1305`, `ChaCha20`, `KeyGenerator` names, and provider support.
3. [Java SE 11 — Cipher](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/javax/crypto/Cipher.html) — transformation instantiation, `updateAAD`, `doFinal`, AEAD, and tag verification.
4. [Java SE 11 — AEADBadTagException](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/javax/crypto/AEADBadTagException.html) — decryption failure when the authentication tag is invalid.
5. [Java SE 11 — IvParameterSpec](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/javax/crypto/spec/IvParameterSpec.html) — nonce/IV specification in JCE.
6. [Java SE 11 — KeyGenerator](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/javax/crypto/KeyGenerator.html) — generating secret keys.
7. [Java SE 11 — SecretKeySpec](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/javax/crypto/spec/SecretKeySpec.html) — creating a secret key from bytes when integrating with a valid key source.
8. [Java SE 25 — Cipher](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/crypto/Cipher.html) — confirms the AEAD API remains in modern JDK releases.

**Conclusion:** when both **confidentiality and integrity** are needed, use `ChaCha20-Poly1305` instead of raw ChaCha20. Use a 256-bit key, a 96-bit nonce **unique per encryption under the same key**, supply AAD in exact order, preserve the full 128-bit tag, and **trust plaintext only after `doFinal` verifies the tag**. In production, you must also design key/nonce management, message framing, size limits, header authentication, and **replay protection** at the application layer.
