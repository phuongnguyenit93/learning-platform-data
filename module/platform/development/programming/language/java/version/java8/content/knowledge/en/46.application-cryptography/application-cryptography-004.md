# Verifying Authentication Tags and Handling Tampered Data in Java

When an application receives ciphertext, messages, or tokens from a network, database, or file, it must verify **whether the data is intact and was produced by a party holding a valid key** before trusting or processing its contents. Java provides standard APIs for this: **AEAD** via `Cipher` (for example, `AES/GCM/NoPadding`), **HMAC** via `Mac`, and **digital signatures** via `Signature`.

An **authentication tag** is a cryptographic value used to detect modifications to ciphertext and/or associated data. When a tag is invalid, the application must **reject the data and perform no side effects based on that plaintext**. Distinguish this cryptographic tag from a bearer token or login authentication code at the business layer.

This lesson belongs to **Application Cryptography**, focusing on currently supported knowledge: AES-GCM, AAD, `AEADBadTagException`, HMAC-SHA-256, constant-time comparison with `MessageDigest.isEqual`, Ed25519 signatures in modern JDKs, nonces/IVs, replay protection, key management, and envelope formats. The foundational APIs—AES-GCM, `Mac`, `MessageDigest`, and `Signature`—have been available since Java 8 or earlier; **Ed25519 has been built into the JDK since Java 15**. Six standalone Java 17+ programs were compiled and tested on JDK 24.

> **Principle:** use plaintext only after the authentication algorithm completes successfully.

## 1. Integrity, Authenticity, and Confidentiality

| Property | Question | Common Mechanism |
| --- | --- | --- |
| Confidentiality | Can an unauthorized party read the content? | Keyed encryption |
| Integrity | Has the content been modified? | MAC, AEAD, digital signature |
| Authenticity | Was the data produced by a party holding a valid key? | HMAC with shared key, signature with private key |

**AES-GCM** both encrypts plaintext and authenticates ciphertext and AAD. **HMAC** authenticates data without encrypting it. **Digital signatures** allow verifying with a public key that data was signed by the corresponding private key; signatures do not hide content.

An unkeyed hash function such as SHA-256 only produces a fingerprint. If an attacker modifies a message and recomputes SHA-256, the new hash still matches the modified message. Therefore, **a plain hash is not a message authentication code**. CRC/checksums are useful for detecting accidental errors, but do not stop an active attacker who can recompute the checksum.

## 2. Choosing AEAD, HMAC, or Digital Signatures?

| Mechanism | Java API | What Does It Authenticate? | Encrypts Content? |
| --- | --- | --- | --- |
| AEAD (AES-GCM) | `Cipher` + `GCMParameterSpec` | Ciphertext, tag, nonce/IV, and AAD | Yes |
| HMAC | `Mac.getInstance("HmacSHA256")` | Message and tag with a shared secret | No |
| Digital signature | `Signature` | Message and signature with a private/public key pair | No |

- Two parties share a secret and need both confidentiality and integrity: choose **AEAD**.
- Content may be read openly, but tampering must be detected: choose **HMAC**.
- One party signs and multiple parties verify using a public key: choose **digital signatures**.
- Do not assemble primitives by guesswork; use reviewed standard protocols/libraries.

Do not call HMAC a digital signature: any party holding the shared key can generate a valid HMAC. Do not call a GCM tag user authentication: it only proves the data matches the corresponding key and parameters.

## 3. AEAD and the Authentication Tag

AEAD stands for *Authenticated Encryption with Associated Data*. An encryption operation takes:
1. **Key** — the secret key.
2. **Nonce** — a value that must be unique per the algorithm's requirements under the same key.
3. **Plaintext** — content to be encrypted and authenticated.
4. **AAD** — data that is authenticated without encryption.

The output is ciphertext paired with a tag. On decryption, the algorithm verifies the tag; if ciphertext, AAD, nonce, or tag do not match, authenticated decryption fails.

```text
Key + Nonce + Plaintext + AAD
              |
              v
        AEAD Encryption
              |
              v
     Ciphertext || Tag

Key + Nonce + AAD + Ciphertext || Tag
              |
              v
        AEAD Decryption
              |
       +------+------+
       |             |
       v             v
   Valid tag     Invalid tag
       |             |
       v             v
   Plaintext     FAIL / REJECT
```

AAD commonly binds metadata such as envelope version, record type, tenant ID, or record ID. AAD remains visible; the tag protects its integrity. If metadata is altered, tag verification must fail.

A tag does not prove a specific individual sent the data if multiple systems share the same key. Any party with the key can generate a valid tag. If signer identity is required in a multi-verifier model, consider digital signatures and trusted public key management.

## 4. AES-GCM and `GCMParameterSpec`

Common transformation:

```java
Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
```

`AES` is the block cipher; `GCM` is the authenticated encryption mode; `NoPadding` is the standard transformation name. GCM does not use CBC/PKCS5-style padding.

GCM requires an IV/nonce and tag length. Java uses:

```java
GCMParameterSpec params =
        new GCMParameterSpec(128, nonce);
```

- The first argument is the tag length in **bits**; `128` corresponds to **16 bytes**.
- The second argument is the IV/nonce bytes.
- **A 96-bit (12-byte) nonce** is the commonly recommended length for GCM.
- The nonce does not need to be secret; it is usually stored/transmitted alongside the ciphertext for decryption.
- With GCM, **never repeat the same key + nonce pair** for two different encryptions.

