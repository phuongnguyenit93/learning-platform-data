# `ChaCha20ParameterSpec`: 96-Bit Nonce and 32-Bit Block Counter in Java 11+

## 1. Purpose and Role of the API

**`ChaCha20ParameterSpec`** is a class in the `javax.crypto.spec` package, introduced in **Java 11** alongside standard ChaCha20 support in the Java Cryptography Architecture (JCA/JCE, JEP 329). It is used to pass **initialization parameters** to the `ChaCha20` stream cipher algorithm:

```java
byte[] nonce = new byte[12];                 // 96 bits
new SecureRandom().nextBytes(nonce);
int initialCounter = 1;                     // initial block counter

ChaCha20ParameterSpec spec =
        new ChaCha20ParameterSpec(nonce, initialCounter);
```

This API **remains supported in current JDKs** and is not a legacy API. It **does not hold a secret key**, does not encrypt data by itself, and does not replace `Cipher` or `SecretKey`. Its two fields are:

- **Nonce:** a **12-byte = 96-bit** array used to distinguish different encryptions under the same key. **You must not repeat a nonce with the same key** when using ChaCha20 under standard designs.
- **Counter:** a 32-bit `int` value specifying the **index of the first keystream block** that ChaCha20 will use for encryption. The counter increments internally each time the algorithm needs the next 64-byte keystream block.

ChaCha20 is a **stream cipher**: it generates a keystream from key + nonce + counter and XORs the keystream with the plaintext. Therefore, you must distinguish **encryption for confidentiality** from **authentication against tampering**. Raw ChaCha20 **does not produce an authentication tag**; when developing new protocols/applications requiring encryption and integrity, you should normally use **ChaCha20-Poly1305 (AEAD)** rather than standalone ChaCha20. `ChaCha20ParameterSpec` is used only with **`Cipher.getInstance("ChaCha20")`**; ChaCha20-Poly1305 uses a different parameter class, explained in Section 7.

## 2. API Signature and Components

Public definition:

```java
package javax.crypto.spec;

public final class ChaCha20ParameterSpec implements AlgorithmParameterSpec {
    public ChaCha20ParameterSpec(byte[] nonce, int counter);
    public byte[] getNonce();
    public int getCounter();
}
```

This is a **condensed signature for study**, not a Java file to copy and compile yourself.

| Component | Type | Role |
| --- | --- | --- |
| `ChaCha20ParameterSpec(byte[] nonce, int counter)` | Constructor | Sets the 12-byte nonce and initial 32-bit counter |
| `getNonce()` | `byte[]` | Returns a **fresh copy** of the nonce on each call |
| `getCounter()` | `int` | Returns the exact configured counter value |
| `AlgorithmParameterSpec` | Interface | Common contract for algorithm parameters passed to `Cipher.init` |
| `Cipher.getInstance("ChaCha20")` | `Cipher` | Obtains a ChaCha20 implementation from a security provider |
| `Cipher.init(mode, key, spec)` | Method | Supplies key, nonce, and counter for encryption or decryption |

**Constructor input validation:** `nonce == null` throws `NullPointerException`; a nonce whose length is not **12 bytes** throws `IllegalArgumentException`. The constructor **does not generate a random nonce**, does not ensure the nonce has not been used previously, and does not validate key suitability: those responsibilities belong to the application and `Cipher.init`.

Example accessing parameters:

```java
byte[] n = new byte[12];
ChaCha20ParameterSpec p = new ChaCha20ParameterSpec(n, 1);

System.out.println(p.getNonce().length); // 12
System.out.println(p.getCounter());      // 1
```

This snippet assumes `javax.crypto.spec.ChaCha20ParameterSpec` is imported and is placed inside a method; **an all-zero nonce is only for illustrating structure**, not an appropriate way to generate nonces for multiple messages in production.

### 2.1. Defensive Copying of the Nonce

`ChaCha20ParameterSpec` **copies the input nonce array** at construction time and `getNonce()` returns a **new array** each time. This prevents callers from silently mutating stored parameters:

```java
byte[] original = new byte[12];
ChaCha20ParameterSpec p = new ChaCha20ParameterSpec(original, 1);

byte[] before = p.getNonce();
original[0] = 99;             // Does not alter nonce inside p.
byte[] extracted = p.getNonce();
extracted[1] = 88;            // Does not alter nonce inside p.

boolean unchanged = Arrays.equals(before, p.getNonce()); // true
```

This illustrative snippet requires importing `java.util.Arrays` and `ChaCha20ParameterSpec`. **Note:** defensive copying only prevents accidental array mutation; it **does not automatically ensure nonce uniqueness** or protect ciphertext from modification.

## 3. Concepts: Key, Nonce, Counter, and Keystream

IETF ChaCha20 (RFC 8439) produces keystream blocks from three parameters:

| Parameter | Size | Characteristics | Must be kept secret? |
| --- | --- | --- | --- |
| **Key** | **256 bits / 32 bytes** | Secret, used for one or more messages per key management policy | **Yes** |
| **Nonce** | **96 bits / 12 bytes** | Must be **unique per key**; may be sent alongside ciphertext for decryption | No, but must be managed properly |
| **Initial block counter** | **32 bits** | Starting position of the keystream, incremented per 64-byte block | No, but must match during decryption |
| **Keystream block** | **512 bits / 64 bytes** | Output of the ChaCha20 block function for a specific `(key, nonce, counter)` | Must never be exposed alongside plaintext in a way that leaks the stream |
| **Plaintext/Ciphertext** | Bytes bounded by data and protocol limits | `ciphertext = plaintext XOR keystream` | Plaintext must be protected per application requirements |

