# PEM Encodings: Second Preview in Java 26, Third Preview in Java 27

## 1. Objective and Current Status

PEM (Privacy-Enhanced Mail) is a text format used to store or exchange cryptographic data such as public keys, private keys, X.509 certificates, and certificate revocation lists (CRLs). Java adds a standardized API for PEM encoding and decoding operations in the `java.security` package.

This lesson focuses on the two preview rounds within the scope of Java 26 and Java 27:

| Version | JEP | Status |
|---|---|---|
| JDK 25 | JEP 470 | First preview |
| JDK 26 | JEP 524 | Second preview |
| JDK 27 | JEP 538 | Third preview |
| JDK 28 | JEP 542 | Targeted to finalize the API |

As of November 27, 2026:

- JDK 27 is the latest officially released feature release. The PEM API is still in its third preview and must be enabled as a preview feature when compiling and running.
- JDK 28 is in Early Access. JEP 542 has been targeted for JDK 28; the JDK 28 EA build 25 API documentation no longer marks the PEM classes as preview. However, the EA documentation is still a draft and JDK 28 is not yet GA. Do not use JDK 28 EA as a production runtime.
- According to the Oracle roadmap, JDK 26 reached end of support in September 2026. Actual support policies also depend on the JDK vendor.

Therefore, the main code sections of this lesson use the JDK 27 Preview 3 API so they can be tested on the current GA JDK. The final sections explain the API changes between JDK 26, JDK 27, and the finalization progress in JDK 28.

## 2. What Is PEM and What Data Does It Contain?

A PEM block has the following text structure:

~~~text
-----BEGIN CERTIFICATE-----
MIIB...Base64-encoded-content...
-----END CERTIFICATE-----
~~~

The structure consists of:

1. A header line containing the data type label, for example `CERTIFICATE`.
2. Base64-encoded binary content, usually DER data.
3. A footer line with the same label.

PEM is a way of representing and transporting binary data in text form. Base64 is not a security encryption algorithm. A private key stored as `PRIVATE KEY` is still a private key unprotected by a password; anyone who can read the file can extract the key content.

PEM is commonly used for:

- X.509 certificates and certificate chains.
- Public keys in the X.509 SubjectPublicKeyInfo structure.
- Private keys in the PKCS #8 structure.
- Encrypted private keys in PKCS #8 EncryptedPrivateKeyInfo.
- Certificate Revocation Lists (CRLs).
- Other PKI/CMS structures such as CSR, PKCS #7, or CMS when an application needs to preserve PEM data for which Java does not yet have a dedicated representation class.

### 2.1. Distinguishing Common Labels

| PEM label | Data typically contained | Java type that can be received |
|---|---|---|
| `CERTIFICATE` | X.509 certificate | `X509Certificate` |
| `X509 CRL` | Certificate revocation list | `X509CRL` |
| `PUBLIC KEY` | SubjectPublicKeyInfo public key | `PublicKey` or `X509EncodedKeySpec` |
| `PRIVATE KEY` | PKCS #8 / OneAsymmetricKey private key | `PrivateKey`, `KeyPair` if a public key is also present, or `PKCS8EncodedKeySpec` |
| `ENCRYPTED PRIVATE KEY` | Encrypted PKCS #8 private key | `EncryptedPrivateKeyInfo`, or `PrivateKey` when the decoder is configured for decryption |
| `CERTIFICATE REQUEST` | PKCS #10 certificate signing request | Generic `PEM` if there is no corresponding Java class |

The label name does not by itself prove that the inner content is valid. For example, changing the label of an arbitrary blob to `CERTIFICATE` does not turn that blob into an X.509 certificate.

### 2.2. Distinguishing PEM, DER, PKCS #8, and X.509

