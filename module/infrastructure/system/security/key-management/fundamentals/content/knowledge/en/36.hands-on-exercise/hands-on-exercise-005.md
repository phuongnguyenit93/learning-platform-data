# Reading Keys from a KeyStore

In this hands-on exercise, you will create a PKCS12 keystore dedicated to the lab, load the store using the Java `KeyStore` API, retrieve a private key by alias, and use that key to sign a message. Then, the program uses the public key in the accompanying certificate to verify the signature. Through the exercise, you will understand how Java links the KeyStore file, password, alias, key entry, and certificate in a practical key-usage flow.

This lesson belongs to the `SECURITY_KEY_MANAGEMENT_FUNDAMENTALS` module, focusing on the cryptographic key lifecycle from generation, provisioning, and storage to usage, rotation, revocation, and recovery. In production applications, reading a key from a `KeyStore` is only one step: storage location, filesystem permissions, password source, principal permissions, and auditing must all be controlled.

## 1. Exercise Objectives

After this lesson, you will be able to:

- Explain the roles of `KeyStore`, alias, `PrivateKeyEntry`, and certificate.
- Create a PKCS12 file for testing using `keytool`.
- Load a `KeyStore` using the Java API with a securely entered password.
- Retrieve a `PrivateKey` by alias and validate the entry type.
- Read the certificate/public key associated with the private key.
- Use the private key to sign and the public key to verify data.
- Handle wrong password, non-existent alias, or non-key entry cases.
- Explain the differences between a file-backed `KeyStore` and a `KeyStore` provided by an HSM/PKCS#11.

## 2. Environment Setup

You need:

- JDK 17 or higher.
- `java`, `javac`, and `keytool` commands in `PATH`.
- An interactive terminal to enter passwords without echoing characters.
- A dedicated directory for exercise files.

Check the tools:

~~~bash
java -version
javac -version
keytool -help
~~~

Create a new directory, for example `keystore-read-lab`, and open a terminal in that directory. Do not use production `KeyStore` files or real passwords in this exercise.

## 3. Understanding KeyStore Structure

`java.security.KeyStore` is Java's API for accessing a repository of keys and certificates. A `KeyStore` can be implemented by various providers and storage types.

| Concept | Meaning |
|---|---|
| KeyStore | Object representing a key/certificate repository |
| Type | Storage format or mechanism, e.g., PKCS12, JKS, PKCS11 |
| Provider | Implementation providing the `KeyStore` service |
| Alias | Name used to reference an entry in the store |
| PrivateKeyEntry | Private key accompanied by a certificate chain |
| SecretKeyEntry | Symmetric key entry |
| TrustedCertificateEntry | Trusted certificate containing no private key |
| Store password | Password used when loading/storing the repository per provider semantics |
| Key password | Password used to access a key entry if the provider/format supports separating it |

An alias can point to different entry types. Therefore, do not assume `getKey()` always returns a `PrivateKey`. It may return a `SecretKey`, or `null` if the alias does not contain a key entry.

In this lab, we use PKCS12 containing a `PrivateKeyEntry`. `keytool` generates an RSA key pair and a self-signed certificate; Java reads the private key by alias and then uses the public key in the certificate to verify the signature.

## 4. Creating a PKCS12 KeyStore with keytool

Run the following command in the terminal:

~~~bash
keytool -genkeypair -alias app-signing -keyalg RSA -keysize 3072 -sigalg SHA256withRSA -validity 365 -dname "CN=KeyStore Lab" -storetype PKCS12 -keystore app-keys.p12
~~~

`keytool` will prompt you to enter and confirm a password for the keystore. When asked for a separate password for the alias `app-signing`, press Enter to use the same password as the keystore. This aligns with common JDK PKCS12 compatibility behavior.

The command creates:

- An RSA private key and public key.
- A self-signed certificate containing the public key.
- An entry with alias `app-signing`.
- A PKCS12 file named `app-keys.p12`.

The self-signed certificate is for lab use only. Successful signature verification proves that the private key and public key match; it does not prove that the certificate is trusted by a CA or suitable for identity authentication in production.

## 5. Inspecting KeyStore Contents with keytool

List entries:

~~~bash
keytool -list -v -keystore app-keys.p12 -storetype PKCS12
~~~

Enter the password you created. Verify the output shows:

- Alias `app-signing`.
- Entry type `PrivateKeyEntry`.
- Certificate chain length greater than 0.
- Public key algorithm is `RSA`.
- Certificate has subject `CN=KeyStore Lab`.

