# Distinguishing CA Trust from Server Identity Verification in Java 10+ TLS/HTTPS Connections

## 1. Two Different Questions That Must Both Be Answered

When a Java client calls `https://api.example.com`, the server sends an X.509 certificate during the TLS handshake. For the connection to be genuinely authenticated, the client must satisfy **two distinct requirements**:

1. **CA trust / certificate-path validation:** does the server certificate belong to a validly signed path leading to a **trust anchor** accepted by the client, with valid dates, key usage, algorithm constraints, and applicable conditions?
2. **Server identity verification (endpoint identification / hostname verification):** does that certificate actually represent **`api.example.com`**, the service name the client genuinely intends to connect to?

**Both must pass.** A CA can issue valid certificates for many different domain names. A certificate whose signature chain leads to a trusted CA **does not mean it is permitted to impersonate every hostname**.

```text
Client: https://api.example.com
                |
TLS server sends leaf certificate:
  Issuer: valid CA trusted by client
  Subject Alternative Name: DNS=other.example.com
                |
                +--> Certificate chain valid?    YES
                +--> Matches api.example.com?    NO
                |
                v
         REJECT HTTPS CONNECTION
```

If you trust only the CA without checking the hostname, someone controlling a route/DNS/proxy can present a valid certificate **for their own website**, causing the client to accept the wrong target server. If you check only the hostname without trusting the chain, an attacker can also self-generate a certificate containing a SAN for any domain.

**Java 10 module context:** **JEP 319 — Root Certificates** added a default set of root CA certificates to appropriate OpenJDK builds. That **improves the ability to build trust chains**, without eliminating the requirement to verify endpoint identity. This lesson focuses on mechanisms **still applicable in modern JDKs** and does not instruct bypassing TLS.

## 2. Learning Outcomes

After this lesson, you will be able to:

1. Distinguish root CA, intermediate CA, and leaf/server certificate.
2. Explain trust anchor, certificate chain, and PKIX validation.
3. Distinguish certificate signature/trust from TLS server identity.
4. Describe why a trusted public CA can still sign a certificate for the wrong hostname.
5. Read SAN `dNSName` and `iPAddress`, understanding DNS name ≠ IP literal.
6. Avoid relying on `Common Name (CN)` as a hostname source per RFC 9525.
7. Understand the roles of `cacerts`, `jssecacerts`, custom truststores, and JEP 319.
8. Understand the difference between a truststore and a keystore containing a private key.
9. Distinguish hostname verification from SNI (Server Name Indication).
10. Understand how Java `TrustManagerFactory`/`X509ExtendedTrustManager` and `SSLParameters` work together.
11. Enable `setEndpointIdentificationAlgorithm("HTTPS")` when using raw `SSLSocket` appropriately.
12. Use high-level HTTP clients that enforce HTTPS verification by default.
13. Recognize when revocation/OCSP, validity, EKU, and algorithm policies can cause failures.
14. Avoid `TrustManager` implementations that ignore certificates and `HostnameVerifier`s that always return true.
15. Practice locally only: create CAs and a leaf with SAN using `keytool`.
16. Write and run a Java 17+ program testing three independent scenarios of CA trust and hostname.
17. Correctly categorize `PKIX path building failed` and `No subject alternative name matching` errors.
18. Understand the impact of proxies, load balancers, mTLS, and CA rotation.
19. Produce a TLS client checklist preserving both security requirements across JDK upgrades.

## 3. Root CA, Intermediate CA, and Leaf Certificate

A certificate chain typically has the structure:

```text
Root CA certificate
  (client places trust via truststore / trust anchor)
            |
            | signs subordinate CA certificate
            v
Intermediate CA
  CA=TRUE, keyCertSign, constraints
            |
            | signs server certificate
            v
Leaf / End-entity certificate
  SAN: DNS=api.example.com
  Extended Key Usage: serverAuth
  Server's public key
```

**Root CA** is the trust anchor the client has chosen to trust. **Intermediate CA** usually does not need to be imported as an anchor if the client can construct a valid chain to a trusted root. **Leaf certificate** must match the endpoint and intended usage.

The server normally sends the leaf and required intermediates, without necessarily sending the root since the root is already stored on the client.

Details to distinguish:

- The **issuer** signature proves the cert was signed by the issuer using the matching private key.
- `BasicConstraints` controls whether a cert may act as a CA.
- `KeyUsage` (e.g., `keyCertSign`) and `ExtendedKeyUsage` restrict roles.
- Trust comes from the client **actively accepting the trust anchor**, not merely from a certificate claiming "Root CA."
- A trusted CA can issue certificates for **many different service names**; that is why hostname checking remains mandatory.

A server certificate signed by a trusted CA is **only one of the necessary conditions**, not a sufficient condition.

## 4. What Does a Truststore Contain and How Does It Differ from a Keystore?

A **truststore** holds public certificates/trust anchors used by the application to verify certificate chains. It is **not** a place where the client must store the server's private key.

A **keystore containing a key entry** on the server typically contains the server private key and certificate chain so the server **proves key possession** during the TLS handshake.

| Contents | Client truststore | Server keystore |
| --- | --- | --- |
| Root CA public certificates | Usually present | May be present to build chain |
| Server leaf public certificate | Not necessarily, per trust policy | Present |
| Server **private key** | **Should not be present** | **Present, must be protected** |
| Purpose | Verify peer's trust chain | Prove identity to peer |
| Related Java config | `TrustManagerFactory` | `KeyManagerFactory` |

In mTLS, a client may need a **separate private-key keystore** so the server can authenticate the client. That does not replace the client using a truststore to authenticate the server.

### Java JSSE Trust Sources

On applicable SunJSSE JDKs:

- `$JAVA_HOME/lib/security/cacerts`: default CA truststore of that JDK build.
- `jssecacerts`: JSSE-specific truststore if present, prioritized per JSSE lookup rules.
- `-Djavax.net.ssl.trustStore=...`, `-Djavax.net.ssl.trustStoreType=...`: selects a custom truststore for the process.
- `TrustManagerFactory.init(KeyStore)`: supplies trust material for a specific context.

