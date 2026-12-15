# Verifying TLS Configuration and Certificates When Switching Java 24–27 Runtimes

> **Chapter:** JDK 24 Security Configuration  
> **Module:** `JAVA_VERSION_JAVA24` — examines Java 24 capabilities that remain valuable when developing on newer JDKs, distinguishes standard features from JDK-version-dependent policies, and selects how to apply, test, and upgrade them.  
> **Reference date:** 2026-11-29. This lesson uses Oracle JSSE/Security JDK 24 and JDK 27 documentation along with official release notes. **It never recommends re-enabling disabled protocols or algorithms**, nor does it instruct disabling hostname/certificate verification to make an application “work”. Default values vary across **JDK vendors, update releases, providers, and deployment configurations**: always inspect the JVM actually running.

## 1. The problem: JDK upgrade succeeds, yet TLS handshakes fail

Java applications communicate with HTTPS APIs, message brokers, LDAP/LDAPS, databases over TLS, internal microservices, or payment systems. After replacing JDK 21/23 with JDK 24/25/27 or moving to another runtime image, Java source still compiles, yet exceptions begin appearing:

```text
javax.net.ssl.SSLHandshakeException:
    PKIX path building failed: unable to find valid certification path

javax.net.ssl.SSLHandshakeException:
    No subject alternative DNS name matching api.example.invalid found

javax.net.ssl.SSLHandshakeException:
    Received fatal alert: handshake_failure
```

These are **illustrative messages**, not logs from a real server. Such failures can stem from a **different truststore**, changed root CAs, missing intermediate chains, expired certificates, **mismatched SAN hostnames**, wrong mTLS client certificates, non-overlapping protocols/ciphers/key exchanges, or **cryptographic algorithms banned** by new security defaults.

Key insight: **TLS operates at both ends of the connection**. A new runtime may alter default policy without Java code changes; simultaneously, proxies, load balancers, CAs, Kubernetes secrets, or server certificates can change independently. **Isolate the evidence** before concluding “Java 24 bug”.

### 1.1. Verification objectives before/after switching runtimes

1. Identify the exact **JDK vendor, build/patch, JSSE provider, OS/architecture, and image digest** actually running.
2. Check which **protocols/cipher suites/named groups** are supported by the JVM, enabled, and **blocked by policy**.
3. Identify the **client truststore**, server and mTLS client identity keystores, and which CA chains are trusted.
4. Check the **X.509 chain**, DNS/IP **Subject Alternative Name (SAN)**, validity, KeyUsage, ExtendedKeyUsage, algorithms/key sizes, and revocation policy.
5. Test a **real TLS handshake** against a representative endpoint using the **exact target JVM/config**, rather than merely reading metadata or using OS OpenSSL.
6. Enable JSSE/CertPath diagnostics **time-boxed on staging**, pinpoint the cause, and never dump secrets/handshake traces into public CI logs.
7. Apply the **proper root-cause fix**, canary against SLAs, and maintain rollback capability for keystores/truststores and TLS configuration.

### 1.2. Verification flow model

```mermaid
flowchart LR
    A["Java client / JSSE"] --> B["ClientHello: versions, suites, groups, SNI"]
    B --> C["Server / LB / proxy"]
    C --> D["ServerHello + certificate chain"]
    D --> E["TrustManager + PKIX CertPath"]
    E --> F["Hostname / SAN and policy"]
    F --> G{"TLS handshake valid?"}
    G -->|"Yes"| H["Encrypted channel + application"]
    G -->|"No"| I["SSLHandshakeException / alert"]
```

This diagram simplifies TLS 1.3: actual certificate/key-exchange ordering and mTLS handling are more intricate. **A valid trust chain, matching hostname, and policy-compliant ciphers are independent checks that must all pass**, not “importing a cert into Java is enough”.

## 2. Distinguishing keystores, truststores, and X.509 certificates

| Concept | Purpose | Example in a connection |
|---|---|---|
| **Keystore containing `PrivateKeyEntry`** | Stores a **private key and certificate chain** so an endpoint proves its identity during a TLS handshake. | A server uses its keystore; an **mTLS client** also has its own identity keystore. |
| **Truststore containing `trustedCertEntry`** | List of trust anchors or material for validating the **peer's certificate** under trust policy. | Client trusts the server's root/intermediate CA; mTLS server trusts the CA issuing client certs. |
| **Leaf/end-entity certificate** | Specific certificate for `api.example.com` or a client identity. | Carries SAN, validity, EKU, and public key. |
| **Intermediate CA certificate** | Bridges the chain from leaf to a trusted root. | Server should supply the full appropriate intermediate chain. |
| **Root CA / trust anchor** | Starting point of trust decided by operations/PKI. | Root must exist in the truststore or trust provider per policy. |
| **TLS server authentication** | Client verifies the server and hostname, required by default for standard HTTPS. | Missing root, mismatched SAN, or expired cert → rejected. |
| **mTLS / client authentication** | Server **also requires the client** to prove identity with a certificate/private key. | Client has an identity keystore; server has a truststore to verify client certs. |

**Do not mix them up:** putting a **private key into a truststore** is not the fix for PKIX errors. A truststore holds trust anchors; an identity keystore holds secret keys. A single store file can technically hold both entry types, yet **KeyManager** and **TrustManager** roles remain distinct.

### 2.1. Server-only TLS vs mTLS

```mermaid
flowchart TD
    A["Standard HTTPS"] --> B["Server sends certificate + chain"]
    B --> C["Client verifies PKIX + hostname"]
    D["mTLS"] --> E["Server also verifies client certificate"]
    E --> F["Server truststore + Client KeyManager"]
    C --> G["TLS channel when all checks pass"]
    F --> G
```

For a Java application acting as **client**:

- `javax.net.ssl.trustStore` determines the **trusted certificate source** for the default JSSE TrustManager.
- `javax.net.ssl.keyStore` determines the **Java client identity** presented to the server when mTLS is requested.

For a Java application acting as **server**:

- The server's identity keystore holds the private key and certificate chain for the domain clients connect to.
- When client-auth is enabled, the server-side TrustManager/truststore must be able to verify the client's certificate.

Never “fix” mTLS by removing client certificate checks or installing a `TrustManager` that accepts every peer. That is **downgrading the authentication model**, not migrating.

## 3. What actually changed in JDK 24–27?

