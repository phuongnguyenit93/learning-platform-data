# Testing TLS Connections Under Current Security Policies and Trusted Root Certificates (Java 10+)

## 1. Goal: HTTPS Connections Must Comply with Policy, Not Just Return HTTP 200

A Java application calls HTTPS to public APIs, payment gateways, internal services, or proxies. One day `SSLHandshakeException`, `PKIX path building failed`, or `No subject alternative names matching` appears. The operations team must isolate the cause: untrusted root CA, missing intermediate, wrong hostname, expiration, blocked algorithm, or a newer runtime enforcing stricter security policies.

**The wrong fix** is writing a trust manager that accepts all certificates, removing hostname verification, adding arbitrary certificates from the server into `cacerts`, or re-enabling weak protocols just to get an HTTP 200 response. Those approaches eliminate part or all of **server identity authentication**.

This lesson helps you:

1. Understand **root CA / trust anchor**, intermediate certificates, server certificates, and truststores.
2. Test HTTPS using the **exact JDK/JSSE and security policy** slated for deployment, not solely external tools.
3. Preserve **PKIX certificate-path validation**, checking **DNS/IP in Subject Alternative Name (SAN)**, validity dates, intended usage, and TLS algorithms.
4. Distinguish the default truststore from a custom truststore for internal CAs.
5. Run **positive tests** (trusted CA + right hostname) and **negative tests** (untrusted CA, wrong hostname).
6. Read errors systematically and design CI/CD without weakening policy to "fix" handshakes.

Java 10 context: **OpenJDK JEP 319 — Root Certificates** added a default set of root CAs into OpenJDK distributions, enabling many TLS connections to use the supplied trust anchors. This was an important milestone in the Java 10 module. **The root list, distrust states, and algorithm policies in a modern JDK are not an immutable snapshot from the Java 10 era.** They depend on vendor, JDK version, and updates.

**Core principle:** a client must trust a server only after checking the **certificate chain, endpoint identity, and TLS policy** appropriately. Success at the HTTP layer cannot compensate for disabled authentication steps.

## 2. Root CA, Intermediate, Leaf, Trust Anchor, and Truststore

Visualize a certificate validation path:

```text
                 CLIENT'S TRUSTSTORE
              Trusted root CA / trust anchor
                          |
                          | issues/delegates CA certificate
                          v
                   Intermediate CA
                          |
                          | signs server certificate
                          v
                Leaf/server certificate
                          |
                SAN = DNS:api.example.test
                EKU = serverAuth
                Key Usage / validity / signature
                          |
                   HTTPS server
```

| Object | Role | What must be confirmed |
| --- | --- | --- |
| **Root CA** | Managed starting point of trust | Does the root belong to an organizationally authorized CA? |
| **Trust anchor** | Key/certificate where the validator is permitted to terminate a path | Trust source, fingerprint, scope, distrust policy |
| **Intermediate CA** | Signs leaf or another CA in chain | Signature, `BasicConstraints`, `KeyUsage`, path-length, algorithms |
| **Leaf/server certificate** | Authenticates server name | SAN DNS/IP, validity period, EKU `serverAuth`, signature |
| **Truststore** | Holds trust anchors or trusted certificates | Right file and approved entries? |
| **Server keystore** | Holds server's private key and certificate chain | Private key must never leak |
| **TLS handshake** | Negotiates protocol version and authenticates peer | Appropriate TLS version/cipher/chain/hostname |

**A Root CA is not a leaf certificate.** Normally the server supplies the leaf and required intermediates; the client builds a certification path to a **trust anchor chosen by the client**. A server cannot force a client to trust an unfamiliar root merely by attaching that root to the handshake.

**A trust anchor is a security decision**, not a `.pem` or `.crt` file extension. A certificate sent via email does not become a trusted root merely because importing it succeeded. There must be an independent verification source, approval process, and managed lifecycle.

For a trust anchor, certain validity checks are not necessarily applied identically to certificates inside the path (for example, the root is a directly trusted anchor). **Do not assume root certificate expiration is always checked identically to leaf expiration across every provider.** Manage root trust/distrust and consult PKIX documentation for your specific runtime.

## 3. What Does a Java HTTPS Client Check?

Conceptually in sequence:

```text
1. Connect to exact DNS/IP and port of the URI
2. Client/server negotiate protocol, cipher, key exchange
3. Server sends certificate chain
4. TrustManager/PKIX builds path to a trust anchor
5. Check signatures, validity period, constraints, usages, algorithm policy
6. Match URI hostname/IP against certificate SAN
7. Complete TLS handshake
8. Send HTTP request and receive response/status
```

Steps may overlap depending on implementation, yet **these are the responsibilities to verify**. If TLS fails before HTTP, changing HTTP headers or bodies will not fix the root cause.

A **right** root is not enough if the leaf has the **wrong** SAN, an intermediate is invalid, the server supports only disabled ciphers, or PKIX policy rejects the signature. A **valid** certificate chain is also insufficient to prove revocation policy is enforced; OCSP/CRL depends on configuration.

**Do not treat "`curl` connects" or "`openssl s_client` shows output" as sole proof that Java TLS policy is satisfied:** each tool may use a different root set, TLS library, and hostname verification logic.

## 4. SunJSSE Default Truststore: Search Order

According to Oracle's JSSE guide, when using the corresponding default trust manager, trust material lookup normally follows this order:

