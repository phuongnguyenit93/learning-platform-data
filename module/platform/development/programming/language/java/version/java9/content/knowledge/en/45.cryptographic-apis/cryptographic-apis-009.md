# Using KeyStore and keytool with Explicit PKCS12 Format in Java 9+

## 1. Why Specify the Format Explicitly?

`KeyStore` is the Java API for storing and retrieving keys and certificates under named entries (`alias`). `keytool` is the JDK command-line tool for generating key pairs, inspecting stores, exporting/importing certificates, and managing keystores. Both tools rely on a **store type** to know how data inside the file is read and written.

Since **Java 9**, the JDK uses **`PKCS12`** as the default keystore format. However, defaults can be overridden by security/provider settings or deployment environments. For applications expected to run reliably across machines and JDK releases, specify the format **explicitly in both tooling and Java code**:

- In `keytool` commands operating on files: `-storetype PKCS12` alongside `-keystore <path>`.
- In Java: `KeyStore.getInstance("PKCS12")` before `load(...)` or `store(...)`.
- For JSSE/TLS configurations using system properties: specify `javax.net.ssl.keyStoreType=PKCS12` and/or `javax.net.ssl.trustStoreType=PKCS12` when the application actually consumes those properties; the examples below prefer the API to avoid passing passwords on the Java command line.

**PKCS#12** is a widely supported standard format for storing/exchanging keys and certificates; `.p12` and `.pfx` extensions typically denote PKCS#12 files. **File extensions do not determine the format**: use `-storetype` and `getInstance`, and inspect what was actually created. A `.crt`/`.pem` file containing only an X.509 certificate is not a PKCS#12 keystore.

This topic covers JCA/JSSE APIs and `keytool` still used in modern JDKs, with runnable examples for **Java 17+**. Self-signed certificate generation in this lesson is strictly **for development/testing**, and never replaces certificates issued and validated under production trust policies.

## 2. Distinguishing Keystore, Truststore, Key Entry, and Certificate Entry

The same `PKCS12` format can serve two distinct roles:

| Concept | Contains | Purpose |
| --- | --- | --- |
| Identity keystore | Private key + accompanying certificate chain | Proves server or client identity in TLS, or signs data when required |
| Truststore | Explicitly **trusted** certificates (typically CA trust anchors) | Defines which certificate issuers a client/server is permitted to trust |
| `PrivateKeyEntry` | `PrivateKey` + certificate chain (`Certificate[]`) | Protects and uses a private key, e.g., `dev-local` in `identity.p12` |
| `TrustedCertificateEntry` | A single certificate imported as a trust anchor | E.g., `dev-local` in this lab's `truststore.p12` |
| `SecretKeyEntry` | Symmetric secret key | Used only when provider/keystore type and use case support it; unrelated to the TLS example below |

**Private keys must stay secret.** An X.509 certificate in `.crt` holds a **public** key and identity metadata; `-exportcert` never exports the private key. Never send `identity.p12` to peers verifying you: they normally need only the CA certificate or public certificate matching the trust model.

An alias's **role depends on the entry type**, not the alias name. Running `keytool -importcert` against an alias that already holds a private key can import a **certificate reply/chain** for that private-key entry; importing a certificate into a new alias in a truststore creates a trusted-certificate entry. Always verify entry types via `keytool -list -v` or `KeyStore.isKeyEntry`/`isCertificateEntry`, never by guessing from names.

### Connection Model When Using TLS

```text
Server (or mTLS client)
  identity.p12  [private key + certificate chain]
         |       KeyManagerFactory
         v
      TLS endpoint  --------------------> Peer
                                            |
                         TrustManagerFactory uses truststore
                         to verify chain / trust policy
```

`KeyStore` alone **does not start HTTPS or configure trust**. To use it in TLS, pass the keystore/truststore into `KeyManagerFactory`/`TrustManagerFactory` and configure `SSLContext` or your framework. Hostname verification, certificate key usage, validity windows, and chain validation must still be enabled properly at the TLS layer.

## 3. Tooling and Example Layout

Prerequisites: JDK 17+ with `java`, `javac`, and `keytool` on `PATH`; a clean working directory without the target files below. No Maven/Gradle libraries or database servers required.

