# Distinguishing the PEM Wrapper from Inner Key or Certificate Data Structures

## 1. Purpose and Context

In Java systems integrating TLS, digital signatures, client authentication, or enterprise PKI, keys and certificates are often exchanged as files with `.pem`, `.crt`, `.cer`, or `.key` extensions. A string beginning with `-----BEGIN CERTIFICATE-----` looks like a single complete data format, yet in practice it consists of multiple distinct layers.

**PEM (Privacy-Enhanced Mail)** is a text representation layer for transporting binary data. The PEM body is typically Base64 of a binary structure such as ASN.1 DER. It is the inner structure that describes the specific cryptographic object: an X.509 certificate, SubjectPublicKeyInfo, a PKCS #8 private key, a CRL, or another PKCS/CMS structure.

Looking only at the PEM label can lead to mistaking a PKCS #8 private key for a PKCS #1 RSA private key, or mistaking an X.509 certificate for a PKCS #10 certificate signing request. These structures can all be wrapped in PEM, yet they are not interchangeable.

The lesson **Distinguishing the PEM Wrapper from Inner Key or Certificate Data Structures**, belonging to the **PEM Encodings** chapter of the **JAVA_VERSION_JAVA25** track, focuses on:

1. PEM text structure: BEGIN/END labels and Base64.
2. Relationships between PEM, ASN.1, DER, and PKCS/X.509 standards.
3. Meanings of the `CERTIFICATE`, `PUBLIC KEY`, `PRIVATE KEY`, and `ENCRYPTED PRIVATE KEY` labels.
4. Distinguishing PKCS #8, PKCS #1, SEC1, SubjectPublicKeyInfo, and X.509 Certificates.
5. Using Java 25's `PEMDecoder`, `PEMEncoder`, `DEREncodable`, and `PEMRecord` APIs.
6. Determining what the decoder parses and what still requires application-level security verification.
7. Recognizing API changes across JDK 26, 27, and JDK 28.

**Version scope:** API examples in this lesson use JDK 25 and **JEP 470 – PEM Encodings (Preview)**. This API requires enabling preview in Java 25. As of 2026-11-27, JDK 27 still holds the third preview; JEP 542 finalized the API in the JDK 28 Early Access branch. The version history section distinguishes exact API names so source code is not mixed across releases.

## 2. PEM Is a Text Wrapper, Not a Key Structure

A PEM block typically takes the form:

~~~text
-----BEGIN CERTIFICATE-----
MIIB...Base64-encoded-data...==
-----END CERTIFICATE-----
~~~

This block comprises three parts:

| Part | Role |
| --- | --- |
| **BEGIN label** | States the type of data the PEM block claims to contain. |
| **Base64 body** | Converts binary bytes into ASCII characters for easy storage and exchange. |
| **END label** | Closes the block; the label must match the opening label per formatting rules. |

The data flow can be visualized as follows:

~~~mermaid
flowchart TD
    A["Java cryptographic object"] --> B["Binary encoding"]
    B --> C["ASN.1 structure encoded as DER"]
    C --> D["Base64 text"]
    D --> E["PEM BEGIN label + body + END label"]
    E --> F["File, email, config, or secret store"]
    F --> G["PEM decoder"]
    G --> H["Base64 decode"]
    H --> I["Binary ASN.1 payload"]
    I --> J["Parse into key / certificate / CRL"]
~~~

**PEM does not describe the entire cryptographic structure itself.** The label hints at the expected structure type; Base64 merely encodes the byte representation. To determine what fields are inside, which algorithm is used, what type of public key it is, or who signed a certificate, the payload must be parsed according to the corresponding standard.

PEM also does not encrypt secrets, sign data, or verify origin on its own. Anyone can Base64-encode a byte sequence and place it between two BEGIN/END lines.

## 3. ASN.1 and DER Sit at the Inner Layer

Many key and certificate structures in the PKI ecosystem are described using **ASN.1 (Abstract Syntax Notation One)**. ASN.1 defines data structures independently of programming languages—for example, a Certificate having issuer, subject, validity, subject public key, and signature fields.

ASN.1 is a data description model; it is not a single fixed byte sequence. Turning an ASN.1 structure into bytes requires an encoding rule:

- **BER (Basic Encoding Rules):** a flexible family of ASN.1 encoding rules.
- **DER (Distinguished Encoding Rules):** a more canonical subset of BER, specifying a single canonical representation for valid structures.

Many PKIX and PKCS key/certificate formats use DER inside PEM payloads. RFC 7468 describes textual encodings for PKIX, PKCS, and CMS structures; some structures allow BER, but DER is generally preferred for a deterministic representation.