1. System property `javax.net.ssl.trustStore` is specified → try opening **that exact file/path**.
2. If the property is unset, prefer `<java-home>/lib/security/jssecacerts` when present.
3. If `jssecacerts` is absent, use `<java-home>/lib/security/cacerts` if present.
4. If no suitable trust source exists, never assume every certificate will be trusted; the trust manager may have an empty anchor set.

```text
Is javax.net.ssl.trustStore specified?
     |
    Yes ----------------> application-specified file
     |
    No
     |
     +------------------> jssecacerts (if present)
     |
     +------------------> cacerts (when jssecacerts is absent)
```

**Very important warning:** if `javax.net.ssl.trustStore` **is set yet that file does not exist**, SunJSSE may initialize an **empty** truststore rather than falling back to `cacerts`. Adding a system property with a wrong path can suddenly break **every previously valid public endpoint with PKIX errors**.

**Configuring a custom truststore normally replaces the default trust material source**, rather than automatically adding an internal CA onto all roots in `cacerts`. If both are needed, build a truststore containing the **selected required root set** or configure client `SSLContext`s combining sources in a controlled, tested way.

**Never assume every runtime always uses that exact `cacerts` file:** vendors, container images, OSes, and providers can customize CA retrieval. Inspect `java.home`, JVM flags, and the effective truststore inside the actual process/container.

## 5. Inventorying the Active JDK's Root Certificates

The JDK ships `keytool`; inventory the default truststore:

```bash
keytool -list -cacerts
```

The command may prompt for a password to verify integrity. Avoid placing real passwords on command lines/logs. To view one alias:

```bash
keytool -list -cacerts -alias your-root-alias -v
```

Alias `your-root-alias` is a placeholder to take from the actual store. Inspect an external CA certificate with:

```bash
keytool -printcert -file organization-root.pem -v
```

In the output, inspect **subject**, **issuer**, **SHA-256 fingerprint**, **validity**, **`BasicConstraints`**, `KeyUsage`, and relevant extensions. A root must be verified against a **fingerprint obtained from an independent trusted channel**. A fingerprint appearing solely alongside the original file/email is insufficient to prove provenance.

**Note:** `keytool -list -cacerts` shows what **`cacerts`** contains; if the Java client uses `javax.net.ssl.trustStore`, `jssecacerts`, another provider, or a custom `SSLContext`, that output **does not necessarily reflect the trust anchors the client actually uses**.

**Do not edit global `cacerts` immediately for a single failing endpoint.** A JDK-wide change affects multiple applications and broadens trust. For internal CAs, prefer a service-scoped custom truststore managed in deployment.

## 6. Java Security Policy Also Covers TLS and Certificate-Path Restrictions

Important security properties in JDK/SunJSSE:

| Property | Typical scope |
| --- | --- |
| `jdk.tls.disabledAlgorithms` | Blocked TLS protocols, cipher suites, key exchanges, or algorithm components |
| `jdk.certpath.disabledAlgorithms` | Disallowed algorithms and key sizes when validating certificate paths |
| Other security/provider properties | Algorithm settings, providers, and other crypto restrictions |

The active values must be checked on the deployed JDK, normally in:

```text
<java-home>/conf/security/java.security
```

**Distinguish Java security properties from JVM system properties.** Inside a Java method:

```java
import java.security.Security;

String tlsDisabled =
        Security.getProperty("jdk.tls.disabledAlgorithms");
String certDisabled =
        Security.getProperty("jdk.certpath.disabledAlgorithms");

System.out.println(tlsDisabled != null);
System.out.println(certDisabled != null);
```

This is an illustrative snippet inside a method, not a standalone source file. Do not call `System.getProperty("jdk.tls.disabledAlgorithms")` assuming that is how JSSE's policy is always retrieved.

**TLS 1.3 and TLS 1.2** remain the primary protocols for modern applications when supported by provider, server, and policy. A provider may still recognize legacy TLS names, yet security properties or default settings may **block** them; never re-enable SSLv3/TLS 1.0/TLS 1.1 just to make a connection test succeed.

**A certificate with a trusted root can still be rejected** when algorithm constraints, EKU/KeyUsage, expiration, or endpoint name are invalid. Thus you cannot "cure every `SSLHandshakeException`" by importing a CA.

The `disabledAlgorithms` list **can change across JDK updates/vendors**. Never copy an exact string from a Java 10-era blog post into a Java 17/21/25/27 environment without evaluating current policy.

## 7. Hostname and Subject Alternative Name: An Independent Verification Branch

Suppose a leaf certificate has:

```text
Subject Alternative Name:
  DNS:api.example.test
```

A client connecting to `https://api.example.test` can match the hostname; yet connecting to `https://192.0.2.10` **is not automatically valid** just because that IP routes to the same server. The certificate lacks a matching IP SAN and must be rejected under proper identity checking.

Rules:

- Use the **exact hostname/IP from the application's actual URI**.
- Check the leaf's DNS/IP SAN rather than relying solely on `CN=...`.
- Never set a custom `Host` header to pretend to validate another hostname at the TLS layer.
- Never use internal JVM flags to disable HTTPS hostname verification.
- If a proxy/ingress/service mesh terminates TLS, identify which server actually presents the certificate.

**Importing the right root will not fix a wrong hostname.** The two conditions—"trust the issuer" and "right server name"—are independent, and test suites must prove both.

For production DNS, never casually switch URIs to raw IPs just to avoid DNS dependencies if certificates lack matching IP SANs. Fix certificate issuance or endpoint addressing instead of lowering authentication.

## 8. Testing an HTTPS Endpoint with Java `HttpClient`

