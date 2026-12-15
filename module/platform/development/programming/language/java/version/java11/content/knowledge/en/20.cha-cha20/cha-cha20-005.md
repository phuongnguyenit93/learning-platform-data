# Initializing, update, and doFinal with ChaCha20 — Java 11+

## 1. Lesson Objectives

**ChaCha20** is a **stream cipher** that uses a secret key to generate a pseudorandom byte stream (*keystream*) and combines it with data via XOR. Starting in **Java 11**, the JDK implements ChaCha20 and **ChaCha20-Poly1305** through the Java Cryptography Extension (`javax.crypto.Cipher`), per **JEP 329**.

This lesson focuses specifically on the three operations when using `Cipher`:

1. **`init(...)`:** selects encryption/decryption and supplies the key and parameters such as nonce and counter.
2. **`update(...)`:** supplies **a portion** of the input and retrieves whatever output bytes the implementation has processed (if any).
3. **`doFinal(...)`:** processes the final input chunk, **completes a cryptographic operation**, and returns the remaining output; for AEAD, it also generates or verifies the authentication tag.

Especially important: **raw `ChaCha20` and `ChaCha20-Poly1305` are not equivalent in security**.

- `Cipher.getInstance("ChaCha20")` is **stream encryption**: it provides confidentiality but **no authentication tag**, so modified ciphertext does not automatically cause decryption to be rejected.
- `Cipher.getInstance("ChaCha20-Poly1305")` is **AEAD** (*Authenticated Encryption with Associated Data*): it simultaneously protects the **confidentiality and integrity** of the ciphertext and additional authenticated data (*AAD*) with a **16-byte tag**.

When designing new data transmission or storage, **prefer AEAD** such as ChaCha20-Poly1305 or AES-GCM rather than using raw ChaCha20 and assuming it protects against tampering.

All main APIs covered here date from **Java 11** and remain supported today. Examples use `javac --release 11` to ensure syntax and APIs do not rely on newer Java features. The reference standard is **RFC 8439**, the updated document superseding RFC 7539.

## 2. Key, Nonce, Counter, and Tag: What Does Each Do?

| Component | Raw ChaCha20 | ChaCha20-Poly1305 AEAD |
| --- | --- | --- |
| Secret key | **256 bits = 32 bytes** | **256 bits = 32 bytes** |
| Nonce | **96 bits = 12 bytes** | **96 bits = 12 bytes** |
| Counter | **32-bit integer**, passed by the application via `ChaCha20ParameterSpec` | Managed internally by the AEAD algorithm; **not** passed separately |
| Parameter in `Cipher.init` | `new ChaCha20ParameterSpec(nonce, counter)` | `new IvParameterSpec(nonce)` |
| Transformation | `"ChaCha20"` | `"ChaCha20-Poly1305"` |
| AAD | No AAD authentication | Has `updateAAD(...)` before data |
| Encryption output | Ciphertext with the same byte count as plaintext | Ciphertext **plus a 16-byte tag** |
| Tamper check | **None** | Verifies tag during decryption `doFinal`; rejects if invalid |

**The key (`key`)** is secret and must never be transmitted in the clear alongside the ciphertext. You can obtain 32 bytes from `SecureRandom` or an algorithm-appropriate `KeyGenerator`; never use `java.util.Random` to generate security keys.

**The nonce** does not need to be secret, but has a stricter requirement: **for each key, nonces used to encrypt different messages must never collide**. Reusing a **key + nonce** pair can cause ChaCha20 to leak relationships between two plaintexts and severely compromises ChaCha20-Poly1305 authentication.

**The counter** counts 64-byte ChaCha20 keystream blocks. With raw ChaCha20, `ChaCha20ParameterSpec` holds a 12-byte nonce and a 32-bit initial counter. The counter is **not an automatic message sequence number**, and arbitrarily changing the counter is **not a substitute for designing unique nonces**. Never let the counter wrap around within the same keystream.

**The tag** in ChaCha20-Poly1305 is 16 bytes, computed from plaintext/ciphertext, AAD, lengths, and the authentication key per the AEAD standard. It is typically **appended after the ciphertext** in `Cipher.doFinal` output. The receiver must verify the tag **before trusting the plaintext as authentic data**.

### 2.1. Why Doesn't AEAD Accept ChaCha20ParameterSpec?

ChaCha20-Poly1305 uses ChaCha20 in a fixed scheme in RFC 8439: part of the keystream derives a one-time Poly1305 key, while message encryption uses subsequent blocks. The counter is built into the algorithm design and **cannot be arbitrarily chosen by the application** in AEAD parameters.

