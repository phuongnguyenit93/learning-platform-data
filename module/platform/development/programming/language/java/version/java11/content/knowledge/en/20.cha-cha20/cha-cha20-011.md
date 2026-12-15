# Testing ChaCha20 Encryption–Decryption: Right Key, Wrong Key, Wrong Nonce (Java 11+)

## 1. Lesson Objectives

In **Java 11**, the Java Cryptography Architecture (JCA/JCE) provides `Cipher.getInstance("ChaCha20")` and `Cipher.getInstance("ChaCha20-Poly1305")`. The two algorithms are related yet differ sharply in **how they verify correctness and handle tampered data**:

- **Raw ChaCha20** is a *stream cipher*: it encrypts and decrypts using the same keystream generated from a **256-bit secret key**, **96-bit nonce**, and **32-bit initial block counter**. It protects confidentiality when used properly, but **carries no integrity authentication mechanism**. A wrong key, nonce, or counter usually outputs corrupted data while `Cipher.doFinal(...)` still succeeds.
- **ChaCha20-Poly1305** is *AEAD* (Authenticated Encryption with Associated Data): it encrypts data while producing a **16-byte authentication tag**, and can also authenticate **AAD**. When decrypting with a wrong key, wrong nonce, wrong AAD, or modified ciphertext/tag, the authenticator rejects the result—typically surfaced in the JDK as **`AEADBadTagException`**.

This lesson completely answers the following questions:

1. How do you build an **encrypt → decrypt → compare plaintext** test?
2. With raw ChaCha20, what actually happens when testing a **wrong key** and **wrong nonce**?
3. Why must negative tests never simply `assert` that decryption "throws no exception"?
4. Why does **AEAD** throw an authentication error on wrong key/nonce/AAD instead of returning garbage plaintext?
5. How do you design tests, choose inputs, manage keys/nonces, and interpret results so you **do not build unsafe cryptographic habits**?

`ChaCha20`, `ChaCha20-Poly1305`, `ChaCha20ParameterSpec`, and `IvParameterSpec` are all actively maintained APIs in modern JDKs. The material applies to **Java 11 and later**, avoiding RC4, legacy methods, or techniques that disable authentication.

## 2. Core Mechanics Needed to Understand Test Results

### 2.1. ChaCha20: Keystream and XOR

Raw ChaCha20 produces a key byte stream from:

```text
           key[32 bytes]  nonce[12 bytes]  counter[32 bits]
                 \              |               /
                  \             |              /
                   ChaCha20 block function
                            |
                   keystream, 64 bytes per block
                            |
        plaintext XOR keystream = ciphertext
        ciphertext XOR keystream = plaintext
```

With the same `key`, `nonce`, and `initialCounter`, both sides generate the exact same keystream. Decryption therefore restores the original plaintext. If **any of the three parameters differs**, the keystream no longer matches the ciphertext and decrypted bytes will be wrong.

This transformation operates on **bytes**, not Unicode characters: use `StandardCharsets.UTF_8` when converting Java text to `byte[]`. `String.length()` counts UTF-16 code units, not ciphertext byte count.

**Important limitation:** Raw ChaCha20 has no tag to verify output. An attacker flipping a ciphertext bit flips the corresponding plaintext bit without decryption reporting "tampered". Thus tests with wrong key/nonce typically verify **output differs from original plaintext**, rather than expecting `AEADBadTagException`.

### 2.2. ChaCha20-Poly1305: Authenticated Encryption

AEAD uses ChaCha20 to encrypt the payload and Poly1305 to compute an authentication tag. Conceptual diagram:

```text
      key + nonce[12] + plaintext + AAD
                       |
              ChaCha20-Poly1305
                       |
             ciphertext || tag[16]
                       |
   DECRYPT with matching key, nonce, AAD, and tag
                       |
            valid tag? ---- No ----> AEADBadTagException
                  |
                 Yes
                  |
           authenticated plaintext
```

**AAD** (*Additional Authenticated Data*) is data that is **authenticated but not encrypted**, such as version, message type, or key identifier. Both sides must supply the **exact same AAD byte sequence** before calling `doFinal(...)`.

With ChaCha20-Poly1305, if the key/nonce differs or any bit of ciphertext/tag/AAD is altered, the recomputed tag almost certainly mismatches. The API surfaces authentication failure via `AEADBadTagException`; reject the data rather than trying to "read the remaining plaintext".

**Distinguish expectations:** raw ChaCha20 wrong-key/wrong-nonce tests **do not expect an exception**, whereas ChaCha20-Poly1305 wrong-key/wrong-nonce tests **must reject authentication**. Never conflate the two modes when writing assertions.

## 3. Relevant Java 11 APIs

| Component | Usage | Meaning when testing |
| --- | --- | --- |
| `Cipher.getInstance("ChaCha20")` | Create stream cipher | No authentication tag |
| `ChaCha20ParameterSpec(nonce, counter)` | **12-byte** nonce and **`int`** block counter | Must match when decrypting raw ciphertext |
| `Cipher.getInstance("ChaCha20-Poly1305")` | Create AEAD cipher | Provides data authentication and Poly1305 tag |
| `IvParameterSpec(nonce)` | Pass 12-byte nonce for ChaCha20-Poly1305 | **Never** use `ChaCha20ParameterSpec` for AEAD |
| `SecretKeySpec(keyBytes, "ChaCha20")` | Wrap 32-byte secret key | Tests can create keys via `SecureRandom` |
| `Cipher.init(ENCRYPT_MODE, key, params)` | Prepare encryption | Each new encryption requires a per-key unique nonce |
| `Cipher.init(DECRYPT_MODE, key, params)` | Prepare decryption | Use **the exact encryption nonce**, never generate a fresh one |
| `Cipher.doFinal(byte[])` | Complete encryption/decryption | Returns `byte[]` or throws per algorithm |
| `Cipher.updateAAD(aad)` | Attach authenticated metadata | AAD must match before processing body |
| `AEADBadTagException` | Authentication tag error | Negative AEAD tests must catch this error; never accept plaintext |

