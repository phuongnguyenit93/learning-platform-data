# Reading, Writing, and Verifying Cross-System Compatibility of Cryptographic Material

## 1. What Problem Does PEM Solve?

When a system needs to exchange a public key, private key, certificate, or certificate revocation list (CRL), cryptographic data is typically stored in binary DER format. Binary files suit machine processing, but are difficult to embed in configurations, emails, secret stores, support tickets, or exchange over text channels.

**PEM (Privacy-Enhanced Mail)** is a way to represent that binary data as Base64 text, with header and footer labels:

```text
-----BEGIN CERTIFICATE-----
MIIC...
...Base64 data...
-----END CERTIFICATE-----
```

A PEM block has three parts:

1. **Label:** the data type, e.g., `CERTIFICATE`, `PUBLIC KEY`, `PRIVATE KEY`.
2. **Base64 body:** text encoding of the binary byte sequence.
3. **Encapsulation boundary:** the two lines `-----BEGIN ...-----` and `-----END ...-----`.

PEM is not an encryption algorithm, and Base64 does not protect secrets. If a PEM contains an unencrypted private key, anyone who can read the file can extract the key material. To protect a private key, encrypt it using an encrypted key format such as PKCS #8 `ENCRYPTED PRIVATE KEY`, control file access permissions, and manage passwords/secrets properly.

In Java, the `java.security.PEMEncoder` and `PEMDecoder` APIs provide a way to convert between PEM text and cryptographic objects such as `PublicKey`, `PrivateKey`, `X509Certificate`, `X509CRL`, and `EncryptedPrivateKeyInfo`. This API was introduced in JDK 25 as a preview via JEP 470 and continued in preview in JDK 26 and JDK 27; JEP 542 is targeted to JDK 28 to finalize the API after three preview rounds. As of 2026-11-27, JDK 27 is the latest GA release and the PEM API remains preview; JDK 28 is in Early Access.

### Learning Objectives

After this lesson, you will be able to:

- Distinguish PEM text, Base64, and DER binary.
- Identify common PEM labels and underlying binary structures.
- Read/write certificates, public keys, private keys, and encrypted private keys using Java APIs.
- Choose the right `PEMDecoder` result type and handle unsupported PEM types.
- Compare formats across Java, OpenSSL, TLS systems, and secret stores.
- Verify certificate chains, key pairs, algorithms, and parameters before integration.
- Protect private keys, passwords, temporary files, and log data.
- Recognize API changes from JDK 25 to JDK 27/28 to avoid misusing old preview class names.

## 2. Distinguishing PEM, Base64, DER, and ASN.1

These concepts frequently appear together, yet are not synonymous:

| Component | Role | Data Form |
| --- | --- | --- |
| ASN.1 | Language for describing typed data structures | Data model |
| DER | Rules for encoding ASN.1 into a deterministic byte sequence | Binary |
| Base64 | Represents a byte sequence as ASCII characters | Text encoding |
| PEM | Base64 body + label + header/footer | Text container |

Example with a public key:

```text
-----BEGIN PUBLIC KEY-----
...Base64(SPKI DER bytes)...
-----END PUBLIC KEY-----
```

When Base64-decoded, the body yields a DER-encoded SubjectPublicKeyInfo (SPKI) structure. Java typically represents this structure with `X509EncodedKeySpec`, and `KeyFactory` creates the corresponding `PublicKey`.

With a certificate:

```text
-----BEGIN CERTIFICATE-----
...Base64(X.509 certificate DER bytes)...
-----END CERTIFICATE-----
```

The DER bytes contain the X.509 certificate structure, comprising subject, issuer, validity, public key, extensions, and the issuer's signature. PEM is only the outer text layer; it does not confirm whether the certificate is trusted or its signature is valid.

### 2.1. Why Not Parse PEM Yourself Using Arbitrary String Splitting?

Splitting text on `BEGIN`/`END` and calling a Base64 decoder may work on a simple file, but easily breaks when encountering:

- Files containing multiple consecutive PEM blocks.
- Metadata preceding the PEM block.
- Differing CRLF/LF line endings.
- Whitespace and line wrapping.
- Unknown PEM types or types unsupported by the API.
- Encrypted private keys requiring PKCS #8 decryption.
- Malformed input, missing footers, or invalid Base64.

Use `PEMDecoder` when converting directly into a cryptographic object; use a `PEM` object when preserving a PEM block without a corresponding Java object. If the system must parse a specialized format, use a vetted parser and validate the structure/algorithm separately.

## 3. Common PEM Labels and Binary Formats

The label is part of the exchange contract. Two files with the same Base64 body but different labels can carry different semantics and parsing rules.

| PEM label | Typical Content | Binary Structure |
| --- | --- | --- |
| `CERTIFICATE` | X.509 certificate | X.509 Certificate DER |
| `X509 CRL` | Certificate Revocation List | X.509 CRL DER |
| `PUBLIC KEY` | General public key | SubjectPublicKeyInfo (SPKI) |
| `PRIVATE KEY` | Unencrypted private key | PKCS #8 PrivateKeyInfo / OneAsymmetricKey |
| `ENCRYPTED PRIVATE KEY` | Password-encrypted private key | PKCS #8 EncryptedPrivateKeyInfo |
| `RSA PRIVATE KEY` | Traditional RSA private key | PKCS #1 RSAPrivateKey |
| `EC PRIVATE KEY` | Traditional EC private key | SEC 1 ECPrivateKey |
| `CERTIFICATE REQUEST` | Certificate Signing Request (CSR) | PKCS #10 |
| `PKCS7` / `CMS` | Signed/encrypted data package | CMS / PKCS #7 |

