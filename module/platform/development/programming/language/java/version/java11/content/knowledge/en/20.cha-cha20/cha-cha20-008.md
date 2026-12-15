# Distinguishing Raw ChaCha20 Configuration from AEAD Mode in Java 11

**Parent topic:** ChaCha20  
**Lesson:** Distinguishing raw ChaCha20 configuration from AEAD mode  
**Scope:** Java 11, JCA/JCE `Cipher`, `ChaCha20ParameterSpec`, `IvParameterSpec`, `updateAAD`, `AEADBadTagException`, nonce, counter, authentication tag, message framing, and RFC 8439 conformance testing. This lesson covers **only knowledge that remains applicable today**, without recommending obsolete algorithms or unauthenticated data protection as a default choice.

In Java 11, `ChaCha20` and `ChaCha20-Poly1305` are **two different transformations**. Both use a 256-bit key and a 96-bit IETF nonce; however, initialization, output layout, and security guarantees differ substantially:

- **Raw ChaCha20** is a stream cipher: it XORs a keystream with plaintext. It supports encryption and decryption, yet **does not detect modified ciphertext**; it has no tag and does not support AAD.
- **ChaCha20-Poly1305** is **AEAD — Authenticated Encryption with Associated Data**: it protects both confidentiality and integrity of ciphertext and AAD using a **128-bit = 16-byte** Poly1305 authentication tag. Decryption with an invalid tag is rejected.

**Guidance for new code:** if encrypting a message, record, network payload, or file where tampering must be detected, prefer `ChaCha20-Poly1305` (or another approved AEAD) within a properly designed/reviewed protocol. Raw ChaCha20 is only a useful primitive when a complete protocol pairs it with a separate, reviewed authenticator; never deploy raw mode alone as "secure message encryption".

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish a stream cipher protecting only **confidentiality** from AEAD protecting **confidentiality + integrity**.
2. Initialize Java 11 properly: `Cipher.getInstance("ChaCha20")` with `ChaCha20ParameterSpec(nonce, counter)`; `Cipher.getInstance("ChaCha20-Poly1305")` with `IvParameterSpec(nonce)`.
3. Understand the 12-byte nonce, 32-byte key, initial counter of the raw stream, and internally managed counter in AEAD.
4. Recognize that raw ciphertext equals plaintext length, while AEAD ciphertext appends a **16-byte tag**.
5. Feed AAD into `cipher.updateAAD(...)` **before** the payload to authenticate header metadata without encrypting it.
6. Handle `AEADBadTagException` on decryption and avoid releasing plaintext before tag verification finishes.
7. Design nonces that **never repeat with the same key**, and understand risks across threads, instances, and restarts.
8. Compare exact bytes against RFC 8439 known-answer tests for both raw ChaCha20 and ChaCha20-Poly1305.
9. Package an envelope with version, nonce, ciphertext, and tag, rejecting malformed or tampered data.
10. Test invalid parameter specs, wrong nonce sizes, wrong AAD, bit-flipped ciphertext/tag, and truncated messages.

## 2. Technical Comparison Table

| Feature | Raw ChaCha20 | ChaCha20-Poly1305 (AEAD) |
|---|---|---|
| `Cipher` transformation | `"ChaCha20"` | `"ChaCha20-Poly1305"` |
| Cryptographic foundation | ChaCha20 stream cipher | ChaCha20 + one-time Poly1305 authenticator |
| Key | 32 bytes (256 bits) | 32 bytes (256 bits) |
| IETF-variant nonce | 12 bytes (96 bits) | 12 bytes (96 bits) |
| `AlgorithmParameterSpec` | `ChaCha20ParameterSpec` | `IvParameterSpec` |
| Caller passes counter | Yes, `int initialCounter` | No; AEAD computes counters per RFC formula |
| `updateAAD` | Not supported | Yes, before payload data |
| Encrypting `n` bytes | Outputs `n` bytes | Outputs `n+16` bytes (ciphertext + tag) |
| Ciphertext tamper check | **No** | **Yes**, via tag |
| Decryption with wrong key/nonce | May yield garbage bytes without throwing an integrity error | Fails verification and throws an error |
| Tag authentication | None | 16-byte Poly1305 tag |
| Role in protocol design | Primitive, not standalone authenticated messaging | Standard AEAD, requiring proper nonce/key/protocol |
| Java 11 API | Available since JEP 329 | Available since JEP 329 |

Having a `ChaCha20`-type key does not mean you can swap transformation names at runtime while keeping all parameters identical. The two modes are **configuration-incompatible** and cannot replace one another when a protocol specifies one mode.

## 3. Why Does Raw ChaCha20 Not Guarantee Integrity?

ChaCha20 is a stream cipher. Given plaintext `P` and keystream `S` generated from key, nonce, and counter, ciphertext is:

```text
Encrypt: C = P XOR S
Decrypt: P = C XOR S
```

If someone modifies the ciphertext to `C' = C XOR Δ`, the decrypted plaintext becomes:

```text
P' = C' XOR S
   = (P XOR S XOR Δ) XOR S
   = P XOR Δ
```

Flipping a bit in the ciphertext flips the corresponding bit in the plaintext with no detection mechanism in the stream cipher itself. Therefore, a request containing `role=user`, `amount=...`, transaction status, or structured data must never be trusted if merely decrypted by raw ChaCha20. Even if the output bytes appear to be valid JSON/UTF-8, that **does not prove the sender created that content**.

Raw ChaCha20 also has no padding or tag; for a `byte[]` with `plaintext.length == n`, `doFinal` produces `length == n`. To detect tampering, you cannot merely check "did decryption produce readable text?". Use an authenticated AEAD mode.

### 3.1 Raw ChaCha20 Has a Counter

Java 11's `ChaCha20ParameterSpec` holds a 12-byte nonce and an `int` initial counter. The counter is the **block position within the keystream**, not a message ID or nonce replacement. Each ChaCha20 block generates 64 bytes. A multi-block message consumes consecutive counters; never reuse overlapping keystream ranges by only changing the starting counter for another message.

Illustrative raw-mode snippet, not a standalone program (`secretKey` and `plaintext` must be prepared):

```java
byte[] nonce = new byte[12];
new SecureRandom().nextBytes(nonce);

Cipher raw = Cipher.getInstance("ChaCha20");
raw.init(Cipher.ENCRYPT_MODE, secretKey,
        new ChaCha20ParameterSpec(nonce, 1));
byte[] ciphertext = raw.doFinal(plaintext);
```

Requires importing `SecureRandom`, `Cipher`, and `ChaCha20ParameterSpec`. On decryption, you must use the same key, nonce, and initial counter. Counter 1 matches RFC 8439 encryption test vectors; there is no rule saying "any data stream can arbitrarily reuse a nonce just by changing the counter".

