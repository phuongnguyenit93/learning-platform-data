# Handling Tampered Data, Invalid Signatures, and Key Formats

> **Module:** `JAVA_VERSION_JAVA24` · **Chapter:** ML-DSA Digital Signatures.
>
> **Objective:** properly verify ML-DSA signatures; distinguish tampered content, invalid signatures, and invalid keys/key formats; handle errors via Java `Signature` and `KeyFactory`; and test PKCS #8 compatibility between JDK 24 and newer update releases without relying on obsolete workarounds.

**Current status (November 29, 2026):** **JEP 497 — Quantum-Resistant Module-Lattice-Based Digital Signature Algorithm** introduced **ML-DSA** per **NIST FIPS 204** in **JDK 24**. It is a **standard** Java Security API feature requiring no `--enable-preview`. JDK 24 provides parameter sets **ML-DSA-44, ML-DSA-65, and ML-DSA-87** via `KeyPairGenerator`, `KeyFactory`, `Signature`, and the **SUN** provider. These APIs remain valid on newer JDKs, but **the PKCS #8 format when exporting private keys** changed in **JDK 25.0.4 and JDK 26.0.2 updates**, as well as in JDK 27; always check the exact vendor/build.

**Core rule:** `Signature.verify(signatureBytes)` returns **`true`** only when the signature validates for the **exact data bytes**, matching public key, and matching algorithm/parameter set. It returns **`false`** when the signature does not verify, and may **throw `SignatureException`** if the signature has invalid encoding/type or cannot be processed by the provider. Meanwhile, **corrupted DER/X.509/PKCS #8 keys** typically fail during `KeyFactory` parsing, **before** the `verify` step. All such failures must be treated as **verification failed**; never treat an exception as a valid outcome.

## 1. Scope of ML-DSA: digital signatures, not encryption or KEM

ML-DSA is a **post-quantum digital signature** based on module lattice problems, standardized by **FIPS 204**, with the following operations:

1. **Key generation:** creates a `privateKey` for signing and a `publicKey` for verifying.
2. **Signing:** uses `privateKey` and message bytes to produce a `signature`.
3. **Verification:** uses `publicKey`, message, and `signature` to determine whether the signature is valid.

```text
SIGNER                                            VERIFIER
──────                                            ────────
KeyPairGenerator("ML-DSA")
     │
     ├── PrivateKey [KEEP SECRET]
     │       │
     │       ▼
     │  Signature.initSign(privateKey)
     │  Signature.update(exact message bytes)
     │  Signature.sign() ──────────────── signature ──────┐
     │                                                    │
     └── PublicKey ────────── [trusted distribution] ─────┤
                                                          │
                                  message bytes ──────────┤
                                                          ▼
                                   Signature.initVerify(publicKey)
                                   Signature.update(message bytes)
                                   Signature.verify(signature)
                                              │
                                ┌─────────────┴─────────────┐
                                │                           │
                              true                     false / error
                             accept                       reject
```

**Do not confuse with ML-KEM (JEP 496):** ML-KEM establishes a **shared secret**; ML-DSA creates/verifies **signatures**. Both were added in JDK 24, yet serve **different cryptographic functions**.

A signature **does not** encrypt plaintext, conceal content, or generate symmetric keys. It only proves that the message matches the private key corresponding to the public key in use — **provided that public key has been authenticated and bound to the proper identity and authorization**.

## 2. What is bound when signing?

Signing a message does not mean signing the "intuitive meaning" of a Java object. `Signature.update(byte[])` processes a **specific byte sequence**.

For example:

```text
original payload: {"amount":1000,"currency":"VND"}
modified payload: {"amount":9000,"currency":"VND"}

Differs by at least one byte
          ↓
With the same signature, verify(modified payload, signature) → false
```

Other changes also affect signatures:

- Adding or removing a trailing newline at the end of a file.
- Changing `LF` to `CRLF` if bytes differ.
- Reordering JSON properties even when business semantics are equivalent.
- Converting from UTF-8 to another character encoding.
- Different Unicode normalization (`NFC`, `NFD`) or changing character escaping.
- Changing casing, whitespace, or punctuation.
- Transforming a file via compression, automatic transcoding, or adding a BOM.

**Rule:** signer and verifier must agree on the **exact serialization and canonicalization format**. If one side signs bytes A and the other verifies bytes B, the signature must be rejected — that is an intended security property, not an algorithm bug.

### 2.1. Signatures authenticate data, not replay protection

A payload with a completely valid signature can still be **replayed**. For instance, a signed payment request could be submitted twice, and `verify` will return `true` both times if the content is unchanged.

For protocols requiring freshness, also bind and check:

- `messageId`/nonce or sequence number with replay detection.
- `issuedAt`, `expiresAt`, and clock-skew policy.
- `audience`, `tenantId`, `purpose`, and protocol version.
- `keyId` and permissions corresponding to an authenticated key.
- Key revocation policy, key rotation, and signature acceptance windows.

These fields must be **inside the signed data**, not external metadata that an attacker can modify independently.

## 3. Three ML-DSA parameter sets and sizes per FIPS 204

