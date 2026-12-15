# PEM Labels, Multi-Block Files, and Invalid Input

*API status verified as of November 27, 2026.*

PEM is a text format that wraps binary data with Base64 and two label lines. The opening line identifies the content type, for example `-----BEGIN CERTIFICATE-----`; the closing line uses the matching label. A single file may contain multiple consecutive PEM blocks, such as a certificate chain composed of multiple certificates.

In Java 27, the `PEMDecoder`, `PEMEncoder`, `PEM`, and `BinaryEncodable` APIs are still in their **third preview under JEP 538**. Java 26 provides the second preview under JEP 524. The current examples below use Java 27 API names; do not mix them with the names and data types of the Java 26 preview.

## 1. Structure of a PEM Block and the Meaning of Labels

A modern PEM block per RFC 7468 has three parts:

```text
-----BEGIN CERTIFICATE-----
MIIB...Base64 data...
-----END CERTIFICATE-----
```

- **BEGIN boundary:** five hyphens, the keyword `BEGIN`, one space, the label, and five hyphens.
- **Base64 body:** textual representation of binary data, usually a DER structure.
- **END boundary:** carries the same label as the BEGIN line.

The label indicates the format or type of the encapsulated object. Some common labels:

| Label | Typically represented content | Java type that can be received |
|---|---|---|
| `CERTIFICATE` | X.509 certificate | `X509Certificate` |
| `X509 CRL` | Certificate revocation list | `X509CRL` |
| `PUBLIC KEY` | SubjectPublicKeyInfo public key | `PublicKey` |
| `PRIVATE KEY` | PKCS #8 private key | `PrivateKey`, or `KeyPair` if a public key is also present |
| `ENCRYPTED PRIVATE KEY` | Encrypted PKCS #8 private key | `EncryptedPrivateKeyInfo`, or decrypted key when decoder is configured |
| Other labels | PEM format without a corresponding Java type | `PEM` to preserve label and Base64 content |

Do not infer that every label containing the word `KEY` shares the same structure. `PRIVATE KEY`, `ENCRYPTED PRIVATE KEY`, `RSA PRIVATE KEY`, and `OPENSSH PRIVATE KEY` can represent different binary structures. The API only converts to a Java cryptographic type when the label and content belong to a form supported by the decoder/provider.

A label is not proof of content validity. A `BEGIN CERTIFICATE` line does not prove the inner data is a valid certificate or was signed by a trusted CA. The decoder still has to parse the Base64 and binary structure; the application must also verify intended usage, validity period, trust chain, and certificate policies.

## 2. Rules for Writing Labels and Boundaries

RFC 7468 specifies important formatting rules:

- Labels are case-sensitive; standard labels are uppercase, for example `CERTIFICATE`.
- The `BEGIN` or `END` keyword is separated from the label by exactly one space.
- Boundaries use exactly five hyphens on each side.
- The label on the END line must match the label on the BEGIN line.
- Labels have no leading or trailing spaces or hyphens, and no two consecutive spaces or two consecutive hyphens.
- The Base64 body is line-wrapped; new generators should write at most 64 characters per line per standard formatting.
- Parsers should handle CRLF, CR, and LF line endings.

Example of a valid boundary pair:

```text
-----BEGIN CERTIFICATE-----
<Base64 certificate>
-----END CERTIFICATE-----
```

Structurally invalid examples:

```text
----BEGIN CERTIFICATE-----
...
-----END CERTIFICATE-----
```

```text
-----BEGIN CERTIFICATE-----
...
-----END PUBLIC KEY-----
```

The first example is missing one hyphen in the opening boundary. The second example uses a closing label different from the opening label. Do not rely on a specific parser accepting a malformed variant; generate compliant RFC 7468 output and treat malformed input as an error to handle.

RFC 7468 allows text data to appear before a PEM block. With the Java decoder, to retrieve this preceding data, request `PEM.class`; when requesting a specific cryptographic type, leading data may be discarded. Do not use leading data as a validated field or as part of a certificate/key.

## 3. How Java 27 Recognizes Labels and Selects the Result Type

