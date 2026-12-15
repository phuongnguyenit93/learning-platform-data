# Java 15 — Distinguishing Raw Key Bytes from EdEC Key Container Formats

## 1. Lesson Objectives and Mistakes to Avoid

In Java 15+, **Ed25519** and **Ed448** digital signature keys belong to the **EdEC** (Edwards-Curve) family. When exchanging or storing keys, a common mistake is seeing a byte array and assuming it works with every API. In practice, you must distinguish:

1. **Raw public key**: bytes representing a **public point** per RFC 8032, without an embedded algorithm name, ASN.1 structure, or metadata.
2. **Raw private key/seed**: secret bytes used as input to key derivation and EdDSA signing, neither a public key nor a PKCS#8 structure.
3. **X.509 SubjectPublicKeyInfo (SPKI) DER**: a **container structure holding a public key**, including algorithm info and the public key value.
4. **PKCS#8 PrivateKeyInfo DER** (or related `OneAsymmetricKey` structure): a **container structure holding a private key** and algorithm info.
5. **PEM**: a **Base64 + opening/closing label** representation, typically wrapping SPKI DER or PKCS#8 DER; it **does not turn data into raw form**.

The EdEC, EdDSA, and `NamedParameterSpec.ED25519`/`ED448` classes are official APIs introduced in Java 15 (JEP 339) and **remain usable on modern JDKs**. That is the focus of this lesson, without using deprecated old APIs.

After this lesson, you will know why **32 raw Ed25519 public key bytes cannot be passed directly into `new X509EncodedKeySpec(...)`**, why `privateKey.getEncoded()` differs from `EdECPrivateKey.getBytes()`, and how to safely import/export via `KeyFactory` with the right `KeySpec` class.

## 2. Comparison Table of Common Representations

| Data Type | Contents | Ed25519 | Ed448 | Appropriate Java APIs |
| --- | --- | ---: | ---: | --- |
| Raw public key RFC 8032 | Compressed public point: little-endian `y` coordinate and one bit for `x` sign/parity | **32 bytes** | **57 bytes** | `EdECPublicKey.getPoint()`, `EdECPoint`, `EdECPublicKeySpec` |
| Raw private key / seed RFC 8032 | Secret bytes from which the algorithm derives scalar and public key | **32 bytes** | **57 bytes** | `EdECPrivateKey.getBytes()` (if exportable), `EdECPrivateKeySpec` |
| SPKI DER (`X.509` in Java) | ASN.1 DER: AlgorithmIdentifier + BIT STRING holding raw public key | **Larger than raw** | **Larger than raw** | `PublicKey.getEncoded()`, `X509EncodedKeySpec` |
| PKCS#8 DER (`PKCS#8` in Java) | ASN.1 DER: version + algorithm + OCTET STRING holding secret key | **Larger than raw** | **Larger than raw** | `PrivateKey.getEncoded()`, `PKCS8EncodedKeySpec` |
| PEM `PUBLIC KEY` / `PRIVATE KEY` | Base64 of DER with text header/footer | Depends on DER length | Depends on DER length | `Base64` + `KeyFactory` / `KeySpec` |
| X.509 Certificate DER/PEM | Certificate: subject, issuer, validity, signature, SPKI... | Not just public key | Not just public key | `CertificateFactory`, then `getPublicKey()` |

**Important:** the numbers 32/57 bytes are **raw** sizes per RFC 8032; DER length depends on structure and encoding. With the built-in JDK provider tested in this article, Ed25519 has SPKI **44 bytes**, PKCS#8 **48 bytes**; Ed448 has SPKI **69 bytes**, PKCS#8 **73 bytes**. **Do not** use those DER numbers to write a parser that "skips the first 12 or 16 bytes." They are observed outputs of a specific provider/encoding, not a reason to ignore ASN.1.

### 2.1. "Key" Is Not Synonymous with "Byte Array"

A `java.security.Key` object includes algorithm info, `getFormat()`, and data export via `getEncoded()` **if the provider permits**. A key object protected by an HSM/provider may forbid export:

- `getEncoded() == null` if the key does not support export to a standard byte format;
- `getFormat() == null` if no exportable format exists;
- `EdECPrivateKey.getBytes()` returns `Optional.empty()` if the implementation disallows retrieving raw private bytes.

Just because an object can sign does not mean secret seed extraction must be permitted. **Never** "work around" this via logging, reflection, or moving the key to another provider to force secret export.

## 3. Raw Public Key: No ASN.1, Only the Public Point

Per **RFC 8032**, an Ed25519 or Ed448 public key is a point on an Edwards curve, compactly represented as a byte array:

- Ed25519: **32 bytes**;
- Ed448: **57 bytes**.

The raw public key value is formed from the **`y` coordinate in little-endian order**; the most significant bit of the final byte stores the **even/odd parity of `x`** (x-odd/sign bit). For Ed448, the remaining bits in the final byte are reserved bits that must be 0 in canonical representation.

Visualized:

~~~text
Raw Ed25519 public (32 bytes):
[ y little-endian ... ][bit 7 = xOdd, bit 0..6 = remaining y]

Raw Ed448 public (57 bytes):
[ y little-endian ... ][bit 7 = xOdd, bit 0..6 = 0]
~~~

This is a diagram of how the **point is packed**, not how to verify every point lies on the curve or has the right order. A custom decoder checking only length and the highest bit is **not enough** as cryptographic validation for untrusted input. For external data, use a reputable cryptography library/provider and test negative cases.

### 3.1. Java Represents Public Keys with `EdECPoint`, Not Raw Bytes Directly

`java.security.interfaces.EdECPublicKey` declares:

~~~java
EdECPoint getPoint();
NamedParameterSpec getParams();
~~~