| Parameter set | NIST security level | **Raw** public key | **Expanded raw** private key | **Raw** signature |
| --- | --- | ---: | ---: | ---: |
| **ML-DSA-44** | Category **2** | 1,312 bytes | 2,560 bytes | **2,420 bytes** |
| **ML-DSA-65** | Category **3** | 1,952 bytes | 4,032 bytes | **3,309 bytes** |
| **ML-DSA-87** | Category **5** | 2,592 bytes | 4,896 bytes | **4,627 bytes** |

These numbers are **FIPS 204 raw formats**. Public keys exported via `PublicKey.getEncoded()` are typically **X.509 SubjectPublicKeyInfo (SPKI)**; private keys via `PrivateKey.getEncoded()` are typically **PKCS #8**. Because those encodings include ASN.1/DER metadata, `getEncoded().length` **does not necessarily match** the raw sizes in the table.

In JDK updates supporting **seed encoding**, a private key can carry a **32-byte** seed inside the PKCS #8 structure instead of the multi-kilobyte expanded key. **Do not** compare a seed-encoded PKCS #8 key against the expanded raw size and conclude the data was truncated.

### 3.1. Parameter set names are not "signature bit lengths"

`44`, `65`, and `87` are names of **parameter sets**, and do not mean keys or signatures are 44, 65, or 87 bytes long. Do not invent names like `"SHA256withML-DSA"` expecting providers to accept them: standard `Signature` names are **`"ML-DSA"`** or parameter-set names `"ML-DSA-44"`, `"ML-DSA-65"`, and `"ML-DSA-87"`.

For new applications, select the parameter set according to **security policy, protocol, and verifying peers**, not simply by smallest default size. ML-DSA-65 is often a practical balanced choice; an application standard may mandate another set.

## 4. Java 24 APIs: names and methods that remain applicable

| API | Purpose | Example |
| --- | --- | --- |
| `KeyPairGenerator` | Generate public/private keys | `getInstance("ML-DSA")` |
| `NamedParameterSpec` | Select parameter set | `NamedParameterSpec.ML_DSA_65` |
| `Signature` | Sign/verify | `Signature.getInstance("ML-DSA")` |
| `KeyFactory` | Restore keys from encoded specs | `KeyFactory.getInstance("ML-DSA")` |
| `X509EncodedKeySpec` | Import DER/SPKI public key | `generatePublic(...)` |
| `PKCS8EncodedKeySpec` | Import DER/PKCS #8 private key | `generatePrivate(...)` |
| `SignatureException` | Report error during signing/verifying | Distinguish from `false` |
| `InvalidKeySpecException` | Report invalid encoding/key spec | Fails before verify |

In JDK 24, ML-DSA is implemented by the **SUN** provider. However, application code **should normally let JCA select the provider**:

```java
KeyPairGenerator generator = KeyPairGenerator.getInstance("ML-DSA");
Signature signer = Signature.getInstance("ML-DSA");
KeyFactory factory = KeyFactory.getInstance("ML-DSA");
```

Avoid hardcoding `"SUN"` if your organization uses another security provider, HSM, or a non-Oracle/OpenJDK Java runtime. Verify actual support via `getInstance`/provider inspection and test key interoperability, rather than assuming from a Java version alone that every provider exposes identical key types and policies.

## 5. Complete Java example: modified data must be rejected

**File:** `MlDsaIntegrityDemo.java`. This is an educational example that **runs on JDK 24** without preview flags or external libraries. It signs UTF-8 bytes, verifies the original signature, flips one byte, and verifies again.

```java
import java.nio.charset.StandardCharsets;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.PublicKey;
import java.security.Signature;
import java.security.spec.NamedParameterSpec;
import java.util.Arrays;

public class MlDsaIntegrityDemo {
    private static final String ALGORITHM = "ML-DSA";

    static byte[] sign(byte[] message, KeyPair keys) throws Exception {
        Signature signer = Signature.getInstance(ALGORITHM);
        signer.initSign(keys.getPrivate());
        signer.update(message);
        return signer.sign();
    }

    static boolean verify(PublicKey key, byte[] message, byte[] signature)
            throws Exception {
        Signature verifier = Signature.getInstance(ALGORITHM);
        verifier.initVerify(key);
        verifier.update(message);
        return verifier.verify(signature);
    }

    public static void main(String[] args) throws Exception {
        KeyPairGenerator generator =
                KeyPairGenerator.getInstance(ALGORITHM);
        generator.initialize(NamedParameterSpec.ML_DSA_65);
        KeyPair keys = generator.generateKeyPair();

        byte[] original = "order=42;amount=1000;currency=VND"
                .getBytes(StandardCharsets.UTF_8);
        byte[] signature = sign(original, keys);

        System.out.println("Signature bytes: " + signature.length);
        System.out.println("Original valid: "
                + verify(keys.getPublic(), original, signature));

        byte[] tampered = Arrays.copyOf(original, original.length);
        tampered[tampered.length - 1] ^= 1; // Modify only 1 byte.
        System.out.println("Tampered valid: "
                + verify(keys.getPublic(), tampered, signature));
    }
}
```

Run with **JDK 24**:

```bash
java --version
javac --release 24 MlDsaIntegrityDemo.java
java MlDsaIntegrityDemo
```