~~~text
PEM text
  └── Base64 decode
        └── DER bytes (common)
              └── ASN.1 value
                    └── Certificate / SubjectPublicKeyInfo /
                        PrivateKeyInfo / EncryptedPrivateKeyInfo ...
~~~

### DER Is Not Base64

Base64 is a layer representing bytes as characters. DER is how an ASN.1 value is encoded into bytes. Any bytes can be Base64-encoded, including non-DER data. Therefore:

- Successful Base64 decoding does not prove the payload is valid DER.
- Successful DER parsing does not prove the certificate is trustworthy.
- Successful certificate parsing does not prove the certificate is valid for a hostname or intended usage.

Each layer must be checked with the appropriate parser and validation workflow.

## 4. Meaning of the PEM Label

Common labels per RFC 7468:

| PEM label | Inner structure type | Commonly related standard |
| --- | --- | --- |
| `CERTIFICATE` | X.509 certificate | X.509 / RFC 5280 |
| `PUBLIC KEY` | SubjectPublicKeyInfo (SPKI) | X.509 / RFC 5280 |
| `PRIVATE KEY` | Unencrypted PrivateKeyInfo or OneAsymmetricKey | PKCS #8 / RFC 5208, RFC 5958 |
| `ENCRYPTED PRIVATE KEY` | EncryptedPrivateKeyInfo | PKCS #8 |
| `X509 CRL` | Certificate Revocation List | X.509 / RFC 5280 |
| `CERTIFICATE REQUEST` | CertificationRequest | PKCS #10 / RFC 2986 |
| `PKCS7` or `CMS` | Corresponding SignedData/ContentInfo structure | PKCS #7 / CMS |

The label is a conventional textual identifier of the payload type. It is not an encryption algorithm, not a Java class name, and not proof that the payload actually matches the label.

### Standard Labels and Historical Labels

For certificates, RFC 7468 requires generators to use the **`CERTIFICATE`** label. Legacy labels such as `X509 CERTIFICATE` or `X.509 CERTIFICATE` appeared in some tools. Parsers may support them for compatibility, but new applications should emit the standard label.

Do not alter labels by editing text manually. For example, changing `BEGIN RSA PRIVATE KEY` to `BEGIN PRIVATE KEY` does not convert a PKCS #1 payload into PKCS #8; it only changes the outer text without modifying the inner ASN.1 structure.

## 5. Distinguishing Common Private Key Forms

A common cause of integration errors is assuming all files containing `PRIVATE KEY` share the same structure.

| Label | Inner structure | Description |
| --- | --- | --- |
| `PRIVATE KEY` | PKCS #8 `PrivateKeyInfo` or RFC 5958 `OneAsymmetricKey` | General container with algorithm identifier and private key bytes; can carry a public key as well in OneAsymmetricKey form. |
| `ENCRYPTED PRIVATE KEY` | PKCS #8 `EncryptedPrivateKeyInfo` | PKCS #8 container holding encryption algorithm, parameters, and encrypted private key data. |
| `RSA PRIVATE KEY` | PKCS #1 `RSAPrivateKey` | RSA-specific key structure containing RSA parameters such as modulus and private exponent. |
| `EC PRIVATE KEY` | SEC 1 `ECPrivateKey` | Elliptic-curve private key structure per SEC 1, not PKCS #8. |

### PKCS #8: General Container

PKCS #8 does not define a single key algorithm. It provides a structure to hold a private key along with an algorithm identifier and associated parameters. Thus, an RSA, EC, or other algorithm key can be represented in the same PKCS #8 container type.

### PKCS #1: RSA-Specific Structure

PKCS #1 `RSAPrivateKey` directly contains the mathematical RSA parameters. It is not a PKCS #8 structure. Java's `PKCS8EncodedKeySpec` API expects PKCS #8 data, so you cannot simply Base64-decode `RSA PRIVATE KEY` and pass it directly into `PKCS8EncodedKeySpec`.

### SEC 1: EC-Specific Structure

SEC 1 `ECPrivateKey` is a different structure from PKCS #8. Some tools export `EC PRIVATE KEY` files; direct reading support depends on the library/provider. The JDK 25 PEM API lists standard support for `PRIVATE KEY`, while implementation notes may additionally support `RSA PRIVATE KEY`; do not assume `EC PRIVATE KEY` is supported by every JDK.

If a system requires PKCS #8, convert using a trusted tool or provider and verify the key again after conversion. Never manually edit labels to fake a format conversion.

## 6. Distinguishing PUBLIC KEY and RSA PUBLIC KEY

The following two forms are also not synonymous:

| Label | Structure | Content |
| --- | --- | --- |
| `PUBLIC KEY` | X.509 SubjectPublicKeyInfo | AlgorithmIdentifier and BIT STRING containing public-key data. |
| `RSA PUBLIC KEY` | PKCS #1 `RSAPublicKey` | Direct RSA structure comprising modulus and public exponent. |

SPKI can describe many public key algorithms, not only RSA. The AlgorithmIdentifier inside the payload specifies the algorithm and associated parameters.

This is why `X509EncodedKeySpec` is typically used for `PUBLIC KEY` data, whereas PKCS #1 `RSA PUBLIC KEY` data must be converted or parsed with a corresponding API. Do not assume all public-key PEMs share the same binary layout.

## 7. CERTIFICATE Is Not Synonymous with PUBLIC KEY

An X.509 certificate is more than a public key. A Certificate structure contains:

- Version and serial number.
- Signature algorithm identifier.
- Issuer and Subject.
- Validity period.
- SubjectPublicKeyInfo.
- Extensions, such as Subject Alternative Name, Key Usage, and Basic Constraints.
- The issuer's signature over the certificate data.

The public key resides inside the certificate in the SubjectPublicKeyInfo field, but the certificate also binds that key to a subject, issuer, validity period, and other attributes.

~~~text
-----BEGIN CERTIFICATE-----
Base64(DER(ASN.1 Certificate {
    tbsCertificate {
        issuer,
        subject,
        validity,
        subjectPublicKeyInfo,
        extensions,
        ...
    },
    signatureAlgorithm,
    signatureValue
}))
-----END CERTIFICATE-----
~~~

When Java `PEMDecoder` reads `CERTIFICATE`, it creates an `X509Certificate`. Successful parsing only proves the data can be represented as a certificate object; the application must still verify trust chain, validity, hostname, key usage, policy, and revocation as required.

## 8. CRL, CSR, and Bundles Also Have Distinct Payloads

### CRL

`X509 CRL` contains a list of revoked certificates issued by a CA. Java provides `X509CRL` and `CertificateFactory` for processing CRLs. A CRL is neither a certificate nor a list of public keys.

### CSR

`CERTIFICATE REQUEST` typically contains a PKCS #10 CertificationRequest structure, including subject, SubjectPublicKeyInfo, attributes, and the requester's signature. A CSR is not yet a certificate issued by a CA.

In Java 25, `PEMRecord` can hold the PEM type and Base64 payload for certain types lacking a corresponding JDK cryptographic class, such as PKCS #10. Having a `PEMRecord` does not mean the JDK verified the CSR signature or checked the ASN.1 contents.

### Certificate Bundle/Chain

A PEM file may contain multiple consecutive blocks:

~~~text
-----BEGIN CERTIFICATE-----
...leaf certificate...
-----END CERTIFICATE-----
-----BEGIN CERTIFICATE-----
...intermediate CA...
-----END CERTIFICATE-----
-----BEGIN CERTIFICATE-----
...root CA...
-----END CERTIFICATE-----
~~~

These are multiple independent PEM objects placed in the same file, not a single ASN.1 certificate. The order is typically organized from leaf to intermediate, but the application must still identify and validate the certificate chain rather than trusting the file order.

## 9. Does PEM Encrypt Data?

**No. Base64 is not encryption.** Anyone with an unencrypted PEM file can Base64-decode it to obtain the binary payload.

| Form | Secret? | Meaning |
| --- | --- | --- |
| `BEGIN CERTIFICATE` | No | Certificates are meant to be distributed publicly. |
| `BEGIN PUBLIC KEY` | No | Public keys are designed to be shared. |
| `BEGIN PRIVATE KEY` | No | Private key in unencrypted PKCS #8 form; file and access permissions must be protected. |
| `BEGIN ENCRYPTED PRIVATE KEY` | Has private-key encryption layer | Payload is PKCS #8 EncryptedPrivateKeyInfo, using PBE and password/key for decryption. |

You cannot conclude a private key is well-protected merely by seeing the `ENCRYPTED PRIVATE KEY` label. You must evaluate the encryption algorithm, parameters, password strength, and storage policy.

### Do Not Misuse Historical Private Key Encryption Formats

Some older tools export private key PEMs with extra headers such as:

~~~text
Proc-Type: 4,ENCRYPTED
DEK-Info: ...
~~~

This is a historical PEM encryption format, not the modern PKCS #8 `EncryptedPrivateKeyInfo` structure. It should not be chosen for new designs. Prefer encrypted PKCS #8 with supported PBE algorithms and current cryptographic policies; when reading legacy files, check provider/tool compatibility rather than assuming the new PEM API handles all historical variants.