The `RSA PRIVATE KEY` and `EC PRIVATE KEY` labels often appear in legacy files or specific tools. For new private key exchanges, prefer PKCS #8 `PRIVATE KEY` or `ENCRYPTED PRIVATE KEY` where appropriate. Do not assume every `PEMDecoder` implementation supports every label in the table; the API has a supported type list and may return `PEM` for types lacking a corresponding Java cryptographic object.

### 3.1. Confusions That Cause Integration Bugs

- `PUBLIC KEY` is typically SPKI; `RSA PUBLIC KEY` is typically a separate PKCS #1 structure. Do not swap labels without converting the DER.
- `PRIVATE KEY` is PKCS #8; `RSA PRIVATE KEY` is typically PKCS #1. Renaming a file does not turn PKCS #1 into PKCS #8.
- `ENCRYPTED PRIVATE KEY` is encrypted PKCS #8; it is not an arbitrarily encrypted Base64 PEM body.
- `CERTIFICATE` is a certificate; `CERTIFICATE REQUEST` is a CSR awaiting CA signing. A CSR is not an issued certificate.
- A certificate chain can consist of multiple `CERTIFICATE` blocks; order, trust anchors, and validation policies must still be checked.

### 3.2. Current Standards to Know

- **RFC 7468** describes textual encodings of PKIX, PKCS, and CMS structures, including labels and PEM encapsulation.
- **RFC 5280** defines the X.509 PKI certificate and CRL profile.
- **RFC 5958** defines Asymmetric Key Packages (OneAsymmetricKey), used by PKCS #8 v2.0.
- **RFC 5208** describes the older PKCS #8 Private-Key Information Syntax; for new exchanges, understand the current PKCS #8 structure and the receiving system's support.

Do not use legacy PEM-style private key encryption conventions with `Proc-Type`/`DEK-Info` headers as a default for new formats. Prefer encrypted PKCS #8 and explicitly check the encryption/password-based encryption algorithm supported by both sides.

## 4. Status of the PEM API Across Java Versions

The Java PEM API changed names and data models across preview rounds:

| JDK | JEP | Key Changes |
| --- | --- | --- |
| JDK 25 | JEP 470 — First preview | `DEREncodable`, `PEMRecord`, `PEMEncoder`, `PEMDecoder` |
| JDK 26 | JEP 524 — Second preview | API adjustments; `PEM` evolved toward representing PEMs without a corresponding Java object |
| JDK 27 | JEP 538 — Third preview | `DEREncodable` renamed to `BinaryEncodable`; `PEMRecord` renamed to `PEM`; added/standardized `CryptoException` and provider factory handling |
| JDK 28 | JEP 542 — Targeted for finalization | Finalizes the API after three preview rounds; JDK 28 Early Access includes builds using the PEM API without a preview flag |

**The practical baseline for the latest current GA release is JDK 27.** API examples in this lesson use JDK 27's `BinaryEncodable`, `PEM`, `withFactoriesOf`, and `CryptoException` names. When using JDK 27, preview must be enabled at compile and run time. JDK 28 is not yet GA as of 2026-11-27; JEP 542 has been targeted to JDK 28 to finalize the feature. Verify the API on JDK 28 GA when upgrading production; do not treat an EA build as an official deployment runtime.

### 4.1. Why Was DEREncodable Renamed to BinaryEncodable?

PEM does not exclusively contain objects with a single dedicated DER API. It can carry other standard binary structures and data types without a corresponding Java class. `BinaryEncodable` describes more generally the ability to represent an object in binary form for PEM encoding.

### 4.2. Why Was PEMRecord Replaced with PEM?

In JDK 25, `PEMRecord` was a record holding `type`, Base64 `content` as a String, and `leadingData`. From JDK 26/27, `PEM` became a class representing a PEM structure, storing content as a byte array and supporting access to decoded bytes. The new model can protect data better via byte-array copying at API boundaries.

Do not write new code on JDK 27 using `PEMRecord` or `DEREncodable`; those are names from the first JDK 25 preview. If maintaining experimental code written on JDK 25, treat these as migration points required when moving to JDK 27.

## 5. Reading Certificates and Public Keys with PEMDecoder

`PEMDecoder` resides in package `java.security`. Use the overload accepting `Class` to request a specific Java type, avoiding manual casts and detecting early when the label/body does not match the expected type.

### 5.1. Reading an X.509 Certificate

```java
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.PEMDecoder;
import java.security.cert.X509Certificate;

String pemText = Files.readString(Path.of("server-cert.pem"));
X509Certificate certificate =
        PEMDecoder.of().decode(pemText, X509Certificate.class);

System.out.println(certificate.getSubjectX500Principal());
System.out.println(certificate.getIssuerX500Principal());
System.out.println(certificate.getNotBefore());
System.out.println(certificate.getNotAfter());
```

When multiple certificate blocks are needed, read each block per the file contract or use an appropriate stream/parser API. Do not assume a single `decode(String)` call returns the entire chain as a collection.

### 5.2. Reading a Public Key

```java
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.PEMDecoder;
import java.security.PublicKey;

String pemText = Files.readString(Path.of("server-public-key.pem"));
PublicKey publicKey =
        PEMDecoder.of().decode(pemText, PublicKey.class);

System.out.println(publicKey.getAlgorithm());
System.out.println(publicKey.getFormat());
```

