# EdECPublicKey, EdECPrivateKey, and Key Representations (Java 15+)

## Objectives

Understand how Java represents **EdDSA public and private keys** using the two interfaces **java.security.interfaces.EdECPublicKey** and **EdECPrivateKey**, why these two interfaces differ from ECPublicKey/ECPrivateKey and XECKey, and when to use **EdECPoint**, **EdECPublicKeySpec**, **EdECPrivateKeySpec**, **X509EncodedKeySpec**, or **PKCS8EncodedKeySpec**.

After this lesson, you will be able to:

- Generate Ed25519/Ed448 key pairs with **KeyPairGenerator**.
- Access **NamedParameterSpec**, **EdECPoint**, and the private key's **Optional<byte[]>** without accidentally printing secrets.
- Distinguish **key component representations (key material)** from **key packaging/exchange formats (key encoding)**.
- Reconstruct keys from **KeyFactory** and verify them with EdDSA signatures.
- Recognize the risks when handling private key byte[] arrays, non-exportable keys, and mismatches between EdDSA and ECDSA/X25519.

These EdEC APIs have been available since **Java 15** and remain supported in **Java 17 and later**. Exercises compile with **--release 17** and do not use deprecated APIs.

## 1. What Are EdEC Keys?

**EdDSA** (Edwards-curve Digital Signature Algorithm) is a family of **digital signature** algorithms standardized in **RFC 8032**. Two common EdDSA options are:

| Algorithm | Curve / Parameter | Typical Purpose | Java Key Interfaces |
| --- | --- | --- | --- |
| **Ed25519** | **NamedParameterSpec.ED25519** | Signing and verifying signatures | EdECPublicKey / EdECPrivateKey |
| **Ed448** | **NamedParameterSpec.ED448** | Signing and verifying signatures | EdECPublicKey / EdECPrivateKey |

In Java, generate keys with **KeyPairGenerator.getInstance("Ed25519")** or **getInstance("Ed448")**; use **Signature.getInstance(...)** to sign and verify.

**Distinguishing the three key interface families**:

- **EdECPublicKey / EdECPrivateKey**: **EdDSA** keys per RFC 8032, used with Ed25519 and Ed448 signatures.
- **ECPublicKey / ECPrivateKey**: elliptic curve keys for **ECDSA**-style algorithms and various other EC applications, using **ECPoint** and **ECParameterSpec**; they do not share the same representation as EdEC.
- **XECPublicKey / XECPrivateKey**: keys for RFC 7748 algorithms like **X25519/X448**, used primarily for **key agreement**; not EdDSA. The similar numbers 25519/448 in their names do **not** make keys interchangeable between the two families.

An Ed25519 key **must not be used as an X25519 key** simply by changing the algorithm name, casting interfaces, or swapping the string "Ed25519" for "X25519". They have different key generation rules, representations, and purposes.

## 2. EdEC Interfaces in Java

### 2.1. EdECKey: Parameter Information

**java.security.interfaces.EdECKey** is the common interface for EdECPublicKey and EdECPrivateKey. The key point is:

~~~java
NamedParameterSpec params = publicKey.getParams();
String curve = params.getName();
~~~

This is an **illustrative** snippet inside a method that has a variable `publicKey` of type `EdECPublicKey`. **NamedParameterSpec** holds the name of the parameter set used, such as "Ed25519" or "Ed448". In real programs, do not guess the curve solely from encoded byte length, because formats may contain headers or algorithm metadata.

**NamedParameterSpec.ED25519** and **NamedParameterSpec.ED448** are convenient parameter objects. When you need to inspect the name to select a processing path, use **getParams().getName()** provided the provider returns appropriate parameters; do not rely solely on a name from an untrusted file or property.

### 2.2. EdECPublicKey: The Public Key Is an EdECPoint

Core API:

~~~java
EdECPoint point = publicKey.getPoint();
BigInteger y = point.getY();
boolean xOdd = point.isXOdd();
~~~

The snippet above is illustrative inside a method that already has `publicKey` and imports `java.math.BigInteger`, `java.security.spec.EdECPoint`. An EdDSA public key is represented as **a point on an Edwards curve**.

