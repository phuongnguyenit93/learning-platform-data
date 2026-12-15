# Practicing with the Current Java 27 Preview PEM API

Java 27 provides a standard API for reading and writing PEM for cryptographic objects such as public keys, private keys, certificates, and certificate revocation lists (CRLs). Instead of manually locating markers, extracting Base64, and calling `KeyFactory` or `CertificateFactory` for each case, applications can use `PEMDecoder` and `PEMEncoder` to convert between PEM text and the corresponding JCA types.

This API is introduced in **JEP 538 — PEM Encodings of Cryptographic Objects (Third Preview)**. The `PEMEncoder`, `PEMDecoder`, and `PEM` classes, the `BinaryEncodable` interface, and several related APIs are still preview in JDK 27. This hands-on lesson uses the exact API names and signatures of JDK 27; do not use `DEREncodable` or `withFactory(...)` from the previous preview round.

## 1. What Does PEM Contain?

PEM is a text format for carrying binary cryptographic data. The binary content is usually Base64-encoded and placed between two marker lines bearing a data type label:

```text
-----BEGIN PUBLIC KEY-----
...Base64 content...
-----END PUBLIC KEY-----
```

The markers indicate the expected structure of the data. Some common labels:

| PEM label | Content | Java type the decoder can return |
| --- | --- | --- |
| `CERTIFICATE` | X.509 certificate | `X509Certificate` |
| `X509 CRL` | Certificate Revocation List | `X509CRL` |
| `PUBLIC KEY` | SubjectPublicKeyInfo public key | `PublicKey` |
| `PRIVATE KEY` | Unencrypted PKCS #8 private key | `PrivateKey`, or `KeyPair` if a public key is also included |
| `ENCRYPTED PRIVATE KEY` | Encrypted PKCS #8 private key | `EncryptedPrivateKeyInfo`, or `PrivateKey`/`KeyPair` when the decoder is configured for decryption |

PEM is a text transport format; Base64 is not security encryption. A `PRIVATE KEY` block without a password is simply a private key represented as text. To protect a private key with a password, an `ENCRYPTED PRIVATE KEY` block must be created using the encryption API.

## 2. Main Classes of the Java 27 API

| API | Role |
| --- | --- |
| `PEMEncoder` | Encodes a `BinaryEncodable` object into PEM text or a byte array |
| `PEMDecoder` | Reads PEM text or an `InputStream` into a Java cryptographic object |
| `BinaryEncodable` | Common contract for objects that can be represented as binary data and converted to PEM |
| `PEM` | Holds the PEM label, Base64 content, and data preceding the header when no corresponding Java type exists |
| `EncryptedPrivateKeyInfo` | Represents an encrypted PKCS #8 private key structure; supports encryption/decryption with a password or key |

Encoder/decoder classes are created via factories:

```java
PEMEncoder encoder = PEMEncoder.of();
PEMDecoder decoder = PEMDecoder.of();
```

`PEMEncoder` and `PEMDecoder` are immutable and thread-safe. The default instance can be reused. When configuring a password or provider, the methods return a new configured instance.

## 3. Enabling Preview When Compiling and Running

The PEM API is preview in JDK 27. Preview must be enabled in both the compiler and runtime, and JDK 27 must be used for both steps:

```bash
javac --enable-preview --release 27 -d out src/PemPractice.java
java --enable-preview -cp out PemPractice
```

The PEM classes reside in the `java.base` module under `java.security` and `javax.crypto`; `--add-modules` is not needed. If `--enable-preview` is omitted, the compiler or JVM will reject programs that use the preview API.

## 4. Generating and Writing a Public Key as PEM

The example generates an RSA key pair for practice. In a real application, the algorithm, key size, and storage policy must follow the system's security requirements.

```java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.PEMEncoder;

public class ExportPublicKey {
    public static void main(String[] args) throws Exception {
        KeyPairGenerator generator = KeyPairGenerator.getInstance("RSA");
        generator.initialize(3072);
        KeyPair keyPair = generator.generateKeyPair();

        String publicPem = PEMEncoder.of().encodeToString(keyPair.getPublic());

        Files.writeString(
                Path.of("public-key.pem"),
                publicPem,
                StandardCharsets.UTF_8,
                StandardOpenOption.CREATE_NEW,
                StandardOpenOption.WRITE
        );
    }
}
```

