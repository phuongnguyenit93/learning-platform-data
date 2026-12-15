# EdECKey and Curve Parameters in Java 15+: Ed25519, Ed448

## 1. What Is EdECKey?

**`java.security.interfaces.EdECKey`** is Java's standard interface for public or private keys belonging to the **Edwards-curve cryptography family per RFC 8032**, used primarily in **EdDSA** digital signatures. It was added in Java 15 under JEP 339 and **remains supported in current Java**. `EdECKey` is not a general secret key type and does not represent all elliptic curves in Java.

The core functionality of the interface is concise:

~~~java
import java.security.interfaces.EdECKey;
import java.security.spec.NamedParameterSpec;

NamedParameterSpec params = edecKey.getParams();
~~~

This is an **illustrative snippet**, where `edecKey` is a provided object implementing `EdECKey`. The `getParams()` method describes the **named parameter set** attached to the key, such as **Ed25519** or **Ed448**. It **does not return individual curve equation coefficients**, does not return a private seed, and does not return a complete signature.

Related interfaces:

~~~text
                     EdECKey
                   getParams()
                   /         \
                  /           \
        EdECPublicKey      EdECPrivateKey
          getPoint()         getBytes()
            +                 +
         PublicKey         PrivateKey
~~~

Both `EdECPublicKey` and `EdECPrivateKey` have been available since **Java 15**. They differ from `ECPublicKey`/`ECPrivateKey` of the EC family used in APIs like ECDSA, and differ from `XECPublicKey`/`XECPrivateKey` used for X25519/X448 in the XDH key agreement mechanism.

**Clear focus distinction:** this article focuses on **the curve parameters carried by keys, accessing EdEC key representations, and restoring keys with the right types**; EdDSA signatures are used only to verify that keys still work after conversion.

## 2. Named Curve Parameter Sets

`java.security.spec.NamedParameterSpec` holds standard parameter set names. For EdEC, the two key constants are:

~~~java
NamedParameterSpec.ED25519; // getName() == "Ed25519"
NamedParameterSpec.ED448;   // getName() == "Ed448"
~~~

These two parameter sets are tied to the curves and rules of RFC 8032. Java does not require applications to redefine individual curve constants manually.

| Property | Ed25519 | Ed448 |
| --- | --- | --- |
| Java standard name | `"Ed25519"` | `"Ed448"` |
| `NamedParameterSpec` | `ED25519` | `ED448` |
| Curve used in EdDSA | edwards25519 | edwards448 |
| Approximate design security level | 128 bits | 224 bits |
| **Raw** public key per RFC 8032 | 32 bytes | 57 bytes |
| Raw private **seed** per RFC 8032 | 32 bytes | 57 bytes |
| Raw EdDSA signature | 64 bytes | 114 bytes |

**Do not confuse raw lengths with `Key.getEncoded()`.** A public key encoded by a provider in X.509/`SubjectPublicKeyInfo` is typically longer than 32/57 bytes due to ASN.1/DER overhead. A private key encoded in PKCS#8 is likewise not a 32/57-byte raw seed array.

### 2.1. `getName()` Is How to Read the Parameter Name

~~~java
NamedParameterSpec expected = NamedParameterSpec.ED25519;
String curveName = expected.getName();  // "Ed25519"
~~~

`NamedParameterSpec` is an **object describing a parameter set by name**, not an enum. You can construct:

~~~java
NamedParameterSpec alsoEd25519 = new NamedParameterSpec("Ed25519");

boolean namesMatch = alsoEd25519.getName()
        .equals(NamedParameterSpec.ED25519.getName()); // true
~~~

**Compare using `getName().equals(...)`**, rather than relying on `==` between two `NamedParameterSpec` objects. An object created with `new` is not the same static constant instance, and there is no reason to expect reference identity.

The parameter name must be known and supported by the provider: calling `new NamedParameterSpec("nonexistent-name")` only constructs a name-descriptor object; it **does not prove** the provider can generate/read keys for that name. When passed to `KeyPairGenerator.initialize(...)` or `KeyFactory`, the API/provider applies actual parameter validation.