Example of a 150-byte message needing three keystream blocks:

```text
key 256-bit, nonce 96-bit, initial counter = 1
          |
          +--> Block(counter=1) -> 64-byte keystream [0..63]
          +--> Block(counter=2) -> 64-byte keystream [64..127]
          +--> Block(counter=3) -> 64-byte keystream [128..149] (take 22 bytes)
          |
plaintext[150 bytes] XOR keystream[150 bytes] => ciphertext[150 bytes]
```

The counter counts **64-byte blocks**, not bytes, Java characters, or `Cipher.update(...)` calls. For 150 bytes of data, Java automatically consumes consecutive keystream blocks; **you do not increment the counter in a loop** for each `update` call.

**Important:** the same `(key, nonce, counter)` tuple produces the same keystream. Reusing a keystream across two plaintexts is a severe security bug. Specifically, if `C1 = P1 XOR K` and `C2 = P2 XOR K`, then `C1 XOR C2 = P1 XOR P2`, leaking the relationship between the two plaintexts. With a raw stream cipher, there is also **malleability**: an attacker flipping ciphertext bits flips plaintext bits upon decryption without the raw algorithm detecting it.

## 4. Nonce: 12 Bytes, Not Secret, but Strictly Distinct

### 4.1. What Is the Purpose of a Nonce?

A nonce (number used once) ensures the same key can generate **different keystreams** for different messages. IETF ChaCha20 uses a **96-bit nonce**, i.e.:

```java
byte[] nonce = new byte[12]; // 96 bits
new SecureRandom().nextBytes(nonce);
```

This is an **example of generating a nonce** when using a fresh key in a demo program. A random nonce generated by `SecureRandom` **does not provide a 100% mathematical guarantee against collisions** across huge numbers of messages or independent processes.

**Production rule:** for **each key**, you must have a design that guarantees **no nonce reuse**. Common options:

- Allocate a **unique per-key nonce** via a 96-bit counter or a layout such as *sender ID + message sequence number*, persisted durably and avoiding clashes across producers.
- Partition the nonce space across different instances/nodes if sharing a key; never let two workers both start their nonce counter at 0.
- If using random nonces, evaluate **collision probability**, total messages per key, and key rotation policy; never assume randomness is absolute proof of uniqueness.
- **Do not reuse nonces after an application restart** if the key remains the same; persist the counter and update it atomically, or rotate keys per an approved architecture.

A nonce is **neither a password nor a key**. It can be stored as metadata alongside the ciphertext. However, **modifying the nonce** causes wrong decryption, so real stored/transmitted data requires an **authenticated format** to detect modifications to the nonce, ciphertext, and related metadata.

### 4.2. How Dangerous Is Repeating a Nonce Under the Same Key?

Never think "just changing the counter lets me reuse a nonce for a new message". Because each message can span **multiple block counters** and counter ranges can easily **overlap**, shifting the initial counter slightly can still reuse keystream blocks.

Flawed design example:

```text
Message A: same key, same nonce, initialCounter=1, length=150 bytes
  -> uses blocks 1, 2, 3

Message B: same key, same nonce, initialCounter=2, length=90 bytes
  -> uses blocks 2, 3

=> Blocks 2 and 3 are reused across two messages: UNSAFE.
```

Hence **the block counter is not an independent nonce allocator**. The simpler and safer approach is **a fresh unique nonce per message under the same key**, with the initial counter fixed by the protocol (usually 0 or 1).

If a specialized protocol explicitly allocates counter ranges under one nonce, it requires a non-overlap proof, length limits, and cryptographic review. Never invent such a scheme for ordinary applications.

### 4.3. Where Does the Nonce Come From During Decryption?

The decrypting side needs the **exact key, exact nonce, and exact initial counter** used during encryption. The nonce and counter may be stored in a data header/envelope (e.g., `version | keyId | nonce | counter | ciphertext`). **Never store the key in the clear** in the same payload.

However, with raw ChaCha20, that envelope lacks an authentication tag and **does not guarantee integrity**. Practical recommendation is to use **ChaCha20-Poly1305** with an authenticated format and proper nonce/key management (see Sections 7 and 11).

## 5. 32-Bit Block Counter: Where It Starts and Why There Is a Limit

### 5.1. Counter Is a Block Index, Not a Message Count

The constructor accepts `int counter`:

```java
ChaCha20ParameterSpec p0 = new ChaCha20ParameterSpec(nonce, 0);
ChaCha20ParameterSpec p1 = new ChaCha20ParameterSpec(nonce, 1);
```

In RFC 8439, the block counter **can start at 0 or 1 depending on the protocol**. For raw ChaCha20, both are valid algorithm block counter values. For **ChaCha20-Poly1305**, block counter 0 generates the **one-time Poly1305 key**, while payload encryption starts at counter 1 per the AEAD design. **Applications do not manually set the counter for `ChaCha20-Poly1305`**.

In Java, `Cipher` automatically increments the counter when producing the next keystream block. Never use `counter` as a **wall-clock timer**, **sequence ID**, or **count of `Cipher.doFinal()` calls**. In particular, reinitializing a `Cipher` from scratch with the **same `(key, nonce, counter)`** for different chunks **restarts the keystream**, rather than continuing from the previous offset.

