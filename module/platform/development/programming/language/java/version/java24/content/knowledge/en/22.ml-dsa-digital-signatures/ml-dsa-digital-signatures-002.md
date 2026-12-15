# Parameter Sets ML-DSA-44, ML-DSA-65, and ML-DSA-87

## 1. Why does one signature algorithm have three parameter sets?

**ML-DSA** (*Module-Lattice-Based Digital Signature Algorithm*) is a digital signature algorithm based on *module lattice* problems, standardized by NIST in **FIPS 204, published on August 13, 2024**. The algorithm is designed to resist known attacks, including those from an adversary possessing a large-scale quantum computer in the future. Starting in **Java 24 (JEP 497)**, HotSpot/JDK provides ML-DSA through familiar Java cryptography APIs: `KeyPairGenerator`, `KeyFactory`, and `Signature`.

Digital signatures address two primary requirements: **origin authentication** based on a trusted public key and **detecting modification of signed content**. Signatures **do not encrypt or keep the message secret**. Nor is ML-DSA the same as **ML-KEM**: ML-KEM (FIPS 203, Java 24 JEP 496) is used to establish a shared secret, whereas ML-DSA is used to **sign and verify**.

The topic of this lesson in the **ML-DSA Digital Signatures** chapter of module **JAVA_VERSION_JAVA24** is **"Parameter Sets ML-DSA-44, ML-DSA-65, and ML-DSA-87"**. All three use the same algorithm family, while varying the security level, key and signature sizes, and deployment cost. Choosing a parameter set is a **protocol-level and operational** decision, not simply picking the largest number.

> **Current status, updated November 29, 2026:** JEP 497 introduced **ML-DSA as an officially supported cryptographic capability in JDK 24**. It is **not preview**, **does not require `--enable-preview`**, and `ML-DSA-44`, `ML-DSA-65`, and `ML-DSA-87` continue to be standard algorithm/parameter-set names in **JDK 25–27**. Do not use pre-standardization CRYSTALS-Dilithium algorithms/names and assume that key or signature bytes are compatible with **FIPS 204 ML-DSA**.

After this lesson, you will be able to:

1. Correctly interpret **NIST security levels 2/3/5**, distinguishing them from the numbers 44/65/87.
2. Compare **raw public keys**, **expanded private keys**, **signatures**, and the **32-byte seed** of FIPS 204.
3. Generate keys, sign, and verify signatures for all three parameter sets using **JCA/JDK 24+**, including testing tampered messages.
4. Understand the difference between **FIPS raw bytes** and keys obtained via `getEncoded()` in `X.509`/`PKCS#8` format.
5. Select a parameter set based on threat model, bandwidth, storage, interoperability requirements, and security policy, and plan upgrades accordingly.

