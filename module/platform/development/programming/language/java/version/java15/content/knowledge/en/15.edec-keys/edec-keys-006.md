# EdECPublicKeySpec and EdECPrivateKeySpec in Java 15+

## 1. What Problem Do These Two KeySpec Classes Solve?

Java 15 officially supports the **Edwards-Curve Digital Signature Algorithm (EdDSA)** per RFC 8032, in which two familiar algorithm names are **Ed25519** and **Ed448**. When working with EdDSA keys, Java provides two key specification types:

- `java.security.spec.EdECPublicKeySpec`: represents a **public key** using **curve parameters** and an **EdEC point**.
- `java.security.spec.EdECPrivateKeySpec`: represents a **private key** using **curve parameters** and a **byte array containing the private key value**.

Both implement the `KeySpec` interface. They are **not** `PublicKey` or `PrivateKey` objects used directly with `Signature`. To create actual key objects from these specifications, use `KeyFactory.generatePublic(...)` and `KeyFactory.generatePrivate(...)`.

These are standard APIs since **Java 15**, still supported in modern JDKs. No preview flags are needed, no legacy APIs are used, and you do not need to implement the digital signature algorithm yourself.

Visualizing the data flow:

~~~text
KeyPairGenerator("Ed25519" / "Ed448")
             |
             v
       PublicKey + PrivateKey
             |
             | KeyFactory.getKeySpec(...)
             v
  EdECPublicKeySpec + EdECPrivateKeySpec
       |                     |
       | KeyFactory          | KeyFactory
       | .generatePublic     | .generatePrivate
       v                     v
     PublicKey             PrivateKey
       |                     |
       +--------+------------+
                |
                v
     Signature (verify / sign)
~~~

### Distinguishing EdEC, EdDSA, EC, and XEC

| Name | Purpose | Common APIs |
| --- | --- | --- |
| **EdEC** | Edwards-curve key types for EdDSA. | `EdECPublicKeySpec`, `EdECPrivateKeySpec`, `EdECPoint`. |
| **EdDSA / Ed25519 / Ed448** | **Digital signatures**: sign and verify signatures. | `KeyPairGenerator`, `KeyFactory`, `Signature`. |
| **EC** with Weierstrass-style curves | Other algorithms like ECDSA with appropriate curves. | `ECPublicKeySpec`, `ECPrivateKeySpec`; do **not** substitute for EdEC specs. |
| **XEC / X25519 / X448** | Key exchange/agreement per XDH, not EdDSA signatures. | `XECPublicKeySpec`, `XECPrivateKeySpec`, and `KeyAgreement`. |

**Do not confuse Ed25519 with X25519** just because both names contain `25519`. Ed25519 pairs are for signing/verifying; X25519 is for key exchange. Different libraries and algorithms are used; do not cast an `EdECPublicKeySpec` to an `XECPublicKeySpec` or vice versa.

## 2. `NamedParameterSpec`: Curves and Parameter Sets

Both EdEC spec constructors take a `NamedParameterSpec`, for example:

~~~java
import java.security.spec.NamedParameterSpec;

NamedParameterSpec curve1 = NamedParameterSpec.ED25519;
NamedParameterSpec curve2 = NamedParameterSpec.ED448;

System.out.println(curve1.getName()); // Ed25519
System.out.println(curve2.getName()); // Ed448
~~~

`NamedParameterSpec.ED25519` and `NamedParameterSpec.ED448` are standard constants available since Java 15. They identify the **algorithm/curve parameter set** appropriate for a key, not the random value of an individual key.

When generating keys with a provider:

~~~java
import java.security.KeyPairGenerator;
import java.security.spec.NamedParameterSpec;

KeyPairGenerator generator = KeyPairGenerator.getInstance("Ed25519");
generator.initialize(NamedParameterSpec.ED25519);
~~~

`generator.generateKeyPair()` then produces a key pair suitable for Ed25519. If switching to Ed448, update **both** the algorithm name and `NamedParameterSpec.ED448` consistently, rather than changing the string on only one side.

Some providers also support the generic name `"EdDSA"`, but this example uses the **specific names `"Ed25519"` / `"Ed448"`** to express the exact choice. Actual support depends on the configured JCA provider; on common JDKs, `SunEC` is the provider supplying EdDSA.

**Do not select keys by generic sizes** like "256-bit" and infer the algorithm. `Ed25519` and `Ed448` are **parameter set names**, not alternate ways of writing `ECGenParameterSpec` or `X25519`.

## 3. `EdECPublicKeySpec`: Public = Parameters + Edwards Point

Constructor signature:

~~~java
public EdECPublicKeySpec(
        NamedParameterSpec params,
        EdECPoint point
)
~~~