**JDK/Provider note:** `Cipher.getInstance(...)` selects an appropriate provider. Examples in this lesson were verified on Java using `javac --release 11`. Random ciphertexts must not be printed; provider exception messages should not be used as the sole assertion criterion since they can vary across JDKs/providers.

### 3.1. Key and Nonce Lengths

Per IETF ChaCha20 (RFC 8439):

- **Key:** 32 bytes = 256 bits.
- **Nonce:** 12 bytes = 96 bits.
- **Block counter:** 32-bit word; each ChaCha20 block produces 64 bytes of keystream.
- **AEAD tag:** 16 bytes = 128 bits.

**Nonces need not be secret, but must never collide under the same key when encrypting a new message.** `SecureRandom` generates unpredictable nonces; however, **randomness does not mathematically guarantee zero collisions** over huge message volumes or across multiple instances. Production must enforce uniqueness using properly allocated sequences/counters or a strategy evaluated against traffic and key lifetime.

**Wrong key** and **wrong nonce** are two independent tests: when testing wrong key, **keep the nonce right**; when testing wrong nonce, **keep the key right**. Changing both fails to isolate the cause.

## 4. Recommended Test Matrix

| Scenario | Raw ChaCha20 | ChaCha20-Poly1305 |
| --- | --- | --- |
| Right key + nonce | Plaintext fully restored | Plaintext restored, tag valid |
| **Wrong key** with right nonce | Decrypts to wrong bytes, usually **throws nothing** | **`AEADBadTagException`** |
| **Wrong nonce** with right key | Decrypts to wrong bytes, usually **throws nothing** | **`AEADBadTagException`** |
| **Wrong block counter** | Different keystream, decrypts to wrong bytes | **Not set by app**; AEAD manages internally |
| **Modified ciphertext** | Can decrypt to modified plaintext, **undetected** | **`AEADBadTagException`** |
| **Modified tag** | No tag | **`AEADBadTagException`** |
| **Modified AAD** | No authenticated AAD | **`AEADBadTagException`** |
| Wrong nonce size | `ChaCha20ParameterSpec` rejects non-12-byte nonces | `IvParameterSpec` does not check per-algorithm itself; `Cipher.init` validates per provider |
| Ciphertext length equals plaintext? | **Yes**, unpadded stream cipher | Typically ciphertext plus **16-byte tag** (16 bytes longer) |

In **wrong key/nonce** tests, do not assume every provider throws the exact same exception for raw ChaCha20. The security issue here is **lack of authentication**, not a mandatory API exception.

**Sensible test order:** establish the baseline round-trip first, then vary **only one parameter** per negative case. If the baseline fails, do not interpret negative cases as proof the mechanism works.

## 5. Designing Reliable and Safe Test Fixtures

### 5.1. Every Test Starts from One Valid Ciphertext

Test flow:

```text
Generate 256-bit key + 96-bit nonce + plaintext
                   |
                   v
      Cipher ENCRYPT_MODE -> ciphertext
                   |
          +--------+-----------------------+
          |                                |
          v                                v
     Positive path                 Negative paths
  correct key, nonce             wrong key / wrong nonce
          |                         / wrong AAD / tamper
          v                                |
    Decrypt + compare              Decrypt + check expected
          |                         failure/changed output
          v                                |
         PASS                             PASS
```

Use **one valid ciphertext generated once**, then vary the **decryption parameters** in negative cases. This avoids accidentally performing multiple **encryptions** with the same `(key, nonce)` pair. Decrypting an old ciphertext again with different parameters is purely a test check—it **creates no new ciphertext** and is not encryption nonce reuse.

### 5.2. Testing Wrong Key

From `key.getEncoded()`, copy into a new array and flip one bit:

```java
byte[] changed = key.getEncoded();
changed[0] ^= 1;
SecretKeySpec incorrectKey = new SecretKeySpec(changed, "ChaCha20");
```

The wrong key is **still 32 bytes long** and accepted by the provider. The test targets **wrong key contents**, not malformed key format. Using a 16-byte key to test "wrong key" would throw `InvalidKeyException` **before decryption**, failing to test ciphertext decryption behavior.

### 5.3. Testing Wrong Nonce

Create a **copy of the right nonce** and flip one bit:

```java
byte[] changed = nonce.clone();
changed[0] ^= 1;
```

The wrong nonce **still has the right 12-byte length** so the provider accepts the parameter. Consequently, the negative test actually examines the effect of a **mismatched nonce value**, rather than being masked by `IllegalArgumentException` from wrong length.

**Do not replace the nonce with another random value hoping it won't collide by chance**: flipping one bit guarantees the byte array differs from the source in the test.

### 5.4. Never Print Real Keys, Nonces, or Ciphertexts

