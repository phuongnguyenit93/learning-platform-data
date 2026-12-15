# Standard Algorithm Names for KeyPairGenerator, KeyFactory, and Signature: EdDSA in Java 15+

## 1. Objectives

**EdDSA (Edwards-Curve Digital Signature Algorithm)** is a family of **digital signature** algorithms specified in **RFC 8032**, of which the two widely used variants supported by Java are **Ed25519** and **Ed448**. Starting with **Java 15**, the JDK provides standard EdDSA implementations through the **Java Cryptography Architecture (JCA)**. These APIs and algorithm names **remain actively used in modern Java**, and are neither preview features nor legacy solutions.

In Java, the name passed to `getInstance(...)` is not a Java class name, not an ECDH curve name, and not an independent hash algorithm name. It is a **standard algorithm name** used to request an appropriate cryptographic service from registered **security providers**.

After this lesson, you will be able to:

1. Name the **three standard names `EdDSA`, `Ed25519`, and `Ed448`** across **all three** of `KeyPairGenerator`, `KeyFactory`, and `Signature`.
2. Intentionally choose between a **curve-specific name** and a **generic family name**.
3. Understand that the three services have distinct responsibilities and cannot replace one another.
4. Select a curve using `NamedParameterSpec.ED25519` or `NamedParameterSpec.ED448` when calling `KeyPairGenerator.getInstance("EdDSA")`.
5. Generate keys, encode/restore keys with X.509/PKCS#8 standards, and sign/verify text in an example **runnable at the Java 15 language level**.
6. Avoid confusing EdDSA with ECDSA or X25519/X448, mistaking standard names for guaranteed provider support, or exposing private keys.

## 2. The Most Important Standard Algorithm Names Table

Per the **Java Security Standard Algorithm Names** specification in Java SE 15 and modern Java releases, the **same three names** appear in each of these service groups:

| Standard name (`getInstance(...)`) | `KeyPairGenerator` | `KeyFactory` | `Signature` | Meaning |
| --- | --- | --- | --- | --- |
| `EdDSA` | Yes | Yes | Yes | Edwards-Curve signature **family** per RFC 8032; can use parameters/keys for Ed25519 or Ed448 depending on implementation |
| `Ed25519` | Yes | Yes | Yes | Selects **Ed25519**, its curve, and corresponding signature variant |
| `Ed448` | Yes | Yes | Yes | Selects **Ed448**, its curve, and corresponding signature variant |

The three names to remember precisely are:

```java
"EdDSA"
"Ed25519"
"Ed448"
```

These are **three illustrative string literals**, not three statements you can place directly inside a class body. The specification states JCA algorithm name lookups are **case-insensitive**, yet in source code and configuration you should **use the exact canonical casing** shown in the table for readability, documentation lookup, and debugging.

Statements requesting engines for all three services:

```java
KeyPairGenerator generator = KeyPairGenerator.getInstance("Ed25519");
KeyFactory factory = KeyFactory.getInstance("Ed25519");
Signature signature = Signature.getInstance("Ed25519");
```

This snippet illustrates the API only; place it inside a method with `import java.security.*;` and `GeneralSecurityException` handling. To use Ed448, replace all three names **together** with `"Ed448"`. If you want the generic family engine, choose `"EdDSA"` and ensure the actual keys and parameters belong to the intended curve.

**Implementation note:** a name appearing in **standard names** does not mean **every provider** implements it. `getInstance(...)` searches available providers and may throw `NoSuchAlgorithmException`. The reference JDK with **SunEC** generally implements EdDSA for both Ed25519 and Ed448, but in production you must verify the JDK, installed providers, configuration, and active security modes.

## 3. Three APIs with Three Distinct Responsibilities

### 3.1. `KeyPairGenerator` — Generating Key Pairs

`KeyPairGenerator` generates an asymmetric key pair consisting of:

- **`PrivateKey`**: used to **sign**; must be protected as a secret.
- **`PublicKey`**: used to **verify signatures**; can be distributed per protocol, though you still need to verify **whom the key belongs to**.

Example when choosing Ed25519 explicitly:

```java
KeyPairGenerator kpg = KeyPairGenerator.getInstance("Ed25519");
KeyPair pair = kpg.generateKeyPair();

PrivateKey privateKey = pair.getPrivate();
PublicKey publicKey = pair.getPublic();
```