Where:

- `params` identifies the parameter set, such as `NamedParameterSpec.ED25519`.
- `point` is a `java.security.spec.EdECPoint` representing the **public key point** on the curve.

`EdECPoint` is unlike `java.security.spec.ECPoint` for Weierstrass curves. It represents an Edwards point with:

1. `BigInteger y`: the **y** coordinate.
2. `boolean xOdd`: the **even/odd parity bit of the x coordinate**, i.e., the least significant bit of x; helps disambiguate points sharing the same y coordinate.

API:

~~~java
import java.math.BigInteger;
import java.security.spec.EdECPoint;

// Example illustrating EdECPoint structure, NOT a valid key.
BigInteger exampleY = BigInteger.ONE;
boolean exampleXOdd = false;
EdECPoint point = new EdECPoint(exampleXOdd, exampleY);

System.out.println(point.getY());     // 1
System.out.println(point.isXOdd());   // false
~~~

The snippet above **only illustrates the data structure**, not how to construct a valid Ed25519 key. To be used as a public key, the point must satisfy the curve and algorithm conditions; the `KeyFactory`/`Signature` provider can check and reject invalid data.

Constructing a public key from a **known-valid point**:

~~~java
// Illustrative in a context that already has matching params, point, and factory.
EdECPublicKeySpec publicSpec =
        new EdECPublicKeySpec(params, point);

PublicKey publicKey = factory.generatePublic(publicSpec);
~~~

`getParams()` and `getPoint()` allow retrieving the specification data back:

~~~java
NamedParameterSpec params = publicSpec.getParams();
EdECPoint point = publicSpec.getPoint();
boolean xOdd = point.isXOdd();
BigInteger y = point.getY();
~~~

### 3.1. Do Not Confuse Coordinate Byte Ordering

Per RFC 8032, Ed25519/Ed448 public keys are commonly represented as a **compressed point** with a dedicated encoding: the y-coordinate and a sign/even-odd bit of x. That byte representation **differs from**:

- `BigInteger.toByteArray()` of `point.getY()`: a `BigInteger` integer representation that may include a leading sign byte and uses **big-endian**.
- JCA's `PublicKey.getEncoded()`: for many providers this is **X.509 SubjectPublicKeyInfo** in DER, containing both algorithm info and the public key portion.
- An `EdECPoint`: a Java object holding `y` and `xOdd`, not an encoded `byte[]`.

If you need to import a public key from a protocol supplying a **raw compressed point**, you must read it **according to that protocol's exact encoding standard** and then construct an `EdECPoint`. Do not use `new BigInteger(rawBytes)` and discard `xOdd`, as it is very easy to get endianness, the high bit, or number sign wrong.

When the key source is already in **X.509 DER** (`SubjectPublicKeyInfo`) format, the simpler path is to use `X509EncodedKeySpec` via `KeyFactory`, rather than extracting the point manually unless the application has a specific reason.

## 4. `EdECPrivateKeySpec`: Private = Parameters + Key Bytes

Constructor signature:

~~~java
public EdECPrivateKeySpec(
        NamedParameterSpec params,
        byte[] bytes
)
~~~

Unlike the public key represented via `EdECPoint`, the private key specification uses a **byte array**. Per RFC 8032, Ed25519 and Ed448 are built from **byte-form private key data** as input to internal scalar and nonce derivation. When using the corresponding JDK provider, this value is typically described as a **seed/private key bit string**, **not** a coordinate `BigInteger` or an arbitrarily interchangeable exponent.

Example:

~~~java
// Illustrative: rawPrivateBytes must be a valid key value and kept secure.
EdECPrivateKeySpec privateSpec = new EdECPrivateKeySpec(
        NamedParameterSpec.ED25519,
        rawPrivateBytes
);

PrivateKey privateKey = KeyFactory.getInstance("Ed25519")
        .generatePrivate(privateSpec);
~~~

The variables `rawPrivateBytes` and `privateSpec` in the snippet above must be supplied in a real context; this is **not** a standalone Java example. Do not take a random byte array or bytes from a **different algorithm** and assume it is automatically a valid Ed25519 key.

### 4.1. Common Lengths

In the RFC 8032 representation supported by JDK providers:

| Algorithm | Private key data size in `EdECPrivateKeySpec` | Notes |
| --- | --- | --- |
| **Ed25519** | **32 bytes** | Private key data/seed per Ed25519. |
| **Ed448** | **57 bytes** | Private key data/seed per Ed448. |

This is **not** the length of PKCS#8 encoding. `PKCS#8` includes additional ASN.1/DER structure along with an algorithm identifier. Do not arbitrarily copy the first 32/57 bytes from `PrivateKey.getEncoded()` to create an `EdECPrivateKeySpec`.