`encodeToString()` returns PEM text; `encode()` returns a byte array if you need to write directly with `Files.write`. A public key typically has the `PUBLIC KEY` label. `PEMEncoder` can also encode `X509Certificate`, `X509CRL`, `PrivateKey`, `KeyPair`, `X509EncodedKeySpec`, and `PKCS8EncodedKeySpec`.

A `KeyPair` is encoded according to the PKCS #8 v2.0 `OneAsymmetricKey` structure with the `PRIVATE KEY` label; the structure can carry both the private key and the public key. If you want to exchange only the public key, encode `keyPair.getPublic()` as in the example above.

## 5. Reading a Public Key from PEM

If the expected data type is known, use the `decode(String, Class)` overload to receive the exact type and avoid manual casting:

```java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.PEMDecoder;
import java.security.PublicKey;

public class ImportPublicKey {
    public static void main(String[] args) throws Exception {
        String pem = Files.readString(
                Path.of("public-key.pem"),
                StandardCharsets.UTF_8
        );

        PublicKey publicKey = PEMDecoder.of().decode(pem, PublicKey.class);

        System.out.println("Algorithm: " + publicKey.getAlgorithm());
        System.out.println("Format: " + publicKey.getFormat());
    }
}
```

The decoder parses the PEM and uses JCA cryptographic factories to create the object. For data that does not match the `PublicKey` type, the overload taking `Class` may throw `ClassCastException`; malformed or undecodable PEM data may throw `IllegalArgumentException`.

## 6. Encrypting a Private Key into ENCRYPTED PRIVATE KEY

Do not write unencrypted private keys into repositories, logs, tickets, or shared directories. `PEMEncoder` can be configured with `withEncryption(char[])` to encrypt and output PEM in one step.

Example using `Console.readPassword()` to avoid placing passwords in source code or command-line arguments:

```java
import java.io.Console;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.security.KeyPair;
import java.security.PEMEncoder;
import java.util.Arrays;

static void writeEncryptedPrivateKey(KeyPair keyPair) throws Exception {
    Console console = System.console();
    if (console == null) {
        throw new IllegalStateException("Run this example from a terminal");
    }

    char[] password = console.readPassword("Private key password: ");
    if (password == null || password.length == 0) {
        throw new IllegalArgumentException("A password is required");
    }

    try {
        String encryptedPem = PEMEncoder.of()
                .withEncryption(password)
                .encodeToString(keyPair.getPrivate());

        Files.writeString(
                Path.of("private-key.pem"),
                encryptedPem,
                StandardCharsets.UTF_8,
                StandardOpenOption.CREATE_NEW,
                StandardOpenOption.WRITE
        );
    } finally {
        Arrays.fill(password, '\0');
    }
}
```

A `PEMEncoder` instance configured with `withEncryption` can only be used to encrypt `PrivateKey`, `KeyPair`, or `PKCS8EncodedKeySpec`. Passing a certificate or public key to that instance will cause an `IllegalArgumentException`.

`withEncryption` uses the JDK/provider's default PBE algorithm. The security property `jdk.epkcs8.defaultAlgorithm` determines the default algorithm; default algorithm parameters are decided by the provider. Do not assume every provider or every JDK version uses the same default algorithm. The generated PEM stores the algorithm and parameters needed for decryption; check cryptographic policies and test compatibility with the receiving system before deployment.

Both `withEncryption` and `withDecryption` clone the password array and store a copy inside the configured instance. Clearing the application-side password array with `Arrays.fill` is still good practice, but it does not clear the internal copy held by the encoder/decoder. Therefore, keep password-configured instances short-lived and avoid storing them as singletons or global fields.

## 7. Reading and Decrypting a Private Key

Read an encrypted private key using `PEMDecoder.withDecryption(char[])`:

```java
import java.io.Console;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.PEMDecoder;
import java.security.PrivateKey;
import java.util.Arrays;

static PrivateKey readEncryptedPrivateKey() throws Exception {
    Console console = System.console();
    if (console == null) {
        throw new IllegalStateException("Run this example from a terminal");
    }

    String encryptedPem = Files.readString(
            Path.of("private-key.pem"),
            StandardCharsets.UTF_8
    );
    char[] password = console.readPassword("Private key password: ");
    if (password == null) {
        throw new IllegalArgumentException("A password is required");
    }

    try {
        return PEMDecoder.of()
                .withDecryption(password)
                .decode(encryptedPem, PrivateKey.class);
    } finally {
        Arrays.fill(password, '\0');
    }
}
```

If the PEM contains both public and private keys, you can request `KeyPair.class` instead of `PrivateKey.class`. Using an explicit target type helps the code express the exact kind of data needed.

