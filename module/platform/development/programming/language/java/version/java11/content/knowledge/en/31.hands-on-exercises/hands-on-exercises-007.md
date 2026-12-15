# Connecting to HTTPS with Verifiable Certificate Configuration (Java 11+)

## Practice Objectives

After this lesson, you will be able to: (1) connect to an HTTPS service using Java 11's `java.net.http.HttpClient`; (2) distinguish server certificate, certificate chain, trusted CA, `truststore`, and `keystore`; (3) configure a dedicated `PKCS12 truststore` for a service using an internal CA; (4) verify that a connection succeeds when the certificate is trusted **and** the hostname matches, while being rejected when either condition is missing; and (5) handle TLS errors without disabling verification.

This lesson uses APIs supported in Java 11 and later: `java.net.http`, JSSE (`SSLContext`, `TrustManagerFactory`, `SSLParameters`), and the `keytool` utility. When running Java 11 in practice, use a distribution updated with security patches; the examples also run on newer LTS JDKs.

## 1. What Does HTTPS Verify?

HTTPS is HTTP over TLS. When a client accesses `https://api.example.com`, merely seeing a lock icon or an encrypted connection is not enough. To properly authenticate the server, the client must verify:

1. **Certificate path (chain of trust):** the server (leaf) certificate is signed by an intermediate CA or root CA leading to a **trust anchor** that the client trusts. Java normally builds and validates the chain according to PKIX, including signatures, validity period, CA/algorithm constraints, and related rules.
2. **Hostname verification:** the hostname in the URL must match the certificate's `subjectAltName` (SAN). For a DNS name, a corresponding DNS SAN is required; for an IP, a corresponding IP SAN is required. Setting `CN=localhost` alone does not replace declaring a SAN.
3. **TLS handshake and parameters:** the client and server negotiate a mutually supported cipher suite and TLS version. In modern environments, prefer TLS 1.3 and allow TLS 1.2 when compatibility is required.
4. **Additional policies per system requirements:** CA/certificate lifecycle, certificate revocation (OCSP/CRL), logging, proxy controls, and the system clock. Do not assume that all revocation checks are enabled by default.

A **truststore** holds root/CA certificates (or directly trusted certificates) accepted by the client. A **server keystore** holds the server's private key along with its certificate chain so the server can prove its identity. They serve different roles. Public certificates are not secrets, yet a CA should only be added to a truststore after verifying its source and SHA-256 fingerprint over a trusted out-of-band channel.

Java includes a default JDK CA store (typically `$JAVA_HOME/lib/security/cacerts`). For websites using public CAs already trusted by the JDK, the default `HttpClient` suffices. For an organization's private CA, create a dedicated truststore and attach it to a specific client to scope trust.

## 2. Preparation

- JDK 11 or later with `java`, `javac`, and `keytool` available in your terminal; verify with `java -version` and `javac -version`.
- A practice directory containing `VerifiedHttpsClient.java` and, for local testing, `LocalHttpsServer.java`.
- For a real internal system: the exact HTTPS URL, the CA certificate issued by PKI administration, and an **independently** verified CA fingerprint. Never download and immediately trust a certificate taken from a failing connection.

No third-party HTTP libraries are needed. The `keytool` commands below prompt for passwords interactively, so do not put production passwords directly on the command line or in source code.

## 3. Writing a Certificate-Verifying HTTPS Client

Create **`VerifiedHttpsClient.java`**:

~~~java
import java.io.InputStream;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.KeyStore;
import java.time.Duration;
import java.util.Arrays;
import javax.net.ssl.SSLContext;
import javax.net.ssl.SSLParameters;
import javax.net.ssl.TrustManagerFactory;