With random keys/nonces, printing hex to the console merely puts unnecessary sensitive material into test logs. Print only assertions: round-trip true/false, ciphertext length, exception type, and integrity indicators.

Never put production keys into test source or config. Use fresh keys from `SecureRandom` in test programs; never save or commit keys, nonces, or ciphertexts of user data.

## 6. Complete Java 11 Program

This example **requires no Internet, database, JSON library, or JUnit**. It demonstrates both raw ChaCha20 and ChaCha20-Poly1305 so you can see how negative tests differ.

**Create `ChaCha20RoundTripNegativeDemo.java`:**

```java
import java.nio.charset.StandardCharsets;
import java.security.SecureRandom;
import java.util.Arrays;
import javax.crypto.AEADBadTagException;
import javax.crypto.Cipher;
import javax.crypto.spec.ChaCha20ParameterSpec;
import javax.crypto.spec.IvParameterSpec;
import javax.crypto.spec.SecretKeySpec;

public class ChaCha20RoundTripNegativeDemo {
    private static final SecureRandom RNG = new SecureRandom();

    static SecretKeySpec newKey() {
        byte[] k = new byte[32];
        RNG.nextBytes(k);
        return new SecretKeySpec(k, "ChaCha20");
    }

    static byte[] newNonce() {
        byte[] n = new byte[12];
        RNG.nextBytes(n);
        return n;
    }

    static SecretKeySpec wrongKey(SecretKeySpec key) {
        byte[] modified = key.getEncoded();
        modified[0] ^= 1;
        return new SecretKeySpec(modified, "ChaCha20");
    }

    static byte[] wrongNonce(byte[] nonce) {
        byte[] modified = nonce.clone();
        modified[0] ^= 1;
        return modified;
    }

    static byte[] raw(int mode, SecretKeySpec key, byte[] nonce,
                      int counter, byte[] input) throws Exception {
        Cipher cipher = Cipher.getInstance("ChaCha20");
        cipher.init(mode, key, new ChaCha20ParameterSpec(nonce, counter));
        return cipher.doFinal(input);
    }

    static byte[] aead(int mode, SecretKeySpec key, byte[] nonce,
                       byte[] aad, byte[] input) throws Exception {
        Cipher cipher = Cipher.getInstance("ChaCha20-Poly1305");
        cipher.init(mode, key, new IvParameterSpec(nonce));
        cipher.updateAAD(aad);
        return cipher.doFinal(input);
    }

    static void expectBadTag(String label, SecretKeySpec key,
                             byte[] nonce, byte[] aad, byte[] input)
            throws Exception {
        try {
            aead(Cipher.DECRYPT_MODE, key, nonce, aad, input);
            throw new AssertionError(label + " unexpectedly authenticated");
        } catch (AEADBadTagException expected) {
            System.out.println(label + ": AEADBadTagException");
        }
    }

    public static void main(String[] args) throws Exception {
        byte[] message = "Java 11 - kiểm thử ChaCha20!"
                .getBytes(StandardCharsets.UTF_8);
        SecretKeySpec rawKey = newKey();
        byte[] rawNonce = newNonce();
        int counter = 1;
        byte[] rawEncrypted = raw(Cipher.ENCRYPT_MODE, rawKey,
                rawNonce, counter, message);
        byte[] rawDecrypted = raw(Cipher.DECRYPT_MODE, rawKey,
                rawNonce, counter, rawEncrypted);

        System.out.println("raw round-trip: " +
                Arrays.equals(message, rawDecrypted));
        System.out.println("raw ciphertext same length: " +
                (rawEncrypted.length == message.length));
        System.out.println("raw wrong key restores plaintext: " +
                Arrays.equals(message, raw(Cipher.DECRYPT_MODE, wrongKey(rawKey),
                        rawNonce, counter, rawEncrypted)));
        System.out.println("raw wrong nonce restores plaintext: " +
                Arrays.equals(message, raw(Cipher.DECRYPT_MODE, rawKey,
                        wrongNonce(rawNonce), counter, rawEncrypted)));
        System.out.println("raw wrong counter restores plaintext: " +
                Arrays.equals(message, raw(Cipher.DECRYPT_MODE, rawKey,
                        rawNonce, counter + 1, rawEncrypted)));

        byte[] rawTampered = rawEncrypted.clone();
        rawTampered[0] ^= 1;
        byte[] rawTamperedPlain = raw(Cipher.DECRYPT_MODE,
                rawKey, rawNonce, counter, rawTampered);
        System.out.println("raw tamper decrypts without tag: " +
                (rawTamperedPlain.length == message.length));
        System.out.println("raw tamper changes plaintext: " +
                !Arrays.equals(message, rawTamperedPlain));

        SecretKeySpec aeadKey = newKey();
        byte[] aeadNonce = newNonce();
        byte[] aad = "version=1".getBytes(StandardCharsets.UTF_8);
        byte[] sealed = aead(Cipher.ENCRYPT_MODE,
                aeadKey, aeadNonce, aad, message);
        byte[] opened = aead(Cipher.DECRYPT_MODE,
                aeadKey, aeadNonce, aad, sealed);
        System.out.println("AEAD round-trip: " +
                Arrays.equals(message, opened));
        System.out.println("AEAD ciphertext adds 16-byte tag: " +
                (sealed.length == message.length + 16));

        expectBadTag("AEAD wrong key", wrongKey(aeadKey), aeadNonce,
                aad, sealed);
        expectBadTag("AEAD wrong nonce", aeadKey, wrongNonce(aeadNonce),
                aad, sealed);
        expectBadTag("AEAD wrong AAD", aeadKey, aeadNonce,
                "version=2".getBytes(StandardCharsets.UTF_8), sealed);

        byte[] tampered = sealed.clone();
        tampered[0] ^= 1;
        expectBadTag("AEAD ciphertext modified", aeadKey, aeadNonce,
                aad, tampered);

        byte[] tagModified = sealed.clone();
        tagModified[tagModified.length - 1] ^= 1;
        expectBadTag("AEAD tag modified", aeadKey, aeadNonce,
                aad, tagModified);

        try {
            new ChaCha20ParameterSpec(new byte[11], 1);
            throw new AssertionError("short nonce accepted");
        } catch (IllegalArgumentException expected) {
            System.out.println("raw invalid nonce: IllegalArgumentException");
        }
    }
}
```

