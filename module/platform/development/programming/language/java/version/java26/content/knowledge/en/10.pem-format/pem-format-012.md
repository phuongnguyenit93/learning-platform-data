# Closing Read/Write Resources and Avoiding Logging Private Keys

PEM is a text format containing Base64-encoded data of keys, certificates, or other cryptographic data. A PEM file may contain a public key, a public certificate, or a private key. Therefore, not all PEM content has the same sensitivity level: portions containing `PRIVATE KEY` or `ENCRYPTED PRIVATE KEY` must be protected like authentication secrets.

When handling PEM in Java, distinguish the lifecycle of I/O streams from the lifecycle of cryptographic objects. `InputStream` and `OutputStream` hold operating system resources and must be closed promptly. `PEMDecoder` and `PEMEncoder` are immutable, thread-safe configuration objects and are not closeable resources. Meanwhile, byte arrays holding encoded PEM data, passwords, and `PrivateKey` objects should be kept in the smallest possible scope; never log them.

In JDK 26, `PEMDecoder`, `PEMEncoder`, `PEM`, and `DEREncodable` belong to JEP 524 – PEM Encodings of Cryptographic Objects (Second Preview). These are preview APIs, requiring preview to be enabled when compiling and running. As of November 27, 2026, JDK 27 is GA and the API continues as a third preview under JEP 538. Do not treat a preview API as a stable contract across JDK releases.

## 1. Identifying the API and JDK Version

In JDK 26, the API resides in the `java.security` package:

| Component | Role | Needs to be closed? |
|---|---|---|
| `PEMDecoder` | Reads PEM into `PrivateKey`, `PublicKey`, `X509Certificate`, `EncryptedPrivateKeyInfo`, or `PEMRecord` | No |
| `PEMEncoder` | Converts cryptographic objects into PEM byte arrays or `String` | No |
| `InputStream` | Supplies PEM data from a file or another source | Yes, if your code owns the stream |
| `OutputStream` | Writes PEM data to a file or another destination | Yes, if your code owns the stream |
| `byte[]` from `PEMEncoder.encode()` | Buffer containing encoded PEM content | Has no `close()`; can best-effort wipe content after use |
| `char[] password` | Password used to encrypt or decrypt a private key | Has no `close()`; wipe the application-owned array after use |
| `PrivateKey` | Decrypted private key object | Not a stream; no universal memory-wipe guarantee across all providers |

Compile and run code using the preview PEM API with the exact JDK 26:

~~~powershell
javac --enable-preview --release 26 -d out src\PemResourceDemo.java
java --enable-preview -cp out PemResourceDemo
~~~

Preview must be enabled in both the compiler and runtime. Merely setting `JAVA_HOME` to JDK 26 without `--enable-preview` is not sufficient to use preview APIs.

Do not place `PEMDecoder` or `PEMEncoder` in try-with-resources. They do not implement `AutoCloseable` and do not own file descriptors. What needs to be closed is the stream the application opens for reading or writing.

## 2. Determining Who Owns the Stream

Resource closing rules depend on where the stream is created:

- If a method calls `Files.newInputStream()` or `Files.newOutputStream()` itself, that method owns the stream and must close it.
- If the caller passes in an `InputStream` or `OutputStream` managed externally, make ownership clear in the method's contract. Do not close a stream the caller still needs to use.
- If creating a wrapper stream such as `BufferedInputStream` or `BufferedOutputStream`, closing the wrapper closes the underlying stream. Avoid closing multiple times across different code paths.
- If reading PEM fails due to an I/O error, the read position of the `InputStream` may become inconsistent. Close that stream and open a new stream if retrying is needed; do not continue decoding from an indeterminate position.

`PEMDecoder.decode(InputStream)` reads up to the PEM footer or the end of the stream. This API does not manage the lifecycle of the file the application opened. Use try-with-resources around the stream:

~~~java
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.PEMDecoder;
import java.security.PublicKey;

static PublicKey readPublicKey(Path path) throws Exception {
    PEMDecoder decoder = PEMDecoder.of();

    try (InputStream input = Files.newInputStream(path)) {
        return decoder.decode(input, PublicKey.class);
    }
}
~~~

In the example, the stream is closed even if `decode` throws `IOException`, `IllegalArgumentException`, or `ClassCastException`. The decoder does not need closing and can be reused.

If a method receives the stream from the caller, do not close it yourself:

~~~java
static PublicKey decodePublicKey(InputStream input) throws IOException {
    return PEMDecoder.of().decode(input, PublicKey.class);
}
~~~

Here the caller opens and closes `input`. Document this convention clearly in the method's API docs to avoid resource leaks or accidentally closing a shared stream.

## 3. Decrypting a Private Key and Closing InputStream Properly

For private keys stored as `ENCRYPTED PRIVATE KEY`, use a decryption-configured decoder. Request the expected return type with `decode(InputStream, Class)` rather than receiving a generic `PEM` type and handling it uncontrollably.

~~~java
import java.io.InputStream;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.PEMDecoder;
import java.security.PrivateKey;
import java.util.Arrays;

static PrivateKey readEncryptedPrivateKey(
        Path pemFile,
        char[] password) throws IOException {

    try {
        PEMDecoder decoder =
                PEMDecoder.of().withDecryption(password);

        try (InputStream input = Files.newInputStream(pemFile)) {
            return decoder.decode(input, PrivateKey.class);
        }
    } finally {
        // Method takes ownership for use and clears the caller-supplied password array.
        Arrays.fill(password, '\0');
    }
}
~~~

The snippet demonstrates the following points:

1. The password is passed as `char[]` so the application can overwrite the array after use.
2. `withDecryption()` creates a new decoder configured for decryption.
3. `decode(input, PrivateKey.class)` requires the result to be `PrivateKey`.
4. try-with-resources closes the `InputStream` whether decoding succeeds or fails.
5. `finally` clears the password array the method received from the caller.

If reading an unencrypted key, use `PEMDecoder.of().decode(input, PrivateKey.class)` and omit the password configuration step. Do not require a password for an unencrypted `PRIVATE KEY` file.

Do not call `decode()` repeatedly on the same stream after a decode call encounters an I/O error. The Javadoc warns that the read position may become inconsistent. Close the stream, record the error with a safe event code, and reopen the file if the workflow allows retrying.

If the file contains multiple PEM blocks, clearly identify which block is the input to the operation. Do not use an untyped decoder and log the entire returned `PEM` object to inspect its content. In JDK 26, a PEM type not mapped to a cryptographic object may be returned as `PEMRecord`; that object can hold Base64 content of the original data.

## 4. Encoding and Writing PEM to a File

`PEMEncoder` does not write directly to an `OutputStream`. `encode()` returns `byte[]`; `encodeToString()` returns `String`. When encoding private keys, prefer `byte[]` to avoid creating an additional immutable `String` containing the entire PEM.

Example writing a password-encrypted private key:

~~~java
import java.io.OutputStream;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.security.PEMEncoder;
import java.security.PrivateKey;
import java.util.Arrays;

static void writeEncryptedPrivateKey(
        Path destination,
        PrivateKey privateKey,
        char[] password) throws IOException {

    byte[] pemBytes = null;
    boolean outputCreated = false;

    try {
        PEMEncoder encoder =
                PEMEncoder.of().withEncryption(password);

        pemBytes = encoder.encode(privateKey);

        OutputStream opened = Files.newOutputStream(
                destination,
                StandardOpenOption.CREATE_NEW,
                StandardOpenOption.WRITE);

        outputCreated = true;

        try (OutputStream output = opened) {
            output.write(pemBytes);
        }

    } catch (IOException | RuntimeException | Error failure) {
        if (outputCreated) {
            try {
                Files.deleteIfExists(destination);
            } catch (IOException cleanupFailure) {
                failure.addSuppressed(cleanupFailure);
            }
        }
        throw failure;

    } finally {
        if (pemBytes != null) {
            Arrays.fill(pemBytes, (byte) 0);
        }
        Arrays.fill(password, '\0');
    }
}
~~~

The method above takes ownership to use and clears the caller-passed password array. It also wipes the PEM byte array in `finally`, even if writing the file fails.

`CREATE_NEW` requires that the destination file does not yet exist. This prevents accidentally overwriting an active key file. If file creation fails before `OutputStream` is opened, `outputCreated` remains `false`, so the code does not mistakenly delete a pre-existing file.

In production, the directory holding keys must be protected before writing:

- On POSIX systems, restrict directory and file permissions to the service account needing the key—typically an owner-only directory and owner read/write file.
- On Windows, configure the directory ACL for only the authorized service account and administrators. New files inherit the directory's ACL; verify the effective ACL before putting it into operation.
- Do not write keys to shared temp directories, public upload folders, source-code workspaces, or log directories.
- Do not create a file with broad permissions and tighten permissions only after writing the key. Another process could read the file during that window.