Use `"Ed448"` if an Ed448 pair is required. Each generation call normally produces fresh random keys, so **never hardcode generated key pair bytes** or random signatures as expected test outputs.

### 3.2. `KeyFactory` — Converting Between Keys and Key Representations

`KeyFactory` is **not** a random key-pair generator. It converts keys to and from **`KeySpec`** representations, such as:

- `X509EncodedKeySpec`: parses X.509 **SubjectPublicKeyInfo**, commonly used for **public keys**.
- `PKCS8EncodedKeySpec`: parses **PKCS#8** encoding of **private keys**.
- EdEC-specific specifications such as `EdECPublicKeySpec` and `EdECPrivateKeySpec` when a protocol supplies structured curve parameters **distinct** from X.509/PKCS#8 DER.

Example:

```java
KeyFactory factory = KeyFactory.getInstance("Ed25519");

PublicKey restoredPublic = factory.generatePublic(
        new X509EncodedKeySpec(publicKey.getEncoded()));

PrivateKey restoredPrivate = factory.generatePrivate(
        new PKCS8EncodedKeySpec(privateKey.getEncoded()));
```

This is an **illustrative snippet**, assuming `publicKey` and `privateKey` already exist and support exportable encoding. Note that `getEncoded()` on a key backed by an HSM, hardware token, or specialized provider **may return `null`** or disallow export. Never assume every `Key` can export private bytes.

**Do not confuse encoding length with raw key size:** an Ed25519 public key has a 32-byte key component, yet `PublicKey.getEncoded()` in `X.509` format contains ASN.1 headers and metadata, so it is **not 32 bytes**. Likewise, a PKCS#8 private key is not a bare private seed. Never pass raw bytes directly into `X509EncodedKeySpec` or `PKCS8EncodedKeySpec` unless your protocol provides those actual DER formats.

### 3.3. `Signature` — Signing and Verifying Messages

`Signature` performs **digital signature** operations, not encryption:

```java
byte[] message = "Hello EdDSA"
        .getBytes(java.nio.charset.StandardCharsets.UTF_8);

Signature signer = Signature.getInstance("Ed25519");
signer.initSign(privateKey);
signer.update(message);
byte[] signatureBytes = signer.sign();

Signature verifier = Signature.getInstance("Ed25519");
verifier.initVerify(publicKey);
verifier.update(message);
boolean valid = verifier.verify(signatureBytes);
```

This is an **illustrative snippet** requiring matching `privateKey`/`publicKey` objects. `update(...)` feeds the **actual message bytes** into the engine, `sign()` returns the signature as `byte[]`, and `verify(...)` checks the signature against the chosen public key and corresponding message bytes.

**Do not call `MessageDigest.getInstance("SHA-512")` manually and sign the digest** when a protocol specifies **pure** Ed25519/Ed448 per RFC 8032. EdDSA handles hashing internally and defines separate prehash/context modes; manually hashing the input and signing the digest means **signing a different message**, which is not equivalent to Ed25519ph or Ed448ph.

## 4. Generic `EdDSA` vs. Specific `Ed25519`/`Ed448` Names

### When to Choose Specific Names

If the protocol contract specifies **Ed25519**, prefer:

```java
KeyPairGenerator.getInstance("Ed25519");
KeyFactory.getInstance("Ed25519");
Signature.getInstance("Ed25519");
```

If it specifies **Ed448**, prefer:

```java
KeyPairGenerator.getInstance("Ed448");
KeyFactory.getInstance("Ed448");
Signature.getInstance("Ed448");
```

These are **illustrative calls**; real code must store the return values, live inside a method, and handle exceptions. Choosing a specific name clarifies the required **curve and signature variant**. Key material, signatures, and protocol metadata must align with that choice.

### When to Choose the Generic `EdDSA` Name

The name `EdDSA` identifies the **algorithm family**. To generate a key pair on a specific curve, use `NamedParameterSpec`:

```java
KeyPairGenerator kpg = KeyPairGenerator.getInstance("EdDSA");
kpg.initialize(NamedParameterSpec.ED25519);
KeyPair pair = kpg.generateKeyPair();
```

Or:

```java
KeyPairGenerator kpg = KeyPairGenerator.getInstance("EdDSA");
kpg.initialize(NamedParameterSpec.ED448);
KeyPair pair = kpg.generateKeyPair();
```

