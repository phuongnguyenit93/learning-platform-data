# Java 11 — `AEADBadTagException` and Tampered Data Errors

**Topic:** Java 11 → ChaCha20. This lesson explains `javax.crypto.AEADBadTagException` during decryption with `ChaCha20-Poly1305`: why authentication tags can mismatch, how to distinguish tampered data from wrong key/nonce/AAD, and how to **reject unauthenticated data**. It uses only current knowledge and APIs available in JDK 11, never falling back to legacy ciphers lacking integrity checks.

**Goal:** Understand AEAD structure, use `Cipher.getInstance("ChaCha20-Poly1305")`, `IvParameterSpec`, and `updateAAD` properly, handle `AEADBadTagException` safely, run two standalone examples tested with `javac --release 11`, and know wire format design, nonce uniqueness, replay protection, single-bit tamper tests, and production diagnostics.

## 1. Differences Between ChaCha20 and ChaCha20-Poly1305

`ChaCha20` is a stream cipher that encrypts plaintext into ciphertext using a keystream. **ChaCha20 alone does not prove the ciphertext has not been modified.** If an attacker alters part of the ciphertext, the decrypted plaintext can be modified without any built-in verification.

`ChaCha20-Poly1305` adds the **Poly1305 authenticator**, becoming an **AEAD — Authenticated Encryption with Associated Data** algorithm. AEAD protects both plaintext confidentiality and the integrity/authenticity **under a secret key** of both ciphertext and AAD.

~~~text
ENCRYPT:
key (32B) + nonce (12B) + plaintext + AAD
                 |
                 v
         ChaCha20-Poly1305
                 |
                 v
           ciphertext || tag (16B)

DECRYPT:
key + nonce + AAD + ciphertext || tag
                 |
                 v
          Verify authentication
           /                 \
       valid                invalid
         |                     |
     plaintext          AEADBadTagException
         |                     |
    parse/use data        REJECT; no plaintext
~~~

| Component | Size | Secret? | Role |
| --- | --- | --- | --- |
| ChaCha20 key | **32 bytes / 256 bits** | Yes | Protects the entire operation. |
| Nonce/IV | **12 bytes / 96 bits** | No | Must **never repeat** when encrypting under the same key. |
| AAD | Protocol-defined | Not encrypted | Protects metadata against modification. |
| Ciphertext | Same length as plaintext | Not necessarily | Encrypted content. |
| Poly1305 tag | **16 bytes / 128 bits** | Need not be hidden | Proves inputs match key/nonce/AAD and ciphertext. |
| `Cipher.doFinal(plaintext)` | `plaintext.length + 16` | Ciphertext is not a secret key | Returns **ciphertext followed by tag** in this AEAD mode. |

**Remember:** The tag is not the nonce, and the nonce is not the key. With Java 11 and IETF ChaCha20-Poly1305, encryption outputs `ciphertext || tag`; decryption must pass **both ciphertext and the 16-byte tag** into `doFinal`.

### 1.1. How Does AAD Differ from Plaintext?

AAD can contain version, tenant ID, record ID, role, sequence, or direction. It **is not encrypted**; observers can read it if AAD travels with the message. However, altering the AAD used during encryption causes tag verification on the receiving end to fail.

Example:

~~~java
byte[] aad = "tenant=alpha;v=1;record=42"
    .getBytes(StandardCharsets.UTF_8);
cipher.updateAAD(aad);
~~~

This is an **illustrative snippet** assuming `cipher` is initialized and `StandardCharsets` is imported. Encryptor and decryptor must pass **exact byte-for-byte** AAD, not just the same abstract "meaning".

## 2. What Is `AEADBadTagException`?

Java 11 defines `AEADBadTagException` for when a `Cipher` operating in AEAD mode **fails to verify the authentication tag**. Inheritance hierarchy:

~~~text
java.lang.Exception
  └── java.security.GeneralSecurityException
      └── javax.crypto.BadPaddingException
          └── javax.crypto.AEADBadTagException
~~~

The superclass name `BadPaddingException` is a JCE inheritance artifact; **ChaCha20-Poly1305 does not use PKCS padding**. Therefore, never report "bad padding" as a literal explanation for this case.

In Java 11 code:

~~~java
try {
    byte[] plaintext = cipher.doFinal(ciphertextWithTag);
    // Use plaintext only after doFinal finishes normally.
} catch (AEADBadTagException failure) {
    throw new SecurityException("Authenticated decryption failed", failure);
}
~~~

This is an **illustrative snippet**; `cipher` is properly initialized in `Cipher.DECRYPT_MODE` with key/nonce, and AAD was set before supplying ciphertext. To catch this error specifically, place `catch (AEADBadTagException ...)` before `catch (BadPaddingException ...)` or `catch (GeneralSecurityException ...)`.

**What does the exception prove?** The tuple of key, nonce, AAD, and ciphertext/tag used for decryption **does not form a validly authenticated message**. It **does not** pinpoint a single cause and is **not automatic proof of a hacker**.

## 3. Common Causes

