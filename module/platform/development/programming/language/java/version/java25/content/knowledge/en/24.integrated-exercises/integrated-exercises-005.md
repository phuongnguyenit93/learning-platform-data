# Deriving Keys for Multiple Purposes Using KDF and Verifying with Test Vectors

## Lesson Objectives

A security protocol often needs multiple keys from the same root secret: a data encryption key, an authentication key, keys per transmission direction, or keys per session. Using one secret directly for multiple purposes couples components together and can break the security assumptions of the algorithms. A **Key Derivation Function (KDF)** derives context-independent subkeys from input keying material (IKM).

Starting in JDK 25, Java provides a stable KDF API under **JEP 510 — Key Derivation Function API**. The API resides in module `java.base`, package `javax.crypto`, and supports HKDF per RFC 5869 via the standard algorithms `HKDF-SHA256`, `HKDF-SHA384`, and `HKDF-SHA512`.

The lesson **Deriving Keys for Multiple Purposes Using KDF and Verifying with Test Vectors** belongs to the **Integrated Exercises** chapter of the **JAVA_VERSION_JAVA25** module. It builds a complete practical workflow: receiving a shared secret from an authenticated key agreement, deriving per-purpose subkeys using `info` labels, and verifying the implementation against public RFC 5869 test vectors.

After this lesson, you can:

1. Distinguish KDF, hash, MAC, encryption, and password-based KDF.
2. Explain the two phases HKDF-Extract and HKDF-Expand.
3. Use `KDF` and `HKDFParameterSpec` in JDK 25 without enabling preview.
4. Derive multiple keys from the same IKM using distinct `info` labels for purpose separation.
5. Choose an output algorithm and length matching AES or HMAC.
6. Distinguish the roles of salt, IKM, PRK, and info.
7. Verify PRK/OKM against RFC 5869 test vectors.
8. Handle providers, non-extractable keys, and thread-safety limits.
9. Avoid applying HKDF directly to low-entropy passwords.
10. Design tests, error checks, and key-material protection procedures.

> **Current status:** JDK 24 introduced the KDF API as a preview feature under JEP 478. In JDK 25, JEP 510 made the API a stable feature. Examples in this lesson use JDK 25 or later and do not require `--enable-preview`. Do not adopt JDK 24 preview configurations for new projects.

## 1. Problem: One Root Secret, Multiple Purposes

Suppose two peers have completed a key agreement such as ECDH and obtained the same shared secret. The protocol needs:

- An AES-256-GCM key for data sent from client to server.
- A different AES-256-GCM key for data sent from server to client.
- A separate HMAC-SHA-256 key for an audit stream defined by the protocol.
- Re-derivation of the exact same keys whenever both sides have the same shared secret, salt, and context.

You should not use the raw shared secret directly as the AES key, the HMAC key, and the key for both directions. Instead, use a KDF to derive subkeys bound to distinct contexts:

~~~mermaid
flowchart TD
    A["Shared secret from key agreement"] --> B["HKDF-Extract<br/>salt + IKM"]
    B --> C["PRK"]
    C --> D["HKDF-Expand<br/>info: AES-GCM / client-to-server"]
    C --> E["HKDF-Expand<br/>info: AES-GCM / server-to-client"]
    C --> F["HKDF-Expand<br/>info: HMAC / audit"]
    D --> G["Kc2s"]
    E --> H["Ks2c"]
    F --> I["Kaudit"]
~~~

The subkeys originate from the same IKM but are bound to different purposes. Any change to `info` produces a different derived output by HKDF design.

**Domain separation** is the core principle. The `info` label should fully describe the protocol, version, algorithm, role, and direction when those attributes affect key usage.

## 2. What Does a KDF Do and Not Do?

A KDF takes keying material along with additional parameters to produce new keying material with the required structure and length.

| Component | Role |
|---|---|
| IKM | Input secret, e.g. shared secret from key agreement |
| Salt | Supplemental value for the Extract step; usually does not need to be secret |
| PRK | Pseudorandom key produced in the Extract step |
| Info | Public application/purpose-specific context for the Expand step |
| OKM | Output keying material produced in the Expand step |

A KDF is not:

- **A hash:** plain hashes have no key and do not replace a key derivation workflow.
- **A MAC:** a MAC authenticates data using a key; a KDF produces keys.
- **Encryption:** a KDF does not encrypt or decrypt payloads.
- **A random generator:** a KDF does not create fresh entropy on its own; output quality depends on IKM and algorithm assumptions.
- **Slow password hashing/KDF:** HKDF is not designed to resist brute-force attacks against weak passwords.