| Milestone | Still-relevant capability / policy | Runtime upgrade implication |
|---|---|---|
| **JDK 11 and later** | **TLS 1.3** implemented; TLS 1.2 still supported. | Do not treat TLS 1.3 as a new JDK 24-only feature. |
| **Modern JDKs prior to JDK 24** | SSLv3, TLS 1.0/1.1, and many weak ciphers disabled **by default**. | Do not follow advice to re-enable `TLSv1`/`TLSv1.1` to fix handshakes. |
| **JDK 24** | **Added `include` in security properties files** for structured policy management. | Allows splitting security profiles per environment, but requires checking override order and file permissions. |
| **JDK 24** | **Pattern matching in `jdk.tls.disabledAlgorithms`**; `TLS_RSA_*` cipher suites **disabled by default**. | Eliminates static RSA key exchange lacking forward secrecy; fix endpoints/peers to use ECDHE/TLS 1.3. |
| **JDK 24** | Configurable TLS 1.3 new session ticket count via `jdk.tls.server.newSessionTicketCount`. | Does not change certificate validation; only tunes session resumption when justified. |
| **JDK 25–26** | Continue using JSSE, PKIX, truststores/keystores, and security properties; patch releases may update CAs/ciphers. | Audit the **specific patch**, rather than assuming all JVMs with the same major name share one policy. |
| **JDK 27** | [JEP 527](https://openjdk.org/jeps/527): **TLS 1.3 post-quantum hybrid key exchange** in SunJSSE. | `X25519MLKEM768` is preferred by default **when the peer also supports it**; does not switch server certs to ML-DSA. |
| **JDK 27** | SunJSSE TLS 1.3 uses key algorithm `Generic` when deriving DH shared secrets, instead of `TlsPremasterSecret`. | Custom JCE providers must support it; otherwise `Could not generate secret` may occur. |

Key source documents: [Oracle JDK 24 Security Updates](https://docs.oracle.com/en/java/javase/24/migrate/security-updates.html), [Oracle JDK 24 Release Notes](https://www.oracle.com/java/technologies/javase/24-relnote-issues.html), [Oracle JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27all-relnotes.html), [Oracle JSSE JDK 27](https://docs.oracle.com/en/java/javase/27/security/java-secure-socket-extension-jsse-reference-guide.html).

**Stated limitations:** Vendor-supplied JSSE builds or non-SunJSSE providers may have different policies/capabilities. JDK 27's post-quantum feature does not guarantee every client/server negotiates hybrid if the peer lacks support or the app pinned older `namedGroups`.

## 4. Two configuration layers to inspect: system properties and security properties

Many migration mistakes come from reading a single `-D...` flag and assuming the entire JVM policy changed.

| Group | Examples | How to read | Role |
|---|---|---|---|
| **System properties** | `javax.net.ssl.trustStore`, `javax.net.ssl.keyStore`, `jdk.tls.client.protocols`, `https.protocols`, `javax.net.debug` | `System.getProperty(...)`, launcher/environment. | Store locations, connection-related settings, or diagnostics. |
| **Security properties** | `jdk.tls.disabledAlgorithms`, `jdk.certpath.disabledAlgorithms`, `jdk.tls.legacyAlgorithms`, `security.provider.n` | `Security.getProperty(...)`; `java.home/conf/security/java.security`. | Algorithm/cert-path restrictions and provider ordering. |
| **Application/library code** | `SSLParameters.setProtocols`, `setCipherSuites`, custom `SSLContext`/`TrustManager` | Code/framework config. | Can **override defaults**; not every library uses `SSLContext.getDefault()`. |
| **Infrastructure** | TLS load balancer, ingress, proxy, mTLS gateway, CA/PKI. | Endpoint config, remote handshake, and certificates. | Peer determines offered/accepted protocols, ciphers, and certificates. |

**Important:** `-Djdk.tls.disabledAlgorithms=...` **is not a guaranteed general way to alter a security property**. Understand how `java.security`/`Security.getProperty` works on your exact JDK. If writing an additional file, protect file permissions and **do not accidentally wipe out the default restriction list**.

### 4.1. Reading configuration from the right JDK

```bash
java -version
java -XshowSettings:security -version

# Inspect security properties and config sources (staging; can be verbose).
# -XshowSettings:security initializes the security settings to observe:
java -Djava.security.debug=properties -XshowSettings:security -version
```

Primary paths for JDK 24–27:

```text
<java.home>/conf/security/java.security
<java.home>/lib/security/jssecacerts     (if present)
<java.home>/lib/security/cacerts
```

These are **illustrative paths**. Container JDKs, custom `jlink` builds, or vendor distributions may package differently; check `java.home` of the **actual runtime process**, rather than using the JDK path in an IDE/laptop to judge production.

### 4.2. Supplemental security policy files and `include` (JDK 24+)

Starting in JDK 24, Oracle supports the `include` directive inside security properties files. Example **contents of an administrator-controlled config file**:

```properties
# Example contents of /etc/java-policy/security-extra.properties
# General profile guidance: do not copy weak cipher lists.
# Default restrictions must still be preserved and verified at runtime.
include /etc/java-policy/security-team.properties
```

Depending on deployment, you can pass a supplemental file:

```bash
# Single = in -Djava.security.properties: selective append/override.
java -Djava.security.properties=/etc/java-policy/security-extra.properties \
     -XshowSettings:security -version
```

**Distinction:** `-Djava.security.properties=/path/file` **appends** to the master file (matching properties are overridden), whereas `-Djava.security.properties==/path/file` **completely replaces** the master security properties file. **Double equals is not recommended** during normal TLS migrations: it easily drops provider declarations and default disabled algorithms.

Governance rules:

1. Included files must have valid read permissions and **be writable only by trusted parties**, including all parent directories.
2. Inclusion/property definition order decides the final value; verify with `Security.getProperty(...)` or `-Djava.security.debug=properties`.
3. **Never copy `java.security` verbatim from JDK 21 into JDK 27**; doing so can break new policies, provider lists, and algorithm restrictions.
4. For custom policies, version them in CI with security review, checksums, and real handshake tests.
5. Never modify global `java.security` in a production image just to appease one legacy endpoint; fix the peer to use modern TLS.

## 5. SSL/TLS protocols, cipher suites, and disabled algorithms

### 5.1. Supported, enabled, and disabled are three distinct states

| State | Meaning | Common mistake |
|---|---|---|
| **Supported** | The provider implements the protocol or cipher suite. | “It shows up in `getSupportedProtocols()`, so the JVM is using it.” |
| **Enabled** | Configured as a candidate when creating a socket/engine. | “Enabled means the handshake will use it even if the peer doesn't support it.” |
| **Disabled by security policy** | Blocked by `jdk.tls.disabledAlgorithms` or equivalent constraints; **cannot negotiate successfully** even if code enables it. | “`setEnabledCipherSuites` always overrides bans.” |
| **Negotiated** | Protocol + cipher both peers actually agreed on after the handshake. | “Client's supported table suffices to prove server compatibility.” |

Per JSSE documentation, Oracle JDK 24 and JDK 27 enable **TLS 1.2 and 1.3** among modern protocols; weak versions like **SSLv3, TLS 1.0, and 1.1 are disabled by default**, along with many insecure ciphers.

Specifically, starting in JDK 24, `TLS_RSA_*` in `jdk.tls.disabledAlgorithms` blocks **static RSA key-exchange suites** lacking forward secrecy. This wildcard syntax is supported in the property since JDK 24. **Do not confuse `TLS_RSA_*` with all RSA certificates**: TLS 1.2 with **ECDHE_RSA** and TLS 1.3 with an eligible RSA server certificate can still succeed if all other algorithms and policies pass.

### 5.2. `jdk.tls.disabledAlgorithms` vs `jdk.certpath.disabledAlgorithms`

| Property | What does it control? | Example impact |
|---|---|---|
| **`jdk.tls.disabledAlgorithms`** | Protocol versions, TLS cipher suites, key exchange, handshake signatures, and TLS algorithm choices. | A peer with only `TLS_RSA_*` or TLS 1.0 can fail handshakes on JDK 24+. |
| **`jdk.certpath.disabledAlgorithms`** | Algorithms/key sizes used when validating certificate paths (CertPath). | A certificate chain containing a disallowed signature/key may be rejected by PKIX. |
| **`jdk.tls.legacyAlgorithms`** | Marks weak algorithms to consider last if still permitted. | “Legacy” **does not** mean safe; if also in `disabledAlgorithms`, it remains blocked. |
| **`jdk.crypto.disabledAlgorithms`** (newer JDKs) | Can restrict additional cryptographic services at the JCA/JCE level. | Other cryptographic providers/APIs are also constrained by configuration. |

In JDK 27, Oracle documents additional restrictions on SHA-1 handshake signatures in `jdk.tls.disabledAlgorithms`; `jdk.certpath.disabledAlgorithms` contains **specific** conditions such as `SHA1 jdkCA & usage TLSServer`. **Never oversimplify** this to “every SHA-1 cert is always rejected in every circumstance” or “swapping only the leaf cert to SHA-256 is enough”: inspect the **full chain, trust anchor, intended usage, and actual security properties**.

### 5.3. Why not re-enable TLSv1.0/TLSv1.1 to pass tests?

A banned protocol/cipher suite is a **security boundary**. Re-enabling it just to reach an old endpoint:

- downgrades client or server security, potentially beyond that single endpoint;
- masks a peer issue that needs upgrading or gateway isolation;
- causes configurations to break again after updates or security audits.

**Sustainable path:** update the peer/server/LB to support TLS 1.2 or 1.3, ciphers with forward secrecy, and policy-compliant certificate algorithms. If an un-upgradable system must be reached, use an **isolated gateway approved by the security team** with a sunset date and documented risk, rather than making the exception a fleet-wide default.

## 6. Truststores on the target JDK: lookup order and a very dangerous trap

For the **SunJSSE default TrustManager** in Oracle/OpenJDK, when not manually configured, lookup typically follows:

1. If `javax.net.ssl.trustStore` is set, JSSE uses the **path specified by this property**.
2. Otherwise, it prefers `java.home/lib/security/jssecacerts` **if that file exists**.
3. If `jssecacerts` does not exist, it uses `java.home/lib/security/cacerts`.
4. If no truststore exists, the default TrustManager has none of the standard CA anchors (for connections requiring CA verification).

**Easy-to-miss trap:** If **`javax.net.ssl.trustStore` is set yet the file does not exist**, SunJSSE **does not silently fall back to `cacerts`**; it may initialize an **empty keystore/truststore**, causing widespread TLS connections to fail to find trust anchors.

### 6.1. How to verify files and CA lists

Linux/macOS:

```bash
java -XshowSettings:properties -version

# Use keytool from the EXACT target JDK; may prompt for password if needed.
keytool -list -cacerts

# Inspect a standalone certificate from a PEM/DER file:
keytool -printcert -file corp-root.pem -v

# Inspect a custom truststore; may prompt for store password:
keytool -list -v -keystore /etc/acme/truststore.p12 -storetype PKCS12
```

PowerShell:

```powershell
java -XshowSettings:properties -version
keytool -list -cacerts
keytool -list -v -keystore C:\app\security\truststore.p12 -storetype PKCS12
```

**Note:** `keytool -list -cacerts` lists trust anchors for the **JDK owning that `keytool` binary**. Run the exact `java.home/bin/keytool` executable to avoid mismatches between IDE/tooling and container runtimes. Some distros link Java's CA store to OS packages; inspect the actual image rather than guessing roots match.

### 6.2. Adding an internal CA properly

If an endpoint uses a private/internal CA, **verify its SHA-256 fingerprint over an independent trusted channel** before importing:

```bash
# Display fingerprint before importing; verify with your PKI administrator.
keytool -printcert -file /secure/pki/corp-root.pem -v

# Example import into a CUSTOM operations-managed truststore.
# keytool prompts appropriately for password/confirmation; never put passwords in CLI.
keytool -importcert \
  -alias corp-root-2026 \
  -file /secure/pki/corp-root.pem \
  -keystore /secure/app/truststore.p12 \
  -storetype PKCS12
```

**Never grab an arbitrary leaf certificate off the network and unconditionally click “trust”.** If your system uses a private PKI, import the **verified root CA** or policy-approved trust anchors, and have the server send the proper intermediate chain. Trusted roots/issuers change over time; maintain rotation, revocation, and inventory processes.

A **new custom truststore containing only a corporate root** does not automatically include the public CA roots from `cacerts`. If the application also calls public APIs, design a complete trust policy (or a truststore containing the **approved set of roots**) instead of being surprised when public TLS calls fail.

### 6.3. Runtime truststore override example

```bash
# Check file before launching — NEVER hand JSSE a missing/wrong path:
test -r /secure/app/truststore.p12

# Illustrative location/type; for password-protected stores, supply
# credentials securely per deployment, never hardcoded on the command line.
java \
  -Djavax.net.ssl.trustStore=/secure/app/truststore.p12 \
  -Djavax.net.ssl.trustStoreType=PKCS12 \
  -jar service.jar
```

**Example limitation:** For password-protected/PKCS #12 truststores and protected trust material, the JVM/client may require the password to check integrity or read the store. **Never** copy the snippet above to production while ignoring password policy; supply secrets through an approved secure mechanism, or build `SSLContext`/`TrustManagerFactory` from a store loaded securely in code/framework.

**Never include passwords in command templates** like `-Djavax.net.ssl.trustStorePassword=plain-text-secret` in shared environments: process lists, crash/JFR dumps, and deployment logs can expose the value. Never paste raw `VM.command_line` into public tickets.

## 7. Checking X.509 chains, SAN, validity, and KeyUsage/EKU

When a TLS server sends a leaf certificate and intermediates, the client must validate:

| Check | Question | Failure symptom |
|---|---|---|
| **Chain/issuer/trust anchor** | Is there a valid certification path from leaf to a trusted root? | `PKIX path building failed`, unable to find valid certification path. |
| **NotBefore/NotAfter** | Is the cert currently within its validity window per system clock? | `CertificateExpiredException`/`CertificateNotYetValidException`. |
| **SAN DNS/IP** | Does the hostname/IP being connected to match an authenticated SAN? | `No subject alternative DNS name matching ...`. |
| **EKU** | Is the leaf authorized for **TLS server** or **TLS client** authentication per role? | Incompatible ExtendedKeyUsage / cert rejected. |
| **KeyUsage** | Do the cert's digital signature/key agreement bits match the mode? | PKIX/KeyManager may skip cert or handshake fails. |
| **Signature algorithm, key length** | Does the chain use any policy-banned algorithm/key size? | `Algorithm constraints check failed` or validation failure. |
| **CA BasicConstraints** | Do intermediate/root certs have proper CA/path-length constraints? | Validation fails due to malformed chain. |
| **Revocation/OCSP/CRL** | Is revocation policy configured and revocation data reachable? | Cert revoked or validation fails on policy/timeouts. |

**SAN, not just CN:** for modern HTTPS, issue/standardize certificates with DNS/IP SANs matching the exact endpoint name. Do not issue a certificate for `backend-internal`, connect as `api.public.example`, and disable hostname verification. If traffic flows through a proxy/ingress, the verified hostname must be the agreed identity, not necessarily an internal Pod IP.

### 7.1. Responsible troubleshooting sequence for “missing CA”

1. Inspect the real endpoint, SNI/proxy, and actual certificate chain returned by the server.
2. Use `keytool -printcert -sslserver host:port -v` to **observe** the certificate, without treating it as complete Java PKIX verification.
3. Cross-check issuer, intermediates, expiry, SAN, EKU, and trust anchors of the **exact runtime JDK**.
4. If an **intermediate** is missing, prefer fixing the server/LB configuration to send the full chain rather than importing leaf certs onto every client.
5. If a private CA root is missing, obtain the CA certificate from the PKI admin, verify its fingerprint independently, and add it to a **managed truststore**.
6. Re-run the handshake with a **real Java client**, default hostname verification enabled, on the exact target JDK.

Peer certificate inspection commands:

```bash
# Use target JDK's keytool to view server certificate; DOES NOT replace trust validation.
keytool -printcert -sslserver api.example.com:443 -v

# If openssl is available and permitted: observe chain + SNI.
# OpenSSL often uses a separate CA store; an OK result here DOES NOT prove JSSE is OK.
openssl s_client -connect api.example.com:443 \
  -servername api.example.com -showcerts
```

**Do not treat `api.example.com` as a real endpoint**: substitute an approved hostname in your deployment environment. When using SNI/multi-domain certificates, inspect the exact certificate the peer serves **for that hostname**.

## 8. Java Example 1: auditing active JSSE/security configuration

`TlsSecurityAudit.java` uses **standard Java APIs** and compiles with `--release 24`. It opens no network connections and accesses no passwords. Its output shows the **default and supported protocols/cipher suites** of the chosen provider, along with active restrictions.

```java
import java.security.KeyStore;
import java.security.Security;
import java.util.Arrays;
import javax.net.ssl.SSLContext;
import javax.net.ssl.SSLParameters;

public final class TlsSecurityAudit {
    private static void property(String name) {
        String value = Security.getProperty(name);
        System.out.printf("%s = %s%n",
                name, value == null ? "<unset>" : value);
    }

    public static void main(String[] args) throws Exception {
        SSLContext context = SSLContext.getDefault();
        SSLParameters enabled = context.getDefaultSSLParameters();
        SSLParameters supported = context.getSupportedSSLParameters();

        System.out.println("JDK: " + Runtime.version());
        System.out.println("VM: "
                + System.getProperty("java.vm.name"));
        System.out.println("JSSE provider: "
                + context.getProvider().getName());
        System.out.println("Default keystore type: "
                + KeyStore.getDefaultType());

        System.out.println("Enabled protocols: "
                + Arrays.toString(enabled.getProtocols()));
        System.out.println("Supported protocols: "
                + Arrays.toString(supported.getProtocols()));
        System.out.println("Enabled cipher suites: "
                + Arrays.toString(enabled.getCipherSuites()));

        property("jdk.tls.disabledAlgorithms");
        property("jdk.certpath.disabledAlgorithms");
        property("jdk.tls.legacyAlgorithms");
        property("jdk.crypto.disabledAlgorithms");
    }
}
```

Run:

```bash
java --version
javac --release 24 TlsSecurityAudit.java
java TlsSecurityAudit
```

This is a **local audit**, not a test against a peer. `getSupportedSSLParameters()` can list options blocked by policy; Java/framework code can also customize `SSLParameters` per socket. To know the **actually negotiated protocol/cipher**, perform a real handshake as shown in the next example.

### 8.1. Same source, different output on two JDKs

Run `TlsSecurityAudit` on both target runtimes using the **exact `java` binary paths**. Record:

- JDK vendor/update and provider.
- Enabled protocols/cipher suites.
- Exact strings for `jdk.tls.disabledAlgorithms` and `jdk.certpath.disabledAlgorithms`.
- Truststore path configured by deployment (never print passwords).
- Whether `-Djava.security.properties`/custom policy or another provider is in use.

Do not copy these outputs as a universal “Java 24 defaults” table across distributions: CA roots, providers, and disabled algorithms can change in security patch releases.

## 9. Java Example 2: real HTTPS handshake preserving hostname/trust verification

`HttpsHandshakeProbe.java` uses **standard Java `HttpClient`** (Java 11+). It sets no custom TrustManager or HostnameVerifier to bypass checks. Upon connecting, it prints the TLS protocol, cipher suite, and peer certificates.

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.security.cert.Certificate;
import java.security.cert.X509Certificate;
import java.time.Duration;
import javax.net.ssl.SSLSession;

public final class HttpsHandshakeProbe {
    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException(
                    "Usage: HttpsHandshakeProbe https://host/path");
        }
        URI uri = URI.create(args[0]);
        if (!"https".equalsIgnoreCase(uri.getScheme())
                || uri.getHost() == null) {
            throw new IllegalArgumentException(
                    "Only absolute HTTPS URLs are allowed");
        }

        try (HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(5))
                .build()) {
            HttpRequest request = HttpRequest.newBuilder(uri)
                    .timeout(Duration.ofSeconds(15))
                    .GET()
                    .build();
            HttpResponse<Void> response = client.send(
                    request, HttpResponse.BodyHandlers.discarding());

            SSLSession tls = response.sslSession().orElseThrow(
                    () -> new IllegalStateException("Missing TLS session"));

            System.out.println("HTTP status = "
                    + response.statusCode());
            System.out.println("TLS protocol = " + tls.getProtocol());
            System.out.println("Cipher suite = " + tls.getCipherSuite());

            Certificate[] chain = tls.getPeerCertificates();
            System.out.println("Peer chain count = " + chain.length);
            for (int i = 0; i < chain.length; i++) {
                X509Certificate cert = (X509Certificate) chain[i];
                System.out.printf("%d: subject=%s%n", i,
                        cert.getSubjectX500Principal());
                System.out.println("   issuer="
                        + cert.getIssuerX500Principal());
                System.out.println("   notAfter=" + cert.getNotAfter());
            }
        }
    }
}
```

Compile and run in an environment with network connectivity and permission to send HTTPS requests:

```bash
javac --release 24 HttpsHandshakeProbe.java