| Change or Failure | Why the tag fails |
| --- | --- |
| One bit of ciphertext modified | Original Poly1305 tag no longer matches new ciphertext. |
| One bit of 16-byte tag altered | Received tag differs from recomputed tag. |
| Received nonce differs from encryption nonce | Keystream and tag depend on the nonce. |
| Wrong key, even if still 32 bytes long | Tag verified against a different secret key. |
| Wrong `keyId` or different KDF label/context | Selected a key that does not match the ciphertext. |
| Different AAD bytes | Tenant/version/record name, field order, UTF-8, case, or separator mismatch. |
| Body truncated in transit/storage | Lost part of ciphertext or tag; authentication fails. |
| Bad Base64/hex decoding or shifted offset | Byte sequence fed to decryption is malformed. |
| Wrong transformation used | One side encrypted with a different format/algorithm. |
| Protocol version bumped without migration | Receiver reconstructs different AAD/wire format than sender. |

**Not all of the cases above throw the exact same exception class.** For instance, a key shorter than 32 bytes can throw `InvalidKeyException` right at `Cipher.init`; a nonce shorter than 12 bytes can throw `InvalidAlgorithmParameterException`; invalid Base64 can throw `IllegalArgumentException` **before decryption**. Truncated payloads may be rejected immediately by a parser length check before reaching `doFinal`.

A clean application error contract separates:

~~~text
INVALID_FORMAT
KEY_OR_CONFIG_ERROR
IO_OR_TRANSPORT_ERROR
AUTHENTICATION_FAILED
VALIDATED_BUT_INVALID_SCHEMA
REPLAY_OR_BUSINESS_RULE
~~~

Do not automatically translate all of them into "tag tampered by attacker"; operators need safe metadata to investigate serializer bugs, key rotation issues, and storage/network corruption too.

## 4. Java 11 APIs: Choosing the Right Cipher and Spec

JDK 11 provides ChaCha20 and ChaCha20-Poly1305 under JEP 329. They use **different parameter specs**:

| Transformation | Purpose | Java 11 parameter |
| --- | --- | --- |
| `Cipher.getInstance("ChaCha20")` | Raw stream cipher, no built-in tag. | `ChaCha20ParameterSpec(nonce, counter)` |
| `Cipher.getInstance("ChaCha20-Poly1305")` | AEAD, encryption + authentication. | `IvParameterSpec(nonce12)` |
| `Cipher.getInstance("AES/GCM/NoPadding")` | Another AEAD, based on AES/GCM. | `GCMParameterSpec` per AES/GCM contract. |

**Correct for ChaCha20-Poly1305:**

~~~java
Cipher c = Cipher.getInstance("ChaCha20-Poly1305");
c.init(Cipher.DECRYPT_MODE,
    new SecretKeySpec(keyBytes, "ChaCha20"),
    new IvParameterSpec(nonceBytes));
c.updateAAD(aadBytes);
byte[] plain = c.doFinal(ciphertextAndTag);
~~~

This is an **illustrative snippet** with validated 32-byte key, 12-byte nonce, and byte arrays. `SecretKeySpec` only wraps key bytes—**it does not make a weak password secure**. If deriving keys from passwords, use an appropriate password KDF; production systems typically use a KMS/keystore or keys from authenticated key exchange.

**Do not use** `ChaCha20ParameterSpec(nonce, 1)` for `ChaCha20-Poly1305`. That spec is for raw ChaCha20 with a custom counter. ChaCha20-Poly1305 uses the RFC 8439 counter layout and does not expect callers to supply a counter via `ChaCha20ParameterSpec`.

### 4.1. Call Order Is Part of the Contract

~~~text
Cipher.getInstance → init(mode,key,nonce) → updateAAD(aad) → update/doFinal(data)
~~~

With AEAD, supply AAD **before encrypted/decrypted data**. Calling `updateAAD` after `update` or `doFinal` in the same operation can raise `IllegalStateException`. Each operation should use its own `Cipher`, never sharing a mutable instance across threads.

## 5. Complete Java 11 Example: Detecting Six Failure Modes

The program uses `SecureRandom` to generate a fresh 32-byte key and 12-byte nonce, encrypts **once**, and then tests decryption with valid and invalid inputs. Multiple decryptions here do not constitute nonce reuse during **encryption**.

**File: `ChaChaBadTagDemo.java`**

~~~java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.SecureRandom;
import java.util.Arrays;
import javax.crypto.AEADBadTagException;
import javax.crypto.Cipher;
import javax.crypto.spec.IvParameterSpec;
import javax.crypto.spec.SecretKeySpec;

public final class ChaChaBadTagDemo {
    private static final String ALGORITHM = "ChaCha20-Poly1305";
    private ChaChaBadTagDemo() {}

    static byte[] encrypt(byte[] key, byte[] nonce,
                          byte[] aad, byte[] plain)
            throws GeneralSecurityException {
        Cipher cipher = Cipher.getInstance(ALGORITHM);
        cipher.init(Cipher.ENCRYPT_MODE,
            new SecretKeySpec(key, "ChaCha20"),
            new IvParameterSpec(nonce));
        cipher.updateAAD(aad);
        return cipher.doFinal(plain);
    }

    static byte[] decrypt(byte[] key, byte[] nonce,
                          byte[] aad, byte[] encrypted)
            throws GeneralSecurityException {
        Cipher cipher = Cipher.getInstance(ALGORITHM);
        cipher.init(Cipher.DECRYPT_MODE,
            new SecretKeySpec(key, "ChaCha20"),
            new IvParameterSpec(nonce));
        cipher.updateAAD(aad);
        return cipher.doFinal(encrypted);
    }