If IKM has low entropy, HKDF does not turn it into a strong secret. Do not take a user password and feed it directly into HKDF to derive an AES key.

## 3. HKDF Per RFC 5869

HKDF is an HMAC-based Extract-and-Expand Key Derivation Function. It divides the process into two steps.

### 3.1. Extract

\[
PRK = \operatorname{HMAC}(salt, IKM)
\]

Extract concentrates the entropy of IKM into a pseudorandom key whose length equals the hash output:

- HKDF-SHA256 produces a 32-byte PRK.
- HKDF-SHA384 produces a 48-byte PRK.
- HKDF-SHA512 produces a 64-byte PRK.

Salt is usually random or pseudorandom data and may be public. If a protocol does not supply a salt, RFC 5869 specifies using a string of zero bytes of length HashLen.

Salt does not replace IKM and is not a password. Knowing the salt is not enough to reconstruct the key without the IKM.

### 3.2. Expand

Expand uses PRK, context `info`, and desired length to produce OKM:

\[
OKM = HKDF\text{-}Expand(PRK, info, L)
\]

`info` may include:

- Protocol name and version.
- Purpose of the key.
- Target algorithm and key length.
- Client/server role.
- Direction (client-to-server or server-to-client).
- Session identifier or transcript hash.
- Context encoded in an unambiguous format.

With the same PRK but different `info`, outputs are separated by context. Never reuse the same label for two different purposes.

### 3.3. Output Length Limit

RFC 5869 limits:

\[
L \le 255 \times HashLen
\]

For HKDF-SHA256:

\[
L_{max} = 255 \times 32 = 8160\ bytes
\]

This is a protocol limit of HKDF, not a suggestion that applications should generate kilobytes of key material. An AES-128 key typically needs 16 bytes; AES-256 needs 32 bytes; HMAC-SHA-256 commonly uses 32 bytes of keying material in this example.

## 4. Separating Purposes with `info`

If deriving three keys from the same IKM, each key must have a distinct label.

Example:

| Key | Sample `info` label | Output |
|---|---|---|
| Client to server | `orders/v1/aes-256-gcm/client-to-server` | 32-byte AES |
| Server to client | `orders/v1/aes-256-gcm/server-to-client` | 32-byte AES |
| Audit MAC | `orders/v1/hmac-sha-256/audit` | 32-byte HmacSHA256 |

These labels are only examples for a custom application-designed protocol. If using TLS, HPKE, or another standard protocol, you must use the exact label construction specified by that protocol; do not substitute arbitrary labels.

### 4.1. Context Must Be Encoded Unambiguously

Do not concatenate arbitrary fields without boundaries:

~~~text
protocol + version + role + session
~~~

If fields do not have fixed lengths or defined delimiters, two different sets of values could concatenate into the same byte sequence.

One illustrative approach is encoding each field with a length prefix:

~~~java
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;

static byte[] encodeInfo(String purpose, byte[] context) {
    byte[] label = purpose.getBytes(StandardCharsets.UTF_8);

    return ByteBuffer.allocate(
                    Integer.BYTES + label.length
                    + Integer.BYTES + context.length)
            .putInt(label.length)
            .put(label)
            .putInt(context.length)
            .put(context)
            .array();
}
~~~

This format uses 32-bit big-endian integers for lengths, which is `ByteBuffer`'s default. Both peers must agree on the exact encoding. In production, bound field sizes and use the encoding defined by your protocol.

### 4.2. Do Not Put Secrets in `info`

`info` is usually public context, not a place to store secrets. There is no need to hide labels. The purpose of `info` is to bind the output to a specific context so keys are not misused across purposes.

If context contains a transcript hash or session ID, that value must be generated and authenticated per protocol. A KDF does not verify the authenticity of `info` on its own.

## 5. Stable KDF API in JDK 25

JDK 25 provides:

- `javax.crypto.KDF`: obtains a KDF instance and derives keys/data.
- `javax.crypto.KDFParameters`: initialization parameter group for a KDF.
- `javax.crypto.spec.HKDFParameterSpec`: describes Extract, Expand, or Extract-then-Expand for HKDF.

Standard HKDF algorithm names:

| Name | Hash | HashLen |
|---|---|---:|
| `HKDF-SHA256` | HMAC-SHA-256 | 32 bytes |
| `HKDF-SHA384` | HMAC-SHA-384 | 48 bytes |
| `HKDF-SHA512` | HMAC-SHA-512 | 64 bytes |

