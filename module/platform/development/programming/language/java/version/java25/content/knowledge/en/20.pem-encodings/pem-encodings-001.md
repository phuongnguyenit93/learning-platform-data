# Purpose and Preview Status of PEM Encodings of Cryptographic Objects in JDK 25

## Lesson Objectives

**PEM (Privacy-Enhanced Mail)** is a text format used to exchange binary cryptographic data such as public keys, private keys, X.509 certificates, and certificate revocation lists (CRLs). PEM wraps Base64-encoded binary data with header and footer labels, for example `-----BEGIN CERTIFICATE-----` and `-----END CERTIFICATE-----`.

Before JDK 25, Java applications typically had to combine multiple APIs to convert between PEM text, DER bytes, `KeySpec`, `KeyFactory`, `CertificateFactory`, and key/certificate objects. **JEP 470 — PEM Encodings of Cryptographic Objects** introduces a unified API in the `java.security` package to encode and decode common cryptographic objects.

The feature first appeared as a **preview in JDK 25**. By JDK 27, the API is still in its third preview under JEP 538. Across preview iterations, the API names and data types changed; the current examples in this lesson use the JDK 27 API, while the JDK 25 history section only helps identify differences when upgrading.

After this lesson, you will be able to:

1. Explain that PEM is a text transport format for binary cryptographic data, not an encryption algorithm.
2. State the goal of JEP 470 and the preview status of the API in JDK 25.
3. Identify common PEM types such as `CERTIFICATE`, `PUBLIC KEY`, `PRIVATE KEY`, and `ENCRYPTED PRIVATE KEY`.
4. Use `PEMEncoder` and `PEMDecoder` in the current JDK 27 preview API.
5. Encode and decode `PrivateKey`, `PublicKey`, `KeyPair`, `X509Certificate`, and `X509CRL`.
6. Handle PEM types that do not have a corresponding cryptographic class via `PEM`.
7. Encrypt/decrypt password-protected PKCS #8 private keys.
8. Distinguish PEM decoding from certificate validation, signature verification, and trust chain checking.
9. Compile and run the correct preview version corresponding to the JDK in use.
10. Recognize API changes across JDK 25, JDK 26, and JDK 27 to avoid copying old preview code into a newer runtime.

> **Current status as of JDK 27:** PEM Encodings of Cryptographic Objects remains a preview API, in its third preview under JEP 538. JDK 25 used JEP 470 (first preview), and JDK 26 used JEP 524 (second preview). Do not treat this API as a permanent Java SE API, and do not assume JDK 25 preview source code will compile verbatim on JDK 27.

## 1. What Problem Does PEM Solve?

Many systems are convenient only when exchanging data in ASCII text form. Meanwhile, keys and certificates are typically stored as binary ASN.1/DER structures. PEM combines two parts:

1. **Type label:** indicates the kind of data contained in the block.
2. **Base64 content:** represents the binary data as text.

Example structure:

~~~text
-----BEGIN CERTIFICATE-----
MIIC...Base64 data...
...more Base64 data...
-----END CERTIFICATE-----
~~~

PEM commonly appears in:

- Certificate Authorities (CAs) issuing certificate chains.
- TLS servers/clients configuring certificates and private keys.
- Key and secret management systems.
- Tools such as OpenSSL and certificate management infrastructure.
- Security devices, HSMs, or tokens that need to exchange certificate/key material.

PEM does not define a new cryptographic algorithm. It is a text format for packaging and exchanging binary data according to standard structures such as X.509 and PKCS #8.

### 1.1. What Applications Typically Had to Do Manually

When handling PEM manually with low-level APIs, code typically had to:

- Locate the header/footer and extract the type label.
- Extract the inner Base64 content.
- Decode Base64 into DER bytes.
- Select the appropriate `KeyFactory`, `CertificateFactory`, or `KeySpec`.
- Construct `PublicKey`, `PrivateKey`, `X509Certificate`, or `X509CRL`.
- Separately handle password-encrypted private keys.
- Handle PEM types that have no corresponding Java class.