    static String result(byte[] key, byte[] nonce, byte[] aad,
                         byte[] encrypted)
            throws GeneralSecurityException {
        try {
            decrypt(key, nonce, aad, encrypted);
            return "UNEXPECTED_ACCEPT";
        } catch (AEADBadTagException invalid) {
            return "REJECTED";
        }
    }

    public static void main(String[] args) throws Exception {
        SecureRandom random = new SecureRandom();
        byte[] key = new byte[32];
        byte[] nonce = new byte[12];
        random.nextBytes(key);
        random.nextBytes(nonce);
        byte[] aad = "order:v1:42".getBytes(StandardCharsets.UTF_8);
        byte[] plain = "Xin chào Java 11"
            .getBytes(StandardCharsets.UTF_8);

        byte[] encrypted = encrypt(key, nonce, aad, plain);
        byte[] restored = decrypt(key, nonce, aad, encrypted);
        if (!Arrays.equals(plain, restored)) {
            throw new AssertionError("Round-trip mismatch");
        }

        byte[] wrongCiphertext = encrypted.clone();
        wrongCiphertext[0] ^= 1;
        byte[] wrongTag = encrypted.clone();
        wrongTag[wrongTag.length - 1] ^= 1;
        byte[] wrongAad = aad.clone();
        wrongAad[0] ^= 1;
        byte[] wrongNonce = nonce.clone();
        wrongNonce[0] ^= 1;
        byte[] wrongKey = key.clone();
        wrongKey[0] ^= 1;
        byte[] truncated = Arrays.copyOf(encrypted,
            encrypted.length - 1);

        System.out.println("plain.bytes=" + plain.length);
        System.out.println("ciphertext_plus_tag.bytes=" +
            encrypted.length);
        System.out.println("roundtrip=" +
            new String(restored, StandardCharsets.UTF_8));
        System.out.println("tampered.ciphertext=" +
            result(key, nonce, aad, wrongCiphertext));
        System.out.println("tampered.tag=" +
            result(key, nonce, aad, wrongTag));
        System.out.println("wrong.aad=" +
            result(key, nonce, wrongAad, encrypted));
        System.out.println("wrong.nonce=" +
            result(key, wrongNonce, aad, encrypted));
        System.out.println("wrong.key=" +
            result(wrongKey, nonce, aad, encrypted));
        System.out.println("truncated=" +
            result(key, nonce, aad, truncated));

        Arrays.fill(key, (byte) 0);
        Arrays.fill(restored, (byte) 0);
        Arrays.fill(plain, (byte) 0);
    }
}
~~~

**Compile and run with Java 11:**

~~~bash
javac --release 11 -encoding UTF-8 ChaChaBadTagDemo.java
java ChaChaBadTagDemo
~~~

**Exact verified stdout:**

~~~text
plain.bytes=17
ciphertext_plus_tag.bytes=33
roundtrip=Xin chào Java 11
tampered.ciphertext=REJECTED
tampered.tag=REJECTED
wrong.aad=REJECTED
wrong.nonce=REJECTED
wrong.key=REJECTED
truncated=REJECTED
~~~

**Result breakdown:**

1. `"Xin chào Java 11"` encodes to **17 UTF-8 bytes** (`à` takes two bytes); do not use `String.length()` to measure bytes.
2. Encryption output is `17 ciphertext bytes + 16 tag bytes = 33 bytes`.
3. `encrypt` is called only once for the `(key, nonce)` pair. Afterwards `decrypt` can be tried with different variations to confirm rejection.
4. Altering `encrypted[0]` corrupts the ciphertext; altering the last byte corrupts the tag.
5. `wrongAad` differs by one byte even though encrypted bytes are untouched; the result is still `REJECTED`.
6. `wrongNonce` and `wrongKey` have valid lengths yet wrong values, so authentication fails.
7. `truncated` slices off the last byte of the tag, so the message fails to match encryption inputs.
8. `result` prints `UNEXPECTED_ACCEPT` if invalid input is accepted; tests/CI should **assert this never happens** in these cases. Never use that as a production API error response.
9. `Arrays.fill` narrows the lifetime of sensitive arrays owned by the demo, though it does not guarantee erasing copies held elsewhere in JCA/JVM. Never print secret keys, nonces, or raw session material in logs.

Both calls use `SecretKeySpec(key, "ChaCha20")` while the transformation is `"ChaCha20-Poly1305"`; that is valid in JDK 11. When decryption fails, **never** attempt to recover plaintext from the exception.

## 6. Designing a Decryption API with Fail-Closed Semantics

A safe method should **validate lengths first**, use AEAD properly, and return data only when `doFinal` succeeds:

~~~java
static byte[] decryptOrReject(byte[] key, byte[] nonce,
        byte[] aad, byte[] encrypted) throws GeneralSecurityException {
    if (key == null || key.length != 32 ||
        nonce == null || nonce.length != 12 ||
        encrypted == null || encrypted.length < 16 ||
        aad == null) {
        throw new IllegalArgumentException("Invalid AEAD record");
    }

    try {
        Cipher cipher = Cipher.getInstance("ChaCha20-Poly1305");
        cipher.init(Cipher.DECRYPT_MODE,
            new SecretKeySpec(key, "ChaCha20"),
            new IvParameterSpec(nonce));
        cipher.updateAAD(aad);
        return cipher.doFinal(encrypted);
    } catch (AEADBadTagException invalid) {
        throw new SecurityException("Authentication failed", invalid);
    }
}
~~~

This is an **illustrative method**, not a standalone file; import `GeneralSecurityException`, `Cipher`, `IvParameterSpec`, `SecretKeySpec`, and `AEADBadTagException`. Beyond minimum length, production must validate **maximum record bytes**, allowed versions/key IDs, and application context before allocating/decrypting.

**Fail-closed means:**

- Never return, log, or parse plaintext before the tag is authenticated.
- Never write business data to DB, emit events, or publish output files before knowing the tag is valid.
- Never catch the exception and return `new byte[0]` disguised as valid empty data.
- Never retry with raw `ChaCha20` or strip AAD/tag to "read it at all costs".
- Never send stack traces or internal key-selection details to remote clients.
- When decrypting files to staging, clean up on tag failure and publish only after verification.

**Streaming warning:** Some APIs/providers may emit provisional plaintext during `Cipher.update` before `doFinal` verifies the tag. Never let intermediate output reach trusted consumers or become the official file. For very large messages, use a protected staging area or a per-record AEAD protocol where each record has its own tag and missing/reordered records are prevented.

## 7. Nonce Uniqueness: Do Not Fix Failures by Dropping the Nonce

ChaCha20-Poly1305 uses a **12-byte nonce**, which may be transmitted publicly. The non-negotiable condition: for a **given key**, every new message **ENCRYPT** operation must use a **different** nonce.

Reusing `(key, nonce)` for two different plaintexts can leak relationships between plaintexts and break authentication. `AEADBadTagException` **does not** catch nonce reuse; two ciphertexts improperly encrypted with the same nonce can still decrypt cleanly with valid tags.

**Strategies:**

- Keys used for a bounded number of records: a fresh 96-bit `SecureRandom` nonce per encryption can fit once birthday-collision risk is evaluated.
- High volume or multiple processes/nodes sharing a key: partition nonces by sender ID and counter, or allocate durable/synchronized sequences guaranteeing uniqueness.
- Across restarts or rollbacks, never reset the counter under **the same key**.
- Never use `java.util.Random`, plain timestamps, duplicate IDs, or a fixed nonce in production.
- Key rotation and per-key ciphertext quotas belong in the key-management policy.
- Test "unique nonce per encryption" **independently** of tag-tampering tests.

**Decrypting the same encrypted record multiple times** is not a new encryption, though it can violate **anti-replay policy** at the application layer. AEAD authenticates content under a key, without remembering message history.

## 8. Byte-Exact AAD and Canonicalization Bugs

AAD binds ciphertext to its exact context, for example:

~~~text
protocol=invoice-v1;tenant=shop-a;record=123;direction=server-to-client
~~~

If encryption uses the string above while decryption swaps field order, changes charset, or alters letter casing, the tag will no longer match. Both sides must agree on the **byte format**, not merely parse into equivalent objects.

| Bug | Why authentication fails | How to fix |
| --- | --- | --- |
| Java sender uses UTF-8, receiver uses another default charset | AAD bytes differ. | Explicitly use `StandardCharsets.UTF_8`. |
| JSON serialization changes field order | Raw AAD is not byte-identical. | Use canonical encoding or preserve raw original bytes. |
| Concatenating fields with delimiter present inside input | Ambiguous parse / shifted fields. | Length-prefix, escape, or use proper binary serialization. |
| Header version omitted from AAD | Risks semantic reinterpretation unprotected by tag. | Bind version/algorithm/context per protocol. |
| Server alters tenant ID after decryption | Risk of cross-tenant mix-up. | Match AAD against trusted session/authorization context. |
| Retrying decryption without AAD on failure | Drops metadata binding. | Fix AAD generation; never downgrade. |

**AAD does not encrypt data.** Never put a secret into AAD assuming the tag conceals it; secrets belong inside encrypted plaintext. AAD should hold integrity-protected metadata that is also cross-checked against trusted identity/context.

## 9. Envelopes and Distinguishing Format Errors from Tag Errors

An application format might be designed as:

~~~text
magic(4B) | version(1B) | keyId(2B) | nonce(12B) | ciphertext(NB) | tag(16B)
~~~

This is only a **structural example**, not a mandatory Java protocol. The minimum record with empty plaintext is **35 bytes** (4+1+2+12+16). Headers `magic/version/keyId` must be authenticated by AAD (or another designed mechanism), since an attacker can modify cleartext headers in transit.

Receiving workflow:

1. Validate min/max length and decoding (binary/Base64), avoiding arbitrary UTF-8 `String` decoding.
2. Check magic, version, and key ID against allowlists.
3. Parse exact **12-byte nonce** and the remaining ciphertext+tag (**at least 16 bytes**).
4. Resolve key by policy-checked key ID while independently establishing tenant/role/context.
5. Supply the **exact header bytes** and required metadata as AAD.
6. Initialize `Cipher`, call `doFinal`; if the tag fails, reject immediately.
7. Only on success parse schema, check authorization and replay state, and commit.

