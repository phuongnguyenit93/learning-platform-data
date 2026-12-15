# KeyPairGenerator and Generating EdEC Key Pairs in Java 15+

## 1. Lesson Objectives

Since Java 15, Java supports **EdDSA (Edwards-Curve Digital Signature Algorithm)** per RFC 8032, including two popular variants: **Ed25519** and **Ed448**. Within the Java Cryptography Architecture (JCA), the `java.security.KeyPairGenerator` class can generate **EdEC asymmetric key pairs** consisting of:

- **Private key:** held only by the owner, used to generate EdDSA digital signatures.
- **Public key:** can be distributed to verifying parties, used to verify signatures.

`KeyPairGenerator` is a shared *engine class* for multiple algorithms, not a class dedicated solely to EdEC. For EdEC, you request the appropriate implementation via the algorithm name `"Ed25519"`, `"Ed448"`, or `"EdDSA"`, then call `generateKeyPair()`.

**Hands-on objective:** generate both Ed25519/Ed448 key pairs, retrieve the public/private keys, verify the curve parameters, sign a test message with the private key, and verify the signature with the public key. Everything is performed using official APIs still supported in Java 17+ and modern JDKs.

## 2. Distinguishing EdEC, EdDSA, Ed25519, Ed448, and XDH

| Term | Meaning | Usage with JCA |
| --- | --- | --- |
| **EdEC** | Family of key interfaces over Edwards curves per RFC 8032 | `EdECPublicKey`, `EdECPrivateKey` |
| **EdDSA** | Digital signature algorithm family using Edwards curves | `KeyPairGenerator.getInstance("EdDSA")`, `Signature.getInstance("EdDSA")` |
| **Ed25519** | EdDSA variant with the edwards25519 curve | `KeyPairGenerator.getInstance("Ed25519")` |
| **Ed448** | EdDSA variant with the edwards448 curve | `KeyPairGenerator.getInstance("Ed448")` |
| **X25519/X448** | Key agreement algorithm per RFC 7748, not an EdDSA signature algorithm | `KeyAgreement` / `KeyPairGenerator` for `"X25519"`, `"X448"`, or `"XDH"` |
| **ECDSA/EC** | Elliptic curve signature/key family distinct from EdEC interfaces | `ECPrivateKey`, `ECPublicKey`, ECDSA `Signature` |

**Do not confuse their purposes:** Ed25519 and Ed448 are used for **signing/verifying**. If the problem is for two parties to establish a shared secret, you must use an appropriate key agreement protocol and algorithm, such as **X25519**, rather than passing an Ed25519 private key into `KeyAgreement.getInstance("X25519")`. The two key families and parameter formats cannot be arbitrarily substituted for each other.

Ed25519 produces signatures of length **64 bytes**; Ed448 produces signatures of **114 bytes** in the RFC 8032 representation. This does **not** mean the private key contains exactly 64 or 114 bytes; distinguish signature size from the key and key encoding formats.

## 3. Java Classes You Need to Know

| API | Role |
| --- | --- |
| `java.security.KeyPairGenerator` | Selects the algorithm/provider and generates key pairs |
| `java.security.KeyPair` | Container holding the corresponding `PublicKey` and `PrivateKey` |
| `java.security.interfaces.EdECPublicKey` | EdEC public key interface; provides `getParams()`, `getPoint()` |
| `java.security.interfaces.EdECPrivateKey` | EdEC private key interface; provides `getParams()`, `getBytes()` |
| `java.security.spec.NamedParameterSpec` | Represents a parameter set by name, including `ED25519`, `ED448` |
| `java.security.Signature` | Signs and verifies signatures using the appropriate EdDSA algorithm |
| `java.security.KeyFactory` | Reconstructs keys from key specifications or converts between appropriate representations |
| `java.security.SecureRandom` | Cryptographic randomness source used during key generation |

