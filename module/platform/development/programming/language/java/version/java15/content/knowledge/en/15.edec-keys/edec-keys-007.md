# KeyFactory and Key Specification Conversions for EdEC Keys in Java 15+

## 1. Objective: One Key, Multiple Representations

**EdEC** is the Java key-type family for Edwards curves per RFC 8032, prominently **Ed25519** and **Ed448** for **EdDSA** digital signatures. The `EdECPublicKey`, `EdECPrivateKey`, `EdECPublicKeySpec`, `EdECPrivateKeySpec`, and `EdECPoint` APIs were introduced in Java 15 alongside EdDSA support (JEP 339) and remain useful in current Java.

When developing digital signature applications, a key can appear in several forms:

- **Key objects**: `PublicKey`/`PrivateKey` managed by a JCA provider. The object may hold material protected in software or simply be a handle to a key inside an HSM.
- **Transparent key specifications**: `EdECPublicKeySpec` holds curve parameters and an `EdECPoint`; `EdECPrivateKeySpec` holds curve parameters and a byte array of private key material.
- **Encoded key specifications**: `X509EncodedKeySpec` holds SubjectPublicKeyInfo DER bytes for public keys; `PKCS8EncodedKeySpec` holds PKCS#8 encoded bytes for private keys.
- **Protocol encodings**: PEM, DER, keystore formats, JWK/COSE, or raw data per a specific protocol. These forms are not automatically interchangeable.

`java.security.KeyFactory` is the class that **converts between key objects and compatible key specifications**; it does not generate random key pairs (`KeyPairGenerator` does that), does not sign (`Signature` does that), and does not guarantee every private key can be exported.

### Expected Outcomes

After this lesson, you will be able to explain and perform:

1. `KeyFactory.generatePublic(spec)` / `generatePrivate(spec)`: from **spec** to **key object**.
2. `KeyFactory.getKeySpec(key, SpecClass.class)`: from **key object** to **spec**.
3. Choosing `EdECPublicKeySpec`/`EdECPrivateKeySpec` vs. `X509EncodedKeySpec`/`PKCS8EncodedKeySpec` according to purpose.
4. Using `NamedParameterSpec.ED25519` or `NamedParameterSpec.ED448` to avoid curve confusion.
5. Verifying via real signatures that keys remain usable after conversion, while understanding provider and security boundaries.

## 2. Diagram of Conversion Paths in JCA

```text
                  KeyPairGenerator ("EdDSA")
                       initialize(ED25519/ED448)
                               |
                               v
                    PublicKey / PrivateKey
                           /       \
             getKeySpec(...)       getKeySpec(...)
                         /           \
      +---------------------+   +-----------------------+
      | Encoded KeySpec     |   | Transparent KeySpec   |
      | X509EncodedKeySpec  |   | EdECPublicKeySpec     |
      | PKCS8EncodedKeySpec |   | EdECPrivateKeySpec    |
      +---------------------+   +-----------------------+
                         \           /
            KeyFactory.generatePublic / generatePrivate
                             |
                             v
                       New Key object
                             |
                             v
                    Signature.initSign /
                    Signature.initVerify
```

`KeyFactory.getInstance("EdDSA")` requests a factory for the EdDSA key family. The names `"Ed25519"` and `"Ed448"` are also meaningful when supported by the provider; for general code sharing both curves, `"EdDSA"` plus specs with `NamedParameterSpec` is a clear implementation approach.

**Bidirectionality does not mean every key is always reversible:** the `KeyFactory` documentation notes that a factory can convert between **compatible** spec forms. Some provider keys cannot be exported to `EdECPrivateKeySpec` or `PKCS8EncodedKeySpec` because the private material stays inside hardware/keystores.

## 3. Important EdEC Types to Distinguish

| Type | Role | Required Data | Notes |
|---|---|---|---|
| `EdECPublicKey` | Interface for **public key object** | `getPoint()`, `getParams()` | Key object, not a `KeySpec`; do not confuse with `ECPublicKey` |
| `EdECPrivateKey` | Interface for **private key object** | `getBytes(): Optional<byte[]>`, `getParams()` | May disallow exporting bytes; private keys must be protected |
| `EdECPublicKeySpec` | **Transparent** spec for public key | `NamedParameterSpec` + `EdECPoint` | Describes an Edwards point, contains no DER SPKI |
| `EdECPrivateKeySpec` | **Transparent** spec for private key | `NamedParameterSpec` + `byte[]` | Sensitive private key material on the heap |
| `EdECPoint` | Edwards point | `BigInteger y` + `boolean xOdd` | **Not** traditional EC's `java.security.spec.ECPoint` |
| `NamedParameterSpec` | Parameter/curve domain name | `ED25519` / `ED448` | Selects the right curve when creating and reading specs |
| `X509EncodedKeySpec` | Spec holding **SubjectPublicKeyInfo DER** public key bytes | `byte[]` | Not a full X.509 certificate |
| `PKCS8EncodedKeySpec` | Spec holding **PKCS#8** private key bytes | `byte[]` | Not inherently encrypted or password-protected |

