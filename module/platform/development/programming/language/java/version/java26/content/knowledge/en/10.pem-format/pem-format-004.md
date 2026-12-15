# Distinguishing Public Keys, Private Keys, Certificates, and Revocation Lists

In a PKI system, public keys, private keys, digital certificates, and certificate revocation lists (CRLs) are four types of data with distinct roles. Because they are often exchanged in PEM files, they are easily mistaken for the same kind of content. You must read the PEM label and underlying ASN.1 structure accurately to know whether the data you hold is a key, a certificate, or revocation information.

PEM is merely a textual representation of binary data using Base64 along with BEGIN/END labels. PEM does not prove identity by itself, does not verify signatures, and does not encrypt content. In particular, a file with a `.pem` extension does not indicate what kind of object it contains; the inner label is the first clue for classification.

## 1. Four Data Types Solving Four Different Purposes

| Type | What does it contain? | What is it used for? | Needs to be kept secret? |
|---|---|---|---|
| Public key | Public component of an asymmetric key pair | Verifying signatures, encrypting, or key agreement depending on the algorithm | No, but origin and integrity must be authenticated |
| Private key | Secret component corresponding to the public key | Creating signatures, decrypting, or performing private operations depending on the algorithm | Yes. Only authorized principals may access it |
| Digital certificate | Identity/subject, public key, issuer, validity period, extensions, and issuer signature | Binding a public key to a subject under PKI policy | Usually no. Certificates can be public |
| CRL (Certificate Revocation List) | List of serial numbers of revoked certificates, revocation times and reasons, plus the issuer's signature | Checking whether a certificate has been revoked within the CRL's scope | Usually no. CRLs are typically published to verifiers |

Public keys and private keys are cryptographic key material. A certificate is a signed assertion about the binding between a subject and a public key. A CRL is status information about revoked certificates. None of these types can replace another.

For example, when an HTTPS server sends a certificate to a client, the client extracts the public key from the certificate to verify signatures during TLS. The client does not need and must never receive the server's private key. If the client needs to check whether the certificate is still valid or has been revoked, it must perform trust path validation, validity checks, and revocation policy checks using CRL or OCSP.

## 2. PEM Is a Text Wrapper, Not a Key or Certificate Format

A PEM block has the form:

```text
-----BEGIN LABEL-----
Base64-encoded binary data
-----END LABEL-----
```

The Base64 portion typically represents an ASN.1 structure encoded using DER or BER. The label identifies the type of inner structure. RFC 7468 specifies labels for certificates, CRLs, public keys, private keys, encrypted private keys, and certificate signing requests.

DER is a deterministic binary ASN.1 encoding; PEM is a way to convert that binary data into text for storage or transmission. Converting DER to PEM only adds the Base64 layer and labels, without changing the cryptographic meaning of the object. Conversely, Base64 decoding only restores the binary data; it does not yet verify signatures or certificate validity.

Do not conclude that every PEM file is safe to share. A `PRIVATE KEY` file contains a secret readable via Base64 if it is not encrypted. Base64 is not security encryption.

## 3. Distinguishing Common PEM Labels

| PEM Label | Inner structure | Meaning |
|---|---|---|
| `PUBLIC KEY` | X.509 SubjectPublicKeyInfo (SPKI) | Public key along with algorithm identifier and required parameters |
| `PRIVATE KEY` | PKCS #8 PrivateKeyInfo or RFC 5958 OneAsymmetricKey | Private key in generic format, not password-encrypted |
| `ENCRYPTED PRIVATE KEY` | PKCS #8 EncryptedPrivateKeyInfo | Encrypted private key requiring a password to decrypt |
| `CERTIFICATE` | X.509 Certificate | Digital certificate |
| `X509 CRL` | X.509 CertificateList | Certificate revocation list |
| `CERTIFICATE REQUEST` | PKCS #10 CertificationRequest | Certificate signing request (CSR), not yet a CA-issued certificate |