```text
pkcs12-demo/
├── identity.p12       # Holds dev-local private key + certificate
├── dev-local.crt      # Public certificate only in PEM format
├── truststore.p12     # Holds dev-local trusted-certificate entry
└── Pkcs12Inspector.java
```

In the commands below, **`KS_PASSWORD`** is an environment variable holding the test password; obtain passwords from secure input or a secret manager and never log them. In Bash, prompt silently as follows:

```bash
read -r -s -p "PKCS12 password: " KS_PASSWORD
printf '\n'
export KS_PASSWORD
```

In PowerShell, for local testing you can prompt with `Read-Host -AsSecureString` and set the variable for the **current session**:

```powershell
$secret = Read-Host "PKCS12 password" -AsSecureString
$env:KS_PASSWORD = [System.Net.NetworkCredential]::new("", $secret).Password
```

When finished, remove the variable—for instance `unset KS_PASSWORD` in Bash or `Remove-Item Env:\KS_PASSWORD` in PowerShell. Environment variables are convenient for controlled demos/CI, **not an absolute secret vault**: privileged processes can observe them. In production, prefer your platform's secret manager and dedicated key-lifecycle tooling. Never pass literal passwords after `-storepass` in shell history or commit them to Git.

`keytool` supports `-storepass:env KS_PASSWORD`: the argument is the **environment variable name**, not the password itself. You can omit the password flag to let `keytool` prompt interactively; this lesson uses the env var so both `keytool` and Java share one secret.

## 4. Complete `keytool` Workflow with `-storetype PKCS12`

### 4.1. Create the Identity Keystore and EC Key Pair

Run inside `pkcs12-demo` after setting `KS_PASSWORD`:

```bash
keytool -genkeypair -alias dev-local -keyalg EC -groupname secp256r1 -sigalg SHA256withECDSA -validity 30 -dname "CN=localhost,O=Demo" -ext SAN=dns:localhost,ip:127.0.0.1 -ext EKU=serverAuth -keystore identity.p12 -storetype PKCS12 -storepass:env KS_PASSWORD
```

Key flags explained:

- `-genkeypair` generates a public/private key pair; `-alias dev-local` names the entry.
- `-keyalg EC -groupname secp256r1` selects the widely supported P-256 elliptic curve in modern JDKs. `-sigalg SHA256withECDSA` specifies the signing algorithm for the demo's self-signed certificate.
- `-validity 30` issues a self-signed certificate valid for 30 days from creation. Production lifetimes are governed by your CA and application policy.
- `-dname` sets the distinguished name; `CN=localhost` **does not replace SAN** for hostname verification.
- `-ext SAN=dns:localhost,ip:127.0.0.1` specifies DNS names and IPs covered by the certificate. In real applications, use the service's actual hostnames.
- `-ext EKU=serverAuth` declares TLS server usage in this example.
- `-keystore identity.p12 -storetype PKCS12` makes **both path and format explicit** instead of relying on default `.keystore` paths or machine settings.

This creates a **private-key entry** containing a private key and a **self-signed** X.509 certificate. Internet clients will not trust it by default. This sets up learning the difference between an identity keystore and a truststore; never treat this output as an Internet-trusted CA-signed certificate.

### 4.2. Inspect the Keystore and Certificate

```bash
keytool -list -v -alias dev-local -keystore identity.p12 -storetype PKCS12 -storepass:env KS_PASSWORD
```

Check `Keystore type: PKCS12`, `Alias name: dev-local`, `Entry type: PrivateKeyEntry`, `Certificate chain length`, `Owner`/`Issuer`, key algorithm, `Valid from ... until ...`, `SHA256` fingerprint, and `SubjectAlternativeName`. Generation-time values (dates, serial number, fingerprint) **change on every run**, so never hardcode a sample output for exact matching.

List all aliases by omitting `-alias dev-local`:

```bash
keytool -list -keystore identity.p12 -storetype PKCS12 -storepass:env KS_PASSWORD
```

If an alias is missing, check the file path, format, read permissions, password, and provider alias case-sensitivity; never fall back to picking the first alias in production.

### 4.3. Export Only the Public Certificate

```bash
keytool -exportcert -rfc -alias dev-local -file dev-local.crt -keystore identity.p12 -storetype PKCS12 -storepass:env KS_PASSWORD
```