The PEM API consolidates these common operations into `PEMEncoder` and `PEMDecoder`. Applications must still decide security policies, providers, algorithms, and how to validate data after decoding.

## 2. Common PEM Types

| PEM label | Typical content | Possible Java type |
|---|---|---|
| `CERTIFICATE` | DER-encoded X.509 certificate | `X509Certificate` |
| `X509 CRL` | Certificate Revocation List | `X509CRL` |
| `PUBLIC KEY` | Public key per X.509 SubjectPublicKeyInfo | `PublicKey` or `X509EncodedKeySpec` |
| `PRIVATE KEY` | Unencrypted PKCS #8 private key | `PrivateKey`, `KeyPair` if a public key is also present, or `PKCS8EncodedKeySpec` |
| `ENCRYPTED PRIVATE KEY` | Password-protected PKCS #8 private key | `EncryptedPrivateKeyInfo`, or `PrivateKey`/`KeyPair` when the decoder is configured for decryption |
| Other label | PEM type without a corresponding Java class | General `PEM` |

Do not infer the algorithm solely from the PEM label. For example, `PUBLIC KEY` can represent RSA, EC, EdDSA, or another algorithm supported by the provider. After decoding, inspect the key type and algorithm using the object's API:

~~~java
System.out.println(publicKey.getAlgorithm());
System.out.println(publicKey.getFormat());
~~~

### 2.1. Distinguishing PRIVATE KEY and ENCRYPTED PRIVATE KEY

- `PRIVATE KEY` is typically an unencrypted PKCS #8 PrivateKeyInfo.
- `ENCRYPTED PRIVATE KEY` is an EncryptedPrivateKeyInfo structure per PKCS #8, containing the algorithm information and parameters needed for decryption.

**Base64 is not security encryption.** Anyone with the `PRIVATE KEY` PEM content can recover the key bytes if no other protection layer exists. Placing a private key inside PEM alone does not protect it with a password.

### 2.2. How Do PEM and DER Differ?

| Criterion | DER | PEM |
|---|---|---|
| Data form | Binary ASN.1 encoding | Base64 text surrounded by header/footer |
| Used for | Representing cryptographic structures | Exchanging/storing in text-oriented environments |
| Core content | DER bytes | Base64 of binary data |
| Security | Not self-encrypting | Not self-encrypting |
| Relationship | Can be the data inside PEM | Wraps binary data such as DER |

PEM is not synonymous with DER; PEM is the outer text layer, while DER is typically the inner binary structure.

## 3. Goals of JEP 470 in JDK 25

JEP 470 introduced the APIs:

- `PEMEncoder`: encodes cryptographic objects into PEM text or byte arrays.
- `PEMDecoder`: decodes PEM into cryptographic objects.
- `DEREncodable`: preview interface representing an object convertible to/from binary DER form.
- `PEMRecord`: represents a PEM type and Base64 content when you do not want or cannot convert it into a strongly typed Java cryptographic object.

The API belongs to module `java.base`, package `java.security`; no external dependencies are required to access these classes in the corresponding JDK.

JDK 25 introduced the API as a preview. Preview APIs may change or be removed before becoming permanent. Therefore, JEP 470 is the milestone that introduced the API, not proof that JDK 25 method signatures remain stable for all subsequent JDK releases.

### 3.1. Preview History and API Changes

| JDK | JEP | Status | Key points to remember |
|---|---|---|---|
| **JDK 25** | JEP 470 | First preview | Uses `DEREncodable`, `PEMRecord`, `withFactory(Provider)` |
| **JDK 26** | JEP 524 | Second preview | `PEMRecord` renamed to `PEM`; expanded encoding/decoding support for `KeyPair` and `PKCS8EncodedKeySpec` |
| **JDK 27** | JEP 538 | Third preview | `DEREncodable` renamed to `BinaryEncodable`; `PEM` is a class; provider method is `withFactoriesOf`; includes preview `CryptoException` |

In JDK 27, the API still carries the preview mark in JavaDoc. Therefore, the code examples in the following sections use the current JDK 27 API rather than the old JDK 25 preview names.