# Replace with the URL of an authorized staging endpoint:
java HttpsHandshakeProbe https://api.example.com/health

# Re-run with target JDK and, if needed, an approved truststore:
java -Djavax.net.ssl.trustStore=/secure/app/truststore.p12 \
     -Djavax.net.ssl.trustStoreType=PKCS12 \
     HttpsHandshakeProbe https://api.example.com/health
```

**How to interpret properly:**

- If the command succeeds and obtains an `SSLSession`, that **connection's** handshake passed Java `HttpClient`'s default checks; an HTTP 401/404 status is not a TLS failure.
- If the certificate/hostname is invalid, Java `HttpClient` must **fail** rather than printing “OK”.
- `tls.getProtocol()` and `getCipherSuite()` are **negotiated values**, not the supported suites set.
- `getPeerCertificates()` returns the chain sent/observed in the session; do not use it to replace PKIX validation yourself.
- The program issues GET `/health`: choose an **approved, side-effect-free endpoint**, and enforce timeouts. Never accept arbitrary URLs from untrusted users and turn this into an SSRF tool.
- By default, Java `HttpClient` performs HTTPS hostname verification. **Never** set `jdk.internal.httpclient.disableHostnameVerification` or a trust-all manager to force tests to PASS.

**Limitation:** The program uses the default `SSLContext` of a small standalone app. Frameworks like Netty, Apache HttpClient, or custom SDKs may create their own `SSLContext`, choose another provider, or supply custom trust managers; in production, test the exact **deployed client library**, rather than assuming demo output reflects every application.

## 10. Java Example 3: inspecting a certificate file without making trust decisions

`X509CertificateAudit.java` uses `CertificateFactory` to **read metadata** of a leaf/intermediate CA from PEM/DER. It **does not** build a PKIX path or verify hostnames; its purpose is catching obvious errors before running integration tests.

```java
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.cert.CertificateFactory;
import java.security.cert.X509Certificate;
import java.util.Collection;
import java.util.List;

