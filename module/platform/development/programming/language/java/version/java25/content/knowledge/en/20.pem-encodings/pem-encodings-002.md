# PEM Encoding and Decoding Model for Supported Cryptographic Objects

## 1. What Problem Does PEM Solve?

Cryptographic protocols and libraries typically represent keys, certificates, and PKI data in binary form, such as DER-encoded ASN.1 structures. Binary form is suitable for machine processing, but when storing data in configuration files, exchanging it via email, placing it into a secret store, or transferring it between tools, an easily recognizable text representation is more convenient.

**PEM (Privacy-Enhanced Mail)** is a text format that wraps Base64-encoded binary data. A PEM block has header and footer labels indicating the expected object type of the content, such as an X.509 certificate, a public key, or a PKCS #8 private key.

PEM is strictly a representation and transport layer. It does not encrypt content on its own, validate certificate signatures, check trust chains, or prove that a private key belongs to a specific certificate. Base64 is also not a security mechanism. For private keys requiring protection, use the encrypted PKCS #8 form and manage passwords according to an appropriate policy.

Java 25 introduced the PEM API in **JEP 470 — PEM Encodings of Cryptographic Objects (Preview)**. The API consists of `PEMEncoder` and `PEMDecoder` in `java.security`, enabling conversion between supported cryptographic objects and PEM. The feature continued to be updated via JEP 524 in Java 26 and JEP 538 in Java 27; as of the 2026-11-27 reference date, the API remains in preview.

The lesson **PEM Encoding and Decoding Model for Supported Cryptographic Objects** belongs to the **PEM Encodings** chapter of the **JAVA_VERSION_JAVA25** module. The module focuses on Java 25 capabilities still applicable in modern development, including compact source files, module imports, flexible constructor bodies, `ScopedValue`, KDF API, AOT cache, JFR, and JDK upgrade evaluation. This lesson focuses on PEM structure, supported object mappings, the encode/decode API, and security boundaries when integrating with PKI systems.

### Expected Outcomes

After this lesson, you will be able to:

1. Distinguish PEM, Base64, DER, and ASN.1 structures.
2. Read PEM labels and identify the represented data type.
3. Determine which Java objects `PEMEncoder` and `PEMDecoder` support.
4. Encode/decode certificates, CRLs, public keys, private keys, and key pairs.
5. Handle password-protected private keys via encrypted PKCS #8.
6. Recognize that well-formed PEM does not guarantee it contains an object supported by the Java API.
7. Use an appropriate provider when instantiating key or certificate objects.
8. Distinguish the Java 25 preview API from changes in Java 26/27.

> **Feature status:** JEP 470 introduced the PEM API into Java 25 in preview status. Java 26 continued with a second preview via JEP 524; Java 27 continued with a third preview via JEP 538. Do not treat this API as permanent or assume source compatibility across JDK releases. Main examples in this lesson use the current Java 27 API to avoid using old preview API names as templates for new code.

## 2. Structure of a PEM Block

### 2.1. Three Main Parts

A PEM block per RFC 7468 has three parts:

1. **Opening encapsulation boundary:** the line `-----BEGIN LABEL-----`.
2. **Content:** Base64-encoded binary data, typically line-wrapped.
3. **Closing encapsulation boundary:** the line `-----END LABEL-----` with the same label.

Certificate structure example:

```text
-----BEGIN CERTIFICATE-----
MIIB...Base64 portion of DER data...
...subsequent Base64 lines...
-----END CERTIFICATE-----
```

The `CERTIFICATE` label indicates the content is expected to be an X.509 certificate. The Base64 lines represent binary data; the label itself does not verify whether the content is genuinely a certificate.

### 2.2. PEM as a Text Wrapper Around DER

A typical conversion flow:

```mermaid
flowchart LR
    A["Java cryptographic object<br/>X509Certificate / PrivateKey"] --> B["Binary representation<br/>DER / PKCS #8 / X.509"]
    B --> C["Base64"]
    C --> D["PEM boundary + label"]
    D --> E["PEM String or byte[]"]
    E --> F["PEMDecoder"]
    F --> G["Java cryptographic object"]
```

Format layers have distinct roles:

| Component | Role |
|---|---|
| ASN.1 | Describes cryptographic data structures |
| DER | Deterministic binary encoding rules for ASN.1 structures |
| Base64 | Converts binary bytes into text characters |
| PEM | Wraps Base64 with BEGIN/END labels |
| `PEMEncoder` / `PEMDecoder` | Converts between PEM and supported Java objects |

Do not refer to PEM as "key encryption" in the sense of cryptographic encryption. When using only Base64 and boundaries, anyone with access to the file can Base64-decode it to retrieve the binary data.

### 2.3. Common PEM Labels

| Label | Typically represented content | Related objects/formats |
|---|---|---|
| `CERTIFICATE` | X.509 certificate | `X509Certificate` |
| `X509 CRL` | Certificate Revocation List | `X509CRL` |
| `PUBLIC KEY` | Public key per SubjectPublicKeyInfo | `PublicKey`, `X509EncodedKeySpec` |
| `PRIVATE KEY` | Unencrypted PKCS #8 private key | `PrivateKey`, `PKCS8EncodedKeySpec` |
| `ENCRYPTED PRIVATE KEY` | Encrypted PKCS #8 private key | `EncryptedPrivateKeyInfo` or `PrivateKey` after decryption |
| `CERTIFICATE REQUEST` | PKCS #10 certificate signing request | Can be kept as raw PEM if no corresponding Java class exists |
| `PKCS7` / `CMS` | PKCS #7/CMS data package | Requires an API or library appropriate for the content type |

Labels help select how to interpret the data, but are not proof of authenticity. For example, changing the label `PUBLIC KEY` to `CERTIFICATE` does not turn public key bytes into a certificate.

### 2.4. A Single File Can Contain Multiple Blocks

A PEM file can contain multiple consecutive blocks, such as a certificate chain:

```text
-----BEGIN CERTIFICATE-----
...leaf certificate...
-----END CERTIFICATE-----
-----BEGIN CERTIFICATE-----
...intermediate CA certificate...
-----END CERTIFICATE-----
-----BEGIN CERTIFICATE-----
...root CA certificate...
-----END CERTIFICATE-----
```

The order and meaning of each block depend on the protocol or application. A file containing multiple certificates does not by itself prove the chain is trusted or valid. The application must still verify issuer/subject, signatures, validity periods, key usage, trust anchors, and revocation status as required.

### 2.5. Formatting Rules per RFC 7468

For PEM per RFC 7468:

- The BEGIN and END lines must use the exact same label.
- Boundaries have exactly five hyphens on each side.
- Labels are case-sensitive per standard convention.
- Generators should wrap Base64 lines at 64 characters, except the final line.
- Do not emit extra whitespace or custom headers between the boundary and Base64.
- Parsers need to handle different newline conventions and pre-boundary content as specified.

RFC 7468 does not permit legacy-style headers between the boundary and Base64. Strings with `Proc-Type`/`DEK-Info` headers belong to older PEM encryption, not the modern encrypted PKCS #8 form targeted by this API. For encrypted private keys, use the `ENCRYPTED PRIVATE KEY` label and the appropriate PKCS #8 structure.

## 3. Mapping Between PEM and Java Cryptographic Objects

### 3.1. Public Keys: X.509 SubjectPublicKeyInfo

The `PUBLIC KEY` label typically contains the X.509 SubjectPublicKeyInfo structure. This structure includes the key algorithm and public key data. Java can represent it with `PublicKey` or `X509EncodedKeySpec`.

Do not confuse `PUBLIC KEY` with the `RSA PUBLIC KEY` label used by some separate formats. The two labels can represent different ASN.1 structures; do not assume every parser handles them identically.

### 3.2. Private Keys: PKCS #8

The `PRIVATE KEY` label typically represents an unencrypted PKCS #8 structure. PKCS #8 contains algorithm information and private key data in a standardized format, allowing a single API to handle multiple algorithms.

Java can return a specific `PrivateKey` such as `RSAPrivateKey`, `ECPrivateKey`, or the corresponding key type if the provider supports the algorithm and parameters in the data.

### 3.3. Encrypted Private Keys: Encrypted PKCS #8

The `ENCRYPTED PRIVATE KEY` label represents the PKCS #8 `EncryptedPrivateKeyInfo` structure. The content includes encryption algorithm details, required parameters, and ciphertext. The recipient needs the password or corresponding decryption key to recover the private key.

Do not manually add a second Base64 layer or encrypt the PEM string yourself while keeping the same label. Let the API produce the proper encrypted PKCS #8 structure.

### 3.4. Key Pairs and OneAsymmetricKey

`KeyPair` contains both a public key and a private key. When `PEMEncoder` encodes a `KeyPair`, the API uses the PKCS #8 v2.0 `OneAsymmetricKey` structure with the `PRIVATE KEY` label; this structure can carry both the public key and the private key.

Not every `PRIVATE KEY` file contains a public key. When decoding, if the data includes both components and the provider supports it, `PEMDecoder` can return a `KeyPair`; otherwise, it may return only a `PrivateKey`.

### 3.5. Certificates and CRLs

- `X509Certificate` represents an X.509 certificate; it contains a public key, subject, issuer, validity period, and extensions.
- `X509CRL` represents a list of certificates revoked by an issuer.
- PEM only transports these objects; it does not check trust chains, signatures, validity periods, or revocation.

If you need to validate a certificate chain, use appropriate PKI/JSSE APIs such as `CertPath`, `CertPathValidator`, `PKIXParameters`, and a trust store. Do not treat a successful decode operation as a successful certificate verification.

## 4. The PEM API Across Java 25, 26, and 27

### 4.1. Core API Classes

In JDKs with the preview PEM API, the two main classes reside in module `java.base`, package `java.security`:

- `PEMEncoder`: encodes supported cryptographic objects into PEM.
- `PEMDecoder`: parses PEM and reconstructs the corresponding Java object.

JDK 27 also includes:

- `BinaryEncodable`: marker interface for cryptographic objects convertible to/from a binary representation.
- `PEM`: container holding the label, Base64 content, and data preceding the PEM boundary if present.

These classes are preview APIs. When using them, preview must be enabled on the compiler and runtime of the matching release.

### 4.2. API Change History

| JDK | JEP | Status | Notable names/points |
|---|---|---|---|
| Java 25 | JEP 470 | First preview | `DEREncodable`, `PEMRecord`, `withFactory(Provider)` |
| Java 26 | JEP 524 | Second preview | `PEMRecord` renamed to `PEM`; added encoding/decoding support for `KeyPair` and key specs |
| Java 27 | JEP 538 | Third preview | `DEREncodable` renamed to `BinaryEncodable`; `withFactory` renamed to `withFactoriesOf`; `PEM` became a class; added `CryptoException` |

Because the API changed across preview rounds, code compiled with Java 25 should not be expected to compile verbatim with Java 27. Recompile using the exact target JDK and check the renamed APIs.

### 4.3. API Name Correspondence Table

| Java 25 preview | Java 27 preview | Meaning |
|---|---|---|
| `DEREncodable` | `BinaryEncodable` | Object convertible to a binary representation |
| `PEMRecord` | `PEM` | Container for PEM without a corresponding Java cryptographic class |
| `withFactory(Provider)` | `withFactoriesOf(Provider)` | Selects provider for `KeyFactory` and `CertificateFactory` |
| `RuntimeException` in some decoding errors | `CryptoException` | Cryptographic processing error in the newer API |

The Java 25 names are listed to identify source code from that release. Primary examples in the following sections use the current Java 27 API names; if compiling with JDK 25, consult the Java 25 Javadoc and substitute the corresponding JEP 470 names.

### 4.4. Preview Must Be Enabled at Both Compile and Run Time

Example when testing the Java 25 API:

```bash
javac --enable-preview --release 25 PemDemo.java
java --enable-preview PemDemo
```

Example when testing the Java 27 API:

```bash
javac --enable-preview --release 27 PemDemo.java
java --enable-preview PemDemo
```

Do not compile a class with preview on one release and run it on another release's runtime. Preview class files are tied to the compiled release. When upgrading JDKs, update the code per the new JEP and recompile.


## 5. Encoding Objects with `PEMEncoder`

### 5.1. Initializing the Encoder

Create an encoder via the factory method:

```java
PEMEncoder encoder = PEMEncoder.of();
```

`PEMEncoder` is immutable and thread-safe in the current API. An instance can be reused to encode multiple objects with the same configuration. Two main methods:

- `encode(BinaryEncodable)`: returns a `byte[]` containing the PEM.
- `encodeToString(BinaryEncodable)`: returns a `String` containing the PEM.

If writing to a file, choose `byte[]` or `String` depending on your I/O stream. When writing text PEM, use UTF-8 and protect file access permissions if the content includes a private key.

### 5.2. Encoding Certificates and CRLs

Example with a certificate already present in the application:

```java
import java.security.PEMEncoder;
import java.security.cert.X509Certificate;

String certificatePem = PEMEncoder.of().encodeToString(certificate);
```

With a CRL:

```java
import java.security.PEMEncoder;
import java.security.cert.X509CRL;

String crlPem = PEMEncoder.of().encodeToString(crl);
```

The encoder uses the `CERTIFICATE` label for `X509Certificate` and `X509 CRL` for `X509CRL`. The API only converts the representation. It does not confirm that the certificate is trusted by a CA, that the CRL has a valid signature, or that the CRL is up to date.

### 5.3. Encoding a Public Key

Public keys are encoded with the `PUBLIC KEY` label, typically per SubjectPublicKeyInfo:

```java
import java.security.PEMEncoder;
import java.security.PublicKey;

String publicKeyPem = PEMEncoder.of().encodeToString(publicKey);
```

The public key object must have a standard representation supported by the provider. If the key resides in an HSM or is a non-exportable key, encoding may fail because the necessary binary data cannot be extracted. Do not attempt to extract a key from an HSM just to create a PEM if design policy requires the key never to leave the device.

### 5.4. Encoding an Unencrypted Private Key

Example:

```java
import java.security.PEMEncoder;
import java.security.PrivateKey;

String privateKeyPem = PEMEncoder.of().encodeToString(privateKey);
```

The result typically has the `PRIVATE KEY` label and PKCS #8 content. This is sensitive secret data in a form from which the private key can be directly recovered. Use this approach only when an appropriate external protection layer exists, such as an encrypted secret manager, strict filesystem permissions, or a protected transport channel.

Never put `privateKeyPem` into logs, exceptions, metric labels, telemetry, tickets, or debug output. Never commit this file to source control.

### 5.5. Encoding a Key Pair

`KeyPair` holds both a public key and a private key. The Java 27 API can encode it as PKCS #8 v2.0 `OneAsymmetricKey`:

```java
import java.security.KeyPair;
import java.security.PEMEncoder;

String keyPairPem = PEMEncoder.of().encodeToString(keyPair);
```

The label remains `PRIVATE KEY`. The data may contain both the public key and the private key. Do not rely on the label to infer whether a file holds one or two components; decode and inspect the returned object type.

### 5.6. Table of Objects Supported by the Encoder

Per the Java 27 Javadoc, the encoder supports the following main mappings:

| Java Object | PEM Label |
|---|---|
| `X509Certificate` | `CERTIFICATE` |
| `X509CRL` | `X509 CRL` |
| `PublicKey` | `PUBLIC KEY` |
| `PrivateKey` | `PRIVATE KEY` |
| `KeyPair` | `PRIVATE KEY` |
| `X509EncodedKeySpec` | `PUBLIC KEY` |
| `PKCS8EncodedKeySpec` | `PRIVATE KEY` |
| `EncryptedPrivateKeyInfo` | `ENCRYPTED PRIVATE KEY` |
| `PEM` | Label taken from `PEM.type()` |

When the encoder is configured with `withEncryption(char[])`, permitted objects to encrypt are limited to `PrivateKey`, `KeyPair`, and `PKCS8EncodedKeySpec`; they are emitted with the `ENCRYPTED PRIVATE KEY` label. Attempting to encode a certificate or public key using an encoder configured for encryption will throw `IllegalArgumentException`.

Implementations may support additional PEM types. Do not assume an extended label is supported across all JDK vendors/providers; verify against the target runtime.

## 6. Decoding PEM with `PEMDecoder`

### 6.1. Decoding When the Expected Object Type Is Known

Initialize the decoder:

```java
PEMDecoder decoder = PEMDecoder.of();
```

If you know the data is a certificate, specify the target class to avoid casting:

```java
import java.security.PEMDecoder;
import java.security.cert.X509Certificate;

X509Certificate certificate =
    PEMDecoder.of().decode(certificatePem, X509Certificate.class);
```

Similarly, decode a public key:

```java
PublicKey publicKey =
    PEMDecoder.of().decode(publicKeyPem, PublicKey.class);
```

For an unencrypted private key:

```java
PrivateKey privateKey =
    PEMDecoder.of().decode(privateKeyPem, PrivateKey.class);
```

If the requested class does not correspond to the PEM label/content, the API may throw `ClassCastException`. If the PEM is malformed, contains no PEM block, or cannot construct the requested object, you may receive `IllegalArgumentException` or a corresponding cryptographic error.

### 6.2. Decoding by Actual Type When Unknown Ahead of Time

When the data type is not known in advance, call `decode(String)` to obtain a `BinaryEncodable`:

```java
import java.security.BinaryEncodable;
import java.security.PEMDecoder;
import java.security.PrivateKey;
import java.security.PublicKey;
import java.security.KeyPair;

BinaryEncodable decoded = PEMDecoder.of().decode(pemText);

switch (decoded) {
    case PublicKey publicKey ->
        usePublicKey(publicKey);

    case PrivateKey privateKey ->
        usePrivateKey(privateKey);

    case KeyPair keyPair ->
        useKeyPair(keyPair);

    default ->
        handleOtherPemObject(decoded);
}
```

