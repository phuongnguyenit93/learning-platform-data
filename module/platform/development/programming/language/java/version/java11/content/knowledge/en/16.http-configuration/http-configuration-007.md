# Preserving Server Identity Checks in HTTPS (Java 11+)

**Parent topic: HTTP Configuration.** When calling `https://api.example.com` from Java, having an encrypted connection is not enough. The application must also ensure that the peer **is actually the server identified by the URL**, rather than another server presenting a mismatched certificate. This safeguard is called **hostname verification** or **HTTPS endpoint identification**.

With the standard `java.net.http.HttpClient` from Java 11, **keep the default verification mechanism enabled**, use valid TLS certificates with matching names/IPs, and use properly managed truststores. Never disable hostname checks or install a trust manager that accepts all certificates just to bypass connection errors. The knowledge and APIs in this lesson remain applicable in modern Java; the examples below target JDK 11 or later.

## 1. Secure HTTPS needs two answers, not just one

When calling:

```text
https://api.example.com/v1/orders
        ^^^^^^^^^^^^^^^
        hostname in URI
```

TLS must answer at least two related but **distinct** questions:

1. **Is the certificate chain trusted?** Does the server-presented certificate form a valid certification path to a client-trusted trust anchor, remain within its validity window, and satisfy applicable algorithm/policy checks? This is normally handled by `TrustManagerFactory` / X.509 trust managers and JSSE.
2. **Does that certificate identify the requested server?** The name in the URI must match the server certificate's identity information per HTTPS rules, primarily the `Subject Alternative Name` (SAN) entries. This is **endpoint identification**.

A certificate can be signed by a trusted CA yet **issued for a different server**. Therefore, checking only the trust chain while skipping hostname checks still fails to protect against misrouting or server impersonation attacks.

Conversely, a self-signed certificate with a matching SAN is still **not trusted by default** if its public key or CA is not in a valid truststore. Both conditions are required.

| Scenario | Cert chain trusted? | URL identity matches? | Expected outcome |
| --- | :---: | :---: | --- |
| Valid cert for `api.example.com` | Yes | Yes | TLS can proceed, provided other TLS checks also pass |
| Valid cert, but issued for `other.example.com` | Yes | No | **Reject** |
| Untrusted self-signed cert, even with matching SAN | No | Yes | **Reject** |
| Untrusted cert and wrong SAN | No | No | **Reject** |
| Expired cert or disallowed algorithm | Possibly | Possibly | **Reject** per remaining certificate checks |

This table explains the protection logic; it does not predict **which exception type surfaces first** if a connection violates multiple conditions simultaneously.

## 2. Java 11 HttpClient: using the secure default

`java.net.http.HttpClient` became standard in Java 11 and handles HTTPS via JSSE. Typical configuration pattern:

```java
HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(5))
        .build();
```

This is an illustrative snippet requiring imports for `java.net.http.HttpClient` and `java.time.Duration`. When `sslContext(...)` is omitted, the builder uses the environment's **default SSLContext**; this is usually the right choice when connecting to servers with certificates trusted by standard CAs.

**Key point:** the standard Java HttpClient **performs HTTPS endpoint identity verification during the TLS handshake** in its normal configuration. There is no need to install a callback returning `true`. In the JDK, this verification is a safeguard to **keep enabled**, not an optional check to turn off when errors occur.

Distinguish commonly confused concepts:

- `HttpClient.Builder.sslContext(...)` supplies a specific client trust policy and TLS keys. It **does not mean disabling hostname verification**.
- `HttpClient.Builder.sslParameters(...)` lets you configure certain TLS parameters. The Javadoc warns that parameters managed internally by the HTTP client may be ignored. Never use it to look for ways to disable identity checking.
- `HttpsURLConnection.setHostnameVerifier(...)` belongs to the **`HttpsURLConnection` API**, not `HttpClient.Builder` in Java 11. Do not carry verifier snippets from the legacy API over to the new HttpClient or assume both share one policy.
- `SSLParameters.setEndpointIdentificationAlgorithm("HTTPS")` is a low-level JSSE API useful when you **manually manage `SSLSocket`/`SSLEngine`**; HttpClient already handles this HTTPS layer in its default configuration.