These are signatures describing **interface members**, not a standalone program. `EdECPoint` has two needed properties: `getY()` returning `BigInteger` and `isXOdd()` returning `boolean`. To convert into RFC 32/57 raw bytes, you must **encode the point yourself in little-endian with the sign bit**, or use a trusted library supporting the raw format.

**Do not use:**

~~~java
byte[] rawPublic = publicKey.getEncoded(); // Wrong variable name / wrong format!
~~~

`getEncoded()` typically returns **SPKI DER** when `getFormat()` is `"X.509"`; it does not directly return 32/57 raw bytes. Proper naming:

~~~java
byte[] spkiDer = publicKey.getEncoded();
EdECPoint point = ((EdECPublicKey) publicKey).getPoint();
~~~

The snippets above are **illustrative inside a method**, assuming `publicKey` is an exportable EdEC key with `EdECPublicKey`/`EdECPoint` imported.

### 3.2. Curve Must Be Known Before Interpreting Raw Public Bytes

Raw public bytes **contain no OID** or `"Ed25519"` / `"Ed448"` string. When reading a raw byte array, the application must know the algorithm from **protocol or authenticated metadata**. Do not guess the algorithm solely from length if doing so could cause algorithm confusion or if data appears in multiple structures.

`EdECPublicKeySpec` requires **`NamedParameterSpec` + `EdECPoint`**, meaning the API caller explicitly supplies the curve:

~~~java
EdECPublicKeySpec spec =
        new EdECPublicKeySpec(NamedParameterSpec.ED25519, point);
PublicKey publicKey = KeyFactory.getInstance("Ed25519")
        .generatePublic(spec);
~~~

This snippet is **illustrative**, requiring a valid `point` variable. It does not build a public key from a raw array by "passing `byte[]` directly into the constructor."

## 4. Raw Private Key: Secret Seed Differs from Key Containers

Ed25519 uses a **32-byte seed**; Ed448 uses a **57-byte seed** per RFC 8032. When signing, the algorithm derives the scalar and signing values from the seed per EdDSA rules. A seed **is not synonymous** with a raw public key even though both share the same length per curve.

Specifically:

- **Private seed**: top-secret material that grants signing authority; never log it to stdout, telemetry, URLs, or exception messages.
- **Public key**: material used to verify signatures; can be distributed publicly per protocol.
- **Private expanded scalar / intermediate hash**: internal values derived from the seed inside the algorithm; **do not** mistake them for Java's raw private seed format.
- **PKCS#8**: a container carrying algorithm info and key bytes, unlike a raw seed array.

`EdECPrivateKey` provides `Optional<byte[]> getBytes()`, not a guaranteed `byte[]`. The Javadoc explicitly states implementations **may disallow exporting the private key value**, so `Optional.empty()` must be handled. If the provider allows export, Java returns a copy of the byte array, which must be treated as highly sensitive data.

Importing a raw seed in Java:

~~~java
EdECPrivateKeySpec rawSpec =
        new EdECPrivateKeySpec(NamedParameterSpec.ED25519, rawSeed);
PrivateKey privateKey = KeyFactory.getInstance("Ed25519")
        .generatePrivate(rawSpec);
~~~

This is **illustrative code inside a method**; `rawSeed` must come from a trusted source with appropriate length and access rights. Do not replace `rawSpec` with `new PKCS8EncodedKeySpec(rawSeed)`: the PKCS#8 constructor expects a **DER container**, not a seed.

### 4.1. Why Can the Same 32 Bytes Have Two Completely Different Meanings?

An Ed25519 public key and an Ed25519 private seed are both **32 bytes** long. You cannot determine whether a byte array is public or private merely from `bytes.length == 32`. The data type is determined by **the API/protocol contract and security context**.

For example, a system with two fields `publicKeyRaw` and `privateSeedRaw` must keep them **strictly separated**, with distinct validation, storage permissions, and import/export labels. Passing a private seed where a public point is expected is not only technically wrong but can also cause **secret key leakage**.

## 5. X.509 SubjectPublicKeyInfo (SPKI): Public Key with AlgorithmIdentifier

In Java, `PublicKey.getFormat()` for Ed25519/Ed448 is typically `"X.509"`. Here, the format name **X.509** is used for **SubjectPublicKeyInfo**, not meaning the returned bytes are a certificate.

Conceptual ASN.1 structure (from RFC 8410):

~~~text
SubjectPublicKeyInfo ::= SEQUENCE {
    algorithm         AlgorithmIdentifier,
    subjectPublicKey  BIT STRING
}

AlgorithmIdentifier ::= SEQUENCE {
    algorithm  OBJECT IDENTIFIER,
    parameters  OPTIONAL (must be absent for Ed25519/Ed448)
}
~~~

Standard OIDs:

| Algorithm | OID |
| --- | --- |
| Ed25519 | `1.3.101.112` |
| Ed448 | `1.3.101.113` |
| X25519 (key agreement, **not Ed25519**) | `1.3.101.110` |
| X448 (key agreement, **not Ed448**) | `1.3.101.111` |

In EdDSA SPKI, the `subjectPublicKey` field contains the **raw public point bytes** inside an ASN.1 BIT STRING. Wrapping it are the SEQUENCE, AlgorithmIdentifier, and DER length octets. Consequently, the complete SPKI is longer than the raw public key and tells software which algorithm the key uses.

Importing/exporting in the right format:

~~~java
byte[] spkiDer = pair.getPublic().getEncoded();
PublicKey restored = KeyFactory.getInstance("Ed25519")
        .generatePublic(new X509EncodedKeySpec(spkiDer));
~~~

This snippet is inside a method, requiring `pair` to hold an exportable Ed25519 key. `X509EncodedKeySpec` requires **complete SPKI DER**, rejecting standalone raw 32 bytes.