## 10. Which PEM APIs Does Java 25 Add?

**JEP 470 – PEM Encodings (Preview)** introduces APIs in module `java.base`, package `java.security`:

| API | Role |
| --- | --- |
| `PEMDecoder` | Reads PEM text or InputStream and converts payload into a Java cryptographic object when the data type is supported. |
| `PEMEncoder` | Converts a cryptographic object into PEM text or a byte array. |
| `DEREncodable` | Preview marker interface for Java security objects representable in DER. |
| `PEMRecord` | Holds the type label, Base64 content, and data preceding the PEM block if any. |
| `EncryptedPrivateKeyInfo` | Represents an encrypted private key per PKCS #8; JDK 25 adds preview APIs to encrypt/decrypt with a password or key. |

These APIs are preview in Java 25. Preview must be enabled at compile time and runtime; do not put Java 25 preview source code into public libraries without accounting for signature changes in later releases.

Because the classes reside in module `java.base`, no external modules beyond the JDK are needed. Example compiling and running a program using the PEM API:

~~~bash
javac --enable-preview --release 25 -d out src/PemDemo.java
java --enable-preview -cp out PemDemo
~~~

Compiler and runtime must both use JDK 25. Enabling `--enable-preview` only at compile time is insufficient. For JDK 27, compile targeting release 27 and use `BinaryEncodable`/`PEM`; for JDK 28 EA per JEP 542, the API is finalized and does not require `--enable-preview`.

## 11. Reading PEM into Java Objects with PEMDecoder

Example reading a certificate, public key, and private key:

~~~java
import java.security.PrivateKey;
import java.security.PublicKey;
import java.security.PEMDecoder;
import java.security.cert.X509Certificate;

public final class ReadPemObjects {

    static X509Certificate readCertificate(String pem) {
        return PEMDecoder.of().decode(pem, X509Certificate.class);
    }

    static PublicKey readPublicKey(String pem) {
        return PEMDecoder.of().decode(pem, PublicKey.class);
    }

    static PrivateKey readPrivateKey(String pem) {
        return PEMDecoder.of().decode(pem, PrivateKey.class);
    }
}
~~~

The `decode(String, Class)` overload requests a result type matching the PEM label and payload. For example:

- `CERTIFICATE` can be decoded into `X509Certificate`.
- `PUBLIC KEY` can be decoded into `PublicKey`.
- `PRIVATE KEY` can be decoded into `PrivateKey`.
- `ENCRYPTED PRIVATE KEY`, when decryption is not configured, returns `EncryptedPrivateKeyInfo`.

If the requested type does not match the PEM content, the decoder may throw `ClassCastException` or a decode error. Do not catch the exception and continue using a null or empty object as though the data were valid.

### Using Decode Without Specifying a Class

When the exact object type is unknown, you can receive `DEREncodable` and branch:

~~~java
import java.security.DEREncodable;
import java.security.PEMDecoder;
import java.security.PublicKey;
import java.security.PrivateKey;
import java.security.cert.X509Certificate;

DEREncodable decoded = PEMDecoder.of().decode(pemText);

if (decoded instanceof X509Certificate certificate) {
    System.out.println(certificate.getSubjectX500Principal());
} else if (decoded instanceof PublicKey publicKey) {
    System.out.println(publicKey.getAlgorithm());
} else if (decoded instanceof PrivateKey privateKey) {
    System.out.println(privateKey.getAlgorithm());
} else {
    throw new IllegalArgumentException(
            "PEM type not yet handled by application: " + decoded.getClass());
}
~~~

In production code, you should also handle `X509CRL`, `EncryptedPrivateKeyInfo`, and `PEMRecord`. Do not treat the `else`/default branch as safe data; it may be a valid PEM type that the application does not yet support.

## 12. PEMRecord Holds Payloads Without a Java Class

In Java 25, `PEMRecord` represents a PEM block with three components:

| Component | Meaning |
| --- | --- |
| `type()` | Label, e.g., `CERTIFICATE REQUEST`. |
| `content()` | Base64 text, excluding BEGIN/END. |
| `leadingData()` | Text data bytes appearing before the PEM header in the input. |

Example reading a CSR into a record:

~~~java
import java.security.PEMDecoder;
import java.security.PEMEncoder;
import java.security.PEMRecord;

PEMRecord request = PEMDecoder.of().decode(
        csrPemText, PEMRecord.class);

System.out.println(request.type());
String base64Payload = request.content();

String samePayloadTypePem =
        PEMEncoder.of().encodeToString(request);
~~~

`PEMRecord` is a class holding general PEM structure; it does not automatically parse or validate the ASN.1 payload. When encoding the record, `PEMEncoder` uses `type()` and `content()` to generate the header/body/footer; `leadingData()` is not emitted back to the output.