`-rfc` exports the X.509 certificate in PEM text format (`-----BEGIN CERTIFICATE-----` / `-----END CERTIFICATE-----`). `dev-local.crt` **contains no private key**.

Inspect the exported certificate:

```bash
keytool -printcert -file dev-local.crt
```

`-printcert` reads a **certificate file**, not a keystore, so `-storetype` is omitted. Verify Subject, Issuer, SAN, Key Usage/EKU, validity window, and SHA-256 fingerprint. When importing a certificate supplied by someone else, verify its fingerprint against an **independent** trusted source before trusting it; a file displaying its own fingerprint does not authenticate its origin.

### 4.4. Create a Dedicated PKCS12 Truststore for the Lab

After confirming `dev-local.crt` is the self-signed certificate you just generated, import it into a **dedicated test truststore**, keeping the identity keystore separate:

```bash
keytool -importcert -alias dev-local -file dev-local.crt -keystore truststore.p12 -storetype PKCS12 -storepass:env KS_PASSWORD
```

`keytool` prompts to confirm whether to trust this certificate; accept only after verifying it is authorized to be trusted. This creates `truststore.p12` if absent and adds a **`TrustedCertificateEntry`**, distinct from the `PrivateKeyEntry` in `identity.p12`. Inspect it:

```bash
keytool -list -v -alias dev-local -keystore truststore.p12 -storetype PKCS12 -storepass:env KS_PASSWORD
```

Expected output includes `Keystore type: PKCS12` and `Entry type: trustedCertEntry`, with no private key. Importing a **self-signed leaf certificate** as a trust anchor is acceptable only in controlled testing. Production environments normally trust organization-approved **CA trust anchors** while verifying chains, hostnames, validity, and usage extensions. Never blindly import certificates into the global `cacerts` file.

### 4.5. Resulting Artifacts to Compare

| File | Alias | Entry Type | Contains Private Key? | Role |
| --- | --- | --- | --- | --- |
| `identity.p12` | `dev-local` | `PrivateKeyEntry` | **Yes** | Sample server identity |
| `dev-local.crt` | N/A | PEM certificate file | **No** | Shareable public certificate |
| `truststore.p12` | `dev-local` | `TrustedCertificateEntry` | **No** | Dedicated trust anchor for this lab |

Even though both keystores share the same alias name, the two entries are distinct and scoped by the **file containing them**. Matching alias names create no trust relationship; trust exists only when the appropriate certificate is placed in the truststore and enforced during TLS verification.

## 5. Standalone Java 17+ Example Reading Both Files with Explicit Format

The following program creates no certificates itself. It reads the files from Section 4, checks the alias, distinguishes entry types, reads the certificate, and (for the identity keystore only) unlocks the private key using the password. It **compiles standalone** with standard JDK libraries.

**File: `Pkcs12Inspector.java`**

```java
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.Key;
import java.security.KeyStore;
import java.security.PrivateKey;
import java.security.cert.Certificate;
import java.security.cert.X509Certificate;
import java.util.Arrays;

public final class Pkcs12Inspector {
    public static void main(String[] args) throws Exception {
        if (args.length != 2) {
            System.out.println("Usage: java Pkcs12Inspector <file.p12> <alias>");
            return;
        }
        String raw = System.getenv("KS_PASSWORD");
        if (raw == null || raw.isEmpty()) {
            throw new IllegalStateException("KS_PASSWORD is not configured");
        }
        char[] password = raw.toCharArray();
        try {
            KeyStore store = KeyStore.getInstance("PKCS12");
            try (InputStream input = Files.newInputStream(Path.of(args[0]))) {
                store.load(input, password);
            }
            String alias = args[1];
            if (!store.containsAlias(alias)) {
                throw new IllegalArgumentException("Alias not found: " + alias);
            }

            System.out.println("Format: " + store.getType());
            System.out.println("Alias: " + alias);
            System.out.println("Private key entry: " + store.isKeyEntry(alias));
            System.out.println("Trusted certificate entry: " + store.isCertificateEntry(alias));

            Certificate certificate = store.getCertificate(alias);
            if (!(certificate instanceof X509Certificate x509)) {
                throw new IllegalStateException("Expected an X.509 certificate");
            }
            x509.checkValidity();
            System.out.println("Certificate type: " + x509.getType());
            System.out.println("Certificate in date range: yes");

            if (store.isKeyEntry(alias)) {
                Key key = store.getKey(alias, password);
                System.out.println("Private key: " + (key instanceof PrivateKey));
                System.out.println("Key algorithm: " + key.getAlgorithm());
                Certificate[] chain = store.getCertificateChain(alias);
                System.out.println("Chain length: " + (chain == null ? 0 : chain.length));
            }
        } finally {
            Arrays.fill(password, '\0');
        }
    }
}
```

