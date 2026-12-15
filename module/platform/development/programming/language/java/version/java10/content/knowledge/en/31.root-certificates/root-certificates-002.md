# The Role of the Root Certificate Set in OpenJDK Distributions

*Java 10 Topic — Root Certificates. This lesson explains **JEP 319 (Root Certificates)**, why an OpenJDK distribution needs a trusted root certificate set, how JSSE/PKIX uses trust anchors during TLS validation, the difference between `cacerts` and a custom truststore, and safe inspection/update workflows on Java 17+ and modern JDKs. Only currently applicable mechanisms are used; examples can be run with JDK 17 or later.*

## 1. Core Idea: Root Certificates Are the Starting Point of Trust

When a Java application calls an HTTPS API, the recipient cannot decide a "real server" simply because the remote party sends a certificate with the right domain name. An attacker can also generate a self-signed certificate and put any domain name in it.

To authenticate identity over X.509/TLS, the client needs a set of **trust anchors** chosen by trust policy. In the Web PKI model, a trust anchor is typically the **certificate of a Root Certification Authority (Root CA)**. The root certificate set in a JDK distribution is a default trust source used by Java through security components such as JSSE.

A certificate chain typically looks like:

~~~text
Truststore trusted by the client
  └─ Root CA (trust anchor, pre-selected)
       └─ Intermediate CA (intermediate CA certificate)
            └─ TLS server certificate (end-entity certificate)
                 └─ HTTPS Service: api.example.test
~~~

When connecting, the client must build/validate a valid path from the server certificate to a trusted trust anchor, check certificate constraints, and **verify the server's hostname** in the HTTPS context. Additional checks (such as revocation) depend on the security provider and configuration.

**Key point:** `cacerts` helps answer "which CAs does the JDK trust by default?", not "every server issued a certificate by these CAs is guaranteed to connect successfully."

## 2. What Did JEP 319 Change in Java 10?

**JEP 319 — Root Certificates**, delivered in **JDK 10**, contributed a set of root CA certificates with appropriate distribution rights into the OpenJDK source code.

### 2.1. Before JEP 319: OpenJDK Source Builds Did Not Necessarily Include Root CAs

Historically, OpenJDK source had an empty `cacerts` or lacked the public root set equivalent to certain vendor-packaged JDK binaries. Those building OpenJDK from source had to populate root certificates as an extra step; otherwise ordinary HTTPS connections could fail to build a default trust chain.

Practical consequences before this improvement:

- OpenJDK builds could lack trust anchors for common public HTTPS CAs.
- JSSE clients connecting to many websites/public APIs failed with `PKIX path building failed`.
- Packagers/operating systems had to supply a CA store or integrate with their own certificate repository.
- The exact same application code could produce different TLS results when switching JDK distributions.

### 2.2. Goals of JEP 319

JEP 319 open-sourced the Root CA certificates in the associated Java SE Root CA program to:

1. Provide a useful default set of trust anchors for **OpenJDK builds**.
2. Reduce TLS experience differences between OpenJDK and Oracle JDK.
3. Enable users to make HTTPS/TLS connections out of the box without manually hunting down every public CA.
4. Bring the certificate set transparently into the JDK build and maintenance process.

JEP 319 is a **JDK distribution/trust-resource improvement**, not a new TLS version, does not add a `RootCertificateManager` API in Java SE, and does not mean every OpenJDK distribution packages the exact same roots.

### 2.3. What Remains True in Modern JDKs

On JDK 17/21/25 and modern OpenJDK builds, a root CA set is typically packaged under `java.home/lib/security/cacerts` or an equivalent distribution mechanism. However, **the exact list changes over time, vendor, operating system, and security policy**.

**Do not** hardcode "OpenJDK has exactly N root certificates" or "every JDK uses the same `cacerts`." The right approach is to **inspect the JDK in your actual deployment**, update the JDK on a security schedule, and manage internal CAs separately when needed.

## 3. How Do Trust Anchor, Root Certificate, and Certificate Chain Differ?

| Concept | Role | In default truststore? |
| --- | --- | --- |
| **Root CA** | Top-level CA, usually self-signed, whose public key is selected as a trust anchor | May be present if part of the JDK/distribution's root program |
| **Trust anchor** | Established trust point for PKIX path validation | Usually represented by a trusted CA certificate; not every trust anchor must be a self-signed root |
| **Intermediate CA** | Intermediate CA that signs certificates below it, issued by a root or another CA | Usually provided by the server in the chain, or may be fetched/discovered per configuration |
| **Leaf/end-entity certificate** | Certificate identifying a specific server/client | Usually sent by the peer during the TLS handshake |
| **Private key** | Secret used to prove possession of the public key | **Not** in the default public root CA set |
| **Truststore** | Store of trusted certificates/anchors | `cacerts` or a file specified by the application |
| **Keystore containing private key** | Store of identity keys/certificate chain for a server or mTLS client | Separate from trusting public roots |

A self-signed certificate **is not automatically trusted** merely because its self-signature is valid. It is only trusted when you have an out-of-band reason to accept that CA's public key/fingerprint/policy.

### 3.1. Why Is the Root Usually Not in the Server-Sent Certificate Chain?

In many TLS deployments, the server sends the leaf and required intermediates, while the root is the trust point already held by the client. Having the server also send the root does not cause the client to trust the root automatically; the client must possess a trusted trust anchor from an independent source.

This avoids confusion when using tools that display the certificate chain: seeing a `Root CA` in the chain sent by the server **does not mean** that root is already in Java's truststore.

### 3.2. Not Every Certificate in a Keystore Is a Root CA

`KeyStore` is an API holding multiple entry types, such as `TrustedCertificateEntry` and `PrivateKeyEntry`. An application-created file may contain leaf, intermediate, or CA certificates, or even private keys if misused.

The JDK's `cacerts` is designed as a set of **CA trusted certificates**, yet when managing your own truststore you should inspect entry type, subject, issuer, Basic Constraints, Key Usage, fingerprint, and trust policy. Do not treat "a file ending in `.p12`" as proof it contains only public CAs.

## 4. What Happens When an HTTPS Application Uses the Default Truststore?

In SunJSSE/HotSpot, a standard Java HTTPS client relies on `SSLContext`, `TrustManagerFactory`, and `X509TrustManager`.

An overview flow:

~~~text
Application sends HTTPS request
      │
      ▼
TLS handshake receives leaf + intermediates from server
      │
      ▼
JSSE TrustManager / PKIX CertPath validation
      │
      ├─ Build path to a valid trust anchor
      ├─ Check signatures, validity period, CA/key usage, constraints
      ├─ Check algorithms/policies permitted by JDK
      └─ Perform revocation steps per applicable configuration
      │
      ▼
Hostname verification for the HTTPS endpoint
      │
      ├─ Policy met + valid chain → connection succeeds
      └─ Fails → TLS/HTTPS validation fails
~~~

Each security component performs checks per provider and protocol contracts. **Having a trust anchor available is a necessary condition for a typical PKIX path, not a sufficient condition for a secure HTTPS connection.**

### 4.1. A Root CA Confirms "Who Was Signed," Not Every Server Property

Even if the root is trusted, the client still checks:

