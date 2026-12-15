# Relationship Between PEM, Base64, and DER Binary Representation

> **Updated as of: 27-11-2026.** This lesson describes how current PKIX structures such as X.509 certificates, SubjectPublicKeyInfo, and PKCS#8 private keys are represented in DER and then packaged into PEM text. The Java demonstrations use stable APIs such as `Base64`, `CertificateFactory`, and `KeyFactory`. The new `PEMEncoder`/`PEMDecoder` API in JDK 27 is still Preview, so preview must be enabled and the exact Javadoc of the release in use should be checked.

## 1. Objectives

When exchanging digital certificates or cryptographic keys, we often encounter files such as:

- `server-certificate.pem`
- `public-key.pem`
- `private-key.pem`
- `certificate.der`

These files may contain the same kind of cryptographic data while using different representations. Three layers need to be distinguished:

1. **ASN.1** describes the abstract data structure, such as the structure of a certificate or private key.
2. **DER** encodes the ASN.1 structure into binary bytes according to deterministic rules.
3. **Base64 and PEM armor** convert the DER bytes into text that can be stored in text files or transmitted through text-only systems.

After this lesson, you will be able to:

- Explain why PEM usually contains Base64 of DER data.
- Distinguish ASN.1, DER, Base64, and PEM.
- Read a PEM label accurately and identify the underlying data structure.
- Convert a certificate between PEM and DER.
- Decode a PEM certificate in Java and parse DER using the X.509 API.
- Recognize the limitations of Base64 and avoid treating it as security encryption.
- Handle files containing multiple PEM blocks and protect private keys.

## 2. Four Concepts to Keep Separate

| Concept | Nature | Example |
|---|---|---|
| ASN.1 | Language for describing data structures. | X.509 Certificate, SubjectPublicKeyInfo, PKCS#8 PrivateKeyInfo. |
| DER | Deterministic binary encoding rules for ASN.1 data. | Sequence of DER certificate bytes. |
| Base64 | Method for representing bytes as ASCII characters. | String `MIID...` generated from DER bytes. |
| PEM | Text packaging with BEGIN/END labels and a Base64 section. | `-----BEGIN CERTIFICATE-----`. |

Common relationship:

```mermaid
flowchart TD
    A["ASN.1 Structure<br/>e.g. X.509 Certificate"] --> B["DER encode"]
    B --> C["DER binary bytes"]
    C --> D["Base64 encode"]
    D --> E["Base64 string"]
    E --> F["Add PEM BEGIN/END label"]
    F --> G["Text-format PEM file"]
    G --> H["Strip boundaries and label"]
    H --> I["Base64 decode"]
    I --> J["DER bytes"]
    J --> K["ASN.1 / X.509 parser"]
```

If we take the Base64 portion of a certificate PEM block and decode it properly, we obtain the DER bytes of the certificate. The PEM label indicates what type of data the file creator intends the reader to interpret the block as; the label is not part of the DER bytes.

## 3. ASN.1 Describes the Data Structure

ASN.1 (Abstract Syntax Notation One) is a way to describe data structures independently of programming languages and transport mechanisms. In the certificate and public-key domain, ASN.1 is used to describe structures such as:

- X.509 Certificate: issuer, subject, serial number, validity, public key, extensions, and signature.
- SubjectPublicKeyInfo (SPKI): public key algorithm and public key data.
- PKCS#8 PrivateKeyInfo: algorithm and private key data.
- EncryptedPrivateKeyInfo: encrypted private key structure.
- PKCS#10 CertificationRequest: certificate signing request (CSR).

ASN.1 only describes fields and data types. To store or transmit that structure as bytes, a set of encoding rules such as DER is needed.

Do not confuse the structure name with the encoding:

- X.509 describes the certificate structure.
- DER describes how to encode an ASN.1 structure into bytes.
- PEM is a way to present DER bytes in text.

## 4. DER: Binary Representation of ASN.1

DER (Distinguished Encoding Rules) is a deterministic set of encoding rules in the ASN.1 BER family. DER provides a canonical representation so that the same ASN.1 value has a single unique DER encoding.

