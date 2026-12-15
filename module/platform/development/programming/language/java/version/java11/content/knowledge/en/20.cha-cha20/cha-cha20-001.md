# ChaCha20 and the Stream Cipher Model in Java 11

## Lesson Objectives

**ChaCha20** is a modern symmetric **stream cipher** algorithm: from a secret key, a nonce, and a block counter, the algorithm generates a pseudorandom sequence of bytes called a **keystream**; the plaintext is XORed with the keystream to produce ciphertext. This algorithm is standardized for many Internet protocols in **RFC 8439**, and Java 11 introduces a standard implementation through **JEP 329** and the Java Cryptography Extension (**JCE**).

ChaCha20 remains current knowledge. However, **`Cipher.getInstance("ChaCha20")` only provides encryption; it does not automatically protect integrity or authenticity**. For most standalone message storage/transmission applications, prefer **`ChaCha20-Poly1305`** (AEAD) or another system-supported AEAD such as AES-GCM, and do not use a raw stream cipher as the default security solution.

After this lesson, you will be able to:

1. Explain a **stream cipher**, `keystream`, and the XOR operation during encryption/decryption, and distinguish it from a block cipher such as AES.
2. Describe the ChaCha20 parameter set according to RFC 8439: **256-bit (32-byte) key, 96-bit (12-byte) nonce, 32-bit block counter**, and **64 bytes** of output per keystream block.
3. Understand at a high level how ChaCha20 uses addition modulo 2³², XOR, and bitwise rotation (**ARX**) over 20 rounds; do not confuse "20" with the key bit length.
4. Use `Cipher.getInstance("ChaCha20")`, `ChaCha20ParameterSpec`, `KeyGenerator`, `SecureRandom`, `Cipher.update`, and `doFinal` in **Java 11**.
5. Explain why you **must not repeat a `(key, nonce)` pair**, must not arbitrarily reset the counter, and must not reuse a keystream for other messages.
6. Demonstrate that raw ChaCha20 **is malleable**: modifying one bit of ciphertext can modify the corresponding bit of plaintext without throwing an error.
7. Use **`ChaCha20-Poly1305` with `IvParameterSpec`**, `updateAAD`, and tag verification to prevent ciphertext/AAD tampering; recognize `AEADBadTagException`.
8. Compile and run a Java 11 program against the **RFC 8439 test vector**, testing Vietnamese/Unicode text, multi-block data, chunked processing, validation, and AEAD.

This lesson is built on Java SE 11 APIs and RFC 8439, cross-checked against current JDK documentation. Do not use RC4/ARCFOUR as a recommendation or another legacy algorithm to replace ChaCha20.

## 1. What Is a Stream Cipher?

### 1.1. From Key and Nonce to Keystream

In a stream cipher, the byte stream to be protected is not processed in the style of "one plaintext block = one ciphertext block with fixed padding" as in traditional block cipher modes. Instead, the algorithm uses a **secret key**, a nonce, and a counter state to generate a pseudorandom byte stream. This stream is XORed with the plaintext:

~~~text
              key (32 bytes) + nonce (12 bytes) + counter
                                   |
                                   v
                          ChaCha20 keystream
                              K[0], K[1], ...
                                   |
plaintext P[0], P[1], ... -------- XOR --------> ciphertext C[0], C[1], ...

C[i] = P[i] XOR K[i]
P[i] = C[i] XOR K[i]
~~~

Because `a XOR b XOR b = a`, **decryption only requires replaying the same keystream and XORing it with the ciphertext**. The sender and receiver must share the exact same:

- Exact key.
- Exact nonce.
- Exact initial block counter.
- Exact byte order and continuous segmentation.

An `N`-byte plaintext typically still produces an **`N`-byte** ciphertext with raw ChaCha20; the algorithm does not automatically append padding or an authentication tag. If the application needs data protection, **do not infer that "the right number of bytes" means "the data has not been modified"**.

### 1.2. How Does ChaCha20 Differ from AES?

| Criterion | ChaCha20 stream cipher | AES block cipher |
| --- | --- | --- |
| Primitive unit | Generates keystream in 64-byte blocks; XORed with plaintext | Permutes a 128-bit block; requires choosing a mode of operation for longer data |
| Standard key discussed here | 256 bits | 128, 192, or 256 bits depending on configuration |
| Nonce/counter | 96-bit nonce, 32-bit counter per the IETF variant | Mode-dependent; e.g., AES-GCM has its own nonce/IV and counter |
| Padding | No padding used for the raw stream cipher | Mode-dependent; AES-GCM does not use PKCS#5 padding |
| Authentication in raw mode | **No** | Raw AES does not guarantee it either; AES-GCM is AEAD |
| Solution typically recommended for real messages | **ChaCha20-Poly1305 (AEAD)** | **AES-GCM (AEAD)** |

Do not claim that ChaCha20 is "always faster than AES": performance depends on the CPU, hardware acceleration support, JCE provider, data size, and workload. Both ChaCha20-Poly1305 and AES-GCM are modern choices when configured properly. **RC4/ARCFOUR is an obsolete stream cipher that is no longer suitable for designing new systems.**

### 1.3. Encrypted Data Is Bytes, Not Characters

`Cipher` operates on **`byte[]` / `ByteBuffer`**. For Java `String` text, character encoding must be explicit:

~~~java
String text = "Tiếng Việt";
byte[] plaintext = text.getBytes(StandardCharsets.UTF_8);

// ... Encrypt/decrypt plaintext as bytes ...

String decoded = new String(decrypted, StandardCharsets.UTF_8);
~~~

This is an **illustrative snippet**, not a standalone program. `String.length()` counts UTF-16 code units, not the number of UTF-8 bytes; accented Vietnamese characters or supplementary characters such as U+1F642 can take multiple bytes. ChaCha20 does not interpret Unicode and does not "automatically parse JSON". Encode and structure data before passing it into a cipher.

## 2. ChaCha20 Structure per RFC 8439

### 2.1. Inputs and the 16-Word State

The IETF version of ChaCha20 in RFC 8439 has:

| Parameter | Size | Role |
| --- | --- | --- |
| **Key** | 256 bits / 32 bytes | Shared secret among parties authorized to encrypt/decrypt. |
| **Nonce** | 96 bits / 12 bytes | A value that **must not be repeated for the same key** across independent encryptions. |
| **Block counter** | 32 bits | Index of the first keystream block; increments for each subsequent block. |
| **Keystream block** | 512 bits / 64 bytes | Output of one invocation of the ChaCha20 block function. |
| **Rounds** | 20 | ARX transformations, often described as 10 double-rounds. |