### 5.2. Why Does Java Use `int` When the RFC Says 32-Bit Unsigned?

`ChaCha20ParameterSpec.getCounter()` has Java type `int`, and Java's `int` is **signed**. However, the ChaCha20 algorithm state has a **32-bit word** whose bits act as a 32-bit counter. Thus Java's `-1` has the bit pattern `0xffffffff`, corresponding to **4,294,967,295 when interpreted as unsigned**:

```java
ChaCha20ParameterSpec p =
        new ChaCha20ParameterSpec(new byte[12], -1);

System.out.println(p.getCounter());                    // -1
System.out.println(Integer.toUnsignedString(p.getCounter())); // 4294967295
```

This illustrates **bit representation**, not a recommendation to initialize the counter near overflow. Because the counter state is only 32 bits, once the counter reaches the end of its range you must not continue using the keystream by **wrapping around to already-used blocks**.

### 5.3. Block Limits and Avoiding Counter Overflow

Each ChaCha20 block yields **64 bytes of keystream**, and the counter has only **2^32 distinct states**. Therefore, the theoretical upper bound using the entire counter space is roughly **256 GiB** of keystream for one key/nonce; in practice, the remaining blocks depend on the **initial counter** and protocol rules. With `initial counter = 1` and block 0 reserved for another purpose, at most `2^32 - 1` blocks remain (nearly 256 GiB).

This is an **algorithmic limit**, not a recommendation to encrypt a multi-hundred-GiB file under a single nonce. In real software:

- Split data into records/messages with separate nonces and strict size limits.
- Rotate/rekey according to key management policy.
- Do not blindly rely on a specific provider throwing a "counter overflow" exception: **design so you never approach the limit**.
- Never wrap the counter back to 0 when exhausted; doing so reuses the keystream.
- Never manually create multiple `Cipher` instances with overlapping counter ranges for the same key/nonce.

`Cipher.update(...)` and `doFinal(...)` handle keystream consumption within **a single `Cipher` lifecycle**; you do not need to count chunks to update the counter manually.

## 6. Creating `Cipher.getInstance("ChaCha20")` from `ChaCha20ParameterSpec`

A minimal encryption/decryption flow:

```java
// key is a 256-bit SecretKey for ChaCha20.
// nonce is a byte[12] unique for this key.
// plaintext is byte[].
ChaCha20ParameterSpec parameters = new ChaCha20ParameterSpec(nonce, 1);

Cipher encrypt = Cipher.getInstance("ChaCha20");
encrypt.init(Cipher.ENCRYPT_MODE, key, parameters);
byte[] ciphertext = encrypt.doFinal(plaintext);

Cipher decrypt = Cipher.getInstance("ChaCha20");
decrypt.init(Cipher.DECRYPT_MODE, key, parameters);
byte[] recovered = decrypt.doFinal(ciphertext);
```

This is **illustrative code**, needing imports and declarations for `key`, `nonce`, and `plaintext`. Section 9 contains a complete, tested standalone program.

Rules:

1. `key` must be a **256-bit key** compatible with the algorithm. It can be generated with `KeyGenerator.getInstance("ChaCha20")` or properly managed 32 random bytes via `SecretKeySpec(bytes, "ChaCha20")`.
2. `nonce` is **12 bytes**; never use a fixed or repeated value across **new encryptions** under the same key.
3. When **decrypting an existing ciphertext**, you must reuse the **exact nonce and counter** from that encryption. This is not *encrypting another message*, so it does not violate encryption uniqueness.
4. `doFinal` returns a `byte[]` ciphertext of the **same length** as plaintext in raw ChaCha20, with no padding or authentication tag added.
5. `Cipher` **must not be assumed thread-safe**. Create a separate instance per operation and never share one mutable `Cipher` across threads.
6. `Cipher.update` can be used for streaming encryption, provided you stay within **the same Cipher lifecycle** and manage length/counter properly; do not re-`init` with the old tuple for every chunk.
7. **Do not use raw ChaCha20 for unauthenticated messages** in new applications; read the next section before choosing a production algorithm.

### 6.1. What Happens When Decrypting with the Wrong Nonce or Counter?

When decrypting with the same key but a **wrong nonce or counter**, raw ChaCha20 XORs the ciphertext with a **different keystream**, yielding garbage output. Because there is no tag, it **cannot tell that the result is junk or tampered data**. `Cipher.doFinal` can succeed while returning completely wrong plaintext.

This differs sharply from an **AEAD cipher**: when a tag is invalid, AEAD decryption refuses to return plaintext as if authentication succeeded.

## 7. Do Not Confuse `ChaCha20ParameterSpec` with ChaCha20-Poly1305 Parameters

Java 11 supports both algorithms:

| Criterion | Raw `ChaCha20` | `ChaCha20-Poly1305` |
| --- | --- | --- |
| `Cipher.getInstance` | `"ChaCha20"` | `"ChaCha20-Poly1305"` |
| Passing nonce | `ChaCha20ParameterSpec` | **`IvParameterSpec`** with 12-byte IV |
| Counter | Application chooses initial counter via `ChaCha20ParameterSpec` | Algorithm manages counter internally; **no separate counter passed** |
| Confidentiality | Yes | Yes |
| Integrity/authentication | **No** | **Yes**, via Poly1305 authentication tag |
| AAD | No authenticated AAD | Supports `Cipher.updateAAD(...)` |
| Modified ciphertext | Can decrypt to wrong data **silently** | Decryption rejects with authentication error, typically `AEADBadTagException` |
| Ciphertext length | Equal to plaintext length | Adds **16-byte tag** (in common JCE format) |
| Preference for new apps | Only when the protocol already provides an independent, properly designed/reviewed integrity mechanism | **Generally preferred** for encrypting data needing secrecy and integrity |