`KeySpec` constructors primarily hold **descriptive data**; being able to construct an `EdECPrivateKeySpec` from a byte array should not be taken as proof that the provider accepts it as a valid private key. Conversion into a `PrivateKey` goes through `KeyFactory.generatePrivate`; errors may be reported at that step.

### 4.2. Protecting Byte Arrays via Defensive Copy

The `EdECPrivateKeySpec` Javadoc specifies:

- The constructor **copies** the input `bytes` array so modifying the original array does not alter data inside the spec.
- Each call to `getBytes()` returns **a new copy**, not the spec's internal array.

This matters because `byte[]` is mutable:

~~~java
byte[] a = privateSpec.getBytes();
byte[] b = privateSpec.getBytes();

boolean differentObjects = a != b; // true
boolean sameContents = java.util.Arrays.equals(a, b); // true

a[0] ^= 1; // Modifies only copy a.
boolean protectedSpec =
        java.util.Arrays.equals(b, privateSpec.getBytes()); // true
~~~

This is an **illustrative snippet in a context that already has `privateSpec`**. Although defensive copying protects the spec's immutability, it **does not by itself protect the secret** from being logged, sent over the network, memory-dumped, or retained in variables/caches longer than needed.

Safe practices:

- Do not print raw private bytes, and do not convert them into a `String` for debugging.
- Limit the lifetime of private key copies; when no longer needed, you can use `Arrays.fill(copy, (byte) 0)` as an application-level risk-reduction step.
- Clearing a copy **does not guarantee** erasure of key material inside `KeySpec`, `PrivateKey`, the JVM heap, the provider, or copies held by other systems.
- If the key resides in an HSM, secure element, or signing service, **avoid requesting private key export**. The provider may intentionally disallow extraction.
- Treat access control, key custody, rotation, and lifecycle as system design responsibilities, not built-in properties of `KeySpec`.

## 5. Complete Java Program: KeyPair → KeySpec → KeyPair → Sign/Verify

The example below uses **only standard APIs from Java 15**, with no external libraries. The code runs both **Ed25519** and **Ed448** through the exact same workflow:

1. Generate a key pair with `KeyPairGenerator`.
2. Retrieve `EdECPublicKeySpec` and `EdECPrivateKeySpec` via `KeyFactory.getKeySpec`.
3. Restore `PublicKey` and `PrivateKey` objects using `generatePublic` and `generatePrivate`.
4. Use `Signature` to sign a UTF-8 message.
5. Verify that the signature is valid for the original message and **invalid** for an altered message.
6. Demonstrate that `EdECPrivateKeySpec.getBytes()` returns a fresh copy.

**Save the file as `EdECSpecDemo.java`**:

~~~java
import java.nio.charset.StandardCharsets;
import java.security.*;
import java.security.spec.*;
import java.util.Arrays;

public class EdECSpecDemo {
    private static void demonstrate(String algorithm, NamedParameterSpec curve)
            throws Exception {
        KeyPairGenerator generator = KeyPairGenerator.getInstance(algorithm);
        generator.initialize(curve);
        KeyPair pair = generator.generateKeyPair();

        KeyFactory factory = KeyFactory.getInstance(algorithm);
        EdECPublicKeySpec publicSpec = factory.getKeySpec(
                pair.getPublic(), EdECPublicKeySpec.class);
        EdECPrivateKeySpec privateSpec = factory.getKeySpec(
                pair.getPrivate(), EdECPrivateKeySpec.class);

        PublicKey restoredPublic = factory.generatePublic(publicSpec);
        PrivateKey restoredPrivate = factory.generatePrivate(privateSpec);

        byte[] a = privateSpec.getBytes();
        byte[] b = privateSpec.getBytes();
        boolean returnsCopy = a != b;
        a[0] ^= 1;
        boolean protectedContents = Arrays.equals(b, privateSpec.getBytes());

        byte[] message = "Java 15 EdEC KeySpec".getBytes(StandardCharsets.UTF_8);
        Signature signer = Signature.getInstance(algorithm);
        signer.initSign(restoredPrivate);
        signer.update(message);
        byte[] signature = signer.sign();

        Signature verifier = Signature.getInstance(algorithm);
        verifier.initVerify(restoredPublic);
        verifier.update(message);
        boolean valid = verifier.verify(signature);

        verifier.initVerify(restoredPublic);
        verifier.update("changed message".getBytes(StandardCharsets.UTF_8));
        boolean changedAccepted = verifier.verify(signature);

        System.out.println(algorithm + ".params=" +
                publicSpec.getParams().getName() + "/" +
                privateSpec.getParams().getName());
        System.out.println(algorithm + ".privateBytes=" +
                privateSpec.getBytes().length);
        System.out.println(algorithm + ".yNonnegative=" +
                (publicSpec.getPoint().getY().signum() >= 0));
        System.out.println(algorithm + ".defensiveCopy=" +
                (returnsCopy && protectedContents));
        System.out.println(algorithm + ".formats=" +
                restoredPublic.getFormat() + "/" +
                restoredPrivate.getFormat());
        System.out.println(algorithm + ".valid=" + valid);
        System.out.println(algorithm + ".modifiedValid=" + changedAccepted);
        Arrays.fill(a, (byte) 0);
        Arrays.fill(b, (byte) 0);
    }