## 3. The URL and Subject Alternative Name (SAN) must correspond

In an X.509 certificate, the `Subject Alternative Name` extension lists the identities the server is authorized to represent. For modern HTTPS applications, identities must reside in SAN rather than relying only on the Subject's `Common Name (CN)` field.

### When the URI uses a DNS name

Example:

```text
https://api.example.com/data
```

The certificate must contain a matching DNS identity, e.g.:

```text
X509v3 Subject Alternative Name:
    DNS:api.example.com
```

If the certificate only contains `DNS:files.example.com`, belonging to the same company or resolving to the same IP **does not** make it valid for `api.example.com`.

### When the URI uses an IP address directly

Example:

```text
https://192.0.2.10/api
```

The certificate should contain an **IP address SAN** matching that exact IP, e.g.:

```text
X509v3 Subject Alternative Name:
    IP Address:192.0.2.10
```

A `DNS:api.example.com` entry does not automatically authorize accessing `https://192.0.2.10`. Even if DNS resolves `api.example.com` to `192.0.2.10`, the identity the client must verify is still **the host used in the URI**.

Accordingly:

| Called URL | SAN in cert | Interpretation |
| --- | --- | --- |
| `https://api.example.com` | `DNS:api.example.com` | Matches |
| `https://api.example.com` | `DNS:other.example.com` | Does not match |
| `https://127.0.0.1` | `IP:127.0.0.1` | Matches in test environment |
| `https://127.0.0.1` | `DNS:localhost` with no IP SAN | Insufficient to verify an IP literal |
| `https://localhost` | `DNS:localhost` | Matches in test environment |

A single certificate can carry **multiple SANs** if a service genuinely needs to be reached by multiple names. Use stable DNS names and matching certificates rather than replacing hostnames in URLs with IP addresses to bypass DNS setup.

**On wildcards:** Wildcard certificates follow strict matching rules; `*.example.com` does not match multi-level names like `a.b.example.com` or the apex `example.com`. Never write naive `contains`, `endsWith`, or custom regex checks in place of JSSE's identity verifier.

## 4. Why is disabling hostname verification a security bug?

Suppose a client intends to reach `payments.example.com`, but is directed to a different endpoint via DNS, a proxy, or misconfiguration. If the client trusts any certificate signed by an accepted CA **without matching the hostname**, another endpoint can pass chain validation despite not being `payments.example.com`.

This protection remains essential even when the connection is encrypted: a TLS connection encrypting traffic to the **wrong recipient** still fails server authentication.

**Never use any of the following bypasses:**

- A custom "trust-all" trust manager leaving `checkServerTrusted` empty.
- A hostname verifier always returning `true` in another library.
- An internal JDK property to **disable hostname verification**; Oracle documentation explicitly states such mechanisms exist for testing, not production security. Never rely on internal properties to fix connection errors.
- Temporary code workarounds that get forgotten before production.
- Skipping certificate checks simply because code runs in staging, inside containers, or behind a reverse proxy.

Instead, find the **root cause**: Is the URL right? Does the cert have the right SAN? Does the truststore have the right CA? Which certificate is the proxy or load balancer presenting? Are system time, DNS, SNI, and the certificate chain all valid?

## 5. Basic example: calling HTTPS safely with HttpClient

File **`SafeHttpsClient.java`**:

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import javax.net.ssl.SSLHandshakeException;

public class SafeHttpsClient {
    public static void main(String[] args)
            throws IOException, InterruptedException {
        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(5))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        HttpRequest request = HttpRequest.newBuilder(
                URI.create("https://example.com/"))
                .timeout(Duration.ofSeconds(10))
                .GET()
                .build();

