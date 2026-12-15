# Java 10 — Root Certificates: Managing Provenance and Truststore Modification Rights

## 1. Objectives and Core Principles

A **truststore** holds certificates or **trust anchor** information that Java can use to validate X.509 certificate chains, especially in **TLS/HTTPS** connections. Consequently, modifying a truststore modifies the application's **trust boundary**, not a harmless configuration tweak.

Java 10 introduced **JEP 319 — Root Certificates**, providing a default set of root CA certificates for appropriate OpenJDK builds. However, JEP 319 **does not** relieve an organization of responsibility for determining **which roots are trusted, who is authorized to add or remove roots, where the data originates, and how to detect unauthorized modification**.

**Principle:** import only root CAs whose **origin and fingerprint have been verified via an independent trusted channel**, with proper approval, packaged into an artifact with clear provenance, and protected from write access by the application process.

After this lesson, you will be able to:
1. Distinguish **root CA certificate**, **trust anchor**, **truststore**, and **private-key keystore**.
2. Understand JEP 319 in the context of modern OpenJDK/Oracle JDK.
3. Determine the exact truststore source used by **SunJSSE**.
4. Verify **certificate SHA-256 fingerprints** and **truststore file SHA-256 digests** for their proper purposes.
5. Apply **least privilege** to truststores, parent directories, container images, and Kubernetes resources.
6. Build an application-scoped PKCS#12 truststore without modifying the shared JDK `cacerts`.
7. Understand policies for approval, rotation, rollback, removal, and incident response.
8. Run four verified Java 17+ examples covering root auditing, `SSLContext`, file digests, and the default trust manager.
9. Never use `trust-all` or disable hostname verification to fix TLS errors.

**Special Note:** Use only knowledge still applicable to modern Java. This lesson uses **Java 17+**, `keytool`, JSSE/JCA APIs, and JDK 25/27 documentation; it does not teach weak TLS approaches or legacy APIs.

## 2. Why Does Java 10 Have JEP 319?

Before root certificates were uniformly distributed, some OpenJDK builds shipped an empty `cacerts` or lacked the root CAs present in Oracle JDK. As a result, a Java TLS client could fail to build a certificate chain to a trust anchor even when the server had a valid public certificate.

**JEP 319** brought root certificates from Oracle's Java SE Root CA program into OpenJDK to improve out-of-the-box behavior and reduce differences across distributions.

What to understand accurately today:

- **`cacerts`** is the trusted certificate set supplied by the JDK/distro according to its policy.
- The root set **can change** after a JDK security update or when switching vendors/base images.
- Some Linux distributions or runtime images have their own root store integration; never assume all `cacerts` files are identical.
- An organization with a **private PKI** may need internal CAs absent from the default root set.
- Adding a private CA must be a **scoped** security decision rather than "import everything to make errors go away."

Common path on modern JDKs:

```text
<java.home>/lib/security/cacerts
```

Windows example:

```text
C:\Java\jdk-25\lib\security\cacerts
```

Example paths are illustrative only; always read **`java.home` of the actual runtime**, especially with containers, `jlink` images, or multiple installed JDKs.

```bash
keytool -list -cacerts
```

This command **reads only** the entries in `cacerts` of the JDK corresponding to that `keytool`. The tool may prompt for a password to verify integrity; avoid passing passwords on the command line.

## 3. Four Easily Confused Concepts

| Concept | Meaning | Risk when confused |
|---|---|---|
| **Root CA certificate** | X.509 public certificate representing a root CA | Self-signed does not mean approved |
| **Trust anchor** | Trust point where PKIX chain checking begins | Adding the wrong anchor expands the trust boundary |
| **Truststore** | Set of public certificates/anchors for `TrustManager` | Anyone able to edit the store can alter trust decisions |
| **Keystore containing private key** | Private keys/chains used by an app to prove its own identity | Leaking a private key is even worse than exposing a public root cert |

### 3.1. A Root CA Certificate Is Not a Private Key

A root CA certificate holds a **public key**, subject, issuer, validity, extensions, and signature. It **does not** contain the private key used to issue certificates. A TLS client needs only the **root public certificate** or appropriate trust-anchor data to validate chains.

Never ask the PKI team to hand over a **CA private key** just because a Java client needs to trust an internal service.

### 3.2. Self-Signed Is Not Automatically Trusted

An attacker can generate a certificate `CN=Corporate Trusted Root` and self-sign it. A plausible-looking subject and a self-verifying signature are **not enough** to prove it is a real CA.

Trust decisions come from:
- An independently authenticated certificate source;
- A fingerprint approved by an authorized party;
- Trust policy scoped to the right application, environment, and usage.

### 3.3. A Trusted Root Certificate Does Not Make Every Leaf Automatically Valid

During TLS validation, the application still checks aspects such as the **certificate chain**, signatures, validity dates, hostname/SAN, EKU, algorithm constraints, and configured revocation. Nonetheless, adding an arbitrary root CA remains dangerous because it enables certificates signed by that CA to pass the remaining checks.

### 3.4. The `KeyStore` API Covers Multiple Entry Types

`java.security.KeyStore` includes entry types such as:
- `trustedCertEntry`: trusted certificate, typically used for truststores;
- `PrivateKeyEntry`: private key and certificate chain;
- Other entry types depending on provider/format.

For an **app truststore containing only root CAs**, the expectation is normally **`trustedCertEntry`**, with no private key.

## 4. Why Is Truststore Modification Permission a Sensitive Security Privilege?

Suppose an attacker can add their own root into an application's truststore. If they control an endpoint, DNS, proxy, or network path, they can issue a server certificate signed by that fake CA. If the remaining checks pass, the Java client can accept that chain and connect to the impersonator.

Therefore, permissions to **import, delete, or replace** trust anchors must be governed like a security policy change.

Privilege separation should divide roles:
- **PKI/CA owner:** confirms CA identity and public certificate;
- **Security reviewer:** approves scope and trust boundary;
- **Build/release pipeline:** constructs artifacts from approved inputs;
- **Platform/SRE:** deploys and restricts filesystem/control-plane permissions;
- **Application service account:** **read-only** access to the approved truststore;
- **Auditor:** reviews provenance, approval, hashes, and drift;
- **Incident responder:** maintains runbooks for revocation and rollback.

Never let a service automatically modify `cacerts` on a handshake exception. Never allow all developers to modify production trusted roots without review.

