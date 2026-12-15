# Evaluating Key Sizes, Signature Sizes, and System Compatibility Requirements

## 1. Objectives and ML-DSA status as of November 2026

In the **ML-DSA Digital Signatures** chapter of module `JAVA_VERSION_JAVA24`, this lesson answers a practical question: **when migrating to ML-DSA post-quantum signatures, how much do key and signature sizes change, what adjustments does the system need, and where must compatibility be checked?**

After this lesson, you will be able to:

1. Look up the exact sizes of **public keys, expanded private keys, and signatures** for `ML-DSA-44`, `ML-DSA-65`, and `ML-DSA-87` per NIST FIPS 204.
2. Distinguish **raw key** sizes, the **32-byte secret seed**, keys encoded as **X.509 SubjectPublicKeyInfo / PKCS#8**, and signatures **Base64URL-encoded** inside JSON/JWS.
3. Measure actual sizes via JCA on JDK 24, and sign and verify exact message **byte sequences** with `Signature`.
4. Identify impacts on **schemas, API/header limits, JWT/JWS, certificate chains, keystores/HSMs, message queues, and firmware/update packages**.
5. Check compatibility across **security providers, algorithm identifiers, packaging standards, public key trust, verification capacity**, and upgrade strategies.
6. Avoid confusing **JEP 497 (ML-DSA for JCA)** with **ML-KEM** and **TLS 1.3 hybrid key exchange**, or assuming every PKI/JWT ecosystem already supports ML-DSA.

> **Current status:** **Java 24 — JEP 497** adds a standard implementation of **NIST FIPS 204 — ML-DSA** to the JCA `KeyPairGenerator`, `KeyFactory`, and `Signature` services in the **`SUN`** provider. The names `ML-DSA`, `ML-DSA-44`, `ML-DSA-65`, and `ML-DSA-87` are documented in Java Security Standard Algorithm Names. This is a **built-in cryptographic implementation**, **not a preview or incubator API**, and requires no `--enable-preview`. ML-DSA remains supported in newer JDKs, but compatibility of **application libraries, certificate paths, TLS, HSMs, JWT/JOSE, COSE, and client devices** must be checked separately. The standards **RFC 9881 (X.509/PKIX, October 2025)** and **RFC 9964 (JOSE/COSE, May 2026)** are now published; do not use obsolete proposals/drafts in their place.

JDK 24 is a non-LTS release past its standard update window. Production projects should deploy on a supported JDK and test with the exact vendor/build, policy, and provider running in production. The FIPS 204 size figures and compatibility requirements remain **fully applicable today**.

## 2. What does ML-DSA do and not do?

**ML-DSA — Module-Lattice-Based Digital Signature Algorithm** is a digital signature algorithm designed to resist the class of quantum attacks affecting traditional signature algorithms.

A digital signature flow consists of:

```text
Signer                                        Verifier
------                                        --------
Private key — KEEP SECRET                     Authenticated public key
         |                                              ^
         v                                              |
Signature.initSign(privateKey)                 Signature.initVerify(publicKey)
         |                                              |
         v                                              |
Signature.update(message bytes)                Signature.update(message bytes)
         |                                              |
         v                                              |
signature = Signature.sign() ----------+--------> Signature.verify(signature)
                                      |
                    send message + signature
                    + key/algorithm identifier metadata
```

If `verify()` returns `true`, it indicates the signature matches the **message** and the **public key used**. It **does not automatically prove the public key belongs to the right partner**; a certificate chain, key pinning, or dedicated trust mechanism is required. A signature does not conceal message content, does not encrypt data, does not stop replay on its own, and does not establish a shared secret.

| Mechanism | Purpose | Java API |
|---|---|---|
| **ML-DSA / digital signature** | Verify integrity and origin under a trusted public key | `Signature`, `KeyPairGenerator`, `KeyFactory` |
| **ML-KEM / key encapsulation** | Establish a shared secret | `javax.crypto.KEM` |
| **X25519 / key agreement** | Compute a shared secret from one's private key and peer's public key | `KeyAgreement` |
| **AES-GCM / data encryption** | Protect payload confidentiality and verify authentication tag using a symmetric key | `Cipher` |
| **KDF** | Derive session/traffic keys from key material | `javax.crypto.KDF` (standard since JDK 25) or appropriate APIs |

**Do not call `KeyAgreement.getInstance("ML-DSA")` or `Cipher.getInstance("ML-DSA")`**. In JDK 24, `ML-DSA` belongs to the `Signature` engine.

## 3. Standard size specifications of FIPS 204

FIPS 204 defines three parameter sets. The table below uses **bytes (B)**, not bits.

| Parameter set | NIST security category | Raw public key | *Expanded* private key | Raw signature |
|---|---:|---:|---:|---:|
| **ML-DSA-44** | 2 | **1,312 B** | **2,560 B** | **2,420 B** |
| **ML-DSA-65** | 3 | **1,952 B** | **4,032 B** | **3,309 B** |
| **ML-DSA-87** | 5 | **2,592 B** | **4,896 B** | **4,627 B** |

**Quantitative source:** NIST FIPS 204, **Table 2 — Sizes (in bytes) of keys and signatures of ML-DSA**. RFC 9881 and RFC 9964 reuse these sizes in PKIX/JOSE/COSE contexts.