**EdECPoint** does not use affine x/y coordinate pairs like ECDSA's **java.security.spec.ECPoint**. To describe an EdEC point per RFC 8032, Java stores:

- **y**: the y-coordinate as a **BigInteger** representing a finite-field element, which must match the curve parameters.
- **xOdd**: a boolean indicating the **odd/even parity of the x-coordinate**; this information disambiguates the corresponding point choice.

In RFC 8032 compressed point representation, information about y and the sign/parity bit of x is encoded according to the curve's rules. This is **not** an arbitrary concatenation of two strings or two byte[] arrays.

**Validity warning:** calling **new EdECPoint(xOdd, y)** only creates an object carrying point data; it does not mean every BigInteger y is a valid public point. The key provider or signature verifier may reject values outside the field or incompatible with the algorithm. Always use **KeyFactory** and a trusted provider for validation.

### 2.3. EdECPrivateKey: The Private Key Is a Bit String

Core API:

~~~java
Optional<byte[]> maybeSecret = privateKey.getBytes();
~~~

This is an illustrative snippet inside a method that has a `privateKey` variable of type `EdECPrivateKey` and imports `java.util.Optional`.

According to the Java interface, an EdEC private key is represented as a **bit string** whose bit length is a multiple of 8, accessible as a `byte[]`. **getBytes()** returns **Optional<byte[]>**, not a `byte[]` guaranteed to have data:

- **Optional has a value:** the provider allows retrieving a copy of the bytes representing the private key.
- **Optional.empty():** the provider **is unwilling or unable to export** the private key value. This can happen with keys residing in hardware, security tokens, or export-restricted implementations.

You must handle `Optional` properly; do not blindly call **get()** or **orElseThrow()** in every flow without considering key policy. A non-exportable key can still support **Signature.initSign(privateKey)** through the appropriate provider.

**Do not log privateKey.getBytes(), convert secrets to Strings, or store them in plain text** just for debugging convenience. Those bytes are sensitive cryptographic material.

## 3. Two Representation Layers: Key Components and Standard Encoding

This is the most common source of confusion.

### Layer A — Representation by Algorithm Components

| Object/API | What does it contain? | Purpose |
| --- | --- | --- |
| **EdECPublicKey.getPoint()** | **EdECPoint(xOdd, y)** | Inspect public point components |
| **EdECPrivateKey.getBytes()** | **Optional<byte[]>** of the private-key bit string | Access private key material **if the provider permits** |
| **EdECPublicKeySpec(params, point)** | EdDSA parameters + public point | Construct a public key via KeyFactory |
| **EdECPrivateKeySpec(params, bytes)** | EdDSA parameters + private-key bit string | Construct a private key via KeyFactory |

With raw EdDSA representations per **RFC 8032**, public keys typically have length **32 bytes (Ed25519)** or **57 bytes (Ed448)**, and private-key seeds are **32 bytes (Ed25519)** or **57 bytes (Ed448)**. **Do not infer** that every `byte[]` returned by any Java method is the raw public-key bytes or seed in that protocol format. You must examine the **API type and format specification**, not just look at lengths.

### Layer B — Structured Encoding for Exchange/Storage

**java.security.Key** has these methods:

~~~java
String format = key.getFormat();
byte[] encoded = key.getEncoded();
~~~

This is an illustrative snippet inside a method that already has a `key` variable of type `Key`.

For EdEC keys belonging to typical software providers in the JDK:

- **Public key:** **getFormat() = "X.509"** and **getEncoded()** returns **DER SubjectPublicKeyInfo (SPKI)**; use **X509EncodedKeySpec** to read it back.
- **Private key:** **getFormat() = "PKCS#8"** and **getEncoded()** returns **DER PrivateKeyInfo/PKCS#8**; use **PKCS8EncodedKeySpec** to read it back.

**X.509** here is the public key format name used by JCA; it **does not mean** `getEncoded()` returns a full X.509 certificate. It is a **SubjectPublicKeyInfo** structure containing algorithm metadata and public key material.