## 5. Where Does SunJSSE Actually Get the Truststore?

In the **SunJSSE reference implementation** per Oracle JDK 25/27 documentation, when the default `TrustManagerFactory` is initialized with a `null` `KeyStore`, the trust material search order is:

1. If system property `javax.net.ssl.trustStore` is set, use the specified file.
2. If unset, prefer `<java.home>/lib/security/jssecacerts` when it exists.
3. If `jssecacerts` is absent, try `<java.home>/lib/security/cacerts`.
4. If no suitable source is found, the provider may create an empty trusted roots set per documented behavior.

**Critical trap:** if `javax.net.ssl.trustStore` **is set yet the file does not exist**, SunJSSE may create a `TrustManager` with an **empty truststore**. Do not assume it falls back to `cacerts`.

```text
Is javax.net.ssl.trustStore declared?
  |
  +-- YES --> load specified path
  |            |
  |            +-- file does not exist --> empty trust material (SunJSSE)
  |
  +-- NO --> does jssecacerts exist?
                 |
                 +-- YES --> jssecacerts
                 |
                 +-- NO --> does cacerts exist?
                                |
                                +-- YES --> cacerts
                                +-- NO --> empty trust material
```

Note that this is **SunJSSE's** mechanism, not a guarantee that every custom provider/framework/HSM uses the same order.

### 5.1. Related Configuration Properties

```text
javax.net.ssl.trustStore
javax.net.ssl.trustStoreType
javax.net.ssl.trustStorePassword
javax.net.ssl.trustStoreProvider
```

Custom file configuration, illustrative:

```bash
java -Djavax.net.ssl.trustStore=/opt/app/config/truststore.p12 \
     -Djavax.net.ssl.trustStoreType=PKCS12 \
     -jar app.jar
```

This configuration can **replace the default trust source** for JSSE clients using default managers. It **does not** automatically merge certificates from `cacerts`.

### 5.2. `jssecacerts` Can Shadow `cacerts`

A custom `jssecacerts` takes precedence over `cacerts`. If someone creates `jssecacerts` with only a private CA, the application can **stop trusting public CAs** it previously trusted via `cacerts` if they are absent from the new store.

Do not treat `jssecacerts` as an "extra file" that the JVM automatically merges.

### 5.3. Default Source and Actual Source Can Differ

Application frameworks can initialize their own `SSLContext`/`TrustManagerFactory` or use different providers. So when investigating TLS:
- Check effective system properties;
- Inspect `java.home`;
- Check HTTP client/framework configuration;
- Check whether a custom `SSLContext` exists;
- Enable controlled JSSE diagnostics when needed.

Do not take `keytool -list -cacerts` as absolute proof that any given client is using every root in that file.

## 6. Root CA Provenance Chain

An auditable workflow:

```text
Clearly defined business need
       |
       v
PKI/CA owner supplies public certificate
       |
       v
Receive fingerprint via an INDEPENDENT approval channel
       |
       v
Verify SHA-256, subject, issuer, CA extensions, validity
       |
       v
Security reviewer + app owner approve CA and scope
       |
       v
Build versioned truststore from approved inputs
       |
       v
Verify file digest / sign release manifest
       |
       v
Deploy immutable artifact, read-only at runtime
       |
       v
Real TLS tests, negative tests, audit, rotation
```

**Why verify out-of-band from where the file was received?**

If an email contains both `corp-root.pem` **and** a SHA-256 string, an attacker who can tamper with the email can replace both. Both values match, yet you still trust a fake CA.

A reliable expected fingerprint can come from:
- An official PKI portal protected by authenticated workflows;
- PKI owner confirmation over an independent channel;
- A signed manifest verified using a **pre-established** trusted key;
- A security inventory with protected change history.

**Never use the same untrusted file or channel to produce both the artifact and the expected fingerprint** in production.

### 6.1. Verifying Certificate Contents

Before approval, inspect:
- `Subject` / `Issuer`;
- SHA-256 fingerprint of the DER certificate;
- `BasicConstraints` for CA;
- `KeyUsage` and `keyCertSign` if present;
- `NotBefore` / `NotAfter`;
- Public key algorithm/key length;
- Certificate signature algorithm;
- `SubjectKeyIdentifier` / `AuthorityKeyIdentifier` when needed;
- Root/intermediate hierarchy, service scope, and revocation/incident status.

These checks help spot an unexpected certificate, yet do not by themselves prove **issuance provenance**.

## 7. Two Different SHA-256 Hashes: Certificate Fingerprint vs. Truststore Digest

A **certificate fingerprint** is the hash of the **DER-encoded X.509 certificate**. It verifies whether the CA certificate matches the approved identity.

```bash
keytool -printcert -file corp-root.pem
```

Look for the `SHA256` line; compare against the fingerprint provided by the PKI owner via an **independent source**.

A **truststore file digest** hashes all bytes of `truststore.p12`:

```bash
sha256sum /opt/app/config/truststore.p12
```

It verifies whether the artifact matches the **exact built/approved file**.

| Property | Certificate DER SHA-256 | Truststore file SHA-256 |
|---|---|---|
| Scope | One CA certificate | Entire JKS/PKCS12 file |
| Used to verify | Approved CA identity | Exact release artifact |
| Changes if PKCS12 repacked? | No, if DER cert unchanged | May change |
| Expected value needs independence? | **Yes** | **Yes** |
| Replaces signed release manifest? | No | No |

A truststore could hold the right existing CA alongside an added malicious CA. Checking only one entry's fingerprint **does not** verify the entire truststore contains only the approved set.

## 8. Reading `cacerts` and Certificates with `keytool`

`keytool` continues to ship with modern JDKs.

List roots built into the JDK:

```bash
keytool -list -cacerts
```

View details of a known alias:

```bash
keytool -list -v -cacerts -alias actual-ca-alias
```

`actual-ca-alias` is only an **illustrative name**; obtain it from the actual list. There is no guarantee a fixed alias name appears across all JDKs/vendors.

Inspect a certificate **before importing**:

```bash
keytool -printcert -file corp-root.pem
```

View a custom PKCS#12:

```bash
keytool -list -v \
    -keystore /opt/app/config/truststore.p12 \
    -storetype PKCS12
```

These are **read operations**. Never pass production passwords directly via `-storepass <secret>` on the command line, as they can leak through process lists or shell history.

### 8.1. `changeit` Is Not an Authorization Mechanism