### 3.2. Why Did the API Names Change?

`DEREncodable` was renamed to `BinaryEncodable` because the API represents binary data that may not be limited strictly to DER. The new name describes the broader role of the interface.

`PEMRecord` in JDK 25 was a record containing type, Base64 content, and leading data. Across subsequent previews, the API moved to the `PEM` class to manage binary content and defensive copying more clearly.

`withFactory(Provider)` was renamed to `withFactoriesOf(Provider)` in JDK 27 to express that the provider is used for both `KeyFactory` and `CertificateFactory`.

These are meaningful changes when upgrading from JDK 25. Do not take a snippet with `DEREncodable` or `PEMRecord` and expect it to compile directly with JDK 27.

## 4. Configuring Preview for the Right JDK Version

Preview APIs must be enabled at both compile time and runtime. Use the matching JDK release for both steps.

### 4.1. Trying the JDK 25 API

With JDK 25, use the JDK 25 compiler and runtime:

~~~bash
javac --enable-preview --release 25 -d out src/PemExample.java
java --enable-preview -cp out PemExample
~~~

The JDK 25 API has the names `DEREncodable`, `PEMRecord`, and `withFactory(Provider)`. These names are only used in sources targeting JDK 25 preview.

### 4.2. Using the Current JDK 27 API

The hands-on examples in this lesson use the JDK 27 API:

~~~bash
javac --enable-preview --release 27 -d out src/PemExample.java
java --enable-preview -cp out PemExample
~~~

JDK 27 uses `BinaryEncodable`, `PEM`, and `withFactoriesOf(Provider)`. The preview classes/methods still require `--enable-preview`.

### 4.3. Do Not Mix Preview Class Files Across Releases

Preview features are tied to a specific release. Do not compile preview code with JDK 25 and then run it on JDK 27 as if preview APIs never change. When upgrading JDKs:

1. Select the right target JDK compiler/runtime.
2. Read the preview JavaDoc for that release.
3. Update interface/class/method names that changed.
4. Recompile with `--enable-preview`.
5. Run tests using the matching release and preview flag.
6. Verify providers, key formats, and interoperability with external systems.

If an application cannot accept preview APIs in production, continue using an appropriate stable Java API or a maintained PEM library compatible with your project's security policy until the API is finalized.

## 5. Using PEMEncoder and PEMDecoder in JDK 27

The two main classes provide factory methods:

- `PEMEncoder.of()`
- `PEMDecoder.of()`

Both classes are immutable and thread-safe according to JavaDoc. Instances that do not hold secret configuration can be reused across multiple operations. Configuration methods such as `withEncryption`, `withDecryption`, and `withFactoriesOf` return a configured instance.

Example encoding and decoding a private key:

~~~java
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.PEMDecoder;
import java.security.PEMEncoder;
import java.security.PrivateKey;

public final class PemKeyExample {

    public static void main(String[] args) throws Exception {
        KeyPairGenerator generator =
                KeyPairGenerator.getInstance("Ed25519");
        KeyPair original = generator.generateKeyPair();

        PEMEncoder encoder = PEMEncoder.of();
        String privatePem = encoder.encodeToString(original);

        PrivateKey decoded = PEMDecoder.of()
                .decode(privatePem, PrivateKey.class);

        System.out.println(decoded.getAlgorithm());
        System.out.println(decoded.getFormat());
    }
}
~~~

JDK 27 supports `KeyPair` under the `PRIVATE KEY` PEM label, following the PKCS #8 v2.0 OneAsymmetricKey structure. When decoding, you can request `KeyPair.class` if the content contains both a private key and a public key.

### 5.1. Encoding and Decoding a Public Key

~~~java
String publicPem = PEMEncoder.of().encodeToString(original.getPublic());

PublicKey decodedPublic = PEMDecoder.of()
        .decode(publicPem, PublicKey.class);
~~~

The PEM label is typically `PUBLIC KEY`, representing X.509 SubjectPublicKeyInfo. Do not confuse this with other specialized public key formats.

### 5.2. Decoding Certificates and CRLs