- **DER** is a deterministic binary encoding of an ASN.1 structure.
- **PEM** wraps binary content with Base64 and a header/footer for easy storage and transmission through text-based systems.
- **PKCS #8** defines a structure for storing private keys, independent of the key algorithm.
- **X.509 SubjectPublicKeyInfo** defines a standard structure for storing public keys.
- **X.509 Certificate** contains identity information, a public key, a validity period, and the issuer's signature.

PEM does not replace PKCS #8, X.509, or DER. It is only the outer textual representation layer.

## 3. The PEM API in Java

The two main classes of the API are:

- `java.security.PEMEncoder`: encodes cryptographic objects into a PEM string or byte array.
- `java.security.PEMDecoder`: decodes PEM content into a Java object.

Related APIs:

| API | Role |
|---|---|
| `BinaryEncodable` | Common preview interface for objects that have a convertible binary representation |
| `PEM` | Generic PEM representation when no dedicated Java class exists |
| `EncryptedPrivateKeyInfo` | Represents an encrypted PKCS #8 private key |
| `PKCS8EncodedKeySpec` | Binary representation of a PKCS #8 private key |
| `X509EncodedKeySpec` | Binary representation of an X.509 public key |

### 3.1. Encoding with PEMEncoder

Create the default encoder:

~~~java
PEMEncoder encoder = PEMEncoder.of();
~~~

Encode an object to a string:

~~~java
String pem = encoder.encodeToString(publicKey);
~~~

Encode to a byte array:

~~~java
byte[] pemBytes = encoder.encode(privateKey);
~~~

The default encoder supports object types such as `X509Certificate`, `X509CRL`, `PublicKey`, `PrivateKey`, `KeyPair`, `EncryptedPrivateKeyInfo`, `X509EncodedKeySpec`, `PKCS8EncodedKeySpec`, and `PEM`.

A `KeyPair` is encoded according to the PKCS #8 v2.0 OneAsymmetricKey structure with the `PRIVATE KEY` label. This structure can contain both the private key and the public key.

### 3.2. Decoding with PEMDecoder

Create the default decoder:

~~~java
PEMDecoder decoder = PEMDecoder.of();
~~~

If the data type is known in advance, use the overload accepting `Class` to get a specific return type:

~~~java
PublicKey publicKey =
        decoder.decode(publicKeyPem, PublicKey.class);

PrivateKey privateKey =
        decoder.decode(privateKeyPem, PrivateKey.class);

X509Certificate certificate =
        decoder.decode(certificatePem, X509Certificate.class);
~~~

This approach avoids manual casting and helps detect early cases where the PEM label does not match the requested data type.

If using `decode(String)` without passing `Class`, the decoder returns the `BinaryEncodable` type best matching the PEM label. For example:

- `CERTIFICATE` returns `X509Certificate`.
- `PUBLIC KEY` returns `PublicKey`.
- `PRIVATE KEY` returns `PrivateKey`, or `KeyPair` if the content also contains a public key.
- `ENCRYPTED PRIVATE KEY` returns `EncryptedPrivateKeyInfo` if the decoder has not been configured for decryption.
- Labels with no corresponding Java class return `PEM`.

If the requested `Class` does not match the content, the decoder throws `ClassCastException`. If the PEM syntax is invalid or no PEM block is found, the method may throw `IllegalArgumentException`; decoding from an `InputStream` can also throw `IOException` or `EOFException`.

## 4. Example: Encoding and Decoding a KeyPair

Generate an EC key pair using JCA, encode it to PEM, and decode it back:

~~~java
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.PEMDecoder;
import java.security.PEMEncoder;
import java.security.spec.ECGenParameterSpec;
import java.util.Arrays;