ChaCha20-Poly1305 syntax:

```java
byte[] nonce = new byte[12];
new SecureRandom().nextBytes(nonce);

Cipher cipher = Cipher.getInstance("ChaCha20-Poly1305");
cipher.init(Cipher.ENCRYPT_MODE, key, new IvParameterSpec(nonce));
cipher.updateAAD(aad); // If AAD metadata exists, pass it before the data.
byte[] sealed = cipher.doFinal(plaintext);
```

This is an illustrative example where `key` must be a valid 256-bit key and `aad` is an agreed-upon `byte[]`; full code is in Section 9.

**Important:** do not pass `ChaCha20ParameterSpec` into `Cipher.getInstance("ChaCha20-Poly1305")` expecting the provider to accept a counter; with SunJCE, AEAD mode uses **`IvParameterSpec`**. Do not switch to `GCMParameterSpec` either—that class is for GCM, not ChaCha20-Poly1305.

### 7.1. Counter Inside ChaCha20-Poly1305

Per RFC 8439, AEAD ChaCha20-Poly1305 uses ChaCha20 block **counter=0** to generate the one-time Poly1305 key, and encrypts the payload starting at **counter=1**. This is an **internal detail of the AEAD construction**, not a place where the user passes `ChaCha20ParameterSpec(nonce, 1)`.

If an AEAD nonce repeats with the same key, the risk is especially severe: keystream reuse and compromise of the authentication mechanism. Do not treat `ChaCha20-Poly1305` as a reason to relax nonce uniqueness.

### 7.2. What Is AAD?

`Cipher.updateAAD(...)` accepts **Additional Authenticated Data**: data authenticated alongside the ciphertext but not encrypted into the body (for example version, key ID, sequence number, message type). The decryptor must provide the **exact same AAD byte-for-byte** before `doFinal`. Modifying AAD, nonce, or ciphertext causes tag verification to fail with overwhelming probability.

For real applications, explicitly define the formatting of packet/envelope components so there is no **ambiguity** between fields. Do not pass an arbitrary Java object and assume both sides serialize it identically.

## 8. Nonce Safety Principles: Lifecycle Management, Zero Reuse

**Core rule: unique `(key, nonce)` for every encryption.** Counter does **not** replace the nonce.

An illustrative envelope (not a built-in Java serialization standard):

```text
version | algorithm-id | key-id | nonce[12] | ciphertext | tag[16]
```

Applications transmit/store the **non-secret nonce**, while the key lives in a keystore/KMS or secret management system; **never store plaintext keys inside packets**. Meaningful headers should be placed in AAD or a full-envelope authentication mechanism so an attacker cannot tamper with version, algorithm, key ID, or message type undetected.

**Nonce generator notes:**

- A **durable counter/sequence** that never repeats per key is usually easier to prove unique than uncontrolled random nonces, especially at very high message volumes.
- Partition nonces across **multiple servers/producers** sharing a key and handle restarts/crashes/retries; never let two processes emit the same nonce.
- Before re-encrypting a message after a retry, decide whether the protocol permits **re-sending the original ciphertext**. If **re-encrypting a payload**, a fresh nonce is required per contract; never assume reusing the old nonce is valid.
- With **random 96-bit nonces**, enforce a cap on encryptions per key and evaluate collision probability (birthday bound). Never claim "SecureRandom makes nonce collisions impossible".
- Rotate keys periodically based on volume/key age and follow cryptographic policy; never use nonce uniqueness as a substitute for key management.
- If splitting large data into records, each record must have a properly allocated nonce/sequence, its own authentication tag, and replay protection where needed. Continuous raw ChaCha20 encryption over unbounded data is not a recommended application architecture.
- Never use a user password directly as a ChaCha20 key; if the source is a password, use a modern KDF with proper salt/work factor, or better yet obtain a random 256-bit key from a KMS.

## 9. Complete Java 11 Program: Nonce, Counter, Integrity, and AEAD

The following example runs **entirely in memory** with no network or external dependencies beyond the JDK. It performs:

1. Generates a random 256-bit key and random 12-byte nonce for the raw ChaCha20 example.
2. Creates `ChaCha20ParameterSpec(nonce, 1)`, encrypts, and decrypts using exact parameters.
3. Proves the constructor and getter **defensively copy the nonce**.
4. Attempts decryption with the **wrong counter**: lacking an authentication tag, data decrypts but **does not match plaintext**.
5. Flips one byte of raw ChaCha20 ciphertext: **no authentication error**.
6. Catches `IllegalArgumentException` for an 11-byte nonce.
7. Displays `int -1` as an unsigned 32-bit integer to show counter representation.
8. Uses a **fresh key and different nonce** for `ChaCha20-Poly1305`, encrypts with AAD, and proves a tampered tag triggers `AEADBadTagException`.

**Create `ChaCha20NonceCounterDemo.java`:**

