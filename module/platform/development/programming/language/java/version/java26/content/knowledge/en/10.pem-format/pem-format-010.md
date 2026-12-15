# Decoding Format Differs from Verifying Certificate Trust

A `server-chain.pem` file can be decoded into `X509Certificate` objects without throwing any errors. That only indicates the data has syntax and structure understood by the parser. It does not prove that the certificate was issued by a trusted CA, that the certificate chain leads to a trust anchor accepted by the application, that the certificate has not been revoked, or that the certificate matches the hostname being connected to.

In Java, keep two tasks clearly separated: **reading PEM to obtain cryptographic objects** and **verifying certificates according to the application's trust policy**. `PEMDecoder` is the new API for converting PEM into Java objects; `CertificateFactory`, `CertPathBuilder`, `CertPathValidator`, and `KeyStore` provide standard APIs for reading certificates and validating trust chains. The trust-checking APIs have long been stable; the PEM API only becomes an official API in JDK 28.

## Learning Objectives

After this lesson, you will be able to:

- Explain that PEM is a wrapper around binary data using Base64 and a content-type label.
- Recognize common PEM labels and the ASN.1 structures they represent.
- Use `PEMDecoder` in Java 26 preview and understand API changes in Java 27 and JDK 28.
- Use `CertificateFactory` to read X.509 certificates without depending on preview APIs.
- Distinguish certificate parsing, signature verification, validity period checking, and certification path validation.
- Use trust anchors and PKIX to build and validate certificate chains; understand the roles of OCSP, CRL, and hostname verification.

## 1. PEM Is a Transport Format, Not a Certificate Type

PEM (Privacy-Enhanced Mail) is a way of representing binary data in text form. A typical PEM block consists of:

1. An opening line `-----BEGIN LABEL-----`.
2. Base64-encoded binary content, usually split across multiple lines.
3. A closing line `-----END LABEL-----` with the same label.

Example of a certificate:

```text
-----BEGIN CERTIFICATE-----
MIIB...Base64 data section...
...subsequent Base64 lines...
-----END CERTIFICATE-----
```

The content after Base64 decoding is an ASN.1 structure encoded using BER or DER depending on the data type and applicable standard. PEM is not an encryption algorithm and does not protect confidentiality by itself. A typical `PRIVATE KEY` file is merely Base64-encoded; anyone who can read the file can extract the private key. For private keys needing password protection, the common format is `ENCRYPTED PRIVATE KEY` per PKCS #8.

RFC 7468 defines textual representations for many PKIX, PKCS, and CMS structures. The label in the header indicates the expected type of structure; it is not proof that the data is accurate, valid, or trustworthy. A parser must verify that the content genuinely matches the declared structure.

## 2. Recognizing Labels and Inner Structures

| PEM label | Typically corresponding binary content | Result or purpose |
|---|---|---|
| `CERTIFICATE` | X.509 `Certificate` | X.509 certificate; can be read into `X509Certificate` |
| `PUBLIC KEY` | SubjectPublicKeyInfo per X.509 | Public key; can be read into `PublicKey` or `X509EncodedKeySpec` |
| `PRIVATE KEY` | PKCS #8 `PrivateKeyInfo` or `OneAsymmetricKey` | Unencrypted private key; can be read into `PrivateKey` or `PKCS8EncodedKeySpec` |
| `ENCRYPTED PRIVATE KEY` | PKCS #8 `EncryptedPrivateKeyInfo` | Encrypted PKCS #8 private key; requires password or decryption key |
| `X509 CRL` | X.509 `CertificateList` | Certificate revocation list; can be read into `X509CRL` |
| `CERTIFICATE REQUEST` | PKCS #10 CertificationRequest | CSR sent by a key holder to a CA to request a certificate; not yet a certificate |
| `PKCS7` or `CMS` | SignedData/CMS container | Can contain multiple certificates or CRLs; purpose and inner fields must be understood |

Do not infer data type solely from file names such as `.pem`, `.crt`, `.key`, or `.cer`; read the label and inspect the content. Labels like `RSA PRIVATE KEY`, `EC PRIVATE KEY`, `OPENSSH PRIVATE KEY`, or `TRUSTED CERTIFICATE` may appear in real systems, but are not equivalent to the standard `PRIVATE KEY` or `PUBLIC KEY` structures in the table above. Ability to read them depends on format, provider, and implementation. Do not assume every JDK or provider supports the exact same set of labels.

