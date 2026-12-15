# NamedParameterSpec.ED25519 and ED448 — EdEC Key Parameters in Java 15

> **Objective:** Distinguish the two standard parameter sets **`NamedParameterSpec.ED25519`** and **`NamedParameterSpec.ED448`**, generate EdEC key pairs with the Java Cryptography Architecture (JCA), sign/verify with EdDSA, inspect key parameters, store/load keys in the proper formats, and understand the boundaries when handling real-world data. This article uses only **official Java 15 APIs still supported in modern Java**, with examples running on **Java 17+**, without preview APIs or legacy algorithms.

## 1. Why Do Ed25519, Ed448, and NamedParameterSpec Exist?

**EdDSA** (*Edwards-curve Digital Signature Algorithm*) is a family of **digital signature** algorithms based on Edwards curves, standardized by **RFC 8032**. Java 15 added standard EdDSA support via **JEP 339**, including two widely used parameter sets:

- **Ed25519:** uses the edwards25519 curve; standard Ed25519 signatures are **64 bytes** long.
- **Ed448:** uses the edwards448 curve; standard Ed448 signatures are **114 bytes** long.

The Java values:

~~~java
import java.security.spec.NamedParameterSpec;

NamedParameterSpec a = NamedParameterSpec.ED25519;
NamedParameterSpec b = NamedParameterSpec.ED448;

System.out.println(a.getName()); // Ed25519
System.out.println(b.getName()); // Ed448
~~~

are **objects describing parameter set names**, not private keys, public keys, or signing objects. These two constants have existed since **Java 15**; the `NamedParameterSpec` class itself dates back to Java 11 and also serves several other named parameter sets.

**Terminology breakdown:**

- **EdEC**: Edwards-curve key types (*Edwards-Curve cryptography*) and related APIs such as `EdECKey`, `EdECPublicKey`, `EdECPrivateKey`.
- **EdDSA**: the algorithm that uses those keys to **sign and verify digital signatures**.
- **`NamedParameterSpec`**: specifies **which parameter set** (here Ed25519 or Ed448), for example when initializing a key generator.
- **`KeyPairGenerator` / `Signature` / `KeyFactory`**: JCA services that perform **key generation**, **signing/verifying**, and **converting keys between encoded representations and objects**.

Do not write code assuming that having a `NamedParameterSpec` constant means you already have a key pair. To sign, you must generate a **`KeyPair`** and use **`Signature`** with the private key; to verify, you must use the corresponding public key.

## 2. Comparing Ed25519 and Ed448 for Algorithm Selection

| Property | Ed25519 | Ed448 |
| --- | --- | --- |
| Constant name in Java | `NamedParameterSpec.ED25519` | `NamedParameterSpec.ED448` |
| `getName()` | `"Ed25519"` | `"Ed448"` |
| Algorithm family | EdDSA over Edwards curve | EdDSA over Edwards curve |
| Raw public key per RFC 8032 | 32 bytes | 57 bytes |
| Raw private key seed per RFC 8032 | 32 bytes | 57 bytes |
| Standard signature | **64 bytes** | **114 bytes** |
| Estimated security level of parameter set | About 128 bits | About 224 bits |
| Internal hash function in RFC design | SHA-512 | SHAKE256 |
| Commonly used JCA service name | `"Ed25519"` or generic `"EdDSA"` | `"Ed448"` or generic `"EdDSA"` |
| Practical considerations | Widely adopted and typically has broad interoperability | Larger sizes; explicitly verify ecosystem, protocol, and provider support |

**Do not assume Ed448 is automatically better for every application.** You must consider security requirements, third-party compatibility, existing libraries/protocols, key formats, performance, and key management capabilities. For many typical digital signature applications, Ed25519 is a pragmatic choice; Ed448 is appropriate when specific requirements call for that parameter set and all components support it.

The **raw public key** and **seed** sizes in the table are RFC parameter sizes, **not** the lengths returned by `PublicKey.getEncoded()` or `PrivateKey.getEncoded()`. Those two Java methods typically use **X.509 SubjectPublicKeyInfo** and **PKCS#8**, which are encoded structures containing metadata and are therefore longer than raw key material.

## 3. Constants Specify Parameters, They Do Not Generate Keys

An explicit approach is to initialize the generic `EdDSA` service with a parameter set:

~~~java
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.spec.NamedParameterSpec;

KeyPairGenerator generator = KeyPairGenerator.getInstance("EdDSA");
generator.initialize(NamedParameterSpec.ED25519);
KeyPair pair = generator.generateKeyPair();
~~~

This is a **code snippet inside a method** handling `GeneralSecurityException`; the full program is in Section 6.

