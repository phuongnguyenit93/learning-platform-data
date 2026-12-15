# Exchanging Cryptographic Objects via Java 27 Preview PEM

PEM is a textual format used to exchange cryptographic data such as public keys, private keys, certificates, and certificate revocation lists (CRLs). It wraps DER-encoded binary data in Base64, accompanied by header/footer labels such as `BEGIN PUBLIC KEY` or `BEGIN CERTIFICATE`. Java 27 continues previewing the PEM API through JEP 538 (Third Preview), providing `PEMEncoder`, `PEMDecoder`, `PEM`, and `BinaryEncodable` to convert between Java cryptographic objects and PEM text.

This integrated lab builds a verifiable key exchange workflow: generating an Ed25519 key pair, encoding the public key to PEM, encrypting the private key with a password, decoding on the receiving side, and signing/verifying a message. The lab also reads an X.509 certificate and distinguishes PEM parsing from certificate chain verification. The PEM APIs in Java 27 remain preview; you must compile and run with JDK 27 and `--enable-preview`.

## Learning Objectives

After this lesson, you will be able to:

- Explain the structure of PEM and the relationships between PEM, Base64, DER, PKCS #8, and X.509.
- Distinguish `PEMEncoder`, `PEMDecoder`, `PEM`, `BinaryEncodable`, and supported cryptographic types.
- Generate PEM for public keys, private keys, key pairs, and certificates.
- Encrypt a private key before exchange and decrypt it with a password on the receiving side.
- Use typed `decode(..., Class)` to obtain the exact `PublicKey`, `PrivateKey`, `KeyPair`, or `X509Certificate` type.
- Handle PEM labels without a corresponding Java type using the generic `PEM` class.
- Verify a round-trip using a digital signature instead of comparing PEM strings alone.
- Distinguish certificate parsing, validity checking, signature verification, and trust chain validation.
- Enable preview properly and recognize API differences between JDK 26 and JDK 27.
- Protect private keys, passwords, PEM files, and exchanged data in real environments.

## 1. Problem: Transferring Keys and Certificates Between Systems

A Java service may need to:

- Export a public key for a partner to encrypt data or verify signatures.
- Import a public key from another system to verify incoming signatures.
- Transfer a private key between authorized environments, such as a test environment or a key recovery workflow.
- Receive a certificate from a CA or partner to configure TLS, verify signatures, or build a trust chain.
- Receive a CRL to check certificate revocation status.

JCA APIs and providers could already represent many of these objects as Java objects, yet before the new PEM API, applications often had to stitch together `getEncoded()`, Base64, headers/footers, and corresponding factories manually. Hand-assembling PEM strings can introduce errors in labels, line wrapping, charsets, encoding types, or password handling.

Java 27 adds a unified API to encode and decode supported object types. The API does not replace a full PKI, does not automatically create a trust policy, and does not turn a PEM file into a secure exchange protocol. Applications must still manage identity, access control, passwords, certificate chains, and transport formats.

## 2. What Does PEM Contain?

PEM is a textual encoding for binary data. A block typically has the structure:

```text
-----BEGIN PUBLIC KEY-----
Base64-encoded DER data
-----END PUBLIC KEY-----
```

The `PUBLIC KEY` portion is the type label. The Base64 content is usually a DER structure conforming to the corresponding cryptographic standard. PEM is not an encryption algorithm; Base64 merely converts bytes into text that can traverse text-only systems.

Common labels:

| PEM label | Typical data contained | Common binary structure |
|---|---|---|
| `PUBLIC KEY` | Public key | X.509 SubjectPublicKeyInfo |
| `PRIVATE KEY` | Unencrypted private key | PKCS #8 PrivateKeyInfo or OneAsymmetricKey |
| `ENCRYPTED PRIVATE KEY` | Password-encrypted private key | PKCS #8 EncryptedPrivateKeyInfo |
| `CERTIFICATE` | X.509 certificate | Certificate ASN.1/DER |
| `X509 CRL` | Certificate Revocation List | CRL ASN.1/DER |
| `CERTIFICATE REQUEST` | Certificate Signing Request | PKCS #10 |
| `PKCS7` or `CMS` | CMS/PKCS #7 data package | CMS ASN.1/DER |

The Java 27 API has corresponding Java types for several common kinds such as public/private keys, key pairs, X.509 certificates, and CRLs. For labels without a corresponding Java type, the decoder can return a generic `PEM` object so the application can forward it or process it with an appropriate library.