The state consists of **16 32-bit words**, totaling 512 bits:

~~~text
  word[ 0.. 3] : 4 constants ("expand 32-byte k")
  word[ 4..11] : 8 words from the 256-bit key
  word[12]     : 32-bit counter
  word[13..15] : 3 words from the 96-bit nonce

  +----------+----------+----------+----------+
  | constant | constant | constant | constant |
  +----------+----------+----------+----------+
  | key[0]   | key[1]   | key[2]   | key[3]   |
  +----------+----------+----------+----------+
  | key[4]   | key[5]   | key[6]   | key[7]   |
  +----------+----------+----------+----------+
  | counter  | nonce[0] | nonce[1] | nonce[2] |
  +----------+----------+----------+----------+
~~~

The words are interpreted in **little-endian** order. ChaCha20 applies a **quarter-round** to designated positions in the matrix, combining integer addition modulo 2³², XOR, and 32-bit left rotation. After 20 rounds, the initial state is added modulo 2³² and serialized into 64 bytes.

Encrypting plaintext longer than 64 bytes is not simply repeating the old block: the next keystream block uses a **counter incremented by 1**, with the same key and nonce for the **same message**. Do not reimplement the quarter-round function in production when a trusted JCE/provider already provides it.

### 2.2. Counter Index Is Not a Nonce

For example, with a 150-byte plaintext and an initial counter input of 1:

~~~text
plaintext bytes 0..63    -> ChaCha20(key, nonce, counter=1), XOR 64 bytes
plaintext bytes 64..127  -> ChaCha20(key, nonce, counter=2), XOR 64 bytes
plaintext bytes 128..149 -> ChaCha20(key, nonce, counter=3), XOR 22 bytes
~~~

Within **a single** properly initialized `Cipher` invocation, JCE manages stepping through the internal blocks. You must not manually reset the counter to 1 every time you call `Cipher.update(...)` on each chunk: doing so risks reusing the keystream across different segments.

**Counter and nonce solve two different problems:**

- **Counter:** distinguishes keystream blocks **within the same stream/message**.
- **Nonce:** distinguishes **independent** encryption operations under the same key.

Never claim that "changing the counter is enough to reuse a nonce arbitrarily": if counter ranges overlap or are reinitialized after a restart, keystreams can collide. The most common and auditable policy is to **allocate a fresh unique nonce per message under the same key**, starting the counter as defined by the variant/protocol.

### 2.3. Counter Limit

The IETF counter is **32-bit**; each block produces 64 bytes. You must not cross the boundary where the counter wraps around and reuses the keystream. The theoretical limit for a key/nonce pair under a 32-bit counter is 2³² blocks (about **256 GiB**, counting all counter values); when starting at a non-zero counter, the remaining capacity is smaller. **Specific protocol/AEAD limits may be even stricter**; do not treat the theoretical maximum as a default operational quota.

Before encrypting massive data, calculate the block count without integer overflow—for example, using the mathematical formula `ceil(bytes / 64)`—and verify there is sufficient counter space from the starting value. For large files, design the system to split the file into **independent records, each with a fresh nonce and an authentication tag**, rather than incrementing a counter indefinitely. Each record should have an authenticated sequence number/metadata.

## 3. Critical Hazard: Keystream Reuse

### 3.1. Same (Key, Nonce) Can Leak the Relationship Between Two Plaintexts

Denoting two plaintexts as `P1` and `P2`, if they are encrypted with the **same keystream `K`**, then:

~~~text
C1 = P1 XOR K
C2 = P2 XOR K

C1 XOR C2
 = (P1 XOR K) XOR (P2 XOR K)
 = P1 XOR P2
~~~

The keystream cancels out. An observer learns the **XOR of the two plaintexts**; if one plaintext is known or guessed, the corresponding part of the other plaintext can be deduced. This is not a rare probabilistic bug in the JDK: it is a direct mathematical consequence of an XOR stream cipher.

**Absolute security rule:** with the same key, every independent encryption must use a **different nonce**. Do not repeat a `(key, nonce)` pair in ChaCha20, and this is **also mandatory for ChaCha20-Poly1305** because nonce reuse can break both confidentiality and authenticity.

### 3.2. A Nonce Does Not Need to Be Secret, Only Unique

Do not construct a nonce as a fixed `"000000000000"` for every request just because a nonce is not a secret. On the contrary, **a nonce can accompany the ciphertext** and is typically stored in the record so the receiver can reconstruct the same stream.

There are two common nonce generation strategies (plus partitioning):

| Strategy | Advantage | Remaining responsibility |
| --- | --- | --- |
| 12 bytes from `SecureRandom` per message | Simple for moderate workloads and testing; very low collision probability if message volume is not excessive | **No absolute guarantee** of uniqueness; evaluate birthday collisions against total encryptions per key. |
| Persistently managed counter/sequence encoded as a 12-byte nonce | Can guarantee uniqueness within a key space if managed properly | Requires rollback-free state, no collisions across threads/processes/hosts, and safe reset/key rotation. |
| Partition nonce space by sender + sequence | Supports multiple processes/senders under the same key | Must assign unique sender IDs and ensure sequences never repeat. |

The runnable example uses `SecureRandom.nextBytes(nonce)` for testing, but **production systems with very high volume or multiple senders sharing a key need a stronger uniqueness guarantee**. When persisting nonce/counter state, account for crashes, backup rollbacks, and system cloning. Do not shrink the nonce size for transmission convenience; JCE IETF ChaCha20 requires **12 bytes**.

### 3.3. Raw ChaCha20 Does Not Prevent Ciphertext Tampering

Because `C = P XOR K`, an attacker can flip a bit in the ciphertext; the receiver will obtain the corresponding bit flipped in the plaintext **without the attacker knowing the key**:

~~~text
original:  C[i] = P[i] XOR K[i]
tampered:  C'[i] = C[i] XOR 0000_0001
decrypted: P'[i] = P[i] XOR 0000_0001
~~~

Without an authentication tag, `Cipher.doFinal(...)` on **raw `ChaCha20`** can complete normally and return the modified plaintext. The fact that the modified plaintext looks like corrupted text does not cause the cipher to throw an exception on its own; encryption is not equivalent to data authentication.

**Design conclusion:** for data at risk of modification or forgery, prefer **`ChaCha20-Poly1305`** (AEAD), or a standard encryption + MAC protocol that has been properly designed and verified. Do not invent your own solution by appending an unkeyed `hash` to the ciphertext; a hash does not authenticate the sender's identity.

## 4. Raw ChaCha20 API in Java 11