**Run with JDK 11 or later:**

```bash
javac --release 11 -encoding UTF-8 ChaCha20RoundTripNegativeDemo.java
java ChaCha20RoundTripNegativeDemo
```

`--release 11` ensures the source compiles strictly using Java 11 language features and APIs. If running directly on JDK 11, you can also run `javac -encoding UTF-8 ...`. Filename must match the public class.

**Exact tested output:**

```text
raw round-trip: true
raw ciphertext same length: true
raw wrong key restores plaintext: false
raw wrong nonce restores plaintext: false
raw wrong counter restores plaintext: false
raw tamper decrypts without tag: true
raw tamper changes plaintext: true
AEAD round-trip: true
AEAD ciphertext adds 16-byte tag: true
AEAD wrong key: AEADBadTagException
AEAD wrong nonce: AEADBadTagException
AEAD wrong AAD: AEADBadTagException
AEAD ciphertext modified: AEADBadTagException
AEAD tag modified: AEADBadTagException
raw invalid nonce: IllegalArgumentException
```

The tested program succeeds with **15 output lines**. Because keys and nonces are randomly generated, actual ciphertexts vary across runs; these printed lines are designed to verify **algorithmic properties** without exposing cryptographic material.

**Note on deterministic tests:** two distinct keys or two distinct nonces produce different keystreams with overwhelming probability; comparing with `Arrays.equals(...)` in a random-input test verifies practical behavior rather than serving as an absolute mathematical proof against collisions. A rigorous cryptographic test suite should also include **Known Answer Tests (KAT)** using standard RFC vectors to verify byte-for-byte interoperability.

## 7. Analyzing Each Output Group of the Program

### 7.1. Baseline Round-Trip

```text
raw round-trip: true
raw ciphertext same length: true
AEAD round-trip: true
AEAD ciphertext adds 16-byte tag: true
```

- Raw ChaCha20 encrypt/decrypt uses the **same key, nonce, and counter=1**. Output restores the exact original plaintext.
- The ChaCha20 stream cipher adds no padding: ciphertext byte count equals plaintext byte count.
- AEAD uses the **same key, nonce, and AAD** on both ends; decryption verifies the tag and returns the right plaintext.
- ChaCha20-Poly1305 per RFC 8439 has a **16-byte** authentication tag, so `doFinal(...)` output in the SunJCE example is 16 bytes longer than plaintext.

Never conclude "encryption is secure" solely from `round-trip: true`. Two improper encryptions reusing a nonce can still both decrypt successfully; a round-trip test only proves both ends **agree on parameters**.

### 7.2. Wrong Key When Decrypting Raw ChaCha20

```text
raw wrong key restores plaintext: false
```

The test modifies only **256-bit key content**: `wrongKey(rawKey)` flips one bit in a copy of `key.getEncoded()`, keeping nonce and counter intact. Because the new cipher still receives a valid-length key, `Cipher.init` succeeds and `doFinal` returns a `byte[]`.

`false` indicates the decrypted `byte[]` **does not match the plaintext**. There is no `AEADBadTagException`, because raw ChaCha20 **has no tag** to detect a wrong key.

**Common mistake:** calling `assertThrows(InvalidKeyException.class, ...)` for a 32-byte key with wrong contents. `InvalidKeyException` is typically for **structurally/length-invalid** keys, not a "wrong password detector" for a stream cipher.

### 7.3. Wrong Nonce When Decrypting Raw ChaCha20

```text
raw wrong nonce restores plaintext: false
```

`wrongNonce(rawNonce)` clones the 12-byte array and flips one bit. Key and counter remain intact. Because the nonce still has valid length, `ChaCha20ParameterSpec` accepts it; `Cipher` generates a different keystream. Decryption yields a `byte[]` not matching plaintext.

**Distinguish two test types:**

- **12-byte nonce with wrong value:** valid parameters, plaintext usually garbage, **no integrity failure signal** in raw ChaCha20.
- **Wrong-length nonce, e.g., 11 bytes:** `ChaCha20ParameterSpec` constructor throws **`IllegalArgumentException`**. That is **input validation**, not proof of tamper detection.

Never mark a wrong-nonce test as PASS merely because any exception was thrown: know whether the test targets **wrong nonce value** or **invalid nonce structure**.

### 7.4. Wrong Counter

```text
raw wrong counter restores plaintext: false
```