A safety note: the `PEMRecord` constructor does not verify whether `content` is valid Base64 or matches the `type` label. The `leadingData` field is a `byte[]` and is not fully defensively copied under the Java 25 contract. Do not use this record as a validation boundary for untrusted data.

## 13. Creating PEM from Java Objects with PEMEncoder

Example converting certificates and keys into text:

~~~java
import java.security.KeyPair;
import java.security.PEMEncoder;
import java.security.PrivateKey;
import java.security.PublicKey;
import java.security.cert.X509Certificate;

public final class WritePemObjects {

    static String encodeCertificate(X509Certificate certificate) {
        return PEMEncoder.of().encodeToString(certificate);
    }

    static String encodePublicKey(PublicKey publicKey) {
        return PEMEncoder.of().encodeToString(publicKey);
    }

    static String encodePrivateKey(PrivateKey privateKey) {
        return PEMEncoder.of().encodeToString(privateKey);
    }

    static String encodeKeyPair(KeyPair keyPair) {
        return PEMEncoder.of().encodeToString(keyPair);
    }
}
~~~

Per the Java 25 API:

- `X509Certificate` is encoded with the `CERTIFICATE` label.
- `PublicKey` is encoded with the `PUBLIC KEY` label and SubjectPublicKeyInfo payload.
- `PrivateKey` is encoded with the `PRIVATE KEY` label and PKCS #8 payload.
- `KeyPair` is encoded as PKCS #8 v2.0 OneAsymmetricKey with the `PRIVATE KEY` label.

Not every `PrivateKey` is exportable. A key residing in an HSM or a signing-only provider may return `null` from `getEncoded()` or disallow exporting data. `PEMEncoder` cannot turn a non-exportable key into PEM; keep the key inside the provider/HSM and use the appropriate signing API.

## 14. Encrypting a Private Key into ENCRYPTED PRIVATE KEY

JDK 25 allows configuring an encoder to encrypt a private key with a password:

~~~java
import java.security.PrivateKey;
import java.security.PEMEncoder;
import java.util.Arrays;

static String encodeEncryptedPrivateKey(
        PrivateKey privateKey, char[] password) {
    try {
        return PEMEncoder.of()
                .withEncryption(password)
                .encodeToString(privateKey);
    } finally {
        Arrays.fill(password, '\0');
    }
}
~~~

The result is a PEM with the `ENCRYPTED PRIVATE KEY` label, containing PKCS #8 ASN.1 `EncryptedPrivateKeyInfo`. In JDK 25, `withEncryption(char[])` uses the runtime's default encryption algorithm. The security property `jdk.epkcs8.defaultAlgorithm` determines the default algorithm; default parameters depend on the provider.

If you need to specify an explicit PBE algorithm or parameters, use the preview API `EncryptedPrivateKeyInfo.encryptKey(...)` with an `AlgorithmParameterSpec` and appropriate provider, then pass the returned object to `PEMEncoder`. Choose the algorithm, iteration/cost, and parameters based on current security policies; never pick an arbitrary number or legacy algorithm just for illustration.

`char[]` allows clearing the application-owned copy after use, but cannot guarantee every internal copy held by the provider/JVM is cleared immediately. Never write passwords into logs, command lines, source control, or public configurations.

## 15. Decoding ENCRYPTED PRIVATE KEY

The decoder can be configured with a password:

~~~java
import java.security.PEMDecoder;
import java.security.PrivateKey;
import java.util.Arrays;

static PrivateKey decodeEncryptedPrivateKey(
        String encryptedPem, char[] password) {
    try {
        return PEMDecoder.of()
                .withDecryption(password)
                .decode(encryptedPem, PrivateKey.class);
    } finally {
        Arrays.fill(password, '\0');
    }
}
~~~

`withDecryption` returns a new decoder configured to decrypt private keys. The decoder can also read unencrypted PEMs. If decryption is not configured, `ENCRYPTED PRIVATE KEY` is returned as `EncryptedPrivateKeyInfo`; the application can decrypt that object using the password/key and the corresponding API.

Do not confuse the three steps:

1. The PEM decoder strips the text/Base64 layer and parses the PKCS #8 structure.
2. PBE decryption decrypts the private key content using the password or encryption key.
3. `KeyFactory`/provider turns the encoded key material into a usable `PrivateKey`.

A wrong password, wrong algorithm, corrupted payload, or unsupported provider can cause a decryption error. Do not try multiple passwords sequentially in an unrestricted loop; apply appropriate authentication and audit policies.

## 16. Providers and Supported PEM Types