`GCMParameterSpec` has existed since Java 7; it works in Java 8+. The Oracle JCA guide includes AES/GCM examples and requires AAD to be provided before ciphertext. See [Java 8 JCA Guide](https://docs.oracle.com/javase/8/docs/technotes/guides/security/crypto/CryptoSpec.html) and [GCMParameterSpec Java 8](https://docs.oracle.com/javase/8/docs/api/javax/crypto/spec/GCMParameterSpec.html).

## 5. Nonce/IV: Uniqueness Is a Survival Requirement

A nonce **is not a password** and does not need secrecy, but it must satisfy uniqueness per key:
- Never hard-code an IV and reuse it with the same key across all records.
- Never use plain timestamps if multiple processes could generate the same timestamp or clocks can jump backward.
- Never use an in-RAM-only counter if a restart could reset it.
- If multiple nodes share a key, coordinate nonce allocation across nodes.
- For high-throughput systems, use a nonce allocator with uniqueness guarantees (durably managed counter/prefix), invocation limits, and key rotation policies.
- Generating random nonces with `SecureRandom` is a common pattern for bounded workloads, but **randomness does not turn uniqueness into an absolute guarantee**; collision risk and key usage limits must be evaluated.

Example of generating a nonce for one encryption:

```java
byte[] nonce = new byte[12];
new SecureRandom().nextBytes(nonce);
```

This demonstrates a cryptographic random source, **not a complete nonce allocator for distributed/high-volume systems**. Every encryption under the same key must receive a fresh nonce per the designed policy. If this cannot be guaranteed, use a reviewed key/nonce management library or service.

NIST SP 800-38D specifies GCM IV uniqueness; RFC 5116 also states nonces must be unique per invocation under the same key. The NIST page notes SP 800-38D is slated for revision, so standards-compliant systems must track the current policy/edition.

## 6. AAD: Authenticating Metadata Without Hiding It

AAD:
- Is not encrypted; observers/receivers can still see it.
- Is bound to the ciphertext by the tag.
- The decryptor must supply the **exact same AAD bytes** used during encryption.
- If AAD changes, the tag is no longer valid.
- Must have an unambiguous encoding.

Example:

```java
byte[] aad = "v1|orders|order-42"
        .getBytes(StandardCharsets.UTF_8);
cipher.updateAAD(aad);
```

If metadata contains multiple variable-length fields, do not concatenate with a delimiter that might appear in the data. Use canonical serialization or length-prefixed encoding. Identical logical metadata must yield the exact same AAD byte sequence on both sides.

Suitable fields: version, tenant ID, record ID, content type, purpose/domain separator. If user ID must be bound, take it from a trusted context; the tag does not itself prove the requester's identity.

## 7. Cipher Operation Order: AAD Must Precede Data

Encryption:

```java
Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
cipher.init(Cipher.ENCRYPT_MODE, key,
        new GCMParameterSpec(128, nonce));
cipher.updateAAD(aad);
byte[] ciphertextAndTag = cipher.doFinal(plaintext);
```

Decryption:

```java
Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
cipher.init(Cipher.DECRYPT_MODE, key,
        new GCMParameterSpec(128, nonce));
cipher.updateAAD(aad);
byte[] plaintext = cipher.doFinal(ciphertextAndTag);
```

For GCM/CCM, **all AAD must be fed in before starting to process ciphertext** via `update`/`doFinal`. Calling `updateAAD` after processing ciphertext can throw `IllegalStateException`.

In JCE, the encryption output from `doFinal` contains the ciphertext followed immediately by the authentication tag. During decryption, pass the entire `ciphertext+tag` buffer into `doFinal`; the provider verifies the tag.

**Do not manually slice off the tag and compare with `Arrays.equals`.** Verification must be performed by the AEAD implementation.

## 8. What Does `AEADBadTagException` Mean?

`javax.crypto.AEADBadTagException` is thrown when `Cipher` in an AEAD mode (such as GCM/CCM) fails to verify the authentication tag. It is a subclass of `BadPaddingException` and has existed since Java 7.

Causes can include modified/truncated ciphertext, modified tag, different AAD, different nonce, wrong key/key version, or mismatched tags across records. A tag failure does not itself prove an attack; it indicates the application **cannot authenticate the current set of inputs**.

```java
try {
    byte[] plaintext = cipher.doFinal(ciphertextAndTag);
    // Use plaintext only after doFinal succeeds.
} catch (AEADBadTagException ex) {
    // Reject the record; do not process plaintext.
}
```

Real methods must also handle other cryptographic errors such as `GeneralSecurityException` and malformed envelopes. If catching the broader `BadPaddingException`, place the `AEADBadTagException` catch block before the parent catch block.
## 9. Program 1 — AES-GCM Round Trip with AAD

File `AesGcmRoundTripDemo.java`:

```java
import java.util.Arrays;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.SecureRandom;
import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

public class AesGcmRoundTripDemo {
    static byte[] aad(String recordId) {
        return ("v1|orders|" + recordId)
                .getBytes(StandardCharsets.UTF_8);
    }

    static byte[] encrypt(
            SecretKey key, byte[] nonce,
            byte[] associated, byte[] plaintext)
            throws GeneralSecurityException {
        Cipher cipher =
                Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(
                Cipher.ENCRYPT_MODE, key,
                new GCMParameterSpec(128, nonce));
        cipher.updateAAD(associated);
        return cipher.doFinal(plaintext);
    }

    static byte[] decrypt(
            SecretKey key, byte[] nonce,
            byte[] associated, byte[] sealed)
            throws GeneralSecurityException {
        Cipher cipher =
                Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(
                Cipher.DECRYPT_MODE, key,
                new GCMParameterSpec(128, nonce));
        cipher.updateAAD(associated);
        return cipher.doFinal(sealed);
    }

    public static void main(String[] args) throws Exception {
        KeyGenerator generator = KeyGenerator.getInstance("AES");
        generator.init(128);
        SecretKey key = generator.generateKey();

        byte[] nonce = new byte[12];
        new SecureRandom().nextBytes(nonce);

        byte[] plaintext =
                "amount=2500;currency=VND"
                        .getBytes(StandardCharsets.UTF_8);

        byte[] sealed = encrypt(
                key, nonce, aad("order-42"), plaintext);

        byte[] restored = decrypt(
                key, nonce, aad("order-42"), sealed);

        System.out.println(
                "roundtrip=" +
                Arrays.equals(plaintext, restored));
        System.out.println(
                "plaintext=" +
                new String(restored, StandardCharsets.UTF_8));
        System.out.println(
                "tag bytes=" + (sealed.length - plaintext.length));
        System.out.println("nonce bytes=" + nonce.length);
    }
}
```

```bash
javac -encoding UTF-8 AesGcmRoundTripDemo.java
java AesGcmRoundTripDemo
```

Verified output:

```text
roundtrip=true
plaintext=amount=2500;currency=VND
tag bytes=16
nonce bytes=12
```

A 16-byte tag is 128 bits; a 12-byte nonce is 96 bits. The example generates a fresh key and random nonce for a single run. Real applications must persist/load keys from a proper key store and ensure nonces are never reused with the same key.

## 10. Program 2 — Detecting Tampering with Ciphertext, Tag, AAD, Nonce, and Key

File `AeadTamperDemo.java`:

```java
import java.nio.charset.StandardCharsets;
import java.security.SecureRandom;
import javax.crypto.AEADBadTagException;
import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

public class AeadTamperDemo {
    static byte[] aad(String id) {
        return ("v1|" + id).getBytes(StandardCharsets.UTF_8);
    }

    static byte[] seal(
            SecretKey key, byte[] nonce,
            byte[] associated, byte[] plaintext) throws Exception {
        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.ENCRYPT_MODE, key,
                new GCMParameterSpec(128, nonce));
        cipher.updateAAD(associated);
        return cipher.doFinal(plaintext);
    }

    static boolean accepted(
            SecretKey key, byte[] nonce,
            byte[] associated, byte[] sealed) throws Exception {
        try {
            Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
            cipher.init(Cipher.DECRYPT_MODE, key,
                    new GCMParameterSpec(128, nonce));
            cipher.updateAAD(associated);
            cipher.doFinal(sealed);
            return true;
        } catch (AEADBadTagException ex) {
            return false;
        }
    }

    static byte[] flip(byte[] source, int index) {
        byte[] changed = source.clone();
        changed[index] ^= 1;
        return changed;
    }

    public static void main(String[] args) throws Exception {
        KeyGenerator generator = KeyGenerator.getInstance("AES");
        generator.init(128);
        SecretKey key = generator.generateKey();
        SecretKey otherKey = generator.generateKey();

        byte[] nonce = new byte[12];
        new SecureRandom().nextBytes(nonce);

        byte[] associated = aad("record-7");
        byte[] plaintext =
                "status=approved".getBytes(StandardCharsets.UTF_8);
        byte[] sealed = seal(key, nonce, associated, plaintext);

        System.out.println(
                "valid accepted=" +
                accepted(key, nonce, associated, sealed));
        System.out.println(
                "ciphertext tampered rejected=" +
                !accepted(key, nonce, associated, flip(sealed, 0)));
        System.out.println(
                "tag tampered rejected=" +
                !accepted(key, nonce, associated,
                        flip(sealed, sealed.length - 1)));
        System.out.println(
                "AAD tampered rejected=" +
                !accepted(key, nonce, aad("record-8"), sealed));
        System.out.println(
                "nonce tampered rejected=" +
                !accepted(key, flip(nonce, 0), associated, sealed));
        System.out.println(
                "wrong key rejected=" +
                !accepted(otherKey, nonce, associated, sealed));
    }
}
```

```bash
javac -encoding UTF-8 AeadTamperDemo.java
java AeadTamperDemo
```

```text
valid accepted=true
ciphertext tampered rejected=true
tag tampered rejected=true
AAD tampered rejected=true
nonce tampered rejected=true
wrong key rejected=true
```

The example flips a single bit in each component. Both ciphertext and tag are authenticated; AAD and nonce do not need encryption to be bound to the outcome. With the wrong key, the tag also fails to match.

In real systems, do not return detailed messages to clients such as "wrong key," "wrong tag," or "wrong record ID" if that helps build an oracle. Typically return a generic error such as **unable to authenticate data**; internal logs record only sanitized event codes/record IDs, never keys, plaintext, or sensitive tags.

## 11. Plaintext Is Trusted Only After Tag Verification Completes

With a single-shot `doFinal(ciphertextAndTag)` call, the application receives the result only when the operation succeeds. When using multi-part `update` + `doFinal`, the tag is only fully verified at `doFinal`.

- Do not forward temporary plaintext bytes from `update` to business logic.
- Do not parse JSON, write to a database, execute commands, or trigger side effects before the tag is valid.
- Buffer plaintext temporarily until `doFinal` succeeds; if it fails, discard everything.
- For very large payloads, use safe spooling/buffering or a properly designed authenticated streaming library.
- If the entire payload cannot fit in RAM, select a protocol/library with explicit authenticated streaming; do not manually slice messages into chunks without anti-reordering/anti-truncation design.

**Never process plaintext received before a tag failure.** That data is unauthenticated, even if it looks like valid JSON.

## 12. Envelope: Storing Nonce, Ciphertext, Tag, and Version

A minimal envelope:

```text
+---------+-------------+-------------------------+
| version | nonce (12B) | ciphertext || tag (16B+)|
+---------+-------------+-------------------------+
```

Production systems typically also include `keyId` to know which key version to use for decryption. The format should clearly specify magic/version, key ID, nonce, ciphertext with tag, and public metadata.

The receiver should:
1. Validate minimum/maximum length and version before allocating large buffers.
2. Look up the key ID in the list of allowed key versions.
3. Reconstruct AAD from the format and trusted context.
4. Decrypt and wait for tag verification to succeed.
5. Only then accept plaintext and record replay state if needed.

Critical fields should be authenticated via AAD. Key ID may need to be read first to select the key, but it must be on an allowlist/in the key store; the tag must bind that key ID.

## 13. Program 3 — Validating Envelopes and Truncated Data

File `EnvelopeValidationDemo.java`:

```java
import java.util.Arrays;
import java.nio.charset.StandardCharsets;
import java.security.SecureRandom;
import javax.crypto.AEADBadTagException;
import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

public class EnvelopeValidationDemo {
    static final int NONCE_BYTES = 12;
    static final int TAG_BYTES = 16;

    static byte[] join(byte[] nonce, byte[] sealed) {
        byte[] envelope =
                Arrays.copyOf(nonce, nonce.length + sealed.length);
        System.arraycopy(
                sealed, 0, envelope, nonce.length, sealed.length);
        return envelope;
    }

    static byte[] open(
            SecretKey key, byte[] envelope, byte[] associated)
            throws Exception {
        if (envelope == null
                || envelope.length < NONCE_BYTES + TAG_BYTES) {
            throw new IllegalArgumentException("Malformed envelope");
        }

        byte[] nonce = Arrays.copyOfRange(
                envelope, 0, NONCE_BYTES);
        byte[] sealed = Arrays.copyOfRange(
                envelope, NONCE_BYTES, envelope.length);

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.DECRYPT_MODE, key,
                new GCMParameterSpec(128, nonce));
        cipher.updateAAD(associated);
        return cipher.doFinal(sealed);
    }

    public static void main(String[] args) throws Exception {
        KeyGenerator generator = KeyGenerator.getInstance("AES");
        generator.init(128);
        SecretKey key = generator.generateKey();

        byte[] nonce = new byte[NONCE_BYTES];
        new SecureRandom().nextBytes(nonce);
        byte[] associated =
                "v1|document-9".getBytes(StandardCharsets.UTF_8);

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.ENCRYPT_MODE, key,
                new GCMParameterSpec(128, nonce));
        cipher.updateAAD(associated);

        byte[] sealed = cipher.doFinal(
                "private document".getBytes(StandardCharsets.UTF_8));
        byte[] envelope = join(nonce, sealed);

        System.out.println(
                "valid envelope=" +
                new String(
                        open(key, envelope, associated),
                        StandardCharsets.UTF_8));

        try {
            open(key, Arrays.copyOf(envelope, 10), associated);
        } catch (IllegalArgumentException ex) {
            System.out.println(
                    "truncated envelope rejected=true");
        }

        byte[] changed = envelope.clone();
        changed[changed.length - 1] ^= 1;

        try {
            open(key, changed, associated);
            System.out.println("tampered envelope accepted=true");
        } catch (AEADBadTagException ex) {
            System.out.println(
                    "tampered envelope rejected=true");
        }
    }
}
```

```bash
javac -encoding UTF-8 EnvelopeValidationDemo.java
java EnvelopeValidationDemo
```

```text
valid envelope=private document
truncated envelope rejected=true
tampered envelope rejected=true
```

This is an illustrative format, not a shared serialization standard across all systems. The code fixes a 12-byte nonce and minimum 16-byte tag under the 128-bit configuration. Real applications must add version/key ID and enforce a maximum envelope length before allocating arrays; AAD must also include fields requiring tamper protection.
## 14. HMAC: Authenticating Data Without Encryption

**HMAC** is a MAC based on a hash function and a secret key shared between creator and verifier. Java uses `javax.crypto.Mac`:

```java
Mac mac = Mac.getInstance("HmacSHA256");
mac.init(secretKey);
byte[] tag = mac.doFinal(message);
```

HMAC-SHA-256 produces a **32-byte** tag. The receiver recomputes the HMAC over the exact message bytes using the same secret key, then compares the received tag. If the message or tag was altered, verification fails.

HMAC is appropriate when content may be read openly but tampering must be detected. HMAC **does not provide confidentiality**; anyone with the shared key can produce a valid HMAC. If multiple parties need to verify without being able to sign on each other's behalf, digital signatures are more suitable.

Use `HmacSHA256` or a current HMAC algorithm per security policy. Avoid inventing custom MACs like `SHA256(key || message)`; use standard HMAC.

## 15. Comparing HMAC Tags with `MessageDigest.isEqual`

Do not compare secret tags using `Arrays.equals` if it could introduce a timing side-channel. Use:

```java
boolean valid =
        MessageDigest.isEqual(expectedTag, receivedTag);
```

`MessageDigest.isEqual` is a digest comparison method. Its comparison time depends on the length of the first argument (when the second argument is non-null and non-empty), not on the byte contents of the second argument. Therefore, compute `expectedTag` server-side, check that the received tag is non-null and has the standard length, pass `expectedTag` as the first argument, and call `MessageDigest.isEqual(expectedTag, receivedTag)`. Never log tags or secret keys.

Length checks can happen beforehand; tag length is public metadata. Do not use `MessageDigest.isEqual` to compare raw passwords or replace password hashing.

With AEAD, do not manually extract the tag and call `MessageDigest.isEqual`; let `Cipher.doFinal` perform authenticated decryption.
## 16. Program 4 — HMAC-SHA-256 and Detecting Modified Data

File `HmacVerifyDemo.java`:

```java
import java.util.Arrays;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.SecureRandom;
import javax.crypto.Mac;
import javax.crypto.SecretKey;
import javax.crypto.spec.SecretKeySpec;

public class HmacVerifyDemo {
    static byte[] calculate(
            SecretKey key, byte[] data) throws Exception {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(key);
        return mac.doFinal(data);
    }

    static boolean verify(
            SecretKey key, byte[] data, byte[] supplied)
            throws Exception {
        byte[] expected = calculate(key, data);
        return supplied != null
                && supplied.length == expected.length
                && MessageDigest.isEqual(expected, supplied);
    }

    static byte[] flip(byte[] source, int index) {
        byte[] changed = source.clone();
        changed[index] ^= 1;
        return changed;
    }

    public static void main(String[] args) throws Exception {
        byte[] rawKey = new byte[32];
        new SecureRandom().nextBytes(rawKey);
        SecretKey key =
                new SecretKeySpec(rawKey, "HmacSHA256");

        byte[] message =
                "user=alice|role=reader|expires=2030-01-01"
                        .getBytes(StandardCharsets.UTF_8);
        byte[] tag = calculate(key, message);

        System.out.println("tag bytes=" + tag.length);
        System.out.println("valid=" + verify(key, message, tag));
        System.out.println(
                "modified data accepted=" +
                verify(key, flip(message, 0), tag));
        System.out.println(
                "modified tag accepted=" +
                verify(key, message, flip(tag, 0)));
        System.out.println(
                "truncated tag accepted=" +
                verify(
                        key, message,
                        Arrays.copyOf(tag, tag.length - 1)));
    }
}
```

```bash
javac -encoding UTF-8 HmacVerifyDemo.java
java HmacVerifyDemo
```

```text
tag bytes=32
valid=true
modified data accepted=false
modified tag accepted=false
truncated tag accepted=false
```

The example generates a random key in memory. Real systems require a clear key lifecycle: generate keys via KMS/KeyStore or secret manager, distribute securely, rotate, enforce access control, and separate keys by purpose. **Never generate a new key on every verification**, or the receiver will be unable to recompute the tag from the key originally used.
## 17. Canonical Messages: Authenticating All Fields Accurately

HMAC/AEAD authenticates the exact byte sequence fed into it. If an application has multiple fields, unambiguous serialization is required.

Naive string concatenation example: field A=`"ab"`, field B=`"c"` produces `"abc"`; field A=`"a"`, field B=`"bc"` also produces `"abc"`. Two semantically different records yield identical bytes and become indistinguishable.

Use canonical serialization, fixed-length fields, or length-prefix every field. Specify charset, version, field order, and Unicode normalization rules. AAD/HMAC should cover version, record type, tenant, record ID, and metadata affecting payload interpretation.

With JSON, two JSON texts can differ in whitespace or field order while sharing the same meaning. Use canonical JSON or authenticate the exact raw bytes per protocol; do not parse and arbitrarily re-serialize on both ends expecting HMAC to match.

## 18. Separating Keys by Purpose

If a system needs both HMAC and AES-GCM, manage **separate keys per purpose**:
- An AES-GCM key for authenticated encryption.
- An HMAC key for standalone MACs.
- Do not use the same byte array for both algorithms out of convenience.
- If deriving multiple keys from a master secret, use a standard KDF such as HKDF with context/purpose labels; do not concatenate strings/simple hashes to create subkeys.
- Store key ID/version for rotation and selecting the right key during verification.
- Have procedures for revocation/rotation and handling legacy data if a key is compromised.

Never store the key alongside the ciphertext/tag in the same file/database row without separate key protection. If an attacker obtains both payload and key, the tag no longer protects the content against that attacker.

With AEAD, you generally do not need to add a manual HMAC over the same ciphertext; GCM already authenticates the ciphertext and AAD. Add another mechanism only when explicitly required by a reviewed protocol design.
## 19. Digital Signatures: Verifying with a Public Key

Digital signatures are useful when the creator holds a **private key**, while multiple parties verify using a **public key**:
- The signer signs message bytes with its private key.
- The verifier checks the signature against a trusted public key.
- Altering the message or signature causes verification to fail.
- The public key does not need secrecy, but its identity/certificate/fingerprint must be verified before trusting it.

Java uses `java.security.Signature`: `initSign(privateKey)` to sign, `update(data)` to feed bytes, `sign()` to produce the signature, `initVerify(publicKey)` to prepare verification, and `verify(signature)` returning true/false. Malformed signature encodings can throw `SignatureException`.

Ed25519 is built into modern JDKs starting with Java 15. For Java 8, select algorithms/providers supported by your system policy; do not copy Ed25519 code expecting default JDK 8 to run it.

Digital signatures **do not encrypt content**. Nor do they guarantee a received public key belongs to the right entity; trust chains/certificate pinning/key distribution must still be solved.

## 20. Program 5 — Ed25519 Signatures Detecting Modified Data

File `SignatureVerifyDemo.java` (requires JDK 17+):

```java
import java.nio.charset.StandardCharsets;
import java.security.*;

public class SignatureVerifyDemo {
    static boolean verify(
            PublicKey key, byte[] data, byte[] signature)
            throws GeneralSecurityException {
        try {
            Signature verifier =
                    Signature.getInstance("Ed25519");
            verifier.initVerify(key);
            verifier.update(data);
            return verifier.verify(signature);
        } catch (SignatureException ex) {
            // Signature malformed/invalid: reject.
            return false;
        }
    }

    public static void main(String[] args) throws Exception {
        KeyPair pair =
                KeyPairGenerator.getInstance("Ed25519")
                        .generateKeyPair();

        byte[] data =
                "release=2026.11;artifact=app.jar"
                        .getBytes(StandardCharsets.UTF_8);

        Signature signer = Signature.getInstance("Ed25519");
        signer.initSign(pair.getPrivate());
        signer.update(data);
        byte[] signature = signer.sign();

        System.out.println(
                "signature valid=" +
                verify(pair.getPublic(), data, signature));

        byte[] alteredData = data.clone();
        alteredData[0] ^= 1;
        System.out.println(
                "altered data valid=" +
                verify(pair.getPublic(), alteredData, signature));

        byte[] alteredSignature = signature.clone();
        alteredSignature[0] ^= 1;
        System.out.println(
                "altered signature valid=" +
                verify(pair.getPublic(), data, alteredSignature));
    }
}
```

```bash
javac -encoding UTF-8 SignatureVerifyDemo.java
java SignatureVerifyDemo
```

```text
signature valid=true
altered data valid=false
altered signature valid=false
```

The demo generates a new key pair on each run, so signature bytes change, while the three boolean results remain consistent. In production, the public key must come from a trusted trust store/certificate/key registry. Never take a public key directly from the same unauthenticated request and conclude the signature proves sender identity.

If a signature has malformed encoding, the provider may throw `SignatureException` rather than simply returning `false`. Both cases must reject; never catch and proceed to process the artifact.

## 21. A Valid Tag Does Not Automatically Prevent Replay

An attacker can record **a valid envelope** and resend it multiple times. Ciphertext, nonce, AAD, and tag remain intact; AEAD will verify successfully. Thus **authentication does not mean freshness**.

To prevent replay, a protocol needs a monotonic sequence number, unique request ID, timestamp with an acceptance window, business nonce, or idempotency key. The sequence/request ID field must be included in AAD or HMAC/signature so an attacker cannot modify it while keeping the tag valid.

After verifying the tag, the application must **atomically check and record replay state** before side effects. If checking and inserting are separate, two concurrent requests could both slip through. A timestamp alone is insufficient: a valid request can still be replayed multiple times within the allowed window.

## 22. Program 6 — Valid Tag Yet Replayed Request Rejected

File `AeadReplayDemo.java`:

```java
import java.util.*;
import java.nio.*;
import java.nio.charset.StandardCharsets;
import java.security.SecureRandom;
import javax.crypto.*;
import javax.crypto.spec.GCMParameterSpec;

public class AeadReplayDemo {
    static byte[] aad(long sequence, String account) {
        byte[] accountBytes =
                account.getBytes(StandardCharsets.UTF_8);
        return ByteBuffer.allocate(
                        Long.BYTES + accountBytes.length)
                .putLong(sequence)
                .put(accountBytes)
                .array();
    }

    static byte[] seal(
            SecretKey key, byte[] nonce,
            byte[] associated, byte[] plaintext)
            throws Exception {
        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.ENCRYPT_MODE, key,
                new GCMParameterSpec(128, nonce));
        cipher.updateAAD(associated);
        return cipher.doFinal(plaintext);
    }

    static byte[] open(
            SecretKey key, byte[] nonce,
            byte[] associated, byte[] sealed)
            throws Exception {
        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.DECRYPT_MODE, key,
                new GCMParameterSpec(128, nonce));
        cipher.updateAAD(associated);
        return cipher.doFinal(sealed);
    }

    public static void main(String[] args) throws Exception {
        KeyGenerator generator = KeyGenerator.getInstance("AES");
        generator.init(128);
        SecretKey key = generator.generateKey();

        byte[] nonce = new byte[12];
        new SecureRandom().nextBytes(nonce);

        long sequence = 7;
        String account = "acct-12";

        byte[] sealed = seal(
                key, nonce, aad(sequence, account),
                "transfer=100".getBytes(StandardCharsets.UTF_8));

        Set<Long> acceptedSequences = new HashSet<>();

        byte[] first =
                open(key, nonce, aad(sequence, account), sealed);
        boolean firstAccepted = acceptedSequences.add(sequence);

        byte[] replay =
                open(key, nonce, aad(sequence, account), sealed);
        boolean replayAccepted = acceptedSequences.add(sequence);

        System.out.println("first tag valid=" + (first != null));
        System.out.println("first sequence accepted=" + firstAccepted);
        System.out.println("replayed tag still valid=" + (replay != null));
        System.out.println("replayed sequence accepted=" + replayAccepted);

        try {
            open(key, nonce, aad(sequence + 1, account), sealed);
            System.out.println("changed sequence accepted=true");
        } catch (AEADBadTagException ex) {
            System.out.println("changed sequence rejected=true");
        }
    }
}
```

```bash
javac -encoding UTF-8 AeadReplayDemo.java
java AeadReplayDemo
```

```text
first tag valid=true
first sequence accepted=true
replayed tag still valid=true
replayed sequence accepted=false
changed sequence rejected=true
```

The original envelope has a valid tag and sequence 7 is accepted the first time. Re-sending the exact envelope still passes tag validation because the data was not altered; the replay store recognizes sequence 7 was already used and rejects the second attempt. If an attacker changes sequence to 8 while keeping the old tag, AAD differs so verification fails.

`HashSet` only illustrates single-process logic. Real applications need a durable/atomic replay store suited to distributed systems; do not let each server node maintain an isolated unsynchronized set.

## 23. Error Handling: Fail Closed with Zero Side Effects

When authentication fails:
1. Do not use unauthenticated plaintext or metadata.
2. Do not update databases, balances, permissions, payment statuses, or files.
3. Do not automatically strip the tag and decrypt in an unauthenticated mode.
4. Do not try multiple keys/algorithms arbitrarily until one "yields readable text."
5. Do not return partial plaintext received before verification completed.
6. Log minimal event info: sanitized record ID, key version, internal error category, correlation ID.
7. Return a generic API-appropriate error; avoid leaking details that enable an oracle.
8. Apply rate limiting where verification endpoints may face brute-force/DoS.
9. Have procedures for key rotation and handling data encrypted under older key versions.
10. Never log keys, sensitive tags, or plaintext.

**Fail closed** means when validity cannot be proven, the application does not proceed as if the data were valid. Never catch an exception and return `new byte[0]` or a default object; that turns an authentication failure into a false business success.
## 24. Avoiding Unauthenticated Encryption Modes

Legacy systems may use `AES/CBC/PKCS5Padding` for encryption. CBC **does not automatically provide an authentication tag**. If data is modified, decryption can yield altered bytes or padding errors; padding errors are not a reliable MAC.

For new code:
- Prefer AEAD such as **AES-GCM** or an AEAD algorithm supported by the platform/policy.
- Never use AES-ECB for application data.
- Never build tags using unkeyed hashes.
- If legacy CBC compatibility is mandatory, you need a properly designed Encrypt-then-MAC protocol with separate keys, MAC verification before decryption, and security review.
- Never implement GCM, GHASH, Poly1305, or constant-time primitives manually in ordinary Java code.

Current JDKs also support `ChaCha20-Poly1305` on supporting providers/platforms (Java 11+); for Java 8 environments, AES-GCM is the familiar JCA choice. Confirm algorithms/providers on the target runtime and comply with organizational policy/FIPS.

## 25. Key Management: A Valid Tag Depends on the Right Key

Key management is often harder than calling `Cipher`:
- Generate keys with `KeyGenerator` or KMS; never use password text directly as an AES key.
- Store keys in a protected KMS/HSM/KeyStore or secret manager.
- Never hard-code keys in source code, container images, logs, repositories, or client apps.
- Include key ID/version to decrypt old data after rotation.
- Restrict which services/accounts are authorized to use each key.
- Separate encryption, MAC, signing, and other purpose keys.
- Plan for rotation, revocation, and key compromise response.
- Do not regenerate keys on every process startup if older data must remain readable.
- Do not serialize `SecretKey` objects arbitrarily for network transmission.
- Use `SecureRandom` for random material per policy.

Example generating an AES key for tests:

```java
KeyGenerator generator = KeyGenerator.getInstance("AES");
generator.init(128);
SecretKey key = generator.generateKey();
```

This demos in-memory key generation; production needs secure key persistence/rotation. `KeyGenerator` lets you specify key size explicitly instead of relying on provider defaults. Never print `key.getEncoded()` to logs.

## 26. Distinguishing Authentication Tags, HMAC, and Digital Signatures

| Characteristic | AES-GCM Tag | HMAC-SHA-256 | Ed25519 Signature |
| --- | --- | --- | --- |
| Key | Shared symmetric key | Shared symmetric key | Private key signs, public key verifies |
| Encrypts plaintext | Yes | No | No |
| Integrity authentication | Yes | Yes | Yes |
| Can a verifier forge a new tag? | Yes if holding shared key | Yes if holding shared key | No if holding only public key |
| Best suited for | Data needing secrecy + integrity | Readable messages + integrity | Artifacts/messages needing signer identity |
| Built-in replay protection? | No | No | No |

Digital signatures only prove the signer possesses the corresponding private key; the application still needs to determine which public key is trusted for which artifact/identity and check certificates/validity or trust registries per policy.

## 27. Where Can Tampered Data Come From?

Not every tag failure comes from a hacker. Real-world sources include: bit rot/storage errors; files truncated during upload/download; gateways modifying contents; mixing up nonces/tags across records; using the wrong key version after rotation; constructing AAD from mismatched metadata; serialization differences in charset/field order; race conditions; intentional attacker tampering; or replaying old messages.

Investigation steps:
1. Check envelope length/version.
2. Confirm key ID/version and permission lookup.
3. Compare AAD reconstructed from the same trusted context.
4. Check whether the nonce was stored with exact bytes and not truncated.
5. Check whether payload/tag was truncated in transport.
6. Determine whether the record was replayed or fetched by mistake.
7. Record provider/JDK version and algorithm name.
8. Never log keys, raw plaintext, or full sensitive payloads.

If many records fail tag verification simultaneously after a deployment, check key rotation/serialization/config before concluding an attack occurred.

## 28. Authentication Does Not Replace Authorization

A valid tag only confirms the data matches the key used. It does not automatically prove the sender is permitted to perform the action, the current user owns the account, roles are still active, the transaction has not already been processed, a token is unexpired/unrevoked, or the data matches database state.

After tag validation passes, the application must still verify authorization, expiry/issuer/audience/purpose (if the payload is a token), replay state, idempotency, and business invariants.

**Authenticated bytes do not automatically become an authorized action.** Do not let a message with a valid tag bypass business permission checks.

## 29. Sizes, Tag Truncation, and Input Bounds

Before decrypting, validate that the envelope has at least nonce + tag; ciphertext does not exceed limits; version/key ID belong to the supported set; tag length is right; AAD fields have valid lengths; request bodies are byte-bounded; and failed verification counts plus per-request CPU/memory are controlled.

For GCM, the demos use a **128-bit tag**. Do not truncate the tag to shrink payloads; short tags weaken forgery resistance and face standard restrictions. For HMAC-SHA-256, the examples use the full **32-byte** tag.

Do not wait until after reading a giant payload into memory to check the tag. Enforce encoded size, decoded size, and timeout limits at the transport layer.

## 30. Thread Safety and Lifecycle of `Cipher`/`Mac`/`Signature`

`Cipher`, `Mac`, and `Signature` are stateful objects: `init`, `update`, and `doFinal`/`verify` mutate internal state. **Do not share the same instance across concurrent requests/threads** without a clearly designed ownership/synchronization mechanism.

- Create a new `Cipher` per operation or use pooling with proper ownership/reset.
- Call `init` again with the right key/nonce/parameters for that operation.
- Supply AAD before ciphertext.
- Never reuse a GCM key+nonce pair.
- Never store a mutable `Cipher` object in a static singleton for concurrent use.
- Never share a single `Mac` or `Signature` instance across concurrent requests.

A `Cipher` object resetting after `doFinal` does not mean you are permitted to reuse the same nonce/key for the next GCM encryption.

## 31. Tampering Tests: Cases to Include

A test suite should cover plaintext round trip; flipping a bit in ciphertext; tampering with the tag; tampering with the nonce/IV; modifying AAD/record ID; using the wrong key/key version; truncating the envelope; appending invalid bytes; wrong version/key ID; replaying a valid envelope; empty/wrong-length tags; verifying plaintext is not processed on failure; verifying failures leave database/state unchanged; key rotation; and concurrent requests.

Tampering tests should assert **rejection**, without hardcoding specific ciphertexts/tags since keys and nonces may vary. Assert output booleans/expected exception types and verify zero side effects.

## 32. Java 8 and Current JDKs

| API / Capability | Java 8 | Modern JDK |
| --- | --- | --- |
| `Cipher` / AES-GCM in Oracle JCA | Available | Available |
| `GCMParameterSpec` | Available (Java 7+) | Available |
| `AEADBadTagException` | Available (Java 7+) | Available |
| `Mac` / HmacSHA256 | Available | Available |
| `MessageDigest.isEqual` | Available | Available |
| `Signature` | Available | Available |
| `SecureRandom` / `KeyGenerator` | Available | Available |
| Built-in JDK Ed25519 | No | Available since Java 15 |
| Built-in JDK ChaCha20-Poly1305 | No | Available since Java 11 |

The core APIs for checking authentication tags/HMACs **are not deprecated** and are available on Java 8. The Ed25519 example is marked JDK 15+; do not place it in source code compiled for Java 8 unless a compatible provider is present.

Providers and policies can affect algorithm availability, key sizes, and compliance. Verify your system's real runtime/provider; do not assume every Java distribution installs the same providers or supports every transformation beyond mandatory ones.

## 33. Code Review Checklist

**Algorithm:** need confidentiality, integrity, or both? Chose AEAD/HMAC/signature fitting the threat model? Avoided unkeyed hashes for authentication?

**AEAD:** explicit AES-GCM/AEAD? Right tag/nonce lengths? Unique nonce per key even across multi-node/restarts? AAD before ciphertext? Canonical AAD? Tag verified before processing plaintext? Tag failures cause zero side effects?

**HMAC/Signatures:** HMAC key secret and purpose-separated? Full tag length, compared via `MessageDigest.isEqual`? Verifying public key trusted? Algorithm/provider matches runtime? Malformed signatures/invalid tags rejected?

**Application:** envelope has version/key ID/bounds? Key rotation/revocation/storage clear? Replay protection/idempotency designed? Authorization/business validation still run post-verification? Logs contain no secrets/tags/plaintext? Tests for tampering/truncation/wrong key/AAD/nonce/replay? No mutable `Cipher`/`Mac`/`Signature` shared across threads?

## 34. Self-Check Questions

**1. What is an authentication tag used for?** Verifying data integrity and authenticity under the chosen key/algorithm.

**2. What properties does AES-GCM provide?** Plaintext encryption plus ciphertext and AAD authentication.

**3. Is AAD encrypted?** No; it is authenticated while remaining public.

**4. How many bytes long is a 128-bit GCM tag?** 16 bytes.

**5. How many bytes long is a 96-bit GCM nonce?** 12 bytes.

**6. Can you reuse the same key+nonce for two GCM encryptions?** No; nonces must be unique per key.

**7. When must `updateAAD` be called?** After `init` and before starting to process ciphertext.

**8. Which exception does Java throw when a GCM tag is invalid?** `AEADBadTagException`.

**9. Should plaintext be processed before `doFinal` verifies the tag?** No; intermediate output is unauthenticated.

**10. Does HMAC encrypt the message?** No; HMAC only authenticates using a shared secret.

**11. Can `SHA-256(message)` replace HMAC?** No; an attacker can recompute the hash after altering the message.

**12. Which API compares HMAC tags?** `MessageDigest.isEqual(expected, supplied)` after length validation.

**13. How do digital signatures differ from HMAC?** A private key signs and a public key verifies; someone holding only the public key cannot forge new signatures.

**14. Does a valid tag prevent replay?** No; sequence numbers, request IDs, replay stores, or idempotency are needed.

**15. Does a valid tag prove a user is authorized to pay?** No; authorization and business rules are separate steps.

**16. Does a nonce need to be kept secret?** No; uniqueness is the critical requirement.

**17. Should one `Cipher` object be shared across threads?** Do not share stateful instances across concurrent operations.

**18. Is Ed25519 built into Java 8?** No; built into the JDK starting with Java 15.

**19. How long is a full HMAC-SHA-256 tag?** 32 bytes.

**20. If a tag fails, should you return empty plaintext and continue?** No; reject and create no side effects.

## 35. Summary

- **AES-GCM is AEAD**: provides confidentiality and tag-based authentication of ciphertext/AAD.
- **`Cipher.doFinal` verifies the tag on decryption**; authentication failure yields `AEADBadTagException`.
- **AAD is not secret but is integrity-protected**; use it to bind version, record ID, tenant, and metadata.
- **GCM nonces must be unique per key**; 96-bit nonces and 128-bit tags are standard configurations. Random nonces still require collision-risk/usage-limit management.
- **Never use plaintext before tag verification succeeds**; fail closed with zero side effects.
- **HMAC-SHA-256** authenticates messages via a shared secret without encrypting; compare tags with `MessageDigest.isEqual`.
- **Digital signatures** use private/public keys; public keys must be validated per trust policy.
- A valid tag **does not prevent replay, grant authorization, or prove user identity** unless the key/trust model binds that identity.
- Key management, nonces, versioning, replay state, bounds, logging, and rotation matter as much as crypto API calls.
- AES-GCM, HMAC, `MessageDigest.isEqual`, and `Signature` remain current; Ed25519/ChaCha20-Poly1305 require newer JDKs.

### Official Documentation and Standards

- [Oracle Java SE 26 — Cipher](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/javax/crypto/Cipher.html): AEAD, AAD ordering, tag append/verify, and `AEADBadTagException`.
- [Oracle Java SE 8 — Cipher](https://docs.oracle.com/javase/8/docs/api/javax/crypto/Cipher.html): JCA AEAD/GCM, IV uniqueness, and `updateAAD`.
- [Oracle Java SE 8 — GCMParameterSpec](https://docs.oracle.com/javase/8/docs/api/javax/crypto/spec/GCMParameterSpec.html): IV and tag length in bits.
- [Oracle Java SE 26 — AEADBadTagException](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/javax/crypto/AEADBadTagException.html): exception when AEAD tag verification fails.
- [Oracle Java SE 26 — Mac](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/javax/crypto/Mac.html): HMAC, `init`, `doFinal`, and supported algorithms.
- [Oracle Java SE 26 — MessageDigest](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/security/MessageDigest.html): `isEqual`.
- [Oracle Java SE 26 — Signature](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/security/Signature.html): signing and verifying digital signatures.
- [NIST SP 800-38D — GCM and GMAC](https://csrc.nist.gov/pubs/sp/800/38/d/final): GCM, tag verification, and IV uniqueness; NIST notes the publication is under revision.
- [RFC 5116 — Authenticated Encryption](https://www.rfc-editor.org/rfc/rfc5116.html): AEAD inputs, AAD, and nonce uniqueness.
- [RFC 9771 — Properties of AEAD Algorithms](https://www.rfc-editor.org/rfc/rfc9771.html): current authenticated encryption properties.
- [RFC 2104 — HMAC](https://www.rfc-editor.org/rfc/rfc2104.html): hash- and shared-secret-based HMAC.