public final class VerifiedHttpsClient {
    public static void main(String[] args) throws Exception {
        if (args.length < 1 || args.length > 2) {
            System.err.println(
                "Usage: java VerifiedHttpsClient <https-url> [truststore.p12]");
            System.exit(2);
        }

        URI uri = URI.create(args[0]);
        if (!"https".equalsIgnoreCase(uri.getScheme())
                || uri.getHost() == null
                || uri.getUserInfo() != null) {
            throw new IllegalArgumentException("A valid HTTPS URL is required");
        }

        // No truststore path: use the JDK default CAs.
        // With a path: trust only the anchors in that truststore.
        SSLContext context = args.length == 2
                ? contextFromTruststore(Path.of(args[1]))
                : SSLContext.getDefault();

        SSLParameters tls = context.getDefaultSSLParameters();
        tls.setEndpointIdentificationAlgorithm("HTTPS");
        tls.setProtocols(new String[] { "TLSv1.3", "TLSv1.2" });

        HttpClient client = HttpClient.newBuilder()
                .sslContext(context)
                .sslParameters(tls)
                .connectTimeout(Duration.ofSeconds(10))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        HttpRequest request = HttpRequest.newBuilder(uri)
                .timeout(Duration.ofSeconds(20))
                .GET()
                .build();

        HttpResponse<String> response = client.send(
                request,
                HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));

        System.out.println("HTTP status: " + response.statusCode());
        System.out.println("Body: " + response.body().strip());
    }

    private static SSLContext contextFromTruststore(Path path)
            throws Exception {
        String rawPassword = System.getenv("TLS_TRUSTSTORE_PASSWORD");
        if (rawPassword == null || rawPassword.isEmpty()) {
            throw new IllegalStateException(
                "Set TLS_TRUSTSTORE_PASSWORD for the custom truststore");
        }

        char[] password = rawPassword.toCharArray();
        try {
            KeyStore truststore = KeyStore.getInstance("PKCS12");
            try (InputStream in = Files.newInputStream(path)) {
                truststore.load(in, password);
            }

            TrustManagerFactory tmf = TrustManagerFactory.getInstance(
                    TrustManagerFactory.getDefaultAlgorithm());
            tmf.init(truststore);

            SSLContext context = SSLContext.getInstance("TLS");
            context.init(null, tmf.getTrustManagers(), null);
            return context;
        } finally {
            Arrays.fill(password, '\0');
        }
    }
}
~~~

Compile and test against a public HTTPS website with a valid certificate:

~~~bash
javac VerifiedHttpsClient.java
java VerifiedHttpsClient https://example.com/
~~~

If the TLS handshake and HTTP request succeed, the program prints `HTTP status: <HTTP code>` and the response content. The HTTP status code returned by the server may vary, so **do not** treat a specific code as the sole proof of security; the critical proof in this step is that Java completed the TLS handshake and validated the certificate chain and hostname instead of throwing a TLS error.

**Explanation of key components:**

- `SSLContext.getDefault()` uses the default trust configuration. `TrustManagerFactory` initialized from PKCS12 creates a certificate verifier for **strictly the supplied truststore**; `context.init(null, tmf.getTrustManagers(), null)` does not configure a client certificate, because this exercise authenticates only the server.
- `setEndpointIdentificationAlgorithm("HTTPS")` explicitly states the endpoint verification policy. The JDK `HttpClient` already performs hostname verification for HTTPS by default; never enable any system property to disable it.
- `setProtocols` restricts the handshake to TLS 1.3/1.2 supported by the JDK. Leave the JDK's updated secure algorithm constraints and cipher suite list intact; do not force weak ciphers.
- `connectTimeout` limits connection establishment time; `HttpRequest.timeout` limits request processing time. `Redirect.NEVER` prevents the example from silently redirecting to another host.
- A client using a custom truststore **does not automatically include** the CAs from `cacerts`. Therefore, if `client-trust.p12` contains only an internal CA, using it to call a public-CA website can fail. You can use two separate `HttpClient` instances by destination, or build a vetted combined truststore when truly needed.

## 4. Local Testing: Connect Only When Trusted

This section runs a small HTTPS server using the standard `jdk.httpserver` module to create three repeatable scenarios: **untrusted**, **trusted with matching host**, and **trusted with mismatched host**. Self-signed certificates are only for **lab** use; production environments should use a managed internal CA/PKI process.

### Step 4.1 — Generate a Test Certificate with SAN

Run in the practice directory:

~~~bash
keytool -genkeypair -alias lab-server -keyalg RSA -keysize 3072 -sigalg SHA256withRSA -dname "CN=localhost,O=TLS-Lab" -ext "SAN=dns:localhost" -validity 30 -keystore server.p12 -storetype PKCS12
keytool -exportcert -rfc -alias lab-server -file lab-server.pem -keystore server.p12 -storetype PKCS12
keytool -printcert -v -file lab-server.pem
~~~

`server.p12` holds the server's **private key** and self-signed certificate; protect this file. `lab-server.pem` holds only the public certificate. The last command lets you inspect `SubjectAlternativeName` showing `DNSName: localhost`, validity dates, and the SHA-256 fingerprint. Remember the `server.p12` password entered in the first step.

### Step 4.2 — Write a Local HTTPS Server

Create **`LocalHttpsServer.java`**:

~~~java
import com.sun.net.httpserver.HttpsConfigurator;
import com.sun.net.httpserver.HttpsServer;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.KeyStore;
import java.util.Arrays;
import javax.net.ssl.KeyManagerFactory;
import javax.net.ssl.SSLContext;

public final class LocalHttpsServer {
    public static void main(String[] args) throws Exception {
        String rawPassword = System.getenv("TLS_SERVER_KEYSTORE_PASSWORD");
        if (rawPassword == null || rawPassword.isEmpty()) {
            throw new IllegalStateException(
                "Set TLS_SERVER_KEYSTORE_PASSWORD");
        }

        char[] password = rawPassword.toCharArray();
        SSLContext context;
        try {
            KeyStore keys = KeyStore.getInstance("PKCS12");
            try (InputStream in = Files.newInputStream(Path.of("server.p12"))) {
                keys.load(in, password);
            }

            KeyManagerFactory kmf = KeyManagerFactory.getInstance(
                    KeyManagerFactory.getDefaultAlgorithm());
            kmf.init(keys, password);

            context = SSLContext.getInstance("TLS");
            context.init(kmf.getKeyManagers(), null, null);
        } finally {
            Arrays.fill(password, '\0');
        }

        HttpsServer server = HttpsServer.create(
                new InetSocketAddress("127.0.0.1", 8443), 0);
        server.setHttpsConfigurator(new HttpsConfigurator(context));
        server.createContext("/", exchange -> {
            byte[] body = "TLS OK\n".getBytes(StandardCharsets.UTF_8);
            exchange.getResponseHeaders().set(
                    "Content-Type", "text/plain; charset=UTF-8");
            exchange.sendResponseHeaders(200, body.length);
            try (OutputStream out = exchange.getResponseBody()) {
                out.write(body);
            }
        });
        server.start();
        System.out.println("Local HTTPS server started on port 8443");
    }
}
~~~

Compile in a terminal:

~~~bash
javac --add-modules jdk.httpserver LocalHttpsServer.java
~~~

Set the `TLS_SERVER_KEYSTORE_PASSWORD` environment variable to the password of `server.p12`, then run in **terminal A**:

~~~bash
java --add-modules jdk.httpserver LocalHttpsServer
~~~

In PowerShell, for a **lab password**, you can enter the environment variable interactively via `$env:TLS_SERVER_KEYSTORE_PASSWORD = Read-Host 'Server keystore password'` before starting the server. In real applications, supply the password via the deployment environment's secret manager; avoid putting passwords in commands that may be saved in shell history. The server listens only on the IPv4 loopback address `127.0.0.1`, port `8443`. Stop it with `Ctrl+C` after practicing.

### Step 4.3 — Create the Client Truststore

Verify the SHA-256 fingerprint of `lab-server.pem` created on your machine. Only then import it into a dedicated lab truststore:

~~~bash
keytool -importcert -alias lab-server -file lab-server.pem -keystore client-trust.p12 -storetype PKCS12
keytool -list -v -keystore client-trust.p12 -storetype PKCS12
~~~

Confirm trust when `keytool` prompts and set a new password for `client-trust.p12`. In the `-list -v` output, the `lab-server` entry is `trustedCertEntry`; this is a **trusted certificate**, not a private key. In **terminal B**, set the `TLS_TRUSTSTORE_PASSWORD` environment variable to the password of `client-trust.p12` (PowerShell: `$env:TLS_TRUSTSTORE_PASSWORD = Read-Host 'Client truststore password'`).