### 2.2. `getParams()` Differs from `getAlgorithm()`

`EdECKey.getParams().getName()` is the clear way to check **whether Ed25519 or Ed448 parameters** are attached to a key, when provided by the provider. `Key.getAlgorithm()` reflects the algorithm name presented by the key object; depending on the provider, it may carry the family name `"EdDSA"` or a specific name. Therefore, do not design security logic based solely on the assumption that every `getAlgorithm()` always returns the exact curve name.

Some implementations might not supply parameters from a default/available `getParams()` method; when receiving keys from an unfamiliar provider or hardware, **check the result before calling `getName()`**. The complete example uses the JDK 24 provider, where both generated keys return non-null parameters and has been verified.

## 3. Generating Key Pairs with the Right Parameter Set

### 3.1. Naming the Specific Algorithm Directly

The shortest approach when the protocol specifies Ed25519:

~~~java
import java.security.KeyPair;
import java.security.KeyPairGenerator;

KeyPair pair = KeyPairGenerator.getInstance("Ed25519")
        .generateKeyPair();
~~~

`KeyPair` contains `PublicKey` and `PrivateKey`. In a JDK with a compatible EdDSA provider, they can be accessed through `EdECPublicKey` and `EdECPrivateKey`.

**Do not choose a fixed seed yourself for production keys.** `KeyPairGenerator` uses the provider's appropriate cryptographic randomness source. The example generates fresh keys at runtime to avoid using a publicly exposed private key.

### 3.2. Using the Generic EdDSA Generator with Explicit Parameters

~~~java
import java.security.KeyPairGenerator;
import java.security.spec.NamedParameterSpec;

KeyPairGenerator generator = KeyPairGenerator.getInstance("EdDSA");
generator.initialize(NamedParameterSpec.ED448);
KeyPair ed448Pair = generator.generateKeyPair();
~~~

In this example, `"EdDSA"` selects the signature family, while `NamedParameterSpec.ED448` selects the **Ed448 parameter set**. Without a clear default-selection policy, **you should not depend on the default parameter set of `"EdDSA"`**; initialize explicitly or use `"Ed25519"`/`"Ed448"` directly.

You can also use `generator.initialize(NamedParameterSpec.ED25519)` to select Ed25519. These parameters have been available since Java 15; no preview feature is required.

### 3.3. Checking the Parameters of Both Keys in a Pair

~~~java
EdECPublicKey publicKey = (EdECPublicKey) pair.getPublic();
EdECPrivateKey privateKey = (EdECPrivateKey) pair.getPrivate();

String publicCurve = publicKey.getParams().getName();
String privateCurve = privateKey.getParams().getName();
boolean sameCurve = publicCurve.equals(privateCurve);
~~~

This is an **illustrative snippet** with `java.security.interfaces.*` imported, using `pair` from the previous example. `sameCurve` must be `true` for a properly generated, consistent key pair. In code accepting keys from external sources, do not just check matching names and assume the key pair definitely corresponds: to prove a private key and public key match, you need a cryptographic check such as **signing and verifying**, or an appropriate equivalent mechanism.

## 4. Structure of `EdECPublicKey` and `EdECPoint`

`EdECPublicKey` provides:

~~~java
NamedParameterSpec params = publicKey.getParams();
EdECPoint point = publicKey.getPoint();
~~~

This is an illustrative snippet using `java.security.interfaces.EdECPublicKey` and `java.security.spec.EdECPoint`.

`EdECPoint` contains the exact two components needed to represent a public point per RFC 8032 rules:

| Method | Result |
| --- | --- |
| `getY()` | The y-coordinate as a non-negative `BigInteger` |
| `isXOdd()` | `boolean` indicating whether the x-coordinate is odd |
| `getParams()` on `EdECPublicKey` | Curve parameter set name, **not contained inside `EdECPoint`** |