`CREATE_NEW` and try-with-resources help manage files and streams. They do not automatically set secure ACLs. Access permissions must be configured on the directory or via appropriate system attributes before sensitive data appears.

If writing fails after the file was created, the code attempts to delete the incomplete file and attaches any cleanup failure as a suppressed exception. Deleting a file does not guarantee data is physically erased from SSDs, snapshots, journals, or backups. For critical keys, storage design and backup lifecycles must be controlled separately.

## 5. Do Not Confuse PEMEncoder with OutputStream

Encoding and writing are two separate operations:

~~~text
PrivateKey
    |
    v
PEMEncoder.encode(privateKey)
    |
    v
byte[] containing PEM
    |
    v
OutputStream.write(byte[])
    |
    v
Destination file
    |
    v
OutputStream.close()
~~~

`PEMEncoder` does not open files and holds no file descriptors. `OutputStream` has no awareness of whether the data it receives is a key, certificate, or plain text. Therefore:

- Close `OutputStream` to release file handles and flush data writes.
- Wipe `byte[]` if it contains a private key and is no longer needed.
- Do not try to call `close()` on `PEMEncoder`.
- Do not assume closing `OutputStream` clears `byte[]` or `PrivateKey` from the heap.
- Do not use `encodeToString(privateKey)` unless a `String` is necessary; `String` cannot be overwritten after creation.

If passing PEM to an API accepting an `OutputStream`, apply the same ownership rules. If an external API owns the stream, let the caller decide when to close it.

## 6. Passwords and Copies Inside PEMEncoder/PEMDecoder

JDK 26 specifies that `withEncryption(char[])` and `withDecryption(char[])` copy the password array and retain the copy in the configured instance. Thus, two memory regions must be distinguished:

1. The original `char[]` array supplied by the application.
2. The password copy held inside the configured `PEMEncoder` or `PEMDecoder`.

`Arrays.fill(password, '\0')` only overwrites the original array. It does not reach or clear the private copy inside the encoder or decoder.

Appropriate measures:

- Obtain passwords from a secret manager, vault, or controlled secret input source.
- Avoid hardcoding passwords in source code, config files, command-line arguments, or logs.
- Use `char[]` and clear the caller-owned array immediately once the operation finishes.
- Create encryption/decryption-configured encoders/decoders only within the narrowest necessary scope.
- Do not hold password-configured instances in singletons, static fields, caches, or long-lived services.
- Do not share a decoder holding a password among components that do not need decryption privileges.
- Do not convert `char[]` into `String` merely to pass across layers conveniently.

Example retrieving a password from a secret-providing component:

~~~java
char[] password = secretProvider.readPassword();
PrivateKey privateKey = readEncryptedPrivateKey(keyPath, password);
// readEncryptedPrivateKey has already cleared the password array before returning.
usePrivateKey(privateKey);
~~~

The password ownership contract must be clear. In the example above, `readEncryptedPrivateKey()` clears the password array in `finally`, so the caller must not assume the array still holds values after the call.

Clearing the array is only a measure to reduce the lifetime of secrets in the heap. The JVM, cryptographic providers, or APIs may make other internal copies. There is no universal guarantee that all copies of a password or private key are erased from memory immediately.

Default `PEMEncoder` and `PEMDecoder` are immutable and thread-safe, so they can be reused for data not requiring passwords. Instances created from `withEncryption()` or `withDecryption()` remain immutable, but retain a copy of the password; limit their lifetime.

## 7. Encrypting a Private Key Does Not Replace File Protection

A PEM may contain unencrypted `PRIVATE KEY` or `ENCRYPTED PRIVATE KEY`. Encrypting the key with a password helps protect data when a file is read without authorization, but the password must be managed independently.

Do not store the decryption password alongside the key file in the same directory or repository. If an attacker obtains both the file and the password, the encryption layer no longer protects the key.

For long-lived stored keys:

- Prefer a secret manager, KMS, or HSM when high protection and access control are required.
- If exporting PEM is unavoidable, use organization-approved PKCS #8 encryption, protect ACLs, and restrict read permissions.
- Check the PBE algorithm and parameters used by the provider; do not assume defaults are identical across all providers.
- Test decryption on target systems before rolling out key rotation.
- Do not place key files into Git, build artifacts, container images, installers, or unprotected backups.
- Define policies for rotation, revocation, and removing key copies from storage repositories.

