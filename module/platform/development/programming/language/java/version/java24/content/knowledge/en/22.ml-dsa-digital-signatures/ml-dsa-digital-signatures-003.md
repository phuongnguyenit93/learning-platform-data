# Generating and Converting ML-DSA Keys with KeyPairGenerator and KeyFactory

> **Chapter:** ML-DSA Digital Signatures — **JAVA_VERSION_JAVA24**. This lesson walks through generating **ML-DSA** post-quantum digital signature key pairs with `KeyPairGenerator`, converting between key objects and encoded formats with `KeyFactory`, and then signing/verifying a message to validate the restored keys. The focus is on supported APIs, algorithm parameters, key storage/transfer formats, and compatibility across JDK releases.

**Status as of November 2026:** **JEP 497** introduced ML-DSA in **JDK 24** as a **standard security library capability**, based on **NIST FIPS 204** — **not a preview or incubator feature**, using neither `--enable-preview` nor `--add-modules`. JDK 25–27 continue supporting it. However, **the PKCS#8 private key export format changed in recent updates**: JDK 26.0.2, JDK 25.0.4, and JDK 27 support `seed`, `expandedKey`, and `both` variants per **RFC 9881** and default to `seed`; new private key data **may fail to import on older JDK 24/25 builds**. You must check the **exact JDK build**, not just the major version number.

## 1. Learning objectives

After this lesson, you will be able to:

1. Explain that ML-DSA is used for **signing and verification**, unlike ML-KEM which is used for **key encapsulation/establishing a shared secret**.
2. Select `ML-DSA-44`, `ML-DSA-65`, or `ML-DSA-87` using `NamedParameterSpec` and `KeyPairGenerator`.
3. Distinguish the **algorithm family** name `"ML-DSA"` from **parameter set** names; avoid using RSA-style `initialize(256)` calls to configure ML-DSA.
4. Recognize `PrivateKey`, `PublicKey`, and `KeyPair`; understand that public keys can be shared while secret keys must be protected.
5. Export public keys in **X.509 SubjectPublicKeyInfo/DER** and private keys in **PKCS#8/DER** when permitted by the provider.
6. Use `X509EncodedKeySpec`, `PKCS8EncodedKeySpec`, `KeyFactory.generatePublic`, `generatePrivate`, `getKeySpec`, and `translateKey`.
7. Perform round-trip testing with `Signature.getInstance("ML-DSA")`, comparing valid/invalid messages and testing failure cases.
8. Understand the **seed/expandedKey/both** change in recent JDK updates and build compatibility tests across JDK 24/25/26/27.
9. Design secure key storage/exchange and plan provider, keystore, and certificate upgrades.

**Prerequisites:** JDK 24+ with an ML-DSA provider, a terminal, and basic familiarity with asymmetric keys and `byte[]`. Examples use only JCA and the Java standard library; no third-party libraries are required.

## 2. What problem does ML-DSA solve?

**ML-DSA (Module-Lattice-Based Digital Signature Algorithm)** is a **post-quantum digital signature** algorithm standardized by NIST in **FIPS 204**, based on module lattice problems. In real-world systems, the holder of the private key signs a **message byte sequence**, while the recipient uses the corresponding public key to verify it.

~~~mermaid
flowchart LR
    A["KeyPairGenerator<br/>ML-DSA-65"] --> B["PrivateKey<br/>keep secret"]
    A --> C["PublicKey<br/>distributable"]
    B --> D["Signature.initSign<br/>update(message)<br/>sign()"]
    D --> E["message + signature"]
    C --> F["Signature.initVerify<br/>update(message)<br/>verify(signature)"]
    E --> F
    F --> G["true / false"]
~~~

**ML-DSA does not do the following:**

- Does not **encrypt** message contents or hide data.
- Does not **authenticate the origin of a public key** by itself. If an attacker replaces the public key before the recipient verifies, a forged signature can be accepted under the attacker's key. A proper trust chain, certificate, or pinning is required.
- Does not replace **ML-KEM**: KEM establishes a secret for cryptographic protocols, whereas ML-DSA signs.
- Does not turn into TLS, certificate issuance, JAR signing, or a complete document-signing application simply because JCA provides the primitive.

### Distinguishing algorithm from parameter set

| Name | Meaning | Usage in Java |
|---|---|---|
| `ML-DSA` | **Algorithm family** name per FIPS 204 | `KeyPairGenerator.getInstance("ML-DSA")`, `KeyFactory.getInstance("ML-DSA")`, `Signature.getInstance("ML-DSA")` |
| `ML-DSA-44` | Parameter set for NIST category 2 security level | `NamedParameterSpec.ML_DSA_44` |
| `ML-DSA-65` | Parameter set for NIST category 3 security level | `NamedParameterSpec.ML_DSA_65` |
| `ML-DSA-87` | Parameter set for NIST category 5 security level | `NamedParameterSpec.ML_DSA_87` |

The numbers `44/65/87` are **not key lengths in bits**. They name internal parameter sets and target security levels and should not be passed as `initialize(44)`/`initialize(65)`/`initialize(87)` like key-size-based algorithms.

### Sizes per FIPS 204

| Parameter set | NIST security level | Raw public key | Raw expanded private key | Signature |
|---|---:|---:|---:|---:|
| `ML-DSA-44` | 2 | 1,312 bytes | 2,560 bytes | 2,420 bytes |
| `ML-DSA-65` | 3 | 1,952 bytes | 4,032 bytes | 3,309 bytes |
| `ML-DSA-87` | 5 | 2,592 bytes | 4,896 bytes | 4,627 bytes |