- Does the chain link from the leaf through intermediates to the anchor?
- Are the signatures/algorithms allowed by the JDK?
- Is any certificate expired, not yet valid, or used outside its intended purpose?
- Are the intermediate CA's `BasicConstraints` and `KeyUsage` valid?
- Does the domain name in `subjectAltName` (SAN) match the target server?
- Are there other name constraints/algorithm constraints/distrust policies?
- If policy requires revocation, is the checking mechanism enabled and working?

**Do not** disable hostname verification to "fix a root certificate error." Doing so can cause the client to accept a server with the wrong identity, even if the chain is signed by a valid CA.

### 4.2. `PKIX path building failed` Does Not Always Mean the Root Is Missing

Common causes include:

- The Root CA is not trusted in the truststore that the **actual process** is using.
- The server forgot to send a required intermediate certificate.
- A custom truststore **replaced** the default roots list.
- A certificate/chain expired or violated policy/algorithm constraints.
- TLS interception/proxy replaced the certificate with an untrusted internal CA.
- A container/JDK differs from your local machine and has a different root list.
- Wrong truststore path; SunJSSE may initialize an empty truststore if the specified file does not exist.

Do not see the word "PKIX" and immediately import any server's leaf certificate into `cacerts`.

## 5. Where Is the JDK's `cacerts` Located?

On modern JDKs, `keytool` documentation describes:

~~~text
Linux/macOS:
  $JAVA_HOME/lib/security/cacerts

Windows:
  %JAVA_HOME%\lib\security\cacerts
~~~

In Java:

~~~java
String home = System.getProperty("java.home");
java.nio.file.Path cacerts =
        java.nio.file.Path.of(home, "lib", "security", "cacerts");
~~~

This is a **code snippet inside a method**, not a standalone program.

**Distinguish the paths:**

- `JAVA_HOME` in the shell may point to one JDK.
- `java.home` in the process points to the **actually running** runtime.
- `keytool` found via `PATH` may belong to a different JDK.
- A Docker container often has a different filesystem/JDK from the host.
- A Linux distribution may provide a file/symlink synchronized from the OS CA bundle.

Therefore, inspect the exact **binary and runtime image** running the application; do not infer from a terminal window on a developer's machine.

### 5.1. Read-Only Inspection

~~~bash
java -version
keytool -list -cacerts
~~~

`keytool -list -cacerts` reads the list of trusted certificates for the JDK providing `keytool`. It may prompt for an integrity password; if you omit the password when only viewing, the tool may warn that integrity was not verified.

If an administrator supplied the password via a secure environment variable:

~~~bash
keytool -list -cacerts -storepass:env CACERTS_PASS
~~~

The `:env` option is supported by current `keytool`, helping avoid putting passwords directly on the process command line.

**Do not** treat the documented default password (`changeit`) as an absolute administrative secret or proof of an unmodified JDK. It is the common initial password for `cacerts`; administrators may change it. The root CA file holds **public certificates**, and the password primarily serves keystore integrity verification—it does not protect private root CA keys because those keys are not distributed.

### 5.2. Viewing a Specific CA's Fingerprint

~~~bash
keytool -list -v -cacerts -alias some-ca-alias
~~~

`some-ca-alias` is an alias name that **must be replaced with an actual alias** from `keytool -list -cacerts`. Inspect the `SHA-256 fingerprint`, subject/issuer, validity period, and extensions. The fingerprint must be cross-checked with an **independent trusted source** when deciding to add a new trust anchor.

### 5.3. Do Not Hardcode the `cacerts` Format

The `cacerts` file may be created by a distributor in different formats, such as JKS or PKCS12 depending on build configuration. `KeyStore.getDefaultType()` in recent JDKs is typically `pkcs12`, yet **do not infer that every `cacerts` file is PKCS12**.

`keytool -cacerts` automatically uses the store recognized by the JDK. When creating a new custom truststore, you can specify the format explicitly, such as `-storetype PKCS12`, and declare it accurately in configuration.

## 6. In What Order Does JSSE Select the Default Truststore?

According to the **JDK 25 JSSE Reference Guide**, for SunJSSE when creating the default `TrustManager` without passing a custom `KeyStore`, the trust material lookup order is:

1. If `javax.net.ssl.trustStore` is set, try using the **specified file/path**.
2. If that property is not set, look for `java.home/lib/security/jssecacerts`.
3. If `jssecacerts` does not exist, look for `java.home/lib/security/cacerts`.
4. If none is found, the default trust material may be **an empty store**, depending on provider/context.

~~~text
Is javax.net.ssl.trustStore declared?
  ├─ Yes → use specified source (if file is wrong: may be empty truststore)
  └─ No
       ├─ Does java.home/lib/security/jssecacerts exist? → use that file
       ├─ Does java.home/lib/security/cacerts exist?    → use that file
       └─ No source?                                    → empty truststore
~~~

This is the behavior of the **SunJSSE reference implementation**. A custom security provider/framework/OS integration may apply a different mechanism; do not turn this order into a universal claim for every TLS library or non-HotSpot JVM.

### 6.1. Why Does `jssecacerts` Take Precedence?

`jssecacerts` lets you configure a set of trust anchors **specifically for JSSE/TLS** without modifying `cacerts` (which may also be used by other security components). When this file exists, it is consulted before `cacerts`.

That can cause a surprise: adding a `jssecacerts` containing only an internal CA makes the application stop trusting public HTTPS sites it previously trusted. The cause is **replacing the trust list**, not "TLS randomly flaking out."

### 6.2. A Custom Truststore Does Not Automatically Merge with `cacerts`

When running:

~~~bash
java -Djavax.net.ssl.trustStore=/opt/app/trust.p12 \
     -Djavax.net.ssl.trustStoreType=PKCS12 \
     -jar app.jar
~~~

SunJSSE selects the specified truststore for the default trust manager under the corresponding configuration policy. It **does not** by default merge in public roots from `cacerts`.

If an application needs both public CA roots and an internal CA, there are controlled options:

- Create a **copy** of a managed root CA truststore and add the verified internal CA.
- Build a custom `TrustManager`/`SSLContext` to combine the appropriate trust sources with strict checks.
- Use distro/enterprise CA management with a standard workflow and tested container images.
- If the application calls only internal endpoints, a custom truststore with **only the needed internal CAs** may be appropriate and limits trust scope.

Do not create a truststore with an option to trust "all certificates" just to keep public HTTPS connections working.

### 6.3. A Property Pointing to a Nonexistent File Is a Dangerous Error

Example:

~~~bash
java -Djavax.net.ssl.trustStore=/not/a/real/file.p12 MyApp
~~~

Under current SunJSSE, when the property is set yet the file does not exist, it may initialize an **empty truststore**, without automatically falling back to `cacerts`.

Consequence: many TLS connections start failing, even though the JDK still has a valid `cacerts`. Check mount paths, file permissions, initialization logs, and actual JVM configuration **before** assuming "the CA was deleted."

### 6.4. Configuration Timing Matters

Set `-Djavax.net.ssl.trustStore=...` and related properties **at JVM startup**, before the default JSSE context/trust managers are initialized. Calling `System.setProperty` late after TLS clients/factories have cached `SSLContext` may not change the behavior of existing clients.

In code requiring different trust policies per endpoint, create separate `SSLContext` instances with `TrustManagerFactory` initialized using verified truststores.