## 4. AEAD: What Does ChaCha20-Poly1305 Authenticate?

ChaCha20-Poly1305 is an **Authenticated Encryption with Associated Data** construction. It encrypts plaintext with ChaCha20 and uses Poly1305 to authenticate ciphertext and AAD, yielding output in the form:

```text
Input:
    key = 32 bytes
    nonce = 12 bytes
    plaintext = n bytes
    AAD = metadata bytes (may be empty)

Encrypt:
    ChaCha20-Poly1305(key, nonce, plaintext, AAD)

Output:
    ciphertext (n bytes) || authentication tag (16 bytes)
```

**AAD — Additional Authenticated Data** can include protocol version, message type, sequence number, verified tenant ID, content type, key ID, record metadata, or header bytes that need protection without encryption. AAD is **authenticated, not encrypted**. If a sensitive metadata field must stay secret, never put it in public AAD as if AAD were ciphertext.

To decrypt successfully, both parties must pass the **exact same AAD byte sequence in the exact same order**. Any change to AAD or ciphertext/tag causes a tag mismatch. `Cipher.doFinal(...)` in decrypt mode throws `AEADBadTagException` when verification fails. Never use plaintext from a failed decryption to parse, write production files, or update business state.

### 4.1 The AEAD Counter Is Not Set by the Application

RFC 8439 reserves ChaCha20 block counter **0** to generate the one-time Poly1305 key. Payload encryption uses block counter **1** and increments with message size. These steps are part of **the ChaCha20-Poly1305 definition**, not parameters callers may customize arbitrarily.

Hence Java 11 requires:

```java
Cipher aead = Cipher.getInstance("ChaCha20-Poly1305");
aead.init(Cipher.ENCRYPT_MODE, secretKey,
        new IvParameterSpec(nonce12));
aead.updateAAD(metadata);
byte[] ciphertextAndTag = aead.doFinal(plaintext);
```

This is an excerpt; import `Cipher` and `IvParameterSpec`, and declare the 256-bit key, 12-byte nonce, and metadata byte array. **Do not** pass `ChaCha20ParameterSpec` to AEAD. Passing that type to SunJCE throws `InvalidAlgorithmParameterException`.

This AEAD mode has a **fixed 128-bit** tag per its construction. Never truncate the tag to 8 bytes to save bandwidth, and never treat the 16-byte tag as space for a nonce. Tag and nonce are distinct wire format fields.

### 4.2 AAD Must Be Supplied Before Payload

`Cipher.updateAAD(...)` must finish before starting `update(...)` or `doFinal(...)` on data to encrypt/decrypt:

```java
Cipher encrypt = Cipher.getInstance("ChaCha20-Poly1305");
encrypt.init(Cipher.ENCRYPT_MODE, key, new IvParameterSpec(nonce));
encrypt.updateAAD(versionAndType);
encrypt.updateAAD(verifiedTenantContext);
byte[] output = encrypt.doFinal(plaintext);
```

The two `updateAAD` calls above concatenate AAD bytes in order. Decryption must supply the exact same order and encoding. Never concatenate metadata as ad-hoc strings across parties without agreeing on charset, delimiters, length prefixes, and Unicode normalization; differing by **even one byte** causes authentication to fail.

## 5. Essential Java 11 APIs

| Role | Call |
|---|---|
| Generate 256-bit key | `KeyGenerator.getInstance("ChaCha20")`, `init(256)`, `generateKey()` |
| Import safely managed raw key | `new SecretKeySpec(keyBytes, "ChaCha20")` |
| Select stream cipher | `Cipher.getInstance("ChaCha20")` |
| Select AEAD | `Cipher.getInstance("ChaCha20-Poly1305")` |
| Raw parameter | `new ChaCha20ParameterSpec(nonce12, counter)` |
| AEAD parameter | `new IvParameterSpec(nonce12)` |
| Select encrypt | `cipher.init(Cipher.ENCRYPT_MODE, key, params)` |
| Select decrypt | `cipher.init(Cipher.DECRYPT_MODE, key, params)` |
| Authenticate metadata | `cipher.updateAAD(aad)` — AEAD only |
| Complete encrypt/decrypt | `cipher.doFinal(data)` |
| AEAD authentication failure | `AEADBadTagException` |
| Random nonce | `SecureRandom.nextBytes(nonce12)` |

**Shared configuration:** both use 256-bit ChaCha20 keys and 12-byte IETF nonces.  
**Different configuration:** raw takes `ChaCha20ParameterSpec` + counter, AEAD takes `IvParameterSpec`; raw lacks tag/AAD, AEAD has both.

These transformations entered JDK 11 via **JEP 329** in SunJCE; another runtime/provider may lack full support or use provider-specific error details. When deploying, choose a supported provider per policy, use `getInstance(...)`, and verify with test vectors rather than guessing from OS names.

## 6. Java 11 Example 1 — Raw Misses Tampering, AEAD Catches It

The first demo generates a key with `KeyGenerator` and **two independent nonces** from `SecureRandom`: one for raw, one for AEAD. It encrypts the same Vietnamese plaintext, tests round-trips, and deliberately flips one ciphertext byte. In raw mode, decrypted output changes with no authentication exception. In AEAD mode, modifying ciphertext or AAD is rejected.

Save as **`ChaChaModesDemo.java`**:

```java
import java.nio.charset.StandardCharsets;
import java.security.SecureRandom;
import java.util.Arrays;
import javax.crypto.AEADBadTagException;
import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.ChaCha20ParameterSpec;
import javax.crypto.spec.IvParameterSpec;

public class ChaChaModesDemo {
    static byte[] nonce() {
        byte[] bytes = new byte[12];
        new SecureRandom().nextBytes(bytes);
        return bytes;
    }

    static byte[] raw(int operation, SecretKey key,
                      byte[] nonce, byte[] message) throws Exception {
        Cipher cipher = Cipher.getInstance("ChaCha20");
        cipher.init(operation, key, new ChaCha20ParameterSpec(nonce, 1));
        return cipher.doFinal(message);
    }

    static byte[] aead(int operation, SecretKey key, byte[] nonce,
                       byte[] aad, byte[] data) throws Exception {
        Cipher cipher = Cipher.getInstance("ChaCha20-Poly1305");
        cipher.init(operation, key, new IvParameterSpec(nonce));
        cipher.updateAAD(aad);
        return cipher.doFinal(data);
    }

    public static void main(String[] args) throws Exception {
        KeyGenerator generator = KeyGenerator.getInstance("ChaCha20");
        generator.init(256);
        SecretKey key = generator.generateKey();

        byte[] plaintext = "Xin chào ChaCha20!".getBytes(StandardCharsets.UTF_8);
        byte[] aad = "record-type=v1".getBytes(StandardCharsets.UTF_8);
        byte[] rawNonce = nonce();
        byte[] aeadNonce = nonce();

        byte[] rawCiphertext = raw(Cipher.ENCRYPT_MODE, key,
                rawNonce, plaintext);
        byte[] rawRoundTrip = raw(Cipher.DECRYPT_MODE, key,
                rawNonce, rawCiphertext);

        System.out.println("key-bytes=" + key.getEncoded().length);
        System.out.println("nonce-bytes=" + aeadNonce.length);
        System.out.println("raw-same-length="
                + (rawCiphertext.length == plaintext.length));
        System.out.println("raw-roundtrip="
                + Arrays.equals(rawRoundTrip, plaintext));

        byte[] modified = rawCiphertext.clone();
        modified[0] ^= 1;
        byte[] unchecked = raw(Cipher.DECRYPT_MODE, key, rawNonce, modified);
        System.out.println("raw-tampering-goes-undetected="
                + !Arrays.equals(unchecked, plaintext));

        byte[] sealed = aead(Cipher.ENCRYPT_MODE, key, aeadNonce,
                aad, plaintext);
        byte[] opened = aead(Cipher.DECRYPT_MODE, key, aeadNonce,
                aad, sealed);
        System.out.println("aead-extra-tag-bytes="
                + (sealed.length - plaintext.length));
        System.out.println("aead-roundtrip="
                + Arrays.equals(opened, plaintext));

        byte[] modifiedAead = sealed.clone();
        modifiedAead[0] ^= 1;
        try {
            aead(Cipher.DECRYPT_MODE, key, aeadNonce, aad, modifiedAead);
            throw new AssertionError("Tampered AEAD accepted");
        } catch (AEADBadTagException expected) {
            System.out.println("aead-tampering-rejected=true");
        }

        byte[] wrongAad = "record-type=v2".getBytes(StandardCharsets.UTF_8);
        try {
            aead(Cipher.DECRYPT_MODE, key, aeadNonce, wrongAad, sealed);
            throw new AssertionError("Wrong AAD accepted");
        } catch (AEADBadTagException expected) {
            System.out.println("wrong-aad-rejected=true");
        }
    }
}
```

Run:

```bash
javac --release 11 -encoding UTF-8 ChaChaModesDemo.java
java ChaChaModesDemo
```

**Verified stdout (key and nonce change every run, yet conclusions remain stable):**

```text
key-bytes=32
nonce-bytes=12
raw-same-length=true
raw-roundtrip=true
raw-tampering-goes-undetected=true
aead-extra-tag-bytes=16
aead-roundtrip=true
aead-tampering-rejected=true
wrong-aad-rejected=true
```

**Reading the results:**

1. `key-bytes=32` and `nonce-bytes=12` confirm properly sized parameters.
2. `raw-same-length=true`: the stream cipher adds no authentication tag.
3. `raw-roundtrip=true` proves raw mode symmetrically encrypts/decrypts with matching key/nonce/counter, **not** that it resists tampering.
4. `raw-tampering-goes-undetected=true`: flipping a ciphertext bit and decrypting alters the plaintext, yet raw `Cipher` **does not** report an integrity violation.
5. `aead-extra-tag-bytes=16`: AEAD appends a 16-byte tag.
6. `aead-roundtrip=true`: matching key/nonce/AAD/tag recovers plaintext.
7. `aead-tampering-rejected=true`: modified ciphertext causes authentication failure.
8. `wrong-aad-rejected=true`: differing AAD from encryption also causes authentication failure; this is how headers and metadata are protected.

**Note:** The demo prints only lengths and booleans, never raw keys or private material. The helpers create a new `Cipher` per encrypt/decrypt call, avoiding sharing mutable `Cipher` objects across threads.

## 7. Java 11 Example 2 — Official RFC 8439 Vectors

Round-trip tests alone do not prove standard compliance: two encrypt/decrypt calls sharing the same formatting bug can still invert each other. Therefore, **known-answer tests** using RFC-published keys, nonces, AAD, and ciphertexts/tags are required.

### 7.1 Raw ChaCha20, RFC 8439 Section 2.4.2

- 32-byte key: `00 01 02 ... 1f`.
- 12-byte nonce: `000000000000004a00000000`.
- Initial counter: `1`.
- 114-byte ASCII plaintext starting with `Ladies and Gentlemen...`.
- Ciphertext matches expected hex from RFC 8439.

### 7.2 AEAD ChaCha20-Poly1305, RFC 8439 Section 2.8.2

- 32-byte key: `80 81 82 ... 9f`.
- Nonce: `070000004041424344454647`.
- AAD: `50515253c0c1c2c3c4c5c6c7`.
- Same 114-byte plaintext.
- Expected output consists of 114 ciphertext bytes followed by tag `1ae10b594f09e26a7e902ecbd0600691` (16 bytes).

This dataset is **public** because it is a test vector; **never use hardcoded keys and nonces from vectors to encrypt real content**.

Save as **`Rfc8439ChaChaVectorsDemo.java`**:

```java
import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import javax.crypto.Cipher;
import javax.crypto.spec.ChaCha20ParameterSpec;
import javax.crypto.spec.IvParameterSpec;
import javax.crypto.spec.SecretKeySpec;

public class Rfc8439ChaChaVectorsDemo {
    static byte[] hex(String value) {
        String s = value.replaceAll("\\s+", "");
        if ((s.length() & 1) != 0) throw new IllegalArgumentException("Odd hex");
        byte[] data = new byte[s.length() / 2];
        for (int i = 0; i < data.length; i++) {
            data[i] = (byte) Integer.parseInt(s.substring(i * 2, i * 2 + 2), 16);
        }
        return data;
    }

    static void checkRaw(byte[] plaintext) throws Exception {
        byte[] key = hex(
                "000102030405060708090a0b0c0d0e0f"
              + "101112131415161718191a1b1c1d1e1f");
        byte[] nonce = hex("000000000000004a00000000");
        byte[] expected = hex(
                "6e2e359a2568f98041ba0728dd0d6981"
              + "e97e7aec1d4360c20a27afccfd9fae0b"
              + "f91b65c5524733ab8f593dabcd62b357"
              + "1639d624e65152ab8f530c359f0861d8"
              + "07ca0dbf500d6a6156a38e088a22b65e"
              + "52bc514d16ccf806818ce91ab7793736"
              + "5af90bbf74a35be6b40b8eedf2785e42"
              + "874d");

        SecretKeySpec secret = new SecretKeySpec(key, "ChaCha20");
        Cipher cipher = Cipher.getInstance("ChaCha20");
        cipher.init(Cipher.ENCRYPT_MODE, secret,
                new ChaCha20ParameterSpec(nonce, 1));
        byte[] actual = cipher.doFinal(plaintext);
        boolean matches = Arrays.equals(expected, actual);
        System.out.println("rfc8439-raw-vector=" + matches);
        if (!matches) throw new AssertionError("RFC 8439 section 2.4.2 mismatch");
    }

    static void checkAead(byte[] plaintext) throws Exception {
        byte[] key = hex(
                "808182838485868788898a8b8c8d8e8f"
              + "909192939495969798999a9b9c9d9e9f");
        byte[] nonce = hex("070000004041424344454647");
        byte[] aad = hex("50515253c0c1c2c3c4c5c6c7");
        byte[] expectedCiphertext = hex(
                "d31a8d34648e60db7b86afbc53ef7ec2"
              + "a4aded51296e08fea9e2b5a736ee62d6"
              + "3dbea45e8ca9671282fafb69da92728b"
              + "1a71de0a9e060b2905d6a5b67ecd3b36"
              + "92ddbd7f2d778b8c9803aee328091b58"
              + "fab324e4fad675945585808b4831d7bc"
              + "3ff4def08e4b7a9de576d26586cec64b"
              + "6116");
        byte[] expectedTag = hex("1ae10b594f09e26a7e902ecbd0600691");
        byte[] expected = new byte[expectedCiphertext.length + expectedTag.length];
        System.arraycopy(expectedCiphertext, 0, expected, 0,
                expectedCiphertext.length);
        System.arraycopy(expectedTag, 0, expected,
                expectedCiphertext.length, expectedTag.length);

        SecretKeySpec secret = new SecretKeySpec(key, "ChaCha20");
        Cipher cipher = Cipher.getInstance("ChaCha20-Poly1305");
        cipher.init(Cipher.ENCRYPT_MODE, secret, new IvParameterSpec(nonce));
        cipher.updateAAD(aad);
        byte[] actual = cipher.doFinal(plaintext);
        boolean matches = Arrays.equals(expected, actual);
        System.out.println("rfc8439-aead-vector=" + matches);
        System.out.println("rfc8439-aead-tag-at-end="
                + Arrays.equals(expectedTag,
                        Arrays.copyOfRange(actual, plaintext.length,
                                actual.length)));
        if (!matches) throw new AssertionError("RFC 8439 section 2.8.2 mismatch");

        Cipher decrypt = Cipher.getInstance("ChaCha20-Poly1305");
        decrypt.init(Cipher.DECRYPT_MODE, secret, new IvParameterSpec(nonce));
        decrypt.updateAAD(aad);
        byte[] opened = decrypt.doFinal(actual);
        System.out.println("rfc8439-aead-decryption="
                + Arrays.equals(plaintext, opened));
    }

    public static void main(String[] args) throws Exception {
        byte[] plaintext = (
                "Ladies and Gentlemen of the class of '99: "
                + "If I could offer you only one tip for the future, "
                + "sunscreen would be it.").getBytes(StandardCharsets.US_ASCII);
        System.out.println("plaintext-bytes=" + plaintext.length);
        checkRaw(plaintext);
        checkAead(plaintext);
    }
}
```

```bash
javac --release 11 -encoding UTF-8 Rfc8439ChaChaVectorsDemo.java
java Rfc8439ChaChaVectorsDemo
```

```text
plaintext-bytes=114
rfc8439-raw-vector=true
rfc8439-aead-vector=true
rfc8439-aead-tag-at-end=true
rfc8439-aead-decryption=true
```

Analysis: `rfc8439-raw-vector=true` proves raw ChaCha20 with counter 1 yields the exact RFC ciphertext. `rfc8439-aead-vector=true` checks the **entire** ciphertext+tag, not just lengths. `rfc8439-aead-tag-at-end=true` proves the tag is appended **at the end of output**. `rfc8439-aead-decryption=true` verifies decrypting with matching AAD restores the original plaintext. When interoperating across Java/Go/Rust/OpenSSL, these vectors catch nonce/counter/endianness/tag-layout bugs.

**Document version:** RFC 8439 supersedes RFC 7539 and incorporates errata; use RFC 8439 as the current reference. Java 11's JEP 329 may mention RFC 7539 for historical context at feature introduction, while current practice should verify against RFC 8439.

## 8. Java 11 Example 3 — AEAD Envelope with Version, Nonce, Tag

Receivers usually get a `byte[]` from a file or network without the nonce passed in a separate API parameter. A structured wire format is needed, and **headers with security significance must be bound into AAD**.

Illustrative format example:

```text
offset      0          1               13                  N
            | version | 12-byte nonce | n-byte ciphertext | 16-byte tag |
```

Total size: `plaintext.length + 1 + 12 + 16 = n + 29` bytes. This format suffices for a **single-record** exercise, not a production protocol with key IDs, sequence numbers, quotas, negotiation, and replay tracking.

The program:

- Seals with a **fresh** nonce from `SecureRandom` per message.
- Uses version 1 and passes the version byte into `updateAAD` to protect that header field itself; adds AAD metadata `tenant=42;record=v1`.
- Preserves the 16-byte tag at the end of ciphertext.
- `open` checks minimum length and version, extracts the nonce and ciphertext+tag, and supplies the exact AAD.
- Rejects messages with a bad tag, modified nonce, modified AAD, modified version, or truncation.

Save as **`ChaChaEnvelopeDemo.java`**:

```java
import java.nio.charset.StandardCharsets;
import java.security.SecureRandom;
import java.util.Arrays;
import javax.crypto.AEADBadTagException;
import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.IvParameterSpec;

public class ChaChaEnvelopeDemo {
    private static final byte VERSION = 1;
    private static final int NONCE_BYTES = 12;
    private static final int TAG_BYTES = 16;
    private static final SecureRandom RANDOM = new SecureRandom();

    public static byte[] seal(SecretKey key, byte[] aad,
                              byte[] plaintext) throws Exception {
        byte[] nonce = new byte[NONCE_BYTES];
        RANDOM.nextBytes(nonce);

        Cipher cipher = Cipher.getInstance("ChaCha20-Poly1305");
        cipher.init(Cipher.ENCRYPT_MODE, key, new IvParameterSpec(nonce));
        cipher.updateAAD(new byte[]{VERSION});
        cipher.updateAAD(aad);
        byte[] ciphertextAndTag = cipher.doFinal(plaintext);

        byte[] envelope = new byte[1 + NONCE_BYTES
                + ciphertextAndTag.length];
        envelope[0] = VERSION;
        System.arraycopy(nonce, 0, envelope, 1, NONCE_BYTES);
        System.arraycopy(ciphertextAndTag, 0, envelope,
                1 + NONCE_BYTES, ciphertextAndTag.length);
        return envelope;
    }

    public static byte[] open(SecretKey key, byte[] aad, byte[] envelope)
            throws Exception {
        if (envelope.length < 1 + NONCE_BYTES + TAG_BYTES) {
            throw new IllegalArgumentException("Truncated envelope");
        }
        if (envelope[0] != VERSION) {
            throw new IllegalArgumentException("Unsupported envelope version");
        }
        byte[] nonce = Arrays.copyOfRange(
                envelope, 1, 1 + NONCE_BYTES);
        byte[] ciphertextAndTag = Arrays.copyOfRange(
                envelope, 1 + NONCE_BYTES, envelope.length);

        Cipher cipher = Cipher.getInstance("ChaCha20-Poly1305");
        cipher.init(Cipher.DECRYPT_MODE, key, new IvParameterSpec(nonce));
        cipher.updateAAD(new byte[]{VERSION});
        cipher.updateAAD(aad);
        return cipher.doFinal(ciphertextAndTag);
    }

    public static void main(String[] args) throws Exception {
        KeyGenerator generator = KeyGenerator.getInstance("ChaCha20");
        generator.init(256);
        SecretKey key = generator.generateKey();
        byte[] aad = "tenant=42;record=v1"
                .getBytes(StandardCharsets.UTF_8);
        byte[] message = "Bản ghi bí mật".getBytes(StandardCharsets.UTF_8);

        byte[] envelope = seal(key, aad, message);
        byte[] recovered = open(key, aad, envelope);
        System.out.println("version=" + envelope[0]);
        System.out.println("header-bytes=" + (1 + NONCE_BYTES));
        System.out.println("tag-bytes=" + TAG_BYTES);
        System.out.println("envelope-overhead="
                + (envelope.length - message.length));
        System.out.println("roundtrip="
                + Arrays.equals(message, recovered));

        byte[] badTag = envelope.clone();
        badTag[badTag.length - 1] ^= 1;
        try {
            open(key, aad, badTag);
            throw new AssertionError("Bad tag unexpectedly accepted");
        } catch (AEADBadTagException expected) {
            System.out.println("bad-tag-rejected=true");
        }

        byte[] badNonce = envelope.clone();
        badNonce[1] ^= 1;
        try {
            open(key, aad, badNonce);
            throw new AssertionError("Bad nonce unexpectedly accepted");
        } catch (AEADBadTagException expected) {
            System.out.println("changed-nonce-rejected=true");
        }

        try {
            open(key, "tenant=43;record=v1"
                    .getBytes(StandardCharsets.UTF_8), envelope);
            throw new AssertionError("Bad AAD unexpectedly accepted");
        } catch (AEADBadTagException expected) {
            System.out.println("changed-aad-rejected=true");
        }

        byte[] badVersion = envelope.clone();
        badVersion[0] = 2;
        try {
            open(key, aad, badVersion);
            throw new AssertionError("Unsupported version accepted");
        } catch (IllegalArgumentException expected) {
            System.out.println("bad-version-rejected=true");
        }

        try {
            open(key, aad, Arrays.copyOf(envelope, 10));
            throw new AssertionError("Truncation accepted");
        } catch (IllegalArgumentException expected) {
            System.out.println("truncated-rejected=true");
        }
    }
}
```

```bash
javac --release 11 -encoding UTF-8 ChaChaEnvelopeDemo.java
java ChaChaEnvelopeDemo
```

```text
version=1
header-bytes=13
tag-bytes=16
envelope-overhead=29
roundtrip=true
bad-tag-rejected=true
changed-nonce-rejected=true
changed-aad-rejected=true
bad-version-rejected=true
truncated-rejected=true
```

**Meaning and boundaries of the example:**

1. `header-bytes=13` = 1-byte version + 12-byte nonce; the nonce is public metadata, **not a key**.
2. `envelope-overhead=29` = 1 + 12 + 16 bytes; 16-byte tag at the end.
3. `roundtrip=true` is valid authenticated decryption.
4. `bad-tag-rejected=true` and `changed-nonce-rejected=true` verify the tag binds ciphertext to the exact nonce.
5. `changed-aad-rejected=true` shows the tag also binds to supplied metadata.
6. `bad-version-rejected=true` shows the protocol does not blindly interpret an unknown version or silently downgrade.
7. `truncated-rejected=true`: minimum-length check rejects before passing data to `Cipher`.
8. In real systems, enforce maximum length before allocating; when decoding external input, avoid trusting client-supplied metadata for tenant authorization. **AAD is authenticated under the key, but access rights must still be checked by the application.**

The envelope demo **does not automatically prevent replays**. An attacker replaying an identical version/nonce/ciphertext/tag still passes cryptographic verification if key and AAD match; the protocol needs sequence numbers, timestamps/windows, or message IDs with processed-state tracking if replay causes harm.

## 9. Java 11 Example 4 — Verifying Wrong Parameter Specs

Even though nonce and key share the same byte sizes, raw mode and AEAD accept **different parameter types**. This example verifies negative cases; the key is a public test byte array, not a production secret. Raw and AEAD receive **two different nonces** to avoid reusing `(key, nonce)` across modes.

Save as **`ChaChaParameterRulesDemo.java`**:

```java
import java.security.InvalidAlgorithmParameterException;
import java.util.Arrays;
import javax.crypto.Cipher;
import javax.crypto.spec.ChaCha20ParameterSpec;
import javax.crypto.spec.IvParameterSpec;
import javax.crypto.spec.SecretKeySpec;

public class ChaChaParameterRulesDemo {
    public static void main(String[] args) throws Exception {
        byte[] bytes = new byte[32];
        for (int i = 0; i < bytes.length; i++) {
            bytes[i] = (byte) (i + 1);
        }
        SecretKeySpec key = new SecretKeySpec(bytes, "ChaCha20");
        byte[] nonce = new byte[12];
        byte[] differentNonce = new byte[12];
        for (int i = 0; i < nonce.length; i++) {
            nonce[i] = (byte) (10 + i);
            differentNonce[i] = (byte) (30 + i);
        }

        try {
            new ChaCha20ParameterSpec(new byte[11], 1);
            throw new AssertionError("Invalid raw nonce length was accepted");
        } catch (IllegalArgumentException expected) {
            System.out.println("raw-nonce-11-rejected=true");
        }

        try {
            Cipher.getInstance("ChaCha20").init(
                    Cipher.ENCRYPT_MODE, key, new IvParameterSpec(nonce));
            throw new AssertionError("Wrong raw parameters accepted");
        } catch (InvalidAlgorithmParameterException expected) {
            System.out.println("raw-ivspec-rejected=true");
        }

        try {
            Cipher.getInstance("ChaCha20-Poly1305").init(
                    Cipher.ENCRYPT_MODE, key,
                    new ChaCha20ParameterSpec(differentNonce, 1));
            throw new AssertionError("Wrong AEAD parameters accepted");
        } catch (InvalidAlgorithmParameterException expected) {
            System.out.println("aead-counter-spec-rejected=true");
        }

        try {
            Cipher.getInstance("ChaCha20-Poly1305").init(
                    Cipher.ENCRYPT_MODE, key, new IvParameterSpec(new byte[8]));
            throw new AssertionError("Short AEAD nonce accepted");
        } catch (InvalidAlgorithmParameterException expected) {
            System.out.println("aead-nonce-8-rejected=true");
        }

        Cipher raw = Cipher.getInstance("ChaCha20");
        raw.init(Cipher.ENCRYPT_MODE, key, new ChaCha20ParameterSpec(nonce, 1));
        try {
            raw.updateAAD(new byte[]{1});
            throw new AssertionError("Raw ChaCha20 accepted AAD");
        } catch (IllegalStateException expected) {
            System.out.println("raw-aad-not-supported=true");
        }

        byte[] message = new byte[100];
        Arrays.fill(message, (byte) 42);
        byte[] ciphertext = raw.doFinal(message);
        System.out.println("raw-length-unchanged="
                + (ciphertext.length == message.length));

        Cipher aead = Cipher.getInstance("ChaCha20-Poly1305");
        aead.init(Cipher.ENCRYPT_MODE, key, new IvParameterSpec(differentNonce));
        aead.updateAAD(new byte[]{1});
        byte[] sealed = aead.doFinal(message);
        System.out.println("aead-length-plus-16="
                + (sealed.length == message.length + 16));
    }
}
```

