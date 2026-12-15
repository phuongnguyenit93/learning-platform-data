# JKS

JKS (Java KeyStore) is Java's traditional keystore format used to store private keys along with their corresponding certificate chains and trusted certificates. Java applications can load this store to authenticate servers, provide TLS identities, or perform cryptographic operations requiring a private key.

In the `SECURITY_KEY_MANAGEMENT_FUNDAMENTALS` module, JKS serves as a concrete example of how keys are stored and authorized for use in applications. A keystore packages key entries and certificate entries by alias, but its security still depends on passwords, file access permissions, secret distribution, the provider, and operational processes. JKS does not replace a KMS/HSM or key lifecycle management processes.

## 1. What is JKS?

JKS is a `KeyStore` type provided by Java through a provider. A JKS file can contain entries identified by aliases. Java applications use the `java.security.KeyStore` API or the `keytool` utility to create, read, list, import, export, and update entries.

JKS is a proprietary format originating from the Java ecosystem. Starting with JDK 9, the default format for `keytool` and `KeyStore.getDefaultType()` switched to PKCS12 per JEP 229. JKS remains supported for backward compatibility with legacy systems, but when working with JKS files, explicitly specify `-storetype JKS` in `keytool` or `KeyStore.getInstance("JKS")` in Java. Do not infer the format solely from the `.jks` extension; inspect the store type with an appropriate tool.

JKS is a storage format. It is not an encryption algorithm, a TLS protocol, or a centralized key management service. The file can be copied like a regular file, so protecting the file and its passwords is part of the security design.

## 2. Entry types in JKS

JKS is typically used with two primary entry types:

| Entry type | Contents | Purpose |
|---|---|---|
| `PrivateKeyEntry` | Private key and certificate chain containing the corresponding public key | Provides identity for a TLS server, TLS client, or digital signing operations |
| `TrustedCertificateEntry` | A certificate marked as trusted by the application | Serves as a trust anchor or trusted certificate in a trust store per application policy |

A `PrivateKeyEntry` typically holds the server's private key and a certificate chain from the leaf certificate to intermediate CAs. The private key is not sent to peers; the application uses it during TLS or signing. The certificate chain provides public data for peers to build a trust path.

A `TrustedCertificateEntry` contains only a public certificate. For example, a trust store may contain an internal root CA or a partner certificate approved by the organization. Importing a certificate into a trust store represents a trust decision by the application; do not import a certificate merely because a connection is reporting an error.

Java's standard JKS implementation does not support storing `SecretKeyEntry`. If you need to store symmetric secret keys, choose a format/provider that explicitly supports that entry type, such as PKCS12 in modern Java versions or a dedicated key management solution. JCEKS was historically used for secret keys in older Java ecosystems, but it should not be chosen by default for new designs if PKCS12 or a KMS is more suitable.

## 3. Aliases and certificate chains

An alias is the name identifying an entry in the store. An alias is neither an authenticated identity nor a secret. A store might contain aliases such as `tls-server`, `internal-root-ca`, `partner-api`, or `signing-key`.

For a `PrivateKeyEntry`, the certificate chain should begin with the leaf certificate containing the public key corresponding to the private key. Subsequent intermediate CA certificates help the recipient build a path to a trust anchor. The root certificate generally does not need to be included in the chain sent by a server in TLS; the client must possess the trust anchor via an independently managed trust store.

For a `TrustedCertificateEntry`, the entry contains only a single certificate marked as trusted. The application must determine whether that certificate is used as a trust anchor or fed into a verification workflow under its own policy. Adding an arbitrary certificate to a trust store can significantly expand the trust boundary.

## 4. Passwords and protection mechanisms in JKS

JKS commonly uses two types of passwords:

- **Store password (`storepass`):** used when loading or saving the store and verifying the store's integrity according to the format mechanism.
- **Key password (`keypass`):** used to protect or access the private key of a specific key entry.

In `keytool`, the store password and private key password can be set separately. This helps separate permission to open the store from permission to use a private key, although if the same password is used for both, that separation benefit is lost. `TrustedCertificateEntry` has no private key and thus requires no separate key password.

In Sun/Oracle's traditional JKS implementation, store integrity relies on a password check using SHA-1; private keys are protected by a legacy PBE mechanism, typically `PBEWithMD5AndTripleDES`. These are historical implementation details and should not be viewed as modern cryptographic protection choices. Public certificates in the store are not encrypted for confidentiality. Therefore, a store password does not turn a JKS file into a secure vault against all forms of unauthorized access.

Weak passwords, passwords written in source code, appearing in command-line arguments, or shared across environments can drastically reduce protection. Anyone with file read access and the appropriate password can extract the private key. Strong passwords must be used, distributed via a secret manager or controlled secret mechanism, file read permissions must be restricted, and access must be logged.