`NamedParameterSpec.ED25519` and `NamedParameterSpec.ED448` are constants introduced in **Java 15**. Even though they represent curve parameters, the constant names use **all-uppercase `ED`**; meanwhile, the standard strings passed to `getInstance` remain `"Ed25519"` and `"Ed448"`.

If you call `KeyPairGenerator.getInstance("EdDSA").generateKeyPair()` **without** setting parameters, the default curve is **determined by the provider** (SunEC typically defaults to Ed25519). In protocol-interoperable code, **never rely implicitly on defaults**: specify `NamedParameterSpec` or use the specific algorithm name.

`Signature.getInstance("EdDSA")` can operate with either Ed25519 or Ed448 keys depending on provider support and actual key parameters. When using `"EdDSA"` with `KeyFactory`, `X.509`/`PKCS#8` encoded keys carry the algorithm/curve OIDs so the provider constructs the appropriate key type. **Never assume the name `"EdDSA"` means Ed25519 in every situation.**

### Practical Selection Guide

| Scenario | Recommended choice | Reason |
| --- | --- | --- |
| API mandates fixed Ed25519 signatures | Use `"Ed25519"` across all 3 services | Expresses the exact contract |
| API mandates Ed448 | Use `"Ed448"` across all 3 services | Prevents accidentally generating or accepting another curve |
| Framework supports multiple configured curves | `"EdDSA"` + `NamedParameterSpec` + key/protocol checks | Decouples algorithm family from curve selection |
| Importing Ed25519 DER and want curve-checked factory | `KeyFactory.getInstance("Ed25519")` | Makes mismatch errors easy to catch |
| Importing Ed25519 **or** Ed448 DER | Can use `KeyFactory.getInstance("EdDSA")` | Provider decodes based on embedded encoding/key attributes |
| Need to authenticate message and signature | `Signature` with public key and message bytes | No `Cipher` needed |
| Need to establish a shared secret | **Do not use EdDSA**; see XDH/X25519/X448 | That is **key agreement**, not digital signatures |

## 5. How Do Ed25519 and Ed448 Differ?

Both are RFC 8032 EdDSA variants, yet their **keys and signatures are not interchangeable**:

| Property | Ed25519 | Ed448 |
| --- | --- | --- |
| JCA standard name | `Ed25519` | `Ed448` |
| Parameter name in `NamedParameterSpec` | `ED25519` | `ED448` |
| Signature length in standard mode | **64 bytes** | **114 bytes** |
| RFC 8032 point-encoded public key size | **32 bytes** | **57 bytes** |
| RFC 8032 raw private seed size | **32 bytes** | **57 bytes** |
| Internal hash in base variant | SHA-512 | SHAKE256 |
| Can verify signatures from the other variant? | **No** | **No** |

