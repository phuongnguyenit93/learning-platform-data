# Creating a PEMDecoder and Decoding to a Target Data Type

## Objectives

After this lesson, you will be able to:

- Create a decoder using `PEMDecoder.of()` and reuse the instance appropriately.
- Choose the target Java type directly in `decode(data, TargetType.class)`.
- Decode certificates, public keys, private keys, CRLs, and PEM data without a corresponding Java type.
- Distinguish decoding from `String` versus decoding from `InputStream`.
- Handle password-encrypted private keys and select a JCA Provider when needed.
- Recognize errors related to PEM labels, target types, input data, and providers.
- Enable the preview feature properly on JDK 26 and avoid depending on unstable APIs in production.

## 1. What Is PEMDecoder Used For?

PEM (Privacy-Enhanced Mail) is a text format used to store and exchange cryptographic data. A PEM block typically consists of:

1. A header line containing the data type label, for example `-----BEGIN CERTIFICATE-----`.
2. Base64-encoded binary content, usually DER data.
3. A footer line with the corresponding label, for example `-----END CERTIFICATE-----`.

Example shape of a public key:

~~~text
-----BEGIN PUBLIC KEY-----
BASE64_ENCODED_DER_DATA
-----END PUBLIC KEY-----
~~~

PEM is only a textual representation layer. The label in the header indicates the type of structure contained; it does not by itself verify the algorithm, key validity, owner identity, or certificate trustworthiness.

The JDK provides JCA APIs such as `KeyFactory`, `CertificateFactory`, and `X509Certificate` to work with cryptographic data. `PEMDecoder` adds the step of reading the PEM format and converting the data into the corresponding Java type, saving applications from manually stripping headers/footers, Base64-decoding, and constructing objects themselves.

In JDK 26, `PEMDecoder` is in the `java.security` package, `java.base` module, per JEP 470. This is a **preview API**, not a final Java SE API.

## 2. Creating a PEMDecoder with of()

Create a default decoder:

~~~java
import java.security.PEMDecoder;

PEMDecoder decoder = PEMDecoder.of();
~~~

This instance can be reused to decode multiple PEMs. `PEMDecoder` is immutable and thread-safe. When you need to configure a Provider or decrypt encrypted private keys, the configuration methods return a new instance.

There is no need to create a new decoder for every routine decode. Scope the instance appropriately for the application, but avoid keeping a password-configured decoder longer than necessary.

## 3. Selecting the Target Data Type with decode(data, Class)

Two important overloads are:

~~~java
DEREncodable decode(String pemText)

<S extends DEREncodable> S decode(String pemText, Class<S> targetType)
~~~

And the corresponding overloads taking `InputStream`:

~~~java
DEREncodable decode(InputStream input)

<S extends DEREncodable> S decode(InputStream input, Class<S> targetType)
~~~

`targetType` indicates which Java data type the application wants to receive. This avoids casting after decoding and makes the code's contract explicit.

For example, if you know the content is a certificate:

~~~java
X509Certificate certificate =
    decoder.decode(pemText, X509Certificate.class);
~~~

If you know the content is a public key:

~~~java
PublicKey publicKey =
    decoder.decode(pemText, PublicKey.class);
~~~

If you know the content is an unencrypted private key under the PKCS#8 label:

~~~java
PrivateKey privateKey =
    decoder.decode(privateKeyPem, PrivateKey.class);
~~~

The target type must match the PEM label and inner content. If a class incompatible with the data is requested, the decoder throws `ClassCastException`. If the PEM is malformed or cannot be decoded, the operation may throw `IllegalArgumentException`.

Do not use `Object.class` to avoid choosing a type. Pick a specific class if the input format is already specified in configuration or an interface contract.

## 4. Common PEM Labels and Returned Java Types

JDK 26 supports the following common PEM types:

| PEM Label | Default type | Types that can be explicitly requested |
|---|---|---|
| `CERTIFICATE` | `X509Certificate` | `X509Certificate.class` |
| `X509 CRL` | `X509CRL` | `X509CRL.class` |
| `PUBLIC KEY` | `PublicKey` | `X509EncodedKeySpec.class` |
| `PRIVATE KEY` | `PrivateKey`; may be `KeyPair` if encoding also contains public key | `PKCS8EncodedKeySpec.class`; public key or `X509EncodedKeySpec.class` may also be requested if encoding has public key |
| `ENCRYPTED PRIVATE KEY` | `EncryptedPrivateKeyInfo` if decoder has not configured decryption | `PrivateKey.class` when decoder is configured with password; corresponding key spec types can also be requested |
| Other labels | `PEM` | `PEM.class` |

For `PublicKey` and `PrivateKey`, the decoder returns the algorithm-specific class if supported by the provider, such as `RSAPublicKey`, `ECPublicKey`, `RSAPrivateKey`, or `ECPrivateKey`.

### Decoding a certificate

~~~java
X509Certificate certificate =
    PEMDecoder.of().decode(certificatePem, X509Certificate.class);

System.out.println(certificate.getSubjectX500Principal());
System.out.println(certificate.getIssuerX500Principal());
System.out.println(certificate.getNotAfter());
~~~

### Decoding a public key

~~~java
PublicKey publicKey =
    PEMDecoder.of().decode(publicKeyPem, PublicKey.class);

System.out.println(publicKey.getAlgorithm());
System.out.println(publicKey.getFormat());
~~~

### Decoding a private key

~~~java
PrivateKey privateKey =
    PEMDecoder.of().decode(privateKeyPem, PrivateKey.class);

System.out.println(privateKey.getAlgorithm());
~~~

Do not log or print private key contents. The example displays only the algorithm and format.

## 5. When Should You Request KeySpec Instead of Key?

`PublicKey` and `PrivateKey` are key objects that can be used directly in APIs such as `Signature`, `Cipher`, or `KeyAgreement`, depending on the algorithm and purpose.

`X509EncodedKeySpec` and `PKCS8EncodedKeySpec` represent key data in encoded form so the application can pass it to a specific `KeyFactory` or process it through a custom workflow.

For example, obtaining a public key as `X509EncodedKeySpec`:

~~~java
X509EncodedKeySpec keySpec =
    decoder.decode(publicKeyPem, X509EncodedKeySpec.class);

System.out.println(keySpec.getFormat()); // X.509
~~~

For example, obtaining a private key as `PKCS8EncodedKeySpec`:

~~~java
PKCS8EncodedKeySpec keySpec =
    decoder.decode(privateKeyPem, PKCS8EncodedKeySpec.class);

System.out.println(keySpec.getFormat()); // PKCS#8
~~~

Choose `PublicKey` or `PrivateKey` when you want to use the constructed cryptographic object. Choose `KeySpec` when the application needs to keep the standardized representation or wants to invoke `KeyFactory` itself with a chosen Provider/algorithm.

Do not confuse a PEM label with a Java class. For example, `PUBLIC KEY` is the label of a public key structure in PEM; `X509EncodedKeySpec` is a Java type that can be requested to receive the corresponding encoding.

## 6. Decoding Data Without a Corresponding Java Type Using PEM.class

If the PEM label does not map to a cryptographic object recognized by the JDK, the decoder returns `PEM`. You can request this type explicitly:

~~~java
PEM pem = decoder.decode(pemText, PEM.class);

System.out.println(pem.type());

byte[] derBytes = pem.decode();
byte[] leadingData = pem.leadingData();
~~~

`PEM` is a preview record in JDK 26, containing:

- `type()`: the PEM label, for example `CERTIFICATE REQUEST` or `CMS`.
- `content()`: the Base64 content, excluding header and footer.
- `leadingData()`: text data appearing before the PEM header; may be `null`.
- `decode()`: Base64-decodes `content()` into a byte array.