These figures describe **raw algorithm data** in FIPS 204; they are **not the lengths of `PublicKey.getEncoded()` or `PrivateKey.getEncoded()`**, because SPKI/PKCS#8 add ASN.1 structures, OIDs, and metadata. Under RFC 9881, a private key can also be represented by a **32-byte seed** instead of the larger expanded key; those 32 bytes are **not** the size of the entire PKCS#8 file.

**Trade-offs:** ML-DSA has larger public keys and signatures than many previously common signature algorithms. You must account for size limits on packets, certificates, CSRs, message queues, databases, caches, request bodies, and bandwidth overhead when integrating.

## 3. Java status by version

| Environment | Status | What to remember |
|---|---|---|
| **JDK 24** | **JEP 497** provides standard ML-DSA via the `SUN` provider | JCA APIs `KeyPairGenerator`/`KeyFactory`/`Signature` work directly; private-key encoding is equivalent to `expandedKey` |
| **Early JDK 25 releases** | ML-DSA continues to be supported | Check update level and `seed` import capability |
| **JDK 25.0.4 and updates supporting the change** | Supports PKCS#8 `seed`, `expandedKey`, and `both` per RFC 9881 | Defaults to `seed` in builds containing JDK-8347938 |
| **JDK 26.0.2 and updates supporting the change** | Configurable new private key format | Do not look only at "JDK 26" to guess exact encoding; check the build |
| **JDK 27** | Continues ML-DSA; RFC 9881 format is standard | `seed` by default, `expandedKey` when compatibility with older JDKs is needed |

**Important milestone:** The switch to `seed` did not occur on the same date JEP 497 arrived in Java 24. It was a **later security-library change** announced by Oracle in the release notes for JDK 25.0.4, JDK 26.0.2, and JDK 27. Some vendors may backport it to other builds. When handling stored keys, record **vendor + full build number + encoding** in your compatibility tracking.

### Do not confuse with legacy algorithm names

ML-DSA is based on the algorithm family formerly researched as CRYSTALS-Dilithium, but the **FIPS 204** standard has specific specification details and standardized formats. Do not assume keys/signatures from older `Dilithium` libraries are byte-compatible with Java 24's `ML-DSA`.

Similarly, `ML-KEM-768` belongs to **FIPS 203**, not a valid parameter set for `Signature.getInstance("ML-DSA")`.

## 4. `KeyPairGenerator`: generating keys with the right parameter set

### 4.1. Basic Java code

~~~java
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.SecureRandom;
import java.security.spec.NamedParameterSpec;

// Inside a Java method:
KeyPairGenerator generator =
        KeyPairGenerator.getInstance("ML-DSA");

generator.initialize(
        NamedParameterSpec.ML_DSA_65,
        new SecureRandom()
);

KeyPair pair = generator.generateKeyPair();
~~~

**Step-by-step walkthrough:**

1. `getInstance("ML-DSA")` locates an implementation registered with the Java Cryptography Architecture.
2. `NamedParameterSpec.ML_DSA_65` selects the target **parameter set**.
3. `new SecureRandom()` supplies an appropriate randomness source for key generation; never use `Random` or a fixed seed in production.
4. `generateKeyPair()` creates a matching `PrivateKey` and `PublicKey`, not a key pair for ML-KEM.

If `initialize` is not called on the `SUN` provider's `KeyPairGenerator.getInstance("ML-DSA")`, it defaults to **ML-DSA-65**; however, **specify it explicitly** so behavior does not depend on provider defaults or product configuration.

### 4.2. Using the parameter set name directly

The standard names also allow:

~~~java
KeyPairGenerator generator =
        KeyPairGenerator.getInstance("ML-DSA-87");

KeyPair pair = generator.generateKeyPair();
~~~

In that example, the generator is bound to parameter set 87. Even so, a key generated by it will typically still report:

~~~text
pair.getPublic().getAlgorithm() → "ML-DSA"
~~~

This is the **algorithm family name** returned by `Key.getAlgorithm()`, not a complete check of the parameter set. Do not conclude a key uses `-65` merely because `getAlgorithm()` returns `"ML-DSA"`. Select the parameter set explicitly when generating, and verify metadata/encoding or `AsymmetricKey.getParams()` when supported by the provider.

### 4.3. Do not use `initialize(int)` to choose ML-DSA

~~~java
// DO NOT treat this as the standard way to pick ML-DSA-65:
generator.initialize(65);
~~~

`KeyPairGenerator.initialize(int)` has different meanings depending on algorithm and provider. The parameter set names `ML-DSA-44`, `ML-DSA-65`, and `ML-DSA-87` are published through `NamedParameterSpec`; use them to express intent clearly.

## 5. Distinguishing `KeyPair`, `PrivateKey`, and `PublicKey`

~~~java
KeyPair pair = generator.generateKeyPair();

PrivateKey privateKey = pair.getPrivate(); // Held only by signer.
PublicKey publicKey = pair.getPublic();    // Needed by verifier.
~~~

These types live in `java.security`. **`PrivateKey` and `PublicKey` are interfaces**, sparing applications from reading internal lattice byte layouts or manipulating raw keys manually.

### `Key.getAlgorithm()` and `Key.getFormat()`