The `EdECPublicKey`/`EdECPrivateKey` types **differ** from `ECPublicKey`/`ECPrivateKey` for traditional Weierstrass curves; `XECPrivateKey`/`XECPublicKey` serve **X25519/X448 key agreement**, not EdDSA. Never use `ECPrivateKeySpec` or `XECPublicKeySpec` for an Ed25519 signing key just because the names all contain "EC."

### Key Objects and KeySpecs Differ

A `KeySpec` is a **key data description**, used when constructing/importing/exporting/converting. `PublicKey` and `PrivateKey` are the **key objects** required by `Signature.initVerify` or `Signature.initSign`. You cannot pass an `EdECPrivateKeySpec` directly into `Signature.initSign` as though it were a `PrivateKey`: call `KeyFactory.generatePrivate(privateSpec)` first.

Similarly, `EdECPublicKeySpec` does not hold a signature and `EdECPoint` is not a complete `PublicKey`. A point is meaningful only when paired with the right curve parameters, validated by the provider, and turned into a key object.

## 4. First Path: X.509/SPKI and PKCS#8

This is typically the convenient option when **storing or transmitting keys in a standardized structure**.

```java
// Illustrative inside a method with KeyPair pair and throws GeneralSecurityException.
KeyFactory factory = KeyFactory.getInstance("EdDSA");

byte[] publicDer = pair.getPublic().getEncoded();
byte[] privateDer = pair.getPrivate().getEncoded();

PublicKey restoredPublic = factory.generatePublic(
        new X509EncodedKeySpec(publicDer));
PrivateKey restoredPrivate = factory.generatePrivate(
        new PKCS8EncodedKeySpec(privateDer));
```

This snippet is **illustrative**, not a standalone program. It assumes the keys are exportable via `getEncoded()`; with HSMs or keystores protecting private keys, `privateDer` may be `null` and non-exportable. Production code must check for that case instead of invoking constructors with `null`.

In the complete demo below, you can follow the symmetric API path instead:

```java
X509EncodedKeySpec publicSpec =
        factory.getKeySpec(pair.getPublic(), X509EncodedKeySpec.class);
PKCS8EncodedKeySpec privateSpec =
        factory.getKeySpec(pair.getPrivate(), PKCS8EncodedKeySpec.class);

PublicKey publicKey = factory.generatePublic(publicSpec);
PrivateKey privateKey = factory.generatePrivate(privateSpec);
```

This second approach shows how `getKeySpec` can request an **encoded format** without calling `getEncoded()` manually. Both paths require the provider to permit exporting that spec.

### Why Do X.509/PKCS#8 Sizes Not Equal Raw Key Sizes?

RFC 8410 defines **algorithm identifiers (OIDs)** for Ed25519/Ed448 in X.509 key structures:

- Ed25519: **1.3.101.112**.
- Ed448: **1.3.101.113**.

In a `SubjectPublicKeyInfo` structure, alongside the raw public key there is algorithm metadata; `PKCS#8` also includes an algorithm descriptor and wrapper structure around the private key. Therefore `publicDer.length` **is not always 32 or 57**, and `privateDer.length` **is not simply 32 or 57**.

In RFC 8410, the corresponding `AlgorithmIdentifier` entries must have **parameters absent**; never insert ASN.1 `NULL` when building DER manually. Do not hand-craft ASN.1 structures by concatenating bytes when reputable library/provider APIs can handle them.

**PEM is merely a text packaging/armoring** of a compatible DER structure using headers/footers and Base64. `X509EncodedKeySpec` / `PKCS8EncodedKeySpec` take **decoded bytes**, not raw PEM strings with headers/footers. `X509EncodedKeySpec` is **not** how you parse a `-----BEGIN CERTIFICATE-----` certificate; certificates use `CertificateFactory` and separate trust verification steps.

## 5. Second Path: EdECPublicKeySpec and EdECPrivateKeySpec

Transparent EdEC specs describe key structure in Edwards terms, typically fitting when your code already has a **curve and public point**, or **private material** in a form accepted by the provider.

### 5.1. Public: Parameters and `EdECPoint`

```java
// Illustrative inside a method with KeyFactory factory and PublicKey pub.
EdECPublicKeySpec spec =
        factory.getKeySpec(pub, EdECPublicKeySpec.class);

NamedParameterSpec curve = spec.getParams();
EdECPoint point = spec.getPoint();
boolean oddX = point.isXOdd();
java.math.BigInteger y = point.getY();

PublicKey reconstructed = factory.generatePublic(
        new EdECPublicKeySpec(curve, new EdECPoint(oddX, y)));
```

This snippet is not standalone: `factory` and `pub` must already exist, along with appropriate `java.security.spec.*`/`java.security.*` imports. There is no need to compute `x` from `y` in the illustrative code: `EdECPoint` holds **the `y` coordinate as a `BigInteger` and a bit indicating whether `x` is odd or even**.