`BinaryEncodable` is a sealed interface, but the list of permitted subtypes is not guaranteed to remain exhaustive across all future versions. Therefore, a `switch` must include a `default` or appropriate catch-all branch. Do not write a switch listing only currently observed subtypes and assume the compiler will always consider it exhaustive.

### 6.3. Common Decode Mapping Table

| PEM Label | Default Decodable Result |
|---|---|
| `CERTIFICATE` | `X509Certificate` |
| `X509 CRL` | `X509CRL` |
| `PUBLIC KEY` | `PublicKey` |
| `PRIVATE KEY` | `PrivateKey`, or `KeyPair` if the data contains a public key and the provider supports it |
| `ENCRYPTED PRIVATE KEY` | `EncryptedPrivateKeyInfo` if decryption is not configured; `PrivateKey`/`KeyPair` when decryption is configured |
| Label without a corresponding Java class | `PEM` |

For the `PRIVATE KEY` label, you can specify `KeyPair.class` if the data genuinely contains both keys. If the file only contains a private key, requesting `KeyPair.class` is inappropriate and will not produce a key pair.

### 6.4. Requesting Specific Classes to Obtain Encoded Key Specs

In some workflows, an application needs a `KeySpec` rather than a `Key`:

```java
X509EncodedKeySpec publicKeySpec =
    PEMDecoder.of().decode(publicKeyPem, X509EncodedKeySpec.class);

PKCS8EncodedKeySpec privateKeySpec =
    PEMDecoder.of().decode(privateKeyPem, PKCS8EncodedKeySpec.class);
```

`X509EncodedKeySpec` matches X.509 public key representation; `PKCS8EncodedKeySpec` matches PKCS #8 private keys. The application can then use `KeyFactory` to construct key objects according to the chosen algorithm and provider.

Do not take bytes from `PEM` and pass them straight to `KeyFactory` without stripping Base64 and verifying the binary structure. `PEM` and `BinaryEncodable` serve a different purpose from `KeySpec`.

### 6.5. Decoding from an `InputStream`

For large files or streams, you can decode directly from an `InputStream`:

```java
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.PEMDecoder;
import java.security.cert.X509Certificate;

try (InputStream input = Files.newInputStream(Path.of("server-cert.pem"))) {
    X509Certificate certificate =
        PEMDecoder.of().decode(input, X509Certificate.class);
    inspectCertificate(certificate);
}
```

The `InputStream` is read until the end of the PEM footer or end of stream. If an I/O error occurs during decoding, the stream position may be inconsistent; you should not continue decoding from the same stream after such an error. Use try-with-resources to close the stream properly.

If no PEM is found in the stream, the API may throw `EOFException`. For `String`, the input is interpreted as UTF-8. For byte data, provide a stream containing valid PEM text in the encoding used by the protocol.

## 7. Encrypting and Decrypting Private Keys with a Password

### 7.1. PEM Does Not Encrypt Private Keys by Default

The following snippet only Base64-encodes the private key:

```java
String privateKeyPem =
    PEMEncoder.of().encodeToString(privateKey);
```

The content can still be recovered without a password. Only boundaries and Base64 have been added. If the file is exposed, an attacker can decode it and obtain the private key.

### 7.2. Using `withEncryption(char[])`

To encrypt a private key as encrypted PKCS #8:

```java
char[] password = obtainPassword();

try {
    PEMEncoder encoder = PEMEncoder.of().withEncryption(password);
    String encryptedPem = encoder.encodeToString(privateKey);
    storeInProtectedLocation(encryptedPem);
} finally {
    java.util.Arrays.fill(password, '\0');
}
```

`withEncryption` returns a new encoder configured with the password and the default encryption algorithm. The API permits an encryption-configured encoder to process only `PrivateKey`, `KeyPair`, or `PKCS8EncodedKeySpec`.

The input password array is cloned and stored in the new encoder. Therefore, clearing the caller's password array does not clear the internal copy inside the encoder. Limit the lifetime of password-configured encoders; do not store them as singletons or share them beyond the required operation scope.

### 7.3. Decrypting an Encrypted Private Key

Use a decoder configured with decryption:

```java
char[] password = obtainPassword();

try {
    PEMDecoder decoder = PEMDecoder.of().withDecryption(password);
    PrivateKey privateKey =
        decoder.decode(encryptedPrivateKeyPem, PrivateKey.class);

    usePrivateKey(privateKey);
} finally {
    java.util.Arrays.fill(password, '\0');
}
```

A decoder configured with decryption can still decode unencrypted PEMs. If the data is `ENCRYPTED PRIVATE KEY`, the decoder uses the password to decrypt it and then constructs the key object. A wrong password or cryptographic failure may throw `CryptoException` in the Java 27 API.

If decryption is not configured, decoding `ENCRYPTED PRIVATE KEY` can return `EncryptedPrivateKeyInfo`, allowing the application to run its own decryption workflow.

### 7.4. Default Encryption Algorithm

The default PBE algorithm is controlled by the `jdk.epkcs8.defaultAlgorithm` security property. Default parameters also depend on the selected provider. Do not hardcode assumptions that every JDK vendor, update release, or environment shares the same default algorithm.

Encrypted PKCS #8 PEM contains the algorithm metadata and parameters required for decryption. Therefore, changing the JDK's default algorithm does not automatically render previously generated files undecryptable; however, support for a specific algorithm still depends on the provider/runtime.

If a specific algorithm, parameter set, or provider is required, use the appropriate `EncryptedPrivateKeyInfo.encrypt(...)` methods to create the encrypted object, then pass that object to `PEMEncoder`. Do not invent a custom password encryption format by concatenating strings, Base64, or custom headers.

### 7.5. Choosing the Right Output Class When Decoding