With Java 17+, a program using the **default `SSLContext`** and letting JSSE perform verification:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public class HttpsCheck {
    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException(
                    "Usage: java HttpsCheck https://host/path");
        }

        URI url = URI.create(args[0]);
        if (!"https".equalsIgnoreCase(url.getScheme())) {
            throw new IllegalArgumentException(
                    "Require an HTTPS URL");
        }

        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(5))
                .build();

        HttpRequest request = HttpRequest.newBuilder(url)
                .timeout(Duration.ofSeconds(10))
                .GET()
                .build();

        HttpResponse<Void> response = client.send(
                request, HttpResponse.BodyHandlers.discarding());

        System.out.println("httpStatus=" + response.statusCode());
    }
}
```

Compile:

```bash
javac --release 17 HttpsCheck.java
```

Run against an authorized HTTPS endpoint:

```bash
java HttpsCheck https://your-authorized-service.example/health
```

**There is no fixed stdout** because status and connection outcomes depend on live DNS/network/endpoint/JDK/truststore. If you receive HTTP 401/403/404, TLS may already have succeeded and the application rejected the request at the HTTP layer; do not assume that is a certificate error.

In default Java `HttpClient`, HTTPS goes through JSSE with hostname checking enabled. This lesson **does not configure a custom trust-all manager**. If a production app uses another HTTP library, also test with **that exact library**, including proxy/mTLS settings.

**Do not send test requests to unauthorized third-party services.** Prefer organization-managed staging/health endpoints.

## 9. Custom Truststore for an Internal CA: Safe Approach

When a service is issued a certificate from a private CA:

1. Obtain the CA trust anchor from an authoritative PKI channel.
2. Verify the SHA-256 fingerprint from an independent source.
3. Verify CA constraints and intended usage.
4. Create a **custom PKCS12 truststore** containing the permitted roots.
5. Configure the application to use this store **within the required scope**.
6. Test other public endpoints if the client still needs to trust public CAs.
7. Periodically audit rotation, expiration, provider changes, file permissions, and revocation policy.

Example, **only after the root is verified**:

```bash
keytool -importcert \
  -alias organization-root \
  -file organization-root.pem \
  -keystore app-trust.p12 \
  -storetype PKCS12
```

`keytool` may prompt for a password and import confirmation. Never use `-noprompt` for unverified CA certificates.

Attach a custom store to a JVM process:

```bash
java -Djavax.net.ssl.trustStore=/secure/app-trust.p12 \
     -Djavax.net.ssl.trustStoreType=PKCS12 \
     -jar app.jar
```

**Warning:** the illustrative command assumes the file, JAR, and permissions exist. Real passwords, if needed, should not appear inline in `-Djavax.net.ssl.trustStorePassword=...`, process lists, or logs; use the environment's protected secrets mechanism.

If an application has multiple HTTP clients with differing trust requirements, create a **dedicated `SSLContext`** for the client calling the private CA instead of changing the global truststore for all JVM connections. When using a custom store, public roots **are not added automatically**; explicitly define each client's trust policy.

## 10. Testing Both Positive and Negative Cases

Three foundational scenarios:

| Case | Certificate / client | Expected |
| --- | --- | --- |
| A — Untrusted certificate | Newly created self-signed server cert, absent from default truststore | **TLS handshake rejected** |
| B — Intentionally granted trust | Client has custom truststore with test trust anchor; hostname matches SAN | **HTTPS connection succeeds** |
| C — Wrong hostname | Still trusts anchor B, yet URI uses IP/DNS not in SAN | **TLS handshake rejected** |

Why include A? If the default client accepts an untrusted certificate, the environment may have had a root accidentally imported or the app may have installed a trust-all manager.

Why include C? A server trusted by chain **does not mean** that server is authorized to serve requests for every hostname. If the client silently accepts a wrong hostname, part of identity protection is disabled.

The test suite can be expanded to cover:

- Expired certificate or before `notBefore`.
- Missing Intermediate CA; chain does not reach a trusted root.
- Leaf has only a SAN for a different hostname.
- Certificate lacks `serverAuth` EKU or required key usage.
- Algorithm/key size rejected by `disabledAlgorithms`.
- Server offers only a protocol/cipher blocked by policy.
- mTLS missing client certificate.
- Certificate rotation with cross-signing or a new trust anchor.
- Revocation via OCSP/CRL under an actively enabled policy.

**Do not assume JSSE checks all OCSP/CRL statuses automatically in every configuration.** Revocation has its own policies and operational conditions.

## 11. Local Test Fixture: Self-Generating a Certificate for `localhost`

To avoid relying on the Internet and shifting public CA data, create **a self-signed leaf for hostname `localhost`**, start an HTTPS server on loopback, and test three branches.

```text
               HTTPS loopback server
               127.0.0.1:<random-port>
               cert SAN: DNS:localhost
               key: server.p12
                        |
          +-------------+--------------+
          |             |              |
          v             v              v
   Default client  Trusted client  Trusted client
    no test root   with trust.p12  URI uses 127.0.0.1
          |             |              |
        REJECT      200 + body ok      REJECT
       no trust       trusted         SAN mismatch
```

**Explicit warning:** we will import the self-signed **leaf** directly as a **test trust anchor solely inside a temporary directory**. This is not a production PKI model. Never import an arbitrary leaf from an unknown server to "fix" Internet connections; for real services, manage verified root/private CAs.

### 11.1. Creating Two PKCS12 Files in Bash

These commands use **Bash/sh**, JDK 17+ `keytool`, and create/delete files **inside a temporary directory**. Run only in a controlled test environment.

```bash
set -e

WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT

# Dummy password, ONLY for local fixture then deleted.
TEST_PASSWORD='testOnlyPass123'

keytool -genkeypair \
  -alias server \
  -keyalg RSA -keysize 3072 \
  -sigalg SHA256withRSA \
  -validity 2 \
  -keystore "$WORK/server.p12" \
  -storetype PKCS12 \
  -storepass "$TEST_PASSWORD" \
  -keypass "$TEST_PASSWORD" \
  -dname 'CN=localhost,OU=Test,O=Local,C=US' \
  -ext 'SAN=dns:localhost' \
  -ext 'EKU=serverAuth' \
  -noprompt

keytool -exportcert \
  -alias server \
  -rfc \
  -keystore "$WORK/server.p12" \
  -storepass "$TEST_PASSWORD" \
  -file "$WORK/server.pem"

# Only for self-generated fixture; never do this with unverified external roots.
keytool -importcert \
  -alias localtest \
  -file "$WORK/server.pem" \
  -keystore "$WORK/trust.p12" \
  -storetype PKCS12 \
  -storepass "$TEST_PASSWORD" \
  -noprompt
```

This snippet uses **RSA 3072 and SHA256withRSA** to build a modern fixture, not implying every production environment must use exact RSA 3072. For organizations with specific crypto policies, pick algorithms/keys matching requirements and providers.

**SAN containing only `DNS:localhost` without `IP:127.0.0.1`** is intentional: tests must pass when the URI uses the hostname and fail when using the IP.

**Never copy hardcoded passwords** into products. This is a dummy keystore credential living only inside the test. In real environments, use secret injection/protected files or approved secret entry mechanisms—never commit private keys or passwords to repositories.

If using PowerShell, `\` line continuation and `trap` do not apply directly; rewrite using equivalent PowerShell commands. Never conflate the two shells.

## 12. Complete Java 17+ Program: Testing Root Trust and SAN

Create `TlsTrustPolicyDemo.java` alongside where you run `javac`:

```java
import com.sun.net.httpserver.HttpsConfigurator;
import com.sun.net.httpserver.HttpsServer;
import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.KeyStore;
import java.time.Duration;
import javax.net.ssl.KeyManagerFactory;
import javax.net.ssl.SSLContext;
import javax.net.ssl.SSLHandshakeException;
import javax.net.ssl.TrustManagerFactory;

public class TlsTrustPolicyDemo {
    // Only for local test fixture, never use in production.
    static final char[] PASSWORD =
            "testOnlyPass123".toCharArray();

    static KeyStore read(String file) throws Exception {
        KeyStore store = KeyStore.getInstance("PKCS12");
        try (var input = Files.newInputStream(Path.of(file))) {
            store.load(input, PASSWORD);
        }
        return store;
    }

    static SSLContext serverContext(KeyStore store)
            throws Exception {
        var keys = KeyManagerFactory.getInstance(
                KeyManagerFactory.getDefaultAlgorithm());
        keys.init(store, PASSWORD);

        SSLContext context = SSLContext.getInstance("TLS");
        context.init(keys.getKeyManagers(), null, null);
        return context;
    }

    static SSLContext clientContext(KeyStore trusted)
            throws Exception {
        var trust = TrustManagerFactory.getInstance(
                TrustManagerFactory.getDefaultAlgorithm());
        trust.init(trusted);

        SSLContext context = SSLContext.getInstance("TLS");
        context.init(null, trust.getTrustManagers(), null);
        return context;
    }

    static HttpRequest request(URI uri) {
        return HttpRequest.newBuilder(uri)
                .timeout(Duration.ofSeconds(7))
                .GET()
                .build();
    }

    static boolean rejected(HttpClient client, URI uri)
            throws Exception {
        try {
            client.send(
                    request(uri),
                    HttpResponse.BodyHandlers.discarding());
            return false;
        } catch (SSLHandshakeException expected) {
            return true;
        }
    }

    static HttpClient client(SSLContext context) {
        var builder = HttpClient.newBuilder()
                .version(HttpClient.Version.HTTP_1_1)
                .connectTimeout(Duration.ofSeconds(5));

        if (context != null) {
            builder.sslContext(context);
        }
        return builder.build();
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 2) {
            throw new IllegalArgumentException(
                    "Need paths: server.p12 trust.p12");
        }

        HttpsServer server = HttpsServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);
        server.setHttpsConfigurator(
                new HttpsConfigurator(
                        serverContext(read(args[0]))));

        server.createContext("/health", exchange -> {
            byte[] body =
                    "ok".getBytes(StandardCharsets.UTF_8);
            exchange.sendResponseHeaders(200, body.length);
            try (var output = exchange.getResponseBody()) {
                output.write(body);
            }
        });

        server.start();
        try {
            int port = server.getAddress().getPort();

            URI good = URI.create(
                    "https://localhost:" + port + "/health");
            URI wrong = URI.create(
                    "https://127.0.0.1:" + port + "/health");

            // Do not import test certificate into default cacerts.
            boolean defaultRejected =
                    rejected(client(null), good);

            // Test truststore contains only the certificate we just created.
            HttpClient trusted = client(
                    clientContext(read(args[1])));

            HttpResponse<String> response = trusted.send(
                    request(good),
                    HttpResponse.BodyHandlers.ofString());

            // Valid root yet URI hostname/IP does not match SAN.
            boolean hostnameRejected =
                    rejected(trusted, wrong);

            System.out.println(
                    "defaultRejected=" + defaultRejected);
            System.out.println(
                    "trustedStatus=" + response.statusCode());
            System.out.println(
                    "trustedBody=" + response.body());
            System.out.println(
                    "wrongHostnameRejected=" + hostnameRejected);

            if (!defaultRejected
                    || response.statusCode() != 200
                    || !"ok".equals(response.body())
                    || !hostnameRejected) {
                throw new AssertionError(
                        "TLS policy mismatch");
            }

            System.out.println("tests=PASS");
        } finally {
            server.stop(0);
        }
    }
}
```

Compile with the JDK HTTP server module targeting Java 17:

```bash
javac --release 17 --add-modules jdk.httpserver \
  TlsTrustPolicyDemo.java