~~~java
X509Certificate certificate = PEMDecoder.of()
        .decode(certificatePem, X509Certificate.class);

X509CRL crl = PEMDecoder.of()
        .decode(crlPem, X509CRL.class);
~~~

The decoder creates the corresponding Java object if the PEM type and provider support it. This is a parsing/decoding step. It does not prove that the certificate is trusted by a CA, within its validity period, matches a hostname, or is permitted for a specific purpose.

### 5.3. Specifying the Return Type When Decoding

Use the `decode(String, Class)` or `decode(InputStream, Class)` overload to request a specific type:

~~~java
PrivateKey privateKey = PEMDecoder.of()
        .decode(privateKeyPem, PrivateKey.class);

X509Certificate certificate = PEMDecoder.of()
        .decode(certificatePem, X509Certificate.class);
~~~

If the requested class is incompatible with the PEM type or content, the decoder may throw `ClassCastException`. If there is no PEM data or the data is invalid, the decoder may throw `IllegalArgumentException`; when using `InputStream`, `IOException` or `EOFException` may also occur.

## 6. Encrypting a Private Key with a Password

JDK 27 allows creating an encoder configured to encrypt private keys:

~~~java
char[] password = obtainPasswordFromSecretStore();

try {
    PEMEncoder encryptedEncoder =
            PEMEncoder.of().withEncryption(password);

    String encryptedPem =
            encryptedEncoder.encodeToString(privateKey);
} finally {
    Arrays.fill(password, '\0');
}
~~~

The configured encoder returns PEM data with the `ENCRYPTED PRIVATE KEY` label. This is the password-protected PKCS #8 private key format.

JDK 27 supports encryption for:

- `PrivateKey`
- `KeyPair`
- `PKCS8EncodedKeySpec`

Other object types cannot be encrypted with an encoder instance configured via `withEncryption`; an unsuitable operation may throw `IllegalArgumentException`.

### 6.1. Decrypting an Encrypted Private Key

~~~java
char[] password = obtainPasswordFromSecretStore();

try {
    PEMDecoder decryptingDecoder =
            PEMDecoder.of().withDecryption(password);

    PrivateKey privateKey = decryptingDecoder.decode(
            encryptedPrivatePem,
            PrivateKey.class
    );
} finally {
    Arrays.fill(password, '\0');
}
~~~

If the PEM also contains the public key in a OneAsymmetricKey structure, you can request `KeyPair.class`.

If the decoder is not configured with `withDecryption`, an `ENCRYPTED PRIVATE KEY` PEM type is returned as `EncryptedPrivateKeyInfo`. When configured for decryption, the decoder can decode both unencrypted and encrypted PEMs.

### 6.2. Do Not Assume the Default Algorithm

`PEMEncoder.withEncryption(char[])` uses the default algorithm defined by the `jdk.epkcs8.defaultAlgorithm` security property and the default parameters of the selected provider.

If interoperability with other systems is required:

- Check the security property and provider in use.
- Test decoding files generated by external tools.
- Verify that the algorithm, KDF, and encryption parameters are compatible.
- Use `EncryptedPrivateKeyInfo` overloads that control the algorithm/parameters if the use case requires a specific configuration.
- Do not assume all providers use the same default algorithm or the same parameter set.

The password is passed as a `char[]`, and the API clones/stores a copy inside the configured instance. Clearing the application-owned array with `Arrays.fill` does not clear the internal copy inside the encoder/decoder. Keep password-holding instances short-lived, do not register them as long-lived singletons, and never log passwords.

## 7. Using a Specific Provider When Decoding

JCA uses providers to supply cryptographic services. If your environment has a custom provider or needs to enforce a vetted provider, JDK 27 offers:

~~~java
Provider provider = Security.getProvider("MyCryptoProvider");

PEMDecoder decoder = PEMDecoder.of()
        .withFactoriesOf(provider);

PrivateKey privateKey = decoder.decode(
        privateKeyPem,
        PrivateKey.class
);
~~~