Java 11 implements ChaCha20 and ChaCha20-Poly1305 per **JEP 329**, providing algorithm names in JCA/JCE. Use **`javax.crypto.Cipher`** from `java.base`:

~~~java
Cipher cipher = Cipher.getInstance("ChaCha20");
~~~

With the standard JDK 11 SunJCE provider, the official name `"ChaCha20"` is sufficient to obtain the stream cipher. Do not rely on non-standard string variants across providers, such as appending `"/CTR/PKCS5Padding"` to ChaCha20. This stream algorithm **does not use PKCS#5 padding**.

### 4.1. 256-Bit Key via KeyGenerator

~~~java
SecureRandom rng = new SecureRandom();
KeyGenerator generator = KeyGenerator.getInstance("ChaCha20");
generator.init(256, rng);
SecretKey key = generator.generateKey();
~~~

The snippet above is **illustrative** within a scope that has the required imports. With SunJCE, `KeyGenerator` generates a key suitable for ChaCha20. Use a CSPRNG and manage keys via an appropriate secret manager/KMS/HSM for the system; do not use `"password".getBytes(UTF_8)` directly as a key.

If the input is a **user password**, you must use a password-based KDF with a salt and appropriate cost (for example, Argon2id via an approved library, or PBKDF2 per policy), then derive an exact 32-byte key. Do not manually mix/slice a password or use an unsalted hash and treat it as a random key.

`SecretKeySpec` is useful when you have **32 key bytes already provisioned securely** or when running **public test vectors**:

~~~java
byte[] knownKey = new byte[32];
// Assign known bytes only in public test vectors.
SecretKey key = new SecretKeySpec(knownKey, "ChaCha20");
~~~

**Do not use `new byte[32]` as a real key**. All-zero keys or test vectors are public data and are only for unit tests.

### 4.2. ChaCha20ParameterSpec: Nonce and Counter

~~~java
byte[] nonce = new byte[12];
rng.nextBytes(nonce);

ChaCha20ParameterSpec parameters =
        new ChaCha20ParameterSpec(nonce, 1);

Cipher cipher = Cipher.getInstance("ChaCha20");
cipher.init(Cipher.ENCRYPT_MODE, key, parameters);
byte[] ciphertext = cipher.doFinal(plaintextBytes);
~~~

`ChaCha20ParameterSpec` (Since Java 11) requires:

- **Exact 12-byte nonce**. Any other length throws `IllegalArgumentException` in the constructor; `null` throws `NullPointerException`.
- **`int` counter** as the starting value of the 32-bit block counter. In Java, `int` is signed, but the parameter represents a 32-bit word; do not assume a negative value is an "invalid counter" unless the provider specifies it.
- `getNonce()` returns a **copy of the array** according to its Javadoc, preventing direct exposure of `ChaCha20ParameterSpec`'s internal buffer.

`Cipher.init(...)` requires an exact 256-bit key; a key of the wrong size can be rejected with `InvalidKeyException`. Across JCE providers, exception types/messages may differ slightly, so stick to algorithms/providers within your product's compatibility matrix.

### 4.3. Encrypting and Decrypting with the Same Parameters

~~~java
Cipher encrypt = Cipher.getInstance("ChaCha20");
encrypt.init(Cipher.ENCRYPT_MODE, key,
        new ChaCha20ParameterSpec(nonce, 1));
byte[] encrypted = encrypt.doFinal(plaintextBytes);

Cipher decrypt = Cipher.getInstance("ChaCha20");
decrypt.init(Cipher.DECRYPT_MODE, key,
        new ChaCha20ParameterSpec(nonce, 1));
byte[] decrypted = decrypt.doFinal(encrypted);
~~~

This is an **illustrative snippet** assuming `key`, `nonce`, and `plaintextBytes` already exist. **Reusing the same message's nonce and counter for decryption is correct**—because you must replay the same keystream to XOR it back. What is forbidden is **encrypting another independent message** with the same `(key, nonce)` or allowing counter ranges to overlap.

A `Cipher` instance after use/`doFinal` **must not be arbitrarily shared across threads**, and calling `Cipher.init` repeatedly with the same `(key, nonce)` pair must not be treated as a way to reuse the cipher. Create a separate instance for each operation and manage the key/nonce lifecycle explicitly.

### 4.4. Chunked Processing with update and doFinal

`Cipher.update(...)` allows encrypting/decrypting in multiple chunks instead of passing the entire plaintext in one call. Model example:

~~~java
Cipher decrypt = Cipher.getInstance("ChaCha20");
decrypt.init(Cipher.DECRYPT_MODE, key,
        new ChaCha20ParameterSpec(nonce, 1));

byte[] a = decrypt.update(ciphertext, 0, 7);
byte[] b = decrypt.update(ciphertext, 7, 80);
byte[] c = decrypt.doFinal(
        ciphertext, 87, ciphertext.length - 87);
~~~

The snippet above is **illustrative** and assumes the input is at least 87 bytes long. The `a/b/c` chunks are concatenated **in exact order** to reconstruct the plaintext. Depending on the API/provider/mode, `Cipher.update(...)` can return `null` or a zero-length array when no output is ready yet, so robust code must check before concatenating.

**Do not create a new `Cipher` with counter 1 for each chunk** and expect the result to be a continuous encrypted stream. A single properly initialized instance maintains the keystream state, even when a chunk splits across a 64-byte block boundary.

When processing **untrusted** data, **AEAD streaming** requires extra care: do not release or expose unauthenticated plaintext to the system before verifying the Poly1305 tag at the end. If using `Cipher.update` in AEAD mode, never act on unauthenticated plaintext before `doFinal` succeeds.

## 5. Why Should Applications Use ChaCha20-Poly1305?

### 5.1. AEAD Combines Confidentiality and Authenticity

**ChaCha20-Poly1305** is **Authenticated Encryption with Associated Data (AEAD)**:

- ChaCha20 produces the ciphertext, protecting **confidentiality**.
- Poly1305 produces a **16-byte (128-bit) authentication tag** over the ciphertext and authenticated metadata.
- **AAD** (*Additional Authenticated Data*) is data that **does not need to be hidden** but must be protected against tampering: record version, protocol name, message ID, sender context, etc.
- The receiver accepts the plaintext only when the authentication tag verifies. Modifying the ciphertext, tag, or AAD typically throws `AEADBadTagException` in `doFinal`.

A simple packet can be framed as:

~~~text
version | nonce (12 bytes) | ciphertext (plaintextLength bytes) | tag (16 bytes)
                \_______________________ AEAD _______________________/
          version/context can be included in AAD
~~~

This is an **illustrative format**; a real production protocol must explicitly specify version/length/endianness, AAD, message boundaries, which key is used, nonce source, and replay protection. The nonce and ciphertext/tag may be transmitted publicly; **the key must never be inside the packet**.