| Call | What to expect from a typical JDK provider |
|---|---|
| `privateKey.getAlgorithm()` | `"ML-DSA"` (algorithm family) |
| `publicKey.getAlgorithm()` | `"ML-DSA"` |
| `publicKey.getFormat()` | `"X.509"`, meaning encoded **SubjectPublicKeyInfo** (SPKI) |
| `privateKey.getFormat()` | `"PKCS#8"`, meaning the private key wrapped in PKCS#8 format |
| `key.getEncoded()` | DER byte array if the provider permits export; **may return `null`** for HSM/opaque keys |

**Important:** The string `"X.509"` in `publicKey.getFormat()` **does not make the public key an X.509 certificate**. SPKI holds the public key and algorithm identifier; a certificate also has issuer, subject, validity, signature, and chain validation rules. You cannot take `publicKey.getEncoded()` and call it an "issued certificate."

## 6. `KeyFactory`: converting between key objects and key specifications

`KeyPairGenerator` creates key objects; `KeyFactory` converts between **opaque key objects** and **key specifications** that may contain encoded bytes.

~~~mermaid
flowchart TD
    A["KeyPairGenerator<br/>generateKeyPair()"] --> B["PublicKey"]
    A --> C["PrivateKey"]
    B --> D["X509EncodedKeySpec<br/>SPKI DER"]
    C --> E["PKCS8EncodedKeySpec<br/>PKCS#8 DER"]
    D --> F["KeyFactory.generatePublic"]
    E --> G["KeyFactory.generatePrivate"]
    F --> H["Re-imported PublicKey"]
    G --> I["Re-imported PrivateKey"]
    H --> J["Signature.verify"]
    I --> K["Signature.sign"]
~~~

### Common transformations

| API | Input | Output |
|---|---|---|
| `KeyPairGenerator.generateKeyPair()` | Parameter set + randomness source | `KeyPair` |
| `publicKey.getEncoded()` | `PublicKey` | SPKI/DER `byte[]`, if exportable |
| `privateKey.getEncoded()` | `PrivateKey` | PKCS#8/DER `byte[]`, if exportable |
| `new X509EncodedKeySpec(bytes)` | SPKI DER | `KeySpec` holding encoded public key |
| `new PKCS8EncodedKeySpec(bytes)` | PKCS#8 DER | `KeySpec` holding encoded private key |
| `KeyFactory.generatePublic(spec)` | `X509EncodedKeySpec` | `PublicKey` |
| `KeyFactory.generatePrivate(spec)` | `PKCS8EncodedKeySpec` | `PrivateKey` |
| `KeyFactory.getKeySpec(key, specClass)` | Key object | Corresponding `KeySpec`, if provider permits |
| `KeyFactory.translateKey(key)` | Key object possibly from another provider | Key object supported by the factory's provider |

**Two distinct directions:** `generatePublic`/`generatePrivate` **import data** into key objects; `getKeySpec`/`getEncoded` are ways to **export representations** when permitted by the provider. `translateKey` is typically used when converting **between providers/key representations**, not as a default step for every signing operation.

### Basic conversion code

~~~java
import java.security.KeyFactory;
import java.security.PrivateKey;
import java.security.PublicKey;
import java.security.spec.PKCS8EncodedKeySpec;
import java.security.spec.X509EncodedKeySpec;

// Given KeyPair pair:
KeyFactory factory = KeyFactory.getInstance("ML-DSA");

byte[] spkiDer = pair.getPublic().getEncoded();
byte[] pkcs8Der = pair.getPrivate().getEncoded();

PublicKey importedPublic =
        factory.generatePublic(new X509EncodedKeySpec(spkiDer));

PrivateKey importedPrivate =
        factory.generatePrivate(new PKCS8EncodedKeySpec(pkcs8Der));
~~~

**This snippet sits inside a method** and omits `getEncoded() == null` checks. The complete program below includes those checks.

**Confidentiality note:** `pkcs8Der` in this example is **PKCS#8 without automatic password encryption**; it **contains secret key material**. `PrivateKey.getFormat()` returning `"PKCS#8"` **does not mean a file is encrypted on disk**.

## 7. Complete program: generate, re-import, sign, and verify

Create **`MLDSAKeyConversion.java`**. The example stays purely **in memory** and creates no files containing private keys.

~~~java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.KeyFactory;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.PrivateKey;
import java.security.PublicKey;
import java.security.SecureRandom;
import java.security.Signature;
import java.security.spec.NamedParameterSpec;
import java.security.spec.PKCS8EncodedKeySpec;
import java.security.spec.X509EncodedKeySpec;
import java.util.Arrays;

public class MLDSAKeyConversion {

    private static byte[] sign(PrivateKey key, byte[] message)
            throws GeneralSecurityException {
        Signature signer = Signature.getInstance("ML-DSA");
        signer.initSign(key);
        signer.update(message);
        return signer.sign();
    }

    private static boolean verify(
            PublicKey key, byte[] message, byte[] signature)
            throws GeneralSecurityException {
        Signature verifier = Signature.getInstance("ML-DSA");
        verifier.initVerify(key);
        verifier.update(message);
        return verifier.verify(signature);
    }