Compile and run in the file's directory:

```bash
javac -encoding UTF-8 Pkcs12Inspector.java
java Pkcs12Inspector identity.p12 dev-local
java Pkcs12Inspector truststore.p12 dev-local
```

With the exact `keytool` commands from Section 4 (certificate within validity dates, unmodified aliases, default JDK provider), output for `identity.p12` is:

```text
Format: PKCS12
Alias: dev-local
Private key entry: true
Trusted certificate entry: false
Certificate type: X.509
Certificate in date range: yes
Private key: true
Key algorithm: EC
Chain length: 1
```

Output for `truststore.p12` is:

```text
Format: PKCS12
Alias: dev-local
Private key entry: false
Trusted certificate entry: true
Certificate type: X.509
Certificate in date range: yes
```

If invoked without two arguments, the fixed stdout is:

```text
Usage: java Pkcs12Inspector <file.p12> <alias>
```

These outputs were verified on JDK 24 with code compiled via `javac --release 17`. Note that `x509.checkValidity()` **checks only the validity date range**; it does not verify signatures by a trusted CA, hostname matching, or replace TLS certificate verification.

### Explaining the APIs in the Program

- `KeyStore.getInstance("PKCS12")` creates a handler for the **exact PKCS12 format**; the `.p12` filename is merely a convention.
- `store.load(input, password)` reads the file and verifies integrity if supported by the provider and password. `InputStream` is closed via `try-with-resources`.
- `containsAlias` checks presence; `isKeyEntry` detects key entries (private or secret keys depending on type); `isCertificateEntry` detects trusted-certificate-only entries.
- `getCertificate(alias)` reads the public X.509 certificate; `getKey(alias, password)` requires the key-protection password and **returns the sensitive `Key` object**. The example prints only the algorithm name and never prints private key material.
- `getCertificateChain(alias)` returns the certificate chain of a private-key entry; the self-signed demo yields length 1. Real CA chains may contain multiple certificates.
- `Arrays.fill(password, '\0')` wipes the **`char[]` copy** on exit. Because `System.getenv(...)` returns an immutable `String`, this cannot guarantee erasing every secret copy in memory; real apps should obtain `char[]` directly from console/secret providers and limit its lifetime.

If you only need to list aliases or read public certificates, there is no need to call `getKey(...)`. Avoid loading private keys in components that only need a truststore.

## 6. Creating, Updating, and Writing Keystores in Java

`KeyStore` supports both **reading** and **writing**. Below is an **illustrative snippet** for a method with `java.security.KeyStore`, `java.nio.file.*` imports and a valid `char[] password`:

```java
KeyStore empty = KeyStore.getInstance("PKCS12");
empty.load(null, password);                 // Initialize an empty in-memory keystore.
try (var out = Files.newOutputStream(Path.of("empty.p12"))) {
    empty.store(out, password);             // Write PKCS12 file.
}
```

`load(null, password)` **initializes an empty keystore**, whereas `load(input, password)` opens an existing file. Distinguish them because `Files.newInputStream` throws `NoSuchFileException` on missing files. Write only to permitted paths with proper file permissions; `store(...)` overwrites target contents when writing.

When manipulating entries in Java:

| API | Meaning |
| --- | --- |
| `setCertificateEntry(alias, cert)` | Store a trusted certificate in an appropriate store; verify trust origin first |
| `setKeyEntry(alias, privateKey, password, chain)` | Store a private key and its associated certificate chain |
| `getEntry(alias, new KeyStore.PasswordProtection(password))` | Read an entry using a protection parameter; check subclass `PrivateKeyEntry`/`TrustedCertificateEntry` |
| `deleteEntry(alias)` | Remove an entry by alias in memory; persisted to disk only when `store(...)` is called |
| `aliases()`, `size()`, `containsAlias(...)` | Enumerate and inspect existing entries |

