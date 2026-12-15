# Signing and Verifying Documents with Ed25519 or Ed448

**Java 15+ Hands-on Exercise**: use the Java Security API (`java.security`) to generate an Ed25519/Ed448 key pair, sign the exact **bytes** of a document, store the signature, and verify that the document has not been altered. The exercise includes a standalone Java 17+ CLI program and JUnit Jupiter regression tests. The concepts apply across modern JDKs; EdDSA support was added to OpenJDK in **JDK 15 (JEP 339)**.

**Expected outcome:** you can generate keys once, sign a file with the **private** key, verify the signature with the **public** key in another process, detect mismatched files/signatures/keys, and understand the security boundaries of verification.

> **Security scope:** the example writes the private key as **unencrypted PKCS#8 DER** for convenience inside a personal test directory. In production, protect private keys with a keystore, KMS, or HSM and proper access control and rotation processes. Never commit private keys to Git, logs, CI artifacts, or send them to verifiers.

## 1. What Problem Do Digital Signatures Solve?

A digital signature is computed from the document content and the signer's **private key**. The recipient uses the corresponding **public key**, the content, and the signature to verify it.

```text
                          SIGNER
document (byte[]) ─┐
                   ├── Signature(Ed25519/Ed448) ── signature (byte[])
private key ───────┘

                         VERIFIER
received document ─┐
received signature ┼── Signature.verify(...) ── true / false
trusted public key ┘
```

A `true` result confirms that the signature is valid for the **exact byte sequence**, algorithm, and public key supplied. It does not by itself prove the legal identity of the signer: the recipient must know why the **public key can be trusted**, such as distribution over an authenticated channel, a certificate and PKI, or a key identifier pinned by policy.

Digital signatures provide verification of **integrity** and **key-bound origin**. They **do not encrypt** content: anyone holding the signed file can still read it unless it is encrypted separately. Signatures also do not inherently provide trusted timestamps, prevent replay of an old message, or replace document approval workflows.

### 1.1. EdDSA, Ed25519, and Ed448