        try {
            HttpResponse<Void> response = client.send(
                    request, HttpResponse.BodyHandlers.discarding());
            System.out.println("HTTP status: " + response.statusCode());
            System.out.println("TLS identity: accepted");
        } catch (SSLHandshakeException expected) {
            System.err.println("TLS handshake/identity validation failed");
            throw expected;
        }
    }
}
```

```bash
javac --release 11 -encoding UTF-8 SafeHttpsClient.java
java SafeHttpsClient
```

This is a **complete program**, though it requires working DNS, network, and truststore; **stdout is not fixed** because HTTP responses and network state can vary. If the server presents an untrusted certificate or a mismatched name, the call can fail during the TLS handshake (typically throwing `SSLHandshakeException`, a subclass of `IOException`). Do not write brittle tests asserting status 200 against external websites.

The program intentionally adds no switch to turn off hostname verification. `connectTimeout` and `HttpRequest.timeout` are time limits, **not substitutes for certificate validation**.

## 6. Proper truststore: trusting a CA without dropping name checks

Many internal systems use a private CA. When a server certificate has the right hostname yet is not trusted by the Java runtime, the proper fix is **distributing and configuring the CA/trust anchor in a controlled way**, not swapping in a trust-all manager.

In Java 11, you can configure `TrustManagerFactory` from a dedicated `KeyStore`, initialize an `SSLContext`, and pass it to `HttpClient.Builder.sslContext(...)`.

### Standalone program: `TrustedHttpsClient.java`

```java
import java.io.InputStream;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.KeyStore;
import java.time.Duration;
import javax.net.ssl.SSLContext;
import javax.net.ssl.TrustManagerFactory;

public class TrustedHttpsClient {
    static SSLContext tlsContext(Path trustStorePath, char[] password)
            throws Exception {

        KeyStore store = KeyStore.getInstance("PKCS12");
        try (InputStream in = Files.newInputStream(trustStorePath)) {
            store.load(in, password);
        }

        TrustManagerFactory factory = TrustManagerFactory.getInstance(
                TrustManagerFactory.getDefaultAlgorithm());
        factory.init(store);

        SSLContext context = SSLContext.getInstance("TLS");
        context.init(null, factory.getTrustManagers(), null);
        return context;
    }

    public static void main(String[] args) throws Exception {
        // Use this only as a demo fixture; never store real passwords in code.
        char[] password = "changeit".toCharArray();
        SSLContext context = tlsContext(Path.of("trust.p12"), password);

        HttpClient client = HttpClient.newBuilder()
                .sslContext(context)
                .connectTimeout(Duration.ofSeconds(5))
                .build();

        HttpRequest request = HttpRequest.newBuilder(
                URI.create("https://localhost:8443/"))
                .timeout(Duration.ofSeconds(10))
                .GET()
                .build();

        HttpResponse<Void> response = client.send(
                request, HttpResponse.BodyHandlers.discarding());
        System.out.println("HTTP status: " + response.statusCode());
    }
}
```

```bash
javac --release 11 -encoding UTF-8 TrustedHttpsClient.java
java TrustedHttpsClient
```

**Run prerequisites:** requires a properly provisioned `trust.p12` and a real HTTPS server on `localhost:8443` with a matching SAN certificate, trusted chain, and valid TLS. Because it depends on the environment, there is no fixed stdout. `Path.of` and all APIs above exist in Java 11.

Security point: only the **authorized trust source** changes, without introducing an `X509TrustManager` that skips `checkServerTrusted`. `HttpClient` still verifies the server's HTTPS identity. In production, truststore/keystore passwords must come from proper secret management—never hard-coded, committed, or logged.

**Truststore policy consideration:** configuring a custom truststore like this **replaces the default anchor set for that SSLContext**, rather than automatically merging with the system store. If you must trust both private CAs and public CAs, design an explicitly governed trust set and test the endpoints actually called. Never copy unverified certificates into a truststore out of convenience.

## 7. Local HTTPS experiment: a trusted cert with the wrong SAN is still rejected

To prove **trust chain** and **hostname verification** are independent checks, we generate two test-only self-signed certificates and import both into the same truststore:

- `good.p12` has SAN `IP:127.0.0.1`, matching `https://127.0.0.1:<port>`.
- `bad.p12` has SAN `IP:127.0.0.2`, **not matching** `https://127.0.0.1:<port>`.
- Both certificates are **trusted** by the client in this test. Thus the second connection fails due to **server identity**, not a missing CA.

This is a **loopback-only** integration test with no Internet dependency. Never use demo certificates, passwords, or private keys in real environments.

### Step 1 — Generate key pairs and SAN certificates with keytool