```java
import java.nio.charset.StandardCharsets;
import java.security.SecureRandom;
import java.util.Arrays;
import javax.crypto.AEADBadTagException;
import javax.crypto.Cipher;
import javax.crypto.spec.ChaCha20ParameterSpec;
import javax.crypto.spec.IvParameterSpec;
import javax.crypto.spec.SecretKeySpec;

public class ChaCha20NonceCounterDemo {
    private static final SecureRandom RANDOM = new SecureRandom();

    static SecretKeySpec freshKey() {
        byte[] keyBytes = new byte[32];
        RANDOM.nextBytes(keyBytes);
        return new SecretKeySpec(keyBytes, "ChaCha20");
    }

    static byte[] freshNonce() {
        byte[] nonce = new byte[12];
        RANDOM.nextBytes(nonce);
        return nonce;
    }

    static byte[] rawCipher(int mode, SecretKeySpec key,
                            ChaCha20ParameterSpec spec, byte[] input)
            throws Exception {
        Cipher cipher = Cipher.getInstance("ChaCha20");
        cipher.init(mode, key, spec);
        return cipher.doFinal(input);
    }

    public static void main(String[] args) throws Exception {
        SecretKeySpec key = freshKey();
        byte[] nonce = freshNonce();
        ChaCha20ParameterSpec params = new ChaCha20ParameterSpec(nonce, 1);
        byte[] message = "ChaCha20 trong Java 11: Xin chào!"
                .getBytes(StandardCharsets.UTF_8);

        System.out.println("nonce bytes: " + params.getNonce().length);
        System.out.println("initial counter: " + params.getCounter());

        byte[] cipherText = rawCipher(Cipher.ENCRYPT_MODE, key, params, message);
        byte[] recovered = rawCipher(Cipher.DECRYPT_MODE, key, params, cipherText);
        System.out.println("ciphertext length equals plaintext: " +
                (cipherText.length == message.length));
        System.out.println("raw ChaCha20 round-trip: " +
                Arrays.equals(message, recovered));

        byte[] saved = params.getNonce();
        nonce[0] ^= 1; // Mutate the constructor's original input array.
        System.out.println("constructor copied nonce: " +
                Arrays.equals(saved, params.getNonce()));
        byte[] extracted = params.getNonce();
        extracted[1] ^= 1; // Mutate a returned array.
        System.out.println("getter copied nonce: " +
                Arrays.equals(saved, params.getNonce()));

        ChaCha20ParameterSpec wrongCounter =
                new ChaCha20ParameterSpec(params.getNonce(), 2);
        byte[] wrong = rawCipher(Cipher.DECRYPT_MODE,
                key, wrongCounter, cipherText);
        System.out.println("wrong counter gives original: " +
                Arrays.equals(message, wrong));

        byte[] tampered = cipherText.clone();
        tampered[0] ^= 1;
        byte[] rawTamperResult = rawCipher(Cipher.DECRYPT_MODE,
                key, params, tampered);
        System.out.println("raw tampering raised exception: false");
        System.out.println("raw tampering changed plaintext: " +
                !Arrays.equals(message, rawTamperResult));

        try {
            new ChaCha20ParameterSpec(new byte[11], 1);
            System.out.println("invalid nonce: unexpected");
        } catch (IllegalArgumentException expected) {
            System.out.println("invalid nonce: IllegalArgumentException");
        }

        ChaCha20ParameterSpec unsigned =
                new ChaCha20ParameterSpec(new byte[12], -1);
        System.out.println("counter unsigned example: " +
                Integer.toUnsignedString(unsigned.getCounter()));

        SecretKeySpec aeadKey = freshKey();
        byte[] aeadNonce = freshNonce();
        byte[] aad = "meta:v1".getBytes(StandardCharsets.UTF_8);

        Cipher aeadEncrypt = Cipher.getInstance("ChaCha20-Poly1305");
        aeadEncrypt.init(Cipher.ENCRYPT_MODE, aeadKey,
                new IvParameterSpec(aeadNonce));
        aeadEncrypt.updateAAD(aad);
        byte[] authenticated = aeadEncrypt.doFinal(message);

        Cipher aeadDecrypt = Cipher.getInstance("ChaCha20-Poly1305");
        aeadDecrypt.init(Cipher.DECRYPT_MODE, aeadKey,
                new IvParameterSpec(aeadNonce));
        aeadDecrypt.updateAAD(aad);
        System.out.println("AEAD round-trip: " +
                Arrays.equals(message, aeadDecrypt.doFinal(authenticated)));
        System.out.println("AEAD tag adds 16 bytes: " +
                (authenticated.length == message.length + 16));

        authenticated[authenticated.length - 1] ^= 1;
        Cipher corrupted = Cipher.getInstance("ChaCha20-Poly1305");
        corrupted.init(Cipher.DECRYPT_MODE, aeadKey,
                new IvParameterSpec(aeadNonce));
        corrupted.updateAAD(aad);
        try {
            corrupted.doFinal(authenticated);
            System.out.println("AEAD tampering: unexpected");
        } catch (AEADBadTagException expected) {
            System.out.println("AEAD tampering: AEADBadTagException");
        }
    }
}
```

**Compile and run with JDK 11 or later:**

```bash
javac --release 11 -encoding UTF-8 ChaCha20NonceCounterDemo.java
java ChaCha20NonceCounterDemo
```

**Verified expected output** (without printing keys or real secret/metadata nonces):

```text
nonce bytes: 12
initial counter: 1
ciphertext length equals plaintext: true
raw ChaCha20 round-trip: true
constructor copied nonce: true
getter copied nonce: true
wrong counter gives original: false
raw tampering raised exception: false
raw tampering changed plaintext: true
invalid nonce: IllegalArgumentException
counter unsigned example: 4294967295
AEAD round-trip: true
AEAD tag adds 16 bytes: true
AEAD tampering: AEADBadTagException
```