public class PemKeyPairDemo {
    public static void main(String[] args) throws Exception {
        KeyPairGenerator generator = KeyPairGenerator.getInstance("EC");
        generator.initialize(new ECGenParameterSpec("secp256r1"));

        KeyPair original = generator.generateKeyPair();

        // Encode the KeyPair into a PRIVATE KEY block.
        String keyPairPem = PEMEncoder.of().encodeToString(original);

        // Restore both the public key and the private key.
        KeyPair restored = PEMDecoder.of()
                .decode(keyPairPem, KeyPair.class);

        if (!Arrays.equals(
                original.getPublic().getEncoded(),
                restored.getPublic().getEncoded())) {
            throw new AssertionError("Public key does not match");
        }

        if (!Arrays.equals(
                original.getPrivate().getEncoded(),
                restored.getPrivate().getEncoded())) {
            throw new AssertionError("Private key does not match");
        }

        System.out.println("PEM KeyPair round-trip succeeded.");
    }
}
~~~

If you only want to store the public key:

~~~java
String publicPem =
        PEMEncoder.of().encodeToString(original.getPublic());

PublicKey publicKey = PEMDecoder.of()
        .decode(publicPem, PublicKey.class);
~~~

If you only want to store the PKCS #8 private key:

~~~java
String privatePem =
        PEMEncoder.of().encodeToString(original.getPrivate());

PrivateKey privateKey = PEMDecoder.of()
        .decode(privatePem, PrivateKey.class);
~~~

Do not print a private key PEM to logs or a shared terminal. The example only verifies restoration by comparing encodings, without displaying key data.

## 5. Reading X.509 Certificates and CRLs

### 5.1. Reading a Certificate from a PEM File

~~~java
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.PEMDecoder;
import java.security.PEMEncoder;
import java.security.cert.X509Certificate;

public class PemCertificateDemo {
    public static void main(String[] args) throws Exception {
        String pemText = Files.readString(
                Path.of("server-certificate.pem")
        );

        X509Certificate certificate = PEMDecoder.of()
                .decode(pemText, X509Certificate.class);

        System.out.println("Subject: "
                + certificate.getSubjectX500Principal());
        System.out.println("Issuer: "
                + certificate.getIssuerX500Principal());
        System.out.println("Valid from: " + certificate.getNotBefore());
        System.out.println("Valid until: " + certificate.getNotAfter());

        String exportedPem =
                PEMEncoder.of().encodeToString(certificate);

        Files.writeString(
                Path.of("server-certificate-copy.pem"),
                exportedPem
        );
    }
}
~~~

Successful decoding only proves that the PEM data can be converted into an X.509 certificate object. It does not prove that the certificate is trusted or matches the server being connected to.

Before trusting a certificate, the application must still verify the appropriate conditions:

- The certificate is within its validity period.
- The certificate chain leads to a trusted trust anchor.
- The certificate signature and PKI constraints are valid.
- The hostname matches the Subject Alternative Name when using TLS.
- Key Usage and Extended Key Usage match the intended purpose.
- Revocation status if policy requires CRL or OCSP checking.

PEM is only an exchange format; it does not perform these PKI verification steps.

### 5.2. Reading a CRL

A CRL can also be decoded into an `X509CRL`:

~~~java
X509CRL crl = PEMDecoder.of()
        .decode(crlPem, X509CRL.class);
~~~

`X509CRL` can be used to inspect issuer information, update timestamps, and the revocation status of a serial number. Verifying the CRL signature and issuer still needs to be performed according to PKI policy.

## 6. Encrypting a Private Key with a Password

### 6.1. Using withEncryption and withDecryption

`PEMEncoder.withEncryption(char[])` returns a new encoder configured to encrypt a private key with a password:

~~~java
PEMEncoder encryptedEncoder =
        PEMEncoder.of().withEncryption(password);
~~~

An encoder configured for encryption only supports the following objects:

- `PrivateKey`
- `KeyPair`
- `PKCS8EncodedKeySpec`

If a certificate or public key is passed to an encoder configured for encryption, the API throws `IllegalArgumentException`.

Example of encrypting and decrypting a private key:

~~~java
String encryptedPrivatePem = PEMEncoder.of()
        .withEncryption(password)
        .encodeToString(privateKey);