Oracle JDK 25 provides these implementations in SunJCE. Other providers may support a different set of algorithms; verify the actual provider in your deployment.

### 5.1. Instantiating KDF

~~~java
import javax.crypto.KDF;

KDF hkdf = KDF.getInstance("HKDF-SHA256");
~~~

`getInstance` selects an implementation via a JCA provider. If no provider supports the algorithm, `NoSuchAlgorithmException` is thrown.

### 5.2. Specifying Extract-then-Expand

~~~java
import javax.crypto.spec.HKDFParameterSpec;

var parameters = HKDFParameterSpec.ofExtract()
        .addIKM(sharedSecret)
        .addSalt(salt)
        .thenExpand(info, 32);
~~~

The builder allows adding multiple IKM or salt pieces. With HKDF, pieces are processed in the order added as if concatenated. The builder is not thread-safe; create a new builder for each derivation.

### 5.3. `deriveKey` and `deriveData`

`deriveKey` returns a `SecretKey` for the target algorithm:

~~~java
SecretKey aesKey = hkdf.deriveKey("AES", parameters);
~~~

`deriveData` returns a raw byte array:

~~~java
byte[] outputKeyMaterial = hkdf.deriveData(parameters);
~~~

In real applications, prefer `deriveKey` to keep keys as `SecretKey` objects and pass them directly to `Cipher` or `Mac`. Use `deriveData` when raw bytes are required by contract, such as verifying RFC test vectors or when a protocol requires byte-array keying material.

If a key is held in hardware and is non-extractable, `deriveData` may throw `UnsupportedOperationException`. Use `deriveKey` when the provider can return a suitable key object.

## 6. Deriving Multiple Keys from the Same Shared Secret

The following example illustrates creating AES keys for two transmission directions and an HMAC key for a separate purpose. It assumes `sharedSecret` was obtained from an authenticated key agreement; the key agreement itself is outside the example.

~~~java
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import javax.crypto.KDF;
import javax.crypto.SecretKey;
import javax.crypto.spec.HKDFParameterSpec;

public final class SessionKeys {

    private static byte[] encodeInfo(
            String purpose,
            byte[] sessionContext) {

        byte[] label = purpose.getBytes(StandardCharsets.UTF_8);

        return ByteBuffer.allocate(
                        Integer.BYTES + label.length
                        + Integer.BYTES + sessionContext.length)
                .putInt(label.length)
                .put(label)
                .putInt(sessionContext.length)
                .put(sessionContext)
                .array();
    }

    private static SecretKey derive(
            byte[] sharedSecret,
            byte[] salt,
            byte[] sessionContext,
            String purpose,
            String keyAlgorithm,
            int keyLength) throws GeneralSecurityException {

        byte[] info = encodeInfo(purpose, sessionContext);

        var spec = HKDFParameterSpec.ofExtract()
                .addIKM(sharedSecret)
                .addSalt(salt)
                .thenExpand(info, keyLength);

        // Create a dedicated KDF for this derivation.
        KDF hkdf = KDF.getInstance("HKDF-SHA256");

        return hkdf.deriveKey(keyAlgorithm, spec);
    }

    public static void main(String[] args)
            throws GeneralSecurityException {

        byte[] sharedSecret = obtainSharedSecretFromKeyAgreement();
        byte[] salt = obtainPublicHandshakeSalt();
        byte[] transcriptHash = obtainAuthenticatedTranscriptHash();

        SecretKey clientToServer = derive(
                sharedSecret,
                salt,
                transcriptHash,
                "orders/v1/aes-256-gcm/client-to-server",
                "AES",
                32
        );

        SecretKey serverToClient = derive(
                sharedSecret,
                salt,
                transcriptHash,
                "orders/v1/aes-256-gcm/server-to-client",
                "AES",
                32
        );

        SecretKey auditMac = derive(
                sharedSecret,
                salt,
                transcriptHash,
                "orders/v1/hmac-sha-256/audit",
                "HmacSHA256",
                32
        );

        // Pass SecretKey directly to Cipher/Mac.
        // Do not print keys or call getEncoded() in production flows.
    }

    private static byte[] obtainSharedSecretFromKeyAgreement() {
        throw new UnsupportedOperationException("Thay bằng key agreement của giao thức");
    }

    private static byte[] obtainPublicHandshakeSalt() {
        throw new UnsupportedOperationException("Thay bằng salt của giao thức");
    }

