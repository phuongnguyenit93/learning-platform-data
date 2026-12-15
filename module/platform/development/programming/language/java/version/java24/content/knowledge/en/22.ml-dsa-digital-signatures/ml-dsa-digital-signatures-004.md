# Signing and Verifying Data with `java.security.Signature`

> **Chapter:** ML-DSA Digital Signatures · **Module:** `JAVA_VERSION_JAVA24` · **Updated:** November 29, 2026.  
> This lesson implements **ML-DSA per FIPS 204** with the Java Cryptography Architecture (JCA): generating key pairs, using `java.security.Signature` to sign and verify **exact byte sequences**, detecting tampered data, loading public keys, and designing trust boundaries. This capability has been available since **JDK 24** and continues to be used on JDK 25–27; this lesson does not introduce experimental or superseded legacy APIs.

## 1. ML-DSA in Java 24 and current status

**JEP 497 — Quantum-Resistant Module-Lattice-Based Digital Signature Algorithm** introduced ML-DSA in **JDK 24**. ML-DSA is a **post-quantum public-key digital signature** algorithm standardized by NIST in **FIPS 204 (08/2024)**. Across current OpenJDK/Oracle JDK releases through **JDK 27**, the **`SUN`** provider supplies `KeyPairGenerator`, `KeyFactory`, and `Signature` implementations for ML-DSA along with all three parameter sets.

| Release | ML-DSA capability | Meaning |
| --- | --- | --- |
| **JDK 24** | **JEP 497**, standard FIPS 204 implementation via JCA | `Signature.getInstance("ML-DSA")` can be used directly, not preview |
| **JDK 25 LTS** | Continues ML-DSA support | Practical choice when an updated LTS JDK is needed |
| **JDK 26–27** | Continues ML-DSA via JCA | Still requires checking providers, interoperability, and system profiles |
| JDK earlier than 24 | Does not include JEP 497 by default | Requires upgrading the JDK or validating an external compatible provider |

**No** `--enable-preview`, `--add-modules jdk.incubator.*`, or experimental flags are needed for ML-DSA on JDK 24–27. The relevant JCA APIs reside in `java.base`. **JDK 24 is non-LTS**, so new deployments in late 2026 should choose a maintained JDK and test on the **exact runtime vendor/build**.

**Three things that must stay separate:**

- **ML-DSA / FIPS 204 / JEP 497**: creates and checks **digital signatures**, providing integrity and signer authentication once the public key is trusted.
- **ML-KEM / FIPS 203 / JEP 496**: establishes a **shared secret** via key encapsulation; does not sign messages.
- **KDF/HKDF / JEP 510 (standard since Java 25)**: derives symmetric keys; does not verify signatures or validate certificates.

FIPS 204 was published on **August 13, 2024**. NIST published a list of **minor errata** in July 2026; when implementing a protocol or compliant system, check the **latest FIPS 204 specification and errata**, though this does not make ML-DSA in Java 24 deprecated.