In JDK 26, the default encryption algorithm of `PEMEncoder.withEncryption()` is determined by the security property `jdk.epkcs8.defaultAlgorithm`; default parameters also depend on the provider. If a different algorithm or parameters are needed, the `EncryptedPrivateKeyInfo` API offers explicit configuration for encryption. Choose according to your organization's current cryptographic policy and test provider compatibility.

If a key was generated in an HSM or a provider that prohibits key export, do not try to extract `byte[]` via `PrivateKey.getEncoded()` to create PEM. Non-exportable keys must be used directly via the provider for signing or decryption. Not every `PrivateKey` has an available encoding.

## 8. Avoiding Logging Private Keys

A private key PEM is a secret. Even a single log line accidentally containing the Base64 section or the entire PEM block can expose the key to log readers, log collectors, APM, backups, or anyone with pipeline access.

Do not log the following data:

- PEM file contents, including headers/footers and Base64.
- `byte[]` values returned from `PEMEncoder.encode()`.
- Strings returned from `PEMEncoder.encodeToString()`.
- `PrivateKey`, `KeyPair`, or objects containing keys by passing them directly to a logger.
- Results of `PrivateKey.getEncoded()` or `PKCS8EncodedKeySpec` data.
- Passwords, `char[]` arrays, or secret information used for decryption.
- `PEMRecord` or `PEM` objects if they contain key material.
- Request bodies, exception messages, or debug dumps that might contain full PEMs.
- Private key fingerprints unless there is an approved business need.

Do not rely on a provider's current `toString()` not printing key material. Object string representations can differ across providers or JDK versions. Never pass key objects to a logger even if you only intend to inspect the algorithm.

Non-secret, controlled metadata may be logged:

| Log field | Safe to log? | Condition |
|---|---|---|
| Key alias or reference ID | Yes | Not a secret value; use an approved ID |
| Operation type | Yes | E.g., `load`, `rotate`, `export`, or `decode` |
| Algorithm | Yes | E.g., `RSA` or `EC`; without key material |
| Outcome | Yes | `success` or `failure` |
| Stable error code | Yes | Must not contain PEM content or passwords |
| File path | Conditional | Avoid paths containing usernames, tenants, secrets, or unnecessary internal details |
| PEM/Base64 content | No | Can expose the private key |
| Password | No | Authentication secret |
| `PrivateKey`/`KeyPair` object | No | Do not depend on provider `toString()` |

Safe logging example:

~~~java
logger.info(
        "private-key-loaded alias={} algorithm={} result=success",
        keyAlias,
        privateKey.getAlgorithm());
~~~

Example recording an error without putting PEM data into the message:

~~~java
catch (RuntimeException failure) {
    logger.warn(
            "private-key-load-failed alias={} errorType={} eventId={}",
            keyAlias,
            failure.getClass().getSimpleName(),
            eventId);

    throw failure;
}
~~~

If the system needs stack traces for diagnostics, verify beforehand that the exception and its causes do not contain sensitive input data. Technical details can be routed to an access-controlled diagnostic channel, but never put PEMs, passwords, or key objects into messages.

Do not write:

~~~java
// Wrong: logs the entire private key.
logger.debug("Private key PEM: {}", pemString);

// Wrong: logs byte array containing PEM.
logger.debug("Encoded key: {}", Arrays.toString(pemBytes));

// Wrong: logs key object.
logger.info("Loaded private key: {}", privateKey);

// Wrong: logs password.
logger.debug("PEM password: {}", password);
~~~

Adding filters or redaction to the log pipeline does not substitute for preventing secrets from entering the logger. Do not emit logs containing secrets and rely on downstream systems to mask them.

## 9. Controlling Logs, Traces, Metrics, and Diagnostic Data

Application logs are only one of the places where sensitive data can be saved. Also inspect:

- Logging frameworks and log appenders.
- HTTP access logs and request/response body logging.
- APM agents, distributed tracing, and span attributes.
- Metric labels or tags constructed from aliases, paths, or request content.
- CI output, test reports, and snapshots.
- Heap dumps, core dumps, crash reports, and diagnostic bundles.
- Custom JFR events emitted by the application.
- Centralized logs, archives, backups, and copies in analytics systems.