### 3.1. "44/65/87" are not signature or key lengths

The suffixes `44`, `65`, and `87` are **parameter set names**, corresponding to **NIST security categories 2, 3, and 5**; they **do not mean 44-, 65-, or 87-bit signatures** and cannot be mapped one-to-one with "RSA 2048/3072/4096 bits."

Post-quantum signature security strength is classified under NIST's security model, not inferred by directly comparing public key length against an RSA modulus length.

### 3.2. A 32-byte private key or thousands of bytes — either can be valid

There are **two ways to represent private key content** per FIPS 204 and RFC 9881:

- **Secret seed `ξ`**: **32 bytes**. Can regenerate the key pair using ML-DSA's KeyGen procedure.
- **Expanded private key**: **2,560 / 4,032 / 4,896 bytes** depending on parameter set.

This difference **does not mean the seed needs less protection as some minor value**. If the seed is exposed, an attacker can reconstruct the private key and forge signatures. Both seed and expanded private key require **the same level of protection**.

**Critical for sizing:** The *private key* numbers in the FIPS 204 table are **expanded raw private key** sizes. **Never assert that `privateKey.getEncoded().length` always equals those numbers**. Java may export PKCS#8/ASN.1 containing a seed or another form; hardware/remote providers may **disallow exporting private keys**, causing `getEncoded()` to return `null`.

### 3.3. Raw public key differs from `getEncoded()` and from an X.509 certificate

Under RFC 9881, inside an X.509 certificate, `SubjectPublicKeyInfo` contains **`AlgorithmIdentifier` and a `BIT STRING`** holding the raw ML-DSA public key:

```text
raw ML-DSA-65 public key:                1952 B
         |
         v
SubjectPublicKeyInfo (X.509 DER)
   |-- AlgorithmIdentifier / OID
   `-- BIT STRING (1952 B)
         |
         v
SPKI DER bytes > 1952 B  (encoding-dependent)
         |
         v
X.509 certificate: adds issuer, subject, validity,
extensions, CA signature, and other structures
         |
         v
TLS certificate chain: may contain multiple certificates
```

The bytes returned by `PublicKey.getEncoded()` are typically **X.509 SPKI DER**, **not the raw `pk` of exactly 1,952 bytes**. Certificates signed with ML-DSA carry a **large signature** plus the public key, OIDs, ASN.1, and extensions. Total certificate and chain sizes **are not fixed** by FIPS 204.

Similarly, the byte array from `PrivateKey.getEncoded()` (when exportable) is typically **PKCS#8 DER**, not format-equivalent to a raw seed or expanded key.

## 4. Comparison with traditional signatures and practical overhead

To appreciate the scale:

| Algorithm | Reference raw public key | Signature size | Assessment |
|---|---:|---:|---|
| **Ed25519** | 32 B | **64 B** | Very small signature and public key, but no post-quantum guarantee |
| **RSA-2048** | 256 B modulus; SPKI DER adds OID/exponent/ASN.1 | **256 B** | Signature equals modulus length; RSA-2048 is not quantum-resistant |
| **ECDSA P-256** | Uncompressed point typically 65 B | **typically ~70–72 B** in DER | DER signature length varies; differs from raw 64 B `r \|\| s` |
| **ML-DSA-44** | **1,312 B** | **2,420 B** | Category 2, smallest of the three ML-DSA sets |
| **ML-DSA-65** | **1,952 B** | **3,309 B** | Category 3, Sun JDK 24 default if no parameter set is chosen |
| **ML-DSA-87** | **2,592 B** | **4,627 B** | Category 5, largest overhead of the three sets |

The Ed25519/ECDSA/RSA entries in the table are only for **signature-size comparison**, not claims of security equivalence with the three NIST security categories. X.509 public keys for other algorithms also include header/encoding overhead.

**System impact:** ML-DSA signatures are **kilobytes** in size rather than tens or hundreds of bytes. This can increase:

- Bandwidth per signed API response, request, or queue message.
- Storage for logs, event stores, audit trails, artifacts, and databases retaining signatures long-term.
- Sizes of metadata files, package manifests, and signed firmware/update artifacts.
- Certificate chain or signed token sizes; transfer costs over mobile networks and edge devices.
- CPU demand, sign/verify latency, and HSM/keystore cache pressure — these items **cannot be extrapolated directly from byte counts** and must be benchmarked on target providers/hardware.

## 5. Base64URL overhead when placing signatures in APIs/JWS

The signature returned by `Signature.sign()` is a **raw byte array**. Many JSON APIs and JWT/JWS formats use **Base64URL** to represent binary data as text, expanding length by roughly **4/3**.

For **unpadded** Base64URL (as in JWS Compact), exact character counts are:

| ML-DSA set | Signature bytes | **Unpadded** Base64URL | **Padded** standard Base64 |
|---|---:|---:|---:|
| ML-DSA-44 | 2,420 | **3,227 chars** | 3,228 chars |
| ML-DSA-65 | 3,309 | **4,412 chars** | 4,412 chars |
| ML-DSA-87 | 4,627 | **6,170 chars** | 6,172 chars |

These values reflect **signature overhead alone**, excluding headers, payloads, key identifiers, and other encodings.

For example, if each audit record carries one **ML-DSA-65** signature:

```text
1 record:            3,309 B raw signature
1,000 records:   3,309,000 B raw signatures
1,000 records:   4,412,000 unpadded Base64URL chars