With a `PUBLIC KEY` PEM, the decoder returns `PublicKey` if the algorithm is supported by the provider/runtime. If you need SPKI data to construct a key manually via `KeyFactory`, request `X509EncodedKeySpec.class`.

### 5.3. Reading an Unencrypted Private Key

```java
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.PEMDecoder;
import java.security.PrivateKey;

String pemText = Files.readString(Path.of("service-private-key.pem"));
PrivateKey privateKey =
        PEMDecoder.of().decode(pemText, PrivateKey.class);

System.out.println(privateKey.getAlgorithm());
System.out.println(privateKey.getFormat());
```

Reading a private key is a sensitive operation. Never print the key object, `getEncoded()`, or PEM text to logs; never write them into exception messages, tracing attributes, or telemetry. Read from a secret store or a file with minimal access permissions, limit how long copies stay in memory, and avoid unnecessary copies.

### 5.4. Reading a PEM Without a Corresponding Java Type

If the label is not mapped by the API to a cryptographic class, the decoder returns `PEM`. You can explicitly request `PEM.class`:

```java
import java.security.PEM;
import java.security.PEMDecoder;

PEM pem = PEMDecoder.of().decode(pemText, PEM.class);

System.out.println(pem.type());
byte[] binaryContent = pem.decode();
byte[] leadingData = pem.leadingData();
```

`PEM` retains the type identifier and Base64 content; `decode()` returns the byte sequence after Base64 decoding. `leadingData()` holds text data preceding the PEM header if any. This is how to preserve a block unsupported by the Java API for forwarding or processing with a dedicated parser.

**Important:** `PEM` is a container, not a validator. There is no guarantee that `type` matches the ASN.1 structure inside the content, that the data is a valid key, or that a certificate is trusted. Parsing/validation is needed at the next layer.

### 5.5. Selecting a Provider for KeyFactory and CertificateFactory

If the deployment environment requires a specific provider, you can create a new decoder with `withFactoriesOf(Provider)`. The selected provider must supply the factories required for the key/certificate types the application reads:

```java
import java.security.PEMDecoder;
import java.security.Provider;
import java.security.cert.X509Certificate;

Provider cryptoProvider = resolveApprovedProvider();
PEMDecoder decoder = PEMDecoder.of().withFactoriesOf(cryptoProvider);
X509Certificate certificate =
        decoder.decode(pemText, X509Certificate.class);
```

`withFactoriesOf` applies to `KeyFactory` and `CertificateFactory` when the decoder constructs cryptographic objects. Only specify a provider when deployment policy requires it; verify that the provider supports both the factory and the specific algorithm. This option does not replace provider selection for all other cryptographic APIs in the application.

## 6. Writing Certificates, Public Keys, and Private Keys with PEMEncoder

`PEMEncoder` converts cryptographic objects into PEM text or byte arrays. Example writing a public key:

```java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.PEMEncoder;

KeyPairGenerator generator = KeyPairGenerator.getInstance("RSA");
generator.initialize(3072);
KeyPair pair = generator.generateKeyPair();

String publicPem = PEMEncoder.of().encodeToString(pair.getPublic());
Files.writeString(
        Path.of("service-public-key.pem"),
        publicPem,
        StandardCharsets.US_ASCII);
```

With an existing certificate or CRL:

```java
String certificatePem = PEMEncoder.of().encodeToString(certificate);
Files.writeString(
        Path.of("service-certificate.pem"),
        certificatePem,
        StandardCharsets.US_ASCII);

byte[] crlPem = PEMEncoder.of().encode(crl);
Files.write(Path.of("revocation-list.pem"), crlPem);
```

PEM is an ASCII text format. When writing files, choose the ASCII/US-ASCII charset to explicitly represent standard text data; do not convert PEM to UTF-16 or an arbitrary encoding. When exchanging via HTTP APIs, specify the charset and content type in the communication contract.

### 6.1. Writing an Unencrypted Private Key

You can encode `PrivateKey` directly:

```java
byte[] privatePem = PEMEncoder.of().encode(privateKey);
Files.write(Path.of("service-private-key.pem"), privatePem);
```

The result has the `PRIVATE KEY` label, typically PKCS #8. This is a plaintext private key in a PEM file. Do this only when storage is protected by an appropriate mechanism, minimal file permissions, and a defined secret management process.

Never place plaintext private key files in source repositories, Docker image layers, public artifacts, issue trackers, or CI logs. Deleting temporary files does not guarantee all copies on the filesystem, snapshots, or backups have vanished.

### 6.2. Writing a KeyPair

The JDK PEM API can encode `KeyPair` as a PKCS #8 v2.0 `OneAsymmetricKey` structure using the `PRIVATE KEY` label. This structure can carry both the private key and its corresponding public key.

```java
String keyPairPem = PEMEncoder.of().encodeToString(pair);
```

Not every receiving system uses the accompanying public key component. If a partner requires a specific private key format, agree on the label and binary structure in the contract rather than relying solely on both sides being able to read PEM.

### 6.3. Using PEM for Unsupported Types

When needing to write a PEM type that lacks a corresponding Java API cryptographic class, you can use `PEM`:

```java
import java.security.PEM;
import java.security.PEMEncoder;

PEM custom = new PEM(
        "CERTIFICATE REQUEST",
        base64EncodedDerBytes);

String pemText = PEMEncoder.of().encodeToString(custom);
```

The `base64EncodedDerBytes` input in the example is **Base64 bytes**, not raw DER bytes. `PEM` is a container for type and content; the API does not validate whether the content is genuinely a valid CSR. Let a PKCS #10 parser or CA client verify the CSR's structure and signature.