### 5.1. SPKI Is Not an X.509 Certificate

The following are **distinct**:

- `certificate.getEncoded()`: DER of the **entire X.509 certificate**, containing subject/issuer, validity period, signature, and much more.
- `certificate.getPublicKey().getEncoded()`: exports the **key object**, typically as SPKI DER.
- Raw 32/57-byte public point: solely the key value, neither a certificate nor SPKI.

If an API receives a **certificate**, use `CertificateFactory` to parse the certificate. If an API receives **SPKI**, use `KeyFactory` + `X509EncodedKeySpec`. If an API receives a **raw point**, convert the raw bytes according to the curve before using `EdECPublicKeySpec` or a suitable library. Do not confuse the three simply because all involve "public keys."

## 6. PKCS#8: Private Seed Wrapped in an Algorithm-Carrying Structure

`PrivateKey.getFormat()` for exportable EdEC keys on common providers is `"PKCS#8"`. Under RFC 8410, the private key is packaged into an ASN.1 structure containing the algorithm and private key field; the inner private bytes are further represented by an algorithm-specific OCTET STRING.

Conceptual structure:

~~~text
PrivateKeyInfo / OneAsymmetricKey ::= SEQUENCE {
    version,
    privateKeyAlgorithm AlgorithmIdentifier,
    privateKey OCTET STRING,    -- contains DER-encoded CurvePrivateKey
    ... optional attributes / publicKey (depending on structure)
}

CurvePrivateKey ::= OCTET STRING  -- RFC 8032 raw seed
~~~

Point to remember: when viewing DER in hex, the seed is **not simply "the first n or last n bytes without metadata" by any permanent convention**. There are ASN.1 lengths, OIDs, and optional fields across structural variants. Let `KeyFactory` handle the DER container instead of writing substrings or hardcoded offsets.

Importing/exporting PKCS#8 properly:

~~~java
byte[] pkcs8Der = pair.getPrivate().getEncoded();
PrivateKey restored = KeyFactory.getInstance("Ed25519")
        .generatePrivate(new PKCS8EncodedKeySpec(pkcs8Der));
~~~

This is illustrative code inside a method with an exportable `pair`. `PKCS8EncodedKeySpec` accepts **PKCS#8 DER**, not a 32-byte seed. Do **not** pass un-decoded PEM text directly into `PKCS8EncodedKeySpec`.

### 6.1. PKCS#8 Does Not Automatically Mean "Securely Encrypted"

**Unencrypted PKCS#8 (`PRIVATE KEY`)** is a structure holding private key material, which can expose the seed when read. **Encrypted PKCS#8 (`ENCRYPTED PRIVATE KEY`)** is a different form with an encryption layer and decryption parameters. Never assume every PKCS#8 DER is encrypted.

Real systems should prefer dedicated key vaults, keystores, or HSMs per their threat model; if exporting PKCS#8 is unavoidable, enforce policies for storage, distribution, backup, and rotation. Never allow plaintext private keys to appear in logs or practice exercise outputs.

## 7. Complete Java 17+ Program: Comparing Raw, SPKI, PKCS#8, and Round-Trip

This is the main verification example. The code generates **new** keys for Ed25519 and Ed448 via the JDK provider, exports public/private DER, extracts the private seed if allowed by the provider, and converts the point into a raw public key per RFC 8032. It then imports back from **both forms** using the proper `KeySpec`, signs, and verifies a signature. The program **prints no secret key bytes whatsoever**.

Save the complete code in **`EdECKeyFormatsDemo.java`**:

~~~java
import java.math.BigInteger;
import java.nio.charset.StandardCharsets;
import java.security.KeyFactory;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.Signature;
import java.security.interfaces.EdECPrivateKey;
import java.security.interfaces.EdECPublicKey;
import java.security.spec.EdECPoint;
import java.security.spec.EdECPrivateKeySpec;
import java.security.spec.EdECPublicKeySpec;
import java.security.spec.InvalidKeySpecException;
import java.security.spec.NamedParameterSpec;
import java.security.spec.PKCS8EncodedKeySpec;
import java.security.spec.X509EncodedKeySpec;
import java.util.Arrays;

public class EdECKeyFormatsDemo {
    public static void main(String[] args) throws Exception {
        demonstrate("Ed25519", NamedParameterSpec.ED25519, 32);
        demonstrate("Ed448", NamedParameterSpec.ED448, 57);
    }