Some files also carry algorithm-specific labels such as `RSA PRIVATE KEY`, `RSA PUBLIC KEY`, or `EC PRIVATE KEY`. These labels represent algorithm-specific structures such as RSA PKCS #1 or `ECPrivateKey`. They are not equivalent to the generic PKCS #8 and SubjectPublicKeyInfo structures. RFC 7468 standardizes `PRIVATE KEY` and `PUBLIC KEY` for general exchange; when generating new formats, prefer these two generic labels to improve compatibility.

`X509 CERTIFICATE`, `X.509 CERTIFICATE`, and `CRL` are labels that were once used by some tools. RFC 7468 selects `CERTIFICATE` and `X509 CRL` as the standard labels. Some implementations still accept aliases for compatibility, but new data should not be created using legacy aliases.

## 4. Public Keys and Private Keys

An asymmetric key pair consists of two mathematically related components:

- **Public key** can be distributed to others. Depending on the algorithm, it is used to verify signatures or participate in encryption/key agreement.
- **Private key** must be protected. Depending on the algorithm, it is used to sign, decrypt, or complete the corresponding cryptographic operation.

Not every algorithm uses the exact same flow. For example, with digital signatures, the signer uses the private key and the verifier uses the public key. With modern TLS, the certificate's public key typically participates in authentication and key exchange; one should not oversimplify by stating that session data is always encrypted directly with the server's public key.

### SubjectPublicKeyInfo — PUBLIC KEY

`PUBLIC KEY` contains the SPKI structure: the public key algorithm, algorithm parameters if any, and a bit string containing the key value. Because an algorithm identifier is included, applications can tell whether to use RSA, EC, Ed25519, or another provider-supported algorithm.

Java represents this structure with `X509EncodedKeySpec`. The name `X509` in the class does not mean the data is an X.509 certificate; it is the encoding name of SubjectPublicKeyInfo.

### PKCS #8 / OneAsymmetricKey — PRIVATE KEY

`PRIVATE KEY` uses the generic PKCS #8 format. This structure indicates the algorithm, parameters, and the algorithm-specific private key portion. RFC 5958 updates this structure to `OneAsymmetricKey`, allowing it to optionally carry the public key and attributes.

`PRIVATE KEY` does not mean the key is password-encrypted. If the content is unencrypted PKCS #8, anyone with file read access can extract the private key.

### ENCRYPTED PRIVATE KEY

This label contains `EncryptedPrivateKeyInfo`: encryption algorithm information and the encrypted private key data. The reader must have the matching password and a supported encryption/KDF algorithm to decrypt it.

Do not use legacy PEM encryption headers like `Proc-Type`/`DEK-Info` for new flows. Prefer encrypted PKCS #8 with modern encryption configurations supported by the library or platform. Protect the file with appropriate access permissions and obtain the password from a secret manager; do not record passwords, private keys, or secret PEM contents in logs, source code, tickets, or command-line arguments.

## 5. An X.509 Certificate Is Not Just a Public Key

An X.509 certificate typically contains:

- Subject: the entity described by the certificate.
- Issuer: the CA or entity that signed and issued the certificate.
- Serial number: certificate identifier within the issuer's scope.
- Validity: start and end timestamps of validity.
- Subject Public Key Info: public key and algorithm.
- Extensions: key usage purposes, DNS/IP names, CA constraints, policies, CRL distribution points, authority information access, and other details.
- Signature algorithm and the issuer's signature over the certificate information.

The PEM label `CERTIFICATE` contains an X.509 Certificate structure. Public certificates can usually be sent to clients or stored alongside TLS configuration. A certificate does not contain the corresponding private key.

The public key can be extracted from a certificate via `X509Certificate.getPublicKey()`. However, successful extraction does not prove the certificate is trusted. The application must still verify:

1. The certificate signature and a path to a trusted trust anchor.
2. Validity period and path validation rules.
3. Key usage, extended key usage, basic constraints, and name constraints appropriate for the purpose.
4. The hostname or identity the application is verifying.
5. Revocation status per system policy.

Calling `certificate.verify(issuerPublicKey)` only checks the certificate's signature using the provided public key. It does not build a trust path, verify hostnames, check all extensions, or replace PKIX validation.

### A CSR Is Not a Certificate

`CERTIFICATE REQUEST` contains a PKCS #10 certificate request, typically consisting of the subject, public key, requested attributes, and a signature proving the creator possesses the corresponding private key. The CSR is sent to a CA for review. Only after the CA issues a certificate does the application obtain a CA-signed `CERTIFICATE`. Do not place a CSR into a trust store as if it were a verified certificate.

## 6. A CRL Is a Revocation Status List

A CRL is an X.509 `CertificateList` structure issued and signed by a CA or authorized CRL issuer. A CRL typically contains:

- The CRL issuer.
- `thisUpdate`: timestamp when the CRL was issued or took effect.
- `nextUpdate`: expected timestamp of the next CRL.
- List of revoked certificates, usually identified by serial number within the issuer's scope.
- Revocation timestamp and reason code if present.
- Digital signature of the CRL issuer.

A CRL does not contain private keys and is not a copy of the revoked certificates. It indicates whether a certificate within the CRL's scope has been revoked. A CRL can contain many entries; not finding a serial number in a CRL is insufficient to conclude a certificate is trusted if the CRL has the wrong issuer, is expired, has the wrong scope, or has an invalid signature.

When processing a CRL, verify the issuer, signature, `thisUpdate`/`nextUpdate`, applicable scope, CRL distribution point, and indirect/delta CRLs if used by the system. Only after verifying that the CRL is appropriate should `X509CRL.isRevoked(certificate)` be used to look up status.

CRL and OCSP are two different revocation checking mechanisms:

| Mechanism | How it works | Characteristics |
|---|---|---|
| CRL | Downloads a signed list and checks serial numbers locally | Can be large; data is updated periodically |
| OCSP | Queries a responder for the status of a specific certificate | Per-certificate response; depends on responder reachability and caching policy |

In Java applications, configure revocation checking at the PKIX/TLS layer according to deployment policy, rather than merely reading a CRL and inferring the entire trust state yourself. An outdated CRL or one from the wrong issuer cannot be used to conclude safety.

## 7. Reading PEM Types in Java 26

JDK 26 includes `PEMDecoder` and `PEMEncoder` in JEP 524 as a **second preview**. The decoder can convert common labels into the corresponding Java objects. The following example illustrates reading a certificate, public key, private key, and CRL:

```java
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.PEMDecoder;
import java.security.PrivateKey;
import java.security.PublicKey;
import java.security.cert.X509CRL;
import java.security.cert.X509Certificate;

public class ReadPemObjects {
    public static void main(String[] args) throws Exception {
        PEMDecoder decoder = PEMDecoder.of();

        String certificatePem =
                Files.readString(Path.of("server-cert.pem"));
        X509Certificate certificate =
                decoder.decode(certificatePem, X509Certificate.class);

        String publicKeyPem =
                Files.readString(Path.of("public-key.pem"));
        PublicKey publicKey =
                decoder.decode(publicKeyPem, PublicKey.class);

        String privateKeyPem =
                Files.readString(Path.of("private-key.pem"));
        PrivateKey privateKey =
                decoder.decode(privateKeyPem, PrivateKey.class);

        String crlPem =
                Files.readString(Path.of("issuer.crl.pem"));
        X509CRL crl =
                decoder.decode(crlPem, X509CRL.class);

        System.out.println("Certificate subject: "
                + certificate.getSubjectX500Principal());
        System.out.println("Public-key algorithm: "
                + publicKey.getAlgorithm());
        System.out.println("Private-key algorithm: "
                + privateKey.getAlgorithm());
        System.out.println("CRL issuer: "
                + crl.getIssuerX500Principal());
    }
}
```