Launcher example:

```bash
java -Djavax.net.ssl.trustStore=client-trust.p12 \
     -Djavax.net.ssl.trustStoreType=PKCS12 \
     -jar app.jar
```

If the truststore requires a password, supply it via an appropriate secrets management mechanism. **Never put real passwords into Git, logs, or public command examples.**

**Core point:** changing the truststore changes the set of CAs the client accepts; it **does not automatically change the hostnames a certificate is permitted to represent**.

## 5. What Did Java 10's JEP 319 Accomplish?

**JEP 319 — Root Certificates** enabled distributing a default set of root CA certificates with OpenJDK in the Java 10 era. Previously, some OpenJDK builds shipped an empty `cacerts`, causing failures when validating certificate chains of ordinary HTTPS websites.

Primary effects:

- Provides Java clients with a ready set of **public trust anchors** in appropriate JDK builds.
- Reduces the need to manually import public root CAs just to access the Internet.
- Allows the PKIX trust manager to build chains to those roots.

However, JEP 319:

- **Does not grant a CA's certificate permission to be used with any hostname.**
- **Does not eliminate SAN matching.**
- **Does not guarantee every public root CA exists in every JDK.**
- **Does not guarantee root CAs and distrust policies stay unchanged over the years.**
- **Does not automatically trust an organization's private/internal CAs.**
- **Does not alter the requirement to use public/private keys properly.**

An organization may still need a custom truststore for internal CAs. However, adding a private CA to the default truststore **expands the trust scope** across services using that truststore, so scope and fingerprint must be controlled.

## 6. What Makes a Certificate Path Valid?

In PKIX path validation, steps can include:

1. Constructing a valid path from the leaf to a client-configured trust anchor.
2. Verifying signatures/relationships between issuer and subject.
3. Checking `notBefore`, `notAfter` validity periods.
4. Checking `BasicConstraints` and `pathLenConstraint` of intermediate CAs.
5. Checking `KeyUsage` and `ExtendedKeyUsage` appropriate for a TLS server.
6. Checking policy/algorithm constraints, such as weak keys/signatures blocked by the JDK.
7. Checking `NameConstraints` or other restrictions when applicable.
8. Checking revocation status per **actual configuration** if required by policy.

**Do not oversimplify** path verification to "issuer name equals root name." Signatures, public keys, chains, and constraints are what matter.

### Warning About Revocation

A JSSE PKIX trust manager created via `TrustManagerFactory.init(KeyStore)` may **not enable revocation checking by default** per provider configuration. To require CRL/OCSP, configure policies and access mechanisms for revocation data appropriately.

Do not assume every Java HTTPS connection queries OCSP/CRL automatically; nor should you disable revocation checking arbitrarily if your application already enables it by security policy.

### A Valid Path Still Says Nothing About the Hostname

A path to a trusted CA may be valid for `other.example.net` yet not for `api.example.com`. The endpoint identity layer must check next.

## 7. What Does Endpoint Identity Verification Check?

An HTTPS client calls:

```text
https://billing.example.com/orders
```

The reference identity is normally the hostname from the URL: **`billing.example.com`**. The client compares it against the server leaf certificate's identity, primarily in the **Subject Alternative Name (SAN)** extension.

Example:

```text
Subject: CN=billing.example.com
Subject Alternative Name:
  DNS:billing.example.com
  DNS:api.example.com
```

This SAN matches `billing.example.com` and `api.example.com`, and **does not** match `admin.example.com` just because they share the same base domain.

Never let the server choose which name to check by reading the SAN and switching the target name. **The client must know the service name it intends to contact before verification**, from a trusted URL/configuration.

### CN and Current Standards

**RFC 9525 (2023)** is the current standard for service identity verification, replacing RFC 6125. It requires using SAN for appropriate DNS/IP identities, and **does not** rely on Common Name (CN) as a fallback identifier.

Some older implementations or versions have CN fallback for historical compatibility. **Do not design new certificates relying on CN fallback**; issue explicit SANs.

## 8. DNS SAN Differs from IP SAN

Two identifier types:

- `dNSName`: e.g., `api.example.com` or `localhost`.
- `iPAddress`: e.g., `127.0.0.1` or a valid IPv6 address.

A certificate:

```text
SAN: DNS=localhost
```

does not automatically match the reference name `127.0.0.1`, even though DNS `localhost` usually resolves to the loopback IP.

A certificate:

```text
SAN: IP=127.0.0.1
```

does not automatically match the name `localhost`.

**Reason:** the reference identity is **the name the client wants to authenticate**, not merely the final TCP address. DNS resolution and TLS identity are separate steps.

### Wildcards Are Restricted

Per RFC 9525, a wildcard in a DNS-ID, if supported, should only be **the entire leftmost label**, such as `*.example.com`, not any arbitrary string ending in `example.com`.

Do not write your own check like:

```java
// Don't do this: manually checking host with endsWith(...) instead of TLS engine.
boolean accepted = hostname.endsWith(".example.com");
```

The snippet above is not a standalone program; it illustrates an **anti-pattern** that can miss single-level wildcard rules, IDNA, and edge cases.

## 9. Matrix of CA Trust and Hostname

| Path/CA trust | Endpoint identity | HTTPS accepted? |
| --- | --- | --- |
| **PASS** | **PASS** | Potentially yes, if other TLS conditions are also valid |
| **PASS** | **FAIL** | **Rejected** |
| **FAIL** | **PASS** | **Rejected** |
| **FAIL** | **FAIL** | **Rejected** |

"Independent" here describes **two security requirements that both must hold**, without mandating that the JVM invoke two callbacks in a fixed order. `X509ExtendedTrustManager` can combine trust path and hostname checking within the **same TLS handshake** when configured properly.

### Two Distinct Security Bugs

**Trust-all:** a client skips checking trust anchors, making it accept an attacker's self-signed certificate with a **matching SAN**.

**Hostname verification disabled:** the client still checks the CA yet can accept a valid certificate issued by that CA **for a different domain**.