For PKCS12, support for entry types and encryption algorithms depends on the provider. Never assume every provider handles symmetric keys or **distinct per-key passwords** identically. In this example using the JDK's default PKCS12 provider, the same password protects both store and entry, avoiding cross-tool compatibility surprises.

For real key files, avoid overwriting directly during incident handling: take secure backups, validate the new file, replace atomically with rollback support, restrict permissions to the required process, and never log plaintext or private keys.

## 7. Explicitly Using Keystores and Truststores in JSSE/TLS

Java HTTPS/TLS typically needs **two sets of key material**: the endpoint's own identity and trusted certificates. Once two `KeyStore` instances are `load(...)`ed with `"PKCS12"`, configure JSSE as follows.

This is an **illustrative integration snippet** assuming `KeyStore identityStore`, `KeyStore trustStore`, and `char[] identityPassword` are prepared—not a standalone program:

```java
import java.security.SecureRandom;
import javax.net.ssl.KeyManagerFactory;
import javax.net.ssl.SSLContext;
import javax.net.ssl.TrustManagerFactory;

KeyManagerFactory kmf = KeyManagerFactory.getInstance(
        KeyManagerFactory.getDefaultAlgorithm());
kmf.init(identityStore, identityPassword);

TrustManagerFactory tmf = TrustManagerFactory.getInstance(
        TrustManagerFactory.getDefaultAlgorithm());
tmf.init(trustStore);

SSLContext sslContext = SSLContext.getInstance("TLS");
sslContext.init(kmf.getKeyManagers(), tmf.getTrustManagers(),
                new SecureRandom());
```

`KeyManagerFactory` uses the identity keystore's private key and certificate chain; `TrustManagerFactory` uses the truststore's trusted certificates. A **TLS client without mutual TLS** normally needs no custom identity keystore and can rely on the platform's default trust manager. A **TLS server** centers on its identity private key/certificate chain and configures a trust manager depending on whether client authentication (mTLS) is enabled.

**Important note:** `SSLContext` sets up TLS wiring, and does not enforce hostname validation on every socket/client API automatically. Use proper HTTP/TLS APIs and enable hostname, chain, and certificate-purpose checks. Supplying a custom truststore containing only one dev certificate means the app may **no longer trust default CAs**; that is intentional in a demo, yet can break production HTTPS if done carelessly. Never disable hostname verification or trust managers to “fix” trust errors.

Another option for frameworks honoring JSSE system properties is specifying **keystore/truststore types** in runtime configuration; however, never place plaintext passwords in `-D...Password=...` flags where process listings or logs can expose them. Prefer secret managers or framework security configuration.

## 8. CA-Signed Certificates in Production Environments

A key pair generated by `keytool -genkeypair` can anchor a **certificate signing request (CSR)**, though the initial self-signed certificate is not yet vouched for by a trusted CA. Example generating a CSR for an existing alias:

```bash
keytool -certreq -alias dev-local -file dev-local.csr -ext SAN=dns:localhost,ip:127.0.0.1 -keystore identity.p12 -storetype PKCS12 -storepass:env KS_PASSWORD
```

This exports a signing request **without exporting the private key**. For real services, create dedicated aliases/keys and request SANs matching production DNS names; the CA applies its issuance policies and extensions. Upon receiving the signed certificate/chain:

1. Verify the CSR/identity request, CA certificate, and CA chain against trusted sources—never trust a file merely because it ends in `.crt`.
2. Import required CA certificates into the proper truststore per policy; never rename or delete the private-key alias awaiting its certificate reply.
3. Run `keytool -importcert` against the **same alias holding the private key** to attach the signed certificate reply/chain, confirming the certificate's public key matches the original key pair.
4. Confirm `PrivateKeyEntry` remains intact, the chain links properly, and SAN/EKU/validity are correct; then test TLS against real clients/servers.

Run `keytool -list -v -alias dev-local -keystore identity.p12 -storetype PKCS12 -storepass:env KS_PASSWORD` after updating certificates; never assume all CAs package chains in the same format. During key rotation, maintain verified replacement and rollback procedures.