The EdEC interfaces and `NamedParameterSpec.ED25519`/`ED448` were introduced alongside EdDSA support in Java 15. They differ from `java.security.interfaces.ECPublicKey`/`ECPrivateKey`, which are used for other EC algorithms; **do not cast an EdEC key to an EC key**.

Two common calls:

```java
KeyPairGenerator ed25519 = KeyPairGenerator.getInstance("Ed25519");
KeyPair keyPair = ed25519.generateKeyPair();
```

Afterwards, `keyPair.getPublic()` returns the `PublicKey`; `keyPair.getPrivate()` returns the `PrivateKey`. These are **two components of the same key pair** and must be kept together when signing and verifying are needed.

## 4. Approach 1: Choosing a Specific Algorithm Upfront

When you already know you need Ed25519, the clearest approach is:

```java
import java.security.KeyPair;
import java.security.KeyPairGenerator;

KeyPairGenerator generator = KeyPairGenerator.getInstance("Ed25519");
KeyPair pair = generator.generateKeyPair();
```

This is an **illustrative snippet placed inside a method or test**, not a standalone Java file. It performs:

1. `getInstance("Ed25519")`: asks JCA to find a provider capable of generating Ed25519 keys.
2. `generateKeyPair()`: creates a new public/private key pair based on the algorithm parameters and an appropriate randomness source.
3. `pair.getPublic()`: accesses the public key.
4. `pair.getPrivate()`: accesses the private key.

If you need Ed448, change the algorithm to `"Ed448"`. In modern OpenJDK/Oracle JDK, the **SunEC** provider supports `Ed25519`, `Ed448`, and `EdDSA` for both `KeyPairGenerator` and `Signature`. However, in a runtime with a modified security providers list or security mode, the algorithm may not be available: `getInstance(...)` then throws `NoSuchAlgorithmException`.

**You do not need to call `initialize(...)` yourself** when you have already requested the exact algorithm `Ed25519` or `Ed448` and are using the appropriate provider default.

## 5. Approach 2: Choosing Generic EdDSA, Specifying the Curve with NamedParameterSpec

If your source code wants to work with the algorithm name **`EdDSA`** and then select a curve via a parameter:

```java
import java.security.KeyPairGenerator;
import java.security.KeyPair;
import java.security.spec.NamedParameterSpec;

KeyPairGenerator generator = KeyPairGenerator.getInstance("EdDSA");
generator.initialize(NamedParameterSpec.ED25519);
KeyPair pair = generator.generateKeyPair();
```

To generate an Ed448 key the same way:

```java
KeyPairGenerator generator = KeyPairGenerator.getInstance("EdDSA");
generator.initialize(NamedParameterSpec.ED448);
KeyPair pair = generator.generateKeyPair();
```

`NamedParameterSpec.ED25519` and `NamedParameterSpec.ED448` are standard parameters introduced in Java 15. This approach **explicitly selects the curve** instead of relying on the provider's default.

With the SunEC provider, if `KeyPairGenerator.getInstance("EdDSA")` is not initialized with any parameter, the current default is Ed25519. **Do not rely on that default in code that needs multi-provider compatibility:** request the specific algorithm name or call `initialize(NamedParameterSpec.ED25519)` / `initialize(NamedParameterSpec.ED448)`.

`initialize(int keysize)` is a generic API, but **not the way you should express Ed25519/Ed448 requirements**. Avoid guessing numbers like 255/256/448 by intuition; `NamedParameterSpec` states the intent clearly and avoids mixing up curve size, security level, and signature byte count.

## 6. Complete Example: Generating Key Pairs, Signing, and Verifying

Create the file **`EdECKeyPairDemo.java`** with the following content. The program generates new keys on each run, so it does not print raw keys or Base64-encoded signatures (the bytes can vary). Instead, stdout includes only the parameter name, signature length, and predictable verification results.

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.Signature;
import java.security.interfaces.EdECPrivateKey;
import java.security.interfaces.EdECPublicKey;
import java.security.spec.NamedParameterSpec;