In particular:

- `CERTIFICATE REQUEST` is a certificate signing request. It cannot be placed into a trust store as a CA certificate.
- `PUBLIC KEY` is not a certificate. It contains no issuer chain, validity period, or X.509 certificate extensions.
- `ENCRYPTED PRIVATE KEY` is not decrypted by Base64 alone. PKCS #8 encryption and the right password must be handled.
- `PKCS7`/`CMS` is a container. Extracting certificates from the container does not mean the CMS signature or other contents have been verified.

## 3. The JDK's PEM API and Status by Version

Java adds the PEM API in the `java.security` package to convert between PEM text and cryptographic objects having standard binary representations:

| Version | JEP | Status | Major changes |
|---|---|---|---|
| Java 25 | JEP 470 | Preview 1 | Introduced `PEMDecoder`, `PEMEncoder`, and PEM representation type |
| Java 26 | JEP 524 | Preview 2 | Adjusted API; uses `DEREncodable` and `PEMRecord` |
| Java 27 | JEP 538 | Preview 3 | Renamed `DEREncodable` to `BinaryEncodable`, `PEMRecord` to `PEM`; renamed `withFactory` to `withFactoriesOf`; added `CryptoException` |
| JDK 28 | JEP 542 | Final | Standardized the PEM API after three preview rounds |

As of 27-11-2026, Java 27 is the latest GA feature release; the PEM API in JDK 27 is still preview and requires enabling `--enable-preview`. JEP 542 has been completed to deliver the API as an official API in JDK 28, though JDK 28 is still Early Access at this time. JDK 28 EA can be used to test the final API, but an EA build should not be treated as a GA production runtime.

### Reading a certificate with PEMDecoder in Java 26

This example uses Java 26's second preview API:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.PEMDecoder;
import java.security.cert.X509Certificate;

public class ReadPemCertificate {
    public static void main(String[] args) throws IOException {
        String pemText = Files.readString(
                Path.of("server-cert.pem"), StandardCharsets.UTF_8);

        X509Certificate certificate = PEMDecoder.of()
                .decode(pemText, X509Certificate.class);

        System.out.println(certificate.getSubjectX500Principal());
        System.out.println(certificate.getIssuerX500Principal());
        System.out.println(certificate.getNotAfter());
    }
}
```

Compile and run with JDK 26:

```bash
javac --release 26 --enable-preview -Xlint:preview ReadPemCertificate.java
java --enable-preview ReadPemCertificate
```

`decode(pemText, X509Certificate.class)` instructs the decoder to return the exact certificate type. If the label or content is incompatible, decoding may fail. Printing subject, issuer, and expiration date only reads data fields; it does not verify trust.

In Java 26, `PEMDecoder` can also return `X509CRL`, `PublicKey`, `PrivateKey`, `KeyPair` when the format contains both public and private keys, `PKCS8EncodedKeySpec`, `X509EncodedKeySpec`, `EncryptedPrivateKeyInfo`, or `PEMRecord` for types without a corresponding Java class. The actual list also depends on the implementation; the API documentation of the specific JDK and provider is the authoritative reference.

### Changes from Java 26 to Java 27 and JDK 28

- Java 26 uses the preview marker interface `DEREncodable` and type `PEMRecord` to hold PEM content not mapped to a cryptographic object.
- Java 27 uses `BinaryEncodable` and the `PEM` class. `PEM` can hold the label, Base64 content, and data appearing before the header.
- Java 26 sets the provider with `withFactory(Provider)`; Java 27 changes this to `withFactoriesOf(Provider)` because both `KeyFactory` and `CertificateFactory` are obtained from that provider.
- Java 27 uses `CryptoException` for cryptographic processing errors and can decrypt encrypted private keys via `withDecryption(char[])`.
- JDK 28 finalizes the API per JEP 542. When moving to JDK 28 GA, use the final API in that release's documentation and remove `--enable-preview` for the PEM part.

Java 27 examples can use the same `decode(String, X509Certificate.class)` call, but must be compiled and run with JDK 27 and `--enable-preview`. Do not take bytecode or preview APIs from JDK 26 and assume they are compatible with JDK 27; the two previews changed type names and several methods.

## 4. Using a Stable API to Read X.509 Certificates

You do not need the PEM preview API just to read an X.509 certificate. `CertificateFactory` has been an official API since early Java versions and remains supported. With `X.509`, the factory reads DER certificates or Base64 PEMs with `BEGIN CERTIFICATE` header and `END CERTIFICATE` footer.

```java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.cert.CertificateException;
import java.security.cert.CertificateFactory;
import java.security.cert.X509Certificate;