If you want Ed448, change it to:

~~~java
generator.initialize(NamedParameterSpec.ED448);
KeyPair ed448Pair = generator.generateKeyPair();
~~~

**You should specify parameters explicitly.** When calling `KeyPairGenerator.getInstance("EdDSA")` without initializing a parameter set, the default choice may depend on the **provider**. Do not rely on defaults when the application has a specific contract requiring Ed25519 or Ed448.

Another approach is to request the specific algorithm:

~~~java
KeyPairGenerator generator =
        KeyPairGenerator.getInstance("Ed25519");
KeyPair pair = generator.generateKeyPair();
~~~

A provider supporting `Ed25519` directly can pre-select the corresponding parameter set. For applications needing to switch between Ed25519/Ed448 via configuration, the generic `"EdDSA"` + `NamedParameterSpec` approach is advantageous for its uniform interface; for code fixed to one algorithm, the specific name makes intent clear.

### Why Not Compare Constants with `==` or `equals`?

`NamedParameterSpec` stores the **name** of a parameter set. An object created via `new NamedParameterSpec("Ed25519")` may carry the **same name** yet not be the **same object** as the constant:

~~~java
NamedParameterSpec named = new NamedParameterSpec("Ed25519");

System.out.println(
        named.getName().equals(NamedParameterSpec.ED25519.getName())); // true
System.out.println(named.equals(NamedParameterSpec.ED25519));       // false
~~~

Reason: `NamedParameterSpec` does not define value-based `equals` by name; the behavior inherited from `Object` does not automatically make two instances equal. In code that needs to **branch by name**, compare `getName()` against the constant's name or use a standard identification method prescribed by the API, rather than expecting object identity.

**Also, do not invent an arbitrary name and assume a provider will support it.** The constructor `new NamedParameterSpec("SomeName")` merely creates an object describing a name; only when passed to a key generator/algorithm does the provider check support. `NamedParameterSpec.ED25519` and `ED448` are standard names, yet **having a standard name still does not guarantee every provider implements that algorithm**.

## 4. Do Not Confuse Ed25519/Ed448 with X25519/X448 and ECDSA

Java also has:

~~~java
NamedParameterSpec.X25519
NamedParameterSpec.X448
~~~

These are parameter sets for **XDH key agreement** (key agreement based on Montgomery curves), not EdDSA digital signatures. The names share numeric parts, but their purposes and algorithms differ:

| Name | Usage Direction | Typical Services |
| --- | --- | --- |
| `Ed25519`, `Ed448` | EdDSA **digital signatures** | `Signature`, `KeyPairGenerator`, `KeyFactory` |
| `X25519`, `X448` | XDH **key agreement** | `KeyAgreement`, `KeyPairGenerator`, `KeyFactory` |
| `EC` along with `SHA256withECDSA`... | **ECDSA** based on a different EC model | `Signature` with appropriate EC keys |

**Do not treat an Ed25519 key as an X25519 key by casting or renaming `Key.getAlgorithm()`**. Any conversion involves mathematical representations and protocol policies requiring separate design and verification; JCA does not allow mixing keys as if they were the same type.

Similarly, **`EdDSA` is not `ECDSA`**. Do not configure `Signature.getInstance("SHA256withECDSA")` and pass an Ed25519 key into it; those are different algorithms and key types.

## 5. Standard JCA Flow: generate → sign → verify → import/export

~~~text
NamedParameterSpec.ED25519 or ED448
    |
    v
KeyPairGenerator("EdDSA").initialize(spec)
    |
    v
KeyPair { PrivateKey, PublicKey }
    |                  |
    | PrivateKey       | PublicKey
    v                  v
Signature.initSign     Signature.initVerify
Signature.update(...)  Signature.update(...)
Signature.sign()       Signature.verify(signature)
    |                  |
    v                  v
Signature byte[]       true or false
~~~

Key points:

1. The **private key** is used only on the party authorized to sign. The **public key** is shared with verifying parties through a trusted mechanism.
2. `Signature.update(...)` takes **bytes**, not an abstract "semantic string." When signing text, agree on **UTF-8** or a predefined serialization protocol.
3. `Signature.sign()` returns signature bytes. With standard Ed25519/Ed448 modes, the lengths are **64/114 bytes**, respectively.
4. `Signature.verify(...)` returns `true` if the signature is valid for the **same data, same algorithm/mode/context, and corresponding public key**; returns `false` for a syntactically valid but incorrect signature, or may throw an exception if the data/key/signature is rejected by the API.
5. Each `Signature` creation followed by `initSign/initVerify` sets the operational state; for instance, use a **separate instance per operation** to avoid stale state mix-ups.
6. Do not use `String.getBytes()` without a charset when byte-to-byte stability is required; use `StandardCharsets.UTF_8`.