ChaCha20 generates keystream by **block counter**. `counter=1` and `counter=2` begin at different blocks. Decrypting ciphertext from counter=1 with counter=2 misaligns the keystream.

Counter tracks **64-byte blocks**, not bytes, characters, or `update` calls. Never reinitialize `Cipher` with the same key/nonce/counter across multiple chunks of one message: you will restart the keystream from the beginning.

**Limit:** the 32-bit counter can exhaust its block space; never let it wrap to previously used values under the same key/nonce. Bound message sizes, manage per-record nonces, and rekey per policy.

### 7.5. Modified Raw ChaCha20 Ciphertext

```text
raw tamper decrypts without tag: true
raw tamper changes plaintext: true
```

The test copies ciphertext and flips one bit at the start. Raw ChaCha20 decryption still succeeds, returning a `byte[]` of the exact **length**, yet corrupted bytes. The label "without tag" **does not mean the ciphertext is valid**; it highlights that raw ChaCha20 lacks a tag to authenticate it.

This is why **raw ChaCha20 should not be used as a complete data-protection solution in new applications**. Without an independently designed, proper MAC/authenticator, choose AEAD.

### 7.6. Wrong Key or Nonce with ChaCha20-Poly1305

```text
AEAD wrong key: AEADBadTagException
AEAD wrong nonce: AEADBadTagException
```

Unlike raw ChaCha20, AEAD decryption binds the tag to **key + nonce + AAD + ciphertext**. With the wrong key or nonce, tag verification fails and `Cipher.doFinal` throws `AEADBadTagException` per tested JCE behavior.

**Never return plaintext when the tag is invalid.** If the application processes decrypted bytes via streaming or buffering, never consume unauthenticated bytes from `Cipher.update(...)` before `doFinal(...)` verifies the tag. The illustration in this lesson uses `doFinal(byte[])` directly and reads plaintext only after the call succeeds.

### 7.7. Wrong AAD or Modified Ciphertext/Tag

```text
AEAD wrong AAD: AEADBadTagException
AEAD ciphertext modified: AEADBadTagException
AEAD tag modified: AEADBadTagException
```

- **Wrong AAD:** key/nonce/ciphertext match, yet `"version=1"` on encryption became `"version=2"` on decryption. Even though AAD is unencrypted, it **is authenticated**, so the tag fails.
- **Ciphertext modified:** flipping one bit in ciphertext while keeping the old tag invalidates the tag.
- **Tag modified:** modifying only the final tag byte causes decryption to be rejected as well.

**Do not inspect exception message text** to classify "wrong key", "wrong nonce", or "tampered ciphertext": the same `AEADBadTagException` occurs for all of them. Log error categories safely using internal telemetry/metadata, and avoid leaking specific root causes to untrusted senders.

## 8. Good Pass/Fail Tests vs. Flawed Pass/Fail Tests

### 8.1. Negative AEAD Tests Must Fail If Decryption Succeeds

Helper in the program:

```java
static void expectBadTag(String label, SecretKeySpec key,
                         byte[] nonce, byte[] aad, byte[] input)
        throws Exception {
    try {
        aead(Cipher.DECRYPT_MODE, key, nonce, aad, input);
        throw new AssertionError(label + " unexpectedly authenticated");
    } catch (AEADBadTagException expected) {
        System.out.println(label + ": AEADBadTagException");
    }
}
```

Good properties:

1. Catches specifically `AEADBadTagException`.
2. If decryption **unexpectedly succeeds**, throws `AssertionError` so the test fails.
3. If **another exception** occurs (e.g., wrong parameter type or provider failure), lets it propagate rather than **equating it with a tag failure**.
4. Never prints plaintext, keys, nonces, or authentication tags to logs.

**Anti-pattern:**

```java
// WRONG: catching any Exception and declaring the negative test PASSED.
// try {
//     decryptWithWrongNonce(...);
//     System.out.println("PASS");
// } catch (Exception ignored) {
//     System.out.println("PASS");
// }
```

That approach reports PASS even on `NullPointerException`, `NoSuchAlgorithmException`, provider misconfiguration, or untested failures. Every negative case must specify its **expected outcome**.

### 8.2. With Raw ChaCha20, You Cannot Assert an Authentication Error

```java
byte[] wrong = raw(Cipher.DECRYPT_MODE,
        wrongKey, nonce, counter, ciphertext);

if (Arrays.equals(plaintext, wrong)) {
    throw new AssertionError("Wrong key unexpectedly restored plaintext");
}
```

This test checks an **expected property** of a mismatched keystream against encrypted data. Even so, it is only a test check: not returning original plaintext **is not cryptographic authentication**. Applications needing "valid or rejected" semantics must use an authenticated mechanism like ChaCha20-Poly1305.

### 8.3. Avoid Overstating Conclusions from a Single Run

The following claims are **invalid**:

- "Raw ChaCha20 knows when the key is wrong." **False:** there is no tag.
- "If no exception was thrown, the ciphertext was valid." **False:** output may be completely corrupted.
- "`AEADBadTagException` definitely means the user entered the wrong password." **False:** key, nonce, AAD, tag, or ciphertext could differ.
- "A passing round-trip proves nonces never collided." **False:** uniqueness is a property of the nonce allocator, not proven by a single encrypt/decrypt.
- "Reusing the same nonce on decryption is a security bug." **False:** decryption needs the ciphertext's exact nonce. What is forbidden is reusing a nonce across **two different encryption operations** under the same key.