Each command is a **single line**, run in a clean practice directory using `keytool` bundled with JDK 11+. `changeit` here is solely a **test password**, not a real deployment password.

```bash
keytool -genkeypair -alias good -keyalg RSA -keysize 2048 -sigalg SHA256withRSA -validity 30 -storetype PKCS12 -keystore good.p12 -storepass changeit -keypass changeit -dname "CN=local-good, O=Training" -ext "SAN=IP:127.0.0.1"
keytool -genkeypair -alias bad -keyalg RSA -keysize 2048 -sigalg SHA256withRSA -validity 30 -storetype PKCS12 -keystore bad.p12 -storepass changeit -keypass changeit -dname "CN=local-bad, O=Training" -ext "SAN=IP:127.0.0.2"
keytool -exportcert -alias good -keystore good.p12 -storepass changeit -rfc -file good.pem
keytool -exportcert -alias bad -keystore bad.p12 -storepass changeit -rfc -file bad.pem
keytool -importcert -alias good -file good.pem -keystore trust.p12 -storetype PKCS12 -storepass changeit -noprompt
keytool -importcert -alias bad -file bad.pem -keystore trust.p12 -storetype PKCS12 -storepass changeit -noprompt
```

Note: use fresh, non-existent files in a dedicated test directory. These commands create private keys in `good.p12` and `bad.p12`; never publish those files. The two `-importcert` commands add **public certificates** to the test truststore, not private keys.

### Step 2 — Inspect the generated SANs

```bash
keytool -list -v -keystore good.p12 -storepass changeit -alias good
keytool -list -v -keystore bad.p12 -storepass changeit -alias bad
```

Locate the `SubjectAlternativeName` field. The good entry must show IP `127.0.0.1`; the bad entry must show only IP `127.0.0.2`. Only after confirming the certificate setup can the negative test result be interpreted accurately.

### Step 3 — Java local HTTPS server + HttpClient

File **`HttpsIdentityLocalTest.java`**:

```java
import com.sun.net.httpserver.HttpsConfigurator;
import com.sun.net.httpserver.HttpsServer;

import java.io.InputStream;
import java.io.OutputStream;
import java.io.IOException;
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

public class HttpsIdentityLocalTest {
    private static final char[] PASSWORD = "changeit".toCharArray();

    static KeyStore openStore(String filename) throws Exception {
        KeyStore store = KeyStore.getInstance("PKCS12");
        try (InputStream input = Files.newInputStream(Path.of(filename))) {
            store.load(input, PASSWORD);
        }
        return store;
    }

    static SSLContext serverTls(String keyFile) throws Exception {
        KeyStore keys = openStore(keyFile);

        KeyManagerFactory kmf = KeyManagerFactory.getInstance(
                KeyManagerFactory.getDefaultAlgorithm());
        kmf.init(keys, PASSWORD);

        SSLContext tls = SSLContext.getInstance("TLS");
        tls.init(kmf.getKeyManagers(), null, null);
        return tls;
    }

    static SSLContext clientTls(String trustFile) throws Exception {
        KeyStore trust = openStore(trustFile);

        TrustManagerFactory tmf = TrustManagerFactory.getInstance(
                TrustManagerFactory.getDefaultAlgorithm());
        tmf.init(trust);

        SSLContext tls = SSLContext.getInstance("TLS");
        tls.init(null, tmf.getTrustManagers(), null);
        return tls;
    }

    static HttpsServer createServer(String keyFile) throws Exception {
        HttpsServer server = HttpsServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);
        server.setHttpsConfigurator(
                new HttpsConfigurator(serverTls(keyFile)));

        server.createContext("/check", exchange -> {
            byte[] body = "ok".getBytes(StandardCharsets.US_ASCII);
            exchange.sendResponseHeaders(200, body.length);
            try (OutputStream out = exchange.getResponseBody()) {
                out.write(body);
            }
        });

        server.start();
        return server;
    }

    static URI addressOf(HttpsServer server) {
        int port = server.getAddress().getPort();
        return URI.create("https://127.0.0.1:" + port + "/check");
    }

    static boolean hasHandshakeFailure(Throwable error) {
        for (Throwable cause = error;
             cause != null;
             cause = cause.getCause()) {
            if (cause instanceof SSLHandshakeException) {
                return true;
            }
        }
        return false;
    }

    public static void main(String[] args) throws Exception {
        HttpsServer good = createServer("good.p12");
        HttpsServer bad = createServer("bad.p12");
        try {
            HttpClient client = HttpClient.newBuilder()
                    .sslContext(clientTls("trust.p12"))
                    .version(HttpClient.Version.HTTP_1_1)
                    .connectTimeout(Duration.ofSeconds(3))
                    .build();

            HttpRequest goodRequest = HttpRequest.newBuilder(
                    addressOf(good))
                    .timeout(Duration.ofSeconds(5))
                    .GET().build();

            HttpResponse<String> result = client.send(
                    goodRequest,
                    HttpResponse.BodyHandlers.ofString(
                            StandardCharsets.US_ASCII));
            System.out.println("matching SAN: "
                    + result.statusCode() + "/" + result.body());

            HttpRequest badRequest = HttpRequest.newBuilder(
                    addressOf(bad))
                    .timeout(Duration.ofSeconds(5))
                    .GET().build();

            boolean rejected = false;
            try {
                client.send(
                        badRequest,
                        HttpResponse.BodyHandlers.ofString());
            } catch (IOException error) {
                if (!hasHandshakeFailure(error)) {
                    throw error; // Do not conflate other network errors with TLS.
                }
                rejected = true;
            }

            if (!rejected) {
                throw new AssertionError(
                        "Certificate with wrong IP SAN was accepted");
            }
            System.out.println("wrong IP SAN rejected: " + rejected);
        } finally {
            good.stop(0);
            bad.stop(0);
        }
    }
}
```