## 7. Reading and Writing Encrypted Private Keys

Private keys need protection when stored or transferred across untrusted channels. PKCS #8 encrypted private keys use the `ENCRYPTED PRIVATE KEY` PEM label.

### 7.1. Encrypting When Writing with a Password

`PEMEncoder.withEncryption(char[])` creates an encoder configured to encrypt private keys:

```java
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.PEMEncoder;
import java.util.Arrays;

char[] password = obtainPasswordFromSecretStore();

try {
    PEMEncoder encryptedEncoder =
            PEMEncoder.of().withEncryption(password);

    byte[] encryptedPem = encryptedEncoder.encode(privateKey);
    Files.write(Path.of("service-private-key-encrypted.pem"), encryptedPem);
} finally {
    Arrays.fill(password, '\0');
}
```

In JDK 27, `withEncryption` supports `PrivateKey`, `KeyPair`, and `PKCS8EncodedKeySpec`. Passing another object may throw `IllegalArgumentException`. The password is cloned when configuring the encoder; clearing the caller's password array after use remains good practice, even though it cannot guarantee every copy inside the runtime/provider is erased.

`withEncryption` uses a default encryption algorithm. The `jdk.epkcs8.defaultAlgorithm` security property and the provider's default `AlgorithmParameterSpec` affect the algorithm/parameters. Therefore, do not assume two different JDK vendors or providers always produce the same encrypted PKCS #8 configuration. If policy mandates fixed algorithms and parameters, configure them explicitly via `EncryptedPrivateKeyInfo.encrypt(...)` overloads and verify provider support.

### 7.2. Decrypting a Private Key

`PEMDecoder.withDecryption(char[])` creates a decoder capable of decrypting encrypted private keys:

```java
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.PEMDecoder;
import java.security.PrivateKey;
import java.util.Arrays;

char[] password = obtainPasswordFromSecretStore();

try {
    String encryptedPem = Files.readString(
            Path.of("service-private-key-encrypted.pem"));

    PEMDecoder decoder = PEMDecoder.of().withDecryption(password);
    PrivateKey privateKey =
            decoder.decode(encryptedPem, PrivateKey.class);

    // Use privateKey directly with Signature, Cipher, or KeyAgreement.
} finally {
    Arrays.fill(password, '\0');
}
```

If an encrypted PEM is read with a decoder not configured for decryption, the result is `EncryptedPrivateKeyInfo`, allowing the application to inspect algorithm metadata and decide the next decryption step. When configured for decryption, the decoder can read both encrypted and unencrypted PEMs.

### 7.3. Distinguishing Format Errors from Cryptographic Errors

Several errors can occur:

- Missing PEM header or corrupted body: parse/argument error.
- Label incompatible with requested class: `ClassCastException`.
- Wrong password or cryptographic processing failure: `CryptoException` in the preview API.
- Provider does not support algorithm/parameters: cryptographic processing error or corresponding provider error.
- Truncated file or I/O failure: `IOException`/`EOFException` with stream overloads.

Do not catch every exception and report "invalid PEM". Record the technical error category at a safe level, but never log passwords, private keys, PEM bodies, or plaintext DER.

### 7.4. Do Not Treat Password Encryption as a Replacement for Key Management

Password-based PKCS #8 encryption protects the file at rest/in transit, but does not replace:

- A secret manager or HSM for provisioning and controlling keys.
- Rotation, revocation, and access-control processes.
- Protecting passwords from source code and environment dumps.
- Controlling file, backup, and snapshot access permissions.
- TLS or secure channels when transmitting data.

Weak passwords can be guessed offline if an attacker obtains the encrypted private key. Choose sufficiently strong passwords and encryption parameters per current security policy; never use default or hardcoded passwords.

### 7.5. When Explicit Encryption Parameters Are Needed

`EncryptedPrivateKeyInfo.encrypt` provides overloads accepting `BinaryEncodable`, password, algorithm, `AlgorithmParameterSpec`, and provider. Use this when policy requires controlling the algorithm/parameters rather than relying on `PEMEncoder`'s defaults:

```java
EncryptedPrivateKeyInfo encrypted = EncryptedPrivateKeyInfo.encrypt(
        privateKey,
        password,
        approvedPbeAlgorithm,
        approvedParameters,
        approvedProvider);

String encryptedPem = PEMEncoder.of().encodeToString(encrypted);
```

`approvedPbeAlgorithm`, `approvedParameters`, and `approvedProvider` must be chosen according to security policy and peer compatibility. Test decrypting the file using the recipient's expected JDK/provider; never invent weak algorithms or custom encryption schemes.

## 8. Verifying Cross-System Compatibility

A readable PEM file does not mean two systems are cryptographically compatible. Multiple layers must be checked.

### 8.1. Compatibility Matrix

| Layer | Must Agree On | Example Failure |
| --- | --- | --- |
| Text container | PEM label, line endings, charset, block count | Java expects `PUBLIC KEY` while the other system sends `RSA PUBLIC KEY` |
| Binary structure | SPKI, PKCS #8, PKCS #1, SEC 1, X.509, CRL | Label changed without converting DER |
| Algorithm | RSA, EC, Ed25519, X25519, and corresponding OIDs | Runtime lacks a provider supporting the algorithm |
| Parameters | RSA key size, EC named curve, algorithm parameters | EC key uses a curve unsupported by the peer |
| Key usage | Signing, key agreement, encryption | Using a keyAgreement key for signing |
| Certificate | Issuer, subject, validity, SAN, KU, EKU, extensions | Expired certificate or hostname mismatch |
| Trust | Trust anchor, chain, revocation policy | Parses successfully but chain is untrusted |
| Encryption | PKCS #8 encryption scheme, KDF, cipher, parameters | Peer does not support the encrypted private key's algorithm |