**Do not confuse PEM with confidentiality encryption:** a `PRIVATE KEY` block typically contains a private key readable right after Base64 decoding. Only an `ENCRYPTED PRIVATE KEY` block adds PKCS #8 password encryption. `PUBLIC KEY` and `CERTIFICATE` blocks are not secret data in the first place.

## 3. API Versions: Java 26 and Java 27 Do Not Use the Same Types

The PEM API has gone through multiple preview rounds. This matters because a practice lesson inside the Java 26 module targets the Java 27 preview API.

| JDK | Preview | Notable API model |
|---|---|---|
| JDK 25 | JEP 470, First Preview | Initial preview PEM API |
| JDK 26 | JEP 524, Second Preview | Marker interface `DEREncodable`; `PEM` is a record with Base64 content as `String` |
| JDK 27 | JEP 538, Third Preview | `DEREncodable` renamed to `BinaryEncodable`; `PEM` is a class, Base64 content as `byte[]`; `CryptoException` added for cryptographic processing errors |

Do not copy source using `DEREncodable` or assume `PEM.content()` returns `String` from JDK 26 into a project compiled with JDK 27. The JDK 27 API uses `BinaryEncodable`, `PEM.content()` returns `byte[]`, and new methods are marked preview for this release.

At the time of this lesson, JDK 27 has reached GA; Oracle Consolidated Release Notes list update 27.0.1.1 on 17-11-2026. Whether using JDK 27 GA or a newer update within the same major version, verify the actual vendor/build and use the exact JDK 27 preview API. Preview APIs may continue to evolve or not be retained unchanged in later releases.

## 4. Java 27 Components

### `BinaryEncodable`

`java.security.BinaryEncodable` is a preview interface marking cryptographic objects that can be converted to a standard binary representation and handled uniformly by PEM encoders/decoders. The interface is sealed; related types include `AsymmetricKey`, `KeyPair`, `PKCS8EncodedKeySpec`, `X509EncodedKeySpec`, `EncryptedPrivateKeyInfo`, `X509Certificate`, `X509CRL`, and `PEM`.

The list of subtypes is explicitly noted in the API documentation as non-exhaustive. If using `switch` on `BinaryEncodable`, always include `default` or a general `BinaryEncodable` branch; do not assume the current list will remain unchanged in future previews.

### `PEMEncoder`

`PEMEncoder.of()` creates an encoder. Two primary methods:

- `encode(BinaryEncodable)` returns PEM bytes.
- `encodeToString(BinaryEncodable)` returns PEM text.

The encoder supports common types including `X509Certificate`, `X509CRL`, `PublicKey`, `PrivateKey`, `EncryptedPrivateKeyInfo`, `KeyPair`, `X509EncodedKeySpec`, `PKCS8EncodedKeySpec`, and `PEM`. Providers may support additional types.

To encrypt a private key with a password:

```java
PEMEncoder encryptedEncoder = PEMEncoder.of().withEncryption(password);
String pem = encryptedEncoder.encodeToString(keyPair);
```

An encoder configured with `withEncryption()` accepts only `PrivateKey`, `KeyPair`, and `PKCS8EncodedKeySpec`. Do not use this same encoder to encode public keys or certificates; public objects must be encoded with a standard encoder.

`PEMEncoder` is immutable and thread-safe. `with...()` methods return a new instance.

### `PEMDecoder`

`PEMDecoder.of()` creates a decoder. It can decode from a `String` or an `InputStream`:

```java
PublicKey publicKey = PEMDecoder.of().decode(publicPem, PublicKey.class);
```

Overloads accepting `Class<S>` let you request a specific output type, avoiding unsafe casts. The decoder can be configured with:

- `withDecryption(char[])`: decrypts password-encrypted private keys; this decoder also decodes unencrypted PEM.
- `withFactoriesOf(Provider)`: uses `KeyFactory` and `CertificateFactory` from the specified provider.

The decoder is immutable and thread-safe. Decoding an `ENCRYPTED PRIVATE KEY` block without configuring `withDecryption()` produces an `EncryptedPrivateKeyInfo`, not a decrypted `PrivateKey`.

### `PEM`

`PEM` is a preview class acting as a generic container for PEM types without a corresponding Java type, or when an application wants to keep raw PEM data. Key methods:

- `type()`: the type label, e.g., `CERTIFICATE REQUEST`.
- `content()`: Base64-encoded content as `byte[]`.
- `decode()`: Base64-decodes the content into bytes.
- `leadingData()`: data appearing before the PEM header in the input, if any.
- `toString()`: constructs PEM text from type and content.

The `PEM` constructor does not verify that the type label conforms to RFC 7468 or that the content matches the type. When receiving unsupported PEM, the application must allowlist types and validate the data itself before use. When an encoder writes a `PEM` object, `leadingData()` is not re-emitted into the output; if the preamble must be preserved, manage it separately.

## 5. Setting Up a Project Using Java 27 Preview

The PEM API in JDK 27 is a preview API in `java.base`. No extra modules or external dependencies are needed, but both compiler and runtime must enable preview.

Compile:

```bash
javac --enable-preview --release 27 \
  -d out \
  src/main/java/example/PemExchange.java
```

Run:

```bash
java --enable-preview -cp out example.PemExchange
```

Compiler and runtime must use the same preview release. Do not use `--enable-preview --release 26` to compile JDK 27 source; the JDK 26 API uses `DEREncodable` and has a different `PEM` structure.

With the Maven Compiler Plugin, set `release` to `27` and enable `enablePreview`; test/runtime forks must also receive `--enable-preview`. With Gradle, add `--enable-preview` to `JavaCompile` compiler args, as well as to the JVMs running tests and the application. Do not enable preview only at compile time and forget the runtime.

## 6. Practice A — Generating a Key Pair and Exchanging PEM

We use Ed25519 for a concise sign/verify flow without choosing curve parameters manually. The goal is to verify that the key pair remains usable in JCA after going through PEM.

### Step 1: Generate a Key Pair

```java
import java.security.KeyPair;
import java.security.KeyPairGenerator;

KeyPairGenerator generator = KeyPairGenerator.getInstance("Ed25519");
KeyPair originalPair = generator.generateKeyPair();
```

The private key and public key are two distinct parts. The public key can be shared more broadly, though integrity and origin authenticity must still be protected. The private key must be kept secret.

### Step 2: Encode the Public Key and Private Key

```java
import java.security.PEMEncoder;

String publicPem = PEMEncoder.of().encodeToString(originalPair.getPublic());

// Obtain password from console/secret manager; never hard-code in source.
String encryptedPrivatePem = PEMEncoder.of()
        .withEncryption(password)
        .encodeToString(originalPair);
```

The public key is encoded with a standard encoder, producing a `PUBLIC KEY` label. The private key is encoded alongside the key pair via PKCS #8 OneAsymmetricKey and gets the `ENCRYPTED PRIVATE KEY` label when using a password-configured encoder.

`KeyPair` can include both the private key and public key in a OneAsymmetricKey structure. Thus, the decoder can return a `KeyPair` when that type is requested and the encoding contains the public key. If only PKCS #8 PrivateKeyInfo without a public key is present, requesting `KeyPair.class` is inappropriate; decode to `PrivateKey` and obtain the public key from a separately authenticated source.

### Step 3: Exchange

In the example, send `publicPem` to the party that needs to verify signatures and send `encryptedPrivatePem` over an appropriately protected channel to an environment authorized to hold the private key. The password must be distributed via an independent channel or secret manager. Do not place the password next to the private key file, log it, or commit it to a repository.

PEM does not authenticate the sender on its own. If an attacker replaces the public key with their own, the recipient could verify the attacker's signatures without noticing the key swap. Bind the public key/certificate to an identity using a certificate authority, pinning, a verified fingerprint, or a protocol trust mechanism.

## 7. Practice B — Decoding and Verifying via Signature

The complete example below encodes the public key, encrypts the private key, decodes them back, and signs/verifies data. A successful signature proves the decrypted private key corresponds to the exchanged public key.