    private static void demonstrate(String algorithm,
                                    NamedParameterSpec params,
                                    int rawSize) throws Exception {
        KeyPairGenerator generator = KeyPairGenerator.getInstance(algorithm);
        generator.initialize(params);
        KeyPair pair = generator.generateKeyPair();

        EdECPublicKey publicKey = (EdECPublicKey) pair.getPublic();
        EdECPrivateKey privateKey = (EdECPrivateKey) pair.getPrivate();

        byte[] rawPublic = toRawPublic(publicKey.getPoint(), rawSize);
        byte[] rawSeed = privateKey.getBytes()
                .orElseThrow(() ->
                        new IllegalStateException("Seed not exportable"));
        byte[] spki = publicKey.getEncoded();
        byte[] pkcs8 = privateKey.getEncoded();
        if (spki == null || pkcs8 == null) {
            throw new IllegalStateException("DER export not supported");
        }

        KeyFactory factory = KeyFactory.getInstance(algorithm);
        var publicFromSpki =
                factory.generatePublic(new X509EncodedKeySpec(spki));
        var privateFromPkcs8 =
                factory.generatePrivate(new PKCS8EncodedKeySpec(pkcs8));

        EdECPoint point = fromRawPublic(rawPublic, rawSize);
        var publicFromRaw = factory.generatePublic(
                new EdECPublicKeySpec(params, point));
        var privateFromRaw = factory.generatePrivate(
                new EdECPrivateKeySpec(params, rawSeed));

        Signature signer = Signature.getInstance(algorithm);
        signer.initSign(privateFromRaw);
        signer.update("data integrity".getBytes(StandardCharsets.UTF_8));
        byte[] signature = signer.sign();

        Signature verifier = Signature.getInstance(algorithm);
        verifier.initVerify(publicFromRaw);
        verifier.update("data integrity".getBytes(StandardCharsets.UTF_8));
        boolean verified = verifier.verify(signature);

        boolean derRoundTrip =
                Arrays.equals(spki, publicFromSpki.getEncoded())
                && Arrays.equals(pkcs8, privateFromPkcs8.getEncoded());
        boolean rawRoundTrip =
                Arrays.equals(rawPublic, toRawPublic(
                        ((EdECPublicKey) publicFromRaw).getPoint(), rawSize))
                && Arrays.equals(rawSeed, ((EdECPrivateKey) privateFromRaw)
                        .getBytes().orElseThrow());

        boolean publicRejectsRaw;
        boolean privateRejectsRaw;
        try {
            factory.generatePublic(new X509EncodedKeySpec(rawPublic));
            publicRejectsRaw = false;
        } catch (InvalidKeySpecException expected) {
            publicRejectsRaw = true;
        }
        try {
            factory.generatePrivate(new PKCS8EncodedKeySpec(rawSeed));
            privateRejectsRaw = false;
        } catch (InvalidKeySpecException expected) {
            privateRejectsRaw = true;
        }

        System.out.println(algorithm + " formats="
                + publicKey.getFormat() + "/" + privateKey.getFormat());
        System.out.println(algorithm
                + " lengths(rawPub,rawSeed,SPKI,PKCS8)="
                + rawPublic.length + "," + rawSeed.length + ","
                + spki.length + "," + pkcs8.length);
        System.out.println(algorithm + " derRoundTrip=" + derRoundTrip);
        System.out.println(algorithm + " rawRoundTrip=" + rawRoundTrip);
        System.out.println(algorithm + " verifies=" + verified);
        System.out.println(algorithm + " rejectRawAsDER="
                + (publicRejectsRaw && privateRejectsRaw));

        Arrays.fill(rawSeed, (byte) 0);
        Arrays.fill(pkcs8, (byte) 0);
        Arrays.fill(signature, (byte) 0);
    }

    private static byte[] toRawPublic(EdECPoint point, int size) {
        BigInteger y = point.getY();
        int maximumBits = size == 32 ? 255 : 448;
        if (y.signum() < 0 || y.bitLength() > maximumBits) {
            throw new IllegalArgumentException("Public point out of range");
        }
        byte[] littleEndian = new byte[size];
        for (int i = 0; i < size; i++) {
            littleEndian[i] = y.byteValue();
            y = y.shiftRight(8);
        }
        if (size == 57 && littleEndian[56] != 0) {
            throw new IllegalArgumentException(
                    "Noncanonical Ed448 public point");
        }
        if (point.isXOdd()) {
            littleEndian[size - 1] |= (byte) 0x80;
        }
        return littleEndian;
    }

    private static EdECPoint fromRawPublic(byte[] raw, int size) {
        if (raw.length != size) {
            throw new IllegalArgumentException(
                    "Incorrect public key length");
        }
        byte[] littleEndian = raw.clone();
        boolean xOdd = (littleEndian[size - 1] & 0x80) != 0;
        littleEndian[size - 1] &= 0x7f;
        if (size == 57 && littleEndian[56] != 0) {
            throw new IllegalArgumentException(
                    "Ed448 reserved bits not zero");
        }
        byte[] bigEndian = new byte[size];
        for (int i = 0; i < size; i++) {
            bigEndian[size - i - 1] = littleEndian[i];
        }
        BigInteger y = new BigInteger(1, bigEndian);
        BigInteger prime = size == 32
                ? BigInteger.ONE.shiftLeft(255)
                        .subtract(BigInteger.valueOf(19))
                : BigInteger.ONE.shiftLeft(448)
                        .subtract(BigInteger.ONE.shiftLeft(224))
                        .subtract(BigInteger.ONE);
        if (y.compareTo(prime) >= 0) {
            throw new IllegalArgumentException(
                    "Public y not canonical");
        }
        return new EdECPoint(xOdd, y);
    }
}
~~~

Compile and run in the directory containing the source file:

~~~bash
javac --release 17 -Xlint:all EdECKeyFormatsDemo.java
java EdECKeyFormatsDemo
~~~

**Exact stdout on the tested JDK default EdEC provider:**

~~~text
Ed25519 formats=X.509/PKCS#8
Ed25519 lengths(rawPub,rawSeed,SPKI,PKCS8)=32,32,44,48
Ed25519 derRoundTrip=true
Ed25519 rawRoundTrip=true
Ed25519 verifies=true
Ed25519 rejectRawAsDER=true
Ed448 formats=X.509/PKCS#8
Ed448 lengths(rawPub,rawSeed,SPKI,PKCS8)=57,57,69,73
Ed448 derRoundTrip=true
Ed448 rawRoundTrip=true
Ed448 verifies=true
Ed448 rejectRawAsDER=true
~~~

### 7.1. Conclusions That Can Actually Be Drawn from the Output