Parsing example, **not a standalone program**:

~~~java
if (packet.length < 35 || packet.length > MAX_PACKET_BYTES) {
    throw new IOException("Invalid record size");
}
byte[] header = Arrays.copyOfRange(packet, 0, 7);
validateHeaderAndKeyId(header);
byte[] nonce = Arrays.copyOfRange(packet, 7, 19);
byte[] ciphertextAndTag =
    Arrays.copyOfRange(packet, 19, packet.length);

SecretKeySpec key = lookupAllowedKey(header);
Cipher decryptor = Cipher.getInstance("ChaCha20-Poly1305");
decryptor.init(Cipher.DECRYPT_MODE, key, new IvParameterSpec(nonce));
decryptor.updateAAD(header);
byte[] plaintext = decryptor.doFinal(ciphertextAndTag);
~~~

`packet`, `MAX_PACKET_BYTES`, `validateHeaderAndKeyId`, and `lookupAllowedKey` are application-defined. Required imports apply. `keyId` in the header is untrusted until policy and tag are verified; never treat it as proof of sender identity.

**Never fabricate a fake `AEADBadTagException` when Base64 parsing fails.** That is a format error; external callers may still receive a uniform error message to avoid oracles, while internal logs must classify accurately without leaking secrets.

## 10. RFC 8439: Independent Test Vectors, Not Round-Trips Alone

A round-trip with the same provider can pass even when both sides share an encoding bug. A **known-answer test** using public values from RFC 8439 (§2.8.2) checks exact ciphertext **and tag** bytes.

In the vector, key is 32 bytes (`80..9f`), nonce is 12 bytes `070000004041424344454647`, AAD is `50515253c0c1c2c3c4c5c6c7`. The key/scalars here are **public test data**—never use them in production.

**File: `ChaChaRfc8439Vector.java`**

~~~java
import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import javax.crypto.AEADBadTagException;
import javax.crypto.Cipher;
import javax.crypto.spec.IvParameterSpec;
import javax.crypto.spec.SecretKeySpec;

public final class ChaChaRfc8439Vector {
    private ChaChaRfc8439Vector() {}

    static byte[] fromHex(String hex) {
        if ((hex.length() & 1) != 0) throw new IllegalArgumentException();
        byte[] out = new byte[hex.length() / 2];
        for (int i = 0; i < out.length; i++) {
            int hi = Character.digit(hex.charAt(i * 2), 16);
            int lo = Character.digit(hex.charAt(i * 2 + 1), 16);
            if (hi < 0 || lo < 0) throw new IllegalArgumentException();
            out[i] = (byte) ((hi << 4) | lo);
        }
        return out;
    }

    public static void main(String[] args) throws Exception {
        byte[] key = fromHex(
            "808182838485868788898a8b8c8d8e8f" +
            "909192939495969798999a9b9c9d9e9f");
        byte[] nonce = fromHex("070000004041424344454647");
        byte[] aad = fromHex("50515253c0c1c2c3c4c5c6c7");
        byte[] plain = ("Ladies and Gentlemen of the class of '99: " +
            "If I could offer you only one tip for the future, " +
            "sunscreen would be it.").getBytes(StandardCharsets.US_ASCII);
        byte[] expected = fromHex(
            "d31a8d34648e60db7b86afbc53ef7ec2a4aded51296e08fea9e2b5a736ee62d6" +
            "3dbea45e8ca9671282fafb69da92728b1a71de0a9e060b2905d6a5b67ecd3b36" +
            "92ddbd7f2d778b8c9803aee328091b58fab324e4fad675945585808b4831d7bc3" +
            "ff4def08e4b7a9de576d26586cec64b6116" +
            "1ae10b594f09e26a7e902ecbd0600691");
        SecretKeySpec secret = new SecretKeySpec(key, "ChaCha20");
        Cipher enc = Cipher.getInstance("ChaCha20-Poly1305");
        enc.init(Cipher.ENCRYPT_MODE, secret, new IvParameterSpec(nonce));
        enc.updateAAD(aad);
        byte[] actual = enc.doFinal(plain);

        if (!Arrays.equals(actual, expected))
            throw new AssertionError("RFC 8439 vector mismatch");

        Cipher dec = Cipher.getInstance("ChaCha20-Poly1305");
        dec.init(Cipher.DECRYPT_MODE, secret, new IvParameterSpec(nonce));
        dec.updateAAD(aad);
        if (!Arrays.equals(plain, dec.doFinal(actual)))
            throw new AssertionError("Round trip mismatch");

        Cipher wrong = Cipher.getInstance("ChaCha20-Poly1305");
        wrong.init(Cipher.DECRYPT_MODE, secret, new IvParameterSpec(nonce));
        wrong.updateAAD(new byte[] {1});
        boolean rejected = false;
        try {
            wrong.doFinal(actual);
        } catch (AEADBadTagException expectedFailure) {
            rejected = true;
        }
        if (!rejected) throw new AssertionError("Invalid AAD accepted");
        System.out.println("rfc8439.aead.vector=true");
        System.out.println("rfc8439.aead.decrypt=true");
        System.out.println("rfc8439.wrong.aad.rejected=true");
    }
}
~~~