    public static void main(String[] args) throws Exception {
        KeyPairGenerator generator =
                KeyPairGenerator.getInstance("ML-DSA");
        generator.initialize(
                NamedParameterSpec.ML_DSA_65,
                new SecureRandom()
        );
        KeyPair original = generator.generateKeyPair();

        // Export the two standard wrapper formats if permitted by the provider.
        byte[] publicDer = original.getPublic().getEncoded();
        byte[] privateDer = original.getPrivate().getEncoded();

        if (publicDer == null || privateDer == null) {
            throw new IllegalStateException(
                    "Provider does not allow exporting one or both keys");
        }

        KeyFactory factory = KeyFactory.getInstance("ML-DSA");
        PublicKey restoredPublic = factory.generatePublic(
                new X509EncodedKeySpec(publicDer)
        );
        PrivateKey restoredPrivate = factory.generatePrivate(
                new PKCS8EncodedKeySpec(privateDer)
        );

        byte[] message = "order:2026-11:receipt-001"
                .getBytes(StandardCharsets.UTF_8);

        byte[] signature = sign(restoredPrivate, message);
        boolean valid = verify(restoredPublic, message, signature);

        // Negative test: same signature, but modified message.
        byte[] modified = message.clone();
        modified[0] ^= 1;
        boolean acceptedModified = verify(
                restoredPublic, modified, signature
        );

        if (!valid || acceptedModified) {
            throw new AssertionError("ML-DSA round-trip failed");
        }

        System.out.println("Key algorithm: "
                + restoredPublic.getAlgorithm());
        System.out.println("Public format: "
                + restoredPublic.getFormat());
        System.out.println("Private format: "
                + restoredPrivate.getFormat());
        System.out.println("Round-trip verify: " + valid);
        System.out.println("Modified message accepted: " + acceptedModified);
        System.out.println("Signature size: " + signature.length + " bytes");

        // Best effort: wipe the DER private arrays we own.
        Arrays.fill(privateDer, (byte) 0);
    }
}
~~~

### Compile and run

On **JDK 24 or newer**:

~~~shell
java --version
javac MLDSAKeyConversion.java
java MLDSAKeyConversion
~~~

No `--enable-preview`, `--add-modules`, or `--add-exports` is needed to use ML-DSA in JDK 24.

Expected output on the default JDK provider:

~~~text
Key algorithm: ML-DSA
Public format: X.509
Private format: PKCS#8
Round-trip verify: true
Modified message accepted: false
Signature size: 3309 bytes
~~~

**Why is the signature 3309 bytes long?** The program selected `ML-DSA-65`; FIPS 204 specifies a 3309-byte signature for this parameter set. This is **not** the length of the private key or SPKI DER.

**Why not print the private key bytes?** `privateDer` holds a secret, whereas `signature` may be sent publicly when specified by the protocol. Calling `Arrays.fill(privateDer, 0)` only reduces the window during which an application-managed buffer holds the secret; it **does not guarantee zeroing copies inside the provider, heap, or JVM**. In strict environments, use an HSM/keystore with an appropriate lifecycle.

**Do not compare two signature arrays to prove keys are identical**: depending on algorithm/provider/signing mode, valid signatures may involve randomness. The right proof is **`Signature.verify()`** returning `true` for the original message and `false` for a modified message.

## 8. Switching parameter sets: 44, 65, and 87

The following program tests each parameter set through the **standardized API path**.

Create **`MLDSAParameterSets.java`**:

~~~java
import java.nio.charset.StandardCharsets;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.Signature;
import java.security.spec.NamedParameterSpec;

public class MLDSAParameterSets {
    private static void check(NamedParameterSpec parameters,
                              int expectedSignatureBytes)
            throws Exception {
        KeyPairGenerator generator =
                KeyPairGenerator.getInstance("ML-DSA");
        generator.initialize(parameters);
        KeyPair pair = generator.generateKeyPair();

        byte[] message = "message-for-ML-DSA"
                .getBytes(StandardCharsets.UTF_8);

        Signature signer = Signature.getInstance("ML-DSA");
        signer.initSign(pair.getPrivate());
        signer.update(message);
        byte[] signature = signer.sign();

        Signature verifier = Signature.getInstance("ML-DSA");
        verifier.initVerify(pair.getPublic());
        verifier.update(message);

        if (!verifier.verify(signature)
                || signature.length != expectedSignatureBytes) {
            throw new AssertionError("Parameter set error " + parameters.getName());
        }

        System.out.println(parameters.getName() + ": PASS, signature="
                + signature.length + " bytes");
    }

    public static void main(String[] args) throws Exception {
        check(NamedParameterSpec.ML_DSA_44, 2420);
        check(NamedParameterSpec.ML_DSA_65, 3309);
        check(NamedParameterSpec.ML_DSA_87, 4627);
    }
}
~~~

Run:

~~~shell
javac MLDSAParameterSets.java
java MLDSAParameterSets
~~~

Expected output:

~~~text
ML-DSA-44: PASS, signature=2420 bytes
ML-DSA-65: PASS, signature=3309 bytes
ML-DSA-87: PASS, signature=4627 bytes
~~~

**Selection rule:** Higher security levels come with larger keys and signatures and may consume more CPU, RAM, and bandwidth. Select based on threat model, security lifetime, protocol standards, interoperability, and organizational policy; do not use `ML-DSA-87` everywhere just because it is "the largest."

## 9. `KeyFactory.getKeySpec` and `KeyFactory.translateKey`

### 9.1. Exporting representations via `getKeySpec`

If a key is exportable and supported by the provider, you can extract a key spec from the key object rather than calling `getEncoded()` directly:

~~~java
import java.security.KeyFactory;
import java.security.spec.PKCS8EncodedKeySpec;
import java.security.spec.X509EncodedKeySpec;