Why not use `java.security.spec.ECPoint(x, y)`? Because that is the point representation for the **traditional EC** model, whereas `EdECPoint` is designed per RFC 8032's representation for Edwards curves. Using the wrong point/spec type can cause the provider to reject it or fail to describe the same key.

**Data range warning:** the `EdECPoint(boolean, BigInteger)` constructor describes data, not a promise that every `y` is a valid point. The Javadoc notes that providers may reject `y` outside the field range `[0, p)` and may perform additional curve and algorithm point checks. When importing keys from external sources, treat point/curve as **untrusted** data and let the factory/provider perform validation.

### 5.2. Private: Parameters and Key Material Bytes

```java
// Illustrative inside a method with KeyFactory factory and PrivateKey priv.
EdECPrivateKeySpec spec =
        factory.getKeySpec(priv, EdECPrivateKeySpec.class);
byte[] secretCopy = spec.getBytes();
NamedParameterSpec curve = spec.getParams();
PrivateKey reconstructed = factory.generatePrivate(
        new EdECPrivateKeySpec(curve, secretCopy));
```

`EdECPrivateKeySpec` holds **private key material bytes**, not a public point. For standard Ed25519/Ed448 keys per RFC 8032, the raw private key/seed is **32/57 bytes** long; the demo code verifies this with SunEC.

`EdECPrivateKeySpec` copies `byte[]` upon construction and `getBytes()` returns a **fresh copy**. That is a safeguard against accidental array mutation, **not** encryption of private key material. Calling `getKeySpec(privateKey, EdECPrivateKeySpec.class)` actively requests **exporting secret material onto the heap**; avoid doing so if you only need to sign with a protected `PrivateKey`.

An `EdECPrivateKey` also has `getBytes(): Optional<byte[]>`. `Optional.empty()` means the implementation **is unwilling to provide private key bytes**; do not interpret it as an empty key, invalid key, or alternate encoding. `KeyFactory` may likewise refuse to supply a private spec even though the object is still permitted for signing.

### 5.3. Raw Bytes of a Public Point Are NOT BigInteger.toByteArray()

RFC 8032 uses a compressed point form (encoded Edwards point) where `y`'s bytes are arranged in **little-endian**, while storing the parity bit of `x` in a designated bit. `EdECPoint`, by contrast, uses `BigInteger y` and `boolean xOdd`. In Java, `BigInteger.toByteArray()` outputs **big-endian, two's complement, potentially with a sign byte**.

Therefore:

- Do not pass `point.getY().toByteArray()` directly as a **raw RFC 8032 public key**.
- Do not concatenate arbitrary bytes and treat them as `X509EncodedKeySpec`: DER SubjectPublicKeyInfo contains ASN.1 metadata as well.
- Do not construct an `EdECPublicKeySpec` solely from `byte[] rawPublic` without properly decoding the curve, length, byte order, and parity bit.
- When interoperating with non-Java applications, use **RFC 8410 SPKI/X.509 DER** if the protocol permits, or use a thoroughly vetted RFC 8032 decoder for raw public keys.

**Raw key sizes:** Ed25519: 32-byte public, 32-byte private seed. Ed448: 57-byte public, 57-byte private seed. Corresponding **signature sizes**: 64 and 114 bytes. These are raw format sizes, not DER/PEM sizes.

## 6. Core KeyFactory APIs and Provider Boundaries

```java
KeyFactory factory = KeyFactory.getInstance("EdDSA");
```

Methods and meanings:

| API | Conversion Direction | Notes |
|---|---|---|
| `generatePublic(KeySpec)` | `KeySpec` → `PublicKey` | For EdEC, typically accepts `EdECPublicKeySpec` or `X509EncodedKeySpec` when supported by provider |
| `generatePrivate(KeySpec)` | `KeySpec` → `PrivateKey` | For EdEC, typically accepts `EdECPrivateKeySpec` or `PKCS8EncodedKeySpec` when permitted |
| `getKeySpec(Key, Class<T>)` | `Key` → `T extends KeySpec` | Selects **which spec type to extract**; may be rejected due to incompatible key/spec/provider |
| `translateKey(Key)` | `Key` from another provider/source → `Key` represented by factory | Succeeds only if input key can be processed; does not bypass non-exportable key protections |
| `getInstance(String)` | Selects `KeyFactory` by algorithm | `"EdDSA"`, or provider-supported variants |
| `getProvider()` | Identifies the selected provider | Useful for diagnosing compatibility or satisfying specific provider policies |

**Exceptions to know:**

- `NoSuchAlgorithmException`: no `KeyFactory` under the requested name in available providers.
- `InvalidKeySpecException`: wrong spec type, invalid spec, or cannot convert to key; can also occur in `getKeySpec` with non-exportable keys.
- `InvalidKeyException`: `translateKey` rejects an unprocessable source key.
- `InvalidAlgorithmParameterException`: unsuitable parameter/curve in `KeyPairGenerator.initialize` (not a typical `KeyFactory.getKeySpec` exception).
- `InvalidKeyException` in `Signature.initSign/initVerify`: key object incompatible with signature algorithm/provider.