**AEAD does not automatically prevent replay** of an intact valid packet. If an attacker replays the same packet with a nonce, ciphertext, and tag that the server previously accepted, the tag can still verify. The system requires sequence numbers, a replay window/state, or application-layer idempotency when required.

### 5.2. JCE: IvParameterSpec Rather Than ChaCha20ParameterSpec

Java 11 has two transformation names to distinguish:

| Transformation | ParameterSpec in SunJCE examples | Result |
| --- | --- | --- |
| `Cipher.getInstance("ChaCha20")` | `new ChaCha20ParameterSpec(nonce12, counter)` | Stream ciphertext without a tag. |
| `Cipher.getInstance("ChaCha20-Poly1305")` | `new IvParameterSpec(nonce12)` | Ciphertext + 16-byte Poly1305 tag. |

With ChaCha20-Poly1305, the JCE/provider manages using ChaCha20 block counter **0** to derive the Poly1305 key and block counter **1 onward** for the payload per the RFC 8439 design. Do not supply a counter manually as when configuring raw ChaCha20. **Do not substitute `ChaCha20ParameterSpec` for `IvParameterSpec`** when initializing AEAD and assume every provider must accept it.

### 5.3. Recommended AEAD Pattern

~~~java
// Illustrative snippet: key from KeyGenerator, fresh and UNIQUE nonce.
Cipher authenticated = Cipher.getInstance("ChaCha20-Poly1305");
authenticated.init(Cipher.ENCRYPT_MODE, key,
        new IvParameterSpec(nonce));

authenticated.updateAAD(aadBytes); // BEFORE processing plaintext
byte[] ciphertextAndTag = authenticated.doFinal(plaintextBytes);
~~~

Decryption:

~~~java
Cipher verified = Cipher.getInstance("ChaCha20-Poly1305");
verified.init(Cipher.DECRYPT_MODE, key,
        new IvParameterSpec(nonce));

verified.updateAAD(aadBytes);
byte[] plaintext = verified.doFinal(ciphertextAndTag);
// Only use plaintext if doFinal completes normally.
~~~

For AEAD, never reuse the **same key and nonce** for another encryption, even if the plaintext or AAD differs. `updateAAD(...)` must be called **before** processing encryption/decryption data per the `Cipher` contract. During decryption, **AAD must match byte-for-byte**. Strings that look identical visually but have different UTF-8 encodings or Unicode normalization can produce different bytes and invalidate the tag.

**Do not write your own Poly1305, bolt on an ad-hoc HMAC, or mix raw ChaCha20 and ChaCha20-Poly1305 using the same key/nonce in one protocol.** Use a JCE-supported AEAD transformation with test vectors and integration tests.

## 6. Runnable Java 11 Program: RFC Vector, Streaming, Tampering, and AEAD

To avoid network dependencies, **ChaCha20StreamDemo.java** runs entirely in memory using Java Cryptography Architecture/JCE. It demonstrates both the **stream cipher model** and why you should switch to **AEAD** for real applications.

The checks are split into eight groups:

1. **RFC 8439 §2.3.2:** uses the public key `00 01 ... 1f`, nonce `000000090000004a00000000`, counter `1`, and encrypts 64 zero bytes to produce the exact 64-byte standard keystream.
2. **Unicode and multi-block:** generates a key via `KeyGenerator` and a nonce via `SecureRandom`, encrypts Vietnamese text/emoji and a payload longer than 128 bytes; verifies ciphertext length equals plaintext length.
3. **Chunked decryption:** a single `Cipher` continuously processes a 7-byte chunk, an 80-byte chunk, and the remainder; `doFinal` restores the original plaintext even with chunks split mid-block.
4. **Malleability:** flips one bit of raw ChaCha20 ciphertext; decryption raises no error, and the exact corresponding plaintext bit flips.
5. **Validation:** an 11-byte nonce is rejected by the constructor; a 16-byte key is rejected by SunJCE.
6. **AEAD round-trip:** generates a **fresh key** and **fresh nonce**, sets AAD, encrypts and decrypts; the test format is `nonce || ciphertext || tag`.
7. **Tamper rejection:** flips one bit of the `tag` and verifies `AEADBadTagException`.
8. **AAD authentication:** supplies the wrong AAD during decryption and verifies the tag check fails.

**Important:** test vectors use fixed keys/nonces **only for standard conformance checks**; never use them for secret data. The raw ChaCha20 branch in the program is only illustrative and is **not a production encryption pattern**. Production patterns should use AEAD and manage keys, nonces, and metadata according to an approved protocol.

Create **`ChaCha20StreamDemo.java`**:

~~~java
import java.io.ByteArrayOutputStream;
import java.nio.charset.StandardCharsets;
import java.security.SecureRandom;
import java.util.Arrays;
import javax.crypto.AEADBadTagException;
import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.ChaCha20ParameterSpec;
import javax.crypto.spec.IvParameterSpec;
import javax.crypto.spec.SecretKeySpec;

public class ChaCha20StreamDemo {
    private static void check(boolean valid, String message) {
        if (!valid) throw new AssertionError(message);
    }

    private static byte[] decodeHex(String hex) {
        String clean = hex.replace(" ", "").replace("\n", "");
        if ((clean.length() & 1) != 0) {
            throw new IllegalArgumentException("Odd hex length");
        }
        byte[] bytes = new byte[clean.length() / 2];
        for (int i = 0; i < bytes.length; i++) {
            int hi = Character.digit(clean.charAt(i * 2), 16);
            int lo = Character.digit(clean.charAt(i * 2 + 1), 16);
            if (hi < 0 || lo < 0) throw new IllegalArgumentException("Bad hex");
            bytes[i] = (byte) ((hi << 4) | lo);
        }
        return bytes;
    }

    private static Cipher raw(int mode, SecretKey key, byte[] nonce,
                              int counter) throws Exception {
        Cipher cipher = Cipher.getInstance("ChaCha20");
        cipher.init(mode, key, new ChaCha20ParameterSpec(nonce, counter));
        return cipher;
    }

    private static byte[] concatenate(byte[] a, byte[] b) {
        byte[] joined = Arrays.copyOf(a, a.length + b.length);
        System.arraycopy(b, 0, joined, a.length, b.length);
        return joined;
    }