public class EdECKeyPairDemo {
    public static void main(String[] args) throws GeneralSecurityException {
        demonstrate("Ed25519");
        demonstrate("Ed448");

        KeyPairGenerator generic = KeyPairGenerator.getInstance("EdDSA");
        generic.initialize(NamedParameterSpec.ED25519);
        KeyPair genericPair = generic.generateKeyPair();
        EdECPublicKey genericPublic = (EdECPublicKey) genericPair.getPublic();
        System.out.println("EdDSA explicit curve=" +
                genericPublic.getParams().getName());
    }

    static void demonstrate(String algorithm) throws GeneralSecurityException {
        KeyPairGenerator generator = KeyPairGenerator.getInstance(algorithm);
        KeyPair pair = generator.generateKeyPair();

        EdECPublicKey publicKey = (EdECPublicKey) pair.getPublic();
        EdECPrivateKey privateKey = (EdECPrivateKey) pair.getPrivate();
        byte[] message = "hello, EdDSA".getBytes(StandardCharsets.UTF_8);

        Signature signer = Signature.getInstance(algorithm);
        signer.initSign(privateKey);
        signer.update(message);
        byte[] signature = signer.sign();

        Signature verifier = Signature.getInstance(algorithm);
        verifier.initVerify(publicKey);
        verifier.update(message);
        boolean valid = verifier.verify(signature);

        verifier.initVerify(publicKey);
        verifier.update("modified".getBytes(StandardCharsets.UTF_8));
        boolean modifiedValid = verifier.verify(signature);

        System.out.println(algorithm + " publicCurve=" +
                publicKey.getParams().getName()
                + " privateCurve=" + privateKey.getParams().getName()
                + " signatureBytes=" + signature.length
                + " valid=" + valid
                + " modifiedValid=" + modifiedValid);
    }
}
```

Compile and run on JDK 17 or newer:

```bash
javac --release 17 EdECKeyPairDemo.java
java EdECKeyPairDemo
```

**Exact stdout** (verified using JDK 24 when compiling at Java 17 target level):

```text
Ed25519 publicCurve=Ed25519 privateCurve=Ed25519 signatureBytes=64 valid=true modifiedValid=false
Ed448 publicCurve=Ed448 privateCurve=Ed448 signatureBytes=114 valid=true modifiedValid=false
EdDSA explicit curve=Ed25519
```

Explanation:

1. `demonstrate("Ed25519")` generates an Ed25519 key pair and uses `Signature.getInstance("Ed25519")`; the signature is 64 bytes long.
2. `demonstrate("Ed448")` does the same for Ed448; the signature is 114 bytes long.
3. `getParams().getName()` from both key interfaces shows that **the same curve** is used for the public/private key.
4. `signer.initSign(privateKey)` selects the private key for signing; `signer.update(message)` feeds data into the signer; `signer.sign()` outputs the signature.
5. `verifier.initVerify(publicKey)` selects the public key; when verifying the same `message`, `verify(signature)` is `true`.
6. Attempting to verify the previous signature against `"modified"` yields `false`, demonstrating that the signature is bound to the **message**, not just the key.
7. The final section creates a `KeyPairGenerator` named `EdDSA` and explicitly selects `NamedParameterSpec.ED25519`, so the output curve is `Ed25519`.

This example is verified with the built-in EdDSA provider in modern JDKs. When using a runtime with only a custom provider, verify that the provider supports both Ed25519 and Ed448 before running the entire program.

## 7. Properly Understanding Key Pairs and Asymmetry

`KeyPair` holds two distinct objects:

```java
PublicKey publicKey = pair.getPublic();
PrivateKey privateKey = pair.getPrivate();
```

This is an **illustrative snippet** used inside a method, with `pair` already created beforehand. The usage rules are:

- **Private key:** used with `Signature.initSign(privateKey)` to create signatures; keep it secret and control access permissions.
- **Public key:** used with `Signature.initVerify(publicKey)` to verify signatures; can be distributed to parties that need to verify.
- **You cannot treat the public key as a copy of the private key.** The two parts are mathematically related, but their roles are different.
- **You cannot use the private key to "decrypt" a signature or use the public key to "encrypt" a message** as many old RSA examples describe. EdDSA is a **digital signature** system, not a data encryption mechanism.
- **Successful verification does not by itself prove the signer's identity:** the verifying party must also trust that the public key being used actually belongs to the expected person/entity, via certificates, a registry, a verified fingerprint, or a trusted key distribution mechanism.

When you need to generate multiple key pairs, call `generateKeyPair()` for each new pair. Do not reuse the same private key across multiple identities just because it is technically possible; key lifecycle, distribution, and revocation policies must fit the system.

## 8. Inspecting Parameters and EdEC Key Types

`KeyPair.getPublic()` has declared type `PublicKey`, and `getPrivate()` has type `PrivateKey`. With a provider supporting EdEC via the standard API, you can use the specialized interfaces:

```java
EdECPublicKey pub = (EdECPublicKey) pair.getPublic();
EdECPrivateKey priv = (EdECPrivateKey) pair.getPrivate();