## 7. Java 17+ Program to Inspect Trust Anchors Used by JSSE

**Goal:** Make no Internet calls; only observe `cacerts`/`jssecacerts` on the actual runtime, the default `TrustManagerFactory`, and an isolated internal CA truststore. The program is a **read-only** exercise and does not modify the JDK.

### 7.1. Complete Java File

~~~java
// File: OpenJdkRootCaDemo.java
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.KeyStore;
import java.security.cert.X509Certificate;
import java.util.Arrays;
import javax.net.ssl.TrustManager;
import javax.net.ssl.TrustManagerFactory;
import javax.net.ssl.X509TrustManager;

public final class OpenJdkRootCaDemo {
    static X509TrustManager manager(KeyStore trustStore) throws Exception {
        TrustManagerFactory factory = TrustManagerFactory.getInstance(
                TrustManagerFactory.getDefaultAlgorithm());
        factory.init(trustStore);
        return Arrays.stream(factory.getTrustManagers())
                .filter(X509TrustManager.class::isInstance)
                .map(X509TrustManager.class::cast)
                .findFirst().orElseThrow();
    }

    public static void main(String[] args) throws Exception {
        Path security = Path.of(System.getProperty("java.home"),
                "lib", "security");
        System.out.println("cacerts file exists = "
                + Files.isRegularFile(security.resolve("cacerts")));
        System.out.println("jssecacerts file exists = "
                + Files.isRegularFile(security.resolve("jssecacerts")));
        System.out.println("explicit trustStore property set = "
                + (System.getProperty("javax.net.ssl.trustStore") != null));

        X509TrustManager defaults = manager(null);
        System.out.println("default trusted issuer entries > 0 = "
                + (defaults.getAcceptedIssuers().length > 0));

        char[] password = System.getenv("DEMO_TRUSTSTORE_PASSWORD")
                .toCharArray();
        KeyStore custom = KeyStore.getInstance("PKCS12");
        try (var input = Files.newInputStream(Path.of(args[0]))) {
            custom.load(input, password);
        }
        System.out.println("custom truststore size = " + custom.size());
        System.out.println("custom entry is certificate = "
                + custom.isCertificateEntry("demo-root"));

        X509Certificate root = (X509Certificate)
                custom.getCertificate("demo-root");
        System.out.println("custom certificate is CA = "
                + (root.getBasicConstraints() >= 0));
        System.out.println("custom certificate subject = "
                + root.getSubjectX500Principal());
        X509TrustManager customManager = manager(custom);
        System.out.println("custom trusted issuer entries = "
                + customManager.getAcceptedIssuers().length);
    }
}
~~~

**Explanation:**

- `java.home` is the running runtime, not necessarily equal to the shell's `JAVA_HOME`.
- `Files.isRegularFile` only checks whether the file exists; it does not confirm which file JSSE chooses.
- `manager(null)` instructs `TrustManagerFactory` to use the **default trust material** according to provider and system properties.
- `getAcceptedIssuers()` gives a view of the issuer certificates advertised by the trust manager; it **does not** prove every certificate chain to those issuers is accepted by JSSE under all contexts/policies.
- `custom.isCertificateEntry` and `getBasicConstraints` illustrate checking a CA inside a custom truststore.
- `custom.load(input, password)` opens a **test PKCS12 truststore** using an environment password. In production, protect credential sources via the system's secret management; do not hardcode private-key passwords.

The program takes **one** argument: the path to the PKCS12 truststore containing only the demo CA created in Section 8.

### 7.2. Compile

~~~bash
javac --release 17 OpenJdkRootCaDemo.java
~~~

Requires a JDK with a Java 17+ compiler and Java SE modules including `java.base` and `java.management`? In this program only `java.base` is used, requiring no extra modules or libraries.

### 7.3. Testing Default and Custom Truststore

After creating `demo-trust.p12` with `keytool` per Section 8 and setting:

~~~bash
export DEMO_TRUSTSTORE_PASSWORD='local-demo-only-382'
~~~

run:

~~~bash
java OpenJdkRootCaDemo demo-trust.p12
~~~

Result observed on **JDK 24 in the test environment**:

~~~text
cacerts file exists = true
jssecacerts file exists = false
explicit trustStore property set = false
default trusted issuer entries > 0 = true
custom truststore size = 1
custom entry is certificate = true
custom certificate is CA = true
custom certificate subject = CN=Demo Root CA, OU=Training, O=Local Only
custom trusted issuer entries = 1
~~~

On other JDKs and containers, `jssecacerts` may exist, `cacerts` may be replaced by another mechanism, and the number of trusted issuers will vary. Do not treat this exact output as a portable test across every JDK distribution.

Using properties to select a custom truststore:

~~~bash
java -Djavax.net.ssl.trustStore=demo-trust.p12 \
     -Djavax.net.ssl.trustStoreType=PKCS12 \
     -Djavax.net.ssl.trustStorePassword=local-demo-only-382 \
     OpenJdkRootCaDemo demo-trust.p12
~~~

In the local test run, `explicit trustStore property set` changed to `true`, and the default JSSE TrustManager was initialized with the custom truststore. The password shown here is **only an illustrative string for the temporary demo file**, not a pattern for putting real secrets on the command line; in production use secret management and secure password provisioning.

**Note:** The program prints the boolean `default trusted issuer entries > 0` rather than a count. When testing a missing truststore file with SunJSSE, the value may be `false`; real applications must treat a missing file configuration as a deployment error, not "automatically skip TLS checks."

## 8. Creating an Isolated Simulated Root CA for Learning Without Touching `cacerts`

**Only in an isolated demo directory.** All certificates/private keys are generated by `keytool` for testing purposes with short lifetimes. **Do not** place this root CA/private key into production environments, do not put the CA's private key into application artifacts, and do not treat an auto-generated CA as trustworthy outside the experiment.

### 8.1. Generate a CA with `keytool`

Create a demo directory and run there. Bash example:

~~~bash
export DEMO_TRUSTSTORE_PASSWORD='local-demo-only-382'

keytool -genkeypair \
  -alias demo-ca \
  -keyalg RSA -keysize 2048 -validity 7 \
  -dname 'CN=Demo Root CA, OU=Training, O=Local Only' \
  -ext 'BC=ca:true' \
  -ext 'KU=keyCertSign,cRLSign' \
  -keystore demo-root.p12 -storetype PKCS12 \
  -storepass:env DEMO_TRUSTSTORE_PASSWORD \
  -keypass:env DEMO_TRUSTSTORE_PASSWORD
~~~

Here `demo-root.p12` contains the **CA's private key** and self-signed certificate. It is not a truststore to distribute to clients because it holds the private key.

### 8.2. Export the Public Certificate

~~~bash
keytool -exportcert -rfc \
  -alias demo-ca \
  -keystore demo-root.p12 \
  -storepass:env DEMO_TRUSTSTORE_PASSWORD \
  -file demo-root.pem
~~~

`demo-root.pem` is a **public certificate**, containing no CA private key. Yet a public certificate does not automatically become trusted; you must verify its fingerprint/source per policy before importing into a real system. In a self-generated test, we know the source because we just created the CA in an isolated workspace.