public final class X509CertificateAudit {
    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException(
                    "Usage: X509CertificateAudit <certificate.pem>");
        }

        CertificateFactory factory = CertificateFactory.getInstance("X.509");
        try (InputStream input = Files.newInputStream(Path.of(args[0]))) {
            X509Certificate cert =
                    (X509Certificate) factory.generateCertificate(input);

            System.out.println("Subject: "
                    + cert.getSubjectX500Principal());
            System.out.println("Issuer: "
                    + cert.getIssuerX500Principal());
            System.out.println("Valid from: " + cert.getNotBefore());
            System.out.println("Valid to:   " + cert.getNotAfter());
            System.out.println("Signature algorithm: "
                    + cert.getSigAlgName());
            System.out.println("Public key algorithm: "
                    + cert.getPublicKey().getAlgorithm());
            System.out.println("BasicConstraints: "
                    + cert.getBasicConstraints());
            System.out.println("ExtendedKeyUsage: "
                    + cert.getExtendedKeyUsage());

            Collection<List<?>> sans = cert.getSubjectAlternativeNames();
            if (sans == null) {
                System.out.println("SAN: <none>");
            } else {
                for (List<?> entry : sans) {
                    if (entry.size() >= 2) {
                        System.out.println("SAN type=" + entry.get(0)
                                + ", value=" + entry.get(1));
                    }
                }
            }

            cert.checkValidity();
            System.out.println("Validity interval: PASS at current time");
        }
    }
}
```

Run:

```bash
javac --release 24 X509CertificateAudit.java
java X509CertificateAudit server-leaf.pem
```

`cert.checkValidity()` checks **only a single certificate's validity timestamps**. It **does not** prove the root is trusted, the chain is valid, SAN matches hostname, EKU fits, revocation status passes, or algorithms satisfy policy. Therefore **never build a security gate solely on “Validity interval: PASS”**. Follow up with Java `HttpClient`/JSSE or `CertPathValidator` under the proper policy.

## 11. Verifying mTLS: mutual trust and certificate management

A common mTLS failure occurs when the client holds a valid certificate yet the server rejects it, or the server has the right chain yet the client sends no certificate because `KeyManager` cannot find a matching alias.

### 11.1. Assets and responsibilities on both sides

| Side | Must have | Where to inspect |
|---|---|---|
| **Server** | Server private key + certificate chain in keystore/HSM, SAN matching hostname. | KeyManager, alias, and TLS server config. |
| **Client** | Trust anchors to verify the server. | TrustManager, `javax.net.ssl.trustStore`, or custom `SSLContext`. |
| **mTLS client** | Client private key + certificate chain in keystore/HSM; proper EKU. | `javax.net.ssl.keyStore`, client library KeyManager/alias. |
| **mTLS server** | Trust anchors and policy to verify client cert, plus binding client identity/role. | Server TrustManager + application authentication/authorization. |

**Caution:** A cryptographically valid client certificate does not mean the client is authorized to access every resource. The application layer must map certificate identity (SAN/subject/issuer/serial or policy-defined identity mapping) to **actual permissions**, alongside rotation and revocation.

### 11.2. Inspecting an identity keystore without exposing private keys

```bash
# Prompts for store protection password; NEVER put passwords in example commands.
keytool -list -v \
  -keystore /secure/app/identity.p12 -storetype PKCS12