### Distinguishing API Errors from Invalid Signatures

- **No provider supports the algorithm:** `NoSuchAlgorithmException` when calling `getInstance`.
- **Invalid parameter set when initializing generator:** `InvalidAlgorithmParameterException`.
- **Wrong key type for the algorithm:** `InvalidKeyException` at `initSign` or `initVerify`.
- **Signature does not match data/key/mode conditions:** typically `verify` returns `false`; malformed signature encodings may be rejected by the provider with `SignatureException`.
- **Structurally malformed encoded key:** `InvalidKeySpecException` when using `KeyFactory`.

Applications should distinguish **configuration/provider errors**, **invalid input data**, and **verification failure**, rather than catching every exception and concluding "bad signature."

## 6. Complete Java 17+ Program: Both Parameter Sets, Key Generation, and Signing/Verifying

Create the file **EdNamedParametersDemo.java**:

~~~java
import java.nio.charset.StandardCharsets;
import java.security.KeyFactory;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.PrivateKey;
import java.security.PublicKey;
import java.security.Signature;
import java.security.interfaces.EdECKey;
import java.security.interfaces.EdECPrivateKey;
import java.security.interfaces.EdECPublicKey;
import java.security.spec.NamedParameterSpec;
import java.security.spec.PKCS8EncodedKeySpec;
import java.security.spec.X509EncodedKeySpec;
import java.util.Arrays;

public class EdNamedParametersDemo {
    private static byte[] sign(PrivateKey privateKey, String algorithm,
            byte[] message) throws Exception {
        Signature signer = Signature.getInstance(algorithm);
        signer.initSign(privateKey);
        signer.update(message);
        return signer.sign();
    }

    private static boolean verify(PublicKey publicKey, String algorithm,
            byte[] message, byte[] signature) throws Exception {
        Signature verifier = Signature.getInstance(algorithm);
        verifier.initVerify(publicKey);
        verifier.update(message);
        return verifier.verify(signature);
    }

    private static void runCurve(NamedParameterSpec spec) throws Exception {
        String algorithm = spec.getName();
        KeyPairGenerator generator = KeyPairGenerator.getInstance("EdDSA");
        generator.initialize(spec);
        KeyPair pair = generator.generateKeyPair();
        byte[] message =
                "Signed message: Java 15+".getBytes(StandardCharsets.UTF_8);
        byte[] altered =
                "Signed message: altered".getBytes(StandardCharsets.UTF_8);

        byte[] signature = sign(pair.getPrivate(), algorithm, message);
        byte[] signatureAgain = sign(pair.getPrivate(), algorithm, message);
        boolean valid = verify(pair.getPublic(), algorithm, message, signature);
        boolean tamperRejected =
                !verify(pair.getPublic(), algorithm, altered, signature);

        KeyFactory keyFactory = KeyFactory.getInstance(algorithm);
        PublicKey importedPublic = keyFactory.generatePublic(
                new X509EncodedKeySpec(pair.getPublic().getEncoded()));
        PrivateKey importedPrivate = keyFactory.generatePrivate(
                new PKCS8EncodedKeySpec(pair.getPrivate().getEncoded()));
        byte[] fromImported = sign(importedPrivate, algorithm, message);
        boolean importedValid =
                verify(importedPublic, algorithm, message, fromImported);

        System.out.println("curve=" + algorithm);
        System.out.println("publicParams="
                + ((EdECKey) pair.getPublic()).getParams().getName());
        System.out.println("privateParams="
                + ((EdECKey) pair.getPrivate()).getParams().getName());
        System.out.println("publicIsEdEC="
                + (pair.getPublic() instanceof EdECPublicKey));
        System.out.println("privateIsEdEC="
                + (pair.getPrivate() instanceof EdECPrivateKey));
        System.out.println("signatureBytes=" + signature.length);
        System.out.println("valid=" + valid);
        System.out.println("tamperRejected=" + tamperRejected);
        System.out.println("repeatSignatureEqual="
                + Arrays.equals(signature, signatureAgain));
        System.out.println("publicFormat=" + pair.getPublic().getFormat());
        System.out.println("privateFormat=" + pair.getPrivate().getFormat());
        System.out.println("importedKeysValid=" + importedValid);
    }

    public static void main(String[] args) throws Exception {
        System.out.println("named25519="
                + NamedParameterSpec.ED25519.getName());
        System.out.println("named448="
                + NamedParameterSpec.ED448.getName());
        System.out.println("xdhIsDifferent="
                + !NamedParameterSpec.ED25519.getName()
                        .equals(NamedParameterSpec.X25519.getName()));

        runCurve(NamedParameterSpec.ED25519);
        runCurve(NamedParameterSpec.ED448);
    }
}
~~~