If `PEMDecoder.of().decode(encryptedPem)` is called without configuring decryption, the decoder returns `EncryptedPrivateKeyInfo`; it does not automatically decrypt the private key. Decryption can be done in two steps:

```java
import javax.crypto.EncryptedPrivateKeyInfo;
import java.security.PrivateKey;

EncryptedPrivateKeyInfo encrypted = PEMDecoder.of().decode(
        encryptedPem,
        EncryptedPrivateKeyInfo.class
);

PrivateKey privateKey = encrypted.getKey(password);
```

`withDecryption` is a concise way when the application wants the decoder to return `PrivateKey` or `KeyPair` directly. Use `EncryptedPrivateKeyInfo` directly when you need separate control over the decryption step or want to inspect/manipulate metadata of the encrypted PKCS #8 structure.

## 8. Reading Certificates and CRLs

Reading a certificate:

```java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.PEMDecoder;
import java.security.cert.X509Certificate;

String certificatePem = Files.readString(
        Path.of("server-certificate.pem"),
        StandardCharsets.UTF_8
);

X509Certificate certificate = PEMDecoder.of().decode(
        certificatePem,
        X509Certificate.class
);

certificate.checkValidity();
```

`checkValidity()` only checks the certificate's validity period. Successful decoding also does not prove that the certificate is trusted. Before using a certificate to authenticate a peer, the application must also verify the certificate chain against a trust anchor, signatures, validity period, algorithm policies, hostname when using TLS, and appropriate revocation policies. PKIX `CertPathValidator` and a configured trust store can be used to validate the certificate path.

Similarly, a CRL can be read into an `X509CRL`:

```java
X509CRL crl = PEMDecoder.of().decode(crlPem, X509CRL.class);
```

Parsing a CRL does not automatically verify the CRL signature or confirm that the CRL was issued by a trusted CA. The application needs to verify the signature, issuer, validity period, and apply the proper revocation checking policy.

## 9. Reading a PEM Type Without a Corresponding Java Class

Not every PEM label has a corresponding cryptographic class in the Java Platform. For example, a PEM containing `CERTIFICATE REQUEST` may be returned as `PEM` rather than a specialized CSR object.

```java
import java.security.PEM;
import java.security.PEMDecoder;

PEM rawPem = PEMDecoder.of().decode(pemText, PEM.class);

String label = rawPem.type();
byte[] base64Content = rawPem.content();
byte[] decodedContent = rawPem.decode();
byte[] leadingData = rawPem.leadingData();
```

The methods have different meanings:

- `type()` returns the label in the marker, for example `CERTIFICATE REQUEST`.
- `content()` returns the Base64 content as a byte array.
- `decode()` returns the binary data after MIME Base64 decoding.
- `leadingData()` returns the data appearing before the PEM header in the input.

For PEM types that already have a corresponding Java type, the decoder discards leading data. For unsupported types, `PEM` preserves leading data so the application can handle it. When `PEMEncoder` encodes a `PEM` object, it constructs the header/footer from `type()` and the body from `content()`; `leadingData()` is not included in the output.

The `PEM` constructor does not check whether the label complies with RFC rules or whether the Base64 content actually matches that label. Therefore, do not use `new PEM(...)` as a data validation step. Check the expected label and verify the content at the business/cryptographic layer before use.

## 10. Reading from InputStream

When PEM resides in a file or stream, an `InputStream` can be passed directly:

```java
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.PEMDecoder;
import java.security.cert.X509Certificate;

try (InputStream input = Files.newInputStream(Path.of("certificate.pem"))) {
    X509Certificate certificate = PEMDecoder.of().decode(
            input,
            X509Certificate.class
    );
}
```

The decoder reads up to the PEM footer or the end of the stream. If an I/O error occurs during decoding, the stream position may become inconsistent; do not continue decoding on the same stream after such an error. If no PEM is found or the stream ends unexpectedly, the API may throw `EOFException`.

## 11. Using a Specific Provider

Normally, `PEMDecoder.of()` uses the default JCA providers. If the application needs a specific provider to construct key or certificate objects, use `withFactoriesOf(Provider)`:

```java
import java.security.PEMDecoder;
import java.security.Provider;
import java.security.Security;
import java.security.cert.X509Certificate;

Provider provider = Security.getProvider("MyCryptoProvider");
if (provider == null) {
    throw new IllegalStateException("Required provider is not installed");
}

PEMDecoder decoder = PEMDecoder.of().withFactoriesOf(provider);
X509Certificate certificate = decoder.decode(
        certificatePem,
        X509Certificate.class
);
```