    private static byte[] obtainAuthenticatedTranscriptHash() {
        throw new UnsupportedOperationException("Thay bằng context của giao thức");
    }
}
~~~

The `obtain...` methods are placeholders, not JDK APIs. Replace them with data from an authenticated handshake. Do not use hardcoded example values as production secrets.

### 6.1. Using the AES-GCM Key

~~~java
import javax.crypto.Cipher;
import javax.crypto.spec.GCMParameterSpec;

Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
cipher.init(
        Cipher.ENCRYPT_MODE,
        clientToServer,
        new GCMParameterSpec(128, nonce)
);

byte[] ciphertextAndTag = cipher.doFinal(plaintext);
~~~

GCM nonces must obey protocol rules and must never be reused with the same key. A KDF does not manage nonces itself, and deriving a new key does not replace a safe nonce mechanism.

### 6.2. Using the HMAC Key

~~~java
import javax.crypto.Mac;

Mac mac = Mac.getInstance("HmacSHA256");
mac.init(auditMac);

byte[] tag = mac.doFinal(auditRecord);
~~~

The HMAC example is a separate purpose for an audit subsystem. If a payload already uses AES-GCM, do not manually add an HMAC over the same payload unless required by a carefully designed and analyzed protocol. AEAD already provides both confidentiality and integrity.

### 6.3. Why Not Slice One Long Key into Segments?

You should not derive one long byte string and slice it manually into pieces without protocol design. Using HKDF Expand with a distinct `info` per purpose makes domain separation explicit and allows test vectors and labels to be reviewed independently.

If a standard protocol defines a specific expand scheme, follow that specification verbatim. Do not alter labels, field ordering, or lengths for application convenience.

## 7. Salt, `info`, and IKM: Choosing Correctly

| Parameter | Must be secret? | How to choose |
|---|---|---|
| IKM | Yes | High-entropy shared secret from key agreement or protected key-material source |
| Salt | Usually no | Random/pseudorandom value matching protocol; both peers use the same value |
| Info | No | Public, structured context, unique per purpose and version |
| Output length | No | Exact length required by the target algorithm |

### 7.1. IKM Must Have Cryptographic Quality

Suitable examples:

- Shared secret from authenticated ECDH/DH.
- Random secret key with sufficient entropy.
- Keying material supplied by an HSM or provider supporting non-extractable keys.

Do not use:

- User ID.
- Plain Session ID.
- Timestamp.
- Public UUID.
- User password without passing through a password KDF.
- Hash of public data.

Such values may appear in context, but cannot substitute for a secret, high-entropy IKM.

### 7.2. Salt Is Not a Password or Encryption Key

Salt can be transmitted publicly alongside the handshake or stored with metadata. Its role is to parameterize Extract, not to encrypt IKM.

If the protocol requires a random salt, generate it with `SecureRandom` and send it to both peers. Do not generate independent salts on each side if they need to derive the same keys.

### 7.3. `info` Must Separate Purposes Clearly

Use labels with version and purpose. Examples:

- `product-x/v1/aes-256-gcm/c2s`
- `product-x/v1/aes-256-gcm/s2c`
- `product-x/v1/hmac-sha-256/audit`

Do not use generic labels like `key`, `secret`, or `session` across all outputs. When changing protocol versions or algorithms, use a new label/version per design.

## 8. Separating Extract and Expand into Two Phases

Normally, `thenExpand` performs both Extract and Expand in one call. When you need to retain the PRK or separate phases per protocol, the API also supports Extract-only and Expand-only.

### 8.1. Extract-only

~~~java
var extractSpec = HKDFParameterSpec.ofExtract()
        .addIKM(sharedSecret)
        .addSalt(salt)
        .extractOnly();

SecretKey prk = KDF.getInstance("HKDF-SHA256")
        .deriveKey("HmacSHA256", extractSpec);
~~~

PRK is intermediate keying material. Do not use PRK directly for application encryption/MAC if the protocol specifies Expand. Typically, PRK serves only as input to Expand operations.

### 8.2. Expand-only

~~~java
var expandSpec = HKDFParameterSpec.expandOnly(
        prk,
        info,
        32
);

SecretKey aesKey = KDF.getInstance("HKDF-SHA256")
        .deriveKey("AES", expandSpec);
~~~

Expand-only fits when PRK was already generated in an earlier phase or supplied by a well-defined protocol. You must protect PRK as a secret capable of generating all child keys.

### 8.3. Do Not Store PRK Unless Needed