### 8.3. Import into a Dedicated Test Truststore

~~~bash
keytool -importcert -noprompt \
  -alias demo-root \
  -file demo-root.pem \
  -keystore demo-trust.p12 -storetype PKCS12 \
  -storepass:env DEMO_TRUSTSTORE_PASSWORD
~~~

The import command creates `demo-trust.p12` in the current directory. `-noprompt` is **only appropriate in a demo with a CA you created yourself and whose source is known**. Do not use `-noprompt` to trust an external CA without checking its fingerprint, because importing a CA is a security-sensitive decision.

Inspect:

~~~bash
keytool -list \
  -keystore demo-trust.p12 \
  -storetype PKCS12 \
  -storepass:env DEMO_TRUSTSTORE_PASSWORD
~~~

Output in the test environment shows **1 `trustedCertEntry`** named `demo-root`. The SHA-256 fingerprint belongs to the randomly generated certificate and changes on every run, so **do not** hardcode it into lessons or CI.

### 8.4. On Windows PowerShell

Replace the `export ...` line with:

~~~powershell
$env:DEMO_TRUSTSTORE_PASSWORD = 'local-demo-only-382'
~~~

The `keytool` commands above keep the same meaning; when line continuation is needed, PowerShell uses the shell's backtick instead of `\` in bash, or write each command on **one line**.

**Clean up the demo after learning:** delete the `.p12` files and private keys created for testing inside the **exact demo directory**. Do not run broad delete commands pointing at `JAVA_HOME` or an application's truststore.

## 9. Proving Trust Anchors Affect Real TLS: Local HTTPS Handshake

This section creates a test CA, uses it to **sign a localhost leaf certificate**, and runs a TLS handshake over **loopback**. No external websites are called and no public CAs are used.

**Goal:** Prove that the root CA set in the client truststore determines whether the PKIX path is trusted, even when application code and the server certificate remain unchanged.

~~~text
Local CA (private key only in demo directory)
    └─ signs server leaf: SAN=dns:localhost
           └─ SSLServerSocket bound 127.0.0.1

Java client 1: SSLContext.getDefault()
    └─ lacks test CA → handshake rejected

Java client 2: SSLContext using client-trust.p12
    └─ has test CA → handshake succeeds
~~~

### 9.1. Preparing the Certificate Chain with `keytool`

In a **new demo directory** (independent from the files in Section 8), using bash:

~~~bash
export DEMO_TLS_PASS='local-tls-demo-only'

# 1. Generate test root CA with certificate-signing capability.
keytool -genkeypair -alias root \
  -keyalg RSA -keysize 2048 -validity 7 \
  -dname 'CN=Training CA, O=Local Only' \
  -ext 'BC=ca:true' -ext 'KU=keyCertSign,cRLSign' \
  -keystore ca.p12 -storetype PKCS12 \
  -storepass:env DEMO_TLS_PASS -keypass:env DEMO_TLS_PASS

# 2. Generate localhost server keypair.
keytool -genkeypair -alias server \
  -keyalg RSA -keysize 2048 -validity 3 \
  -dname 'CN=localhost, O=Local Only' \
  -ext 'SAN=dns:localhost' \
  -keystore server.p12 -storetype PKCS12 \
  -storepass:env DEMO_TLS_PASS -keypass:env DEMO_TLS_PASS

# 3. Export public root certificate.
keytool -exportcert -alias root -rfc \
  -file root.pem -keystore ca.p12 \
  -storepass:env DEMO_TLS_PASS

# 4. Server generates CSR.
keytool -certreq -alias server \
  -file server.csr -keystore server.p12 \
  -storepass:env DEMO_TLS_PASS

# 5. Root CA signs leaf, preserving SAN localhost and serverAuth purpose.
keytool -gencert -alias root \
  -infile server.csr -outfile server.crt \
  -keystore ca.p12 -storepass:env DEMO_TLS_PASS \
  -ext 'SAN=dns:localhost' \
  -ext 'KU=digitalSignature,keyEncipherment' \
  -ext 'EKU=serverAuth' -validity 2

# 6. Import public root and reply into server keystore.
keytool -importcert -noprompt -alias training-root \
  -file root.pem -keystore server.p12 \
  -storepass:env DEMO_TLS_PASS

keytool -importcert -noprompt -alias server \
  -file server.crt -keystore server.p12 \
  -storepass:env DEMO_TLS_PASS

# 7. Create a dedicated truststore for the client, containing only the public CA.
keytool -importcert -noprompt -alias training-root \
  -file root.pem -keystore client-trust.p12 \
  -storetype PKCS12 -storepass:env DEMO_TLS_PASS
~~~

**Safety notes:**

- `ca.p12` contains the **root CA private key**: for testing only, never copy into a client image.
- `server.p12` contains the **server private key**; used for the TLS server side, do not copy into the client truststore.
- `client-trust.p12` contains only the test CA's public certificate.
- `-noprompt` is used only because you are generating all certificates yourself inside a sandbox; production workflows must require fingerprint verification, approval, and provenance.
- Certificates have short validity of a few days to limit test risk; do not use expired certificates in production.
- If re-running, use a new empty directory; old aliases/files can cause `keytool` to report existing entries or mismatched chains.

### 9.2. Complete Java 17+ File — Local TLS Server and Two Clients

~~~java
// File: LocalTlsTrustDemo.java
import java.net.InetAddress;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.KeyStore;
import java.util.concurrent.atomic.AtomicBoolean;
import javax.net.ssl.*;

public final class LocalTlsTrustDemo {
    private static final char[] PASS =
            System.getenv("DEMO_TLS_PASS").toCharArray();

    private static KeyStore store(String name) throws Exception {
        KeyStore value = KeyStore.getInstance("PKCS12");
        try (var input = Files.newInputStream(Path.of(name))) {
            value.load(input, PASS);
        }
        return value;
    }

    private static SSLContext serverContext(String path) throws Exception {
        KeyManagerFactory factory = KeyManagerFactory.getInstance(
                KeyManagerFactory.getDefaultAlgorithm());
        factory.init(store(path), PASS);
        SSLContext context = SSLContext.getInstance("TLS");
        context.init(factory.getKeyManagers(), null, null);
        return context;
    }

    private static SSLContext clientContext(String path) throws Exception {
        TrustManagerFactory factory = TrustManagerFactory.getInstance(
                TrustManagerFactory.getDefaultAlgorithm());
        factory.init(store(path));
        SSLContext context = SSLContext.getInstance("TLS");
        context.init(null, factory.getTrustManagers(), null);
        return context;
    }

    private static boolean connect(SSLContext context, int port)
            throws Exception {
        try (SSLSocket socket = (SSLSocket)
                context.getSocketFactory().createSocket(
                        "localhost", port)) {
            socket.setSoTimeout(5000);
            SSLParameters params = socket.getSSLParameters();
            params.setEndpointIdentificationAlgorithm("HTTPS");
            socket.setSSLParameters(params);
            socket.startHandshake();
            return true;
        } catch (SSLHandshakeException expected) {
            return false;
        }
    }