The code requires files with the exact labels supported by the decoder: `CERTIFICATE`, `PUBLIC KEY`, `PRIVATE KEY`, and `X509 CRL`. If the algorithm or provider does not support the key content, decoding may fail. Do not use `PrivateKey.toString()` or log private key objects/encodings in real applications.

For a PKCS #8 encrypted private key:

```java
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.PEMDecoder;
import java.security.PrivateKey;
import java.util.Arrays;

static PrivateKey readEncryptedPrivateKey(char[] password)
        throws Exception {
    try {
        String pem = Files.readString(Path.of("private-key-encrypted.pem"));
        return PEMDecoder.of()
                .withDecryption(password)
                .decode(pem, PrivateKey.class);
    } finally {
        Arrays.fill(password, '\0');
    }
}
```

The password in the example must be obtained from a proper secret management source; do not hard-code it in code. Clearing the application's `char[]` array after use reduces the duration the application-managed copy is retained, though it does not guarantee that all internal copies in the provider/JVM are immediately erased.

### Enabling Preview for the Exact Version

With JDK 26, enable preview at both compile time and runtime:

```bash
javac --release 26 --enable-preview -d out src/ReadPemObjects.java
java --enable-preview -cp out ReadPemObjects
```

No external module is required for `java.security.PEMDecoder`, but this API is still preview. Do not treat classes compiled with JDK 26 preview as compatible artifacts for previews in other JDKs.

## 8. Stable Java APIs and PEM Handling Boundaries

Many JCA APIs used to process objects once DER data is available have long been stable:

- `CertificateFactory.getInstance("X.509")` creates `X509Certificate`, `CertPath`, and `X509CRL` from supported encodings. This API reads one or more `CERTIFICATE` PEMs according to the Java SE contract.
- `KeyFactory` creates `PublicKey` from `X509EncodedKeySpec` (SPKI) and `PrivateKey` from `PKCS8EncodedKeySpec` (PKCS #8), when the provider supports the corresponding algorithm.
- `CertPathValidator` with `PKIX` validates certificate paths against trust anchors and policy parameters.
- `KeyStore` of type `PKCS12` is suitable for managing private keys and certificate chains in a password-protected keystore, rather than inventing a custom secret storage mechanism.

Example of reading a PEM certificate with a stable API:

```java
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.cert.CertificateFactory;
import java.security.cert.X509Certificate;

static X509Certificate readCertificate() throws Exception {
    CertificateFactory factory = CertificateFactory.getInstance("X.509");
    try (InputStream in = Files.newInputStream(Path.of("server-cert.pem"))) {
        return (X509Certificate) factory.generateCertificate(in);
    }
}
```

For public/private keys, `KeyFactory` works with DER structures and does not automatically understand all PEM variants. If compatibility with a JDK without a stable PEM API is required, the application must use a vetted PEM parser to extract the right DER payload by label before constructing `X509EncodedKeySpec` or `PKCS8EncodedKeySpec`. Do not merely strip `BEGIN`/`END` strings using arbitrary string manipulation on untrusted files; verify the exact label, Base64, size limits, DER structure, and parse errors.

The example below takes DER byte arrays already verified and extracted by label by a PEM parser. For algorithms other than RSA, replace the algorithm name with one supported by the provider:

```java
import java.security.KeyFactory;
import java.security.PrivateKey;
import java.security.PublicKey;
import java.security.spec.PKCS8EncodedKeySpec;
import java.security.spec.X509EncodedKeySpec;

static PublicKey publicKeyFromSpki(byte[] spkiDer) throws Exception {
    return KeyFactory.getInstance("RSA")
            .generatePublic(new X509EncodedKeySpec(spkiDer));
}

static PrivateKey privateKeyFromPkcs8(byte[] pkcs8Der) throws Exception {
    return KeyFactory.getInstance("RSA")
            .generatePrivate(new PKCS8EncodedKeySpec(pkcs8Der));
}
```

These spec classes take the binary data of the corresponding structure; do not pass an entire PEM string with headers/footers or an undecoded Base64 string into the constructor.

## 9. Distinguishing PEM API Status Across JDK Versions

The PEM API was introduced into the JDK across multiple preview rounds. Do not confuse the presence of classes in `java.security` with API stability:

| Version | JEP | Status |
|---|---|---|
| JDK 25 | JEP 470 | First preview |
| JDK 26 | JEP 524 | Second preview; uses `DEREncodable`, `PEMRecord`, and `withFactory(...)` |
| JDK 27 | JEP 538 | Third preview; renames `DEREncodable` to `BinaryEncodable`, `PEMRecord` to `PEM`, and updates provider factory API name |
| JDK 28 | JEP 542 | Targeted on the roadmap to finalize the API; JDK 28 is not yet GA as of November 27, 2026 |

In JDK 26, `PEMDecoder` and `PEMEncoder` are both preview, so the examples must enable `--enable-preview`. JDK 27 continues the third preview and changes type/method names; code must be recompiled against the JDK 27 API. JEP 542 has been completed during JDK 28 development, but JDK 28 has not yet reached GA at the time of writing. When using an early-access build, check the API documentation for that exact build and its actual preview status; do not extrapolate from JDK 26/27 or an old snapshot.

For libraries requiring long-term compatibility across released JDKs, continue using stable APIs such as `CertificateFactory`, `KeyFactory`, `KeyStore`, and a reliable PEM parser suited to the input format. Only switch to `PEMDecoder`/`PEMEncoder` when the target deployment JDK provides the API in a state accepted by product policy.

## 10. Verifying Certificates and CRLs After Parsing

Successful parsing only proves that the data can be converted into a Java object. It does not prove that the certificate or CRL is trusted. For certificates, check the CA chain and usage policies; for CRLs, check the issuer, signature, validity period, and scope.

Illustrative example verifying a CRL signature and looking up a certificate once the matching issuer certificate is obtained:

```java
import java.security.cert.X509CRL;
import java.security.cert.X509Certificate;
import java.util.Date;

static boolean isRevokedByVerifiedCrl(
        X509Certificate certificate,
        X509Certificate crlIssuer,
        X509CRL crl) throws Exception {

    if (!crl.getIssuerX500Principal()
            .equals(crlIssuer.getSubjectX500Principal())) {
        throw new SecurityException("CRL issuer mismatch");
    }

    crl.verify(crlIssuer.getPublicKey());

    Date now = new Date();
    if (crl.getThisUpdate() == null
            || crl.getThisUpdate().after(now)
            || crl.getNextUpdate() == null
            || crl.getNextUpdate().before(now)) {
        throw new SecurityException("CRL is not within validity window");
    }

    return crl.isRevoked(certificate);
}
```

This is only an illustrative check, not a complete PKIX validator. A real system must also verify CRL distribution points and applicable scope, CRL signing authority, indirect/delta CRLs if present, the issuer's trust path, cryptographic algorithm/policy, and the issuer certificate's status. Use `CertPathValidator`/PKIX revocation checker or a properly configured TLS stack rather than implementing all of PKI yourself.

For TLS certificates, you must also check hostname/SAN and `serverAuth` purpose; a valid CA signature does not by itself prove the certificate matches the hostname being connected to. Do not add a certificate to a trust store simply because it appears in the same PEM file as the server certificate.

## 11. Data Protection and Exchange Principles

- Do not share unencrypted `PRIVATE KEY` files. Prefer encrypted PKCS #8, a secret manager, or a managed keystore; restrict file read permissions and avoid placing keys in unprotected logs/backups.
- Do not treat a `PUBLIC KEY` as authenticated. Compare fingerprints over a trusted channel or verify the certificate and CA chain.
- Do not treat a `CERTIFICATE` as valid just because parsing succeeded. Perform path validation, validity checks, hostname checks, key usage checks, and revocation checks.
- Do not trust a newly downloaded CRL before verifying its signature, issuer, timestamps, and scope.
- Do not rely on `.pem`, `.crt`, `.cer`, or `.key` extensions to guess the structure. Read the PEM label and confirm the ASN.1 structure.
- Do not produce legacy labels or non-standard aliases for new data. Prefer `PUBLIC KEY`, `PRIVATE KEY`, `ENCRYPTED PRIVATE KEY`, `CERTIFICATE`, and `X509 CRL` per RFC 7468.
- Do not write your own ASN.1 decoder or general-purpose PEM handler with regex in production. Use JDK APIs or maintained, tested cryptographic libraries.
- If a private key needs to be stored long-term in an application, consider a `PKCS12` `KeyStore` or a hardware/secret provider rather than plain PEM files.

## 12. Key Points to Remember

- Public key and private key are two parts of a key pair; the private key must be protected, and the public key's origin must be authenticated.
- A certificate binds a public key to a subject via an issuer signature; it does not contain a private key.
- A CRL is a list of revoked certificates signed by an issuer; verify signature, issuer, time, and scope before querying.
- `PUBLIC KEY` is SubjectPublicKeyInfo; `PRIVATE KEY` is PKCS #8/OneAsymmetricKey; `ENCRYPTED PRIVATE KEY` is EncryptedPrivateKeyInfo.
- `CERTIFICATE` contains an X.509 Certificate; `X509 CRL` contains a CertificateList; `CERTIFICATE REQUEST` is a CSR not yet issued by a CA.
- PEM is Base64 and text labels, not an encryption or authentication mechanism.
- `PEMDecoder`/`PEMEncoder` are preview in JDK 26 and JDK 27; JDK 28 is finalizing JEP 542 but is not yet GA as of November 27, 2026.
- Successful PEM parsing does not replace PKIX, hostname, key usage, and revocation status checks.

## References

- [RFC 7468: Textual Encodings of PKIX, PKCS, and CMS Structures](https://www.rfc-editor.org/rfc/rfc7468.html)
- [RFC 5280: Internet X.509 Public Key Infrastructure Certificate and CRL Profile](https://www.rfc-editor.org/rfc/rfc5280.html)
- [RFC 5958: Asymmetric Key Packages — OneAsymmetricKey](https://www.rfc-editor.org/rfc/rfc5958.html)
- [RFC 8017: PKCS #1 — RSA Cryptography Specifications](https://www.rfc-editor.org/rfc/rfc8017.html)
- [RFC 2986: PKCS #10 — Certification Request Syntax](https://www.rfc-editor.org/rfc/rfc2986.html)
- [Java SE 26 API: PEMDecoder (Second Preview)](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/security/PEMDecoder.html)
- [Java SE 26 API: PEMEncoder (Second Preview)](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/security/PEMEncoder.html)
- [Java SE 26 API: CertificateFactory](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/security/cert/CertificateFactory.html)
- [Java SE 26 API: X509Certificate](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/security/cert/X509Certificate.html)
- [Java SE 26 API: X509CRL](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/security/cert/X509CRL.html)
- [JEP 524: PEM Encodings of Cryptographic Objects (Second Preview), JDK 26](https://openjdk.org/jeps/524)
- [JEP 538: PEM Encodings of Cryptographic Objects (Third Preview), JDK 27](https://openjdk.org/jeps/538)
- [JEP 542: PEM Encodings of Cryptographic Objects, JDK 28](https://openjdk.org/jeps/542)
- [Inside Java: JDK 27 Security Enhancements](https://inside.java/2026/09/16/jdk27-security-enhancements/)