```

Run in the same shell after generating `WORK/server.p12` and `WORK/trust.p12`:

```bash
java -Djava.net.preferIPv4Stack=true \
  --add-modules jdk.httpserver \
  TlsTrustPolicyDemo \
  "$WORK/server.p12" "$WORK/trust.p12"
```

`java.net.preferIPv4Stack=true` here **only ensures stable IPv4 loopback binding during testing** on systems preferring IPv6; it **does not disable TLS/hostname verification**. Do not blindly add this flag to production.

**Output compiled and verified on Azul Zulu OpenJDK 24.0.2/HotSpot**, using temporary keystores/truststores generated by `keytool`:

```text
defaultRejected=true
trustedStatus=200
trustedBody=ok
wrongHostnameRejected=true
tests=PASS
```

**Verification explanation:**

1. `defaultRejected=true`: the default client does not trust the random self-signed leaf created by the test. This is the expected **fail-closed** outcome.
2. `trustedStatus=200`: when using an `SSLContext` whose `TrustManagerFactory` loads the test trusted entry and the URI `localhost` matches the SAN, HTTPS succeeds.
3. `trustedBody=ok`: the HTTP handler actually received the request after the TLS handshake and returned the response body.
4. `wrongHostnameRejected=true`: even though the client trusts the server's certificate, a URI using an IP with no matching IP SAN is still rejected.
5. `tests=PASS` is printed only if all three decisions are right.

**Scope:** this program demonstrates the trust anchor and hostname verification branches of **JSSE/`HttpClient` in a local fixture**. It does not demonstrate enterprise revocation, CT, pinning, client mTLS, non-standard JDK policies, or a production security audit.

**Never use a test self-signed leaf as a production CA**, never use static passwords on real servers, and never retain fixture private keys after testing.

## 13. What If the Test Runs Differently on Another Machine?

Results can be influenced by:

- Java vendor, updates, and security policy.
- JSSE provider replaced by a custom provider.
- Algorithm/key size blocked by organizational policy, even though the fixture uses RSA/SHA-256.
- Windows IPv4/IPv6 policy, localhost DNS, local firewall.
- Default truststore customized to trust an out-of-scope certificate.
- App uses a proxy and does not actually connect to the intended loopback server.
- `jdk.httpserver` module absent in a stripped-down runtime image.

**Never fix failures by changing code to trust-all.** Check the cause, runtime, and security properties; if the environment blocks `keytool` or loopback binding, use an appropriately designed test environment/CI.

Test code should only be considered valid when run on **JDK 17+** inside a controlled environment. To test the real application runtime, use the exact product image/JAR/dependencies and credential policy.

## 14. Distinguishing Real-World TLS Error Categories

| Symptom | Common cause | Action step |
| --- | --- | --- |
| `PKIX path building failed` | No chain leading to trust anchor | Check CA, intermediate, truststore at exact path |
| `unable to find valid certification path` | Root untrusted or broken chain | Verify fingerprint and chain; no trust-all |
| `No subject alternative names matching ...` | Hostname/IP not in SAN | Fix URI or issue cert with matching SAN |
| `CertificateExpiredException` | Certificate in path expired | Replace/renew cert and check clock |
| `CertificateNotYetValidException` | Certificate not yet valid | Check time and certificate |
| `Algorithm constraints check failed` | Algorithm/key size blocked by policy | Issue stronger cert/key, update server |
| `handshake_failure` / `protocol_version` | No shared protocol/cipher or auth error | Inspect TLS negotiation logs; never re-enable weak protocols |
| mTLS missing client cert | Server requires client identity | Configure right key manager/keystore |
| `UnknownHostException` | DNS failed to resolve | Check DNS, routing, proxy |
| `ConnectException` / timeout | Server/port/firewall/proxy | Check network before editing trust |
| HTTP 401/403/404 after handshake | TLS succeeded, failure at application layer | Fix authentication/authorization/route |

Messages may be **wrapped inside other exceptions** or phrased differently per JDK. Inspect the full cause chain and controlled logs. Never attribute every `SSLHandshakeException` to "Java doesn't recognize the root."

**Another trap:** an endpoint succeeding with `curl -k` (skipping peer verification) does not prove the connection is secure. That is solely a network-diagnostic check, **not** a passing TLS QA policy check.

## 15. Diagnosing with the JDK's Own JSSE/TLS Debugging

SunJSSE provides debugging options still documented by Oracle:

```bash
java -Djavax.net.debug=ssl,handshake,trustmanager \
  HttpsCheck https://your-authorized-service.example/health
```

And when you need to trace certificate path steps:

```bash
java -Djava.security.debug=certpath \
  HttpsCheck https://your-authorized-service.example/health