public class ReadCertificateStable {
    static X509Certificate readCertificate(Path file)
            throws IOException, CertificateException {
        CertificateFactory factory = CertificateFactory.getInstance("X.509");

        try (InputStream input = Files.newInputStream(file)) {
            return (X509Certificate) factory.generateCertificate(input);
        }
    }
}
```

Reading multiple certificates in a bundle file:

```java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.cert.Certificate;
import java.security.cert.CertificateException;
import java.security.cert.CertificateFactory;
import java.security.cert.X509Certificate;
import java.util.Collection;

static Collection<? extends Certificate> readCertificates(Path bundle)
        throws IOException, CertificateException {
    CertificateFactory factory = CertificateFactory.getInstance("X.509");
    try (InputStream input = Files.newInputStream(bundle)) {
        return factory.generateCertificates(input);
    }
}
```

`generateCertificates` can read certificate chains encoded in formats supported by the factory and PKCS #7 SignedData containing only certificates. The `CertificateFactory` documentation specifies that signatures and other PKCS #7 contents are ignored when merely extracting certificates. Therefore, successfully parsing a bundle still does not verify CMS signatures, issuer chains, or trust anchors.

Do not use `InputStream.available()` as a condition to decide whether data remains; it is not a reliable measurement of total remaining bytes for every stream. Use `generateCertificates` for bundles or handle streams according to the API contract.

## 5. Successful PEM Reading Does Not Mean the Certificate Is Trusted

A certificate may parse cleanly yet still be unacceptable. For example:

- The certificate's signature cannot be verified with the issuer's key.
- The issuer does not chain to a CA trusted by the application.
- The certificate is expired or not yet valid.
- A CA certificate violates `BasicConstraints`, `pathLenConstraint`, `KeyUsage`, or path policies.
- The certificate has been revoked per CRL or OCSP.
- The certificate was issued for a DNS/IP name different from the endpoint the application is connecting to.
- Extended Key Usage does not permit the intended purpose, e.g., the certificate was not issued for TLS server authentication.

Individual checks do not replace path validation either:

| Check | What it confirms | What it does NOT confirm |
|---|---|---|
| `PEMDecoder.decode(...)` or `CertificateFactory.generateCertificate(...)` | PEM/DER content parses into a certificate object | Certificate was issued by a trusted CA |
| `X509Certificate.checkValidity()` | Current timestamp lies between `notBefore` and `notAfter` | Signature, issuer chain, revocation, or hostname |
| `X509Certificate.verify(issuerPublicKey)` | Signature on the certificate matches the supplied public key | Whether that key belongs to an application-accepted trust anchor |
| `CertPathValidator` with PKIX trust anchors | Certificate chain and PKIX constraints are valid per input policy | Automatic verification of DNS/IP endpoint in all contexts |
| TLS endpoint identification | Endpoint name matches an identity in the certificate per TLS rules | Replaces configuring trust anchors or checking revocation |

Do not confuse a self-signed certificate with a trusted certificate. Self-signed merely means the certificate's signature was created with the private key corresponding to that certificate's own public key. An application only trusts this certificate when its trust policy has explicitly configured it as a trust anchor.

## 6. Building and Validating a Trust Chain with PKIX

To validate a certificate, an application needs at least:

1. **Target certificate:** certificate of the entity to verify, such as a server certificate.
2. **Intermediate certificates:** intermediate CAs helping connect the target certificate to a trust anchor.
3. **Trust anchors:** CAs already trusted by the application from a trusted configuration source, usually stored in a `KeyStore`.
4. **Validation policy:** verification timestamp, intended purpose, revocation, certificate policies, and application-specific constraints.

A certificate bundle sent by a server usually contains the leaf certificate and some intermediate certificates. The root CA may not be included; even if the bundle includes a root, do not automatically trust that root. Trust anchors must come from a trust store or trust configuration managed by the application.

### Using CertPathBuilder to find a path to a trust anchor

Once you have the target certificate and a set of intermediate candidates, `CertPathBuilder` can find a PKIX path to a trust anchor in `KeyStore`. The example below assumes `trustStore` has been loaded from the application's trust configuration; `leaf` is the parsed server certificate and `presentedCertificates` are the certificates extracted from the PEM bundle.

```java
import java.security.GeneralSecurityException;
import java.security.KeyStore;
import java.security.cert.CertPathBuilder;
import java.security.cert.CertStore;
import java.security.cert.CollectionCertStoreParameters;
import java.security.cert.PKIXBuilderParameters;
import java.security.cert.PKIXCertPathBuilderResult;
import java.security.cert.X509CertSelector;
import java.security.cert.X509Certificate;
import java.util.Collection;
import java.util.LinkedHashSet;
import java.util.Set;