Expected output with a JDK provider supporting ML-DSA-65:

```text
Signature bytes: 3309
Original valid: true
Tampered valid: false
```

**Why use `StandardCharsets.UTF_8`?** Avoids relying on the machine's default charset or unintended transcoding. However, **UTF-8 alone does not solve canonicalization**: JSON data, Unicode normalization, timestamp fields, and map ordering still require shared serialization rules.

**Why create a fresh `Signature` when verifying?** `Signature` is **stateful**: `initSign/initVerify`, `update`, and `sign/verify` transition through distinct states. Creating a separate object per operation prevents state sharing across requests/threads. Never share one global `Signature` across concurrent requests.

### 5.1. Using a mismatched public key

Example added to `main`:

```java
KeyPair otherKeys = generator.generateKeyPair();
System.out.println("Different key accepted: "
        + verify(otherKeys.getPublic(), original, signature));
```

The normal result is `false`: a signature produced by `keys`'s private key does not match a different public key. This is a valuable **negative test** proving the system actually verifies against the authenticated signer's key rather than merely checking signature length.

### 5.2. Do not require two signatures over the same bytes to match

FIPS 204 supports randomized signature generation. Provider and signing-mode choices can cause two valid signatures for the **same message and same key** to have different bytes. Never write tests like:

```java
// DO NOT use as a pass/fail criterion for ML-DSA.
assert Arrays.equals(sign(data, keys), sign(data, keys));
```

Instead, **verify each signature** with the public key and check that `verify(...)` returns `true`. Tests requiring bit-for-bit determinism must use **official test vectors**, controlling algorithm, parameters, randomness, and provider behavior per specification.

## 6. Modified signatures: `false` or `SignatureException`

For `Signature.verify(byte[])`, the Java Security API specification states:

- Returns **`true`** if the signature is valid.
- Returns **`false`** if the signature does not verify.
- May throw **`SignatureException`** if the signature is improperly encoded, of the wrong type, or cannot be processed by the provider.

Therefore, **do not rely on a single return form for every byte corruption**. A bit-flipped, truncated, padded, or structurally invalid signature may be rejected in different ways across implementations.

Snippet to add to the program in Section 5:

```java
import java.security.SignatureException;

// Inside main, given original, signature, keys:
byte[] changedSignature = signature.clone();
changedSignature[0] ^= 1;

try {
    boolean accepted =
            verify(keys.getPublic(), original, changedSignature);
    System.out.println("Corrupt signature accepted: " + accepted);
    // Normally false; true must never be treated as valid.
} catch (SignatureException malformed) {
    System.out.println("Corrupt signature rejected by parser");
}
```

This is an **in-method snippet** requiring matching imports, not a standalone file. If a modified payload ever passes verification, inspect the `verify` call, key selection, exact bytes passed to `update`, and authentication boundaries — that indicates a severe bug.

### 6.1. Do not mask provider failures as success

In an HTTP API, you can return a uniform **verification failed** response to callers for both `false` and malformed signatures to avoid leaking details. Yet **in internal logs**, distinguish:

- `INVALID_SIGNATURE`: verify returned `false`.
- `MALFORMED_SIGNATURE`: bad signature encoding/size, `SignatureException`.
- `KEY_FORMAT_ERROR`: public key failed to parse.
- `CRYPTO_PROVIDER_ERROR`: algorithm or provider missing/broken; potentially a **critical configuration incident**, not merely a bad client request.

Never write `catch (Exception e) { return true; }` and never silently fall back to another algorithm when ML-DSA verification fails. **Fail closed**: do not execute sensitive operations before validating both the signature and key/issuer policy.

## 7. Error classification matrix when receiving a signature

| Scenario | Stage where error typically occurs | Proper handling |
| --- | --- | --- |
| Message bytes modified, original signature | `verify` typically returns `false` | **Reject**, discard payload |
| Signature bytes modified, length unchanged | `verify` returns `false` or may throw `SignatureException` | **Reject**, never treat matching length as valid |
| Signature truncated/shortened/appended | Input length validation or `verify` rejects format | **Reject**; enforce resource bounds before crypto |
| Well-formed public key from wrong signer | `verify` returns `false` | **Reject**, check trust/keyId |
| Corrupted DER/SPKI public key | `KeyFactory.generatePublic` may throw `InvalidKeySpecException` | **Reject before verify** |
| Public key from another algorithm | `KeyFactory` or `Signature.initVerify` rejects | **Reject**, never silently fall back |
| Corrupted PKCS #8 private key | `generatePrivate` may throw `InvalidKeySpecException` | **Do not sign**, raise key-management error |
| New private key encoding rejected by older JDK | `generatePrivate` fails despite valid bytes from newer JDK | Pick a verified compatible encoding, never hand-edit DER |
| `Signature` missing `initVerify` or bad state | `SignatureException` or state error | Fix code; do not blame sender |
| Data and signature valid, but public key untrusted | `verify` can return **`true`** | **Still reject** unless identity/authorization is verified |
| Valid signature from old request replayed | `verify` still returns `true` | Enforce anti-replay, nonce/expiration |
| Incompatible provider/parameter set | `NoSuchAlgorithmException`, `InvalidKeyException`, verify false | Lock policy and run compatibility tests |