**Never use either bypass**, even in staging or internal services, unless it is a specially designed isolated test environment handling no sensitive data. This lesson performs genuine checks, with no bypasses.

## 10. Java APIs in JSSE

| API | Purpose |
| --- | --- |
| `KeyStore` | Stores certificate/key entries, used as keystore or truststore |
| `TrustManagerFactory` | Creates trust managers by algorithm, e.g., `PKIX` |
| `X509TrustManager` | Verifies peer certificate/chain |
| `X509ExtendedTrustManager` | Checks chain with `SSLSocket`/`SSLEngine` context and SSL parameters |
| `SSLContext` | Creates TLS factories/engines with configured key managers and trust managers |
| `SSLParameters` | Controls protocols, algorithm constraints, SNI, and endpoint identification |
| `SSLSocket` | TLS socket with `startHandshake()` |
| `SSLEngine` | TLS engine for custom I/O, carrying the same identity checking requirements |
| `HttpsURLConnection` | HTTP-over-TLS client with appropriate hostname verification by default |
| `java.net.http.HttpClient` | Modern JDK HTTP client using HTTPS peer identity verification |

`X509ExtendedTrustManager` solves a crucial problem: the older `checkServerTrusted(chain,authType)` method does not know which hostname is being connected to. The extended interface can inspect the socket/engine and endpoint identification policy, thereby checking both path and identity in one call depending on the implementation.

**Do not write a custom trust manager just to redo what SunJSSE already supports.**

## 11. Raw `SSLSocket`: Must Explicitly Enable Endpoint Identification

Java example (abbreviated code):

```java
SSLSocket socket = (SSLSocket) context.getSocketFactory()
        .createSocket("api.example.com", 443);

SSLParameters parameters = socket.getSSLParameters();
parameters.setEndpointIdentificationAlgorithm("HTTPS");
socket.setSSLParameters(parameters);

socket.startHandshake();
```

`context` must be an `SSLContext` using a valid trust manager; imports, try-with-resources, and exception handling are needed for a complete program. See **Section 19** for a standalone Java 17+ program.

Key points:

- `SSLContext.getInstance("TLS")` **does not automatically** enable HTTPS hostname matching on every raw TLS socket.
- Call `setEndpointIdentificationAlgorithm("HTTPS")` **before the handshake**.
- Use the right service hostname from a **trusted** URL/configuration.
- Do not transmit sensitive data before peer authentication succeeds.
- If `SSLHandshakeException` occurs, **never disable verification to retry**.

### Protocols Other Than HTTPS

The `"HTTPS"` algorithm applies HTTPS endpoint identification rules. Other TLS protocols have their own profiles/rules (for example `LDAPS`). Do not blindly apply HTTP hostname rules to every TLS protocol.

## 12. How Do High-Level Clients Handle Hostnames?

On SunJSSE/JDK, high-level HTTPS APIs normally enable server identity checks by default:

```java
var connection = (javax.net.ssl.HttpsURLConnection)
        new java.net.URL("https://api.example.com").openConnection();
connection.connect();
```

With Java 11+:

```java
var client = java.net.http.HttpClient.newHttpClient();
var request = java.net.http.HttpRequest.newBuilder(
        java.net.URI.create("https://api.example.com/health"))
        .GET().build();
var response = client.send(
        request, java.net.http.HttpResponse.BodyHandlers.ofString());
```

Both snippets are API examples **that make network calls** and must live inside a method handling exceptions; they are not offline programs. They illustrate how clients derive the **hostname from the URL**.

### `HostnameVerifier` Warning

Never write:

```java
// ANTI-PATTERN: DO NOT use in practice.
// connection.setHostnameVerifier((host, session) -> true);
```

Returning `true` unconditionally removes protection against host spoofing.

Likewise, never create an `X509TrustManager` with an empty `checkServerTrusted(...)` and treat it as "fixing HTTPS." If the certificate is wrong, **fix the chain, SAN, target hostname, or truststore**, rather than dropping authentication.

## 13. SNI Is Not Identity Verification

**SNI — Server Name Indication** lets the client send a DNS name in the TLS handshake so the server knows which certificate to select when one IP hosts multiple virtual hosts.

```text
Client -> Load balancer IP
          SNI: api.example.com
          |
Server selects leaf certificate
          SAN: DNS=api.example.com
          |
Client still checks:
  (1) is the certificate chain trusted?
  (2) is api.example.com in a matching SAN?
```

**SNI is a certificate-selection hint**, not authentication that the certificate is right. The server might return a different cert or not support SNI; the client must still verify.

### Proxies and Multiple TLS Hops

If a client calls `https://service.company.example` through a reverse proxy, the name to verify is usually `service.company.example`—the service URL name. The proxy may terminate TLS there and open another TLS connection to the backend; **each TLS hop** has its own security/trust/identity policy.

Do not default to using an internal backend container's name in place of the public hostname requested by the client, or skip hostname checking just because a load balancer's IP differs from an expected A record.

## 14. CA Rotation, Browser/JDK Stores, and JEP 319

Different JDK builds can contain different sets of root CAs. Trust data updates per vendor policies and security updates. The exact same website may work on one runtime and fail on another because:

- A root CA is missing or has been distrusted.
- The server's intermediate chain is incomplete.
- The truststore was overridden by a container or command line.
- Signature algorithm/key size is rejected by current policy.
- DNS/SNI routes to a different certificate.
- The machine clock is wrong or the certificate expired.
- A client framework altered hostname handling.

**Never hardcode a Java 10 root certificate list as eternal truth.** JEP 319 was a milestone in OpenJDK distribution; CA trust is a system **requiring update management**.

**TLS/browser differences:** a Java client is not guaranteed to use the exact same OS/browser truststore across all platforms. Do not infer "the browser can reach it, so Java definitely trusts the same CA."

## 15. Offline Lab: Designing Three Cases

Using `keytool`, we create:

- **Lab Root CA**: CA A used to sign the server leaf certificate.
- **Other Root CA**: CA B that does not sign the server certificate.
- **Server certificate**: has `SAN: DNS=localhost`, signed by CA A.
- **`server.p12`**: holds server private key and certificate chain.
- **`trust-good.p12`**: client trusts CA A.
- **`trust-bad.p12`**: client trusts only CA B.

Three handshakes:

| Run | Truststore | Name to verify | Leaf SAN | Result |
| --- | --- | --- | --- | --- |
| A | Trusts Lab Root CA | `localhost` | `DNS:localhost` | **Succeeds** |
| B | Trusts Lab Root CA | `127.0.0.1` | `DNS:localhost` | **Rejected for wrong identity** |
| C | Trusts only Other Root CA | `localhost` | `DNS:localhost` | **Rejected for untrusted chain** |

The program binds the server only on `127.0.0.1`. It does not access the Internet, does not modify `cacerts`, and uses no insecure trust manager/hostname verifier.

**Workflow requires JDK 17+ with `keytool`, `javac`, `java`.** Password `changeit` and 30-day validity are solely for **temporary test** files. Never use these private keys as a production CA or server cert.

## 16. Creating Two Test CAs with `keytool`

In a **separate empty directory**, run Unix-like shell commands:

```bash
keytool -genkeypair -alias lab-ca \
  -keyalg RSA -keysize 2048 \
  -dname "CN=Lab Root CA,O=Training" \
  -ext "bc=ca:true,pathlen:0" \
  -ext "ku=keyCertSign,cRLSign" \
  -validity 30 -storetype PKCS12 \
  -keystore lab-ca.p12 -storepass changeit \
  -keypass changeit -noprompt

keytool -genkeypair -alias other-ca \
  -keyalg RSA -keysize 2048 \
  -dname "CN=Other Lab Root,O=Training" \
  -ext "bc=ca:true,pathlen:0" \
  -ext "ku=keyCertSign,cRLSign" \
  -validity 30 -storetype PKCS12 \
  -keystore other-ca.p12 -storepass changeit \
  -keypass changeit -noprompt
```

Each CA has a **different private key**. Lab root CA is permitted to sign certs per `BasicConstraints`/`KeyUsage`; the other CA is a control that does not sign the leaf.

**Do not import `lab-ca.p12` into the client truststore**: that file contains the CA private key. Instead we will export/import only the **public root certificate** `lab-ca.crt`.

### Creating Server Keypair and CSR

```bash
keytool -genkeypair -alias localhost \
  -keyalg RSA -keysize 2048 \
  -dname "CN=localhost,O=Training" \
  -ext "san=dns:localhost" \
  -validity 30 -storetype PKCS12 \
  -keystore server.p12 -storepass changeit \
  -keypass changeit -noprompt

keytool -certreq -alias localhost \
  -keystore server.p12 -storepass changeit \
  -file server.csr
```

`server.csr` is a certificate signing request and does not hold the server private key.

## 17. Signing the Leaf with SAN and Creating Client Truststores

Use CA A to sign the leaf:

```bash
keytool -gencert -alias lab-ca \
  -keystore lab-ca.p12 -storepass changeit \
  -infile server.csr -outfile server.crt -rfc \
  -validity 30 \
  -ext "san=dns:localhost" \
  -ext "ku=digitalSignature,keyEncipherment" \
  -ext "eku=serverAuth"
```

**SAN is only `DNS=localhost`.** We deliberately **omit** `IP=127.0.0.1` to produce the hostname mismatch scenario.

Export both public CA certificates:

```bash
keytool -exportcert -rfc -alias lab-ca \
  -keystore lab-ca.p12 -storepass changeit \
  -file lab-ca.crt

keytool -exportcert -rfc -alias other-ca \
  -keystore other-ca.p12 -storepass changeit \
  -file other-ca.crt
```

Load root A's certificate and the root-A-signed leaf into the **server key chain**:

```bash
keytool -importcert -alias lab-ca \
  -file lab-ca.crt -keystore server.p12 \
  -storepass changeit -noprompt

keytool -importcert -alias localhost \
  -file server.crt -keystore server.p12 \
  -storepass changeit -noprompt
```

Create the good (A) and bad (B) truststores:

```bash
keytool -importcert -alias lab-ca \
  -file lab-ca.crt -storetype PKCS12 \
  -keystore trust-good.p12 -storepass changeit -noprompt

keytool -importcert -alias other-ca \
  -file other-ca.crt -storetype PKCS12 \
  -keystore trust-bad.p12 -storepass changeit -noprompt
```

Inspect SAN and chain:

```bash
keytool -list -v -alias localhost \
  -keystore server.p12 -storepass changeit
keytool -printcert -file server.crt
```

Look for `SubjectAlternativeName: DNSName: localhost` and the chain `server certificate -> lab-ca`. Detailed `keytool` output should not be treated as invariant across JDK builds.

### PowerShell on Windows

The trailing `\` is Bash line-continuation syntax and **does not** apply in PowerShell. Write each `keytool` command above on **one line** or use proper PowerShell line continuation. One-line example:

```powershell
keytool -genkeypair -alias lab-ca -keyalg RSA -keysize 2048 -dname "CN=Lab Root CA,O=Training" -ext "bc=ca:true,pathlen:0" -ext "ku=keyCertSign,cRLSign" -validity 30 -storetype PKCS12 -keystore lab-ca.p12 -storepass changeit -keypass changeit -noprompt
```

**Never pass real passwords on the production command line**; `-storepass changeit` in the lab uses a predictable password for reproducible experiments, not a secret-storage best practice.

### After Learning

Delete the temporary directory containing `lab-ca.p12`, `other-ca.p12`, and `server.p12` using proper cleanup steps. Never use these temporary keys for public endpoints and **never import the lab root CA into your machine's default truststore**.

## 18. Why Does the Lab Use Two Root CAs?

If we only created a self-signed server certificate and imported the leaf itself as a trust anchor, we could still demonstrate hostname verification. However, that setup can make learners confuse **direct leaf trust** with a **CA-issued certificate chain**.

This lesson separates:

```text
                      Lab Root CA (A)
                      TRUSTED in trust-good.p12
                             |
                             | signs
                             v
                 server leaf: DNS=localhost
                             |
                             v
                 SSLServerSocket (127.0.0.1)