`withFactoriesOf(Provider)` configures the provider used for `KeyFactory` and `CertificateFactory` when creating the corresponding objects. It does not mean all cryptographic operations across the application automatically switch to that provider.

Before using a provider:

- Confirm the provider is installed/registered and provides the required algorithms.
- Check FIPS or compliance policies if required by the system.
- Test key algorithms, certificate formats, and encrypted private keys.
- Handle cases where the provider does not support a specific algorithm or parameter set.

## 8. Handling PEM Types Without a Corresponding Java Class

Not every PEM label has a corresponding cryptographic object class in Java. For example, certain certificate requests or CMS structures may not map directly to a Java class.

In JDK 27, the decoder returns `PEM` for PEM types that cannot be represented as a specific cryptographic object.

~~~java
BinaryEncodable decoded = PEMDecoder.of().decode(pemText);

if (decoded instanceof PEM rawPem) {
    System.out.println(rawPem.type());

    byte[] base64Content = rawPem.content();
    byte[] binaryContent = rawPem.decode();
    byte[] leadingData = rawPem.leadingData();
}
~~~

Key methods:

- `type()`: the PEM label, excluding the BEGIN/END syntax.
- `content()`: the Base64 content.
- `decode()`: decodes the Base64 content into a byte array.
- `leadingData()`: data preceding the PEM header in the input, if any.

For PEM types without a Java API, applications can preserve the data in general form or pass the bytes to a vetted specialized parser.

### 8.1. Do Not Treat General PEM as Validated Cryptographic Data

The `PEM` class can hold a type and Base64 content, but that does not prove the content matches the type. The JavaDoc explicitly states that constructing a general `PEM` does not validate whether the type conforms to RFC 7468 or whether the content actually corresponds to the label.

When processing PEM from an untrusted or unknown source:

1. Limit the input size.
2. Check the PEM type against an allowlist for the use case.
3. Decode Base64 and parse using an API appropriate for the expected structure.
4. Verify signatures, algorithms, and required constraints.
5. Do not accept an arbitrary PEM label merely because the parser returned an object.

### 8.2. Note on Leading Data

The decoder may preserve non-PEM data preceding the header in `leadingData()` when returning a general `PEM`. However, when `PEMEncoder` encodes a `PEM` object, `leadingData` is not included in the output.

If the application needs to preserve metadata or text preceding the PEM block, store and handle that part separately. Do not assume an encode/decode round trip preserves all content outside the PEM block.

## 9. The Preview API Does Not Replace PKI Validation

`PEMDecoder` can create an `X509Certificate`, but successful parsing does not mean the certificate is trustworthy.

After decoding a certificate, a PKI workflow must still check:

- Is the certificate signature valid?
- Does the certificate chain lead to a configured trust anchor?
- Is the certificate within its `notBefore`/`notAfter` validity period?
- Are Key Usage and Extended Key Usage appropriate?
- Does the Subject Alternative Name match the hostname being verified?
- Has the certificate been revoked according to CRL/OCSP policy?
- Do the algorithm and key size comply with current policy?

For example, `certificate.checkValidity()` only checks the validity dates:

~~~java
certificate.checkValidity();
~~~

It does not replace PKIX path validation, hostname verification, or trust policies. Use `CertPathValidator`, `TrustManager`, `KeyStore`, and APIs suited to your application's purpose.

**PEM is a transport format layer.** It does not authenticate identity, verify signatures, or decide whether a certificate is trusted.

## 10. Supported APIs and Limitations

According to the JDK 27 API, the main supported types include:

| Object | PEM output | Notes |
|---|---|---|
| `X509Certificate` | `CERTIFICATE` | X.509 certificate |
| `X509CRL` | `X509 CRL` | Revocation list |
| `PublicKey` | `PUBLIC KEY` | X.509 SubjectPublicKeyInfo |
| `PrivateKey` | `PRIVATE KEY` | PKCS #8 |
| Encrypted `PrivateKey` | `ENCRYPTED PRIVATE KEY` | When the encoder has encryption enabled |
| `KeyPair` | `PRIVATE KEY` | PKCS #8 v2 OneAsymmetricKey |
| `X509EncodedKeySpec` | `PUBLIC KEY` | Key specification |
| `PKCS8EncodedKeySpec` | `PRIVATE KEY` | Key specification |
| `EncryptedPrivateKeyInfo` | `ENCRYPTED PRIVATE KEY` | Encrypted PKCS #8 |
| `PEM` | Per `PEM.type()` | General content |