With the point compression described by RFC 8032, there is no need to directly export both x and y in a generic EC structure: using **y and the parity of x** is sufficient to represent the compressed point according to the corresponding curve format. However, a JCA `EdECPoint` **is not** the compressed public key byte array of the RFC.

### 4.1. Raw RFC Format Differs from Java Objects

- A raw Ed25519 public key is **32 bytes**; a raw Ed448 public key is **57 bytes**.
- The RFC encodes coordinates in **little-endian** with the bit indicating x's parity at the specified position.
- Java's `BigInteger` uses integer representation per its API rules; if you manually assemble/parse byte arrays, it is very easy to get **endianness, sign bits, length, and padding** wrong.
- Do not cast `EdECPoint` to `ECPoint`: these are **two different types** for different API families.
- Do not construct an `EdECPoint` from arbitrary numbers and assume it is a valid public key. Let `KeyFactory` or the provider validate the data according to the proper curve and standard.

**Prefer `KeyFactory.getKeySpec(...)` to extract a valid structure from an existing key**, instead of manually modifying raw input bytes. Section 6 illustrates this.

## 5. `EdECPrivateKey`: The Private Seed May Not Be Exportable

`EdECPrivateKey` offers two capabilities:

~~~java
NamedParameterSpec params = privateKey.getParams();
Optional<byte[]> seed = privateKey.getBytes();
~~~

This is an illustrative snippet using `java.util.Optional` and `java.security.interfaces.EdECPrivateKey`. `getBytes()` returns **`Optional<byte[]>`**, not `byte[]` directly:

- When the provider permits it, the `Optional` contains **a byte copy of the private key in EdEC representation**, typically the private seed per RFC 8032.
- When the provider **does not permit exporting private material**, the `Optional` may be **empty**. Do not treat this as an algorithm error.
- The returned data is **secret**; do not print it as hex, commit it, send it to logging/analytics services, or return it in HTTP errors.
- `getBytes()` returning an array **does not mean** it has the same content as `getEncoded()`. When supported, `getEncoded()` typically belongs to a **PKCS#8 container**, not the raw seed.
- `getEncoded()` can also return `null` when the key has no exportable format; a key's existence does not guarantee private material can be exported.

In HSM environments or managed keystores, you should typically **sign directly inside the provider/device** rather than attempting to pull the seed into application memory. If you must copy secret data into a temporary array, minimize copies, limit its lifetime, and clear the temporary array when done; clearing an array **cannot guarantee** all runtime/GC copies have been wiped immediately.

A private key's `NamedParameterSpec` is the **curve parameter**, not the private seed. Confusing these two concepts can cause errors when building a `KeySpec` or storing keys.

## 6. Converting Keys via `KeyFactory` and `KeySpec` Implementations

`java.security.KeyFactory` works with different key formats. For EdEC, four spec classes are easily confused:

| Form | API | Representation |
| --- | --- | --- |
| EdEC structured public key | `EdECPublicKeySpec(params, point)` | Parameter set + `EdECPoint` |
| EdEC structured private key | `EdECPrivateKeySpec(params, bytes)` | Parameter set + EdEC private bytes |
| X.509/SPKI encoded public key | `X509EncodedKeySpec(der)` | DER array of SubjectPublicKeyInfo |
| PKCS#8 encoded private key | `PKCS8EncodedKeySpec(der)` | DER array of PrivateKeyInfo |

### 6.1. Public Key: Convert to `EdECPublicKeySpec` and Restore

~~~java
KeyFactory factory = KeyFactory.getInstance("Ed25519");
EdECPublicKeySpec spec =
        factory.getKeySpec(publicKey, EdECPublicKeySpec.class);

PublicKey restored = factory.generatePublic(spec);
~~~

This is an illustrative snippet; `publicKey` is Ed25519. The provider retrieves the parameter set and public point already represented in the proper Java types. If you only need to pass a **public key structure** within the same Java environment, this avoids raw byte parsing bugs.

You can also construct `EdECPublicKeySpec` directly:

~~~java
EdECPublicKeySpec spec = new EdECPublicKeySpec(
        NamedParameterSpec.ED25519, publicKey.getPoint());
~~~

However, you must be certain `publicKey` uses **Ed25519** and the point is actually valid on that curve. Do **not** take an Ed448 point and label it `ED25519`, or vice versa.

### 6.2. Private Key: Use `EdECPrivateKeySpec` with Private Bytes If Exportable

~~~java
Optional<byte[]> maybeSeed = privateKey.getBytes();
if (maybeSeed.isPresent()) {
    byte[] seed = maybeSeed.orElseThrow();
    try {
        EdECPrivateKeySpec spec = new EdECPrivateKeySpec(
                privateKey.getParams(), seed);
        PrivateKey rebuilt = factory.generatePrivate(spec);
        // Use rebuilt only for trusted purposes; avoid logging the seed.
    } finally {
        java.util.Arrays.fill(seed, (byte) 0);
    }
}
~~~

This is illustrative code; `factory` must match the curve of `privateKey`. **Do not call `orElseThrow()` unconditionally** if a provider is allowed to refuse exporting the seed. If `getParams()` is not provided, you need a **trusted** parameter source matching the key; do not guess the curve from array length and treat that as cryptographic validation.

`EdECPrivateKeySpec` uses the private key bytes per the RFC/`EdECPrivateKey` and **does not accept PKCS#8 DER**. Passing `privateKey.getEncoded()` directly into this constructor mixes up formats.

### 6.3. X.509/PKCS#8 When Exchanging Encoded Keys

~~~java
byte[] spki = publicKey.getEncoded();
byte[] pkcs8 = privateKey.getEncoded();

PublicKey p = factory.generatePublic(new X509EncodedKeySpec(spki));
PrivateKey s = factory.generatePrivate(new PKCS8EncodedKeySpec(pkcs8));
~~~

This snippet assumes the provider **allows export** and both byte arrays are non-`null`. These are formats commonly used by Java/providers; RFC 8032's 32/57-byte raw public keys **are not automatically** X.509/SPKI, and 32/57-byte raw private seeds **are not automatically** PKCS#8.

In practice, a protocol may require OpenSSH, JWK/JOSE, COSE, PEM, or another format. `KeyFactory` does not automatically interpret arbitrary key formats without a proper conversion step. **Key format is a contract** that must be agreed upon alongside the curve name.

## 7. Distinguishing EdEC, XEC/XDH, and Traditional EC

Three similarly named interface families are **not interchangeable**:

| Key Family | Representative Interfaces | Common Purpose |
| --- | --- | --- |
| EdEC | `EdECPublicKey`, `EdECPrivateKey` | Ed25519/Ed448, **EdDSA digital signatures** (RFC 8032) |
| XEC | `XECPublicKey`, `XECPrivateKey` | X25519/X448, **XDH key agreement** (RFC 7748) |
| EC | `ECPublicKey`, `ECPrivateKey` | Weierstrass curve APIs, e.g., ECDSA/ECDH depending on algorithm |

`NamedParameterSpec` includes `ED25519`, `ED448`, `X25519`, and `X448`; **they do not belong to the same family just because their names look similar**. An Ed25519 public key cannot be extracted and used directly as an X25519 public key via casting or a different `KeyFactory` algorithm.

~~~java
KeyPair xdhPair = KeyPairGenerator.getInstance("X25519")
        .generateKeyPair();
boolean isEdEC = xdhPair.getPublic() instanceof EdECKey; // false
~~~

Do not confuse `"EdDSA"` with `"XDH"`: EdDSA uses `Signature` while XDH uses `KeyAgreement`; the two cryptographic functions serve different purposes. Also, do not use `ECGenParameterSpec("secp256r1")` in place of `NamedParameterSpec.ED25519`: that is a different parameter family.

## 8. Complete Program: Inspecting Curves, Converting Specs, Signing, and Verifying

The program below runs **offline** on Java 15+. It tests:

1. Ed25519 generated via `KeyPairGenerator.getInstance("Ed25519")`.
2. Ed448 generated via `KeyPairGenerator.getInstance("EdDSA")` and `initialize(ED448)`.
3. Curve parameters of both keys and `EdECPoint`.
4. Round-trip via `EdECPublicKeySpec`, `X509EncodedKeySpec`, and `PKCS8EncodedKeySpec`.
5. `EdECPrivateKey.getBytes()`: if the provider allows seed export, tests round-trip via `EdECPrivateKeySpec`; otherwise skips rather than exposing keys.
6. Actual signing/verifying with `Signature` on the right algorithm and detecting tampered messages.
7. Proving `NamedParameterSpec` is a named object and `X25519` is not an `EdECKey`.

Save the file as **`EdECParametersDemo.java`** using UTF-8 encoding.

~~~java
import java.nio.charset.StandardCharsets;
import java.security.*;
import java.security.interfaces.*;
import java.security.spec.*;
import java.util.Arrays;
import java.util.Optional;

public class EdECParametersDemo {
    public static void main(String[] args) throws Exception {
        byte[] message = "Test data 🌱".getBytes(StandardCharsets.UTF_8);

        KeyPair ed25519 = KeyPairGenerator.getInstance("Ed25519").generateKeyPair();
        test("Ed25519", ed25519, message, 64);

        KeyPairGenerator ed448Generator = KeyPairGenerator.getInstance("EdDSA");
        ed448Generator.initialize(NamedParameterSpec.ED448);
        KeyPair ed448 = ed448Generator.generateKeyPair();
        test("Ed448", ed448, message, 114);

        NamedParameterSpec newSpec = new NamedParameterSpec("Ed25519");
        System.out.println("curveNameMatches=" +
                newSpec.getName().equals(NamedParameterSpec.ED25519.getName()));
        System.out.println("distinctSpecObjects=" + (newSpec != NamedParameterSpec.ED25519));

        KeyPair x25519 = KeyPairGenerator.getInstance("X25519").generateKeyPair();
        System.out.println("xdhIsEdEC=" + (x25519.getPublic() instanceof EdECKey));
    }

    private static void test(String expected, KeyPair pair, byte[] message,
                             int signatureSize) throws Exception {
        EdECPublicKey publicKey = (EdECPublicKey) pair.getPublic();
        EdECPrivateKey privateKey = (EdECPrivateKey) pair.getPrivate();
        NamedParameterSpec publicParams = publicKey.getParams();
        NamedParameterSpec privateParams = privateKey.getParams();

        System.out.println(expected + ".publicCurve=" + publicParams.getName());
        System.out.println(expected + ".privateCurve=" + privateParams.getName());
        System.out.println(expected + ".curvesAgree=" +
                publicParams.getName().equals(privateParams.getName()));

        EdECPoint point = publicKey.getPoint();
        System.out.println(expected + ".publicPointHasY=" +
                (point.getY() != null && point.getY().signum() >= 0));

        KeyFactory factory = KeyFactory.getInstance(expected);
        EdECPublicKeySpec publicSpec =
                factory.getKeySpec(publicKey, EdECPublicKeySpec.class);
        EdECPublicKey restoredFromPoint = (EdECPublicKey)
                factory.generatePublic(publicSpec);

        boolean pointRoundTrip =
                point.isXOdd() == restoredFromPoint.getPoint().isXOdd()
                && point.getY().equals(restoredFromPoint.getPoint().getY());
        System.out.println(expected + ".pointRoundTrip=" + pointRoundTrip);

        PublicKey restoredEncodedPublic = factory.generatePublic(
                new X509EncodedKeySpec(publicKey.getEncoded()));
        PrivateKey restoredEncodedPrivate = factory.generatePrivate(
                new PKCS8EncodedKeySpec(privateKey.getEncoded()));

        byte[] signature = sign(expected, privateKey, message);
        boolean valid = verify(expected, publicKey, message, signature);
        System.out.println(expected + ".signatureBytes=" + signature.length);
        System.out.println(expected + ".valid=" + valid);
        System.out.println(expected + ".encodedKeysWork=" +
                verify(expected, restoredEncodedPublic, message,
                       sign(expected, restoredEncodedPrivate, message)));
        System.out.println(expected + ".publicSpecWorks=" +
                verify(expected, restoredFromPoint, message, signature));

        byte[] changed = message.clone();
        changed[0] ^= 1;
        System.out.println(expected + ".tamperedValid=" +
                verify(expected, publicKey, changed, signature));

        Optional<byte[]> optionalSeed = privateKey.getBytes();
        System.out.println(expected + ".seedExportable=" + optionalSeed.isPresent());
        if (optionalSeed.isPresent()) {
            byte[] seed = optionalSeed.orElseThrow();
            try {
                EdECPrivateKeySpec privateSpec =
                        new EdECPrivateKeySpec(privateParams, seed);
                PrivateKey rebuilt = factory.generatePrivate(privateSpec);
                System.out.println(expected + ".privateSpecWorks=" +
                        verify(expected, publicKey, message,
                               sign(expected, rebuilt, message)));
            } finally {
                Arrays.fill(seed, (byte) 0);
            }
        } else {
            System.out.println(expected + ".privateSpecWorks=not-exportable");
        }
        System.out.println(expected + ".checks=" + (
                expected.equals(publicParams.getName())
                && expected.equals(privateParams.getName())
                && pointRoundTrip && valid && signature.length == signatureSize
                && !verify(expected, publicKey, changed, signature)));
    }