The historical `cacerts` file commonly has the initial password `changeit`. It is not a strong secret barrier preventing everyone with filesystem access from editing or replacing the file. **Rename/replace** permissions, ACLs, ownership, image integrity, and approval workflows are the essential controls.

### 8.2. Caution with `-noprompt`

`keytool -importcert -noprompt` skips the confirmation prompt. Use it only in **pipelines that already have independent fingerprint verification and approval**, never to import a freshly downloaded CA file without verification.

On a PKIX error, never immediately import arbitrary server/leaf certificates as trusted entries just to "make the connection work."

## 9. Modify Shared `cacerts` or Create a Custom Truststore?

**Prefer an application-scoped truststore** when only one service needs a private CA.

Advantages:
- Limits blast radius to other applications sharing the same JDK;
- Simplifies read-only permissions for the service account;
- Can be versioned, digest-checked, and rolled back per release;
- Does not lose custom roots upon JDK updates/reinstalls;
- Allows applying a minimal CA policy for a specific outbound client.

```text
JDK base image
   +-- lib/security/cacerts     # vendor/JDK managed

Application release
   +-- app.jar
   +-- config/truststore.p12   # app scoped, approved
   +-- config/manifest         # signed/protected
   +-- runtime configuration   # references approved path
```

**When both public roots and a private root are needed**, proactively create a **merged approved store** or use appropriate scoped trust managers. In JSSE, `TrustManagerFactory.init(customStore)` does not automatically pull in roots from default `cacerts`.

### 9.1. Anti-Pattern to Avoid

```bash
# DO NOT run carelessly on a shared JDK:
keytool -importcert -cacerts \
  -alias unreviewed-ca -file random-download.pem
```

This is an **example of an unsafe action**, not a practice command. If system-wide `cacerts` truly needs modification, treat it as a security change managed by the platform/security owner, with backups, review, and multi-application impact testing.

## 10. Creating a Test PKCS#12 Truststore — Never Use as a Production CA

To test code, create a hypothetical root CA **inside a test workspace**. Self-signed certificates are appropriate only for labs. Never bring this test root into production.

### 10.1. Creating the Test Root CA

```bash
keytool -genkeypair \
  -alias training-root \
  -keyalg RSA -keysize 3072 \
  -sigalg SHA256withRSA \
  -validity 30 \
  -dname "CN=Training Root CA,O=Example Only,C=VN" \
  -ext "bc:c=ca:true" \
  -storetype PKCS12 \
  -keystore demo-issuer.p12
```

`keytool` prompts interactively for a password. `demo-issuer.p12` holds the **private key of the test CA**; never ship this file with a Java client.

Export the **public certificate** in PEM and DER:

```bash
keytool -exportcert -rfc \
  -alias training-root \
  -file training-root.pem \
  -keystore demo-issuer.p12

keytool -exportcert \
  -alias training-root \
  -file training-root.der \
  -keystore demo-issuer.p12
```

Inspect before importing:

```bash
keytool -printcert -file training-root.pem
sha256sum training-root.der
```

In this test, the SHA-256 of the DER confirms the same public certificate. In production, the expected fingerprint **must not** be taken solely from the file being inspected.

### 10.2. Importing into a Custom Truststore

```bash
keytool -importcert \
  -alias training-root \
  -file training-root.pem \
  -storetype PKCS12 \
  -keystore training-truststore.p12
```

Confirm after inspecting the certificate. The tool may prompt to create a new password and confirm trust. Tested on OpenJDK 24.0.2, the operation succeeded and the truststore held one `trustedCertEntry`.

```bash
keytool -list -v \
  -keystore training-truststore.p12 \
  -storetype PKCS12
```

**All files and CAs in Section 10 are simulated data.** Organizations must use real PKI owners, signed approval manifests, and certificate provenance when deploying to production.

## 11. Complete Program 1 — Auditing Trusted Root and Fingerprint

Create **`TrustedRootAuditDemo.java`**:

```java
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.KeyStore;
import java.security.MessageDigest;
import java.security.cert.X509Certificate;
import java.util.Arrays;
import java.util.HexFormat;
import java.util.Locale;

public class TrustedRootAuditDemo {
    public static void main(String[] args) throws Exception {
        if (args.length != 2)
            throw new IllegalArgumentException(
                    "truststore.p12 alias");

        String approved = System.getenv("APPROVED_CA_SHA256");
        String secret = System.getenv("TRUSTSTORE_PASSWORD");

        if (approved == null || secret == null)
            throw new IllegalStateException(
                    "Missing approved fingerprint or password");

        char[] password = secret.toCharArray();
        KeyStore store;
        try {
            store = KeyStore.getInstance(
                    Path.of(args[0]).toFile(), password);
        } finally {
            Arrays.fill(password, '\0');
        }

        String alias = args[1];
        if (!store.isCertificateEntry(alias))
            throw new IllegalStateException(
                    "Alias is not trusted certificate");

        X509Certificate cert = (X509Certificate)
                store.getCertificate(alias);

        String fingerprint =
                HexFormat.of().withUpperCase().formatHex(
                    MessageDigest.getInstance("SHA-256")
                        .digest(cert.getEncoded()));

        String approvedCanon =
                approved.replace(":", "")
                        .replace(" ", "")
                        .toUpperCase(Locale.ROOT);

        cert.checkValidity();

        System.out.println("fileExists=" +
                Files.isRegularFile(Path.of(args[0])));
        System.out.println("trustedEntry=" +
                store.isCertificateEntry(alias));
        System.out.println("isCA=" +
                (cert.getBasicConstraints() >= 0));
        System.out.println("timeValid=true");
        System.out.println("fingerprintApproved=" +
                fingerprint.equals(approvedCanon));
    }
}
```

Compile with Java 17+:

```bash
javac --release 17 -encoding UTF-8 TrustedRootAuditDemo.java
```

### 11.1. Providing Test Parameters

Use a Bash prompt to enter the test password:

```bash
printf "Test truststore password: "
read -rs TRUSTSTORE_PASSWORD
printf "\n"
export TRUSTSTORE_PASSWORD

APPROVED_CA_SHA256="$(sha256sum training-root.der | awk '{print $1}')"
export APPROVED_CA_SHA256
```

**Note:** the expected SHA-256 here is generated from the same file **strictly for a smoke test**. In production, it must come from an **independent approval channel** or signed manifest. Environment variables are not perfectly secret either; in production use a secret manager/OS-protected configuration.