Changing the store password or key password does not generate a new key pair and does not replace key rotation when a key is compromised. If a private key has been compromised, you must generate a new key, issue a new certificate, and revoke the old certificate according to PKI procedures.

## 5. Creating and inspecting JKS with keytool

`keytool` is bundled with the JDK and supports managing keystores and certificates. The following examples omit options that pass passwords directly so the tool can prompt interactively. In automated environments, retrieve secrets from an appropriate secret management mechanism and avoid recording them in shell history or CI logs.

### Generating a key pair and JKS

The following command generates an RSA key pair and a `PrivateKeyEntry` with alias `tls-server`:

```bash
keytool -genkeypair \
  -alias tls-server \
  -keyalg RSA \
  -keysize 3072 \
  -sigalg SHA256withRSA \
  -validity 365 \
  -dname "CN=service.example.internal" \
  -keystore app.jks \
  -storetype JKS
```

This is a key generation example for environments suited to RSA. Algorithms, key sizes, signatures, and validity periods must follow the organization's current cryptographic policy. In production environments, server hostnames should be represented in the Subject Alternative Name (SAN) as required by clients; do not rely solely on the Common Name shown in the abbreviated example.

### Listing and viewing entry details

```bash
keytool -list \
  -keystore app.jks \
  -storetype JKS

keytool -list -v \
  -alias tls-server \
  -keystore app.jks \
  -storetype JKS
```

The `-list -v` mode displays entry type, subject, issuer, validity, fingerprints, and chain information. Verify the fingerprint of a received certificate via a trusted channel before deciding to trust or deploy it.

### Generating a CSR and importing a CA-signed certificate

After generating a key pair, you can create a Certificate Signing Request (CSR):

```bash
keytool -certreq \
  -alias tls-server \
  -file server.csr \
  -ext SAN=dns:service.example.internal \
  -keystore app.jks \
  -storetype JKS
```

Submit the CSR through an approved certificate issuance workflow. When receiving the certificate reply containing the leaf certificate and required intermediates, import the reply into the exact alias of the key entry:

```bash
keytool -importcert \
  -alias tls-server \
  -file server-chain.pem \
  -keystore app.jks \
  -storetype JKS
```

`keytool` matches the public key in the certificate against the corresponding private key in the entry. If the certificate does not match the key pair or the chain cannot be built as configured, the operation may fail. Never import a certificate reply from an unknown origin.

### Importing a CA certificate into a trust store

To create a trust store containing a verified internal root CA:

```bash
keytool -importcert \
  -alias internal-root-ca \
  -file internal-root-ca.pem \
  -keystore truststore.jks \
  -storetype JKS
```

Before accepting the trust confirmation prompt, verify the fingerprint and certificate distribution source. A certificate imported under a new alias becomes a `TrustedCertificateEntry`.

### Exporting a public certificate and deleting an entry

```bash
keytool -exportcert -rfc \
  -alias tls-server \
  -file tls-server.pem \
  -keystore app.jks \
  -storetype JKS

keytool -delete \
  -alias old-partner-ca \
  -keystore truststore.jks \
  -storetype JKS
```

`-exportcert` exports the public certificate, not the private key. `-delete` removes the entry from the keystore file once changes are saved; before removing a trust anchor, assess the services and certificates that depend on it.

## 6. Reading JKS with the Java KeyStore API

Java provides the `java.security.KeyStore` API to interact with keystore formats via providers. When a file is known to be in JKS format, specify the type explicitly to avoid relying on the JDK default type.

Example loading a store, retrieving a private key entry, and inspecting its certificate chain:

```java
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.KeyStore;
import java.security.cert.Certificate;
import java.util.Arrays;

public class ReadJks {
    public static void main(String[] args) throws Exception {
        char[] storePassword = obtainStorePassword();
        char[] keyPassword = null;

        try {
            keyPassword = obtainKeyPassword();
            KeyStore keyStore = KeyStore.getInstance("JKS");
            try (InputStream input = Files.newInputStream(
                    Path.of("app.jks"))) {
                keyStore.load(input, storePassword);
            }

            String alias = "tls-server";
            KeyStore.PasswordProtection protection =
                    new KeyStore.PasswordProtection(keyPassword);
            KeyStore.Entry entry;
            try {
                entry = keyStore.getEntry(alias, protection);
            } finally {
                protection.destroy();
            }

            if (!(entry instanceof KeyStore.PrivateKeyEntry)) {
                throw new IllegalStateException(
                        "Alias does not contain a private key entry");
            }

            KeyStore.PrivateKeyEntry privateKeyEntry =
                    (KeyStore.PrivateKeyEntry) entry;
            Certificate[] chain = privateKeyEntry.getCertificateChain();

            System.out.println("Certificate chain length: " + chain.length);
            for (Certificate certificate : chain) {
                System.out.println(certificate.toString());
            }
        } finally {
            Arrays.fill(storePassword, '\0');
            if (keyPassword != null) {
                Arrays.fill(keyPassword, '\0');
            }
        }
    }

    private static char[] obtainStorePassword() {
        // Retrieve from a secret manager or controlled secret source.
        throw new UnsupportedOperationException("Configure secret source");
    }

    private static char[] obtainKeyPassword() {
        // Retrieve from a secret manager or controlled secret source.
        throw new UnsupportedOperationException("Configure secret source");
    }
}
```