Plus payload, metadata, storage indexes,
container records, compression, and replication.
```

In a **JWS Compact Serialization** per RFC 7515 and **RFC 9964** ML-DSA identifiers, the signature is the third segment after two dots:

```text
base64url(protected header).base64url(payload).base64url(signature)
```

Therefore, a **JWS using ML-DSA-65 cannot fit its signature segment into 256 or 512 bytes**. If an application previously assumed an `Authorization` header, cookie, URL query, or JWT could always fit in a small buffer, re-check limits across:

- **HTTP header line/aggregate limits**, API gateways, reverse proxies, service meshes, and CDNs.
- **Message broker** size caps and database columns (e.g., `VARCHAR(1024)`).
- **Embedded/IoT firmware update metadata**, MQTT/UDP packets, and application protocol frames.
- Bandwidth, latency, cache key size, logging/redaction, serialization, and retention.

A message exceeding the common Ethernet MTU **does not fail by default**: TCP/TLS can split it across segments/records. The real risk lies in **limits imposed by protocols, reverse proxies, buffers, and target devices**, so test with realistic sizes.

**Do not assume a JWT/JWS library automatically supports ML-DSA just because JDK 24 has `Signature("ML-DSA")`.** RFC 9964 (May 2026) specifies ML-DSA usage in **JOSE/COSE**, including key type `AKP`. The JOSE library must **actually implement the algorithms, key formats, and verification** per this RFC.

## 6. How to choose ML-DSA-44, 65, or 87

There is no rule that you must always pick set 87. Balance **required security category, compatibility, and system cost**.

| Question | Consideration |
|---|---|
| Which security category does the standard/policy require? | Pick a parameter set that **meets the requirement**, not simply the largest suffix |
| Do all verifiers support that set? | Verify JCA/providers, libraries, HSMs, PKI chains, and clients |
| How many signs/verifications per second are needed? | Benchmark **sign/s, verify/s, CPU, and p95/p99** on real infrastructure |
| How many signatures are stored/transmitted per day? | Calculate from **raw signature + encoding + metadata + replication** |
| Are there header, payload, device, or token limits? | Account for **3,227/4,412/6,170 chars** if placing signatures in unpadded Base64URL |
| Is a protocol like CMS/X.509/JWS/COSE used? | Follow the protocol's **RFC profile**, do not invent custom encodings |
| Are specific FIPS/compliance or HSM features needed? | Verify **module certification and vendor support**, never equate FIPS 204 = FIPS 140 certification |

Calling `KeyPairGenerator.getInstance("ML-DSA")` without selecting parameters is a risk to **configuration reproducibility**. Oracle Java 24 documentation explicitly states the `SUN` provider selects **`ML-DSA-65` by default**, yet applications should specify **`NamedParameterSpec.ML_DSA_65`** or the desired parameter set explicitly and document it in protocol/config. Never assume every vendor's provider shares the same default.

A project needing a long-term security upgrade can evaluate **ML-DSA-65** as a category 3 candidate when requirements allow, then assess 44 or 87 against security policy and interoperability. Do not infer from a byte-size table which option has the best throughput.

## 7. Java 24 practice: measuring exact bytes during key generation, signing, and verification

Create **`MlDsaSizing24.java`**. The code uses **standard** Java 24 JCA APIs, requiring no preview flags, external libraries, or hardcoded provider names.

```java
import java.nio.charset.StandardCharsets;
import java.security.KeyFactory;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.SecureRandom;
import java.security.Signature;
import java.security.spec.NamedParameterSpec;
import java.security.spec.X509EncodedKeySpec;
import java.util.Arrays;
import java.util.Base64;

public class MlDsaSizing24 {

    record Variant(
            String name,
            NamedParameterSpec params,
            int rawPublicBytes,
            int expandedPrivateBytes,
            int rawSignatureBytes) {}

    static final Variant[] VARIANTS = {
        new Variant("ML-DSA-44",
                NamedParameterSpec.ML_DSA_44, 1312, 2560, 2420),
        new Variant("ML-DSA-65",
                NamedParameterSpec.ML_DSA_65, 1952, 4032, 3309),
        new Variant("ML-DSA-87",
                NamedParameterSpec.ML_DSA_87, 2592, 4896, 4627)
    };

    static final byte[] MESSAGE =
            "release:v1|artifact-sha256:example|purpose:software-update"
                .getBytes(StandardCharsets.UTF_8);