`PEMDecoder` uses `KeyFactory` and `CertificateFactory` to construct Java cryptographic objects. In Java 25, a provider can be specified:

~~~java
import java.security.PEMDecoder;
import java.security.Provider;
import java.security.Security;
import java.security.cert.X509Certificate;

Provider provider = Security.getProvider("SUN");
if (provider == null) {
    throw new IllegalStateException("Provider unavailable");
}

PEMDecoder decoder = PEMDecoder.of().withFactory(provider);
X509Certificate certificate =
        decoder.decode(certificatePem, X509Certificate.class);
~~~

Specifying a provider is useful when the environment requires a particular provider, but reduces portability if that provider name is absent in another runtime. Require a specific provider only when you know for sure that provider is installed and configured.

### PEM Types Supported by JDK 25

Per the Java SE 25 API, the decoder maps common types:

| PEM type | Java object |
| --- | --- |
| `CERTIFICATE` | `X509Certificate` |
| `X509 CRL` | `X509CRL` |
| `PUBLIC KEY` | `PublicKey` |
| `PRIVATE KEY` | `PrivateKey` |
| `ENCRYPTED PRIVATE KEY` | `EncryptedPrivateKeyInfo`, or `PrivateKey` when decryption is configured |
| Other types without a corresponding Java class | `PEMRecord` |

The JDK 25 implementation also notes additional support for `X509 CERTIFICATE`, `X.509 CERTIFICATE`, `CRL`, and `RSA PRIVATE KEY`. This is an implementation note; do not treat all those aliases as an interoperability guarantee across every JDK/provider.

If the decoder returns `PEMRecord`, it only indicates the API has not mapped the payload to a Java cryptographic type. The application needs a suitable parser or a library supporting the corresponding standard.

## 17. PEM Does Not Replace Certificate or Key Validation

Successfully reading PEM does not mean the data is trustworthy. Verification steps depend on the object type:

### For X.509 Certificates

- Validate the certificate path up to a configured trust anchor.
- Check `notBefore`/`notAfter` validity dates.
- Check hostname/SAN when used for TLS.
- Check Key Usage, Extended Key Usage, and Basic Constraints.
- Check revocation status via CRL/OCSP if required by policy.
- Check signature algorithms and key sizes against policy.

### For Public/Private Keys

- Check whether the algorithm and key size are allowed.
- If a key pair is present, confirm the public key matches the private key using an appropriate verification operation.
- Protect private keys using file permissions, secret managers, or HSMs.
- Do not log private keys, passwords, or sensitive encoded payloads.
- Do not treat labels as proof of which person or service owns a key.

### For CSRs

Verify the CSR's proof-of-possession signature and validate subject/extension requests per CA policy. `PEMRecord` only holds the data; it does not perform this check.

## 18. Common Errors When Parsing PEM

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `InvalidKeySpecException` when creating private key | Payload is PKCS #1/SEC1 while code expects PKCS #8. | Identify the actual structure, convert using a trusted tool/provider, or use a corresponding parser. |
| `ClassCastException` from `PEMDecoder` | Requested class does not match label/payload. | Use the right target type or decode generally and inspect type. |
| Decoder returns `PEMRecord` | PEM type has no corresponding Java class. | Check `type()` and use a suitable parser; do not assume ASN.1 was parsed. |
| Certificate decodes successfully but TLS fails | Wrong hostname, missing chain, or mismatched trust anchor. | Validate path, SAN, validity, and trust store. |
| Wrong password or decryption fails | Wrong password, unsupported algorithm/provider, or corrupted payload. | Check password source, PBE parameters, and provider; do not log secrets. |
| `PUBLIC KEY` fails to read | Payload is not SubjectPublicKeyInfo or key algorithm is unsupported. | Identify inner payload structure and supporting provider. |
| File has multiple certificates but only one is read | One decode call returns only one PEM object. | Process each block separately, preserve chain order, and validate completely. |
| Label changed but parsing still fails | Label changed without changing ASN.1 structure. | Actually convert the payload; do not edit label text. |
| `.crt` file misidentified as PEM | File extension does not dictate content; file may be binary DER. | Inspect bytes/file format before choosing a decoder. |
| PEM parses but content is untrusted | Parsing checks syntax/type only, not trust. | Perform cryptographic and policy checks at the application layer. |

### Diagnostic Checklist

1. Read the exact BEGIN/END label.
2. Identify the structure represented by the label: SPKI, PKCS #8, PKCS #1, SEC1, X.509, or CSR.
3. Base64-decode and inspect the binary payload with a standards-compliant parser.
4. Identify the JDK release, provider, and preview/final API in use.
5. Check whether the decoder returns a Java cryptographic object or a general record.
6. If the private key is encrypted, verify PBE algorithm/parameters and password.
7. After parsing, validate the certificate/key according to its intended use.