`obtainStorePassword()` and `obtainKeyPassword()` are integration points with the application's secret manager, not places to hardcode passwords. Clearing `char[]` arrays after use is a measure to reduce secret retention time in memory; it does not guarantee that every copy in the JVM has been erased. Read permissions on the JKS file must also be restricted at the operating system level.

When loading a store, `KeyStore.load(input, storePassword)` verifies and reads contents according to the format. If `null` is passed as the password, integrity verification behavior depends on the keystore type/provider; do not use this to bypass password verification in a system requiring protection. To create a new keystore in memory, call `load(null, password)`, add entries, and save using `store(output, password)`.

## 7. Using JKS in TLS

Java applications typically use `KeyManagerFactory` to obtain the private key and certificate chain from an identity keystore, and `TrustManagerFactory` to load certificates trusted by the application. The two stores serve different purposes even though both can use the JKS format.

```java
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.KeyStore;
import java.security.SecureRandom;
import javax.net.ssl.KeyManagerFactory;
import javax.net.ssl.SSLContext;
import javax.net.ssl.TrustManagerFactory;

KeyStore identityStore = KeyStore.getInstance("JKS");
try (InputStream input = Files.newInputStream(Path.of("server.jks"))) {
    identityStore.load(input, storePassword);
}

KeyManagerFactory keyManagers = KeyManagerFactory.getInstance(
        KeyManagerFactory.getDefaultAlgorithm());
keyManagers.init(identityStore, keyPassword);

KeyStore trustStore = KeyStore.getInstance("JKS");
try (InputStream input = Files.newInputStream(Path.of("truststore.jks"))) {
    trustStore.load(input, trustStorePassword);
}

TrustManagerFactory trustManagers = TrustManagerFactory.getInstance(
        TrustManagerFactory.getDefaultAlgorithm());
trustManagers.init(trustStore);

SSLContext sslContext = SSLContext.getInstance("TLS");
sslContext.init(
        keyManagers.getKeyManagers(),
        trustManagers.getTrustManagers(),
        new SecureRandom());
```

This snippet belongs in TLS initialization; `storePassword`, `keyPassword`, and `trustStorePassword` are `char[]` arrays obtained from a configured secret source. Servers typically use key managers to prove their identity; clients use trust managers to verify peer certificates. In mutual TLS, both sides may present an identity while verifying the other side's identity.

Never disable certificate checks or install a `TrustManager` that accepts all certificates to work around TLS errors. Fix the trust store, certificate chain, hostname, or certificate configuration properly. Custom trust stores must also be governed and updated when CAs change or are distrusted.

## 8. JKS and PKCS12

PKCS12 is a standardized keystore exchange format widely supported outside Java. JKS is a Java-specific format commonly encountered in legacy systems.

| Criterion | JKS | PKCS12 |
|---|---|---|
| Origin | Java format | Standardized format, supported across many platforms |
| Compatibility | Suitable for legacy Java apps and configs already using JKS | Suitable for modern Java systems and exchanging with other tools |
| Entry types | Standard JKS implementation mainly supports private keys and trusted certificates | Supports private keys, certificates, and secret keys depending on provider/version |
| Java default | No longer default as of JDK 9 | Default as of JDK 9 |
| Cryptographic protection | Traditional JKS mechanism uses historical algorithms | Uses PKCS12 protection mechanisms; exact algorithms depend on provider and configuration |
| Recommendation | Maintain when compatibility with legacy apps is required | Prefer considering for new systems needing interoperability |

Do not conclude a file is secure simply because it is PKCS12. Evaluate protection algorithms, passwords, providers, access permissions, secret storage, and backup procedures. Similarly, a legacy application may still require JKS due to compatibility constraints; in that case, manage the format risks and plan a migration.

## 9. Converting JKS to PKCS12

You can use `keytool -importkeystore` to migrate entries from JKS to PKCS12:

```bash
keytool -importkeystore \
  -srckeystore legacy.jks \
  -srcstoretype JKS \
  -destkeystore application.p12 \
  -deststoretype PKCS12
```

