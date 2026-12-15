# EdEC Keys: Testing Wrong Key Types, Truncated Data, and Wrong Encodings in Java 15+

## 1. Lesson Objectives

When an application uses **EdDSA** to sign and verify messages, many bugs stem not from the signing algorithm itself but from input data: sending an X25519 key instead of Ed25519 by mistake, passing an Ed448 key to an Ed25519 verifier, truncating a byte during signature transmission, storing public/private keys in the wrong format, or changing the message encoding between signer and verifier.

Java 15 provides standard EdDSA/EdEC APIs from **JEP 339**; Ed25519/Ed448, `java.security.Signature`, `java.security.KeyFactory`, `java.security.interfaces.EdECPublicKey`, `EdECPrivateKey`, and related key specifications remain applicable in modern JDKs. This article focuses on **negative testing** and safe error handling, without using legacy APIs or undocumented byte-patching tricks.

After this lesson, you will be able to:

- Distinguish **keys with the right algorithm**, **keys with the right curve from the wrong pair**, and **keys for the wrong purpose**.
- Test `Ed25519` vs. `Ed448`, `Ed25519` vs. `X25519`, and a public key from a different pair.
- Know that `X509EncodedKeySpec` must receive a public key's **SubjectPublicKeyInfo**; `PKCS8EncodedKeySpec` must receive a private key's **PKCS#8**, never arbitrary 32 raw bytes.
- Intentionally truncate signatures and public/private key DERs and verify that the code **never accepts** malformed data.
- Recognize encoding mismatches across **standard Base64 / Base64 URL-safe**, **UTF-8 / UTF-16LE**, newline characters, Unicode normalization, and PEM framing.
- Distinguish cases where `Signature.verify(...)` returns `false` from cases throwing `SignatureException`, `InvalidKeyException`, `InvalidKeySpecException`, or `IllegalArgumentException`.
- Run a standalone Java 15 program producing **15 actually verified output lines**, with no test framework dependencies.

**Security scope:** These test cases help detect key/format misuse; they **do not by themselves prove a public key belongs to the right identity**. EdDSA signatures provide integrity and authentication under a *trusted* public key; PKI, pinning, or authenticated key distribution is required to establish real identity.

## 2. Classifying Properly Before Testing

### 2.1. EdDSA and XDH Serve Two Different Purposes

| Algorithm | Primitive Type | Java API | Usable to verify Ed25519 directly? |
| --- | --- | --- | --- |
| **Ed25519** | EdDSA signature | `Signature.getInstance("Ed25519")` | **Yes**, with the matching Ed25519 public key |
| **Ed448** | EdDSA signature | `Signature.getInstance("Ed448")` | **No**, different curve parameters/key type |
| **X25519** | XDH key agreement | `KeyAgreement.getInstance("X25519")` | **No**, this is key agreement, not EdDSA |
| **X448** | XDH key agreement | `KeyAgreement.getInstance("X448")` | **No**, this is key agreement |

Despite sharing the number "25519," **Ed25519 is not X25519**. You cannot simply rename the algorithm and pass an `XECPublicKey` into Ed25519's `Signature.initVerify(...)`. Nor can you use an Ed25519 private signing key directly as an X25519 `KeyAgreement` parameter.

EdDSA algorithms take a **private key when signing** and a **public key when verifying**. A public key from **another Ed25519 pair** still has the right type and curve, yet does not match the original pair's signature: verification must fail. This is a fundamentally different test case from a **wrong key type**.

### 2.2. What Is EdEC in Java?

EdEC comprises the interfaces/specs for keys on Edwards curves in JCA:

- `java.security.interfaces.EdECPublicKey`: represents an EdDSA public key; lets you inspect `getParams()` and `getPoint()`.
- `java.security.interfaces.EdECPrivateKey`: represents an EdDSA private key; has `getParams()` and `getBytes()` returning `Optional<byte[]>`. Never assume the provider or HSM will allow exporting the secret seed.
- `java.security.spec.NamedParameterSpec.ED25519` and `ED448`: identify EdDSA parameter sets; these constants were added in Java 15.
- `EdECPublicKeySpec` / `EdECPrivateKeySpec`: describe keys by **parameters and mathematical components**. Not a general parser for PKCS#8 or X.509 DER.

To check the right curve on a key supporting EdEC interfaces:

```java
import java.security.interfaces.EdECPublicKey;
import java.security.spec.NamedParameterSpec;

// Illustrative snippet inside a method that already has PublicKey publicKey.
if (!(publicKey instanceof EdECPublicKey)) {
    throw new IllegalArgumentException("Not an EdEC public key");
}
EdECPublicKey ed = (EdECPublicKey) publicKey;
String curve = ed.getParams().getName();
if (!NamedParameterSpec.ED25519.getName().equals(curve)) {
    throw new IllegalArgumentException("Expected Ed25519, got " + curve);
}
```

**This is a schema/key-type check, not signature authentication.** Every verification must still run `Signature.verify(...)` over the real data. If using a provider whose key objects implement things differently or non-exportable keys, check the interface/provider contract before casting; do not equate string `getAlgorithm()` with verified curve info.

## 3. Choosing the Right JCA Classes When Importing Keys

Two concepts are easily confused:

1. **Key material**: the mathematical components/raw bytes of a key.
2. **Encoded key**: a structure containing the key **and algorithm information**, in a defined encoding (such as ASN.1 DER).

In Java:

```java
KeyPair keyPair = KeyPairGenerator.getInstance("Ed25519")
        .generateKeyPair();

byte[] publicDer = keyPair.getPublic().getEncoded();
byte[] privateDer = keyPair.getPrivate().getEncoded();

KeyFactory factory = KeyFactory.getInstance("Ed25519");
PublicKey importedPublic =
        factory.generatePublic(new X509EncodedKeySpec(publicDer));
PrivateKey importedPrivate =
        factory.generatePrivate(new PKCS8EncodedKeySpec(privateDer));
```

This is an **illustrative** snippet, requiring `import java.security.*`, `java.security.spec.*` inside an exception-handling method. The standalone example in Section 8 verifies importing public/private keys in the proper format.

| Object / Notation | Format | Is it just 32 raw Ed25519 bytes? |
| --- | --- | --- |
| `publicKey.getEncoded()` on export-supporting JDK provider | Typically **X.509 SubjectPublicKeyInfo** (SPKI) | **No**; contains algorithm descriptor |
| `privateKey.getEncoded()` on export-supporting JDK provider | Typically **PKCS#8** | **No**; contains ASN.1 wrapping the key |
| `X509EncodedKeySpec(bytes)` | Expects public key **SPKI encoding** | Do not take raw public bytes and label them X.509 |
| `PKCS8EncodedKeySpec(bytes)` | Expects private key **PKCS#8 encoding** | Do not take 32-byte seed and label it PKCS#8 |
| `EdECPublicKeySpec(params, point)` | Point and curve components | Not a DER blob; must construct proper coordinates/bits |
| `EdECPrivateKeySpec(params, bytes)` | Curve parameters + matching private key bytes | Not a PKCS#8 ASN.1 container |
| `Base64 string` / PEM | **Transport/armoring layer** around bytes | Does not imply the key is valid |

Per **RFC 8410**, Ed25519 has OID `1.3.101.112` and Ed448 has `1.3.101.113`; X25519/X448 use different OIDs. This identification resides in the proper ASN.1 structure. Never slice off the front of DER by a fixed offset and use it as a "headerless" public key.

**Observed results on the JDK provider in this test:** the Ed25519 public key has `getFormat() == "X.509"`, the private key has `getFormat() == "PKCS#8"`, and encoded public/private keys have lengths **44/48 bytes**, respectively. This is an observed result for **keys generated by the provider in this test**, not a rule that "every public key is always 44 bytes." Standard raw Ed25519 public keys are 32 bytes, yet SPKI **does not contain only** those 32 bytes. With HSMs/non-exportable keys, `getEncoded()` may even be `null`.

### Do Not Confuse X.509 Public Keys with X.509 Certificates

A `SubjectPublicKeyInfo` (SPKI) blob belongs to the X.509 ecosystem, **not** an entire X.509 certificate file. A `-----BEGIN CERTIFICATE-----` file is a certificate object; to extract the public key from a certificate, parse and validate the certificate/chain as needed and then call `certificate.getPublicKey()`. Never pass an entire certificate DER directly into `X509EncodedKeySpec` to "import a public key."

If a private key is stored as `-----BEGIN ENCRYPTED PRIVATE KEY-----`, the inner data is encrypted; you must use a properly authenticated/configured decryption process before creating `PrivateKey`. `PKCS8EncodedKeySpec` is **not an automatic password decryptor**.

## 4. Test Group 1: Wrong Key Type and Wrong Pair

### 4.1. Using an Ed448 or X25519 Key to Verify Ed25519

`Signature.initVerify(PublicKey)` must use a public key compatible with the `Signature` algorithm. If Ed25519 is requested yet an Ed448 or X25519 public key is passed, the provider normally throws **`InvalidKeyException`** because the key is unsuitable. Never catch `InvalidKeyException` and **retry other algorithms until one succeeds**: guessing algorithms from untrusted input can introduce negotiation bugs or policy violations.

Theoretical example:

```java
Signature verifier = Signature.getInstance("Ed25519");
verifier.initVerify(ed448KeyPair.getPublic()); // InvalidKeyException
```

This is **code illustrating an error case**, assuming `ed448KeyPair` exists; in real tests, isolate error cases from the happy path.

### 4.2. Valid Ed25519 but Wrong Public Key

Suppose Alice signs with `alice.getPrivate()`; Bob verifies with `anotherEd25519.getPublic()` from a different key pair. Both public keys are valid Ed25519 keys. `initVerify` can still succeed, yet the signature does not match, so `verify(signature)` returns **`false`**.

This is a critical test to catch:
- Mixing up tenants/users or key IDs in a keystore.
- Using a key from before/after key rotation.
- Binding a public key with the right algorithm yet wrong identity.

**Succeeding with the right algorithm does not mean the right signer**: you also need a key-id → trusted public key mapping, protection of that mapping, and lifecycle, revocation, and rotation controls.

### 4.3. Mixing Up Signing/Verifying Directions

- `Signature.initSign(...)` requires a `PrivateKey`; `initVerify(...)` requires a `PublicKey`.
- You cannot validly sign with a public key or verify with a private key simply via Java casts.
- Never convert Ed25519 to X25519 by casting or changing the `algorithm` string in Java.
- Never rely on `getAlgorithm()` as the sole security check; verify key type, curve parameters, trust origin, and actual signing/verifying operations.

## 5. Test Group 2: Truncated or Malformed Data

Three distinct layers of data can be truncated:

| Truncated Data | Symptoms | Proper Checking Mechanism |
| --- | --- | --- |
| Ed25519 **Signature** | Missing trailing/middle byte, incomplete structure or fails verification | `Signature.verify` returns `false` **or throws `SignatureException`** for malformed signatures |
| **SPKI Public Key** | ASN.1 DER missing bytes, mismatched length field, broken OID/bit string | `KeyFactory.generatePublic(new X509EncodedKeySpec(...))` typically throws `InvalidKeySpecException` |
| **PKCS#8 Private Key** | Missing payload bytes, corrupted ASN.1 structure | `KeyFactory.generatePrivate(new PKCS8EncodedKeySpec(...))` typically throws `InvalidKeySpecException` |
| **Message bytes** | Missing portion of the message covered by the signature | When new bytes differ from signed bytes, `verify` must fail; cryptographically, there is no reason to accept the old signature |

### 5.1. Wrong Signature Length Cases

Per RFC 8032, a standard Ed25519 signature is **64 bytes**, and a standard Ed448 signature is **114 bytes**. However, length errors are not the only failure mode: an **exact 64-byte** signature can still be invalid, and a random 64-byte string does not prove valid signing.

The `Signature.verify(...)` Javadoc permits:
- Returning **`true`** when the signature is valid.
- Returning **`false`** when the data and signature fail verification.
- Throwing **`SignatureException`** if the signature has invalid encoding/type or the provider cannot process the data.

Therefore, in the negative test "truncate one byte of the signature," **the pass condition is that the input is rejected**, without requiring every provider to throw `SignatureException` specifically. The demo uses a helper that treats both `false` and `SignatureException` as **rejected**.

In production, if the input has a fixed format contract, you can check size before calling the provider to report clear protocol errors; **never rely on size alone in place of `verify`**.

### 5.2. Truncated Key DER Cases

Sample code to construct corrupted data:

```java
byte[] truncatedPublic =
        Arrays.copyOf(publicDer, publicDer.length - 1);
byte[] truncatedPrivate =
        Arrays.copyOf(privateDer, privateDer.length - 1);
```

This snippet belongs inside a method with `publicDer`, `privateDer`, and `import java.util.Arrays`. After truncation, the bytes lack the final field/ASN.1 length and are no longer valid DER keys in the example.

You must **attempt importing** in the proper format:
- Public: `KeyFactory.getInstance("Ed25519").generatePublic(new X509EncodedKeySpec(truncatedPublic))`.
- Private: `KeyFactory.getInstance("Ed25519").generatePrivate(new PKCS8EncodedKeySpec(truncatedPrivate))`.

Truncating one byte from the provider-generated byte arrays in the demo was tested and rejected with `InvalidKeySpecException`. Another parser/provider may report different error details; uphold the rule of **never using a broken key** and **never padding missing bytes yourself**.

### 5.3. Do Not Treat Raw 32-Byte Ed25519 Public Key as SPKI

In the demo, we slice the last 32 bytes of the generated public DER and try passing them into `X509EncodedKeySpec`. Those bytes are the raw public key portion of the sample case, **without the ASN.1 SubjectPublicKeyInfo wrapper**, so the JDK provider rejects them.

Avoid concluding from the example that "dropping the first 12 bytes gives a usable raw key." In real environments, parse ASN.1 encodings properly per standard or use dedicated EdEC APIs according to the source format; **never strip DER by an assumed offset**.

### 5.4. Do Not Auto-Repair Corrupted Data

When receiving a truncated key/signature, do not:
- Append `0` bytes to reach the expected length.
- Trim trailing bytes "to fit 32/64 bytes."
- Ignore `KeyFactory` errors and try another format not allowed by the protocol.
- Accept a signature just because the header, curve name, or size looks valid.
- Allow an unverified message to proceed as trusted data.

Reject clearly and report a **safe application-level reason**; never expose full private keys, sensitive raw DERs, personal messages, or internal error details to public logs.

## 6. Test Group 3: Wrong Encodings

The word **encoding** has at least three meanings to keep separate:

1. **Message character encoding** (UTF-8, UTF-16LE...) determines **the bytes being signed**.
2. **Textual transport encoding** (Base64, Base64URL, hex, PEM armor) determines how bytes are turned into strings for storage/transit.
3. **Key structure encoding** (X.509 SPKI, PKCS#8 DER, raw key material) determines **the meaning of the byte array after transport decoding**.

Code can decode Base64 cleanly yet still pass bytes that are **not SPKI** to `X509EncodedKeySpec`. Conversely, a valid SPKI public key can be transmitted with the wrong Base64 alphabet or truncated as a string during storage, preventing the parser from recovering the original data.

### 6.1. Wrong Message Charset

EdDSA signs a **byte sequence**, not an abstract concept of "two Strings that look alike":

```java
String message = "Xin chao, Viet Nam";
byte[] utf8 = message.getBytes(StandardCharsets.UTF_8);
byte[] utf16le = message.getBytes(StandardCharsets.UTF_16LE);
```

Because `utf8` differs from `utf16le`, a signature created from `utf8` cannot be verified as if `utf16le` were signed. The full example prints:

```text
UTF-16LE reinterpretation accepted: false
```

Do not use `text.getBytes()` without specifying a charset, or `new String(bytes)` without specifying a charset when protocol consistency is required. Use an **explicit** encoding agreed upon by both sides, typically `StandardCharsets.UTF_8`.

With Unicode, beyond charset, there are also issues such as:
- Visually identical strings can have **different normalization** (e.g., precomposed characters vs. base letter + combining mark).
- Line endings `\n` vs. `\r\n`, presence/absence of BOM, trailing whitespace, added newlines during serialization, or JSON escaping differences.
- If a protocol signs normalized text data, **the normalization step must be specified prior to signing** and the exact same rule applied on both sides. Never silently run `trim()`, `strip()`, or `replace(...)` during verification unless the signer applies that exact step.

Ideally, sign **the exact bytes packaged in the canonical format defined by the protocol**, not a "String reconstructed by guessing." For JSON, XML, HTTP headers, or request bodies, exact serialization/canonicalization rules are required; EdDSA does not canonicalize them itself.

### 6.2. Standard Base64 and Base64URL

Java provides distinct codecs:

```java
Base64.getEncoder();
Base64.getDecoder();

Base64.getUrlEncoder();
Base64.getUrlDecoder();
```

Standard Base64 uses `+` and `/`. The URL-safe variant replaces them with `-` and `_`. Never assume the two alphabets share the same decoder.

An example with **deterministic** output because bytes were chosen specifically to produce distinguishing characters:

```java
byte[] sample = {(byte) 0xfb, (byte) 0xff};
String basic = Base64.getEncoder().encodeToString(sample);
String url = Base64.getUrlEncoder().encodeToString(sample);

System.out.println(basic); // +/8=
System.out.println(url);   // -_8=
```

`Base64.getDecoder().decode("-_8=")` throws **`IllegalArgumentException`**. However, for **other random bytes**, the two alphabets may coincidentally produce the exact same string if it never uses `+ / - _`; therefore, **a test verifying "wrong decoder definitely fails" must pick input containing distinguishing characters**, or enforce protocol rules accepting only the prescribed alphabet.

Another point: Java's standard Base64 decoder **can accept strings missing `=` padding** in certain valid forms. Therefore, do not use "stripping trailing `=` to guarantee an exception" as a negative test. Choose deterministically invalid input, or validate canonical form per the system contract.

### 6.3. PEM and DER

Common PEM labels:

| PEM Label | Inner Content (after Base64 decode) |
| --- | --- |
| `-----BEGIN PUBLIC KEY-----` | Typically X.509 SPKI, containing algorithm and public key |
| `-----BEGIN PRIVATE KEY-----` | Typically unencrypted PKCS#8 private key |
| `-----BEGIN ENCRYPTED PRIVATE KEY-----` | Encrypted PKCS#8/related private key container, requiring proper decryption |
| `-----BEGIN CERTIFICATE-----` | X.509 certificate, **not** just SPKI |

Do not pass the literal `-----BEGIN PUBLIC KEY-----` lines into `KeyFactory.generatePublic(new X509EncodedKeySpec(...))`. First, a PEM parser must check headers/footers, strip newlines properly, Base64-decode to DER, and only then invoke `KeyFactory`. Do not blindly run `Base64.getMimeDecoder()` over entire PEM text: the MIME decoder ignores non-alphabet characters by policy, easily masking invalid data or framing. Prefer a vetted PEM parser or a strict parser with explicit validation.

**Base64 is not encryption**; encoding a private key as Base64 does not protect it. Never write private keys, EdEC seeds, or PKCS#8 bytes to logs, consoles, URLs, or unprotected files.

## 7. Error Map and Fail-Closed Strategy

| Invalid Input | Common Detection Point | Recommended Handling |
| --- | --- | --- |
| Ed448/X25519 public key passed to Ed25519 verifier | `Signature.initVerify` | Typically `InvalidKeyException` → reject |
| Ed25519 public key from different pair | `Signature.verify` | `false` → reject, do not retry signing |
| Modified/truncated signature missing bytes | `Signature.verify` | `false` **or** `SignatureException` → reject |
| Invalid X.509 DER | `KeyFactory.generatePublic` | `InvalidKeySpecException` → reject |
| Invalid PKCS#8 DER | `KeyFactory.generatePrivate` | `InvalidKeySpecException` → reject |
| Wrong Base64 alphabet / invalid characters | `Base64.Decoder.decode` | `IllegalArgumentException` → reject |
| Base64 decoded, yet inner bytes are raw instead of DER | `KeyFactory` | `InvalidKeySpecException` → reject |
| Signed in UTF-8 yet verified in UTF-16LE | `Signature.verify` | `false` when byte sequences differ |
| Algorithm not configured in JCA provider | `KeyPairGenerator` / `Signature` / `KeyFactory` | `NoSuchAlgorithmException` → report configuration error, never auto-downgrade |

**Distinguish structural errors from cryptographic errors:** `InvalidKeySpecException` is a key parse/import issue, `InvalidKeyException` is using the wrong key for an operation, `SignatureException` may be a signing/verifying error or malformed signature, while `verify == false` means the signature does not match. Do not lump everything into "invalid public key" for internal debugging; however, external APIs can return a generic error to avoid leaking sensitive details.

A solid verification function returns "invalid" **or raises a safely handled error** upon bad data; there must be no path where rejected data proceeds as verified.

**Never write `catch (Exception e) { return true; }`**, never fall back to weak algorithms, and never skip signature verification merely because the parser read a public key cleanly.

## 8. Complete Test Program, Runnable on Java 15

The program generates Ed25519, Ed448, and X25519 keys **at runtime** without printing private keys to stdout. It checks:

1. Valid Ed25519 signature.
2. Different-pair Ed25519 key and modified message.
3. UTF-8 vs. UTF-16LE.
4. Ed448/X25519 public keys mistakenly passed to an Ed25519 verifier.
5. Signature truncated by one byte.
6. Valid SPKI/PKCS#8 re-import, then both truncated DERs and raw public bytes labeled as X.509.
7. Valid Base64 round-trip; a case intentionally using the wrong decoder.

Save the file as **`EdEcNegativeTests.java`**:

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.InvalidKeyException;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.KeyFactory;
import java.security.PublicKey;
import java.security.Signature;
import java.security.SignatureException;
import java.security.spec.InvalidKeySpecException;
import java.security.spec.PKCS8EncodedKeySpec;
import java.security.spec.X509EncodedKeySpec;
import java.util.Arrays;
import java.util.Base64;

public final class EdEcNegativeTests {
    public static void main(String[] args) throws Exception {
        KeyPair id = KeyPairGenerator.getInstance("Ed25519")
                .generateKeyPair();
        KeyPair other = KeyPairGenerator.getInstance("Ed25519")
                .generateKeyPair();
        KeyPair ed448 = KeyPairGenerator.getInstance("Ed448")
                .generateKeyPair();
        KeyPair x25519 = KeyPairGenerator.getInstance("X25519")
                .generateKeyPair();

        byte[] message = "Xin chao, Viet Nam"
                .getBytes(StandardCharsets.UTF_8);
        Signature signer = Signature.getInstance("Ed25519");
        signer.initSign(id.getPrivate());
        signer.update(message);
        byte[] signed = signer.sign();

        System.out.println("Ed25519 valid: "
                + verify(id.getPublic(), message, signed));
        System.out.println("other Ed25519 public key accepted: "
                + verify(other.getPublic(), message, signed));
        System.out.println("modified message accepted: "
                + verify(id.getPublic(),
                        "Xin chao, Viet Nam?"
                                .getBytes(StandardCharsets.UTF_8),
                        signed));
        System.out.println("UTF-16LE reinterpretation accepted: "
                + verify(id.getPublic(),
                        "Xin chao, Viet Nam"
                                .getBytes(StandardCharsets.UTF_16LE),
                        signed));

        System.out.println("Ed448 key rejected by Ed25519: "
                + wrongKeyRejected(ed448.getPublic(), message, signed));
        System.out.println("X25519 key rejected by Ed25519: "
                + wrongKeyRejected(x25519.getPublic(), message, signed));
        System.out.println("truncated signature rejected: "
                + !verify(id.getPublic(), message,
                        Arrays.copyOf(signed, signed.length - 1)));

        byte[] publicDer = id.getPublic().getEncoded();
        byte[] privateDer = id.getPrivate().getEncoded();
        KeyFactory factory = KeyFactory.getInstance("Ed25519");

        PublicKey restored = factory.generatePublic(
                new X509EncodedKeySpec(publicDer));
        factory.generatePrivate(new PKCS8EncodedKeySpec(privateDer));

        System.out.println("X.509 key roundtrip: "
                + verify(restored, message, signed));
        System.out.println("truncated X.509 rejected: "
                + badPublicKeyRejected(factory,
                        Arrays.copyOf(publicDer, publicDer.length - 1)));
        System.out.println("truncated PKCS#8 rejected: "
                + badPrivateKeyRejected(factory,
                        Arrays.copyOf(privateDer, privateDer.length - 1)));
        System.out.println("raw public bytes not X.509: "
                + badPublicKeyRejected(factory,
                        Arrays.copyOfRange(publicDer,
                                publicDer.length - 32, publicDer.length)));

        String base64 = Base64.getEncoder().encodeToString(publicDer);
        System.out.println("Base64 key roundtrip: "
                + verify(factory.generatePublic(new X509EncodedKeySpec(
                        Base64.getDecoder().decode(base64))), message, signed));

        byte[] sentinel = {(byte) 0xfb, (byte) 0xff};
        String standard = Base64.getEncoder().encodeToString(sentinel);
        String urlSafe = Base64.getUrlEncoder().encodeToString(sentinel);
        System.out.println("standard Base64 alphabet: " + standard);
        System.out.println("URL Base64 alphabet: " + urlSafe);

        boolean wrongAlphabetRejected;
        try {
            Base64.getDecoder().decode(urlSafe);
            wrongAlphabetRejected = false;
        } catch (IllegalArgumentException ex) {
            wrongAlphabetRejected = true;
        }
        System.out.println("URL Base64 with basic decoder rejected: "
                + wrongAlphabetRejected);
    }

    private static boolean verify(PublicKey key, byte[] data, byte[] sig)
            throws GeneralSecurityException {
        Signature verifier = Signature.getInstance("Ed25519");
        verifier.initVerify(key);
        verifier.update(data);
        try {
            return verifier.verify(sig);
        } catch (SignatureException malformedSignature) {
            // Invalid signature data: reject, do not treat as success.
            return false;
        }
    }

    private static boolean wrongKeyRejected(
            PublicKey key, byte[] data, byte[] sig)
            throws GeneralSecurityException {
        try {
            return !verify(key, data, sig);
        } catch (InvalidKeyException ex) {
            return true;
        }
    }

    private static boolean badPublicKeyRejected(KeyFactory factory, byte[] data) {
        try {
            factory.generatePublic(new X509EncodedKeySpec(data));
            return false;
        } catch (InvalidKeySpecException expected) {
            return true;
        }
    }

    private static boolean badPrivateKeyRejected(KeyFactory factory, byte[] data) {
        try {
            factory.generatePrivate(new PKCS8EncodedKeySpec(data));
            return false;
        } catch (InvalidKeySpecException expected) {
            return true;
        }
    }
}
```

**Compile and run** (no external libraries required, with a JDK supporting Java 15):

```bash
javac --release 15 EdEcNegativeTests.java
java EdEcNegativeTests
```

**Exact stdout of the program on the tested JDK:**

```text
Ed25519 valid: true
other Ed25519 public key accepted: false
modified message accepted: false
UTF-16LE reinterpretation accepted: false
Ed448 key rejected by Ed25519: true
X25519 key rejected by Ed25519: true
truncated signature rejected: true
X.509 key roundtrip: true
truncated X.509 rejected: true
truncated PKCS#8 rejected: true
raw public bytes not X.509: true
Base64 key roundtrip: true
standard Base64 alphabet: +/8=
URL Base64 alphabet: -_8=
URL Base64 with basic decoder rejected: true
```

The program was **compiled with `javac --release 15` and actually executed on a modern JDK**; all 15 output lines were verified. Public/private keys and signature bytes are randomly generated yet the program **never prints them**, printing only boolean results and two fixed Base64 strings, keeping stdout deterministic.

### 8.1. Why Don't the Helpers Swallow Errors Dangerously?

- `verify(...)` converts only **`SignatureException` related to signature processing** into `false`. If a public key is invalid at `initVerify`, `InvalidKeyException` still propagates to the caller. This separates bad signatures from wrong key types in tests.
- `wrongKeyRejected(...)` specifically catches `InvalidKeyException` and treats wrong-type input as **rejected**. For providers returning `false` instead of throwing an error on an incompatible key, the check also does not mark it valid.
- `badPublicKeyRejected(...)`/`badPrivateKeyRejected(...)` mark pass only when `KeyFactory` **actually rejects the malformed bytes**. If the parser accepts modified/truncated bytes, the test prints `false` and demands investigation.
- `Arrays.copyOf(...)` builds test data **without mutating the original key/signature arrays**. That keeps happy-path and negative-path checks independent.
- `Base64.getDecoder()` is properly matched with `Base64.getEncoder()`. The wrong-decoder case uses bytes chosen to emit `+ / - _` characters so results deterministically diverge.

**Why not print the private key to the console to verify?** Printing secret keys leaks key material. Even in a demo program, instead of comparing secret key bytes, we use **signing/verifying behavior and key imports** to verify compatibility.

### 8.2. Why Doesn't the Truncated-Signature Case Print a Specific Exception Class?

Under the JCA contract, a provider is allowed to report `SignatureException` for signatures with wrong encoding/type. Some verification paths may return `false`. The `verify(...)` helper accepts both outcomes per the **fail-closed** principle: never conclude truncated data is valid. If your system needs to distinguish them for telemetry, log safe error reasons in a separate layer without exposing sensitive data; **never write tests depending on a specific provider exception message or internal class**.

### 8.3. Why Include Both Wrong Key Type and Wrong Public Key?

- `wrongKeyRejected(ed448.getPublic(), ...)` / `wrongKeyRejected(x25519.getPublic(), ...)`: wrong **type/curve**.
- `verify(other.getPublic(), ...)`: **valid Ed25519 type**, yet the public key **does not match the signing private key**. These are two separate failure classes, and both test types are needed in multi-user or key-rotating systems.

Never "fix" class 2 failures by looping through every public key in the system to find one that accepts the signature and automatically assigning identity: you must enforce key-id, ownership, trust, and processing policies per the application protocol.

## 9. Applying in Real APIs: Safe Ingestion Pipeline

An import and verification pipeline can be organized as:

```text
Receive request (size limit, content type, version, key-id)
             |
             v
Check length / framing / transport format
             |
             v
Protocol-compliant Base64 or Base64URL decode
             |
             v
If key bytes present: parse with KeyFactory + right spec (SPKI/PKCS#8)
             |
             v
Verify algorithm/curve and select trusted public key by key-id
             |
             v
Canonical message bytes per protocol (UTF-8, serialization...)
             |
             v
Signature.getInstance("Ed25519") -> initVerify -> update -> verify
             |
        +----+----+
        |         |
      true       false / exception
        |         |
    Accept       Reject
  if authorized  do not treat data
                 as authenticated
```

**Implementation recommendations:**

- Set size limits on **requests, Base64 strings, DER blobs, and messages** before large memory allocations; detect abnormal lengths early. For Ed25519, standard signatures are 64 bytes, yet **key DER is not bounded by a 32-byte threshold**.
- Separate **parse errors** from **verification failures** for internal operations, while external APIs can return generic messages to avoid leaking identity/key-registry information.
- Select the algorithm from an **approved policy** (e.g., a protocol version pinned to Ed25519); never trust an `"alg"` field in input to dynamically pick an arbitrary algorithm.
- Use a **trusted public-key registry**; manage key IDs, owners, lifecycle, expiration, rotation, and revocation. If input supplies the message, signature, and "public key to check," `verify == true` **does not prove the expected identity**.
- In systems with multiple serializations, define exact canonical bytes before signing or verifying. Never mutate bytes by "fixing them to match" after verification fails.
- Never log private signing keys, seeds, PKCS#8, HSM secrets, tokens, or sensitive messages. For public keys as well, consider data and identity policies.
- Always include **happy path** and **negative path** tests in CI: valid key, wrong-curve key, different-pair key, invalid/truncated signature, malformed key DER, wrong Base64 alphabet, wrong content charset.
- Run independent tests against the real target JDK/provider, especially when integrating HSMs or third-party providers; the same bad input may trigger **different error types**, yet must never take the successful verification branch.

## 10. Comparing Commonly Seen EdEC Variants and Encodings

### Ed25519 and Ed448

- Ed25519 and Ed448 both belong to EdDSA yet use **different parameter sets**; public/private keys are not interchangeable.
- Standard signatures: **Ed25519 = 64 bytes**, **Ed448 = 114 bytes**. These sizes apply to **raw signature bytes**, not arbitrary wrapping PEM/ASN.1 records.
- To verify Ed448, use `KeyPairGenerator.getInstance("Ed448")`, `Signature.getInstance("Ed448")`, and the right Ed448 public key. Do not use `Signature.getInstance("Ed25519")` and try to truncate/slice an Ed448 signature down to 64 bytes.
- Domain/context/prehash variants (if prescribed by the protocol) must be handled per the exact specification and matching EdDSA configuration; do not hash manually with SHA-256 and treat it as Ed25519ph.

### EdEC vs. XEC

- `EdECPublicKey` / `EdECPrivateKey` are for **EdDSA**.
- `XECPublicKey` / `XECPrivateKey` are for the **XDH/X25519/X448** family, not Ed25519 verifiers.
- `NamedParameterSpec.ED25519`, `ED448` are for EdEC; `X25519`, `X448` are for XDH. Similar names do not mean key exchange and signatures are two interpretations of the same public key object.
- Never write manual converters from EdEC points to XEC points and assume the keys correspond or the security model stays unchanged. If a specialized protocol mandates standardized conversion, that is an independent problem requiring its own specification and test vectors.

### Java Error Types Commonly Encountered

| API/Object | Common Error | What to Check |
| --- | --- | --- |
| `KeyPairGenerator.getInstance("Ed25519")` | `NoSuchAlgorithmException` | Runtime provider/algorithm registry |
| `Signature.initSign(privateKey)` | `InvalidKeyException` | Private key type, curve, policy |
| `Signature.initVerify(publicKey)` | `InvalidKeyException` | Public key type, curve, and provider |
| `Signature.verify(signature)` | `false` or `SignatureException` | Message bytes, signature bytes, encoding |
| `KeyFactory.generatePublic(X509EncodedKeySpec)` | `InvalidKeySpecException` | SPKI DER, OID, length, key format |
| `KeyFactory.generatePrivate(PKCS8EncodedKeySpec)` | `InvalidKeySpecException` | PKCS#8 DER, OID, length, key export permissions |
| `Base64.Decoder.decode(...)` | `IllegalArgumentException` | Alphabet, characters, padding, delimiters |
| `new String(bytes, charset)` / `String.getBytes(charset)` | May not throw yet alters bytes | Charset, normalization, BOM, newlines |
| `EdECPrivateKey.getBytes()` | `Optional.empty()` may occur | Provider disallows exporting key material |

These exceptions reflect **still-valid API contracts**, not a table claiming "every provider always throws that exact error for every malformed byte." When writing portable tests, prioritize checking that **bad input is rejected** and separating user input errors from configuration/system errors.

## 11. Common Misconceptions

1. **"Ed25519 and X25519 are both 25519, so they share public keys."** False: one is for signatures, one is for key agreement; their interfaces and math differ.
2. **"Ed448 has a public key similar to Ed25519, so just change the verifier name."** False: parameter sets/lengths/algorithms differ; you must use the matching pair.
3. **"Any valid Ed25519 public key verifies all Ed25519 signatures."** False: it must be the public key **corresponding** to the signing private key.
4. **"A wrong-length signature always throws one specific exception."** False: `verify` may return `false` or throw `SignatureException` for non-compliant data.
5. **"Having 64 bytes is enough for a valid signature."** False: exact length is only a structural precondition; you must verify against the message and trusted public key.
6. **"Raw Ed25519 public bytes are X.509 DER."** False: `X509EncodedKeySpec` requires SubjectPublicKeyInfo.
7. **"A PKCS#8 private key is exactly 32 bytes."** False: the seed portion may be 32 bytes, yet PKCS#8 is a structure wrapping it with algorithm/ASN.1 metadata.
8. **"Once Base64 decoding succeeds, the key is definitely valid."** False: Base64 only recovers bytes; it has not validated DER or key validity.
9. **"Base64 and Base64URL are always interchangeable."** False: their character tables differ, and certain inputs are rejected by the other decoder.
10. **"Removing one `=` padding sign guarantees a decode error."** False: Java's decoder still accepts certain unpadded strings.
11. **"UTF-8 and UTF-16LE of the same String produce the same signature."** False: the bytes differ, and EdDSA verifies over bytes.
12. **"Two Strings that look identical after Unicode normalization yield identical signatures."** Not guaranteed: if the bytes differ, verification fails. Both sides must normalize per contract.
13. **"X.509 SPKI is an X.509 certificate."** False: SPKI is a public key structure; a certificate also carries many fields and a CA signature.
14. **"Truncated data can be fixed by zero-padding and retrying verification."** No: modifying bytes outside a contract alters the message/key and can open the door to false acceptance.
15. **"Catch exceptions and return true so requests aren't interrupted."** Completely wrong: key/signature errors must close the authentication path, never grant access.
16. **"`Signature.verify` returning true authenticates the right signer even when taking the public key from the request."** Insufficient: you must bind the public key to an authenticated identity.

## 12. Self-Check Exercises (with Answers)

**Question 1.** `KeyPairGenerator.getInstance("X25519")` generates a key pair. Is calling `Signature.getInstance("Ed25519").initVerify(xPublic)` valid?

**Answer:** **No.** X25519 is an XDH key-agreement key, not an Ed25519 verifying key. The provider must reject a wrong-purpose key, typically with `InvalidKeyException`.

**Question 2.** An Ed25519 signature is 63 bytes long. Can we conclude "cannot verify" without running the provider?

**Answer:** Per the standard format, a valid Ed25519 signature is **64 bytes** long, so 63 bytes is malformed. At the API layer, you may reject early per the length contract, or let the provider reject it. **Do not hardcode assumptions** about which exception type every provider throws; `verify` may return `false` or throw `SignatureException`.

**Question 3.** An Ed25519 public DER key is 44 bytes in the test environment. Can we take the last 32 bytes and wrap them in `X509EncodedKeySpec`?

**Answer:** **No.** `X509EncodedKeySpec` requires **the full SPKI** with AlgorithmIdentifier and BIT STRING. Passing raw 32 bytes is treated as a format error. Do not assume every DER has a fixed 44-byte structure/length; use proper parsers/specs.

**Question 4.** A signature is created over the UTF-8 bytes of `"Xin chao"`; the receiver verifies over the UTF-16LE bytes of the same String. Expected result?

**Answer:** **Fails to verify** because the byte sequences differ. Both sides must align on canonical message encoding, typically explicit UTF-8.

**Question 5.** What is the Base64URL of the two bytes `0xfb 0xff`, and what is their standard Base64?

**Answer:** URL-safe is `-_8=`; standard is `+/8=`. Calling `Base64.getDecoder()` to decode `-_8=` will raise `IllegalArgumentException`.

**Question 6.** `KeyFactory.generatePrivate(new PKCS8EncodedKeySpec(...))` rejects truncated bytes. Should we guess the missing bytes from the key length?

**Answer:** **No.** The key is structurally corrupted; reject it, re-fetch data from a trusted source, and inspect transit/serialization steps. Never synthesize bogus keys via padding.

**Question 7.** There are two distinct Ed25519 public keys A and B, both parsing validly. A signature was created by private A. What must happen when verifying with public B?

**Answer:** **Fail**: right algorithm does not mean right pair. This is a distinct case from passing an Ed448/X25519 public key into an Ed25519 verifier.

**Question 8.** If a signature verifies cleanly against a public key taken directly from a stranger's request, can the action be attributed to an internal user's identity?

**Answer:** **No**, unless there is a trust mechanism binding that public key to that identity. Verification proves correspondence between the signature and the supplied public key, without checking trust/identity itself.

**Question 9.** Both signer and receiver use UTF-8, yet the receiver calls `trim()` on the body before `Signature.update(...)`. Is this safe?

**Answer:** Only valid if **the protocol explicitly specifies** such canonicalization and the signer also signs the exact resulting bytes. Modifying whitespace unilaterally on one side changes the bytes, risking verification failure or altering data meaning.

**Passing criteria:** You can classify errors by **key type / key pair / key serialization / signature length / message bytes / transport encoding**, use JCA/EdEC for their intended purposes, and **never** treat an exception or successful key import as a valid signature.

## 13. Standards Applicable to Modern Java

- [OpenJDK JEP 339 – Edwards-Curve Digital Signature Algorithm](https://openjdk.org/jeps/339): Ed25519/Ed448 standardized in Java 15, EdEC interfaces, and algorithm names.
- [Java SE 15 – `EdECPublicKey`](https://docs.oracle.com/en/java/javase/15/docs/api/java.base/java/security/interfaces/EdECPublicKey.html): `getParams()`, `getPoint()`, relationship to public keys.
- [Java SE 15 – `EdECPrivateKey`](https://docs.oracle.com/en/java/javase/15/docs/api/java.base/java/security/interfaces/EdECPrivateKey.html): `getParams()` and `Optional` `getBytes()`.
- [Java SE 15 – `NamedParameterSpec`](https://docs.oracle.com/en/java/javase/15/docs/api/java.base/java/security/spec/NamedParameterSpec.html): `ED25519`/`ED448` and `X25519`/`X448` constants.
- [Java SE 25 – `Signature`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/security/Signature.html): `initSign`, `initVerify`, `update`, `sign`, `verify`, and `SignatureException`.
- [Java SE 25 – `KeyFactory`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/security/KeyFactory.html): `generatePublic`/`generatePrivate` and `InvalidKeySpecException`.
- [Java SE 25 – `X509EncodedKeySpec`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/security/spec/X509EncodedKeySpec.html): expects public key `SubjectPublicKeyInfo`.
- [Java SE 25 – `PKCS8EncodedKeySpec`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/security/spec/PKCS8EncodedKeySpec.html): PKCS#8-encoded private keys.
- [Java SE 25 – `Base64.Decoder`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Base64.Decoder.html): decoder variants, accepted padding, and `IllegalArgumentException`.
- [RFC 8032 – Ed25519 and Ed448](https://www.rfc-editor.org/rfc/rfc8032): signature structure and sizes, EdDSA rules.
- [RFC 8410 – Ed25519/Ed448/X25519/X448 Key Encodings](https://www.rfc-editor.org/rfc/rfc8410): OIDs, SubjectPublicKeyInfo, PKCS#8, and import format errors.
- [RFC 4648 – Base64/Base64URL](https://www.rfc-editor.org/rfc/rfc4648): two character tables for transporting binary over text.

**Remember:** **Checking the right EdEC type, right public key, right message bytes, and right encoding** are four independent requirements. **Truncation or wrong formats must be rejected**, whether the failure surfaces as `false` or an exception. Good tests evaluate **fail-closed** behavior and never promote unverified data to trusted information.