```java
import java.io.Console;
import java.nio.charset.StandardCharsets;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.PEMDecoder;
import java.security.PEMEncoder;
import java.security.PublicKey;
import java.security.Signature;
import java.util.Arrays;

public class PemExchange {
    public static void main(String[] args) throws Exception {
        Console console = System.console();
        if (console == null) {
            throw new IllegalStateException(
                    "Run from a terminal with a console or obtain password from a secret manager");
        }

        char[] password = console.readPassword("PEM password: ");
        if (password == null || password.length == 0) {
            throw new IllegalArgumentException("Password must not be empty");
        }

        try {
            KeyPairGenerator generator = KeyPairGenerator.getInstance("Ed25519");
            KeyPair originalPair = generator.generateKeyPair();

            String publicPem = PEMEncoder.of()
                    .encodeToString(originalPair.getPublic());

            String privatePem = PEMEncoder.of()
                    .withEncryption(password)
                    .encodeToString(originalPair);

            // Receiving side: decrypt private key using securely obtained password.
            KeyPair importedPair = PEMDecoder.of()
                    .withDecryption(password)
                    .decode(privatePem, KeyPair.class);

            // Public key decoded independently from the PUBLIC KEY block.
            PublicKey importedPublic = PEMDecoder.of()
                    .decode(publicPem, PublicKey.class);

            byte[] message = "contract-id=INV-2026-001"
                    .getBytes(StandardCharsets.UTF_8);

            Signature signer = Signature.getInstance("Ed25519");
            signer.initSign(importedPair.getPrivate());
            signer.update(message);
            byte[] signatureBytes = signer.sign();

            Signature verifier = Signature.getInstance("Ed25519");
            verifier.initVerify(importedPublic);
            verifier.update(message);

            if (!verifier.verify(signatureBytes)) {
                throw new SecurityException("PEM round-trip key pair mismatch");
            }

            System.out.println("PEM round-trip and signature: PASS");
        } finally {
            // Clear application-held password copy; encoder/decoder cloned the array.
            Arrays.fill(password, '\0');
        }
    }
}
```

The example uses `System.console()` to prevent the password from echoing while typing. In a server application, retrieve the password from a secret manager or appropriate secret delivery mechanism. `withEncryption()` and `withDecryption()` clone the password array and retain copies inside the configured instances; therefore, do not keep password-configured encoders/decoders alive longer than necessary. Clearing the original array cannot guarantee immediate removal of internal copies from the heap.

If you want to decode only the private key without a key pair:

```java
PrivateKey privateKey = PEMDecoder.of()
        .withDecryption(password)
        .decode(encryptedPrivatePem, PrivateKey.class);
```

Do not decode an encrypted private key using an overload without a configured password expecting the decoder to prompt for one. For encrypted PEM, a decoder without decryption configured returns `EncryptedPrivateKeyInfo`.

## 8. Practice C — Reading an X.509 Certificate

You can generate a self-signed certificate for testing using `keytool` included with the JDK:

```bash
keytool -genkeypair \
  -alias pem-demo \
  -keyalg EC \
  -groupname secp256r1 \
  -dname "CN=PEM Demo" \
  -validity 30 \
  -storetype PKCS12 \
  -keystore demo.p12

keytool -exportcert \
  -alias pem-demo \
  -storetype PKCS12 \
  -keystore demo.p12 \
  -rfc \
  -file demo-cert.pem
```

`keytool` will prompt for a password if not passed on the command line. Do not put real passwords in shell history or process arguments.

Read the certificate in Java 27:

```java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.PEMDecoder;
import java.security.cert.X509Certificate;

String certificatePem = Files.readString(
        Path.of("demo-cert.pem"), StandardCharsets.UTF_8);

X509Certificate certificate = PEMDecoder.of()
        .decode(certificatePem, X509Certificate.class);

certificate.checkValidity();
System.out.println(certificate.getSubjectX500Principal());
```

You can re-encode the certificate:

```java
String encodedAgain = PEMEncoder.of().encodeToString(certificate);
```

### Parsing Does Not Mean Trust Verification

`PEMDecoder` constructs an `X509Certificate` from the certificate structure. That only proves the data can be parsed as a supported type. It does not automatically establish that the certificate is trusted.

Security steps must be kept distinct:

1. **Parse:** PEM syntax and DER structure are valid, producing an `X509Certificate`.
2. **Validity:** `checkValidity()` verifies the current time falls within `notBefore`/`notAfter`.
3. **Signature:** `certificate.verify(issuerPublicKey)` verifies the certificate signature using the provided issuer public key.
4. **Path validation:** verify the chain to a trust anchor using PKIX `CertPathValidator`/`TrustManagerFactory`, checking constraints, key usage, extended key usage, policies, and revocation as required.
5. **Endpoint identity:** if used for a TLS client/server, verify hostname or service identity per protocol rules.