`keytool` will prompt for source and destination passwords as configured. After conversion, verify the number of aliases, entry types, certificate chains, fingerprints, and ability to load the store using the exact JDK/provider the application will run on. Inspect private key entries and trusted certificate entries separately; do not assume all attributes or entry passwords are preserved identically across formats.

Example inspecting the destination store:

```bash
keytool -list -v \
  -keystore application.p12 \
  -storetype PKCS12
```

Switch the application to the new file only after verifying contents and testing connections in an appropriate environment. Keep a protected backup of the source store per retention policy, then dispose of the old copy under secure replacement and destruction procedures. Do not delete the old store before confirming all dependent systems have migrated successfully.

## 10. Risks and practices for protecting JKS

JKS is a file containing sensitive key material. The following measures should be combined:

- **File protection:** restrict read/write permissions to the service account, avoid placing keystores in public directories, image/container layers, or source code directories.
- **Password management:** use a secret manager or controlled secret distribution system; never hardcode passwords in source code, scripts, logs, or observable command-line arguments.
- **Environment separation:** use separate stores and key pairs for development, staging, and production; never copy production private keys to personal machines or test environments.
- **Least privilege:** only authorized processes and operators should be able to read the file or invoke operations using the private key.
- **Secure backup:** encrypt and control access to backups; log who performed a restore, when, and for what purpose; test restoration capability.
- **Auditing:** monitor file modifications, keytool operations, alias changes, certificate changes, and access permissions. Never write private key contents or passwords to logs.
- **Rotation:** monitor certificate validity and key pair cryptoperiods; generate new key pairs on schedule or upon signs of compromise.
- **Revocation:** when a private key is exposed, revoke the corresponding certificate, issue a new certificate, and verify revocation status enforcement on clients.
- **Migrate away from file keystores when appropriate:** for high-value keys or when centralized control is needed, consider a KMS/HSM to restrict private key export and govern usage permissions.

JKS stores protected private keys in a file, so someone with file access and the password may be able to extract the key. An HSM can keep keys inside the device and provide signing or decryption operations without exporting the private key; this is an important architectural difference when high protection is required. Java can integrate with HSMs via suitable providers, though configuration and support capabilities depend on the vendor.

## 11. Common operational errors

| Error or symptom | Possible cause | Remediation |
|---|---|---|
| `Keystore was tampered with, or password was incorrect` | Wrong store password, corrupted file, or integrity check failed | Verify the right file, store type, and password; check backups if the file is corrupted |
| `UnrecoverableKeyException` | Wrong key password or unable to decrypt private key entry | Verify the alias and the entry's key password |
| `Invalid keystore format` | Reading file with the wrong keystore type or file is not a valid keystore | Specify `JKS`/`PKCS12` accurately and verify the file source |
| `Alias ... does not exist` | Wrong alias or entry was not imported | List aliases with `keytool -list` and inspect the import procedure |
| `trustedCertEntry` used as a private key | Entry contains only a public certificate | Use a proper `PrivateKeyEntry` in the identity keystore |
| `Certificate reply does not contain public key for ...` | Certificate reply does not match the alias's key pair | Inspect the CSR, alias, and public key in the CA-returned certificate |
| TLS reports untrusted issuer | Missing intermediate or trust anchor not configured | Inspect the chain, trust store, and root CA source |
| TLS reports hostname mismatch | SAN does not match the connected hostname | Reissue the certificate with the proper SAN and verify the target name |

When troubleshooting, do not disable TLS verification, arbitrarily import a root certificate, or swap out the entire trust store just to make a connection work. Identify the exact alias, entry type, certificate chain, password, and trust anchor involved.

## 12. Deployment checklist

- [ ] Clearly define whether JKS is used as an identity keystore or a trust store.
- [ ] Explicitly specify `JKS` when loading JKS files; do not rely on file extensions or the JDK default type.
- [ ] Verify aliases, entry types, private keys, and certificate chains before deployment.
- [ ] Use strong passwords distributed via a secret manager and avoid passing passwords on the command line.
- [ ] Restrict file read/write permissions and protect backups.
- [ ] Never store production private keys in source code, repositories, or unprotected images.
- [ ] Verify SAN, validity period, issuer, fingerprint, and certificate key usage.
- [ ] Have procedures for CSR generation, certificate reply import, renewal, revocation, and key pair replacement.
- [ ] Evaluate migration to PKCS12 or KMS/HSM based on compatibility needs and protection levels.
- [ ] Test TLS with the exact JDK, provider, trust store, and expected production configuration.

JKS helps Java applications manage private keys and certificates by alias through a unified API. Using it safely requires understanding entry types, password mechanisms, format limitations, and the separate roles of identity keystores and trust stores; alongside protecting files, managing secrets, auditing, and rotating keys according to a defined lifecycle.