Correct for Java 11:

```java
byte[] nonce = new byte[12];
// Illustrating parameter types only, not a safe nonce for real encryption.

ChaCha20ParameterSpec streamParams =
        new ChaCha20ParameterSpec(nonce, 1); // For "ChaCha20".

IvParameterSpec aeadParams =
        new IvParameterSpec(nonce);          // For "ChaCha20-Poly1305".
```

This is a **snippet explaining parameter types**; `new byte[12]` is an all-zero nonce, which **must not be reused across multiple encryptions**. The complete program uses `SecureRandom` to generate a fresh random nonce for each encryption in the example.

## 3. Initializing Raw ChaCha20 with Cipher.init

Required imports:

```java
import java.security.SecureRandom;
import javax.crypto.Cipher;
import javax.crypto.spec.ChaCha20ParameterSpec;
import javax.crypto.spec.SecretKeySpec;
```

Generating a key and nonce for **one message**:

```java
SecureRandom random = new SecureRandom();
byte[] keyBytes = new byte[32];   // 256-bit secret key.
byte[] nonce = new byte[12];      // 96-bit nonce.
random.nextBytes(keyBytes);
random.nextBytes(nonce);

SecretKeySpec key = new SecretKeySpec(keyBytes, "ChaCha20");
ChaCha20ParameterSpec params = new ChaCha20ParameterSpec(nonce, 1);

Cipher cipher = Cipher.getInstance("ChaCha20");
cipher.init(Cipher.ENCRYPT_MODE, key, params);
```

This is a **snippet running inside a method** handling `GeneralSecurityException`. `1` is the initial counter for the message in the example, not a requirement that every ChaCha20 protocol uses the same counter; when exchanging data, sender and receiver must agree on the **exact starting counter**.

### 3.1. Cipher.ENCRYPT_MODE and Cipher.DECRYPT_MODE

- `Cipher.ENCRYPT_MODE`: plaintext → ciphertext.
- `Cipher.DECRYPT_MODE`: ciphertext → plaintext, using the **exact same key, nonce, and initial counter** as the corresponding encryption.
- With raw ChaCha20, encryption and decryption both XOR with the same keystream. Consequently, a modified ciphertext byte usually produces a modified plaintext byte **with no authentication error**.

**Do not confuse reusing key/nonce on the decryption side with encrypting multiple messages using the same key/nonce.** Decrypting a ciphertext requires regenerating its matching keystream; reusing key/nonce to **encrypt a second plaintext** is a severe security risk.

### 3.2. Wrong Parameter Sizes

`new ChaCha20ParameterSpec(nonce, counter)` requires an **exact 12-byte nonce**, otherwise throwing `IllegalArgumentException`. `Cipher.init` can also throw `InvalidKeyException` or `InvalidAlgorithmParameterException` if the key/parameter is rejected by the provider.

`new SecretKeySpec(bytes, "ChaCha20")` only attaches an **algorithm name and key bytes**; it does not generate entropy. If `bytes` comes from a short password, key quality remains weak. For passwords, use a password-based KDF and an appropriate storage/derivation design rather than passing `password.getBytes()` as a ChaCha20 key.

## 4. How Do update and doFinal Work?

### 4.1. Single doFinal for the Whole Message

If the data already fits in a single `byte[]`:

```java
byte[] plain = "Xin chào".getBytes(StandardCharsets.UTF_8);

Cipher c = Cipher.getInstance("ChaCha20");
c.init(Cipher.ENCRYPT_MODE, key, params);
byte[] ciphertext = c.doFinal(plain);
```

This snippet requires importing `StandardCharsets` and assumes `key`/`params` are ready. `doFinal(input)` both **consumes input and finishes the operation**. With raw ChaCha20, ciphertext length equals plaintext length.

### 4.2. Multiple update Calls and One doFinal

For large or incrementally arriving input:

```java
int split = 5;
byte[] first = c.update(plain, 0, split);
byte[] last = c.doFinal(plain, split, plain.length - split);
byte[] all = join(first, last);
```

`join` is a concatenation helper defined in the full program in Section 7. For `update` overloads returning `byte[]`, the API can return `null` when no output has been produced yet; **do not assume every `update` call immediately returns the exact byte count passed in** across all modes/providers. The `join` helper therefore accepts `null`.

Key points to remember:

1. `update(input, offset, len)` processes only **the specified slice of input**. `offset` and `len` are measured in **bytes**, not Unicode characters.
2. `update` can be called multiple times, collecting any produced output bytes each time.
3. `doFinal(...)` processes the final slice and finishes. **You must combine outputs from both `update` and `doFinal`**; dropping either produces incomplete data.
4. For AEAD, part of the output **may be buffered** until final authentication; do not depend on specific chunking behavior.
5. Do not feed data for the **same message** into `update` after finalizing with `doFinal`. To encrypt a new message, start a new operation with a **different nonce**.

### 4.3. Writing to Output Buffers or ByteBuffers

`Cipher` provides overloads such as:

```java
int n = c.update(input, inputOffset, inputLength,
                 output, outputOffset);
int m = c.doFinal(lastInput, 0, lastInput.length,
                  output, outputOffset + n);
```

This is an **illustrative snippet**; ensure `output` is large enough for both calls. If the buffer is too small, `ShortBufferException` may be thrown. `c.getOutputSize(inputLength)` helps estimate maximum output size for the current state; **do not assume every `update` produces exactly `inputLength` bytes**, especially with AEAD.

The `update(ByteBuffer input, ByteBuffer output)` and `doFinal(ByteBuffer input, ByteBuffer output)` overloads are useful in NIO pipelines. They advance buffer `position` by bytes read/written; callers must manage `flip()`/`clear()`, `remaining()`, and buffer bounds.

With raw stream ciphers, output typically appears immediately in proportion to input size. With ChaCha20-Poly1305—especially on **decryption**—implementations may buffer until the tag arrives and verifies. **Never pass unauthenticated plaintext to business processors.**

## 5. Initializing ChaCha20-Poly1305 and Using AAD

This is the better choice when both confidentiality and integrity are needed.

### 5.1. init for AEAD

```java
import javax.crypto.spec.IvParameterSpec;

byte[] keyBytes = new byte[32];
byte[] nonce = new byte[12];
SecureRandom rng = new SecureRandom();
rng.nextBytes(keyBytes);
rng.nextBytes(nonce);

SecretKeySpec key = new SecretKeySpec(keyBytes, "ChaCha20");
Cipher aead = Cipher.getInstance("ChaCha20-Poly1305");
aead.init(Cipher.ENCRYPT_MODE, key, new IvParameterSpec(nonce));
```

In AEAD, the parameter is **`IvParameterSpec(nonce)`**, not `ChaCha20ParameterSpec`. The key size remains 32 bytes. In this example, the generated `nonce` is used for **one encryption only** under `keyBytes`.

### 5.2. AAD Is Data That Is Authenticated but Not Encrypted

AAD (*Additional Authenticated Data*) can carry metadata such as protocol version, message type, ID, or context known to both parties:

```java
byte[] aad = "type=text;version=1"
        .getBytes(StandardCharsets.UTF_8);

aead.updateAAD(aad); // REQUIRED before message update/doFinal.
```

AAD **is not encrypted**, so never hide secrets in AAD just because it is "authenticated". During decryption, both sides must supply the **exact same AAD bytes**, or tag verification will fail.

**Important ordering:** with AEAD, pass **all AAD before passing plaintext/ciphertext** into `update` or `doFinal`. Calling `updateAAD` after content processing has begun can throw `IllegalStateException` per the implementation and API contract.

### 5.3. Multi-Part AEAD Encryption

```java
aead.updateAAD(aad);
byte[] part = aead.update(plain, 0, 6);
byte[] finish = aead.doFinal(plain, 6, plain.length - 6);
byte[] ciphertextAndTag = join(part, finish);
```

In this snippet, `plain` and `join` are already defined; this is an **illustrative snippet**. With ChaCha20-Poly1305, complete encryption output consists of:

```text
ciphertext (same byte count as plaintext)
+
Poly1305 authentication tag (16 bytes)
```

For example, a 19-byte UTF-8 plaintext typically yields **35 bytes**, not 19. Do not trim off the last 16 bytes and discard the tag, because the receiver needs it to authenticate.

### 5.4. AEAD Decryption and Authentication Tag Failures

On decryption, the receiver has the **same key**, **same nonce**, and **same AAD**, and receives **ciphertext + tag**:

```java
Cipher decrypt = Cipher.getInstance("ChaCha20-Poly1305");
decrypt.init(Cipher.DECRYPT_MODE,
        key, new IvParameterSpec(nonce));
decrypt.updateAAD(aad);

byte[] tentative = decrypt.update(ciphertextAndTag, 0, 9);
byte[] finalPlain = decrypt.doFinal(
        ciphertextAndTag, 9, ciphertextAndTag.length - 9);
byte[] verifiedPlain = join(tentative, finalPlain);
```

