# JEP 497: Implementing Quantum-Resistant ML-DSA Digital Signatures in Java 24 and Current JDKs

> **Chapter:** ML-DSA Digital Signatures  
> **Module:** `JAVA_VERSION_JAVA24` — explore Java 24 capabilities useful when developing on modern JDKs, especially post-quantum cryptography features, and how to evaluate standardization, compatibility, and upgrades.  
> **Reference date:** November 29, 2026. [JEP 497 — Quantum-Resistant Module-Lattice-Based Digital Signature Algorithm](https://openjdk.org/jeps/497) was introduced in **JDK 24** as cryptographic support in the **Java Cryptography Architecture (JCA)**. It is **not a preview or incubator feature** and **does not require `--enable-preview`**. ML-DSA is standardized in **NIST FIPS 204 (2024)**; the JCA API and the three parameter sets ML-DSA-44/65/87 remain valid in JDK 25–27. Notably, **JDK 27 changes the default PKCS #8 private key encoding**, so interoperability must be tested when exchanging keys with older JVMs.

## 1. What is ML-DSA, and what need does JEP 497 address?

**ML-DSA** stands for **Module-Lattice-Based Digital Signature Algorithm** — a public-key digital signature algorithm based on *module lattice* problems, developed from the **CRYSTALS-Dilithium** research line. It is part of the **post-quantum cryptography (PQC)** roadmap aimed at building signatures believed to be resistant to attacks from large-scale quantum computers.

A digital signature involves three main operations:

1. **Key pair generation**: a **private key** for signing and a **public key** for verification.
2. **Signing a message**: the holder of the private key creates a signature bound to the message content.
3. **Verification**: the recipient uses a **trusted** public key and the signature to detect modified content or a key mismatch.

Example use cases: signing software release manifests, messages between two services, data exchanged between systems, records requiring provenance verification, or long-term archived artifacts. However, **a signature does not encrypt the message**: the content can remain readable; nor does it **authenticate the identity** of the public key on its own or prevent replay.

### 1.1. Why are post-quantum signatures needed?

Common digital signature schemes such as RSA, ECDSA, and EdDSA rely on cryptographic problems that **Shor**-style quantum algorithms can weaken once sufficiently powerful and fault-tolerant quantum computers exist. ML-DSA uses different mathematical assumptions; **there is no proof that it is immune to all future attacks**, but it is the NIST-standardized algorithm to meet the need for post-quantum signatures.

**What does JEP 497 do?** Instead of requiring each application to implement lattice arithmetic itself, the JDK provides **standard JCA engines**:

- `KeyPairGenerator`: generates ML-DSA key pairs.
- `KeyFactory`: restores/converts keys from standard encoded formats.
- `Signature`: signs and verifies using ML-DSA.

These services are integrated through the **`SUN`** provider in Oracle/OpenJDK JDK 24 and later, allowing code to use familiar `java.security.*` APIs. This is a **JDK library/cryptographic** addition, not a new statement in the Java language.

### 1.2. Do not confuse ML-DSA with other mechanisms

| Term | Function | What is related in Java 24? |
|---|---|---|
| **ML-DSA — FIPS 204** | **Digital signature**: signing, verification, and integrity/origin checks against a trusted public key. | **JEP 497**, three parameter sets ML-DSA-44/65/87. |
| **ML-KEM — FIPS 203** | **Key encapsulation**: negotiating/establishing keying material for encryption; **does not sign**. | **JEP 496**, different API and workflow. |
| **SLH-DSA — FIPS 205** | **Hash-based** post-quantum signature, with a different design and trade-offs from ML-DSA. | Not the algorithm added by JEP 497. |
| **RSA-PSS, ECDSA, Ed25519** | Classical digital signature algorithms, widely used. | Not removed by JEP 497; migration plans need ecosystem support. |
| **AES-GCM/TLS encryption** | Protects confidentiality and integrity in an appropriate encrypted channel. | Cannot be replaced by ML-DSA; signatures and encryption solve different problems. |

## 2. NIST FIPS 204 standard and the three ML-DSA parameter sets

FIPS 204 was officially published by NIST on **August 13, 2024**. The standard describes the **key generation, signing, and verification** algorithms, permitted parameters, and cryptographic data representations. FIPS 204 currently has an errata page tracking updates; for applications subject to security compliance policies, you must verify the specification version and your organization's requirements.

### 2.1. Security levels, key sizes, and signature sizes

| Parameter set | NIST security category | Raw public key | Raw private key, expanded form | Signature |
|---|---:|---:|---:|---:|
| **ML-DSA-44** | **2** | **1,312 bytes** | **2,560 bytes** | **2,420 bytes** |
| **ML-DSA-65** | **3** | **1,952 bytes** | **4,032 bytes** | **3,309 bytes** |
| **ML-DSA-87** | **5** | **2,592 bytes** | **4,896 bytes** | **4,627 bytes** |

Source: **FIPS 204, key/signature sizes table**. These numbers are the sizes of **raw algorithm-level keying material** and signatures; they are **not** the fixed sizes of `PublicKey.getEncoded()` (X.509/SPKI) or `PrivateKey.getEncoded()` (PKCS #8), because those encodings include additional metadata and ASN.1/DER wrappers and may store a seed instead of the expanded private key on newer JDKs.

**NIST categories 2/3/5 do not mean "44/65/87 bits of security."** Those labels name the parameter sets, whereas the category is the attack-resistance level according to NIST's evaluation criteria. ML-DSA-87 has larger keying material/signatures and typically higher processing costs; **do not default to the strongest set for every message** if payload size, latency, certificates, and compatibility have not been evaluated.

### 2.2. How to choose a parameter set

- **ML-DSA-44**: consider if policy accepts category 2 and prioritizing payload/footprint matters more than higher levels.
- **ML-DSA-65**: category 3, a balanced practical choice and also the **default of the `SUN` provider's ML-DSA `KeyPairGenerator`** when initialized without parameters; in production, **select explicitly** to avoid relying on defaults.
- **ML-DSA-87**: category 5, suitable when policy requires a higher level, at the cost of larger public keys and signatures.

The final decision should follow your **threat model**, signature protection lifetime, enterprise regulations, interoperability requirements, and key management/PKI tooling. Do not build rules "based solely on byte counts" or upgrade parameters after a signature has been produced: **keys, signatures, and parameter sets must match**.

### 2.3. "Pure ML-DSA" does not mean "hash with SHA-256 then sign"

FIPS 204 distinguishes between **ML-DSA** and the **HashML-DSA** variant, which has a prehash step clearly defined by the standard. In JCA, `Signature.getInstance("ML-DSA")` represents the ML-DSA algorithm implemented by the provider.

**Do not do this yourself:**

```java
// DO NOT treat this as an equivalent substitute for signing the intact message.
byte[] digest = java.security.MessageDigest.getInstance("SHA-256")
        .digest(message);
signature.update(digest); // Signs the "digest" message, different from signing "message".
```

If an application feeds `digest` into `Signature.update`, it signs **those digest bytes themselves** as a message; this does not automatically turn into standard HashML-DSA and is no longer the same message as a verifier using the original `message`. Designing prehash/streaming/context protocols must be based on the **corresponding standard and specific provider support**, rather than inventing delimiters and claiming FIPS equivalence.

## 3. How is JEP 497 integrated into Java Security?

JCA uses a **service provider interface**: code requests an engine by **algorithm name** and the JDK selects a provider with a matching implementation.

| JCA engine | ML-DSA usage | Purpose |
|---|---|---|
| **`KeyPairGenerator`** | `KeyPairGenerator.getInstance("ML-DSA")` | Generates public/private keys; selects parameter set with `NamedParameterSpec`. |
| **`Signature`** | `Signature.getInstance("ML-DSA")` | `initSign/update/sign` or `initVerify/update/verify`. |
| **`KeyFactory`** | `KeyFactory.getInstance("ML-DSA")` | Converts `X509EncodedKeySpec` / `PKCS8EncodedKeySpec` into key objects. |
| **`java.security.spec.NamedParameterSpec`** | `ML_DSA_44`, `ML_DSA_65`, `ML_DSA_87` | Selects the parameter set for the key pair. |
| **`java.security.Provider`** | `getProvider()` / `getService(...)` | Checks which implementation is actually selected on the JVM. |

According to [Java Security Standard Algorithm Names](https://docs.oracle.com/en/java/javase/27/docs/specs/security/standard-names.html), names such as `ML-DSA` and the parameter-set-specific names `ML-DSA-44`, `ML-DSA-65`, and `ML-DSA-87` are defined for the appropriate services. **Do not** use `java.security.spec.DSAParameterSpec` (which belongs to classical DSA) to configure ML-DSA; use **`NamedParameterSpec.ML_DSA_65`** or the corresponding ML-DSA parameter set.

### 3.1. Diagram of a signed message

```mermaid
flowchart LR
    A["Message M (byte[] following convention)"] --> S["Signer: Signature ML-DSA"]
    K["ML-DSA-65 private key"] --> S
    S --> O["Signature bytes"]
    O --> V["Verifier: Signature ML-DSA"]
    A --> V
    P["Trusted public key"] --> V
    V --> R{"verify()?"}
    R -->|"true"| OK["Matching message + matching public key"]
    R -->|"false"| NO["Mismatched message / key / signature"]
```

Having `verify()` return true **only** proves that the signature is valid for the **supplied public key** and the corresponding message bytes. If an attacker generates their own key pair and sends along the new public key, verification can still return true — yet **it does not prove the identity the system expects**. Public keys must be bound through a trust store, certificates, a key distribution policy, or appropriate pinning.

## 4. Complete example: generating keys, signing, and verifying with ML-DSA-65

This example runs on **JDK 24 or later** **without any preview flags**. The output covers successful verification, detecting a tampered message, and detecting a signature verified with a mismatched key.

Create file `MldsaQuickstart.java`:

```java
import java.nio.charset.StandardCharsets;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.PublicKey;
import java.security.Signature;
import java.security.spec.NamedParameterSpec;
import java.util.Arrays;

public final class MldsaQuickstart {
    private static byte[] sign(byte[] message, java.security.PrivateKey privateKey)
            throws Exception {
        Signature signer = Signature.getInstance("ML-DSA");
        signer.initSign(privateKey);
        signer.update(message);
        return signer.sign();
    }

    private static boolean verify(
            byte[] message, byte[] signature, PublicKey publicKey)
            throws Exception {
        Signature verifier = Signature.getInstance("ML-DSA");
        verifier.initVerify(publicKey);
        verifier.update(message);
        return verifier.verify(signature);
    }

    public static void main(String[] args) throws Exception {
        KeyPairGenerator generator = KeyPairGenerator.getInstance("ML-DSA");
        generator.initialize(NamedParameterSpec.ML_DSA_65);
        KeyPair signerKeys = generator.generateKeyPair();

        byte[] message = "invoice:1024|amount:1500|currency:VND"
                .getBytes(StandardCharsets.UTF_8);

        byte[] signature = sign(message, signerKeys.getPrivate());
        boolean originalValid =
                verify(message, signature, signerKeys.getPublic());

        byte[] tampered = Arrays.copyOf(message, message.length);
        tampered[tampered.length - 1] ^= 1; // flip one byte
        boolean tamperedValid =
                verify(tampered, signature, signerKeys.getPublic());

        KeyPair otherKeys = generator.generateKeyPair();
        boolean wrongKeyValid =
                verify(message, signature, otherKeys.getPublic());

        System.out.println("Provider = "
                + Signature.getInstance("ML-DSA").getProvider().getName());
        System.out.println("Signature bytes = " + signature.length);
        System.out.println("Original valid = " + originalValid);
        System.out.println("Tampered valid = " + tamperedValid);
        System.out.println("Wrong key valid = " + wrongKeyValid);

        if (!originalValid || tamperedValid || wrongKeyValid) {
            throw new AssertionError("ML-DSA verification test failed");
        }
    }
}
```

Compile and run:

```bash
java --version
javac --version
javac --release 24 MldsaQuickstart.java
java MldsaQuickstart
```

Typical output on Oracle/OpenJDK with the SUN provider:

```text
Provider = SUN
Signature bytes = 3309
Original valid = true
Tampered valid = false
Wrong key valid = false
```

**Notes when reading the output:**

- `3309` is the **ML-DSA-65 signature size per FIPS 204**; signing with another parameter set yields a different length.
- The provider may differ from `SUN` if the environment has installed/prioritized another provider; the code uses the algorithm name so JCA selects the implementation.
- Many implementations can use randomness during signing, so **do not test by requiring two signatures to have identical byte contents**. Use `verify()` and standardized test vectors.
- For an incorrect signature, `verify(...)` returns `false` under the normal contract; **malformed input, wrong key type, or an unsupported provider** can also throw an exception. Both must be handled.
- The demo uses a fixed `String` for illustration; a real system needs a **canonical byte representation**, replay protection checks, and public key source authentication, which are covered later.

### 4.1. Selecting the parameter set and provider explicitly

If the product requires a different level, replace with:

```java
generator.initialize(NamedParameterSpec.ML_DSA_44);
// or:
generator.initialize(NamedParameterSpec.ML_DSA_87);
```

Do not change `Signature` alone while keeping an incompatible private/public key; when configured with `Signature.getInstance("ML-DSA")`, the provider relies on the key to process the corresponding parameter set.

The `SUN` provider defaults to ML-DSA-65 when `KeyPairGenerator` is not initialized; **you should still initialize explicitly** according to your system's security policy and metadata. When a specific approved provider is required:

```java
KeyPairGenerator generator =
        KeyPairGenerator.getInstance("ML-DSA", "SUN");
```

This is an **implementation-binding** choice for Oracle/OpenJDK. Do not hard-code `SUN` in a product that must support other providers/HSMs unless you have confirmed their availability. JCA automatically selects a provider according to the configured priority order when calling the overload without a provider name.

## 5. Why is signature verification alone insufficient for a secure protocol?

Suppose service A sends a signed payment record to B. A valid signature only means:

> The bytes that B verified match the signature produced by the private key corresponding to the public key B is using.

It **does not automatically guarantee** that B is using service A's public key, that the request has not already been processed, that the tenant policy is valid, or that the record has not expired.

### 5.1. Do not sign an ambiguous string or non-canonical JSON

For example, `"user=ab|role=c"` can be parsed differently if a field contains the delimiter character. With JSON, two representations with the same business meaning can differ in field order, whitespace, number encoding, or Unicode normalization.

A protocol must choose an **exact canonical byte sequence** and keep it consistent between signer and verifier:

1. Define the **schema version** and allowed algorithms/parameter sets.
2. Define field ordering, UTF-8 normalization, encoding of numbers/timestamps, and unambiguous framing.
3. Attach the **application protocol domain**, intended purpose, tenant/audience, and nonce/expiry to prevent a signature from one context from being used in another.
4. The verifier must check **expiry, nonce/message ID**, authorization, and public key trust, not just `Signature.verify`.
5. Do not treat a raw HTTP body or arbitrary serialization as the contract if intermediate layers are allowed to normalize or modify the data.

### 5.2. Length-framed canonical message pattern

This is a standalone pattern for canonicalizing payloads in a **custom application protocol**, not a way to enable native FIPS 204 context strings.

```java
import java.io.ByteArrayOutputStream;
import java.io.DataOutputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;

public final class CanonicalMessage {
    private static void putUtf8(DataOutputStream out, String value)
            throws IOException {
        byte[] bytes = value.getBytes(StandardCharsets.UTF_8);
        out.writeInt(bytes.length);
        out.write(bytes);
    }

    public static byte[] build(
            String requestId, String audience, String payload)
            throws IOException {
        ByteArrayOutputStream buffer = new ByteArrayOutputStream();
        try (DataOutputStream out = new DataOutputStream(buffer)) {
            out.writeInt(1); // schema version
            putUtf8(out, "payments.authorize.v1"); // domain separation
            putUtf8(out, requestId);
            putUtf8(out, audience);
            putUtf8(out, payload);
        }
        return buffer.toByteArray();
    }
}
```

In a real protocol, **add properly formatted expiry and nonce fields**, validate field lengths/limits, public key provenance, and recipient parsing. The sample illustrates length-prefixed fields to avoid ambiguity when delimiter characters appear; it **does not** include all replay protections or production security policies.

## 6. Managing and storing keys with `KeyFactory`

A real application should not generate a new key pair for **every** request if it is building a stable signing identity. Typically, the private key is provisioned via key management/KMS/HSM workflows, while the public key is distributed through a trusted mechanism.

JCA supports common representations:

- **`X509EncodedKeySpec`**: **SubjectPublicKeyInfo (SPKI/X.509)** for public keys.
- **`PKCS8EncodedKeySpec`**: **PKCS #8** structure containing the private key.

### 6.1. In-JVM round-trip example (without writing secrets to disk)

File `MldsaKeyRoundTrip.java`:

```java
import java.nio.charset.StandardCharsets;
import java.security.KeyFactory;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.PrivateKey;
import java.security.PublicKey;
import java.security.Signature;
import java.security.spec.NamedParameterSpec;
import java.security.spec.PKCS8EncodedKeySpec;
import java.security.spec.X509EncodedKeySpec;

public final class MldsaKeyRoundTrip {
    public static void main(String[] args) throws Exception {
        KeyPairGenerator gen = KeyPairGenerator.getInstance("ML-DSA");
        gen.initialize(NamedParameterSpec.ML_DSA_65);
        KeyPair pair = gen.generateKeyPair();

        byte[] spki = pair.getPublic().getEncoded();
        byte[] pkcs8 = pair.getPrivate().getEncoded();
        if (spki == null || pkcs8 == null) {
            throw new IllegalStateException("Provider does not allow key export");
        }

        KeyFactory factory = KeyFactory.getInstance("ML-DSA");
        PublicKey publicKey =
                factory.generatePublic(new X509EncodedKeySpec(spki));
        PrivateKey privateKey =
                factory.generatePrivate(new PKCS8EncodedKeySpec(pkcs8));

        byte[] message = "artifact:v1:sha256=demo"
                .getBytes(StandardCharsets.UTF_8);
        Signature signer = Signature.getInstance("ML-DSA");
        signer.initSign(privateKey);
        signer.update(message);
        byte[] signature = signer.sign();

        Signature verifier = Signature.getInstance("ML-DSA");
        verifier.initVerify(publicKey);
        verifier.update(message);
        if (!verifier.verify(signature)) {
            throw new AssertionError("Incompatible key round-trip");
        }

        System.out.println("SPKI bytes: " + spki.length);
        System.out.println("PKCS#8 bytes: " + pkcs8.length);
        System.out.println("Round-trip: PASS");
    }
}
```

Run:

```bash
javac --release 24 MldsaKeyRoundTrip.java
java MldsaKeyRoundTrip
```

**Do not use the length of `pkcs8` to judge whether two keys have the same security level.** PKCS #8 is an ASN.1 wrapper format and starting in JDK 27 may store either a **seed** or an **expanded key**. A very small seed-encoded private key **does not mean** the ML-DSA-65 algorithm suddenly has reduced strength.

### 6.2. The most practical change when upgrading to JDK 27

According to [Oracle JDK 27 Release Notes, JDK-8347938](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html), JDK 27 supports ML-DSA private key formats per **RFC 9881** (ASN.1 CHOICE inside PKCS #8), with the following representations:

| Private key encoding mode | Conceptual content | Scenario |
|---|---|---|
| **`seed`** | Stores the seed sufficient to regenerate the private key material. | **JDK 27 default** when generating keys; reduces private key storage size, but older JVMs may not understand it. |
| **`expandedKey`** | Stores the expanded private key material. | Equivalent to the encoding used when ML-DSA was introduced in **JDK 24**; use when compatibility with older JVMs is needed. |
| **`both`** | Contains both the seed and the expanded form. | Supported in JDK 27; requires dedicated policy and interoperability testing. |

The active encoding policy is controlled by the **security property or system property** `jdk.mldsa.pkcs8.encoding`. Allowed values: `seed`, `expandedKey`, `both` (case-insensitive); if both are set, the **system property takes precedence** over the security property.

Example on **JDK 27** when you need to generate keys encoded compatibly with older versions:

```bash
# JVM running on JDK 27, set the property at startup:
java -Djdk.mldsa.pkcs8.encoding=expandedKey MldsaKeyRoundTrip
```

**Migration rules:**

1. **JDK 27 defaults to `seed`**; older releases such as JDK 24 may **fail to read newly generated private keys** in this representation.
2. **JDK 27 can read** private keys in all three documented representations; therefore `expandedKey` keys from older JDKs can generally still be read.
3. If you need to **export new keys for an older JVM**, configure `jdk.mldsa.pkcs8.encoding=expandedKey` and, when converting existing keys, apply **`KeyFactory.translateKey`** per the release notes to produce the appropriate representation. **Test importing on the actual older JVM.**
4. Distinguish between **signing/verifying signatures** and **decoding PKCS #8 keying material**. A signature and public key may be compatible between two JVMs while a private key exported by the newer JVM cannot be imported into the older JVM.
5. Restrict how private keys are exported/moved; use a KMS/HSM or protected keystore when appropriate. **PKCS #8 does not automatically mean password-encrypted**: exporting raw bytes can expose the private key.

**Do not treat the new seed default as a transparent upgrade** for services still running JDK 24/25/26. If keys must move across JDK versions, record **source JDK, parameter set, format, provider, and encoding policy** in migration tests, not just in a README.

## 7. Public keys must be trusted — and signatures do not replace PKI

To verify a partner's signature, there must first be a way to **bind a public key to an authorized identity**:

- X.509 certificates with a **trust chain** and appropriate key usage, if the relevant PKI/TLS infrastructure **actually supports ML-DSA**.
- A list of public keys distributed via secure configuration, pinning, or an authenticated key directory.
- A key identifier referencing a key record held by a **trusted key registry**, not an arbitrary public key supplied directly in the request.
- Validity policies: rotation, revocation, tenant/role binding, and incident response.

Example of a flawed trust model:

```java
// INSUFFICIENT for authentication:
// the request carries message, signature, and a publicKey chosen by the client itself.
boolean valid = verify(message, signature, clientSuppliedPublicKey);
// valid == true does not prove the client is "payment-service".
```

Standard diagram:

```mermaid
flowchart TD
    R["Request (message, signature, keyId)"] --> K["Resolve keyId via trusted registry"]
    K --> A{"Key valid and matches tenant/audience?"}
    A -->|"No"| X["Reject"]
    A -->|"Yes"| V["Signature.verify on exact message bytes"]
    V --> C{"Cryptographic verification PASS?"}
    C -->|"No"| X
    C -->|"Yes"| P["Check authorization, expiry, nonce"]
    P --> O["Accept or reject per policy"]
```

**Having `Signature.getInstance("ML-DSA")` does not mean TLS handshakes, every CA, HSM, Java KeyStore, `keytool`, `jarsigner`, trust store system, and all CI tools immediately support ML-DSA.** Each layer has its own requirements: algorithm identifiers, X.509 certificate/CSR encoding, trust managers, providers, protocol versions, and peer support. Check the release notes/capabilities of your exact stack before deploying.

### 7.1. Do not confuse the `X509EncodedKeySpec` format with an X.509 certificate

`X509EncodedKeySpec` contains **SubjectPublicKeyInfo**, providing only the public key and the appropriate OID; it is **not** a CA-signed certificate, has no certification chain, and does not prove issuer/subject. When verification via `X509Certificate` is required, validating the chain, certificate policy, and key usage is a **separate** step from `Signature.verify`.

## 8. Managing the private key lifecycle and preventing secret leaks

**Public keys may be distributed**; **private keys must never be logged, committed to a repository, or transmitted over unprotected requests**.

Checklist:

1. **Key generation** using `KeyPairGenerator`/a trusted provider, choosing parameters by policy; do not write your own random generator or use predictable seeds.
2. **Storage** of private keys in a KMS/HSM or protected keystore, with access restricted by signing role.
3. **Export control**: `PrivateKey.getEncoded()` can return `null` for non-extractable provider keys; this is a protective feature, not a bug to "bypass."
4. **Do not Base64-encode raw PKCS #8** and treat that as encryption. Base64 is only a text representation.
5. **Do not share mutable `Signature` objects across threads**; create a separate instance per operation or manage thread confinement per the provider contract.
6. **Separate key ID and policy from the message**: which signer is authorized to sign which artifact types, with what validity window and audience?
7. **Rotation and revocation**: retain the ability to verify previously signed data with the corresponding public key, while stopping the use of revoked private keys.
8. **Backup/recovery and interoperability**: test PKCS #8 seed/expanded encoding, access permissions, and recovery on the target JVMs.

### 8.1. Note on FIPS 204 versus FIPS 140-3

Having an algorithm **conform to FIPS 204** only speaks to the **signature algorithm specification**. It **does not automatically prove that the provider/JVM/KMS in use is a FIPS 140-3 validated cryptographic module**. If the product must satisfy regulatory compliance requirements, confirm the certified module, version, and operating environment according to organizational policy.

## 9. Compatibility across JDKs and providers

| Environment | Library/API | What must be tested |
|---|---|---|
| **JDK 21/23** | Does not have the JEP 497 ML-DSA SUN implementation. | Signing/verifying ML-DSA requires a separately evaluated compatible provider/library; do not compile code relying on `NamedParameterSpec.ML_DSA_65` and run it as if older JDKs have it built in. |
| **JDK 24** | JEP 497 adds ML-DSA in the `SUN` provider; FIPS 204. | Parameter set selection, sign/verify, encoding tests, key management. |
| **JDK 25–26** | ML-DSA API continues to be supported. | Regressions, interop with source JDKs and specific providers. |
| **JDK 27** | ML-DSA API remains; **default PKCS #8 private encoding changes to seed**. | Private key import/export tests between older and newer JDKs; configure `jdk.mldsa.pkcs8.encoding` if needed; signature regressions. |
| **HSM/cloud KMS/third-party provider** | May differ in supported parameter sets, key extraction, and Signature names. | Algorithm names, OIDs, encoding, latency, rotation, FIPS module status, and failure modes. |
| **Certificate/TLS ecosystem** | Does not depend solely on JCA Signature. | X.509 path validation, certificate signature algorithms, client/server interoperability, TLS stack/vendors. |

### 9.1. Checking which provider is selected

File `MldsaProviderAudit.java`:

```java
import java.security.KeyFactory;
import java.security.KeyPairGenerator;
import java.security.Provider;
import java.security.Security;
import java.security.Signature;

public final class MldsaProviderAudit {
    public static void main(String[] args) throws Exception {
        KeyPairGenerator gen = KeyPairGenerator.getInstance("ML-DSA");
        KeyFactory factory = KeyFactory.getInstance("ML-DSA");
        Signature sig = Signature.getInstance("ML-DSA");

        System.out.println("KeyPairGenerator provider: "
                + gen.getProvider().getName());
        System.out.println("KeyFactory provider: "
                + factory.getProvider().getName());
        System.out.println("Signature provider: "
                + sig.getProvider().getName());

        for (Provider provider : Security.getProviders()) {
            if (provider.getService("Signature", "ML-DSA") != null) {
                System.out.println("Available Signature provider: "
                        + provider.getName());
            }
        }
    }
}
```

Run with **JDK 24+**:

```bash
javac --release 24 MldsaProviderAudit.java
java MldsaProviderAudit
```

If `NoSuchAlgorithmException` occurs, check the **exact runtime JDK, provider list, `java.security` configuration, and custom runtime image**. Do not work around it by adding unsupported internal JDK classes. If the system requires an approved provider, inspect `getProvider()` and **fail fast** when an out-of-policy provider is selected.

## 10. Testing interoperability and tampered content

A single `sign → verify` test in the same process only proves **one happy path**. Real systems need a test matrix:

| Test | Expectation |
|---|---|
| **ML-DSA-44, 65, 87** | Generates keys and signs/verifies for the exact parameter set; signature length matches FIPS 204. |
| **Flip one byte in message** | `verify` returns false or handles invalid input per API; modified data is never accepted. |
| **Swap public key** | A's signature does not verify against B's public key. |
| **Modify / truncate signature** | Rejected (`false` or exception for malformed data). |
| **UTF-8 and binary messages** | Both sides sign/verify the **exact same byte sequence**, not merely the same displayed String. |
| **X.509/SPKI keys** | Imports the public key and re-verifies with the target provider/stack. |
| **PKCS #8 private key JDK 24 → 27** | JDK 27 can read the legacy expanded format per documentation. |
| **PKCS #8 private key JDK 27 → 24** | The new default seed encoding may **not be accepted by JDK 24**; test `expandedKey` when needed. |
| **Other providers / HSM** | Compare OIDs, key encodings, signature formats, restrictions, and error handling. |
| **Multi-threaded** | Use a separate `Signature` per operation; do not share the mutable engine. |
| **Replayed result** | The signature may still be valid, but the business layer rejects reused or expired nonces/message IDs. |
| **Key rotation / revocation** | New keys are used for signing; old keys only verify while policy still permits. |
| **Quota/DoS** | Bound message, signature, and public key inputs; prevent forged requests from driving unbounded verification cost. |

### 10.1. Why should signatures not be compared byte-for-byte?

FIPS 204 supports strategies involving randomness and domain handling; real implementations may produce different signature bytes for the **same message and same key**. Therefore, good tests check **verify → true**, **tamper → false**, and compare against **known-answer test vectors** when validating conformance; do not pin `Base64(signature)` as a snapshot test unless the setup/algorithm/randomness source is controlled by a standardized test.

### 10.2. Choosing canonical encoding has long-term impact

For example, JSON with different whitespace but the same business content will yield **incompatible signatures** if the two sides sign different raw bytes. When signing payloads across services:

- Freeze the schema and canonicalization rules, backed by cross-language test vectors.
- Include version/algorithm/key ID/audience inside the authenticated data, with clear rules to prevent algorithm downgrade or cross-protocol replay.
- Bind trusted public keys to key ID, tenant, and intended purpose; never let clients choose a weaker algorithm.
- Never use `toString()`, default serialization, or `HashMap` iteration order as a signature format.

## 11. Performance, size, and rollout planning

ML-DSA produces larger signatures than many commonly encountered classical signature algorithms. Therefore, you must account for **packet sizes, certificates, storage footprint, bandwidth, signing/verification CPU, and caching**.

| Component | What to benchmark |
|---|---|
| **Key generation** | Key generation latency, `SecureRandom` usage, rotation frequency. |
| **Signing** | p50/p95/p99 latency on large/small messages, CPU per signature. |
| **Verification** | CPU and p99 at gateways or high-traffic endpoints. |
| **Signature payload** | 2,420/3,309/4,627 bytes + metadata/protocol framing, impact on MTU, DB columns, and event sizes. |
| **Public key distribution** | 1,312/1,952/2,592 bytes raw key plus certificate/SPKI overhead. |
| **Private key storage** | JDK 27 seed vs. expanded encoding, KMS/HSM support, backup and restore. |
| **Cross-platform runtime** | JVM vendor, JDK patch, x86/AArch64, native crypto acceleration. |

Oracle JDK 27 notes SHA-3 intrinsics improvements on **x86-64 with AVX-512**, boosting ML-DSA performance in specific microbenchmarks. **Do not extrapolate those microbenchmark ratios to every CPU or service**: network/DB workloads, payloads, providers, and other CPUs can behave very differently. Measure on the real deployment environment, holding parameter sets and load constant when comparing JDK 24/27.

### 11.1. Recommended testing roadmap

```mermaid
flowchart TD
    A["Inventory signature protocols and keys"] --> B["Select ML-DSA-44/65/87 policy"]
    B --> C["POC on JDK 24+ using JCA"]
    C --> D["Verify tampering + trusted public key"]
    D --> E["Interop SPKI/PKCS#8, JDK 24↔27"]
    E --> F["KMS/HSM/PKI and protocol compatibility"]
    F --> G["Load test CPU/latency/bandwidth"]
    G --> H["Canary, rotation, observability, rollback"]
```

**Do not perform a "big bang migration"** from RSA/ECDSA to ML-DSA if clients, certificate authorities, HSMs, or downstream services do not yet support it. Design for **algorithm agility** and a phased transition plan: during a transition period, you may need to accept multiple signature types under controlled policy, or a **well-specified** protocol-level dual/hybrid signature mechanism, rather than concatenating two signatures and assuming security.

## 12. Common troubleshooting

| Symptom | Possible cause | Resolution |
|---|---|---|
| `NoSuchAlgorithmException: ML-DSA` | Pre-24 JVM or provider lacks support / was removed from the provider list. | Check `java --version`, `getProvider()`, `Security.getProviders()`, and ensure JDK 24+. |
| `NamedParameterSpec.ML_DSA_65` does not exist | Compiling against an API target earlier than JDK 24. | Use JDK 24+ and `javac --release 24` or a newer target. |
| `InvalidAlgorithmParameterException` | Passing classical `DSAParameterSpec` or an unsuitable parameter set. | Use `NamedParameterSpec.ML_DSA_44/65/87`. |
| `InvalidKeyException` during sign/verify | Wrong key type/parameter set/provider, or mismatched private/public key. | Verify engine, parameter set, and public/private key origin and encoding. |
| `verify()` returns false | Message bytes, signature, key, or canonicalization mismatch. | Compare the exact bytes before verification, key ID, and signature format. |
| Same message produces different signature bytes | Implementation may use randomness. | Test with `verify`, not by requiring identical signature bytes. |
| JDK 27 private key fails to import on JDK 24 | JDK 27 uses PKCS #8 **seed** by default; older releases only understand expanded. | Choose `expandedKey` encoding when exporting for older JDKs; test `KeyFactory.generatePrivate`. |
| `getEncoded() == null` | HSM/non-exportable key or provider does not support raw encoding export. | Use the appropriate key handle/provider API; do not break key protection policies. |
| Using `X509EncodedKeySpec` still lacks trusted identity | SPKI is only a public key, not a certificate chain. | Validate via CA/trust store or use a trusted key registry/pinning. |
| Signature verifies on a resent request | Signatures do not include replay protection. | Bind expiry, nonce/message ID, audience, and a replay cache. |
| TLS/PKCS#12/keytool rejects ML-DSA keys | Not every component supports the algorithm/OID/format. | Check actual Java release, provider, toolchain, PKI, and peer support. |
| High verify latency at gateway | Large signature bytes/CPU cost, DoS, or overly high parameter set. | Bound inputs, rate-limit, benchmark, and select policy accordingly. |
| JDK 27 microbenchmark is faster but production is unchanged | SHA-3 intrinsic gains depend on CPU and workload. | Measure production-like p99/CPU; do not use AVX-512 numbers as an SLA. |
| Assuming system is "FIPS compliant" just by using JEP 497 | FIPS 204 algorithm != FIPS 140 validated module. | Verify compliance requirements and separate provider/module certifications. |

## 13. Testing and operations in CI/CD

### 13.1. Minimum verification checklist

```text
[ ] Record exact JDK vendor/version, provider, and ML-DSA parameter set.
[ ] Confirm KeyPairGenerator, KeyFactory, and Signature all have implementations.
[ ] Sign/verify PASSES for canonical message (exact byte[]).
[ ] Tampered message, wrong public key, and malformed signature are all rejected.
[ ] Public key is obtained from a controlled trust store or registry, never trusted from raw request.
[ ] Canonical encoding, schema version, audience, and nonce/expiry are specified.
[ ] Key/signature sizes and payload limits have been verified.
[ ] PKCS #8/SPKI interop across JDK24/25/26/27 and relevant providers.
[ ] Understand JDK27 jdk.mldsa.pkcs8.encoding policy, with migration/backup plans.
[ ] Private keys managed by appropriate KMS/HSM/keystore; never leaked in logs.
[ ] Tested key rotation, revocation, signer policy, and retry/replay handling.
[ ] Load tested signing/verifying, CPU, p95/p99, and message sizes.
[ ] If TLS/cert chains are required, tested with the exact CA/peer/PKI stack.
[ ] Rollback plan and ability to verify legacy signatures after transition are in place.
```

### 13.2. Testing across multiple JDKs with reproducible artifacts

Applications using `NamedParameterSpec.ML_DSA_*` APIs require **JDK 24+**. You can compile with:

```bash
javac --release 24 MldsaQuickstart.java
java MldsaQuickstart
```

On a JDK 27 build machine, `--release 24` ensures source/API target 24 so the code can run on JDK 24, but **it does not guarantee that PKCS #8 private keys generated by JDK 27 can be read on JDK 24**. You must test **runtime** and **input/output data** separately from source compilation.

For imported/exported key material in production, maintain a verification fixture matrix:

| Private key generated on | Export encoding | Import tested on | Expected outcome |
|---|---|---|---|
| JDK 24 | expanded form from JEP 497 era | JDK 27 | Supported per JDK 27 release notes. |
| JDK 27 | default **seed** | JDK 27 | Supported. |
| JDK 27 | default **seed** | JDK 24 | **Not guaranteed** / typically fails to import on older JDKs. |
| JDK 27 | configured **expandedKey** | JDK 24 | Oracle-recommended compatibility path; must test in real environment. |
| HSM/third-party provider | May disallow export | Other JDKs | Verify via provider/HSM workflow; do not assume raw PKCS #8 exists. |

If a test fails, distinguish **unable to parse key** from **invalid signature**: the two error types require different handling. Do not automatically generate a new key inside a retry loop when importing an existing key fails.

## 14. Self-check questions and exercises

**Exercise 1 — Right algorithm:** Is ML-DSA used for signing or establishing a shared secret? Why can't it be replaced with ML-KEM in `Signature.getInstance`? *Hint:* JEP 497 is signatures, JEP 496 is key encapsulation.

**Exercise 2 — Parameters:** Use `NamedParameterSpec.ML_DSA_44`, `ML_DSA_65`, and `ML_DSA_87` to generate three key pairs, sign the same message, and print signature lengths. Compare against the FIPS 204 table: **2,420 / 3,309 / 4,627 bytes**.

**Exercise 3 — Integrity:** Run `MldsaQuickstart`, change one byte of the message, and swap the public key. Explain why both verifications must be rejected, and why passing verification still does not prove application identity.

**Exercise 4 — Encoding:** Run `MldsaKeyRoundTrip` on JDK 24 and JDK 27. Why can `pkcs8.length` differ even though both are ML-DSA-65? *Hint:* JDK 27 defaults to seed, whereas JDK 24's encoding is expandedKey.

**Exercise 5 — Cross-version:** Export a private key from JDK 27 and import it on JDK 24. If it fails, try `-Djdk.mldsa.pkcs8.encoding=expandedKey` on JDK 27 and repeat. State the difference between **key encoding compatibility** and **signature correctness**.

**Exercise 6 — Provider:** Use `MldsaProviderAudit` to print the provider names of the three engines. If JDK 24 has the `SUN` provider but a minimal runtime image lacks support, which configurations would you check?

**Exercise 7 — Protocol:** Design a signed event containing domain, audience, timestamp, nonce, message ID, and canonical payload bytes. Describe how to prevent replay and algorithm downgrade.

**Exercise 8 — Security review:** A service accepts a public key sent by the client itself, verifies the signature, and grants admin privileges. Point out the trust-model flaw and redesign it with a trusted key lookup.

**Exercise 9 — FIPS:** Why does "algorithm conforms to FIPS 204" not prove "the JVM is a FIPS 140-3 validated cryptographic module"? Identify the additional evidence required.

**Exercise 10 — Performance:** Build a sign/verify benchmark across ML-DSA-44/65/87 under increasing load. Measure CPU, p50/p95/p99, payload bytes, and storage cost; do not draw production conclusions from a single run or AVX-512 benchmark numbers from another machine.

## 15. Summary for applying on current JDKs

**JEP 497 brings FIPS 204 ML-DSA support into JDK 24 via standard JCA**. Across JDK 24–27, you can use `KeyPairGenerator.getInstance("ML-DSA")`, select one of the three parameter sets via `NamedParameterSpec`, sign with `Signature.initSign/update/sign`, and verify with `Signature.initVerify/update/verify`. **No preview flags are needed**, nor is implementing lattice math inside your application.

For safe operation, what matters most is: **public keys must be trusted**, messages must have **canonical bytes**, private keys must be protected, replay/algorithm substitution must be prevented, and provider/PKI/KMS behavior must be thoroughly tested. **JDK 27 changes the default PKCS #8 private key encoding to `seed`**, so systems exchanging keys across JDKs must prepare controlled `expandedKey` compatibility or upgrade key readers. **ML-DSA does not replace ML-KEM or AES/TLS**, and using FIPS 204 does not automatically ensure the provider is FIPS 140 certified.

## 16. Official sources

1. [OpenJDK — JEP 497: Quantum-Resistant Module-Lattice-Based Digital Signature Algorithm](https://openjdk.org/jeps/497) — scope and decision to include ML-DSA in Java 24.
2. [Inside.java — JDK 24 Security Enhancements](https://inside.java/2025/04/08/jdk24-security-enhancements/) — SUN provider, sample JCA APIs, three parameter sets.
3. [NIST — FIPS 204 (final, August 13, 2024)](https://csrc.nist.gov/pubs/fips/204/final) and [PDF version](https://nvlpubs.nist.gov/nistpubs/FIPS/NIST.FIPS.204.pdf) — algorithm, security levels, key/signature sizes, signing/verification rules.
4. [Oracle JDK 24 — Java Security Standard Algorithm Names](https://docs.oracle.com/en/java/javase/24/docs/specs/security/standard-names.html) — standard names ML-DSA, `KeyPairGenerator`, `Signature`, `KeyFactory`.
5. [Oracle JDK 27 — Java Security Standard Algorithm Names](https://docs.oracle.com/en/java/javase/27/docs/specs/security/standard-names.html) — confirmation of current algorithm and parameter set names.
6. [Oracle JDK 27 — JDK Providers Documentation](https://docs.oracle.com/en/java/javase/27/security/oracle-providers.html) — SUN provider, ML-DSA-65 default, supported services.
7. [Oracle JDK 27 — Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html) — **JDK-8347938**, PKCS #8 seed/expandedKey/both changes; SHA-3/ML-DSA optimizations on AVX-512.
8. [RFC 9881 — Internet X.509 Public Key Infrastructure — Algorithm Identifiers for ML-DSA](https://www.rfc-editor.org/rfc/rfc9881.html) — representations of public/private keys and OIDs for interoperability.
9. [Oracle Java SE 27 — `KeyPairGenerator`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/security/KeyPairGenerator.html) — key generation, initializing parameter spec.
10. [Oracle Java SE 27 — `Signature`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/security/Signature.html) — init/update/sign/verify lifecycle, error conditions.
11. [Oracle Java SE 27 — `KeyFactory`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/security/KeyFactory.html) — importing public/private keys, `translateKey`, and key specifications.
12. [Oracle Java SE 27 — `NamedParameterSpec`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/security/spec/NamedParameterSpec.html) — `ML_DSA_44/65/87`.
13. [NIST — PQC Standardization Project](https://csrc.nist.gov/projects/post-quantum-cryptography) — background on PQC algorithm selection and official updates.
14. [Oracle JDK 27 — Security Developer's Guide](https://docs.oracle.com/en/java/javase/27/security/) — JCA/JCE architecture, providers, and key management.

> **Lesson scope:** The Java code above uses standard APIs and serves as an example for JDK 24+, but before going to production you must test against your exact JDK/provider/HSM/CA/protocol. Raw key sizes in FIPS 204 are not identical to ASN.1 encodings. Content authoring in **STEP 4** does not replace dedicated Content QA in STEP 6 or product compatibility and security testing.