Compile and run with Java 17+:

~~~bash
javac --release 17 -encoding UTF-8 EdNamedParametersDemo.java
java EdNamedParametersDemo
~~~

**Results verified by an actual run on a JDK with SunEC:**

~~~text
named25519=Ed25519
named448=Ed448
xdhIsDifferent=true
curve=Ed25519
publicParams=Ed25519
privateParams=Ed25519
publicIsEdEC=true
privateIsEdEC=true
signatureBytes=64
valid=true
tamperRejected=true
repeatSignatureEqual=true
publicFormat=X.509
privateFormat=PKCS#8
importedKeysValid=true
curve=Ed448
publicParams=Ed448
privateParams=Ed448
publicIsEdEC=true
privateIsEdEC=true
signatureBytes=114
valid=true
tamperRejected=true
repeatSignatureEqual=true
publicFormat=X.509
privateFormat=PKCS#8
importedKeysValid=true
~~~

**Why not print keys/private seeds or signatures to stdout?** Signatures and public keys may be public per protocol, but **private keys must be protected**; this article prints only **parameter names, object types, signature lengths, and verification statuses**, without publishing private material. Key bytes generated on each run are random, so **there is no fixed key output** to compare against.

### Reading the Results by Group

- `named25519` and `named448` are `NamedParameterSpec.getName()` values; the two constants are not where keys are stored.
- `xdhIsDifferent=true` confirms the name symbol Ed25519 differs from X25519; do not confuse EdDSA and XDH.
- `publicParams/privateParams` indicate the **actual parameter set of the generated key** via the `EdECKey` interface, not inferred from variable names.
- `publicIsEdEC/privateIsEdEC=true`: in the tested provider, both objects implement `EdECPublicKey` and `EdECPrivateKey`.
- `signatureBytes=64/114` match standard Ed25519/Ed448 signature sizes.
- `valid=true`: the signature is valid for the corresponding public key and original data.
- `tamperRejected=true`: altering the message content causes verification to fail.
- `repeatSignatureEqual=true`: given the same key, message, mode, and parameters, EdDSA signatures per RFC 8032 are deterministic. This does **not** mean a private key can be reused indefinitely or that messages do not need context binding.
- `publicFormat=X.509`, `privateFormat=PKCS#8` reflect the key formats exported by the provider in the test. With other providers (especially hardware-backed ones), `getEncoded()` may return `null` or not support private key export; do not treat the export demo code as a guarantee for every environment.
- `importedKeysValid=true`: keys decoded back via `KeyFactory` can sign and verify, proving compatibility of the **format + algorithm + provider combination** in this environment.

## 7. EdECKey and Interfaces Related to Parameter Names

Useful interfaces in `java.security.interfaces`:

| API | What does it provide? | Notes |
| --- | --- | --- |
| `EdECKey.getParams()` | `NamedParameterSpec` of the EdEC key | Use `getName()` to identify Ed25519/Ed448 |
| `EdECPublicKey.getPoint()` | `EdECPoint` of the public key | Provides the `y` coordinate and even/odd parity bit of `x` per the API representation |
| `EdECPrivateKey.getBytes()` | `Optional<byte[]>` containing the raw private seed when exportable | **May be empty**; do not log/export unless necessary |
| `EdECPublicKeySpec` | Spec to reconstruct a public key from `NamedParameterSpec` + `EdECPoint` | Not an RFC byte structure usable directly |
| `EdECPrivateKeySpec` | Spec to reconstruct a private key from `NamedParameterSpec` + raw bytes | Requires understanding the raw key source, format, and secret protection |

Example reading only the parameter set name:

~~~java
EdECKey ecKey = (EdECKey) pair.getPublic();
String parameterName = ecKey.getParams().getName();
System.out.println(parameterName); // Ed25519 or Ed448
~~~

This is code **inside a method** with a `pair` variable created with the right algorithm. Do not cast an RSA/ECDSA/XDH key to `EdECKey` and expect it to work; use it only when the implementation and protocol truly involve EdEC keys.

`EdECPublicKey.getPoint()` **does not return a raw 32/57-byte array**; it returns a point representation object. If you need the RFC raw public key format, you must follow RFC 8032's exact **byte order and sign bit encoding rules** or use a trusted standard library, rather than concatenating bytes from `BigInteger.toByteArray()` and expecting compatibility.

### Why Is the Private Seed an `Optional`?