Other Root CA (B)
TRUSTED in trust-bad.p12
      |
      x DOES NOT sign server leaf
```

As a result:

- Same leaf, truststore A, and reference name `localhost` → PASS.
- Same leaf, truststore A, yet reference identity IP `127.0.0.1` → FAIL **name**.
- Same leaf, truststore B, and reference name `localhost` → FAIL **trust**.

**Two variables are tested independently** in the same local loopback environment.

## 19. Standalone Java 17+ Program

Create **`TlsCertificateIdentityDemo.java`** in the same directory as `server.p12`, `trust-good.p12`, and `trust-bad.p12`:

```java
import java.io.IOException;
import java.net.InetAddress;
import java.net.Socket;
import java.nio.file.Path;
import java.security.KeyStore;
import javax.net.ssl.KeyManagerFactory;
import javax.net.ssl.SSLContext;
import javax.net.ssl.SSLHandshakeException;
import javax.net.ssl.SSLParameters;
import javax.net.ssl.SSLServerSocket;
import javax.net.ssl.SSLSocket;
import javax.net.ssl.TrustManagerFactory;

public final class TlsCertificateIdentityDemo {
    private static final char[] PASSWORD = "changeit".toCharArray();

    private static KeyStore load(Path path) throws Exception {
        KeyStore store = KeyStore.getInstance("PKCS12");
        try (var in = java.nio.file.Files.newInputStream(path)) {
            store.load(in, PASSWORD);
        }
        return store;
    }

    private static SSLContext serverContext(Path directory) throws Exception {
        var kmf = KeyManagerFactory.getInstance(
                KeyManagerFactory.getDefaultAlgorithm());
        kmf.init(load(directory.resolve("server.p12")), PASSWORD);
        SSLContext context = SSLContext.getInstance("TLS");
        context.init(kmf.getKeyManagers(), null, null);
        return context;
    }

    private static SSLContext clientContext(Path storeFile) throws Exception {
        var tmf = TrustManagerFactory.getInstance("PKIX");
        tmf.init(load(storeFile));
        SSLContext context = SSLContext.getInstance("TLS");
        context.init(null, tmf.getTrustManagers(), null);
        return context;
    }

    private static boolean succeeds(SSLContext context, int port,
                                    String expectedHost) throws Exception {
        // Both tests contact the same local TCP address.
        try (Socket raw = new Socket(InetAddress.getByName("127.0.0.1"), port);
             SSLSocket socket = (SSLSocket) context.getSocketFactory()
                     .createSocket(raw, expectedHost, port, true)) {
            SSLParameters p = socket.getSSLParameters();
            p.setEndpointIdentificationAlgorithm("HTTPS");
            socket.setSSLParameters(p);
            socket.startHandshake();
            return true;
        } catch (SSLHandshakeException rejected) {
            return false;
        }
    }