Implementations may support additional PEM types or `BinaryEncodable` objects. Do not assume every provider/runtime supports the exact same set of extended formats.

### 10.1. InputStream and Error Handling

When using `decode(InputStream)`:

- The decoder reads until the end of the PEM footer or the end of the stream.
- If an I/O error occurs, the stream position may become inconsistent.
- The JavaDoc recommends not continuing to decode on the same stream after an I/O error.
- If no PEM data is found or the stream ends unexpectedly, `EOFException` may be thrown.
- Syntax or data errors may cause `IOException` or `IllegalArgumentException`.

For `String` input, data is read as UTF-8. If the data source is a file, open the stream with a clear lifecycle and limit the file size before parsing.

## 11. Hands-on Example: KeyPair Round Trip

The following example uses the current JDK 27 API. It generates an Ed25519 key pair, encodes it into PEM, and decodes it back.

~~~java
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.PEMDecoder;
import java.security.PEMEncoder;
import java.security.PublicKey;
import java.util.Arrays;

public final class PemRoundTrip {

    public static void main(String[] args) throws Exception {
        KeyPairGenerator generator =
                KeyPairGenerator.getInstance("Ed25519");

        KeyPair original = generator.generateKeyPair();

        PEMEncoder encoder = PEMEncoder.of();
        String privatePem = encoder.encodeToString(original);
        String publicPem = encoder.encodeToString(original.getPublic());

        PEMDecoder decoder = PEMDecoder.of();

        KeyPair decodedPair =
                decoder.decode(privatePem, KeyPair.class);

        PublicKey decodedPublic =
                decoder.decode(publicPem, PublicKey.class);

        if (!Arrays.equals(
                original.getPublic().getEncoded(),
                decodedPair.getPublic().getEncoded())) {
            throw new IllegalStateException("KeyPair mismatch");
        }

        if (!Arrays.equals(
                original.getPublic().getEncoded(),
                decodedPublic.getEncoded())) {
            throw new IllegalStateException("Public key mismatch");
        }

        System.out.println("PEM encode/decode succeeded");
    }
}
~~~

This exercise verifies encode/decode and compares public key bytes. Never print private key PEMs to the console or CI logs.

## 12. Hands-on Example: Encrypting a Private Key with a Password

~~~java
import java.security.KeyPair;
import java.security.PEMDecoder;
import java.security.PEMEncoder;
import java.util.Arrays;

public final class EncryptedPemRoundTrip {

    public static KeyPair roundTrip(
            KeyPair keyPair,
            char[] password) {

        try {
            PEMEncoder encoder =
                    PEMEncoder.of().withEncryption(password);

            String encryptedPem =
                    encoder.encodeToString(keyPair);

            PEMDecoder decoder =
                    PEMDecoder.of().withDecryption(password);

            return decoder.decode(encryptedPem, KeyPair.class);
        } finally {
            Arrays.fill(password, '\0');
        }
    }
}
~~~

In production, `password` must come from a secret manager or an appropriate secret provisioning mechanism. The example above only illustrates the API flow. Because the encoder/decoder clones and retains a copy of the password in the configured instance, clearing the input array does not immediately clear internal copies. Keep these instances short-lived and avoid logging or caching them.

## 13. Common Errors