PrivateKey restoredPrivateKey = PEMDecoder.of()
        .withDecryption(password)
        .decode(encryptedPrivatePem, PrivateKey.class);
~~~

When the decoder has not been configured with `withDecryption`, an `ENCRYPTED PRIVATE KEY` block is returned as `EncryptedPrivateKeyInfo`. When the decoder is configured for decryption, it can directly return `PrivateKey`, or `KeyPair` if the data also includes a public key.

### 6.2. Complete Example with Password Input from Console

~~~java
import java.io.Console;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.PrivateKey;
import java.security.PEMDecoder;
import java.security.PEMEncoder;
import java.security.spec.ECGenParameterSpec;
import java.util.Arrays;

public class PemEncryptedKeyDemo {
    static String encryptPrivateKey(
            PrivateKey privateKey,
            char[] password
    ) {
        return PEMEncoder.of()
                .withEncryption(password)
                .encodeToString(privateKey);
    }

    static PrivateKey decryptPrivateKey(
            String encryptedPem,
            char[] password
    ) {
        return PEMDecoder.of()
                .withDecryption(password)
                .decode(encryptedPem, PrivateKey.class);
    }

    public static void main(String[] args) throws Exception {
        Console console = System.console();
        if (console == null) {
            throw new IllegalStateException(
                    "Run the program from a terminal with a Console."
            );
        }

        KeyPairGenerator generator = KeyPairGenerator.getInstance("EC");
        generator.initialize(new ECGenParameterSpec("secp256r1"));
        KeyPair keyPair = generator.generateKeyPair();

        char[] password = console.readPassword(
                "Enter password to protect private key: "
        );

        if (password == null || password.length == 0) {
            throw new IllegalArgumentException("Invalid password");
        }

        try {
            String encryptedPem = encryptPrivateKey(
                    keyPair.getPrivate(),
                    password
            );

            PrivateKey restored = decryptPrivateKey(
                    encryptedPem,
                    password
            );

            if (!Arrays.equals(
                    keyPair.getPrivate().getEncoded(),
                    restored.getEncoded())) {
                throw new AssertionError("Private key does not match");
            }

            System.out.println("Encrypted PEM round-trip succeeded.");
        } finally {
            Arrays.fill(password, '\0');
        }
    }
}
~~~

In the example, the key is generated with JCA to illustrate the encode/decode lifecycle. In a real application, keys should be loaded from a keystore or managed source and have their origin verified before use.

The API clones the password array when creating a configured encoder/decoder. Clearing the application-side password array after use reduces the time the application-managed copy is held, though it is not a guarantee that every copy in JVM or provider memory is wiped.

### 6.3. Default Encryption Algorithm

When using `withEncryption(char[])`, the JDK selects a default PBE algorithm. The security property:

~~~text
jdk.epkcs8.defaultAlgorithm
~~~

specifies the default algorithm. Default parameters also depend on the provider. Default values may change in future JDK releases.

`ENCRYPTED PRIVATE KEY` data stores the algorithm and parameters needed for decryption, so changing the default value does not lose the algorithm information of previously created PEMs.

In environments with mandatory cryptographic policies, do not rely on unverified defaults. Check the security property and the provider in use; if you need to explicitly specify an algorithm or parameters, use `EncryptedPrivateKeyInfo.encrypt(...)`.

## 7. Customizing the Algorithm and Provider with EncryptedPrivateKeyInfo

`EncryptedPrivateKeyInfo` represents an encrypted PKCS #8 private key structure. JDK 27 adds preview methods to directly encrypt a `BinaryEncodable`.

Example using a specific PBE algorithm:

~~~java
import java.security.PrivateKey;
import java.security.PEMEncoder;
import javax.crypto.EncryptedPrivateKeyInfo;