Do not catch every error and **silently switch Ed448 to Ed25519**, or use another key, as that breaks the protocol's algorithm policy. If the provider lacks support, report a clear configuration error.

### `getKeySpec` Is Not an Arbitrary Conversion Between Algorithms

`EdEC` uses Ed25519/Ed448 for EdDSA. **X25519/X448** belong to the XEC family for key exchange (XDH). Name similarity does not make them signing key pairs usable with `KeyFactory("EdDSA")`. Nor can you use `EdECPrivateKeySpec(ED448, bytesEd25519)` to "upgrade key security"; the curve must match the original key material.

**Spec conversion** re-represents a compatible key; **it does not change the algorithm, change the nature of the private key, or generate a key with higher entropy**.

## 7. Complete Java Example: Two Conversion Paths, Two Curves

The example below runs on **Java 17+**, using EdEC APIs available since Java 15. It is a standalone compilable/runnable program with **no external library dependencies** on common Oracle/OpenJDK builds containing the SunEC provider. If an environment uses an HSM, FIPS mode, or minimal JDK, exporting private keys may be forbidden; in that case the example will not run as-is because it intentionally demonstrates spec export operations.

File: **`EdECKeySpecDemo.java`** (save as UTF-8).

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.KeyFactory;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.PrivateKey;
import java.security.PublicKey;
import java.security.Signature;
import java.security.interfaces.EdECPublicKey;
import java.security.spec.EdECPoint;
import java.security.spec.EdECPrivateKeySpec;
import java.security.spec.EdECPublicKeySpec;
import java.security.spec.NamedParameterSpec;
import java.security.spec.PKCS8EncodedKeySpec;
import java.security.spec.X509EncodedKeySpec;
import java.util.Arrays;

public class EdECKeySpecDemo {
    private static byte[] sign(String algorithm, PrivateKey key, byte[] message)
            throws GeneralSecurityException {
        Signature s = Signature.getInstance(algorithm);
        s.initSign(key);
        s.update(message);
        return s.sign();
    }

    private static boolean verify(String algorithm, PublicKey key,
            byte[] message, byte[] signature) throws GeneralSecurityException {
        Signature s = Signature.getInstance(algorithm);
        s.initVerify(key);
        s.update(message);
        return s.verify(signature);
    }

    private static void check(String algorithm, NamedParameterSpec curve)
            throws GeneralSecurityException {
        KeyPairGenerator generator = KeyPairGenerator.getInstance("EdDSA");
        generator.initialize(curve);
        KeyPair original = generator.generateKeyPair();
        KeyFactory factory = KeyFactory.getInstance("EdDSA");

        X509EncodedKeySpec x509 = factory.getKeySpec(
                original.getPublic(), X509EncodedKeySpec.class);
        PKCS8EncodedKeySpec pkcs8 = factory.getKeySpec(
                original.getPrivate(), PKCS8EncodedKeySpec.class);
        PublicKey derPublic = factory.generatePublic(x509);
        PrivateKey derPrivate = factory.generatePrivate(pkcs8);

        EdECPublicKeySpec publicSpec = factory.getKeySpec(
                original.getPublic(), EdECPublicKeySpec.class);
        EdECPrivateKeySpec privateSpec = factory.getKeySpec(
                original.getPrivate(), EdECPrivateKeySpec.class);
        PublicKey specPublic = factory.generatePublic(publicSpec);
        PrivateKey specPrivate = factory.generatePrivate(privateSpec);

        EdECPoint point = publicSpec.getPoint();
        EdECPublicKeySpec manualPublic = new EdECPublicKeySpec(
                curve, new EdECPoint(point.isXOdd(), point.getY()));
        EdECPrivateKeySpec manualPrivate = new EdECPrivateKeySpec(
                curve, privateSpec.getBytes());
        PublicKey reconstructedPublic = factory.generatePublic(manualPublic);
        PrivateKey reconstructedPrivate = factory.generatePrivate(manualPrivate);

        byte[] message = "Order: 42".getBytes(StandardCharsets.UTF_8);
        byte[] tampered = "Order: 43".getBytes(StandardCharsets.UTF_8);
        byte[] signature = sign(algorithm, original.getPrivate(), message);

        byte[] firstCopy = privateSpec.getBytes();
        byte[] secondCopy = privateSpec.getBytes();
        boolean defensiveCopies = firstCopy != secondCopy
                && Arrays.equals(firstCopy, secondCopy);
        Arrays.fill(firstCopy, (byte) 0);
        defensiveCopies &= Arrays.equals(secondCopy, privateSpec.getBytes());
        Arrays.fill(secondCopy, (byte) 0);

        EdECPoint restoredPoint = ((EdECPublicKey) specPublic).getPoint();
        boolean samePoint = point.isXOdd() == restoredPoint.isXOdd()
                && point.getY().equals(restoredPoint.getY());

        System.out.println(algorithm + ": curve=" + publicSpec.getParams().getName());
        System.out.println(algorithm + ": privateBytes=" + privateSpec.getBytes().length);
        System.out.println(algorithm + ": formats="
                + original.getPublic().getFormat() + "/"
                + original.getPrivate().getFormat());
        System.out.println(algorithm + ": derRoundTrip="
                + verify(algorithm, derPublic, message, sign(algorithm, derPrivate, message)));
        System.out.println(algorithm + ": specRoundTrip="
                + verify(algorithm, specPublic, message, sign(algorithm, specPrivate, message)));
        System.out.println(algorithm + ": manualRoundTrip="
                + verify(algorithm, reconstructedPublic, message,
                        sign(algorithm, reconstructedPrivate, message)));
        System.out.println(algorithm + ": pointPreserved=" + samePoint);
        System.out.println(algorithm + ": deterministic="
                + Arrays.equals(signature, sign(algorithm, specPrivate, message)));
        System.out.println(algorithm + ": changedMessage="
                + verify(algorithm, original.getPublic(), tampered, signature));
        System.out.println(algorithm + ": defensiveCopy=" + defensiveCopies);
        System.out.println(algorithm + ": signatureBytes=" + signature.length);
    }