Run on Java 11:

~~~bash
javac --release 11 -encoding UTF-8 ChaChaRfc8439Vector.java
java ChaChaRfc8439Vector
~~~

**Verified stdout:**

~~~text
rfc8439.aead.vector=true
rfc8439.aead.decrypt=true
rfc8439.wrong.aad.rejected=true
~~~

The program compiles with `javac --release 11` and runs cleanly on a supporting provider. It matches every byte of the ciphertext + tag published in RFC 8439. Never print raw production secrets to generate expected stdout.

## 11. Automated Testing with JUnit Jupiter

The following test class uses **JUnit Jupiter 5.x** compatible with Java 11, placed in the same package as `ChaChaBadTagDemo.java`. JUnit requires Maven/Gradle dependency/test-runner setup; it is **not bundled with the JDK**.

**File: `ChaChaBadTagDemoTest.java`**

~~~java
import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import javax.crypto.AEADBadTagException;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class ChaChaBadTagDemoTest {
    private static byte[] key() {
        byte[] k = new byte[32];
        Arrays.fill(k, (byte) 7); // For tests only.
        return k;
    }

    private static byte[] nonce() {
        byte[] n = new byte[12];
        Arrays.fill(n, (byte) 9); // For tests only.
        return n;
    }

    @Test
    void correctParametersRoundTrip() throws Exception {
        byte[] aad = "header-v1".getBytes(StandardCharsets.UTF_8);
        byte[] plain = "Xin chào".getBytes(StandardCharsets.UTF_8);
        byte[] encrypted = ChaChaBadTagDemo.encrypt(
            key(), nonce(), aad, plain);
        assertArrayEquals(plain, ChaChaBadTagDemo.decrypt(
            key(), nonce(), aad, encrypted));
        assertEquals(plain.length + 16, encrypted.length);
    }

    @Test
    void modifiedTagIsRejected() throws Exception {
        byte[] aad = new byte[] {1, 2};
        byte[] encrypted = ChaChaBadTagDemo.encrypt(
            key(), nonce(), aad, new byte[] {11, 22, 33});
        encrypted[encrypted.length - 1] ^= 1;
        assertThrows(AEADBadTagException.class,
            () -> ChaChaBadTagDemo.decrypt(
                key(), nonce(), aad, encrypted));
    }

    @Test
    void changedAadIsRejected() throws Exception {
        byte[] encrypted = ChaChaBadTagDemo.encrypt(
            key(), nonce(), new byte[] {1}, new byte[] {99});
        assertThrows(AEADBadTagException.class,
            () -> ChaChaBadTagDemo.decrypt(
                key(), nonce(), new byte[] {2}, encrypted));
    }

    @Test
    void truncatedTagIsRejected() throws Exception {
        byte[] encrypted = ChaChaBadTagDemo.encrypt(
            key(), nonce(), new byte[0], new byte[] {10, 20, 30});
        byte[] cut = Arrays.copyOf(encrypted, encrypted.length - 1);
        assertThrows(AEADBadTagException.class,
            () -> ChaChaBadTagDemo.decrypt(
                key(), nonce(), new byte[0], cut));
    }
}
~~~

Fixed keys/nonces are **for test environments only**—never repeat this pattern with real keys across multiple production encryptions. To verify full system safety, also add tests for short keys, short nonces, wrong key IDs, records exceeding max length, wrong versions, replayed messages, truncated ciphertext tags, invalid JSON schemas post-decryption, and key rotation.

Some providers may throw different format/parameter errors on overly short or invalid inputs. The tests above deliberately use sufficiently long ciphertexts to target `AEADBadTagException`.

## 12. Streaming and Transactions: Tag Is at the End, Do Not Commit Early

An AEAD message places the tag at the end. When decrypting very large data, **never assume plaintext emitted by `Cipher.update` is safe to consume before `doFinal`**. Providers can buffer or flush bytes at varying times; the application's safety contract is **accept only after tag verification succeeds**.

Model:

~~~text
RECEIVE_ENCRYPTED
   |
   v
VALIDATE_FORMAT_AND_LIMITS
   |
   v
DECRYPT_TO_PRIVATE_STAGING
   |                    \
   |                     +-- ERROR / TAG FAIL → CLEANUP, REJECT
   v
TAG_VERIFIED
   |
   v
SCHEMA / AUTHORIZATION / REPLAY CHECK
   |
   v
ATOMIC_OR_CONTROLLED_PUBLISH
   |
   v
COMPLETED
~~~

For sensitive files, staging needs minimal permissions, no auto-indexing/sharing, and cleanup even on interrupts. On tag failure, delete the temp file, never rename it to the final file, and never let consumers observe partially written data.

For real-time processing, design **per-record/per-chunk AEAD** with individual nonces and AAD containing sequence/record type; publish a record only after **that record's tag** passes. Still, valid per-record tags alone do not prove the overall stream wasn't truncated, missing records, reordered, or duplicated. You need a final marker, authenticated total length, transcript/final commitment, or equivalent protocol policy.

## 13. Anti-Replay and Context Binding