```

What to look for:

- Which protocol/cipher the client actually selected.
- Which certificates/issuers the server sent.
- Whether the trust manager recognized the trust anchors in the store.
- Which condition caused the certificate path to be rejected.
- Which step triggered endpoint identity/hostname mismatch.

**Rules for log usage:**

- Enable only when needed, preferring staging or supervised incidents.
- Never keep `all`, record/plaintext dumps, or sensitive traces enabled continuously in production.
- Never share raw logs containing internal hostnames, certificate chains, or related secrets.
- Never parse exact wording into business logic; debug output **is not a stable API**.
- Providers other than SunJSSE may not provide the same debug features.

You can inspect default security properties via `Security.getProperty`, yet never grab a policy string and relax it at runtime just to force handshakes through.

## 16. OpenSSL Helps Inspect Chains, Not Replace Java Certificate Validation

When authorized to diagnose a managed endpoint:

```bash
openssl s_client \
  -connect your-authorized-service.example:443 \
  -servername your-authorized-service.example \
  -showcerts -verify_return_error
```

The output is useful for viewing the server chain, public certificate data, and negotiated TLS. However:

1. OpenSSL may use the OS/OpenSSL root CA store rather than **JDK `cacerts`**.
2. Algorithm policies and TLS providers may differ from JSSE.
3. Do not assume every `s_client` invocation automatically enforces proper HTTPS hostname checks.
4. SNI servername does not automatically imply full hostname verification occurred.
5. Proxies/meshes can make a CLI command take a different network path than the real JVM.

If you want OpenSSL to verify a hostname, pass the appropriate option for your tool version, and afterward **still verify with Java `HttpClient`**. A successful OpenSSL run is not enough to conclude SunJSSE will trust the same root.

## 17. Revocation via OCSP/CRL Is a Policy That Must Be Designed

A certificate path reaching a valid root **does not prove** the client checked revocation status as expected.

With Java PKIX, revocation behavior can depend on:

- `PKIXRevocationChecker` and `PKIXParameters`.
- OCSP/CRL endpoints and network reachability.
- Caching, certificate-stapling capability, and provider.
- **Hard-fail** or **soft-fail** policy when a responder is temporarily unreachable.
- Trust manager configuration and JDK security properties.

**Never claim "Java always checks all OCSP/CRL by default":** inspect the actual configuration. If the organization mandates revocation, design tests for: valid cert, revoked cert, responder offline, missing revocation metadata; define clear expected outcomes.

Nor should you automatically disable the revocation checker to "fix handshakes" if product policy requires hard-fail. Fix the responder/network or approved trust policy.

## 18. Truststore Differs from Keystore, Especially in mTLS

In standard HTTPS:

- **Server keystore** holds the private key and chain so the server proves identity.
- **Client truststore** holds roots/anchors to verify the server.
- The client needs no private key if the server does not require mTLS.

In mutual TLS:

- The client also has a **private key/client certificate chain** in a client keystore.
- The server must validate the client certificate under server policy.
- Both client and server may need **trust managers + key managers** configured.

| Requirement | HTTPS server authentication | mTLS |
| --- | --- | --- |
| Client trusts right server CA | Yes | Yes |
| Client checks server SAN | Yes | Yes |
| Client has private key/cert to present | Optional | Yes |
| Server verifies client certificate | Optional | Yes |

**Never import the server's private key into a client truststore.** In the test fixture, `server.p12` holds the private key; `trust.p12` holds the intentionally trusted public certificate. These two purposes must stay separate in production.

`javax.net.ssl.keyStore` governs client identity when using default JSSE; it **does not replace** `javax.net.ssl.trustStore`. Do not try to fix mTLS errors by importing more roots into the wrong store type.

## 19. Managing Root CAs Across JDK Upgrades and Certificate Rotations

A CA trusted in an older JDK is **not automatically** trusted in a newer JDK. Reasons include:

- Roots added/removed in `cacerts` across security/vendor updates.
- CAs distrusted by policy.
- Algorithms or key sizes no longer meeting rules.
- Server changing intermediate or root issuer.
- New container image not carrying the development machine's truststore.
- Application changing truststore path or missing the file during deployment.

**JEP 319 is a Java 10 milestone, not a promise of an unchanging root list across every Java release.** Updating a JDK is a security change that can affect TLS handshakes; test early before rollout.

Rotation workflow:

1. Inventory current chains, CA issuers, and JVM client lists.
2. Verify the new root through an independent PKI channel.
3. Inspect how runtime images will hold old/new roots.
4. If policy permits, establish an overlap phase trusting both roots during transition.
5. Test both positive and negative cases (prohibited roots must still be rejected).
6. Roll out versioned stores/images with controlled rollback ready.
7. Monitor `SSLHandshakeException` rates, not only overall HTTP status.

**Never download a CA certificate spotted in a failing handshake and import it immediately.** Without independent verification, it could belong to a rogue proxy or malicious actor.

## 20. CI/CD Matrix Aligned with Current Policies

| Test | Goal | Expected |
| --- | --- | --- |
| Authorized public endpoint | Default root trust on deployed JDK image | Connects with right certificate/host |
| Authorized private CA | Custom truststore + verified fingerprint | Connection succeeds |
| Unknown CA | Newly self-signed, untrusted | **Rejected** |
| Wrong SAN | Trusted chain, URI not in SAN | **Rejected** |
| Certificate expiry | Expired leaf/chain | **Rejected** per PKIX policy |
| Certificate not yet valid | Clock and certificate mismatch | **Rejected** |
| Weak signature/key | Fails `disabledAlgorithms` | **Rejected** |
| Legacy TLS only | Disallowed protocol/cipher | **Rejected** |
| Invalid `trustStore` path | Explicit file path does not exist | Config error detected, no silent fallback |
| Certificate rotation | Planned root/intermediate switch | Matches transition policy |
| mTLS missing identity | Server requires client certificate | Rejected or proper auth error per policy |
| Revocation | Revoked and responder failure | Matches defined hard-/soft-fail policy |
| JDK upgrade | Same tests run on new image | Positive and negative tests remain accurate |

A test suite containing only `200 OK` easily misses accidentally enabling trust-all. **Negative tests are just as important as positive tests** to guard against security regressions.

When upgrading the Java runtime, keep **the same vendor/build and truststore** in CI as production, or maintain a matrix to catch differences. Never disable a validation check simply because a migration test failed; instead update certificates/chains/policies intentionally.

## 21. Protecting Truststores, Private Keys, and Passwords

A truststore holds decisions on **who is allowed to be trusted**, making it a security configuration asset:

- Import only CAs authenticated from an authoritative PKI.
- Verify the SHA-256 fingerprint via an independent channel.
- Restrict file permissions to the appropriate process/user.
- Never store private keys or real passwords in Git, logs, Dockerfiles, or command history.
- Avoid passing secret passwords on command lines observable via process lists.
- Use secret managers, protected option files, or secure infrastructure mechanisms.
- Manage truststore configuration per application/deployment rather than patching inside running containers.
- When changing roots, record issuer/fingerprint, reason, scope, and revocation plan.
- Check whether a custom truststore inadvertently replaced required public CA roots.

In the loopback example, `testOnlyPass123` is strictly a **dummy password for a temporary test file**, not advice to use fixed passwords in production. Once the shell exits, the fixture directory must be deleted.

## 22. Common Misconceptions

| Misconception | Why it is wrong | Right approach |
| --- | --- | --- |
| "An HTTPS connection returning `200` proves TLS is secure." | Trust/hostname verification might have been disabled | Run positive and negative tests |
| "Whichever root the server sends, Java must trust it." | Trust anchors are governed by the client | Trust only authorized CAs |
| "With the right root, a wrong SAN doesn't matter." | Endpoint identity is an independent check | Use right hostname/cert SAN |
| "`javax.net.ssl.trustStore` appends to `cacerts`." | It can replace the default trust source | Design an explicit CA set |
| "Missing custom store path falls back to `cacerts`." | SunJSSE may end up with an empty truststore | Fix path/packaging |
| "`keytool -list -cacerts` suffices to know what every client trusts." | Clients can use custom `SSLContext`/stores/providers | Inspect the actual client |
| "Roots in JDK 10 stay forever across every JDK." | CAs/distrust policies change across updates | Inventory by vendor/build |
| "Only a matching CN is needed, no SAN." | Hostname/IP checks rely on SAN per modern standards | Issue leaves with valid SANs |
| "`System.getProperty` reads all Java security policies." | Security properties differ from System properties | `Security.getProperty` |
| "`curl` succeeding means Java must succeed." | Truststores/TLS stacks can differ | Test with the exact Java runtime |
| "`openssl s_client` always verifies HTTPS hostnames." | Depends on options/invocation | Verify separately and retest with Java |
| "`SSLHandshakeException` only means missing root." | Also SAN, EKU, expiry, cipher, mTLS... | Inspect cause chain and debug |
| "Disable hostname verification to resolve wrong cert." | Loses endpoint authentication | Fix URI or certificate |
| "Enable TLS 1.0 to fix security errors." | Weakens security baseline | Upgrade server/client |
| "All Java TLS automatically performs complete revocation checks." | Depends on PKIX/provider and policy | Design/test OCSP/CRL |
| "`KeyStore` and `TrustStore` are used identically." | Private-key identity differs from trust anchors | Distinguish key manager and trust manager |
| "Importing a self-signed leaf in tests is a production model." | Fixture uses a temporary local trust anchor only | Use an approved PKI |

## 23. Self-Check Exercises

### Question 1. Unknown CA

A private HTTPS service is signed by an internal CA while the Java client uses default public `cacerts`.

**Answer:** If the CA is not trusted or the chain lacks an intermediate, JSSE will not find a valid path. Verify the private CA from an independent source, configure the proper truststore, and test with the exact URI. Never use a trust-all manager.

### Question 2. Root Trusted Yet Wrong SAN

The client calls `https://10.0.0.5`; the leaf has only `DNS:api.example.test`, and the chain leads to a trusted root.