    public static void main(String[] args) throws Exception {
        demonstrate("Ed25519", NamedParameterSpec.ED25519);
        demonstrate("Ed448", NamedParameterSpec.ED448);
    }
}
~~~

Use JDK 17+ or a modern JDK with a provider supporting EdDSA. The APIs used have existed since Java 15. Compile targeting Java 15:

~~~bash
javac --release 15 -encoding UTF-8 EdECSpecDemo.java
java EdECSpecDemo
~~~

**Output verified on JDK 24 (compiled with `--release 15`):**

~~~text
Ed25519.params=Ed25519/Ed25519
Ed25519.privateBytes=32
Ed25519.yNonnegative=true
Ed25519.defensiveCopy=true
Ed25519.formats=X.509/PKCS#8
Ed25519.valid=true
Ed25519.modifiedValid=false
Ed448.params=Ed448/Ed448
Ed448.privateBytes=57
Ed448.yNonnegative=true
Ed448.defensiveCopy=true
Ed448.formats=X.509/PKCS#8
Ed448.valid=true
Ed448.modifiedValid=false
~~~

**Output explanation:**

- `params=Ed25519/Ed25519` or `Ed448/Ed448`: both specs retain the same parameter set of the corresponding key pair.
- `privateBytes=32` and `57`: lengths of the private key arrays returned by the provider for the two EdDSA variants in the test.
- `yNonnegative=true`: the public key point's y-coordinate is non-negative. This is **not** a comprehensive key validity check; the example does not print `xOdd` because it depends on the random key pair.
- `defensiveCopy=true`: two calls to `getBytes()` yield distinct arrays; modifying the first copy does not alter the bytes inside the spec.
- `formats=X.509/PKCS#8`: the **encoding formats** of the key objects under the sample provider, not the direct contents of the EdEC specs.
- `valid=true`: `Signature.verify` succeeds when message, algorithm, and key pair match.
- `modifiedValid=false`: the signature for the original message is invalid for a different message string. There is no need to inspect the signature or private key to draw that conclusion.

Each run of the program generates **new random keys**, so **do not print** concrete signatures or raw key bytes and do not expect two runs to produce identical bytes. The output lines express conditions verified by the API rather than relying on fixed random numbers.

### 5.1. Notes When Running with Other Providers

`KeyFactory.getKeySpec(key, EdECPrivateKeySpec.class)` in the example works with the tested JDK provider. However, **not every private key is allowed to be extracted**: hardware-protected keys, opaque `PrivateKey` objects, or export-restricted providers may not support this spec type and throw `InvalidKeySpecException`.

Similarly, a provider might not support `Ed448`, or its key export/`getFormat()` behavior may differ. When writing a library across multiple providers:

- Avoid casting every key implementation to `EdECPrivateKey` if the provider does not guarantee it.
- Do not assume `getEncoded()` always returns bytes: `Key.getEncoded()` can return `null` if the key is non-exportable.
- Check support using actual JCA APIs and report meaningful errors.
- When you only need to **sign**, call `Signature.initSign(privateKey)` directly instead of forcing private key export into a spec. Exporting keys increases risk exposure.

## 6. Converting with `EdECPublicKey` and `EdECPrivateKey`

Beyond `KeyFactory.getKeySpec`, Java 15 has two interfaces describing concrete EdEC key objects:

- `java.security.interfaces.EdECPublicKey`: has `getPoint()` to retrieve `EdECPoint`.
- `java.security.interfaces.EdECPrivateKey`: has `getBytes()` to retrieve `Optional<byte[]>`; it can be **empty** if the provider chooses not to expose private key material.
- `EdECKey` is the common interface, with parameters supplied per the API contract.

You can construct specs from keys implementing the interfaces:

~~~java
import java.security.interfaces.EdECPublicKey;
import java.security.interfaces.EdECPrivateKey;
import java.security.spec.EdECPublicKeySpec;
import java.security.spec.EdECPrivateKeySpec;
import java.security.spec.NamedParameterSpec;

