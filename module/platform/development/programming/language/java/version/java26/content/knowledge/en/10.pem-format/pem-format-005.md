# Creating a PEMEncoder and Encoding Supported Objects

PEM is a text format commonly used to exchange public keys, private keys, certificates, and certificate revocation lists. The binary content of a cryptographic object is Base64-encoded and placed between two label lines, `BEGIN` and `END`. Prior to JDK 25, the JDK did not have a dedicated API to convert cryptographic objects to PEM; applications typically used external libraries or manually combined DER, Base64, and PEM labels. Java 26 introduces `java.security.PEMEncoder` as a preview API for this purpose.

`PEMEncoder` accepts objects implementing JDK 26's `DEREncodable`, selects the corresponding PEM label, and returns a `String` or `byte[]`. The API also supports password-based encryption of private keys via `withEncryption(char[])`. This is a **preview API**, not a final Java SE API.

## 1. What Is PEMEncoder in Java 26?

PEM (*Privacy-Enhanced Mail*) is a text format used for storing or transferring cryptographic data. According to RFC 7468, a PEM block typically has the form:

```text
-----BEGIN PUBLIC KEY-----
Base64-encoded-data
-----END PUBLIC KEY-----
```

The Base64 portion represents binary data encoded in the corresponding cryptographic format, usually DER/ASN.1. The label indicates the type of inner structure, such as `PUBLIC KEY`, `PRIVATE KEY`, `CERTIFICATE`, or `ENCRYPTED PRIVATE KEY`.

`PEMEncoder` does not generate keys, issue certificates, or verify trust chains. It converts an existing cryptographic object into PEM form. Key generation still belongs to `KeyPairGenerator`; reading certificates still belongs to `CertificateFactory` or PKI workflows; signing and verification still belong to `Signature`.

In JDK 26, the API belongs to JEP 524 (*PEM Encodings of Cryptographic Objects, Second Preview*). `PEMEncoder`, `PEMDecoder`, `DEREncodable`, and `PEM` are all preview APIs. Therefore, code using them must enable preview at both compile time and runtime.

## 2. Creating and Reusing PEMEncoder

Create an encoder via the `PEMEncoder.of()` factory:

```java
import java.security.PEMEncoder;

PEMEncoder encoder = PEMEncoder.of();
```

`PEMEncoder` is immutable and thread-safe. The same instance can be reused to encode multiple objects without creating a new encoder for each call:

```java
String publicKeyPem = encoder.encodeToString(publicKey);
byte[] certificatePem = encoder.encode(certificate);
```

Two primary methods:

| Method | Result | When appropriate |
|---|---|---|
| `encode(DEREncodable)` | `byte[]` containing PEM | Writing to files, streams, or sending over byte-based APIs |
| `encodeToString(DEREncodable)` | `String` containing PEM | Configuration, logging non-sensitive metadata, or communicating via text-based APIs |

Both methods accept the same kinds of input. If the object cannot be encoded or is not supported, the API throws `IllegalArgumentException`; if the input is `null`, the API throws `NullPointerException`.

Do not write PEM contents of private keys into logs or error messages. `String` is immutable and its content cannot be cleared from memory in a controllable manner; for sensitive data, minimize creating extra copies and prefer writing to storage with controlled access permissions.

## 3. Supported Objects on JDK 26

`PEMEncoder.encode()` and `encodeToString()` accept `DEREncodable`. This is a preview interface that the JDK attaches to cryptographic types that can be represented with standard binary data. The types listed by the Java SE 26 API are as follows:

| Java object | PEM label | Meaning |
|---|---|---|
| `X509Certificate` | `CERTIFICATE` | X.509 certificate |
| `X509CRL` | `X509 CRL` | X.509 certificate revocation list |
| `PublicKey` | `PUBLIC KEY` | Public key, using the SubjectPublicKeyInfo structure |
| `PrivateKey` | `PRIVATE KEY` | Private key, using the PKCS #8 structure |
| `EncryptedPrivateKeyInfo` | `ENCRYPTED PRIVATE KEY` | Encrypted PKCS #8 private key |
| `KeyPair` | `PRIVATE KEY` | PKCS #8 v2.0 OneAsymmetricKey package, which may contain both public and private keys |
| `X509EncodedKeySpec` | `PUBLIC KEY` | Binary representation of a public key |
| `PKCS8EncodedKeySpec` | `PRIVATE KEY` | Binary representation of a private key |
| `PEM` | Per `PEM.type()` | Generic PEM block already having a type and Base64 content |

An implementation may support additional PEM types or `DEREncodable` objects. When portability across JDKs/vendors is needed, rely on the standard API list and test support in the deployment environment rather than assuming every provider supports every key algorithm.