**Answer:** It must still be rejected if the leaf lacks a matching IP SAN. Trust anchor and hostname are two separate conditions; fix the URI or issue an appropriate certificate, without disabling hostname verification.

### Question 3. Pointing `trustStore` to a Nonexistent File

```bash
java -Djavax.net.ssl.trustStore=/missing/app-trust.p12 \
  HttpsCheck https://your-authorized-service.example/health
```

**Answer:** Under SunJSSE, a wrong explicit path can lead to an **empty truststore**, without automatically using `cacerts`. Inspect file/path and image deployment.

### Question 4. Why Does `curl` Work Yet Java Fails?

**Answer:** Same endpoint yet **different CA store, TLS provider, enabled algorithms, or hostname policy**. Use `openssl` to inspect the chain if needed, then test with the actual Java client.

### Question 5. `disabledAlgorithms` Policy

A server uses a protocol/cipher blocked by `jdk.tls.disabledAlgorithms`, while its certificate chain leads to a root in `cacerts`.

**Answer:** The handshake can still be rejected. A trusted root does not legitimize a disabled protocol/algorithm. Upgrade the server's TLS.

### Question 6. Truststore or Keystore for mTLS?

**Answer:** Client truststore holds CAs to verify the server; client keystore holds the private key/client certificate for the server to verify the client. In mTLS both may be required; never import a server private key into a truststore.