Use `PEM.class` when the application needs to process the content itself or needs to inspect the label and accompanying data. Do not treat the decoder returning `PEM` as confirmation that the inner content is cryptographically valid.

Note: `PEM` does not check that `type` conforms to RFCs, that `content` is valid Base64, or that the Base64-decoded data actually corresponds to the label. When creating `PEM` manually, the constructor does not perform those checks either. The `leadingData` array is not defensively copied; if you need to keep an independent copy, clone it:

~~~java
byte[] leading = pem.leadingData();
byte[] safeCopy = leading == null ? null : leading.clone();
~~~

## 7. Decoding from String

When the PEM is already available in configuration or has been read into a string, use the `String` overload:

~~~java
String pemText = Files.readString(
    Path.of("server-cert.pem"),
    StandardCharsets.UTF_8
);

X509Certificate certificate =
    PEMDecoder.of().decode(pemText, X509Certificate.class);
~~~

The API reads the string content in UTF-8. If no PEM data is found, `decode(String)` throws `IllegalArgumentException`. Syntax errors or mismatched target classes must also be handled at the data-reading boundary.

For recognized cryptographic types, non-PEM data appearing before the header may be ignored. If you need to preserve data preceding the PEM header, request `PEM.class` and read `leadingData()`.

Do not read a private key file into a string and then log it, include it in exception messages, or store it in observability systems. When possible, read from files using `InputStream` and control file access permissions.

## 8. Decoding from InputStream and Resource Management

Use `InputStream` when reading directly from a file or streaming data source:

~~~java
static X509Certificate readCertificate(Path path) throws IOException {
    try (InputStream input = Files.newInputStream(path)) {
        return PEMDecoder.of().decode(input, X509Certificate.class);
    }
}
~~~

`decode(InputStream, Class)` reads until the end of the PEM footer or the end of the stream. The application is responsible for closing the stream; place the stream in try-with-resources to ensure the resource is closed even if decoding fails.

If an I/O error occurs while reading, the stream's read position may become inconsistent. The Javadoc recommends not continuing to use that stream to decode further data. If no PEM data is found or the stream ends unexpectedly, the API may throw `EOFException`; I/O or syntax errors can also throw `IOException` or `IllegalArgumentException`.

One decode call processes one PEM object up to its footer. If the application processes a bundle file containing multiple PEM blocks, clearly define the bundle structure and block-splitting rules; do not assume a single call automatically returns a list of all certificates or keys.

## 9. Decoding an Encrypted Private Key

A private key can be stored under the `ENCRYPTED PRIVATE KEY` label. If the decoder has not been configured with a password, the default result is `EncryptedPrivateKeyInfo`:

~~~java
EncryptedPrivateKeyInfo encrypted =
    PEMDecoder.of().decode(
        encryptedPrivateKeyPem,
        EncryptedPrivateKeyInfo.class
    );
~~~

If you want the decoder to decrypt and return a `PrivateKey`, configure it with `withDecryption(char[])`:

~~~java
char[] password = obtainPassword();

try {
    PEMDecoder decoder =
        PEMDecoder.of().withDecryption(password);

    PrivateKey privateKey =
        decoder.decode(encryptedPrivateKeyPem, PrivateKey.class);

    usePrivateKey(privateKey);
} finally {
    Arrays.fill(password, '\0');
}
~~~

`obtainPassword()` and `usePrivateKey()` are application-provided functions. Do not hard-code passwords in source code, store passwords in logs or exception messages, or commit files containing secrets to a repository.

JDK 26 clones the password array and retains a copy in the configured decoder. Therefore, clearing the original password array with `Arrays.fill` does not clear the internal copy held by the decoder. Limit the lifetime of a decryption-configured decoder and do not retain it as a long-lived singleton unless necessary.