| Need | Usage |
|---|---|
| Obtain private key after decryption | `withDecryption(password).decode(pem, PrivateKey.class)` |
| Obtain key pair if PEM contains both keys | `withDecryption(password).decode(pem, KeyPair.class)` |
| Retain encrypted object for custom handling | `decode(pem, EncryptedPrivateKeyInfo.class)` |
| Obtain encoded PKCS #8 after decryption | `decode(pem, PKCS8EncodedKeySpec.class)` with a decryption-configured decoder |

Never put passwords in source code, logged environment variables, observable command lines, or public config files. Retrieve secrets from a secret manager or equivalent protective mechanism; restrict access permissions and password lifetime.


## 8. PEMs Not Directly Supported: Using the `PEM` Class

### 8.1. When Does the Decoder Return `PEM`?

Not every PEM label has a corresponding Java class. For instance, a file may contain `CERTIFICATE REQUEST` (PKCS #10), `CMS`, or a data type the application needs to preserve to forward to another library.

In Java 27, when the decoder cannot represent the content as a supported Java cryptographic object, `decode(String)` or `decode(InputStream)` returns a `PEM` object. This object holds:

- `type()`: the PEM label.
- `content()`: the Base64 content portion.
- `decode()`: the binary content after Base64 decoding.
- `leadingData()`: data preceding the PEM boundary if retained.

Example retrieving raw PEM:

```java
import java.security.PEM;
import java.security.PEMDecoder;

PEM raw = PEMDecoder.of().decode(csrPem, PEM.class);

String label = raw.type();
byte[] derBytes = raw.decode();

System.out.println("PEM label: " + label);
System.out.println("DER bytes: " + derBytes.length);
```

This snippet only unwraps the PEM structure and Base64. It does not parse `derBytes` into a certificate request or verify the CSR signature. To work with PKCS #10, you need an API or library supporting that object type.

### 8.2. Preserving the PEM Label and Content

You can re-encode a `PEM` object:

```java
String preservedPem = PEMEncoder.of().encodeToString(raw);
```

The encoder wraps the content with boundaries using `raw.type()` and `raw.content()`. `leadingData()` is not included in the encoded output. If the application needs to retain metadata preceding the boundary, handle it separately and do not assume it round-trips automatically.

### 8.3. `PEM` Does Not Validate Content

When constructing `PEM` manually, the API does not validate:

- Whether the label conforms to RFC 7468.
- Whether the Base64 content is well-formed.
- Whether the binary data corresponds to the label.
- Whether the object has a valid signature or comes from a trusted source.

For example, an application can create a `PEM` with the `CERTIFICATE` label whose actual content is arbitrary bytes. Successful encoding only shows that the API could format text according to the requested structure.

Do not use `PEM` as a way to "bypass" data type checking. If you need to parse certificates, CSRs, or CMS, use a dedicated parser and validate the object according to the corresponding standard.

### 8.4. Distinguishing Automatic Decoding from Requesting `PEM.class`

| Call | Behavior |
|---|---|
| `decode(pemText)` | Returns the appropriate Java object if supported; otherwise returns `PEM` |
| `decode(pemText, X509Certificate.class)` | Requires the result to be `X509Certificate`; fails if content does not match |
| `decode(pemText, PEM.class)` | Obtains the raw PEM container, including type, Base64 content, and leading data |
| `decode(pemText, PrivateKey.class)` | Extracts only a private key if supported by PEM and provider; does not turn a certificate or public key into a private key |

When an application receives PEM from an external source, decoding with a specific class makes the input contract explicit. If you need to preserve unknown types for forwarding, decode into `PEM` and apply a separate policy.

## 9. Providers and Algorithm Support

### 9.1. Role of the Provider

The Java Cryptography Architecture (JCA) uses providers to supply implementations for cryptographic services. `PEMDecoder` needs to create objects such as `PublicKey`, `PrivateKey`, or `X509Certificate` from binary data; that may require `KeyFactory` or `CertificateFactory`.

By default, the decoder uses providers chosen by the runtime. If the system requires a specific provider, Java 27 provides `withFactoriesOf(Provider)`:

```java
import java.security.PEMDecoder;
import java.security.Provider;
import java.security.Security;

Provider provider = Security.getProvider("MyCryptoProvider");

if (provider == null) {
    throw new IllegalStateException("Provider is not installed");
}

PEMDecoder decoder = PEMDecoder.of().withFactoriesOf(provider);
PublicKey key = decoder.decode(publicKeyPem, PublicKey.class);
```

`MyCryptoProvider` is an example name. Use only providers installed and vetted in the deployment environment.

### 9.2. Scope of `withFactoriesOf`

`withFactoriesOf(provider)` configures the provider used when the decoder obtains `KeyFactory` and `CertificateFactory` to instantiate objects. It does not mean every cryptographic operation during decoding, including password-based decryption, automatically uses the same provider.

If you need to control the provider or PBE parameters, configure the appropriate encryption/decryption API and consult the provider documentation. Do not use `withFactoriesOf` as a blanket switch to force all of JCA to use one provider.

### 9.3. Not Every Algorithm Is Supported by Every Provider

A PEM can be syntactically valid and contain a standard key structure, yet the active provider lacks a `KeyFactory` for that algorithm. In this case, creating `PublicKey` or `PrivateKey` may fail.

Separate three questions:

1. Are the PEM structure and Base64 valid?
2. Does the binary content conform to PKCS #8, X.509, or the declared type?
3. Does the provider support the algorithm and parameters to create the Java object?

Do not treat every error as a Base64 error. When needed, retrieve `PEM` or the encoded key spec and use an appropriate provider to diagnose separately.

### 9.4. Common Error Types

| Situation | Possible Result | Handling Approach |
|---|---|---|
| No PEM found in `String` | `IllegalArgumentException` | Check input and boundaries |
| No PEM in `InputStream` | `EOFException` | Check for empty file or wrong stream |
| Malformed PEM/Base64 syntax | `IllegalArgumentException` or `IOException` | Check label, Base64, and encoding |
| Wrong output class requested | `ClassCastException` | Specify a class matching the PEM type |
| Provider does not support algorithm | Key/certificate creation error | Check provider and algorithm |
| Wrong password or decryption failure | `CryptoException` in Java 27 | Verify password, PBE algorithm, and parameters |
| Object has no supported encoding | `IllegalArgumentException` | Use an API-supported object/format or dedicated parser |

Specific exceptions may depend on the JDK build and provider. Preserve the exception cause in controlled internal logs, but never log PEMs containing private keys or passwords.

## 10. PEM Does Not Replace PKI Checks

### 10.1. Decoding a Certificate Does Not Mean Trusting the Certificate

If `PEMDecoder` returns an `X509Certificate`, that only indicates the data could be parsed into a certificate object. It does not assert that:

- The certificate was signed by a CA trusted by the application.
- The certificate chain leads to a valid trust anchor.
- The certificate is unexpired and unrevoked.
- The Subject Alternative Name matches the target hostname.
- Key Usage and Extended Key Usage match the intended purpose.
- The signature and algorithms are allowed under the current policy.

For TLS clients/servers, use a trust store, `TrustManagerFactory`, JSSE, and proper hostname verification. For PKIX path validation, use `CertPathValidator` and `PKIXParameters`.

### 10.2. Do Not Infer That a Private Key Belongs to a Certificate from PEM Alone

A file may place a certificate and private key side by side, yet the two objects are not necessarily a matching pair. The application must verify that the public key in the certificate corresponds to the private key being used.

A practical check is to sign a challenge using the private key and verify the signature with the certificate's public key, using a signature algorithm appropriate for the key type. Simply comparing PEM strings or `PRIVATE KEY`/`CERTIFICATE` labels does not prove this relationship.

### 10.3. Certificate Chains Must Be Handled in Context

A file with multiple `CERTIFICATE` blocks may contain a leaf certificate, intermediate CA, and root CA. Do not automatically trust every certificate merely because they appear in the same file.

Applications should:

1. Parse each certificate.
2. Determine chain roles and order per the protocol.
3. Select trust anchors from a configured trusted source.
4. Verify signatures and the PKIX path.
5. Check validity dates, key usage, extended key usage, and revocation per policy.
6. Check the hostname when using a certificate for a TLS server.

PEM is solely a storage/transport format. Trust policy belongs to the PKI and application layers.

## 11. Data Protection and PEM File Operations

### 11.1. Public Material and Private Material Have Different Sensitivity Levels

| Data | Typical Protection Level Needed |
|---|---|
| Public certificate | Can be distributed publicly, though integrity and origin still need verification |
| CRL | Can be public; source and update timestamp must be verified |
| Public key | Generally not secret, but must be bound to the right identity/certificate |
| Unencrypted private key | Highly secret; store only in protected areas |
| Encrypted private key | Still sensitive data; password and file must be protected separately |
| Unverified PEM/CSR | Untrusted input; must be parsed and validated before use |

Encrypting a private key in PEM reduces exposure risk if the file leaks, but does not replace file permissions, secret management, rotation, or key-usage controls.

### 11.2. Avoiding Private Key Leakage

- Do not log private PEMs or `PrivateKey.toString()`.
- Do not store private PEMs in repositories, issues, pastes, telemetry, or metric labels.
- Do not pass passwords via command-line arguments if the OS allows other processes to inspect arguments.
- Do not store passwords in the same directory or the same secret object as the encrypted key if the goal is layered protection.
- Restrict file read/write permissions and secret manager access rights.
- Have a process for key rotation, revocation, and replacement upon compromise.
- Decrypt keys only within the necessary scope; minimize plaintext lifetime in memory.

### 11.3. Be Careful When Using `String` and `char[]`

PEM is commonly handled as `String` or `byte[]`. `String` is immutable, so the application cannot actively erase its contents from memory immediately after use. For private keys, avoid creating unnecessary string copies.

Passwords are accepted by the API as `char[]`. The JDK clones the password array and retains a copy inside the configured encoder/decoder. Clearing the caller's array only erases the caller's copy; it does not guarantee erasure of internal copies inside the configured object. Therefore:

- Create password-configured encoders/decoders within a narrow scope.
- Do not hold password-containing objects in caches or long-lived singletons.
- Clear application-owned password arrays after the operation.
- Do not claim that clearing the caller's array erases all copies of the password from the heap.

### 11.4. Writing PEM Files Safely

When saving a public certificate, writing a UTF-8 text file is standard practice. When saving a private key, use a location with restricted access permissions and clear backup/rotation policies.

Example writing a certificate PEM:

```java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

Files.writeString(
    Path.of("server-cert.pem"),
    certificatePem,
    StandardCharsets.UTF_8
);
```

The example above only demonstrates text writing. For private keys, before using the file, configure ACLs or POSIX permissions appropriate for the OS and application user. Do not assume newly created files always have secure permissions across all environments.


## 12. Compatibility and Changes Across JDKs

### 12.1. Why Not Mix APIs Across Previews?

Preview APIs can change type names, methods, data representations, and exceptions. The PEM API has had several clear changes:

- Java 25 used `DEREncodable` and `PEMRecord`.
- Java 26 renamed `PEMRecord` to `PEM` and expanded support for `KeyPair` and key specs in encoding/decoding flows.
- Java 27 renamed `DEREncodable` to `BinaryEncodable`, renamed `withFactory` to `withFactoriesOf`, turned `PEM` into a class, and added `CryptoException`.

Therefore, when viewing an example online, determine which JDK release the example targets before copying code. A snippet using `DEREncodable` may work on JDK 25 but fail to compile on JDK 27.

### 12.2. Choosing a Baseline Based on the Deployment Environment

| Environment | Approach |
|---|---|
| Application running JDK 25 | Use JEP 470 and exact Java 25 Javadoc; compile/run with preview |
| Application upgrading to JDK 26 | Read JEP 524; check `PEMRecord` rename to `PEM` and new APIs |
| Application upgrading to JDK 27 | Use `BinaryEncodable`, `PEM`, and `withFactoriesOf`; check `CryptoException` |
| Application not allowing preview | Do not use the PEM preview API in production code; choose an approved PEM library or suitable stable API |

If maintaining a library across multiple JDK releases, do not assume a binary compiled with a preview API will be compatible across versions. You can separate adapters by release or use a stable PEM library tested across the supported runtimes.

### 12.3. Checking the API on the Target Runtime

Before upgrading the JDK:

1. Check the exact JDK vendor and version.
2. Read the preview list and Javadoc of the target release.
3. Update interface/class/method names to match the release API.
4. Compile with `--enable-preview` and the corresponding `--release`.
5. Run on the same release as the compiler.
6. Run round-trip tests for certificates, public keys, private keys, and encrypted private keys.
7. Verify providers, default PBE algorithms, and error behavior.

Do not treat successful compilation as sufficient. A different provider or JDK build may support a different set of algorithms.

## 13. Common Errors and Troubleshooting

| Symptom | Possible Cause | Resolution |
|---|---|---|
| `PEMDecoder` reports no PEM found | Empty file, missing BEGIN/END, or plain text only | Check boundaries and encoding |
| Decodes to `PEM` instead of `X509Certificate` | Label/content type has no corresponding Java class | Check `type()`; use a parser appropriate for the data type |
| `ClassCastException` | Wrong target class requested | Use `decode(pem, Class)` with the appropriate type |
| Cannot create `PrivateKey` | Algorithm unsupported by provider or structure is not PKCS #8 | Check binary format, algorithm identifier, and provider |
| `ENCRYPTED PRIVATE KEY` returns only `EncryptedPrivateKeyInfo` | Decoder not configured with decryption | Use `withDecryption(password)` or handle the encrypted object separately |
| Private key decryption fails | Wrong password, unsupported PBE parameters, or corrupted data | Verify password, algorithm parameters, and provider |
| Encoder rejects certificate after calling `withEncryption` | That encoder only allows encrypting private keys, key pairs, or PKCS #8 key specs | Use a normal encoder for certificates/public keys |
| `withFactoriesOf` does not solve PBE error | This provider applies only to `KeyFactory`/`CertificateFactory` | Configure provider and PBE separately via encryption API |
| Compiler reports preview API disabled | Missing `--enable-preview` | Enable preview at both compiler and runtime for the same release |
| Newer JDK rejects `DEREncodable` | API renamed to `BinaryEncodable` | Use the release-appropriate API and recompile |
| PEM decodes but TLS handshake fails | Untrusted certificate, wrong hostname, expired, or invalid key usage | Perform PKIX validation and check TLS configuration |
| Private key leaked via logs or temp files | Application logged/wrote sensitive data without control | Remove logs, secure files, rotate keys if needed, and audit secret exposure |

### 13.1. Distinguishing Syntax Errors from Validation Errors

A PEM may parse into an `X509Certificate` yet still be invalid for the application. Similarly, a private key may decode successfully yet not match the certificate in use.

Diagnostic steps should separate:

1. Checking boundaries and Base64.
2. Parsing into the right object type.
3. Verifying structure and algorithm.
4. Checking provider support.
5. Verifying signature, trust chain, hostname, or key-pair relationship in context.

Do not fix PKI errors by relaxing the parser or skipping certificate verification.

## 14. Hands-on Lab: Generating, Encrypting, and Recovering a Key Pair

### 14.1. Goal

Generate an EC key pair in Java, encode the public key to PEM, encode the private key as encrypted PKCS #8, decode both back, and verify the key pair using a digital signature.

The lab uses the Java 27 preview API to demonstrate current API names. If using JDK 25 or 26, adapt the code per that release's preview Javadoc.

### 14.2. Complete Code

Create `PemRoundTrip.java`:

```java
import java.nio.charset.StandardCharsets;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.PEMDecoder;
import java.security.PEMEncoder;
import java.security.PrivateKey;
import java.security.PublicKey;
import java.security.Signature;
import java.security.spec.ECGenParameterSpec;
import java.util.Arrays;

public final class PemRoundTrip {

    public static void main(String[] args) throws Exception {
        KeyPairGenerator generator = KeyPairGenerator.getInstance("EC");
        generator.initialize(new ECGenParameterSpec("secp256r1"));
        KeyPair original = generator.generateKeyPair();

        String publicPem =
            PEMEncoder.of().encodeToString(original.getPublic());

        char[] password = obtainPassword();
        String encryptedPrivatePem;

        try {
            encryptedPrivatePem = PEMEncoder.of()
                .withEncryption(password)
                .encodeToString(original.getPrivate());
        } finally {
            Arrays.fill(password, '\0');
        }

        PublicKey decodedPublic =
            PEMDecoder.of().decode(publicPem, PublicKey.class);

        char[] decryptionPassword = obtainPassword();
        PrivateKey decodedPrivate;

        try {
            decodedPrivate = PEMDecoder.of()
                .withDecryption(decryptionPassword)
                .decode(encryptedPrivatePem, PrivateKey.class);
        } finally {
            Arrays.fill(decryptionPassword, '\0');
        }

        byte[] message =
            "PEM round-trip check".getBytes(StandardCharsets.UTF_8);

        Signature signer = Signature.getInstance("SHA256withECDSA");
        signer.initSign(decodedPrivate);
        signer.update(message);
        byte[] signature = signer.sign();

        Signature verifier = Signature.getInstance("SHA256withECDSA");
        verifier.initVerify(decodedPublic);
        verifier.update(message);

        if (!verifier.verify(signature)) {
            throw new IllegalStateException("Key pair mismatch");
        }

        System.out.println("PEM encode/decode round-trip: OK");
        System.out.println("Public PEM chars: " + publicPem.length());
        System.out.println("Encrypted private PEM chars: "
            + encryptedPrivatePem.length());
    }

    private static char[] obtainPassword() {
        // Demonstration password for the lab only.
        // In a real application, retrieve the secret from a secret manager.
        return "replace-this-lab-password".toCharArray();
    }
}
```

### 14.3. Compiling and Running with JDK 27

```bash
javac --enable-preview --release 27 -Xlint:preview PemRoundTrip.java
java --enable-preview PemRoundTrip
```

The expected output includes `PEM encode/decode round-trip: OK`. The lab generates a new key on every run; do not use keys generated in the lab as production credentials.

### 14.4. Practicing with a Certificate PEM

If you have a test certificate:

```java
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.PEMDecoder;
import java.security.cert.X509Certificate;

String pem = Files.readString(
    Path.of("test-certificate.pem"),
    java.nio.charset.StandardCharsets.UTF_8
);

X509Certificate certificate =
    PEMDecoder.of().decode(pem, X509Certificate.class);

System.out.println("Subject: " + certificate.getSubjectX500Principal());
System.out.println("Issuer: " + certificate.getIssuerX500Principal());
System.out.println("Not before: " + certificate.getNotBefore());
System.out.println("Not after: " + certificate.getNotAfter());
```

This information only describes the certificate's contents. As an extension exercise, construct a `CertPath` and use `CertPathValidator` with an appropriate trust anchor to verify the chain.

### 14.5. Extension Exercises

1. Encode an `X509Certificate` and decode it back using `X509Certificate.class`.
2. Encode a `KeyPair`, decode it to `KeyPair.class`, and verify a signature.
3. Encode a private key with `withEncryption`, then attempt decoding with a wrong password and record the error.
4. Decode an API-unsupported label into `PEM.class`, inspecting `type()` and `decode()`.
5. Create a PEM with data preceding the boundary; use `decode(pem, PEM.class)` to observe `leadingData()`.
6. Use `withFactoriesOf(provider)` with an installed provider and compare decoding results.
7. Run the same test suite on JDK 25, 26, and 27; document API name and exception type changes.
8. Write a test proving that decoding to a certificate does not automatically verify the trust chain or hostname.

## 15. Checklist and Official References

### 15.1. Implementation Checklist

Before encoding:

- [ ] Identified the object type and corresponding PEM label.
- [ ] Confirmed the object has an encoding supported by the API/provider.
- [ ] Decided whether the private key requires encrypted PKCS #8.
- [ ] Password is obtained from a secret manager or appropriate protected source.
- [ ] Not using PEM/Base64 as an encryption mechanism.

Before decoding:

- [ ] Input comes from a controlled source or is treated as untrusted data.
- [ ] Using an explicit target class when the object type is known.
- [ ] Handling `PEM` when encountering unsupported labels.
- [ ] Verified provider and key algorithm.
- [ ] Handling syntax errors, provider errors, wrong passwords, and wrong classes separately.

Before using a certificate/key:

- [ ] Certificate chain is verified against an appropriate trust anchor.
- [ ] Checked validity dates, hostname, key usage, and revocation per policy.
- [ ] Verified that the private key corresponds to the public key in the certificate.
- [ ] Private keys do not appear in logs, source control, or unprotected temporary files.
- [ ] Rotation, backup, and key revocation plans are in place.

Before upgrading the JDK:

- [ ] Identified the preview API of the target JDK.
- [ ] Updated `DEREncodable`/`PEMRecord` to the corresponding API names if needed.
- [ ] Compiled and run with preview flags for the same release.
- [ ] Re-ran encode/decode and encrypted private key tests.
- [ ] Checked provider, PBE algorithm, and runtime errors.

### 15.2. References

- [JEP 470 — PEM Encodings of Cryptographic Objects (Preview)](https://openjdk.org/jeps/470): PEM API introduced in Java 25.
- [JEP 524 — PEM Encodings of Cryptographic Objects (Second Preview)](https://openjdk.org/jeps/524): changes in the Java 26 preview.
- [JEP 538 — PEM Encodings of Cryptographic Objects (Third Preview)](https://openjdk.org/jeps/538): changes in the Java 27 preview.
- [Java SE 25 — PEMEncoder](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/security/PEMEncoder.html): encoder API in Java 25.
- [Java SE 25 — PEMDecoder](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/security/PEMDecoder.html): decoder API in Java 25.
- [Java SE 25 — PEMRecord](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/security/PEMRecord.html): PEM container in the Java 25 preview.
- [Java SE 27 — PEMEncoder](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/security/PEMEncoder.html): current encoder API in Java 27.
- [Java SE 27 — PEMDecoder](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/security/PEMDecoder.html): current decoder API in Java 27.
- [Java SE 27 — PEM](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/security/PEM.html): container for PEMs without a corresponding cryptographic class.
- [Java SE 27 — BinaryEncodable](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/security/BinaryEncodable.html): common interface for objects with a binary representation.
- [Oracle Java 27 — Java Cryptography Architecture Reference Guide](https://docs.oracle.com/en/java/javase/27/security/java-cryptography-architecture-jca-reference-guide.html): guide for PEMEncoder, PEMDecoder, encrypted private keys, and providers.
- [RFC 7468 — Textual Encodings of PKIX, PKCS, and CMS Structures](https://www.rfc-editor.org/rfc/rfc7468.html): PEM text structure and compatibility rules.
- [RFC 5958 — Asymmetric Key Packages](https://www.rfc-editor.org/rfc/rfc5958.html): `OneAsymmetricKey` structure capable of carrying both public and private keys.
- [RFC 5280 — Internet X.509 Public Key Infrastructure Certificate and CRL Profile](https://www.rfc-editor.org/rfc/rfc5280.html): X.509 certificate and CRL structures.

*Reference scope: 2026-11-27.* The PEM API was introduced in Java 25, continued changing in Java 26 and Java 27, and remains preview in Java 27. This lesson uses Java 27 API names in current examples; Java 25 names are noted so learners can recognize differences across releases. When deploying, use the exact JDK, provider, and preview API of the target environment; perform PKI verification separately from PEM encoding/decoding.