**A `true` result only verifies the cryptographic signature**, not that the sender remains authorized, the timestamp is fresh, the account is active, or the public key belongs to the expected tenant.

## 8. Key formats: raw, X.509/SPKI, and PKCS #8 are distinct

Three representation layers are frequently confused:

1. **FIPS 204 raw ML-DSA public/private keys**: mathematical fields packed into bytes of fixed specification lengths.
2. **X.509 SubjectPublicKeyInfo**: a DER/ASN.1 wrapper containing algorithm identifier/parameters and the public key value; typically the encoding from `PublicKey.getEncoded()`.
3. **PKCS #8 PrivateKeyInfo / OneAsymmetricKey**: a DER/ASN.1 wrapper containing the algorithm and private key representation; typically the encoding from `PrivateKey.getEncoded()`.

```text
PublicKey.getEncoded()
     │
     └── X.509 / SubjectPublicKeyInfo (DER)
           ├── AlgorithmIdentifier: ML-DSA-44/65/87 OID
           └── publicKey BIT STRING: raw ML-DSA public key

PrivateKey.getEncoded()
     │
     └── PKCS #8 / OneAsymmetricKey (DER)
           ├── AlgorithmIdentifier: ML-DSA-44/65/87 OID
           └── privateKey OCTET STRING:
                  private representation per release/provider
                  (expandedKey previously; seed/both in newer releases)
```

**PKCS #8 does not automatically mean password-encrypted.** Bytes returned by `PrivateKey.getEncoded()` can be a **plaintext private key structured in DER**. Never write them directly into logs, public object storage, source code, or unprotected `*.properties` files.

### 8.1. Standard ML-DSA OIDs

Algorithm identifiers are specified in RFC 9881:

| Parameter set | OID |
| --- | --- |
| ML-DSA-44 | `2.16.840.1.101.3.4.3.17` |
| ML-DSA-65 | `2.16.840.1.101.3.4.3.18` |
| ML-DSA-87 | `2.16.840.1.101.3.4.3.19` |

Recording the OID and algorithm name in key envelopes prevents confusing `ML-DSA` with `ML-KEM`, `Ed25519`, or RSA. **Do not guess the parameter set from DER byte length**: parse the algorithm identifier and verify it via the provider.

### 8.2. PEM is only a text encoding layer, not an algorithm

For text-based configuration, **Base64-encoded DER** is commonly wrapped in PEM:

```text
-----BEGIN PUBLIC KEY-----
...Base64 of DER SubjectPublicKeyInfo...
-----END PUBLIC KEY-----
```

and for a private key:

```text
-----BEGIN PRIVATE KEY-----
...Base64 of DER PKCS #8...
-----END PRIVATE KEY-----
```

Those are **PEM marker examples**, not an actual private key. `BEGIN PRIVATE KEY` **does not ensure the payload is encrypted**; when confidentiality is required for private-key PEM, use encrypted PKCS #8, a keystore, or an HSM. Do not reuse RSA/EC markers arbitrarily for ML-DSA; interoperable encoding must follow standard OID/ASN.1 rules and system policy.

## 9. Java `KeyFactory`: restoring encoded keys accurately

The snippet below assumes an existing `keys` pair from `KeyPairGenerator` and illustrates round-tripping public/private keys through standard encodings:

```java
import java.security.KeyFactory;
import java.security.PrivateKey;
import java.security.PublicKey;
import java.security.spec.PKCS8EncodedKeySpec;
import java.security.spec.X509EncodedKeySpec;

// Example snippet inside a method that already has KeyPair keys.
KeyFactory factory = KeyFactory.getInstance("ML-DSA");

byte[] publicDer = keys.getPublic().getEncoded();
byte[] privateDer = keys.getPrivate().getEncoded();

PublicKey importedPublic =
        factory.generatePublic(new X509EncodedKeySpec(publicDer));
PrivateKey importedPrivate =
        factory.generatePrivate(new PKCS8EncodedKeySpec(privateDer));
```

Afterward, use `importedPrivate` to sign **a new message** and `importedPublic` to verify it; both must succeed on a **provider/version that supports that encoding**.

Notes:

- Keys held in an **HSM/provider disallowing export** may return `null` from `getEncoded()`. Do not force key export solely to pass through `KeyFactory`.
- `X509EncodedKeySpec` is for **SPKI public keys**, not X.509 certificates. Handling X.509 certificates is a separate workflow (`CertificateFactory`, certificate path validation).
- `PKCS8EncodedKeySpec` must receive supported DER/private-format bytes, not a raw PEM string still containing headers/footers.
- If stored as Base64/PEM, **Base64-decode and validate input** before passing bytes into the key spec.
- After exporting `privateDer`, minimize the lifetime of temporary byte arrays, avoid extra copies, and **do not** treat `Arrays.fill` as a guarantee that every copy in the heap/provider has been wiped.
- When importing external keys, **never trust a key merely because parsing succeeded**: verify origin, OID/parameter set, intended usage, and authorization.

### 9.1. Corrupted keys and exception types