Before integrating, define a contract per file: PEM label, binary structure, algorithm, parameters, encoding, and intended usage. Do not just write "PEM file," as that description is insufficient.

### 8.2. Checking Key Algorithm and Encoding

After decoding, inspect non-sensitive metadata:

```java
System.out.println(publicKey.getAlgorithm());
System.out.println(publicKey.getFormat());  // typically X.509
System.out.println(privateKey.getAlgorithm());
System.out.println(privateKey.getFormat()); // typically PKCS#8
```

`getAlgorithm()` and `getFormat()` help verify compatibility, but do not replace verifying a cryptographic operation. A key may parse successfully while the provider does not support the algorithm required in the protocol.

### 8.3. Confirming That the Public Key Matches the Private Key

You cannot conclude a key pair matches merely because they share the same algorithm or filename. A general check is signing a random challenge with the private key and verifying with the corresponding public key. Choose a signature algorithm compatible with the key type and system policy:

```java
byte[] challenge = new byte[32];
new java.security.SecureRandom().nextBytes(challenge);

java.security.Signature signature =
        java.security.Signature.getInstance("SHA256withRSA");

signature.initSign(privateKey);
signature.update(challenge);
byte[] signed = signature.sign();

signature.initVerify(publicKey);
signature.update(challenge);

if (!signature.verify(signed)) {
    throw new java.security.GeneralSecurityException(
            "Public key does not match private key");
}
```

The example uses RSA and `SHA256withRSA`. For EC or EdDSA, choose the corresponding signature algorithm; do not hardcode an RSA algorithm for all keys. Keep the challenge strictly in memory, and never log private keys or sensitive signature material.

### 8.4. Successful Certificate Parsing Does Not Mean the Certificate Is Trusted

`PEMDecoder` creates `X509Certificate`, but does not automatically confirm the certificate chain is trusted by a trust store or fits the hostname/use case. Applications must verify:

- Validity period (`notBefore`, `notAfter`).
- Subject Alternative Name (SAN) against the target hostname.
- Key Usage and Extended Key Usage (EKU).
- Chain from leaf certificate to trust anchor.
- Certificate signature, algorithm constraints, and policy.
- Revocation via OCSP/CRL if required by policy.

In TLS, let the SSL/TLS trust manager and PKIX validation verify against the trust store/policy; never rely solely on `certificate.getSubjectX500Principal()` as a basis for trust.

## 9. Certificate Chains, CRLs, and PKIX Validation

A PEM bundle can contain multiple consecutive certificate blocks. Java's `CertificateFactory` is the stable API for reading certificates/CRLs and building `CertPath`; reading PEM into `X509Certificate` remains distinct from validating a trust chain.

### 9.1. Reading Multiple Certificates in a Bundle

```java
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.cert.Certificate;
import java.security.cert.CertificateFactory;
import java.util.Collection;

CertificateFactory factory = CertificateFactory.getInstance("X.509");

try (InputStream input = Files.newInputStream(Path.of("chain.pem"))) {
    Collection<? extends Certificate> certificates =
            factory.generateCertificates(input);

    System.out.println("Certificates: " + certificates.size());
}
```

`generateCertificates` reads a collection of certificates supported by the provider, suitable for bundle files with multiple certificates. Verify the order and role of each certificate after parsing; never treat the first certificate as a trust anchor simply because it appears first in the file.

### 9.2. Validating a Chain with PKIX

A certificate can parse successfully yet still be expired, revoked, have the wrong hostname, wrong EKU, or fail to chain to a trust anchor. When path validation is required, use PKIX with independently managed trust anchors:

```java
import java.security.cert.CertPath;
import java.security.cert.CertPathValidator;
import java.security.cert.CertificateFactory;
import java.security.cert.PKIXParameters;
import java.security.cert.TrustAnchor;
import java.security.cert.X509Certificate;
import java.util.List;
import java.util.Set;

CertificateFactory factory = CertificateFactory.getInstance("X.509");

// chain ordered target/leaf -> intermediate CA.
CertPath path = factory.generateCertPath(List.of(leaf, intermediate));

Set<TrustAnchor> trustAnchors = Set.of(
        new TrustAnchor(trustedRoot, null));

PKIXParameters parameters = new PKIXParameters(trustAnchors);
parameters.setRevocationEnabled(true);

CertPathValidator.getInstance("PKIX").validate(path, parameters);
```

This is an illustrative skeleton; real applications must configure revocation checkers/OCSP/CRL, algorithm constraints, policies, and protocol-specific hostname verification. Root CA/trust anchors must come from a governed trust store; never trust a root certificate merely because it sits alongside a leaf certificate in a PEM bundle.

### 9.3. Reading a CRL Does Not Mean Revocation Was Checked

A CRL can be read using `CertificateFactory` or `PEMDecoder` if the implementation supports `X509 CRL`. Afterward, you must still verify the issuer, CRL signature, validity dates, CRL number/delta CRL, and certificate status per policy. A parseable CRL file does not prove it was issued by a trusted CA.

## 10. Handling Streams, Multiple Blocks, and Data Preceding PEM

### 10.1. Choosing String vs. InputStream

Use `decode(String)` when PEM text is already in memory; use `decode(InputStream)` when reading files or streams. `String` input is interpreted as UTF-8. The stream API reads up to the PEM footer or end of stream; if an I/O error occurs, the stream position may become inconsistent, so you should not continue decoding on that stream.