    public static void main(String[] args) throws Exception {
        SSLContext server = serverContext(args[0]);
        SSLContext trusted = clientContext(args[1]);
        AtomicBoolean accepted = new AtomicBoolean(false);

        try (SSLServerSocket listener = (SSLServerSocket)
                server.getServerSocketFactory().createServerSocket(
                        0, 5, InetAddress.getByName("127.0.0.1"))) {
            listener.setSoTimeout(5000);
            Thread serverThread = new Thread(() -> {
                for (int i = 0; i < 2; i++) {
                    try (SSLSocket socket = (SSLSocket)
                            listener.accept()) {
                        socket.setSoTimeout(5000);
                        socket.startHandshake();
                        if (i == 1) {
                            accepted.set(true);
                        }
                    } catch (Exception ignored) {
                        // First handshake is expected to fail at client side.
                    }
                }
            }, "tls-test-server");
            serverThread.start();

            boolean defaultWorked = connect(SSLContext.getDefault(),
                    listener.getLocalPort());
            boolean customWorked = connect(trusted,
                    listener.getLocalPort());
            serverThread.join(6000);

            System.out.println("default trust rejected local CA = "
                    + !defaultWorked);
            System.out.println("custom trust accepted signed server = "
                    + customWorked);
            System.out.println("server handshake completed = "
                    + accepted.get());
            System.out.println("server thread terminated = "
                    + !serverThread.isAlive());
        }
    }
}
~~~

### 9.3. Running the Test

~~~bash
javac --release 17 LocalTlsTrustDemo.java
java LocalTlsTrustDemo server.p12 client-trust.p12
~~~

**Stdout verified on OpenJDK/HotSpot JDK 24:**

~~~text
default trust rejected local CA = true
custom trust accepted signed server = true
server handshake completed = true
server thread terminated = true
~~~

**Explanation:**

1. The server was issued a leaf certificate from the **demo-generated internal CA**.
2. `SSLContext.getDefault()` does not contain the newly generated CA in default roots, so the first client rejects the certificate chain.
3. The second client creates a `TrustManagerFactory` from `client-trust.p12`. The chain is validated to the internal trust anchor; `SSLParameters.setEndpointIdentificationAlgorithm("HTTPS")` also enables hostname verification, matching SAN `localhost`.
4. The server completes the second client's handshake and the test thread terminates.
5. **No public network requests**: the server binds to loopback and uses an OS-assigned random port.

This is **a test proving trust anchors affect TLS**, not production server source code. The `catch (Exception ignored)` block is intentionally only in the test server thread because the first handshake is expected to fail; production code must not silently swallow all TLS exceptions.

### 9.4. What the Test Does *Not* Prove

- Does not prove the test CA is reputable enough to issue public certificates.
- Does not prove `cacerts` in every JDK has the exact same root CA set.
- Does not verify certificate revocation via CRL/OCSP.
- Does not test proxies, TLS interception, mutual TLS, or certificate pinning.
- Does not recommend importing an arbitrary server's certificate into global `cacerts`.

**What is proven:** simply changing the client truststore can cause the same server certificate to be rejected or trusted depending on the root CA anchor and validation policy.

## 10. Distinguishing Truststore (Trusting Others) from Keystore (Your Own Identity)

| Aspect | Client truststore | Server/client identity keystore |
| --- | --- | --- |
| Purpose | Decides which CAs/peers are trusted | Provides private key and certificate chain to prove identity |
| Typical contents | `TrustedCertificateEntry` of root/internal CAs | `PrivateKeyEntry` + chain |
| JSSE class | `TrustManagerFactory` | `KeyManagerFactory` |
| Property | `javax.net.ssl.trustStore` | `javax.net.ssl.keyStore` |
| Demo example | `client-trust.p12` | `server.p12` |
| Requires private key? | **No** for public root trust anchors | **Yes** for the server to prove identity |
| Used for mTLS? | Trusts the CA that issued the client certificate on the server side | Client supplies certificate and private key on the client side |

A Java application making standard HTTPS calls **does not need a client private key** if the endpoint does not require mTLS. However, it does need a mechanism to verify the TLS server, typically a `TrustManager` with an appropriate set of trusted CA roots.

**Do not place a root CA private key into a truststore/client image.** A root CA private key is an extremely sensitive asset reserved strictly for tightly protected CA processes.

## 11. OpenJDK Distributors, Operating Systems, and Containers Can Have Different CA Sets

**"OpenJDK" describes a JDK project/source codebase**, not a guarantee that every binary packaged by every vendor has a byte-for-byte identical truststore.

Differences can occur in:

- CAs added/removed across JDK CPU/PSU updates.
- Root program policies and license/distribution terms.
- OS packages with mechanisms syncing OS root CAs into Java `cacerts`, sometimes using symlinks or update scripts.
- Minimal container base images, runtimes built with `jlink`, or custom distributions with different packaging.
- Enterprise images with internal root CAs or custom truststores.
- Security properties `jdk.certpath.disabledAlgorithms` or `jdk.security.caDistrustPolicies` that may reject certain chains even when the certificate is present on disk.
- DNS/hostname rules, network proxies, or custom security providers.

### 11.1. Why Does the JDK "Work" on a Laptop and "Fail" in a Container?

Example:

~~~text
Developer laptop:
  Java runtime A
  cacerts contains Root CA X
  → HTTPS works

Production container:
  Java runtime B (different distribution/image)
  cacerts lacks X or property points to custom truststore
  → PKIX validation failed
~~~

Do not just compare `java -version` output on a developer machine. Diagnose using the **actual image/container**:

~~~bash
java -version
which java
which keytool
keytool -list -cacerts
~~~

The `which` command is for bash/Linux; PowerShell can use `Get-Command java` and `Get-Command keytool`. Also inspect `System.getProperty("java.home")` inside the process, not just `JAVA_HOME`.

### 11.2. Do Not Automatically Equate the OS CA Store with the JVM Truststore

Many environments have both an OS certificate bundle and Java `cacerts`. Whether that JDK syncs OS roots, uses a symlink, or uses SunJSSE defaults is **distribution/build-specific**. There is no Java SE rule saying "adding a CA to the OS makes all Java applications trust it immediately."

For example, importing a CA with an OS administrative command while a Java container still uses a separate/older `cacerts` file is a common deployment mistake.

### 11.3. Update Roots via Pipeline, Not Ad-Hoc Edits to Running Containers

If you need to trust an additional internal CA:

1. Verify the certificate and SHA-256 fingerprint from an independent administrative channel.
2. Use image-build configuration/secure secrets to generate a truststore with provenance.
3. Ensure needed public roots are not accidentally removed (if the app uses both public and internal HTTPS).
4. Run integration tests against real endpoints in a controlled environment.
5. Build/publish an immutable image version and perform a rolling rollout.
6. Maintain a rollback plan and root CA revocation procedure if trust is lost.

Do not `kubectl exec` into a pod and randomly edit `cacerts`: the change is hard to reproduce, can be lost on restart, and is hard to audit.

## 12. Dynamic Trust Policies: Adding a Root Does Not Exempt Certificate Checks

**JDK security policies continue to change across updates.** For example, a root CA may still appear in the certificate set, yet a JDK build applies a **distrust** policy to certain CAs or to certificates issued within a certain timeframe.

Properties worth knowing:

~~~text
jdk.certpath.disabledAlgorithms
jdk.tls.disabledAlgorithms
jdk.security.caDistrustPolicies
~~~