    public static void main(String[] args) throws Exception {
        SecureRandom secureRandom = new SecureRandom();

        for (Variant variant : VARIANTS) {
            // Use family name and set parameters explicitly: avoid default dependence.
            KeyPairGenerator generator =
                    KeyPairGenerator.getInstance("ML-DSA");
            generator.initialize(variant.params(), secureRandom);
            KeyPair pair = generator.generateKeyPair();

            // Signature returned by Signature.sign() is raw signature bytes.
            Signature signer = Signature.getInstance("ML-DSA");
            signer.initSign(pair.getPrivate(), secureRandom);
            signer.update(MESSAGE);
            byte[] signature = signer.sign();

            // Public key returned by Java is wrapped in X.509 SPKI.
            byte[] spkiDer = pair.getPublic().getEncoded();
            KeyFactory factory = KeyFactory.getInstance("ML-DSA");
            var importedPublic = factory.generatePublic(
                    new X509EncodedKeySpec(spkiDer));

            Signature verifier = Signature.getInstance("ML-DSA");
            verifier.initVerify(importedPublic);
            verifier.update(MESSAGE);
            boolean correct = verifier.verify(signature);

            // Flip 1 message byte: signature must no longer be valid.
            byte[] changed = MESSAGE.clone();
            changed[0] ^= 1;
            Signature changedVerifier = Signature.getInstance("ML-DSA");
            changedVerifier.initVerify(importedPublic);
            changedVerifier.update(changed);
            boolean acceptsChangedMessage =
                    changedVerifier.verify(signature);

            if (!correct || acceptsChangedMessage
                    || signature.length != variant.rawSignatureBytes()) {
                throw new AssertionError("Signature validation failed: "
                        + variant.name());
            }

            String encodedSignature =
                    Base64.getUrlEncoder().withoutPadding()
                            .encodeToString(signature);

            // Never print or transmit PKCS#8 private key bytes.
            // Hardware providers may return null (non-exportable key).
            byte[] pkcs8 = pair.getPrivate().getEncoded();
            String privateStorage =
                    pkcs8 == null ? "non-exportable"
                                  : Integer.toString(pkcs8.length);

            System.out.printf(
                    "%s: FIPS pk=%d B, expanded sk=%d B,"
                    + " sig=%d B, SPKI=%d B, PKCS8=%s,"
                    + " sig.base64url=%d chars, verify=%s%n",
                    variant.name(),
                    variant.rawPublicBytes(),
                    variant.expandedPrivateBytes(),
                    signature.length,
                    spkiDer.length,
                    privateStorage,
                    encodedSignature.length(),
                    correct);

            if (pkcs8 != null) {
                Arrays.fill(pkcs8, (byte) 0);
            }
            Arrays.fill(changed, (byte) 0);
            // Signatures and public keys are not secrets;
            // still, the example avoids dumping binary values to logs.
        }
    }
}
```

### Compile and run

On **JDK 24 with a provider supporting ML-DSA**:

```bash
java --version
javac --version

javac MlDsaSizing24.java
java MlDsaSizing24
```

`NamedParameterSpec.ML_DSA_44`, `ML_DSA_65`, and `ML_DSA_87` are all available since **JDK 24**. No `--enable-preview`, `--add-modules`, or extra library is needed when running on a full JDK 24 with the standard provider.

**Deterministic results per FIPS 204**, independent of random bytes generated within each signature:

| Parameter set | `sig` (bytes) | `sig.base64url` (chars) | `verify` |
|---|---:|---:|---|
| ML-DSA-44 | **2,420** | **3,227** | `true` |
| ML-DSA-65 | **3,309** | **4,412** | `true` |
| ML-DSA-87 | **4,627** | **6,170** | `true` |

Actual **`SPKI` and `PKCS8` values must not be assumed fixed from the FIPS 204 table**; they depend on encoding/provider. The example prints the **length** of the private key encoding, **never the key bytes**. With a non-exportable hardware provider, `non-exportable` is printed instead of a length.

### What this test confirms

1. Each parameter set produces a signature matching the FIPS 204 size.
2. **X.509 SPKI public keys can be exported/imported** via `KeyFactory` under the tested provider.
3. A verifier receiving the exact message bytes returns `true`; altering the message returns `false`.
4. Base64URL expands signature size according to encoding rules.
5. You cannot use private key `getEncoded()` to assert "an ML-DSA private key must be 4,032 bytes long."

**What this test DOES NOT confirm:** CA-issued certificates, X.509 trust chains, PKCS#11/HSM support, TLS handshakes, JWT libraries, cross-language interoperability, or private key protection strength. Those require dedicated integration tests.

## 8. Signed messages must have an exact format and context

**`Signature` signs a byte sequence**, not the abstract "meaning" of a JSON object or Java record. For example:

```text
{"amount":100,"currency":"VND"}
{"currency":"VND","amount":100}
```

These two strings may represent the same data meaning in an application, yet have **different bytes**; if the signer signs the first string and the verifier checks the second, the signature is **invalid**.

For JSON, use a protocol-defined serialization/canonicalization format or sign the exact raw bytes transmitted. When using JWS, follow RFC 7515 and **RFC 9964**: protected headers, algorithms, key types, and payload encodings have strict rules; **do not invent custom canonicalization** and assume two languages will interoperate.

### Do not turn HashML-DSA into ML-DSA by signing `SHA-256(message)`

FIPS 204 defines **"pure" ML-DSA** and a **HashML-DSA** mode with its own specified identifiers and steps. If an application runs:

```java
byte[] digest = java.security.MessageDigest
        .getInstance("SHA-256").digest(message);