## 9. Difference Between Reusing a Nonce for Decryption vs. Encryption

This is an especially easy point to mix up in tests.

### 9.1. Decrypting an Old Ciphertext Requires the Matching Nonce

```text
ENCRYPT:
  key=K, nonce=N, counter=1, plaintext=P
  -> ciphertext=C

DECRYPT same ciphertext:
  key=K, nonce=N, counter=1, ciphertext=C
  -> P
```

Reusing `N` during **DECRYPT** is right; it is a mandatory parameter to reverse that specific encryption.

### 9.2. Encrypting Another New Message Must Use a Different Nonce

```text
ENCRYPT message A:
  key=K, nonce=N1, plaintext=P1 -> C1

ENCRYPT message B (same key):
  key=K, nonce=N2, plaintext=P2 -> C2
  requires N2 != N1
```

Reusing `N1` under the same key causes ChaCha20 to regenerate the keystream, exposing `C1 XOR C2 = P1 XOR P2` wherever counter ranges overlap. With ChaCha20-Poly1305, repeating a nonce also severely damages **integrity/authentication**.

**Do not substitute a different counter for a different nonce** without a formally proven keystream-partitioning design: long messages can consume overlapping block counters. New applications should use a **unique nonce per encryption under a key**, and let AEAD manage the counter internally.

### 9.3. Random Nonces and Collision Limits

In the demo, `SecureRandom` generates a 12-byte nonce for **a single message**, making it appropriate for showing a round-trip. For multi-message systems:

- Guarantee **unique per key** via a verifiable mechanism, such as durable sequence numbers, node/sender partitioning, or atomic allocation when sharing keys.
- When using 96-bit random nonces, weigh the **birthday bound** and encryption count per key. Unpredictable randomness **does not equal** absolute uniqueness.
- Never reset nonce counters to 0 after a crash/restart while **keeping the old key**.
- For **retries**, explicitly define when replaying the exact original ciphertext/tag is allowed vs. when re-encryption with a fresh nonce is required.
- Establish **rekey** policies, message quotas, key-storage management, and replay protection where required by the protocol.
- Never log keys, hardcode passwords as keys, or use naive time-based nonces without collision protection.

## 10. What Makes a Good Cryptographic Test Suite?

### 10.1. Three Recommended Test Layers

| Layer | Contents | Purpose |
| --- | --- | --- |
| **Positive round-trip** | Encrypt then decrypt with matching parameters; compare `byte[]` | Verify encryption and decryption match each other |
| **Negative / tamper tests** | Wrong key/nonce/counter, wrong AAD, modified ciphertext/tag, invalid parameter lengths | Verify rejection or altered output per algorithm semantics |
| **Known Answer Test (KAT)** | Use **fixed public key/nonce/plaintext from RFC 8439**; compare ciphertext bytes to standard vector | Catch implementation or byte-packing bugs that round-trips alone miss |

**Why are KATs valuable?** If both encrypt and decrypt use the same implementation **sharing the same bug** in byte ordering or input encoding, a round-trip can still PASS. An independent standard vector catches that bug. KATs must use **public test vectors**, never using those fixed keys/nonces to protect real data.

### 10.2. Testing Multiple Data Lengths

Beyond the short message in the demo, test:

- **0 bytes**: empty payload. Raw ChaCha20 outputs empty ciphertext; AEAD still produces an authentication tag when encrypting an empty message.
- **1 byte**: never assume 64-byte block padding is needed.
- **63, 64, 65 bytes**: crossing the first ChaCha20 block boundary.
- **127, 128, 129 bytes**: crossing the second block boundary.
- **UTF-8 Unicode text** and **binary `byte[]`**: compare input/output **bytes**, not just printed `String` values.
- **Long messages up to application limits**: verify streaming, memory limits, and absence of counter overflow. Never generate unbounded gigantic messages.

**Idea for an extra loop test** (an illustrative snippet that does not run standalone):

```java
for (int size : new int[] {0, 1, 63, 64, 65, 127, 128, 129}) {
    byte[] plaintext = new byte[size];
    new SecureRandom().nextBytes(plaintext);

    // Allocate fresh key/nonce for this specific ENCRYPT.
    byte[] ciphertext = encryptWithFreshKeyAndNonce(plaintext);
    byte[] recovered = decryptUsingSavedParameters(ciphertext);
    if (!Arrays.equals(plaintext, recovered)) {
        throw new AssertionError("Mismatch at size=" + size);
    }
}
```

This is **Java pseudocode calling undefined helpers**: you must build real helpers returning key ID/nonce/ciphertext for your test fixture rather than pasting directly into the demo class expecting it to compile. The full example in Section 6 uses no placeholder helpers.

### 10.3. Property Tests Do Not Replace Protocol Security Tests

Looping over thousands of messages with random nonces/keys can uncover data-handling bugs, but **does not prove** your security architecture prevents nonce reuse across nodes, protects keys, blocks replays, or handles invalid tags properly. Those properties need **dedicated tests for the key/nonce allocator, state persistence, serialization, and application boundaries**.

Tests should include:

- A solid **positive baseline**.
- Negative cases **changing one variable at a time**.
- Assertions on exact **error types** or exact **data differences**.
- Test fixtures generated in isolation.
- **No secret logging** and **no swallowed exceptions**.
- Never treating a single random round-trip as proof of full security.