Do not share `app-keys.p12` or the password. This file contains the lab's private key; keep it in a dedicated directory and delete it when finished.

## 6. Writing the Java Program to Read a Key from KeyStore

Create the file `KeyStoreReadLab.java`:

~~~java
import java.io.Console;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.Key;
import java.security.KeyStore;
import java.security.PrivateKey;
import java.security.Signature;
import java.security.cert.Certificate;
import java.security.cert.X509Certificate;
import java.util.Arrays;

public final class KeyStoreReadLab {
    private KeyStoreReadLab() {
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 2) {
            System.err.println(
                    "Usage: java KeyStoreReadLab <keystore-file> <alias>");
            System.exit(2);
        }

        Console console = System.console();
        if (console == null) {
            throw new IllegalStateException(
                    "Run this lab from an interactive terminal");
        }

        char[] password = console.readPassword("Keystore password: ");
        if (password == null) {
            throw new IllegalStateException("No password was provided");
        }

        byte[] message =
                "Read a key from Java KeyStore".getBytes(StandardCharsets.UTF_8);
        byte[] signatureBytes = null;

        try {
            Path keyStorePath = Path.of(args[0]);
            String alias = args[1];

            KeyStore keyStore = KeyStore.getInstance("PKCS12");
            try (InputStream input = Files.newInputStream(keyStorePath)) {
                keyStore.load(input, password);
            }

            if (!keyStore.containsAlias(alias)) {
                throw new IllegalArgumentException(
                        "Alias does not exist: " + alias);
            }

            if (!keyStore.isKeyEntry(alias)) {
                throw new IllegalArgumentException(
                        "Alias does not contain a key entry: " + alias);
            }

            Key key = keyStore.getKey(alias, password);
            if (!(key instanceof PrivateKey privateKey)) {
                throw new IllegalStateException(
                        "Expected a PrivateKey entry, got: "
                                + (key == null ? "null" : key.getClass().getName()));
            }

            Certificate certificate = keyStore.getCertificate(alias);
            if (!(certificate instanceof X509Certificate x509Certificate)) {
                throw new IllegalStateException(
                        "Expected an X.509 certificate for alias: " + alias);
            }

            System.out.println("KeyStore type: " + keyStore.getType());
            System.out.println("Alias: " + alias);
            System.out.println("Entry type: PrivateKeyEntry");
            System.out.println("Private key algorithm: "
                    + privateKey.getAlgorithm());
            System.out.println("Certificate subject: "
                    + x509Certificate.getSubjectX500Principal());
            System.out.println("Certificate valid until: "
                    + x509Certificate.getNotAfter());

            Signature signer = Signature.getInstance("SHA256withRSA");
            signer.initSign(privateKey);
            signer.update(message);
            signatureBytes = signer.sign();

            Signature verifier = Signature.getInstance("SHA256withRSA");
            verifier.initVerify(x509Certificate.getPublicKey());
            verifier.update(message);

            if (!verifier.verify(signatureBytes)) {
                throw new SecurityException("Signature verification failed");
            }

            System.out.println("Sign and verify: PASS");
        } finally {
            Arrays.fill(password, '\0');
            Arrays.fill(message, (byte) 0);
            if (signatureBytes != null) {
                Arrays.fill(signatureBytes, (byte) 0);
            }
        }
    }
}
~~~

The program does not call `privateKey.getEncoded()` and does not print key bytes. It uses the private key directly via `Signature.initSign()`, then retrieves the public key from the certificate to verify. This is also an approach that works with non-exportable private keys, provided the provider supports signing operations with that key object.

The password is entered via `Console.readPassword()` so it is not displayed while typing. If `System.console()` returns `null`, run the program from an interactive terminal rather than an IDE environment that does not provide a console. Do not replace this by hardcoding the password or passing the password on the command line.

## 7. Compiling and Running the Program

~~~bash
javac KeyStoreReadLab.java
java KeyStoreReadLab app-keys.p12 app-signing
~~~

Enter the password used when creating the PKCS12 store. Expected output looks like:

~~~text
Keystore type: PKCS12
Alias: app-signing
Entry type: PrivateKeyEntry
Private key algorithm: RSA
Certificate subject: CN=KeyStore Lab
Certificate valid until: ...
Sign and verify: PASS
~~~

The certificate expiration date depends on when it was created. The output lines do not contain the private key or password.

## 8. Understanding the Key-Reading Flow