```bash
javac --release 11 -encoding UTF-8 ChaChaParameterRulesDemo.java
java ChaChaParameterRulesDemo
```

```text
raw-nonce-11-rejected=true
raw-ivspec-rejected=true
aead-counter-spec-rejected=true
aead-nonce-8-rejected=true
raw-aad-not-supported=true
raw-length-unchanged=true
aead-length-plus-16=true
```

- `raw-nonce-11-rejected`: `ChaCha20ParameterSpec` requires an exact 12-byte nonce.
- `raw-ivspec-rejected`: raw mode does not take `IvParameterSpec`.
- `aead-counter-spec-rejected`: AEAD does not take `ChaCha20ParameterSpec`.
- `aead-nonce-8-rejected`: IETF AEAD requires a 12-byte nonce.
- `raw-aad-not-supported`: raw ChaCha20 has no AAD.
- `raw-length-unchanged`, `aead-length-plus-16`: format size difference.
- The test creates a **new `Cipher`** for each failed initialization so error state never leaks into subsequent checks.

**Never automatically fall back to raw** if AEAD throws a parameter error or bad tag. Those are configuration/protocol errors to fix, not a hint that "the server wants weaker encryption".

## 10. Proper Nonce Management

**Most important encryption requirement:** never reuse the **same `(key, nonce)` pair** across two encryptions. This applies to both raw ChaCha20 and AEAD.

### 10.1 Consequences on Raw ChaCha20

If two plaintexts share key/nonce and an overlapping counter range, keystream `S` repeats:

```text
C1 = P1 XOR S
C2 = P2 XOR S
C1 XOR C2 = P1 XOR P2
```

An attacker can exploit the relationship between the two plaintexts, especially with predictable structure. "Incrementing counter from 1 to 2" is not a general nonce solution: multi-block messages can overlap counter ranges, and all senders would have to track used ranges consistently.

### 10.2 Consequences on ChaCha20-Poly1305

In AEAD, key+nonce reuse also repeats the **one-time Poly1305 key**, threatening both confidentiality and integrity. Never treat changing AAD or version as a safe excuse to reuse a nonce. Different keys have independent nonce namespaces, yet while the same key remains active, nonces must never repeat.

Suitable options depending on system requirements:

| Nonce strategy | When useful | What must be guarded |
|---|---|---|
| `SecureRandom` 12 bytes | Encryptions per key are bounded and tiny collision risk is acceptable | Cumulative birthday-bound collision risk; rotation and quotas |
| Unique 96-bit per-key counter | Protocol has durable, strict state | Prevent reset/rollback on crash, backup restore, or restart |
| Exclusive per-node prefix + counter | Multiple workers/instances share a key per designed protocol | Disjoint prefixes, atomic counter increments, node ID/snapshot safety |
| Central nonce allocation service | Want one authority enforcing uniqueness | Durability, duplicate issuance or timeouts, idempotency, access control |

`SecureRandom` fits demos here and applications with bounded message/key budgets, **but does not guarantee zero collisions forever**. For billions of records or multiple instances sharing a key, estimate collision risk and prefer properly managed counters, nonce-space partitioning, and key rotation.

**Never use `new Random()`, low-resolution system clocks, process IDs, or arbitrarily truncated UUIDs** as an unverified uniqueness scheme. Multi-threaded systems must dispense nonces safely within each key's scope; multiple instances independently starting counters at 0 under a shared key is a dangerous bug.

### 10.3 32-Bit Counter and Per-Message Limit

IETF ChaCha20 has 64-byte blocks and a 32-bit block counter; AEAD uses block 0 for the Poly1305 key and encrypts from counter 1. Hence a single nonce cannot encrypt unbounded data without counter overflow. For large files or long streams, design byte-bounded records with a **fresh nonce per record**, binding sequence number and length in AAD.

Never pass gigabytes in a single `doFinal` call if memory/quotas cannot support it. Use independent AEAD records or a reviewed streaming AEAD library with proper framing, nonces, tags, and error handling.

## 11. Tag Validation and Streaming Processing

### 11.1 Do Not Feed Unauthenticated Plaintext to Business Logic

When decrypting AEAD in chunks using `update(...)` followed by `doFinal(...)`, some providers can emit provisional plaintext **before the tag is verified**. Never forward that plaintext to databases, send it to users, decompress it unchecked, parse it with side effects, or write it to public files before `doFinal` verifies the tag.

A safe processing flow:

```text
Receive size-bounded message frame
          |
Parse version, nonce, ciphertext+tag
          |
Resolve key under verified policy
          |
Build exact AAD bytes in exact order
          |
Cipher.init(DECRYPT_MODE)
          |
Cipher.updateAAD(...)
          |
Cipher.doFinal(...) and verify tag
          |
Check schema, authorization, replay
          |
Only now commit data
```

For large payloads, applications can write to a **private isolated staging area** never exposed as a verified file, deleting it on bad tag or atomically moving/committing only after authentication and validation pass (where filesystem semantics support it). For small records, holding plaintext in memory until tag verification is simpler.

### 11.2 What Does a Bad Tag Mean?

`AEADBadTagException` can occur when:

- Ciphertext or tag was altered or lost bytes.
- Wrong nonce, wrong key, or key rotation mismatch.
- AAD differs in bytes/order/charset/metadata.
- Message was truncated or frame/format parser failed.
- Protocol sides disagree on how AAD, ciphertext, and tag are separated.