This snippet assumes matching imports and variables. **Only after `doFinal` returns normally** is `verifiedPlain` considered authenticated data. In the example, `tentative` stays in temporary memory and is not forwarded to any other subsystem.

If the tag, ciphertext, nonce, key, or AAD is wrong, decryption `doFinal` throws `AEADBadTagException` (a subclass of `BadPaddingException`). Never catch the exception and still release bytes from `update`; discard all unauthenticated plaintext and treat the message as corrupted/untrusted.

**Never use `Cipher.ENCRYPT_MODE` for decryption or try to fix ciphertext by stripping the tag.** AEAD must verify all message parameters together.

## 6. Cipher Lifecycle and Nonce Management

### 6.1. Never Reuse Key + Nonce to Encrypt a New Message

For the same key:

```text
Message A -> key K + nonce N1
Message B -> key K + nonce N2
Message C -> key K + nonce N3
Condition: N1, N2, N3 must all be distinct.
```

Do NOT do this:

```java
// INTENTIONALLY WRONG: reusing same key/nonce to encrypt different plaintext.
Cipher c1 = Cipher.getInstance("ChaCha20-Poly1305");
c1.init(Cipher.ENCRYPT_MODE, key, new IvParameterSpec(nonce));
byte[] first = c1.doFinal(messageA);

Cipher c2 = Cipher.getInstance("ChaCha20-Poly1305");
c2.init(Cipher.ENCRYPT_MODE, key, new IvParameterSpec(nonce));
byte[] second = c2.doFinal(messageB);
```

This is a **counter-example snippet** and does not compile standalone without variable definitions. Even if a provider does not throw an exception, two such encryptions are **cryptographically broken**. Some providers only detect nonce reuse when reinitializing the same instance, and cannot detect reuse across two `Cipher` instances or across processes.

Solution: design **unique nonces per key** (e.g., a persistently stored 96-bit counter partitioned by device/session, or 96-bit random nonces with message caps and proper key rotation). Random generation suffices for a one-off example, but with high data volumes or multiple senders sharing a key, **nonces must be systematically managed**. Never use low-resolution timestamps or a fixed zero.

### 6.2. Do Not Rely on Cipher Resetting After doFinal to Encrypt Again

`doFinal` methods finish an operation. The `Cipher` API states an object may attempt to reset to its post-`init` state, but AEAD/stream ciphers have **unique nonce** constraints; some providers prohibit further `update`/`doFinal` calls without a fresh `init`.

**Safe operational rule:** each encrypted message uses a fresh `Cipher.init(Cipher.ENCRYPT_MODE, key, newNonceParameters)` call and a fresh nonce; creating a new `Cipher` avoids state sharing. Never call `doFinal` a second time on the same state with the old key/nonce to encrypt a new message.

### 6.3. Decryption Must Use the Matching Nonce, but Replay Protection Is Separate

To decrypt a ciphertext, the receiver must know the nonce used during encryption and pass it to `init(DECRYPT_MODE, ...)`. The nonce may travel alongside the packet since it is **not secret**, though it must be **validated for size and format**.

Successfully decrypting a valid ciphertext does not prove the packet was not sent previously. If the application forbids replays, it needs message IDs, counters/sequence numbers, a replay window, or business-state checks. AEAD authenticates content; it **does not automatically ensure each message is processed once**.

### 6.4. Never Downgrade Security on Error

If a provider does not support `"ChaCha20-Poly1305"`, handle `NoSuchAlgorithmException` properly; never silently switch to `"ChaCha20"` and drop authentication. For the same kind of data, properly designed/tested **AES-GCM** can be used if product policy permits. Never fall back to RC4 or unauthenticated ECB encryption.

## 7. Standalone Java 11 Program: init, update, doFinal, AAD, and Tag

The program below **needs no network, input files, or external libraries beyond the JDK**. It runs both `Cipher` variants separately:

- **Raw ChaCha20:** initializes with `ChaCha20ParameterSpec(nonce, 1)`, encrypts via one `update` + `doFinal`, and decrypts in multiple parts. After flipping one ciphertext byte, decryption **still returns modified plaintext** with no authentication error.
- **ChaCha20-Poly1305:** initializes with `IvParameterSpec(nonce)`, calls `updateAAD` before data, encrypts via `update` + `doFinal`, and decrypts back properly. Then modifies the tag and swaps AAD; both cases are rejected with `AEADBadTagException`.
- **Parameter check:** an 11-byte nonce causes `IllegalArgumentException` in `ChaCha20ParameterSpec`.