`withFactoriesOf` uses the `KeyFactory` and `CertificateFactory` of the specified provider to create objects. The provider must be installed and offer services matching the data type. This option does not mean that all PBE/Cipher operations also automatically switch to that provider; if you need to control the provider or parameters for private key encryption, use the corresponding overloads of `EncryptedPrivateKeyInfo.encrypt(...)`.

If using `decode(pemText)` without a `Class` argument, the result has type `BinaryEncodable`. Pattern matching can be used to handle each type:

```java
import java.security.BinaryEncodable;
import java.security.KeyPair;
import java.security.PEM;
import java.security.PublicKey;
import java.security.PrivateKey;
import java.security.cert.X509Certificate;
import java.security.cert.X509CRL;
import javax.crypto.EncryptedPrivateKeyInfo;

BinaryEncodable decoded = PEMDecoder.of().decode(pemText);

switch (decoded) {
    case X509Certificate certificate -> handleCertificate(certificate);
    case X509CRL crl -> handleCrl(crl);
    case PublicKey publicKey -> handlePublicKey(publicKey);
    case PrivateKey privateKey -> handlePrivateKey(privateKey);
    case KeyPair keyPair -> handleKeyPair(keyPair);
    case EncryptedPrivateKeyInfo encrypted -> handleEncryptedKey(encrypted);
    case PEM raw -> handleUnsupportedPem(raw);
    default -> throw new IllegalArgumentException(
            "Unsupported cryptographic object: " + decoded.getClass().getName()
    );
}
```

`BinaryEncodable` is a sealed interface, but the list of permitted subtypes in `permits` is not fully published. Therefore, a switch cannot simply list the subtypes currently visible in the API and assume exhaustiveness; a `default` or `case BinaryEncodable` branch is needed to handle additional subtypes in future JDKs. If the application knows the exact expected type, the `decode(..., Class)` overload remains shorter and easier to check.

## 12. Customizing the Private Key Encryption Algorithm

`PEMEncoder.withEncryption(password)` is convenient because it uses the default PBE algorithm. When policy requires a specific algorithm, parameters, or provider, you can construct `EncryptedPrivateKeyInfo` directly and then encode that object into PEM:

```java
import javax.crypto.EncryptedPrivateKeyInfo;
import java.security.PrivateKey;
import java.security.PEMEncoder;

EncryptedPrivateKeyInfo encrypted = EncryptedPrivateKeyInfo.encrypt(
        privateKey,
        password,
        algorithmName,
        parameterSpec,
        provider
);

String encryptedPem = PEMEncoder.of().encodeToString(encrypted);
```

`algorithmName`, `parameterSpec`, and `provider` must be compatible with the provider in use. Do not copy an algorithm name from an example without verifying support and actual parameters. With the `encrypt(BinaryEncodable, char[])` overload, the JDK chooses the default PBE algorithm according to the `jdk.epkcs8.defaultAlgorithm` security property and the provider's default parameters.

## 13. Changes from JDK 26 to JDK 27

The PEM API evolved across preview rounds. JDK 27 uses JEP 538, Third Preview; several names from JDK 26/JEP 524 are no longer the current API names.

| JDK 26 — JEP 524, Second Preview | JDK 27 — JEP 538, Third Preview |
| --- | --- |
| `DEREncodable` | `BinaryEncodable` |
| `PEM` is a record | `PEM` is a class with constructor and accessors |
| `withFactory(Provider)` | `withFactoriesOf(Provider)` |
| Cryptographic processing errors reported via existing exceptions | Adds preview `CryptoException` for cryptographic errors |
| `PEMEncoder`/`PEMDecoder` were already preview | Still preview; preview must be enabled at compile and runtime |

When upgrading from JDK 26 to JDK 27, change imports and the `DEREncodable` type to `BinaryEncodable`, change `withFactory` to `withFactoriesOf`, and recompile. Do not use preview class files compiled with JDK 26 to run on JDK 27.