A decryption-configured decoder can still decode unencrypted PEMs. If decryption fails, the API throws an error; do not automatically treat a password failure as a reason to try interpreting the private key in a different format.

## 10. Selecting a JCA Provider with withFactory

JCA uses Providers to supply implementations for cryptographic services. If an application needs to use a specific Provider to create keys or certificates, configure the decoder:

~~~java
PEMDecoder decoder =
    PEMDecoder.of().withFactory(provider);

PublicKey publicKey =
    decoder.decode(publicKeyPem, PublicKey.class);
~~~

`provider` is a `java.security.Provider` instance chosen by the application. In JDK 26, `withFactory(Provider)` configures the decoder to use `KeyFactory` and `CertificateFactory` from that Provider.

The method returns a new decoder; the original instance is unchanged. Errors when the Provider lacks a suitable implementation occur during decoding. Therefore, verify the required provider and algorithms on the exact deployment JDK/runtime.

Do not assume every Provider supports every algorithm or every key type. If the application depends on a non-JDK Provider, test separately on the deployment environment and manage the Provider version as a security dependency.

## 11. Distinguishing PEM Decoding from Validation and Trust Verification

`PEMDecoder` converts PEM data into Java objects. Successful decoding does not mean the data is trustworthy.

For example, after obtaining an `X509Certificate`, the application still needs to verify business and security requirements:

- Whether the certificate is within its validity period.
- Whether the certificate chain connects to a trusted trust anchor.
- Whether the certificate matches the intended use, key usage, and extended key usage.
- Whether the hostname or peer identity matches the certificate when using TLS.
- Whether the certificate has been revoked per the system's checking policy.

`certificate.checkValidity()` only checks the validity time interval. It does not replace certificate chain validation or hostname verification.

Similarly, decoding a `PublicKey` does not verify that the key belongs to the sender. Decoding a `PrivateKey` does not prove that the key matches the certificate or public key the application intends to use. Verification steps must be performed according to the application's protocol and trust policy.

## 12. Common Errors

| Situation | Possible outcome | Resolution |
|---|---|---|
| No valid PEM header/footer found | `IllegalArgumentException` or `EOFException` depending on overload | Check file, encoding, header/footer, and input data |
| Wrong target class chosen | `ClassCastException` | Use the class matching the PEM label and data type |
| Corrupted Base64/DER data | Decoding error or `IllegalArgumentException` | Verify the source and integrity of the PEM |
| Provider does not support algorithm | Error while constructing key/certificate | Choose a Provider with a suitable implementation |
| Private key encrypted but no password configured | Returns `EncryptedPrivateKeyInfo` | Use `withDecryption(char[])` if authorized to decrypt |
| Wrong password or corrupted encrypted data | Decryption failure | Handle as a security error; do not blindly fall back |
| Using stream after read error | Read position may be inconsistent | Close stream and reopen from a trusted source |

Do not catch every exception and return `null`. That causes formatting errors, wrong passwords, or missing Providers to be mistaken for "no key". Translate errors into appropriate domain messages while avoiding putting PEM content or secrets into logs.

## 13. Safety When Handling Keys and Certificates

PEM often contains public data such as certificates or secret data such as private keys. Apply protection policies according to the data type:

- Restrict read permissions on private key files; only necessary accounts and processes may access them.
- Do not write private-key PEMs into logs, telemetry, exceptions, or error reports.
- Do not place passwords, private keys, or sensitive data into source code, public test fixtures, or repositories.
- Limit file sizes and input sources before decoding to prevent uncontrolled memory consumption.
- Obtain passwords from a secret manager or secure secret-provisioning mechanism; avoid storing passwords in `String` when avoidable.
- Do not retain `PrivateKey` or decryption-configured decoders longer than their necessary lifetime.
- Do not treat externally supplied data as trusted solely because PEM parsing succeeded.
- Verify algorithm, key size, and system cryptographic policy before accepting a key.