**PKCS#8** is likewise a structure containing algorithm metadata and private key material; **getEncoded() does not automatically password-encrypt/protect the private key**. Do not store unprotected PKCS#8 `byte[]` in public locations.

Not every provider allows key export: **getFormat() may be null**, and **getEncoded() may be null** for opaque or hardware-backed keys. A non-exportable `Key` is not a "broken" key.

### Brief Comparison

| Data Source | Has algorithm header/metadata? | Should it be used directly as KeyFactory input? |
| --- | --- | --- |
| **getPoint()** | Not an SPKI file | Use with NamedParameterSpec in **EdECPublicKeySpec** |
| **EdECPrivateKey.getBytes()** | Private-key bit string, not PKCS#8 | Use with NamedParameterSpec in **EdECPrivateKeySpec**, if exportable |
| **Public key getEncoded()** | Has SPKI/X.509 structure | **X509EncodedKeySpec(encoded)** |
| **Private key getEncoded()** | Has PKCS#8 structure | **PKCS8EncodedKeySpec(encoded)** |

Typical bug: passing raw **EdECPrivateKey.getBytes()** into **PKCS8EncodedKeySpec**. That is the **wrong format** because PKCS#8 requires a DER structure with metadata, not just a private-key bit string.

Conversely, do not feed **public SPKI getEncoded()** directly into a custom parser expecting a 32/57-byte compressed public key; SPKI includes an outer ASN.1/DER wrapper.

## 4. Generating EdEC Keys with KeyPairGenerator

Core example:

~~~java
KeyPairGenerator generator = KeyPairGenerator.getInstance("Ed25519");
KeyPair pair = generator.generateKeyPair();

EdECPublicKey publicKey = (EdECPublicKey) pair.getPublic();
EdECPrivateKey privateKey = (EdECPrivateKey) pair.getPrivate();
~~~

The snippet above is illustrative inside a method handling **NoSuchAlgorithmException**, with corresponding imports from `java.security` and `java.security.interfaces`.

The **Ed25519** or **Ed448** algorithm is specified on `KeyPairGenerator`, so there is no need to call **initialize(256)** as sometimes written for RSA/ECDSA. Curve parameters are a **named parameter set**, not simply a key bit count.

You can use **KeyPairGenerator.getInstance("EdDSA")** and configure specific parameters with **NamedParameterSpec.ED25519 / ED448** on supporting providers, but when you want a simple, transparent example with minimal reliance on default choices, explicitly request **"Ed25519"** or **"Ed448"**.

Do not cast to an interface if the object returned by the provider does not implement it. In the case of a custom provider, you can use **KeyFactory** to convert to an appropriate key or simply use the generic **PublicKey/PrivateKey** interfaces according to the supported algorithm.

## 5. Reconstructing Keys from EdECPublicKeySpec and EdECPrivateKeySpec

### Public Key by Point

~~~java
EdECPublicKeySpec publicSpec =
        new EdECPublicKeySpec(publicKey.getParams(), publicKey.getPoint());
EdECPublicKey publicCopy = (EdECPublicKey)
        factory.generatePublic(publicSpec);
~~~

This is an illustrative snippet inside a method having `publicKey` of type `EdECPublicKey`, `factory` of type `KeyFactory`, and handling `KeySpec` exceptions.

**EdECPublicKeySpec** combines **NamedParameterSpec** and **EdECPoint**. **KeyFactory.generatePublic()** works with the algorithm provider to build a `PublicKey`. Do not omit curve information: the two values `xOdd` and `y` alone do not distinguish Ed25519 from Ed448.

### Private Key by Bit String

~~~java
EdECPrivateKeySpec privateSpec =
        factory.getKeySpec(privateKey, EdECPrivateKeySpec.class);
EdECPrivateKey privateCopy = (EdECPrivateKey)
        factory.generatePrivate(privateSpec);
~~~

This is an illustrative snippet inside a method having a matching `privateKey` and `factory`, provided **the provider permits extracting the key spec**. Some keys protected in hardware/keystores are non-exportable, making this conversion unavailable.

