# Password-Protected Private Keys and Sensitive Data Management

When storing or exchanging a private key in PEM format, use the **PKCS #8 EncryptedPrivateKeyInfo** structure with the `ENCRYPTED PRIVATE KEY` label. Java provides `PEMEncoder` and `PEMDecoder` to encode/decode PEM; `EncryptedPrivateKeyInfo` handles protecting the private key using Password-Based Encryption (PBE). A password is used to derive an encryption key; the PEM data carries the algorithm and parameters needed for subsequent decryption.

PEM is merely a Base64 text format with headers/footers. Base64 does not encrypt or protect secrets. A file labeled `PRIVATE KEY` still contains an unencrypted private key even though the content looks like hard-to-read characters. A password-protected file must carry the `ENCRYPTED PRIVATE KEY` label, and the application must actually perform PBE before saving.

**API status as of 27-11-2026:** Java 26 provides the PEM API in Second Preview (JEP 524); Java 27 continues Third Preview (JEP 538). Therefore, the Java 27 examples in this lesson require `--enable-preview` at both compile and run time. JEP 542 has finalized bringing the PEM API to official API status in the JDK 28 branch; JDK 28 Early Access documentation lists these classes as final, though JDK 28 is not yet GA and its currently announced target date is 09-03-2027. When running in production, use a released JDK and re-verify the documentation for the exact build. [JEP 538 — Java 27](https://openjdk.org/jeps/538) · [JEP 542 — Java 28](https://openjdk.org/jeps/542) · [Java 27 `PEMEncoder`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/security/PEMEncoder.html) · [JDK 28 Early Access `PEMDecoder`](https://cr.openjdk.org/~djelinski/quic-tls/java.base/java/security/PEMDecoder.html) · [JDK Release Schedule](https://ops.java/releases/?lang=en).

## 1. Distinguishing PEM, PKCS #8, and Password Encryption

PEM and PKCS #8 solve two different problems:

- **PEM (Privacy-Enhanced Mail)** is the textual representation layer: header, Base64 content, and footer. The format is specified in RFC 7468; the inner binary structures typically follow PKCS #8, X.509, or related standards.
- **PKCS #8** describes the binary structure for storing private keys. A `PrivateKey` is usually encoded as `PrivateKeyInfo`/`OneAsymmetricKey`; the password-protected form is `EncryptedPrivateKeyInfo`.
- **PBE (Password-Based Encryption)** uses a password to derive an encryption key, then encrypts the private key data. The parameters required for decryption are stored in the `EncryptedPrivateKeyInfo` structure.

Two common PEM label pairs are `BEGIN PRIVATE KEY`/`END PRIVATE KEY` and `BEGIN ENCRYPTED PRIVATE KEY`/`END ENCRYPTED PRIVATE KEY`. The `BEGIN`/`END` part with hyphens forms the PEM text boundary; the Base64 content in between is the encrypted or unencrypted binary representation depending on the structure.

| PEM label | Content | Protected by password confidentiality? |
|---|---|---|
| `PRIVATE KEY` | Unencrypted PKCS #8 private key. | No. Base64 only changes how bytes are represented. |
| `ENCRYPTED PRIVATE KEY` | PKCS #8 `EncryptedPrivateKeyInfo`, containing algorithm and encrypted data. | Yes, if the structure was actually generated with PBE and a sufficiently strong password. |
| `PUBLIC KEY` | SubjectPublicKeyInfo public key. | Does not need encryption for confidentiality; public keys are meant to be shared. |
| `CERTIFICATE` | X.509 certificate. | Certificates are usually public; integrity protection and trust chain validation are separate concerns. |

Do not infer protection level from `.pem` or `.key` extensions or from the fact that content is Base64-encoded. Inspect the header/footer and actual structure. For private keys needing password-protected storage, prefer PKCS #8 `ENCRYPTED PRIVATE KEY` and verify that it can be decrypted with a tested recovery workflow.

## 2. How Does PBE Work?

PBE converts a memorable password into a binary key for an encryption algorithm. Depending on the algorithm and provider, the process may use:

1. **Password:** secret supplied by the operator or a secret manager.
2. **Salt:** random data used during key derivation; prevents the same password from always producing the same key and reduces the effectiveness of precomputed lookup tables.
3. **KDF/work factor:** key derivation function and difficulty parameter, such as iteration count or computational cost required by the algorithm.
4. **Cipher and parameters:** data encryption algorithm, IV/nonce, or related parameters per specification.
5. **Encrypted data:** bytes of the private key structure after encryption.

`EncryptedPrivateKeyInfo` stores `AlgorithmIdentifier` alongside `encryptedData`. The algorithm parameters portion carries the information needed to decrypt, such as salt and iteration count for applicable PBE algorithms. Therefore, when decrypting, the application does not generate a new salt; it reads back the algorithm and parameters packaged inside the file.

```text
Password
   |
   v
PBE / key derivation <---- salt + KDF parameters
   |
   v
Encryption key
   |
   v
Encrypt PKCS #8 private key
   |
   v
EncryptedPrivateKeyInfo
   |-- AlgorithmIdentifier + parameters
   |-- encryptedData
   v
PEM armor: BEGIN/END ENCRYPTED PRIVATE KEY + Base64
```

An encrypted file can be stolen and subjected to offline password-guessing attacks. Thus, protection quality depends on the password, KDF/work factor, algorithm, provider, and file management together. A short or easily guessed passphrase does not become strong just because it is placed in an `ENCRYPTED PRIVATE KEY` file.

## 3. Java APIs Used in Java 27

The relevant classes reside in the `java.base` module; no module needs to be added with `--add-modules`.

| API | Role |
|---|---|
| `PEMEncoder` | Converts encodable objects into PEM text or byte arrays. |
| `PEMDecoder` | Reads PEM and reconstructs the corresponding Java object. |
| `EncryptedPrivateKeyInfo` | Represents an encrypted PKCS #8 structure; supports encrypting/decrypting a private key or key pair using a password or decryption key. |
| `BinaryEncodable` | Preview interface enabling key/certificate objects to convert to/from binary representations. |
| `CryptoException` | Preview runtime exception signaling errors in cryptographic encryption/decryption operations of the new API. |

Commonly used methods:

- `PEMEncoder.of()` creates the default encoder.
- `PEMEncoder.withEncryption(char[])` returns a new encoder configured to encrypt a private key, `KeyPair`, or `PKCS8EncodedKeySpec` with a password and the default algorithm.
- `PEMDecoder.of()` creates the default decoder.
- `PEMDecoder.withDecryption(char[])` returns a new decoder capable of decrypting password-protected private keys. This decoder can still read unencrypted PEMs.
- `PEMDecoder.decode(data, PrivateKey.class)` or `decode(data, KeyPair.class)` requests a specific result type, avoiding unchecked casting.
- `EncryptedPrivateKeyInfo.encrypt(...)` constructs the encrypted structure directly; fuller overloads allow specifying the PBE algorithm, parameters, and provider.
- `EncryptedPrivateKeyInfo.getKey(password)` or `getKeyPair(password)` decrypts the content with a password.

When a decoder is not configured for decryption, a PEM labeled `ENCRYPTED PRIVATE KEY` is returned as `EncryptedPrivateKeyInfo`. This is a useful option when you need to inspect the algorithm and parameters first before decrypting. When the decoder is configured with `withDecryption`, it can return `PrivateKey` directly, or `KeyPair` if the content contains both public and private key data.

### API Changes Across Releases

Do not copy examples from older previews verbatim:

| Release | JEP / status | Things to know |
|---|---|---|
| Java 25 | JEP 470 — First preview. | Had `DEREncodable`, `PEMEncoder`, `PEMDecoder`, and `PEMRecord`. |
| Java 26 | JEP 524 — Second Preview. | Renamed `PEMRecord` to `PEM`; added support for encoding/decoding `KeyPair` and `PKCS8EncodedKeySpec`. Interface still named `DEREncodable`. |
| Java 27 | JEP 538 — Third Preview. | `DEREncodable` renamed to `BinaryEncodable`; `PEM` became a class; `withFactory` renamed to `withFactoriesOf`; added `CryptoException` for cryptographic processing errors. |
| JDK 28 Early Access | JEP 542 — Official API, `Since: 28`. | API no longer requires preview flags in builds integrating JEP 542; JDK 28 is still not GA as of this lesson's update. |

Examples in this lesson use Java 27 Third Preview signatures, which also match the API finalized in JDK 28. If building with JDK 26, open the Java 26 Javadoc and adjust to `DEREncodable` and that release's preview signatures. [Java 26 Preview API List](https://docs.oracle.com/en/java/javase/26/docs/api/preview-list.html) · [Java 27 Preview API List](https://docs.oracle.com/en/java/javase/27/docs/api/preview-list.html) · [Java 27 `BinaryEncodable`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/security/BinaryEncodable.html).

## 4. Encrypting a KeyPair into `ENCRYPTED PRIVATE KEY`

The following example generates an EC key pair, reads a passphrase directly from the console, encrypts the key pair with PBE, and writes the PEM byte array to a new file. Do not place passwords in source code, command-line arguments, or logs.

```java
import java.io.Console;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.PEMEncoder;
import java.security.spec.ECGenParameterSpec;
import java.util.Arrays;
import javax.crypto.EncryptedPrivateKeyInfo;

public class WriteEncryptedPemKey {
    public static void main(String[] args) throws Exception {
        Console console = System.console();
        if (console == null) {
            throw new IllegalStateException(
                    "Run from a terminal that provides a Console"
            );
        }

        KeyPairGenerator generator = KeyPairGenerator.getInstance("EC");
        generator.initialize(new ECGenParameterSpec("secp256r1"));
        KeyPair keyPair = generator.generateKeyPair();

        char[] password = console.readPassword("Passphrase for private key: ");
        if (password == null) {
            throw new IllegalArgumentException("A passphrase is required");
        }

        byte[] pemBytes = null;
        try {
            if (password.length == 0) {
                throw new IllegalArgumentException("A non-empty passphrase is required");
            }

            // Create EncryptedPrivateKeyInfo using the JDK/provider's default PBE.
            EncryptedPrivateKeyInfo encrypted =
                    EncryptedPrivateKeyInfo.encrypt(keyPair, password);

            // Inspect the actual algorithm and parameters chosen.
            System.out.println("PBE algorithm: " + encrypted.getAlgName());
            System.out.println("PBE parameters: " + encrypted.getAlgParameters());

            // PEMEncoder wraps EncryptedPrivateKeyInfo as ENCRYPTED PRIVATE KEY.
            pemBytes = PEMEncoder.of().encode(encrypted);

            Path output = Path.of("service-private-key.pem");
            Files.write(
                    output,
                    pemBytes,
                    StandardOpenOption.CREATE_NEW,
                    StandardOpenOption.WRITE
            );
            System.out.println("Encrypted private key written to " + output);
        } finally {
            // Clear the application-owned password and temporary PEM buffer in RAM.
            Arrays.fill(password, '\0');
            if (pemBytes != null) {
                Arrays.fill(pemBytes, (byte) 0);
            }
        }
    }
}
```

`EncryptedPrivateKeyInfo.encrypt(KeyPair, char[])` supports `KeyPair` and produces a PKCS #8 v2.0 `OneAsymmetricKey` structure, which can carry both the private key and public key. When `PEMEncoder` encodes an `EncryptedPrivateKeyInfo` object, the generated label is `ENCRYPTED PRIVATE KEY`.

`CREATE_NEW` keeps the example from accidentally overwriting an existing key file. In real systems, the destination directory and file must have restricted access permissions; on Linux it can be created with `rw-------` permissions, while Windows requires an ACL granting access only to the service account and required administrator groups. Apply file permissions before secret data is written, and also protect backup directories and deployment copies.

### Shorter Approach Using `PEMEncoder.withEncryption`

If you only need the default algorithm, `PEMEncoder` can perform both encryption and PEM encoding:

```java
byte[] pemBytes = PEMEncoder.of()
        .withEncryption(password)
        .encode(keyPair);
```

An encryption-configured encoder only accepts `PrivateKey`, `KeyPair`, and `PKCS8EncodedKeySpec`. Calling it with a certificate or another object throws `IllegalArgumentException`. The two-step approach via `EncryptedPrivateKeyInfo` is more useful when you need to inspect the algorithm/parameters or explicitly choose the PBE provider.

## 5. Reading and Decrypting a Private Key with a Password

There are two ways to read an `ENCRYPTED PRIVATE KEY` file.

### Approach A: Configure the decoder to decrypt directly

```java
import java.io.Console;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.KeyPair;
import java.security.PEMDecoder;
import java.util.Arrays;

public class ReadEncryptedPemKey {
    public static void main(String[] args) throws Exception {
        Console console = System.console();
        if (console == null) {
            throw new IllegalStateException("A terminal Console is required");
        }

        char[] password = console.readPassword("Private key passphrase: ");
        if (password == null) {
            throw new IllegalArgumentException("Passphrase was not supplied");
        }

        try {
            try (InputStream input = Files.newInputStream(
                    Path.of("service-private-key.pem"))) {

                KeyPair keyPair = PEMDecoder.of()
                        .withDecryption(password)
                        .decode(input, KeyPair.class);

                // Use keyPair for the needed task; do not log or output the private key.
                System.out.println("Loaded key algorithm: "
                        + keyPair.getPrivate().getAlgorithm());
            }
        } finally {
            Arrays.fill(password, '\0');
        }
    }
}
```

`decode(input, KeyPair.class)` requires the content to have both a public key and a private key. If the file contains only a private key, request `PrivateKey.class`. Using the overload taking `Class` enables the compiler and API to check the result type and avoid invalid casts.

### Approach B: Read `EncryptedPrivateKeyInfo` then decrypt

This approach separates reading PEM from using the password:

```java
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.PrivateKey;
import java.security.PEMDecoder;
import javax.crypto.EncryptedPrivateKeyInfo;

static PrivateKey readPrivateKey(Path path, char[] password) throws Exception {
    EncryptedPrivateKeyInfo encrypted;
    try (InputStream input = Files.newInputStream(path)) {
        encrypted = PEMDecoder.of().decode(
                input,
                EncryptedPrivateKeyInfo.class
        );
    }

    System.out.println("PBE algorithm: " + encrypted.getAlgName());
    System.out.println("PBE parameters: " + encrypted.getAlgParameters());

    return encrypted.getKey(password);
}
```

Here `PEMDecoder.of()` does not receive a password, so it returns `EncryptedPrivateKeyInfo` without decrypting the private key yet. Only after inspecting the algorithm and parameters does `getKey(password)` decrypt the content. If the structure contains the public key as well, use `getKeyPair(password)` to obtain `KeyPair`.

Do not write the decrypted private key to an unencrypted temporary file. If you only need to sign or decrypt data, use `PrivateKey` directly in that operation and drop the reference as soon as possible.

## 6. Choosing the PBE Algorithm and Checking Parameters

When using `PEMEncoder.withEncryption(char[])` or `EncryptedPrivateKeyInfo.encrypt(BinaryEncodable, char[])`, the JDK selects the default PBE algorithm according to the security property `jdk.epkcs8.defaultAlgorithm`. Specific default parameters are determined by the provider. Default values may vary by JDK or provider; do not hard-code the assumption that every machine uses the same algorithm.

The JCA Reference Guide shows how to inspect this:

```java
EncryptedPrivateKeyInfo encrypted =
        EncryptedPrivateKeyInfo.encrypt(privateKey, password);

String algorithm = encrypted.getAlgName();
AlgorithmParameters parameters = encrypted.getAlgParameters();

System.out.println("Algorithm: " + algorithm);
System.out.println("Parameters: " + parameters);
```

For systems with specific compliance requirements, clearly determine:

- PBE algorithm and cipher supported by the provider, such as a PBE combination using HMAC-SHA-256 and AES.
- Randomly generated salt, never manually reused across key files.
- Work factor/iteration count suited to the system's security policy and performance.
- The provider in use and runtime cryptographic policy.
- Compatibility with tools that need to read the key file, such as OpenSSL or another key management system.

If you need to specify the algorithm and parameters yourself, use the overload:

```java
EncryptedPrivateKeyInfo encrypted = EncryptedPrivateKeyInfo.encrypt(
        privateKey,
        password,
        "PBEWithHmacSHA256AndAES_256",
        pbeParameterSpec,
        provider
);
```

`pbeParameterSpec` and `provider` must be compatible with the chosen algorithm. The snippet above only illustrates the call shape; do not copy an arbitrary `PBEParameterSpec` or set a low iteration count yourself. Use parameters approved by the security/provider team, check the provider documentation, and verify decryption on the target runtime. If `params` is `null`, the provider may apply its default parameters.

Algorithm parameters are stored alongside `EncryptedPrivateKeyInfo`. Consequently, changing the value of `jdk.epkcs8.defaultAlgorithm` in a future JDK does not by itself make previously created files undecryptable; the file holds the required algorithm identifier and parameters. Even so, the future runtime must still support that corresponding algorithm/provider. When choosing an algorithm, prefer a current one accepted by your organization with a long-term support roadmap.

## 7. Managing Passwords and Sensitive Data in Memory

Both passwords and private keys are sensitive data. Control them from collection, passing to APIs, storage, through the end of the operation.

### Prefer `char[]` Over `String`

`String` is immutable; the application cannot actively overwrite its contents after use. `char[]` allows clearing the application-owned data:

```java
char[] password = console.readPassword("Passphrase: ");
try {
    // Pass password to cryptographic API.
} finally {
    Arrays.fill(password, '\0');
}
```

Do not convert a password into a `String` merely for convenient string concatenation, logging, or storing in configuration. Do not put passwords in exception messages, log statements, telemetry, crash reports, command-line arguments, or source control. For applications without a `Console`, retrieve secrets from a secret manager or controlled secret-provisioning mechanism of the deployment platform.

### Notes on Password Copying by the API

The Java 27 Javadoc states that `withEncryption(char[])` and `withDecryption(char[])` copy the password array and store the copy in the new instance. Calling `Arrays.fill(password, '\0')` only clears the original array held by the application; it does not clear the internal copy inside the encoder/decoder. These classes are immutable and thread-safe, but do not provide an API to deterministically wipe the internal password.

Therefore:

- Keep password-configured encoders/decoders in the shortest possible scope.
- Do not store a configured `PEMEncoder.withEncryption(password)` or `PEMDecoder.withDecryption(password)` in a singleton, static field, or long-lived cache.
- Clear the original password array in `finally`.
- If you want to avoid retaining a password inside a codec instance, you can use `EncryptedPrivateKeyInfo.encrypt(...)` or `getKey(...)` with `char[]` for a single operation; these methods also copy the array before use, but do not create a long-lived configured decoder/encoder.
- Do not claim that clearing `char[]` guarantees all copies have disappeared from the heap; providers, the runtime, or libraries may create other temporary copies.

A safer lifecycle example:

```java
char[] password = console.readPassword("Passphrase: ");
try {
    EncryptedPrivateKeyInfo encrypted =
            EncryptedPrivateKeyInfo.encrypt(keyPair, password);
    byte[] pem = PEMEncoder.of().encode(encrypted);
    try {
        Files.write(
                target,
                pem,
                StandardOpenOption.CREATE_NEW,
                StandardOpenOption.WRITE
        );
    } finally {
        Arrays.fill(pem, (byte) 0);
    }
} finally {
    Arrays.fill(password, '\0');
}
```

### Do Not Keep Plaintext Private Keys Around Long

After decryption, `PrivateKey` is an object capable of signing or decrypting. The fact that the file on disk is encrypted does not make the private key object on the heap automatically encrypted. Therefore:

- Only decrypt when about to perform an operation requiring the private key.
- Do not call `getEncoded()` and store the plaintext byte array unless specifically required.
- Do not write `PrivateKey`, `KeyPair`, PEM content, or passwords to logs.
- Minimize the number of copies and reference scope of the private key; avoid putting it into long-lived caches unless necessary.
- Do not assume garbage collection will erase sensitive data immediately or wipe all copies from the heap.

## 8. Storage, Distribution, Backup, and Rotation

Password-encrypting a file solves only part of key management. The file, password, copies, and key lifecycle must all be protected.

| Asset | How to manage |
|---|---|
| `ENCRYPTED PRIVATE KEY` file | Store in a permission-restricted directory; do not commit to Git, public packages, or container images. |
| Passphrase | Store separately in a secret manager or protected secret-provisioning mechanism; do not store in the same directory as the PEM file. |
| Backups | Encrypt and enforce access controls equivalent to the primary copy; test restoration periodically. |
| Public key/certificate | Can be distributed more broadly, though origin, certificate chain, validity, and revocation status still need verification. |
| Decrypted private key | Keep only in the process and for the required duration; do not write to plaintext temp files. |

If a passphrase is compromised, assume every PEM copy using that passphrase could be decrypted. Maintain a rotation procedure: generate a new key pair, update certificates or public keys on dependent systems, switch services to the new key, revoke or disable the old key when appropriate, and govern old backups according to retention policies.

If the passphrase is lost, `ENCRYPTED PRIVATE KEY` data may be unrecoverable. There is no Java API that can bypass a valid password to recover a private key. Therefore, test backups and recovery workflows before moving keys into production.

### When Should You Use a Keystore or HSM Instead of PEM?

PEM is suitable for exchange, bootstrapping, tool integration, and controlled file storage. If an application needs to manage key lifecycles, aliases, certificate chains, and platform-level protection, consider `KeyStore` with a modern type such as `PKCS12`. If the private key must never be exported from a device, use an HSM, smart card, or PKCS#11 provider; in that case, PEM export may be unavailable and you should not attempt to export the key externally.

Password-encrypting PEM does not replace an HSM/KMS, OS access permissions, auditing, rotation, or operator authorization policies.

## 9. Common Decryption Errors

| Symptom | Common cause | Resolution |
|---|---|---|
| `CryptoException` when decrypting | Wrong password, corrupted encrypted data, or provider cannot perform the cryptographic operation. | Verify the provided secret, inspect the file and provider; do not log the password. |
| `IllegalArgumentException` when decoding | Malformed PEM syntax, missing PEM block, or unsupported PEM type. | Check headers/footers, Base64, and use the proper `decode(..., Class)` overload. |
| `ClassCastException` | PEM type does not match requested class. | Request the right `PrivateKey.class`, `KeyPair.class`, or `EncryptedPrivateKeyInfo.class`. |
| Received `EncryptedPrivateKeyInfo` instead of `PrivateKey` | Decoder was not configured for decryption. | Call `withDecryption(password)` or call `getKey(password)` on `EncryptedPrivateKeyInfo`. |
| Cannot read `KeyPair` | Encrypted content has only a private key, no public key. | Use `PrivateKey.class` or generate PEM from `KeyPair` if both are needed. |
| Unsupported PBE algorithm | Provider/runtime lacks the algorithm recorded in `AlgorithmIdentifier`. | Check provider, algorithm name, and runtime crypto policy; do not swap parameters randomly. |
| File read as text but cannot be decrypted | PEM is just Base64; label might be unencrypted `PRIVATE KEY` or a different format. | Check the PEM label and inner structure type. |
| Password cleared yet still inside codec | `withEncryption`/`withDecryption` retains a copy of password in the instance. | Use short-lived instances; do not keep configured codecs in singletons/caches. |

When a decoder reads from an `InputStream`, if an I/O error or syntax error occurs, the stream position may become inconsistent. Do not continue decoding multiple blocks on the same stream after an error has occurred; open a new stream or handle each block with clear boundaries.

## 10. JDK Compatibility and Enabling Preview

The PEM API is preview in Java 26 and Java 27. The examples use Java 27 Third Preview signatures:

```bash
# Compile with JDK 27
javac --release 27 --enable-preview -d out src/WriteEncryptedPemKey.java

# Run with JDK 27
java --enable-preview -cp out WriteEncryptedPemKey
```

Preview must be enabled in both the compiler and runtime. Class files using preview are tied to the compiled release; do not take Java 27 preview class files and run them on JDK 28. Recompile using the target JDK.

JDK 28 Early Access includes JEP 542 making the PEM API official, and its Javadocs have `Since: 28` without preview labels. With a JDK 28 EA build integrating JEP 542, code can compile/run without `--enable-preview`. However, JDK 28 is not yet GA as of this lesson's update; do not treat Early Access as a supported production runtime. Once JDK 28 is released, use JDK 28 GA and the corresponding Javadoc to confirm the final contract.

`--add-modules` is not required because the classes belong to `java.base`. For modular applications, the module descriptor does not need `requires` for `java.base` since it is the foundational module read by default.

## 11. Checklist Before Putting Keys into Production

- [ ] Confirmed the PEM label is `ENCRYPTED PRIVATE KEY` and the content is PKCS #8 EncryptedPrivateKeyInfo.
- [ ] Understood that Base64/PEM does not encrypt data on its own.
- [ ] Used an organization-approved PBE algorithm/provider and checked `getAlgName()` as well as `getAlgParameters()`.
- [ ] Used a high-entropy passphrase; accounted for offline password-guessing attacks if the file is stolen.
- [ ] Obtained the password from Console or a secret manager; not hard-coded, not passed via command line, not logged.
- [ ] Used `char[]` and cleared the application-owned array in `finally`.
- [ ] Understood that `withEncryption`/`withDecryption` clone and retain the password inside the instance; configured codecs exist only in short scopes.
- [ ] Restricted read permissions on PEM files, backups, and key directories.
- [ ] Tested decryption using the exact JDK/provider that will be used in production.
- [ ] Tested wrong-password handling, corrupted files, and backup restoration workflows.
- [ ] Did not write plaintext private keys into logs, temporary files, or long-lived caches.
- [ ] Established procedures for rotation, revocation, and handling compromised or lost passwords.
- [ ] Considered PKCS12 keystore, KMS, or HSM if lifecycle management or non-exportable keys are needed.
- [ ] Confirmed preview/final status and recompiled with the exact target JDK release.

## Official References

- [JEP 538: PEM Encodings of Cryptographic Objects (Third Preview)](https://openjdk.org/jeps/538)
- [JEP 542: PEM Encodings of Cryptographic Objects (Java 28)](https://openjdk.org/jeps/542)
- [Java SE 27 — `PEMEncoder`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/security/PEMEncoder.html)
- [Java SE 27 — `PEMDecoder`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/security/PEMDecoder.html)
- [Java SE 27 — `EncryptedPrivateKeyInfo`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/javax/crypto/EncryptedPrivateKeyInfo.html)
- [Java SE 27 — `BinaryEncodable`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/security/BinaryEncodable.html)
- [Java Cryptography Architecture Reference Guide — PEM and EncryptedPrivateKeyInfo](https://docs.oracle.com/en/java/javase/27/security/java-cryptography-architecture-jca-reference-guide.html)
- [Java SE 26 — JDK 26 Significant Changes](https://docs.oracle.com/en/java/javase/26/migrate/significant-changes-jdk-26-release.html)
- [Java SE 27 — JDK 27 Significant Changes](https://docs.oracle.com/en/java/javase/27/migrate/significant-changes-jdk-27-release.html)
- [RFC 7468: Textual Encodings of PKIX, PKCS, and CMS Structures](https://www.rfc-editor.org/rfc/rfc7468)
- [RFC 5958: Asymmetric Key Packages](https://www.rfc-editor.org/rfc/rfc5958)
- [JDK Releases and Support Timeline](https://ops.java/releases/?lang=en)

*Content updated: 27-11-2026. API examples use Java 27 Third Preview; JDK 28 Early Access has integrated JEP 542 as an official API but is not yet GA. Verify the deployed JDK/provider and cryptographic policies before storing or distributing private keys.*