Compile and run commands:

```bash
javac --release 11 --add-modules jdk.httpserver -encoding UTF-8 HttpsIdentityLocalTest.java
java --add-modules jdk.httpserver HttpsIdentityLocalTest
```

**Expected stdout when running successfully on JDK 11+ in an environment allowing loopback sockets:**

```text
matching SAN: 200/ok
wrong IP SAN rejected: true
```

**Detailed explanation:**

1. Both `HttpsServer` instances listen on `127.0.0.1` using **different keypair/certificate files**, so each is assigned its own dynamic loopback port.
2. `TrustManagerFactory` reads from `trust.p12`, containing both demo public certificates. Thus the test does not rely on a "trust-all manager".
3. `HttpClient` uses `sslContext(clientTls(...))` **without disabling** hostname checking. The first request calls URI IP `127.0.0.1` and the good cert has a matching IP SAN.
4. The second request also calls IP `127.0.0.1`, but the wrong server cert has IP SAN `127.0.0.2`. Endpoint identification must reject it **even though the certificate chain is trusted**.
5. `hasHandshakeFailure` requires an `SSLHandshakeException` in the cause chain; the code **does not** treat an arbitrary I/O error as proof of identity verification.
6. If the environment disallows loopback sockets or does not support the chosen algorithm suite, the program may fail before the check; that is an environmental/deployment limitation, not a "hostname validation failure".

**Important:** Only test certificates should be imported into test `trust.p12`. In real systems, never automatically "trust every leaf certificate received" to fix errors. Issue server certificates from CAs the application is authorized to trust and govern trust anchors by policy.

## 8. Java SSLParameters: endpoint checking at the low-level JSSE layer

If working directly with `SSLSocket` or `SSLEngine`, **do not** assume those low-level classes automatically verify hosts against URLs. JSSE documentation warns that applications directly using raw sockets/engines must configure endpoint identification.

**Illustrative snippet** for an application-created `SSLSocket`:

```java
SSLParameters parameters = socket.getSSLParameters();
parameters.setEndpointIdentificationAlgorithm("HTTPS");
socket.setSSLParameters(parameters);
socket.startHandshake();
```

Here `socket` must be a `javax.net.ssl.SSLSocket` created with the exact peer host, and you must configure trust managers/TLS properly before calling `startHandshake()`. `"HTTPS"` is the standard endpoint identification algorithm name. This snippet is not advice to reimplement HttpClient; **let HttpClient handle HTTPS** when your application uses `java.net.http.HttpClient`.