    public static void main(String[] args) throws GeneralSecurityException {
        check("Ed25519", NamedParameterSpec.ED25519);
        check("Ed448", NamedParameterSpec.ED448);
    }
}
```

Compile and run from the directory containing the file:

```bash
javac --release 17 -encoding UTF-8 EdECKeySpecDemo.java
java -cp . EdECKeySpecDemo
```

**Exact tested stdout** (without printing random key/signature bytes):

```text
Ed25519: curve=Ed25519
Ed25519: privateBytes=32
Ed25519: formats=X.509/PKCS#8
Ed25519: derRoundTrip=true
Ed25519: specRoundTrip=true
Ed25519: manualRoundTrip=true
Ed25519: pointPreserved=true
Ed25519: deterministic=true
Ed25519: changedMessage=false
Ed25519: defensiveCopy=true
Ed25519: signatureBytes=64
Ed448: curve=Ed448
Ed448: privateBytes=57
Ed448: formats=X.509/PKCS#8
Ed448: derRoundTrip=true
Ed448: specRoundTrip=true
Ed448: manualRoundTrip=true
Ed448: pointPreserved=true
Ed448: deterministic=true
Ed448: changedMessage=false
Ed448: defensiveCopy=true
Ed448: signatureBytes=114
```

### Analysis by Output Group

**`curve=...` and `privateBytes=...`:** the specs carry the `NamedParameterSpec` for the right curve, and raw Ed25519/Ed448 private bytes have lengths 32/57 in the SunEC example. Do not infer that `pair.getPrivate().getEncoded()` has the exact same length; the latter is PKCS#8.

**`formats=X.509/PKCS#8`:** the example's provider allows encoding keys; these values are returned by `getFormat()`. With a non-exportable private key, `getFormat()` or `getEncoded()` may be `null`, and `getKeySpec(PrivateKey, PKCS8EncodedKeySpec.class)` may fail.

**`derRoundTrip=true`:** keys from `X509EncodedKeySpec` and `PKCS8EncodedKeySpec` can properly sign/verify the message.

**`specRoundTrip=true`:** converting to **transparent EdEC specs** and reconstructing the keys preserves the public/private relationship required to verify signatures.

**`manualRoundTrip=true`:** manually building spec objects from **curve + public point** or **curve + copied private bytes** also reconstructs a key pair with equivalent behavior. This is only reconstruction from **known-valid material**, not independent generation of new keys.

**`pointPreserved=true`:** comparing `y` and `x` parity shows that point data in the spec is preserved when reconstructing the public key. Do not print `y` as an expected output because each run produces a different key pair.

**`deterministic=true`:** pure Ed25519/Ed448 signing the same message with the same private material produces identical signatures; this is not evidence that signature bytes stay constant across **different key generations**. EdDSA variants with context/prehash modes must be aligned separately if used.

**`changedMessage=false`:** changing even `42` to `43` invalidates the old message's signature. What gets signed is **UTF-8 bytes**, not the semantic meaning of the string.

**`defensiveCopy=true`:** `EdECPrivateKeySpec.getBytes()` returns distinct arrays and modifying one array does not alter the spec's underlying contents. **This does not mean private data was erased from memory:** `privateSpec`, key objects, and other arrays still hold secret material. `Arrays.fill` only shortens the lifetime of **copies we directly control**, without guaranteeing every copy on the heap/JIT has been wiped.

**`signatureBytes=64/114`:** pure Ed25519 signatures are 64 bytes and Ed448 signatures are 114 bytes; these numbers are independent of `PKCS#8` sizes and are not public key bytes.

## 8. `getKeySpec` vs. Direct Operations on EdECKey