`PEMDecoder.decode(String)` and `decode(InputStream)` return a `BinaryEncodable` object matching the label and data. Common cases are mapped as follows:

| PEM label | Result from default decoder |
|---|---|
| `CERTIFICATE` | `X509Certificate` |
| `X509 CRL` | `X509CRL` |
| `PUBLIC KEY` | `PublicKey` |
| `PRIVATE KEY` | `PrivateKey`, or `KeyPair` if the encoding also includes the public key |
| `ENCRYPTED PRIVATE KEY` | `EncryptedPrivateKeyInfo` if decryption is not configured |
| Types without a corresponding class | `PEM` |

When the desired data type is known in advance, use the overload taking a `Class` parameter to avoid manual casting:

```java
import java.security.PEMDecoder;
import java.security.cert.X509Certificate;

public class DecodeCertificate {
    static X509Certificate decodeCertificate(String pemText) {
        return PEMDecoder.of().decode(pemText, X509Certificate.class);
    }
}
```

If the PEM does not match the requested type, the API throws `ClassCastException`. If the input contains no PEM or the syntax/content cannot be decoded, `IllegalArgumentException` may be thrown. Do not catch generic `RuntimeException` and treat the data as valid; distinguish type mismatches, format errors, and cryptographic errors.

### Preserving Unsupported Labels with PEM

If the decoder has no corresponding Java type for a label, it returns `PEM` so the application can still inspect the label and Base64 content. You can also explicitly request `PEM.class`:

```java
import java.security.PEM;
import java.security.PEMDecoder;

public class ReadUnknownPem {
    static void inspect(String pemText) {
        PEM raw = PEMDecoder.of().decode(pemText, PEM.class);

        System.out.println("Label: " + raw.type());
        System.out.println("Base64 bytes: " + raw.content().length);

        byte[] binaryContent = raw.decode();
        System.out.println("Decoded bytes: " + binaryContent.length);
    }
}
```

In Java 27, `PEM.type()` returns the label, `content()` returns a byte array containing the Base64 text, and `decode()` decodes the Base64 into binary bytes. `PEM.class` is useful when you need to store or forward a label without a Java type, but it does not by itself turn that data into a validated key or certificate.

Note: `PEM.content()` is Base64 content, not decoded DER data. If you need binary data, call `decode()`. If constructing a `PEM` via a constructor, the content argument must likewise be already Base64-encoded; the constructor does not automatically Base64-encode raw binary input bytes.

For unmapped labels, the decoder may return `PEM` holding the Base64 text without decoding the payload yet. In that case, a Base64 error only surfaces when `raw.decode()` is called. `PEM.decode()` uses the MIME Base64 decoder; the MIME decoder ignores characters outside the Base64 alphabet. If application policy requires strict standard Base64, validate the body according to that policy before using the payload, rather than relying on the MIME decoder's tolerance for extraneous characters.

## 4. A File Can Contain Multiple PEM Blocks

RFC 7468 allows multiple textual encoding instances in the same file. A common case is a certificate bundle:

```text
-----BEGIN CERTIFICATE-----
<Base64 root/intermediate certificate>
-----END CERTIFICATE-----
-----BEGIN CERTIFICATE-----
<Base64 leaf certificate>
-----END CERTIFICATE-----
```

Each block still has its own boundary pair and label. Concatenating two blocks does not turn them into a single PEM object; each block is a separate unit to be decoded individually. Certificate ordering is meaningful depending on the protocol and chain verification workflow.

`PEMDecoder.decode(String)` returns a single object for that call; the method does not return a list of all blocks in the string. With `InputStream`, the decoder reads up to the footer of one PEM block or the end of the stream. When reading multiple consecutive blocks, call the decoder repeatedly on the same stream after each successful decode.

Example when the application knows the number of certificates to read in advance:

```java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.PEMDecoder;
import java.security.cert.X509Certificate;
import java.util.ArrayList;
import java.util.List;

public class ReadCertificateBundle {
    static List<X509Certificate> readBundle(
            Path path, int expectedCertificates) throws IOException {

        PEMDecoder decoder = PEMDecoder.of();
        List<X509Certificate> certificates = new ArrayList<>();

        try (InputStream input = Files.newInputStream(path)) {
            for (int i = 0; i < expectedCertificates; i++) {
                X509Certificate certificate =
                        decoder.decode(input, X509Certificate.class);
                certificates.add(certificate);
            }

            // After the expected number of blocks, only trailing whitespace is allowed.
            int next;
            while ((next = input.read()) != -1) {
                if (!Character.isWhitespace((char) (next & 0xff))) {
                    throw new IOException(
                            "Unexpected data after certificate bundle");
                }
            }
        }

        return List.copyOf(certificates);
    }
}
```

This example assumes the application already knows the expected certificate count from configuration or trusted metadata. If the stream ends before reading the full count of blocks, the decoder signals an error instead of returning an incomplete bundle. After the last block, the code checks that the remainder is only whitespace.

Do not write an infinite loop catching any `EOFException` and treating it as normal completion. The Java 27 API throws `EOFException` when no PEM is found in the stream **or** when the stream ends unexpectedly while a block is incomplete. Swallowing the exception without checking block count or framing state can cause a truncated file to be mistaken for a valid bundle.

If the block count is unknown beforehand, application-level framing/manifest or boundary validation is needed to clearly distinguish complete blocks from abnormal EOF. Do not write another Base64/ASN.1 parser just to split strings; let `PEMDecoder` decode each block once boundaries have been established.

## 5. Data Preceding a PEM Block and the leadingData Field

Some files contain descriptive lines or metadata before the PEM:

```text
Certificate for api.example.test
-----BEGIN CERTIFICATE-----
<Base64 certificate>
-----END CERTIFICATE-----
```

When requesting a specific cryptographic type, the decoder discards leading data. When requesting `PEM.class`, the leading data can be accessed via `leadingData()`:

```java
PEM pem = PEMDecoder.of().decode(text, PEM.class);

byte[] metadata = pem.leadingData();
String label = pem.type();
byte[] encodedContent = pem.content();
```

In Java 27, the `PEM` constructor and accessors copy byte arrays to prevent mutating the object's internal data through input/output arrays. However, `PEMEncoder` only writes the label and Base64 content; `leadingData()` is not included in the re-encoded PEM string. If the application needs to preserve preceding metadata, it must store and process that field separately.

Do not confuse leading data with headers belonging to the legacy PEM format. RFC 7468 does not define custom headers placed between the BEGIN boundary and Base64 body as part of modern textual encoding. When integrating files generated by legacy tools, determine the exact format the tool actually outputs and test compatibility; do not assume every "PEM-like" format is RFC 7468.

## 6. Invalid Input and Exceptions to Distinguish

The decoder can fail at multiple layers. Appropriate handling depends on the overload and error type:

| Situation | Java 27 API | Behavior to handle |
|---|---|---|
| No PEM block found in String | `decode(String)` | `IllegalArgumentException` |
| Boundary or data cannot be decoded into a known cryptographic type | `decode(String)` | `IllegalArgumentException` |
| Unsupported label | `decode(String)` | Returns `PEM`; Base64 is decoded when `PEM.decode()` is called |
| No PEM block found in InputStream | `decode(InputStream)` | `EOFException` |
| Stream ends unexpectedly before footer | `decode(InputStream)` | `EOFException` or `IOException` depending on read/syntax error |
| I/O error reading stream | `decode(InputStream)` | `IOException`; stream position may become inconsistent |
| Label/content incompatible with requested class | `decode(input, Class)` | `ClassCastException` |
| Failure decrypting encrypted private key | Decoder with `withDecryption()` | `CryptoException` |
| Calling `PEM.decode()` with invalid Base64 content | `PEM.decode()` | `IllegalArgumentException` |

Some practical rules:

- **Missing PEM:** confirm the file is non-empty, has proper encoding, and has an opening boundary. For streams, distinguish clean EOF from a truncated block using expected block count or framing.
- **Missing footer:** do not manually append a footer or strip trailing data to force the parser to accept it. Request the file again from the source.
- **Wrong label:** verify that BEGIN/END labels match, are spelled accurately, and use standard casing.
- **Invalid Base64:** check whether the body is truncated, has bad padding, or contains disallowed characters. For unsupported labels, also check the result of `PEM.decode()`; do not confuse the decoder preserving a raw `PEM` with the Base64 already being valid.
- **Wrong target type:** use `decode(input)` to see what type the decoder maps to, or verify the label/source before requesting a specific class. Do not catch `ClassCastException` and cast to another type by guessing.
- **Encrypted key:** if decryption is not configured, `ENCRYPTED PRIVATE KEY` may be returned as `EncryptedPrivateKeyInfo`. Only configure `withDecryption(password)` when the application is authorized to decrypt and has an appropriate password source.
- **Key decryption error:** do not log the password, private key, or full PEM. Return an error with a reference ID and non-sensitive details.

The `PEM` API also does not fully validate content when creating objects via the constructor. Java 27 documentation explicitly states that the constructor checks for null arguments and boundary syntax in `type`, but does not verify whether `type` complies with RFC 7468, whether Base64 is valid, or whether `content` matches the type declared by the label. Creating a `PEM` object does not mean its content is valid.

## 7. Strict Verification Before Trusting Data

PEM commonly carries keys, certificates, or CRLs. A successful decoder call only confirms the data was parsed into an API-supported type. It does not replace security verification workflows.

When accepting PEM from file uploads, secret stores, devices, or external services:

1. Limit input size and block count to prevent excessive memory/CPU consumption.
2. Accept only the label types permitted by the use case; reject labels outside an allow-list if the application does not need to forward unknown data types.
3. Use the target-class overload when you explicitly expect a certificate, public key, or private key.
4. Verify the certificate chain, validity period, issuer, key usage, extended key usage, hostname, and trust anchor per context.
5. Check the algorithm, key size, and system cryptographic policy.
6. Do not treat successful decoding as proof that a private key belongs to a specific identity.
7. Keep private keys in a secret store or appropriate key management mechanism; do not put key content into logs, exception messages, or source control.

For certificate bundles, the order of certificates in the file does not by itself prove a trust chain. Applications should build and validate a certification path using an appropriate PKIX policy rather than trusting the ordering of PEM blocks.

## 8. API Differences Between Java 26 and Java 27 to Update

The PEM API remains preview in Java 26 and Java 27. Java 27 changed type names and some data types; Java 26 code cannot be copied as-is to JDK 27.

| Item | Java 26 – JEP 524, Preview 2 | Java 27 – JEP 538, Preview 3 |
|---|---|---|
| Interface representing objects with binary encoding | `DEREncodable` | `BinaryEncodable` |
| `PEM` | Record | Regular class |
| `PEM.content()` | Base64 `String` | Base64 `byte[]` |
| `PEM` constructor | Takes type and String content | Has String/byte[] content overloads |
| Defensive copy | `leadingData` in record could be mutated through array reference | Arrays are copied on creation and return |
| Selecting provider for decoder | `withFactory(provider)` | `withFactoriesOf(provider)` |
| Cryptographic processing errors | Some errors reported via `IllegalArgumentException` | Preview `CryptoException` for cryptographic errors |

When upgrading:

- Replace `DEREncodable` with `BinaryEncodable`.
- Replace `withFactory(provider)` with `withFactoriesOf(provider)`.
- If reading `PEM.content()`, update code from `String` to `byte[]`; do not use it directly as text.
- If creating `PEM` with the byte array constructor, pass Base64-encoded bytes, not raw DER.
- Update exception handling for `CryptoException` and retest key decryption code.
- Recompile with the exact target JDK and run tests with preview enabled.

Do not use Java 25 or Java 26 examples based on `PEMRecord`, `DEREncodable`, `withFactory()`, or a String-returning `content()` accessor when writing Java 27 code. Those names and types belong to earlier previews.