    private static byte[] sign(String algorithm, PrivateKey key, byte[] data)
            throws Exception {
        Signature signer = Signature.getInstance(algorithm);
        signer.initSign(key);
        signer.update(data);
        return signer.sign();
    }

    private static boolean verify(String algorithm, PublicKey key,
                                  byte[] data, byte[] signature) throws Exception {
        Signature verifier = Signature.getInstance(algorithm);
        verifier.initVerify(key);
        verifier.update(data);
        return verifier.verify(signature);
    }
}
~~~

### Compiling and Running

~~~bash
javac --release 17 -encoding UTF-8 EdECParametersDemo.java
java EdECParametersDemo
~~~

Output **verified with the default JDK 24 provider**:

~~~text
Ed25519.publicCurve=Ed25519
Ed25519.privateCurve=Ed25519
Ed25519.curvesAgree=true
Ed25519.publicPointHasY=true
Ed25519.pointRoundTrip=true
Ed25519.signatureBytes=64
Ed25519.valid=true
Ed25519.encodedKeysWork=true
Ed25519.publicSpecWorks=true
Ed25519.tamperedValid=false
Ed25519.seedExportable=true
Ed25519.privateSpecWorks=true
Ed25519.checks=true
Ed448.publicCurve=Ed448
Ed448.privateCurve=Ed448
Ed448.curvesAgree=true
Ed448.publicPointHasY=true
Ed448.pointRoundTrip=true
Ed448.signatureBytes=114
Ed448.valid=true
Ed448.encodedKeysWork=true
Ed448.publicSpecWorks=true
Ed448.tamperedValid=false
Ed448.seedExportable=true
Ed448.privateSpecWorks=true
Ed448.checks=true
curveNameMatches=true
distinctSpecObjects=true
xdhIsEdEC=false
~~~

**How to interpret the output:**