The code generates fresh random keys/nonces on each run and **never prints secret keys or ciphertext**. Output is deterministic because only verification checks are printed.

Create **`ChaCha20UpdateFinalDemo.java`**:

```java
import java.nio.charset.StandardCharsets;
import java.security.SecureRandom;
import java.util.Arrays;
import javax.crypto.AEADBadTagException;
import javax.crypto.Cipher;
import javax.crypto.spec.ChaCha20ParameterSpec;
import javax.crypto.spec.IvParameterSpec;
import javax.crypto.spec.SecretKeySpec;

public class ChaCha20UpdateFinalDemo {
    private static final SecureRandom RANDOM = new SecureRandom();

    private static byte[] randomBytes(int n) {
        byte[] result = new byte[n];
        RANDOM.nextBytes(result);
        return result;
    }

    private static byte[] join(byte[] a, byte[] b) {
        if (a == null) a = new byte[0];
        if (b == null) b = new byte[0];
        byte[] result = Arrays.copyOf(a, a.length + b.length);
        System.arraycopy(b, 0, result, a.length, b.length);
        return result;
    }

    private static byte[] decryptRaw(byte[] key, byte[] nonce, byte[] bytes)
            throws Exception {
        Cipher c = Cipher.getInstance("ChaCha20");
        c.init(Cipher.DECRYPT_MODE, new SecretKeySpec(key, "ChaCha20"),
                new ChaCha20ParameterSpec(nonce, 1));
        return join(c.update(bytes, 0, 7),
                c.doFinal(bytes, 7, bytes.length - 7));
    }

    private static byte[] decryptAead(byte[] key, byte[] nonce, byte[] aad,
                                       byte[] bytes) throws Exception {
        Cipher c = Cipher.getInstance("ChaCha20-Poly1305");
        c.init(Cipher.DECRYPT_MODE, new SecretKeySpec(key, "ChaCha20"),
                new IvParameterSpec(nonce));
        c.updateAAD(aad);
        return join(c.update(bytes, 0, 9),
                c.doFinal(bytes, 9, bytes.length - 9));
    }

    private static void check(boolean condition, String message) {
        if (!condition) throw new AssertionError(message);
    }

    public static void main(String[] args) throws Exception {
        byte[] message = "Xin chào ChaCha20!"
                .getBytes(StandardCharsets.UTF_8);

        byte[] rawKey = randomBytes(32), rawNonce = randomBytes(12);
        Cipher raw = Cipher.getInstance("ChaCha20");
        raw.init(Cipher.ENCRYPT_MODE,
                new SecretKeySpec(rawKey, "ChaCha20"),
                new ChaCha20ParameterSpec(rawNonce, 1));
        byte[] encrypted = join(raw.update(message, 0, 5),
                raw.doFinal(message, 5, message.length - 5));
        byte[] roundTrip = decryptRaw(rawKey, rawNonce, encrypted);
        check(Arrays.equals(message, roundTrip),
                "Raw round trip failed");
        System.out.println("ChaCha20 round trip = "
                + new String(roundTrip, StandardCharsets.UTF_8));
        System.out.println("ChaCha20 length unchanged = "
                + (encrypted.length == message.length));

        byte[] modified = encrypted.clone();
        modified[0] ^= 1;
        byte[] modifiedPlaintext =
                decryptRaw(rawKey, rawNonce, modified);
        check(!Arrays.equals(message, modifiedPlaintext),
                "Modified ciphertext did not change plaintext");
        System.out.println("ChaCha20 rejects tampering = false");

        byte[] aeadKey = randomBytes(32), aeadNonce = randomBytes(12);
        byte[] aad = "type=text;version=1"
                .getBytes(StandardCharsets.UTF_8);
        Cipher auth = Cipher.getInstance("ChaCha20-Poly1305");
        auth.init(Cipher.ENCRYPT_MODE,
                new SecretKeySpec(aeadKey, "ChaCha20"),
                new IvParameterSpec(aeadNonce));
        auth.updateAAD(aad);
        byte[] ciphertextAndTag =
                join(auth.update(message, 0, 6),
                     auth.doFinal(message, 6, message.length - 6));
        check(ciphertextAndTag.length == message.length + 16,
                "Expected 16-byte tag");

        byte[] recovered = decryptAead(
                aeadKey, aeadNonce, aad, ciphertextAndTag);
        check(Arrays.equals(message, recovered),
                "AEAD round trip failed");
        System.out.println("AEAD round trip = "
                + new String(recovered, StandardCharsets.UTF_8));
        System.out.println("AEAD tag bytes = "
                + (ciphertextAndTag.length - message.length));

        byte[] tampered = ciphertextAndTag.clone();
        tampered[tampered.length - 1] ^= 1;
        boolean tagRejected = false;
        try {
            decryptAead(aeadKey, aeadNonce, aad, tampered);
        } catch (AEADBadTagException expected) {
            tagRejected = true;
        }
        check(tagRejected, "Tampered tag was accepted");
        System.out.println("AEAD tamper rejected = "
                + tagRejected);

        byte[] wrongAad = "type=json;version=1"
                .getBytes(StandardCharsets.UTF_8);
        boolean aadRejected = false;
        try {
            decryptAead(aeadKey, aeadNonce, wrongAad,
                        ciphertextAndTag);
        } catch (AEADBadTagException expected) {
            aadRejected = true;
        }
        check(aadRejected, "Wrong AAD was accepted");
        System.out.println("AEAD wrong AAD rejected = "
                + aadRejected);

        boolean badNonceRejected = false;
        try {
            new ChaCha20ParameterSpec(new byte[11], 1);
        } catch (IllegalArgumentException expected) {
            badNonceRejected = true;
        }
        check(badNonceRejected, "11-byte nonce was accepted");
        System.out.println("11-byte nonce rejected = "
                + badNonceRejected);
        System.out.println("ALL CHECKS PASSED");

        Arrays.fill(rawKey, (byte) 0);
        Arrays.fill(aeadKey, (byte) 0);
    }
}
```