static String encryptWithExplicitAlgorithm(
        PrivateKey privateKey,
        char[] password
) {
    EncryptedPrivateKeyInfo encrypted =
            EncryptedPrivateKeyInfo.encrypt(
                    privateKey,
                    password,
                    "PBEWithHmacSHA256AndAES_256",
                    null,
                    null
            );

    return PEMEncoder.of().encodeToString(encrypted);
}
~~~

In the example:

- The first parameter is the object to encrypt; supports `PrivateKey`, `KeyPair`, or `PKCS8EncodedKeySpec`.
- The second parameter is the password.
- The third parameter is the PBE algorithm name.
- The `AlgorithmParameterSpec` parameter is `null` so the provider chooses default parameters.
- The `Provider` parameter is `null` so JCA chooses a provider according to the configured priority order.

Only use an algorithm name when the deployment provider supports it. If control over KDF parameters, iteration count, salt, or provider is required, pass an explicit configuration and verify compatibility with the system that needs to decrypt it.

Decryption can be done in two steps:

~~~java
EncryptedPrivateKeyInfo encrypted = PEMDecoder.of()
        .decode(encryptedPem, EncryptedPrivateKeyInfo.class);

PrivateKey privateKey = encrypted.getKey(password);
~~~

Or configure the decoder to decrypt directly:

~~~java
PrivateKey privateKey = PEMDecoder.of()
        .withDecryption(password)
        .decode(encryptedPem, PrivateKey.class);
~~~

### 7.1. When Do You Need to Specify a Provider?

`PEMDecoder.withFactoriesOf(Provider)` creates a decoder that uses `KeyFactory` and `CertificateFactory` from the specified provider when constructing cryptographic objects.

Example:

~~~java
Provider provider = Security.getProvider("MyCryptoProvider");

if (provider == null) {
    throw new IllegalStateException("Provider is not installed");
}

PEMDecoder decoder = PEMDecoder.of()
        .withFactoriesOf(provider);

PrivateKey key = decoder.decode(
        privateKeyPem,
        PrivateKey.class
);
~~~

Only specify a provider when the application has an explicit requirement, such as an HSM provider or a FIPS-compliant provider. Do not hard-code a provider name if the deployment runtime is not guaranteed to have that provider.

## 8. Generic PEM for Data Types Without a Java Class

Not every PEM label has a dedicated representation class in Java. For example, Java SE does not provide a PKCS #10 CSR class in `java.security` analogous to `X509Certificate`.

When encountering a label with no corresponding class, the decoder returns a generic `PEM` object:

~~~java
PEM request = PEMDecoder.of().decode(
        csrPem,
        PEM.class
);

System.out.println("PEM type: " + request.type());

byte[] base64Content = request.content();
byte[] decodedContent = request.decode();
byte[] leadingData = request.leadingData();
~~~

In JDK 27:

- `type()` returns the PEM label, for example `CERTIFICATE REQUEST`.
- `content()` returns the Base64 content as a byte array.
- `decode()` returns the binary content after Base64 decoding.
- `leadingData()` returns data appearing before the PEM header, or `null` if none is present.

A `PEM` object can be encoded back to text:

~~~java
String pemText = PEMEncoder.of().encodeToString(request);
~~~

`leadingData` is not included in the PEM string when re-encoding. If metadata at the beginning of the file is meaningful, the application must store and handle it separately.

The `PEM` object does not verify whether the Base64 content conforms to the structure of the label. For example, the constructor can create an object labeled `CERTIFICATE REQUEST` whose content is not a valid CSR. Parsing and verifying the PKCS #10 structure must be performed by a specialized API or library.

Do not treat generic `PEM` as proof that a key, certificate, or CSR has been cryptographically verified.

## 9. Supported Formats and Compatibility Limits

### 9.1. Prefer Standardized Formats

To improve compatibility across the JDK, OpenSSL, and PKI systems, exchange data in standard formats:

| Purpose | Recommended format |
|---|---|
| Public key | X.509 SubjectPublicKeyInfo, label `PUBLIC KEY` |
| Private key | PKCS #8, label `PRIVATE KEY` |
| Password-protected private key | PKCS #8 EncryptedPrivateKeyInfo, label `ENCRYPTED PRIVATE KEY` |
| Certificate | X.509 Certificate, label `CERTIFICATE` |
| Revocation list | X.509 CRL, label `X509 CRL` |

Some tools can produce algorithm-specific or tool-specific private key formats, such as `RSA PRIVATE KEY`, `EC PRIVATE KEY`, or `OPENSSH PRIVATE KEY`. These are not the same standardized PKCS #8 structure that the portable API focuses on supporting.

The Oracle JDK implementation notes recognition of certain unencrypted RSA private key cases with the `RSA PRIVATE KEY` label; this is an implementation note and should not be treated as a compatibility guarantee across all JDKs or all providers. When you control the output format, switch to PKCS #8 `PRIVATE KEY` or `ENCRYPTED PRIVATE KEY`.

### 9.2. PEM Bundles and Multiple Consecutive Blocks

A PEM file can contain multiple consecutive blocks, for example:

~~~text
-----BEGIN CERTIFICATE-----
...
-----END CERTIFICATE-----
-----BEGIN CERTIFICATE-----
...
-----END CERTIFICATE-----
~~~

Each block has its own label. Do not assume that a single call to `decode(String)` returns all blocks in a bundle; this overload returns one object corresponding to the decoded PEM. If sequential reading is needed, use `InputStream` and manage each decode call along exact footer boundaries.

When reading from an `InputStream`, if an I/O error occurs, the stream position may become inconsistent. The API documentation recommends not continuing to decode from the same stream after such an I/O error.

### 9.3. Providers May Support Additional PEM Types

The list of data types supported by the default implementation is not a maximum limit for every provider. Another provider may recognize additional PEM types. Therefore, applications need to handle the case where the decoder returns a generic `PEM` instead of assuming every label has a Java class.

## 10. API Differences Between JDK 26 and JDK 27

JDK 26 uses JEP 524 (second preview). JDK 27 uses JEP 538 (third preview). Some important changes:

| Aspect | JDK 26 — JEP 524 | JDK 27 — JEP 538 |
|---|---|---|
| Binary data interface | `DEREncodable` | Renamed to `BinaryEncodable` |
| `PEM` class | Record | Final class |
| Base64 content in `PEM` | `String` | `byte[]` |
| Leading data | Byte array could be shared directly per record semantics | Byte array is defensively copied |
| Decoding generic PEM content | `PEM` record | `PEM` class with `content()`, `decode()`, `type()`, `leadingData()` |
| Cryptographic errors | Uses existing exceptions from the prior preview | Adds `CryptoException` for cryptographic processing errors |
| Private key encryption | Has `withEncryption` | Continues support while expanding `EncryptedPrivateKeyInfo` handling |
| Specifying provider when decoding | No `withFactoriesOf` in the JDK 26 API | Has `withFactoriesOf(Provider)` |
| Encodable types | Supports preview DER objects | Uses `BinaryEncodable` for objects with binary representations, not limiting the name to DER |

Points to watch when migrating JDK 26 code to JDK 27:

- Replace `DEREncodable` with `BinaryEncodable`.
- Do not use `PEM.content()` as a `String` in JDK 27; it returns a byte array containing the Base64 content.
- `PEM.decode()` returns a Base64-decoded byte array.
- `PEM` is no longer a record; do not rely on record accessor semantics or sharing the `leadingData` array.
- Handle `CryptoException` when encoding/decoding with encryption.
- Use `withFactoriesOf(Provider)` if you need to control the provider creating `KeyFactory`/`CertificateFactory`.

Do not copy JDK 26 preview code into JDK 27 without checking data types and API signatures. Preview features can change between feature releases.

## 11. JDK 28 Progress and Choosing a Runtime