**Sources:** [JEP 497](https://openjdk.org/jeps/497), [Inside Java — JDK 24 Security Enhancements](https://inside.java/2025/04/08/jdk24-security-enhancements/), [NIST FIPS 204](https://csrc.nist.gov/pubs/fips/204/final), [Oracle JDK 27 Providers](https://docs.oracle.com/en/java/javase/27/security/oracle-providers.html).

## 2. Signing and verification model: signatures are not encryption

An ML-DSA key pair consists of:

- **`PrivateKey`**: used only by the signer (or an authorized HSM/KMS); if exposed, an attacker can forge signatures.
- **`PublicKey`**: provided to verifiers; must be bound to a **trusted identity** through a certificate chain, trusted registry, or verified pinning process.

The signer uses the private key and the **message bytes** to create a signature. The recipient takes the valid public key, the **exact same bytes**, and the signature to verify it.

```mermaid
flowchart LR
    A["Original data"] --> B["Canonical byte encoding"]
    C["ML-DSA PrivateKey (secret)"] --> D["Signature.initSign + update + sign"]
    B --> D
    D --> E["Signature byte[]"]
    B --> F["Message bytes sent to recipient"]
    E --> G["Signature.initVerify + update + verify"]
    F --> G
    H["Trusted PublicKey"] --> G
    G --> I{"verify returns true?"}
    I -- "Yes" --> J["Check identity/policy/replay/expiry"]
    I -- "No" --> K["Reject data"]
```

**`verify(...) == true` only proves** the signature is valid under the **supplied public key** and the **updated byte sequence**. It **does not automatically prove** who owns the public key, that a certificate has not expired, that the sender is authorized to perform the action, that the message has not been *replayed*, or that the payload is valid at the business layer.

**Digital signatures do not encrypt content**: both data and public key can be public; confidentiality requires an appropriate encryption mechanism, such as AEAD with a key from a key-exchange protocol.

## 3. Parameter sets ML-DSA-44, ML-DSA-65, and ML-DSA-87

**ML-DSA-44/65/87** are **parameter sets** of the same FIPS 204 algorithm family. The suffixes **44, 65, and 87 are not key sizes in bits or signature lengths**.

| Parameter set | NIST security level | FIPS raw public key (bytes) | Raw signature (bytes) |
| --- | --- | ---: | ---: |
| **ML-DSA-44** | Level 2 | 1,312 | 2,420 |
| **ML-DSA-65** | Level 3 | 1,952 | 3,309 |
| **ML-DSA-87** | Level 5 | 2,592 | 4,627 |

These are **FIPS 204 raw representation sizes**; a public key exported via `PublicKey.getEncoded()` in **X.509 SubjectPublicKeyInfo (SPKI)** format includes additional ASN.1/algorithm-identifier structure and is therefore **larger** than the raw number. Signatures produced by an ML-DSA provider follow the signature encoding defined by FIPS 204, rather than an ASN.1 DER pair of integers as in some ECDSA algorithms.

**Common choice:** `ML-DSA-65` is a reasonable starting point for many applications targeting Level 3; in the `SUN` provider, if `KeyPairGenerator.getInstance("ML-DSA")` is used **without calling `initialize`**, it defaults to **ML-DSA-65** per Oracle documentation. Nevertheless, **call `initialize` with an explicit `NamedParameterSpec`** so protocols do not depend on provider defaults.

- `NamedParameterSpec.ML_DSA_44`
- `NamedParameterSpec.ML_DSA_65`
- `NamedParameterSpec.ML_DSA_87`

Do not choose on size alone: consider **organizational policy**, signature lifetime, bandwidth, verification cost, HSM/certificate-stack support, and partner interoperability. **Do not** switch `ML-DSA-65` to `ML-DSA-87` on one endpoint without specifying how parameters are negotiated or identified.

**Sources:** [FIPS 204](https://csrc.nist.gov/pubs/fips/204/final), [Java 27 NamedParameterSpec](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/security/spec/NamedParameterSpec.html), [Oracle JDK 27 Standard Names](https://docs.oracle.com/en/java/javase/27/docs/specs/security/standard-names.html), [RFC 9964 — ML-DSA JOSE/COSE](https://www.rfc-editor.org/rfc/rfc9964.html).

## 4. Standard `java.security.Signature` workflow

`Signature` is the general JCA API for digital signatures. For ML-DSA, select the algorithm name `"ML-DSA"` or a specific name like `"ML-DSA-65"` when supported by the provider.

| Step | Signer | Verifier | Meaning |
| --- | --- | --- | --- |
| Obtain engine | `Signature.getInstance("ML-DSA")` | `Signature.getInstance("ML-DSA")` | Requires a provider supporting FIPS 204 |
| Initialize | `initSign(privateKey)` | `initVerify(publicKey)` | Enforces the proper key role |
| Supply message | `update(bytes)` | `update(sameBytes)` | Must be the **exact same byte sequence** |
| Finish | `byte[] sig = sign()` | `boolean ok = verify(sig)` | `sign` produces bytes; `verify` checks them |
| Post-checks | Store metadata/key ID per policy | Check trust, role, policy, replay | `verify==true` alone is not enough to accept the action |

`Signature.update` has overloads accepting `byte[]`, `byte[]` with offset/length, and `ByteBuffer`. It can be called multiple times for consecutive chunks; the concatenation order must be **identical** between signing and verification.

### 4.1. Common API misuse errors

- **Omitting `initSign`/`initVerify`** before `update` or `sign`/`verify` can throw `SignatureException`.
- **Calling `initSign` with a public key** or `initVerify` with a private key violates key roles and API types.
- **Signing a Unicode string while the verifier uses a different encoding**: different bytes make `verify` return `false`.
- **Changing one byte, a space, JSON key order, or line endings** after signing: the signature no longer matches the signed data.
- **Using `SHA256withML-DSA`** as an invented JCA name: this is **not a standard ML-DSA name** in Oracle's algorithm names. Never replace a message with its SHA-256 hash and call `"ML-DSA"` assuming that gives HashML-DSA.
- **Comparing two signatures with `Arrays.equals` to check correctness**: do not do this. Output can depend on provider randomization; correctness is confirmed with `verify`.
- **Sharing a single `Signature` instance across requests or threads**: `Signature` holds state for the current message and must not be used as an unsynchronized singleton. Create a separate instance per sign/verify operation.

**Sources:** [Java 27 Signature Javadoc](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/security/Signature.html), [Java 27 Standard Algorithm Names](https://docs.oracle.com/en/java/javase/27/docs/specs/security/standard-names.html).

## 5. Runnable example: generating keys, signing, verifying, tampering, and swapping keys

The file **`MldsaSignVerifyDemo.java`** below uses only **standard Java APIs available since JDK 24**. It signs **payload bytes with a domain prefix**, testing both a modified message and a mismatched public key. No preview flags are needed.

```java
import java.nio.charset.StandardCharsets;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.PrivateKey;
import java.security.PublicKey;
import java.security.Signature;
import java.security.spec.NamedParameterSpec;
import java.util.Arrays;

public class MldsaSignVerifyDemo {
    private static byte[] contextBytes(String payload) {
        // Demo: fixed prefix so messages from other protocols are not mis-signed.
        // Real protocols should use a format with explicit version + length-prefixing.
        return ("com.example.orders/v1\n" + payload)
                .getBytes(StandardCharsets.UTF_8);
    }

    private static byte[] sign(PrivateKey key, byte[] bytes) throws Exception {
        Signature signer = Signature.getInstance("ML-DSA");
        signer.initSign(key);
        signer.update(bytes);
        return signer.sign();
    }

    private static boolean verify(PublicKey key, byte[] bytes, byte[] signature)
            throws Exception {
        Signature verifier = Signature.getInstance("ML-DSA");
        verifier.initVerify(key);
        verifier.update(bytes);
        return verifier.verify(signature);
    }

    public static void main(String[] args) throws Exception {
        KeyPairGenerator generator = KeyPairGenerator.getInstance("ML-DSA");
        generator.initialize(NamedParameterSpec.ML_DSA_65);
        KeyPair signerKeys = generator.generateKeyPair();

        byte[] message = contextBytes("order=42;amount=120000;currency=VND");
        byte[] signature = sign(signerKeys.getPrivate(), message);

        if (!verify(signerKeys.getPublic(), message, signature)) {
            throw new AssertionError("Valid signature must verify");
        }
        System.out.println("Original message: PASS");
        System.out.println("Signature size: " + signature.length + " bytes");

        byte[] tampered = message.clone();
        tampered[tampered.length - 1] ^= 1;
        if (verify(signerKeys.getPublic(), tampered, signature)) {
            throw new AssertionError("One-byte modified data must be rejected");
        }
        System.out.println("Tampered message: REJECTED");

        KeyPair differentKeys = generator.generateKeyPair();
        if (verify(differentKeys.getPublic(), message, signature)) {
            throw new AssertionError("Mismatched public key must be rejected");
        }
        System.out.println("Wrong public key: REJECTED");

        byte[] alteredSignature = Arrays.copyOf(signature, signature.length);
        alteredSignature[0] ^= 1;
        boolean accepted;
        try {
            accepted = verify(signerKeys.getPublic(), message, alteredSignature);
        } catch (java.security.SignatureException e) {
            // Provider may reject a structurally malformed signature.
            accepted = false;
        }
        if (accepted) {
            throw new AssertionError("Modified signature must be rejected");
        }
        System.out.println("Modified signature: REJECTED");
    }
}
```

Run on **JDK 24, 25, or newer** with an ML-DSA provider:

```text
java -version
javac MldsaSignVerifyDemo.java
java MldsaSignVerifyDemo
```

**Expected:** verification succeeds on the original message; tampered messages, wrong public keys, and modified signatures are rejected. Under `ML-DSA-65` per FIPS 204, the raw signature is **3,309 bytes** long (printed via `signature.length`). Demo programs never write **`PrivateKey.getEncoded()`** to the console or files.

### Why intentionally avoid `initSign(key, new SecureRandom())` in short snippets?

`Signature.initSign(PrivateKey, SecureRandom)` is a valid overload when you need to supply a randomness source per provider contract. Using `initSign(key)` lets the provider choose its configured signing mechanism. **Do not infer** from either overload that all providers produce identical deterministic or randomized signatures, and do not rely on randomness in signature bytes as a protocol entropy source.

FIPS 204 has specific rules on randomness and variants; if you must meet a specific regulatory/certification profile, verify your provider, FIPS validation/module boundary, and protocol. **Having a FIPS 204 implementation does not mean the entire product or JVM is FIPS 140-3 certified.**

## 6. Signing structured data: what exactly is being signed?

In API and event-processing systems, messages often contain JSON, metadata, timestamps, or identifier fields. **A signature authenticates bytes**, not "seemingly equivalent meaning."

For example, these two strings can be parsed as the same JSON:

```json
{"orderId":42,"status":"paid"}
```

```json
{ "status": "paid", "orderId": 42 }
```

Yet they have **different bytes**. If the first serialization is signed and the verifier re-serializes an object into the second string, `verify` will fail.

### 6.1. Choosing a canonical serialization protocol

A system should specify clearly:

- **Charset:** UTF-8; never call `String.getBytes()` using the platform default charset.
- **Version:** include the message/key-schedule version inside the **signed bytes**, not just in unauthenticated metadata.
- **Field boundaries:** length-prefixing or standard canonical JSON/CBOR; avoid concatenating `"id=1"+"23"` versus `"id=12"+"3"`.
- **Out-of-payload state:** algorithm, keyId, timestamp, audience, permissions, expiry, and transactionId must be **securely bound** into the signed bytes or a specified envelope.
- **No post-signing byte mutations:** line endings, Unicode normalization, JSON number formatting, whitespace, and field ordering must be agreed upon.
- **Never verify one object and process another:** prevent *verify one thing, execute another* bugs.

A length-prefixed example using standard Java:

```java
import java.io.ByteArrayOutputStream;
import java.io.DataOutputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;

static byte[] encodeSignedEnvelope(
        String domain, String keyId, long timestampMillis, byte[] payload)
        throws IOException {
    var output = new ByteArrayOutputStream();
    try (var data = new DataOutputStream(output)) {
        writeUtf8Field(data, domain);
        data.writeInt(1);                  // Protocol version.
        writeUtf8Field(data, "ML-DSA-65");
        writeUtf8Field(data, keyId);
        data.writeLong(timestampMillis);
        data.writeInt(payload.length);
        data.write(payload);
    }
    return output.toByteArray();
}

static void writeUtf8Field(DataOutputStream out, String text)
        throws IOException {
    byte[] value = text.getBytes(StandardCharsets.UTF_8);
    out.writeInt(value.length);           // Big-endian, unambiguous.
    out.write(value);
}
```

Place these methods **inside a class** to run them. For untrusted inputs, bound each field/payload length before allocating or decoding, and use the exact same encoding when reconstructing bytes to verify.

**Key point:** This example illustrates *application-level domain separation* using a prefix **inside the signed bytes**. It is **not** how you configure FIPS 204's internal `ctx` parameter. The JDK provider's `ML-DSA` / `ML-DSA-65` JCA names operate under the supported profile; do not assume they support `HashML-DSA` or arbitrary context parameters. If using JOSE/COSE/X.509, follow the encoding/domain rules of **that protocol standard** rather than layering an ad-hoc example format on top.

### 6.2. Why must `keyId` be paired with a trust policy?

Data sent over the network might contain `keyId="billing-signer-2026"`. However, if the sender **supplies both the `keyId` and the public key** and the verifier blindly trusts them, an attacker can:

1. Generate a new ML-DSA key pair themselves.
2. Sign forged content with their own private key.
3. Send the matching public key alongside the signature.
4. Cause a naive verifier to get `verify==true` and treat the signature as coming from the company.

**Solution:** The verifier selects the public key from a **verified trusted registry/certificate chain** by an allow-listed `keyId`, evaluating issuer, key usage, signature algorithm/parameter set, key validity, and the signer's authorization for that action type. Any public key embedded in an envelope is only a **candidate key**, never an automatically trusted key.

## 7. Handling large messages with repeated `update` calls

`Signature.update(...)` can accept consecutive byte chunks; you do not have to load multi-gigabyte files completely onto the heap. The code below demonstrates signing a **byte stream with a version prefix** from a file. Both sides must feed the **exact same bytes in the exact same order**.

```java
import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.PrivateKey;
import java.security.PublicKey;
import java.security.Signature;

public final class MldsaFileSignatures {
    private static final byte[] DOMAIN =
            "com.example.artifacts/v1\n".getBytes(StandardCharsets.UTF_8);

    private static void updateFromFile(Signature engine, Path path)
            throws IOException, java.security.SignatureException {
        byte[] buffer = new byte[64 * 1024];
        try (InputStream in = Files.newInputStream(path)) {
            int n;
            while ((n = in.read(buffer)) != -1) {
                if (n > 0) engine.update(buffer, 0, n);
            }
        }
    }

    public static byte[] signFile(Path path, PrivateKey key) throws Exception {
        Signature signer = Signature.getInstance("ML-DSA");
        signer.initSign(key);
        signer.update(DOMAIN);
        updateFromFile(signer, path);
        return signer.sign();
    }

    public static boolean verifyFile(
            Path path, PublicKey key, byte[] signature) throws Exception {
        Signature verifier = Signature.getInstance("ML-DSA");
        verifier.initVerify(key);
        verifier.update(DOMAIN);
        updateFromFile(verifier, path);
        return verifier.verify(signature);
    }
}
```

**Remaining risks with file streaming:**

- A file can change **while being read**, producing a signature over inconsistent data. For a consistent snapshot, use immutable files, atomic renames, content-addressed storage, or filesystem locking/snapshots.
- Reading a file **once to verify and a second time to process** can create a **time-of-check/time-of-use (TOCTOU)** vulnerability if the file is swapped. Process only the verified bytes or verified snapshot.
- Very large inputs pose DoS risks; enforce size limits, bytes-read caps, timeouts, client throttling, and resource quotas.
- Do not hash a file with SHA-256 and pass the digest to `Signature.update(digest)` as though it were the same ML-DSA algorithm over the original file. In that case **the signed message is the digest**, not the file; HashML-DSA under FIPS 204 has specific encoding/domain rules. Only pre-hash when a **standardized protocol and compliant provider** require it.

## 8. Public key encoding and recipient verification

Signers commonly publish public keys in **X.509 SubjectPublicKeyInfo (SPKI)** format obtained from `getEncoded()`. Java's `KeyFactory` can reconstruct a `PublicKey` from an `X509EncodedKeySpec`.

Example **using only the public key** for transfer, without exporting the private key:

```java
import java.security.KeyFactory;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.PublicKey;
import java.security.Signature;
import java.security.spec.NamedParameterSpec;
import java.security.spec.X509EncodedKeySpec;

public class MldsaPublicKeyRoundTrip {
    public static void main(String[] args) throws Exception {
        KeyPairGenerator generator = KeyPairGenerator.getInstance("ML-DSA");
        generator.initialize(NamedParameterSpec.ML_DSA_65);
        KeyPair pair = generator.generateKeyPair();

        byte[] spki = pair.getPublic().getEncoded();
        if (spki == null) {
            throw new IllegalStateException("Provider does not export SPKI");
        }

        PublicKey restored = KeyFactory.getInstance("ML-DSA")
                .generatePublic(new X509EncodedKeySpec(spki));

        byte[] data = "verified artifact bytes"
                .getBytes(java.nio.charset.StandardCharsets.UTF_8);

        Signature signer = Signature.getInstance("ML-DSA");
        signer.initSign(pair.getPrivate());
        signer.update(data);
        byte[] sigBytes = signer.sign();

        Signature verifier = Signature.getInstance("ML-DSA");
        verifier.initVerify(restored);
        verifier.update(data);
        if (!verifier.verify(sigBytes)) {
            throw new AssertionError("Failed to verify with restored public key");
        }
        System.out.println("Public key SPKI round-trip: PASS");
    }
}
```

```text
javac MldsaPublicKeyRoundTrip.java
java MldsaPublicKeyRoundTrip
```

**`X509EncodedKeySpec` is not an X.509 certificate.** It contains a **public key + algorithm identifier**, without an issuer, certificate chain, or trust policy. An X.509 `Certificate` must be validated separately via PKIX trust store/chain validation, validity period, key usage, and revocation per profile and application requirements before serving as identity proof.

JCA also provides `Signature.initVerify(Certificate)`; this method can check certain certificate key-usage constraints, yet **it does not replace `CertPathValidator`** and does not prove the certificate was issued by a trusted CA. For ML-DSA certificates, [RFC 9881](https://www.rfc-editor.org/rfc/rfc9881.html) defines algorithm identifiers for public keys and signatures; whether your PKI/CA/consumer libraries support that profile requires end-to-end testing.

### 8.1. Private keys: avoid exporting for uncontrolled copying

- `PrivateKey.getEncoded()` **may** return encoded private key bytes in some providers, but it is not needed for signing; those bytes must be treated as top-tier secrets.
- On HSM/KMS/PKCS#11 devices, keys may be **non-extractable**; verify actual provider support for ML-DSA rather than assuming every token implements FIPS 204.
- Audit policies for key creation, exportability, signing permissions, backup/restore, key rotation, key destruction, logging, and rate limits.
- Never store raw private keys in source code, public test fixtures, environment variables, or logs when a proper vault/HSM option exists.
- For provider-supported keystore files, restrict file permissions, properly protect keystore passwords/OS secret stores, and test loading **both private/public keys and certificate chains** on the target JDK.

Note that public key lengths in the FIPS 204 table are **raw format**. `spki.length` is larger, and `PrivateKey.getEncoded()` can differ from FIPS raw/seed representations. Do not rely on encoded key length to guess parameter sets without verification; inspect the algorithm identifier or authenticated metadata.

## 9. Negative tests are mandatory

Testing only `verify==true` on self-signed data is **not enough**. Before authorizing payments, installing software, or accepting signed events, verify:

| Test | Input/condition | Expected result |
| --- | --- | --- |
| **Happy path** | Matching public key and exact bytes | `verify==true` |
| **Modified payload** | Flip one byte in the message | `verify==false` |
| **Modified signature** | Flip one byte in the signature | `false` or input/provider error per contract |
| **Wrong public key** | Different key pair using the same ML-DSA-65 | `verify==false` |
| **Wrong parameter set** | Key from another set or incompatible signature name | May throw `InvalidKeyException`; must **fail closed** |
| **Wrong encoding** | UTF-8 vs. different normalization/line endings | `verify==false` |
| **Wrong domain/version** | Same payload with a different prefix | `verify==false` |
| **Truncated signature** | Shortened signature | `false` or `SignatureException` depending on provider |
| **Metadata/expiry** | Valid signature but expired or wrong audience | **Application rejects**, even if crypto verify is true |
| **Replay** | Valid signature and bytes sent again | **Application rejects** if nonce/sequence was already used |
| **Trusted key** | Valid key not in trust store/authorized role | **Reject**, never accept solely because `verify==true` |
| **Provider missing** | JDK/runtime image lacks ML-DSA provider | `NoSuchAlgorithmException`; fail closed |

### 9.1. Handle exceptions separately from `false`

`Signature.verify(byte[])` returns a **boolean** when verification completes normally. Typical mismatched data produces **`false`**; invalid state, malformed signature encoding, or implementation/provider errors can throw an exception. **Never** catch `Exception` and return `true` or ignore errors and continue processing.

```java
static boolean trustedVerify(
        java.security.PublicKey trustedKey, byte[] message, byte[] signature)
        throws java.security.GeneralSecurityException {
    // trustedKey has already been selected via trust-policy before calling here.
    java.security.Signature verifier =
            java.security.Signature.getInstance("ML-DSA");
    verifier.initVerify(trustedKey);
    verifier.update(message);
    return verifier.verify(signature);
}
```

Place this method inside a class. At the API layer, log exceptions with **error category**, request ID, and a generic reason — **never log private keys, sensitive raw signed tokens, or confidential payloads**. Provider/algorithm failures must have no "auto-accept fallback."

### 9.2. Do not reuse a `Signature` instance across sessions/requests

`Signature` is stateful: uninitialized → signing/verifying → update → sign/verify. Placing one instance in a cache/singleton and letting two virtual threads call `update` concurrently is a subtle bug: data can interleave, producing bad signatures or undefined behavior.

**Clear rule:** create a fresh `Signature.getInstance(...)` per sign/verify operation, or use a rigorously tested pooling mechanism with strict lifecycle synchronization; in most applications, per-operation instances are simpler and safer.

## 10. Key origin authentication and protocol boundaries

For an application to truly achieve **authenticity**, it needs both **cryptographic verification** and **trust binding**:

```mermaid
flowchart TD
    A["Receive payload, signature, keyId, algorithm"] --> B["Parse format with size limits"]
    B --> C["Look up keyId in trusted registry or validate PKIX"]
    C --> D{"Key authorized for this data type?"}
    D -- "No" --> E["Reject"]
    D -- "Yes" --> F["Check algorithm/parameter set against policy"]
    F --> G["Construct exact signed bytes"]
    G --> H["Signature.initVerify + update + verify"]
    H --> I{"Result true?"}
    I -- "No / exception" --> E
    I -- "Yes" --> J["Check expiry, nonce/replay, audience, permissions"]
    J --> K{"Accepted by policy?"}
    K -- "Yes" --> L["Execute action on the exact verified payload"]
    K -- "No" --> E
```

### 10.1. Signatures do not stop replay unless messages carry fresh data

A valid message **can be replayed**. The signature remains mathematically valid for old bytes. Sensitive applications should specify:

- **timestamp/expiry** included in the signed bytes and checked with clock-skew bounds.
- **transactionId/nonce/sequence number** included in the signed bytes, backed by anti-replay state (replay cache or idempotency store).
- **audience, purpose, and tenant/service ID** included in the authenticated payload.
- **Key rotation/revocation rules**: stop accepting revoked keys even though old signatures remain mathematically valid.
- **Do not confuse ML-DSA domain separation with authorization**: data prefixes help isolate protocols, but do not replace access control.

### 10.2. Hybrid/composite signatures are not "calling `Signature.setParameter` twice"

During the post-quantum transition, some systems require **two signatures** (for example, a traditional signature plus ML-DSA) or **composite signatures** under a specific profile. You cannot simply run:

```text
Signature.getInstance("ML-DSA").update(data)
Signature.getInstance("SHA256withRSA").update(data)
```

and treat it as a standard hybrid protocol merely because both algorithms exist. You must define:

- Whether **both** signatures are required to be valid or only one (preventing downgrades).
- How both are bound to the **same message transcript**, identity, and key IDs.
- Whether the wire format (CMS, JOSE, COSE, X.509) supports it.
- How identity, expiry, revocation, and anti-replay policies are enforced.

By 2026, [RFC 9964 (JOSE/COSE ML-DSA)](https://www.rfc-editor.org/rfc/rfc9964.html), [RFC 9881 (X.509 ML-DSA)](https://www.rfc-editor.org/rfc/rfc9881.html), and [RFC 9882 (CMS ML-DSA)](https://www.rfc-editor.org/rfc/rfc9882.html) have been published. In real systems, prefer **protocol standards supported by your application and partners** rather than inventing custom formats unnecessarily.

## 11. Signature sizes and operational overhead

Compared to compact Ed25519/ECDSA or smaller RSA signatures, **ML-DSA signatures are large**: roughly **2.4 KB / 3.3 KB / 4.6 KB** depending on parameter set. This has noticeable impact at millions of signatures per day.

**Theoretical storage example:**

```text
1,000,000 ML-DSA-65 signatures × 3,309 bytes
    = 3,309,000,000 bytes (approximately 3.08 GiB)
```

That figure covers **raw signature bytes only**, excluding envelopes, public keys, certificate chains, HTTP headers, Base64 (which expands size), and metadata. Accordingly, evaluate:

- **Bandwidth and storage** (JWT/JOSE/COSE, logs, audit records, offline artifacts).
- **Sign/verify latency** on the target JVM/provider/CPU; measure at steady state and with realistic payload sizes.
- **Public key and certificate chain size** when transmitted repeatedly.
- **Public key cache hit rate** and ASN.1/JSON/CBOR parsing overhead.
- **Max message/signature size limits** to prevent DoS or unbounded memory allocations.
- **Provider/hardware support** and private key management.

There is no blanket rule that "ML-DSA-44 is always fastest and should be used" if your threat model/compatibility requires Level 3/5. Pick the parameter set according to policy, **then** benchmark.

## 12. Build, runtime, providers, and compatibility

### 12.1. Checking whether the JDK supports the algorithm

```text
java -version
javac -version
```

With standard Java APIs, `java.security.KeyPairGenerator.getInstance("ML-DSA")`, `Signature.getInstance("ML-DSA")`, and `KeyFactory.getInstance("ML-DSA")` look up providers in the JCA configuration. If no provider supports it, `NoSuchAlgorithmException` is thrown; never substitute an unstandardized name or bypass verification.

Startup diagnostic code:

```java
import java.security.KeyFactory;
import java.security.KeyPairGenerator;
import java.security.Signature;

public class MldsaCapabilityCheck {
    public static void main(String[] args) throws Exception {
        System.out.println("KeyPairGenerator provider: "
                + KeyPairGenerator.getInstance("ML-DSA").getProvider().getName());
        System.out.println("Signature provider: "
                + Signature.getInstance("ML-DSA").getProvider().getName());
        System.out.println("KeyFactory provider: "
                + KeyFactory.getInstance("ML-DSA").getProvider().getName());
    }
}
```

In Oracle/OpenJDK JDKs, the **SUN** provider supplies ML-DSA. However, Java supports **pluggable providers**, so avoid hardcoding `"SUN"` in `getInstance` unless there is an explicit integration requirement. For HSM/FIPS-mode deployments, provider configurations may differ; signing policy, validation, and key-handle loading must be tested independently.

### 12.2. When using `jlink`/`jpackage`

The JCA engines in OpenJDK/Oracle JDK reside in `java.base`, but custom runtime images can omit other providers/modules required by your app (TLS/PKCS#11, X.509/LDAP, logging). Verify with:

```text
image/bin/java --list-modules
image/bin/java MldsaCapabilityCheck
```

If using `jpackage`, integration-test the application **inside the exact distributed runtime image**, not only on the full JDK of the build machine. Signature/certificate-chain sizes and public key exchange must be tested over the real protocol.

### 12.3. Certificate/toolchain stacks may not support the full profile yet

Having `Signature ML-DSA` **does not prove** every CA, browser, TLS stack, PKCS#11 token, code-signing platform, or independent verifier supports ML-DSA. ML-DSA is the signing algorithm; certificate issuance and validation also depend on **X.509 profiles, trust stores, OIDs, chain policies, and recipient acceptance**.

Therefore, when deploying ML-DSA into multi-party systems, verify **end-to-end interoperability** across specific versions of certificate libraries, protocol stacks, and HSMs/KMSs before turning off legacy compatibility paths.

## 13. Common troubleshooting

| Symptom | Causes to check | Resolution |
| --- | --- | --- |
| `NoSuchAlgorithmException: ML-DSA` | Older JDK, stripped image lacking provider, differing policy | Verify JVM/vendor/config and providers; never fail open |
| `InvalidAlgorithmParameterException` on key pair creation | Wrong `NamedParameterSpec` or provider does not support the set | Pick `ML-DSA-44/65/87` explicitly per supported params |
| `InvalidKeyException` on `initSign`/`initVerify` | Wrong key algorithm, corrupted key, or provider rejects key handle | Distinguish private/public, key type, and params; test provider |
| `verify(...) == false` after JSON round-trip | Payload serialized to different bytes | Enforce canonical serialization, charset, boundaries |
| `verify(...) == false` when moving files between Windows/Linux | `CRLF/LF` newlines or altered bytes | Sign files over stable raw bytes; avoid post-signing conversions |
| Signature validates against an unknown party's public key | Verifier accepted an embedded key without trust checking | Look up trusted key/PKIX, enforce signer authorization |
| Old signature accepted repeatedly | Missing expiry/nonce/replay tracking | Include anti-replay metadata in signed bytes |
| Signature is several KB long | Inherent property of ML-DSA | Account for FIPS sizes, Base64/ASN.1 envelope overhead |
| `SignatureException` or invalid state errors | Uninitialized engine or instance shared across threads | Use a dedicated instance per sign/verify; handle errors cleanly |
| Two `sign` calls produce different signatures | Provider may use randomness | Do not compare signature bytes directly; verify with `verify` |
| Signed SHA-256 digest while peer signed raw file | Signed **two different messages** | Agree on one protocol; do not invent HashML-DSA |
| Public key exported as SPKI while peer expects 1,952 B raw key | Mismatched key encoding | Agree on X.509 SPKI or exact wire format |
| TLS/CA rejects ML-DSA certificate | Ecosystem/profile lacks support yet | Test PKIX/protocol, transition policy |
| Private key appears in logs/heap dump | Exporting `PrivateKey.getEncoded()` or excessive object logging | Restrict export, rotate keys, follow incident response |
| App runs on JDK 24 but fails on another runtime | Different version/provider, platform, or settings | Record JDK/vendor/build, test exact environment |
| FIPS compliance rejected | Algorithm following FIPS is insufficient for certification | Verify cryptographic module boundary and compliance policy |

## 14. Checklist for deploying ML-DSA to a real service

- [ ] Confirm ML-DSA is provided since **JDK 24 (JEP 497)**, non-preview; new systems use a **maintained JDK**.
- [ ] Select the parameter set explicitly with `NamedParameterSpec.ML_DSA_44/65/87` and document the name in protocol policy.
- [ ] Generate private keys with a trusted provider/CSPRNG, manage in an appropriate vault/HSM/KMS, and never log or emit in telemetry.
- [ ] Ensure verifiers have a **trusted public key** source or full PKIX validation; never trust a public key sent alongside a signature.
- [ ] Specify the **exact bytes** being signed: charset, serialization, version, audience, purpose, keyId, expiry, nonce, and length-prefixing.
- [ ] Follow `Signature.getInstance("ML-DSA")` → `initSign/initVerify` → `update` → `sign/verify`; avoid invented names like `SHA256withML-DSA`.
- [ ] Give each sign/verify operation an independent `Signature` instance; never share a singleton across virtual threads.
- [ ] Call `Signature.update` on actual bytes; avoid ad-hoc prehashing unless following a supported profile.
- [ ] Test modified data, modified signature, mismatched key, wrong parameter set, truncated signature, and altered encoding.
- [ ] Check authorization, replay/expiry/nonce **after** cryptographic verification before executing business actions.
- [ ] Ensure no **TOCTOU** gap between verified bytes and processed bytes.
- [ ] Define key rotation/revocation and verification of historical signatures (trusted timestamps/long-term validation if needed).
- [ ] Measure signature/cert-chain sizes and verification load at realistic request rates; enforce input-size limits.
- [ ] Test the full certificate/JOSE/COSE/CMS/HSM pipeline per applicable RFCs, not just the JCA happy path.
- [ ] For compliance requirements, confirm **FIPS 140 validation and policy**, rather than inferring from "FIPS 204."
- [ ] Monitor **FIPS 204/errata** updates, JDK updates, and provider security advisories.
- [ ] Implement audit logging **without exposing private keys or sensitive data**, safely recording key ID, algorithm, version, and outcome.

## 15. Review questions

**1. Is ML-DSA used to encrypt messages?** No. ML-DSA is used for signing and verification; content is not kept confidential by a signature.

**2. Why is `Signature.verify(...) == true` not enough to trust the signer?** Because a public key supplied by an attacker can also verify a signature they created. The key must be bound to a trusted identity and checked for authorization.

**3. Is `--enable-preview` needed to sign with ML-DSA on JDK 27?** No. JEP 497 is standard algorithm support in JCA starting in JDK 24.

**4. Does `"ML-DSA-65"` mean the signature is 65 bytes long?** No. Under FIPS 204, the raw signature is **3,309 bytes** long; the parameter set provides NIST Level 3 security.

**5. What happens if the signer uses UTF-8 while the verifier uses a different charset or normalization?** The bytes differ, so the signature does not match; byte representation must be standardized.

**6. Should you hash a large file with SHA-256 first and call `Signature.update(digest)`?** Not by default. That signs the digest rather than the original file message; HashML-DSA has separate rules. For large files, feed byte chunks via `update` according to the contract.

**7. Does `X509EncodedKeySpec` authenticate the public key's identity?** No. It reconstructs a public key from SPKI; PKIX chain/trust validation is a separate step.

**8. Why must public APIs cap signature length and message size?** Because ML-DSA signatures are large, and untrusted inputs could cause DoS through unbounded allocation or parsing.

**9. Why should you not compare two signatures of the same message to test correctness?** Because randomization can yield different signature bytes. Use `verify` instead.

**10. What must be done when rotating or revoking a signing key?** Update the key registry/PKIX, policy for accepting historical signatures, validity periods, and audits, and test that revoked keys are rejected for new data.

## Official references

1. [JEP 497 — Quantum-Resistant Module-Lattice-Based Digital Signature Algorithm](https://openjdk.org/jeps/497) — ML-DSA added in **JDK 24**.
2. [Inside Java — JDK 24 Security Enhancements](https://inside.java/2025/04/08/jdk24-security-enhancements/) — official examples for `KeyPairGenerator`, `Signature`, and parameter sets.
3. [NIST FIPS 204 — Module-Lattice-Based Digital Signature Standard](https://csrc.nist.gov/pubs/fips/204/final) — ML-DSA specification and July 2026 errata.
4. [Oracle JDK 27 — JDK Providers Documentation](https://docs.oracle.com/en/java/javase/27/security/oracle-providers.html) — SUN provider supporting `ML-DSA`/`ML-DSA-44`/`ML-DSA-65`/`ML-DSA-87`; default ML-DSA-65.
5. [Java 27 — `java.security.Signature`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/security/Signature.html) — `init`, `update`, `sign`, `verify`, exceptions, and certificate overloads.
6. [Java 27 — `java.security.spec.NamedParameterSpec`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/security/spec/NamedParameterSpec.html) — parameter set constants since JDK 24.
7. [Java 27 — Security Standard Algorithm Names](https://docs.oracle.com/en/java/javase/27/docs/specs/security/standard-names.html) — standard JCA algorithm names and ML-DSA variants.
8. [Java 27 — `KeyPairGenerator`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/security/KeyPairGenerator.html) and [`KeyFactory`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/security/KeyFactory.html) — key generation and public key recovery.
9. [RFC 9881 — ML-DSA in X.509 Certificates](https://www.rfc-editor.org/rfc/rfc9881.html), [RFC 9882 — ML-DSA in CMS](https://www.rfc-editor.org/rfc/rfc9882.html) — PKI/CMS interoperability.
10. [RFC 9964 — ML-DSA for JOSE and COSE](https://www.rfc-editor.org/rfc/rfc9964.html) — algorithm names/encodings and raw sizes in web protocols.
11. [Oracle JDK 27 — Java Cryptography Architecture (JCA) Reference Guide](https://docs.oracle.com/en/java/javase/27/security/java-cryptography-architecture-jca-reference-guide.html) — provider architecture, trust, and APIs.

> **Key takeaway:** ML-DSA signatures on Java 24–27 use **standard `java.security.Signature`**, not a preview API. The workflow is **generate keys with parameter set → `initSign` → `update` exact bytes → `sign` → recipient `initVerify` → `update` same bytes → `verify`**. The mathematical result only holds security value when the public key has an **authenticated identity**, data uses canonical encoding, and the application enforces authorization, expiry, and anti-replay checks.