If the application only needs subkeys within a single session, use Extract-then-Expand and do not retain PRK longer than necessary. If the protocol requires reusing PRK, manage its lifecycle, access control, persistence, and rotation according to your threat model.

## 9. Verifying with RFC 5869 Test Case 1

You should not validate a KDF merely by running it twice and seeing identical results. A buggy yet deterministic implementation still produces the same output every run. Use public test vectors with known inputs and outputs.

RFC 5869 Appendix A.1 specifies the HKDF-SHA256 vector:

| Component | Value |
|---|---|
| Hash | SHA-256 |
| IKM | Byte `0x0b` repeated 22 times |
| Salt | `000102030405060708090a0b0c` |
| Info | `f0f1f2f3f4f5f6f7f8f9` |
| L | 42 bytes |
| PRK | `077709362c2e32df0ddc3f0dc47bba63 90b6c73bb50f9c3122ec844ad7c2b3e5` |
| OKM | `3cb25f25faacd57a90434f64d0362f2a 2d2d0a90cf1a5a4c5db02d56ecc4c5bf 34007208d5b887185865` |

### 9.1. Code Checking PRK and OKM

~~~java
import java.security.MessageDigest;
import java.util.HexFormat;
import javax.crypto.KDF;
import javax.crypto.spec.HKDFParameterSpec;

public final class HkdfRfc5869Vector1 {

    private static final HexFormat HEX = HexFormat.of();

    private static void assertHex(
            String expectedHex,
            byte[] actual,
            String name) {

        byte[] expected = HEX.parseHex(expectedHex);

        if (!MessageDigest.isEqual(expected, actual)) {
            throw new AssertionError(name + " does not match RFC 5869");
        }
    }

    public static void main(String[] args) throws Exception {
        byte[] ikm = HEX.parseHex("0b".repeat(22));
        byte[] salt = HEX.parseHex(
                "000102030405060708090a0b0c");
        byte[] info = HEX.parseHex(
                "f0f1f2f3f4f5f6f7f8f9");

        KDF hkdf = KDF.getInstance("HKDF-SHA256");

        byte[] actualPrk = hkdf.deriveData(
                HKDFParameterSpec.ofExtract()
                        .addIKM(ikm)
                        .addSalt(salt)
                        .extractOnly()
        );

        assertHex(
                "077709362c2e32df0ddc3f0dc47bba63"
              + "90b6c73bb50f9c3122ec844ad7c2b3e5",
                actualPrk,
                "PRK"
        );

        byte[] actualOkm = hkdf.deriveData(
                HKDFParameterSpec.ofExtract()
                        .addIKM(ikm)
                        .addSalt(salt)
                        .thenExpand(info, 42)
        );

        assertHex(
                "3cb25f25faacd57a90434f64d0362f2a"
              + "2d2d0a90cf1a5a4c5db02d56ecc4c5bf"
              + "34007208d5b887185865",
                actualOkm,
                "OKM"
        );

        System.out.println("RFC 5869 test case 1: PASS");
    }
}
~~~

This test separately verifies the Extract output and the Extract-then-Expand output. `MessageDigest.isEqual` is used to compare byte arrays; never print IKM, PRK, or OKM to logs.

### 9.2. Why Test Both PRK and OKM?

If you only test OKM, a bug in either Extract or Expand makes the result wrong, making it harder to pinpoint the stage. Checking PRK separately isolates the issue:

- Wrong PRK: check IKM, salt, hash algorithm, or Extract.
- Right PRK but wrong OKM: check info, output length, or Expand.
- Both match: the implementation conforms to the checked vector.

## 10. Verifying the Empty Salt and Empty `info` Case

RFC 5869 Appendix A.3 provides a SHA-256 vector with zero-length salt and info:

| Component | Value |
|---|---|
| Hash | SHA-256 |
| IKM | Byte `0x0b` repeated 22 times |
| Salt | Not provided; uses HashLen zero bytes |
| Info | Empty string |
| L | 42 bytes |
| PRK | `19ef24a32c717b167f33a91d6f648bdf 96596776afdb6377ac434c1c293ccb04` |
| OKM | `8da4e775a563c18f715f802a063c5a31 b8a11f5c5ee1879ec3454e5f3c738d2d 9d201395faa4b61a96c8` |

Code example:

~~~java
byte[] ikm = HexFormat.of().parseHex("0b".repeat(22));

KDF hkdf = KDF.getInstance("HKDF-SHA256");

byte[] prk = hkdf.deriveData(
        HKDFParameterSpec.ofExtract()
                .addIKM(ikm)
                .extractOnly()
);