They are typically defined in:

~~~text
$JAVA_HOME/conf/security/java.security
~~~

### 12.1. `jdk.certpath.disabledAlgorithms`

Restricts algorithms/signatures and key sizes not accepted during certificate path validation by policy. A chain signed with a weak algorithm can be rejected even if the corresponding root public key is already in the truststore.

### 12.2. `jdk.tls.disabledAlgorithms`

Restricts TLS protocols/cipher suites/algorithms that JSSE is allowed to use. Simply having a chain to the right root does not guarantee a TLS handshake will succeed if the server only accepts a disabled protocol/cipher.

### 12.3. `jdk.security.caDistrustPolicies`

Modern security-updated JDKs may have policies rejecting certificate chains based on specific CAs and specific conditions. **Do not** treat "root is in `cacerts` → always trusted" as an invariant rule.

Do not "fix" errors by deleting new security policies from `java.security` or enabling obsolete algorithms without risk assessment/approval. Usually you should fix the certificate deployment or update the trust chain under an approved CA.

### 12.4. Revocation Is a Separate Policy

A certificate may have been revoked. CRL/OCSP checking in JSSE depends on provider, API, and policy configuration; **do not assume simply having `cacerts` means revocation checking is enabled and complete**.

For systems with high compliance requirements, define revocation/timeout/failure-mode policies based on the exact JDK's JSSE documentation and PKI governance processes.

## 13. Handling Truststores for Internal CAs Without Breaking Public Trust

### 13.1. Approach 1: Dedicated Truststore Only for an Internal Service

A client calling only an internal service can create a dedicated `SSLContext`:

~~~java
KeyStore trust = KeyStore.getInstance("PKCS12");
try (var input = java.nio.file.Files.newInputStream(
        java.nio.file.Path.of("/opt/app/internal-trust.p12"))) {
    trust.load(input, password);
}

TrustManagerFactory tmf = TrustManagerFactory.getInstance(
        TrustManagerFactory.getDefaultAlgorithm());
tmf.init(trust);

SSLContext internal = SSLContext.getInstance("TLS");
internal.init(null, tmf.getTrustManagers(), null);
~~~

The snippet above sits **inside a method** with `password` as a `char[]` provided by a secret manager. It is not a standalone program because it lacks application imports/exception handling. Use `internal` only for HTTP/TLS clients targeting the internal service; keep the default `SSLContext` for public endpoints if needed.

### 13.2. Approach 2: A Truststore File Containing Both Public Roots and the Internal Root

If an application needs both public CAs and private PKI, you can build a CA truststore artifact **intentionally combined** from the distributed public trust anchor set, then add the internal CA after verification.

Keep in mind:

- Import into a **separate file** so you do not corrupt the running JDK.
- Test TLS to both public and internal endpoints.
- Manage the lifecycle/rotation of the internal CA.
- When the JDK releases root/distrust updates, rebuild the combined store from a controlled source. Do not leave the combined store static forever, or it will miss new root trust changes.
- Do not import individual server **leaf** certificates as a long-term workaround when a managed private enterprise CA already exists.

### 13.3. Approach 3: OS/Distribution Trust Management

Some Linux JDK distributions integrate with OS CA management. Use this approach if the vendor clearly documents it and integration tests confirm the Java process actually picks up the new CA.

Do not infer that every container JDK follows a `/etc/ssl/certs` symlink: verify each image.

### 13.4. What Not to Do

~~~java
// Dangerous idea example — DO NOT use:
// X509TrustManager checkServerTrusted(...) { /* checks nothing */ }
~~~

A "trust all" `TrustManager` defeats the purpose of PKIX and can create a man-in-the-middle vulnerability. Likewise, do not disable hostname verification or turn on an "insecure" HTTPS client option in production to avoid certificate errors.

## 14. Troubleshooting: When an OpenJDK Application Reports a TLS/PKIX Error

### Step 1 — Identify the Actual Process/Runtime

Record:

~~~text
java.version
java.vendor
java.home
javax.net.ssl.trustStore
javax.net.ssl.trustStoreType
~~~

Do not log the truststore password. Inspect properties using diagnostics from the actual process or an identical runtime. Avoid using `keytool` from a different JDK to inspect the CA set.

### Step 2 — Check Which Truststore Is Being Selected

SunJSSE order: explicit property → `jssecacerts` → `cacerts`. Verify file existence, read permissions, format, and certificate contents.

### Step 3 — Check the Server-Side Chain

In an environment with OpenSSL:

~~~bash
openssl s_client -connect api.example.test:443 \
  -servername api.example.test -showcerts
~~~

This is a diagnostic example targeting a hostname **that must be replaced with a host you are authorized to test**. Do not draw conclusions solely from OpenSSL's `Verify return code` because OpenSSL may use a **different truststore than the JDK**. The command mainly shows which chain the server presents and whether an intermediate is missing.

### Step 4 — Enable JSSE Logs in a Controlled Environment

~~~bash
java -Djavax.net.debug=ssl,handshake,trustmanager \
     -jar app.jar
~~~

This command enables TLS debugging on HotSpot; logs can be very verbose and contain sensitive details about endpoints/handshakes. Do not leave it enabled indefinitely in production or upload logs containing secrets to uncontrolled locations.

`javax.net.debug` is for **JSSE/TLS**, distinct from `-Xlog:handshake` for VM thread handshakes.

### Step 5 — Distinguish Error Categories

| Symptom | Likely cause | What to check |
| --- | --- | --- |
| `PKIX path building failed` | Missing anchor/intermediate or policy validation | Actual truststore, server chain, PKIX constraints |
| `unable to find valid certification path` | Could not build a trusted path | Root CA, intermediate, and trust manager |
| `No subject alternative DNS name matching ...` | Hostname mismatch | Leaf SAN, target hostname |
| `CertificateExpiredException` | Leaf/intermediate expired | Date, time, new chain |
| `Algorithm constraints check failed` | Disallowed algorithm/key | JDK security properties, certificate algorithm |
| `trustAnchors parameter must be non-empty` | Empty truststore/no valid anchors | File path property, content, JSSE selection |
| Works on one machine, fails on another | Different JDK distro/config | `java.home`, `cacerts`, image, `trustStore` property |
| Fails only through new proxy | Proxy replaces TLS certificate | Enterprise CA policy, proxy behavior |
| Fails after upgrading JDK | CA program/distrust/algorithm policy changed | JDK release/security notes, certificates |
| mTLS client auth rejected | Missing/wrong client identity keystore or server-side trust | `KeyManager`, private key, client cert trust |

Not all of these messages appear verbatim on every JDK. Use the stack trace and TLS debug context rather than relying on a rigid regex as your sole diagnostic method.

### Step 6 — Fix by Root Cause and Retest

- Root untrusted and approved → supply CA anchor in the right scope.
- Missing intermediate → fix the server certificate chain to send the intermediate.
- Wrong hostname → issue a certificate with the right SAN or fix the endpoint; **do not disable host checking**.
- Expired → replace/renew the certificate.
- Distrust/algorithm policy → contact the CA/PKI team and move to an accepted chain/algorithm.
- Wrong truststore path → fix the mount/path and restart when needed.
- Different JDK distro → manage the root CA set per release image with integration tests.
- Proxy present → verify enterprise trust policy and proxy CA authorization/source.
- mTLS missing client cert → configure `KeyManager`/identity material, do not just import another root on the client.