The public point and private seed sizes listed here refer to **RFC 8032 algorithmic representations**, **not** the lengths of `PublicKey.getEncoded()` (X.509 DER) or `PrivateKey.getEncoded()` (PKCS#8 DER), which carry wrapper metadata.

`Ed25519` is commonly chosen when relatively short signatures and high practical throughput are preferred; `Ed448` offers a higher security margin with longer signatures. Algorithm selection should reflect **protocol requirements, interoperability, and security policy**, not a single isolated microbenchmark.

**EdDSA is not ECDSA:** `EC` and names like `SHA256withECDSA` belong to ECDSA; do not try to use an Ed25519 key as a standard `EC` key with `SHA256withECDSA`.

**EdDSA is not XDH:** `X25519` and `X448` name **Diffie–Hellman key agreement** algorithms (RFC 7748), using different operations from EdDSA signatures (RFC 8032). Never swap `"Ed25519"` for `"X25519"` simply because both contain 25519. Converting keys between the two systems is outside this basic signature API flow and should not be implemented manually.

## 6. Complete Example: Testing All Three Names Across All Three Services

This example exercises **both specific names** and the **generic name**. Keys are generated randomly on each run; the program **does not print raw keys or signatures**, printing only signature byte lengths and verification booleans, as those are the invariants to test.

Create the file **`EdDsaStandardNamesDemo.java`**:

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.KeyFactory;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.PrivateKey;
import java.security.PublicKey;
import java.security.Signature;
import java.security.spec.NamedParameterSpec;
import java.security.spec.PKCS8EncodedKeySpec;
import java.security.spec.X509EncodedKeySpec;

public class EdDsaStandardNamesDemo {

    private static void specific(String algorithm, byte[] message)
            throws GeneralSecurityException {

        // The same standard name is valid for all three JCA services.
        KeyPairGenerator generator = KeyPairGenerator.getInstance(algorithm);
        KeyPair generated = generator.generateKeyPair();

        KeyFactory factory = KeyFactory.getInstance(algorithm);
        PublicKey publicKey = factory.generatePublic(
                new X509EncodedKeySpec(generated.getPublic().getEncoded()));
        PrivateKey privateKey = factory.generatePrivate(
                new PKCS8EncodedKeySpec(generated.getPrivate().getEncoded()));

        Signature signer = Signature.getInstance(algorithm);
        signer.initSign(privateKey);
        signer.update(message);
        byte[] bytes = signer.sign();

        Signature verifier = Signature.getInstance(algorithm);
        verifier.initVerify(publicKey);
        verifier.update(message);
        boolean valid = verifier.verify(bytes);

        // Change the data while retaining the original signature.
        verifier.initVerify(publicKey);
        verifier.update("tampered".getBytes(StandardCharsets.UTF_8));
        boolean modified = verifier.verify(bytes);

        System.out.println(algorithm
                + ": sigBytes=" + bytes.length
                + ", valid=" + valid
                + ", modified=" + modified);
    }

    private static void generic(NamedParameterSpec curve, byte[] message)
            throws GeneralSecurityException {

        KeyPairGenerator generator = KeyPairGenerator.getInstance("EdDSA");
        generator.initialize(curve);
        KeyPair generated = generator.generateKeyPair();

        KeyFactory factory = KeyFactory.getInstance("EdDSA");
        PublicKey publicKey = factory.generatePublic(
                new X509EncodedKeySpec(generated.getPublic().getEncoded()));
        PrivateKey privateKey = factory.generatePrivate(
                new PKCS8EncodedKeySpec(generated.getPrivate().getEncoded()));

        Signature signer = Signature.getInstance("EdDSA");
        signer.initSign(privateKey);
        signer.update(message);
        byte[] bytes = signer.sign();

        Signature verifier = Signature.getInstance("EdDSA");
        verifier.initVerify(publicKey);
        verifier.update(message);
        boolean valid = verifier.verify(bytes);

        System.out.println("EdDSA(" + curve.getName()
                + "): sigBytes=" + bytes.length
                + ", valid=" + valid);
    }

    public static void main(String[] args) throws GeneralSecurityException {
        byte[] message = "Hello EdDSA".getBytes(StandardCharsets.UTF_8);

        specific("Ed25519", message);
        specific("Ed448", message);

        generic(NamedParameterSpec.ED25519, message);
        generic(NamedParameterSpec.ED448, message);
    }
}
```

### Compile and Run

From the directory containing the file, use a JDK with `javac` supporting `--release 15` (such as a modern supported JDK). You can compile Java 15-compatible bytecode and run it on a supporting JVM:

```bash
javac --release 15 -encoding UTF-8 EdDsaStandardNamesDemo.java
java EdDsaStandardNamesDemo
```

**Expected stdout on a JDK supplying EdDSA/Ed25519/Ed448 implementations such as SunEC:**

```text
Ed25519: sigBytes=64, valid=true, modified=false
Ed448: sigBytes=114, valid=true, modified=false
EdDSA(Ed25519): sigBytes=64, valid=true
EdDSA(Ed448): sigBytes=114, valid=true
```

Every `valid=true` demonstrates successful signing and verification with the **same key and same message bytes**. `modified=false` proves the original signature is invalid for `"tampered"` compared to `"Hello EdDSA"`. On a different provider or JVM, algorithm support or encoding availability may differ; if a name is absent from registered providers, the program throws `NoSuchAlgorithmException` instead of printing these lines.

### Explaining the Code Structure

1. `KeyPairGenerator` generates a key pair by **JCA name**. Using `Ed25519`/`Ed448` in `specific` locks down the curve.
2. `KeyFactory` **reconstructs keys** from encoded representations. `X509EncodedKeySpec` is for public keys; `PKCS8EncodedKeySpec` is for private keys. This roundtrip clarifies `KeyFactory`'s responsibility.
3. `Signature.initSign(privateKey)` prepares signing mode, while `Signature.initVerify(publicKey)` prepares verification mode. Never swap the two keys.
4. `update(message)` feeds the exact bytes protected by the signature; modifying even a single byte invalidates the old signature.
5. In `generic`, all **three** engines are requested via `"EdDSA"`. However, the generator is explicitly bound to a curve via `NamedParameterSpec`, avoiding reliance on provider defaults.
6. `curve.getName()` yields `"Ed25519"`/`"Ed448"`, whereas `NamedParameterSpec.ED25519`/`ED448` are the **Java constant names**.
7. `GeneralSecurityException` is a convenient checked superclass for demos; production applications should classify exceptions meaningfully and never swallow them.
8. Signature lengths are fixed by RFC 8032 standard Ed25519/Ed448 formats and are therefore **predictable**; specific random signature/key pair bytes are **not** hardcoded.

`Key.getAlgorithm()`, `Key.getFormat()`, and `Signature.getProvider()` are useful for debugging, yet **never rely solely on a provider name or an object's string representation to decide a protocol's algorithm**. Decisions must rest on protocol metadata, curve parameters, properly parsed keys, and API guarantees.

## 7. Configuring Algorithms by String Name: Key Principles

### 7.1. Standard Names Are Not Java Package/Class Names

`"Ed25519"` in `KeyPairGenerator.getInstance("Ed25519")` is a service **algorithm name**. It is **not**:

- A fully qualified provider implementation class name.
- A `KeySpec`.
- A key filename.
- A `Cipher` transformation string.
- Raw DER OID bytes.
- A digest name you can pass to `MessageDigest.getInstance("Ed25519")`.

JCA separates **service type + algorithm name + provider**. For example, `KeyFactory` and `Signature` both accept `"Ed448"`, yet they perform **two completely different roles**.

### 7.2. Standard Names Differ from Mandatory Support

The **standard names** specification defines consistent naming. It does **not** require every security provider to implement all services and names. A customized JDK/JRE, corporate policy, FIPS environment, or hardware provider can change which algorithms are available.

How to validate availability at application startup:

```java
import java.security.KeyPairGenerator;
import java.security.NoSuchAlgorithmException;
import java.security.Signature;

// Illustrative snippet inside a method:
try {
    KeyPairGenerator generator = KeyPairGenerator.getInstance("Ed25519");
    Signature signature = Signature.getInstance("Ed25519");
    System.out.println(generator.getProvider().getName());
    System.out.println(signature.getProvider().getName());
} catch (NoSuchAlgorithmException ex) {
    throw new IllegalStateException("Ed25519 is unavailable", ex);
}
```

This is **not** a standalone runnable class; `import` statements belong at the top of the file and `try` inside a method. Printed provider names can vary across environments; do not assert a hardcoded provider name in expected stdout. If an application requires a specific provider, verify support and run compatibility tests at deployment time.

### 7.3. Curve Selection Is Clearer Than Integer Key Size

Prefer `KeyPairGenerator.getInstance("Ed25519")` or `KeyPairGenerator.getInstance("EdDSA")` followed by `initialize(NamedParameterSpec.ED25519)`.

Do **not** assume you must call `initialize(256)` simply because Ed25519 uses a 32-byte private seed. Providers define their own rules for `initialize(int keysize)`; that is not an explicit curve-naming API. The same applies to Ed448. In protocol code, **`NamedParameterSpec`** is more readable and less ambiguous.

### 7.4. EdEC Types in Java

Java 15 introduced types representing Edwards-Curve keys:

- `java.security.interfaces.EdECPublicKey` and `EdECPrivateKey`.
- `java.security.spec.EdECPublicKeySpec` and `EdECPrivateKeySpec`.
- `java.security.spec.EdECPoint`.
- `java.security.spec.NamedParameterSpec.ED25519` and `NamedParameterSpec.ED448`.

These are suitable when working directly with EdEC parameter/point key representations **instead of only DER-encoded keys**. You must carefully maintain endianness, point encoding, seed semantics, protocol formatting, and provider rules; never guess byte offsets to convert raw bytes into these types manually.

For most applications exchanging public/private keys in standard ASN.1 DER formats, `X509EncodedKeySpec` and `PKCS8EncodedKeySpec` are simpler.

## 8. `Signature` with EdDSA: Parameters and Modes

### Standard Ed25519/Ed448

When a protocol specifies plain **Ed25519** or **Ed448**, use the matching RFC 8032 name and pass the **original message bytes** to `Signature.update`. The signature is computed internally by the engine without manually prehashing the message first.

### Context and Prehash Are Distinct Modes

Java 15 includes `java.security.spec.EdDSAParameterSpec` to configure certain RFC 8032 options, such as:

- `prehash = false`, no context: standard **Ed25519/Ed448**.
- `prehash = true`: **Ed25519ph/Ed448ph** mode respectively.
- When a context is provided, it has mode-specific meaning in RFC 8032; it is **not** optional metadata that verification can ignore.

Illustrative snippet creating a spec:

```java
import java.security.spec.EdDSAParameterSpec;

// Snippet inside a method:
EdDSAParameterSpec prehash = new EdDSAParameterSpec(true);
```

This is an **illustrative snippet**, not a complete signing program. If a system uses context or prehash mode, the **signer and verifier must agree on the exact same variant and parameters** per protocol. Never assume calling `Signature.getInstance("Ed25519")` with an external SHA-512 hash equals Ed25519ph.

Use these variants only when the protocol contract specifies them; the primary examples use **standard mode without context and without prehash**.

## 9. Errors When Using Wrong Names or Wrong Key Types

| Symptom | Possible cause | Fix |
| --- | --- | --- |
| `NoSuchAlgorithmException` at `getInstance` | Typo in name, no provider supports the name/service, or restricted security config | Verify `EdDSA`/`Ed25519`/`Ed448`; inspect providers and service lists |
| `InvalidAlgorithmParameterException` on `initialize(...)` | Curve/parameters unsuitable for generator or provider | Use `NamedParameterSpec.ED25519`/`ED448` for generic engines; pick the right name |
| `InvalidKeySpecException` from `KeyFactory` | Invalid encoding, not `X.509`/`PKCS#8`, or unsupported curve/key spec | Check DER, OIDs, key type, key format, and provider |
| `InvalidKeyException` on `Signature.initSign/initVerify` | Key belongs to wrong family/curve, or incompatible with engine/provider | Use matching Ed25519/Ed448 keys; never mix EdDSA with EC/XDH |
| `SignatureException` during update/sign/verify | Invalid state, malformed signature structure, or engine failure | Check `init*` → `update` → `sign/verify` order, signature length, and format |
| `verify(...) == false` | Signature does not match supplied message, public key, or parameters | Check exact message bytes, key, algorithm, context/prehash, and canonicalization |
| `NullPointerException` or `InvalidKeySpecException` on import | `getEncoded()` returned null, key is non-exportable, or wrong encoding | Inspect `getFormat()`/`getEncoded()`; use HSM/provider APIs if non-exportable |
| `NoSuchAlgorithmException` for `"SHA256withEdDSA"` | Not a **standard name** for EdDSA in JCA | Use standard `"EdDSA"`/`"Ed25519"`/`"Ed448"` and proper RFC modes |
| Ed25519 signature fails verification with Ed448 | Different algorithms and key/signature sizes | Do not mix key/curve names; specify algorithms explicitly in protocols |
| Signature verifies yet signer identity is unknown | Public key has no trusted binding to an identity | Verify provenance, certificates, pinning, or metadata per threat model |
| Signature differs from expected hex across runs | A fresh random key pair is generated on every run | Assert `verify(...)` and length/format; do not hardcode raw signatures from random keys |

**Never catch `GeneralSecurityException` and return `true` by default.** Configuration errors or signing/verification failures must follow the application's security failure policy. For network inputs, never let an attacker pick arbitrary algorithm names without a protocol allowlist.

## 10. Security Rules When Using EdDSA

1. **Private keys are secrets.** Never write `getEncoded()` private key bytes to logs, HTTP errors, screenshots, or source code. For persistent storage, use proper key management such as KeyStore, KMS/HSM, or a secret store with explicit access controls.
2. **Public keys require a trusted source.** `verify() == true` only proves the signature matches the **supplied public key**; it does not prove that key belongs to the expected person or system.
3. **Sign the exact protocol bytes.** Unicode normalization, UTF-8 encoding, JSON serialization, line endings, whitespace, and metadata fields must be identical between signer and verifier. Two visually identical strings may not share identical bytes.
4. **Fix algorithms per protocol.** Never let untrusted payloads replace `Ed25519` with another algorithm to "downgrade security." Parties must explicitly fix the curve, mode, context, and key/signature representation.
5. **Do not turn EdDSA into encryption.** Signatures provide authenticity and integrity when keys are trusted, not content secrecy. Use separate solutions for confidentiality or key agreement.
6. **Do not casually reuse keys between EdDSA and XDH.** X25519/X448 are for key exchange, not aliases of Ed25519/Ed448.
7. **Do not write your own curve implementation.** Rely on maintained, audited JCA providers; cryptographic algorithms involve delicate validation, scalar, point, side-channel, and encoding details.
8. **EdDSA is not a post-quantum signature.** Systems needing long-term resistance to quantum computers must evaluate current post-quantum algorithms and standards rather than assuming modern EdDSA provides that guarantee.

## 11. Checklist for Choosing the Right Names in Code

- [ ] Confirmed the requirement is **digital signatures** (EdDSA), not **key agreement** (X25519/X448)?
- [ ] Selected the right name: `Ed25519`, `Ed448`, or family name `EdDSA`?
- [ ] Using `KeyPairGenerator` to **generate key pairs**, `KeyFactory` to **restore/convert key specs**, and `Signature` to **sign/verify**?
- [ ] If using `EdDSA` for key generation, explicitly specified `NamedParameterSpec.ED25519` or `ED448` instead of relying on defaults?
- [ ] Passing public keys via `X509EncodedKeySpec` and private keys via `PKCS8EncodedKeySpec` when data actually uses those formats?
- [ ] Checked for `getEncoded()` possibly returning `null` on providers with non-exportable keys?
- [ ] Using **UTF-8 or a protocol-specified byte representation** consistently for signing and verification?
- [ ] Passing message bytes directly for standard Ed25519/Ed448 mode rather than hashing manually and confusing it with prehash mode?
- [ ] Aligned curve, context/prehash, protocol, and signature encoding across all parties?
- [ ] Verified the actual provider supports both **service + algorithm name** rather than relying solely on the standard names list?
- [ ] Protected private keys, authenticated public key sources, and handled verification errors properly?
- [ ] Tested tampering so `verify(...)` returns `false`, and checked real error handling?

## 12. Official Documentation

- **Java SE 15 — Java Security Standard Algorithm Names**, `KeyPairGenerator`, `KeyFactory`, and `Signature` sections: https://docs.oracle.com/en/java/javase/15/docs/specs/security/standard-names.html
- **Java SE 25 — Java Security Standard Algorithm Names**, cross-reference of names still standardized in modern Java: https://docs.oracle.com/en/java/javase/25/docs/specs/security/standard-names.html
- **Java SE 15 — Oracle JDK Providers / SunEC**, list of EdDSA algorithms and curve sizes: https://docs.oracle.com/en/java/javase/15/security/oracle-providers.html
- **OpenJDK JEP 339 — Edwards-Curve Digital Signature Algorithm**, official Java 15 feature: https://openjdk.org/jeps/339
- **RFC 8032 — Edwards-Curve Digital Signature Algorithm (EdDSA)**, Ed25519/Ed448 variants and signature lengths: https://www.rfc-editor.org/rfc/rfc8032
- **Java SE 15 — `NamedParameterSpec`**, `ED25519`/`ED448`: https://docs.oracle.com/en/java/javase/15/docs/api/java.base/java/security/spec/NamedParameterSpec.html
- **Java SE 15 — `EdDSAParameterSpec`**, context and prehash: https://docs.oracle.com/en/java/javase/15/docs/api/java.base/java/security/spec/EdDSAParameterSpec.html
- **Java SE 15 — `KeyPairGenerator`, `KeyFactory`, `Signature`**, Java API: https://docs.oracle.com/en/java/javase/15/docs/api/java.base/java/security/KeyPairGenerator.html ; https://docs.oracle.com/en/java/javase/15/docs/api/java.base/java/security/KeyFactory.html ; https://docs.oracle.com/en/java/javase/15/docs/api/java.base/java/security/Signature.html

**Conclusion:** For Java 15+, the three standard EdDSA algorithm names usable across **`KeyPairGenerator`, `KeyFactory`, and `Signature`** are **`EdDSA`, `Ed25519`, and `Ed448`**. Choose a specific name when the protocol fixes the curve; choose the `EdDSA` family when multiple curves genuinely must be supported and **specify parameters and validate keys explicitly**. All examples and APIs here belong to official Java SE, remain suitable for modern JDKs, and do not rely on legacy techniques.