```java
import java.security.KeyFactory;
import java.security.PublicKey;
import java.security.spec.InvalidKeySpecException;
import java.security.spec.X509EncodedKeySpec;

static PublicKey parsePublicKey(byte[] der) throws Exception {
    try {
        return KeyFactory.getInstance("ML-DSA").generatePublic(
                new X509EncodedKeySpec(der));
    } catch (InvalidKeySpecException invalid) {
        // Invalid DER/SPKI key, unsupported OID, or rejected by provider.
        throw new SecurityException("Invalid ML-DSA public key", invalid);
    }
}
```

This is an **illustrative method** inside a class with matching imports. Beyond `InvalidKeySpecException`, a missing algorithm/provider throws `NoSuchAlgorithmException`; that is usually a runtime configuration failure and should not be lumped unconditionally into "user sent a bad signature."

A successfully parsed public key **must still not be treated as trusted**. For signing/verifying financial records or software artifacts, the key must come from an authenticated source bound to keyId/issuer and policy.

## 10. Important PKCS #8 change in recent JDK updates

**Easy-to-miss compatibility point:** when ML-DSA debuted in **JDK 24**, the implementation's PKCS #8 private key used an encoding equivalent to **`expandedKey`**. Subsequent JDK updates implemented the ASN.1 CHOICE structure of **RFC 9881 §6**, supporting:

- **`seed`**: compact representation holding the 32-byte seed to regenerate the private key.
- **`expandedKey`**: long expanded private-key representation, suitable for initial legacy readers.
- **`both`**: carries both the seed and expanded representation per standard format.

**According to current Oracle release notes**, this update landed in **JDK 25.0.4**, **JDK 26.0.2**, and **JDK 27**, with plans/backports possible for other vendor-supported runtimes. **Do not state the change arrived only in JDK 27.** Check the exact JDK update build and vendor rather than relying solely on major version 25, 26, or 27.

When a JDK/provider supports the new encoding, the default PKCS #8 output from `KeyPairGenerator` switches to **`seed`**. Newer JDKs **can read** the older expanded form, while older JDKs lacking `seed` support **may reject** private keys exported from newer updates. Encoding affects **export/import**, **without** changing signing/verification semantics once a key object is loaded.

### 10.1. The `jdk.mldsa.pkcs8.encoding` property

On JDK builds **that include this update**, you can choose the encoding when generating/exporting private keys:

```bash
# Only when compatibility with legacy systems reading expandedKey is required.
java -Djdk.mldsa.pkcs8.encoding=expandedKey -jar signer.jar
```

Valid values are **`seed`**, **`expandedKey`**, and **`both`** (case-insensitive). The property can be configured as a **security property** or a **system property**; if both are set, the **system property takes precedence**. When unset, the default in updated JDK builds is `seed`.

**Do not copy this flag onto JDK 24 expecting JDK 24 to support all three representations.** On older runtimes, the property may simply be ignored. For backward-compatible interoperability, generate artifacts from an environment supporting the property or use the right provider API, then run round-trip tests.

### 10.2. Using `KeyFactory.translateKey` when re-encoding is needed

Oracle's release notes recommend `KeyFactory.translateKey` to convert a key object into the configured encoding instead of editing DER bytes manually:

```java
import java.security.KeyFactory;
import java.security.PrivateKey;

// On a JDK update supporting jdk.mldsa.pkcs8.encoding.
// Set the property before generating/exporting keys, e.g. via java -D...
KeyFactory factory = KeyFactory.getInstance("ML-DSA");

PrivateKey translated =
        (PrivateKey) factory.translateKey(originalPrivateKey);
byte[] pkcs8ForExport = translated.getEncoded();
```

`originalPrivateKey` is an existing private key in the method obtained from an authorized source. Test `pkcs8ForExport` against the **actual older runtime** before release; never infer from `getFormat().equals("PKCS#8")` that two releases share the same ASN.1 representation.

### 10.3. Compatibility matrix to test

| Private key exporter | Default/chosen encoding | Private key importer | Risk |
| --- | --- | --- | --- |
| JDK 24 / build without new encoding update | Legacy expanded | Same JDK line | Typically compatible |
| JDK 24 / older | Expanded | JDK with RFC 9881 update | **Typically readable** (backward compatibility) |
| JDK 25.0.4+, 26.0.2+, or updated JDK 27 | `seed` default | JDK 24 / older unsupported build | **Import may fail** |
| Updated JDK, property `expandedKey` | Expanded | Compatible older JDK | Can interoperate, **must test** |
| Other provider/HSM | Implementation-specific or non-exportable | Other runtime/provider | Must verify specific format/policy |

**Do not assume update milestones apply identically across all builds:** availability of the property/implementation depends on **JDK update release and vendor/backport**. If private keys must be shared across parties (which should generally be minimized), establish a **versioned key-format contract** and real import tests.

## 11. Valid encodings alone do not make signing and verification secure

An attacker can send their own public key alongside a valid signature. `Signature.verify` will still return **`true`** if the system verifies with the public key **supplied by the attacker**. Therefore:

1. **Public keys must be authenticated** via PKI/certificates, a trusted registry, or controlled key pinning.
2. **Issuer, `keyId`, and `tenantId`** must be validated by server policy; never trust fields inside an unverified payload to assign privileges.
3. **Revocation/rotation**: map `keyId` → identity, version, validity window, and revocation status; never accept invalidated keys.
4. **Signed content must bind purpose**. A signature approving a report must not be reusable to approve a payment due to missing domain separation.
5. **Anti-replay**: expiry, nonces, sequence numbers, and replay-state checks must run after verification.
6. **Auditing**: log `keyId`, verified public key fingerprint, and outcome; never log private keys, raw PKCS #8, or sensitive messages.

A `SignedEnvelope` might look like:

```text
SignedEnvelope:
    version       = 1
    purpose       = "purchase-order"
    tenantId      = "tenant-A"
    keyId         = "key-2026-11"
    issuedAt      = 2026-11-29T00:00:00Z
    expiresAt     = 2026-11-29T00:05:00Z
    nonce         = <unique bytes>
    payload       = <canonical bytes>
    algorithm     = "ML-DSA-65"
    signature     = <2420/3309/4627 bytes per parameter set>

Signature input = canonical, unambiguous serialization
                  of all fields to be bound
                  (excluding the signature field itself)
```

These fields are an **illustrative model**, not an RFC or standard wire format. In real protocols, prefer standardized and security-reviewed envelopes/protocols. Use **length-prefixed framing/canonical encoding** so fields cannot be confused, rather than string concatenation with delimiters that may appear in data.

## 12. Avoiding canonicalization bugs in JSON, Unicode, and streaming

**Common scenario:** a signer constructs JSON from a `Map`; the verifier parses and re-serializes it. Field order, number formatting, escaped characters, or Unicode normalization may differ:

```json
{"amount":1000,"currency":"VND"}
```

and:

```json
{"currency":"VND","amount":1000}
```

Both objects have the same business meaning but **different byte sequences**. When signing raw JSON, verification must run on the **exact signed bytes**, or both parties must follow an explicitly specified **JSON Canonicalization Scheme**.

### 12.1. Streaming large files

`Signature.update(...)` accepts data in chunks. You do not need to load an entire file into RAM:

```java
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.Signature;

static void updateFromFile(Signature signature, Path path)
        throws Exception {
    // signature has already called initSign(...) or initVerify(...).
    try (InputStream in = Files.newInputStream(path)) {
        byte[] buffer = new byte[8192];
        int count;
        while ((count = in.read(buffer)) != -1) {
            if (count > 0) {
                signature.update(buffer, 0, count);
            }
        }
    }
}
// Then call signature.sign() or signature.verify(sigBytes).
```

This is an **illustrative method to place inside a class**: the caller must initialize `Signature` properly, pass a valid path, and call `sign()` or `verify()` after updating finishes. Ensure the file cannot change between verification and consumption (**TOCTOU**), bound document size, and bind filename/type/version if required by the protocol. Never read a file to verify it and then re-open an untrusted path to act on the result.

### 12.2. Why not pre-hash and sign as an equivalent protocol?

FIPS 204 defines variants and message-processing modes, yet:

```java
Signature signer = Signature.getInstance("ML-DSA");
signer.update(MessageDigest.getInstance("SHA-256").digest(payload));
```

is **not automatically equivalent** to a standardized pre-hash variant. It signs a **32-byte digest as a separate message**, with different domain-separation and interoperability semantics. Only use external pre-hashing when the protocol explicitly specifies it and the verifier uses the identical definition. With `Signature.getInstance("ML-DSA")` in standard examples, **sign/verify the content itself per application contract**, without inventing `SHA256withML-DSA`.

## 13. Secure error-handling architecture for services

Logic can be structured in this order:

```text
Incoming HTTP / message
       │
       ├── [1] Enforce size limits, validate envelope structure
       │
       ├── [2] Resolve policy algorithm/parameter set
       │        + trusted keyId / issuer / tenant
       │
       ├── [3] Parse trusted public key (X.509/SPKI)
       │        └── bad format → REJECT
       │
       ├── [4] Build exact/canonical signed bytes
       │
       ├── [5] Signature.initVerify + update + verify
       │        ├── true → continue
       │        ├── false → REJECT
       │        └── malformed/error → REJECT, raise incident if needed
       │
       ├── [6] Check expiration/nonce/replay/authz
       │        └── fail → REJECT
       │
       └── [7] Only now execute sensitive operation
```

The API layer can return the **same generic error** for unauthenticated requests, while internal logs record **non-sensitive error codes** so operations can distinguish forged payloads from `KeyFactory`/provider incidents. Apply rate limiting to prevent CPU exhaustion from floods of large signatures.

### 13.1. Fail-closed helper example

```java
import java.security.PublicKey;
import java.security.Signature;
import java.security.SignatureException;

static boolean isValidSignature(
        PublicKey trustedKey, byte[] payload, byte[] signatureBytes)
        throws Exception {
    // Use only when trustedKey has already passed key validation.
    if (payload == null || signatureBytes == null) {
        return false;
    }

    Signature verifier = Signature.getInstance("ML-DSA");
    verifier.initVerify(trustedKey);
    verifier.update(payload);

    try {
        return verifier.verify(signatureBytes);
    } catch (SignatureException malformed) {
        // Malformed signature: verification failed.
        // Record non-sensitive metric if needed.
        return false;
    }
}
```