A self-signed certificate can pass `checkValidity()` and `verify(certificate.getPublicKey())` and still not be a trust anchor. Trust a certificate only when the application's trust policy validates it.

## 9. Practice D — Handling PEM Labels Without a Corresponding Java Type

Some PEM types such as `CERTIFICATE REQUEST`, `CMS`, or `PKCS7` may not yet have a corresponding Java SE type in this API. The decoder can return a generic `PEM`:

```java
import java.security.PEM;
import java.security.PEMDecoder;

PEM rawPem = PEMDecoder.of().decode(csrText, PEM.class);

String type = rawPem.type();
byte[] base64Content = rawPem.content();
byte[] derContent = rawPem.decode();
byte[] leadingData = rawPem.leadingData();
```

`content()` returns Base64 bytes; `decode()` returns Base64-decoded bytes. `leadingData()` preserves data before the header if the decoder was asked to return `PEM.class`. For specific Java types such as `PublicKey` or `X509Certificate`, leading data is ignored.

Do not treat all generic PEM blocks identically. Check `type()` against an application allowlist before passing bytes to an appropriate parser. Do not trust self-declared labels in input; the `PEM` constructor does not verify that content actually matches the type.

If you want to preserve an unsupported block as PEM text, you can call `rawPem.toString()` or encode the `PEM` object. Note that `PEMEncoder` does not re-emit `leadingData()` into the output. If the preamble holds meaningful metadata, store it separately and validate it per application protocol.

## 10. Exchanging Multiple PEM Blocks in One File

A PEM file may contain multiple consecutive blocks, such as a leaf certificate and intermediate certificates. You can use an `InputStream` to read each block in order:

```java
try (InputStream input = Files.newInputStream(Path.of("chain.pem"))) {
    PEMDecoder decoder = PEMDecoder.of();

    X509Certificate leaf = decoder.decode(input, X509Certificate.class);
    X509Certificate intermediate = decoder.decode(input, X509Certificate.class);
}
```

Each decode call reads up to the PEM block footer. If an I/O error occurs, stream positioning may no longer be consistent; do not continue decoding from the same stream after such an error. When no blocks remain, `InputStream` overloads may throw `EOFException`.

If you need to process a file that may contain multiple block types, read sequentially as `BinaryEncodable` and branch with `instanceof`. Because `BinaryEncodable` may expand in future previews, keep a default branch:

```java
BinaryEncodable item = decoder.decode(input);

if (item instanceof X509Certificate cert) {
    // Validate certificate against trust policy.
} else if (item instanceof X509CRL crl) {
    // Check CRL against issuer and policy.
} else if (item instanceof PublicKey publicKey) {
    // Bind public key to a verified identity.
} else if (item instanceof PEM raw) {
    // Check type allowlist and pass to appropriate parser.
} else {
    throw new IllegalArgumentException(
            "Unsupported PEM object type: " + item.getClass().getName());
}
```

This illustrates the pattern; applications should clearly define block ordering, allowed types, maximum counts, and how certificates/keys are linked. Do not assume every PEM file contains only a single block.

## 11. Protecting Private Keys and Passwords

Private keys are sensitive assets. An unencrypted PEM file can be read by anyone with file access. Practices to follow:

- Prefer not exporting private keys from an HSM/KMS if the provider or device is designed to keep keys non-exportable.
- If exchange is unavoidable, encrypt the private key with a strong password and transmit the password over a separate channel.
- Never store passwords in source code, repositories, command lines, logs, tickets, or the same shared directory as the PEM file.
- Restrict file permissions and secret read access; use temporary directories with proper ACLs and delete temporary copies after use.
- Never log `ENCRYPTED PRIVATE KEY` contents, private key objects, or passwords in logs/telemetry.
- Verify the fingerprint of a public key/certificate over a trusted channel before trusting a received key.
- Maintain procedures for key rotation, revocation, backup, and recovery.

`PEMEncoder.withEncryption(password)` uses a default PBE algorithm. The `jdk.epkcs8.defaultAlgorithm` security property determines the default algorithm; exact parameters depend on the provider. Algorithm and parameter metadata are stored inside encrypted PKCS #8 so the decoder can use the embedded information to decrypt. If a different algorithm, parameter set, or provider is needed, use `EncryptedPrivateKeyInfo` encryption methods and pass that object to the encoder.