- `publicCurve/privateCurve`: curve names read from `EdECKey.getParams().getName()`, not guessed from signature length.
- `pointRoundTrip=true`: `EdECPublicKeySpec` preserves `y` and `xOdd`, allowing an equivalent public key to be reconstructed.
- `signatureBytes=64/114`: matches Ed25519/Ed448 signature sizes per RFC 8032; this is **not the `getEncoded()` size** of the keys.
- `encodedKeysWork=true`: SPKI/PKCS#8 keys are decoded and can sign/verify under the tested JDK provider.
- `publicSpecWorks=true`: the public key reconstructed from `EdECPublicKeySpec` verifies the original signature.
- `seedExportable=true` under the **default JDK provider used for verification**. With hardware keys or other providers, this may be `false`; the program will print `privateSpecWorks=not-exportable`. That is a valid possibility, not an RFC violation.
- `tamperedValid=false`: changing a single byte invalidates the signature for the new message.
- `curveNameMatches=true` alongside `distinctSpecObjects=true`: two descriptors share the same standard name yet are **two distinct objects**.
- `xdhIsEdEC=false`: a key pair generated with X25519 does not implement the EdEC interface.
- `checks=true` for each curve confirms key conditions: correct curve, point round-trip, matching signature size, and verifier rejecting altered bytes.

`Signature` in this program uses **pure Ed25519/Ed448 mode**, without context or prehash; if a protocol uses Ed25519ctx, Ed25519ph, or Ed448ph, both sides must configure `EdDSAParameterSpec` accordingly. Selecting a curve via `NamedParameterSpec` is **distinct from** selecting context/prehash for a signature; do not mix those two configuration layers.

## 9. Boundaries and Common Pitfalls

### 9.1. Do Not Treat Curve Name as Full Key Validation

`getParams().getName().equals("Ed25519")` only indicates that the key object declares an Ed25519 curve. It **does not authenticate the public key owner's identity**, does not guarantee that the private and public keys correspond to each other, and does not replace bytecode/serialization checks when importing from untrusted sources. When establishing trusted keys for a protocol, validate the public key/certificate according to application policy.

### 9.2. Do Not Parse Raw Seed Directly as PKCS#8

~~~text
Raw private seed (Ed25519: 32 bytes)  ≠  PKCS#8 DER
Raw public point (Ed25519: 32 bytes)  ≠  X.509/SPKI DER
~~~

Choose `EdECPrivateKeySpec` or `EdECPublicKeySpec` when working with EdEC structures; choose `PKCS8EncodedKeySpec`/`X509EncodedKeySpec` when the byte array **genuinely belongs to the corresponding container**. Do not use length=32/57 as the sole format-identification rule.

### 9.3. Do Not Mix EdEC with ECPublicKey or XEC

An `X25519` key has `NamedParameterSpec.X25519` but **cannot** be cast to `EdECKey`. For XDH, use `XECKey` and `KeyAgreement`; for EdDSA, use `EdECKey` and `Signature`. Do not make promises like "converting Ed25519 to X25519" via a Java cast/rename.

### 9.4. Do Not Assume the Private Seed Is Always Exportable

`EdECPrivateKey.getBytes()` is `Optional`. A provider may refuse to return the raw seed; software can still sign with the private key via `Signature.initSign(privateKey)` without knowing the seed. When `getEncoded()` returns `null`, do not invent replacement bytes.

### 9.5. Do Not Trust Missing or Unclear Parameter Sources

For APIs accepting untrusted data, you must verify the curve per the protocol, key format, parsing method, length, public point, `KeyFactory` exceptions, and provider support. If `getParams()` is `null` in some implementation, determine the exact curve from trusted metadata/protocol before creating a `KeySpec`; do not infer from class names or cast blindly.

### 9.6. Ecosystems May Differ

SunEC/JDK providers support standard JCA EdDSA, yet HSMs, custom providers, compliance environments, and partner libraries may restrict algorithms, key export capabilities, or `KeySpec` types. Cases like `NoSuchAlgorithmException`, `InvalidKeySpecException`, and `InvalidKeyException` must be handled as **configuration or data errors**. Do not arbitrarily turn these errors into `verify(...) == false`.

### 9.7. Do Not Confuse Parameter Names with Absolute Security Guarantees

Ed25519/Ed448 are current elliptic-curve signature algorithms, **not post-quantum signatures**. Choosing a curve also depends on security requirements, ecosystem support, policies, key lifetimes, and protocol compatibility. Do not pick Ed448 simply because 448 is a larger number; evaluate real needs and deployment feasibility.