Foundational sources: [NIST FIPS 204](https://csrc.nist.gov/pubs/fips/204/final), [JEP 497](https://openjdk.org/jeps/497), [Oracle JDK 24 — NamedParameterSpec](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/security/spec/NamedParameterSpec.html), [Oracle JDK 24 — JDK Providers](https://docs.oracle.com/en/java/javase/24/security/oracle-providers.html).

## 2. The three parameter sets under FIPS 204

### 2.1. Size and security level table

**The table below takes the exact raw sizes from Table 2 of NIST FIPS 204.** The unit is **bytes**, not bits; the private key size here is the specification's **expanded private key**, not `PKCS#8` or the seed form.

| Property | **ML-DSA-44** | **ML-DSA-65** | **ML-DSA-87** |
| --- | ---: | ---: | ---: |
| **NIST security category** | **2** | **3** | **5** |
| Approximate equivalent target security level | AES-128 | AES-192 | AES-256 |
| **Matrix `(k, ℓ)`** | **(4, 4)** | **(6, 5)** | **(8, 7)** |
| FIPS raw public key | **1,312 B** | **1,952 B** | **2,592 B** |
| FIPS raw expanded private key | **2,560 B** | **4,032 B** | **4,896 B** |
| FIPS raw signature | **2,420 B** | **3,309 B** | **4,627 B** |
| Seed used to regenerate private key (if seed form is chosen) | 32 B | 32 B | 32 B |
| `Signature.sign()` size with Sun provider by parameter set | 2,420 B | 3,309 B | 4,627 B |

Compare against [FIPS 204, Tables 1–2](https://nvlpubs.nist.gov/nistpubs/fips/NIST.FIPS.204.pdf), [Oracle Standard Algorithm Names JDK 24](https://docs.oracle.com/en/java/javase/24/docs/specs/security/standard-names.html), and [RFC 9964](https://www.rfc-editor.org/rfc/rfc9964.html).

**How to read security levels:** NIST categories 2/3/5 are **reference attack-difficulty tiers**, commonly described as roughly corresponding to AES-128/192/256. They do not mean `ML-DSA-44`, `ML-DSA-65`, and `ML-DSA-87` represent **44/65/87-bit keys** or that messages may only be 44/65/87 bytes long. Resistance against specific attack algorithms must be evaluated according to cryptography and current policy.

### 2.2. Meaning of 44, 65, 87

The parameter set names record **two values `(k, ℓ)`** related to the dimensions of the matrix and polynomial vectors in ML-DSA:

- **ML-DSA-44:** `k = 4` and `ℓ = 4`.
- **ML-DSA-65:** `k = 6` and `ℓ = 5`.
- **ML-DSA-87:** `k = 8` and `ℓ = 7`.

Other values such as `η`, `τ`, `β`, `γ₁`, `γ₂`, and `ω` also vary by parameter set. You **cannot** simply increase `k`/`ℓ` to invent a custom `ML-DSA-99` set; FIPS 204 defines exactly **three standard sets**. In Java, use the built-in `NamedParameterSpec` constants rather than constructing custom parameter sets unsupported by providers.

### 2.3. Two important technical observations

1. **Signatures are larger than public keys.** With ML-DSA-65, a signature is roughly **3.3 KB**, whereas the raw public key is roughly **1.95 KB**. When signing many small messages, **signature bytes** can become the majority of the message size.
2. **A private key can be represented by a 32-byte seed**, yet being regenerable from a seed **does not change** the FIPS 204 expanded secret key size. How private keys are stored in Java/JCA/PKCS#8 depends on **format and provider**; do not treat "`kp.getPrivate().getEncoded().length == 2_560`" as an API contract.

## 3. Which digital signature model does ML-DSA follow?

```mermaid
flowchart TD
    P[Select parameter set: 44 / 65 / 87] --> K[KeyPairGenerator: private + public key]
    K --> A[Signer holds private key]
    K --> B[Verifier receives trusted public key]
    A --> S[Signature.update message bytes, then sign]
    S --> R[Message + signature + algorithm / key ID]
    R --> V[Verifier: Signature.update and verify]
    B --> V
    V --> T{Valid signature and trusted public key?}
    T -->|Yes| OK[Authenticate content per key / protocol]
    T -->|No| BAD[Reject and report error]
```

**Having the same parameter set on both sides** is necessary but not sufficient. The verifier must also use the **signer's genuine public key**, understand **how the message is encoded**, check the key's intended usage, and trust the key distribution source or certificate.

In a production application:

- The **Private key** is held exclusively by the signer and is a sensitive asset.
- The **Public key** can be distributed via certificates, key metadata, or an authenticated protocol, but must not be trusted automatically merely because a public key arrived over the network.
- The **Signed message** is an exact byte sequence: differing by a single byte, adding a newline, changing character encoding, or reordering fields can cause `verify` to return `false`.
- The **Algorithm/parameter set** must be explicitly stated in protocol metadata or the key format; never let untrusted input arbitrarily choose the security level.

> **Do not confuse with ML-KEM:** ML-KEM-512/768/1024 are parameter sets of the key encapsulation mechanism, not the three ML-DSA sets. You cannot use `KeyPairGenerator.getInstance("ML-KEM")` in place of `Signature.getInstance("ML-DSA")`.

## 4. Which parameter set should you choose?

### 4.1. Selection principles

| Scenario | Parameter set to consider | Rationale and constraints |
| --- | --- | --- |
| Very constrained bandwidth/links, still needing post-quantum security at **category 2** | **ML-DSA-44** | Smallest public key and signature of the three; confirm policy/protocol actually permits it |
| System needing a balance between size and **category 3** security target | **ML-DSA-65** | The middle tier; **the SUN provider uses 65 as default if uninitialized**, though production code should select explicitly |
| Organizational policy/requirements matching **category 5**, signed data needing long-term protection | **ML-DSA-87** | Highest target security level of the three; largest public key, private key, and signature |
| Protocol/certificate profile specifies one exact parameter set | **Follow the protocol**, do not guess | Mismatches can render signatures/certificates incompatible; "stronger security" does not substitute for the algorithm identifier |
| Currently using RSA/ECDSA/Ed25519 and needing PQC migration | **Follow roadmap and two-sided support** | Do not swap one `Signature` field and assume PKI, JWT, and clients fully support it |

**Do not turn the table above into a blanket recommendation that every application should choose ML-DSA-65.** Set 65 is a common balanced choice and the *SUN provider default when unspecified*, but the final decision must rest on threat model, protocol standards, key governance policy, protection lifetime, and interoperability.

### 4.2. Calculating storage and wire-format impact

For **10,000 independent signatures**, counting **FIPS 204 raw signature bytes only**, excluding envelopes, JSON, Base64, metadata, public keys, or certificate chains:

| Parameter set | Single signature | 10,000 signatures |
| --- | ---: | ---: |
| ML-DSA-44 | 2,420 B | **24.20 MB** |
| ML-DSA-65 | 3,309 B | **33.09 MB** |
| ML-DSA-87 | 4,627 B | **46.27 MB** |

This is an **illustrative multiplication**, not a benchmark or production measurement. On the wire:

- **Base64url** encoding in JWT/JOSE inflates the signature value by roughly one-third; final length also depends on padding-omission rules.
- **X.509** certificates contain multiple ASN.1 fields, with the signature and public key wrapped in PKIX structures; do not infer certificate size directly from `rawKeySize`.
- With many individually signed messages, storage/transit volume can grow into MBs or GBs; check **HTTP header limits, message queue limits, gateways/proxies, MTU fragmentation**, memory buffers, and verification capacity.

### 4.3. There is no single "fastest set" for every CPU

Stronger levels generally increase sizes and **arithmetic cost**, but actual `sign`/`verify` timing rankings depend on JDK build, provider, CPU vector extensions, warmup counts, randomness policy, and even key caching. Do not claim ML-DSA-44 is always faster in every phase or that ML-DSA-87 is "only 10% slower" without measuring.

**Benchmarks should measure separately**: key generations/sec, signs/sec, verifications/sec, P95/P99 latency, allocations, CPU, serialized message sizes, and behavior single-threaded as well as multi-threaded. For microbenchmarking, use JMH or a proper benchmarking harness; do not use `System.nanoTime()` on **a single** signing call to draw production conclusions.

## 5. Java 24: Standard APIs to select 44, 65, or 87

Java does not require an ML-DSA-specific package outside JCA to select a parameter set:

| Task | JDK 24 API | Common values |
| --- | --- | --- |
| Select parameter set | `java.security.spec.NamedParameterSpec` | `ML_DSA_44`, `ML_DSA_65`, `ML_DSA_87` |
| Generate key pair | `java.security.KeyPairGenerator` | `getInstance("ML-DSA")` then `initialize(spec)` |
| Sign and verify | `java.security.Signature` | `getInstance("ML-DSA")`, `initSign`/`initVerify`, `update`, `sign`/`verify` |
| Read/restore encoded keys | `java.security.KeyFactory` | `getInstance("ML-DSA")`, `X509EncodedKeySpec`, `PKCS8EncodedKeySpec` when provider supports them |
| Select parameter set explicitly via algorithm name | JCA Standard Algorithm Names | `"ML-DSA-44"`, `"ML-DSA-65"`, `"ML-DSA-87"` |

The **SUN provider** in JDK 24 provides `KeyPairGenerator`/`KeyFactory`/`Signature` for `ML-DSA` and the three specific names; see [Oracle JDK 24 Providers](https://docs.oracle.com/en/java/javase/24/security/oracle-providers.html). **Do not** hardcode provider name `"SUN"` if the project must run across multiple JVM vendors/HSMs: obtain instances via `getInstance("ML-DSA")`, then verify the provider and policy in the target environment.

### 5.1. Why call `initialize(NamedParameterSpec...)`?

In the SUN provider, if you call:

```java
KeyPairGenerator generator = KeyPairGenerator.getInstance("ML-DSA");
KeyPair pair = generator.generateKeyPair(); // SUN provider: defaults to ML-DSA-65
```

then **SUN uses ML-DSA-65** when no initialization parameters are given. However, **JCA allows providers to have their own defaults or change them in the future**; to enforce security requirements consistently, always write:

```java
KeyPairGenerator generator = KeyPairGenerator.getInstance("ML-DSA");
generator.initialize(NamedParameterSpec.ML_DSA_87);
KeyPair pair = generator.generateKeyPair();
```

Selecting via `NamedParameterSpec` prevents a new environment from silently switching parameter sets simply because provider configuration changed. **Do not** pass integers `44`, `65`, `87` into `initialize(int keysize)`: those names are **not key bit lengths**.

## 6. Standalone example: creating and verifying signatures across all three sets

The `MldsaParameterSets24.java` file below uses **official Java 24 JCA**, creates a separate key pair for each set, signs the exact same message, verifies that the original message is valid, and verifies that a **tampered message** is no longer valid. It prints only the parameter set name, signature length, and verification outcomes; **it never prints private keys**.

```java
import java.nio.charset.StandardCharsets;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.SecureRandom;
import java.security.Signature;
import java.security.spec.NamedParameterSpec;
import java.util.List;

public class MldsaParameterSets24 {
    record Choice(NamedParameterSpec params, int signatureBytes) { }

    public static void main(String[] args) throws Exception {
        byte[] message = "orders:v1:order-42:approved"
                .getBytes(StandardCharsets.UTF_8);
        List<Choice> choices = List.of(
                new Choice(NamedParameterSpec.ML_DSA_44, 2420),
                new Choice(NamedParameterSpec.ML_DSA_65, 3309),
                new Choice(NamedParameterSpec.ML_DSA_87, 4627)
        );

        for (Choice choice : choices) {
            KeyPairGenerator keygen = KeyPairGenerator.getInstance("ML-DSA");
            keygen.initialize(choice.params(), new SecureRandom());
            KeyPair keys = keygen.generateKeyPair();

            Signature signer = Signature.getInstance("ML-DSA");
            signer.initSign(keys.getPrivate());
            signer.update(message);
            byte[] signatureBytes = signer.sign();

            Signature verifier = Signature.getInstance("ML-DSA");
            verifier.initVerify(keys.getPublic());
            verifier.update(message);
            boolean validOriginal = verifier.verify(signatureBytes);

            byte[] modified = message.clone();
            modified[0] ^= 1; // flip 1 bit, for testing only
            Signature verifierForModified = Signature.getInstance("ML-DSA");
            verifierForModified.initVerify(keys.getPublic());
            verifierForModified.update(modified);
            boolean validModified = verifierForModified.verify(signatureBytes);

            if (signatureBytes.length != choice.signatureBytes()
                    || !validOriginal || validModified) {
                throw new AssertionError("ML-DSA check failed: "
                        + choice.params().getName());
            }

            System.out.printf(
                    "%s: signature=%d bytes, original=%s, modified=%s%n",
                    choice.params().getName(),
                    signatureBytes.length,
                    validOriginal,
                    validModified);
        }
    }
}
```

**On JDK 24:**

```bash
java --version
javac --version
javac --release 24 MldsaParameterSets24.java
java MldsaParameterSets24
```

**No `--enable-preview` needed**: JEP 497's ML-DSA is an official JCA capability since Java 24. The example can also be compiled on **JDK 25–27** with `javac MldsaParameterSets24.java` and run with `java MldsaParameterSets24`.

Expected logical output when the JDK has a FIPS 204-compliant ML-DSA provider:

```text
ML-DSA-44: signature=2420 bytes, original=true, modified=false
ML-DSA-65: signature=3309 bytes, original=true, modified=false
ML-DSA-87: signature=4627 bytes, original=true, modified=false
```

**What the example proves:** correctly choosing the three sets, producing standard-length signatures, verifying against the matching public key, and detecting modified content. It **does not yet** prove the signer's identity if the public key has not been distributed over an **authenticated channel**, does not validate certificate chains, and does not test a real network protocol.

### 6.1. Must signatures always be identical when re-signing the same message?

**Do not rely on equality between two signature byte arrays**. FIPS 204 specifies rules regarding randomized/deterministic choices during signing; provider behavior, randomness generation, and parameter handling are implementation/protocol concerns. The right criterion in production is that **`Signature.verify` succeeds** for the same message and public key, not that two `sign` calls produce identical bytes.

## 7. Example: transmitting a public key via X.509 encoding and verifying

In real systems, the signature verifier usually **does not hold the `PublicKey` object the signer used in the same JVM**. It receives the public key bytes in a standard format, verifies a trusted source, and reconstructs the key with `KeyFactory`.

`MldsaPublicKeyImport24.java` demonstrates **ML-DSA-65** specifically:

```java
import java.nio.charset.StandardCharsets;
import java.security.KeyFactory;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.PublicKey;
import java.security.Signature;
import java.security.spec.NamedParameterSpec;
import java.security.spec.X509EncodedKeySpec;

public class MldsaPublicKeyImport24 {
    public static void main(String[] args) throws Exception {
        KeyPairGenerator generator = KeyPairGenerator.getInstance("ML-DSA");
        generator.initialize(NamedParameterSpec.ML_DSA_65);
        KeyPair keys = generator.generateKeyPair();

        byte[] payload = "manifest:v1:artifact-0123"
                .getBytes(StandardCharsets.UTF_8);

        Signature signer = Signature.getInstance("ML-DSA");
        signer.initSign(keys.getPrivate());
        signer.update(payload);
        byte[] signed = signer.sign();

        // SubjectPublicKeyInfo (X.509 DER), NOT raw FIPS public key.
        byte[] spki = keys.getPublic().getEncoded();
        if (spki == null) {
            throw new IllegalStateException("Public key is not exportable");
        }

        KeyFactory factory = KeyFactory.getInstance("ML-DSA");
        PublicKey imported = factory.generatePublic(
                new X509EncodedKeySpec(spki));

        Signature verifier = Signature.getInstance("ML-DSA");
        verifier.initVerify(imported);
        verifier.update(payload);
        if (!verifier.verify(signed)) {
            throw new AssertionError("Signature verification failed");
        }

        System.out.printf(
                "ML-DSA-65: signature=%d B, SPKI=%d B, verified=true%n",
                signed.length, spki.length);
    }
}
```

Commands to run on **JDK 24**:

```bash
javac --release 24 MldsaPublicKeyImport24.java
java MldsaPublicKeyImport24
```

**Do not assert `spki.length == 1952`.** The **1,952 B** value in the FIPS 204 table is the **raw public key**; `X509EncodedKeySpec` wraps it in an **ASN.1 SubjectPublicKeyInfo** structure containing an algorithm identifier/OID and other encoding fields. `spki.length` will be **greater than** 1,952 B. Likewise, a private key via `PKCS8EncodedKeySpec` does not mean `getEncoded()` is exactly **4,032 B** — it may contain the **seed form** and ASN.1 metadata.

**This only demonstrates format conversion**, not a key-source authentication workflow. In production, before accepting an imported public key, you must check **certificates, pinned fingerprints, an authenticated key registry, or trust policy**. A valid signature under a public key handed directly to the verifier by an attacker **does not** verify the signer the system expects.

## 8. Private key sizes, seeds, and encoding layers

To avoid mistakes when designing database schemas, HSM APIs, or key-exchange protocols, distinguish at least **four sizes**:

1. **FIPS 204 raw public key:** 1,312 / 1,952 / 2,592 bytes depending on parameter set.
2. **FIPS 204 expanded private key:** 2,560 / 4,032 / 4,896 bytes.
3. **Seed sufficient to regenerate the key pair:** 32 bytes in seed representations supported by the standard/protocol.
4. **`PublicKey.getEncoded()` / `PrivateKey.getEncoded()`:** typically **X.509 SubjectPublicKeyInfo DER** / **PKCS#8 DER**, including OID, metadata, and potentially different private key representations; **never** assume equality with the raw sizes in the FIPS table.

```text
A signer's ML-DSA-65 keys
    ├─ Raw public key (FIPS 204): 1,952 bytes
    ├─ Expanded private key (FIPS 204): 4,032 bytes
    ├─ Key generation seed: 32 bytes
    ├─ X.509 SubjectPublicKeyInfo: ASN.1 wrapper + public key
    └─ PKCS#8 PrivateKeyInfo: ASN.1 wrapper + secret key representation

One FIPS 204 ML-DSA-65 signature: 3,309 bytes
    └─ When sent over JOSE/JWS: Base64url-encoded plus JSON metadata
```

**Note on seeds:** the 32-byte seed is a **secret** and can regenerate the entire key. It is **not** a public key, not a harmless `salt`, and should not be printed/logged. Do not implement seed expansion algorithms from the specification yourself when JCA/PKCS#8 already supports standard formats. When using an HSM or non-exportable keys, `getEncoded()` may return `null`: that is a key-protection feature, not a bug to "bypass" with reflection.

### 8.1. OIDs and X.509 interoperability

The OIDs for ML-DSA by parameter set are:

| Set | OID (`id-ml-dsa-*`) |
| --- | --- |
| ML-DSA-44 | `2.16.840.1.101.3.4.3.17` |
| ML-DSA-65 | `2.16.840.1.101.3.4.3.18` |
| ML-DSA-87 | `2.16.840.1.101.3.4.3.19` |

They are specified in [RFC 9881 (10/2025)](https://www.rfc-editor.org/rfc/rfc9881.html) and the **JDK 24 SUN provider** documentation. When working with PKIX certificates, use libraries/providers that properly understand the **OIDs** and `AlgorithmIdentifier` rules; **do not** swap an algorithm name in a certificate config and assume every OS, browser, and older JVM version will verify it.

## 9. Choosing parameter sets in real systems: three scenarios

### 9.1. Software update signing system

**Problem:** a publisher signs a manifest/artifact and client machines verify before installing.

- Choose 44/65/87 based on **required protection lifetime, risk profile, and client-side updater capabilities**.
- Use a root public key or certificate chain distributed **over an authenticated channel**; design **key rotation** and **revocation/trusted key updates**.
- Sign a **canonical-format manifest**, including digest, version, artifact name, publisher, and timestamp/anti-rollback policy if required by the protocol.
- Signatures around 2.4–4.6 KB are usually negligible compared to large update packages, but benchmark embedded/IoT devices with constrained CPU and RAM.

**Do not** sign a file and only check `verify` while skipping signer certificate/fingerprint checks, or allow an old update to overwrite a newer update without anti-rollback protection.

### 9.2. JWT / JWS and API messages

**Problem:** a gateway transmits many small signed messages.

- Signature size **can exceed the entire JSON payload**; Base64url increases wire size further.
- As of **RFC 9964 (05/2026)**, the IETF standardized ML-DSA usage in **JOSE and COSE**, including algorithm identifiers and key representations. Therefore, avoid old drafts/aliases or inventing `"alg":"MLDSA256"`.
- Existing JWT frameworks **do not automatically support ML-DSA just because the JDK supports `Signature`**. Test end-to-end from issuer → JWKS/COSE key distribution → gateway → services.
- For a system signing millions of messages, adding 889 bytes/signature going from ML-DSA-44 to ML-DSA-65 is a real cost worth calculating; yet **never lower the security category** just to save bytes if policy requires a higher category.

RFC 9964 states **`ctx` must be the empty string** in standardized JOSE/COSE usage. **Do not** set an arbitrary context string on the signer and expect standard JOSE consumers to verify it. Distinguish **domain separation inside the payload/protocol** from FIPS 204's optional context parameter.

### 9.3. PKI, certificates, and long-lived products

**Problem:** keys used in certificate chains, firmware signing, or multi-year verification evidence.

- Public key, CA signature, leaf certificate, and chain sizes can grow substantially, affecting storage, handshake bandwidth, and protocol limits.
- Use the **RFC 9881** profile for X.509 alongside PKIX standards and your system's trust policy; **having standardized OIDs does not mean all TLS/PKI stacks already support them**.
- For systems wanting to combine classical and PQC algorithms during transition, use a **standards- and policy-aligned composite/hybrid design**, not two signatures concatenated into an arbitrary blob labeled an "ML-DSA hybrid signature."
- Separate **origin authentication** from **confidentiality**: migrating certificates to ML-DSA does not automatically migrate key establishment to ML-KEM.

All scenarios require application rollback capability and structured key transition; never roll back by skipping signature verification when encountering an unfamiliar algorithm.

## 10. Cryptographic caveats and interoperability limitations

### 10.1. ML-DSA is a FIPS 204 signature, not interchangeable with every legacy Dilithium name

ML-DSA grew out of the **CRYSTALS-Dilithium** family, but FIPS 204 standardized **specific parameters, procedures, and encodings**. Keys or signatures produced by pre-standardization "Dilithium2/3/5" libraries **must not be assumed byte-for-byte compatible** with `ML-DSA-44/65/87`.

When interoperating between JDK 24, OpenSSL, HSMs, browsers, CAs, or firmware, verify **FIPS 204 compliance, standard algorithm names, key formats, signature encodings, and test vectors**. Avoid merely renaming strings without upgrading libraries and migrating key data.

### 10.2. Do not invent `SHA256withML-DSA`

FIPS 204 defines **Pure ML-DSA** and **HashML-DSA** variants for protocols requiring prehashing. However, `Signature.getInstance("ML-DSA")` does not mean you should do:

```java
// INTENTIONALLY DISCOURAGED example as a substitute for FIPS HashML-DSA:
// byte[] digest = MessageDigest.getInstance("SHA-256").digest(message);
// signer.update(digest);
// signer.sign();
```

That snippet signs **the digest bytes as an input message**, **without converting** to the standardized `HashML-DSA` protocol. In interoperable programs, sign the **exact canonicalized payload bytes** using an API/protocol that supports the specified ML-DSA variant. Java 24 Standard Names list `ML-DSA` and the three parameter-set names; do not assume every provider exposes `"SHA256withML-DSA"` or an OpenSSL-like context-string API.

### 10.3. Identity and key policy matter as much as the algorithm

- **Verify trust anchors/key IDs/certificate chains.** `verify()==true` only confirms the signature matches the supplied public key and message; it does not prove that public key belongs to the right organization.
- **Never store private keys in source repositories, logs, or public artifacts.** Prefer an appropriate KMS/HSM/keystore with sign/verify permissions and key usage auditing.
- **Each key has a defined purpose.** Do not reuse the same private key uncontrolled across multiple protocols or tenants; include version, tenant/purpose, and message in an **explicitly encoded envelope**.
- **Choose an appropriate `SecureRandom`/provider.** Never supply predictable seeds; FIPS-regulated systems require separately validated providers/hardware.
- **Protect against replay/rollback at the protocol layer.** A valid signature may still come from an old message; add timestamps, nonces/counters, expiry, and anti-rollback where needed.
- **Use a dedicated `Signature` instance for concurrent operations.** Never share a single mutable instance across multiple requests/virtual threads without synchronization.

**"FIPS 204 compliant algorithm" does not mean "the deployment environment is FIPS 140 validated."** If regulatory/certification requirements apply, verify the **cryptographic module/provider** under evaluation and operational policy, not merely whether the name `ML-DSA` appears in the JDK.

## 11. Common mistakes when using the three parameter sets

| Symptom or assumption | Cause | Resolution |
| --- | --- | --- |
| "44/65/87 are key bit sizes" | Misunderstanding parameter names | Remember `(k, ℓ) = (4,4)/(6,5)/(8,7)`; security categories are 2/3/5 |
| Generating keys with `initialize(44)` | Passing parameter-set number as integer keysize | Use `NamedParameterSpec.ML_DSA_44` or provider algorithm `"ML-DSA-44"` |
| Code always runs ML-DSA-65 despite wanting 87 | Not calling `initialize` when using `getInstance("ML-DSA")` on SUN | Explicitly initialize with the exact parameter set |
| Treating a 2,420 B ML-DSA-44 signature as wrong because it exceeds the 1,312 B public key | Confusing purposes/sizes | Per FIPS 204 table: signatures being larger than public keys is normal |
| Public key `getEncoded().length` is not 1,952 B | Measuring `SubjectPublicKeyInfo` instead of raw FIPS | Distinguish the DER X.509 wrapper from the raw public key |
| Private key `getEncoded()` is not 4,032 B | PKCS#8 carries metadata and may encode a seed | Do not enforce raw expanded key size on JCA encodings |
| `NoSuchAlgorithmException` | Pre-Java 24 runtime, unsupported JVM/provider, or wrong algorithm name | Check `java --version`, providers, `KeyPairGenerator/Signature.getInstance`, and Standard Names |
| `InvalidAlgorithmParameterException` | Provider rejects parameter set or invalid `initialize` call | Use standard `NamedParameterSpec` and an ML-DSA-capable provider |
| `InvalidKeyException` on `initSign`/`initVerify` | Wrong key type/parameter set or unsupported encoding in provider | Use private key to sign, public key to verify; matching parameter set and compatible provider |
| `verify()==false` | Different message bytes, altered signature, or wrong public key | Check byte-level encoding, canonicalization, payload, and key registry; never "skip verify" |
| `verify()==true` with a request-supplied public key yet spoofing succeeds | Public key lacks a trust anchor | Verify certificate/fingerprint/key ID outside the signature operation |
| Signing a SHA-256 digest and calling it HashML-DSA | Confusing application prehashing with the FIPS 204 variant | Use the protocol and API supporting the exact variant |
| `Signature.getInstance("ML-DSA")` works but JWT framework rejects it | JCA algorithm support differs from JOSE/JWS provider support | Implement per RFC 9964 and test end-to-end |
| Encountering certificate unknown signature algorithm | PKIX consumer does not yet support ML-DSA OIDs | Check RFC 9881 and CA/SDK/trust-store capabilities |
| Needing a FIPS-certified module and assuming JDK ML-DSA suffices | Confusing algorithm standard with module validation | Verify FIPS 140 validation of the actual cryptographic provider/HSM |

## 12. Benchmarking and rollout strategy

### 12.1. Measuring each set's cost accurately

A thorough benchmark must keep payload and environment identical across the three sets:

| Metric | Why measure it |
| --- | --- |
| `KeyPairGenerator.generateKeyPair()` latency | Key generation may occur at boot/rotation, unlike message-signing frequency |
| `Signature.sign()` throughput/P95 | Affects signer services, CI signing, CA/HSM |
| `Signature.verify()` throughput/P95 | Gateways and clients may verify far more often than sign |
| Signature bytes + envelope bytes | Affects bandwidth/size limits of JOSE, COSE, X.509, message queues |
| Peak heap/RSS, allocations, CPU | Critical for embedded systems, edge gateways, and high-concurrency servers |
| Cross-provider verification | Whether data works across JDK, OpenSSL, HSM, and other services |
| Certificate/JWT/key rotation behavior | Whether changing parameter sets requires rolling out schemas/key IDs/cert chains and clients |

Run **each option on the same JDK/vendor/build and hardware**, warm up the JIT, use the same message bytes, execute a sufficiently large sample size across multiple iterations, and report median/percentiles. Do not treat runtime numbers from `MldsaParameterSets24` as benchmark metrics: that program is primarily a functional check.

### 12.2. Migrating from RSA/ECDSA/legacy Dilithium to ML-DSA

A practical rollout sequence:

1. **Inventory**: algorithm fields in DBs, TLS certificates, JWT headers, firmware manifests, HSMs, CAs/clients, and SDKs.
2. **Choose profile**: category 2/3/5 per policy and protocol; explicitly specify `"ML-DSA-44"`, `"ML-DSA-65"`, or `"ML-DSA-87"` in policy.
3. **Add verification support first** on consumers, update trust stores/JWK/COSE libraries/certificate parsers, and benchmark payload limits.
4. **Pilot signing** in an isolated environment; verify from Java and an independent provider against FIPS 204 + relevant RFCs.
5. **Distribute authenticated public keys/certificates**, manage private keys, and update key IDs/versions; support controlled multi-algorithm coexistence during transition if policy allows.
6. **Canary**, monitor `NoSuchAlgorithmException`, `InvalidKeyException`, `verify(false)`, latency, message size, and client failure rate; gate broader rollout.
7. **Deprecate legacy algorithms on an approved schedule**, without "downgrading to verify-all/accept-any-key" to preserve compatibility.

Do not pass `--enable-preview` just to use ML-DSA on Java 24; it is already a standard capability. When upgrading to Java 25–27, **the core JCA APIs and three parameter-set names still apply**, though you must test providers, certificate ecosystems, and real protocols.

## 13. Parameter-set selection checklist

1. **State the NIST category requirement**: 2, 3, or 5 — do not choose by "44/65/87 bits."
2. **Verify against FIPS 204**: public keys 1,312/1,952/2,592 B; expanded private keys 2,560/4,032/4,896 B; signatures 2,420/3,309/4,627 B.
3. **Distinguish raw from key encoding**: `getEncoded()` is X.509/PKCS#8/provider format and does not automatically equal raw size.
4. **Set `NamedParameterSpec` explicitly** on `KeyPairGenerator`; do not rely on SUN's ML-DSA-65 default.
5. **Use `Signature` on the exact payload bytes**; do not prepend `MessageDigest` and call it FIPS HashML-DSA.
6. **Run positive and negative tests**: original message, modified message, wrong key, wrong algorithm/parameter set.
7. **Ensure trust**: public key/certificate is authenticated; `verify()==true` alone does not authenticate identity.
8. **Evaluate size/performance**: signed JWT/COSE, PKIX/certificate chains, network, storage, and verification capacity.
9. **Protect private keys and seeds**: key lifecycle, KMS/HSM, rotation/revocation, no unnecessary logging or export.
10. **Verify interoperability**: FIPS 204 vs. pre-standard Dilithium, RFC 9881, and RFC 9964 per use case.
11. **Check provider & compliance**: JDK 24+ actually includes ML-DSA, plus FIPS 140 policy if required by your organization.
12. **Plan for upgrades**: publish algorithm/parameter-set IDs alongside signatures and test across JDKs/providers.

## 14. Official documentation and current standards

1. [NIST FIPS 204 — Module-Lattice-Based Digital Signature Standard](https://csrc.nist.gov/pubs/fips/204/final) and [FIPS 204 PDF](https://nvlpubs.nist.gov/nistpubs/fips/NIST.FIPS.204.pdf): **Table 1** `(k,ℓ)`, categories, and **Table 2** raw key/signature sizes. The NIST page lists **July 31, 2026 errata** to track when implementing to the specification.
2. [OpenJDK — JEP 497: Quantum-Resistant Module-Lattice-Based Digital Signature Algorithm](https://openjdk.org/jeps/497): ML-DSA integrated **officially in Java 24**.
3. [Oracle JDK 24 — Security Standard Algorithm Names](https://docs.oracle.com/en/java/javase/24/docs/specs/security/standard-names.html): names `ML-DSA`, `ML-DSA-44/65/87` for `KeyPairGenerator`, `KeyFactory`, and `Signature`.
4. [Oracle JDK 24 — NamedParameterSpec](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/security/spec/NamedParameterSpec.html): constants `ML_DSA_44`, `ML_DSA_65`, `ML_DSA_87` available since JDK 24.
5. [Oracle JDK 24 — SUN Provider](https://docs.oracle.com/en/java/javase/24/security/oracle-providers.html): ML-DSA implementations for `KeyFactory`/`KeyPairGenerator`/`Signature` and **ML-DSA-65 default**.
6. [Oracle Java 24 — Signature Javadoc](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/security/Signature.html) and [KeyPairGenerator Javadoc](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/security/KeyPairGenerator.html): `initSign/update/sign`, `initVerify/update/verify` lifecycles, parameter initialization.
7. [Oracle JDK 27 — Security Standard Algorithm Names](https://docs.oracle.com/en/java/javase/27/docs/specs/security/standard-names.html): verifies the three ML-DSA sets remain standard names on newer JDKs.
8. [IETF RFC 9881 — ML-DSA in X.509 PKI](https://www.rfc-editor.org/rfc/rfc9881.html), **10/2025**: OIDs, `AlgorithmIdentifier`, key/certificate encoding, and PKIX profile.
9. [IETF RFC 9964 — ML-DSA for JOSE and COSE](https://www.rfc-editor.org/rfc/rfc9964.html), **05/2026**: algorithm/key IDs and usage rules for ML-DSA signatures in JWT/JWS and CBOR/COSE.
10. [Inside Java — JDK 24 Security Enhancements](https://inside.java/2025/04/08/jdk24-security-enhancements/): official example of `KeyPairGenerator.getInstance("ML-DSA")`, `NamedParameterSpec.ML_DSA_65`, and `Signature.getInstance("ML-DSA")`.