### 3.1. Encoding Public and Private Keys

Example generating an Ed25519 key pair and encoding each component separately:

```java
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.PEMEncoder;

KeyPairGenerator generator = KeyPairGenerator.getInstance("Ed25519");
KeyPair keyPair = generator.generateKeyPair();

PEMEncoder encoder = PEMEncoder.of();

String publicKeyPem = encoder.encodeToString(keyPair.getPublic());
String privateKeyPem = encoder.encodeToString(keyPair.getPrivate());

System.out.println(publicKeyPem);
```

The public key block has the label `PUBLIC KEY`; the private key block has the label `PRIVATE KEY`. `PRIVATE KEY` in this case is an unencrypted PKCS #8 key. Base64 is only a textual representation of binary data, **not security encryption**. Anyone with access to an unencrypted `PRIVATE KEY` file can extract the key data from it.

### 3.2. Encoding an Entire KeyPair

JDK 26 supports passing a `KeyPair` directly:

```java
String keyPairPem = encoder.encodeToString(keyPair);
```

`KeyPair` is encoded into the `OneAsymmetricKey` structure of PKCS #8 v2.0, using the `PRIVATE KEY` label. This structure can carry both the private key and the public key. It is not equivalent to two separate PEM blocks `PUBLIC KEY` and `PRIVATE KEY`.

If the receiving system expects only a public key, pass `keyPair.getPublic()` to produce `PUBLIC KEY`. If the receiving system expects a PKCS #8 private key, pass `keyPair.getPrivate()` or `keyPair` depending on the recipient's format requirements. Check the protocol documentation before choosing one of the two forms.

### 3.3. Encoding Certificates and CRLs

Once you have an `X509Certificate` or `X509CRL` object, you can encode it directly:

```java
import java.security.PEMEncoder;
import java.security.cert.X509CRL;
import java.security.cert.X509Certificate;

PEMEncoder encoder = PEMEncoder.of();

String certificatePem = encoder.encodeToString(certificate);
String crlPem = encoder.encodeToString(crl);
```

Here `certificate` and `crl` are objects already loaded by the application or received from a PKI workflow. The encoder does not check whether the certificate is expired, whether the CA signature is valid, whether the hostname matches, or whether the CRL is up to date. Those verification steps must still be performed using appropriate certificate/PKIX APIs.

### 3.4. Encoding from KeySpec

If the application works with key specifications, JDK 26 also supports them:

```java
import java.security.spec.PKCS8EncodedKeySpec;
import java.security.spec.X509EncodedKeySpec;

X509EncodedKeySpec publicSpec =
        new X509EncodedKeySpec(keyPair.getPublic().getEncoded());
PKCS8EncodedKeySpec privateSpec =
        new PKCS8EncodedKeySpec(keyPair.getPrivate().getEncoded());

String publicPem = encoder.encodeToString(publicSpec);
String privatePem = encoder.encodeToString(privateSpec);
```

`X509EncodedKeySpec` uses the SubjectPublicKeyInfo structure for public keys; `PKCS8EncodedKeySpec` uses the OneAsymmetricKey structure for private keys. If you already have `PublicKey` or `PrivateKey`, encoding the key object directly is usually more concise. `KeySpec` is useful when the application already handles encoded bytes or needs to maintain a boundary between encoded data and key objects.

## 4. Encrypting a Private Key with a Password

To produce an `ENCRYPTED PRIVATE KEY` PEM, configure the encoder with `withEncryption(char[])`. This method returns a new instance configured with the password and the default encryption algorithm:

```java
import java.security.PEMEncoder;
import java.util.Arrays;

char[] password = obtainPasswordFromSecureInput();
PEMEncoder encryptedEncoder;

try {
    encryptedEncoder = PEMEncoder.of().withEncryption(password);
} finally {
    Arrays.fill(password, '\0');
}

String encryptedPrivateKeyPem =
        encryptedEncoder.encodeToString(keyPair.getPrivate());
```

`obtainPasswordFromSecureInput()` represents the application's password-acquisition mechanism, not a JDK method. Do not place real passwords in source code, command lines, public config files, or logs.

On JDK 26, an encryption-configured encoder only accepts `PrivateKey`, `KeyPair`, or `PKCS8EncodedKeySpec`. Passing `PublicKey`, `X509Certificate`, `X509CRL`, or `PEM` to this instance causes an `IllegalArgumentException`.