**Do not equate:**

| Component | Purpose |
| --- | --- |
| `SSLContext` | Supplies key/trust managers and overall security configuration |
| `TrustManagerFactory` | Builds trust managers from appropriate trust anchors |
| `SSLParameters` | TLS parameter bundle, including JSSE endpoint identification algorithm |
| `SSLSocket` / `SSLEngine` | Low-level TLS connections/engines needing proper contract setup |
| `java.net.http`'s `HttpClient` | High-level HTTP(S) client performing TLS and hostname verification in normal configuration |
| `HttpsURLConnection.HostnameVerifier` / `HostnameVerifier` | Callback of the HTTPS URLConnection mechanism, **not** a setter on the new HttpClient |

When using `HttpClient.Builder.sslParameters(...)`, the Javadoc also notes that parameters managed internally by the HTTP client may be ignored or handled internally. Do not rely on setting a parameter and reading back `client.sslParameters()` to **prove** a specific HTTPS connection was verified properly: integration testing requires a valid/mismatched SAN test like the local test above.

## 9. Distinguishing common TLS errors

There are many reasons HTTPS can fail to connect. Not every failure is a hostname mismatch.

| Symptom | Common cause category | Safe troubleshooting direction |
| --- | --- | --- |
| `PKIX path building failed` | Cannot build chain to a suitable trust anchor | Provide/check CA chain, truststore |
| `No subject alternative names matching ...` | URL host/IP does not match SAN | Fix URI or issue cert with proper SAN |
| `Certificate expired / not yet valid` | System clock or certificate validity dates | Check clock, renew cert |
| `SSLHandshakeException` | Broad TLS handshake error family | Inspect `getCause()`, message, and controlled logs |
| `SSLPeerUnverifiedException` | Peer identity/certificate unverified in a given context | Inspect mechanism and TLS cause |
| `ConnectException` | Cannot connect TCP/port/network path | Check DNS, address, firewall |
| `HttpTimeoutException` | Exceeded time limit | Check timeouts/network/load |
| HTTP `403` or `500` | Server **already returned an HTTP response** | Debug application logic; do not assume TLS failed |

Detailed error messages can differ across JDKs and providers. Never build production logic relying solely on substrings of `SSLHandshakeException` messages. During investigation, JSSE logging may be enabled per organizational diagnostic policy, avoiding secrets in logs and turning verbose debug off once resolved.

### Async sendAsync

With `sendAsync(...)`, errors can complete the `CompletableFuture` *exceptionally* and be wrapped in `CompletionException` upon `join()`. Traverse the `getCause()` chain to identify TLS causes; never catch all errors and treat them as empty responses or fall back to unencrypted HTTP.

Illustrative example:

```java
CompletableFuture<HttpResponse<String>> future = client.sendAsync(
        request, HttpResponse.BodyHandlers.ofString());

future.whenComplete((response, failure) -> {
    if (failure != null) {
        // Record error appropriately, inspect cause, and never ignore TLS failure.
    } else {
        // Handle status/body per business contract.
    }
});
```

This snippet is not a standalone program; it requires `client`, `request`, and `CompletableFuture` import. `sendAsync` does not make hostname verification an optional step.

## 10. Reverse proxies, gateways, SNI, and internal environments

In real systems, the path may look like:

```text
Java HttpClient --> DNS / proxy / load balancer --> TLS endpoint --> backend
         |
         +-- URI host must match the TLS certificate of the endpoint the client meets
```

Common pitfalls:

- **Calling an IP instead of the DNS name**: certificate contains `DNS:api.internal.example` while URL is `https://10.0.0.12`. The proper fix is using the DNS name covered by the cert, or issuing a cert with an IP SAN if calling by IP is genuinely required.
- **Reverse proxy presenting the wrong cert**: ingress/nginx/load balancer hosts multiple virtual hosts, yet TLS/SNI routing points to the wrong one. Check listener configuration and server certificates.
- **Changing hostname while keeping the old cert**: migrating to `new-api.example.com` requires a certificate with a SAN matching the new name before switching traffic.
- **Untrusted private CA**: provision/deploy proper trust anchors instead of writing a trust-all manager.
- **Corporate TLS inspection proxy**: when a policy-mandated TLS termination appliance sits in between, the certificate chain visible to the client must be explicitly trusted by administration and **the endpoint name must still match**.
- **Moving from staging to production**: never reuse verification-skipping shortcuts for convenience; test environments should also use valid SAN certificates to catch configuration errors early.