## 15. Rotating CA Roots and Updating the JDK

The root CA set is **not static**. Roots are added to trust programs, expire, are removed due to risk assessments, or become subject to distrust policies. An application that pins an old `cacerts` file inside a container image for years may miss critical updates.

Safe operations:

1. Monitor vendor **JDK security update/release notes**.
2. Update JDK/container base images on schedule, not just the application JAR.
3. Track changes to `cacerts` and `java.security` to spot root additions/removals/distrusts.
4. If using a custom combined truststore, rebuild/sync from a maintained source to avoid keeping stale roots.
5. Test TLS against critical endpoints before rollout.
6. Plan CA transitions with an **overlap window** during rotation so clients do not suffer connection drops.
7. Remove trust anchors that are no longer needed or no longer safe, per approval policy.
8. Do not snapshot an entire `cacerts` file from one JDK version and carry it forever onto another JDK.

### 15.1. A Certificate "Present in the File" Yet Not Permitted as a Trust Anchor

A root entry present on disk is not guaranteed to be used to accept connections: the security provider may reject the chain due to `jdk.security.caDistrustPolicies`, `jdk.certpath.disabledAlgorithms`, or other constraints. Therefore, a file inventory and **real TLS integration test** results are two different layers of verification.

### 15.2. Certificate Pinning Does Not Fully Replace CA Governance

Pinning can help in certain threat models but must be carefully designed and rotated, or it can easily cause outages when certificates/keys change. With OpenJDK's root CA store, the usual goal is PKIX/hostname validation per trust policy; do not assume manual certificate pinning is inherently "more secure" or mandatory.

## 16. Public CA, Enterprise CA, and Self-Signed: Choosing the Right Trust Source

| Scenario | Recommended trust policy | Warning |
| --- | --- | --- |
| Public HTTPS API with standard public CA certificate | Use updated default roots if appropriate | Still check chain, SAN, algorithms |
| Internal service issued by enterprise CA | Import verified CA into dedicated/combined truststore | Scope to service/organization |
| Testing localhost with a self-generated root | Use ephemeral CA/dedicated truststore | Never copy CA key to client or production |
| Random self-signed leaf from the Internet | **Do not** accept by default | Verify out-of-band; prefer managed PKI |
| TLS inspection proxy per company policy | Verify enterprise root and administrative authority | Never blindly trust uncontrolled proxies |
| mTLS between services | Both truststore and identity keystore on each side per role | Trusting a CA does not grant a client private key |
| Mobile app/custom HTTP client not using default JSSE | Check the library's own TLS stack | `cacerts` may not be used |
| Native OpenSSL library called from Java | Follow OpenSSL/library trust config | Do not assume Java `cacerts` is the root source |

**An easy rule to remember:** whoever holds the **private key** proves their identity; whoever holds the **trust anchors** decides which CAs' certificates they will trust. Those two roles work in opposite directions.

## 17. Minimum Security Rules When Working with `keytool`

- Do not import unfamiliar CAs into global `cacerts` just to get past a TLS error.
- Verify the root certificate fingerprint (prefer SHA-256) via a trusted administrative channel **separate** from where the file was downloaded.
- Require review/approval for adding/removing CAs; maintain an audit trail.
- Never put a **root CA private key** into a truststore/client image.
- Never hardcode production passwords in code/git/command-line logs.
- Perform imports on a **copy or managed artifact**, not by making irreproducible runtime edits to JDK files.
- Check validity, CA Basic Constraints, Key Usage, naming, and path restrictions of any certificate you intend to trust.
- Keep sufficient trust anchors for authorized endpoints; narrow the scope of internal truststores where appropriate.
- Monitor expiry/rotation/CA distrust across JDK updates.
- Validate via integration tests with hostname verification.
- Never disable certificate validation/hostname verification.
- Distinguish the `PKCS12` store format from the `TrustedCertificateEntry` entry type.

## 18. Questions and Exercises with Answers

### Exercise 1 — Purpose of JEP 319

**Question:** What was the primary goal of JEP 319?

**Answer:** To provide a distributable default set of Root CA certificates in the OpenJDK source code, making OpenJDK builds more usable out of the box for TLS and reducing differences with JDK binaries that already shipped roots.

### Exercise 2 — Self-Signed Root

**Question:** Is seeing a validly self-signed certificate enough to trust it?

**Answer:** No. Anyone can generate a keypair and self-sign it. A trust anchor must be chosen via an independent trust source/policy.

### Exercise 3 — Server Chain

**Question:** A server sends leaf + intermediate without sending the root. Is this necessarily a TLS error?

**Answer:** No. The root is typically already in the client's truststore. What matters is that the client has a valid PKIX path to a trusted trust anchor.

### Exercise 4 — What Does `cacerts` Contain?

**Question:** Does the JDK `cacerts` file contain private keys of public Root CAs?

**Answer:** No. It stores trusted CA certificates/public keys, not CA private keys.

### Exercise 5 — `jssecacerts`

**Question:** If both `jssecacerts` and `cacerts` are present, which file does default SunJSSE pick?

**Answer:** `jssecacerts` before `cacerts`, when no explicit `trustStore` property is set.

### Exercise 6 — Truststore Property

**Question:** Does setting `javax.net.ssl.trustStore=/opt/private.p12` automatically add public roots from `cacerts`?

**Answer:** No. With default SunJSSE, the specified file is used as the trust source; public roots are not automatically merged.

### Exercise 7 — Wrong Path

**Question:** If the `trustStore` property points to a nonexistent file, does default SunJSSE always fall back to `cacerts`?

**Answer:** No. According to documentation, it may create a trust manager with an empty truststore; fix the path/mount.

### Exercise 8 — Different Distros

**Question:** Two applications share the same Java source, running on two different OpenJDK distributions: are roots always identical?

**Answer:** No. Root counts, update versions, CA policies, OS syncing, and packaging can differ.

### Exercise 9 — Newly Added CA

**Question:** Does adding a CA to default roots mean the application skips hostname verification?

**Answer:** No. HTTPS hostname verification remains an independent step requiring a matching SAN.

### Exercise 10 — `PKIX path building failed`

**Question:** Does this error prove the root CA is definitely missing from `cacerts`?

**Answer:** No. It could be a missing intermediate, wrong truststore selected, policy/algorithm failure, or invalid chain.

### Exercise 11 — `keytool` Inventory

**Question:** What command reads the JDK's CA store without modifying it?

**Answer:** `keytool -list -cacerts`. View detailed fingerprints with `keytool -list -v -cacerts -alias ...`.

### Exercise 12 — Private Root Key

**Question:** Should the CA private key file used to sign the server certificate be placed in a client container so the client trusts the server?

**Answer:** No. The client only needs the approved public CA certificate as a trust anchor. The root private key must remain separately protected.

### Exercise 13 — Local TLS Test

**Question:** Why did the default JSSE client fail while the client using `client-trust.p12` succeeded against the same localhost server?

**Answer:** Default CA roots did not include the test CA, whereas the custom truststore held the root that signed the leaf. The hostname `localhost` also matched the SAN, so PKIX/HTTPS policy passed in that run.