`withEncryption()` copies the password array and retains a copy in the new instance. Clearing the application-owned array after configuring the encoder reduces the lifetime of the original array; the internal copy inside the encoder still exists for the lifetime of the instance and has no `close()` API to wipe directly. Therefore, limit the lifetime of password-configured encoders and avoid storing them in singletons or application-wide caches.

### 4.1. Default Encryption Algorithm

The security property `jdk.epkcs8.defaultAlgorithm` determines the default PBE algorithm used when encrypting private keys. Default algorithm parameters depend on the selected provider. Default values may change in later JDK releases; the generated PEM still carries the algorithm name and necessary parameters in its encrypted structure, so future default changes will not automatically break decryption of old data.

If control over a specific algorithm, parameters, or provider is needed, use the preview overloads of `EncryptedPrivateKeyInfo.encrypt(...)` to create an `EncryptedPrivateKeyInfo` object, then pass that object to a standard encoder:

```java
import javax.crypto.EncryptedPrivateKeyInfo;
import java.util.Arrays;

char[] pbePassword = obtainPasswordFromSecureInput();
EncryptedPrivateKeyInfo encryptedInfo;
try {
    encryptedInfo = EncryptedPrivateKeyInfo.encrypt(
            keyPair.getPrivate(),
            pbePassword,
            pbeAlgorithm,
            algorithmParameters,
            provider);
} finally {
    Arrays.fill(pbePassword, '\0');
}

String encryptedPem = PEMEncoder.of().encodeToString(encryptedInfo);
```

`pbeAlgorithm`, `algorithmParameters`, and `provider` must be chosen according to cryptographic policy and provider support in the target environment. The example only illustrates the API flow; do not copy algorithm names or parameters from another environment without checking. These overloads are also preview APIs on JDK 26.

### 4.2. Encryption Is Not Key Management

`PEMEncoder` only produces the PEM format. It does not replace keystores, secret management systems, KMS, or HSMs. In production systems:

- Restrict read permissions on files containing private keys; use ACLs or permissions appropriate for the OS and service account.
- Do not commit private keys to Git, build artifacts, container images, or log directories.
- Use encrypted private keys if key files must be exchanged across untrusted environments; protect the password via a separate channel.
- Consider a KMS/HSM or keystore when the application requires access control, rotation, and key auditing.
- Do not treat password-based PEM encryption as a substitute for TLS, digital signatures, certificate verification, or authorization policies.

## 5. Using Generic PEM When No Corresponding Java Type Exists

JDK 26 has a preview record `java.security.PEM` implementing `DEREncodable`. It represents a PEM block with `type`, Base64 `content`, and optional `leadingData`:

```java
import java.security.PEM;
import java.security.PEMEncoder;

PEM request = new PEM("CERTIFICATE REQUEST", base64Content);
String pemText = PEMEncoder.of().encodeToString(request);
```

This example is only suitable when the application already has Base64 content properly structured as a certificate request. The `PEM` constructor does not verify that the Base64 is valid or that the content actually corresponds to the `CERTIFICATE REQUEST` label. The encoder places `content` between a header/footer according to `type`; `leadingData` is not included in the output.

When a dedicated Java cryptographic type such as `X509Certificate`, `PublicKey`, or `PrivateKey` exists, prefer passing that type directly. Use generic `PEM` when you need to preserve a PEM type for which the JDK has no corresponding cryptographic class and the application assumes responsibility for validating the content.

## 6. Saving PEM to a File or Sending Over an API

`encodeToString()` returns PEM text; `encode()` returns a byte array. Example saving a public certificate:

```java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

String pem = encoder.encodeToString(certificate);
Files.writeString(
        Path.of("server-certificate.pem"),
        pem,
        StandardCharsets.US_ASCII,
        StandardOpenOption.CREATE,
        StandardOpenOption.TRUNCATE_EXISTING,
        StandardOpenOption.WRITE);
```

PEM is ASCII text, so `US_ASCII` fits the content produced by the encoder. For private keys, create the file in a directory with restricted access permissions and apply secure ACLs/permissions before putting the file into use. If the destination file already exists, the example above overwrites its content; for sensitive keys, design a safe file replacement workflow and avoid leaving unintended old copies behind.

When sending over HTTP, the PEM string can be passed in a text body or byte array according to the recipient's API contract. Do not put a private key PEM in a URL, query string, easily logged header, or telemetry.

## 7. Common Errors and How to Handle Them