**EdECPrivateKeySpec.getBytes()** returns a **new copy** of the `byte[]` per the Java contract. The `EdECPrivateKeySpec` constructor also copies the input array; however, objects holding keys in memory still require proper lifecycle and security management. Clearing one `byte[]` copy **does not erase** all copies inside `KeySpec`/`Key` or provider memory.

**Do not try to derive a public key from a private seed using homemade transformations**, and do not attempt to use `ECPublicKeySpec`/`ECPrivateKeySpec` from Weierstrass algorithms. When you need the corresponding key or to reconstruct a key pair, use provider APIs, validly stored key data, and specified formats.

## 6. Reconstructing Keys from SPKI/X.509 and PKCS#8

For exportable keys, the common exchange approach is:

~~~java
byte[] publicDer = publicKey.getEncoded();
byte[] privateDer = privateKey.getEncoded();

KeyFactory factory = KeyFactory.getInstance("Ed25519");
PublicKey restoredPublic =
        factory.generatePublic(new X509EncodedKeySpec(publicDer));
PrivateKey restoredPrivate =
        factory.generatePrivate(new PKCS8EncodedKeySpec(privateDer));
~~~

This is an illustrative snippet, **not a standalone program**, and requires null checks for non-exporting providers. It is only appropriate when both public and private keys are Ed25519; use the algorithm matching the key material, without mixing Ed448.

**Why are two different KeySpec classes needed?**

- **X509EncodedKeySpec** holds a **public** key in **SubjectPublicKeyInfo**.
- **PKCS8EncodedKeySpec** holds a **private** key in **PKCS#8**.
- **KeyFactory** restores key objects according to the **algorithm and provider**.
- Two keys can be reconstructed as **different Java objects** while still representing the same cryptographic material and working for valid signature verification.

For exchanging keys outside Java, agree on the **actual format**. A PEM block like **BEGIN PUBLIC KEY** typically wraps DER SubjectPublicKeyInfo in Base64; **BEGIN PRIVATE KEY** typically wraps unencrypted PKCS#8. PEM headers and contents are not synonymous with raw Ed25519 `byte[]`; you must decode the proper wrapper layer. Using PEM also **does not by itself protect** a private key.

### Sizes and Byte Order

**EdECPoint.getY()** returns a **BigInteger**, not raw public key `byte[]`. **BigInteger.toByteArray()** produces a **big-endian, signed two's-complement** representation of variable length, **not** directly the 32 bytes of Ed25519 or 57 bytes of Ed448 per RFC 8032.

In RFC 8032, the public point is encoded in compressed form, using `y` in **little-endian** together with one sign/parity bit of `x` according to the curve rules. Do not write point encode/decode logic by reversing an array or taking `BigInteger.toByteArray()` unless you properly handle signs, padding, field bounds, and point validation. When an application only needs to store and exchange keys, prefer **getEncoded()/X509EncodedKeySpec** or a thoroughly tested library implementing the raw format.

## 7. Complete Java 17+ Program: Both Representations and Signatures

The example below uses both **Ed25519** and **Ed448**, testing two key reconstruction routes:

1. **Component representation:** public key to **EdECPoint + NamedParameterSpec**, private key to **EdECPrivateKeySpec**, then `KeyFactory` builds the key objects and **signs/verifies**.
2. **Standard format:** public **X.509/SPKI**, private **PKCS#8**, then `KeyFactory` rebuilds the keys and **signs/verifies**.

The program **does not print private key material, signatures, or private-key seeds**. Printed values are only metadata and boolean results. Save the code as **EdECRepresentationDemo.java**:

~~~java
import java.nio.charset.StandardCharsets;
import java.security.*;
import java.security.interfaces.EdECPrivateKey;
import java.security.interfaces.EdECPublicKey;
import java.security.spec.*;
import java.util.Arrays;
import java.util.Optional;