~~~mermaid
flowchart TD
    A[Receive path and alias] --> B[Read password securely]
    B --> C[KeyStore.getInstance PKCS12]
    C --> D[load file with password]
    D --> E{Alias exists?}
    E -->|No| X[Reject]
    E -->|Yes| F{Is key entry?}
    F -->|No| X
    F -->|Yes| G[getKey alias password]
    G --> H{PrivateKey?}
    H -->|No| X
    H -->|Yes| I[getCertificate alias]
    I --> J[Sign with private key]
    J --> K[Verify with public key]
    K --> L[Result]
~~~

Steps to remember:

1. `KeyStore.getInstance("PKCS12")` selects the implementation by type.
2. `load()` opens the store and verifies its contents with the password per PKCS12/provider mechanics.
3. `containsAlias()` confirms the alias exists.
4. `isKeyEntry()` confirms the entry is a key entry.
5. `getKey()` retrieves the key object by alias and key password.
6. `getCertificate()` retrieves the certificate associated with the private key.
7. `Signature` uses the key object without needing to export key material into a byte array.

In real-world applications, the certificate chain and trust must be verified according to a dedicated PKI policy. This lab only checks the mathematical relationship between the private key and public key.

## 9. Distinguishing PrivateKeyEntry and SecretKeyEntry

`getKey(alias, password)` returns a `Key`. Further handling depends on the entry type:

~~~java
Key key = keyStore.getKey(alias, password);

if (key instanceof PrivateKey privateKey) {
    // Use privateKey for Sign, Decrypt, or KeyAgreement per policy.
} else if (key instanceof javax.crypto.SecretKey secretKey) {
    // Use secretKey for appropriate Encrypt/Decrypt, MAC, or key derivation.
} else {
    throw new IllegalStateException("Unsupported key type");
}
~~~

| Entry | Contents | Accompanying certificate | Usage examples |
|---|---|---|---|
| `PrivateKeyEntry` | Private key and certificate chain | Yes | Digital signing or asymmetric decryption |
| `SecretKeyEntry` | Symmetric key | Optional / not present in entry model | AES, HMAC |
| `TrustedCertificateEntry` | Trusted certificate | The entry itself is a certificate | Verifying certificate chains or TLS trust |

For a `SecretKeyEntry`, do not call `getCertificate()` to look for a corresponding certificate. When using PKCS12 for secret keys, support and entry protection depend on the JDK/provider; compatibility with the target environment must be verified.

## 10. Testing Errors and Negative Cases

Try each scenario in the lab directory:

| Test | How to execute | Expected result |
|---|---|---|
| Correct alias | Run with `app-signing` | Retrieves `PrivateKey` and succeeds at sign-verify |
| Non-existent alias | Run with `missing-alias` | Reports alias does not exist |
| Wrong store password | Enter a different password | Load fails |
| Wrong key password | Use a store with a separate entry password if supported by provider | Fails to retrieve key entry |
| Certificate-only alias | Create/import a trusted certificate entry and try reading as a key | Rejected because it is not a key entry |
| Non-existent file | Pass an invalid path | Reports I/O error |
| Corrupted file | Use a truncated/modified test copy | Load fails or reports integrity/format error |

Do not modify the original file when testing tampering. Do not assert the exact full exception message because it may vary between JDKs and providers; check the error type or failure result according to the API contract.

## 11. KeyStore on an HSM via PKCS#11

The PKCS12 file in this lab stores key entries in a password-protected file. With an HSM, Java can access key objects through a PKCS#11 provider and `KeyStore` type `PKCS11`, depending on the provider and configuration.

A PKCS#11 flow might look like:

~~~java
// Pseudocode: requires configuring the PKCS#11 provider per HSM documentation.
KeyStore tokenKeyStore = KeyStore.getInstance("PKCS11", pkcs11Provider);
tokenKeyStore.load(null, tokenPin);

Key tokenKey = tokenKeyStore.getKey("signing-key", tokenPin);
~~~

This is pseudocode and cannot run without configuring the provider, native PKCS#11 library, slot/partition, and token. With an HSM, `load(null, pin)` and authentication behavior depend on the implementation. Do not assume a PIN always behaves like a PKCS12 password or that all HSMs log in the same way.

Private keys may be non-exportable. That does not prevent the application from using the key object to sign if the HSM/provider supports it. There is no need to call `getEncoded()` to prove a successful read; perform an authorized operation such as signing and check audit/device evidence.

## 12. Protecting the KeyStore After Reading