```

Ensure:

1. The target entry is truly a **`PrivateKeyEntry`**, not merely a `trustedCertEntry`.
2. The chain bound to the private key includes the leaf and appropriate intermediates.
3. The client/server leaf has policy-compliant EKU, KeyUsage, and SAN; the chain is unexpired and unrevoked.
4. The exact alias selected by `KeyManager` is verified, especially when the store holds **multiple certs/keys**.
5. Passwords and private keys are managed through approved protections; never commit keystores to Git, logs, or public container images.
6. Server/client peers support **at least one mutually valid TLS protocol and cipher suite**.

If the application uses an HSM/PKCS#11 or custom provider, do not assume `PrivateKey.getEncoded()` returns secret bytes or that a PKCS12 file can simply be copied instead. Verify the provider/slot/alias/native library and KMS/HSM lifecycle.

## 12. Distinguishing handshake failure types and fixing them properly

| Symptom | Common cause | Safe resolution |
|---|---|---|
| `PKIX path building failed` | Client lacks trust anchor, chain lacks intermediate, wrong truststore path. | Check **actual JVM** truststore, fix server chain, import verified CA. |
| `trustAnchors parameter must be non-empty` | Empty/corrupt truststore or wrong path. | Check `javax.net.ssl.trustStore`, file existence, type/password, `jssecacerts`/`cacerts` precedence. |
| `No subject alternative DNS name matching ...` | Certificate missing matching SAN hostname, proxy/SNI mismatch. | Reissue cert with accurate SAN; fix endpoint/SNI, **never disable hostname check**. |
| `CertificateExpiredException` | Leaf/intermediate expired or host clock skewed. | Renew/rotate cert, check clock/NTP, verify valid chain. |
| `Algorithm constraints check failed` | Key/signature/path algorithm banned by security properties. | Upgrade cert/key sizes/algorithms and peer config; never strip global protections. |
| `protocol_version` | Server/client have no overlapping TLS version. | Enable TLS 1.2/1.3 on peer; never rely on TLS 1.0/1.1. |
| `handshake_failure` or `no cipher suites in common` | Incompatible cipher suites, signature schemes, named groups, or client-auth. | Compare ClientHello/ServerHello, logs on both sides, and cert config. |
| `bad_certificate` / `certificate_unknown` in mTLS | Peer rejects certificate or distrusts CA/identity. | Inspect mTLS truststore, EKU, chain, alias, and identity policy on the **rejecting side**. |
| `Empty client certificate chain` | Client cannot select a suitable cert or has no identity configured. | Check client keystore, KeyManager, alias, and server's acceptable CAs. |
| `Could not generate secret` on JDK 27 with non-SunJCE JCE provider | Provider does not support the new `Generic` key algorithm used in TLS 1.3. | Upgrade/fix provider; use property workaround only per vendor guidance with a time limit. |
| `openssl` connects OK, Java fails | OpenSSL truststore/provider/policy/SNI differs from SunJSSE. | Run Java `HttpClient` on the exact JVM; inspect `javax.net.debug`/`java.security.debug`. |
| `javax.net.ssl.trustStore` set yet public roots missing | Custom truststore contains corporate roots only. | Design a trust policy with the full CA set; do not assume merging with `cacerts`. |
| JDK 27 does not negotiate hybrid | Peer lacks support or `namedGroups`/provider customized. | Inspect TLS 1.3 `key_share`; do not treat as a certificate error. |

There is no single “fix-all”. **An outer exception can wrap multiple causes**, and a server may send a generic alert instead of detailed diagnostics. Gather stack traces/JSSE logs and inspect client, server, and proxy/load balancer as needed.

## 13. Controlled JSSE and CertPath diagnostics

### 13.1. Useful debug flags in staging

```bash
# Inspect handshake and trust manager without plaintext/packet dumps.
java -Djavax.net.debug=ssl,handshake,trustmanager \
     -jar service.jar

# When analyzing CertPath building/algorithm constraints:
java -Djavax.net.debug=ssl,handshake,trustmanager \
     -Djava.security.debug=certpath \
     -jar service.jar