Run:

```bash
java TrustedRootAuditDemo training-truststore.p12 training-root
```

**Verified stdout on OpenJDK 24.0.2:**

```text
fileExists=true
trustedEntry=true
isCA=true
timeValid=true
fingerprintApproved=true
```

### 11.2. What the Example Actually Proves

- The file exists and is a regular file at the time of checking.
- The alias is a **certificate entry**, not a private-key entry.
- `BasicConstraints` confirms the certificate carries the CA flag.
- `checkValidity()` verifies validity against the current date.
- The DER cert's fingerprint matches the supplied approved value.

**Does not prove:** that the approved value genuinely came from the PKI owner, that the certificate is unrevoked, that the TLS chain/hostname is valid, or that security policy was reviewed.

### 11.3. Why Not Put Password Strings Directly in Code?

Storing production passwords as literals like `"changeit"` or printing them to logs is inappropriate. The program reads from the environment **only to simplify the lab**, converts to `char[]` when loading `KeyStore`, and zeroes the array afterward.

Still, `System.getenv` produces a `String` that cannot be actively zeroized, and environment variables carry exposure risks. Production should use a secret-management mechanism aligned with organizational policy.

## 12. Complete Program 2 — Custom `TrustManagerFactory` and `SSLContext`

Create **`ApplicationTrustContextDemo.java`**:

```java
import java.nio.file.Path;
import java.security.KeyStore;
import java.util.Arrays;
import javax.net.ssl.SSLContext;
import javax.net.ssl.TrustManager;
import javax.net.ssl.TrustManagerFactory;
import javax.net.ssl.X509TrustManager;

public class ApplicationTrustContextDemo {
    public static void main(String[] args) throws Exception {
        if (args.length != 1)
            throw new IllegalArgumentException(
                    "truststore.p12");

        String secret = System.getenv("TRUSTSTORE_PASSWORD");
        if (secret == null)
            throw new IllegalStateException("Missing password");

        char[] password = secret.toCharArray();
        KeyStore store;
        try {
            store = KeyStore.getInstance(
                    Path.of(args[0]).toFile(), password);
        } finally {
            Arrays.fill(password, '\0');
        }

        TrustManagerFactory factory =
                TrustManagerFactory.getInstance(
                    TrustManagerFactory.getDefaultAlgorithm());

        factory.init(store);
        int count = 0;
        boolean found = false;

        for (TrustManager tm : factory.getTrustManagers()) {
            if (tm instanceof X509TrustManager x509) {
                found = true;
                count += x509.getAcceptedIssuers().length;
            }
        }

        SSLContext context = SSLContext.getInstance("TLS");
        context.init(
                null, factory.getTrustManagers(), null);

        System.out.println("x509ManagerFound=" + found);
        System.out.println("trustedIssuerCount=" + count);
        System.out.println("customContextInitialized=" +
                (context.getSocketFactory() != null));
    }
}
```

```bash
javac --release 17 -encoding UTF-8 ApplicationTrustContextDemo.java
java ApplicationTrustContextDemo training-truststore.p12
```

With the test truststore containing one root:

```text
x509ManagerFound=true
trustedIssuerCount=1
customContextInitialized=true
```

**Verified on OpenJDK 24.0.2.**

### 12.1. Why Is an App-Scoped Context Better?

`TrustManagerFactory.init(store)` explicitly specifies the trust material set. `context.init(null, factory.getTrustManagers(), null)` constructs a context for TLS clients configured to use it. It does not modify JDK `cacerts` or global `javax.net.ssl.trustStore`.

However:
- Initializing the context successfully **is not a TLS handshake**.
- The program has not yet verified a real server's certificate path.
- Hostname verification has not been enabled/tested in a real HTTPS client.
- CRL/OCSP policy has not been verified.
- A custom truststore **does not automatically merge** default public roots.

In real applications, you must **pass the context properly to the HTTP/TLS client** and ensure endpoint identification/hostname verification is not disabled.

### 12.2. Truststores Do Not Contain Private Signing Keys

`demo-issuer.p12` in the lab holds the CA's private key; **it must never be passed into the client program**. `training-truststore.p12` holds only the public certificate, matching the proper TLS trust scope.

## 13. Complete Program 3 — Verifying the Artifact File SHA-256

To guard against a truststore file being modified without authorization relative to the approved artifact, a digest gate check can be used.

Create **`TruststoreDigestGateDemo.java`**:

```java
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.util.HexFormat;

public class TruststoreDigestGateDemo {
    public static void main(String[] args) throws Exception {
        if (args.length != 1)
            throw new IllegalArgumentException(
                    "truststore.p12");

        String approved =
                System.getenv("APPROVED_STORE_SHA256");

        if (approved == null ||
                !approved.matches("[0-9A-Fa-f]{64}"))
            throw new IllegalStateException(
                    "Approved SHA-256 missing/invalid");

        Path path = Path.of(args[0]);
        if (!Files.isRegularFile(
                path, LinkOption.NOFOLLOW_LINKS))
            throw new IllegalStateException(
                    "Not regular non-symlink file");

        byte[] hash = MessageDigest.getInstance("SHA-256")
                .digest(Files.readAllBytes(path));

        String actual = HexFormat.of()
                .withUpperCase().formatHex(hash);

        System.out.println("regularFile=true");
        System.out.println("approvedDigest=" +
                actual.equalsIgnoreCase(approved));
    }
}
```

```bash
javac --release 17 -encoding UTF-8 TruststoreDigestGateDemo.java

APPROVED_STORE_SHA256="$(sha256sum training-truststore.p12 | awk '{print $1}')"
export APPROVED_STORE_SHA256

java TruststoreDigestGateDemo training-truststore.p12
```

**Verified stdout on the test truststore:**

```text
regularFile=true
approvedDigest=true
```

Try altering **a copy**, without touching the original file:

```bash
cp training-truststore.p12 tampered.p12
printf 'X' >> tampered.p12
java TruststoreDigestGateDemo tampered.p12
```

**Corresponding verified stdout:**

```text
regularFile=true
approvedDigest=false
```

### 13.1. A Hash Is Useful Only When the Approved Value Is Genuinely Trustworthy

If an attacker can alter both the `.p12` file and the expected hash, the program can still print `true`. In production, the expected hash must be bound to a **signed release manifest**, protected approval record, or a differently privileged control plane.