### Exercise 14 — Changing JDK

**Question:** A local app works over HTTPS, yet fails when switching JDK/container image. What should you do first?

**Answer:** Verify `java.home`, actual `trustStore` properties, `jssecacerts`/`cacerts`, CA entries, JDK security policies, and the server chain inside the new runtime image.

### Exercise 15 — Security Policy Changes

**Question:** A root is still in the file, yet TLS is rejected after a JDK update. What could be the reason?

**Answer:** Security policies such as `disabledAlgorithms`/`caDistrustPolicies` or certificate path conditions, not merely presence in the file.

### Exercise 16 — Revocation

**Question:** Simply having the root CA in `cacerts` means OCSP/CRL always works automatically and enforces complete checks?

**Answer:** No. Revocation has its own mechanisms and policies; verify against the actual provider/JDK/configuration.

### Exercise 17 — Truststore vs. Identity Keystore

**Question:** A client needs to authenticate a standard HTTPS server: must the client have a client private key?

**Answer:** No, if there is no mTLS. The client needs an appropriate trust manager; the server presents its certificate and proves possession of the server private key.

### Exercise 18 — Trust-All Manager

**Question:** Should you write an `X509TrustManager` with an empty `checkServerTrusted` to resolve SSL errors?

**Answer:** No. That breaks TLS certificate validation and creates a MITM risk; fix the truststore/chain and hostname for the true cause.

### Exercise 19 — OS CA vs. Java CA

**Question:** Does importing a root CA into the Linux OS store guarantee every Java application immediately trusts it?

**Answer:** No. It depends on the JDK distribution/OS integration; inspect which truststore the actual Java process uses.

### Exercise 20 — Rotation

**Question:** An application pins an old JDK's `cacerts` file for several years. What are the risks?

**Answer:** Missing root additions/removals and distrust/security updates, leading to security gaps or TLS failures as CAs transition. Manage/update trust sources across the release lifecycle.

## 19. OpenJDK Root Certificates Operational Checklist

- [ ] Do you know the exact JDK build/vendor/runtime image executing the program?
- [ ] Do you understand that JEP 319 added public root CA certificates to OpenJDK source starting in JDK 10?
- [ ] Do you distinguish trust anchor/root CA from leaf/intermediate/identity private key?
- [ ] Do you understand a self-signed certificate is not automatically trusted just because it is self-signed?
- [ ] Have you identified the exact `java.home/lib/security/cacerts` in the process?
- [ ] Have you verified `keytool` belongs to the same JDK that is running?
- [ ] Do you know the `trustStore` property → `jssecacerts` → `cacerts` order in SunJSSE?
- [ ] Have you checked truststore path existence, format, and read permissions?
- [ ] Do you avoid assuming a custom truststore automatically merges public roots?
- [ ] Do you scope internal CAs appropriately instead of global trust-all?
- [ ] Do you verify the SHA-256 fingerprint via an independent source before importing a real CA?
- [ ] Do you protect the Root CA private key and keep it out of client images?
- [ ] Do you test both the PKIX path/algorithm constraints and HTTPS hostname/SAN?
- [ ] Do you distinguish a missing root issue from a missing intermediate?
- [ ] Are you aware a provider/app may use a truststore other than default JSSE?
- [ ] Do you avoid assuming `cacerts` is identical across all JDK distributions?
- [ ] Do you track updates, root removals, and `jdk.security.caDistrustPolicies`?
- [ ] Have you decided on a revocation policy if the system requires one?
- [ ] Do you have a process to rebuild combined truststores when the JDK root set updates?
- [ ] Do you inspect certificates inside the Docker/Kubernetes runtime image rather than only on a laptop?
- [ ] Do you use controlled TLS/JSSE debugging without exposing secrets/sensitive logs?
- [ ] Do you avoid hardcoding production passwords on the command line and in source control?
- [ ] Do you track CA rotation/expiry/overlap windows and test rollbacks?
- [ ] Do you test both public HTTPS and internal HTTPS if the application needs both?
- [ ] Do you avoid disabling hostname verification/`TrustManager` validation to bypass TLS errors?

## 20. Official Documentation and Still-Applicable References

- [JEP 319 — Root Certificates](https://openjdk.org/jeps/319): why OpenJDK needed a default root certificate set, goals of open-sourcing the root program, and impact on `cacerts`.
- [JDK 25 — Java Secure Socket Extension (JSSE) Reference Guide](https://docs.oracle.com/en/java/javase/25/security/java-secure-socket-extension-jsse-reference-guide.html): lookup order for `javax.net.ssl.trustStore`, `jssecacerts`, `cacerts`, `TrustManagerFactory`, and `SSLContext`.
- [JDK 25 — `keytool` Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/keytool.html): `-list -cacerts`, `-printcert`, `-importcert`, `-storepass:env`, and fingerprint verification rules.
- [Java SE 25 API — `TrustManagerFactory`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/net/ssl/TrustManagerFactory.html): `init(KeyStore)` and default trust manager algorithm.
- [Java SE 25 API — `X509TrustManager`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/net/ssl/X509TrustManager.html): `checkServerTrusted`, `getAcceptedIssuers`.
- [Java SE 25 API — `SSLContext`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/net/ssl/SSLContext.html): `getDefault` and `init(KeyManager[], TrustManager[], SecureRandom)`.
- [Java SE 25 API — `PKIXParameters`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/security/cert/PKIXParameters.html): trust anchors and revocation-related settings in PKIX validation.
- [Java SE 25 API — `KeyStore`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/security/KeyStore.html): `TrustedCertificateEntry` and `PrivateKeyEntry`.
- [Java SE 17 API — `TrustManagerFactory`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/javax/net/ssl/TrustManagerFactory.html): compatible with `javac --release 17` examples.
- [Java SE 17 API — `SSLParameters`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/javax/net/ssl/SSLParameters.html): `setEndpointIdentificationAlgorithm("HTTPS")` in the loopback demo.
- [JDK 25 — Security Properties and Policies](https://docs.oracle.com/en/java/javase/25/security/java-security-overview1.html): context for `java.security` configuration and cryptographic algorithm policies.
- [JDK 25 — Release Notes](https://www.oracle.com/java/technologies/javase/25all-relnotes.html): root CA additions/removals and distrust changes across releases/updates.
- [JDK 25 — `java` Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): `-Djavax.net.ssl.trustStore=...` and JVM runtime configuration.
- [OpenJDK review document for JEP 319](https://cr.openjdk.org/~mullan/jeps/8191486.html): summary of JEP 319 goals and why OpenJDK source previously lacked public roots.

**Conclusion:** The root CA certificate set serves as the **default trust anchors** so JSSE/PKIX can validate certificate chains in TLS/HTTPS connections. Java 10's JEP 319 brought root certificates into OpenJDK, improving HTTPS usability immediately after installing a JDK. Yet having a certificate in `cacerts` does not by itself guarantee secure TLS: you need a valid chain, hostname verification, compliant policies/algorithms, and up-to-date trust anchor management. Because OpenJDK distributions/containers/JDK updates can ship different root sets, inspect the **actual runtime**, use verified dedicated truststores for internal CAs, and **never** replace validation with a "trust all" `TrustManager`.