String publicCurve = pub.getParams().getName();
String privateCurve = priv.getParams().getName();
```

`getParams()` is the common API on `EdECKey`, returning `NamedParameterSpec`; `getName()` gives the parameter name such as `Ed25519` or `Ed448`. This is the proper way to inspect the curve of an EdEC key.

In addition:

- `EdECPublicKey.getPoint()` returns an `EdECPoint` representing the public point on the curve, unlike the point representation from `ECPublicKey` in ECDSA.
- `EdECPrivateKey.getBytes()` returns `Optional<byte[]>` for the sensitive private key material if the key can be exported in this form. **Do not print this data to logs** and do not save it in test reports; for some providers or hardware security devices, private key material may not be exportable.
- `Key.getAlgorithm()` only indicates the algorithm name according to the provider/standard; when you need to confirm the exact curve of an EdEC key, use `getParams().getName()`, rather than inferring it from byte count or a specific implementation class.

Do not cast `EdECPublicKey` to `ECPublicKey`; they are two separate interface families.

## 9. Randomness Source When Generating Key Pairs

Creating EdEC keys requires a suitable cryptographic randomness source. When calling `KeyPairGenerator.getInstance("Ed25519")` and then `generateKeyPair()` as in the main example, the provider selects an appropriate `SecureRandom` source according to JCA mechanisms.

If the environment requires passing a randomness source that satisfies deployment policy, the API supports the overload:

```java
KeyPairGenerator generator = KeyPairGenerator.getInstance("EdDSA");
generator.initialize(NamedParameterSpec.ED25519, new java.security.SecureRandom());
KeyPair pair = generator.generateKeyPair();
```

**The snippet above illustrates configuration inside a method** and requires handling `GeneralSecurityException` appropriately. Providing `SecureRandom` properly differs from using `java.util.Random`: `Random` is not a cryptographic randomness source for generating private keys.

In real-world applications:

- Do not use a fixed seed, predictable seed, or regular `Random` expecting a secure key pair.
- Do not print seeds/private keys to the console, logs, telemetry, or exception messages.
- Do not assume "same seed yields same key" across all providers/JDKs: how keys are generated is a provider detail and not a standard format for storing a key.
- If the system requires an HSM/KMS, use a provider and key policy that keeps private keys non-exportable; the Java `KeyPairGenerator` API is a common surface and does not guarantee that every key's bytes can be extracted.

## 10. Storing, Loading, and Distributing Keys: Choosing the Right Format

In real systems, generating a new key pair is only the first step. The **public key** can generally be transmitted safely; the **private key** must be kept secret, access-controlled, and stored according to the threat model.

In JCA, common representations are:

| Object | Common `getFormat()` / `getEncoded()` | Purpose |
| --- | --- | --- |
| Public key | `"X.509"` / `SubjectPublicKeyInfo` encoding | Exchanging public keys |
| Private key | `"PKCS#8"` / private-key encoding | Transferring/storing private keys **when policy allows key export** |

**These are encoding formats, not curves.** Ed25519/Ed448 are algorithms; X.509 and PKCS#8 describe how key structures are encoded for storage or exchange.

If a key allows exporting encoded bytes, it can be reconstructed via `KeyFactory`:

```java
import java.security.KeyFactory;
import java.security.PublicKey;
import java.security.PrivateKey;
import java.security.spec.X509EncodedKeySpec;
import java.security.spec.PKCS8EncodedKeySpec;