DER is commonly used in certificates, public keys, and private keys because digital signatures require consistently encoded data.

### 4.1. TLV Structure

Many DER elements can be understood using the model:

- **Tag:** indicates the element kind or ASN.1 type.
- **Length:** length of the data portion.
- **Value:** the encoded content.

For example, a DER certificate usually begins with byte `0x30`, representing an ASN.1 SEQUENCE. The inner child fields sequentially encode the certificate contents according to the X.509 schema.

This is only a high-level view. A certificate has multiple nested SEQUENCE, INTEGER, BIT STRING, OBJECT IDENTIFIER, OCTET STRING, context-specific tags, and other ASN.1 types. You cannot understand an entire certificate simply by reading the first few bytes.

### 4.2. Why Use DER Instead of Storing Abstract ASN.1 Only?

DER provides:

- A deterministic and canonical binary encoding.
- A representation suitable for digital signing and signature verification.
- A smaller size than the corresponding Base64 representation.
- Parseability by ASN.1/X.509 parsers.

A `.der` file does not self-identify what kind of data it contains. It could be a certificate, public key, private key, or another ASN.1 object. The schema or context must be known in order to choose the right parser.

## 5. Base64: Converting Bytes to Text

Base64 converts a sequence of bytes into ASCII characters. It does not change the meaning of the data and does not provide confidentiality.

With standard Base64:

- Uses the alphabet consisting of `A-Z`, `a-z`, `0-9`, `+`, and `/`.
- The `=` character may appear as trailing padding.
- Every 3 input bytes typically produce 4 Base64 characters.
- Decoded data must match the original input bytes.

Illustrative example:

```text
ASCII bytes:      Man
Hex:              4D 61 6E
Base64:           TWFu
```

Base64 is not encryption:

- Anyone with the PEM file can strip the labels and Base64-decode it.
- No password is needed to convert Base64 back to bytes.
- Base64 does not authenticate the origin or integrity of the data.
- A PEM-formatted private key must not be treated as safe just because its body is Base64-encoded.

Base64URL is another variant, typically using `-` and `_` instead of `+` and `/`. PEM uses standard Base64 per textual encoding conventions; do not arbitrarily substitute Base64URL.

## 6. PEM: Packaging DER as Text

PEM is the common name for a textual encoding style with boundary lines, a data label, and a Base64 section. Modern textual encodings for PKIX, PKCS, and CMS structures are specified in RFC 7468.

A PEM certificate typically looks like:

```text
-----BEGIN CERTIFICATE-----
MIID...
...Base64 body...
-----END CERTIFICATE-----
```

The structure consists of:

1. **BEGIN boundary:** opens the block and carries the label, in this example `CERTIFICATE`.
2. **Base64 body:** Base64-encoded DER bytes, usually split across multiple lines.
3. **END boundary:** closes the block; the label must match BEGIN.

The boundary lines and labels are the outer wrapper. They must not be passed to Base64 decoding.

### 6.1. Formatting Rules

- Boundaries take the form `-----BEGIN LABEL-----` and `-----END LABEL-----`.
- Content between the two boundaries is the Base64 of the encoded data.
- PEM text typically uses Base64 lines of up to 64 characters; parsers should accept various valid line-wrapping styles.
- Files may use LF or CRLF line endings.
- A single file may contain multiple consecutive PEM blocks, such as multiple certificates in a chain file.
- Each block has its own label; each block must be processed individually with a parser appropriate for its label.

Do not pass boundary lines into `Base64.Decoder`. If a file has multiple blocks, do not concatenate all Base64 bodies into a single DER object.

### 6.2. Common Current PEM Labels

| Label | Inner content | Common structure/encoding |
|---|---|---|
| `CERTIFICATE` | X.509 certificate | DER-encoded X.509 Certificate. |
| `PUBLIC KEY` | Generic public key | DER-encoded SubjectPublicKeyInfo (SPKI). |
| `PRIVATE KEY` | Unencrypted private key | DER-encoded PKCS#8 key package (PrivateKeyInfo/OneAsymmetricKey). |
| `ENCRYPTED PRIVATE KEY` | Encrypted private key | DER-encoded PKCS#8 EncryptedPrivateKeyInfo. |
| `CERTIFICATE REQUEST` | CSR | DER-encoded PKCS#10 CertificationRequest. |
| `X509 CRL` | Certificate Revocation List | DER-encoded X.509 CRL. |