```

Read logs focusing on:

- **ClientHello**: candidate protocols, cipher suites, `supported_groups`, SNI/ALPN if present.
- **ServerHello**: selected TLS protocol, cipher/group.
- **Certificate**: server leaf/intermediate, signature algorithms, validity; for mTLS, also client certificate.
- **TrustManager/CertPath**: trust anchors, chain building path, rejection criteria.
- **Alert**: distinguish client-sent vs server-sent alerts; correlate stack trace and server logs.

Log formats are **implementation details** that can change across JDK updates. Never write parsers depending on an exact log line like `"CertificateMessage.java:..."` or a fixed frame order.

### 13.2. Sensitive data warning

`-Djavax.net.debug=all` or options including `record,plaintext,packet,data` can emit **sensitive data** and protocol metadata into logs. Even though debug flags do not always print private keys, **never treat them as safe to turn on arbitrarily**.

Recommendations:

1. Enable briefly in authorized test environments; never send to public logs.
2. Select only `ssl,handshake,trustmanager` and `certpath` when needed; limit content and retention.
3. Never log `javax.net.ssl.keyStorePassword`, `trustStorePassword`, or raw JVM arguments containing secrets.
4. Redact internal hostnames, user identities, certificate subjects, and session metadata per policy when sharing.
5. Disable debugging after investigation and update runbooks/monitoring with less intrusive telemetry.

### 13.3. Using JFR to observe without over-interpreting

JFR can record TLS/certificate/handshake events depending on profile and JVM version. Use the target JDK's `jfr metadata`/`jfr summary` to check **which events are actually supported and enabled**; thresholded events or missing payloads may not show the full chain/hostname.

```bash
java -XX:StartFlightRecording=filename=tls-audit.jfr,dumponexit=true,settings=profile \
     -jar service.jar

# After the recording flushes:
jfr summary tls-audit.jfr
```

JFR is valuable for **timelines, latency, and recorded handshake events**, yet **does not replace** JSSE TrustManager logs or Java client probes for diagnosing a specific CertPath validation failure. If an mTLS handshake fails before the app sends a request, inspect server-side logs and alerts alongside client traces.

## 14. JDK 27: post-quantum hybrid TLS 1.3 and peer compatibility

[JEP 527 — Post-Quantum Hybrid Key Exchange for TLS 1.3](https://openjdk.org/jeps/527) is included in **JDK 27**; SunJSSE supports three named groups:

| Named group | Combination | JDK 27 status |
|---|---|---|
| **`X25519MLKEM768`** | X25519 (ECDHE) + ML-KEM-768. | **Preferred and enabled by default** if peer is compatible. |
| **`SecP256r1MLKEM768`** | P-256 (ECDHE) + ML-KEM-768. | Supported; configure as needed. |
| **`SecP384r1MLKEM1024`** | P-384 (ECDHE) + ML-KEM-1024. | Supported; configure as needed. |

JDK 27 applies these groups **for TLS 1.3 key exchange**; a hybrid group is negotiated **only when both sides agree**. Applications using `javax.net.ssl` can benefit by default with no new code, **unless blocked by other settings**. A peer supporting only classical `x25519` can still connect under existing policies.

**Important:** This is **hybrid key exchange using ML-KEM**. It **does not** mean JDK 27 automatically switches server certificates to ML-DSA or gives X.509 PKI post-quantum signatures. **Authentication/certificate trust remains a separate flow to verify**.

### 14.1. Verifying the negotiated group

On JDK 27, run:

```bash
java -Djavax.net.debug=ssl,handshake \
     HttpsHandshakeProbe https://api.example.com/health
```

In `ServerHello`, look at the **`key_share`** extension and `named group`. Seeing `x25519mlkem768` confirms that connection used the hybrid group. If not, check:

- whether the endpoint actually supports TLS 1.3 and the hybrid group;
- whether client/server use **SunJSSE** and an appropriate JDK 27 build;
- whether a proxy/TLS terminator blocks or alters the handshake;
- whether the application set `jdk.tls.namedGroups` or `SSLParameters.setNamedGroups(...)`, dropping the default hybrid group.

**Do not force only a single hybrid group in production** while peers still lack support. Replacing `jdk.tls.namedGroups` with a custom list can accidentally drop classical fallback and break connectivity; maintain a peer compatibility matrix and security review.

### 14.2. TLS 1.3 key derivation change for custom providers

Oracle JDK 27 release notes document that TLS 1.3 key agreement uses key algorithm **`Generic`** for DH shared secrets instead of **`TlsPremasterSecret`**. With standard SunJCE, this change **requires no application edits**. However, a **custom JCE provider/HSM** that does not handle `Generic` may throw `SSLHandshakeException: Could not generate secret`.

**Preferred fix:** update the provider/HSM middleware to support the new behavior and test provider compatibility against JDK 27. Oracle documents system property `jdk.tls.t13KeyDerivationAlgorithm=TlsPremasterSecret` to restore legacy behavior **when hitting compatibility issues**; treat it strictly as a **controlled temporary workaround per vendor guidance**, not a default in new configurations.

## 15. Certificates and post-quantum cryptography: do not confuse goals

| Feature | Milestone | What it protects | Replaces TLS truststore/PKIX? |
|---|---|---|---|
| **ML-KEM via JCA** | [JEP 496](https://openjdk.org/jeps/496), JDK 24 | Standalone key encapsulation API for PQC. | **No.** |
| **ML-DSA via JCA** | [JEP 497](https://openjdk.org/jeps/497), JDK 24 | Post-quantum digital signatures in crypto APIs. | **Does not automatically** change TLS certificate chains/CAs/tooling. |
| **Hybrid TLS 1.3 key exchange** | [JEP 527](https://openjdk.org/jeps/527), JDK 27 | TLS key-exchange component combining classical + PQC. | **No.** Peer certificates still must be validated. |
| **PKI/X.509/JSSE TrustManager** | Long-term support via JCA/JSSE. | Authenticates public key/chain identity, hostname, and policy. | **This is the trust layer to maintain.** |

That is why JDK upgrades require two distinct checks:

1. **Handshake encryption/key exchange** uses protocols/groups/ciphers mutually supported by both sides.
2. **Peer authentication** uses certificate chains, trust anchors, EKU, hostnames, revocation policy, and identity mapping.

A connection can negotiate hybrid key exchange **yet still fail PKIX due to a missing corporate CA**; conversely, a certificate can be trusted and valid yet fail to negotiate a common TLS group/cipher. Verify both.

## 16. CI/CD testing and rollout when changing JDK or container images

### 16.1. Minimum endpoint matrix

| Endpoint category | Required evidence |
|---|---|
| Public HTTPS (public CA) | New JVM trusts standard public roots, chains, and valid hostnames. |
| Internal HTTPS (private CA) | Internal truststore properly imported/packaged with verified root. |
| TLS via proxy/load balancer/ingress | SNI, certificate chain sent by TLS terminator, ALPN/hostnames accurate. |
| Client-to-server mTLS | Client identity keystore, server trust roots/alias/EKU, and application authorization. |
| Database TLS / broker TLS | Driver/JSSE provider actually used, truststore/keystore/hostname policy, and connect timeouts. |
| Multi-domain certificates | SAN wildcard/IDN/IP, SNI, and routing accurate. |
| TLS 1.2-only peer | ECDHE ciphers and compliant certs; no reliance on `TLS_RSA_*` or TLS 1.0. |
| TLS 1.3 peer (JDK 27) | Named groups, hybrid negotiation when supported; fallback for older peers. |
| Custom HSM/provider | KeyStore provider, alias selection, TLS 1.3 key derivation compatibility. |

### 16.2. Proper CI workflow

```mermaid
flowchart TD
    A["Select JDK vendor/update and deployment image"] --> B["Audit security properties + truststore/keystore"]
    B --> C["Verify certificate SAN/EKU/expiry and chain"]
    C --> D["Handshake probes using real Java client"]
    D --> E{"TLS 1.2/1.3 + PKIX + mTLS PASS?"}
    E -->|"No"| F["Controlled JSSE/CertPath debug"]
    F --> G["Fix chain / CA / certificate / peer policy"]
    G --> D
    E -->|"Yes"| H["Load test + JFR + latency/throughput"]
    H --> I["Canary + monitoring + rollback"]