A private key may be stored in an HSM, smart card, or provider that prohibits exporting secret material. The `EdECPrivateKey.getBytes()` API therefore returns **`Optional<byte[]>`**: not every key exposes its raw seed. For modern applications, **being unable to export the private key** can itself be a security requirement, not an error.

Do not rely on `getBytes().get()` without checking `isPresent()`; avoid copying the private seed into logs, temporary files, or exception messages. If you genuinely must handle sensitive bytes, limit the array's lifetime and zero it out when appropriate; note that the JVM does not guarantee every internal copy of the key has been wiped.

## 8. Storing/Loading Keys: X.509 SubjectPublicKeyInfo and PKCS#8

When an Ed25519/Ed448 key supports encoding, `getEncoded()` on the public key typically produces **X.509 SubjectPublicKeyInfo DER** and the private key produces **PKCS#8 DER**:

~~~java
byte[] publicDer = pair.getPublic().getEncoded();
byte[] privateDer = pair.getPrivate().getEncoded();
~~~

This is **illustrative code inside a method**, without writing bytes to files or displaying them. `getFormat()` is used to inspect the declared format; `getEncoded()` may return `null` depending on the provider. In the program in Section 6, the specific provider supports both.

Re-importing:

~~~java
KeyFactory factory = KeyFactory.getInstance("Ed25519");

PublicKey publicKey = factory.generatePublic(
        new X509EncodedKeySpec(publicDer));
PrivateKey privateKey = factory.generatePrivate(
        new PKCS8EncodedKeySpec(privateDer));
~~~

**Limitations that must be stated clearly:**

- `X509EncodedKeySpec` represents **SubjectPublicKeyInfo public key encoding**, not a full X.509 DER certificate.
- `PKCS8EncodedKeySpec` may contain **unencrypted private key bytes**. Do **not** use plain PKCS#8 as a secure private key store; use a trusted keystore/key management mechanism, access controls, and encryption at rest where appropriate.
- Knowing only `publicDer.length` does **not** tell you the raw key length; the encoding adds a wrapper/algorithm identifier.
- Hardware-backed provider private keys are typically **non-exportable**, so applications should be designed to sign through the provider without extracting raw bytes.
- Importing `Ed448` with `KeyFactory("Ed25519")` uses the wrong parameter set; choose the matching factory or a generic `EdDSA` supported by the provider.
- When sending a public key across systems, you must bind **trust origin, algorithm, key identifier, protocol, and format**. A mathematically valid public key does not by itself prove who owns the key.

### Do Not Hand-Edit DER or "Guess the Curve by Byte Count"

Raw public keys are 32/57 bytes and signatures are 64/114 bytes; however, DER encodings are longer than raw formats. Do not take an input byte sequence and infer "length 32 means Ed25519 PKCS#8." Use the proper parser/spec according to the protocol, and verify `getParams().getName()` after constructing the key object.

## 9. EdDSAParameterSpec: Context and Prehash Are a Different Dimension from Curve

`NamedParameterSpec` selects the **curve/key parameter set**. It does **not** replace `EdDSAParameterSpec` — the class describing **signature modes**, including:

- **`prehash=false`, no context:** standard Ed25519 or Ed448.
- **`prehash=false`, with context:** Ed25519ctx (for Ed25519) or Ed448 using context.
- **`prehash=true`:** Ed25519ph or Ed448ph per RFC 8032; the message is processed according to the algorithm's prehash mode, not merely "hash it yourself and sign normally."

These modes exist in **Java 15+** and remain valid today. `EdDSAParameterSpec(boolean prehash, byte[] context)` accepts a context up to **255 bytes** per RFC 8032, not 255 Unicode characters. `context` is **bytes**, and the signer and verifier must use the **exact same context and mode**.

**Purpose of context:** it can separate signature usage domains, for example signing `orders-v1` data separately from `payments-v1` to reduce cross-type message confusion within the same system. However, context does not replace a properly designed protocol: you still need exact message formatting, versioning, key identifiers, and validation.

### Second Example: Matching Context Verifies, Mismatched Context Does Not

Create **EdModesDemo.java**:

~~~java
import java.nio.charset.StandardCharsets;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.Signature;
import java.security.spec.EdDSAParameterSpec;
import java.security.spec.NamedParameterSpec;

public class EdModesDemo {
    static byte[] sign(KeyPair pair, byte[] message, byte[] context)
            throws Exception {
        Signature signer = Signature.getInstance("EdDSA");
        signer.setParameter(new EdDSAParameterSpec(false, context));
        signer.initSign(pair.getPrivate());
        signer.update(message);
        return signer.sign();
    }