static PKIXCertPathBuilderResult buildTrustedPath(
        X509Certificate leaf,
        Collection<X509Certificate> presentedCertificates,
        KeyStore trustStore) throws GeneralSecurityException {

    X509CertSelector target = new X509CertSelector();
    target.setCertificate(leaf);

    PKIXBuilderParameters parameters =
            new PKIXBuilderParameters(trustStore, target);

    Set<X509Certificate> candidates = new LinkedHashSet<>(presentedCertificates);
    candidates.add(leaf);

    CertStore certificateStore = CertStore.getInstance(
            "Collection",
            new CollectionCertStoreParameters(candidates));
    parameters.addCertStore(certificateStore);

    // Revocation checking is enabled by default; PKIXRevocationChecker can be configured.
    parameters.setRevocationEnabled(true);

    CertPathBuilder builder = CertPathBuilder.getInstance("PKIX");
    return (PKIXCertPathBuilderResult) builder.build(parameters);
}
```

`PKIXBuilderParameters` obtains trust anchors from trusted certificate entries in `trustStore`. `CertStore` merely supplies candidate certificates for the builder to locate issuers/intermediates. If no path to a valid trust anchor is found, `build()` throws `CertPathBuilderException` or a related parameter validation error. Having a root certificate in the input PEM file does not turn that root into a trust anchor.

If the application already knows the exact order of the certificate chain, it can construct a `CertPath` with `CertificateFactory.generateCertPath(List)` and call `CertPathValidator.getInstance("PKIX").validate(path, parameters)`. For X.509, path ordering typically starts from the target/leaf and goes up through intermediates; the trust anchor is supplied separately in `PKIXParameters` and is not the final element of `CertPath`.

`CertPathBuilder` and `CertPathValidator` check signatures, validity periods, CA constraints, path length, policies, and relevant PKIX rules according to the supplied trust anchors and parameters. They cannot decide on their own which CAs an application should trust; selecting trust anchors is the relying party's policy.

## 7. Revocation: Decoding a CRL Is Not Checking Revocation Status

The PEM label `X509 CRL` can be decoded into an `X509CRL`. That only creates an object representing the revocation list. The application still must validate the CRL, verify the issuer, signature, and validity period, and use that data in a revocation checking workflow.

PKIX supports revocation checking via:

- **OCSP:** querying certificate status via the Online Certificate Status Protocol service.
- **CRL:** matching serial numbers against a CA-issued Certificate Revocation List.

`PKIXParameters` enables revocation checking by default. The JDK's PKIX provider has its own default mechanism; `PKIXRevocationChecker` lets applications explicitly configure OCSP/CRL, OCSP responder URLs, and options such as preferring CRLs or disabling fallback. If the environment requires fail-closed behavior, define how unreachable OCSP/CRL is handled; do not silently disable revocation just to make validation succeed.

Merely parsing a CRL from PEM without feeding it into the PKIX workflow or configuring revocation sources does not allow an application to conclude a certificate is valid with respect to revocation.

## 8. Hostname and Intended Usage Are Separate Checks

PKIX path validation verifies a certificate path to a trust anchor, but connecting to `api.example.com` also requires checking whether the certificate bears the corresponding DNS/IP identity. With TLS for HTTPS, use standard TLS/HTTP clients with endpoint identification enabled for HTTPS mode; do not substitute successful `CertPathBuilder` execution for hostname verification.

In addition, the certificate must match the intended purpose:

- TLS servers usually require the `serverAuth` EKU if the certificate has an EKU extension.
- TLS clients usually require the `clientAuth` EKU if the certificate has an EKU extension.
- `KeyUsage`, `BasicConstraints`, name constraints, and policy OIDs must suit the certificate's role in the chain.
- Applications signing data or authenticating identities may need to check additional policies and extensions separately.

Do not use a PKIX-valid certificate across arbitrary protocols or purposes. Trust is a context-specific decision, not merely the outcome of parsing or a valid signature.

## 9. Private Keys: Decoding the Right Structure and Protecting Secrets

For private keys, distinguish structures and protection methods:

- `PRIVATE KEY` is unencrypted PKCS #8. Can be read into `PrivateKey` if the algorithm/provider is supported.
- `ENCRYPTED PRIVATE KEY` is encrypted PKCS #8. Must be decrypted with the right password.
- `PUBLIC KEY` is SubjectPublicKeyInfo; it cannot be used as a private key.
- `CERTIFICATE` contains a public key inside a certificate, not a private key.

With Java 26 preview, encrypted PKCS #8 keys can be decrypted using a decoder configured with `withDecryption(char[])`:

```java
import java.security.PEMDecoder;
import java.security.PrivateKey;
import java.util.Arrays;