// Illustrative; requires EdEC publicKey/privateKey from a compatible provider.
EdECPublicKey pub = (EdECPublicKey) publicKey;
EdECPrivateKey priv = (EdECPrivateKey) privateKey;

NamedParameterSpec pubParams = pub.getParams();
EdECPublicKeySpec pubSpec =
        new EdECPublicKeySpec(pubParams, pub.getPoint());

byte[] privateBytes = priv.getBytes().orElseThrow(
        () -> new IllegalStateException("Private key is not extractable")
);
EdECPrivateKeySpec privSpec =
        new EdECPrivateKeySpec(priv.getParams(), privateBytes);
~~~

This is a **non-standalone illustrative snippet**, requiring corresponding `publicKey` and `privateKey`, along with a provider actually implementing those interfaces. Do not attempt to extract private bytes if the key is designed to be non-exportable.

Easy point of confusion: `EdECPrivateKey.getBytes()` returns **`Optional<byte[]>`** because the key provider may keep it secret; whereas `EdECPrivateKeySpec.getBytes()` returns **`byte[]`** (a copy of the bytes placed into the spec). Both methods share the same name yet have **different signatures and purposes**.

**Do not use private keys as log data.** If you only need to verify signatures, `EdECPublicKeySpec` or `PublicKey` suffices; there is no need to access the private key.

## 7. When to Use Raw EdEC Specs vs. X.509/PKCS#8?

The data forms below are not synonymous:

| Form | What does it contain? | Recommended API |
| --- | --- | --- |
| `EdECPublicKeySpec` | `NamedParameterSpec` + `EdECPoint(y, xOdd)` point. | `KeyFactory.generatePublic(spec)`. |
| `EdECPrivateKeySpec` | `NamedParameterSpec` + private key bit string as `byte[]`. | `KeyFactory.generatePrivate(spec)`. |
| **Raw EdDSA public key bytes** | Compressed point per RFC 8032; depends on curve and byte order. | Compliant decoder → `EdECPoint`, or an appropriate conversion library. |
| **Raw EdDSA private key bytes/seed** | Private key data per Ed25519/Ed448. | `EdECPrivateKeySpec` when curve and format are known accurately. |
| **X.509 SubjectPublicKeyInfo (DER)** | Structure containing algorithm + public key. | `X509EncodedKeySpec`. |
| **PKCS#8 PrivateKeyInfo (DER)** | Structure containing algorithm + private key data. | `PKCS8EncodedKeySpec`. |

When you already have keys in standard DER format, you can use:

~~~java
import java.security.KeyFactory;
import java.security.PublicKey;
import java.security.PrivateKey;
import java.security.spec.X509EncodedKeySpec;
import java.security.spec.PKCS8EncodedKeySpec;

// Illustrative: x509Der/pkcs8Der are byte[] arrays read in the proper format.
KeyFactory factory = KeyFactory.getInstance("Ed25519");

PublicKey publicKey = factory.generatePublic(
        new X509EncodedKeySpec(x509Der)
);
PrivateKey privateKey = factory.generatePrivate(
        new PKCS8EncodedKeySpec(pkcs8Der)
);
~~~

`x509Der` and `pkcs8Der` are variables supplied from an actual file/keystore, not built-in variable names. This is **non-standalone illustrative code**.

**Do not take `privateKey.getEncoded()` and pass it directly into the `EdECPrivateKeySpec` constructor**: the PKCS#8 array is an **encoded structural package**, whereas the spec expects private key data as a raw bit string. Both key exchange approaches require formats explicitly defined by sender and receiver.

If sending keys over JSON/HTTP, you must agree on the protocol: key type, curve, whether data is raw or DER, Base64/Base64URL, and authentication policy. Do not simply store `"key": "..."` without specifying the encoding type.

### 7.1. Choosing the Tool for the Need

- **Already have `PublicKey` / `PrivateKey` and only want to sign/verify:** call `Signature` directly; **no spec needed**.
- **Have public EdEC coordinates from a valid format:** create `EdECPublicKeySpec` then `KeyFactory.generatePublic`.
- **Have a valid private seed and clear curve:** create `EdECPrivateKeySpec` then `KeyFactory.generatePrivate`; protect the bytes carefully.
- **Have X.509 or PKCS#8 DER:** use `X509EncodedKeySpec` or `PKCS8EncodedKeySpec`.
- **Inspecting an exportable key:** `KeyFactory.getKeySpec` only when the provider supports it and you genuinely need the material.