public class EdECRepresentationDemo {
    private static void check(String curve) throws Exception {
        KeyPairGenerator generator = KeyPairGenerator.getInstance(curve);
        KeyPair pair = generator.generateKeyPair();

        EdECPublicKey publicKey = (EdECPublicKey) pair.getPublic();
        EdECPrivateKey privateKey = (EdECPrivateKey) pair.getPrivate();
        EdECPoint point = publicKey.getPoint();

        System.out.println("Algorithm: " + curve);
        System.out.println("Public params: " + publicKey.getParams().getName());
        System.out.println("Private params: " + privateKey.getParams().getName());
        System.out.println("Y non-negative: " + (point.getY().signum() >= 0));
        System.out.println("Public format: " + publicKey.getFormat());
        System.out.println("Private format: " + privateKey.getFormat());

        byte[] x509 = publicKey.getEncoded();
        byte[] pkcs8 = privateKey.getEncoded();
        Optional<byte[]> optionalBytes = privateKey.getBytes();
        System.out.println("Has private bytes: " + optionalBytes.isPresent());

        KeyFactory factory = KeyFactory.getInstance(curve);
        EdECPublicKey byPoint = (EdECPublicKey) factory.generatePublic(
                new EdECPublicKeySpec(publicKey.getParams(), point));
        EdECPrivateKeySpec privateSpec =
                factory.getKeySpec(privateKey, EdECPrivateKeySpec.class);
        EdECPrivateKey byBytes =
                (EdECPrivateKey) factory.generatePrivate(privateSpec);

        PublicKey byX509 = factory.generatePublic(
                new X509EncodedKeySpec(x509));
        PrivateKey byPkcs8 = factory.generatePrivate(
                new PKCS8EncodedKeySpec(pkcs8));

        byte[] message = "Hello EdDSA".getBytes(StandardCharsets.UTF_8);
        Signature signer = Signature.getInstance(curve);
        signer.initSign(byBytes);
        signer.update(message);
        byte[] signature = signer.sign();

        Signature verifier = Signature.getInstance(curve);
        verifier.initVerify(byPoint);
        verifier.update(message);
        System.out.println("Spec sign and verify: " + verifier.verify(signature));

        signer.initSign(byPkcs8);
        signer.update(message);
        byte[] signedWithPkcs8 = signer.sign();
        verifier.initVerify(byX509);
        verifier.update(message);
        System.out.println("X509/PKCS8 sign and verify: "
                + verifier.verify(signedWithPkcs8));

        Arrays.fill(x509, (byte) 0);
        Arrays.fill(pkcs8, (byte) 0);
        optionalBytes.ifPresent(bytes -> Arrays.fill(bytes, (byte) 0));
        byte[] privateSpecCopy = privateSpec.getBytes();
        Arrays.fill(privateSpecCopy, (byte) 0);
    }

    public static void main(String[] args) throws Exception {
        check("Ed25519");
        check("Ed448");
    }
}
~~~

Compile and run with **JDK 17 or later**:

~~~bash
javac --release 17 -encoding UTF-8 EdECRepresentationDemo.java
java EdECRepresentationDemo
~~~

**Verified stdout when running on JDK 24 (SunEC provider):**

~~~text
Algorithm: Ed25519
Public params: Ed25519
Private params: Ed25519
Y non-negative: true
Public format: X.509
Private format: PKCS#8
Has private bytes: true
Spec sign and verify: true
X509/PKCS8 sign and verify: true
Algorithm: Ed448
Public params: Ed448
Private params: Ed448
Y non-negative: true
Public format: X.509
Private format: PKCS#8
Has private bytes: true
Spec sign and verify: true
X509/PKCS8 sign and verify: true
~~~

**Output explanation:**