| Symptom | Cause | Resolution |
|---|---|---|
| Compiler reports preview API disabled | Preview is not enabled | Use `--enable-preview` with the matching JDK |
| JDK 25 does not recognize `BinaryEncodable` | JDK 25 uses the name `DEREncodable` | Use the API matching the release or upgrade the JDK and migrate |
| JDK 27 does not recognize `PEMRecord` | The current name is `PEM` | Switch to `PEM` and `BinaryEncodable` |
| JDK 27 does not have `withFactory` | The current method is `withFactoriesOf` | Update source for JDK 27 |
| Decode returns `PEM` instead of `PrivateKey` | PEM type is unmapped or mismatched | Check the label, encoding, and corresponding parser |
| `ClassCastException` | Requested class does not match the PEM type | Use the right class or decode generally |
| PEM header not found | Input does not contain a valid PEM block | Check file, encoding, and delimiters |
| Encrypted key decoding fails | Wrong password, incompatible algorithm/provider, or corrupted data | Check the password and security provider |
| Certificate decodes successfully but TLS still fails | Parsing does not verify trust/hostname | Perform PKIX validation and hostname verification |
| Unknown PEM content accepted | Generic `PEM` only preserves label/content | Check allowlist and parse payload per standard |
| PEM encoding drops leading text | `PEMEncoder` does not output `leadingData` | Store out-of-band metadata separately |
| Runs on JDK 25 but fails to compile on JDK 27 | APIs were renamed between previews | Migrate to `BinaryEncodable`/`PEM`/`withFactoriesOf` |

## 14. Acceptance Test Matrix

| ID | Scenario | Expected result |
|---|---|---|
| P1 | Encode `PublicKey` | Produces PEM label `PUBLIC KEY` |
| P2 | Decode `PUBLIC KEY` to `PublicKey` | Obtains the corresponding public key |
| P3 | Encode `PrivateKey` | Produces PEM label `PRIVATE KEY` |
| P4 | Decode `PRIVATE KEY` to `PrivateKey` | Obtains the corresponding private key |
| P5 | Encode `KeyPair` | Produces PKCS #8 OneAsymmetricKey |
| P6 | Decode `KeyPair` with public component | Can recover `KeyPair` |
| P7 | Encode `X509Certificate` | Produces PEM label `CERTIFICATE` |
| P8 | Decode certificate | Obtains `X509Certificate` |
| P9 | Decode `X509 CRL` | Obtains `X509CRL` |
| P10 | Encode private key with password | Produces `ENCRYPTED PRIVATE KEY` |
| P11 | Decode encrypted key with correct password | Obtains the key |
| P12 | Decode encrypted key with wrong password | Receives an appropriate decryption error |
| P13 | Decode encrypted key without password configured | Receives `EncryptedPrivateKeyInfo` |
| P14 | Decode unsupported PEM type | Receives general `PEM` |
| P15 | Request wrong target class | Receives an appropriate type error |
| P16 | PEM input without header/footer | Decoding fails clearly |
| P17 | PEM with leading data | Inspect `leadingData()` when decoded as `PEM` |
| P18 | Re-encode `PEM` with leading data | Confirm leading data is not automatically included in output |
| P19 | Use a specified provider | `KeyFactory`/`CertificateFactory` selected per provider |
| P20 | Compile/run with JDK 27 preview | Succeeds when preview is enabled for the matching release |
| P21 | Try JDK 25 preview code on JDK 27 | Identify and fix API differences |
| P22 | Certificate parses successfully but chain is untrusted | PKIX validation still rejects per trust policy |

## 15. Security Checklist When Handling PEM

- Accept only PEM types appropriate for the use case.
- Limit file/string size before decoding.
- Do not treat Base64 as encryption or a mechanism for protecting private keys.
- Use `ENCRYPTED PRIVATE KEY` when password-based protection is needed for private key files.
- Retrieve passwords from a secret manager; do not hardcode them in source or CI.
- Do not log PEM private keys, passwords, or raw key bytes.
- Restrict read permissions on private key files and recording/debug files containing sensitive data.
- Verify algorithms/providers when interoperability is required.
- Validate certificate chains, validity, hostnames, key usage, and revocation per policy.
- Do not treat the PEM label as proof that the content matches the label.
- Handle unsupported PEM types using an allowlist and a specialized parser.
- Retain preview APIs only after evaluating compatibility risk; re-test when upgrading JDKs.
- Do not share preview class files across releases.
- Keep password-configured encoder/decoder instances in a short scope.