**SNI** (Server Name Indication) helps the server choose the right virtual-host certificate during the TLS handshake; **hostname verification** is the client's step verifying the identity after the server presents the certificate. They are related, yet **do not replace each other**. Setting a custom SNI name does not make a cert with the wrong SAN valid for the actual host in the URI.

If the application accepts URIs from external configuration or users, add separate SSRF/destination controls. Hostname verification protects TLS identity, but does not replace destination allowlists, internal-network blocks, or redirect controls.

## 11. When should you check certificates and URLs?

Inspect in order:

1. **Normalized URI**: `https` scheme, exact hostname, not accidentally using an IP or alias absent from the cert.
2. **DNS and routing**: does the host resolve and connect to the expected endpoint? Is a proxy intercepting or terminating TLS?
3. **Certificate SAN**: does the DNS/IP identity match the host in the URI? Inspect the certificate actually presented by the server/proxy.
4. **Trust chain**: right root/intermediate CAs, right truststore, valid dates, no policy violations.
5. **Time/algorithm policy**: system clock, signature/key algorithms, TLS protocols, and cipher suites supported by the JDK.
6. **JDK properties and JSSE**: confirm no hostname-verification or trust-validation bypass properties were left behind as a quick "fix".
7. **Negative test**: a **trusted cert with a mismatched SAN** must be rejected. A positive test with a matching SAN must succeed, as in the local test.
8. **Consistent deployment**: apply the same verification policy across localhost, staging, containers, production, and both sync and async clients.

If failures occur on one hostname yet succeed on another sharing the same IP, suspect **SAN or SNI**, rather than assuming TLS is "broken". If a CA is missing, fix the CA; if the SAN is wrong, fix the cert/URL. Never mask one error by disabling another safeguard.

## 12. Regression testing and code-review policies

While string/URI unit tests cannot validate a TLS handshake by themselves, they are valuable for enforcing **input policies** before making network calls.

### Standalone example: `HttpsUriPolicy.java`

This class enforces a simple business rule: **only allow HTTPS URIs** targeting specific hosts on an allowlist. This is an **additional** control and does not replace TLS certificate verification.

```java
import java.net.URI;
import java.util.Set;

public class HttpsUriPolicy {
    private static final Set<String> ALLOWED =
            Set.of("api.example.com", "files.example.com");

    static boolean allowed(URI uri) {
        return uri != null
                && "https".equalsIgnoreCase(uri.getScheme())
                && uri.getHost() != null
                && uri.getUserInfo() == null
                && ALLOWED.contains(uri.getHost().toLowerCase(
                        java.util.Locale.ROOT));
    }

    public static void main(String[] args) {
        System.out.println(allowed(
                URI.create("https://api.example.com/v1/items")));
        System.out.println(allowed(
                URI.create("http://api.example.com/v1/items")));
        System.out.println(allowed(
                URI.create("https://other.example.com/v1/items")));
        System.out.println(allowed(
                URI.create("https://files.example.com/download")));
    }
}
```

```bash
javac --release 11 -encoding UTF-8 HttpsUriPolicy.java
java HttpsUriPolicy
```

```text
true
false
false
true
```

Understand the limits of this class: `allowed(uri)` is solely an **application-layer URL constraint**; it does not verify the certificate chain, SANs, redirect targets, DNS rebinding, or IP routing. Enforce additional policies if the application accepts untrusted URIs; HttpClient/JSSE must still keep hostname verification enabled.

### Test matrix for HTTPS