## 11. Choosing the Right Checks in Real Code

### 11.1. Comparing Plaintext in Unit Tests

In tests, compare two byte arrays directly:

```java
if (!Arrays.equals(expectedPlaintext, actualPlaintext)) {
    throw new AssertionError("round-trip failed");
}
```

`Arrays.equals` is standard for **checking data outputs in tests**, not a constant-time comparison helper for secrets. In production code, avoid timing side channels when comparing secrets/MACs manually, and **never roll manual MAC verification** when an AEAD provider already handles it properly.

### 11.2. Treating `AEADBadTagException` as an Authentication Failure

In Java JCE, `AEADBadTagException` is a subclass of `BadPaddingException` indicating **authentication tag mismatch**. On failure:

1. **Never use plaintext** or stream output emitted earlier until authentication succeeds.
2. Never blindly try multiple keys if the system holds several keys; select keys strictly by validated metadata/rotation policy.
3. Never return "partial" plaintext to salvage data.
4. Never let detailed provider error messages leak unnecessary internal details.
5. Log authentication failures safely and apply rate-limiting/abuse controls on untrusted inputs.

**AEAD exceptions do not prevent replays.** Valid ciphertext/tag pairs can be replayed; anti-replay requires placing sequence numbers/timestamps inside AAD or authenticated payloads and tracking processed state.

### 11.3. Do Not Use `CipherInputStream` to Mask Authentication Failures

When designing an authenticated decryption path, ensure tag-verification exceptions **propagate and are handled**, and the app **only consumes verified data**. Avoid I/O wrappers that suppress `AEADBadTagException` or expose unauthenticated bytes. In tests, calling `Cipher.doFinal(byte[])` makes success vs. authentication failure clearly observable.

### 11.4. Never Share One `Cipher` Across Threads

`Cipher` holds internal state (nonce, counter, buffers, encrypt/decrypt mode) and must not be assumed thread-safe. In the demo, every `raw(...)` or `aead(...)` call creates a **new `Cipher`**, keeping cases independent and preventing state bleed across tests. After a `doFinal` error, create a fresh instance for the next case instead of reusing an object in an uncertain state.

## 12. Common Mistakes When Testing ChaCha20

| Symptom / Misconception | Cause | How to handle |
| --- | --- | --- |
| Raw ChaCha20 wrong-key test **throws nothing** | Stream cipher has no authentication tag | Assert `byte[]` differs; use AEAD if authentication is needed |
| Raw ChaCha20 wrong-nonce test **throws nothing** | Wrong nonce produces wrong keystream yet parameters are valid | Compare plaintext; do not expect `AEADBadTagException` |
| Using a 16-byte key for negative wrong-key test | Provider may reject key at `init` | Use a **valid 32-byte key** with one bit flipped |
| Using an 11-byte nonce for wrong-nonce test | Constructor rejects format before decryption | Use a 12-byte nonce with different content; keep validation tests separate |
| Decryption counter differs from encryption | Keystream starts at a different block | Persist/read exact raw ciphertext counter |
| Reusing key/nonce across 2 encryptions | Reuses keystream, weakening confidentiality/integrity | Every new encryption needs a unique nonce per key |
| Using `ChaCha20ParameterSpec` for ChaCha20-Poly1305 | AEAD manages counter internally | Use `IvParameterSpec` with 12-byte nonce |
| Using `GCMParameterSpec` for ChaCha20-Poly1305 | GCM is a different AEAD algorithm | Never mix parameters across algorithms |
| Forgetting `updateAAD` on decryption | Tag mismatches if encryption used AAD | Pass identical AAD bytes before data |
| Tampered AEAD ciphertext/tag still passes test | Test catches overly broad exception or ignores result | Assert `AEADBadTagException`; fail if decryption succeeds |
| `AEADBadTagException` when key/nonce both match | AAD, ciphertext, tag, or framing may differ | Check metadata, key ID, nonce, tag, and serialization byte-by-byte |
| Printing ciphertext and asserting against fixed string across runs | Random key/nonce changes ciphertext | Assert round-trip or use fixed RFC KAT |
| Using `String.length()` for ciphertext byte length | UTF-16 code units differ from UTF-8 bytes | Use `getBytes(UTF_8).length` |
| Catching broad `Exception` to PASS negative test | Masks config/provider errors | Assert the exact expected exception |
| Changing multiple variables in one negative case | Obscures actual cause | Change only key, or nonce, or AAD/tag |
| Reusing `Cipher` across threads/cases | `Cipher` is mutable and stateful | Use a fresh instance per case |
| Treating a valid tag as replay defense | AEAD authenticates content, not history | Build replay window/sequence and state persistence |
| Copying snippets with placeholder helpers and reporting compile errors | Confusing illustrative snippets with complete programs | Use the full runnable class in Section 6; placeholder helpers only outline structure |

## 13. Best Practices in CI/CD and Production

**For CI:**

- Run `javac --release 11` to verify Java 11 compatibility (when using a JDK new enough to support the flag).
- Run tests on all JDKs/providers actually supported by the system, as implementations and policies can differ.
- Verify the **15 output lines**, especially the 5 AEAD cases expecting `AEADBadTagException`; convert to proper test-framework assertions instead of text matching if integrating into a suite.
- Add standard RFC 8439 KATs to verify output bytes independently of self-decryption.
- Add tests at 64-byte block boundaries, empty bodies, and Unicode text.
- Never put production secrets or customer data into fixtures.
- Never use internal JDK flags to bypass authentication errors or reuse nonces.