    static boolean verify(KeyPair pair, byte[] message,
            byte[] context, byte[] signature) throws Exception {
        Signature verifier = Signature.getInstance("EdDSA");
        verifier.setParameter(new EdDSAParameterSpec(false, context));
        verifier.initVerify(pair.getPublic());
        verifier.update(message);
        return verifier.verify(signature);
    }

    public static void main(String[] args) throws Exception {
        byte[] message = "order=123".getBytes(StandardCharsets.UTF_8);
        byte[] domainA = "orders-v1".getBytes(StandardCharsets.US_ASCII);
        byte[] domainB = "payments-v1".getBytes(StandardCharsets.US_ASCII);

        for (NamedParameterSpec curve :
                new NamedParameterSpec[] {
                    NamedParameterSpec.ED25519, NamedParameterSpec.ED448
                }) {
            KeyPairGenerator generator = KeyPairGenerator.getInstance("EdDSA");
            generator.initialize(curve);
            KeyPair pair = generator.generateKeyPair();
            byte[] sig = sign(pair, message, domainA);

            System.out.println("curve=" + curve.getName());
            System.out.println("verifySameContext="
                    + verify(pair, message, domainA, sig));
            System.out.println("verifyDifferentContext="
                    + verify(pair, message, domainB, sig));
            System.out.println("prehashDefault="
                    + new EdDSAParameterSpec(false).isPrehash());
        }

        try {
            new EdDSAParameterSpec(false, new byte[256]);
            System.out.println("oversizeContext=UNEXPECTED");
        } catch (java.security.InvalidParameterException expected) {
            System.out.println("oversizeContext=InvalidParameterException");
        }
    }
}
~~~

~~~bash
javac --release 17 -encoding UTF-8 EdModesDemo.java
java EdModesDemo
~~~

Verified output:

~~~text
curve=Ed25519
verifySameContext=true
verifyDifferentContext=false
prehashDefault=false
curve=Ed448
verifySameContext=true
verifyDifferentContext=false
prehashDefault=false
oversizeContext=InvalidParameterException
~~~

**Explanation:** Each curve uses the same code structure but separate key pairs. With the same `pair` and message, the verifier using `domainA` accepts the signature, whereas using `domainB` rejects it. `EdDSAParameterSpec(false)` has `isPrehash() == false`. A context exceeding 255 bytes is rejected with `InvalidParameterException`.

**Interoperability warning:** If an external protocol only supports **pure Ed25519**, an Ed25519ctx signature will **not** automatically be accepted. For Ed448, context is part of the signature semantics. The signer and verifier must agree on the curve, mode, context, and exact message bytes; do not assume every system supports all RFC 8032 variants.

## 10. Warnings on Incompatible Parameters and Key Types

`Ed25519` and `Ed448` **are not interchangeable** simply because both are EdDSA. For example, in the tested JDK provider:

~~~java
KeyPairGenerator generator = KeyPairGenerator.getInstance("Ed25519");
generator.initialize(NamedParameterSpec.ED448);
// InvalidAlgorithmParameterException
~~~

Using `Signature.getInstance("Ed25519")` while passing an **Ed448 public key** into `initVerify` will be rejected because the key does not match the algorithm, typically throwing **`InvalidKeyException`**. These are two distinct error types:

- **`InvalidAlgorithmParameterException`:** configuring an Ed25519 generator with an invalid Ed448 parameter.
- **`InvalidKeyException`:** passing an incompatible public/private key to a `Signature` algorithm.

All of these are current error types and should not be "fixed" by manually changing the key algorithm name inside an object.

### Checking a Key by Its Actual Parameters

~~~java
String actualCurve =
        ((EdECKey) pair.getPublic()).getParams().getName();

if (!actualCurve.equals("Ed25519")) {
    throw new IllegalArgumentException("Unexpected EdEC curve");
}
~~~

This is a **snippet inside a method** with `pair` and `EdECKey` imported. When a public key comes from an external source, before verifying you should check **both the algorithm/curve and trust origin** per the system contract. Being valid in format or having a matching `getParams()` is not enough to prove the key is authorized to authenticate a specific entity.

## 11. Common Security and Operational Mistakes