| Case | Expectation |
| --- | --- |
| Trusted chain, matching SAN | HTTPS can be established |
| Trusted chain, mismatched SAN | **Handshake rejected** |
| Untrusted chain, matching SAN | **Handshake rejected** |
| Expired certificate | **Handshake rejected** |
| DNS name differs from IP literal, cert has only DNS SAN | IP URL is **not** accepted automatically |
| HTTP URL for an endpoint requiring HTTPS | Rejected by application policy |
| HTTPS through proxy/ingress with valid cert | URI host is still verified |
| `sendAsync` with wrong-SAN cert | Future completes exceptionally, no fake response |
| Truststore containing valid private CA | Endpoint identification is not dropped |
| TLS error in production | Observe and fix root cause; never fall back to HTTP |

Real trust/mismatch scenarios require integration tests against servers and intentionally configured certificates. Merely inspecting certs with `keytool` or checking URI strings **cannot substitute** for actual TLS handshake tests when verifying runtime protection.

## 13. Self-practice questions

**Q1.** If Java trusts a certificate, yet its SAN only contains `DNS:other.example.com`, should it be accepted when the URL is `https://api.example.com`?

**Q2.** A cert has SAN `DNS:localhost`. When calling `https://127.0.0.1`, does the DNS name `localhost` substitute for an IP SAN?

**Q3.** In Java 11 `HttpClient`, do you need to attach a `HostnameVerifier` returning `true` to connect to a server using a private CA?

**Q4.** When encountering `PKIX path building failed`, what is the right solution?

**Q5.** At what layer does setting `SSLParameters.setEndpointIdentificationAlgorithm("HTTPS")` normally apply when you construct TLS connections manually?

**Q6.** If `SSLContext` is configured from a custom truststore, should hostname verification be skipped?

**Q7.** When `sendAsync` encounters a certificate mismatch, what happens to the `CompletableFuture`?

**Answers:**

1. **No.** A trusted chain does not replace server identity matching; a cert with a SAN matching the URL is required.
2. **No.** An IP literal requires a matching IP SAN under identity verification rules.
3. **No.** Trust the proper CA/trust anchor and issue a cert with the right SAN; HttpClient retains HTTPS validation.
4. **Check the issuer/CA chain, truststore, validity, and certificate policy**, adding the legitimate trust anchor if needed; never use trust-all.
5. **Low-level JSSE** such as `SSLSocket`/`SSLEngine` when the program manages TLS itself.
6. **No.** Both the chain and hostname identity must still be verified.
7. The Future completes **exceptionally**; the caller must handle the cause rather than turning TLS failures into success responses.

## 14. Practical summary

- Use `HttpClient.newBuilder().build()` / `newHttpClient()` with appropriate default HTTPS verification.
- Construct URLs with the **actual host to be reached** and issue certificates with matching DNS/IP SANs.
- When a private CA is required, configure a proper truststore/`SSLContext`, trusting only source-verified CAs/certs; **never** disable hostname verification.
- Never use internal switches, always-true callbacks, or trust-all managers to ignore TLS failures.
- Diagnose the exact cause of failure: chain, SAN, certificate expiry, proxy, SNI, clock, or TLS policy.
- Use integration tests with a **trusted cert having the wrong SAN** to prove the client actively rejects mismatched identities.
- Treat hostname verification as **mandatory protection**, alongside auth, destination/SSRF limits, redirect policies, and secret management.

## Official documentation

- [Java SE 11 — HttpClient: SSLContext, SSLParameters, and HTTPS usage](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpClient.html).
- [Java SE 11 — HttpClient.Builder: sslContext(), sslParameters(), and TLS configuration](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpClient.Builder.html).
- [Java SE 11 — X509ExtendedTrustManager: chain and endpoint identity checks](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/javax/net/ssl/X509ExtendedTrustManager.html).
- [Java SE 11 — SSLParameters: endpoint identification algorithm](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/javax/net/ssl/SSLParameters.html).
- [Java SE 11 — Java Secure Socket Extension (JSSE) Reference Guide](https://docs.oracle.com/en/java/javase/11/security/java-secure-socket-extension-jsse-reference-guide.html).
- [Java SE 11 — keytool: -genkeypair, SAN extension, -exportcert, and -importcert](https://docs.oracle.com/en/java/javase/11/tools/keytool.html).
- [Java SE 22 — Core Libraries: hostname verification property for testing only](https://docs.oracle.com/en/java/javase/22/core/java-core-libraries-developer-guide.pdf).