signer.update(digest);
byte[] signature = signer.sign();
```

then the signature is generated over the **32-byte digest**, which is **not automatically equivalent** to a standard HashML-DSA call or a pure signature over `message`. Both sides must agree on the exact signed data, and the protocol profile must permit that design.

For **PKIX/X.509**, **RFC 9881 mandates pure ML-DSA and disallows HashML-DSA in certificates/CRLs under that profile**. Never pick an unsupported pre-hash variant just to save streaming overhead.

### Separating intended usage

If the same key signs **software updates**, **payment receipts**, and **API tokens**, signer and verifier must explicitly bind **purpose, version, issuer, recipient, timestamp/expiry, key ID, and message type** so a valid signature from context A cannot be replayed in context B.

Including fields in the message is **insufficient unless they are inside the signed bytes** or bound in protected metadata. Avoid `"alg=none"`, algorithm substitution, and letting clients pick algorithms outside a policy-trusted allow-list.

## 9. Public key, private key, and provider compatibility

### Different interface layers

| Layer | Compatibility goal | What must be verified |
|---|---|---|
| **FIPS 204 raw** | Lengths and mathematical encoding of ML-DSA | Parameter sets 44/65/87, raw pk/sk/signature, test vectors |
| **JCA `Signature`** | Java signing/verification engine | `Signature.getInstance("ML-DSA")` and matching keys |
| **JCA `KeyPairGenerator` / `KeyFactory`** | Generating and parsing keys | `NamedParameterSpec`, X.509 SPKI, PKCS#8, providers |
| **PKIX X.509 (RFC 9881)** | Keys/signatures in certificates/CRLs | OIDs, `AlgorithmIdentifier` parameters, DER, certificate paths |
| **JOSE/COSE (RFC 9964)** | JWS/JWK/COSE keys and signatures | `alg`, key type `AKP`, Base64URL, CBOR, library support |
| **Keystore/HSM/PKCS#11** | Storing keys and non-exportable signing | Vendor firmware, provider service, key import/export, policy |
| **TLS/certificate ecosystem** | Real chain validation and handshakes | JSSE, CAs, browsers, proxies, TLS certificate signature schemes |
| **Storage/queue/protocol** | Transmitting, storing, and indexing signed objects | Max lengths, pagination, fragmentation, records, retention |

**`Signature.getInstance("ML-DSA")` succeeding does not prove X.509/TLS/JWT/HSM layers in the system support it.** Check each layer and specific version.

### `KeyFactory` and wrapping

Java provides an API to construct a public key from **X.509 SPKI**:

```java
KeyFactory factory = KeyFactory.getInstance("ML-DSA");
PublicKey publicKey = factory.generatePublic(
        new X509EncodedKeySpec(encodedSpki));
```

This snippet requires importing `java.security.KeyFactory`, `java.security.PublicKey`, and `java.security.spec.X509EncodedKeySpec`. To import a private key from PKCS#8, Java offers `PKCS8EncodedKeySpec`, though **not every HSM/provider permits exporting or importing seeds/private keys**. Never place private keys into telemetry, error reports, logs, test snapshots, or uncontrolled test environments.

Successfully parsing a public key **does not prove the key owner has been authenticated**. To trust a signature, verify the key against a trust store, certificate chain, or an authenticated key distribution channel.

### Algorithms and providers

Oracle JDK 24 provides `ML-DSA` via the **`SUN`** provider, rather than assuming it is "built into every provider." Avoid locking the provider in code without a compatibility reason — e.g., `Signature.getInstance("ML-DSA", "SUN")` can prevent the application from using other providers or HSMs.

A basic way to check advertised support:

```java
import java.security.Provider;
import java.security.Security;

for (Provider provider : Security.getProviders()) {
    Provider.Service s = provider.getService("Signature", "ML-DSA");
    if (s != null) {
        System.out.println(provider.getName() + " supports ML-DSA Signature");
    }
}
```

This snippet belongs **inside a method**. It only shows that a provider advertises the service, **not that it can sign/verify with all key formats and HSM slots**. Verify with real operations, test keys, and target provider settings in deployment.

## 10. Compatibility requirements for certificates, TLS, and signing systems

### X.509/PKIX already has a current standard, yet infrastructure still needs rollout

**RFC 9881 (October 2025)** standardizes ML-DSA identifiers for **certificates and CRLs**:

- `id-ml-dsa-44`: OID `2.16.840.1.101.3.4.3.17`.
- `id-ml-dsa-65`: OID `2.16.840.1.101.3.4.3.18`.
- `id-ml-dsa-87`: OID `2.16.840.1.101.3.4.3.19`.

Per RFC 9881, ML-DSA's `AlgorithmIdentifier` under this profile **carries no arbitrary ASN.1 parameters**. In `keyUsage`, ML-DSA keys are for signatures (`digitalSignature`, `contentCommitment/nonRepudiation`, `keyCertSign`, `cRLSign`) and **not for `keyEncipherment`, `dataEncipherment`, or `keyAgreement`**.

An X.509 certificate requires checking **each participating party**:

1. The CA supports issuing/signing ML-DSA with the proper OID/DER and policy.
2. The verifier's trust store and path validator can parse and validate ML-DSA signature algorithms in the chain.
3. Size limits across TLS handshakes, mTLS, proxies, CDNs, smart cards, OCSP/CRL, HSMs, and certificate management systems still allow it.
4. Algorithm transition policies, `keyUsage`, `extendedKeyUsage`, validity, revocation, and key rollover are tested.
5. Non-Java layers such as browsers, mobile clients, load balancers, and VPNs/proxies also support it, not just Java backends.

### ML-DSA differs from hybrid ML-KEM in TLS

**JDK 27 — JEP 527** adds **ML-KEM + ECDHE hybrid key exchange** for **TLS 1.3**, such as the `X25519MLKEM768` group when both peers support it. That is **key establishment**, **not ML-DSA signatures**.

Thus, an application running JDK 27 may use hybrid ML-KEM in TLS while **TLS certificates are still signed with another algorithm**, depending on peer support and policy. Do not infer from JEP 527 that certificate chains, `CertificateVerify`, and all clients already support ML-DSA signatures.

### JOSE/COSE now has RFC 9964

**RFC 9964 (May 2026)** defines how ML-DSA is used in **JOSE** and **COSE** with **`AKP`** and identifies ML-DSA-44/65/87. This is the **current** interoperability baseline instead of earlier drafts. Yet a published RFC **does not automatically upgrade Java JWT libraries, API gateways, or partner SDKs**.

When using JWS/JWT/COSE, test:

- Algorithm/parameter set names serialize properly, along with key type `AKP`, `kid`, and standard rules.
- The signature segment passes intact through JSON/Base64URL/CBOR without truncation.
- Service A's signing library and service B's verification library **actually agree** on format.
- Every middleware handling headers/tokens accepts the larger sizes; overly small limits causing spurious rejections are updated in a controlled manner.
- Trust stores/allow-lists pin public keys to the **right issuer** and allowed algorithms; never accept an unauthenticated request-supplied key.

## 11. Upgrade plan for systems with multiple clients

Do not switch all signatures to ML-DSA in a single deploy when components have different release cadences. A practical sequence:

```text
Inventory current algorithms/signatures
                  |
                  v