- **`formats=X.509/PKCS#8`**: `getEncoded()` exports as **standard DER containers** on the tested provider.
- **`rawPub` and `rawSeed` are both 32 or 57**: matching lengths per curve **do not mean identical contents**.
- **SPKI 44/69 and PKCS#8 48/73**: the provider returns a specific packaging larger than raw. This is a **test observation**, not a requirement that every provider always emits byte-identical DER.
- **`derRoundTrip=true`**: `X509EncodedKeySpec`/`PKCS8EncodedKeySpec` are compatible with the DER exported by the provider in this program.
- **`rawRoundTrip=true`**: converting a raw public point to `EdECPoint` and passing it into `EdECPublicKeySpec`, and a raw private seed into `EdECPrivateKeySpec`, yields keys with the same values as the source.
- **`verifies=true`**: a signature created from the **raw**-imported private key is successfully verified by the **raw**-imported public key. Signing/verifying demonstrates the keys match, not just byte-count comparison.
- **`rejectRawAsDER=true`**: the tested `KeyFactory` rejects raw arrays when wrongly wrapped in `X509EncodedKeySpec` or `PKCS8EncodedKeySpec`.

### 7.2. Conditions and Limitations of the Test Code

This is a training program running on the JDK's built-in provider, which allows key export. On an HSM or other provider, `EdECPrivateKey.getBytes()` may be empty, `getEncoded()` may return `null`, `Ed448` might be unsupported, or DER bytes might be serialized differently while still representing a valid key. The program intentionally reports clearly if export is unsupported.

The two functions `toRawPublic` and `fromRawPublic` illustrate RFC 8032's **representation** of public points: little-endian `y`, x-odd bit, length, and `y < p`/reserved-bit checks. **Do not treat them as a complete validation library for untrusted public keys**. Most applications should keep keys as `PublicKey`/`PrivateKey`, using `KeyFactory` or a library with a vetted raw-key parser, rather than handling ASN.1 or curve math manually.

`Arrays.fill(rawSeed, 0)` and clearing `pkcs8` at the end of the example shorten the lifetime of **some byte arrays held by the application**, but cannot guarantee erasure of every copy/key object/provider state from memory. Minimize exporting private seeds, never store copies in `String`s or global variables, and use an appropriate key management solution when production demands high protection.

## 8. Importing/Exporting in the Proper Format Using `KeyFactory` and `KeySpec`

Here is the API selection diagram:

~~~text
PUBLIC KEY INPUT
  32/57 bytes raw RFC 8032
       --> decode point (xOdd, y), curve known
       --> EdECPublicKeySpec(params, point)
       --> KeyFactory.generatePublic(...)

  DER X.509 SubjectPublicKeyInfo
       --> X509EncodedKeySpec(der)
       --> KeyFactory.generatePublic(...)

  PEM "-----BEGIN PUBLIC KEY-----"
       --> strip armor + Base64 decode --> SPKI DER
       --> X509EncodedKeySpec(der)
       --> KeyFactory.generatePublic(...)

PRIVATE KEY INPUT
  32/57 bytes raw EdDSA seed (if export/import permitted)
       --> EdECPrivateKeySpec(params, seed)
       --> KeyFactory.generatePrivate(...)

  Unencrypted PKCS#8 DER
       --> PKCS8EncodedKeySpec(der)
       --> KeyFactory.generatePrivate(...)

  PEM "-----BEGIN PRIVATE KEY-----"
       --> strip armor + Base64 decode --> PKCS#8 DER
       --> PKCS8EncodedKeySpec(der)
       --> KeyFactory.generatePrivate(...)

  PEM "-----BEGIN ENCRYPTED PRIVATE KEY-----"
       --> decrypt properly using an appropriate tool
       --> decrypted PKCS#8 DER
       --> PKCS8EncodedKeySpec(der)
~~~

**General condition:** the algorithm/curve name must match the key material. For example, `KeyFactory.getInstance("Ed25519")` is for Ed25519; never interpret a 57-byte array as Ed448 or an X25519 key arbitrarily.

### 8.1. "Raw" Data Structures Do Not Include the Algorithm Name

If an API expects a `raw public key`, it must have clear information on whether it is **Ed25519 or Ed448**. If metadata is transmitted alongside the input, ensure it cannot be tampered with to force the system into using the wrong algorithm. In many protocols, binding algorithm to key is the responsibility of the envelope/protocol or schema definition.

Do not treat `Ed25519`, `Ed448`, `X25519`, and `X448` as interchangeable names: Ed25519/Ed448 are **EdDSA digital signature** algorithms; X25519/X448 belong to the **Diffie–Hellman key exchange** family. Even though some algorithms share similar byte counts, their meanings and APIs differ.

### 8.2. When to Keep DER vs. When Raw Is Needed?

**Keep SPKI/PKCS#8 DER** when working with Java `KeyFactory`, keystores, X.509/PKCS#8 standards, standard PEM files, or APIs expecting containers. DER contains an AlgorithmIdentifier so libraries clearly know the key type.

**Convert to raw** only when the target protocol **specifically prescribes** raw Ed25519/Ed448, such as a compact public key format. Conversion must ensure proper algorithm/curve, byte order, sign-bit rules, and validation. A system should never strip DER headers using hardcoded offsets just to save a few bytes.

## 9. PEM: Armor Around DER, Not a "Raw String"

PEM is typically Base64 of DER with a pair of marker lines:

~~~text
-----BEGIN PUBLIC KEY-----
[Base64 of SPKI DER]
-----END PUBLIC KEY-----
~~~

The brackets above are purely **illustrative notation**, not an actual key. Once decoded, `Base64` returns **SPKI DER**, not raw 32/57 bytes. Watch the labels:

| PEM Label | Common Meaning | Java API After Decoding |
| --- | --- | --- |
| `BEGIN PUBLIC KEY` | SPKI DER | `X509EncodedKeySpec` |
| `BEGIN PRIVATE KEY` | Unencrypted PKCS#8 DER | `PKCS8EncodedKeySpec` |
| `BEGIN ENCRYPTED PRIVATE KEY` | Encrypted PKCS#8 | Must **decrypt** before constructing `PKCS8EncodedKeySpec` |
| `BEGIN CERTIFICATE` | X.509 Certificate | `CertificateFactory`, do not pass directly to `X509EncodedKeySpec` |
| `BEGIN OPENSSH PRIVATE KEY` | OpenSSH private key format | Not PKCS#8; requires appropriate parser/interop |

`Base64` only changes data representation, **not security encryption**. An unencrypted `PRIVATE KEY` PEM is just as sensitive as the private key material inside.

### 9.1. Standalone Example: Ed25519 Public Key PEM Round-Trip

The following example exports only the **public key**, printing no secret data. Save as **`EdECPemPublicDemo.java`**:

~~~java
import java.nio.charset.StandardCharsets;
import java.security.KeyFactory;
import java.security.KeyPairGenerator;
import java.security.PublicKey;
import java.security.spec.X509EncodedKeySpec;
import java.util.Arrays;
import java.util.Base64;

public class EdECPemPublicDemo {
    public static void main(String[] args) throws Exception {
        PublicKey publicKey =
                KeyPairGenerator.getInstance("Ed25519")
                        .generateKeyPair().getPublic();
        byte[] spki = publicKey.getEncoded();
        if (spki == null) {
            throw new IllegalStateException("Not exportable");
        }

        String body = Base64.getMimeEncoder(
                64, new byte[] {'\n'}).encodeToString(spki);
        String pem = "-----BEGIN PUBLIC KEY-----\n"
                + body + "\n-----END PUBLIC KEY-----\n";

        String stripped = pem.replace(
                "-----BEGIN PUBLIC KEY-----", "")
                .replace("-----END PUBLIC KEY-----", "");
        byte[] parsedDer =
                Base64.getMimeDecoder().decode(stripped);

        PublicKey restored = KeyFactory.getInstance("Ed25519")
                .generatePublic(new X509EncodedKeySpec(parsedDer));

        System.out.println("header=" +
                pem.lines().findFirst().orElse(""));
        System.out.println("decodedDerMatches=" +
                Arrays.equals(spki, parsedDer));
        System.out.println("restoredFormat=" + restored.getFormat());
        System.out.println("sameEncoding=" +
                Arrays.equals(spki, restored.getEncoded()));
    }
}
~~~

~~~bash
javac --release 17 -Xlint:all EdECPemPublicDemo.java
java EdECPemPublicDemo
~~~

**Exact stdout on the tested provider:**

~~~text
header=-----BEGIN PUBLIC KEY-----
decodedDerMatches=true
restoredFormat=X.509
sameEncoding=true
~~~

After stripping PEM labels and Base64 decoding, `parsedDer` **matches the full `spki`** (with AlgorithmIdentifier), and `KeyFactory` re-imports it via `X509EncodedKeySpec`. The example **does not print the raw point** and does not assume fixed public key bytes since the keypair is randomly generated.

**Limitations of this PEM parsing:** the program constructs a simple PEM with exact labels itself. In production, use a PEM/ASN.1 parser that validates markers, headers, sizes, block counts, encoding, and format; do not use naive `String.replace` to process PEM from untrusted sources.

## 10. Why Can't You "Rename `KeySpec`" When Holding a Byte Array?

`KeySpec` tells `KeyFactory` **how to interpret the data**. If the data is raw, use the spec class for raw; if the data is a DER container, use the spec class for DER.

| Actual Data | Right Spec | Common Wrong Spec |
| --- | --- | --- |
| Ed25519 32-byte raw seed | `EdECPrivateKeySpec(ED25519, seed)` | `PKCS8EncodedKeySpec(seed)` |
| Ed448 57-byte raw seed | `EdECPrivateKeySpec(ED448, seed)` | `PKCS8EncodedKeySpec(seed)` |
| Ed25519 32-byte raw public point | `EdECPublicKeySpec(ED25519, point)` after decoding point | `X509EncodedKeySpec(rawPointBytes)` |
| Ed448 57-byte raw public point | `EdECPublicKeySpec(ED448, point)` after decoding point | `X509EncodedKeySpec(rawPointBytes)` |
| Ed25519/Ed448 SPKI DER | `X509EncodedKeySpec(spkiDer)` | `EdECPublicKeySpec` without converting DER to point |
| Ed25519/Ed448 PKCS#8 DER | `PKCS8EncodedKeySpec(pkcs8Der)` | `EdECPrivateKeySpec` without decoding seed |
| PEM public key text | Base64 decode → SPKI DER → `X509EncodedKeySpec` | Using bytes of the PEM text itself as DER |
| Certificate DER | `CertificateFactory` | `X509EncodedKeySpec(certDer)` |

In the main example, the two invalid imports `new X509EncodedKeySpec(rawPublic)` and `new PKCS8EncodedKeySpec(rawSeed)` are rejected by the provider with `InvalidKeySpecException`. Do not depend on a specific exception message because providers/versions can differ; **distinguish the data type from the contract before calling the API**.

## 11. Interacting with Other Formats: OpenSSH, JWK, and Certificates

**OpenSSH `ssh-ed25519 ...`:** an SSH public key line contains a blob per the SSH protocol, including the **key type name** and raw public bytes. The Base64 string after `ssh-ed25519` **is not SPKI DER**. To use it with Java `KeyFactory`, you need a properly structured SSH decoder mapping to `EdECPoint`/`EdECPublicKeySpec`, or an appropriate SSH interop library.

**OpenSSH private key:** `BEGIN OPENSSH PRIVATE KEY` is not synonymous with `BEGIN PRIVATE KEY`; the packaging format and encryption policy differ. Do not feed the Base64-decoded bytes into `PKCS8EncodedKeySpec` without proper conversion.