### Step 4.4 — Run the Test Cases

Compile the client first if not already compiled: `javac VerifiedHttpsClient.java`. The server in terminal A must be running. To ensure `localhost` resolves to the example's IPv4 loopback address, the test commands below pass the JVM option `-Djava.net.preferIPv4Stack=true`.

**Case A — Self-signed certificate not trusted (must fail):**

~~~bash
java -Djava.net.preferIPv4Stack=true VerifiedHttpsClient https://localhost:8443/
~~~

The client uses the default CAs, which do not include the lab certificate. Expected: `SSLHandshakeException` (typically with `PKIX path building failed`). This is the **correct** outcome, not an error to "fix" by disabling verification.

**Case B — Correct truststore, matching hostname (must succeed):**

~~~bash
java -Djava.net.preferIPv4Stack=true VerifiedHttpsClient https://localhost:8443/ client-trust.p12
~~~

Expected output when the server runs the exact code above:

~~~text
HTTP status: 200
Body: TLS OK
~~~

**Case C — Correct truststore, mismatched hostname (must fail):**

~~~bash
java -Djava.net.preferIPv4Stack=true VerifiedHttpsClient https://127.0.0.1:8443/ client-trust.p12
~~~

Even though the IP address points to the same server and the client trusts its certificate, the certificate only has `DNSName: localhost`, not `IPAddress: 127.0.0.1`. Expected: a hostname/SAN verification failure, typically wrapped in `SSLHandshakeException`. If the environment has a proxy or unusual network policy, verify that the connection reached the local server before drawing conclusions from the error message.

| Case | Chain/certificate trusted? | URL host matches SAN? | Expected result |
| --- | --- | --- | --- |
| A | No | Yes | TLS rejected |
| B | Yes | Yes | HTTP 200, `TLS OK` |
| C | Yes | No | TLS rejected |

**Takeaway:** importing a certificate into a truststore does **not** mean allowing that certificate for arbitrary domain names. Both trust-chain verification and hostname verification must succeed.

## 5. Applying to an Internal API with a Real CA

In production, importing individual self-signed leaf certificates as in the lab is discouraged. Use an **organization-approved root/intermediate CA** certificate as the proper trust anchor, with managed issuance, revocation, and rotation. Workflow:

1. Obtain `company-root-ca.pem` from a trusted PKI distribution channel and verify its SHA-256 fingerprint via an independent channel. Inspect its contents with `keytool -printcert -v -file company-root-ca.pem`; verify the CA, validity period, and issuer.
2. Import the verified CA into a dedicated truststore, for example:

~~~bash
keytool -importcert -alias company-root -file company-root-ca.pem -keystore company-trust.p12 -storetype PKCS12
keytool -list -v -keystore company-trust.p12 -storetype PKCS12
~~~

3. Supply `TLS_TRUSTSTORE_PASSWORD` via the environment's secret mechanism, and keep `company-trust.p12` in a location readable only by the application account. Invoke:

~~~bash
java VerifiedHttpsClient https://api.internal.example/ company-trust.p12
~~~

4. Confirm the server certificate has a SAN for **exactly** `api.internal.example`, a complete intermediate chain, valid dates, and algorithms permitted by the JDK. The URL must use the DNS name issued on the certificate; do not switch to an IP unless the certificate carries a matching IP SAN.

If the service uses mTLS, in addition to configuring `TrustManagerFactory` to **trust the server**, the client also needs a `KeyManagerFactory` and a **client** certificate/private key provisioned by the system. That is an additional requirement, not a reason to skip server verification.

## 6. Diagnosing Errors by Root Cause