Compile and run with JDK 11 or later:

```bash
javac --release 11 ChaCha20UpdateFinalDemo.java
java ChaCha20UpdateFinalDemo
```

**Verified actual output:**

```text
ChaCha20 round trip = Xin chào ChaCha20!
ChaCha20 length unchanged = true
ChaCha20 rejects tampering = false
AEAD round trip = Xin chào ChaCha20!
AEAD tag bytes = 16
AEAD tamper rejected = true
AEAD wrong AAD rejected = true
11-byte nonce rejected = true
ALL CHECKS PASSED
```

### 7.1. Interpreting the Results

- **`ChaCha20 round trip`**: the same secret key, nonce, and counter on both ends recreate the exact keystream and decrypt back to plaintext.
- **`ChaCha20 length unchanged = true`**: raw stream cipher adds neither an authentication tag nor padding to output.
- **`ChaCha20 rejects tampering = false`**: changing a ciphertext byte produces different decrypted plaintext, **but the raw API has no idea the ciphertext was modified**; this is why raw ChaCha20 is not used for integrity checks.
- **`AEAD round trip`**: with matching key, nonce, AAD, and ciphertext/tag, `doFinal` verifies successfully.
- **`AEAD tag bytes = 16`**: the Poly1305 authentication tag is 16 bytes long, appended after ciphertext.
- **`AEAD tamper rejected = true`**: altering the tag causes `AEADBadTagException` during decryption.
- **`AEAD wrong AAD rejected = true`**: altering authenticated metadata (even though unencrypted) causes tag verification to fail.
- **`11-byte nonce rejected = true`**: `ChaCha20ParameterSpec` enforces a 12-byte nonce.
- **`ALL CHECKS PASSED`**: assertions in the demo pass. The code does not use fixed ciphertexts, since keys/nonces are generated via `SecureRandom` on every run.

**Why does `decryptAead` concatenate outputs from `update` and `doFinal`?** Because the API supports streaming in both steps; if an implementation returns plaintext before the tag is verified, `decryptAead` keeps it only in a local variable and **never exposes it to the caller** until `doFinal` succeeds.

**Demo limitations:** it intentionally attempts to decrypt valid/tampered ciphertexts within the same process to check tag verification, rather than building a network transport protocol or production replay defense. Key arrays are zeroed at the end with `Arrays.fill` as best effort; the Java runtime and provider may still retain copies elsewhere. Never treat `fill` as a guarantee of complete physical erasure.

## 8. Embedding ChaCha20-Poly1305 Encryption in a Message Format

An application storing files or sending messages must specify **which bytes belong in the packet**. Conceptual example:

```text
+------------+--------------+---------------------+----------------+
| version(1) | nonce(12)    | ciphertext(n bytes) | Poly1305 tag(16) |
+------------+--------------+---------------------+----------------+
```

This is only an **illustrative format**; byte counts/versions, encoding, length limits, and real metadata must be explicitly defined. The key **must not** be inside the packet; both sides fetch it from an agreed key management system.