**JSON Web Key (JWK) for Ed25519/Ed448:** uses `kty="OKP"`, `crv="Ed25519"` or `"Ed448"`; the `x` field is Base64url of the **raw public key**, and `d` (if present) holds secret material in corresponding raw seed form per profile. JWK **is not SPKI/PKCS#8 DER**. Specifically, never serialize/log `d` when only the public key is needed.

**X.509 certificates:** `CertificateFactory.getInstance("X.509")` reads DER/PEM certificates, and `getPublicKey()` yields a `PublicKey` object exportable as SPKI. Certificates additionally carry identity, CA signatures, validity periods, and trust policies; **a bare public key does not prove identity**.

**Avoid equating interop with trust:** being able to parse SPKI or JWK **does not prove which user/partner owns the key**. Certificate chain verification, trust anchors, pinning, or key identity management must be designed separately per protocol.

## 12. Protecting Secret Keys When Working with Raw/PKCS#8

Exporting the seed via `getBytes()` or PKCS#8 via `getEncoded()` places **secret material into application memory**. Requirements to consider:

- **Never log secrets:** even when debugging import errors, log only algorithm, format, length (if permitted), and error codes; never print seeds, private DER, private PEM, or sensitive full exception payloads.
- **Minimize exports:** if a provider/HSM keeps keys non-exportable, sign/verify through the provider directly; never switch providers just to extract the seed.
- **Storage and transit policies:** use key management, ACLs, encryption at rest, backup/rotation, and secure channels; Base64/PEM provides no security.
- **Do not put private `byte[]` into `String`:** immutable strings make lifecycle control and data erasure difficult; if you must handle bytes, minimize copies and keep scopes short.
- **Consider `Arrays.fill` for your own buffers:** can clear some application-owned `byte[]` after use; there is no guarantee of wiping every copy inside providers, GC, native memory, or JIT.
- **Do not return raw seeds alongside public keys in the same API response:** clearly separate access rights, DTOs, and data paths.
- **Enforce cryptographic input validation:** check algorithm, length, canonical encoding, and protocol constraints; do not rely merely on a DER parser not throwing.
- **Signatures must be verified against exact messages and exact algorithms:** creating a `PublicKey` object does not ensure the key source is trusted.

**Remember:** raw/DER/PEM are **format** questions; security depends on key access rights, algorithms, trust models, and secret management.

## 13. Common Mistakes, Causes, and Fixes

**Mistake 1 — "`getEncoded()` returns 32 raw public bytes."**  
False for `EdECPublicKey` on typical providers: `getFormat() == "X.509"` and the bytes are **SPKI DER**. If the protocol needs raw, convert `getPoint()` to RFC 8032 representation properly.

**Mistake 2 — "`getEncoded()` and `getBytes()` on EdECPrivateKey are identical."**  
False: `getEncoded()` may return **PKCS#8 DER**, whereas `getBytes()` (if present) returns the **raw seed**. Both contain secret data yet have different structures.

**Mistake 3 — "32 bytes can be Ed25519 public or private interchangeably."**  
False. Public points and private seeds share the same length yet have completely different meanings and privileges. You must determine the type from schema/protocol.

**Mistake 4 — "Slicing the first 12 bytes off SPKI is a standard conversion."**  
No. That is an assumption about one observed DER output, not an ASN.1 parser. Use `KeyFactory` or a standard library, never hardcoded offsets.

**Mistake 5 — "`X509EncodedKeySpec` can accept certificate DER."**  
No. It is for **SPKI DER**, while certificates must be parsed using `CertificateFactory`.

**Mistake 6 — "PEM is a raw key after Base64 decoding."**  
No. With standard `PUBLIC KEY` or `PRIVATE KEY` labels, Base64 decoding yields the corresponding **DER container**.

**Mistake 7 — "PKCS#8 always has a password."**  
False. `BEGIN PRIVATE KEY` is typically **unencrypted** PKCS#8. `BEGIN ENCRYPTED PRIVATE KEY` must be decrypted properly before importing.

**Mistake 8 — "Being unable to export the seed means the key is unusable."**  
False. A provider can allow signing with the private key while forbidding private material export; this is usually a protection policy.

**Mistake 9 — "Ed25519 can be replaced by X25519 because of the same curve and 32 bytes."**  
False. Ed25519 is EdDSA signing, while X25519 is key exchange; key formats, algorithm identifiers, and usage differ.

**Mistake 10 — "Having a raw point means KeyFactory must accept any bytes."**  
False. The point needs valid encoding and may require value/canonicality/security checks per provider/protocol.

**Mistake 11 — "Just comparing `byte[]` of two DERs proves keys are identical across all providers."**  
Not necessarily. Two valid encodings can differ in metadata/encoding; for interop, inspect key material, verify algorithm, and use test signatures when appropriate. `Arrays.equals(...)` in the article verifies only the tested provider.

**Mistake 12 — "Posting a private PEM on a bug tracker to reproduce an issue."**  
No. Use only freshly generated demo keys and never place production secrets into logs, tickets, chats, or public files.

**Mistake 13 — "From `getY()` BigInteger you can directly call `toByteArray()` for raw."**  
No. `BigInteger.toByteArray()` defaults to **big-endian with a sign byte**, whereas RFC 8032 raw public uses **little-endian with the x-odd bit in the final byte**. Encode with the right byte order, length, and sign bit.

## 14. Self-Check Exercises

**Question 1.** A raw Ed25519 public key is 32 bytes. Is calling `new X509EncodedKeySpec(rawBytes)` valid?  
**Answer:** No. `X509EncodedKeySpec` requires **SPKI DER**. Raw must be decoded into `EdECPoint` and paired with `NamedParameterSpec.ED25519`/`EdECPublicKeySpec` or handled via an appropriate library.