### 9.1. Why Is the Output Stable Even Though Keys/Nonces Are Random?

The program does not print random ciphertext bytes; it only prints **logical invariants** such as lengths, round-trip success, and authentication error notices. Each run with fresh keys/nonces tests the exact same behavior.

- **`nonce bytes: 12`**: exact length required by the constructor.
- **`raw ChaCha20 round-trip: true`**: decryption uses the same key/nonce/counter and recovers the exact plaintext.
- **`constructor copied nonce: true`**, **`getter copied nonce: true`**: mutating external arrays does not alter parameters stored in `ChaCha20ParameterSpec`.
- **`wrong counter gives original: false`**: counter=2 generates a different keystream than counter=1, so plaintext is not recovered. There is no mechanism to "auto-read the counter" from ciphertext.
- **`raw tampering raised exception: false`**: in the example, raw ChaCha20 decryption succeeded on tampered ciphertext; this line prints after `doFinal(...)` completes. A bit flip corrupts the plaintext with no authentication tag to raise an alert.
- **`invalid nonce: IllegalArgumentException`**: an 11-byte nonce is rejected immediately upon creating the spec.
- **`counter unsigned example: 4294967295`**: unsigned representation of `int -1`; **do not use this value to encrypt a large message**.
- **`AEAD round-trip: true`**: unlike raw ChaCha20, ChaCha20-Poly1305 verifies the tag during decryption.
- **`AEAD tag adds 16 bytes: true`**: JCE outputs ciphertext accompanied by a 16-byte Poly1305 tag.
- **`AEAD tampering: AEADBadTagException`**: modifying 1 byte of the tag causes decryption to be rejected. Never accept or use plaintext when authentication fails.

**Security note:** this is a local cryptography exercise. Production needs a versioned format, persisted nonces/key IDs, multi-process collision prevention, key protection, and message limits; do not take this demo directly as a complete security protocol.

## 10. Verifying Against the Standard RFC 8439 Test Vector

One way to verify compatibility **without relying on random keys/nonces** is using the ChaCha20 vector from **RFC 8439 §2.3.2**. Given:

- Key = 32 ascending bytes `00 01 02 ... 1f`.
- Nonce = `00 00 00 09 00 00 00 4a 00 00 00 00`.
- Initial counter = **1**.
- Input = **64 zero bytes**.

Because `ciphertext = plaintext XOR keystream`, when plaintext is all zeros, the 64 output bytes are exactly one keystream block. The **first 16 bytes** per RFC are `10 f1 e7 e4 d1 3b 59 15 50 0f dd 1f a3 20 71 c4`.

Create **`ChaCha20RfcVector.java`**:

```java
import java.util.Arrays;
import javax.crypto.Cipher;
import javax.crypto.spec.SecretKeySpec;
import javax.crypto.spec.ChaCha20ParameterSpec;

public class ChaCha20RfcVector {
    private static byte[] hex(String s) {
        byte[] bytes = new byte[s.length() / 2];
        for (int i = 0; i < bytes.length; i++) {
            bytes[i] = (byte) Integer.parseInt(
                    s.substring(2*i, 2*i+2), 16);
        }
        return bytes;
    }

    public static void main(String[] args) throws Exception {
        byte[] key = new byte[32];
        for (int i = 0; i < 32; i++) key[i] = (byte)i;

        byte[] nonce = hex("000000090000004a00000000");
        Cipher cipher = Cipher.getInstance("ChaCha20");
        cipher.init(Cipher.ENCRYPT_MODE,
                new SecretKeySpec(key, "ChaCha20"),
                new ChaCha20ParameterSpec(nonce, 1));
        byte[] output = cipher.doFinal(new byte[64]);
        byte[] prefix = Arrays.copyOf(output, 16);

        System.out.println("RFC 8439 block vector matches: " +
                Arrays.equals(prefix,
                        hex("10f1e7e4d13b5915500fdd1fa32071c4")));
    }
}
```

Compile and run:

```bash
javac --release 11 -encoding UTF-8 ChaCha20RfcVector.java
java ChaCha20RfcVector
```

**Verified output:**

```text
RFC 8439 block vector matches: true
```

This is a **public test vector, for testing only**. **Never use this fixed key/nonce to protect real data**. Test vectors confirm how Java implements **key, nonce, initial counter, and byte ordering** per the RFC; they do not prove the application protocol manages nonces, integrity, or secret storage securely.

## 11. Common Errors: From Compile-Time to Security Flaws