## 14. Common Errors and How to Handle Them

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| Compiler reports preview API is not enabled | Missing `--enable-preview` or using a JDK not matching `--release` | Compile with JDK 27 using `--enable-preview --release 27` |
| Runtime rejects preview class file | Running without `--enable-preview` or using a different JDK version than compile time | Run with JDK 27 and add `--enable-preview`; recompile if changing JDK |
| `IllegalArgumentException` when decoding | Malformed PEM syntax, invalid Base64, unsupported label, or invalid content type | Inspect the full markers, body, PKCS/X.509 format, and expected type |
| `ClassCastException` | Using `decode(..., Class)` overload with a type that does not match the PEM content | Determine the right label/data type before requesting the class |
| `CryptoException` when decrypting | Wrong password, unsupported PBE algorithm/provider, or corrupted encrypted data | Check password, provider, algorithm, and parameters; do not log password/private key |
| `EncryptedPrivateKeyInfo` returned instead of `PrivateKey` | Decoder not configured with `withDecryption(...)` | Use `withDecryption(password)` or call `getKey(password)` on `EncryptedPrivateKeyInfo` |
| `EOFException` when reading stream | No PEM block found or stream ended before footer | Check for empty file, markers, and incomplete file writes |
| Provider cannot create key/certificate | Provider lacks `KeyFactory`/`CertificateFactory` for the data type | Install the proper provider and check the services it publishes |

## 15. Security Checklist Before Using in an Application

- [ ] Enable preview for both compile and runtime; pin JDK 27 in the testing environment.
- [ ] Confirm the label and expected data type before using the decoded object.
- [ ] Do not treat Base64/PEM as encryption; private keys must use `ENCRYPTED PRIVATE KEY` if password protection is needed.
- [ ] Do not write private keys or passwords into logs, source control, command lines, or public artifacts.
- [ ] Restrict read permissions on private key files using OS ACLs/permissions and use an appropriate secret manager in deployment.
- [ ] Clear the application-side password array in `finally`; limit the lifetime of password-configured encoders/decoders.
- [ ] Verify the certificate chain, trust anchor, hostname, validity, and revocation per application policy; successful parsing does not mean a certificate is trusted.
- [ ] Verify that the PBE algorithm, parameters, and provider are supported on both the encryption and decryption sides.
- [ ] Test compatibility with the actual tools or systems receiving the PEM.
- [ ] Do not expose a preview API as part of a production library's public contract unless you accept the risk of breaking changes.

PEM is well suited for exchanging keys/certificates with other tools and systems. If an application needs long-term key storage with aliases, metadata, and access control, consider `KeyStore` with appropriate protection policies instead of using PEM files as a keystore.

## Key Takeaways

- Java 27 provides `PEMEncoder` and `PEMDecoder` via JEP 538 — Third Preview.
- `BinaryEncodable` is the common type for objects convertible to PEM; `PEM` holds raw content when no corresponding Java type exists.
- Use `encodeToString()`/`encode()` to write and `decode(..., Class)` to read the exact type.
- `withEncryption(char[])` produces an `ENCRYPTED PRIVATE KEY` PEM; `withDecryption(char[])` decrypts the private key when reading.
- A `PEMDecoder` without decryption configured returns `EncryptedPrivateKeyInfo` for an encrypted private key block.
- `withFactoriesOf(Provider)` selects the provider for `KeyFactory` and `CertificateFactory`.
- PEM/Base64 does not replace encryption, certificate path validation, or secure key management.
- JDK 27 requires `--enable-preview` at both compile and run time; the API may change or be removed in a later release.

## References

- [JEP 538 — PEM Encodings of Cryptographic Objects (Third Preview)](https://openjdk.org/jeps/538) — scope and preview round in JDK 27.
- [JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html) — confirms the PEM API is Third Preview.
- [PEMEncoder, Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/security/PEMEncoder.html) — `encode`, `encodeToString`, and private key encryption.
- [PEMDecoder, Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/security/PEMDecoder.html) — `decode`, typed decode, decryption, and provider factories.
- [BinaryEncodable, Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/security/BinaryEncodable.html) — contract for binary and PEM conversion.
- [PEM, Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/security/PEM.html) — handling PEM without a corresponding Java type.
- [EncryptedPrivateKeyInfo, Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/javax/crypto/EncryptedPrivateKeyInfo.html) — encrypting/decrypting PKCS #8 private keys.
- [Java Cryptography Architecture Reference Guide, Java SE 27](https://docs.oracle.com/en/java/javase/27/security/java-cryptography-architecture-jca-reference-guide.html) — guidance on PEM, providers, and protecting private keys.
- [RFC 7468 — Textual Encodings of PKIX, PKCS, and CMS Structures](https://www.rfc-editor.org/rfc/rfc7468) — PEM textual encoding rules for PKI/PKCS/CMS structures.