### Question 7. Are OCSP/CRL Guaranteed to Be Checked?

**Answer:** Do not assume so. Configure the appropriate trust manager/`PKIXRevocationChecker` and test revoked/responder-unavailable cases per policy.

### Question 8. What Proves the Test Did Not Disable Hostname Verification?

**Answer:** Case A checks that an unknown CA is rejected, Case B checks that the right CA and SAN succeed, and especially **Case C uses the same truststore yet an IP not matching the SAN is rejected**. That proves the test did not simply disable certificate checking to obtain a 200.

## 24. Checklist to Confirm Connections Meet Security Policy

1. Identify the **JDK vendor/update/build** and HTTP/TLS stack of the real application.
2. Confirm the HTTPS/DNS/IP URI matches the production/staging endpoint.
3. Check the leaf, intermediate chain, and approved trust anchor.
4. Check the truststore **JSSE actually uses**, not merely a `cacerts` file that happens to exist.
5. Verify the root fingerprint via an independent channel.
6. Check the **SAN hostname/IP**, without relying on CN alone.
7. Check validity period, EKU/KeyUsage, constraints, and algorithm policies.
8. Respect current `jdk.tls.disabledAlgorithms` and `jdk.certpath.disabledAlgorithms`.
9. Never re-enable legacy TLS, weak ciphers, or trust-all to mask errors.
10. Run a **positive test** and at least two **negative tests** (unknown CA, wrong hostname).
11. If the client uses a custom truststore, check whether public roots were unintentionally replaced.
12. For mTLS, separately verify the client keystore/private key and server trust policy.
13. When revocation is required, verify OCSP/CRL and hard-/soft-fail behavior.
14. Use JSSE debugging sparingly, protect logs, and avoid logging secrets.
15. Never use `curl` or OpenSSL as sole proof.
16. Distinguish `PKIX`, SAN, protocol, network, and HTTP authorization errors.
17. Test root/chain rotation and JDK updates in CI before rollout.
18. Never import unverified CAs; never edit global `cacerts` arbitrarily.
19. Keep self-signed test fixtures **strictly in test environments and short-lived**.
20. Claim PASS only for verified conditions; a single TLS fixture does not replace a full security audit.

## Conclusion

Testing connections under **current Java security policies** does not mean trying to make `SSLHandshakeException` disappear at all costs. It means letting **JSSE on the right JDK/truststore** verify the **PKIX chain**, **trust anchors**, **SAN hostname/IP**, and **permitted TLS protocols and algorithms**, then confirming the application exchanges HTTP traffic cleanly.

The Java 10 **JEP 319** milestone helps explain OpenJDK's default trust anchors, yet **root lists and security policies evolve over time**. For private CAs, you need a scoped truststore with governed provenance, never importing leaves or roots from untrusted servers.

The Java 17+ program in this lesson tested three branches against the same HTTPS loopback server: **untrusted certificate rejected; trusted certificate and valid hostname succeeded; wrong hostname still rejected**. That demonstrates a **fail-closed** client without disabling authentication mechanisms.

## Official References

- [Oracle Java SE 27 — JSSE Reference Guide](https://docs.oracle.com/en/java/javase/27/security/java-secure-socket-extension-jsse-reference-guide.html): TLS, trust managers, PKIX, truststores, disabled algorithms, and debugging.
- [Oracle Java SE 27 — Security Developer's Guide](https://docs.oracle.com/en/java/javase/27/security/): Java security, JCA/JSSE/PKIX.
- [Oracle Java SE 27 — Java Security Overview](https://docs.oracle.com/en/java/javase/27/security/java-security-overview1.html): root CAs, `cacerts`, JDK keystores, and PKCS12.
- [Oracle Java SE 24 — keytool manual](https://docs.oracle.com/en/java/javase/24/docs/specs/man/keytool.html): `-list -cacerts`, fingerprints, and certificate operations.
- [Java SE 17 — HttpClient API](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpClient.html): HTTPS client with default `SSLContext`.
- [Java SE 17 — SSLContext API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/javax/net/ssl/SSLContext.html): configuring key/trust managers.
- [Java SE 17 — TrustManagerFactory API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/javax/net/ssl/TrustManagerFactory.html): creating trust managers from a `KeyStore`.
- [Java SE 17 — HttpsServer API](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpsServer.html): test HTTPS loopback server.
- [Java SE 17 — PKIXRevocationChecker API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/security/cert/PKIXRevocationChecker.html): PKIX revocation checking.
- [OpenJDK JEP 319 — Root Certificates](https://openjdk.org/jeps/319): milestone adding root certificates in Java 10.
- [RFC 5280 — Internet X.509 PKI Certificate and CRL Profile](https://www.rfc-editor.org/rfc/rfc5280): certification paths, CA constraints, CRLs.
- [RFC 9525 — Service Identity in TLS](https://www.rfc-editor.org/rfc/rfc9525): server identity verification by hostname/IP.