- **Ed25519 and Ed448** can share the two EdEC interfaces; the actual curve resides in **NamedParameterSpec**.
- **point.getY().signum() >= 0** checks that y is non-negative without printing y. **isXOdd()** is also an important part of the point, though it can be true or false depending on the random key pair and is therefore not used as a fixed stdout expectation.
- **getFormat()** returns **X.509** and **PKCS#8** for the provider used in the test. Another provider may disallow key export or lack the same `KeySpec` conversion capabilities.
- **getBytes()** returns a populated `Optional` on this software provider. **There is no guarantee every provider returns true**; application code must handle `Optional.empty()`.
- **Spec sign and verify: true** confirms that key pairs constructed from `EdECPublicKeySpec`/`EdECPrivateKeySpec` work with `Signature` for the matching curve.
- **X509/PKCS8 sign and verify: true** confirms that keys reconstructed from standard DER formats can sign/verify accordingly.
- **Arrays.fill(...)** attempts to wipe **temporary arrays held by the program**, but **does not** wipe key material held inside Key objects, internal KeySpecs, provider-created `byte[]` arrays, or copies kept by the JVM/runtime. This is **not** a guarantee of absolute secret erasure from memory.

The example focuses on **key representations**. In real applications, prefer **keeping the private key inside the keystore/provider and executing Signature directly there**, rather than extracting bytes solely to recreate another copy on the heap.

## 8. Security When Storing, Sending, and Handling Keys

**Public keys** can be distributed via SPKI/X.509 DER or a specified protocol format. However, a public key does not automatically bind to a sender's identity: if used to verify signatures from a trusted party, the system must **authenticate and distribute the proper public key**, for example via a trust store, certificates, or pinning by design.

**Private keys** must be protected according to their sensitivity. Several current principles:

1. **Do not log** seeds, `EdECPrivateKey.getBytes()`, PKCS#8 DER, or private PEM contents.
2. **Do not store unencrypted PKCS#8** in repositories, public config files, or unprotected databases.
3. Use a **KeyStore** or key management service/hardware-backed provider when appropriate. Note that exportability, signing operations, and access policies vary across providers.
4. When storing exportable keys is necessary, use an authenticated/encrypted private key protection mechanism, manage access rights and decryption keys; do not invent "encryption" via Base64 or XOR.
5. **Handle Optional.empty() or getEncoded()==null** cleanly. Do not force hardware keys to export secrets just to fit a custom JSON format.
6. **Verify algorithm type and parameters** when receiving keys from external sources. Do not decide Ed25519/Ed448 solely from byte count or file extension.
7. Do not confuse **seed**, **expanded secret**, **private-key encoding**, **public-key compressed bytes**, and **SPKI/PKCS#8** — those are representations with distinct contracts.
8. When restoring keys from untrusted data, let **KeyFactory/Signature/provider** validate structure and values; do not disable checks to "pass through" invalid keys.

A data format must also specify **algorithm metadata**, **version**, **length**, and **origin authentication mechanisms** when needed; simply writing raw private bytes does not carry enough context for safe, reliable exchange across systems.

## 9. Common Mistakes

1. **Using ECPublicKey or ECPoint for Ed25519.** EdEC has its own interfaces and `EdECPoint`; the two representation families cannot simply replace each other.
2. **Confusing Ed25519 with X25519.** One is for EdDSA signatures, the other belongs to the XDH key agreement family; use the corresponding KeyFactory/Signature/KeyAgreement.
3. **Dropping xOdd when saving a public point.** Keeping only `y` does not fully describe an `EdECPoint`; `xOdd` and curve parameters are required.
4. **Using BigInteger.toByteArray() as raw public-key bytes.** Byte order, length, and sign-bit placement differ from RFC 8032.
5. **Assuming getBytes() always returns byte[].** It is **Optional<byte[]>** and can be empty when the provider does not export private keys.
6. **Assuming private getEncoded() is a raw seed.** Typically it is structured **PKCS#8 DER**; it cannot be passed directly into `EdECPrivateKeySpec`.
7. **Assuming public getEncoded() contains only y and xOdd.** It is typically **X.509 SubjectPublicKeyInfo**, containing an algorithm wrapper.
8. **Writing PKCS#8 DER as Base64 and thinking it is secured.** Base64 does not encrypt secrets.
9. **Creating a key with curve A but Signature with algorithm B.** You must use an algorithm matching the parameters and provider; otherwise it may be rejected.
10. **Generating an invalid EdECPoint manually and assuming KeyFactory must accept it.** The provider has the right to validate the point, field range, and format.
11. **Clearing one byte[] copy and claiming the private key is wiped from RAM.** Copies may remain in KeySpec/Key/provider; proper lifecycle and key protection policies must be followed.
12. **Comparing formats by a fixed size of getEncoded().** SPKI/PKCS#8 include wrappers; providers may represent them differently.
13. **Thinking Java Serializable on Key is a standard cryptographic storage method.** You need a dedicated, specified format and protection mechanism; do not use Java serialization by default for key exchange.
14. **Turning private key data into a String to pass parameters easily.** Immutable strings are hard to actively clear and easily leak into logs or dumps; avoid exporting key material when unnecessary.
15. **Failing to authenticate the public key's origin.** `Verify(signature)` only checks the signature against the provided public key, without proving that public key belongs to the expected person or system.