A PEM decoder does not replace key lifecycle management, secure key storage, certificate validation, signature verification, or key rotation policies.

## 14. Enabling Preview and Running on JDK 26

In JDK 26, `PEMDecoder`, `DEREncodable`, `PEM`, and `PEMEncoder` belong to the preview feature under JEP 470. This was the first preview API for the PEM feature; it appeared in JDK 25 and is not yet a final Java SE API in JDK 26.

To compile examples with JDK 26:

~~~bash
javac --release 26 --enable-preview -d out PemExample.java
~~~

Run with the same JDK 26 and preview enabled:

~~~bash
java --enable-preview -cp out PemExample
~~~

Preview must be enabled at both compile time and runtime. `--add-modules` is not required because the API belongs to the `java.base` module. If using an IDE or build tool, configure compiler release 26 and run applications/tests with `--enable-preview`.

JDK 27 continues PEM Encodings of Cryptographic Objects under JEP 524 (Second Preview). Preview APIs may change between releases; recompile and check the Javadoc for the exact target JDK version. Do not assume code compiled with JDK 26 will remain compatible as-is with JDK 27 or later releases.

## 15. When Should You Use PEMDecoder?

| Need | How to use |
|---|---|
| Read a PEM certificate | `decode(text, X509Certificate.class)` |
| Read a PEM public key | `decode(text, PublicKey.class)` |
| Read an unencrypted PKCS#8 private key | `decode(text, PrivateKey.class)` |
| Read an encrypted private key | `withDecryption(password).decode(text, PrivateKey.class)` |
| Receive KeySpec instead of Key | Request `X509EncodedKeySpec.class` or `PKCS8EncodedKeySpec.class` |
| Read a PEM type without a Java class | `decode(text, PEM.class)` |
| Read from a file/stream | Use `InputStream` overload with try-with-resources |
| Need a specific Provider | `withFactory(provider)` before decoding |

If an application needs a stable API across multiple JDKs, JCA APIs such as `CertificateFactory`, `KeyFactory`, `PKCS8EncodedKeySpec`, `X509EncodedKeySpec`, and `Base64` remain stable options for building PEM-reading pipelines for defined formats. There is no need to expose preview `PEMDecoder` in a public API merely to save a few lines of conversion.

## Conclusion

`PEMDecoder.of()` creates a decoder, and `decode(data, TargetType.class)` lets you choose the target Java type right at decode time. JDK 26 supports common types such as `X509Certificate`, `X509CRL`, `PublicKey`, `PrivateKey`, `KeyPair`, KeySpec, and `EncryptedPrivateKeyInfo`; for unmapped types, `PEM.class` can be requested to obtain the label, Base64 content, and leading data. Use `InputStream` with try-with-resources, configure `withDecryption(char[])` for encrypted private keys, and use `withFactory(Provider)` when a specific Provider is needed. In JDK 26, the API is still preview under JEP 470, so `--enable-preview` must be enabled at both compile and runtime, and compatibility must be evaluated before production use.

## References

- [JEP 470: PEM Encodings of Cryptographic Objects (Preview)](https://openjdk.org/jeps/470)
- [JDK 26 API – PEMDecoder](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/security/PEMDecoder.html)
- [JDK 26 API – PEM](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/security/PEM.html)
- [JDK 26 API – DEREncodable](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/security/DEREncodable.html)
- [JDK 26 API – EncryptedPrivateKeyInfo](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/javax/crypto/EncryptedPrivateKeyInfo.html)
- [Java Cryptography Architecture (JCA) Reference Guide](https://docs.oracle.com/en/java/javase/26/security/java-cryptography-architecture-jca-reference-guide.html)
- [JEP 524: PEM Encodings of Cryptographic Objects (Second Preview), JDK 27](https://openjdk.org/jeps/524)
- [RFC 7468: Textual Encodings of PKIX, PKCS, and CMS Structures](https://www.rfc-editor.org/rfc/rfc7468)