    public static void main(String[] args) throws Exception {
        Path directory = Path.of(args[0]);
        SSLContext server = serverContext(directory);
        SSLContext trusted = clientContext(directory.resolve("trust-good.p12"));
        SSLContext wrongCa = clientContext(directory.resolve("trust-bad.p12"));

        try (SSLServerSocket listener = (SSLServerSocket)
                server.getServerSocketFactory().createServerSocket(
                        0, 3, InetAddress.getByName("127.0.0.1"))) {
            int[] accepted = {0};
            Thread worker = new Thread(() -> {
                for (int i = 0; i < 3; i++) {
                    try (SSLSocket peer = (SSLSocket) listener.accept()) {
                        accepted[0]++;
                        peer.setSoTimeout(4000);
                        try {
                            peer.startHandshake();
                        } catch (IOException expectedClientRejection) {
                            // The client may close after rejecting the certificate.
                        }
                    } catch (IOException error) {
                        throw new IllegalStateException(error);
                    }
                }
            }, "tls-lab-server");
            worker.start();

            boolean correct = succeeds(trusted, listener.getLocalPort(), "localhost");
            boolean wrongName = succeeds(trusted, listener.getLocalPort(), "127.0.0.1");
            boolean wrongRoot = succeeds(wrongCa, listener.getLocalPort(), "localhost");

            worker.join(5000);
            if (worker.isAlive()) {
                throw new IllegalStateException("Server did not finish");
            }
            if (!correct || wrongName || wrongRoot || accepted[0] != 3) {
                throw new AssertionError("Unexpected TLS result");
            }

            System.out.println("correctHostAndTrustedCA=true");
            System.out.println("wrongHostButTrustedCARejected=true");
            System.out.println("correctHostButWrongCARejected=true");
            System.out.println("serverConnections=" + accepted[0]);
            System.out.println("noTrustAllOrBypass=true");
        }
    }
```

Commands:

```bash
javac --release 17 -encoding UTF-8 TlsCertificateIdentityDemo.java
java TlsCertificateIdentityDemo .
```

**Exact verified stdout on HotSpot JDK 24:**

```text
correctHostAndTrustedCA=true
wrongHostButTrustedCARejected=true
correctHostButWrongCARejected=true
serverConnections=3
noTrustAllOrBypass=true
```

The program uses `TrustManagerFactory.getInstance("PKIX")` for the client contexts and **`setEndpointIdentificationAlgorithm("HTTPS")`** on each TLS socket **before** `startHandshake()`.

### Why Pass `expectedHost` Separately from the TCP Address?

All three raw TCP connections connect to `127.0.0.1` to avoid DNS dependencies and guarantee the same server. `SSLSocketFactory.createSocket(rawSocket, expectedHost, port, true)` sets the peer identity for the TLS layer for **experimental** purposes.

In real applications, the verified hostname must be the **service identity trusted and targeted by the client**, usually from a URL. Never substitute another name just to make a connection succeed.

### Why Not Assert on Exception Text?

SunJSSE may change message wording across versions, such as "No subject alternative names matching IP address ..." and "PKIX path building failed." Instead of depending on exact wording, the demo checks success/failure with `SSLHandshakeException` and leaves security checks intact.

### Why Is the Server Built with `SSLServerSocket`?

So we need neither the Internet nor a public HTTPS server while still running a real TLS handshake with a certificate chain. The demo **does not** send an HTTP request; it specifically tests certificate trust and endpoint identification in TLS.

### Limitations of the Example

- Certificate validity is very short; do not use in production.
- Server binds only to `127.0.0.1`, not listening on public interfaces.
- Hardcoded password is lab data only.
- Revocation/OCSP/Certificate Transparency are not part of the tested cases.
- Java SE does not guarantee every JSSE provider produces identical exception text.
- Results were **verified on HotSpot JDK 24**; do not assert a custom provider has identical config/behavior.
- No trust-all or hostname-check bypasses are used.

## 20. Exact Analysis of the Five Stdout Lines

**`correctHostAndTrustedCA=true`**

The server chain leads to `lab-ca` trusted by `trust-good.p12`, and SAN `DNS=localhost` matches reference name `localhost`. This is the case where **both trust and identity pass**.

**`wrongHostButTrustedCARejected=true`**

The client **still** trusts root A, yet the reference name is **IP `127.0.0.1`**, whereas the certificate contains only **DNS SAN `localhost`**. The TLS handshake is rejected. This demonstrates that **CA trust does not replace hostname/IP identity matching**.

**`correctHostButWrongCARejected=true`**

The client uses `trust-bad.p12` which trusts only root B (which did not sign the leaf), even though the name `localhost` matches. The TLS handshake is rejected. This demonstrates that **a matching hostname does not replace a valid trust anchor**.

**`serverConnections=3`**

The local TLS server accepted three TCP connections. That does not mean all three TLS handshakes succeeded.

**`noTrustAllOrBypass=true`**

The lesson uses PKIX trust managers and enables HTTPS endpoint identification rather than accepting all certificates via custom logic. This describes the safety of the lab configuration, not a guarantee about the Internet network.

## 21. HTTPS Errors and How to Classify Them

### 21.1. `PKIX path building failed`

Typically indicates failure to build a chain to a client-trusted CA, or PKIX rules invalidating the path.

Check:

- Which **truststore** is the client using?
- Is the right root CA certificate/trust anchor present?
- Did the server send the appropriate intermediate certificate?
- Are issuer/subject signatures, validity, and constraints valid?
- Is there a new JDK distrust/algorithm policy?

**Never fix with a trust-all `TrustManager`.**

### 21.2. `No subject alternative DNS name matching ...`

The leaf SAN lacks the DNS hostname the client must verify, or matching rules disallow it. **Fix the SAN or use the right URL hostname**, rather than just importing another root.

### 21.3. `No subject alternative names matching IP address ...`

The client used an IP literal while the leaf lacks an `iPAddress` SAN for that address. A DNS SAN may resolve to that IP yet **does not replace** an IP SAN.

### 21.4. `CertificateExpiredException` / `CertificateNotYetValidException`

The certificate is outside its allowed validity period or the client's clock is wrong. Check time sync and certificate issuance/renewal; never disable validity checks.

### 21.5. `Algorithm constraints check failed`

A key or signature algorithm may be rejected by JDK policy. Inspect security properties such as `jdk.certpath.disabledAlgorithms` and update the certificate/CA; do not arbitrarily weaken JVM-wide security.

### 21.6. Other `SSLHandshakeException`s

May stem from TLS protocol/cipher, SNI, mTLS client auth, network disconnect, or server misconfiguration. **Inspect the cause chain and runtime logs**, rather than assuming every handshake error is a missing CA.

## 22. Do Not Confuse Server Keystore Errors with Client Truststore Errors

| Symptom | Component to check |
| --- | --- |
| Server cannot start TLS | Private key/alias/password/certificate chain of the **server keystore** |
| Client lacks CA/trust anchor | **Client truststore** and certificate path |
| Client connects over TCP yet hits hostname mismatch | **Leaf SAN** vs. URL identity |
| Client connects by IP, cert has only DNS SAN | **IP SAN** or switch to the proper DNS URL |
| Behind load balancer receiving wrong cert | TLS terminator and **SNI** |
| Fails after upgrading to a new JDK | Security updates, CA distrust, algorithm constraints |
| mTLS server rejects client | Client certificate, CA, and application authorization |
| Raw `SSLSocket` skips name check | Endpoint identification not enabled |

**Do not apply the wrong kind of workaround**: adding a CA will not fix a hostname mismatch; changing a URL will not create a trust path; configuring SNI does not replace verifying trust and SAN.

## 23. How Should an Internal Private CA Be Deployed?

An organization may run its own CA for internal services. When a Java client trusts a private CA, it can accept server certificates issued by that CA **for matching names** and valid policies. The trust scope can span more than a single URL.

Recommendations:

- Verify the root CA's exact fingerprint/provenance before importing.
- Prefer an **application-scoped truststore** or dedicated `SSLContext` when controlling blast radius.
- Protect CA private keys inside a dedicated issuance system; never ship them into client containers.
- Do not modify JDK-wide `cacerts` just to fix one service without governance policy/authorization.
- Manage certificate rotation, expiration, and CA distrust.
- Keep endpoint identity verification enabled for internal DNS/IP names.
- Ensure any replacement truststore still contains other required trust anchors if the client also calls public services.
- Never store production passwords in source code/Git.

### Is Pinning Needed?

Certificate/public-key pinning can further restrict a peer yet increases downtime risk during rotation. It is not the default solution and **never permits skipping hostname verification** arbitrarily.

If pinning is required, maintain a threat model, backup pin/rotation plans, and control over permitted hostnames. In many internal systems, a dedicated truststore + proper SAN is simpler.

## 24. mTLS Is a Separate Authentication Direction

With **mutual TLS**, the server requires a client certificate while the client simultaneously still authenticates the server.

- **Client verifies server:** CA trust + server endpoint identity.
- **Server verifies client:** client certificate chain/trust policy, plus application determination of **client identity/authorization**.

Do not equate a CA-signed client cert with permission to call all APIs. A certificate may only prove a client principal's key; the application must still enforce authorization.

In Java, an mTLS client normally has **two separate data sources**:

1. A keystore holding the **client private key + certificate chain**.
2. A truststore used to verify the **server**.

The server has its own keystore and a truststore/identity policy for the client. None of this removes the hostname verification requirement.

## 25. Inspecting and Diagnosing Modern Java

When hitting TLS failures:

```bash
java -Djavax.net.debug=ssl,handshake,trustmanager \
     -jar app.jar
```

When diagnosing certificate paths:

```bash
java -Djava.security.debug=certpath \
     -jar app.jar
```

Check root CAs in the default truststore:

```bash
keytool -list -cacerts
```

**Note:** detailed logging can contain hostnames, certificate details, and sensitive metadata. Enable only when needed and control access/retention. Never share private keys or truststores containing secrets.

Nor should you conclude that simply because `keytool -list -cacerts` shows the root, **the application is using that exact file**: `jssecacerts`, `javax.net.ssl.trustStore`, or a custom `SSLContext` may override the default.

### Two Particularly Important Points

1. **A trust manager logging "trusted" is not enough to conclude the hostname matched**; inspect the final authentication outcome of the TLS connection.
2. **Never turn on insecure mode** just to stop errors in the logs; classify properly before fixing.

## 26. Design Mistakes and How to Fix Them

**Mistake A — "Trusted CA means any name is fine":** false. A CA can issue certs for many domains. **Fix:** verify SAN against the target name.

**Mistake B — "Hostname is right so skip the trust chain":** false. Attackers self-sign certs with any SAN they like. **Fix:** use trust anchors and PKIX checks.

**Mistake C — "CN is enough, no SAN needed":** legacy practice, non-compliant with RFC 9525. **Fix:** put the identity in the appropriate SAN.

**Mistake D — "DNS resolves to the same IP so the hostname matches":** false. IP SAN and DNS SAN are distinct.

**Mistake E — "SNI performs hostname verification":** false. SNI only helps the server pick a cert.

**Mistake F — "Returning true in `HostnameVerifier` is a quick fix":** dangerous. **Fix:** reissue the cert or use the right URL.

**Mistake G — "A trust-all `X509TrustManager` for internal services is harmless":** dangerous; eliminates authentication.

**Mistake H — "Arbitrarily import the CA into `cacerts`":** expands trust for other applications. **Fix:** check fingerprint and scope.

**Mistake I — "TLS automatically always checks CRL/OCSP":** cannot be assumed across every provider/config. **Fix:** verify revocation policy.

**Mistake J — "A PKIX error is a hostname error":** may be the wrong category; read the cause chain.

**Mistake K — "A hostname error is a CA error":** false; adding a CA does not fix a SAN.

**Mistake L — "Switching from `HttpsURLConnection` to raw `SSLSocket` stays just as safe":** you must explicitly enable endpoint identification.

**Mistake M — "Using an IP literal will match a DNS SAN":** false; requires an IP SAN or a DNS URL.

**Mistake N — "Having an mTLS client cert grants access to all endpoints":** false; authorization is still required.

**Mistake O — "JDK 10 root certificates never change":** false; monitor security updates.

**Mistake P — "Certificate Transparency, revocation, and hostname verification are all the same thing":** distinct; each mechanism has its own scope/policy.

**Mistake Q — "Every `SSLHandshakeException` comes from the truststore":** no; it can be TLS cipher, network, SNI, clientAuth, clock, etc.

## 27. Safe Deployment Checklist

1. **Does the target identity** of the HTTPS URL/service come from a trusted source?
2. **Does the client have a genuine PKIX trust manager** with no trust-all?
3. **Is the Root CA** inside the right effective truststore?
4. **Is the intermediate chain** complete and valid?
5. **Are signature, validity, and `KeyUsage`/EKU** suitable for TLS server auth?
6. **Are algorithm constraints** on the active JDK satisfied?
7. **Is the revocation policy** clearly defined and configured?
8. **Does `SAN dNSName`** match the actual hostname?
9. If the URL is an **IP literal**, is there a matching **`SAN iPAddress`**?
10. Are you avoiding legacy **CN fallback**?
11. Are wildcards used according to rules?
12. Does **SNI** direct the server to the right certificate?
13. Is it understood that SNI **does not replace hostname checks**?
14. Do raw `SSLSocket`/`SSLEngine` instances enable endpoint identification at the right time?
15. Are there any configs disabling `HttpsURLConnection` hostname verification?
16. Are any libraries/frameworks using insecure SSL modes?
17. Are custom CAs imported with the **appropriate scope**?
18. Are CA/server/client private keys properly protected?
19. Is there a plan for **leaf/CA rotation** and JDK trust policy updates?
20. Are mTLS identity and application authorization kept distinct?
21. Are **wrong-host** and **wrong-CA** scenarios properly tested?
22. Have DNS/proxy/load-balancer setups been checked so they do not return the wrong certificate?
23. Do TLS handshake failures fail closed?
24. Are security logs reviewed to ensure no private keys/secrets are emitted?
25. Have tests been run on the **exact deployed JDK vendor/build**?

## 28. Practical Exercises and Answers

**Question 1.** A cert is signed by a trusted CA yet contains only SAN `other.example.com`. Will a client calling `api.example.com` accept it?

**Question 2.** A leaf has SAN `api.example.com` yet is signed by an untrusted CA. Result?

**Question 3.** Do a Root CA and a leaf certificate play the same role?

**Question 4.** What did JEP 319 in Java 10 add?

**Question 5.** Does JEP 319 allow skipping hostname verification?

**Question 6.** How does CA trust differ from endpoint identity in the question each must answer?

**Question 7.** What does `TrustManagerFactory` do?

**Question 8.** What does `SSLParameters.setEndpointIdentificationAlgorithm("HTTPS")` solve?

**Question 9.** Can a raw `SSLSocket` by default be relied upon to always check hostnames?

**Question 10.** Does SAN `DNS:localhost` match `127.0.0.1`?

**Question 11.** Why is `CN=localhost` no longer a recommended design for new certs?

**Question 12.** Is a `HostnameVerifier` that always returns `true` safe?

**Question 13.** Does `SNI=api.example.com` itself prove the cert belongs to that host?

**Question 14.** Does `HttpsURLConnection` perform HTTPS hostname verification by default?

**Question 15.** When using a private CA, should the CA private key be placed in client truststores?

**Question 16.** Can importing an internal root CA expand trust beyond a single URL?

**Question 17.** Upon seeing `PKIX path building failed`, which factors should you check first?

**Question 18.** Upon seeing `No subject alternative name matching`, which factors should you check?

**Question 19.** Does Java JSSE by default always enable revocation checking with every `TrustManagerFactory.init(KeyStore)`?

**Question 20.** Why can a JDK update cause a previously working connection to be rejected?

**Question 21.** Why did the lab create two root CAs?

**Question 22.** Why did the lab use the same TCP `127.0.0.1` yet two reference names?

**Question 23.** Can an mTLS server skip application authorization after verifying the client certificate?

**Question 24.** When a TLS handshake fails, should you automatically disable verification and retry?

**Answers:**

1. **No**; CA trust PASSES, identity FAILS.
2. **Rejected**; a matching name does not replace a trust path.
3. No. Root serves as trust anchor; leaf represents the endpoint.
4. A default set of root CA certificates for appropriate OpenJDK builds.
5. No.
6. CA trust asks whether the chain to a trust anchor is valid; endpoint identity asks whether the server matches the intended target name.
7. Creates trust managers based on a truststore and algorithm.
8. Requires peer identity checking under HTTPS rules during the handshake.
9. No; endpoint identification must be enabled when using raw sockets directly.
10. No, because a DNS SAN is not an IP SAN.
11. RFC 9525 requires SAN; CN fallback is legacy compatibility.
12. No; MITM/host spoofing risk.
13. No; SNI only helps the server pick a certificate.
14. Yes, under standard SunJSSE/JDK HTTPS configuration.
15. No; only the public CA certificate is needed as a trust anchor.
16. Yes, the CA can issue certificates for many valid names.
17. Root/intermediate/truststore, signatures, validity, and PKIX constraints.
18. Reference hostname/IP vs. leaf SAN.
19. Cannot be assumed; check the revocation configuration.
20. CA distrust, disabled algorithms, truststore, or TLS defaults changed.
21. To test trust chain FAIL independently of hostname FAIL.
22. To keep transport identical while varying only the identity under verification.
23. No; application authorization is a separate step.
24. No; fail closed and fix the configuration/certificate per root cause.

## 29. Summary and Official Sources

- **Both CA/PKIX chain trust and server endpoint identity verification are required.**
- **Passing CA trust does not mean passing hostname verification**; a matching hostname likewise does not fix an untrusted chain.
- **Root CA is the trust anchor**; intermediate issues per constraints; leaf represents the service with the proper SAN.
- **Java 10 JEP 319** added root CA certificates to appropriate OpenJDK builds without removing hostname verification.
- **SAN `dNSName` and `iPAddress` are distinct**; do not treat DNS resolving to the same IP as identical identity.
- **Do not build new certificates relying on CN fallback**; follow RFC 9525.
- **SNI only helps select a cert**, not perform client-side verification.
- **PKIX `TrustManager` + HTTPS endpoint identification** are compatible, complementary components in Java JSSE.
- **`HttpsURLConnection`/`HttpClient`** have default HTTPS security; raw sockets must select the proper endpoint identification policy explicitly.
- **Never use trust-all / always-true verifiers.** On failure, fix the chain, trust anchors, SAN, or URL.
- **Private CAs/truststores** must be managed with scope, key security, rotation, and modern JDK trust policies.
- The local JDK 17+ lab produced: **right CA/right hostname → accepted; right CA/wrong hostname → rejected; wrong CA/right hostname → rejected**.

**Still-applicable learning resources:**

1. [JEP 319 — Root Certificates](https://openjdk.org/jeps/319): Java 10 context and root CA certificates.
2. [Java 10 Consolidated Release Notes — JEP 319](https://www.oracle.com/java/technologies/javase/10all-relnotes.html): root truststore distribution information.
3. [Oracle Java SE 26 — X509ExtendedTrustManager](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/javax/net/ssl/X509ExtendedTrustManager.html): TLS certificate trust and socket/engine endpoint verification.
4. [Oracle Java SE 26 — SSLParameters](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/javax/net/ssl/SSLParameters.html): `setEndpointIdentificationAlgorithm`.
5. [Oracle Java SE 26 — SSLSocket](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/javax/net/ssl/SSLSocket.html): handshake and TLS parameters.
6. [Oracle Java SE 26 — JSSE Reference Guide](https://docs.oracle.com/en/java/javase/26/security/java-secure-socket-extension-jsse-reference-guide.html): truststores, PKIX, hostname verification.
7. [Oracle Java SE 26 — Security Developer's Guide](https://docs.oracle.com/en/java/javase/26/security/security-developer-guide.pdf): X509 trust managers and protecting `cacerts`.
8. [Oracle Java SE 26 — keytool](https://docs.oracle.com/en/java/javase/26/docs/specs/man/keytool.html): keystores, CSR, root certificates, and PKCS12.
9. [RFC 9525 — Service Identity in TLS](https://www.rfc-editor.org/rfc/rfc9525.html): DNS-ID/IP-ID, SAN, wildcards, and CN-ID.
10. [JDK Trust Management](https://ops.java/security/trust/): `cacerts`, default root CAs, and truststore semantics.
11. [Oracle Java SE 26 — HttpsURLConnection](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/javax/net/ssl/HttpsURLConnection.html): HTTPS hostname verification.
12. [Oracle Java SE 26 — HttpClient](https://docs.oracle.com/en/java/javase/26/docs/api/java.net.http/java/net/http/HttpClient.html): TLS HTTP client.