```java
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.PEMDecoder;
import java.security.PublicKey;

try (InputStream input = Files.newInputStream(Path.of("public-key.pem"))) {
    PublicKey key = PEMDecoder.of().decode(input, PublicKey.class);
}
```

Do not reuse a stream that encountered a decode/I/O error. If you need to process multiple blocks, explicitly define separation and ordering rules in the bundle contract; for certificate bundles, consider `CertificateFactory.generateCertificates`.

### 10.2. Data Preceding the PEM Header

Per the decoder API, non-PEM text before the PEM header may be ignored when decoding into a cryptographic object. If you need to retain that part, request `PEM.class`:

```java
PEM pem = PEMDecoder.of().decode(bundleText, PEM.class);
byte[] leadingData = pem.leadingData();
```

`leadingData` may hold metadata/notes accompanying the bundle. Do not treat this content as validated data; process it only per a separately defined metadata format. When decoding into `PublicKey`, `PrivateKey`, or a certificate, leading data is not returned alongside the cryptographic object.

### 10.3. Do Not Assume the Decoder Processes an Entire File as a Collection

The `decode` overloads return a single `BinaryEncodable` for one PEM item. If a file contains a public key, private key, certificate chain, and CRL, process each item according to the bundle structure or use an API appropriate for certificate collections. Do not cast a single result to `List` or assume all blocks are automatically assembled into a chain.

## 11. Interoperability with OpenSSL and Other Systems

The Java PEM API is designed to work with standard formats such as PKCS #8, X.509, and CRL. However, two systems must agree on both the PEM label, binary structure, and algorithm parameters.

### 11.1. Useful OpenSSL Commands

Inspect certificate details:

```bash
openssl x509 -in server-cert.pem -noout -subject -issuer -dates
```

Check a private key:

```bash
openssl pkey -in service-private-key.pem -check -noout
```

Export public key from a private key:

```bash
openssl pkey -in service-private-key.pem -pubout -out service-public-key.pem
```

Verify a certificate against a CA bundle:

```bash
openssl verify -CAfile trusted-ca.pem server-cert.pem
```

If the private key is encrypted, OpenSSL may prompt for a passphrase via the terminal. Avoid passing passwords directly on the command line because process listings, shell history, and CI logs can expose secrets.

### 11.2. Checking Format Before Handover

When a partner system reports "unsupported key", ask specifically:

- Is the PEM label `PUBLIC KEY`, `RSA PUBLIC KEY`, `PRIVATE KEY`, `RSA PRIVATE KEY`, `EC PRIVATE KEY`, or `ENCRYPTED PRIVATE KEY`?
- Is the body SPKI, PKCS #8, PKCS #1, or SEC 1?
- Is the algorithm RSA, EC, Ed25519, X25519, or another type?
- If EC, which curve/OID?
- If encrypted PKCS #8, which encryption algorithm, KDF, salt/iteration/parameters?
- Does the certificate have the expected chain, SAN, KU/EKU, and issuer?

Do not resolve the error by renaming the label in the file. If the DER structure does not match the label, convert it using a tool that understands the respective ASN.1/PKCS structures.

### 11.3. Using Stable JCA When the PEM API Is Not Ready

The PEM API in JDK 27 remains preview. If a project cannot enable preview, you can still use stable JCA APIs after obtaining DER bytes extracted by a trusted PEM parser:

```java
import java.security.KeyFactory;
import java.security.PrivateKey;
import java.security.PublicKey;
import java.security.spec.PKCS8EncodedKeySpec;
import java.security.spec.X509EncodedKeySpec;

// derSpki and derPkcs8 must be DER bytes extracted by a standard PEM parser
// and checked against their corresponding labels.
PublicKey publicKey = KeyFactory.getInstance("RSA")
        .generatePublic(new X509EncodedKeySpec(derSpki));

PrivateKey privateKey = KeyFactory.getInstance("RSA")
        .generatePrivate(new PKCS8EncodedKeySpec(derPkcs8));
```

This handles converting DER into key objects; it is **not a complete PEM parser**. Do not strip headers/footers yourself with a simple regex in production if you need to handle bundles, metadata, line endings, or legacy formats. Use a PEM/ASN.1 library vetted under your organization's dependency policy, or upgrade to a JDK where the PEM API is finalized.

## 12. Builds, Preview Flags, and JDK Compatibility

### 12.1. Using the PEM API on JDK 27 GA

In JDK 27, JEP 538 places the PEM API in its third preview. Preview must be enabled at both compile and run time:

```bash
javac --enable-preview --release 27 -d out src/PemExample.java
java --enable-preview -cp out PemExample
```

`--release 27` selects the JDK 27 language/API target; `--enable-preview` enables preview features of that specific release. Class files compiled with preview must run on a JVM of the exact same release with preview enabled. Do not treat JDK 27 preview bytecode as an artifact compatible with JDK 25 or JDK 28.

### 12.2. Differences from JDK 25 to JDK 27

| Item | JDK 25 preview | JDK 27 preview |
| --- | --- | --- |
| Interface | `DEREncodable` | `BinaryEncodable` |
| Raw PEM container | `PEMRecord` | `PEM` |
| Content | Base64 `String` in record | Base64 bytes in class |
| Provider factory | Initial preview API | `withFactoriesOf(Provider)` |
| Cryptographic processing failure | Per API/provider errors | Preview `CryptoException` |
| Compile/run | `--enable-preview --release 25` | `--enable-preview --release 27` |