| Symptom | Common cause | Check/remediation |
| --- | --- | --- |
| `PKIX path building failed` / `unable to find valid certification path` | Missing trusted CA, missing intermediate, wrong truststore, or HTTPS proxy swapping certificates | Inspect server certificate chain and allowed CAs; add **the verified CA** to the truststore, never blindly accept the failing leaf certificate |
| `No subject alternative DNS name matching...` / `No subject alternative names matching IP address...` | URL does not match SAN | Use the DNS/IP listed in SAN or reissue the certificate with the proper SAN; do not disable hostname verification |
| `CertificateExpiredException` / `CertificateNotYetValidException` | Expired/not-yet-valid certificate or skewed clock | Check system clock, `Not Before`/`Not After`, and issue a fresh certificate |
| `IOException` loading PKCS12 / wrong password | Wrong path, password, format, or read permissions | Check `-storetype PKCS12`, `keytool -list`, file path, and secret delivery |
| `SSLHandshakeException`: protocol/cipher mismatch | One side allows only legacy TLS/algorithms or config is overly restrictive | Inspect TLS 1.2/1.3 and security policies on both ends; fix server/JDK rather than re-enabling weak protocols |
| `ConnectException` / timeout | DNS, server not running, proxy, firewall, wrong port | Check TCP and network configuration first; this is not yet a certificate conclusion |

When debugging in a test environment, you can enable handshake and certpath diagnostics:

~~~bash
java -Djavax.net.debug=ssl,handshake -Djava.security.debug=certpath VerifiedHttpsClient https://api.internal.example/ company-trust.p12
~~~

The logs can be very verbose and contain TLS session/certificate metadata; collect and share them only according to system security policy. Never conclude "HTTPS is secure" merely because you got an HTTP success status through a client configured to skip verification.

## 7. Security and Operations Notes

- **Never** write a "trust all" `X509TrustManager`, a `HostnameVerifier` that always returns `true`, or enable `jdk.internal.httpclient.disableHostnameVerification`. These leave connections vulnerable to man-in-the-middle attacks even though traffic is encrypted.
- Do not modify the machine-wide `cacerts` just to fix one service; prefer an application-specific `SSLContext`/truststore and tightly govern CA changes. Never put the server's private key into the client's truststore.
- Never treat downloading whatever certificate a server currently presents and importing it immediately as identity verification. An attacker can swap the certificate in transit; always verify the fingerprint/CA out-of-band.
- Schedule certificate expiration monitoring, rotate CAs/certificates before expiry, and test after rotation. Trusting a leaf directly (as in the lab) can break the client when the leaf is reissued; a managed CA PKI enables safer rotation.
- Keep the JVM patched and the system clock accurate. Restrict TLS to 1.2/1.3 per environment policy; do not re-enable algorithms blocked by `jdk.tls.disabledAlgorithms` to talk to legacy systems.
- If policy requires certificate revocation checks, design and verify OCSP/CRL/PKIX revocation separately. Do not assume using `TrustManagerFactory` alone satisfies all revocation policies.
- If automatic URL redirects are required, validate every target host/destination and avoid automatically forwarding tokens to unexpected origins. The example uses `Redirect.NEVER` to keep testing transparent.
- Do not print response bodies, secrets, or sensitive TLS debug logs in production logs just because the illustrative example uses `System.out.println`. Apply controlled logging.

## 8. Post-Practice Self-Assessment

1. Explain why Case A fails even though the server uses HTTPS encryption.
2. Point out which part of the code determines which CAs are trusted, and which part enforces hostname verification.
3. Predict what happens if you call `https://example.com/` using `client-trust.p12` containing only the lab certificate.
4. Explain why a SAN error cannot be fixed simply by adding a CA to the truststore.
5. Describe how to obtain and verify an organization CA's fingerprint before importing it; list the checks to perform when a certificate expires or a server omits an intermediate certificate.

## Official References

- [Java SE 11 — `HttpClient.Builder`](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpClient.Builder.html): `sslContext`, `sslParameters`, timeouts, redirects.
- [Java SE 11 — `SSLParameters`](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/javax/net/ssl/SSLParameters.html): configuring endpoint identification and TLS protocols.
- [Java SE 11 — `keytool`](https://docs.oracle.com/en/java/javase/11/tools/keytool.html): generating, exporting, inspecting, and importing certificates and truststores.
- [OpenJDK — Trust Management in the JDK Libraries](https://ops.java/security/trust/): trust anchors, `cacerts`, PKCS12.
- [OpenJDK — Default TLS Versions](https://ops.java/security/articles/default-tls-versions/): TLS 1.2/1.3 in modern JDKs.