```

1. **Old baseline:** capture JDK vendor/update, active policies, certificates/aliases, chains, and handshake results from the live release.
2. **New build:** test the same set of approved endpoints/credentials; record image digest and Java process identity.
3. **Static audit:** inspect CA roots/truststores, certificate expiry, SAN/EKU, chains, and banned ciphers.
4. **Handshake integration:** run the **production-equivalent client implementation** with exact keystores/truststores, testing both success and failure paths.
5. **Negative tests:** reject untrusted certificates, mismatched hostnames, expired certificates, and policy-violating peers. This is **proof that security controls remain active**.
6. **mTLS:** test valid client cert acceptance with identity mapping, and rejection of wrong/revoked certs; business messages still undergo separate authorization.
7. **JDK 27 feature tests:** for supporting peers, verify negotiated hybrid group; for classical-only TLS 1.3 peers, verify policy-compliant fallback.
8. **SLOs and rollout:** measure handshake latency, connection pool/resumption, request p95/p99, error rates, CPU, and logs; canary per region/peer.
9. **Rollback:** retain JDK image, CA/truststore, private keys/certificates, and matching TLS/ingress configs; test rollback without breaking certificate rotation.

### 16.3. Placing policy in reviewable deployments

Never bake truststore passwords or secret files into plain-text image layers. Mount truststores/identity certs from a secrets system (Kubernetes Secret, vault, KMS/HSM) with service-read-only file permissions; **Secrets are not automatically encrypted safely in every state** unless the cluster enforces full protections. Choose stable image builds and native providers; audit actual command lines, environment injection, and volume mounts.

**Test real paths:** When files/volumes update in a cluster, a running Java process may still hold the **`SSLContext`/TrustManager initialized at startup**. Never assume certificate rotation “put the new file on disk” means persistent connections already picked up the new chain; use an `SSLContext` reload mechanism or framework-controlled rolling restart.

## 17. Mistakes to avoid

| Common “quick fix” | Why wrong/risky? | Use instead |
|---|---|---|
| `TrustManager` always succeeds. | Disables certificate validation; exposes to MITM. | Fix root/chain/SAN/PKIX per policy. |
| `HostnameVerifier` always returns true. | Accepts wrong-domain servers; breaks authentication. | Issue cert with right SAN/hostname or fix URL/SNI. |
| Enable TLSv1.0/1.1, SSLv3. | Protocol downgrade; violates security baseline. | Upgrade peer/LB/gateway to TLS 1.2/1.3. |
| Remove `TLS_RSA_*` from disabled list. | Restores static RSA key exchange without forward secrecy. | Enable ECDHE and strong ciphers on server. |
| Overwrite `jdk.tls.disabledAlgorithms` with a short list. | Can drop newly added JDK restrictions/protections. | Preserve defaults, review specific changes, inspect security properties. |
| Copy `java.security` verbatim from an older JDK. | Misses providers, new policies, and CA changes. | Manage selective profiles with reviewed `include`/supplemental files. |
| Import an internet server's leaf cert into truststore after a warning. | May trust an attacker or break on rotation. | Verify PKI/root fingerprints over a trusted channel. |
| Test SSL with OpenSSL and assume Java will PASS. | Different truststore, provider, policy, and SNI. | Run Java probe on the exact JVM and app client library. |
| Assume missing `trustStore` file makes JSSE fall back to `cacerts`. | With an invalid explicit path, SunJSSE can start with an empty truststore. | Verify file before startup; fail fast. |
| Put keystore passwords in CLI/CI logs. | Exposes secrets via process lists/artifacts. | Use secrets management, secure custom `SSLContext`, or protected configs. |
| Enable verbose `record,plaintext,packet` debug in production. | Data exposure risk, overhead, huge log volume. | Use `ssl,handshake,trustmanager` time-boxed on staging. |
| Skip client certs because “the TLS server is already trusted”. | mTLS requires **mutual** authentication. | Verify bidirectional KeyManager/TrustManager and authorization. |
| Pin `jdk.tls.namedGroups=x25519` on all JDK 27 services out of habit. | Can strip newly default-enabled hybrid PQC groups. | Review defaults/peer compatibility before customizing. |
| Treat JDK 27 hybrid TLS as a replacement for ML-DSA certs/CAs. | Key exchange is distinct from peer authentication. | Keep PKIX/SAN/identity checks; evaluate PQC certs separately. |

## 18. Pre-production review checklist

```text
[ ] Identified exact JDK vendor/update, JSSE provider, runtime image digest.
[ ] Recorded active TLS protocols, ciphers, and named groups of the exact JVM.
[ ] Cross-checked jdk.tls.disabledAlgorithms and jdk.certpath.disabledAlgorithms.
[ ] Did not re-enable SSLv3/TLS 1.0/1.1 or TLS_RSA_* just to pass tests.
[ ] Checked security files, custom -Djava.security.properties, and includes.
[ ] Checked java.home, cacerts, jssecacerts, and explicit trustStore path.
[ ] If trustStore is specified, file exists and storetype/password are valid.
[ ] Internal CA fingerprints verified over a trusted channel before import.
[ ] Server sends proper intermediate chain; leaf is unexpired with right SAN/EKU.
[ ] Checked expiry/clock, signature/key sizes, and revocation policy.
[ ] Server/mTLS client identity keystore has PrivateKeyEntry and right alias.
[ ] TLS handshake PASSES with Java HttpClient or real app client, right host/SNI.
[ ] Negative tests reject wrong hostname, expired cert, and untrusted CA.
[ ] mTLS authenticates both sides, with application authorization in place.
[ ] JDK 27: custom namedGroups and hybrid TLS 1.3 checked where applicable.
[ ] JDK 27: HSM/JCE provider compatibility with Generic key derivation checked if used.
[ ] JSSE/CertPath debug enabled only time-boxed, logs protected/redacted.
[ ] CI covers endpoint matrix (public, internal, proxy, mTLS, database/broker).
[ ] Canary, handshake latency/error alerts, and rollback for trust material ready.
[ ] Certificate rotation/reload/rollout tested with persistent connections.
```

### 18.1. Acceptance criteria

| Area | PASS criterion |
|---|---|
| **Configuration** | Security properties and system properties saved, reviewed, and accurate on the real runtime. |
| **Trust** | Valid PKIX path to trusted CA, hostname/SAN/EKU/cert validity verified, no trust-all. |
| **Compatibility** | Protocol/cipher/group negotiated successfully for supported peers; fails closed for weak peers. |
| **mTLS** | Both sides authenticate identity and application policy properly; secrets never exposed. |
| **Observability** | Logs/JFR available without abusing verbose TLS packet/plaintext dumps. |
| **Performance** | Handshake time, error rate, request p95/p99, and connection pools meet SLAs. |
| **Rollback** | Can roll back JDK/image and TLS material without reopening weak policies. |

## 19. Self-assessment exercises

**Exercise 1 — Truststore precedence:** If `-Djavax.net.ssl.trustStore=/tmp/not-found.p12` is passed to SunJSSE and the file does not exist, does the JVM automatically fall back to `cacerts`? Why is this a dangerous configuration bug when switching images?

**Exercise 2 — Chain vs hostname:** A server certificate is signed by a CA Java trusts, yet its SAN only lists `internal.example` while the client connects to `api.example`. Why must the HTTPS connection be rejected? What fix **preserves** hostname verification?

**Exercise 3 — TLS_RSA:** A peer on Java 24 only supports `TLS_RSA_WITH_AES_128_GCM_SHA256`. Why isn't this suite negotiated? Propose upgrading the peer to support ECDHE/TLS 1.3 and testing with a modern Java client.

**Exercise 4 — Security properties:** Distinguish `-Djavax.net.ssl.trustStore=...` from `jdk.certpath.disabledAlgorithms`. Why isn't `-Djdk.tls.disabledAlgorithms=...` a valid default configuration method across providers?

**Exercise 5 — Java audit:** Run `TlsSecurityAudit` on JDK 24 and 27 and compare outputs. Which fields prove configuration differs, and why does “Supported” not equal “Negotiated”?

**Exercise 6 — Handshake:** Run `HttpsHandshakeProbe` against a team-managed staging endpoint and record TLS protocol/cipher/peer certificates. Test mismatched hostname or missing private CA root cases; **never fix with trust-all**.

**Exercise 7 — Certificate metadata:** Run `X509CertificateAudit` on a leaf certificate. If `checkValidity()` PASSES, what conditions are still missing to accept a TLS server? List PKIX, trust anchor, SAN, EKU, and revocation.

**Exercise 8 — mTLS:** A client has a certificate in its truststore yet has no private key. Why **cannot it prove client identity**? Explain the proper roles of KeyManager and TrustManager.

**Exercise 9 — JDK 27 scenario:** A peer supports TLS 1.3 but not `X25519MLKEM768`. Must JDK 27 fail? Explain group fallback when the default list still includes classical groups.

**Exercise 10 — Custom JCE provider:** A JDK 27 handshake fails with `Could not generate secret` after switching providers. What release-note item regarding the `Generic` algorithm should be investigated, and what is the preferred fix instead of a long-term workaround?

**Exercise 11 — CI/CD:** Design a matrix covering public HTTPS, private CA, mTLS, and database TLS with negative tests. When certificate rotation occurs mid-rollout, how do you verify `SSLContext` reload and persistent connections?

**Exercise 12 — Failure analysis:** `openssl s_client` reports verify OK while the Java process reports `PKIX path building failed`. Build a checklist inspecting JDK truststore, SNI, explicit path, root CA, intermediates, provider, and policy.

## 20. Conclusion for current runtime transitions

Checking TLS and certificates when changing JDKs is more than asking “Does Java 24 support TLS 1.3?”. **JDK 24** introduces security property management via `include` and pattern-based cipher suite restrictions; static RSA key-exchange suites `TLS_RSA_*` are banned by default. **JDK 27** further adds TLS 1.3 hybrid key exchange `X25519MLKEM768`, preferred when both sides support it, along with a change that can affect **custom JCE providers**. Meanwhile, any JDK update or container image can change CA roots, algorithm policies, and the active TLS provider.

A sustainable workflow is **inventorying active configuration**, separating keystores from truststores, verifying `cacerts/jssecacerts` and explicit truststore paths, inspecting certificate chains, SAN, EKU, validity, ciphers, and PKIX; and then **running real handshakes** with the target JVM/app client. On failures, use controlled `javax.net.debug` and `java.security.debug=certpath` to find the cause, **never disabling identity verification or loosening banned algorithms**. Treat mTLS, secret storage, canaries, rotation, and rollback as mandatory parts of every runtime transition.

## 21. Official sources and practical documentation

1. [Oracle JDK 24 — Security Updates](https://docs.oracle.com/en/java/javase/24/migrate/security-updates.html) — security properties `include`, TLS cipher-pattern restrictions, TLS 1.3 session ticket config.
2. [Oracle JDK 24 — Release Notes](https://www.oracle.com/java/technologies/javase/24-relnote-issues.html) — JDK-8341964 and JDK-8245545 (banning `TLS_RSA_*`), security-libs changes.
3. [Oracle JDK 24 — JSSE Reference Guide](https://docs.oracle.com/en/java/javase/24/security/java-secure-socket-extension-jsse-reference-guide.html) — default TLS protocols, truststores, CertPath algorithm policy.
4. [Oracle JDK 27 — JSSE Reference Guide](https://docs.oracle.com/en/java/javase/27/security/java-secure-socket-extension-jsse-reference-guide.html) — current TLS configuration, key/trust managers, security properties, hybrid TLS, and debugging.
5. [Oracle JDK 27 — The Security Properties File](https://docs.oracle.com/en/java/javase/27/security/security-properties-file.html) — `Security.getProperty`, `java.security.properties`, `include`, file ownership, and profiles.
6. [Oracle JDK 27 — Release Notes](https://www.oracle.com/java/technologies/javase/27all-relnotes.html) — default hybrid groups, `Generic` provider change for TLS 1.3, compatibility notes.
7. [OpenJDK — JEP 527: Post-Quantum Hybrid Key Exchange for TLS 1.3](https://openjdk.org/jeps/527) — design and scope of JDK 27 hybrid key exchange.
8. [Inside.java — JDK 27 Post-Quantum Hybrid Key Exchange](https://inside.java/2026/05/17/quality-heads-up/) — default `X25519MLKEM768` group and how to test named groups.
9. [Oracle JDK 27 — keytool Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/keytool.html) — `-list -cacerts`, `-printcert -sslserver`, keystore/truststore import.
10. [Oracle JDK 27 — java Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html) — `-XshowSettings:security`, JVM system properties, and runtime diagnostics.
11. [Oracle JDK 27 — SSLContext API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/javax/net/ssl/SSLContext.html) — default context and key/trust managers.
12. [Oracle JDK 27 — SSLParameters API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/javax/net/ssl/SSLParameters.html) — enabled protocols/ciphers, endpoint identification, and named groups.
13. [Oracle JDK 27 — X509Certificate API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/security/cert/X509Certificate.html) — SAN, EKU, BasicConstraints, and validity checks.
14. [Oracle JDK 27 — HttpClient API](https://docs.oracle.com/en/java/javase/27/docs/api/java.net.http/java/net/http/HttpClient.html) — HTTPS client used in the probe, SSL session, and timeout.
15. [Oracle JDK 27 — JSSE Debugging TLS Connections](https://docs.oracle.com/en/java/javase/27/security/java-secure-socket-extension-jsse-reference-guide.html) — `javax.net.debug=ssl,handshake,trustmanager`.
16. [Oracle JDK 27 — Java Security Developer's Guide](https://docs.oracle.com/en/java/javase/27/security/) — PKIX, provider/keystores/SSL security.
17. [OpenJDK — JEP 496: ML-KEM](https://openjdk.org/jeps/496) and [JEP 497: ML-DSA](https://openjdk.org/jeps/497) — distinguishing JCA PQC algorithms from JDK 24 vs JDK 27 hybrid TLS KEX.
18. [RFC 8446 — TLS 1.3](https://www.rfc-editor.org/rfc/rfc8446) — handshake/cryptographic negotiation rules.
19. [RFC 5280 — PKIX Certificate and CRL Profile](https://www.rfc-editor.org/rfc/rfc5280) — chain validation, KeyUsage, EKU, and certificate profiles.
20. [RFC 9525 — Service Identity in TLS](https://www.rfc-editor.org/rfc/rfc9525) — updated guidance on verifying hostnames and service identity in TLS.

> **Practice scope:** All hostnames, `/secure/...` paths, certificates, JARs, and passwords mentioned in this lesson are illustrative examples or learner-supplied system data. No real certificates or private keys were generated or exported. Authoring at **STEP 4** does not yet include running TLS tests against organizational endpoints, load tests, or the specialized **STEP 6** Content QA review.