byte[] okm = hkdf.deriveData(
        HKDFParameterSpec.ofExtract()
                .addIKM(ikm)
                .thenExpand(new byte[0], 42)
);
~~~

When `addSalt` is not called, the HKDF implementation applies the RFC default salt rule. `new byte[0]` represents an empty info in this example.

## 11. Testing Domain Separation

After verifying the implementation with RFC vectors, test your application's design rules.

~~~java
byte[] infoC2S = encodeInfo(
        "orders/v1/aes-256-gcm/client-to-server",
        transcriptHash
);

byte[] infoS2C = encodeInfo(
        "orders/v1/aes-256-gcm/server-to-client",
        transcriptHash
);

var c2sSpec = HKDFParameterSpec.ofExtract()
        .addIKM(sharedSecret)
        .addSalt(salt)
        .thenExpand(infoC2S, 32);

var s2cSpec = HKDFParameterSpec.ofExtract()
        .addIKM(sharedSecret)
        .addSalt(salt)
        .thenExpand(infoS2C, 32);
~~~

Given the same IKM and salt, two different labels produce two different key outputs. Tests should confirm:

- Two peers using the same protocol label derive the same key.
- Changing direction produces a different key.
- Changing protocol version produces a different key.
- Changing session context produces a different key.
- Two different purposes never share the same `info`.

Do not treat "the two keys are unequal" as sole proof of security. What matters is that the protocol defines labels and context properly, both peers encode identically, and test vectors validate the algorithm.

## 12. Selecting Providers and Working with Non-Extractable Keys

JCA allows multiple providers to supply KDFs. In Oracle JDK 25, SunJCE supports:

- `HKDF-SHA256`
- `HKDF-SHA384`
- `HKDF-SHA512`

SunPKCS11 also supports HKDF-SHA256/384/512 in JDK 25 when the PKCS#11 token and provider have matching implementations. Actual capability depends on the HSM/token, configuration, and provider.

### 12.1. Specifying a Provider

~~~java
Provider provider = Security.getProvider("SunJCE");

KDF hkdf = KDF.getInstance("HKDF-SHA256", provider);
~~~

In production, select the provider per deployment policy. Do not hardcode `SunJCE` if the system mandates an HSM/FIPS provider. Verify the algorithms and parameters supported by that provider.

### 12.2. Delayed Provider Selection

If no provider is specified, the JDK can delay provider selection until `deriveKey` or `deriveData` is called. This is useful when keying material resides in hardware and only one specific provider can use it.

If you call `getProviderName()` or `getParameters()` before derivation, a provider may be selected early based on algorithm/parameters alone without guaranteeing it can process the actual keying material. For non-extractable keys, let provider selection happen together with derivation or specify an already verified provider.

### 12.3. Passing a `SecretKey` Instead of Exporting Bytes

The builder supports:

~~~java
HKDFParameterSpec.ofExtract()
        .addIKM(secretKeyFromHsm)
        .addSalt(salt)
        .thenExpand(info, 32);
~~~

This allows passing a non-extractable key into the KDF if the provider supports it. Do not call `getEncoded()` to extract bytes from an HSM key just to pass it into another API if the provider can handle the key directly.

## 13. Thread-Safety and Object Lifecycle

The Java SE 25 API explicitly states that `KDF` is not thread-safe unless an implementation declares otherwise. `HKDFParameterSpec.Builder` is also not thread-safe.

Safe practices:

- Create a separate `KDF` instance per thread or per derivation.
- Do not share a builder across threads.
- Do not modify input byte arrays while derivation is in progress.
- Use `SecretKey` instead of raw bytes whenever possible.
- Do not store PRK/IKM in static fields or logs.
- Scope key objects to the session or protocol lifetime.
- Zero out application-owned byte arrays when feasible; understand that Java does not guarantee wiping all copies in the heap or provider.

Do not create a singleton `KDF` used concurrently across requests without synchronization.

## 14. Limits and Errors to Handle

| Situation | Behavior/exception to test |
|---|---|
| KDF name does not exist | `NoSuchAlgorithmException` |
| Provider lacks matching HKDF | `NoSuchAlgorithmException` |
| Invalid parameters | `InvalidAlgorithmParameterException` |
| Output length equals 0 | `IllegalArgumentException` when creating HKDF parameter spec |
| Output exceeds 255 × HashLen | Rejected by HKDF provider |
| PRK too short for Expand | Rejected by HKDF provider |
| `deriveData` on non-extractable output | May throw `UnsupportedOperationException` |
| Provider does not support the key material | Cannot perform derivation with that key |
| `KDF` instance shared concurrently | No thread-safety guarantee |
| Builder shared concurrently | Not thread-safe |