    public static void main(String[] args) throws Exception {
        byte[] vectorKey = new byte[32];
        for (int i = 0; i < vectorKey.length; i++) {
            vectorKey[i] = (byte) i;
        }
        SecretKey knownKey = new SecretKeySpec(vectorKey, "ChaCha20");
        byte[] vectorNonce = decodeHex("000000090000004a00000000");
        byte[] expectedBlock = decodeHex(
                "10f1e7e4d13b5915500fdd1fa32071c4"
              + "c7d1f4c733c068030422aa9ac3d46c4e"
              + "d2826446079faa0914c2d705d98b02a2"
              + "b5129cd1de164eb9cbd083e8a2503c4e");
        byte[] actualBlock = raw(Cipher.ENCRYPT_MODE, knownKey,
                vectorNonce, 1).doFinal(new byte[64]);
        check(Arrays.equals(expectedBlock, actualBlock),
                "RFC 8439 block-function test vector");
        System.out.println("PASS RFC 8439 ChaCha20 test vector");

        SecureRandom random = new SecureRandom();
        KeyGenerator generator = KeyGenerator.getInstance("ChaCha20");
        generator.init(256, random);
        SecretKey key = generator.generateKey();
        byte[] nonce = new byte[12];
        random.nextBytes(nonce);
        byte[] plaintext = ("Ti\u1EBFng Vi\u1EC7t "
                + new String(Character.toChars(0x1F642))
                + " | " + "data-".repeat(35))
                .getBytes(StandardCharsets.UTF_8);
        check(plaintext.length > 128, "multi-block input");

        byte[] encrypted = raw(Cipher.ENCRYPT_MODE, key, nonce, 1)
                .doFinal(plaintext);
        check(encrypted.length == plaintext.length,
                "stream cipher preserves byte length");
        check(!Arrays.equals(encrypted, plaintext),
                "ciphertext must differ for this fixture");
        System.out.println("PASS Unicode and multi-block encryption");

        Cipher decrypt = raw(Cipher.DECRYPT_MODE, key, nonce, 1);
        ByteArrayOutputStream recovered = new ByteArrayOutputStream();
        byte[] segment1 = decrypt.update(encrypted, 0, 7);
        byte[] segment2 = decrypt.update(encrypted, 7, 80);
        byte[] segment3 = decrypt.doFinal(encrypted, 87,
                encrypted.length - 87);
        if (segment1 != null) recovered.write(segment1);
        if (segment2 != null) recovered.write(segment2);
        if (segment3 != null) recovered.write(segment3);
        check(Arrays.equals(plaintext, recovered.toByteArray()),
                "incremental decrypt across block boundary");
        System.out.println("PASS streaming update and doFinal round-trip");

        byte[] changed = encrypted.clone();
        changed[0] ^= 1;
        byte[] changedPlain = raw(Cipher.DECRYPT_MODE, key, nonce, 1)
                .doFinal(changed);
        check(changedPlain[0] == (byte) (plaintext[0] ^ 1),
                "bit flip propagates to same plaintext bit");
        check(Arrays.equals(Arrays.copyOfRange(changedPlain, 1,
                        changedPlain.length),
                Arrays.copyOfRange(plaintext, 1, plaintext.length)),
                "raw ChaCha20 has no authentication");
        System.out.println("PASS raw stream cipher is malleable");

        boolean wrongNonceRejected = false;
        try {
            new ChaCha20ParameterSpec(new byte[11], 1);
        } catch (IllegalArgumentException expected) {
            wrongNonceRejected = true;
        }
        check(wrongNonceRejected, "nonce must have 12 bytes");
        boolean invalidKeyRejected = false;
        try {
            raw(Cipher.ENCRYPT_MODE,
                    new SecretKeySpec(new byte[16], "ChaCha20"),
                    new byte[12], 1);
        } catch (java.security.InvalidKeyException expected) {
            invalidKeyRejected = true;
        }
        check(invalidKeyRejected, "ChaCha20 requires a 32-byte key");
        System.out.println("PASS key and nonce validation");

        SecretKey aeadKey = generator.generateKey();
        byte[] aeadNonce = new byte[12];
        random.nextBytes(aeadNonce);
        byte[] associatedData =
                "application=lesson;version=1".getBytes(StandardCharsets.UTF_8);
        Cipher authenticated = Cipher.getInstance("ChaCha20-Poly1305");
        authenticated.init(Cipher.ENCRYPT_MODE, aeadKey,
                new IvParameterSpec(aeadNonce));
        authenticated.updateAAD(associatedData);
        byte[] ciphertextAndTag = authenticated.doFinal(plaintext);
        check(ciphertextAndTag.length == plaintext.length + 16,
                "Poly1305 tag is 16 bytes");
        byte[] envelope = concatenate(aeadNonce, ciphertextAndTag);

        byte[] storedNonce = Arrays.copyOfRange(envelope, 0, 12);
        byte[] storedPayload = Arrays.copyOfRange(
                envelope, 12, envelope.length);
        Cipher verified = Cipher.getInstance("ChaCha20-Poly1305");
        verified.init(Cipher.DECRYPT_MODE, aeadKey,
                new IvParameterSpec(storedNonce));
        verified.updateAAD(associatedData);
        check(Arrays.equals(plaintext, verified.doFinal(storedPayload)),
                "authenticated decryption with same AAD");
        System.out.println("PASS authenticated AEAD round-trip");

        byte[] forged = storedPayload.clone();
        forged[forged.length - 1] ^= 1;
        Cipher rejectTamper = Cipher.getInstance("ChaCha20-Poly1305");
        rejectTamper.init(Cipher.DECRYPT_MODE, aeadKey,
                new IvParameterSpec(storedNonce));
        rejectTamper.updateAAD(associatedData);
        boolean tamperRejected = false;
        try {
            rejectTamper.doFinal(forged);
        } catch (AEADBadTagException expected) {
            tamperRejected = true;
        }
        check(tamperRejected, "AEAD must reject altered tag");
        System.out.println("PASS AEAD rejects tampered ciphertext");

        Cipher rejectAad = Cipher.getInstance("ChaCha20-Poly1305");
        rejectAad.init(Cipher.DECRYPT_MODE, aeadKey,
                new IvParameterSpec(storedNonce));
        rejectAad.updateAAD("wrong-context".getBytes(
                StandardCharsets.UTF_8));
        boolean aadRejected = false;
        try {
            rejectAad.doFinal(storedPayload);
        } catch (AEADBadTagException expected) {
            aadRejected = true;
        }
        check(aadRejected, "AEAD must authenticate associated data");
        System.out.println("PASS AEAD authenticates associated data");

        System.out.println("ALL CHACHA20 STREAM TESTS PASSED");
    }
}
~~~

### 6.1. Compiling and Running

Using JDK 11 or a newer JDK that supports targeting Java 11, inside the directory containing the file:

~~~bash
javac --release 11 -encoding UTF-8 ChaCha20StreamDemo.java
java ChaCha20StreamDemo
~~~

No third-party libraries are needed. JEP 329 integrates ChaCha20/ChaCha20-Poly1305 into SunJCE starting in Java 11. When running on another Java distribution/provider, verify that `Cipher.getInstance(...)` actually supports the algorithm under that runtime configuration; the **Java SE algorithm name** and the **presence of a provider implementation** are two related layers that are not identical across all environments.

**Stdout when all tests succeed:**

~~~text
PASS RFC 8439 ChaCha20 test vector
PASS Unicode and multi-block encryption
PASS streaming update and doFinal round-trip
PASS raw stream cipher is malleable
PASS key and nonce validation
PASS authenticated AEAD round-trip
PASS AEAD rejects tampered ciphertext
PASS AEAD authenticates associated data
ALL CHACHA20 STREAM TESTS PASSED
~~~

The program uses `check(...)` throwing `AssertionError` so the tests remain active without needing `-ea`. The RFC test vector verifies **standard-compliant algorithm output**; the separate round-trip test checks the Java pipeline and Unicode; the separate tamper tests demonstrate what each primitive does or does not protect.

### 6.2. Detailed Explanation of the Assertions

**RFC vector:** ChaCha20 with a 64-byte all-zero plaintext produces ciphertext **equal to the exact 64-byte keystream**. Comparing against the standard value starting with `10 f1 e7 e4...` and ending with `...a2 50 3c 4e` detects mismatches in algorithm, endianness, counter, or nonce. Using this vector does not create a secret key since all bytes are public.

**Multi-block + Unicode:** the plaintext contains Vietnamese text, U+1F642, and repeated data to exceed 128 bytes. `encrypted.length == plaintext.length` confirms the raw stream cipher adds no padding/tag; `doFinal` with the corresponding nonce/counter is used to decrypt.

**Streaming:** one `Cipher` in `DECRYPT_MODE` receives chunks cut at points that do not align with 64-byte block boundaries. JCE preserves keystream state across `update` calls. The program joins outputs in exact order, handling `null` if returned, and compares byte-for-byte with the plaintext.

**Malleability:** flipping one bit in the first ciphertext byte causes the exact same bit in the first plaintext byte to flip; **no exception** reports the tampering. The remainder of the plaintext stays unchanged in the test. This demonstrates that **raw ChaCha20 provides no authentication**, and you cannot trust the plaintext to be authentic.

**Validation:** the `ChaCha20ParameterSpec` constructor rejects non-12-byte nonces, while the provider enforces an exact 256-bit key during `init`. These checks do **not** automatically guarantee nonce uniqueness: two identical 12-byte nonces still have the right length but must not be reused under the same key.

**AEAD:** uses a **separate key and nonce distinct from the raw branch**. Java SunJCE ciphertext includes a **trailing 16-byte tag**; the program sends/receives the `nonce || ciphertext || tag` envelope, checks the matching AAD, and returns the original plaintext.

**Tag tampering:** flipping one bit of the `tag` and decrypting throws `AEADBadTagException`. Do not treat `AEADBadTagException` as a charset error or an HTTP error; it means packet authentication failed (possibly due to mismatched key, nonce, AAD, ciphertext, or tag).

**Wrong AAD:** the ciphertext/tag remain completely intact, but with a different AAD context, authentication still fails. This protects the metadata that the application actively feeds into AAD, and **does not** protect other metadata left outside AAD.

## 7. Designing a Secure Record Format with ChaCha20-Poly1305

### 7.1. Versioned Envelope and Authenticated Fields

In an exercise, `nonce||ciphertext||tag` suffices as an illustration. For real production systems, define a **versioned envelope format**, for example:

~~~text
+-----------+----------+--------------+-------------------+
| version   | nonce    | ciphertext   | Poly1305 tag      |
| 1 byte    | 12 bytes | variable     | 16 bytes          |
+-----------+----------+--------------+-------------------+

AAD can contain:
  version, algorithm id, tenant/session context, message sequence,
  content type, sender identity (as defined by the application).
~~~

When decoding:

1. Check **minimum length**: version + nonce + tag; reject invalid records before large allocations.
2. Verify the **version/algorithm** is supported by the application; never silently downgrade to a weak cipher.
3. Resolve the right key by **key ID** from the key management system; **never** embed a raw key in the envelope.
4. Extract the nonce and ciphertext/tag, and reconstruct AAD from the **exact bytes** defined by the protocol.
5. Call AEAD `doFinal`, and **only after it succeeds** allow parsers/consumers to use the plaintext.
6. Check **message ID, replay window, authorization**, and domain-specific business rules.

If the protocol allows multiple senders to share a key, do not merely use an in-memory counter starting at 0 on each host; that can generate duplicate nonces when two hosts start up simultaneously. Design nonce coordination or separate keys per sender.

### 7.2. Keys, Nonces, and Counters Must Be Managed Independently

| Value | Must be secret? | Must be unique? | Where stored/exchanged |
| --- | --- | --- | --- |
| **Secret key** | **Yes** | Not required to differ per message; but requires rotation/lifecycle | KMS/HSM/secret store; never log or send inside the envelope |
| **Nonce** | No | **Unique per key and per independent encryption** | Can be stored alongside ciphertext; must prevent collisions |
| **Counter** | No | Must not repeat keystream blocks within the same key/nonce | Internal JCE state or defined policy |
| **AAD** | Not necessarily | Not a nonce; must be authenticated consistently | Can be a public header/metadata |
| **Poly1305 tag** | No | Must bind accurately to key, nonce, AAD, and ciphertext | Stored with ciphertext and verified before using plaintext |

A repeated `(key, nonce)` pair is a security flaw **even when the two plaintexts differ**. **Do not** use a millisecond timestamp as the sole nonce source: multiple requests within the same millisecond, clock rollbacks, or multiple hosts can collide. If using random nonces, evaluate collision probability against load and key lifetime.

### 7.3. Streaming Large Data: Split into AEAD Records Rather Than Emitting Unverified Plaintext

Raw ChaCha20 supports continuous chunk-by-chunk processing. However, when applying **AEAD**, the tag authenticates an entire message; if you decrypt gigabytes and immediately stream plaintext to downstream systems **before verifying the tag**, an attacker can inject forged or modified content downstream before the cipher detects the error.

Solution:

- Split the stream into **size-bounded records** (e.g., per system requirements), each with its **own nonce** and its own AEAD tag.
- Include `sequenceNumber` / record index in **AAD**, and if ordering must be enforced, manage state/replay windows at the application layer.
- **Fully authenticate a record before releasing that record's plaintext**.
- Explicitly mark the **final** record or total record count; if the terminating record is missing, do not treat the stream as complete.
- Bound record size, queue depth, and memory; avoid processing unauthenticated sensitive bytes.
- When retrying a record, do not "re-encrypt" with an old nonce over different data. Define a retransmission policy for already-encrypted packets, and enforce replay protection at the consumer.

That constitutes an **AEAD record protocol**, not simply calling `Cipher.update(...)` and expecting a byte-by-byte authenticated stream automatically.

## 8. Common Mistakes and How to Avoid Them

| Mistake | Why it is wrong | How to fix |
| --- | --- | --- |
| Using `Cipher.getInstance("ChaCha20")` to protect messages that could be tampered with. | Raw stream cipher has no authentication and is malleable. | Use `ChaCha20-Poly1305` or an approved AEAD. |
| Reusing `(key, nonce)` when encrypting another request. | Reuses the keystream; can leak plaintext relationships and break AEAD. | Manage unique nonces across each key's lifecycle, checking concurrency/restarts. |
| Creating an all-zero 12-byte nonce for every message. | Correct length but repeated value. | Use a unique nonce strategy, not a test fixture. |
| Resetting the counter by initializing a new cipher for each chunk of the same message. | Risks repeating keystream blocks. | Use one continuous `Cipher` via `update/doFinal` or separate AEAD records with fresh nonces. |
| Thinking incrementing the counter makes reusing a nonce across independent messages always safe. | Counter ranges may overlap or be reset. | Use a distinct nonce per message per protocol; do not split ranges ad hoc. |
| Using `ChaCha20ParameterSpec` for `ChaCha20-Poly1305`. | The two transformations take different configurations. | Raw: `ChaCha20ParameterSpec`. Java 11 AEAD: `IvParameterSpec(nonce12)`. |
| Passing password bytes directly into `SecretKeySpec`. | Predictable/insufficient-entropy key or wrong size. | Generate keys via `KeyGenerator` or through an approved KDF. |
| Using `new byte[32]` as a real key. | All-zero key is trivial to guess. | Random key from CSPRNG/KMS; fixed vectors are for tests only. |
| Using `String.length()` as the byte count to encrypt. | UTF-16 code units differ from UTF-8 bytes. | Always convert text to UTF-8 bytes before encrypting. |
| Expecting raw ChaCha20 to automatically throw an exception when ciphertext is tampered with. | No authentication tag exists. | Use AEAD and handle `AEADBadTagException`. |
| Calling `updateAAD` after encrypting/decrypting data. | Violates the AEAD API's AAD input order. | Update AAD before `update`/`doFinal` for data. |
| Producing different AAD due to JSON key order or Unicode normalization. | AAD bytes mismatch → invalid tag. | Standardize exact byte format; define a canonical protocol. |
| Treating matching ciphertext/tag length as sufficient authentication. | Data can be altered while keeping the same length. | Always run AEAD tag verification before using plaintext. |
| Releasing plaintext from AEAD `Cipher.update` before `doFinal`. | The trailing tag has not been checked yet; data is untrusted. | Buffer/bound records and release plaintext only after verification. |
| Thinking an AEAD tag automatically prevents replay. | An old packet with a valid tag can still be replayed. | Use sequence numbers, a replay window, or message IDs/state. |
| Reusing one `Cipher` instance across multiple threads. | Mutable state leads to races/corrupted keystream. | Create an independent `Cipher` per operation; manage queues/records properly. |
| Allowing the keystream counter to wrap or encrypting too much data under one nonce. | Repeats stream blocks, breaking confidentiality. | Check total blocks and protocol limits; split records/new nonces. |
| Storing raw keys in URLs, logs, source code, or alongside plaintext. | Key leakage destroys all protection. | Use a secret store/KMS, access controls/rotation, and never log secrets. |
| Using RC4 to "optimize compatibility" instead of ChaCha20. | RC4 is obsolete/unfit for new designs. | Use modern AEAD; verify runtime/provider support. |
| Rolling your own Poly1305, nonce mixing, or unkeyed "encrypt-then-hash". | Easy to lose authenticity or violate the spec. | Use `Cipher.getInstance("ChaCha20-Poly1305")`. |
| Assuming TLS requires apps to wrap data in manual ChaCha20 as well. | Introduces unnecessary implementation and key-management risk. | Use standard TLS 1.3/JSSE configuration; add application-level encryption only when true end-to-end protection is needed. |

## 9. Extended Test Suite Recommended for Projects

| Test category | Input / condition | Expectation |
| --- | --- | --- |
| Standard vector | RFC 8439 §2.3.2 | Matches all 64 keystream bytes |
| Unicode | Vietnamese text, U+1F642, ASCII | Byte- and character-accurate round-trip |
| Stream crossing | Split chunks at 7, 87, 129 bytes | No erroneous counter reset; bytes concatenate accurately |
| Empty input | 0-byte plaintext | 0-byte raw ciphertext; AEAD still produces a tag per mode |
| Key length | 16-byte key instead of 32 | `init` rejected |
| Nonce length | 11- or 13-byte nonce | Parameter validation rejected |
| Key/nonce uniqueness | Multi-sender/restart system | No duplicate `(key, nonce)` pair used for encryption |
| Malleability | Flip one bit in raw ciphertext | Raw ChaCha20 does **not** self-authenticate |
| AEAD tamper | Flip one bit in ciphertext/tag | Tag verification fails |
| Wrong AAD | Decrypt with different metadata | Tag verification fails |
| Wrong AEAD key/nonce | Mismatched key/nonce | Tag verification fails |
| Packet truncation | Missing 1 or more tag/ciphertext bytes | Rejected; no plaintext released |
| Replay | Re-send valid packet with same message ID | Protocol policy rejects/reconciles appropriately |
| Counter limit | Near final block threshold | No wrap-around or over-allocation |
| Resource bounds | Large file/stream | Bounded memory, records, concurrency, and retries |

**Testing note:** SunJCE's `AEADBadTagException` is observed on `doFinal` in the example; different providers may differ in error details. Do not distinguish "wrong key" from "modified ciphertext" in external user-facing error messages if doing so leaks information. Internally, exception types/error codes may be logged, but never log keys, context-sensitive nonces, or plaintext.

## 10. Self-Assessment Questions

**Question 1.** Why is ChaCha20 called a stream cipher?

**Answer:** It generates a **keystream** from the key/nonce/counter and XORs it byte-by-byte with the plaintext. For a long input, it produces consecutive 64-byte keystream blocks as the counter increments.

**Question 2.** Under the IETF variant of RFC 8439, what are the sizes of the key, nonce, and counter?