If a key object supports the EdEC interfaces, you can inspect specialized fields directly:

```java
// Illustrative when pair is a KeyPair supported by an EdDSA provider:
java.security.interfaces.EdECPublicKey pub =
        (java.security.interfaces.EdECPublicKey) pair.getPublic();
java.security.spec.EdECPoint point = pub.getPoint();

java.security.interfaces.EdECPrivateKey priv =
        (java.security.interfaces.EdECPrivateKey) pair.getPrivate();
java.util.Optional<byte[]> maybeSecret = priv.getBytes();
```

This often helps inspect EdEC structures directly, yet **there is no guarantee every provider** returns key objects implementing those Java interfaces, especially hardware/remote HSMs. Also, never call `maybeSecret.get()` when the `Optional` is empty.

`KeyFactory.getKeySpec` is advantageous when you need **a chosen spec format** or want to transfer to a provider understanding that specification. If the provider disallows exporting secrets, call `Signature.initSign(privateKey)` directly through a supporting provider rather than trying to "bypass" protections via reflection, `getEncoded()`, `getBytes()`, or arbitrarily switching providers.

`KeyFactory.translateKey(key)` is the appropriate API when you have a `Key` from one source/provider and want an equivalent object for the target factory's provider **if supported**. It can throw `InvalidKeyException`, and will not turn a non-exportable key into one exposing private bytes. When interoperability matters, test on the exact provider and key types used in the real environment.

## 9. Converting Specs When Receiving External Data

### 9.1. Receiving a Public Key as SPKI DER

An API receiving SPKI-formatted public key data can do:

```java
// Illustrative snippet inside a method with byte[] spkiDer and throws GeneralSecurityException.
KeyFactory factory = KeyFactory.getInstance("EdDSA");
PublicKey publicKey = factory.generatePublic(
        new X509EncodedKeySpec(spkiDer));
```

Afterwards, bind algorithm/curve per protocol policy and call `Signature.initVerify` with the right key. `KeyFactory` only parses and creates a key object; **it does not authenticate who owns the key**. Public keys must come from certificates/registries/sources whose identity is verified per the application's trust mechanism.

If receiving an **X.509 certificate**, do not pass the entire certificate DER into `X509EncodedKeySpec`. Use `CertificateFactory` to parse the certificate and perform **trust-chain/usage-permission validation** per system contract; the public key obtained from the certificate is the key object to pass to `Signature.initVerify`.

### 9.2. Receiving a Private Key as PKCS#8 DER

```java
// Illustrative snippet inside a method with byte[] pkcs8Der and throws GeneralSecurityException.
KeyFactory factory = KeyFactory.getInstance("EdDSA");
PrivateKey privateKey = factory.generatePrivate(
        new PKCS8EncodedKeySpec(pkcs8Der));
```

The code above assumes `pkcs8Der` has been authorized/decrypted and stored safely. `PKCS8EncodedKeySpec` accepts an **unencrypted private key structure in the appropriate format**; it does not decrypt password-protected encrypted PEM/encrypted PKCS#8. Never store raw `pkcs8Der` or private keys in logs, crash reports, or telemetry.

### 9.3. Receiving a Point or Raw Private Seed from a Custom Protocol

If the protocol sends **`NamedParameterSpec` + `EdECPoint`** already decoded properly, you can use `new EdECPublicKeySpec(params, point)` and `generatePublic`. If the protocol sends **`NamedParameterSpec` + private bytes** in the exact form understood by the EdEC provider, use `EdECPrivateKeySpec` and `generatePrivate`.

Do not mix **curves** or guess curves solely from byte length: byte lengths overlap and formats differ across raw keys/DER/PEM. A spec marked Ed25519 built from raw Ed448 private bytes is invalid; if the provider rejects it, report an error rather than falling back.

**Note:** not every 32/57-byte array forms a valid public key; public points must be decoded properly (little-endian `y`, parity of `x`) and validated against the curve. Avoid writing custom key parsers unless required by the protocol with standard test vectors.

## 10. Format/Curve Must Match Across Signing and Verification

The task does not end when `generatePublic` returns an object without throwing. **Semantic preservation** must be verified via behavior:

- You can create a signature with `Signature.getInstance("Ed25519")` on the converted **Ed25519 private key**.
- You can verify with the converted **Ed25519 public key**.
- Altered data must cause `verify` to return false (or throw a clear error on invalid signature input).
- For Ed448, use **Ed448 on both sides** along with matching mode/context if specified by the protocol.
- If JCA providers differ between sender and receiver, both sides must align on **key format, curve name, signature algorithm, message bytes, and prehash/context**.

**Ed25519 ≠ Ed448** and **EdDSA ≠ XDH**. Never use an arbitrary string value from an untrusted payload to decide the entire algorithm without an allowlist: you must guard against wrong key types, downgrades, or algorithm confusion.

### EdDSA Algorithms and Context/Prehash