### 13.2. Symlinks and TOCTOU

`Files.isRegularFile(path, NOFOLLOW_LINKS)` rejects inputs that are symlinks at the final path component in the demo, though that is **not** a mandatory Java TLS requirement. Kubernetes ConfigMap/Secret projected volumes routinely use symlinks for atomic updates; real designs must verify the **real target/version/permissions** per deployment mechanism.

A **time-of-check/time-of-use (TOCTOU)** risk remains if the file is swapped after the hash check and before the application loads it. Protect via immutable images/mounts, directory permissions, and pipelines, not solely a single hash check.

## 14. Complete Program 4 — Inspecting the Runtime's Default Trust Managers

Create **`DefaultTrustManagerProbe.java`**:

```java
import java.security.KeyStore;
import javax.net.ssl.TrustManager;
import javax.net.ssl.TrustManagerFactory;
import javax.net.ssl.X509TrustManager;

public class DefaultTrustManagerProbe {
    public static void main(String[] args) throws Exception {
        TrustManagerFactory factory =
                TrustManagerFactory.getInstance(
                    TrustManagerFactory.getDefaultAlgorithm());

        factory.init((KeyStore) null);

        boolean found = false;
        boolean hasRoots = false;

        for (TrustManager tm : factory.getTrustManagers()) {
            if (tm instanceof X509TrustManager x509) {
                found = true;
                hasRoots |=
                    x509.getAcceptedIssuers().length > 0;
            }
        }

        System.out.println("x509ManagerFound=" + found);
        System.out.println("trustedIssuersPresent=" + hasRoots);
    }
}
```

```bash
javac --release 17 -encoding UTF-8 DefaultTrustManagerProbe.java
java DefaultTrustManagerProbe
```

**Verified stdout on OpenJDK 24.0.2 with no truststore override set:**

```text
x509ManagerFound=true
trustedIssuersPresent=true
```

The `trustedIssuersPresent` value is **not fixed** across all runtimes. If the `trustStore` property points to a nonexistent file or an empty store is supplied, it can be `false`.

A non-empty issuer set does not prove **TLS to any particular hostname** will succeed. Real TLS handshake/hostname/path validation must still be performed.

## 15. Least Privilege for the Truststore File and Parent Directories

**Protecting only write permissions on the file is not enough.** On many filesystems, a user with write access to the directory containing a file can replace that file via rename/delete, even if the old file is read-only.

Example:

```text
/opt/
  app/
    config/
      truststore.p12
      approved-manifest.json
```

You must protect:
- The **truststore file**;
- The **directory containing the file**;
- Any **parent directories** an attacker could rename/swap along the path;
- The **manifest** attesting the artifact;
- **Startup arguments/system properties** determining which path JSSE reads;
- CI/CD artifacts, container images, and deployment configurations.

Oracle's JDK 27 Security Properties File documentation also emphasizes protecting the parent-directory chain for included security configurations, since a user able to swap an included file or directory can make the JVM adopt an unapproved policy.

### 15.1. Linux — Checking Read-Only Permissions

```bash
ls -ld /opt /opt/app /opt/app/config
ls -l /opt/app/config/truststore.p12
namei -l /opt/app/config/truststore.p12
stat /opt/app/config/truststore.p12
```

These are **inspection commands**, not permission-modifying commands. `namei` may not be preinstalled on every distro.

Appropriate permission model:
- Admin/deployment owner owns the directories;
- Service user needs **read** on the truststore and **traverse** on the directories;
- Service user must not have **write/replace/delete** on the truststore or parent directories;
- Never grant `world-write` on security directories;
- Containers run as non-root service accounts with read-only filesystems/mounts where appropriate.

**Never** run `chmod -R 777` or `chown -R app:app` to fix `Permission denied` if doing so gives the application write permission to the truststore.

### 15.2. Windows — Inspecting NTFS ACLs

```powershell
icacls "C:\app\config\truststore.p12"
icacls "C:\app\config"
```

Inspect `Read`/`Modify`/`Write`/`Delete` permissions, inherited groups, owner, and directory-modification rights. A file's Read-only attribute **does not replace** NTFS ACLs/parent directory security.

### 15.3. Java Process Privileges

A Java client needs only to **read** the truststore or access trust material through a configured provider/HSM. It needs no permission to run `keytool -importcert`, `keytool -delete`, or edit `java.security` while handling requests.

If the application is exploited while the process has write access to the truststore, an attacker can establish a **persistent trust-policy change** affecting future connections.

## 16. Docker, Kubernetes, and Root CA Governance

### 16.1. Building Immutable Images

With Docker:
- Pin the JDK base image by version/digest;
- Use an app-scoped/versioned truststore file;
- Build the truststore from **approved CA certificates** in the build/release pipeline;
- Sign or verify release provenance;
- At runtime only mount/read the artifact;
- Never run `keytool -importcert -cacerts` on every container startup;
- Re-verify baseline roots and TLS security properties on every JDK upgrade.

Never keep a private CA signing key inside a Java client image.

### 16.2. Kubernetes ConfigMap vs. Secret

A **CA public certificate** is not a secret, yet the permission to **change it** is a security privilege.

- A ConfigMap can hold public roots if RBAC restricts who can edit it, admission/review controls exist, and mounts are read-only;
- Truststore passwords or private-key material belong in a secret manager/Kubernetes Secret per policy;
- A Kubernetes Secret does not guarantee provenance if unauthorized users can update the resource;
- Projected volumes can swap data via symlinks, requiring appropriate reload/version handling;
- Also protect deployment manifests/startup commands so an attacker cannot point JSSE to another store.

**Never** conclude a read-only mount protects you if an attacker still has permission to update the ConfigMap/Secret in the Kubernetes API control plane.

### 16.3. Versioned Rotation and Rollout

When trust anchors change, produce a **new truststore release** and roll out in a controlled fashion. Many TLS clients initialize their trust manager once and cache it; swapping a file beneath a running process does not guarantee active connections automatically pick up the new set. Without a reliable reload mechanism, **restart/roll out** workloads per policy.

## 17. Truststore Passwords, Secret Handling, and Sensitive Data

`cacerts` typically has the initial password `changeit`; **do not view that as a strong secret or sole authorization control**.

A PKCS#12 truststore can use a password for integrity verification and format/provider features. Even when holding only public certificates, **content integrity still matters**.

Never pass real passwords via process arguments:

```bash
# Anti-pattern, DO NOT use real passwords:
java -Djavax.net.ssl.trustStorePassword=production-password -jar app.jar
```

Solutions:
- Secret manager/HSM where appropriate;
- Config files with strict ACLs;
- Interactive prompts during administration;
- Programmatically initializing `KeyStore` and `SSLContext` from a protected secret source;
- Restrict access to process environments, command lines, CI logs, and crash dumps.

**Environment variables are not completely secret.** The demos use env vars solely to simplify test programs. `Arrays.fill(password, '\0')` clears the `char[]` array at one point, yet does not erase the `String` read from env or every copy in memory.

### 17.1. Truststore Password Differs from Private-Key Password

A private-key keystore must protect both the **confidentiality and integrity of private keys**. A CA truststore holding only public roots prioritizes **integrity, provenance, and modification control**, not merely hiding certificate bytes.

If an app only authenticates HTTPS servers, **never** supply a CA private key or mTLS client private key needlessly.

## 18. Approved Root CA Onboarding Workflow

### Step 1: Confirm the Need

Do not treat every TLS error as a missing root. Verify host/port, proxy, certificate chain, hostname/SAN, time, TLS provider, and algorithms.

### Step 2: Obtain the Certificate and Independent Expected Fingerprint

Obtain the public certificate from the PKI owner/official repository; receive the approved fingerprint via a separate channel or signed manifest.

### Step 3: Inspect Before Trusting

```bash
keytool -printcert -file corp-root.pem
```

Verify SHA-256 fingerprint, Subject/Issuer, `BasicConstraints` CA, `KeyUsage`, validity, algorithms, and service scope.

### Step 4: Import into a Dedicated Artifact

```bash
keytool -importcert \
  -alias corp-root-approved \
  -file corp-root.pem \
  -keystore app-truststore.p12 \
  -storetype PKCS12
```

This **writes to the specified application file**, not `-cacerts`. Perform it only once the certificate and change are approved. Let the tool prompt for password and confirmation. If a pipeline needs non-interactive import, **independent verification must happen beforehand**.

### Step 5: Verify After Importing

```bash
keytool -list -v -keystore app-truststore.p12 -storetype PKCS12
sha256sum app-truststore.p12
```

Record the CA fingerprint, artifact digest, version, and review record in a manifest with an independent signature/ACL.

### Step 6: Connection QA

- TLS to approved endpoints must succeed;
- DNS hostname verification must remain enabled;
- Endpoints using unapproved CAs must **not** be automatically trusted;
- If using a custom truststore, test required public roots too;
- Never fall back to `trust-all` when certificate path validation fails.

### Step 7: Release and Monitor

Deploy with least privilege; monitor truststore drift, failures, certificate expiry, and JDK security changes. Keep a rollback plan ready in case a new CA causes an outage.

## 19. Removing and Rotating a Root CA

When a private PKI transitions to a new root:
1. PKI owner publishes the new root and independent fingerprint;
2. Security approves the overlap policy;
3. Add the new root to a new truststore version;
4. Test old and new endpoints;
5. Cut over servers to the new chain;
6. After the policy window, remove the old root;
7. Verify the old CA is no longer trusted if required by policy.

Do not leave obsolete roots in the truststore forever merely out of fear of change.

Example **to run only on a managed copy**:

```bash
keytool -delete \
  -alias corp-root-obsolete \
  -keystore app-truststore.p12 \
  -storetype PKCS12
```

This modifies the actual file; **never run on a live shared `cacerts`** without change approval/backup/rollback. The alias is illustrative and must be verified in the store first.

### 19.1. If a Root Is Compromised

- Trigger incident response;
- Evaluate removing the trust anchor/chain and replacing affected certificates;
- Roll out the updated truststore policy with priority;
- Audit issuance, publication, write permissions, and logs;
- Do not merely wait for `NotAfter` since risk persists throughout the certificate's lifetime;
- Coordinate revocation and endpoint updates per PKI policy.

## 20. JDK Updates, Disabled Algorithms, and Trust Policy

JDK updates can **add or remove root CA certificates** and alter security properties. Two JDKs with the same major version from different builds/vendors must not be assumed to have identical truststores/policies.

Key security properties include:

```text
jdk.certpath.disabledAlgorithms
jdk.tls.disabledAlgorithms
ssl.TrustManagerFactory.algorithm
```

Configured in `<java.home>/conf/security/java.security` with JDK-dependent mechanisms.

**Never lower security** by removing algorithm restrictions just to make an old certificate work. Upgrade the server certificate/chain and use permitted algorithms/key sizes.

Some certificate-path rules apply **differently to trust anchors** than to intermediate certificates; do not infer from `checkValidity()` or a single `jdk.certpath.disabledAlgorithms` line that every criterion applies identically to roots.

### 20.1. Parent Directories of Security Properties

Oracle JDK 27 instructs protecting both **included files** and the **parent directory path** of security configurations. If an attacker can swap an included file or rename a directory, they can downgrade security policy.

The same principle applies to truststores:
- Control files and parent directories;
- Allow updates only from trusted pipelines/administrators;
- Protect startup properties so they cannot be pointed to a substitute file;
- Protect environment and deployment configs.

## 21. What Else Does TLS Validation Require Besides the Truststore?

| Condition | Must verify | Is adding a CA enough? |
|---|---|---|
| Trust anchor | Chain links to a trusted CA | Adding a CA alters the anchor set |
| Chain signatures | Certificates in chain have valid signatures | No |
| Time validity | `NotBefore`/`NotAfter` valid | No |
| Hostname/SAN | Connected host matches certificate identity | No |
| Extended Key Usage | Appropriate TLS server purpose | No |
| Algorithm constraints | Signature/key strength accepted | No |
| Revocation policy | CRL/OCSP or mechanism required by org | No |
| Endpoint ownership | App calls intended DNS/service/proxy | No |

**Never write an `X509TrustManager` succeeding unconditionally in `checkServerTrusted`**, or a `HostnameVerifier` always returning `true`. Such workarounds turn a certificate issue into a MITM vulnerability.

**`SSLContext.init(...)` succeeding does not prove a real handshake is verified.** You must test a TLS client using the new context, with full hostname checking and trust policy.

### 21.1. Revocation Must Not Be Assumed Always Enabled