JEP 542 has been targeted for JDK 28 to finalize the PEM API after three preview rounds in JDK 25, 26, and 27.

Java SE 28 Early Access build 25 documentation currently shows:

- `PEMEncoder`, `PEMDecoder`, `PEM`, and `BinaryEncodable` no longer carry the preview mark.
- The methods `encode`, `encodeToString`, `decode`, `withEncryption`, `withDecryption`, and `withFactoriesOf` remain present.
- The API signatures are currently close to JDK 27, but this is draft documentation for JDK 28 EA and may continue to change.

How to choose a runtime:

| Purpose | Runtime and flags |
|---|---|
| Production application needing a released JDK | Use a vendor-supported GA JDK; if using the PEM API on JDK 27, accept preview status |
| Experimenting with the JDK 27 PEM API | JDK 27 with `--enable-preview` for both compile and run |
| Testing compatibility with the expected finalized API | JDK 28 Early Access; EA documentation currently does not mark the PEM API as preview |
| Future production | Wait for JDK 28 GA and confirm the final API in the official release documentation |

JDK 26 reached end of support on Oracle's roadmap in September 2026. Do not choose JDK 26 as a new deployment runtime merely because the lesson is named Java 26.

## 12. Compiling and Running with JDK 27 Preview

The PEM API in JDK 27 is a preview feature. Preview must be enabled in both the compiler and runtime:

~~~bash
javac --release 27 --enable-preview -d out PemKeyPairDemo.java
java --enable-preview -cp out PemKeyPairDemo
~~~

If testing on a vendor-supported JDK 26, replace `27` with `26`:

~~~bash
javac --release 26 --enable-preview -d out PemKeyPairDemo.java
java --enable-preview -cp out PemKeyPairDemo
~~~

The PEM API resides in the `java.base` module; no incubator module needs to be added.

When testing with a JDK 28 Early Access build where the PEM API is no longer marked preview in the corresponding documentation, do not use `--enable-preview` for the PEM API. However, only use EA for compatibility testing, not for production deployment.

If the compiler does not recognize `PEMEncoder`, `PEMDecoder`, or `BinaryEncodable`, check:

1. Whether the compiler is actually JDK 27 or later.
2. Whether `--release` is set lower than 27.
3. Whether `--enable-preview` was enabled when compiling.
4. Whether the runtime is the same feature release as the compiler.
5. Whether the IDE, CI, and terminal are actually using the same JDK.

## 13. Security Principles When Operating with PEM

PEM only formats data. Security depends on how keys, certificates, passwords, providers, and trust chains are managed.

- Do not commit private keys or PEMs containing private keys to Git, public artifacts, tickets, or logs.
- Do not print `PRIVATE KEY` or `ENCRYPTED PRIVATE KEY` contents to the console/logs.
- Use a secret manager or secure password provisioning mechanism; do not hard-code passwords.
- Keep private keys unencrypted only when there is a clear reason and storage is appropriately protected.
- If a key does not need to be exported, consider an HSM, smart card, or key management service instead of exporting to PEM.
- Use PKCS #8 `ENCRYPTED PRIVATE KEY` when storing a password-protected private key.
- Choose PBE algorithms and parameters according to current cryptographic policy; verify provider support before deployment.
- Verify certificates and trust chains independently after decoding.
- Verify that the public key in the certificate matches the intended private key.
- Do not treat successful Base64 decoding as verification of signature, origin, or data validity.
- When accepting PEM from untrusted sources, limit input size, block count, parse attempts, and handle errors in a controlled manner.

If the application uses multiple providers, test on the exact deployment provider and runtime. The PEM API creates objects via JCA; whether a provider supports a specific algorithm or format remains a condition that must be verified.

## 14. Integration Checklist

Before introducing PEM into an application:

1. Confirm the GA JDK and the preview status of that exact version.
2. Clearly identify the PEM label and inner structure: X.509, PKCS #8, CRL, or other data.
3. Use `decode(String, Class)` or `decode(InputStream, Class)` when the expected data type is known.
4. Use generic `PEM` when you need to preserve data without a corresponding Java class; do not treat that as full parsing/validation.
5. If private keys need encryption, choose a PBE policy and verify the provider.
6. Manage passwords via a secret manager or secure input source.
7. Validate certificate chains, validity periods, hostnames, intended usage, and revocation according to PKI policy.
8. Test encode/decode round-trips by comparing encodings or verifying signatures.
9. Test error handling with malformed PEM, wrong labels, wrong passwords, wrong providers, and truncated data.
10. Evaluate compatibility with OpenSSL or external systems using real fixtures.
11. Isolate the preview API behind an internal adapter/module for easier upgrading on JDK 28 GA or if the preview changes further.

## 15. Conclusion

The PEM API provides a unified way to convert keys, certificates, and CRLs between Java objects and the PEM format:

- `PEMEncoder` creates PEM from `BinaryEncodable`.
- `PEMDecoder` converts PEM into strongly typed Java objects.
- `withEncryption` and `withDecryption` support password-based encryption/decryption of PKCS #8 private keys.
- `EncryptedPrivateKeyInfo` allows control over the PBE algorithm and parameters.
- `PEM` holds PEM data that does not have a corresponding Java class, though it does not validate content itself.
- JDK 26 uses JEP 524 Preview 2; JDK 27 uses JEP 538 Preview 3 with significant changes to `BinaryEncodable` and the `PEM` class.
- JEP 542 is targeted for JDK 28; JDK 28 EA documentation no longer marks the PEM API as preview, but EA should only be used for testing until GA is released.

Treat PEM as an exchange format layer. Base64 encoding does not protect secrets, and successful decoding does not verify the trustworthiness of keys or certificates. Key management, passwords, providers, and PKI checks remain the application's own responsibility.

## Official References

- [JEP 524 — PEM Encodings of Cryptographic Objects (Second Preview, JDK 26)](https://openjdk.org/jeps/524)
- [JEP 538 — PEM Encodings of Cryptographic Objects (Third Preview, JDK 27)](https://openjdk.org/jeps/538)
- [JEP 542 — PEM Encodings of Cryptographic Objects (targeted JDK 28)](https://openjdk.org/jeps/542)
- [PEMEncoder — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/security/PEMEncoder.html)
- [PEMDecoder — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/security/PEMDecoder.html)
- [PEM — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/security/PEM.html)
- [PEMEncoder — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/security/PEMEncoder.html)
- [PEMDecoder — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/security/PEMDecoder.html)
- [PEM — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/security/PEM.html)
- [BinaryEncodable — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/security/BinaryEncodable.html)
- [EncryptedPrivateKeyInfo — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/javax/crypto/EncryptedPrivateKeyInfo.html)
- [JCA Reference Guide — Java SE 27, PEM Encoding and Decoding](https://docs.oracle.com/en/java/javase/27/security/java-cryptography-architecture-jca-reference-guide.html)
- [JDK 27 Security Enhancements — Inside Java](https://inside.java/2026/09/16/jdk27-security-enhancements/)
- [JEP 542 targeted to JDK 28 — Inside Java](https://inside.java/2026/10/06/jep542-target-jdk28/)
- [PEMEncoder — Java SE 28 Early Access API](https://download.java.net/java/early_access/jdk28/docs/api/java.base/java/security/PEMEncoder.html)
- [PEMDecoder — Java SE 28 Early Access API](https://download.java.net/java/early_access/jdk28/docs/api/java.base/java/security/PEMDecoder.html)
- [RFC 7468 — Textual Encodings of PKIX, PKCS, and CMS Structures](https://www.rfc-editor.org/rfc/rfc7468.html)
- [RFC 5958 — Asymmetric Key Packages](https://www.rfc-editor.org/rfc/rfc5958.html)