The label is a hint about the data type and which parser to use; it does not replace content verification. A file labeled `CERTIFICATE` can still be corrupted or contain invalid data. Current PKCS#8 structures are described in RFC 5958; when integrating, verify the exact key package version and the capabilities of the parser in use.

Legacy algorithm-specific PEM formats or traditional encryption headers may appear in older systems. For new integrations, prefer current standardized structures such as SPKI for public keys and PKCS#8 for private keys; do not assume every historical label is equivalent to `PUBLIC KEY` or `PRIVATE KEY`.

## 7. From PEM to DER and Vice Versa

### 7.1. PEM → DER

Process:

1. Read the PEM file as text.
2. Identify exactly one block and label.
3. Remove the BEGIN/END boundaries.
4. Join the Base64 lines in the body, removing permitted whitespace.
5. Decode with standard Base64.
6. Obtain the DER bytes.
7. Use a parser matching the schema to inspect the data.

### 7.2. DER → PEM

Reverse process:

1. Identify the schema of the DER object, e.g., X.509 Certificate.
2. Encode the DER bytes with standard Base64.
3. Split the body into lines according to textual encoding rules.
4. Add BEGIN/END boundaries with the appropriate label.
5. Save the PEM text.

Simply renaming the file extension from `.der` to `.pem` does not perform any conversion. Conversely, renaming `.pem` to `.der` does not Base64-decode it either.

### 7.3. OpenSSL Example: Converting a Certificate

Using OpenSSL 3.x on a test certificate:

```text
openssl x509 -in certificate.pem -outform DER -out certificate.der
```

The command above reads the PEM certificate, decodes Base64, and writes the certificate in DER form.

Convert DER back to PEM:

```text
openssl x509 -inform DER -in certificate.der -outform PEM -out certificate-roundtrip.pem
```

Inspect certificate information:

```text
openssl x509 -in certificate.pem -noout -subject -issuer -dates
```

Inspect the ASN.1 structure of DER:

```text
openssl asn1parse -inform DER -in certificate.der -i
```

`asn1parse` lets you observe the ASN.1 elements encoded in DER. It does not automatically verify whether the certificate is signed by a trusted CA or whether the certificate matches a hostname.

### 7.4. Converting a PKCS#8 Private Key

For a private key in PKCS#8 format, OpenSSL `pkey` can convert between PEM and DER:

```text
openssl pkey -in private-key.pem -outform DER -out private-key.der
openssl pkey -inform DER -in private-key.der -outform PEM -out private-key-roundtrip.pem
```

If the input is an encrypted private key, OpenSSL may prompt for a passphrase. Use your environment's secure passphrase input mechanism; avoid placing the passphrase directly on the command line or recording it in shell history.

Do not run key conversion commands on production files without first confirming access permissions, output location, and key protection policies. A DER private key file is still a sensitive private key; converting from PEM to DER does not make it any safer.

## 8. Reading a PEM Certificate with Stable Java APIs

We can demonstrate the PEM → Base64 → DER relationship using `java.util.Base64`, then parse the certificate with `CertificateFactory`. These APIs are stable and do not require preview.

The example below reads a single `CERTIFICATE` PEM block:

```java
import java.io.ByteArrayInputStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.cert.CertificateFactory;
import java.security.cert.X509Certificate;
import java.util.Base64;
import java.util.stream.Collectors;

public final class PemCertificateReader {
    private PemCertificateReader() {}

    public static X509Certificate read(Path path) throws Exception {
        String pem = Files.readString(path, StandardCharsets.US_ASCII);
        String[] lines = pem.strip().split("\\R");

        if (lines.length < 3
                || !lines[0].equals("-----BEGIN CERTIFICATE-----")
                || !lines[lines.length - 1].equals("-----END CERTIFICATE-----")) {
            throw new IllegalArgumentException(
                    "Expected exactly one CERTIFICATE PEM block"
            );
        }

        String base64Body = java.util.Arrays.stream(lines, 1, lines.length - 1)
                .collect(Collectors.joining())
                .replaceAll("\\s", "");

        byte[] der = Base64.getDecoder().decode(base64Body);

        try (var input = new ByteArrayInputStream(der)) {
            return (X509Certificate) CertificateFactory
                    .getInstance("X.509")
                    .generateCertificate(input);
        }
    }

    public static void main(String[] args) throws Exception {
        X509Certificate certificate =
                read(Path.of("certificate.pem"));

        System.out.println("Subject: " + certificate.getSubjectX500Principal());
        System.out.println("Issuer: " + certificate.getIssuerX500Principal());
        System.out.println("Serial: " + certificate.getSerialNumber());
        System.out.println("Not after: " + certificate.getNotAfter());
    }
}
```

This example intentionally handles only a single certificate block with standard boundaries. It is not a general-purpose PEM parser for all label types, multiple blocks, or historical formats. In real applications, use a dedicated PEM parser or the JDK security API appropriate for the data type and running version.

### 8.1. Reading a DER Public Key

The `PUBLIC KEY` label typically represents SubjectPublicKeyInfo (SPKI). Once you have the DER bytes, use `X509EncodedKeySpec` and `KeyFactory`:

```java
import java.security.KeyFactory;
import java.security.PublicKey;
import java.security.spec.X509EncodedKeySpec;

static PublicKey decodeRsaPublicKey(byte[] der) throws Exception {
    var spec = new X509EncodedKeySpec(der);
    return KeyFactory.getInstance("RSA").generatePublic(spec);
}
```

The name `X509EncodedKeySpec` does not mean the input bytes are an X.509 certificate. It is the key specification for a public key following the SubjectPublicKeyInfo structure defined in the X.509 ecosystem.

### 8.2. Reading a PKCS#8 Private Key

The `PRIVATE KEY` label represents an unencrypted PKCS#8 key package. Given DER bytes compatible with `PKCS8EncodedKeySpec` and a known algorithm:

```java
import java.security.KeyFactory;
import java.security.PrivateKey;
import java.security.spec.PKCS8EncodedKeySpec;

static PrivateKey decodeRsaPrivateKey(byte[] der) throws Exception {
    var spec = new PKCS8EncodedKeySpec(der);
    return KeyFactory.getInstance("RSA").generatePrivate(spec);
}
```

This snippet only illustrates how a parser consumes unencrypted PKCS#8 DER. It does not decrypt `ENCRYPTED PRIVATE KEY`; that kind requires handling encryption parameters and a passphrase according to the corresponding PKCS#8 format. Do not log or print private key DER bytes.

## 9. The PEM API in JDK 27

JDK 27 has the `PEMEncoder` and `PEMDecoder` API in the `java.security` package, introduced via JEP 538 (PEM Encodings, Third Preview). As of this lesson's update, this is still a Preview API, not a stable API.

If you choose to use it:

- Use JDK 27 and enable `--enable-preview` at both compile and runtime.
- Read the Java SE 27 Javadoc for exact overloads and supported object types.
- Do not copy JDK 26 preview code verbatim: the API changed across preview rounds; JDK 27 uses a contract based on `BinaryEncodable` instead of the `DEREncodable` design of the previous preview.
- Re-check preview status when upgrading JDK; do not make a preview API part of a library's public contract unless you accept the risk of change.

For code that needs broad compatibility or should not depend on preview features, continue using stable APIs such as `Base64`, `CertificateFactory`, `X509EncodedKeySpec`, and `PKCS8EncodedKeySpec` for the appropriate data types. Do not write a custom general-purpose ASN.1 parser by slicing bytes manually.

## 10. PEM Files Containing Multiple Blocks

A PEM file can contain multiple consecutive blocks. For example, a certificate chain file might contain:

```text
-----BEGIN CERTIFICATE-----
...server certificate...
-----END CERTIFICATE-----
-----BEGIN CERTIFICATE-----
...intermediate certificate...
-----END CERTIFICATE-----
```