| Situation | Common cause | Handling approach |
|---|---|---|
| `IllegalArgumentException` when encoding | Unsupported object or encryption-configured encoder does not accept that type | Check the `DEREncodable` type and support table; with encryption, use only the three allowed types |
| `NullPointerException` | Passed object or password is `null` | Validate inputs before calling the API |
| Unexpected PEM label | Wrong object chosen or receiving system requires a different format | Check PEM type and PKCS #8/X.509 structure per protocol |
| Recipient cannot read private key | Recipient does not support the algorithm, format, or encryption scheme used | Verify key algorithm, PKCS #8, and PBE with the target system |
| Private key leaked in logs or files | Used unencrypted `PRIVATE KEY` or stored in the wrong location | Use encrypted PEM or KMS/keystore; restrict permissions and remove sensitive logs |
| Assuming encoder verifies certificates | Confusing format conversion with PKI validation | Perform signature, validity, hostname, path, and revocation checks separately |

PEM is only a textual representation of cryptographic data. A syntactically valid `CERTIFICATE` block is not necessarily a trusted certificate; a syntactically valid `PUBLIC KEY` block does not necessarily belong to the right identity; a syntactically valid `PRIVATE KEY` block is not necessarily password-protected.

## 8. Preview in JDK 26 and Changes in JDK 27

Status by release:

| JDK | JEP | Status | Interface name and PEM representation |
|---|---|---|---|
| JDK 25 | JEP 470 | First preview | `DEREncodable`, `PEMRecord` |
| JDK 26 | JEP 524 | Second preview | `DEREncodable`, `PEM` as a record |
| JDK 27 | JEP 538 | Third preview | `BinaryEncodable`, `PEM` as a class |

JDK 27 renames `DEREncodable` to `BinaryEncodable` and changes `PEM` from a record to a class, while switching content to a binary representation and adding defensive copying of data. Therefore, the JDK 26 examples in this lesson use `DEREncodable` and the `PEM` record API; when migrating to JDK 27, recompile and update according to the JDK 27 documentation. Do not use the `PEMRecord` name from the first preview in JDK 26/27 code.

With JDK 26, compile and run using JDK 26, enabling preview in both steps:

```bash
javac --release 26 --enable-preview PemEncodeDemo.java
java --enable-preview PemEncodeDemo
```

Enabling `--enable-preview` only at compile time is not enough; the JVM running the application must also enable it. Bytecode using JDK 26 preview is not guaranteed to run on JDK 27. When upgrading the JDK, read the JEP/API Specification of the target release and recompile the source code.

If a product cannot accept a preview dependency, do not expose JDK 26's `PEMEncoder` in a stable API contract yet. You can continue using the stable standard APIs already in JCA to obtain DER (`getEncoded()`), combined with a maintained and compatibility-tested PEM library, or wait until the PEM API is standardized in a future GA JDK. Do not write your own cryptographic parser/encoder by concatenating Base64 strings without dedicated security requirements and testing.

## 9. Checklist Before Putting into an Application

- [ ] Input object belongs to the supported `DEREncodable` list on the exact JDK.
- [ ] Selected the exact PEM label and DER/PKCS #8/X.509 structure required by the receiving system.
- [ ] Distinguished unencrypted private keys (`PRIVATE KEY`) from encrypted private keys (`ENCRYPTED PRIVATE KEY`).
- [ ] Not treating Base64 as encryption; not allowing private keys to appear in logs or source control.
- [ ] If using `withEncryption`, understand that the encoder keeps a copy of the password and only accepts `PrivateKey`, `KeyPair`, `PKCS8EncodedKeySpec`.
- [ ] Verified the default PBE algorithm or explicitly configured parameters/provider per cryptographic policy.
- [ ] Verified certificates, CRLs, signatures, and key usage rights with separate APIs/policies; the encoder does not do that.
- [ ] Enabled preview at both compile and runtime on JDK 26.
- [ ] When upgrading to JDK 27, update `DEREncodable` to `BinaryEncodable` and review `PEM` changes.

## References

- [JEP 524: PEM Encodings of Cryptographic Objects (Second Preview, JDK 26)](https://openjdk.org/jeps/524)
- [Java SE 26 API: PEMEncoder](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/security/PEMEncoder.html)
- [Java SE 26 API: DEREncodable](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/security/DEREncodable.html)
- [Java SE 26 API: PEM](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/security/PEM.html)
- [Java SE 26 API: EncryptedPrivateKeyInfo](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/javax/crypto/EncryptedPrivateKeyInfo.html)
- [Java SE 26 Java Cryptography Architecture Reference Guide](https://docs.oracle.com/en/java/javase/26/security/java-cryptography-architecture-jca-reference-guide.html)
- [JEP 538: PEM Encodings of Cryptographic Objects (Third Preview, JDK 27)](https://openjdk.org/jeps/538)
- [Java SE 27 API: BinaryEncodable](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/security/BinaryEncodable.html)