Do not assume password encryption makes private key sharing safe in every scenario. Weak passwords can be brute-forced offline if an attacker obtains the file. Use secrets with sufficient entropy and protect both the file and the password.

### Non-Exportable Keys

A private key held in an HSM or hardware-backed provider may not expose an encoding (`getEncoded()` returns `null`). In that case, it cannot be exported to PEM merely by calling the encoder. This is an intentional security boundary; do not attempt to extract private keys using reflection or internal provider access. If a partner needs to verify signatures, exporting the certificate/public key is typically sufficient; the private key stays inside the HSM.

## 12. Error Handling and Untrusted Input

| Symptom | Possible cause | Resolution |
|---|---|---|
| `IllegalArgumentException` when decoding String | Malformed PEM, no PEM block, or mismatched type/encoding | Validate format, enforce input size limits, and allowlist types |
| `IOException` when decoding InputStream | Read error or invalid PEM syntax | Close stream; do not reuse the stream after an error |
| `EOFException` | Stream ended before a PEM block/footer was found | Check for empty, truncated, or improperly framed files |
| `ClassCastException` | Requested `decode(..., Class)` with a class not matching the PEM type | Inspect label and request the proper type, or decode generically and dispatch |
| `CryptoException` | Encryption/decryption failure or wrong password | Check password, provider, and algorithm; do not log secrets |
| `IllegalArgumentException` when encoding | Object has no encoding or type is unsupported | Check `BinaryEncodable` type and key exportability |
| `IllegalArgumentException` using encrypted encoder for public key/certificate | `withEncryption()` supports only PrivateKey, KeyPair, PKCS8EncodedKeySpec | Use standard `PEMEncoder.of()` for public data |
| Decoded to `EncryptedPrivateKeyInfo` instead of PrivateKey | Decoder was not configured with `withDecryption()` | Use a password-configured decoder or handle EncryptedPrivateKeyInfo explicitly |
| Certificate parsed successfully but TLS handshake failed | Chain, hostname, EKU, validity, or trust anchor not verified | Run PKIX validation and endpoint identity checks |

PEM inputs can be very large or contain many blocks. Limit file sizes, block counts, Base64 byte counts, and processing time before decoding. Never accept PEM from untrusted requests and feed it straight into system truststores or swap production keys.

## 13. Round-Trip and Interoperability Testing

An integration test suite should verify multiple layers:

| Test | How to verify |
|---|---|
| Public key round-trip | Encode then decode to `PublicKey`; compare algorithm and encoded bytes |
| Encrypted private key round-trip | Encode `KeyPair` with password, decode back to `KeyPair` with the right password |
| Wrong password | Supply an incorrect password and verify decryption fails |
| Tampered PEM | Modify Base64 or tag/encrypted bytes and verify parser/decryption rejects it |
| Signature | Sign with decoded private key and verify with decoded public key |
| Certificate | Decode to `X509Certificate`, check validity, and validate trust chain |
| Unsupported label | Decode to `PEM`, check type, and pass only to allowlisted parsers |
| Multi-block | Read exact block count and order; handle EOF cleanly |
| Interoperability | Exchange PEM with OpenSSL or partner systems using matching PKCS #8/X.509 |

Example assertion for a public key round-trip:

```java
byte[] originalEncoded = originalPair.getPublic().getEncoded();
byte[] importedEncoded = importedPublic.getEncoded();

if (!Arrays.equals(originalEncoded, importedEncoded)) {
    throw new AssertionError("Public key bytes mismatch");
}
```

Byte equality is appropriate for canonical encodings of the same key format. For formats or providers with different but cryptographically equivalent representations, verify using actual cryptographic operations such as signatures or key agreement rather than relying solely on byte equality.