To authenticate header metadata without encrypting it, **version, message type, sender identity, or sequence number** can be passed into AAD per the protocol. For each message, sender and receiver must compute the **exact same AAD bytes**; otherwise the tag is invalid.

Example packet handling:

1. Parse version and 12-byte nonce; reject malformed packets or those missing the 16-byte tag.
2. Fetch the proper 32-byte key by verified key ID/session.
3. Compute AAD per the protocol's canonical encoding; avoid inconsistent string concatenation order or representation across sides.
4. `init(DECRYPT_MODE, key, new IvParameterSpec(nonce))` then `updateAAD(aad)`.
5. Decrypt via `update/doFinal`; only after `doFinal` succeeds should business plaintext be processed.
6. Check sequence numbers / replay policy if the application requires replay protection.

If metadata is not authenticated via AAD or a protocol transcript, the receiver could misinterpret the message version/type even while the ciphertext remains valid. Conversely, AAD can be read by outsiders; never use AAD to hide secrets.

### 8.1. Random Nonces, Sequential Nonces, and Multiple Producers

Generating a 12-byte random nonce with `SecureRandom` can fit bounded message counts and planned key rotation. However, in systems emitting **very high** message counts or having **multiple machines sharing one key**, you must evaluate/handle collision probability and the risk of two emitters accidentally picking the same nonce.

Another design derives nonces from a controlled unique counter. If using a counter, uniqueness must hold **across processes, across restarts, and across all producers sharing the key**. You cannot simply keep a local `long count` variable and assume nonces won't collide after a restart. If uniqueness cannot be enforced centrally, separate keys per producer/session or change the architecture.

### 8.2. Never Mix the Two Transformations in the Same Protocol

`"ChaCha20"` and `"ChaCha20-Poly1305"` do not share the same output byte layout:

- Raw ChaCha20: output is strictly ciphertext.
- ChaCha20-Poly1305: ciphertext **plus a 16-byte tag**, along with AAD required for verification.

If a client encrypts with AEAD while a peer decrypts with raw ChaCha20, the peer treats the tag as data and bypasses authentication completely. The protocol must fix the algorithm version and reject unapproved downgrades.

## 9. Common Errors and How to Fix Them

| Symptom / Mistake | Cause | Fix |
| --- | --- | --- |
| `NoSuchAlgorithmException` on transformation name | Provider/runtime lacks the requested variant | Use standard names `"ChaCha20"` / `"ChaCha20-Poly1305"`, verify JDK/provider; never fall back to a weaker mode |
| `InvalidKeyException` on `init` | Wrong key length, wrong algorithm, or rejected by policy | Use a **32-byte** secret key; check key source |
| `IllegalArgumentException` in `ChaCha20ParameterSpec` | Nonce is not exactly 12 bytes | Allocate/pass exact 12 bytes |
| `InvalidAlgorithmParameterException` on `init` | Wrong parameter class, wrong nonce size, or invalid config | Use `ChaCha20ParameterSpec` for ChaCha20; `IvParameterSpec` for ChaCha20-Poly1305 |
| `updateAAD` rejected | Called after `update/doFinal` or on non-AEAD cipher | Call `updateAAD` before data, only with ChaCha20-Poly1305 |
| Decrypted data taking only `doFinal` is truncated | Discarded output from `update` | Concatenate all output chunks in exact order |
| `NullPointerException` concatenating outputs | `update` produced no bytes yet and returned `null` | Treat `null` as an empty array; never assume output is always non-null |
| `ShortBufferException` with output array overload | Destination buffer too small | Check `getOutputSize` and manage offsets carefully |
| `AEADBadTagException` on decryption | Tag/ciphertext/key/nonce/AAD mismatch | **Reject all plaintext**, verify format and parameters; never omit the tag |
| Tampered ciphertext still decrypts with raw ChaCha20 | Stream cipher has no authentication | Use ChaCha20-Poly1305 or an evaluated integrity protocol |
| Cipher misbehaves after `doFinal` | Attempted another message with stale state/nonce | Initialize a fresh operation and **fresh nonce** per encryption |
| Two messages under same key share a nonce | Nonce reuse breaks security | Manage nonce uniqueness, key rotation, and producer isolation |
| Counter overflows or overlaps | Unbounded keystream processing | Bound message/counter sizes; never let counter wrap |
| AEAD decryption uses plaintext before verification | `update` can emit unauthenticated bytes | Release data only after `doFinal` succeeds |
| Nonce/AAD stored without encoding rules | Sender/receiver compute different bytes | Standardize packet/AAD/charset/version encoding |
| Sharing one `Cipher` across threads | `Cipher` has mutable state and is not thread-safe for concurrent sharing | Create a separate `Cipher` per operation; never share mid-operation |