Do not catch generic `Exception` and ignore errors. Key derivation failures must fail the security operation safely; never proceed with a default or empty key.

## 15. HKDF Is Not a Password KDF

HKDF is meant for IKM that already has strong entropy, such as a shared secret from a key agreement. Human passwords have low entropy and are vulnerable to offline guessing.

If the input is a password, use a password-based KDF with an appropriate salt and work factor:

- `PBKDF2WithHmacSHA256` via `SecretKeyFactory` is a standard option built into the JDK.
- If policy requires memory-hard password hashing, use Argon2id/scrypt from an evaluated and maintained library/provider.
- Do not invent hash loops or repeat HKDF to substitute for a password KDF.

HKDF may be used **after** a password KDF if the protocol needs to derive purpose-separated keys from keying material already produced by the password KDF, but it does not replace the password-stretching step.

## 16. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using the same key for AES and HMAC | Breaks key separation | Derive separately with distinct `info` |
| Using the same `info` for both directions | Both sides can accidentally share the same key | Include role/direction in the label |
| Using user ID as IKM | Insufficient entropy | Use a cryptographic shared secret/key material |
| Using HKDF directly on passwords | Vulnerable to offline brute force | Use PBKDF2/Argon2id/scrypt appropriately |
| Omitting protocol version from `info` | Hard to isolate keys across versions | Include version and suite in context |
| Concatenating context without structure | Risk of ambiguous encoding | Use standard/length-prefixed encoding |
| Not verifying RFC test vectors | Extract/Expand may be implemented incorrectly | Test PRK and OKM against standard vectors |
| Testing only determinism | A buggy implementation can still repeat outputs | Compare against published standard outputs |
| Calling `deriveData` on non-extractable HSM keys | Cannot extract raw output bytes | Use `deriveKey` with an appropriate provider |
| Sharing `KDF`/builder across threads | Race conditions or undefined behavior | Create separate instances/builders |
| Logging keys or PRK | Secret exposure | Never log keying material |
| Reusing AES-GCM nonce with the same key | Severe loss of AEAD security | Use unique nonces per protocol |

## 17. Acceptance Test Matrix

| ID | Scenario | Expected outcome |
|---|---|---|
| K1 | RFC 5869 A.1 — verify SHA-256 PRK | Matches published 32-byte PRK |
| K2 | RFC 5869 A.1 — verify OKM | Matches published 42-byte output |
| K3 | RFC 5869 A.3 — empty salt/info | Matches published PRK and OKM |
| K4 | Same IKM, salt, info, length | Repeated derivation gives identical output |
| K5 | Change salt | Output changes |
| K6 | Change info | Output changes |
| K7 | Change purpose label | Key is not reused |
| K8 | Change direction client-to-server/server-to-client | Derives two distinct keys |
| K9 | AES output length 32 bytes | Yields valid AES `SecretKey` |
| K10 | HMAC-SHA256 output length 32 bytes | Yields valid HmacSHA256 `SecretKey` |
| K11 | Output length equals 0 | Rejected |
| K12 | Output length exceeds 255 × HashLen | Rejected |
| K13 | PRK shorter than HashLen in Expand-only | Rejected by provider |
| K14 | Provider lacks HKDF-SHA256 | Algorithm/provider error returned |
| K15 | IKM is a non-extractable `SecretKey` | Compatible provider handles it directly |
| K16 | `deriveData` on non-extractable output | `UnsupportedOperationException` handled |
| K17 | Using key with `Cipher` AES/GCM | Cipher initializes cleanly with valid key/nonce |
| K18 | Using key with `Mac` HmacSHA256 | Produces and verifies tags accurately |
| K19 | Per-thread `KDF` instance | No non-thread-safe state shared |
| K20 | HKDF fed a password directly | Design rejected in security review |

## 18. Integrated Exercise

Build a `SessionKeyDerivation` module for an internal data-transfer protocol. Two peers already hold a shared secret from key agreement and know the salt and handshake transcript hash.

Tasks:

1. Create a helper to encode `info` with a length-prefixed structure.
2. Derive an AES-256-GCM key for the client-to-server direction.
3. Derive a different AES-256-GCM key for the server-to-client direction.
4. Derive an HmacSHA256 key for a separate audit purpose specified by the protocol.
5. Keep outputs as `SecretKey`; never print or serialize keys.
6. Use the AES key with `Cipher.getInstance("AES/GCM/NoPadding")` and a unique nonce.
7. Use the HMAC key with `Mac.getInstance("HmacSHA256")`.
8. Verify RFC 5869 A.1 for both PRK and OKM.
9. Verify RFC 5869 A.3 for omitted salt and empty info.
10. Test domain separation by changing purpose, direction, and protocol version.
11. Test output lengths, provider failures, and non-extractable key behavior if an HSM environment is available.
12. Run matrix K1–K20 and record the provider and JDK build.
13. Review the threat model: IKM entropy, salt, context, nonce, key lifetime, and rotation.
14. Write a runbook for diagnosing mismatched derived keys between peers.

**Acceptance deliverables:** multi-key derivation source code, RFC vector tests, domain separation tests, K1–K20 results table, context encoding specification, provider test results, and key-material protection checklist.

## 19. Compiling and Running on JDK 25

The KDF API is a stable API in JDK 25; no preview flag is needed.

~~~bash
javac --release 25 -d out HkdfRfc5869Vector1.java
java -cp out HkdfRfc5869Vector1
~~~

Expected output:

~~~text
RFC 5869 test case 1: PASS
~~~

The `KDF` and `HKDFParameterSpec` classes belong to module `java.base`; standard classpath applications need no extra modules or external dependencies.

If building with Maven/Gradle, set compiler release to 25 or higher and run tests on the matching JDK. Do not add `--enable-preview` for the KDF API in JDK 25.

## 20. Pre-Production Security Checklist

- IKM comes from a secret source with strong entropy.
- HKDF is used only for suitable keying material, never directly on passwords.
- Salt is generated and shared properly per protocol.
- `info` has clear structure, version, purpose, algorithm, and direction.
- Labels are never reused across multiple purposes.
- `deriveKey` is used to keep keys as `SecretKey` whenever possible.
- `deriveData` is used only when raw bytes are required and extractability has been evaluated.
- Provider and algorithm support are verified on the exact target JDK/runtime.
- `KDF` instances and Builders are never shared across concurrent threads.
- IKM, PRK, OKM, or keys are never written to logs.
- AES-GCM nonces are managed separately and never reused with the same key.
- Key rotation and lifetime limits are enforced per protocol.
- RFC vectors are verified before reviewing application domain separation.
- Standard protocol label constructions are never altered arbitrarily.
- Negative tests exist for providers, lengths, and invalid parameters.
- Threat model and peer interoperability have been reviewed.

## Official References

- [JEP 510 — Key Derivation Function API](https://openjdk.org/jeps/510): promotes the KDF API to a stable feature in JDK 25.
- [JEP 478 — Key Derivation Function API (Preview)](https://openjdk.org/jeps/478): initial preview history in JDK 24.
- [Oracle Java SE 25 — KDF](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/crypto/KDF.html): `getInstance`, `deriveKey`, `deriveData`, provider selection, and thread-safety.
- [Oracle Java SE 25 — HKDFParameterSpec](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/crypto/spec/HKDFParameterSpec.html): Extract, Expand, and Extract-then-Expand parameters.
- [Oracle Java SE 25 — HKDFParameterSpec.Builder](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/crypto/spec/HKDFParameterSpec.Builder.html): `addIKM`, `addSalt`, `extractOnly`, `thenExpand`, and builder constraints.
- [Oracle Java SE 25 — Java Security Standard Algorithm Names](https://docs.oracle.com/en/java/javase/25/docs/specs/security/standard-names.html): standard names HKDF-SHA256, HKDF-SHA384, and HKDF-SHA512.
- [Oracle Java SE 25 — JDK Providers](https://docs.oracle.com/en/java/javase/25/security/oracle-providers.html): KDF algorithms supported by SunJCE and related providers.
- [Oracle Java SE 25 — Java Cryptography Architecture Reference Guide](https://docs.oracle.com/en/java/javase/25/security/java-cryptography-architecture-jca-reference-guide.html): instantiating KDF, HKDF Extract/Expand, and deriving SecretKey.
- [RFC 5869 — HMAC-based Extract-and-Expand Key Derivation Function](https://www.rfc-editor.org/rfc/rfc5869): HKDF specification, salt/info semantics, output limits, and Appendix A test vectors.
- [Oracle Java SE 25 — Security Developer's Guide](https://docs.oracle.com/en/java/javase/25/security/security-developer-guide.pdf): HKDF examples, providers, KDF, and Java usage guidance.