## 9. Java 27 Example: Decoding a Certificate and Preserving Unknown Labels

The following example shows how to handle two cases: a certificate with a standard Java type and a label without a corresponding type:

```java
import java.security.BinaryEncodable;
import java.security.PEM;
import java.security.PEMDecoder;
import java.security.cert.X509Certificate;

public class PemLabelHandling {
    static void inspect(String pemText) {
        BinaryEncodable value = PEMDecoder.of().decode(pemText);

        if (value instanceof X509Certificate certificate) {
            System.out.println("Certificate subject: "
                    + certificate.getSubjectX500Principal());
        } else if (value instanceof PEM raw) {
            System.out.println("Unmapped PEM label: " + raw.type());
            byte[] binary = raw.decode();
            System.out.println("Decoded payload bytes: " + binary.length);
        } else {
            System.out.println("Decoded type: " + value.getClass().getName());
        }
    }

    static X509Certificate requireCertificate(String pemText) {
        return PEMDecoder.of().decode(pemText, X509Certificate.class);
    }
}
```

In application code, the `PEM` branch should only be retained or forwarded if business logic permits that label type. If a certificate is strictly required, use `requireCertificate()` and handle the error when the data is not a certificate.

## 10. Compiling and Running with the Correct JDK

The PEM API belongs to the standard `java.base` module, though it is still preview. No incubator module needs to be added; preview must be enabled in both the compiler and runtime.

With JDK 27:

```bash
javac --enable-preview --release 27 -d out PemLabelHandling.java
java --enable-preview -cp out PemLabelHandling
```

With JDK 26, you must use the second preview API and compile/run with JDK 26 itself:

```bash
javac --enable-preview --release 26 -d out26 Pem26Example.java
java --enable-preview -cp out26 Pem26Example
```

The two sets of examples cannot be mixed if they reference API names that have changed. Class files compiled with JDK 26 preview are not valid preview class files to run on JDK 27, and vice versa. Before investigating errors, check:

```bash
javac -version
java -version
```

## 11. Checklist When Handling PEM Files

- [ ] Verify size limits and file source before decoding.
- [ ] Determine whether the file contains a single PEM block or multiple blocks.
- [ ] Verify well-formed BEGIN/END pairs, labels, and boundaries.
- [ ] Pick an explicit target type if business logic requires a certificate, public key, or private key.
- [ ] Only preserve raw `PEM` for labels without a Java type when permitted by the application.
- [ ] Distinguish normal EOF from a stream truncated mid-block.
- [ ] Handle `IllegalArgumentException`, `IOException`, `EOFException`, `ClassCastException`, and `CryptoException` according to root cause.
- [ ] Decrypt private keys only when authorized and with a secure password.
- [ ] Verify trust chains and key policies after decoding certificates/keys.
- [ ] Do not write private key contents or passwords into logs.
- [ ] Document clearly whether JDK 26 Preview 2 or JDK 27 Preview 3 is used in documentation and builds.

## References

1. [JEP 524 – PEM Encodings of Cryptographic Objects (Second Preview, Java 26)](https://openjdk.org/jeps/524)
2. [JEP 538 – PEM Encodings of Cryptographic Objects (Third Preview, Java 27)](https://openjdk.org/jeps/538)
3. [Oracle Java SE 27 API – PEMDecoder](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/security/PEMDecoder.html)
4. [Oracle Java SE 27 API – PEM](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/security/PEM.html)
5. [Oracle Java SE 27 API – PEMEncoder](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/security/PEMEncoder.html)
6. [Oracle Java SE 27 API – BinaryEncodable](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/security/BinaryEncodable.html)
7. [Oracle Java SE 26 API – PEMDecoder](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/security/PEMDecoder.html)
8. [Oracle Java SE 26 API – PEM](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/security/PEM.html)
9. [Oracle – JDK 27 Security Enhancements](https://inside.java/2026/09/16/jdk27-security-enhancements/)
10. [RFC 7468 – Textual Encodings of PKIX, PKCS, and CMS Structures](https://www.rfc-editor.org/rfc/rfc7468.html)