// Given KeyPair pair:
KeyFactory factory = KeyFactory.getInstance("ML-DSA");

X509EncodedKeySpec publicSpec =
        factory.getKeySpec(
                pair.getPublic(), X509EncodedKeySpec.class);

PKCS8EncodedKeySpec privateSpec =
        factory.getKeySpec(
                pair.getPrivate(), PKCS8EncodedKeySpec.class);

byte[] spkiDer = publicSpec.getEncoded();
byte[] pkcs8Der = privateSpec.getEncoded();
~~~

This snippet **is not a standalone program** and **exports another copy of the private key into memory**. Use `getKeySpec(..., PKCS8EncodedKeySpec.class)` only when export is genuinely required; when an application only signs and does not export keys, keeping the `PrivateKey` inside the provider/HSM is usually safer.

### 9.2. Translating keys across providers

~~~java
KeyFactory targetFactory = KeyFactory.getInstance("ML-DSA");
// foreignKey: Key object from another provider, assumed compatible.
var translated = targetFactory.translateKey(foreignKey);
~~~

`translateKey` requires the target provider to understand the key source. When two providers support ML-DSA but use different internal private representations, translation **may** require access to the keying material. If the key is **non-extractable** inside an HSM, translating it into a software provider may be disallowed; this is usually the **correct security behavior**.

**Do not confuse them:** `translateKey` **is not** `generatePrivate`. If you already have PKCS#8 DER bytes, the natural path is `generatePrivate(new PKCS8EncodedKeySpec(bytes))`; if you have a **`Key` object** from another provider, `translateKey` is the operation to consider.

### 9.3. Do not assume arbitrary specialized `KeySpec` types exist

JCA `KeyFactory` supports various `KeySpec` classes depending on algorithm and provider. For ML-DSA in this lesson, **`X509EncodedKeySpec` and `PKCS8EncodedKeySpec` are the primary interoperability paths**. Do not cast ML-DSA keys to classical `DSAPrivateKey`/`DSAPublicKey`: having `DSA` in `ML-DSA` **does not turn it into traditional DSA** with `p, q, g, x, y`.

## 10. SPKI/PKCS#8 formats and OIDs

### 10.1. Public key — SubjectPublicKeyInfo

`PublicKey.getEncoded()` returns the DER encoding of a **SubjectPublicKeyInfo (SPKI)** structure when `getFormat() == "X.509"`. It contains:

- **`AlgorithmIdentifier`**, typically holding the OID for parameter set `ML-DSA-44/65/87`.
- **`SubjectPublicKey`**, containing the public key bytes in the representation defined by the encoding standard.

Example:

~~~text
PublicKey (ML-DSA-65)
    └── X.509 / SubjectPublicKeyInfo (DER)
           ├── AlgorithmIdentifier: id-ML-DSA-65
           └── subjectPublicKey: public-key bytes
~~~

SPKI **is not an X.509 certificate**. When an actual certificate is needed, there must be an issuer, subject, validity period, issuance rules, CA signature, and validation logic. JDK support for ML-DSA keys **does not automatically guarantee** every PKI tool in a system supports ML-DSA certificates.

### 10.2. Private key — PKCS#8

`PrivateKey.getEncoded()` returns **PKCS#8 DER** when the provider supports export. The outer structure includes:

- Version information.
- **`PrivateKeyAlgorithmIdentifier`** identifying ML-DSA and the parameter set.
- Field holding the private key in the standardized representation.
- Optional metadata/attributes depending on structure.

**Plain PKCS#8 does not protect secrets with a password or encryption.** **`EncryptedPrivateKeyInfo`**, keystores, HSM/KMS, and access control are separate steps. Never store private DER bytes in Git, stdout, chat, logs, Docker images, or public object storage.

## 11. Major change from JDK 25/26 to JDK 27: `seed` and `expandedKey`

This is the area most likely to **break migration even when `KeyPairGenerator` and `KeyFactory` code has not changed**.

### 11.1. Three private key representations under RFC 9881

RFC 9881 defines a PKCS#8 format with an **ASN.1 CHOICE** field:

| Configuration value | Inside the private key | Characteristics |
|---|---|---|
| `seed` | **32-byte seed** (ξ) | Can regenerate the expanded private key; compact, recommended by RFC 9881 for efficient storage. |
| `expandedKey` | **Expanded private key** per FIPS 204 | Matches the default representation in earlier JDK 24/25 builds; larger footprint. |
| `both` | Both seed and expanded key | Larger footprint; useful when carrying both forms and checking consistency. |

**Do not equate them:** the "32-byte seed" is the key payload **inside** the structure; a PKCS#8 DER file in `seed` mode still has an ASN.1 wrapper and **is not 32 bytes long**. Likewise, `expandedKey` for `ML-DSA-65` holds **4,032 bytes of raw key material**, while the full PKCS#8 encoding is larger.

Per RFC 9881, **the seed cannot be recovered from an expanded private key** once the seed has been discarded. Consequently, "converting" an older key that only has the expanded form into the new seed format **is not always possible**. Avoid promising that every existing private key can be shrunk down to 32 bytes.

### 11.2. Changes across JDK builds

Oracle documentation for **JDK-8347938** confirms:

- Releases introducing ML-DSA in **JDK 24** used an encoding equivalent to `expandedKey`.
- **JDK 25.0.4**, **JDK 26.0.2**, and **JDK 27** added support for reading/writing all three forms per RFC 9881; the default when generating new keys changed to `seed`.
- Newer JDKs **can read** expanded keys from older builds.
- Older JDKs **cannot necessarily read** `seed` private keys generated by newer JDKs.
- Vendors may backport the change into other update releases; rely on **testing the exact version/build**, rather than a major-version table alone.

### 11.3. Selecting a format compatible with older JDKs

On **JDK releases that include JDK-8347938**, you can set the system property at startup:

~~~shell
java -Djdk.mldsa.pkcs8.encoding=expandedKey MLDSAKeyConversion
~~~

The property:

~~~text
jdk.mldsa.pkcs8.encoding
~~~

accepts one of the three values `seed`, `expandedKey`, `both`, case-insensitively per the release notes. A **security property** of the same name also exists; if the **system property `-D...`** is set, it **takes precedence** over the security property.

**What the property actually does:** Controls the encoding used when **generating new keys** via `KeyPairGenerator` and when **translating keys** via `KeyFactory.translateKey` on supporting JDKs. It **does not automatically rewrite a previously exported PKCS#8 file**. When migrating keys across providers or JDK versions, you may need to translate the key per provider/Oracle guidance, then **re-export and test importing on the target JDK**.

> **Do not apply this property as a "fix" on older JDK 24**: that release lacks the RFC 9881 `seed/both` selection mechanism. The safe approach is to generate `expandedKey` on a supporting JDK and test importing it on the older JDK in your test environment; if format/software is incompatible, keep a compatible key-generation path until the entire fleet is upgraded.

### 11.4. Cross-version verification workflow

~~~mermaid
flowchart TD
    A["Generate key on source JDK<br/>record version and encoding"] --> B["Export SPKI DER + PKCS#8 DER<br/>protect private key"]
    B --> C["Import SPKI with KeyFactory<br/>on target JDK"]
    C --> D["Import PKCS#8 with KeyFactory<br/>on target JDK"]
    D --> E{"Import succeeded?"}
    E -->|"No"| F["Check seed / expandedKey,<br/>provider, OID, version"]
    E -->|"Yes"| G["Sign with imported private key<br/>Verify with imported public key"]
    G --> H{"Result true?"}
    H -->|"No"| F
    H -->|"Yes"| I["Mark compatible<br/>with test metadata"]
~~~

**Do not compare PKCS#8 file lengths alone** to conclude whether it contains `seed` or `expandedKey`. The ASN.1 format must be parsed according to RFC 9881 tags/policy; overall length can also vary with wrappers/attributes. In applications, let the proper version's provider `KeyFactory` perform decoding.

### 11.5. Note on certificate updates and signing tools

JDK 24 supporting `KeyFactory`/`Signature` for ML-DSA **does not mean** every higher-level tool supported it at the same time. For example, **JDK 26** added support for signing/verifying JARs with ML-DSA in `JarSigner`/`jarsigner` per RFC 9882. When building PKI or software supply chains, check the **exact tools and JDK versions**, rather than extrapolating from raw byte-signing APIs to end-to-end product support.

## 12. Inspecting the actual provider

On HotSpot/Oracle/OpenJDK JDK 24+, ML-DSA resides in the **`SUN`** provider per release documentation; however, enterprise provider configurations can vary, or an HSM/PKCS#11 provider may differ in support.

Check the JDK distribution:

~~~shell
java --version
java -XshowSettings:properties -version
~~~

Example of printing the selected provider name:

~~~java
import java.security.KeyFactory;
import java.security.KeyPairGenerator;
import java.security.Signature;

// Inside a method declaring throws GeneralSecurityException:
System.out.println(
        KeyPairGenerator.getInstance("ML-DSA").getProvider().getName()
);
System.out.println(
        KeyFactory.getInstance("ML-DSA").getProvider().getName()
);
System.out.println(
        Signature.getInstance("ML-DSA").getProvider().getName()
);
~~~

**What to verify in staging:**

- Whether the provider actually supplies `KeyPairGenerator`, `KeyFactory`, and `Signature` for ML-DSA.
- Whether it supports all parameter sets `44/65/87` or only a subset.
- Whether it allows exporting `PublicKey.getEncoded()` and `PrivateKey.getEncoded()`.
- Whether it can import externally received SPKI/PKCS#8 keys, especially `seed`/`expandedKey` forms.
- Whether it supports opaque/non-extractable keys from HSMs, hardware-backed keys, or tokens.
- Where deployments have a specific FIPS boundary/approval, whether the running provider and version are validated under policy. An algorithm conforming to FIPS 204 **does not mean the entire provider/configuration is FIPS-validated**.

A **`NoSuchAlgorithmException`** when calling `getInstance("ML-DSA")` must never be "fixed" by downgrading to legacy DSA, adding `--enable-preview`, or writing a custom unverified parser. Inspect the JDK/runtime/provider list, algorithm names, and security policy first.

## 13. Secure key storage and exchange

### Public keys

- May be distributed as `SubjectPublicKeyInfo`/DER or placed into standard-compliant certificates/CSRs.
- Origin must be authenticated (certificate chain, pinned key, trusted directory, or signed metadata).
- Record metadata: parameter set, fingerprint using an appropriate hash, format version, and validity period.
- **SPKI is not a certificate**; `KeyFactory.generatePublic` succeeding **does not prove** the public key comes from a trusted origin.

### Private keys