Do not assume every bad tag indicates an attacker: configuration or serialization bugs produce the same error. However, **never re-decrypt with raw ChaCha20 to salvage "temporary data"**; reject the message, record errors appropriately, and keep keys secret. Avoid exposing overly granular error differences to untrusted callers.

### 11.3 AAD Is Authenticated, Not Authorized

Suppose AAD contains `tenant=42`, yet the caller hasn't been authenticated and the server picks a key from the client-supplied tenant. A valid tag under a key does not prove the caller has access to that tenant. You still need client authentication, key isolation, decryption permissions, and server-verified context. Binding metadata into AAD **prevents undetected tampering**, whereas **authorization** is a separate step.

## 12. Replay Differences and Record Ordering

AEAD authenticates a single message, **not automatically against replays**. An attacker can replay an entire valid old envelope with its valid tag. Decryption can still succeed if the server uses the same key/nonce/AAD. If replaying causes business side effects (payments, privilege changes, data writes), the protocol must check sequence numbers, seen nonces, message IDs, or replay windows.

To enforce ordering, put the sequence number into AAD using an agreed encoding and check state on the server. Do not rely solely on timestamps when clients can skew clocks, or assume TCP preserves message order across multiple connections, queues/retries, or distributed workers.

To prevent cross-protocol misuse, separate keys by purpose/role/direction (client→server, server→client), record type, and version in the key schedule. AAD adds binding, but does not replace using purpose-scoped keys.

## 13. When to Choose ChaCha20-Poly1305 vs. AES-GCM?

Both `AES/GCM/NoPadding` and `ChaCha20-Poly1305` are widely used AEAD choices; both require sound nonce/key design. No blanket speed claim holds on every CPU: AES may benefit from hardware acceleration, while ChaCha20 can shine in software environments, so measure on real workloads/providers.

| Criterion | What to verify |
|---|---|
| Wire protocol contract | Do both sides support the same algorithm/tag/AAD/nonce format? |
| Provider/JDK | Does SunJCE/another vendor implement the transformation and pass RFC KATs? |
| Hardware & performance | Actual latency/throughput at your message sizes |
| Policy & compliance | Does FIPS or internal policy approve the mode? |
| Nonce uniqueness | Is there a collision-free mechanism across threads, processes, restarts, backups? |
| Key distribution | Are keys distributed via an authenticated channel with access control and rotation? |
| Output format | Are tag preservation, versioning, nonce, and sequence properly standardized? |
| Error handling | Are bad tags, huge inputs, malformed records, and timeouts/replays handled safely? |

Java 11 having `Cipher.getInstance("ChaCha20-Poly1305")` **does not** mean every `HttpClient` HTTPS request will automatically negotiate the ChaCha20-Poly1305 TLS cipher suite. **JCE application encryption** is distinct from **JSSE TLS handshake/cipher suite negotiation**. For network transport security, use standard TLS stacks rather than reinventing TLS with a custom envelope.

## 14. Comprehensive Test Matrix

| Test | Setup | Expected result |
|---|---|---|
| Raw round-trip | Correct key/nonce/counter | Plaintext matches |
| Raw output length | `n`-byte input | `n`-byte output |
| Raw ciphertext bit-flip | Flip one ciphertext bit | Plaintext changes, no authentication exception |
| AEAD round-trip | Correct key, nonce, AAD | Plaintext matches |
| AEAD output length | `n`-byte input | `n+16` bytes |
| AEAD ciphertext bit-flip | Flip one ciphertext byte | `AEADBadTagException` |
| AEAD tag bit-flip | Flip last tag byte | `AEADBadTagException` |
| AEAD wrong nonce | Alter nonce in envelope | Decryption fails |
| AEAD wrong AAD | Alter context bytes | Decryption fails |
| AEAD wrong key | Different 256-bit key | Decryption fails |
| Raw short nonce | `ChaCha20ParameterSpec(new byte[11], ...)` | `IllegalArgumentException` |
| Raw wrong spec | `IvParameterSpec` passed to ChaCha20 | Rejected |
| AEAD wrong spec | `ChaCha20ParameterSpec` passed to AEAD | Rejected |
| AEAD 8-byte nonce | `IvParameterSpec(new byte[8])` | Rejected |
| Raw AAD | Call `updateAAD` on raw | Not supported |
| RFC 8439 raw §2.4.2 | Known-answer vector | Exact ciphertext bytes |
| RFC 8439 AEAD §2.8.2 | Known-answer vector | Exact ciphertext and tag |
| Truncated format | Drop nonce/tag or message too short | Rejected; no plaintext committed |
| Unknown version | Unsupported header | Rejected; no downgrade |
| Key/nonce reuse | Two encryptions under same key+nonce | Property/policy tests must detect/disallow |
| Multi-threaded | Concurrent encryption | Nonce manager issues no duplicates; no shared `Cipher` |
| Restart recovery | Restore old snapshot | Must not reset nonce counter with old key |
| Replay | Re-send valid envelope | Application protocol rejects duplicate |
| Huge data | Input exceeds quota | Rejected early; no OOM |
| Streaming decryption | Cipher may emit bytes before tag verification | Do not release plaintext until `doFinal` succeeds |

**Do not test encrypt-decrypt only.** Two functions sharing the same bug in tag placement or counter handling still pass self-round-trips while failing to interoperate with other systems. RFC known-answer vectors provide an independent oracle to check exact bytes.

## 15. Common Mistakes and Fixes

| Mistake | Why dangerous / wrong | Right direction |
|---|---|---|
| Using raw ChaCha20 as authenticated message encryption | Does not detect modified ciphertext | Use ChaCha20-Poly1305 or standard AEAD |
| Using `IvParameterSpec` with raw | Lacks counter and wrong parameter type | Use `ChaCha20ParameterSpec` |
| Using `ChaCha20ParameterSpec` with AEAD | AEAD does not take caller counter | Use `IvParameterSpec` |
| Setting counter manually for AEAD | Violates RFC construction | Let provider manage it |
| Calling `updateAAD` on raw | Stream mode lacks AAD | Choose AEAD when authenticating metadata |
| Passing AAD after starting data | Invalid state order | Supply all AAD before payload |
| Dropping tag during serialization | Decryption cannot authenticate | Preserve full 16-byte tag |
| Swapping nonce and tag offsets | Wrong layout, tag mismatch | Define envelope explicitly |
| Reusing nonce with same key | Breaks confidentiality/integrity | Unique nonce per encryption |
| Generating nonces with `Random`/coarse timestamp | Collision risk | `SecureRandom` or durable counter |
| "Fixing" nonce reuse by changing AAD | Still reuses Poly1305 key | Use distinct nonces and manage uniqueness |
| Mixing raw/AEAD in one protocol without version | Decoder can misinterpret | Authenticated algorithm/version |
| Not validating type/length/key | Exceptions or bad messages | Validate bytes and key policy |
| Falling back to raw decryption on AEAD bad tag | Security downgrade | Reject message; never downgrade |
| Publishing `update` plaintext before tag check | Forged data causes side effects | Wait for `doFinal` verification |
| Thinking AEAD prevents replay | Old tags remain valid | Sequence/message ID/replay window |
| Treating AAD as secret | Metadata remains visible | Encrypt sensitive fields |
| Treating AAD as proof of authorization | Caller could supply wrong metadata | Separate authn/authz and key isolation |
| Using RFC sample key/nonce in production | Test data is public | Secure runtime keys/nonces |
| Arbitrarily logging raw secret keys/plaintext | Data leak | Redact/scope logs |
| Writing Poly1305 or AEAD mode yourself | Easy to botch nonce/counter/tag/padding | Use built-in transformations |
| Citing RFC 7539 while ignoring replacement RFC 8439 | Misses errata/updates | Use RFC 8439 as current reference |
| Thinking JCE AEAD forces TLS to use the same cipher suite | JCE and JSSE are separate layers | Configure/test TLS independently |