**EdDSA** is a family of digital signature algorithms over Edwards curves, specified in [RFC 8032](https://www.rfc-editor.org/rfc/rfc8032). **Ed25519** and **Ed448** are two concrete choices. In modern Java, use these standard names directly with:

```java
KeyPairGenerator.getInstance("Ed25519");
Signature.getInstance("Ed25519");

KeyPairGenerator.getInstance("Ed448");
Signature.getInstance("Ed448");
```

| Characteristic | Ed25519 | Ed448 |
| --- | --- | --- |
| Purpose | Digital signatures | Digital signatures |
| Standard signature size | **64 bytes** | **114 bytes** |
| Raw public key size per RFC 8032 | 32 bytes | 57 bytes |
| Raw secret seed size per RFC 8032 | 32 bytes | 57 bytes |
| Approximate target security level | 128-bit | 224-bit |
| Practical choice | Often a convenient starting point for compact signatures and wide adoption | Used when policy, security target, or protocol mandates Ed448 |

The **raw key** numbers in the table are not the sizes of `*.spki`/`*.pk8` files exported by Java: those files wrap encoding structures and algorithm metadata, so they are larger. Nor should you assume Ed448 is always faster or safer in **every** system: evaluate interoperability, verifying libraries, security policy, and performance.

These are the standard **Ed25519/Ed448** signature variants. `X25519`/`X448` are **key-agreement** algorithms for a different purpose; never substitute an X25519 key for Ed25519 simply due to similar naming. `SHA256withECDSA` is a different signature family and cannot be swapped for Ed25519 while keeping existing data/formats unchanged.

### 1.2. Why Not Call `MessageDigest` Yourself Before Signing?

Normally you write:

```java
Signature signer = Signature.getInstance("Ed25519");
signer.initSign(privateKey);
signer.update(documentBytes);
byte[] signature = signer.sign();
```

**Feed the document bytes themselves** into `Signature.update(...)`. Standard Ed25519/Ed448 performs its required internal hashing. If you compute `SHA-256` first and sign the 32-byte digest, you are signing **a different message** (the digest), no longer matching the raw-document signing protocol in this example. Two parties will fail to cross-verify if one signs the document and the other signs a digest.

Prehash/context variants described in RFC 8032 are separate protocol topics. This exercise uses only the standard built-in `Ed25519` or `Ed448` calls; do not mix variants, domain separators, or encodings arbitrarily.

## 2. Java Security API Steps

The workflow always has three clear stages:

1. **Key generation:** `KeyPairGenerator.getInstance(algorithm).generateKeyPair()` returns `PrivateKey` and `PublicKey`.
2. **Signing:** `Signature.getInstance(algorithm)` -> `initSign(privateKey)` -> one or more `update(bytes)` -> `sign()`.
3. **Verification:** `Signature.getInstance(algorithm)` -> `initVerify(publicKey)` -> `update` with the **exact signed data** -> `verify(signatureBytes)`.

`Signature` is stateful. Avoid sharing one instance across concurrent threads or multiple documents without proper re-initialization. To keep code easy to reason about, the example creates a fresh `Signature` per sign/verify call.

### 2.1. Sign Bytes, Not Visual Rendering

Examples of two texts that look identical yet differ in bytes:

- `"A\nB\n"` uses LF, whereas `"A\r\nB\r\n"` uses CRLF.
- Unicode can be represented as different code-point sequences that render similarly.
- Adding spaces, a BOM, changing encoding, re-saving a PDF, or updating metadata all alter bytes.

**A signature becomes invalid after any byte change**, even if the visual display appears unchanged. Agree explicitly whether you sign raw file bytes, a canonical representation, or a deterministic serialization. This exercise signs **raw file bytes as-is** so no implicit normalization occurs.

If a product requires signatures to remain valid after JSON keys are reordered or line endings change, define a canonicalization standard and test that standard explicitly. Never call `trim()`, `replace()`, or parse-and-reserialize inside the verification path to "fix" data.

### 2.2. Key Encoding When Saving and Loading

Java typically provides:

- `privateKey.getEncoded()`: **PKCS#8 DER** bytes, when the provider allows private-key export.
- `publicKey.getEncoded()`: **X.509 SubjectPublicKeyInfo DER (SPKI)** bytes—not a full X.509 certificate.
- `new PKCS8EncodedKeySpec(bytes)` and `new X509EncodedKeySpec(bytes)` to reconstruct keys via `KeyFactory.getInstance("Ed25519")` or `"Ed448"`.

A public SPKI file **does not confirm who owns the key**; an independent mechanism must distribute and bind the key to an identity. Do not mix PKCS#8 with PEM files, SSH public keys, or raw seed blobs. If importing/exporting PEM, Base64-encode the exact DER object with the exact PEM headers agreed upon by both sides.

## 3. Complete Exercise: `SignedFiles.java`

The program below uses standard JDK 17+ APIs with no external libraries and supports four operations:

- `keygen <algorithm> <private.pk8> <public.spki>`: generates a key pair for reuse across runs.
- `sign <algorithm> <private.pk8> <document> <signature.bin>`: signs document bytes using the saved private key.
- `verify <algorithm> <public.spki> <document> <signature.bin>`: verifies using the public key, printing `VALID` or `INVALID`.
- Accepts only `Ed25519` or `Ed448` so learners do not accidentally pick the wrong algorithm family.

Save as **`SignedFiles.java`**:

```java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.security.GeneralSecurityException;
import java.security.KeyFactory;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.PrivateKey;
import java.security.PublicKey;
import java.security.Signature;
import java.security.SignatureException;
import java.security.spec.PKCS8EncodedKeySpec;
import java.security.spec.X509EncodedKeySpec;

public final class SignedFiles {
    private static final int BUFFER_SIZE = 8192;

    private SignedFiles() {
    }

    private static String checkedAlgorithm(String name) {
        if (!"Ed25519".equals(name) && !"Ed448".equals(name)) {
            throw new IllegalArgumentException(
                    "Algorithm must be Ed25519 or Ed448");
        }
        return name;
    }

    private static void requireCount(String[] args, int count) {
        if (args.length != count) {
            throw new IllegalArgumentException(
                    "Usage: keygen ALG PRIVATE PUBLIC | "
                    + "sign ALG PRIVATE DOCUMENT SIGNATURE | "
                    + "verify ALG PUBLIC DOCUMENT SIGNATURE");
        }
    }

    private static void feedFile(Signature engine, Path file)
            throws IOException, SignatureException {
        try (InputStream input = Files.newInputStream(file)) {
            byte[] buffer = new byte[BUFFER_SIZE];
            int count;
            while ((count = input.read(buffer)) != -1) {
                if (count > 0) {
                    engine.update(buffer, 0, count);
                }
            }
        }
    }

    static byte[] signFile(String algorithm, PrivateKey privateKey,
                           Path document)
            throws IOException, GeneralSecurityException {
        Signature signer = Signature.getInstance(checkedAlgorithm(algorithm));
        signer.initSign(privateKey);
        feedFile(signer, document);
        return signer.sign();
    }

    static boolean verifyFile(String algorithm, PublicKey publicKey,
                              Path document, byte[] signatureBytes)
            throws IOException, GeneralSecurityException {
        Signature verifier =
                Signature.getInstance(checkedAlgorithm(algorithm));
        verifier.initVerify(publicKey);
        feedFile(verifier, document);
        return verifier.verify(signatureBytes);
    }

    private static PrivateKey readPrivate(String algorithm, Path file)
            throws IOException, GeneralSecurityException {
        byte[] encoded = Files.readAllBytes(file);
        return KeyFactory.getInstance(algorithm)
                .generatePrivate(new PKCS8EncodedKeySpec(encoded));
    }

    private static PublicKey readPublic(String algorithm, Path file)
            throws IOException, GeneralSecurityException {
        byte[] encoded = Files.readAllBytes(file);
        return KeyFactory.getInstance(algorithm)
                .generatePublic(new X509EncodedKeySpec(encoded));
    }

    public static void main(String[] args) throws Exception {
        if (args.length < 2) {
            requireCount(args, 4);
        }

        String operation = args[0];
        String algorithm = checkedAlgorithm(args[1]);

        switch (operation) {
            case "keygen" -> {
                requireCount(args, 4);
                KeyPair pair = KeyPairGenerator.getInstance(algorithm)
                                              .generateKeyPair();

                // Demo directory only: unencrypted PKCS#8.
                Files.write(Path.of(args[2]), pair.getPrivate().getEncoded(),
                            StandardOpenOption.CREATE_NEW,
                            StandardOpenOption.WRITE);
                Files.write(Path.of(args[3]), pair.getPublic().getEncoded(),
                            StandardOpenOption.CREATE_NEW,
                            StandardOpenOption.WRITE);
                System.out.println("KEYGEN " + algorithm);
            }
            case "sign" -> {
                requireCount(args, 5);
                PrivateKey privateKey =
                        readPrivate(algorithm, Path.of(args[2]));
                byte[] signed = signFile(algorithm, privateKey,
                                         Path.of(args[3]));
                Files.write(Path.of(args[4]), signed,
                            StandardOpenOption.CREATE_NEW,
                            StandardOpenOption.WRITE);
                System.out.println("SIGNED " + algorithm + " "
                                   + signed.length + " bytes");
            }
            case "verify" -> {
                requireCount(args, 5);
                PublicKey publicKey =
                        readPublic(algorithm, Path.of(args[2]));
                byte[] signed = Files.readAllBytes(Path.of(args[4]));

                boolean valid;
                try {
                    valid = verifyFile(algorithm, publicKey,
                                       Path.of(args[3]), signed);
                } catch (SignatureException invalidEncoding) {
                    valid = false;
                }

                System.out.println(valid ? "VALID" : "INVALID");
                if (!valid) {
                    System.exit(2);
                }
            }
            default -> throw new IllegalArgumentException(
                    "Unknown operation: " + operation);
        }
    }
}
```

**Structure explanation:**

- `checkedAlgorithm` explicitly enforces `Ed25519`/`Ed448`, preventing accidental use of `X25519` or algorithm mismatches between sides.
- `feedFile` reads the file in 8192-byte chunks and passes exact read counts to `Signature.update`. That avoids allocating a single `byte[]` for the whole document at the application layer. **Do not assume** every EdDSA provider uses constant RAM: some implementations buffer the message internally; measure RAM on large files with your actual JVM/provider.
- `signFile` and `verifyFile` can be called directly from unit tests without tying signing logic to console output.
- `KeyFactory` uses the matching encoding specs for the two key types; signing uses the private key and verification uses the public key.
- `Files.write(..., CREATE_NEW)` refuses to overwrite existing files. If `keygen` writes the private key and then fails writing the public key, the operation is **not transactional**: clean up partial pairs so orphaned private keys are not left behind.
- `verify` reports via stdout and **exit code**: `0` when valid; `2` when content/signature is invalid; operational errors such as missing files, bad key encoding, or unavailable algorithm/provider throw exceptions and exit abnormally. Production apps should categorize failures clearly and never log sensitive data.
- Only `SignatureException` for malformed signatures is mapped to invalid. Do not lump I/O failures or permission errors into `INVALID`, or monitoring cannot distinguish operational failures from tampered signatures.

**Key note:** `getEncoded()` works here for exportable keys from typical providers. Keys stored in an HSM, KMS, or specialized provider may **disallow private-key export** (`getEncoded()` may return `null`). With managed keys, invoke signing directly through the provider using that system's authorization flow.

## 4. Running on Java 17+

Check JDK:

```bash
java -version
javac -version
```

Compile:

```bash
javac -encoding UTF-8 SignedFiles.java
```

Create a real UTF-8 text document to sign. Example in a POSIX shell:

```bash
printf 'Contract no 42\nValue 100\n' > document.txt
```

Here we intentionally use ASCII and LF for reproducibility; on PowerShell you can create the corresponding file via UTF-8 APIs, but **never assume two tools emit identical bytes** if one inserts a BOM or swaps line endings. Because signatures depend on exact bytes, sign and verify the exact same file.

Generate a key pair:

```bash
java SignedFiles keygen Ed25519 signer.pk8 signer.spki
```

**Stdout:**

```text
KEYGEN Ed25519
```

Sign the document:

```bash
java SignedFiles sign Ed25519 signer.pk8 document.txt document.sig
```

**Stdout:**

```text
SIGNED Ed25519 64 bytes
```

Verify the signature with the **public key**:

```bash
java SignedFiles verify Ed25519 signer.spki document.txt document.sig
```

**Stdout:**

```text
VALID
```

Modify a single byte in a separate file to keep the original document intact:

```bash
printf 'Contract no 42\nValue 101\n' > changed.txt
java SignedFiles verify Ed25519 signer.spki changed.txt document.sig
```

**Stdout for failed verification:**

```text
INVALID
```

The final command exits with code `2`; in CI, shells, or scripts treat this as **signature verification failed**. Neither the signature nor the public key turns a modified file back into the original. If you edit `document.txt` in place and restore it, preserve the exact original bytes for verification to return `VALID` again.

Switch to **Ed448** using a separate set of files and updating the algorithm name in all three commands:

```bash
java SignedFiles keygen Ed448 signer448.pk8 signer448.spki
java SignedFiles sign Ed448 signer448.pk8 document.txt document448.sig
java SignedFiles verify Ed448 signer448.spki document.txt document448.sig
```

**Corresponding stdout:**

```text
KEYGEN Ed448
SIGNED Ed448 114 bytes
VALID
```

The **raw signature** sizes of 64/114 bytes match RFC 8032; DER key files do not match the sizes of raw seeds/public keys. If a stripped-down JDK omits the provider or security policy restricts the algorithm, `NoSuchAlgorithmException` may occur; verify your actual JDK distribution and providers.

### 4.1. Are EdDSA Signatures Reproducible?

For **pure** Ed25519/Ed448 per RFC 8032, the same private key and exact message produce a deterministic signature. You can re-sign the same file and compare the two signature files:

```bash
java SignedFiles sign Ed25519 signer.pk8 document.txt document2.sig
```

With the same key, file, and algorithm, `document.sig` and `document2.sig` must have **identical bytes**. Changing the output filename does not alter the signature. Determinism **does not imply** safety if the private key leaks or if signed messages lack explicit versioning/domain separation.

### 4.2. Verifying Actual Document Bytes

If an export pipeline risks altering encoding or line endings, use `MessageDigest` **to inspect file fingerprints**, separate from signing:

```java
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.util.HexFormat;

// Inside a method declaring throws Exception:
byte[] data = Files.readAllBytes(Path.of("document.txt"));
byte[] digest = MessageDigest.getInstance("SHA-256").digest(data);
System.out.println(HexFormat.of().formatHex(digest));
```

This is an **illustrative snippet inside a Java class/method**, not a standalone program. It loads the entire file into RAM, suitable for debugging small files; use a streaming digest for large files. SHA-256 here helps compare two byte versions **and does not replace Ed25519/Ed448 signatures**. A hash alone never proves who created a document.

## 5. Regression Testing with JUnit Jupiter

Tests must verify **both success and failure cases**. Important scenarios:

| Scenario | Expected Result |
| --- | --- |
| Original document + valid signature + matching public key | `verifyFile(...) == true` |
| Document modified by one byte | `false` |
| Original signature + public key from another pair, same algorithm | `false` |
| Empty file signed by the right private key | `true` |
| Re-signing identical bytes with the same Ed25519/Ed448 key | Identical signature `byte[]` |
| Public key reloaded from SPKI DER | Still verifies cleanly |
| Truncated or malformed signature | `false` or `SignatureException`; both must be treated as invalid |
| Private/public key from wrong algorithm family | Rejected when loading/initializing or signing/verifying |
| Missing file, permission failure, or unsupported provider | Surfaces operational error; never treated as successful verification |

Add the **JUnit Jupiter** dependency and JUnit Platform runner per your project setup. Example using Gradle Groovy DSL with a project-managed JUnit version:

```groovy
dependencies {
    testImplementation("org.junit.jupiter:junit-jupiter")
}

test {
    useJUnitPlatform()
}
```

If the project does not manage versions via a BOM/version catalog, choose a currently supported JUnit Jupiter version rather than omitting the version. The code below is a **JUnit test file** and will not compile with plain `javac` without JUnit on the classpath.

Save **`SignedFilesTest.java`** in the test source set, in the same package as `SignedFiles`:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.KeyFactory;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.PublicKey;
import java.security.spec.X509EncodedKeySpec;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

class SignedFilesTest {
    @TempDir
    Path tempDir;

    @ParameterizedTest
    @ValueSource(strings = {"Ed25519", "Ed448"})
    void validSignaturesAndTampering(String algorithm) throws Exception {
        Path file = tempDir.resolve(algorithm + ".txt");
        Files.writeString(file, "Contract A\nValue: 100\n",
                          StandardCharsets.UTF_8);

        KeyPair pair = KeyPairGenerator.getInstance(algorithm)
                                      .generateKeyPair();
        byte[] signature =
                SignedFiles.signFile(algorithm, pair.getPrivate(), file);

        assertEquals("Ed25519".equals(algorithm) ? 64 : 114,
                     signature.length);
        assertTrue(SignedFiles.verifyFile(
                algorithm, pair.getPublic(), file, signature));

        // Pure Ed25519/Ed448 is deterministic for the same key and bytes.
        assertArrayEquals(signature,
                SignedFiles.signFile(algorithm, pair.getPrivate(), file));

        // Another public key cannot verify the original signature.
        KeyPair other = KeyPairGenerator.getInstance(algorithm)
                                       .generateKeyPair();
        assertFalse(SignedFiles.verifyFile(
                algorithm, other.getPublic(), file, signature));

        // Reload public key from SubjectPublicKeyInfo DER.
        PublicKey decoded = KeyFactory.getInstance(algorithm)
                .generatePublic(new X509EncodedKeySpec(
                        pair.getPublic().getEncoded()));
        assertTrue(SignedFiles.verifyFile(
                algorithm, decoded, file, signature));

        // Alter content even by a single digit.
        Files.writeString(file, "Contract A\nValue: 101\n",
                          StandardCharsets.UTF_8);
        assertFalse(SignedFiles.verifyFile(
                algorithm, pair.getPublic(), file, signature));
    }

    @ParameterizedTest
    @ValueSource(strings = {"Ed25519", "Ed448"})
    void emptyDocumentCanAlsoBeSigned(String algorithm) throws Exception {
        Path file = tempDir.resolve(algorithm + "-empty.bin");
        Files.write(file, new byte[0]);

        KeyPair pair = KeyPairGenerator.getInstance(algorithm)
                                      .generateKeyPair();
        byte[] signature =
                SignedFiles.signFile(algorithm, pair.getPrivate(), file);

        assertTrue(SignedFiles.verifyFile(
                algorithm, pair.getPublic(), file, signature));
    }

    @Test
    void rejectsUnexpectedAlgorithm() {
        assertThrows(IllegalArgumentException.class,
                () -> SignedFiles.signFile("X25519", null,
                                          Path.of("not-used.txt")));
    }
}
```

Explanation of `rejectsUnexpectedAlgorithm`: `signFile()` validates the algorithm inside `Signature.getInstance(checkedAlgorithm(...))`, **before** touching the private key or file, so it reliably throws `IllegalArgumentException`. This tests the allowlist restricting algorithms to Ed25519/Ed448 without requiring a real file.

**Important test features:**

- `@TempDir` creates a temporary directory so tests stay isolated and clean up afterward.
- `@ParameterizedTest` runs identical checks for **both Ed25519 and Ed448**, avoiding testing only one algorithm while claiming support for both.
- `validSignaturesAndTampering` proves right key/content -> `true`; wrong key/tampered content -> `false`.
- The deterministic-signature check applies only to the pure variants used here; do not generalize that claim to every digital signature algorithm.
- Empty files sign validly, since EdDSA handles zero-length messages per RFC 8032.

A valuable additional test in real integration is verifying in **two separate processes** or **two services** after transmitting the public key and signature over the protocol. Calling `verifyFile()` in the same JVM primarily validates the API; integration tests verify that encoding, key distribution, metadata, and file bytes survive transport/storage intact.

## 6. Designing Signed Payloads So Two Systems Agree

Three core components must remain intact:

1. **The document or protocol-specified hash** (in this exercise, raw document bytes; do not sign a detached hash).
2. **The signature**, as a byte array; when sent over JSON, Base64-encode the **exact raw signature**, not an altered representation produced by a serializer.
3. **The algorithm and trusted public-key identifier** so the recipient knows whether to use Ed25519 or Ed448 and which key to select.

An illustrative manifest:

```json
{
  "signatureAlgorithm": "Ed25519",
  "keyId": "signing-key-v3",
  "signatureEncoding": "base64",
  "signature": "<base64-of-64-byte-signature>"
}
```

This is an **illustrative data shape**, not a real signature and not a formal signed-file specification. A production envelope may add `contentType`, `documentVersion`, `signedAt`, and verification policy. `keyId` is only for **selecting** a key from a trusted store; never accept an arbitrary public key embedded in an untrusted manifest and conclude the sender is trusted. Any metadata fields that must resist tampering must be included in the **signed data itself** per protocol specification. In this demo, only the **document bytes** are signed: modifying external metadata without altering the document will not invalidate the document signature.

### 6.1. Canonicalization When Signing JSON, XML, or PDF

- **JSON:** field order, whitespace, and Unicode representations can differ after serialization. If two systems want to sign "the same logical content", agree on a canonical JSON standard supported by both sides rather than relying on library-specific `toString()`.
- **XML:** namespaces and whitespace carry distinct semantics; apply XML signature canonicalization if required by the system.
- **PDF:** many save/metadata operations create new bytes. PDF signatures have specific byte-range and structure rules; signing the entire PDF file with `SignedFiles` **does not produce a PDF signature displayed inside PDF viewers**.

In this exercise, what gets signed is **raw file bytes**. This is a **detached signature**: `document.sig` lives outside `document.txt`. To integrate with document formats that define embedded signature specs, follow or use those specifications.

### 6.2. Public-Key Distribution and Rotation

Maintain keys in a registry with `keyId`, algorithm, status, and validity window. During key rotation, retain older public keys per policy to verify previously signed documents while disallowing new signatures from expired or compromised keys. A signature can remain **mathematically valid** even after key revocation; **acceptance** also depends on trust policy and authenticated signing time.

Never fetch a fingerprint/public key from the same untrusted source as the document and treat that as origin verification. To bind a signer to an identity, use an authenticated distribution channel or a trusted certificate infrastructure.

## 7. Common Implementation Mistakes

| Mistake | Consequence | How to Avoid |
| --- | --- | --- |
| Using private key to verify or public key to sign | API failure or invalid operation | `initSign(privateKey)`, `initVerify(publicKey)` |
| Converting LF to CRLF, adding BOM, or altering one char | Prior signature stops verifying | Sign/verify exact bytes; test encodings |
| Hashing document on signer side while verifier checks raw bytes | Two-party protocol mismatch | Agree on exact signed message bytes |
| Trusting a public key taken from the untrusted payload itself | Attacker can replace content, signature, and key | Resolve `keyId` against a trusted store |
| Confusing `Ed25519` with `X25519` | Wrong purpose and algorithm incompatibility | Use `Ed25519`/`Ed448` names for JCA signatures |
| Treating SPKI `.spki` as a certificate | No trust chain or certified identity | Distinguish public-key encoding from X.509 certificates |
| Committing unencrypted PKCS#8 private keys to Git/CI | Key compromise; anyone with key can sign | Use keystore/KMS/HSM, access control, secret scanning |
| Re-encoding raw signatures into custom format undocumented | Verifier cannot verify | Standardize Base64/DER/PEM/metadata by contract |
| Treating `verify == true` as proof of timestamp or authority | Flawed business decisions | Check key policy, key provenance, and authenticated time |
| Sharing one `Signature` instance across requests/threads | Signing/verification state corruption | Create a fresh `Signature` per operation |
| Assuming buffered `update` uses zero extra RAM | Very large files may exhaust memory in certain providers | Benchmark/monitor memory and check provider limits |
| Treating file-read exceptions as `"INVALID"` signature | Masks deployment or storage failures | Separate I/O, key errors, and invalid signatures |
| Copying preview/incubator flags from old JDK guides | Unnecessary configuration or startup failures | EdDSA JCA is standard since JDK 15; verify on target JVM |

## 8. Completion Checklist and Follow-up Exercises

- [ ] Have a JDK 17+ supporting Ed25519/Ed448 in the active provider configuration.
- [ ] Generated two **distinct** key pairs to test both matching and mismatching keys.
- [ ] Signed and verified the **exact document bytes**, including trailing newlines.
- [ ] Edited one digit or byte in a copy of the document -> verified `INVALID`.
- [ ] Ran both Ed25519 and Ed448, confirming signature lengths of 64 and 114 bytes.
- [ ] Verified in another process using the **public key restored from SPKI DER**.
- [ ] Tested an empty document and re-signing identical content, with tests guarding invariants.
- [ ] Never printed or committed private keys and never signed unauthorized data.
- [ ] Documented public-key format and trust source without equating verification with identity proof.
- [ ] For production, migrated off unencrypted PKCS#8 files to controlled key management.
- [ ] Tracked key/algorithm/provider errors and protocol versions across multi-system deployments.

**Self-directed exercise:** rename the target directory and verify from a fresh JVM process; try flipping a byte in the middle of the file, appending a trailing LF, and verifying with a public key from another key pair. Then add `keyId` lookup from a trusted store and write a test proving that when `keyId` is wrong or a key has been revoked, the system **rejects** the document even when the signature is mathematically valid.

## 9. Official Documentation and Standards

- [JEP 339 — Edwards-Curve Digital Signature Algorithm (EdDSA), JDK 15](https://openjdk.org/jeps/339).
- [RFC 8032 — Edwards-Curve Digital Signature Algorithm: Ed25519 and Ed448](https://www.rfc-editor.org/rfc/rfc8032).
- [Java SE 25 — Security Standard Algorithm Names: Ed25519, Ed448, EdDSA](https://docs.oracle.com/en/java/javase/25/docs/specs/security/standard-names.html).
- [Java SE 25 — `Signature`: initSign, update, sign, initVerify, verify](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/security/Signature.html).
- [Java SE 25 — `KeyFactory`: restoring keys from key specifications](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/security/KeyFactory.html).
- [Java SE 25 — `KeyPairGenerator` and key generation workflow](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/security/KeyPairGenerator.html).

**Core takeaway:** signing files with Ed25519/Ed448 is straightforward using Java's standard APIs. System reliability rests on preserving **exact document bytes**, safeguarding private keys, distributing the right public keys, and testing both valid and tampered cases. A valid signature is a cryptographic check; trusting the signer still requires an explicit policy.