// Illustrative snippet inside a method, when pair has already been generated and is exportable.
KeyFactory factory = KeyFactory.getInstance("Ed25519");
PublicKey restoredPublic = factory.generatePublic(
        new X509EncodedKeySpec(pair.getPublic().getEncoded()));
PrivateKey restoredPrivate = factory.generatePrivate(
        new PKCS8EncodedKeySpec(pair.getPrivate().getEncoded()));
```

The example above demonstrates API usage and does **not** advocate writing private-key bytes to text files or logs. `getEncoded()` can return `null` for keys managed by an HSM/non-exportable provider, and must be checked before use. Storing private keys should use a `KeyStore`, KMS, or appropriate HSM, with access controls, backup policies, and key rotation. If a private key is exportable, protecting the exported bytes is just as important as protecting the original key object.

If you only need to send the public key to another system, you can distribute the X.509 SubjectPublicKeyInfo encoding according to your system protocol, accompanied by algorithm information or a key identifier so the recipient selects the right verification method.

## 11. Practical Errors and How to Diagnose Them

| Error/Situation | Common Cause | Resolution |
| --- | --- | --- |
| `NoSuchAlgorithmException` on `getInstance("Ed448")` | No Ed448 provider in the runtime | Check provider/JDK; use a supporting provider, do not rename arbitrarily |
| `InvalidAlgorithmParameterException` on `initialize` | Parameter not accepted by the implementation | Use the appropriate `NamedParameterSpec.ED25519` or `ED448` |
| `InvalidKeyException` on `initSign`/`initVerify` | Key has wrong algorithm/curve or is unsuitable | Check key type and `getParams().getName()` |
| `SignatureException` in `update`/`sign`/`verify` | Signature processing error or invalid crypto state | Check the `initSign`/update/sign sequence, provider, and data |
| `verify(signature)` returns `false` | Content, signature, or public key mismatch | Compare exact bytes, confirm public key belongs to the right pair |
| `ClassCastException` to `ECPublicKey` | Using EC interfaces not meant for EdEC | Use `EdECPublicKey`/`EdECPrivateKey` |
| `NullPointerException` when using `getEncoded()` | Provider does not allow private key export | Check exportability and use non-exportable key APIs |

When debugging signatures, the first thing to do is **compare exact message bytes**: `"abc"` and `"abc\n"` are two different messages. Getting `verify=false` does not mean the provider is broken. You must use the same curve, the corresponding public key, the same EdDSA mode, and the exact signed bytes.

Do not "fix" an error by changing `Ed25519` to `X25519`. The two algorithms have different purposes and key interfaces; secure applications must choose the right cryptographic primitive.

## 12. Common Mistakes to Avoid

1. **"Ed25519 and X25519 are just two similar names."** False: Ed25519 is for digital signatures, X25519 is for key agreement.
2. **"Having `KeyPairGenerator` is enough to encrypt messages."** False: EdDSA creates signatures; encryption requires a separate protocol and encryption algorithm.
3. **"Every `EdECPrivateKey` lets you read the private bytes."** False: exportability depends on the API/provider and key policy, which is why `getBytes()` returns `Optional`.
4. **"`KeyPairGenerator.getInstance("EdDSA")` always picks the same curve on every provider."** Do not assume this; specify `NamedParameterSpec` or a concrete curve name.
5. **"Seeing the name `Ed25519` means I can use `ECPublicKey`."** False: use `EdECPublicKey`, which differs from traditional EC.
6. **"A public key can be trusted just because it was sent over the network."** False: you need a mechanism to authenticate the public key's origin.
7. **"A 64-byte signature means the private key has a 64-byte format."** False: the signature, seed/private-key material, and PKCS#8 encoding are different concepts.
8. **"Generating key pairs with a fixed seed is safe because tests are repeatable."** Wrong in production systems; private keys require unpredictable cryptographic randomness.
9. **"Storing a Base64 private key in source code is fine."** False: Base64 encoding is not security encryption; private keys must be protected.
10. **"`Signature.verify` succeeding means the counterparty's identity is authenticated."** Only true when the public key is already trusted and bound to the right identity through a trusted distribution process.

## 13. Checklist When Deploying EdEC Key Pairs

Before putting the feature into an application, check:

- Does the problem require **EdDSA signatures** or **XDH key agreement**? Do not mix Ed25519 with X25519.
- Do both the signing and verifying sides support the same Ed25519/Ed448 curve?
- Are you using `KeyPairGenerator.getInstance("Ed25519")`/`"Ed448"`, or `"EdDSA"` with an explicit `NamedParameterSpec`?
- Is the private key generated from an appropriate `SecureRandom` source and never leaked in logs?
- Is the key pair stored in a keystore/KMS/HSM per security policy, rather than hardcoded strings?
- Does the verifying side authenticate the public key's origin before trusting signatures?
- Do the signed and verified messages use the exact same **byte encoding**, such as UTF-8, and the exact intact data?
- Are cases handled where the runtime/provider does not support Ed448 or does not allow private key export?
- Do unit tests check valid signatures and that verification fails when the message is altered?

**Remember:** `KeyPairGenerator` generates EdEC keys; `KeyPair` holds the public/private key; `NamedParameterSpec` specifies the curve; `Signature` uses the private key to sign and the public key to verify. These are official Java 15+ APIs that still apply in modern Java.

## Valid Official Documentation

- [OpenJDK JEP 339 — Edwards-Curve Digital Signature Algorithm (EdDSA)](https://openjdk.org/jeps/339): EdDSA feature introduced in Java 15.
- [Oracle Java SE 27 — JDK Security Providers, SunEC](https://docs.oracle.com/en/java/javase/27/security/oracle-providers.html): table of `KeyPairGenerator`, `Signature` algorithm names, and SunEC EdDSA defaults.
- [Oracle Java SE 27 — KeyPairGenerator](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/security/KeyPairGenerator.html): creating key pair generators, parameter initialization, and `generateKeyPair()`.
- [Oracle Java SE 27 — EdECPublicKey](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/security/interfaces/EdECPublicKey.html): public key interface and EdEC curve.
- [Oracle Java SE 27 — EdECPrivateKey](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/security/interfaces/EdECPrivateKey.html): private key interface and sensitive material.
- [Oracle Java SE 26 — NamedParameterSpec](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/security/spec/NamedParameterSpec.html): `ED25519`, `ED448`, and `getName()`.
- [Java Security Standard Algorithm Names](https://docs.oracle.com/en/java/javase/21/docs/specs/security/standard-names.html): standard names for JCA engines, Ed25519, Ed448, EdDSA, and XDH.
- [RFC 8032 — Edwards-Curve Digital Signature Algorithm](https://www.rfc-editor.org/rfc/rfc8032): algorithm definition and signature representation.

This article only covers APIs and practices applicable today, avoiding deprecated methods and never using preview or legacy code.