When testing interoperability, verify clearly whether the partner uses `PUBLIC KEY` (SubjectPublicKeyInfo), `PRIVATE KEY`/`ENCRYPTED PRIVATE KEY` (PKCS #8), or a legacy label like `RSA PRIVATE KEY` (PKCS #1). Do not assume all PEM parsers support the same set of labels. Prefer PKCS #8 for private keys and X.509 SubjectPublicKeyInfo for public keys when the protocol allows.

## 14. Preview Status and Compatibility

| Component | JDK 27 |
|---|---|
| JEP 538 — PEM Encodings of Cryptographic Objects | Third Preview |
| `BinaryEncodable` | Preview API, `Since: 27` |
| `PEMEncoder`, `PEMDecoder` | Preview API |
| `PEM` | Preview class; no longer a record as in JDK 26 API |
| `CryptoException` | Preview exception for cryptographic processing errors |
| Module | `java.base`, no extra module required |
| Compile/run | Requires `--enable-preview` on JDK 27 |

Preview APIs may change or be removed in future releases. Do not expose `BinaryEncodable`, `PEM`, `PEMEncoder`, or `PEMDecoder` in the public API of shared production libraries unless you accept migration costs. You can wrap them behind a stable internal application interface to limit preview dependency exposure.

If production systems cannot accept preview features, continue using stable JCA APIs (`KeyFactory`, `KeyPairGenerator`, `CertificateFactory`, `EncryptedPrivateKeyInfo`, `Base64`) or a PEM library approved by your organization. Do not enable preview across an entire runtime just to use one experimental API without evaluating other previews active in the application.

## 15. Integrated Practice Assignment

Build a `KeyExchangeTool` utility enabling a service to send public keys and certificates to a partner while storing encrypted private keys in a secret store.

**Requirements:**

1. Use JDK 27 and enable preview for both compilation and runtime.
2. Generate an Ed25519 key pair using `KeyPairGenerator`.
3. Encode the public key into a PEM block labeled `PUBLIC KEY`.
4. Encode `KeyPair` into password-encrypted PEM, producing an `ENCRYPTED PRIVATE KEY` label.
5. Decode the public key via `decode(publicPem, PublicKey.class)`.
6. Decode the private key via `withDecryption(password).decode(privatePem, KeyPair.class)`.
7. Sign a message representing a transaction and verify the signature with the decoded public key.
8. Create a test certificate using `keytool`, decode it into `X509Certificate`, and check its validity period.
9. Describe how to validate a certificate chain with PKIX; distinguish parsing a certificate from trusting a certificate.
10. Attempt decoding an unsupported PEM type with `PEM.class`, inspecting `type()`, `content()`, `decode()`, and `leadingData()`.
11. Test wrong passwords, malformed PEM, non-exportable keys, and truncated blocks.
12. Document API differences between the JDK 26 second preview and JDK 27 third preview; do not mix sources from the two releases.

**Expected Results:**

- Public key and encrypted private key round-trip successfully.
- Signatures created with the decoded private key verify under the corresponding public key.
- Passwords do not appear in source code, logs, or the same exchange package as the private key.
- Certificate parsing and validity checks succeed; trust validation is performed separately per PKIX policy.
- Unsupported PEM types are retained in the generic container and processed only after allowlist verification.
- The application compiles and runs with JDK 27 preview flags; do not assume the API is final.
- Learners can explain the `DEREncodable`/`BinaryEncodable` and `PEM` record/class differences between JDK 26 and JDK 27.

## References

- [JEP 538: PEM Encodings of Cryptographic Objects (Third Preview)](https://openjdk.org/jeps/538): scope and preview status in JDK 27.
- [PEMEncoder — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/security/PEMEncoder.html): supported object types, encoding, and password encryption.
- [PEMDecoder — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/security/PEMDecoder.html): typed decoding, InputStream, decryption, and provider selection.
- [PEM — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/security/PEM.html): generic PEM container, type, Base64 content, and leading data.
- [BinaryEncodable — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/security/BinaryEncodable.html): marker interface and supported cryptographic object types.
- [JCA Reference Guide — The BinaryEncodable Interface](https://docs.oracle.com/en/java/javase/27/security/java-cryptography-architecture-jca-reference-guide.html): how the PEM API works with cryptographic objects and PKCS #8/X.509.
- [JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html): JEP 538 Third Preview and JDK 27 changes.
- [JDK 27 Consolidated Release Notes](https://www.oracle.com/java/technologies/javase/27all-relnotes.html): JDK 27 GA/update releases; Oracle records 27.0.1.1 released on 17-11-2026.
- [RFC 7468: Textual Encodings of PKIX, PKCS, and CMS Structures](https://www.rfc-editor.org/rfc/rfc7468.html): textual encoding rules for PKIX, PKCS, and CMS structures.
- [RFC 5958: Asymmetric Key Packages](https://www.rfc-editor.org/rfc/rfc5958.html): OneAsymmetricKey structure used in PKCS #8 v2.0.