A certificate being in the truststore does not prove every TLS connection checks OCSP/CRL. Revocation depends on provider, PKIX parameters, network settings, and policy. Check your application's requirements and exact JDK runtime; avoid claiming all JDKs check revocation identically by default.

## 22. Handling `PKIX path building failed` in Safe Order

When encountering a TLS error:

1. Identify the exact endpoint, DNS/port, and proxy;
2. Verify the server sends all required intermediate certificates;
3. Confirm hostname/SAN;
4. Confirm system clock and validity dates;
5. Inspect effective `javax.net.ssl.trustStore` and whether the file actually exists;
6. Check whether `jssecacerts` overrides `cacerts`;
7. Verify the CA fingerprint against approved PKI records;
8. Check `disabledAlgorithms` and certificate key strengths;
9. Check whether a custom `SSLContext` or provider is used;
10. Cross-check revocation/mTLS settings and security events;
11. Import a CA only after confirming the genuine need and receiving approval.

In staging you can use:

```bash
java -Djavax.net.debug=ssl,handshake,trustmanager -jar app.jar
```

Debug logs can contain hostnames, chain metadata, paths, and sensitive details, so restrict read access and disable them after diagnosis.

**A TLS error is never a reason to skip certificate authentication.**

## 23. TOCTOU, Signed Manifests, and Supply-Chain Integrity

A file hash matching at time T does not guarantee the file will not change at T+1. If the app runtime or an attacker can modify the file/symlink/parent directory after the hash check, a **time-of-check/time-of-use** race exists.

Trustworthy model:

```text
Approved CA inventory -- fingerprint (cert DER)
   |
   v
Signed build manifest -- truststore file SHA-256 + version + scope
   |
   v
Immutable artifact (image / read-only volume)
   |
   v
Application reads the approved truststore
   |
   v
Runtime monitoring / rollback / incident response
```

Expected digests must reside in a control plane/manifest that an attacker **cannot edit with the same privileges as the truststore**. If an attacker can alter both the file and the hash file, a simple hash comparison detects nothing.

Appropriate integrations:
- Protected CI/CD workflows and code review;
- Signed manifests/attestations;
- Immutable image digests and registry permissions;
- Kubernetes RBAC/admission control;
- Read-only filesystem and non-root processes;
- No write/rename permissions for the application service;
- Audit logs for CA onboarding/removal.

## 24. Decision Table

| Situation | Appropriate approach | Why |
|---|---|---|
| One Java service needs a private CA | App-scoped PKCS#12 truststore | Reduces blast radius |
| One specific outbound client needs a custom CA | Dedicated `SSLContext` for that client | Keeps policy unchanged elsewhere |
| Multiple services need an enterprise root | Centralized PKI/truststore management with approval | Provides unified governance |
| App needs both public and internal CAs | Merged approved store or scoped managers | Custom store does not auto-merge `cacerts` |
| Client needs mTLS certificate | Private-key keystore + `KeyManager` | Distinct from CA truststore |
| Server omits intermediate | Fix server chain or PKI config | Do not blindly import leaves |
| Root compromise | Remove root/rotate per incident plan | Prevents continuing to trust unsafe CA |
| JDK upgrade | Compare root baseline and crypto policy, run QA | Prevents unintended trust changes |
| Kubernetes projected truststore | RBAC, read-only volume, version/reload policy | Control plane can alter contents |
| Certificate with unverified fingerprint | **Do not import** | Risk of inserting fake CA |
| "Let all TLS certs pass" | **Forbidden** | Eliminates identity authentication |

## 25. Common Mistakes

| Misconception | Reality |
|---|---|
| "JEP 319 makes all CAs trustworthy." | No; it provides a default root set in applicable JDKs. |
| "A self-signed root is trustworthy enough." | Self-signing does not prove provenance. |
| "Public CA certs are not secret, so anyone may edit the truststore." | Integrity and modification rights are **highly sensitive**. |
| "A plausible-looking Subject `CN` is enough." | Can be spoofed; verify fingerprint independently. |
| "A fingerprint sent alongside the file is strong proof." | Not if the same channel allows altering both. |
| "Hashing `.p12` gives the root cert fingerprint." | No; file bytes differ from certificate DER. |
| "Since Java has `cacerts`, every HTTP client uses it." | Overrides, custom contexts/providers exist. |
| "`jssecacerts` always appends to `cacerts`." | SunJSSE prefers `jssecacerts`; it does not auto-merge. |
| "A nonexistent `trustStore` path falls back." | SunJSSE may create an empty trust manager. |
| "`changeit` is enough to protect `cacerts`." | No; ACLs/parent dirs/provenance matter. |
| "`chmod` readonly on the file is enough." | Parent directory may still grant replace rights. |
| "The service needs write access to the truststore to call HTTPS." | Normally needs read-only access. |
| "`-noprompt` is safe for any certificate." | Use only after independent verification/approval. |
| "A `PKIX` error always means missing root." | Can be chain, hostname, time, crypto constraints, or config. |
| "`checkValidity()` proves the PKI chain is trusted." | No; it checks only one cert's validity dates. |
| "Once `SSLContext` is initialized, the TLS server is trusted." | Handshake and hostname verification are still needed. |
| "Root in store means OCSP is always checked." | No; revocation depends on policy/provider. |
| "A Kubernetes Secret is immutable/trusted in provenance." | Users with update access can still alter the resource. |
| "Matching the truststore hash prevents all TOCTOU." | No; block file modification after the check. |
| "Upgrading the JDK leaves the root set unchanged." | JDK/vendor updates can add/remove roots and alter policies. |
| "Truststores hold the CA's private key." | No CA private key is needed to validate TLS. |

## 26. Pre-Release Security Checklist

- [ ] Clearly documented endpoint, environment, and reason the CA is needed?
- [ ] Public root certificate came from an authenticated PKI/CA owner?
- [ ] SHA-256 fingerprint verified **via an independent channel**?
- [ ] `BasicConstraints`, `KeyUsage`, validity, algorithms, and chain scope inspected?
- [ ] CA private key excluded from the truststore artifact?
- [ ] Security/app owner approved the trust boundary change?
- [ ] Truststore version/digest/signed manifest/provenance clearly tracked?
- [ ] Build pipeline verifies approved CA inputs before `importcert`?
- [ ] Application runtime cannot write/replace/rename the truststore?
- [ ] Parent directories, startup config, symlinks, and ownership controlled?
- [ ] Container/Kubernetes RBAC and image digests protected?
- [ ] Passwords absent from process args, Git, and logs?
- [ ] Effective default `trustStore`/`jssecacerts`/`cacerts` matches intent?
- [ ] Custom store does not inadvertently drop required public CA roots?
- [ ] TLS to authorized hosts succeeds with full chain + hostname checks?
- [ ] Negative test: unauthorized root/cert is rejected?
- [ ] Revocation, expiry, rotation, and incident response have owners?
- [ ] QA performed on JDK security updates and algorithm restrictions?
- [ ] Truststore drift alerts and rollback plan in place?