## 10. Self-Check Questions

**Question 1:** What type does `EdECPublicKey.getPoint()` return?  
**Answer:** **EdECPoint**, represented by **BigInteger y** and boolean **xOdd**.

**Question 2:** What does `EdECPrivateKey.getBytes()` return when the provider does not wish to export the private key?  
**Answer:** **Optional.empty()**; you should use the key directly via the provider if cryptographic operations are supported.

**Question 3:** What is the difference between `EdECPrivateKey.getBytes()` and `PrivateKey.getEncoded()`?  
**Answer:** `getBytes()` represents the **private key bit string** if exportable; `getEncoded()` on typical software providers is a **PKCS#8** structure with format wrappers and metadata.

**Question 4:** Which class is used to restore SPKI public DER?  
**Answer:** **X509EncodedKeySpec** with **KeyFactory** for the corresponding Ed25519 or Ed448 algorithm.

**Question 5:** Which class is used to restore PKCS#8 private DER?  
**Answer:** **PKCS8EncodedKeySpec** with the corresponding **KeyFactory**.

**Question 6:** When you have `y` and `xOdd` without a curve name, is that enough to describe an EdDSA public key with context?  
**Answer:** Not yet. You need the **NamedParameterSpec** for the right curve; use **EdECPublicKeySpec(params, point)**.

**Question 7:** Why does receiving a valid signature for a public key not prove the sender's identity?  
**Answer:** Because verification only binds the signature to the used public key; the system must still authenticate the public key's origin per its trust model.

## 11. Takeaways

- **EdECPublicKey = EdDSA public key**, providing **EdECPoint(xOdd, y)** and curve parameters.
- **EdECPrivateKey = EdDSA private key**, providing **Optional<byte[]>** for the bit string when the provider allows.
- **EdECPublicKeySpec / EdECPrivateKeySpec** describe **key components** for KeyFactory.
- **X509EncodedKeySpec / PKCS8EncodedKeySpec** are used for **structured DER** when keys are exported in the corresponding format.
- **Ed25519/Ed448 differ from X25519/X448**; do not swap keys between signing and key agreement simply by changing labels.
- **Do not print, store in plaintext, or manually manipulate raw private keys** if you can use the private key directly inside the provider.

## Official References

- Oracle, **EdECPublicKey**, Java SE 17: https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/security/interfaces/EdECPublicKey.html
- Oracle, **EdECPrivateKey**, Java SE 17: https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/security/interfaces/EdECPrivateKey.html
- Oracle, **EdECPoint**, Java SE 17: https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/security/spec/EdECPoint.html
- Oracle, **EdECPublicKeySpec**, Java SE 17: https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/security/spec/EdECPublicKeySpec.html
- Oracle, **EdECPrivateKeySpec**, Java SE 17: https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/security/spec/EdECPrivateKeySpec.html
- Oracle, **KeyFactory**, Java SE 17: https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/security/KeyFactory.html
- IETF, **RFC 8032 — Edwards-Curve Digital Signature Algorithm (EdDSA)**: https://www.rfc-editor.org/rfc/rfc8032
- IETF, **RFC 8410 — Algorithm Identifiers for Ed25519/Ed448 in X.509**: https://www.rfc-editor.org/rfc/rfc8410