**For production:**

- **Prefer ChaCha20-Poly1305 or an approved AEAD** when confidentiality + integrity are required. Use raw ChaCha20 only when an existing protocol supplies a sound independent authenticator.
- Manage 256-bit keys with a KeyStore/KMS or proper key management infrastructure; never use raw passwords/usernames as keys.
- Every encryption under the same key must have a **unique nonce**, even across restarts, failovers, and multiple nodes.
- Validate and standardize formats: `version`, `keyId`, 12-byte nonce, ciphertext, tag, AAD.
- Decryption **reads the stored nonce from the message** rather than generating a new one.
- Use plaintext **only after `doFinal` verifies the tag successfully**.
- Never place tags/MACs outside proper protocols or bolt on CRCs/unkeyed hashes as authentication.
- Bound message size, records per key, malformed data, and retries.
- Separate HTTP/TLS transport security from message-level encryption; secure HTTPS does not replace authenticating ciphertexts stored at rest if the app needs storage protection.
- Keep logging minimal, never exposing keys, plaintext, tokens, or internal error internals.
- Conduct negative tests and security reviews covering wrong keys, nonces, AAD, ciphertext, tags, replays, and rotation.

## 14. Self-Check Exercises

**Question 1.** In raw ChaCha20, decryption uses a different 32-byte key than encryption, with matching nonce and counter. Must it throw an exception?  
**Answer:** No. The key is format-valid, so the cipher generates a different keystream and usually returns wrong plaintext; there is no tag to authenticate.

**Question 2.** What if the nonce is wrong yet still 12 bytes long?  
**Answer:** Raw ChaCha20 usually decrypts to wrong `byte[]`; ChaCha20-Poly1305 rejects on tag mismatch, typically throwing `AEADBadTagException`.

**Question 3.** An 11-byte nonce causes `ChaCha20ParameterSpec` constructor to throw what?  
**Answer:** `IllegalArgumentException`. This is input validation, not a test of detecting a wrong-value yet format-valid nonce.

**Question 4.** Why must a negative AEAD test fail if decryption throws no error?  
**Answer:** The goal is proving invalid data is rejected. If decrypting with a wrong key/nonce returns plaintext cleanly, the test must flag that risk.

**Question 5.** Do you use the matching nonce when decrypting a previously encrypted ciphertext?  
**Answer:** Yes, you must use the exact corresponding nonce, key, and AAD. The rule against nonce reuse applies **across distinct encryptions** under the same key.

**Question 6.** Why is round-trip testing with the same implementation insufficient?  
**Answer:** If encryption and decryption share the same logic bug, round-trip still passes. Use public RFC 8439 Known Answer Test vectors to verify output bytes independently.

**Question 7.** AEAD metadata `"version=1"` was used as AAD on encryption, while `"version=2"` is used on decryption. Result?  
**Answer:** Authentication tag mismatch, throwing `AEADBadTagException` in JCE.

**Question 8.** One bit of the 16-byte tag was flipped; should you strip the tag and read the ciphertext?  
**Answer:** No. Reject the message and never use unauthenticated plaintext.

**Question 9.** Why shouldn't full keys/nonces/ciphertexts be logged in tests?  
**Answer:** To avoid leaking security material and sensitive data; tests only need to log assertion results, not secrets.

**Question 10.** Valid AEAD ciphertext with a valid tag is replayed verbatim. Does AEAD automatically reject it?  
**Answer:** There is no built-in replay defense. Sequence/nonce tracking and state are needed at the protocol layer.

## 15. Summary and Official Documentation

- **Baseline test:** encrypt then decrypt with the same `key`, `nonce`, `counter` (ChaCha20) or `key`, `nonce`, `AAD` (ChaCha20-Poly1305), then compare **`byte[]`**.
- **Raw ChaCha20 wrong key/nonce/counter:** usually yields bad plaintext with no authentication exception. This is an **inherent property of an unauthenticated stream cipher**.
- **ChaCha20-Poly1305 wrong key/nonce/AAD or modified ciphertext/tag:** `Cipher.doFinal` rejects on authentication failure, typically **`AEADBadTagException`**.
- **Each negative test changes only one variable** and asserts the exact algorithmic outcome; never catch broad `Exception` to pass.
- **Distinguish reusing a nonce to decrypt the right ciphertext from reusing a nonce across two encryptions:** only the latter violates uniqueness.
- **Never skip integrity:** for new applications, prefer AEAD and protect keys, nonces, AAD, tags, framing, and replay defense as needed.
- The Java 11 example compiles and runs all **15 lines** completely offline.

**Still-applicable official documentation:** [Oracle Java 11 — Cipher](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/javax/crypto/Cipher.html); [Oracle Java 11 — ChaCha20ParameterSpec](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/javax/crypto/spec/ChaCha20ParameterSpec.html); [Oracle Java 11 — IvParameterSpec](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/javax/crypto/spec/IvParameterSpec.html); [Oracle Java 25 — Cipher](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/crypto/Cipher.html); [OpenJDK JEP 329 — ChaCha20 and Poly1305](https://openjdk.org/jeps/329); [RFC 8439 — ChaCha20 and Poly1305 for IETF Protocols](https://www.rfc-editor.org/rfc/rfc8439.html).