### Sample Review Comments

> "The root certificate was sent alongside its fingerprint in an unverified email. Before importing, verify the SHA-256 DER fingerprint against an **independently** approved PKI record, build a versioned truststore, and restrict write access."

Another comment:

> "The truststore file is read-only, yet the app UID has write access to the parent directory. Protect against replace/rename permissions, use a read-only mount, and isolate the release pipeline from runtime."

## 27. Review Questions with Answers

**1.** Which JEP in Java 10 relates to root CAs?

**Answer:** **JEP 319 — Root Certificates**.

**2.** Is a self-signed root certificate inherently trustworthy?

**Answer:** No. Trust is a policy decision requiring provenance.

**3.** Who should have permission to modify a production truststore?

**Answer:** Only an authorized administrative group/pipeline under change control; application processes normally have read-only access.

**4.** How does a SHA-256 certificate fingerprint differ from a file hash?

**Answer:** One identifies the DER cert; the other identifies the bytes of the truststore artifact.

**5.** Why is an independent fingerprint source needed?

**Answer:** Because an attacker can alter both the file and the fingerprint within the same insecure channel.

**6.** In what order does SunJSSE pick a truststore?

**Answer:** Explicit `javax.net.ssl.trustStore`, then `jssecacerts` if not explicit, then `cacerts`.

**7.** Does a nonexistent explicit `trustStore` file fall back to `cacerts`?

**Answer:** No. SunJSSE may create an empty truststore.

**8.** Does a custom `TrustManagerFactory.init(store)` automatically add public roots?

**Answer:** No; design an appropriate merged set or scoped contexts.

**9.** Does a client truststore need the root CA's private key?

**Answer:** No; the public CA certificate/trust anchor is sufficient.

**10.** Once a root CA is imported, can hostname checking be skipped?

**Answer:** No. Hostname/SAN must still be authenticated.

**11.** Does `cert.checkValidity()` verify the certificate chain or revocation?

**Answer:** Not yet. It checks only the certificate's validity dates.

**12.** Is setting `chmod` readonly on `truststore.p12` alone enough?

**Answer:** No; you must also control parent directories and path replacement rights.

**13.** Does a Kubernetes ConfigMap containing a public root CA require RBAC?

**Answer:** Yes. Permission to modify a CA in a ConfigMap is permission to alter the trust boundary.

**14.** Is `-noprompt` safe by default?

**Answer:** No. Use only when fingerprint/provenance was independently verified.

**15.** Why must real TLS be tested after initializing `SSLContext`?

**Answer:** Because `init` only confirms the context was created; chain, hostname, algorithm, and endpoint validation are still required.

**16.** What should be checked on a JDK update?

**Answer:** Root set, algorithm policies, provider/JSSE behavior, and impact on outbound services.

**17.** If a root is compromised, should you wait for expiration?

**Answer:** No. Trigger incident response, remove/replace trust per policy, and issue new certificates.

**18.** Does placing an expected hash file in the same writable directory as the truststore provide adequate protection?

**Answer:** No. An attacker can modify both; a signed/independent manifest and filesystem controls are needed.

## 28. Official Documentation

- [OpenJDK JEP 319 — Root Certificates](https://openjdk.org/jeps/319): goals of bringing root CA certificates into OpenJDK in Java 10.
- [Oracle JDK 10 Release Notes — JEP 319](https://www.oracle.com/java/technologies/javase/10-relnote-issues.html): root set history.
- [Oracle JDK 27 — JSSE Reference Guide](https://docs.oracle.com/en/java/javase/27/security/java-secure-socket-extension-jsse-reference-guide.html): default truststore selection, `TrustManagerFactory`, `SSLContext`, trust decisions.
- [Oracle JDK 25 — JSSE Reference Guide](https://docs.oracle.com/en/java/javase/25/security/java-secure-socket-extension-jsse-reference-guide.html): truststore configuration and still-applicable APIs.
- [Oracle JDK 24 — `keytool`](https://docs.oracle.com/en/java/javase/24/docs/specs/man/keytool.html): `-list -cacerts`, `-printcert`, `-importcert`, and `-delete`.
- [Oracle JDK 27 — Security Properties File](https://docs.oracle.com/en/java/javase/27/security/security-properties-file.html): `java.security`, disabled algorithms, and parent directory protection.
- [Oracle Java PKI Programmer's Guide](https://docs.oracle.com/en/java/javase/26/security/java-pki-programmers-guide.html): trust anchors, certification paths, algorithm constraints.
- [Oracle Java SE 25 — `KeyStore`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/security/KeyStore.html): certificate entries and private-key entries.
- [Oracle Java SE 25 — `TrustManagerFactory`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/net/ssl/TrustManagerFactory.html): creating trust managers from a truststore.
- [Oracle Java SE 25 — `SSLContext`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/net/ssl/SSLContext.html): application-scoped TLS contexts for clients.
- [Oracle Java SE 25 — `X509Certificate`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/security/cert/X509Certificate.html): `getEncoded`, `checkValidity`, `getBasicConstraints`.
- [Oracle Java SE 25 — `MessageDigest`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/security/MessageDigest.html): SHA-256.
- [Kubernetes — ConfigMap](https://kubernetes.io/docs/concepts/configuration/configmap/): distributing config must pair with RBAC/rollout.
- [Kubernetes — Good Practices for Secrets](https://kubernetes.io/docs/concepts/security/secrets-good-practices/): protecting passwords/sensitive keys.

**Conclusion:** JEP 319 made default root certificates easier to use in OpenJDK, yet **managing provenance and truststore modification rights** remains an active security responsibility. Import only CAs whose SHA-256 fingerprint was verified from an **independent** approved source, build clearly scoped truststores, protect both the file **and its parent directories**, keep runtime read-only, deploy via signed/versioned artifacts, and never fix TLS errors with trust-all or by disabling hostname verification.