- Prefer a keystore/HSM/KMS with appropriate protection policies, auditing, and lifecycle management.
- When export is necessary, use a **secure encryption/key-wrapping mechanism** and manage the decryption key separately. `PKCS8EncodedKeySpec` is not an "encrypted private key."
- Never write private bytes to temporary files for debugging, send them in JSON APIs, commit them to Git, or log them as Base64/hex.
- If an application requires non-exportable private keys, `getEncoded() == null` is valid; do not force a software provider solely to obtain `byte[]`.
- Secret material extracted via `getEncoded()` can be copied; `Arrays.fill` is only **best effort**, not guaranteed zeroization.
- Remember that `seed` is a short secret **sufficient to regenerate the entire private key**: it requires protection just as strict as the expanded key.

### Trust criteria

An ML-DSA signature proves that the signature matches the **public key passed to verify**; it does not authenticate the signer on its own. To establish signer identity, you need a trusted binding between the public key and an identity or device.

## 14. Common errors and misconceptions

| Symptom | Possible cause | Resolution |
|---|---|---|
| `NoSuchAlgorithmException: ML-DSA` | JDK too old, missing provider, or policy disables the algorithm | Use a supporting JDK 24+, inspect providers and algorithm names. |
| `InvalidAlgorithmParameterException` during `initialize` | Wrong `NamedParameterSpec` or provider does not support the parameter set | Use `ML_DSA_44`/`ML_DSA_65`/`ML_DSA_87` from JDK 24+. |
| `InvalidKeySpecException` when importing PKCS#8 private key on an older JDK | New `seed` file from JDK 25 update/JDK 26 update/27 is unsupported on the older JDK | Use `expandedKey` on a JDK with JDK-8347938, test on target JVM. |
| Importing public DER with `PKCS8EncodedKeySpec` | Swapped private/public wrapper | Public → `X509EncodedKeySpec`; private → `PKCS8EncodedKeySpec`. |
| `getEncoded() == null` | Opaque or hardware-backed key; provider disallows export | Keep using the key via the provider; do not try to extract the secret. |
| `Signature.verify` returns `false` | Mismatched message, signature, public key, or parameter set | Check byte-level encoding, exact key, and protocol transcript. |
| `Signature.initVerify` rejects the key | Key is not ML-DSA or provider is incompatible | Use the matching `KeyFactory`/provider and parameter set. |
| `Signature.getInstance("SHA256withML-DSA")` not found | Combining names by RSA/ECDSA habit | Use `"ML-DSA"` or the proper JCA parameter-set name; check provider docs. |
| `PublicKey.getAlgorithm()` is only `"ML-DSA"` | That is the **algorithm family** name, not the parameter set | Record the parameter set at creation; verify OID/params on import. |
| `Signature` on the same message yields different bytes | Signing may incorporate randomness | Check with `verify`; do not compare raw signatures across runs. |
| `public.getEncoded()` size differs from 1952 even with ML-DSA-65 | It is SPKI DER, which includes a wrapper | Do not apply raw FIPS sizes to full DER encodings. |
| Program prints private key as Base64 | Confusing "encoded" with "encrypted" | Stop logging, revoke/rotate exposed keys, enforce secret management. |
| Thinking ML-DSA replaces ML-KEM | Mixing up signatures and KEM | ML-DSA signs; ML-KEM encapsulates secrets and does not sign. |
| Running `java --enable-preview` to "enable ML-DSA" | Confusing JEP 497 with a preview feature | ML-DSA is standard from Java 24; no preview flag needed. |
| JDK 27 generates `seed` that JDK 24 cannot read | PKCS#8 format change per RFC 9881 | Use a compatible encoding and run cross-version import tests. |
| Assuming FIPS 204 means the provider is FIPS validated | Confusing algorithm standard with implementation certification | Verify certification and policy/provider scope separately. |

## 15. Pre-production test suite

### 15.1. Key lifecycle tests

1. Generate a `KeyPair` for each parameter set 44/65/87; verify algorithm/provider.
2. Call `getEncoded()` on public/private keys when permitted by the provider.
3. Import `X509EncodedKeySpec` and `PKCS8EncodedKeySpec` via `KeyFactory.generatePublic/Private`.
4. Sign with the re-imported private key, verify with the re-imported public key.
5. Re-verify with one byte of the message changed: must be **false**.
6. Sign with key pair A's private key, verify with key pair B's public key: must be **false**.
7. For HSMs, test the `getEncoded() == null` case and operate `Signature` directly on the key object; **do not** require private export for testing.

### 15.2. PKCS#8 compatibility tests

| Private key producer | Private key consumer | Outcome to verify |
|---|---|---|
| JDK 24, expandedKey | JDK 24 | Import and sign/verify succeed |
| JDK 24, expandedKey | JDK 27 | Import and sign/verify succeed |
| JDK 27, default seed | JDK 24 | Expected **incompatible**; must be caught by tests |
| JDK 27, `expandedKey` | JDK 24 | Test import/verify on target JDK; Oracle-recommended compatibility path |
| JDK 25.0.4 or JDK 26.0.2 | Older JDK prior to change | Check property/encoding value and run real tests |

Never replace test results with assumptions like "newer Java means every key is compatible" or "same ML-DSA name means identical ASN.1 encoding."

### 15.3. Certificate/protocol tests