If an attacker captures a valid encrypted message and replays it **verbatim**, `Cipher.doFinal` can succeed again: the tag does not record how many times a message was processed. Nonce uniqueness is an **encryption** requirement, not automatic **decryption** replay protection.

If the application needs replay protection:

- Include session ID/sequence/direction/version in AAD.
- Maintain a seen-set, high-water mark, or replay window suited to ordering and connection concurrency.
- Check replay state atomically within the commit transaction if multiple workers can handle the same message.
- Never use timestamps as the sole defense without handling clock skew and replay windows.
- Rotate keys/sessions and handle restarts/recovery so sequences never repeat inadvertently.

**A valid tag does not prove individual sender identity either.** If two services share the same secret key, the tag only proves one of them holds the key. You still need authentication, authorization, key scoping, and provenance matching your threat model.

## 14. Real-World Errors: Classification, Logging, and Alerting

A sound pipeline looks like:

~~~text
Transport / decode / parse envelope
   +-- malformed base64 / size  ------> FORMAT_ERROR
   +-- incomplete read / disk I/O ----> IO_ERROR
   +-- wrong key length/provider -----> KEY_CONFIG_ERROR
   |
   v
Cipher.init / updateAAD / doFinal
   +-- cannot verify tag -----------> AUTHENTICATION_FAILED
   |
   v
Authenticated plaintext
   +-- invalid JSON/schema ---------> SCHEMA_ERROR
   +-- replay / unauthorized --------> BUSINESS_SECURITY_ERROR
   |
   v
ACCEPT
~~~

If `AEADBadTagException` spikes right after a deployment, investigate **both software bugs and attacks**: serialization version, AAD field order, charset, key IDs/rotation, nonce handling, database migrations, file corruption, and network truncation. Never declare "data was modified by a hacker" from the exception alone.

**Safe logging** can record algorithm, format version, route, byte size, error code, JDK/provider, correlation ID, and sanitized `keyId`. Avoid printing secret keys, raw plaintext, raw sensitive AAD, credentials, or internal provider exception details in public APIs. Keep client-facing errors relatively uniform to avoid creating a decryption oracle, while giving operators safe internal categories.

Exception comparison:

| Exception | Typical interpretation | Action |
| --- | --- | --- |
| `AEADBadTagException` | Authentication tag failed verification. | Reject; return no plaintext. |
| `BadPaddingException` | Superclass; covers other mode failures too. | Catch after subtype if needed. |
| `InvalidKeyException` | Wrong key length/type/provider. | Check configuration; do not retry blindly. |
| `InvalidAlgorithmParameterException` | Wrong nonce/spec. | Fix wire/config; do not guess nonces. |
| `NoSuchAlgorithmException` | Transformation/provider unavailable. | Fail deployment/config. |
| `IllegalStateException` | Wrong lifecycle order / cipher reuse. | Fix code. |
| `IOException` | Incomplete arrival or storage/network error. | Classify separately; clean up. |
| `IllegalArgumentException` | Malformed Base64 or envelope format. | Reject input with bounds. |

## 15. Common Mistakes and Fixes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using raw `ChaCha20` for messages needing integrity | No tamper check. | Use `ChaCha20-Poly1305`. |
| Using `ChaCha20ParameterSpec` for AEAD | Wrong spec. | 12-byte nonce `IvParameterSpec`. |
| Confusing 12-byte nonce with 16-byte tag | Wrong offsets and bad tag. | Specify wire format explicitly. |
| Sending only ciphertext without tag | Cannot authenticate. | Transmit `ciphertext || tag`. |
| Calling `updateAAD` after `update` | Violates AEAD order. | Supply AAD before body. |
| Calling `new String(ciphertext, UTF_8)` to serialize | Corrupts binary bytes. | Use `byte[]`/Base64 per schema. |
| Non-canonical AAD | Byte mismatch across sides. | Fixed charset/format/byte order. |
| Stripping AAD when tag fails | Drops context binding; increases attack risk. | Fix AAD generation instead of downgrading. |
| Reusing `(key, nonce)` across encryptions | Severely breaks security. | Allocate unique nonces; rotate keys. |
| Using a password directly as a key | Low-entropy key. | Password KDF or KMS. |
| Writing pre-verification plaintext to DB | Unrollbackable side effects. | Stage/verify before commit. |
| Valid tag = replay protection | Valid ciphertext can be replayed. | Session/sequence replay policy. |
| Catching `AEADBadTagException` and returning empty data | Masks auth failure. | Return error state; fail closed. |
| Concluding an attacker is definitely present | Key/AAD/format bugs also fail. | Investigate all causes. |
| Testing round-trip only | Misses RFC format mismatches. | Add known-answer vectors. |
| Logging secrets, nonces, and raw AAD | Data leak or aids attackers. | Safe telemetry. |
| Ignoring provider differences | Target runtime may lack support. | Test real Java/runtime target. |

## 16. Applied Exercises

**Exercise 1 — Sizing:** A 100-byte plaintext is encrypted with ChaCha20-Poly1305. How many bytes does `doFinal` return? **Answer:** 116 bytes (`100 ciphertext + 16 tag`). The 12-byte nonce is stored separately if the protocol requires.

**Exercise 2 — Bit flip:** Run `ChaChaBadTagDemo.java` and flip a different bit in the ciphertext. Verify the program never accepts the plaintext (for the constructed case, tag forgery probability is negligible).