RFC 8032 defines pure/context/prehash variants; `EdDSAParameterSpec` in Java supports the relevant parameters. Converting a **key specification** does not automatically switch signature modes; using the same curve can still fail verification if signer and verifier select **different modes/contexts**.

If using pure Ed25519/Ed448 as in the example, do not manually hash the message with `MessageDigest` and treat it as **Ed25519ph/Ed448ph**: prehash mode has specific RFC semantics, not just signing an arbitrary digest.

## 11. Common Errors and How to Diagnose Them

| Observed Issue | Likely Cause | Resolution |
|---|---|---|
| `NoSuchAlgorithmException` on `KeyFactory.getInstance("EdDSA")` | Runtime has no supporting provider | Check JDK/provider/jlink image/HSM and allowed algorithms; do not switch to another algorithm automatically |
| `InvalidKeySpecException` in `generatePublic` | Public spec wrong format or invalid point/curve | Check DER SPKI, OID, and `EdECPoint` per RFC 8032; do not decode in big-endian |
| `InvalidKeySpecException` in `generatePrivate` | Private spec/PKCS#8 wrong, invalid, or rejected by provider | Check spec type, curve, byte encoding, and key import permissions |
| `InvalidKeySpecException` in `getKeySpec` | Provider cannot export requested spec or key is incompatible | Try another spec **if permitted**; prefer signing in-provider over private export |
| `EdECPrivateKey.getBytes()` returns `Optional.empty()` | Implementation does not expose private bytes | Handle non-exportable path; never call `get()` unchecked |
| `getEncoded()` or `getFormat()` is `null` | Key object has no primary exportable encoding | Do not assume PKCS#8 is always available; design APIs around key handles/providers |
| `ClassCastException` casting to `EdECPrivateKey` | Key object does not implement that interface | Use `PrivateKey`/provider APIs or appropriate `KeyFactory` path; no unconditional casts |
| `InvalidKeyException` in `translateKey` | Provider cannot process source key | Check interoperability between both providers and key exportability |
| `Signature.initSign` reports invalid key | Using private key with wrong curve/algorithm/provider | Enforce `Ed25519` or `Ed448` per policy |
| Signature fails to verify despite error-free conversion | Wrong key pair, message bytes, mode/context, or swapped public key | Confirm exact bytes, key ID, algorithm, and signed payload |
| Public key is 44 bytes instead of 32 | Holding **SPKI DER** (e.g. Ed25519), not raw public | Distinguish `X509EncodedKeySpec` from `EdECPublicKeySpec` and RFC 8032 |
| Private key is 48 bytes instead of 32 | Holding **PKCS#8 DER** (e.g. Ed25519), not private seed | Do not compare DER sizes against raw seeds |
| `BigInteger.toByteArray()` breaks verification | Big-endian/two's complement differs from little-endian raw Edwards encoding | Use a vetted RFC 8032 parser/encoder or SPKI DER |
| `InvalidAlgorithmParameterException` during key generation | Named parameter incompatible with generator/provider | Use `NamedParameterSpec.ED25519/ED448` and a supporting provider |
| `getKeySpec(..., EdECPrivateKeySpec.class)` fails with HSM | Private key is protected against export | Sign using key handle; never attempt to bypass protection |

**Do not create a private spec from an "arbitrary" byte array just to test if it can sign.** A provider accepting a key object structure does not prove provenance/key ownership/business trust. Exceptions should be reported with context without exposing private key bytes.

## 12. Key Material Security and Lifecycle

### 12.1. When Should a Private Key Be Exported?

**Only when genuinely necessary** for an approved function (e.g., migrating keys between systems with equivalent protection policies). If the application only needs to sign, keeping `PrivateKey` as an object managed by KeyStore/HSM/KMS and invoking the provider's `Signature` is generally safer. Never export solely to convert into an `EdECPrivateKeySpec` and rebuild a key object for no reason.

### 12.2. Avoiding Key Material Pitfalls on the Heap

- Never log `privateSpec.getBytes()`, `privateKey.getEncoded()`, Base64 strings of private keys, or private key PEMs.
- Limit the lifetime of private byte arrays outside the provider; use `Arrays.fill(buffer, (byte) 0)` after finishing if you actively created a copy array, while understanding **the JVM may still retain other copies**. It is not an absolute secret-erasure guarantee.
- `EdECPrivateKeySpec` copies data to protect against mutation, not to eliminate all copies; every `getBytes()` call creates another secret-containing byte array.
- `PKCS8EncodedKeySpec` is a **container**, not synonymous with the private key being encrypted at rest. If storage is required, apply proper format/encryption/access control and rotation procedures.
- Public keys are not secrets, yet their **origin must be authenticated**. An attacker swapping a public key in the verification store can make the system accept the attacker's signatures.

### 12.3. Provider Selection and Policy Compliance

Do not simply check the name `"EdDSA"` and claim the environment meets FIPS/compliance or HSM requirements. You must identify the **approved provider/module**, permitted algorithms/lengths/modes, key lifecycle, export/import permissions, and interoperability in the **actual deployment environment**.