## 19. PEM API Differences Across Java 25, 26, 27, and 28

The PEM API went through multiple previews; several names changed. This table is essential when reading examples from documentation or libraries across different releases:

| JDK | JEP | Status | Important API Names |
| --- | --- | --- | --- |
| **JDK 25** | **JEP 470** | First preview | `DEREncodable`, `PEMRecord` (record), `PEMDecoder.withFactory(...)`. |
| **JDK 26** | **JEP 524** | Second preview | Continued preview; API still used names `DEREncodable`/`PEMRecord`. |
| **JDK 27** | **JEP 538** | Third preview | `DEREncodable` changed to `BinaryEncodable`; `PEMRecord` changed to class `PEM`; `withFactory(...)` changed to `withFactoriesOf(...)`; added `CryptoException`. |
| **JDK 28** | **JEP 542** | Finalized API integrated in Early Access | Uses `BinaryEncodable`, class `PEM`, `withFactoriesOf(...)`; no preview flag needed in JDK 28 EA. |

### Key Renames to Note

| Java 25/26 | Java 27/28 |
| --- | --- |
| `DEREncodable` | `BinaryEncodable` |
| `PEMRecord` | `PEM` |
| `PEMDecoder.withFactory(provider)` | `PEMDecoder.withFactoriesOf(provider)` |
| `PEMRecord` holds Base64 `String` | `PEM` supports byte-based content and defensive copying |
| Some runtime errors throw `RuntimeException` | `CryptoException` for cryptographic processing errors |

`DEREncodable` was changed to `BinaryEncodable` because the interface represents objects with a standard binary representation, and should not imply that every payload has only a DER encoding. In JDK 28 EA, the API is no longer marked preview and can be compiled/run without `--enable-preview`.

As of 2026-11-27, JDK 28 is still Early Access, not yet GA. Therefore:

- When learning specifically for Java 25, use the `DEREncodable`/`PEMRecord` API and preview flags.
- When deploying on JDK 27, use the third-preview API and `BinaryEncodable`/`PEM` names.
- When trying JDK 28 EA, use the finalized API per JEP 542; do not carry over `PEMRecord` or `withFactory` from Java 25.
- When an application must run on an existing GA JDK without accepting preview, consider other stable APIs or a maintained PKI library until the finalized PEM API arrives in a GA release.

## 20. Hands-on Exercises and Self-Check Questions

### Exercise A — Analyzing a CERTIFICATE Block

1. Obtain a test certificate containing no sensitive information.
2. Identify the PEM label and the Base64 portion.
3. Decode into `X509Certificate` using `PEMDecoder` on JDK 25.
4. Read the issuer, subject, validity, and public-key algorithm.
5. Explain why successful parsing does not mean the certificate is trusted.

**Pass criterion:** distinguish the PEM wrapper, DER/ASN.1 Certificate, and trust chain validation workflow.

### Exercise B — Comparing PUBLIC KEY and PRIVATE KEY

Generate a test `KeyPair`. Encode the public key and private key to PEM. Read each block back with `PEMDecoder`; identify the SPKI and PKCS #8 structures.

**Pass criterion:** explain why both blocks share the same Base64 body format yet carry different ASN.1 structures, and why the private key must be protected.

### Exercise C — Comparing PKCS #8 and PKCS #1

Use a trusted tool to create two RSA private key files in PKCS #8 and PKCS #1 forms. Observe the labels and structures; attempt decoding with the Java 25 API. Record which type is directly supported and which requires conversion.

**Pass criterion:** do not use manual label editing to convert formats.

### Exercise D — Encrypting a Private Key

Use `PEMEncoder.withEncryption(password)` to produce `ENCRYPTED PRIVATE KEY`. Decode with both correct and wrong passwords in a test environment; verify errors are handled without logging passwords.

**Pass criterion:** distinguish Base64 from PBE encryption and understand `EncryptedPrivateKeyInfo`.

### Exercise E — PEMRecord with a CSR

Read a CSR using `PEMDecoder` and request `PEMRecord.class`. Inspect type/content/leadingData. Explain what the JDK handled and what requires a PKCS #10 parser/validator.

**Pass criterion:** do not treat `PEMRecord` as proof of a valid CSR.

### Exercise F — Verifying a Certificate Chain

Place a leaf and intermediate certificate in the same PEM file. Process each block, build the chain, and validate against a trust anchor in a test environment.

**Pass criterion:** distinguish multiple PEM blocks from a single ASN.1 object and do not trust file ordering as a validation mechanism.