When upgrading code from JDK 25 to JDK 27, update imports, interface types, raw PEM representation, and provider methods. Do not change only `--release`; the API itself changed.

### 12.3. JDK 28 and JEP 542

JEP 542 is targeted to JDK 28 to finalize the PEM API after three previews. JDK 28 Early Access already provides builds demonstrating the API without `--enable-preview`; however, JDK 28 is not yet GA as of 2026-11-27. Before releasing to production, use JDK 28 GA and final Java SE 28 documentation to confirm API, behavior, and compatibility. Do not deploy production on Early Access merely because an API is targeted for finalization.

### 12.4. Avoiding Mixing Preview Class Files Across Releases

Preview features are bound to a specific release. For example, PEM code compiled with JDK 27 using `--enable-preview` should not be packaged as a shared library for applications running JDK 25 or JDK 28. When a library must support multiple JDKs, consider:

- Using stable JCA APIs and a PEM parser compatible across the entire JDK range.
- Separating implementations per JDK release using a multi-release JAR if truly necessary.
- Raising the JDK baseline to a release with a finalized PEM API once JDK 28 reaches GA.
- Avoiding forcing the entire application to enable preview just so one small module can read PEM.

## 13. Troubleshooting Errors During PEM Exchange

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| `IllegalArgumentException` when decoding | Missing PEM block, bad header/footer, or corrupted Base64 body | Check label, encapsulation boundary, body, and line endings |
| `ClassCastException` | Requested class does not match PEM type | Use the right `Class` parameter or decode to `PEM.class` to inspect type |
| Decoder returns `PEM` instead of `PrivateKey` | PEM label/format unsupported by API or lacks a corresponding cryptographic class | Check binary format; convert to PKCS #8 if appropriate or use a vetted parser |
| `Unrecognized algorithm`/provider error | JDK/provider does not support algorithm OID or curve | Check `getAlgorithm()`, provider, and algorithm constraints |
| Private key fails to decrypt | Wrong password, unsupported encryption scheme, or incompatible parameters | Check password source, `EncryptedPrivateKeyInfo` algorithm/parameters, and provider |
| `PEM` content decodes, but key parsing fails | Valid Base64 container, but invalid DER/ASN.1 or label | Validate DER and type with an appropriate parser; Base64 decode does not validate structure |
| Java reads it, partner cannot | Incompatible label, PKCS format, algorithm, or key parameters | Compare PEM/DER contracts and test round-trip with partner's tools |
| Only part of a bundle is read | API decodes one PEM item, does not automatically build collections of arbitrary types | Use parser/bundle contract; certificate collections can use `CertificateFactory` |
| Syntactically valid certificate rejected | Expired, revoked, wrong hostname, missing intermediate, or untrusted | Perform PKIX validation, revocation check, and hostname verification |

### 13.1. Distinguishing Validation Layers

A secure pipeline has multiple independent steps:

1. **Text syntax:** Are the PEM boundary and Base64 valid?
2. **Binary syntax:** Does DER/ASN.1 match the structure declared by the label?
3. **Cryptographic object:** Can the key/certificate be parsed by the provider?
4. **Key compatibility:** Are the algorithm/parameters compatible with the system and protocol?
5. **Trust and policy:** Are the certificate chain, hostname, EKU, revocation, and policy valid?
6. **Protocol behavior:** Does TLS/signature/key agreement succeed with a real peer?

Success at one layer does not prove subsequent layers succeed. For example, parseable PEM does not prove a certificate is trusted; `X509Certificate.verify()` checks the certificate signature against the issuer's public key but does not replace PKIX path validation.

### 13.2. Sharing PEM APIs Across Threads

In JDK 27, `PEMEncoder` and `PEMDecoder` are immutable and thread-safe. Configuration methods such as `withEncryption`, `withDecryption`, and `withFactoriesOf` return a new configured instance. You can reuse default instances for unconfigured operations; do not share passwords or mutable key material across requests without a clear reason.

## 14. Hands-on Scenario: Integrating Certificate and Private Key for an HTTPS Service

### 14.1. Context

A Java service needs to configure HTTPS from three files:

- `server-cert.pem`: leaf X.509 certificate.
- `intermediate-ca.pem`: intermediate CA certificate.
- `server-key-encrypted.pem`: encrypted PKCS #8 private key.

The goal is to read the material, verify the private key matches the certificate's public key, validate the certificate path against trust anchors, and then use the key/certificate in a `KeyManager` to create a TLS context.

### 14.2. Steps to Execute

1. Read the certificates using `PEMDecoder` or `CertificateFactory`.
2. Read the encrypted private key with `PEMDecoder.of().withDecryption(password)`.
3. Check the validity period and SAN against the service hostname.
4. Check that the public key in the certificate matches the private key using a sign/verify challenge.
5. Build a `CertPath` from leaf and intermediate in order.
6. Validate the path using `CertPathValidator` with trust anchors loaded from the trust store.
7. Build an in-memory temporary keystore or use a managed keystore; avoid writing plaintext private keys to intermediate files unless necessary.
8. Initialize `KeyManagerFactory`/`SSLContext` per the application's TLS policy.
9. Run an integration test from an independent client, verifying hostname, chain, and protocol.
10. Log version, key algorithm, certificate fingerprint, expiry, and trust result; never log PEM/private keys.

### 14.3. Testing Compatibility with Partners

Prepare a test fixture set containing no production private keys:

- RSA PKCS #8 private key + SPKI public key.
- EC PKCS #8 private key + SPKI public key with the agreed curve.
- X.509 leaf + intermediate chain.
- Encrypted PKCS #8 with a test password.
- Unsupported PEM type to test the `PEM` fallback.
- Malformed input: missing footer, invalid Base64, label mismatching binary structure.

Run the same fixtures through the active JDK, OpenSSL, and the partner's parser. Compare algorithms, key parameters, certificate fingerprints, and sign/verify results; do not compare byte-for-byte between two PEM encoders if they differ in line wrapping or newline conventions while having equivalent binary DER.

## 15. Checklists and Reference Sources

### 15.1. Checklist Before Reading PEM

- [ ] Know whether the file has a single block or multiple blocks.
- [ ] Identify the PEM label and corresponding binary format.
- [ ] Confirm the JDK/vendor/provider supports the key/certificate type to be read.
- [ ] Use `PEMDecoder` with a specific target `Class` when expecting a cryptographic object.
- [ ] Use `PEM.class` when needing to preserve unsupported types or leading data.
- [ ] Do not treat Base64 decoding or PEM parsing as validation/trust.
- [ ] Check algorithms, parameters, certificate validity, SAN, KU/EKU, and trust chain.

### 15.2. Checklist Before Writing PEM

- [ ] Choose label and binary format matching the partner contract.
- [ ] Prefer SPKI `PUBLIC KEY`, PKCS #8 `PRIVATE KEY`, or `ENCRYPTED PRIVATE KEY` where appropriate.
- [ ] Do not change labels to fake a different binary format.
- [ ] Use US-ASCII for PEM text and align line endings with the receiving system.
- [ ] Encrypt private keys per policy when storing/transmitting over untrusted locations.
- [ ] Never hardcode passwords or write passwords/private keys to logs.
- [ ] Verify round-trip on both Java and the receiving system's tools.

### 15.3. Upgrade Checklist Java 25 → 27/28

- [ ] Determine whether code uses JDK 25 preview (`DEREncodable`, `PEMRecord`) or JDK 27 (`BinaryEncodable`, `PEM`).
- [ ] Update imports, generic bounds, and Base64 content types.
- [ ] Update provider methods to the current API (`withFactoriesOf`).
- [ ] Handle `CryptoException` during encryption/decryption.
- [ ] If on JDK 27 GA, enable `--enable-preview` consistently at compile/run time.
- [ ] When JDK 28 reaches GA, verify JEP 542 and drop preview flags if the API is finalized as targeted.
- [ ] Do not distribute preview class files as shared binaries across JDK releases.

### 15.4. Reference Sources

- [JEP 470 — PEM Encodings of Cryptographic Objects (Preview)](https://openjdk.org/jeps/470): first preview in JDK 25.
- [JEP 524 — PEM Encodings of Cryptographic Objects (Second Preview)](https://openjdk.org/jeps/524): second preview round in JDK 26.
- [JEP 538 — PEM Encodings of Cryptographic Objects (Third Preview)](https://openjdk.org/jeps/538): third preview round in JDK 27; renames `DEREncodable` to `BinaryEncodable`.
- [JEP 542 — PEM Encodings of Cryptographic Objects](https://openjdk.org/jeps/542): targeted to finalize the API in JDK 28.
- [Oracle Java SE 27 API — PEMEncoder](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/security/PEMEncoder.html): encoding keys, certificates, CRLs, `withEncryption`, and supported types list.
- [Oracle Java SE 27 API — PEMDecoder](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/security/PEMDecoder.html): decoding String/InputStream, target class, `withDecryption`, and `withFactoriesOf`.
- [Oracle Java SE 27 API — BinaryEncodable](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/security/BinaryEncodable.html): shared binary object model for PEM.
- [Oracle Java SE 27 API — PEM](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/security/PEM.html): retaining PEM type, Base64 content, and leading data.
- [Oracle Java SE 27 API — EncryptedPrivateKeyInfo](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/javax/crypto/EncryptedPrivateKeyInfo.html): PKCS #8 encrypted private key, encrypt/decrypt.
- [RFC 7468](https://www.rfc-editor.org/rfc/rfc7468): Textual Encodings of PKIX, PKCS, and CMS Structures.
- [RFC 5280](https://www.rfc-editor.org/rfc/rfc5280): Internet X.509 Public Key Infrastructure Certificate and CRL Profile.
- [RFC 5958](https://www.rfc-editor.org/rfc/rfc5958): Asymmetric Key Packages.
- [Inside Java — JEP targeted to JDK 28: 542](https://inside.java/2026/10/06/jep542-target-jdk28/): information on JEP 542 targeted to JDK 28.
- [OpenSSL `pkey`](https://docs.openssl.org/3.0/man1/openssl-pkey/), [OpenSSL `x509`](https://docs.openssl.org/3.0/man1/openssl-x509/), and [OpenSSL `verify`](https://docs.openssl.org/3.0/man1/openssl-verify/): tools for inspecting and converting keys/certificates.

**Conclusion:** PEM is a labeled Base64 text layer wrapping a DER structure; compatibility depends on labels, PKCS/X.509 structures, algorithms, parameters, and trust policies. Java 25 introduced `PEMEncoder`/`PEMDecoder` as a preview, the API was adjusted across JDK 26 and JDK 27, and JEP 542 targets finalization in JDK 28. When working with the latest GA release JDK 27, use `BinaryEncodable` and `PEM` with consistent preview flags; when upgrading to JDK 28 GA, verify the finalized API and remove preview dependencies. Always verify certificate chains, key pairs, encryption policies, and interoperability with the receiving system; successful parsing is only the first step of validation.