1. **Using `NamedParameterSpec.ED25519` to perform key agreement.** Wrong: Ed25519/Ed448 belong to EdDSA signatures; `X25519`/`X448` and `KeyAgreement` serve XDH.
2. **Using `ECDSA` with EdEC keys.** The two algorithm families are not compatible with each other.
3. **Omitting the curve when using generic `"EdDSA"`.** Do not rely on provider defaults if the protocol requires a specific name.
4. **Comparing `NamedParameterSpec` via object equality.** Use `getName()` or explicit rules; two instances with the same name are not guaranteed to be `equals`.
5. **Assuming `getEncoded()` length equals raw seed/public key length.** Not true for X.509/PKCS#8 DER.
6. **Trying to export the private seed from every provider.** `EdECPrivateKey.getBytes()` is `Optional`; keys in an HSM may not be exportable.
7. **Logging private keys or PKCS#8 bytes.** Such data can expose signing authority; avoid completely.
8. **Signing a `String` without specifying encoding/serialization.** Two sides can sign and verify different byte sequences even when they look identical.
9. **Using `String.getBytes()` without passing a charset.** For interoperable protocols, explicitly specify a charset, such as UTF-8.
10. **Hashing a message yourself with SHA-512/SHAKE256 and signing with pure Ed25519/Ed448.** This is **not** equivalent to Ed25519ph/Ed448ph; if prehash is desired, use the API-specified mode and agree on the protocol.
11. **Enabling context on the signing side but forgetting it on the verifying side.** Mode/context must match byte-for-byte.
12. **Assuming deterministic signatures mean message tampering checks aren't needed.** Verification must still use the exact bytes that the signer signed.
13. **Letting a user-supplied public key decide who gets authenticated.** A valid verification only proves possession of the private key matching the **chosen public key**, not the sender's identity by itself.
14. **Checking only `verify() == true` while ignoring key algorithm/purpose.** You must enforce algorithm, key id, policy, expiration/revocation, and protocol version.
15. **Reading/writing plain private DER without protection.** Use an appropriate key management system or keystore, access controls, and encryption as required.
16. **Failing to check provider support.** `NoSuchAlgorithmException` does not mean Ed25519 was "removed"; it may mean the current JCA provider does not implement that name.
17. **Confusing digital signatures with data encryption.** EdDSA provides authentication and integrity under the signing key, **not content confidentiality**; if confidentiality is needed, use a separate encryption solution.
18. **Reusing a signature to authorize another action without domain/format binding.** Define exact message and application context; consider context/protocol version.

## 12. Choosing Ed25519 or Ed448 for New Applications

**Ed25519** is generally suitable when prioritizing a widespread ecosystem, small signatures, and roughly 128-bit security; **Ed448** is suitable when there is a specific requirement for that parameter set and all parties support it. The decision should not be based solely on name length or the misconception that Ed448 "replaces" Ed25519 in every protocol.

When designing a system:

- **Specify the curve explicitly in schema/config**: `"Ed25519"` or `"Ed448"`. Do not infer solely from bytes or key wrapper types.
- **Verify provider support early**: ensure `KeyPairGenerator`, `Signature`, and `KeyFactory` work in the deployment environment (JDK, provider, HSM).
- **Design a public key format contract**: X.509 SPKI, JWK, or a custom format if specified by the protocol. Do not mix raw RFC bytes with DER.
- **Define the mode**: pure EdDSA or context/prehash variant; match the verifier.
- **Define the message representation**: bytes of canonical JSON, protobuf/CBOR serialization, or another exact byte format dictated by the protocol; do not sign ambiguous display text.
- **Establish key identity and lifecycle**: where private keys live, usage permissions, key rotation, rollover, revocation, and auditing.
- **Include interoperability tests**: verify signatures against an independent implementation in multi-language systems; use RFC 8032 test vectors when interoperability demands it.
- **Do not write your own EdDSA primitives**: use a maintained, RFC-compliant JCA provider instead of implementing the math or seed/point handling yourself.

## 13. What Should Tests Cover?

| Test | Expected |
| --- | --- |
| `NamedParameterSpec.ED25519.getName()` | `"Ed25519"` |
| `NamedParameterSpec.ED448.getName()` | `"Ed448"` |
| Generic `EdDSA` + `initialize(ED25519)` | Key params report Ed25519 |
| Generic `EdDSA` + `initialize(ED448)` | Key params report Ed448 |
| Sign then verify with same data/key | `true` |
| Change one byte of message | Verify `false` |
| Use wrong public key | Verify `false` or API reports invalid depending on case |
| Use wrong algorithm/curve in `initVerify` | `InvalidKeyException` |
| X.509 and PKCS#8 export/import, if provider supports | New key objects can sign/verify |
| Use matching context | `true` |
| Use different context | `false` |
| 256-byte context | `InvalidParameterException` |
| Call `EdECPrivateKey.getBytes()` | Handles `Optional.empty()` as well |
| Unsupported provider | Clear configuration error; never silently switch to another algorithm |

### Do Not Use Fixed Lesson Sample Keys in Production

In the examples, `KeyPairGenerator.generateKeyPair()` is used to create test keys on each run. In production, security requirements must include **key storage**, access controls, and rotation procedures. Avoid storing private DER in environment variables/plain text configs or logs; if password/keystore protection is needed, choose a provider and format suited to the deployment environment.