Each block is a separate object. The application needs to:

1. Split each block by boundaries.
2. Check the label.
3. Base64-decode each block separately.
4. Parse each DER object with the appropriate parser.
5. Determine chain order and verify issuer/subject relationships, signatures, and trust anchors.

Do not concatenate the Base64 bodies of multiple certificates before decoding, because the result will not be a single DER certificate. Nor should you infer that a certificate is trusted simply because it appears first or last in the file. Trust must be verified using a trust store and certificate path validation.

## 11. Verifying Conversion Correctness

After converting PEM → DER → PEM, verify the content rather than merely checking that the output file exists.

### 11.1. Verifying DER Bytes

If the same DER object is converted to PEM and decoded back, the resulting DER bytes must match the original bytes:

```text
DER_original == Base64Decode(PEM_body)
```

You can compare the SHA-256 hashes of the two DER files:

```text
openssl dgst -sha256 certificate.der
openssl x509 -in certificate-roundtrip.pem -outform DER -out roundtrip.der
openssl dgst -sha256 roundtrip.der
```

If the two hashes match, the DER bytes are identical. If they differ, the two files are not byte-identical; check whether they truly encode the same ASN.1 value in DER, differ in attributes or content, or whether one side is not canonical DER.

### 11.2. Verifying Structure and Purpose

- Use an X.509 parser to verify certificates.
- Use an SPKI parser to verify public keys.
- Use a PKCS#8 parser to verify private keys.
- Verify that the label matches the data type.
- Verify the certificate signature and certificate path using a trust store.
- Verify hostname/SAN and certificate validity in TLS contexts.

Successful Base64 decoding only proves the body has valid Base64 syntax. It does not prove the DER is valid, the label is accurate, the certificate has a valid signature, or the public key is trustworthy.

## 12. Security When Handling PEM

PEM is only a data representation. Base64 does not encrypt secrets and does not replace digital signatures or integrity checks.

| Data type | Sensitivity level | Protection |
|---|---|---|
| Public certificate | Usually non-secret. | Verify issuing source, signature, hostname, validity, and trust chain. |
| Public key | Usually non-secret. | Verify fingerprint and provenance. |
| Private key | Critical secret. | Restrict file permissions, use secret manager/HSM, encrypt at rest, and control passphrase. |
| Encrypted private key | Still sensitive data. | Protect both the file and the passphrase; do not keep the passphrase in the same place as the key. |

Principles:

- Do not commit private keys to Git or send them through chat/logs.
- Do not log private key contents in exceptions, debug output, or telemetry.
- Restrict read permissions on key files and containing directories.
- Use encrypted PKCS#8 or dedicated key management mechanisms when appropriate for the threat model.
- If a private key is exposed, treat it as a credential incident: revoke/rotate the certificate or key according to procedure, not by merely renaming the file.
- Do not treat a `PRIVATE KEY` file as encrypted; only the `ENCRYPTED PRIVATE KEY` label indicates an encrypted PKCS#8 structure.

## 13. Common Errors

| Error | Cause | Resolution |
|---|---|---|
| Base64 decoder reports invalid character | Passing BEGIN/END boundaries to the decoder or using the wrong Base64 variant. | Extract the body and use standard Base64. |
| Decode succeeds but CertificateFactory fails | DER is not an X.509 certificate, bytes are corrupted, or label is wrong. | Check object type, DER parser, and file source. |
| Renamed file extension but app cannot read it | Only changed extension without converting encoding. | Perform proper PEM decoding or DER encoding. |
| Using certificate parser for a public key | Confusing X.509 Certificate with SubjectPublicKeyInfo. | Use `X509EncodedKeySpec` and `KeyFactory`. |
| Using `PKCS8EncodedKeySpec` for an encrypted key | Input is EncryptedPrivateKeyInfo, not yet decrypted. | Decrypt PKCS#8 before constructing the key spec. |
| File has multiple certificates but only one is read | Example parser handles only a single PEM block. | Split and parse each block or use collection-supporting APIs. |
| Certificate parses but TLS still fails | Parsing does not imply a valid certificate path/hostname. | Check trust chain, SAN, validity, and TLS configuration. |
| Private key leaked despite PEM Base64 | Base64 is not encryption. | Rotate/revoke the key and protect secret storage. |