Do not put passwords, PEMs, or key bytes into metric names, tags, span attributes, or custom JFR events. Do not enable request/response body logging in production environments if requests may contain keys.

JDK 27 adds JEP 536 – JFR In-Process Data Redaction, which can redact command-line arguments and initial values of environment variables/system properties in recordings. This is a useful protection layer for data recorded in those fields; it does not automatically scan and wipe PEM contents written by the application into logs, custom events, heap dumps, or strings in memory. You must still avoid putting secrets into those data paths in the first place.

## 10. Handling Errors Without Exposing Data

Errors when reading/writing PEM can arise from missing files, access permissions, truncated data, bad formatting, unexpected PEM type, wrong password, or provider lacking algorithm support.

| Symptom | Resolution |
|---|---|
| `IOException` when reading | Close stream via try-with-resources; do not continue decoding on a stream with inconsistent position |
| `IllegalArgumentException` when PEM is malformed | Log error code and source reference; do not log verbatim input file |
| `ClassCastException` due to wrong PEM type | Use `decode(InputStream, Class)` with expected type; validate data type at the control boundary |
| Decryption failure | Log event ID and error type; do not log password, PEM, or key bytes |
| `CREATE_NEW` failure | Check whether target file exists and check rotation flow; do not delete old file automatically |
| `OutputStream.close()` throws `IOException` | Treat write operation as incomplete; do not publish file as a valid key |
| Temporary file deletion fails | Record cleanup failure separately, restrict file permissions, and handle per incident procedure |
| Provider lacks encoding support | Check provider and exportability; do not attempt to force-export keys from an HSM |

When a key write fails, never treat the destination file as complete. Deployment workflows should use a temporary file in a protected directory, confirm writing succeeded, and only then move the file into its active location using a filesystem-appropriate move operation. Moving must ensure the same filesystem if atomic move is required and must handle pre-existing target files.

Do not log raw exception messages if the exception was constructed from externally supplied data. You may log the exception class, error code, event ID, and controlled alias for lookup.

## 11. Testing Resource Closing and Log Protection

Create a test suite using keys dedicated to the test environment. Never use production private keys or real passwords in test fixtures.

Tests to perform:

1. Read a valid PEM from a file via `InputStream` inside try-with-resources.
2. Read a malformed file and confirm the stream is still closed.
3. Try a wrong password on an encrypted key; confirm the error is handled without writing file contents or the password to logs.
4. Encode an encrypted private key using `PEMEncoder.encode()`, write `byte[]` to a file, and confirm `OutputStream` is closed.
5. Attempt to write to an existing file with `CREATE_NEW`; confirm code neither overwrites nor deletes the old file.
6. Simulate a write failure to confirm the incomplete file is handled and caller-owned `byte[]`/password are cleared in `finally`.
7. Check directory and file permissions with OS tools; confirm only the service account and approved roles can read the key.
8. Use a test log appender to search for sensitive strings like `BEGIN PRIVATE KEY`, `BEGIN ENCRYPTED PRIVATE KEY`, fixture Base64, and sentinel passwords.
9. Inspect APM, tracing, and CI logs to ensure no request bodies or secret attributes appear.
10. Run tests with the exact JDK 26 and `--enable-preview`; when upgrading, re-run on the target JDK and update the API accordingly.

A log check can use a dummy sentinel string in the fixture:

~~~java
String forbidden = "TEST_ONLY_PRIVATE_KEY_SENTINEL";

String capturedLogs = testLogAppender.getCapturedText();

if (capturedLogs.contains(forbidden)
        || capturedLogs.contains("BEGIN PRIVATE KEY")
        || capturedLogs.contains("BEGIN ENCRYPTED PRIVATE KEY")) {
    throw new AssertionError("Sensitive PEM data appeared in logs");
}
~~~

This is only a supplementary check. It does not prove every secret has been eliminated; inspect actual loggers, appenders, trace exporters, and storage systems.

## 12. Differences When Upgrading from JDK 26 to JDK 27

The PEM API remains preview in JDK 27, though data types and several method names changed. JDK 27 uses JEP 538 – PEM Encodings of Cryptographic Objects (Third Preview).