A provider may support Ed25519 without supporting Ed448, or support signing via a key handle while disallowing raw private spec export. That reflects **permission design and provider capabilities**, not a reason to weaken secret protection.

## 13. Functional and Compatibility Testing

Pre-release checklist:

1. **Key generation** for the right `ED25519` and/or `ED448` curve; ensure provider support.
2. **DER round-trip**: `KeyFactory.getKeySpec` / `generatePublic` / `generatePrivate` using `X509EncodedKeySpec` and `PKCS8EncodedKeySpec` when exportable.
3. **Transparent round-trip**: `EdECPublicKeySpec` and `EdECPrivateKeySpec` from provider-generated keys.
4. **Curve metadata**: `getParams().getName()` matches the curve without silent fallbacks.
5. **Public point**: `y` and `isXOdd()` remain intact after conversion; do not rely on a point's `toString()`.
6. **Signatures**: sign with the converted private key, verify with the corresponding public key; altering a message byte → invalid.
7. **Key formats**: distinguish raw 32/57 bytes from SPKI/PKCS#8; test cross-provider/protocol import/export if applicable.
8. **Errors**: test wrong spec recognition, wrong curve, invalid input bytes, non-exportable keys, and provider errors.
9. **Security**: never log private bytes; maintain protection/rotation policies and trusted public key distribution.
10. **Environment compatibility**: CI against the real JDK/provider; test HSM/keystore and protocol versions; never rely solely on one developer machine.

When testing invalid key import failures, do not hardcode "must throw exception type X at exact moment Y" across all providers: some providers validate points inside `generatePublic`, while others may validate later. The invariant to enforce is that **invalid keys are never accepted to verify/sign under the wrong contract**, and errors are handled safely.

## 14. Quick Selection Rules

| What you have | What you want | Use |
|---|---|---|
| `X509EncodedKeySpec` with valid SPKI DER | `PublicKey` to verify | `KeyFactory("EdDSA").generatePublic(spec)` |
| `PKCS8EncodedKeySpec` with valid/importable private DER | `PrivateKey` to sign | `KeyFactory("EdDSA").generatePrivate(spec)` |
| Exportable `PublicKey` | Public spec by curve/point | `getKeySpec(key, EdECPublicKeySpec.class)` |
| `PrivateKey` permitting material export | Private spec by curve/bytes | `getKeySpec(key, EdECPrivateKeySpec.class)` |
| `PublicKey` to store/transmit in standard DER | `X509EncodedKeySpec` | `getKeySpec(key, X509EncodedKeySpec.class)` |
| **Exportable** `PrivateKey` authorized by business for storage/transfer | `PKCS8EncodedKeySpec` | `getKeySpec(key, PKCS8EncodedKeySpec.class)` + secret protection |
| Properly parsed/validated `EdECPoint` and `NamedParameterSpec` | Public key object | `new EdECPublicKeySpec(params, point)` then `generatePublic` |
| Private material bytes and right curve, authorized for import | Private key object | `new EdECPrivateKeySpec(params, bytes)` then `generatePrivate` |
| Key from another provider | Key in target factory provider | `translateKey(key)` **if accepted by provider** |
| Private key living only in HSM/keystore | Create signature | **Do not export**; use `Signature.initSign(privateKey)` via appropriate provider |

**Conclusion:** `KeyFactory` is the bridge between **JCA key objects** and **compatible KeySpec representations**, not an arbitrary cryptographic conversion. With EdEC, always carry the right `NamedParameterSpec`, distinguish `EdECPoint`/`EdECPrivateKeySpec` from X.509/PKCS#8, and re-test **signing/verifying behavior** after conversion. When touching private material, **whether export is permitted** matters just as much as whether the API compiles.

### Valid Official Documentation

- [Oracle Java SE 26 — `KeyFactory`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/security/KeyFactory.html).
- [Oracle Java SE 26 — `EdECPublicKeySpec`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/security/spec/EdECPublicKeySpec.html), [`EdECPrivateKeySpec`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/security/spec/EdECPrivateKeySpec.html), [`EdECPoint`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/security/spec/EdECPoint.html).
- [Oracle Java SE 26 — `EdECPublicKey`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/security/interfaces/EdECPublicKey.html), [`EdECPrivateKey`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/security/interfaces/EdECPrivateKey.html).
- [Oracle Java SE 26 — `X509EncodedKeySpec`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/security/spec/X509EncodedKeySpec.html), [`PKCS8EncodedKeySpec`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/security/spec/PKCS8EncodedKeySpec.html).
- [RFC 8032 — Edwards-Curve Digital Signature Algorithm](https://www.rfc-editor.org/rfc/rfc8032.html); [RFC 8410 — Algorithm Identifiers for Ed25519, Ed448, X25519, and X448](https://www.rfc-editor.org/rfc/rfc8410.html).
- [JEP 339 — EdDSA](https://openjdk.org/jeps/339): feature introduced in Java 15 and still supported today.