## 10. Checklist When Designing an EdEC Key Management API

| Question | Rule |
| --- | --- |
| Is the input truly EdDSA? | Verify the `EdECKey` family and protocol-permitted algorithms |
| Which curve? | Prefer `NamedParameterSpec.ED25519`/`ED448`, use `getParams().getName()` to confirm |
| Do both keys share the same curve? | Check parameters, then verify key pairing via sign/verify if needed |
| Need only the public key? | Keep `EdECPublicKey` or convert to valid `EdECPublicKeySpec` / SPKI |
| Want to retrieve the private seed? | Check `Optional`, weigh secret-export risk; prefer signing inside the provider |
| Is the data raw or DER? | Confirm format before choosing `EdEC...Spec` or `X509/PKCS8...Spec` |
| Manually supplied public point? | Check curve, point, xOdd/y bits, and let the provider validate input |
| Does the protocol use Ed25519ctx/ph? | Separate **curve** from **signature mode**; configure `EdDSAParameterSpec` separately |
| Provider lacks parameters or export? | Handle the condition rather than casting, guessing curves, or printing private material |
| Need integration with X25519? | That belongs to the **XDH** family; do not swap keys/signatures via casts |

## 11. Self-Check Questions

**Question 1.** Does `EdECKey.getParams()` return the private seed or the curve parameter name?  
**Answer:** a `NamedParameterSpec` object for the curve parameter, such as Ed25519 or Ed448. The private seed is a separate concept.

**Question 2.** Given `NamedParameterSpec p = new NamedParameterSpec("Ed25519");`, is `p == NamedParameterSpec.ED25519` true?  
**Answer:** no. Compare names using `p.getName().equals(NamedParameterSpec.ED25519.getName())`.

**Question 3.** What data does `EdECPublicKey.getPoint()` carry?  
**Answer:** an `EdECPoint` with the `y` coordinate and `xOdd` bit; converting to raw key bytes requires applying the curve and RFC encoding rules.

**Question 4.** If `EdECPrivateKey.getBytes()` returns `Optional.empty()`, does that mean the key cannot be used for signing?  
**Answer:** no. A provider can prohibit seed export while still allowing `Signature.initSign(key)`.

**Question 5.** Can `X509EncodedKeySpec` be used on a 32-byte raw Ed25519 array taken from RFC 8032?  
**Answer:** not directly. That spec expects bytes in a proper X.509/SPKI container, not a raw point.

**Question 6.** Why is `KeyPairGenerator.getInstance("EdDSA").initialize(NamedParameterSpec.ED448)` better than relying on defaults in a program that requires Ed448?  
**Answer:** because the parameter name explicitly declares **the curve per contract**, without depending on a provider's default choice.

## Official Documentation Still Applicable

- Oracle Java SE 25, **`EdECKey`** (Since: 15, `getParams`): https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/security/interfaces/EdECKey.html
- Oracle Java SE 25, **`EdECPublicKey`** (`getPoint`, `getParams`): https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/security/interfaces/EdECPublicKey.html
- Oracle Java SE 25, **`EdECPrivateKey`** (`getBytes` returning Optional, `getParams`): https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/security/interfaces/EdECPrivateKey.html
- Oracle Java SE 25, **`NamedParameterSpec`** (`ED25519`, `ED448`, `getName`): https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/security/spec/NamedParameterSpec.html
- Oracle Java SE 25, **`EdECPoint`** (y-coordinate, `xOdd`): https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/security/spec/EdECPoint.html
- Oracle Java SE 25, **`EdECPublicKeySpec` / `EdECPrivateKeySpec`**: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/security/spec/EdECPublicKeySpec.html and https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/security/spec/EdECPrivateKeySpec.html
- OpenJDK, **JEP 339 — Edwards-Curve Digital Signature Algorithm (EdDSA)**, official since Java 15: https://openjdk.org/jeps/339
- IETF, **RFC 8032 — EdDSA**, Ed25519 and Ed448: https://www.rfc-editor.org/rfc/rfc8032