## 9. Common Errors

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| `Invalid keystore format` or parse error | Wrong store type, corrupt/empty file, or reading PEM as PKCS12 | Check file origin, `keytool -list -storetype PKCS12`; do not rely on file extension alone |
| `keystore password was incorrect`/`IOException` | Wrong password or provider-incompatible encryption algorithm | Verify password via secret source, JDK/provider compatibility, and file integrity; never log passwords |
| `UnrecoverableKeyException` | Wrong private-key entry password or unusable entry | Check entry type and protection parameter; do not brute-force passwords |
| `Alias not found` | Typo in alias, or swapped truststore/identity keystore | Run `keytool -list -storetype PKCS12 -keystore ...` and verify the exact file |
| `getCertificateChain(alias)` returns `null` | Alias is certificate-only or lacks a chain | Check `isKeyEntry`/`isCertificateEntry` first |
| Truststore has cert yet HTTPS fails | Wrong CA/host, broken chain, expired, wrong EKU, or wrong truststore wired | Verify chain, SAN, validity, TLS client config, and active trust manager |
| `SSLHandshakeException: PKIX path building failed` | Client cannot build a path to a trusted anchor | Verify CA chain and active truststore; never disable TLS verification |
| `NoSuchAlgorithmException: PKCS12` | Security provider/runtime lacks expected standard type | Inspect standard JDK/providers and security configuration; PKCS12 is standard in Java SE |
| Java opens file yet another `keytool` fails | Differing provider/JDK policies, PKCS12 encryption schemes, or password rules | Compare `java -version`, `keytool -version`, creation method, and target tool support |
| Creating a new store fails on `load(InputStream, ...)` | Confusing opening an existing file with initializing a new store | Use `load(null, password)` then `store(output, password)`, or `keytool -genkeypair` |

Never “solve” TLS errors by trusting all certificates, disabling hostname verification, or stuffing every observed cert into a truststore—doing so defeats the entire trust model.

## 10. Checklist for Safe, Reproducible Usage

1. Choose **`PKCS12`** for new keystores/truststores; specify `-storetype PKCS12` in all `keytool` read/write commands and `KeyStore.getInstance("PKCS12")` in Java.
2. Specify `-keystore` and `-alias` explicitly; separate identity files holding **private keys** from truststores holding **trusted certificates**.
3. Use modern supported key/signature algorithms, such as EC P-256 + SHA256withECDSA; set SAN and EKU appropriately. Never use demo self-signed private keys as production identities.
4. Supply passwords securely (interactive prompt, secret manager, controlled env); restrict file permissions, never log private keys/passwords, and never commit secret `.p12` files to Git.
5. After `-genkeypair`, `-importcert`, or updating chains, always run `keytool -list -v` to inspect **store type, alias, entry type, chain length, SAN, fingerprint, and validity**.
6. In Java, open `InputStream` with `try-with-resources`, handle file/password/alias errors explicitly, and clear `char[]` copies as early as possible.
7. When configuring JSSE, verify the **actual TLS configuration**: identity from key manager, trust from trust manager, hostname verification, and chain.
8. Monitor expiration and key/certificate rotation; test on the exact target JDK, provider, TLS framework, and deployment infrastructure; never infer behavior from the `.p12` extension.
9. Import certificates into truststores only after out-of-band source/fingerprint verification; keep dev truststores strictly separate from production.

## 11. Applicable Standard Documentation

- Oracle Java SE 25: [`keytool` command reference](https://docs.oracle.com/en/java/javase/25/docs/specs/man/keytool.html) — `-storetype`, `-storepass:env`, `-genkeypair`, `-list`, `-exportcert`, `-importcert`, `-certreq`, SAN/EKU.
- Oracle Java SE 26: [`java.security.KeyStore` API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/security/KeyStore.html) — `getInstance`, `load`, `store`, `PrivateKeyEntry`, `TrustedCertificateEntry`, and standard type `PKCS12`.
- Oracle Java SE 25: [JCA Reference Guide](https://docs.oracle.com/en/java/javase/25/security/java-cryptography-architecture-jca-reference-guide.html) — providers, key management, and certificates in Java.
- Oracle Java SE 25: [`KeyManagerFactory`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/net/ssl/KeyManagerFactory.html) and [`TrustManagerFactory`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/net/ssl/TrustManagerFactory.html) — wiring KeyStore into JSSE/TLS.
- OpenJDK: [JEP 229 — Create PKCS12 Keystores by Default](https://openjdk.org/jeps/229) — default change introduced in Java 9.