This helper should **not** swallow `NoSuchAlgorithmException`, `InvalidKeyException`, or unexpected provider errors and fall back to a "looser" check. Those exceptions are **propagated** so the service treats them as configuration or operational errors. Keep this method separate from **trusted key authentication** and **request authorization**, never treating a boolean `true` as sufficient to grant privileges.

## 14. JDK 24–27, provider, and deployment compatibility

| Concern | JDK 24 | JDK 25/26/27 or recent updates | Action required |
| --- | --- | --- | --- |
| `Signature.getInstance("ML-DSA")` | Available via JEP 497 | Continues support in JDKs with implementation | Test actual provider |
| `NamedParameterSpec.ML_DSA_44/65/87` | Available | Available | Lock policy by parameter set |
| `PublicKey.getEncoded()` | SPKI/X.509 | SPKI/X.509 | Interop and trust policy |
| `PrivateKey.getEncoded()` | Legacy expanded PKCS #8 equivalent | Newer updates support RFC 9881, default `seed` | Test legacy readers and encoding property |
| `KeyFactory.generatePrivate` | Reads formats supported by that runtime | Can read `seed`/`expanded`/`both` if updated | Do not treat all builds of a major version identically |
| `Signature.verify` | boolean/exception per API | API semantics preserved | Fail closed on every branch |
| Certificate/PKI ML-DSA support | Cannot be inferred from `Signature` engine | Depends on provider/CA/clients/standards | Test chain validation and real peer support |
| SHA-3/ML-DSA optimizations | Depends on CPU/JDK build | JDK 27 accelerates AVX-512 for certain workloads | Benchmark on target hardware; do not copy percentages |

**Crucially:** having `Signature("ML-DSA")` **does not prove** every `keytool`, `jarsigner`, X.509 certificate chain, TLS handshake, HSM, or legacy library accepts ML-DSA. Each layer has its own algorithms, providers, protocol standards, and policies.

JDK 24 is not an LTS release. For new development or long-term deployments, choose a vendor-maintained runtime with security patches; the exercises here use JDK 24 to explain JEP 497, while deployments must verify the **exact update release and provider on the chosen runtime**.

## 15. Essential CI test suite

### 15.1. Signatures and content

1. Generate a `KeyPair` for **ML-DSA-44/65/87**; sign and verify the exact message → `true`.
2. Flip **one byte** in the signed message → verify must not return `true`.
3. Flip one byte in the signature → `false` or `SignatureException`, **never accept**.
4. Truncate or append one byte to the signature → rejected.
5. Verify with another public key of the same parameter set → rejected.
6. Verify a signature with a mismatched parameter set/algorithm → rejected or clear error.
7. Sign the same message multiple times; **do not** assert bit-for-bit equality across signatures; each signature must verify.
8. Vary whitespace, Unicode normalization, or JSON field order in payloads → behaves strictly per specified exact-byte/canonicalization policy.
9. Test very large payloads via the streaming API with resource limits.

### 15.2. Keys and encodings

1. Round-trip **X.509/SPKI public keys** via `X509EncodedKeySpec` on target JDKs/providers.
2. Round-trip **PKCS #8 private keys** via `PKCS8EncodedKeySpec`, then sign and verify with the matching public key.
3. Corrupt/truncate DER bytes → `KeyFactory` must reject or never yield a trusted key.
4. Supply a key with another OID (ML-KEM/RSA) → must not be usable to verify ML-DSA.
5. Export keys from **JDK 24** and import on **newer JDK updates**; record compatibility.
6. Export default **`seed`** private keys from **25.0.4+/26.0.2+/27** and test importing on unpatched JDK 24 → confirm expected failure risk.
7. With `jdk.mldsa.pkcs8.encoding=expandedKey`, test export/translation and import on older JDKs using the **actual older runtime**.
8. For non-exportable providers/HSMs, confirm the system works **without** calling `getEncoded()`.
9. Verify **access controls, encryption at rest, backup/restore, rotation**, and zero logging of private bytes.

### 15.3. System and policy

1. Public keys are fetched from a **trusted registry/certificate**, never from an unauthenticated payload.
2. Valid signature with a revoked `keyId` or wrong tenant → **reject**.
3. Valid signature past `expiresAt` → **reject**.
4. Replay of the same nonce/messageId → **reject** per policy.
5. Same payload under two different `purpose` values → signature cannot be reused.
6. Envelope parser encounters malformed format → fail closed, never mark successful.
7. Missing provider or mismatched runtime version → health check fails loudly, no uncontrolled fallback.
8. Monitor p95/p99 verification latency, signature/public-key sizes, throughput, CPU, and heap under realistic workloads.

## 16. Hands-on exercises and self-assessment

**Exercise 1 — detecting modified data.** Run `MlDsaIntegrityDemo` on JDK 24+, confirming `Original valid: true` and `Tampered valid: false`. Try flipping the first/last byte, then changing Unicode normalization.

**Exercise 2 — corrupted signatures.** Flip one bit in `signature`, truncate by 1 byte, and append 1 byte; record whether each case returns `false` or `SignatureException`, and always normalize to the business outcome **rejected**.