Being able to read a key does not mean the key can be left uncontrolled in the application:

- Do not hardcode the store password or key password in source code.
- Do not pass passwords on the command line or write them into shell history.
- Restrict filesystem permissions on the PKCS12 file and its parent directory.
- Do not place `KeyStore` files into source control, public images, or unprotected artifacts.
- Do not log passwords, private keys, secret keys, or the output of `getEncoded()`.
- Keep key usage lifetime in memory as short as necessary.
- Separate key-reading permissions from permissions to change policy, export, or destroy keys.
- Maintain backup/recovery, rotation, and revocation procedures in case password/key exposure is suspected.
- Monitor audit events for loading, signing, and sensitive key operations.

Clearing the `char[]` password after use is best effort. Java does not guarantee that every copy in the heap or inside the provider is zeroized immediately. Avoid creating unnecessary extra copies and use an appropriate secret-management mechanism in production.

## 13. Extension Exercises

### Exercise A — Read Certificate Without Retrieving Private Key

- Use `getCertificate(alias)` to retrieve the certificate.
- Print subject, issuer, serial number, and validity period.
- Explain why the certificate/public key can be public while the private key must be protected.
- Try `getCertificateChain(alias)` and observe the chain length.

### Exercise B — Distinguish Alias and Entry Type

- Use a non-existent alias and observe `containsAlias()`.
- Create a trusted certificate entry in a test store.
- Compare `isKeyEntry()` and `isCertificateEntry()`.
- Explain why not every alias can be treated as a private key.

### Exercise C — Test Wrong Password

- Run the program with a wrong password.
- Record the exception type without recording the password.
- Explain the difference between a keystore load failure and a key entry retrieval failure.

### Exercise D — Verify Signature

- Modify one byte of `message` before the verify step.
- Confirm that the signature is no longer valid.
- Explain the role of the public key in signature verification.

### Exercise E — Read a SecretKeyEntry

- Create a test store and symmetric key entry using a supported API/provider.
- Retrieve the key using `getKey(alias, password)`.
- Verify that the object is a `SecretKey`.
- Use the key in AES-GCM with a new nonce.
- Do not print or save key bytes.

## 14. Self-Check Questions

1. What type of implementation does `KeyStore.getInstance("PKCS12")` select?
2. What is an alias used for?
3. How does `PrivateKeyEntry` differ from `TrustedCertificateEntry`?
4. Why must `isKeyEntry()` be checked before handling a key?
5. What key types can `getKey()` return?
6. Why does the lab use the certificate to obtain the public key for signature verification?
7. Does a successful signature verification prove the certificate is trusted by a CA?
8. Why should passwords not be passed via the command line?
9. How does a PKCS12 file differ from a PKCS11 `KeyStore` on an HSM?
10. Why can a non-exportable private key still be used for signing?

## 15. Completion Criteria

- [ ] Able to create a PKCS12 file using `keytool`.
- [ ] Confirmed that alias `app-signing` is a `PrivateKeyEntry`.
- [ ] Compiled and ran `KeyStoreReadLab`.
- [ ] Entered the password via terminal without echoing.
- [ ] Read the private key and certificate by alias.
- [ ] Signed and verified the message successfully.
- [ ] Tested a non-existent alias and a wrong password.
- [ ] Able to explain `PrivateKeyEntry`, `SecretKeyEntry`, and `TrustedCertificateEntry`.
- [ ] Did not print, log, or commit key material/passwords.
- [ ] Deleted the test `KeyStore` file after completion if no longer needed.

## 16. Applying to Real-World Systems

In production, the choice of `KeyStore` depends on the key protection model:

- PKCS12 is suitable for file-backed keystores needing interoperability, but the file and password must be protected separately.
- JKS is a legacy format; retain it only when compatibility with existing systems is required.
- PKCS11 can connect Java with an HSM/token, where key objects are protected by the device.
- A KMS is suitable when centralized key management, per-principal policies, versioning, and auditing are needed.

Applications should obtain the key reference/alias from controlled configuration, use workload identity or an appropriate authentication mechanism to access storage, and perform only authorized operations. When a key is rotated, versions must be managed to read old data; when a key is revoked, permissions and trust state must be updated; when destroyed, it must be verified that backups/archives no longer depend on it.

The exercise is complete when you can load a `KeyStore`, retrieve the right key type by alias, and perform a cryptographic operation without exposing key material. This provides the foundation for practicing KMS/HSM, access management, and rotation in subsequent lessons.