**Note:** `KeyFactory.generatePrivate(EdECPrivateKeySpec)` creates only a **private key**; it does not automatically return a `KeyPair` or a corresponding `EdECPublicKeySpec`. If the workflow needs the public key for verification, you must manage or reconstruct the public key through a valid mechanism, not try to "guess" the point from the byte array.

## 8. Input Data Validation and Error Handling

An API receiving EdEC keys externally must perform both layers of checking: **data specification** and **cryptographic validity**.

### 8.1. Checks Before `KeyFactory`

Before creating a spec, verify:

1. The algorithm and curve are explicitly chosen: `Ed25519` or `Ed448`.
2. The raw/DER sequence uses the right encoding without ambiguity.
3. Data size and format match the key type being used.
4. There is no manual endianness reversal or sign-bit stripping not grounded in the protocol specification.
5. For private bytes: data comes from a trusted source and is protected during storage/transit.

Example validating the input length of an **Ed25519 raw private seed** before creating a spec:

~~~java
// Illustrative in a context where rawPrivateBytes was received by the application.
if (rawPrivateBytes.length != 32) {
    throw new IllegalArgumentException("Expected 32 Ed25519 private bytes");
}

EdECPrivateKeySpec spec = new EdECPrivateKeySpec(
        NamedParameterSpec.ED25519,
        rawPrivateBytes
);

PrivateKey key = KeyFactory.getInstance("Ed25519")
        .generatePrivate(spec);
~~~

Length checking is a **necessary condition**, not proof that the data is well-formed, matches the desired public key, or comes from a trusted source. `KeyFactory.generatePrivate` must be allowed to reject invalid key specs.

### 8.2. Errors You May Encounter

| Exception / Situation | Possible Cause | Resolution |
| --- | --- | --- |
| `NoSuchAlgorithmException` | Current provider does not support `Ed25519` / `Ed448` in the corresponding API. | Choose a suitable runtime/provider and inspect JCA configuration. |
| `InvalidAlgorithmParameterException` | Parameter initializing `KeyPairGenerator` is invalid for the algorithm/provider. | Check consistent curve and algorithm name. |
| `InvalidKeySpecException` | `KeyFactory` rejects data, curve, or does not support extracting a spec from the key. | Verify format, curve, length, and provider policy. |
| `InvalidKeyException` | `Signature.initSign/initVerify` does not accept the key. | Check key type, algorithm, provider, and usage scope. |
| `SignatureException` | Signature processing issue, input data, or key rejected during signing/verifying. | Handle as a business/technical error; do not swallow the exception. |
| `Signature.verify(...) == false` | Signature does not validate against the chosen message and public key. | Reject the message/signature; do not treat as a normal exception. |
| `ClassCastException` when casting key interface | Provider returns an implementation different from what the app assumed. | Use `KeyFactory` or check `instanceof` before casting. |
| `getBytes().isEmpty()` on `EdECPrivateKey` | Provider refuses to permit exporting private bytes. | Use the key directly for `Signature`; do not try to bypass policy to force export. |

The `EdECPublicKeySpec` and `EdECPrivateKeySpec` constructors reject `null` arguments per the API contract. However, **being able to construct a Java `KeySpec` object does not guarantee valid cryptographic material**; let `KeyFactory` and the provider validate at the key-creation boundary, and test actual signatures when needed.

### 8.3. Do Not Use Curve Formulas Manually to "Fix" a Public Key

An EdEC point has `y` and `xOdd` because compressed point representation needs extra information to resolve the coordinate. Computing `x` from `y` over a finite field, managing the sign bit, checking whether the point lies on the curve, and verifying canonical encoding are all error-prone operations.

In most applications, prefer **provider-supported X.509/PKCS#8 forms** or use a **vetted** raw-point encoding library, rather than writing `EdECPoint`/`byte[]` transformations from scratch.

## 9. Algorithm Selection and What Not to Infer from a Successful Signature

Ed25519/Ed448 are EdDSA signatures designed per RFC 8032. In Java:

~~~java
Signature signature = Signature.getInstance("Ed25519");
// signature.initSign(privateKey);
// signature.update(messageBytes);
// byte[] signed = signature.sign();
~~~

The commented-out calls above require actual initialized variables. For Ed448, select `Signature.getInstance("Ed448")` and a corresponding Ed448 key.

**Do not use EdEC keys to encrypt/decrypt like `Cipher`**, because EdDSA's purpose is signing and verifying. Do not use the same key material for cryptographic functions outside its intended design.

Also distinguish:

- `Signature.verify == true` proves **the signature matches the message, public key, and algorithm used**. It does not by itself authenticate the key owner's identity.
- You need a way to **trust the public key**: certificates, keystores, verified fingerprints, key pinning, or an appropriate key distribution method.
- Do not sign data without a clearly defined encoding and structure. Both sides must agree on **the exact byte sequence**; `"hello"` in UTF-8 differs in bytes if encoding or text normalization changes.
- Do not manually "pre-hash with SHA-256" and assume the result is completely equivalent to all EdDSA modes. The provider's `Signature` manages signing according to the chosen algorithm/mode.

When transmitting signatures over a wire format, agree on packaging (e.g., Base64), verification key, and data length; do not infer signature length from `EdECPrivateKeySpec.getBytes()` length.

## 10. Testing and Security in Real Projects

A strong test suite for the EdEC specs workflow includes:

1. **Round-trip on each curve:** `KeyPairGenerator` → `getKeySpec` → `generatePublic/generatePrivate` → sign/verify.
2. **Negative verification:** a valid signature for message A must not verify against message B.
3. **Wrong curve:** reject private/public data mislabeled between `Ed25519` and `Ed448`. Providers may throw exceptions depending on where checks occur; never force one type to serve as the other.
4. **Wrong encoding:** passing PKCS#8 bytes as raw `EdECPrivateKeySpec` must be blocked by validation/`KeyFactory`; do not try to strip headers via hardcoded offsets.
5. **Copy test:** modifying the `getBytes()` array does not alter the spec; tests must not print raw keys to the console.
6. **Non-exporting provider:** business logic must accept that private bytes cannot be extracted; direct signing operations can still work.
7. **Byte-for-byte message tests:** standardize UTF-8, serialization, and canonicalization in the protocol to avoid unexpected byte differences.
8. **Encoding and provider tests on the target JDK:** these interfaces/specs are standard since Java 15, yet provider configuration and algorithm support must be verified in the deployment environment.

### Protecting Private Keys

- Generate keys with `KeyPairGenerator` from an appropriate provider, using secure randomness managed by the provider; do not use `java.util.Random` to generate raw private bytes.
- Do not hardcode real keys in source code, public test fixtures, or README files.
- Do not log `privateSpec.getBytes()`, `privateKey.getEncoded()`, keys in exception messages, or unnecessary fingerprints of private material.
- Use keystores/secret management/HSMs suited to the application's risk level; grant signing permission only to components that need to sign.
- If possible, **keep private keys non-exportable** and send data to the provider for signing instead of copying raw bytes.
- Wipe copied arrays when no longer needed; remember the JVM may retain other copies, so this is a risk-reduction measure rather than an absolute guarantee of complete secret erasure.
- Design rotation, key revocation, access control, auditing, and incident response procedures.

## 11. Common Mistakes and Fixes

| Mistake | Why is it wrong? | Right approach |
| --- | --- | --- |
| Using `ECPublicKeySpec` for Ed25519. | Weierstrass EC and EdEC are distinct key specs. | Use `EdECPublicKeySpec` and `EdECPoint`. |
| Using `XECPublicKeySpec` for Ed448. | XEC belongs to XDH key exchange, not EdDSA signing. | Choose EdEC APIs with the proper Ed25519/Ed448. |
| Passing compressed public key byte array directly to `EdECPublicKeySpec`. | Constructor expects `EdECPoint`, not `byte[]`. | Decode properly into `EdECPoint(y, xOdd)` or use X.509 if available. |
| Taking only `y` and discarding `xOdd`. | Two point possibilities can differ in x's parity. | Keep both `y` and the parity bit. |
| Manually calling `new BigInteger(rawPublicBytes)`. | `BigInteger` and RFC 8032 raw points have different endian/bit conventions. | Use a compliant decoder or a JCA-supported standard format. |
| Using PKCS#8 bytes to build `EdECPrivateKeySpec`. | PKCS#8 is a DER structure, not a raw private seed. | Use `PKCS8EncodedKeySpec`. |
| Using X.509 DER to build `EdECPoint` directly. | DER contains algorithm metadata and wrapper structure, not just raw compressed point. | Use `X509EncodedKeySpec`. |
| Calling `Signature` directly with `EdECPrivateKeySpec`. | A spec is not a `PrivateKey` object. | Call `KeyFactory.generatePrivate` first, or use an existing `PrivateKey`. |
| Treating `new EdECPrivateKeySpec` as "key validated." | Constructor is a data-description step, not cryptographic/signature validation. | Let `KeyFactory` and the provider validate, and test sign/verify. |
| Printing private bytes to confirm results. | Exposes secrets in logs, CI, and terminal output. | Print non-sensitive attributes, such as curve name and boolean flags. |
| Believing `getBytes()` is always exportable on every provider. | Private keys can be opaque or disallow export. | Check support, prefer signing directly with the key. |
| Mixing an Ed25519 key with `Signature("Ed448")`. | Algorithm and curve are incompatible. | Choose `Signature` and key under the same `NamedParameterSpec`. |
| Trusting the sender immediately upon successful verification. | Verification only binds the signature to the public key. | Requires a trust chain and proper key distribution policy. |