## 16. Comprehensive Practice Lab

Build a Java utility responsible for reading PEM certificates, public keys, and private keys for an internal TLS application.

Steps:

1. Use JDK 27 and enable preview when compiling/running.
2. Generate an Ed25519 key pair in a test environment.
3. Encode the key pair and public key to PEM.
4. Decode them back using `PEMDecoder` with specific target classes.
5. Encode/decode a test X.509 certificate.
6. Create an encrypted private key PEM using a password from a test secret.
7. Decode using `withDecryption` and handle wrong-password errors.
8. Test an unmapped PEM type to verify the `PEM` fallback.
9. Use `withFactoriesOf` with an appropriate provider if the project has a custom provider.
10. Separate the certificate decoding step from the PKIX validation step.
11. Write tests for P1–P22.
12. Write an upgrade document outlining API differences between JDK 25, 26, and 27.

**Deliverables:** encode/decode source code, test suite, PEM fixtures containing no real secrets, certificate validation test results, preview flags guide, and an API migration table across JDKs.

## 17. Upgrade Checklist from JDK 25 to JDK 27

When upgrading from JDK 25 to JDK 27, check:

- `DEREncodable` changed to `BinaryEncodable`.
- `PEMRecord` changed to `PEM`.
- `withFactory(Provider)` changed to `withFactoriesOf(Provider)`.
- `PEM` in JDK 27 is a class whose content and leading data are defensively copied.
- Preview `CryptoException` is used for cryptographic processing errors.
- Both compile time and runtime use JDK 27's `--enable-preview`.
- Encryption/decryption tests run with real providers and security properties.
- Do not rely on JDK 25 preview code as a stable API.
- Confirm external libraries and build pipelines use the right JDK.

## Official References

- [JEP 470 — PEM Encodings of Cryptographic Objects (JDK 25 Preview)](https://openjdk.org/jeps/470): initial goals and first preview of the API.
- [Oracle JDK 25 Release Notes](https://www.oracle.com/java/technologies/javase/25-relnote-issues.html): confirms PEM Encodings of Cryptographic Objects as a preview API in JDK 25.
- [Oracle Java SE 25 — PEMEncoder](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/security/PEMEncoder.html): encoder API in the first preview.
- [Oracle Java SE 25 — PEMDecoder](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/security/PEMDecoder.html): decoding, PEM types, and provider in JDK 25.
- [JEP 524 — PEM Encodings of Cryptographic Objects (Second Preview)](https://openjdk.org/jeps/524): preview changes in JDK 26.
- [Oracle JDK 26 Release Notes](https://www.oracle.com/java/technologies/javase/26-relnote-issues.html): confirms the second preview in JDK 26.
- [JEP 538 — PEM Encodings of Cryptographic Objects (Third Preview)](https://openjdk.org/jeps/538): third preview in JDK 27.
- [Oracle JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html): confirms JEP 538 remains a preview API in JDK 27.
- [Oracle Java SE 27 — BinaryEncodable](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/security/BinaryEncodable.html): current preview interface.
- [Oracle Java SE 27 — PEM](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/security/PEM.html): handling general PEM types, content, and leading data.
- [Oracle Java SE 27 — PEMEncoder](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/security/PEMEncoder.html): encoding keys, certificates, CRLs, and encrypted private keys.
- [Oracle Java SE 27 — PEMDecoder](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/security/PEMDecoder.html): decoding objects, provider selection, and decryption.
- [Oracle Java SE 27 — Java Cryptography Architecture Reference Guide](https://docs.oracle.com/en/java/javase/27/security/java-cryptography-architecture-jca-reference-guide.html): PEM examples, JCA providers, and integration guidance.
- [RFC 7468 — Textual Encodings of PKIX, PKCS, and CMS Structures](https://www.rfc-editor.org/rfc/rfc7468): PEM text specification for PKIX, PKCS, and CMS structures.
- [RFC 5958 — Asymmetric Key Packages](https://www.rfc-editor.org/rfc/rfc5958): OneAsymmetricKey structure used in PKCS #8 v2.0.