| Component | JDK 26 – JEP 524 | JDK 27 – JEP 538 |
|---|---|---|
| Status | Second Preview | Third Preview |
| Base interface | `DEREncodable` | `BinaryEncodable` |
| Type representing PEM not mapped to crypto object | `PEMRecord` | `PEM` |
| Decoder provider configuration | `withFactory(Provider)` | `withFactoriesOf(Provider)` |
| Decode/decryption errors | `IllegalArgumentException` and `RuntimeException` per JDK 26 API | Preview `CryptoException` for decryption errors |
| Stream read/write API | `decode(InputStream, Class)`, `encode` returning `byte[]` | Still has `decode(InputStream, Class)`, `encode` returning `byte[]` |

When upgrading:

1. Use the JDK 27 compiler and runtime with JDK 27's own preview enabled.
2. Change `DEREncodable` types to `BinaryEncodable` if source code references the interface directly.
3. Update `PEMRecord` to `PEM` when handling PEM types not mapped to cryptographic objects.
4. Change `withFactory()` to `withFactoriesOf()`.
5. Update decryption error handling for JDK 27's `CryptoException`.
6. Keep ownership principles intact: code opening streams must close them; do not try to close `PEMDecoder` or `PEMEncoder`.
7. Re-verify password handling and logging, as preview API changes do not relax secret-protection requirements.

Do not mix class files or preview APIs compiled on JDK 26 with a JDK 27 runtime. Recompile and retest on the exact target JDK. If you need the PEM API in a product requiring long-term compatibility, consider deferring the dependency until the API becomes official or isolating it behind an internal adapter with upgrade tests.

## 13. Comprehensive Practice Exercise

Perform on JDK 26 with preview enabled:

1. Generate a test private key and export it as encrypted PEM using `PEMEncoder.withEncryption()`.
2. Use `Files.newOutputStream()` with try-with-resources to write the PEM `byte[]` to a file inside a protected directory.
3. Clear the PEM `byte[]` and caller-owned password after writing.
4. Read the file back using `PEMDecoder.withDecryption()` and `Files.newInputStream()` in try-with-resources.
5. Compare the algorithm and corresponding public key to verify the key pair decrypted properly. Do not print the private key or PEM data to the console.
6. Test with a malformed file, wrong password, and unreadable file. Confirm the stream is always closed.
7. Test with an existing destination file and a mid-write failure. Confirm the old file is not overwritten and the incomplete file is not used.
8. Enable debug-level logging in tests. Confirm logs contain only alias, algorithm, event ID, and outcome.
9. Inspect log appenders, traces, metrics, and test reports to ensure no PEM body, Base64, password, or private key object appears.
10. Re-run the steps on JDK 27 after migrating the API to JEP 538 Third Preview.

**Completion criteria:** distinguish closeable resources from non-closeable objects; close streams where owned; handle errors without reusing streams in an indeterminate position; best-effort clear caller-owned buffers/passwords; understand password copies inside encoders/decoders; write keys with proper ACLs; design logs containing only safe metadata; identify PEM preview changes between JDK 26 and JDK 27.

## 14. Official References

- [JEP 524: PEM Encodings of Cryptographic Objects (Second Preview)](https://openjdk.org/jeps/524) — PEM API scope in JDK 26.
- [Java 26 PEMDecoder API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/security/PEMDecoder.html) — decoding from `String`/`InputStream`, target type selection, and decryption configuration.
- [Java 26 PEMEncoder API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/security/PEMEncoder.html) — encoding to `byte[]`/`String` and password-based private key encryption.
- [Java 26 JCA Reference Guide – PEM Transport Format](https://docs.oracle.com/en/java/javase/26/security/java-cryptography-architecture-jca-reference-guide.html) — using `PEMDecoder`, `PEMEncoder`, `EncryptedPrivateKeyInfo`, and `PEM`.
- [Java 26 AutoCloseable API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/AutoCloseable.html) — rules for closing resources with try-with-resources.
- [RFC 7468: Textual Encodings of PKIX, PKCS, and CMS Structures](https://www.rfc-editor.org/rfc/rfc7468.html) — PEM text structure and cryptographic data labels.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html) — data to exclude from logs, including encryption keys and authentication secrets.
- [JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html) — confirms PEM API is Third Preview under JEP 538 and related changes.
- [Java 27 PEMDecoder API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/security/PEMDecoder.html) — `BinaryEncodable`, `PEM`, `withFactoriesOf()`, and `CryptoException`.

The documentation of the exact JDK is the authoritative source for determining preview APIs and exceptions. Even as the PEM API evolves across releases, stream ownership and the rule against logging private keys remain mandatory requirements in every version.