| Issue | Cause | Fix |
| --- | --- | --- |
| `IllegalArgumentException` creating spec | Nonce is not exactly **12 bytes** | Allocate `byte[12]`; do not treat `String.length()==12` as sufficient |
| `NullPointerException` creating spec | `nonce == null` | Allocate a valid byte array first |
| `InvalidKeyException` at `Cipher.init` | Wrong key algorithm/length, e.g., not 256-bit ChaCha20 | Create a 32-byte key via CSPRNG or supported `KeyGenerator` |
| `InvalidAlgorithmParameterException` at `Cipher.init` | Wrong spec type passed for algorithm | `ChaCha20` uses `ChaCha20ParameterSpec`; `ChaCha20-Poly1305` uses `IvParameterSpec` |
| `NoSuchAlgorithmException` / `NoSuchPaddingException` | Provider/runtime lacks the requested algorithm | Check Java 11+ JDK/provider and security provider configuration |
| Ciphertext decrypts to garbage without throwing | Wrong key/nonce/counter or tampered ciphertext; raw ChaCha20 has no tag | Check parameters; use **AEAD** to authenticate data |
| `AEADBadTagException` | Key/nonce/AAD/tag/ciphertext mismatch or modified data | Treat as an **authentication failure**, do not return plaintext, do not disable checks |
| Nonce reused after restart | Nonce counter wasn't persisted or key was kept | Persist sequence durably, partition writers, rotate keys |
| Using counter=2 to "avoid" nonce collision with another message | Block ranges can overlap despite different starting counters | Issue a **fresh unique nonce** per message |
| `getNonce()` ignores mutations to original `nonce` array | Spec copies the array | This is **correct** behavior, not a bug |
| `String.length()` differs from ciphertext byte length | UTF-16 code units differ from UTF-8 bytes | Encode `String` with `StandardCharsets.UTF_8` and encrypt `byte[]` |
| Manually incrementing counter after each `update` | Counter counts **64-byte blocks**, not update calls | Let `Cipher` maintain state across updates |
| Counter approaches 32-bit limit | Risk of exhaustion/wrap and keystream reuse | Bound sizes, split messages and nonces, rekey beforehand |
| Using `Cipher.getInstance("ChaCha20")` on attacker-modifiable data | **No authentication tag** | Use `ChaCha20-Poly1305` or a proven integrity protocol |
| Sharing one `Cipher` across threads | Cipher holds internal stream state | Create separate instances; do not share unsynchronized |
| Arbitrarily logging keys/nonces/ciphertexts | Leaks keys/metadata or sensitive data | Never log keys, protect metadata, and limit logging |
| Observing different test outputs on each run | Key/nonce use `SecureRandom` | Assert round-trip logic; use RFC vectors for deterministic checks |

### 11.1. Wrong Counters Usually Do Not Throw Exceptions

Do not write unit tests that merely assert no exception is thrown and conclude decryption succeeded. Raw ChaCha20 can return any `byte[]` of the same input length; **corrupted plaintext does not cause `doFinal` to fail**.

To test properly, compare recovered plaintext to expected bytes with `Arrays.equals(...)`. Real applications need **integrity verification** via AEAD so tampered results are never accepted.

### 11.2. Nonce Bugs in Byte and Charset Handling

A nonce is a **byte array**, not a Unicode string. `"123456789012".getBytes(UTF_8)` may be 12 bytes in a naive case, yet it **does not guarantee uniqueness** and consists of predictable text bytes. With Vietnamese characters, UTF-8 byte length also differs from Java character count. Never build nonces by slicing date/time strings, usernames, or timestamps lacking collision protection.

If storing nonces in Base64/hex, you must **decode back to exact 12 bytes** before constructing the spec. `getNonce()` returns bytes, not a preformatted string. When serializing messages, specify byte order and format version so both sides parse identically.

### 11.3. Distinguishing Format Checks from Security Guarantees

`nonce.length == 12` only checks **length**. `getCounter() == 1` only checks the **counter value**. `Cipher.init(...)` succeeding only shows the provider accepted the parameters. None of those steps **proves the nonce has never been repeated**, that the key is sufficiently secret, that ciphertext wasn't modified, or that an attacker cannot replay the message.

Consequently, security reviews are required at the **protocol level**, not just individual Java API call tests.

## 12. Designing Secure Ciphertext Storage and Transmission

If an application needs to encrypt a message and store or transmit it to another system, a practical design should specify an explicit **protocol envelope**:

```text
header:
  version       : 1 byte (example)
  algorithmId   : 1 byte (example "ChaCha20-Poly1305")
  keyId         : ID referencing key in KMS/keystore
  nonce         : 12 bytes, unique per keyId/key material

body:
  ciphertext    : encrypted byte[]
  tag           : 16 authentication bytes (per chosen AEAD format)
```

This is an **illustrative design**, not a standard format generated automatically by Java. Byte order, framing, field lengths, and AAD ordering must be clearly specified to avoid ambiguity. With `Cipher.getInstance("ChaCha20-Poly1305")`, JCE returns `byte[]` as **ciphertext followed by tag**; if an external format separates the tag, the application must split/rejoin per contract and **never drop the tag**.

The receiver must verify:

1. Are the algorithm and version permitted?
2. Fetch the right **key** from KMS by `keyId`; never switch algorithms/keys based on unauthenticated data without policy controls.
3. Read the **exact 12-byte nonce** and construct `IvParameterSpec` for AEAD.
4. Supply the **exact AAD bytes** used by the sender.
5. Call `doFinal` and **use plaintext only after tag verification succeeds**.
6. Handle `AEADBadTagException` as a security error, without infinitely retrying across different plaintexts/keys/encodings to "guess decryption".

**Replay protection** lies outside confidentiality/integrity: a valid AEAD tag does not prove the message wasn't sent earlier. If the protocol requires replay defense, use an **authenticated** sequence number/timestamp/window and anti-replay state.

## 13. When to Keep Raw ChaCha20 vs. Choosing AEAD

**`ChaCha20ParameterSpec` is not obsolete** and still has legitimate uses: reading/writing existing formats, executing test vectors, and interoperating with protocols that mandate a separate, verified **authentication mechanism**. What to avoid is using **raw ChaCha20 as a self-contained solution for confidentiality + integrity**.