Review security category and target protocol/RFC
                  |
                  v
Measure bytes: raw key, SPKI, PKCS#8, signature, JWS, certificate chain
                  |
                  v
Check providers/HSM/PKI/JWT SDK/clients and limits
                  |
                  v
Pilot signing in test environment with test keys
                  |
                  v
Cross-provider + cross-language + tamper/replay + cert-chain tests
                  |
                  v
Canary / dual verification / policy-based key rotation
                  |
                  v
Monitor errors, overhead, and compatibility; keep a rollback plan
```

### Phase 1: inventory and data design

Document:

- Where signatures are created/verified: JWTs, webhooks, software artifacts, audit logs, PDFs, certificates, firmware, messaging, backups.
- Where public keys come from, who authenticates them, how `kid` is resolved, key lifetimes, and certificate chains.
- Where raw signatures are embedded; check for `VARCHAR(1024)` columns, Redis keys, 2 KB buffers, 4–8 KB HTTP headers, or fixed-size message frames.
- How private keys are managed (**software JCA, PKCS#12, cloud KMS, HSM/PKCS#11**), ML-DSA support, and import/export capabilities.
- Signed-request ratio, peak throughput, offline distribution constraints, and audit/retention requirements.

### Phase 2: technical compatibility testing

- On **JDK 24**, verify ML-DSA signatures via JCA APIs. On the supported JDK chosen for production, repeat with the same test vectors and actual security provider.
- For dual systems, test **legacy Ed25519/RSA/ECDSA alongside new ML-DSA** under **policy**. Never silently downgrade when a peer rejects ML-DSA; any downgrade must be explicitly permitted and observable.
- When publishing multiple keys during a transition, use explicit versions/`kid`, support controlled multi-verifier verification, and retire old keys on schedule.
- If the system relies on certificates, test **real certificate chains**, not just `Signature.verify` with a public key copied directly from the signer.
- For JWS/COSE, test **independent toolchains** against RFC 9964; libraries lacking `AKP` support may need upgrading.

### Phase 3: capacity, security, and rollback

| Factor | Measurement / criterion |
|---|---|
| **Bandwidth** | Additional bytes per request and total bytes/s from signatures/keys/certificates |
| **Database/queue** | Record sizes, index/schema limits, retention, replication, compaction |
| **CPU** | Sign/s, verify/s, p95/p99 latency, core counts, and HSM slot limits |
| **Memory** | Peak heap, buffer allocations, native provider memory, HSM sessions |
| **PKI/TLS** | Certificate chain length, client acceptance, handshake size, failure rates |
| **Identity/authentication** | Valid issuer, trust chain, key pinning, revocation, policy |
| **Availability** | Where old clients fail, rejection rate, rollback procedure |
| **Compliance** | FIPS 204 algorithm, module validation, key custody, audit evidence |

A JDK providing an algorithm **per FIPS 204** **does not itself prove the JDK or cryptographic module holds FIPS 140 certification**. If the product requires FIPS-mode/HSM/CMVP, verify the **actual certificate/validation** and proper configuration; never claim compliance based solely on API presence.

## 12. Performance: size and speed are two independent axes

You cannot deduce a fixed verification time from a 4,627-byte signature. Speed also depends on:

- Architecture (x86-64/ARM64), CPU instructions, JIT, and provider.
- Parameter set (ML-DSA-44/65/87).
- Message size, streaming/hashing approach, and buffer allocations.
- HSM/cloud KMS network latency, rate limits, session pooling, and policy.
- Verifications per request, certificate chain length, batch size, and caching.

Proper evaluation takes two steps:

**Step 1 — correctness & interoperability:** sign/verify payloads and certificates across two independent implementations, exercising signature/parameter/key-id/encoding failures. **Step 2 — benchmark:** fix CPU/JDK/provider and input, warm up, repeat across many iterations, use JMH for microbenchmarks where appropriate, and measure real application throughput. Never cite percentages like "ML-DSA is X% slower than RSA" without specifying the environment and measurements.

For large payloads, feed data in chunks via `Signature.update(byte[])`, `Signature.update(ByteBuffer)`, or controlled streaming. However, you must sign the **exact full message bytes** per the profile. Never switch to HashML-DSA on your own and expect a pure ML-DSA verifier to accept it.

## 13. Error handling and common misconceptions

| Misconception or error | Accurate analysis | Remedy |
|---|---|---|
| "ML-DSA-65 has a 65-byte key." | `65` is a parameter set name; the raw public key is 1,952 bytes | Check the FIPS 204 table; do not guess from the suffix |
| "An ML-DSA private key is always 4,032 bytes." | That is the **expanded raw key** of ML-DSA-65; a seed can be 32 bytes | Distinguish seed/expanded/PKCS#8/HSM handles |
| "Public key `getEncoded()` is exactly 1,952 bytes." | Usually X.509 SPKI DER adding ASN.1/OID | Measure the actual encoding; do not mix raw and SPKI |
| "An ML-DSA signature in JWT is only 3,309 chars." | **3,309 bytes** in ML-DSA-65 equals **4,412 chars** in unpadded Base64URL | Raise token/header/DB limits accordingly |
| "Enabling `-XX:+UseZGC` or ML-KEM provides ML-DSA." | GC and KEM are distinct from digital signatures | Use `Signature.getInstance("ML-DSA")` |
| "JDK 24 ML-DSA is preview." | JEP 497 is a standard JCA implementation; no preview needed | Do not add `--enable-preview` unnecessarily |
| `NoSuchAlgorithmException: ML-DSA` | JDK/provider missing service, altered JCA config, custom stripped image, or JDK too old | Check `java --version`, provider services, and runtime image |
| `InvalidKeyException`/`InvalidKeySpecException` | Mismatched parameter set/algorithm, or incompatible encoding/provider | Align `ML-DSA-44/65/87`; use standard X.509/PKCS#8 |
| "`verify` returning true proves the sender is Bob." | Only verifies against the **supplied public key**, not key provenance | Trust Bob's certificate chain or pinned key |
| "Hashing with SHA-256 before `Signature("ML-DSA")` is HashML-DSA." | The two modes have different semantics | Follow FIPS 204 and profile; RFC 9881 uses pure ML-DSA |
| "ML-DSA replaces ML-KEM." | Signatures and key encapsulation serve different purposes | Use the proper primitive and protocol |
| "RFC 9881/9964 means every browser/JWT lib supports it." | Publishing an RFC does not automatically update clients/infrastructure | Test each library, provider, and operating system |
| "`Signature.sign()` must produce identical bytes every time." | ML-DSA allows randomized/hedged signing; never rely on repeated bytes | Compare with `verify`, not byte-for-byte signature equality |
| "Code from pre-standard Dilithium is FIPS 204 compatible." | **ML-DSA and pre-standard Dilithium are not compatible by default** | Use FIPS 204 identifiers, test vectors, and encodings |
| "FIPS 204 in the JDK means FIPS 140 certified." | Algorithm standard differs from cryptographic module certification | Check actual CMVP/FIPS validation |
| "Always pick 87 because longer signatures are stronger in all cases." | Must align with security policy and infrastructure; 87 costs more bandwidth | Check category/capacity and benchmark |
| "No `getEncoded()` from an HSM is an ML-DSA bug." | Non-exportable private keys may return **no** bytes | Design the signing service to work with key handles |
| "JDK 27 TLS hybrid ML-KEM means TLS signatures are ML-DSA." | Hybrid KEM is **key exchange**, not ML-DSA certificate signatures | Test TLS certificate chains/`CertificateVerify` separately |

## 14. Exercises and verification criteria

### Exercises

1. From FIPS 204, list the sizes of public keys, expanded private keys, and signatures for all three parameter sets. Why does a **32-byte private seed** not contradict the FIPS table?
2. Run `MlDsaSizing24` on JDK 24; record **signature bytes, SPKI DER bytes, PKCS#8 length (or non-exportable), and Base64URL length**. Identify which numbers are **fixed by FIPS** and which depend on the provider.
3. Choose ML-DSA-65: 1 million signatures per day must be stored, uncompressed, excluding payloads. Compute raw storage at roughly **3.309 GB in decimal** (3,309,000,000 bytes) and unpadded Base64URL at roughly **4.412 billion characters**. What additional overhead will arise?
4. Suppose the two Base64URL segments of the protected header and payload total 600 characters, and the signature is ML-DSA-87. The JWS Compact token is roughly **6,772 characters long, including the two separator dots** (600 + 6,170 + 2). Would an API gateway with a 4 KiB total header limit accommodate it?
5. Compare `ML-DSA-65` and Ed25519 signature lengths in a message queue with a 2 KiB message limit. Why can a message containing a single ML-DSA-65 signature exceed the limit even with an empty payload?
6. Modify one byte of the message in `MlDsaSizing24` and observe `verify()` returning `false`. What happens if you swap the public key with one from another key pair?
7. Design an illustrative JSON record with `version`, `alg`, `kid`, `payload`, and `signature`; if JWS compliance is required, why must you follow RFC 7515 + RFC 9964 instead of serializing that custom record?
8. Cross-check the RFC 9881 X.509 certificate profile: the ML-DSA-44/65/87 OIDs, `keyUsage`, and why `HashML-DSA` is disallowed in that PKIX profile.
9. Build a compatibility matrix covering three Java backends, one older mobile SDK, and one HSM: provider, algorithm, key format, PKIX, JWT, signature size limits, error handling, and rollback.
10. Design a system test at **1,000 verifications/s**, measuring p99 and RAM/bandwidth limits. Finalize the parameter set only after measuring your actual provider and workload.

### Completion checklist

- [ ] Know that ML-DSA is a **digital signature**, not KEM, data encryption, or key agreement.
- [ ] Know the FIPS 204 table: signatures **2,420 / 3,309 / 4,627 bytes**.
- [ ] Know raw public keys **1,312 / 1,952 / 2,592 bytes** and expanded private keys **2,560 / 4,032 / 4,896 bytes**.
- [ ] Distinguish expanded private keys from a **32-byte** seed, PKCS#8, and non-exportable HSM keys.
- [ ] Never use raw public key size as the length of X.509 SPKI `getEncoded()`.
- [ ] Compute unpadded Base64URL lengths: **3,227 / 4,412 / 6,170 characters**.
- [ ] Run `KeyPairGenerator`, `Signature`, and `KeyFactory`, and know `NamedParameterSpec.ML_DSA_44/65/87` exist since Java 24.
- [ ] Understand `ML-DSA-65` is the `SUN` default when uninitialized, yet **explicit selection is recommended**.
- [ ] Verify exact message bytes, enforce trust binding for public keys, and prevent replay/downgrade when required by protocol.
- [ ] Never confuse pure ML-DSA with HashML-DSA.
- [ ] Know **RFC 9881** for PKIX and **RFC 9964** for JOSE/COSE have been published.
- [ ] Never assume the ML-DSA API implies HSMs, X.509 path validation, JWT, or TLS are automatically compatible.
- [ ] Have plans for benchmarking, raising schema/limits, security auditing, key rotation, and rollback.
- [ ] Prefer a supported JDK; distinguish **JEP 497** from **ML-KEM JEP 496 / TLS hybrid JEP 527**.

## Official and current documentation

1. [NIST FIPS 204 — Module-Lattice-Based Digital Signature Standard](https://csrc.nist.gov/pubs/fips/204/final) — **Table 2**, sizes and security categories.
2. [NIST FIPS 204 PDF](https://nvlpubs.nist.gov/nistpubs/fips/NIST.FIPS.204.pdf) — Section 4, page 16, table of raw key/signature sizes and 32-byte seed.
3. [OpenJDK — JEP 497: Quantum-Resistant Module-Lattice-Based Digital Signature Algorithm](https://openjdk.org/jeps/497) — ML-DSA standardized in Java 24.
4. [Inside Java — JDK 24 Security Enhancements](https://inside.java/2025/04/08/jdk24-security-enhancements/) — `KeyPairGenerator`, `KeyFactory`, `Signature` APIs, and the three parameter sets.
5. [Oracle Java 24 — JDK Providers Documentation](https://docs.oracle.com/en/java/javase/24/security/oracle-providers.html) — `SUN` provider, ML-DSA-65 default, and standard services.
6. [Oracle Java 24 — Security Standard Algorithm Names](https://docs.oracle.com/en/java/javase/24/docs/specs/security/standard-names.html) — algorithm identifiers and parameter set names.
7. [Oracle Java 24 — NamedParameterSpec](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/security/spec/NamedParameterSpec.html) — `ML_DSA_44`, `ML_DSA_65`, and `ML_DSA_87` constants.
8. [Oracle Java 24 — Signature](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/security/Signature.html) — signing and verifying exact message bytes.
9. [RFC 9881 — ML-DSA in Internet X.509 PKIX](https://www.rfc-editor.org/rfc/rfc9881.html) — OIDs, public/private encodings, `keyUsage`, pure ML-DSA, and PKIX.
10. [RFC 9964 — ML-DSA for JOSE and COSE](https://www.rfc-editor.org/rfc/rfc9964.html) — key type `AKP`, signatures/keys, algorithm names, and encodings.
11. [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515.html) — JWS Compact Serialization structure and Base64URL.
12. [Oracle Java 27 — Security Standard Algorithm Names](https://docs.oracle.com/en/java/javase/27/docs/specs/security/standard-names.html) — verifying ML-DSA on newer JDKs.
13. [Oracle Java 27 — JSSE Reference Guide](https://docs.oracle.com/en/java/javase/27/security/java-secure-socket-extension-jsse-reference-guide.html) — TLS with cryptographic providers and negotiated groups.
14. [OpenJDK — JEP 527: Post-Quantum Hybrid Key Exchange for TLS 1.3](https://openjdk.org/jeps/527) — **hybrid KEM** in Java 27, not ML-DSA signatures.