## 14. Practice Exercises

1. Take a test certificate and inspect its PEM label. Determine whether it is `CERTIFICATE`.
2. Use OpenSSL to convert the certificate from PEM to DER; compare file sizes.
3. Convert the DER back to PEM and decode the body again; compare SHA-256 of the two DER files.
4. Use `openssl asn1parse` to inspect the ASN.1 structure inside DER.
5. Use Java `Base64` to decode the PEM body and `CertificateFactory` to parse the certificate.
6. Use `X509EncodedKeySpec` to parse an SPKI DER public key.
7. Distinguish `PRIVATE KEY` from `ENCRYPTED PRIVATE KEY`; explain why Base64 decoding does not decrypt a passphrase-protected key.
8. Create a test file with two certificate blocks; split and parse each block separately.
9. Try changing the PEM label while keeping the body unchanged; observe why the label does not turn one type of DER object into another.
10. Test a certificate that parses successfully without a trust anchor; distinguish parsing from trust verification.
11. Write a checklist for private key storage, file permissions, and incident response if a key is compromised.

Results log table:

| Test | Data to record | Expected result |
|---|---|---|
| PEM inspection | Label, block count, Base64 body length | Each object correctly identified. |
| PEM → DER | Size and SHA-256 | DER generated from Base64 body. |
| DER → PEM → DER | Before/after SHA-256 | Same DER object yields identical bytes. |
| ASN.1 parse | Observed tags/sequences | DER structure identified. |
| Java certificate parser | Subject, issuer, serial, validity | Parser accepts a valid X.509 certificate. |
| Public key parser | Algorithm and format | SPKI read by the appropriate KeyFactory. |
| Multi-block PEM | Count of parsed objects | Each block processed independently. |
| Trust validation | Chain, trust anchor, hostname | Successful parsing does not substitute for trust verification. |

## 15. Pre-Integration Checklist

- [ ] Clearly identified the object's ASN.1 schema: certificate, SPKI, PKCS#8, or CSR.
- [ ] Identified whether the file is PEM textual encoding or DER binary encoding.
- [ ] Stripped boundaries and labels before Base64 decoding.
- [ ] Using standard Base64, not confusing it with Base64URL.
- [ ] Handled line endings and whitespace according to the rules.
- [ ] Processed each PEM block separately in multi-block files.
- [ ] Parsed DER with a parser matching the data type.
- [ ] Distinguished successful parsing from signature/trust/hostname validation.
- [ ] Not treating Base64 as encryption.
- [ ] Protected private keys and passphrases as secrets.
- [ ] If using PEMEncoder/PEMDecoder, checked preview status and exact current JDK API.
- [ ] Not exposing preview APIs in public contracts without an upgrade plan.

## Official References

- [RFC 7468: Textual Encodings of PKIX, PKCS, and CMS Structures](https://www.rfc-editor.org/rfc/rfc7468)
- [ITU-T X.690: ASN.1 BER, CER and DER encoding rules](https://www.itu.int/rec/T-REC-X.690)
- [RFC 5280: Internet X.509 Public Key Infrastructure Certificate and CRL Profile](https://www.rfc-editor.org/rfc/rfc5280)
- [RFC 5958: Asymmetric Key Packages](https://www.rfc-editor.org/rfc/rfc5958)
- [RFC 7468 — Public Key and Certificate Labels](https://www.rfc-editor.org/rfc/rfc7468#section-10)
- [JEP 538: PEM Encodings (Third Preview)](https://openjdk.org/jeps/538)
- [PEMEncoder API — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/security/PEMEncoder.html)
- [PEMDecoder API — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/security/PEMDecoder.html)
- [Base64 API — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Base64.html)
- [CertificateFactory API — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/security/cert/CertificateFactory.html)
- [OpenSSL x509 command](https://docs.openssl.org/3.0/man1/openssl-x509/)
- [OpenSSL pkey command](https://docs.openssl.org/3.0/man1/openssl-pkey/)