### Self-Check Questions

1. What components make up a PEM wrapper?
2. How does Base64 differ in role from DER?
3. What does ASN.1 describe, and what task does DER perform?
4. What X.509 structure does `PUBLIC KEY` typically contain?
5. In what structure does `PRIVATE KEY` differ from `RSA PRIVATE KEY`?
6. Why can't you change the PEM label to convert PKCS #1 into PKCS #8?
7. What information does `CERTIFICATE` contain besides the public key?
8. Which PKCS #8 structure does `ENCRYPTED PRIVATE KEY` use?
9. Does PEM encrypt or verify data integrity on its own?
10. What is `PEMRecord` in Java 25 used for, and what are its limitations?
11. Why does successful certificate parsing not equate to trusting the certificate?
12. Which JDKs correspond to JEP 470, 524, 538, and 542?
13. Why was `DEREncodable` renamed to `BinaryEncodable`?
14. Which Java 25 PEM APIs require enabling preview, and which in JDK 28 EA do not require preview?

## 21. Official References

- [RFC 7468 — Textual Encodings of PKIX, PKCS, and CMS Structures](https://www.rfc-editor.org/rfc/rfc7468): BEGIN/END syntax, Base64 body, labels, and textual encoding structures.
- [RFC 5280 — Internet X.509 Public Key Infrastructure Certificate and CRL Profile](https://www.rfc-editor.org/rfc/rfc5280): X.509 Certificate, SubjectPublicKeyInfo, and CRL structures.
- [RFC 5208 — PKCS #8: Private-Key Information Syntax](https://www.rfc-editor.org/rfc/rfc5208): PrivateKeyInfo and EncryptedPrivateKeyInfo structures.
- [RFC 5958 — Asymmetric Key Packages](https://www.rfc-editor.org/rfc/rfc5958): OneAsymmetricKey, including capability to carry public key alongside private key.
- [RFC 8017 — PKCS #1: RSA Cryptography Specifications](https://www.rfc-editor.org/rfc/rfc8017): RSA public/private key structures.
- [RFC 2986 — PKCS #10: Certification Request Syntax](https://www.rfc-editor.org/rfc/rfc2986): CSR structure.
- [JEP 470 — PEM Encodings (Preview)](https://openjdk.org/jeps/470): first preview PEM API in JDK 25.
- [PEMDecoder — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/security/PEMDecoder.html): PEM types and decoding methods.
- [PEMEncoder — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/security/PEMEncoder.html): encoding keys/certificates and encrypting private keys.
- [PEMRecord — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/security/PEMRecord.html): type, Base64 content, and leading data.
- [DEREncodable — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/security/DEREncodable.html): Java cryptographic objects encodable to DER.
- [EncryptedPrivateKeyInfo — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/crypto/EncryptedPrivateKeyInfo.html): encrypted private key per PKCS #8.
- [JCA Reference Guide — Java SE 25](https://docs.oracle.com/en/java/javase/25/security/java-cryptography-architecture-jca-reference-guide.html): guide to PEMDecoder, PEMEncoder, PEMRecord, and EncryptedPrivateKeyInfo.
- [JEP 524 — PEM Encodings of Cryptographic Objects (Second Preview)](https://openjdk.org/jeps/524): second preview round in JDK 26.
- [JEP 538 — PEM Encodings of Cryptographic Objects (Third Preview)](https://openjdk.org/jeps/538): API changes in JDK 27.
- [JEP 542 — PEM Encodings of Cryptographic Objects](https://openjdk.org/jeps/542): API finalization in JDK 28.
- [PEMDecoder — Java SE 28 Early Access API](https://download.java.net/java/early_access/jdk28/docs/api/java.base/java/security/PEMDecoder.html): BinaryEncodable, PEM, withFactoriesOf, and non-preview decoding.

**Currency note:** PEM remains a widely used textual wrapper format. Inner payloads must be understood per the corresponding PKIX/PKCS/CMS standard. The JDK 25 PEM API (JEP 470) is preview; the API changed in JDK 27 and was finalized in JDK 28 under JEP 542. Do not use historical labels or legacy private key encryption variants as the default choice for new systems.

**Deliverables:** a three-layer PEM/Base64/ASN.1-DER diagram; a comparison table covering at least `CERTIFICATE`, `PUBLIC KEY`, `PRIVATE KEY`, `ENCRYPTED PRIVATE KEY`, and `RSA PRIVATE KEY`; a Java 25 program encoding/decoding a certificate and key; an example handling `PEMRecord`; and an explanation of why parsing PEM does not replace certificate validation or private key protection policy checks.