**Question 2.** How many bytes are an Ed448 private seed and raw public key each?  
**Answer:** **57 bytes**, though they are two distinct values with different purposes.

**Question 3.** Does `EdECPrivateKey.getBytes()` always return a raw seed?  
**Answer:** Not guaranteed: it returns `Optional<byte[]>` and can be empty if the implementation disallows export.

**Question 4.** Does SPKI DER contain the algorithm name?  
**Answer:** It contains algorithm information as an **ASN.1 AlgorithmIdentifier/OID**, such as `1.3.101.112` for Ed25519.

**Question 5.** What does a `BEGIN PUBLIC KEY` PEM become after Base64 decoding?  
**Answer:** **SPKI DER**, not a 32/57-byte raw point.

**Question 6.** Can `BEGIN CERTIFICATE` be imported as an SPKI `PUBLIC KEY`?  
**Answer:** No. A certificate is a larger structure parsed with `CertificateFactory`.

**Question 7.** What is the problem with using `BigInteger.toByteArray()` to export a raw Ed25519 point?  
**Answer:** Byte order and sign byte can be wrong; raw requires little-endian, fixed length, and the x-odd bit at the end.

**Question 8.** Why should raw seeds not be stored as Base64 in logs?  
**Answer:** Base64 is not security encryption; recovering the seed is trivial and can lead to forged signatures.

**Question 9.** Can a PKCS#8 DER private key be imported directly via `EdECPrivateKeySpec`?  
**Answer:** No. Use `PKCS8EncodedKeySpec` for DER; if you need the raw seed, decode the format properly first.

**Question 10.** Why is the stdout `rejectRawAsDER=true` useful?  
**Answer:** It demonstrates that the provider catches confusing **raw key bytes** with an **ASN.1 DER container**, rather than guessing from length.

**Question 11.** Is an SSH public key `ssh-ed25519 AAAA...` Base64-encoded SPKI DER?  
**Answer:** No. SSH uses its own wire format, requiring a dedicated decoder or interop library.

**Question 12.** Does a successfully imported public key prove who the sender is?  
**Answer:** No. You must bind the key to an identity/protocol trust policy, certificate chain/pinning where applicable.

## 15. Checklist When Building an EdEC Key Import/Export System

- [ ] Interface/API docs **clearly state whether input is raw, SPKI DER, PKCS#8 DER, PEM, certificate, SSH, or JWK**.
- [ ] `Ed25519` and `Ed448` are distinguished; `X25519`/`X448` are never substituted for EdDSA.
- [ ] For raw public: curve parameter, 32/57 length, point encoding/canonicality rules, and a trusted parser are present.
- [ ] For raw private: seed protection policy, 32/57 length, and `EdECPrivateKeySpec` API when import is genuinely needed.
- [ ] For SPKI: use `X509EncodedKeySpec`; never strip DER headers manually.
- [ ] For PKCS#8: use `PKCS8EncodedKeySpec` for decrypted forms; never assume all PKCS#8 is encrypted.
- [ ] For PEM: verify label, Base64 decode, enforce size limits, and only then parse the DER structure properly.
- [ ] For certificates: use `CertificateFactory` and perform application-appropriate trust checks.
- [ ] Handle `getEncoded() == null` and `EdECPrivateKey.getBytes().isEmpty()` when providers disallow export.
- [ ] Never log raw seeds, PKCS#8 private DER, private PEMs, or JWKs containing `d`.
- [ ] Have round-trip tests (generate → export/import → sign/verify) on the real JDK/provider.
- [ ] Have negative tests: raw mistaken for DER, wrong algorithm, wrong length, wrong PEM label, invalid points, modified data.
- [ ] Never equate "key parsed" with trust; enforce policies determining key ownership, trust origin, and rotation.
- [ ] For critical applications, prefer providers/keystores/HSMs and maintained ASN.1 libraries instead of writing homemade decoders.

## 16. Standard Documentation Still Applicable

- [OpenJDK JEP 339 — Edwards-Curve Digital Signature Algorithm (EdDSA)](https://openjdk.org/jeps/339): Java 15 added Ed25519/Ed448 and corresponding APIs.
- [Java SE 25 — `EdECPrivateKey`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/security/interfaces/EdECPrivateKey.html): `getBytes()` returns `Optional<byte[]>`, seed may not be exportable.
- [Java SE 25 — `EdECPublicKey`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/security/interfaces/EdECPublicKey.html): `getPoint()` and curve info for public keys.
- [Java SE 25 — `EdECPrivateKeySpec`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/security/spec/EdECPrivateKeySpec.html): spec holding raw private key material and named parameters.
- [Java SE 25 — `EdECPublicKeySpec`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/security/spec/EdECPublicKeySpec.html): spec representing public key via `EdECPoint`.
- [Java SE 25 — `Key.getEncoded()/getFormat()`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/security/Key.html): encoded form concepts, `"X.509"`/`"PKCS#8"`, and non-exportable cases.
- [Java SE 25 — `X509EncodedKeySpec`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/security/spec/X509EncodedKeySpec.html) and [`PKCS8EncodedKeySpec`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/security/spec/PKCS8EncodedKeySpec.html): importing DER structures, not raw bytes.
- [RFC 8032 — EdDSA: Ed25519 and Ed448](https://www.rfc-editor.org/rfc/rfc8032): raw seed/public sizes, point encoding, and signature rules.
- [RFC 8410 — Algorithm Identifiers for Ed25519, Ed448, X25519, and X448](https://www.rfc-editor.org/rfc/rfc8410): OIDs, SubjectPublicKeyInfo, private key ASN.1, and X.509/PKCS#8 representations.