- Is the system configured with the exact **OID and parameter set** per RFC 9881?
- Do receiving verifiers support the corresponding **public key, signature encoding, and certificate path**?
- If using JOSE/COSE, is the proper ML-DSA standard used (such as **RFC 9964**), rather than invented header names?
- Have size limits on requests, CSRs, certificates, key stores, and queues been updated?
- Do the JDK releases and tools (`jarsigner`, TLS/PKIX/HSM) share the required level of support?

## 16. Hands-on exercises

1. **Key generation:** Use `KeyPairGenerator.getInstance("ML-DSA")` and `NamedParameterSpec.ML_DSA_65`. Why must you not use `initialize(65)`?
2. **Switch parameter sets:** Run `MLDSAParameterSets` and observe 2420/3309/4627-byte signatures; explain why security levels and sizes change.
3. **Round-trip:** Run `MLDSAKeyConversion` and explain the differences among `generatePublic`, `generatePrivate`, and `translateKey`.
4. **Public DER:** Create an `X509EncodedKeySpec` from `public.getEncoded()` and verify a signature. Why is SPKI not a certificate?
5. **Private DER:** Create a `PKCS8EncodedKeySpec` from `private.getEncoded()` **in memory only**, and sign. Explain why raw PKCS#8 must never be committed to Git.
6. **Tampering:** Flip one byte in the message; verify why `verify` returns false. Do not claim signatures solve public key authentication.
7. **Key swap:** Generate pairs A and B, sign with A's private key, and verify with B's public key. Explain the outcome.
8. **Provider:** Inspect `getProvider()` and `getEncoded()` support. If an HSM returns `null`, how should the system handle it?
9. **Seed/expanded:** On a JDK containing JDK-8347938, compare `-Djdk.mldsa.pkcs8.encoding=expandedKey` against the default. Compare file lengths, while **never using length to decode ASN.1**.
10. **Cross-JDK:** Test importing a key generated by JDK 27 into JDK 24, record JDK names/builds and format; propose a safe migration plan.
11. **Sizes:** Why is an ML-DSA-65 raw public key 1952 bytes while SPKI DER can be longer? Why does a 32-byte private key seed not mean the PKCS#8 file is 32 bytes long?
12. **Production design:** A document-signing service uses ML-DSA and must keep private keys in an HSM. Draft a checklist covering key protection, public key authentication, restore testing, and provider updates.

**Completion criteria:** You can generate the right ML-DSA parameter sets, export/import keys with standard `KeySpec` classes when permitted by the provider, prove round-trip operation with `Signature.verify`, recognize the PKCS#8 change in newer JDKs, and protect private keys in production environments.

## 17. Official references

1. OpenJDK, [JEP 497: Quantum-Resistant Module-Lattice-Based Digital Signature Algorithm](https://openjdk.org/jeps/497) — ML-DSA added in JDK 24 per FIPS 204.
2. Oracle/Inside Java, [JDK 24 Security Enhancements](https://inside.java/2025/04/08/jdk24-security-enhancements/) — confirms the `SUN` provider has `KeyPairGenerator`, `KeyFactory`, `Signature`, and the parameter sets.
3. Oracle, [Java Security Standard Algorithm Names — Java 24](https://docs.oracle.com/en/java/javase/24/docs/specs/security/standard-names.html) — `ML-DSA` and `ML-DSA-44/65/87` names for JCA.
4. Oracle, [`NamedParameterSpec` — Java SE 24](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/security/spec/NamedParameterSpec.html) — `ML_DSA_44`, `ML_DSA_65`, `ML_DSA_87`.
5. Oracle, [`KeyPairGenerator` — Java SE 24](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/security/KeyPairGenerator.html) — initializing the generator and generating a `KeyPair`.
6. Oracle, [`KeyFactory` — Java SE 24](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/security/KeyFactory.html) — `generatePublic`, `generatePrivate`, `getKeySpec`, `translateKey`.
7. Oracle, [`Signature` — Java SE 24](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/security/Signature.html) — signing, verification, and data checking.
8. Oracle, [JDK 25.0.4 Release Notes](https://www.oracle.com/java/technologies/javase/25-0-4-relnotes.html) — backport of PKCS#8 `seed`/`expanded`/`both` support.
9. Oracle, [JDK 26 Consolidated Release Notes](https://www.oracle.com/java/technologies/javase/26all-relnotes.html) — JDK 26.0.2 includes `jdk.mldsa.pkcs8.encoding` and `seed` default.
10. Oracle, [JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html) — current PKCS#8 format and compatibility with older JDKs.
11. IETF, [RFC 9881: Algorithm Identifiers for ML-DSA in X.509 PKI](https://www.rfc-editor.org/rfc/rfc9881) — SPKI, PKCS#8 ASN.1 CHOICE `seed/expandedKey/both`, and OIDs.
12. NIST, [FIPS 204: Module-Lattice-Based Digital Signature Standard](https://csrc.nist.gov/pubs/fips/204/final) — algorithm, security levels, and key/signature sizes.
13. IETF, [RFC 9964: ML-DSA for JOSE and COSE](https://www.rfc-editor.org/rfc/rfc9964) — context for deploying signatures in application formats.

> **Key takeaway:** `KeyPairGenerator` **generates keys**, `KeyFactory` **converts between key objects and key specs**, and `Signature` **signs/verifies**. **ML-DSA is standardly supported since Java 24**, but **PKCS#8 private key formats can differ across update releases**; check `seed/expandedKey/both` and test key import on the exact target runtime. Private keys must always remain secret, and public keys must have their origin authenticated before trusting a signature.