**Answer:** Key **256 bits**, nonce **96 bits (12 bytes)**, counter **32 bits**; each block function call produces **64 bytes** of keystream.

**Question 3.** Can the same key and nonce be used for two independent plaintexts if they are different?

**Answer:** **No.** The same keystream causes `C1 XOR C2 = P1 XOR P2`, which can leak plaintext information and break AEAD authentication if a nonce is also repeated in ChaCha20-Poly1305.

**Question 4.** How many ciphertext bytes does a 101-byte plaintext produce when encrypted with raw ChaCha20?

**Answer:** **101 bytes**, because it is a stream cipher with no padding or tag. With ChaCha20-Poly1305 per the SunJCE example, an extra **16-byte Poly1305 tag** is appended (with the nonce framed separately).

**Question 5.** When decrypting a message, is it allowed to reuse that message's nonce?

**Answer:** **Yes**. Decryption must use the same key, nonce, and counter used when encrypting **that message**. What is forbidden is encrypting **another message** with the same `(key, nonce)` pair.

**Question 6.** Why can ciphertext with a flipped bit still decrypt "successfully" with raw ChaCha20?

**Answer:** Because an XOR stream cipher has no authentication tag. A modified ciphertext bit flips the corresponding plaintext bit while `doFinal` cannot prove data integrity.

**Question 7.** What is the Java API difference between ChaCha20 and ChaCha20-Poly1305?

**Answer:** Raw ChaCha20 uses `ChaCha20ParameterSpec(nonce, counter)` and outputs untagged ciphertext; ChaCha20-Poly1305 uses `IvParameterSpec(nonce)`, supports AAD, outputs ciphertext with a 16-byte Poly1305 tag, and verifies the tag during decryption.

**Question 8.** If an attacker modifies only the AAD without modifying the ciphertext, what happens in AEAD?

**Answer:** If the AAD was included in authentication, decryption will **fail tag verification**. Sent and received AAD bytes must match identically.

**Question 9.** Why can't `"mật_khẩu".getBytes(UTF_8)` be used as a 256-bit key?

**Answer:** A password is not a random 256-bit key sequence with guaranteed entropy and may be the wrong length. You need `KeyGenerator`/`SecureRandom` or a KDF designed for passwords, paired with proper key management.

**Question 10.** Does `Cipher.update` in raw ChaCha20 need to reinitialize the nonce/counter for each chunk?

**Answer:** **No.** Use the same initialized `Cipher` to maintain stream position. Reinitializing from the old counter can reuse the keystream.

**Question 11.** Does ChaCha20-Poly1305 automatically protect against replay of a valid packet?

**Answer:** **No.** AEAD authenticates content within the scope of key/nonce/AAD/tag; it does not maintain a replay window. You need sequence/message IDs and replay state if required by the protocol.

**Question 12.** Why must the tag be verified before using decrypted plaintext?

**Answer:** Because unauthenticated plaintext could be attacker-controlled or come from modified data. With AEAD, only after `doFinal` successfully verifies the tag may plaintext be passed to business logic.

**Question 13.** Should a nonce be generated from a millisecond timestamp while sharing a key across dozens of workers?

**Answer:** That cannot be assumed safe: multiple workers can share the same timestamp, clocks can roll back, and timestamps do not guarantee uniqueness. You need nonce allocation/partitioning or CSPRNG + probability/volume analysis and rotation.

**Question 14.** Why does the RFC test use the fixed key `00..1f`, whereas real applications must not?

**Answer:** Test vectors are public data used to verify algorithm conformance. Keys protecting secrets must have proper entropy and be securely managed.

## 11. Completion Checklist

- [ ] Distinguish a stream cipher from a block cipher and understand `C = P XOR keystream`.
- [ ] Know that IETF ChaCha20 uses a 32-byte key, 12-byte nonce, 32-bit counter, and 64-byte keystream blocks.
- [ ] Explain ARX/20 rounds at a conceptual level without implementing crypto primitives yourself.
- [ ] Ensure a **unique nonce for every encryption under the same key** and prevent collisions across senders/restarts.
- [ ] Never reset the block counter between `Cipher.update` calls on the same stream.
- [ ] Know that raw ChaCha20 is **unauthenticated** and ciphertext bits can be altered without raising an error.
- [ ] Prefer ChaCha20-Poly1305 AEAD or AES-GCM for data requiring confidentiality and integrity.
- [ ] Use `ChaCha20ParameterSpec` for raw ChaCha20 and `IvParameterSpec` for ChaCha20-Poly1305.
- [ ] Call `updateAAD` before data when using AEAD; never release plaintext before tag verification.
- [ ] Design an envelope/protocol with version, nonce, ciphertext, tag, AAD, replay protection, and size limits.
- [ ] Never log/commit secret keys, and never use fixed test keys/nonces in production.
- [ ] Run `ChaCha20StreamDemo.java` with `javac --release 11` and get all eight PASS groups.
- [ ] Verify behavior on the actual Java 11 runtime/provider in CI if the product supports that baseline.

## Official Sources

1. [RFC 8439 — ChaCha20 and Poly1305 for IETF Protocols: block function, stream encryption, nonce uniqueness, AEAD](https://www.rfc-editor.org/rfc/rfc8439)
2. [OpenJDK JEP 329 — ChaCha20 and Poly1305 Cryptographic Algorithms (Java 11)](https://openjdk.org/jeps/329)
3. [Java SE 11 — ChaCha20ParameterSpec: 12-byte nonce, int counter, Since 11](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/javax/crypto/spec/ChaCha20ParameterSpec.html)
4. [Java SE 11 — Cipher: getInstance, init, update, doFinal, updateAAD](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/javax/crypto/Cipher.html)
5. [Java SE 11 — KeyGenerator: generating secret keys](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/javax/crypto/KeyGenerator.html)
6. [Java SE 11 — IvParameterSpec: nonce/IV for ChaCha20-Poly1305](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/javax/crypto/spec/IvParameterSpec.html)
7. [Java SE 11 — AEADBadTagException: authentication tag mismatch](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/javax/crypto/AEADBadTagException.html)
8. [Java SE 11 — SecureRandom: appropriate CSPRNG for secrets/nonces](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/security/SecureRandom.html)
9. [Java SE 11 — Java Security Standard Algorithm Names: ChaCha20 and ChaCha20-Poly1305](https://docs.oracle.com/en/java/javase/11/docs/specs/security/standard-names.html)
10. [Java SE 26 — ChaCha20ParameterSpec: API still supported in modern JDKs](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/javax/crypto/spec/ChaCha20ParameterSpec.html)