## 16. Exercises with Answers

**Exercise 1 — Mode selection.** A system needs to encrypt bank-transfer messages and detect tampering. Should it use raw ChaCha20 or ChaCha20-Poly1305?  
**Answer:** AEAD `ChaCha20-Poly1305` or another standard AEAD. Raw ChaCha20 alone does not verify integrity.

**Exercise 2 — Java parameters.** Write the proper call to initialize raw ChaCha20 in Java 11.  
**Answer:** `Cipher.getInstance("ChaCha20")`; `init(ENCRYPT_MODE, key, new ChaCha20ParameterSpec(nonce12, initialCounter))`.

**Exercise 3 — AEAD parameters.** Is using `ChaCha20ParameterSpec(nonce, 1)` for `"ChaCha20-Poly1305"` valid?  
**Answer:** No. Use `IvParameterSpec(nonce12)`; AEAD manages the counter internally.

**Exercise 4 — AAD.** Metadata `tenant=42;version=1` must be authenticated without being kept secret. Where does it go?  
**Answer:** `updateAAD` in both encrypt and decrypt, with exact matching bytes and order, before payload; also enforce tenant permissions with separate authz.

**Exercise 5 — Output size.** Encrypting `100` bytes with AEAD without an envelope, how many bytes does `doFinal` return?  
**Answer:** `116` bytes, consisting of 100 ciphertext bytes and a 16-byte tag. Prepending a 1-byte version and 12-byte nonce yields a `129`-byte envelope.

**Exercise 6 — Modified ciphertext.** One bit of raw ciphertext is flipped. Does decryption report an error?  
**Answer:** It may report nothing while the corresponding plaintext bit flips. AEAD detects tampering via its tag and rejects.

**Exercise 7 — Wrong AAD.** Encryption AAD is `type=A`; decryption AAD is `type=B`. Can valid plaintext be recovered?  
**Answer:** No, tag verification fails unless authentication is broken in ways the security model rules out.

**Exercise 8 — Nonce.** Two requests under the same key reuse a nonce but have different AAD. Is that allowed?  
**Answer:** No. Different AAD does not make `(key, nonce)` reuse safe.

**Exercise 9 — Streaming.** Decrypting AEAD in chunks and `update` returns bytes before the tag. Can you update the DB right away?  
**Answer:** No. Only publish/commit after `doFinal` succeeds.

**Exercise 10 — Replay.** An envelope with a valid tag is replayed twice. Does AEAD automatically reject the second copy?  
**Answer:** No. The protocol must track sequence/nonce/message ID, replay window, and state.

**Exercise 11 — RFC.** Why are RFC 8439 vectors needed if a round-trip demo already passes?  
**Answer:** Test vectors verify output bytes independently, catching counter, AAD, tag, and serialization bugs.

**Exercise 12 — Key management.** Does a new key mean reusing old nonces is always fine?  
**Answer:** Uniqueness applies per key, but key rotation and nonce namespaces must follow the protocol properly; avoid accidentally restoring an **old key** with previously used counters/nonces.

**Exercise 13 — Large payloads.** Should an unbounded stream be encrypted with a single AEAD nonce?  
**Answer:** No. The counter is finite; use bounded records with fresh nonces and individual tags under a reviewed streaming protocol.

**Exercise 14 — Cryptography and TLS.** Does the `ChaCha20-Poly1305` `Cipher` API automatically enable the matching TLS cipher suite on `HttpClient`?  
**Answer:** No. JCE application encryption and JSSE TLS negotiation are separate layers.

## 17. Still-Applicable Technical References

- [RFC 8439 — ChaCha20 and Poly1305 for IETF Protocols](https://www.rfc-editor.org/rfc/rfc8439): raw stream cipher, Poly1305, AEAD, AAD, 128-bit tag, and known-answer vectors.
- [JEP 329 — ChaCha20 and Poly1305 Cryptographic Algorithms](https://openjdk.org/jeps/329): feature added in JDK 11.
- [Java SE 11 — ChaCha20ParameterSpec](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/javax/crypto/spec/ChaCha20ParameterSpec.html): 12-byte nonce and `int` initial counter for raw mode.
- [Java SE 11 — IvParameterSpec](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/javax/crypto/spec/IvParameterSpec.html): nonce parameter for AEAD.
- [Java SE 11 — Cipher](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/javax/crypto/Cipher.html): `init`, `update`, `updateAAD`, `doFinal`.
- [Java SE 11 — AEADBadTagException](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/javax/crypto/AEADBadTagException.html): handling authentication failure.
- [Java SE 11 — JDK Providers](https://docs.oracle.com/en/java/javase/11/security/oracle-providers.html): transformations supported by SunJCE.
- [Java SE 11 — Security Standard Algorithm Names](https://docs.oracle.com/en/java/javase/11/docs/specs/security/standard-names.html): `ChaCha20`, `ChaCha20-Poly1305`.
- [Java SE 11 — KeyGenerator](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/javax/crypto/KeyGenerator.html): generating secret keys.
- [Java SE 11 — SecureRandom](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/security/SecureRandom.html): generating cryptographically secure random nonces.

**Conclusion:** Java 11 supports **two ChaCha20 configurations that must never be confused**. Raw `ChaCha20` requires `ChaCha20ParameterSpec` with a counter, produces untagged ciphertext, and is **unauthenticated**. `ChaCha20-Poly1305` requires `IvParameterSpec` holding a nonce, supports AAD, and appends a 16-byte tag; received data may be trusted only after tag verification succeeds. Even after picking the right AEAD, security still depends on **non-repeating nonces, key distribution/rotation, replay protection, error handling, and metadata binding**, not just a single `Cipher.doFinal` call.