**Exercise 3 — AAD:** Encrypt with `tenant=alpha` and decrypt with `tenant=beta`. Why must you never drop AAD to "fix the error"? Design metadata binding for tenant/record ID.

**Exercise 4 — Key error:** A 31-byte key fails at `Cipher.init`; distinguish this from a wrong 32-byte key failing with tag mismatch at `doFinal`.

**Exercise 5 — Truncated tag:** An encrypted body has 0 plaintext bytes and a 16-byte tag. If truncated to 15 bytes, which layer should reject it: parser or `Cipher`? Explain the benefits of early length validation.

**Exercise 6 — Nonce reuse:** Why is reusing `(key, nonce)` to encrypt two plaintexts a severe bug even though both decryptions may succeed? Propose a nonce allocator for a multi-node system.

**Exercise 7 — RFC:** Run `ChaChaRfc8439Vector.java`, alter one byte of the expected tag so comparison fails, then restore the standard test vector.

**Exercise 8 — Replay:** Re-send an old message with identical nonce/ciphertext/tag. Why can `doFinal` still succeed? Design a seen-sequence window.

**Exercise 9 — Streaming:** While decrypting a large file, the tag fails at the end after several KB of plaintext hit the DB. Fix the pipeline so commits happen only after verification; state where staging should reside safely.

**Exercise 10 — Base64:** Create a binary envelope with header/version/keyId/nonce/ciphertext/tag, Base64-encode it, decode it back, and verify AAD byte-for-byte.

**Exercise 11 — Exceptions:** Design a service returning a generic error to clients on decryption failure, while internal logs distinguish FORMAT, IO, KEY_CONFIG, and AUTH_FAILURE without leaking secrets.

**Exercise 12 — Versioning:** Upgrading from v1 to v2 changes AAD. How do you retain backward readability for old records without silently downgrading new ciphertexts?

## 17. Implementation Checklist

1. Use `"ChaCha20-Poly1305"`, **never** raw `"ChaCha20"` for messages needing authentication.
2. 32-byte key from a trusted source, 12-byte nonce **unique per key per encryption**.
3. Full 16-byte tag intact on decryption; parse envelopes with min/max bounds.
4. Correct `IvParameterSpec`, `updateAAD` before body, `doFinal` verifies tag.
5. Canonical AAD binding version, tenant, direction, record/session per threat model.
6. Never publish plaintext if the tag fails, including from `update` while streaming.
7. Separate FORMAT/IO/CONFIG/AUTH/SCHEMA errors; never treat `AEADBadTagException` as sole proof of intrusion.
8. Enforce separate replay protection via sequences/sessions and state.
9. Staging/file cleanup and atomic/controlled publishing for large documents.
10. Never log raw keys/plaintext/sensitive AAD; keep telemetry bounded.
11. Include tests modifying ciphertext/tag/AAD/nonce/key, truncated inputs, and RFC 8439 vectors.
12. Target runtime actually has a provider supporting `ChaCha20-Poly1305`, and Java 11-targeted code builds/tests in CI.
13. Key rotation, nonce allocator, KDF/keystore, and authorization have clear policies.
14. Never downgrade to an unauthenticated cipher just to decrypt failing data.

## 18. Sources and Key Takeaways

- [Java SE 11 — AEADBadTagException](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/javax/crypto/AEADBadTagException.html): causes of tag verification failure and inheritance from `BadPaddingException`.
- [Java SE 11 — Cipher](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/javax/crypto/Cipher.html): `getInstance`, `init`, `updateAAD`, `doFinal`, and nonce requirements.
- [Java SE 11 — IvParameterSpec](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/javax/crypto/spec/IvParameterSpec.html): passing the nonce for AEAD.
- [Java SE 11 — ChaCha20ParameterSpec](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/javax/crypto/spec/ChaCha20ParameterSpec.html): parameters for ChaCha20, **not** ChaCha20-Poly1305.
- [Java Security Standard Algorithm Names — Java 11](https://docs.oracle.com/en/java/javase/11/docs/specs/security/standard-names.html): standard transformation names.
- [JEP 329 — ChaCha20 and Poly1305 Cryptographic Algorithms](https://openjdk.org/jeps/329): algorithms introduced in JDK 11.
- [RFC 8439 — ChaCha20 and Poly1305 for IETF Protocols](https://www.rfc-editor.org/rfc/rfc8439): 256-bit key, 96-bit nonce, 128-bit tag, AEAD vector §2.8.2.
- [RFC 5116 — Authenticated Encryption](https://www.rfc-editor.org/rfc/rfc5116.html): AEAD, AAD, and nonce concepts.

**Summary:** `AEADBadTagException` means **the bytes being decrypted failed to authenticate with the current key/nonce/AAD/tag**. It does not reveal which specific byte changed or who caused it. In Java 11, use **32B key, 12B nonce, 16B tag**, `ChaCha20-Poly1305` with `IvParameterSpec`, byte-exact AAD, and `doFinal`. **Always fail closed**, never release plaintext on tag failure, never reuse nonces across encryptions under the same key, never omit tag/AAD, and never treat a valid tag as a substitute for authorization or replay protection.