char[] password = obtainPasswordFromSecretStore();
try {
    PEMDecoder decoder = PEMDecoder.of().withDecryption(password);
    PrivateKey privateKey = decoder.decode(encryptedPrivateKeyPem,
            PrivateKey.class);

    // Use privateKey within the required scope.
} finally {
    Arrays.fill(password, '\0');
}
```

The decoder API copies the password upon configuration, but the application should still clear the original password array after use. Do not log private keys, passwords, or sensitive PEM contents into logs, exception messages, telemetry, or source control. Protect files using OS access permissions, a secret manager, or an appropriate HSM/KMS; clearing the `char[]` array cannot guarantee every copy in memory is erased.

If using the preview PEM API on JDK 27, the cryptographic decryption error type and provider method name changed compared to Java 26. Read the documentation for the specific JDK; do not assume preview code has the same API surface across releases.

## 10. Common Mistakes and Errors

| Symptom | Cause | Resolution |
|---|---|---|
| `PEMDecoder` not present in target JDK | JDK is too old or using a JDK that does not provide the API | Check `java --version`, `javac --version`, and the release's API |
| `IllegalArgumentException` or `CertificateException` when decoding | Mismatched header/footer, invalid Base64, or invalid ASN.1 content | Check label, data, encoding, and file integrity |
| `ClassCastException` when using `decode(..., X509Certificate.class)` | Label does not represent a certificate or requested type does not match content | Use the exact class for the PEM type; handle unsupported types separately |
| Decode succeeds but PKIX builder fails | No matching trust anchor, missing intermediate, invalid signature/path constraints, or expired certificate | Check trust store, chain candidates, validity, and `CertPathBuilderException` details |
| Certificate is PKIX-valid yet HTTPS still fails | Hostname does not match SAN, EKU/KeyUsage unsuitable, or TLS policy rejects it | Enable endpoint identification and check intended usage |
| `ENCRYPTED PRIVATE KEY` fails to decrypt | Wrong password, encryption algorithm unsupported by provider, or corrupted data | Check secret source, provider, and PKCS #8 format |
| `CERTIFICATE REQUEST` cannot be used as trust anchor | CSR is not a certificate | Submit the CSR to a CA; only use the CA-issued certificate after verification |
| `X509 CRL` present yet certificate revocation still unchecked | CRL was only parsed, not integrated into PKIX revocation checking | Configure OCSP/CRL checker and explicit fail-open/fail-closed policy |

## 11. Verification Workflow Before Accepting a Certificate

1. Read files from a controlled source; limit input size and reject truncated files.
2. Check the label and decode the right data type; do not guess from file extensions.
3. Parse into `X509Certificate` or the corresponding cryptographic object.
4. Obtain trust anchors from an administered trust store; do not blindly trust every accompanying certificate.
5. Build and validate the certification path using PKIX.
6. Perform revocation checking per the application's OCSP/CRL policy.
7. Verify hostname/SAN, EKU, KeyUsage, and protocol-specific conditions.
8. Only after all mandatory checks pass should the certificate be used for TLS, authentication, or signing/verifying per its intended purpose.

## 12. Practice Exercise

An HTTPS service provides three files: `leaf.pem`, `intermediates.pem`, and `root-ca.pem`. `leaf.pem` parses successfully with `CertificateFactory`. Design a workflow to decide whether the application should trust the certificate.

**Requirements:**

1. Explain the structure of the `CERTIFICATE` label and the Base64 data inside.
2. Read `leaf.pem` using `CertificateFactory.getInstance("X.509")`.
3. Read the `intermediates.pem` bundle using `generateCertificates` and explain why the returned collection does not imply a trusted order.
4. Create a trust store from an organization-approved CA; do not automatically add a `root-ca.pem` received from the same untrusted source into the trust store.
5. Use `PKIXBuilderParameters`, `CertStore`, and `CertPathBuilder` to find a path from leaf to trust anchor.
6. Check revocation via OCSP/CRL per policy and explain why merely parsing `X509CRL` is insufficient.
7. Verify that SAN has a DNS/IP matching the endpoint and EKU/KeyUsage are suitable for a TLS server.
8. Also run the `PEMDecoder` example on JDK 26 with `--enable-preview`; distinguish the decoding step from the trust validation step.

**Expected outcomes:**

- Learners can distinguish PEM text, Base64, DER, and X.509 certificates.
- Successful `CertificateFactory` parsing only proves the data is readable.
- Trust anchors come from an application-managed trust store; a root certificate in a bundle does not automatically become trusted.
- The PKIX builder validates paths against configured trust anchors and policies.
- Revocation, hostname, and intended usage are verified as separate steps.
- Learners recognize that the PEM API in Java 26/27 is preview and JEP 542 finalizes the API in JDK 28.

## References

- [RFC 7468: Textual Encodings of PKIX, PKCS, and CMS Structures](https://www.rfc-editor.org/rfc/rfc7468.html): PEM structure, `CERTIFICATE` label, PKCS #8, CRL, and CSR.
- [RFC 5280: Internet X.509 Public Key Infrastructure Certificate and Certificate Revocation List Profile](https://www.rfc-editor.org/rfc/rfc5280.html): certification path validation, trust anchors, and CRLs.
- [JEP 524: PEM Encodings of Cryptographic Objects (Second Preview)](https://openjdk.org/jeps/524): preview PEM API in Java 26.
- [PEMDecoder — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/security/PEMDecoder.html) and [PEMEncoder — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/security/PEMEncoder.html): second preview API and supported data types.
- [JEP 538: PEM Encodings of Cryptographic Objects (Third Preview)](https://openjdk.org/jeps/538): API changes in Java 27.
- [PEMDecoder — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/security/PEMDecoder.html), [PEM — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/security/PEM.html), and [BinaryEncodable — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/security/BinaryEncodable.html): data types and decoding in the third preview.
- [JEP 542: PEM Encodings of Cryptographic Objects](https://openjdk.org/jeps/542): finalization of the PEM API in JDK 28.
- [CertificateFactory — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/security/cert/CertificateFactory.html): parsing X.509 certificates, bundles, and CRLs with a stable API.
- [PKIXParameters — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/security/cert/PKIXParameters.html): configuring trust anchors, timestamp, and path validation policies.
- [PKIXRevocationChecker — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/security/cert/PKIXRevocationChecker.html): configuring revocation checking via OCSP and CRL.
- [JCA Reference Guide — Java SE 27](https://docs.oracle.com/en/java/javase/27/security/java-cryptography-architecture-jca-reference-guide.html): provider architecture, certificate factories, and current Java cryptographic APIs.
- [Oracle Java Downloads](https://www.oracle.com/java/technologies/downloads/) and [JDK Release Timeline](https://ops.java/releases/?lang=en): checking JDK GA, LTS, and Early Access status when planning upgrades.