For **new applications needing message encryption**, typically prefer:

- **ChaCha20-Poly1305 (AEAD)** per RFC 8439, when the environment supports it and key/nonce management and policies align.
- Or **AES-GCM (AEAD)** if protocol, hardware/platform, or policy mandates that algorithm.
- In both cases, **nonce/IV uniqueness** under the same key, key management, and AAD/ciphertext authentication remain essential. **Never invent your own crypto protocol** without review.

**Never use RC4 or weakened stream ciphers** as substitutes, nor use "encrypt then append CRC32/plain hash" as a MAC. CRC32 and unkeyed hashes **do not provide message authentication**. If forced to use an encryption-only primitive by a specific protocol, you must have an independently specified and analyzed authentication mechanism with proper Encrypt-then-MAC ordering, key separation, replay protection, and framing.

## 14. Self-Check Exercises

**Question 1.** What fields does `ChaCha20ParameterSpec` store?  
**Answer:** A **12-byte nonce** and a **32-bit initial block counter**; it does not contain a key.

**Question 2.** Does the counter increment after every byte, every `Cipher.update`, or every block?  
**Answer:** By **64-byte keystream block**. `Cipher` manages the block counter internally while processing input.

**Question 3.** Why are two encryptions using the same key/nonce/counter dangerous?  
**Answer:** Keystream reuse; `C1 XOR C2 = P1 XOR P2`, which can leak data. Changing the counter for a new message **does not guarantee non-overlap**.

**Question 4.** Must the nonce be hidden from the ciphertext recipient?  
**Answer:** No; it is not a secret. However, it must be **unique per key** and handled properly within an integrity-protected format.

**Question 5.** Can you use a fresh random nonce when decrypting?  
**Answer:** No. You must use the **exact nonce and initial counter** from the encrypted ciphertext.

**Question 6.** Does `getNonce()` return a reference to the internally stored array?  
**Answer:** No. The Javadoc specifies it returns a **new array each time**, and the constructor also retains a copy of the nonce.

**Question 7.** What error does `ChaCha20ParameterSpec(new byte[8], 1)` throw?  
**Answer:** `IllegalArgumentException`, because the nonce must be 12 bytes long.

**Question 8.** Does `getCounter()` returning `-1` mean the algorithm uses a negative counter?  
**Answer:** Java's `int` uses a signed representation, whereas the counter state is 32 bits; bit pattern `0xffffffff` equals `4294967295` unsigned. Do not pick values near overflow.

**Question 9.** Does `ChaCha20-Poly1305` use `ChaCha20ParameterSpec(nonce, 1)`?  
**Answer:** With JDK Java 11 SunJCE, **no**. Use `IvParameterSpec(nonce)`; the AEAD counter is managed internally by the algorithm.

**Question 10.** Does modifying 1 byte of raw ChaCha20 ciphertext necessarily throw an exception?  
**Answer:** No. There is no authentication tag to detect modification; use AEAD or an appropriate authentication mechanism.

**Question 11.** Why can the RFC vector program use a fixed key/nonce?  
**Answer:** Because it is a **public test vector to verify the algorithm**, not used to encrypt secrets or production data.

**Question 12.** What should you use if new application messages need encryption and integrity?  
**Answer:** Typically **ChaCha20-Poly1305** or another modern AEAD per policy, with unique keys/nonces, exact AAD, tag storage, and authentication error handling.

## 15. Takeaways and Source References

- **`ChaCha20ParameterSpec(byte[12] nonce, int counter)`** exists since Java 11 and remains current today.
- **Nonce = 96 bits**, **counter = 32 bits**, **keystream block = 64 bytes**, **key = 256 bits**.
- Nonces must be **unique per key on encryption**; the counter specifies the **starting block** and is incremented per block by `Cipher`.
- `getNonce()` and the constructor protect the nonce with **defensive copies**, but **do not guarantee uniqueness**.
- Raw ChaCha20 **only encrypts**; wrong counter/nonce or modified ciphertext can yield corrupted plaintext without throwing an error.
- **`ChaCha20-Poly1305` uses `IvParameterSpec`**, with authentication tag/AAD; counters 0/1 are AEAD construction details not passed via `ChaCha20ParameterSpec`.
- **Choose AEAD for new apps**; never reuse `(key, nonce)`, never let the counter wrap, never log/store plaintext keys, manage key lifecycles, and test authentication failures.
- Verified examples use `javac --release 11`, covering encryption/decryption, defensive copies, wrong counter, tampering, and the RFC 8439 vector.

**Still-applicable official documentation:** [Oracle Java 11 — ChaCha20ParameterSpec](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/javax/crypto/spec/ChaCha20ParameterSpec.html); [Oracle Java 25 — ChaCha20ParameterSpec](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/crypto/spec/ChaCha20ParameterSpec.html); [Oracle Java 11 — Cipher](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/javax/crypto/Cipher.html); [Oracle Java 11 — IvParameterSpec](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/javax/crypto/spec/IvParameterSpec.html); [OpenJDK JEP 329 — ChaCha20 and Poly1305](https://openjdk.org/jeps/329); [RFC 8439 — ChaCha20 and Poly1305 for IETF Protocols](https://www.rfc-editor.org/rfc/rfc8439.html); [Oracle Java SE 11 — Standard Algorithm Names](https://docs.oracle.com/en/java/javase/11/docs/specs/security/standard-names.html).