With deterministic signatures, signing **the same private key + message + mode/context** twice yields the same signature, yet **this does not replace verifying public key trustworthiness or replay protection design**. If a protocol needs a nonce, timestamp, or sequence number to prevent replay, that information must be included in the **signed message bytes** and validated by the receiver.

## 14. Practice Exercises and Passing Criteria

**Exercise 1 — Identify parameters.** Print `ED25519.getName()` and `ED448.getName()`. **Pass** when you obtain `Ed25519`, `Ed448` and explain these are **parameter specs**, not key pairs.

**Exercise 2 — Compare both algorithms.** Run `EdNamedParametersDemo` with both curves. **Pass** when signing/verifying succeeds, showing signature lengths **64/114 bytes** and matching parameter names.

**Exercise 3 — Tamper check.** Alter the message while keeping the old signature. **Pass** when verify returns `false`; explain that the signature applies only to the exact signed bytes.

**Exercise 4 — Encode/import keys.** Use `X509EncodedKeySpec` and `PKCS8EncodedKeySpec` to re-import keys. **Pass** when signing/verifying still works, and clearly state that DER wrappers are not raw key lengths.

**Exercise 5 — Do not confuse with XDH.** Distinguish `ED25519` from `X25519`, `ED448` from `X448`. **Pass** when correctly identifying **Signature** versus **KeyAgreement**.

**Exercise 6 — Read param from key.** Retrieve `EdECKey.getParams().getName()` from public/private keys. **Pass** when identifying a key's curve directly rather than guessing from variable names.

**Exercise 7 — Object equality.** Create `new NamedParameterSpec("Ed25519")`, compare `equals` against the constant and compare `getName`. **Pass** when understanding **same name does not mean same instance**.

**Exercise 8 — Context binding.** Run `EdModesDemo`, signing with `"orders-v1"` and verifying with `"payments-v1"`. **Pass** when explaining why a different context yields `false`.

**Exercise 9 — Key compatibility.** Initialize an Ed25519 generator with `ED448`, or pass an Ed448 public key to `initVerify` using the Ed25519 algorithm. **Pass** when distinguishing `InvalidAlgorithmParameterException` from `InvalidKeyException`.

**Exercise 10 — Protocol design.** Draft a signature profile for a real API: algorithm, curve, key id, data bytes, encoding, context/mode, expiration/rotation, error handling, and replay protection. **Pass** when parties can sign/verify the **exact same data** without guessing parameters.

## 15. Standard Documentation Still Applicable Today

- [JEP 339 — Edwards-Curve Digital Signature Algorithm (EdDSA), JDK 15](https://openjdk.org/jeps/339): EdDSA implementation in JCA since Java 15.
- [Java SE 25 — NamedParameterSpec](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/security/spec/NamedParameterSpec.html): `ED25519`, `ED448`, `getName()`, and named parameter sets.
- [Java SE 25 — EdDSAParameterSpec](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/security/spec/EdDSAParameterSpec.html): prehash/context modes and context limits.
- [Java SE 25 — EdECKey](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/security/interfaces/EdECKey.html): `getParams()`, EdEC key type.
- [Java SE 25 — EdECPublicKey](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/security/interfaces/EdECPublicKey.html) and [EdECPrivateKey](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/security/interfaces/EdECPrivateKey.html): public key point, private seed exportability as `Optional`.
- [Java SE 25 — KeyPairGenerator](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/security/KeyPairGenerator.html), [Signature](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/security/Signature.html), and [KeyFactory](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/security/KeyFactory.html): key generation, signing/verifying, and key import lifecycles.
- [RFC 8032 — Edwards-Curve Digital Signature Algorithm (EdDSA)](https://www.rfc-editor.org/rfc/rfc8032): algorithm, encoding, and Ed25519/Ed448 variants.
- [Java SE 25 — Security Developer's Guide: SunEC Provider](https://docs.oracle.com/en/java/javase/25/security/oracle-providers.html): implemented algorithm/provider names.

**Remember:** `NamedParameterSpec.ED25519` and `NamedParameterSpec.ED448` are **parameter set names for EdEC/EdDSA keys**, not keys or signing operations themselves. Use them to initialize `KeyPairGenerator("EdDSA")`, then sign and verify using the corresponding algorithm/mode. **Do not confuse EdDSA with XDH**, do not confuse raw key bytes with X.509/PKCS#8, do not use mismatched curves/contexts, and never expose private keys. For serious protocols, always sign the **exact bytes**, verify **key provenance**, and align algorithm, mode, and encoding across all parties.