## 12. Self-Check Questions

**Question 1.** What does `EdECPublicKeySpec` store for a public key? Is it just a `byte[]` array?

**Answer:** No. It stores `NamedParameterSpec` and `EdECPoint`; the point carries the `y` coordinate as a `BigInteger` and the `xOdd` bit. Raw compressed bytes and X.509 DER are different formats.

**Question 2.** Does `EdECPrivateKeySpec.getBytes()` return the internal array directly so the application can mutate the key inside the spec?

**Answer:** No. Per the Javadoc, the constructor copies the input and `getBytes()` creates a new copy each time. Nevertheless, the copies remain sensitive data requiring protection.

**Question 3.** Can you pass `PrivateKey.getEncoded()` directly into `new EdECPrivateKeySpec(params, encoded)`?

**Answer:** No, if `getEncoded()` returns PKCS#8 DER. `EdECPrivateKeySpec` expects the raw private key bit string, whereas PKCS#8 requires `PKCS8EncodedKeySpec`.

**Question 4.** Can you generate an Ed25519 key and sign with `Signature("Ed448")`?

**Answer:** You should not, and the provider must enforce compatibility; Ed25519 and Ed448 are two distinct parameter sets/algorithms.

**Question 5.** If `EdECPrivateKey.getBytes()` returns `Optional.empty()`, does that mean signing is impossible?

**Answer:** No. A provider may forbid exporting raw private bytes while still supporting `Signature.initSign(privateKey)` to sign without exposing the key.

**Question 6.** Is `Signature.verify == true` sufficient to authenticate the signer's identity?

**Answer:** No. It verifies the signature against the chosen public key and message bytes; you must verify that the public key is trusted and belongs to the right entity.

## Takeaways

- **`EdECPublicKeySpec` = `NamedParameterSpec` + `EdECPoint(y, xOdd)`.**
- **`EdECPrivateKeySpec` = `NamedParameterSpec` + `byte[]` private key material.** Constructor and `getBytes()` copy the data, yet do not replace secret protection controls.
- Use **`KeyFactory.generatePublic/generatePrivate`** to convert specs into key objects usable with `Signature`.
- **Ed25519/Ed448 are EdDSA signatures**, distinct from X25519/X448 used for XDH and distinct from ECDSA's EC key specs.
- **Raw keys ≠ X.509/PKCS#8 DER**: select the right `KeySpec` for the actual format.
- Signing/verifying must match in curve, algorithm, and message bytes; always protect private keys and authenticate public key provenance.
- These APIs **are actively used in modern Java** and have been provided since Java 15, not preview syntax or deprecated mechanisms.

### Valid Official Documentation

- [Java SE 15 – EdECPublicKeySpec](https://docs.oracle.com/en/java/javase/15/docs/api/java.base/java/security/spec/EdECPublicKeySpec.html): constructor and getters for EdEC public key spec.
- [Java SE 15 – EdECPrivateKeySpec](https://docs.oracle.com/en/java/javase/15/docs/api/java.base/java/security/spec/EdECPrivateKeySpec.html): constructor, defensive copy, and `getBytes()`.
- [Java SE 15 – EdECPoint](https://docs.oracle.com/en/java/javase/15/docs/api/java.base/java/security/spec/EdECPoint.html): representation of `y` and `xOdd`.
- [Java SE 15 – NamedParameterSpec](https://docs.oracle.com/en/java/javase/15/docs/api/java.base/java/security/spec/NamedParameterSpec.html): `ED25519`, `ED448`.
- [Java SE 15 – EdECPrivateKey](https://docs.oracle.com/en/java/javase/15/docs/api/java.base/java/security/interfaces/EdECPrivateKey.html): `Optional<byte[]> getBytes()` and non-exportable key policy.
- [Java SE 15 – EdECPublicKey](https://docs.oracle.com/en/java/javase/15/docs/api/java.base/java/security/interfaces/EdECPublicKey.html): `getPoint()`.
- [OpenJDK JEP 339 – Edwards-Curve Digital Signature Algorithm](https://openjdk.org/jeps/339): EdDSA specification and API in Java 15.
- [RFC 8032 – Edwards-Curve Digital Signature Algorithm](https://www.rfc-editor.org/rfc/rfc8032): Ed25519, Ed448 structures and public/private key encodings.