**Exercise 3 — wrong public key test.** Create a second ML-DSA-65 key pair, sign with key A, and verify with key B. Explain why accepting a sender-supplied public key provides no identity authentication.

**Exercise 4 — `KeyFactory`.** Export an SPKI public key and PKCS #8 private key from a `KeyPair`, and re-import them via `KeyFactory`. Deliberately try decoding public DER with `PKCS8EncodedKeySpec` or private DER with `X509EncodedKeySpec` and handle the errors properly.

**Exercise 5 — parameter sets.** Test ML-DSA-44/65/87, measure signature sizes, and compare with the FIPS 204 table. Explain why `PrivateKey.getEncoded().length` may differ from the raw expanded size.

**Exercise 6 — update compatibility.** Across JDK 24, JDK 25.0.4+/26.0.2+, and JDK 27, determine the default PKCS #8 private-key encoding; test `jdk.mldsa.pkcs8.encoding=expandedKey` and `KeyFactory.translateKey` on supporting builds to export backward-compatible keys.

**Exercise 7 — verifying signed JSON.** Design canonical bytes for a `SignedEnvelope` containing `version`, `purpose`, `tenantId`, `expiresAt`, `nonce`, and `payload`; intentionally reorder properties and verify behavior.

**Exercise 8 — system decision.** A firmware update service receives a valid ML-DSA signature whose `keyId` has been revoked. Should the firmware be installed? Which checks sit **outside** `Signature.verify`?

**Exercise 9 — production incident.** A service upgrades from JDK 24 to JDK 26.0.2, exports a private key using the new default, and an older worker fails to import it. Analyze the root cause, propose a way to preserve key protection while staying compatible, and define pre-rollout tests.

**Exercise 10 — proving no preview flag is needed.** Compile the program with `javac --release 24` and run without `--enable-preview`. Explain why this is a standard capability of JEP 497, unlike certain preview APIs discussed elsewhere in the Java 24 module.

## 17. Official references, updates, and applicability

1. [OpenJDK JEP 497 — Quantum-Resistant Module-Lattice-Based Digital Signature Algorithm](https://openjdk.org/jeps/497): ML-DSA integrated as a standard feature since JDK 24.
2. [NIST FIPS 204 — Module-Lattice-Based Digital Signature Standard](https://csrc.nist.gov/pubs/fips/204/final): algorithm, parameter sets 44/65/87, public/private key and signature sizes.
3. [Oracle JDK 24 — Java Security Standard Algorithm Names](https://docs.oracle.com/en/java/javase/24/docs/specs/security/standard-names.html): `ML-DSA` and `ML-DSA-44/65/87` names, OIDs, and JCA engines.
4. [Oracle JDK 24 — `Signature` API](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/security/Signature.html): `initSign/initVerify/update/sign/verify`; `verify` may return `false` or throw `SignatureException`.
5. [Oracle JDK 24 — `NamedParameterSpec` API](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/security/spec/NamedParameterSpec.html): constants `ML_DSA_44`, `ML_DSA_65`, `ML_DSA_87`.
6. [Oracle JDK 24 — Providers](https://docs.oracle.com/en/java/javase/24/security/oracle-providers.html): SUN provider supporting ML-DSA and defaulting key generation to ML-DSA-65.
7. [Oracle JDK 25.0.4 Release Notes](https://www.oracle.com/java/technologies/javase/25-0-4-relnotes.html) and [JDK 26.0.2 Release Notes](https://www.oracle.com/java/technologies/javase/26-0-2-relnotes.html): **update releases** changing default PKCS #8 private-key encoding to `seed` and adding `jdk.mldsa.pkcs8.encoding`.
8. [Oracle JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html): continues supporting `seed/expandedKey/both`, notes compatibility impact; also covers SHA-3 optimizations affecting ML-DSA on AVX-512 CPUs.
9. [RFC 9881 — Algorithm Identifiers for ML-DSA](https://www.rfc-editor.org/rfc/rfc9881.html): X.509/SPKI, PKCS #8, ASN.1 CHOICE private-key forms, and algorithm OIDs.
10. [Oracle JDK 24 — `KeyFactory` API](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/security/KeyFactory.html), [`X509EncodedKeySpec`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/security/spec/X509EncodedKeySpec.html), [`PKCS8EncodedKeySpec`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/security/spec/PKCS8EncodedKeySpec.html): key import/export and format error handling.
11. [NIST — Post-Quantum Cryptography Project](https://csrc.nist.gov/projects/post-quantum-cryptography): track post-quantum cryptography standards and transition guidance.

**Key takeaway:** With **ML-DSA on JDK 24+**, modifying **a single byte of the message** or signature must result in **verification failure**. `Signature.verify` can return **`false` or throw `SignatureException`**, whereas malformed DER keys should be caught during `KeyFactory`/key initialization. **X.509/SPKI** is typically used for public keys and **PKCS #8** for private keys; starting in **JDK 25.0.4/26.0.2 updates** and JDK 27, default private PKCS #8 switches to **`seed`**, making backward-compatibility testing essential if older software exists. Above all, a signature should only be accepted when the **public key is trusted, message bytes match, and authorization and anti-replay checks pass**.