## 10. Self-Check

**Question 1.** To use raw ChaCha20 in Java 11, what are `Cipher.getInstance(...)` and the `init` parameters?  
**Answer:** `Cipher.getInstance("ChaCha20")` with `ChaCha20ParameterSpec(nonce12, initialCounter)`, a 32-byte key, and `SecretKeySpec(..., "ChaCha20")`.

**Question 2.** Why is `ChaCha20ParameterSpec` wrong for `ChaCha20-Poly1305`?  
**Answer:** AEAD manages the counter internally per specification; use `IvParameterSpec` with a 12-byte nonce.

**Question 3.** If encrypting input in two chunks, is taking only `doFinal(...)` sufficient?  
**Answer:** No. You must combine outputs from **all `update` calls** plus `doFinal`'s output.

**Question 4.** Does raw `ChaCha20` throw an exception if ciphertext is modified?  
**Answer:** It cannot detect tampering; decryption typically produces altered plaintext. You need an integrity mechanism or AEAD.

**Question 5.** How many authentication tag bytes does `ChaCha20-Poly1305` append?  
**Answer:** **16 bytes** per the standard RFC 8439 AEAD variant.

**Question 6.** Should `updateAAD(aad)` be called before or after `update(plaintext)`?  
**Answer:** **Before**, using the exact same AAD during decryption.

**Question 7.** If `AEADBadTagException` is thrown, may you still use bytes previously returned by `update`?  
**Answer:** **No**. Discard all unauthenticated plaintext, handle the error, and never emit business data.

**Question 8.** Must a nonce be kept secret?  
**Answer:** **No**, but it must **never collide across encryptions under the same key**.

**Question 9.** Why use `SecureRandom` for keys/nonces instead of `java.util.Random`?  
**Answer:** Secret keys require cryptographic entropy; `Random` is not a security-grade random number generator.

**Question 10.** Is calling `doFinal` a second time to encrypt a new message with the same cipher/nonce valid?  
**Answer:** No. Call `init` for a fresh operation with a **different nonce** (or a different key per policy). Never rely on a specific provider's reset behavior.

## 11. Summary Notes

```text
ChaCha20 (raw stream cipher)
    Cipher.getInstance("ChaCha20")
    init(ENCRYPT_MODE, key32, ChaCha20ParameterSpec(nonce12, counter))
    update(plaintext parts) ... doFinal(lastPart)
    output = ciphertext
    NO authentication tag

ChaCha20-Poly1305 (AEAD)
    Cipher.getInstance("ChaCha20-Poly1305")
    init(ENCRYPT_MODE, key32, IvParameterSpec(nonce12))
    updateAAD(aad) before data
    update(plaintext parts) ... doFinal(lastPart)
    output = ciphertext || tag16
    decrypt + doFinal verifies tag
```

- **`init`** sets the mode, key, and parameters.
- **`update`** consumes partial input; output may arrive piecemeal or be buffered.
- **`doFinal`** processes the remainder and completes; **for AEAD, it directly handles the authentication tag**.
- Never encrypt two messages with the same **key + nonce**.
- Never emit AEAD plaintext externally before `doFinal` succeeds authentication.
- Prefer **ChaCha20-Poly1305** when both confidentiality and tamper protection are required.

### Official Documentation and Current Standards

- [Java 11 — Cipher: init, update, doFinal, updateAAD, AEAD](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/javax/crypto/Cipher.html)
- [Java 11 — ChaCha20ParameterSpec: 12-byte nonce and 32-bit counter](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/javax/crypto/spec/ChaCha20ParameterSpec.html)
- [Java 11 — IvParameterSpec](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/javax/crypto/spec/IvParameterSpec.html)
- [Java 11 — SecretKeySpec](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/javax/crypto/spec/SecretKeySpec.html)
- [Java 11 — AEADBadTagException](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/javax/crypto/AEADBadTagException.html)
- [OpenJDK JEP 329 — ChaCha20 and Poly1305 Cryptographic Algorithms](https://openjdk.org/jeps/329)
- [RFC 8439 — ChaCha20 and Poly1305 for IETF Protocols; replaces RFC 7539](https://www.rfc-editor.org/rfc/rfc8439.html)
- [Java 25 — Java Security Standard Algorithm Names](https://docs.oracle.com/en/java/javase/25/docs/specs/security/standard-names.html)
