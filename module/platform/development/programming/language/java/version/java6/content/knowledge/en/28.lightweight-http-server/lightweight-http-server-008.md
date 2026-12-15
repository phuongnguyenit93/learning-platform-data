# Lightweight HTTP Server: HttpsServer, HttpsConfigurator, and SSLContext

## Objectives and Scope

**`HttpsServer`** is the variant of `HttpServer` supporting HTTPS over TLS, residing in the JDK's **`jdk.httpserver` module**. Enabling HTTPS takes more than changing URLs from `http://` to `https://`: the server must have a **private key + X.509 certificate**, build an **`SSLContext`**, attach an **`HttpsConfigurator`**, and use **`SSLParameters`** to enforce TLS policies. On the client side, it must **trust the proper certificate chain and verify the hostname/IP SAN**. When the client must also present a certificate, that is **mutual TLS (mTLS)**.

This lesson focuses on three specific types:

1. **`HttpsServer`:** TLS listener and HTTP contexts, executor, request handlers, start/stop.
2. **`HttpsConfigurator`:** binds an `SSLContext` to the HTTPS server and configures `SSLParameters` per HTTPS connection.
3. **`SSLContext`:** JSSE context initialized with **`KeyManager[]`** (identity), **`TrustManager[]`** (peer verification), and `SecureRandom`.

After this lesson, you will be able to load a PKCS12 keystore, construct server/client `SSLContext` instances, generate temporary test certificates with accurate SANs using `keytool`, configure TLSv1.3/TLSv1.2 via `SSLParameters.setProtocols`, distinguish one-way TLS from mTLS, retrieve the negotiated `SSLSession` from `HttpsExchange`, and test handshake-failure cases without disabling security verification.

**Special Note:** Only use knowledge that remains applicable today. The setters `HttpsParameters.setProtocols`, `setCipherSuites`, `setNeedClientAuth`, and `setWantClientAuth` were **deprecated starting in JDK 23**: the modern replacement is configuring **`SSLParameters`** and passing it to `HttpsParameters.setSSLParameters(ssl)`. Never use trust-all managers, disable hostname verification, enable SSLv3/TLSv1.0/TLSv1.1 or weak algorithms, or use demo certificates in production. The complete code uses Java 17+, compiled with `javac --release 17`, and was executed on OpenJDK 24.

## 1. HTTPS Adds TLS, While the HTTP Handler Remains HTTP

```text
          Client HttpClient                         JDK HttpsServer
                |                                         |
                +----------- TLS handshake ------------->|
                |<------ certificate + negotiation ------|
                |                                         |
                +------- encrypted HTTP request -------->|
                |         method, URI, headers, body      +--> HttpHandler
                |                                         |
                |<------ encrypted HTTP response --------+
                |         status, headers, body          |
```

This diagram illustrates the concept, not the exact sequence of TLS 1.2/1.3 handshake messages. The client must verify the server certificate before trusting the TLS channel. HTTP data is decrypted when it reaches the handler, so TLS **does not replace** body validation, authorization, query/path validation, rate limits, or protecting secrets in storage and logs.

| What TLS Protects | What TLS Does NOT Protect Automatically |
| --- | --- |
| Transport confidentiality on a TLS connection | Decrypted DBs, logs, queues, and memory |
| Server identity when client verifies certificate chain and SAN | End-user identity without application auth |
| Client identity when mTLS is enabled | Business access permissions per endpoint |
| Selecting TLS protocol and cipher suite | Large-body DoS, HTTP routing bugs |
| Integrity over the channel | Data tampering after TLS termination |

When connections pass through a gateway/reverse proxy, TLS may terminate at the proxy; the proxy→backend hop is **not automatically encrypted**. Define trust boundaries per hop and never blindly trust client `Host`/`X-Forwarded-*` headers.

## 2. Current Applicable Classes and Modules

| Java API | Module | Role |
| --- | --- | --- |
| `com.sun.net.httpserver.HttpsServer` | `jdk.httpserver` | HTTPS listener, contexts, lifecycle |
| `com.sun.net.httpserver.HttpsConfigurator` | `jdk.httpserver` | `SSLContext` and TLS connection settings |
| `com.sun.net.httpserver.HttpsParameters` | `jdk.httpserver` | Receives `SSLParameters` via `setSSLParameters` |
| `com.sun.net.httpserver.HttpsExchange` | `jdk.httpserver` | `HttpExchange` providing `getSSLSession` |
| `javax.net.ssl.SSLContext` | `java.base` | TLS context with key/trust managers |
| `javax.net.ssl.SSLParameters` | `java.base` | Protocols, cipher suites, client authentication |
| `javax.net.ssl.SSLSession` | `java.base` | Negotiated protocol/cipher, certificate principals |
| `java.security.KeyStore` | `java.base` | Identity private key entries / trusted certs |
| `KeyManagerFactory` | `java.base` | Private key + certificate chain proving identity |
| `TrustManagerFactory` | `java.base` | Trust anchors and peer certificate verification |
| `java.net.http.HttpClient` | `java.net.http` | HTTPS client used in the integration fixture |

`jdk.httpserver` is a **JDK-specific public module**, not internal `sun.*`. It exists in JDK 26, though a custom `jlink` runtime image may omit it unless requested. In a named-module application using both server and test client:

```java
module demo.https {
    requires jdk.httpserver;
    requires java.net.http;
}
```

This is a `module-info.java` snippet, separate from the classpath runnable file below. No `--add-exports` is needed to use the public `com.sun.net.httpserver` APIs.

## 3. Server Identity, Trust, and Certificates

### The Server Must Have a Private Key

The server needs a `PrivateKeyEntry` containing a private key and a certificate/certificate chain. Use `KeyStore.getInstance("PKCS12")` (the mandatory standard type in Java SE 26) rather than assuming legacy JKS files. `KeyManagerFactory` reads the private-key entry and supplies keys to `SSLContext`:

```text
server.p12  --load--> KeyStore
                        |
                        +--> KeyManagerFactory.init(keys, password)
                                    |
                                    v
                                KeyManager[]
                                    |
                                    v
                            SSLContext.init(...)
```

**Never** give `server.p12` containing the private key to clients. Never commit credentials or embed real passwords in source code.

### Client Needs Only to Trust the Server Certificate (One-Way HTTPS)

The client uses `TrustManagerFactory` initialized from trusted certificates/CA roots. For a test-only self-signed certificate, the client can build an in-memory truststore and **pin the exact test certificate**. Never create a custom `X509TrustManager` with an empty `checkServerTrusted()`.

### mTLS Requires Mutual Verification

| Server-Authenticated HTTPS | mTLS |
| --- | --- |
| Server has KeyManagers / server cert | Server has KeyManagers / server cert |
| Client has TrustManagers to verify server | Client has TrustManagers to verify server |
| Client does not need a keypair | Client has KeyManagers / client private key + cert |
| Server does not inspect client cert | Server has TrustManagers to verify client chain |
| `ssl.setNeedClientAuth(false)` | `ssl.setNeedClientAuth(true)` |
| HTTP/app auth still handled separately | HTTP/app authorization **still** handled separately |

**A valid client certificate does not automatically become business authorization.** Map subject/SAN/CA/workload identity to a principal, then enforce authorization policies.

### SAN and EKU

A server certificate used for `https://127.0.0.1` must include `IP SAN=127.0.0.1`. `CN=localhost` **does not replace** SAN-based hostname/IP verification. For the demo, the server cert has `EKU=serverAuth` and the client cert has `EKU=clientAuth`. In production with a real CA, manage issuer/chain/expiry/revocation according to PKI policy.

## 4. Generating Two Test-Only Certificates with keytool

The `keytool` utility comes with the JDK. Each test run uses a **fresh temporary directory** holding `server.p12` and `client.p12`, 2-day validity, RSA-2048, and SHA256withRSA. The password below is **for demonstration only**; command-line `-storepass` can appear in process listings, **never use it for production secrets**.

### Windows PowerShell

```powershell
$env:TLS_DEMO_PASSWORD = "demo-only-308-not-for-production"

keytool -genkeypair -alias server -keyalg RSA -keysize 2048 -sigalg SHA256withRSA -validity 2 -storetype PKCS12 -keystore server.p12 -storepass $env:TLS_DEMO_PASSWORD -keypass $env:TLS_DEMO_PASSWORD -dname "CN=localhost, OU=Test, O=Demo, L=HCMC, ST=HCMC, C=VN" -ext "SAN=ip:127.0.0.1,dns:localhost" -ext "EKU=serverAuth" -noprompt

keytool -genkeypair -alias client -keyalg RSA -keysize 2048 -sigalg SHA256withRSA -validity 2 -storetype PKCS12 -keystore client.p12 -storepass $env:TLS_DEMO_PASSWORD -keypass $env:TLS_DEMO_PASSWORD -dname "CN=demo-client, OU=Test, O=Demo, L=HCMC, ST=HCMC, C=VN" -ext "EKU=clientAuth" -noprompt

javac --release 17 HttpsServerTlsDemo.java
java HttpsServerTlsDemo server.p12 client.p12
```

### POSIX Shell (Linux/macOS)

```bash
export TLS_DEMO_PASSWORD='demo-only-308-not-for-production'

keytool -genkeypair -alias server \
 -keyalg RSA -keysize 2048 -sigalg SHA256withRSA \
 -validity 2 -storetype PKCS12 -keystore server.p12 \
 -storepass "$TLS_DEMO_PASSWORD" -keypass "$TLS_DEMO_PASSWORD" \
 -dname "CN=localhost, OU=Test, O=Demo, L=HCMC, ST=HCMC, C=VN" \
 -ext "SAN=ip:127.0.0.1,dns:localhost" -ext "EKU=serverAuth" -noprompt

keytool -genkeypair -alias client \
 -keyalg RSA -keysize 2048 -sigalg SHA256withRSA \
 -validity 2 -storetype PKCS12 -keystore client.p12 \
 -storepass "$TLS_DEMO_PASSWORD" -keypass "$TLS_DEMO_PASSWORD" \
 -dname "CN=demo-client, OU=Test, O=Demo, L=HCMC, ST=HCMC, C=VN" \
 -ext "EKU=clientAuth" -noprompt

javac --release 17 HttpsServerTlsDemo.java
java HttpsServerTlsDemo server.p12 client.p12
```

Place the Java file in the same test directory as the two keystores. If destination files already exist, **do not overwrite real keystores**; use another directory. After testing, delete only the two newly created files, unset `TLS_DEMO_PASSWORD`, and do not commit the test directory. On Windows PowerShell inside the test directory:

```powershell
Remove-Item -LiteralPath server.p12, client.p12 -Force
Remove-Item Env:TLS_DEMO_PASSWORD
```

Delete only when certain `server.p12`/`client.p12` are temporary fixtures you created, not service keys.

## 5. Building SSLContext for the Server

```java
KeyStore serverKeys = KeyStore.getInstance("PKCS12");
try (InputStream input = Files.newInputStream(serverKeyPath)) {
    serverKeys.load(input, password);
}
KeyManagerFactory kmf = KeyManagerFactory.getInstance(
        KeyManagerFactory.getDefaultAlgorithm());
kmf.init(serverKeys, password);

SSLContext sslContext = SSLContext.getInstance("TLS");
sslContext.init(kmf.getKeyManagers(), null, new SecureRandom());
```

This is an **integration snippet** requiring `Path serverKeyPath`, `char[] password`, and imports. `SSLContext.getInstance("TLS")` only creates the JSSE context—it **does not load a private key yet**. `SSLContext.init(...)` accepts the key managers holding the server identity. For one-way HTTPS, the server does not demand a client certificate, so no `TrustManager` for client identity is needed.

`SSLContext.getDefault()` may provide default system trust for clients, but **never assume** it contains your application's server certificate or private key. For a server, initialize explicit key material from PKCS12 or HSM/secret-manager integration.

### TLS Versions

Per Java SE 26, TLS 1.2 and 1.3 are mandatory supported `SSLContext` protocols. Use `SSLContext.getInstance("TLS")` for the TLS family and configure `SSLParameters` appropriately. Never use `SSLContext.getInstance("SSL")` for new security setups, and never re-enable legacy TLS versions or weak ciphers disabled by `jdk.tls.disabledAlgorithms`.

## 6. HttpsConfigurator Using Modern SSLParameters

`HttpsServer` requires an `HttpsConfigurator`. Javadoc states `configure(HttpsParameters)` runs when an **HTTPS connection** is established, not as a per-HTTP-request method.

```java
server.setHttpsConfigurator(new HttpsConfigurator(sslContext) {
    @Override
    public void configure(HttpsParameters params) {
        SSLParameters ssl = getSSLContext().getDefaultSSLParameters();
        ssl.setProtocols(new String[] {"TLSv1.3", "TLSv1.2"});
        ssl.setNeedClientAuth(false);
        params.setSSLParameters(ssl);
    }
});
```

This snippet assumes an initialized `HttpsServer server` and `SSLContext sslContext`. `getDefaultSSLParameters()` returns a copy of the context/provider's default TLS settings. The code explicitly sets protocols and client-auth policy while keeping default cipher suites already filtered by JSSE security properties.

**Avoid deprecated APIs:** since JDK 23, `HttpsParameters.setProtocols`, `setCipherSuites`, `setNeedClientAuth`, and `setWantClientAuth` are recommended to be replaced by calling those methods on `SSLParameters` and then invoking `params.setSSLParameters(ssl)`. The demo code **does not** call those deprecated methods.

### Configured Per Connection, Not Per Request

A single TCP/TLS connection can carry multiple HTTP requests via keep-alive. Therefore, if an `AtomicInteger configured` counts callbacks, the number **does not necessarily equal the request count**. Measure traffic at the HTTP handler/metrics layer, not by inferring request counts from TLS callback counts.

### setNeedClientAuth and setWantClientAuth

- `ssl.setNeedClientAuth(false)`: does not require a client certificate.
- `ssl.setWantClientAuth(true)`: optional request; a client without a cert **can still connect**.
- `ssl.setNeedClientAuth(true)`: requires a client certificate; the handshake must fail without a valid certificate.

The two flags are mutually exclusive; setting one resets the other per Javadoc. For mandatory mTLS, use **`need=true`** alongside the proper server `TrustManager`.

### Cipher Suites

`SSLParameters.setCipherSuites(...)` can enforce a policy allowlist, rather than copying legacy lists blindly. TLS 1.2 and TLS 1.3 have distinct suites; providers, certificate algorithms, and `jdk.tls.disabledAlgorithms` also constrain negotiation. The fixture **does not hardcode a specific suite**, only verifying that `SSLSession.getCipherSuite()` is non-blank after the handshake.

## 7. HttpsServer Bind, Handler, Executor, and Stop

```java
HttpsServer server = HttpsServer.create(
    new InetSocketAddress(InetAddress.getByName("127.0.0.1"), 0), 0);
server.setHttpsConfigurator(new HttpsConfigurator(sslContext));
server.createContext("/secure", exchange -> {
    try (exchange) {
        // Handle request and send response.
    }
});
ExecutorService executor = Executors.newFixedThreadPool(3);
server.setExecutor(executor);
server.start();
```

This is a **skeleton** without a `finally` block stopping the server and executor; the complete file in section 10 includes cleanup. `setExecutor` must be called before `start`. Port `0` asks the OS for an ephemeral port; `getAddress().getPort()` returns the actual port. Binding `127.0.0.1` prevents exposing the test server to the Internet.

`createContext` uses prefix path matching, **not automatic routing/authorization**. A context `"/secure"` can match other URIs sharing that prefix; if business logic allows only one exact path, the handler must check it. The HTTP exchange still provides `getRequestMethod`, `getRequestURI`, `getRequestHeaders`, `getRequestBody`, `sendResponseHeaders`, and `getResponseBody`.

`server.stop(0)` and `executor.shutdownNow()` in the fixture suit short tests; production requires graceful shutdown, timeouts, and a thread-pool capacity policy. HTTPS does not automatically enforce body size limits, header counts, or slow-upload protections.

## 8. SSLSession in HTTPS Handlers and Clients

`HttpsExchange` extends `HttpExchange`:

```java
HttpsExchange https = (HttpsExchange) exchange;
SSLSession session = https.getSSLSession();
String tlsProtocol = session.getProtocol();
String negotiatedCipher = session.getCipherSuite();
```

This snippet sits inside an HTTPS handler. `tlsProtocol` may be `TLSv1.3` or `TLSv1.2`—**not** the HTTP version. For an HTTPS response, the client's `HttpResponse.sslSession()` returns an `Optional<SSLSession>` for similar inspection.

### When the Server Has No Client Certificate

In one-way HTTPS, `getSSLSession().getPeerPrincipal()` on the server throws `SSLPeerUnverifiedException` because **the server did not request a client certificate**. That does not mean server-certificate verification failed on the client.

In mTLS, the server can extract the verified client `Principal` and **map it via an identity/role policy**. Never treat `CN=demo-client` as automatically granting admin rights or arbitrary account access.

## 9. Proper HTTPS Client: TrustManager and Hostname Verification

For a self-signed test server certificate, the client constructs an in-memory truststore containing **only that certificate**:

```java
KeyStore trust = KeyStore.getInstance("PKCS12");
trust.load(null, null);
trust.setCertificateEntry("trusted-demo-server", serverCertificate);
TrustManagerFactory tmf = TrustManagerFactory.getInstance(
        TrustManagerFactory.getDefaultAlgorithm());
tmf.init(trust);

SSLContext clientTls = SSLContext.getInstance("TLS");
clientTls.init(null, tmf.getTrustManagers(), new SecureRandom());

HttpClient client = HttpClient.newBuilder()
        .sslContext(clientTls)
        .connectTimeout(Duration.ofSeconds(3))
        .build();
```

This is a snippet needing `Certificate serverCertificate` from the fixture and imports. Never use a custom trust-all `X509TrustManager`. By default, `HttpClient` enforces HTTPS endpoint identity verification; the test certificate includes SAN IP `127.0.0.1`, matching URL `https://127.0.0.1`.

### Default Client Rejection Is the Expected Result

`HttpClient.newHttpClient()` uses default trust anchors. A newly generated self-signed test certificate **is not in the default truststore**, so the handshake normally fails. Never "fix" this by disabling certificate or hostname verification; supply a valid trust anchor instead.

### Trust Chain and Hostname Are Two Separate Checks

Even when `TrustManager` trusts the certificate, the URL hostname/IP must match the certificate's SAN. Never use `jdk.internal.httpclient.disableHostnameVerification` or `HttpsURLConnection.setDefaultHostnameVerifier` to bypass checks. For real domains, obtain certificates with valid domain SANs rather than reusing localhost demo certs.

## 10. Complete, Actually Executed Java 17+ Program

**File:** `HttpsServerTlsDemo.java`. First generate `server.p12` and `client.p12` with `keytool` as in section 4, and set `TLS_DEMO_PASSWORD`. The program launches two HTTPS servers (each bound to loopback only). Tests send requests with `java.net.http.HttpClient` rather than mocking TLS. One server requires no client cert, while the other enforces mTLS with a `TrustManager` trusting only the test client certificate. There is no trust-all manager or hostname bypass.

### 10.1. Source Code

```java
import com.sun.net.httpserver.Headers;
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpsConfigurator;
import com.sun.net.httpserver.HttpsExchange;
import com.sun.net.httpserver.HttpsParameters;
import com.sun.net.httpserver.HttpsServer;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.KeyStore;
import java.security.SecureRandom;
import java.security.cert.Certificate;
import java.time.Duration;
import java.util.Arrays;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.atomic.AtomicInteger;
import javax.net.ssl.KeyManagerFactory;
import javax.net.ssl.SSLContext;
import javax.net.ssl.SSLParameters;
import javax.net.ssl.SSLPeerUnverifiedException;
import javax.net.ssl.TrustManagerFactory;

public final class HttpsServerTlsDemo {
    private static final String TEXT = "Bảo mật TLS 🌏 & Java";

    private static KeyStore loadKeys(Path file, char[] password) throws Exception {
        KeyStore ks = KeyStore.getInstance("PKCS12");
        try (InputStream input = Files.newInputStream(file)) {
            ks.load(input, password);
        }
        return ks;
    }

    private static KeyManagerFactory keyManagers(KeyStore store, char[] password)
            throws Exception {
        KeyManagerFactory factory = KeyManagerFactory.getInstance(
                KeyManagerFactory.getDefaultAlgorithm());
        factory.init(store, password);
        return factory;
    }

    private static TrustManagerFactory trustThisCertificate(Certificate cert)
            throws Exception {
        KeyStore trust = KeyStore.getInstance("PKCS12");
        trust.load(null, null);
        trust.setCertificateEntry("trusted-demo-certificate", cert);
        TrustManagerFactory factory = TrustManagerFactory.getInstance(
                TrustManagerFactory.getDefaultAlgorithm());
        factory.init(trust);
        return factory;
    }

    private static SSLContext serverContext(KeyStore identity, char[] password,
                                             Certificate clientCertificate)
            throws Exception {
        KeyManagerFactory kmf = keyManagers(identity, password);
        SSLContext context = SSLContext.getInstance("TLS");
        if (clientCertificate == null) {
            context.init(kmf.getKeyManagers(), null, new SecureRandom());
        } else {
            TrustManagerFactory tmf = trustThisCertificate(clientCertificate);
            context.init(kmf.getKeyManagers(), tmf.getTrustManagers(),
                    new SecureRandom());
        }
        return context;
    }

    private static SSLContext clientContext(Certificate serverCertificate,
                                             KeyStore clientIdentity,
                                             char[] password) throws Exception {
        TrustManagerFactory tmf = trustThisCertificate(serverCertificate);
        KeyManagerFactory kmf = clientIdentity == null ? null
                : keyManagers(clientIdentity, password);
        SSLContext context = SSLContext.getInstance("TLS");
        context.init(kmf == null ? null : kmf.getKeyManagers(),
                tmf.getTrustManagers(), new SecureRandom());
        return context;
    }

    private static void respond(HttpExchange exchange, String text)
            throws IOException {
        byte[] body = text.getBytes(StandardCharsets.UTF_8);
        Headers headers = exchange.getResponseHeaders();
        headers.set("Content-Type", "text/plain; charset=UTF-8");
        exchange.sendResponseHeaders(200, body.length);
        try (OutputStream output = exchange.getResponseBody()) {
            output.write(body);
        }
    }

    private static final class ServerFixture {
        final HttpsServer server;
        final ExecutorService executor;
        final AtomicInteger configured = new AtomicInteger();
        final SSLContext context;

        ServerFixture(SSLContext context, boolean needClientCertificate)
                throws IOException {
            this.context = context;
            server = HttpsServer.create(new InetSocketAddress(
                    InetAddress.getByName("127.0.0.1"), 0), 0);
            executor = Executors.newFixedThreadPool(3);
            server.setHttpsConfigurator(new HttpsConfigurator(context) {
                @Override
                public void configure(HttpsParameters params) {
                    SSLParameters ssl = getSSLContext().getDefaultSSLParameters();
                    ssl.setProtocols(new String[] {"TLSv1.3", "TLSv1.2"});
                    ssl.setNeedClientAuth(needClientCertificate);
                    params.setSSLParameters(ssl);
                    configured.incrementAndGet();
                }
            });
            server.createContext("/secure", exchange -> {
                try (exchange) {
                    if (!"POST".equals(exchange.getRequestMethod())) {
                        exchange.getResponseHeaders().set("Allow", "POST");
                        byte[] response = "Method Not Allowed".getBytes(
                                StandardCharsets.UTF_8);
                        exchange.sendResponseHeaders(405, response.length);
                        try (OutputStream out = exchange.getResponseBody()) {
                            out.write(response);
                        }
                        return;
                    }
                    HttpsExchange https = (HttpsExchange) exchange;
                    String peer = "none";
                    try {
                        peer = https.getSSLSession().getPeerPrincipal().getName();
                    } catch (SSLPeerUnverifiedException expected) {
                        // One-way TLS intentionally does not identify the caller.
                    }
                    String text;
                    try (InputStream in = exchange.getRequestBody()) {
                        text = new String(in.readNBytes(1024),
                                StandardCharsets.UTF_8);
                    }
                    String reply = "method=" + exchange.getRequestMethod()
                            + "\npath=" + exchange.getRequestURI().getPath()
                            + "\nquery=" + exchange.getRequestURI().getRawQuery()
                            + "\ntrace=" + exchange.getRequestHeaders()
                                    .getFirst("X-Trace")
                            + "\nserverProtocol=" + https.getSSLSession().getProtocol()
                            + "\nclientPrincipal=" + peer
                            + "\nbody=" + text;
                    respond(exchange, reply);
                }
            });
            server.setExecutor(executor);
            server.start();
        }

        int port() {
            return server.getAddress().getPort();
        }

        void close() {
            server.stop(0);
            executor.shutdownNow();
        }
    }

    private static HttpClient client(SSLContext context) {
        return HttpClient.newBuilder()
                .sslContext(context)
                .connectTimeout(Duration.ofSeconds(3))
                .build();
    }

    private static HttpRequest request(int port) {
        return HttpRequest.newBuilder(
                        URI.create("https://127.0.0.1:" + port
                                + "/secure?name=Java%20TLS"))
                .timeout(Duration.ofSeconds(6))
                .header("Content-Type", "text/plain; charset=UTF-8")
                .header("X-Trace", "demo")
                .POST(HttpRequest.BodyPublishers.ofString(
                        TEXT, StandardCharsets.UTF_8))
                .build();
    }

    private static HttpResponse<String> send(HttpClient client, HttpRequest req)
            throws Exception {
        return client.send(req, HttpResponse.BodyHandlers.ofString(
                StandardCharsets.UTF_8));
    }

    private static boolean modernProtocol(String s) {
        return "TLSv1.3".equals(s) || "TLSv1.2".equals(s);
    }

    private static void check(String name, boolean condition) {
        if (!condition) throw new AssertionError(name);
        System.out.println(name + "=true");
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 2) {
            throw new IllegalArgumentException(
                    "Usage: java HttpsServerTlsDemo server.p12 client.p12");
        }
        String secret = System.getenv("TLS_DEMO_PASSWORD");
        if (secret == null || secret.isEmpty()) {
            throw new IllegalStateException("Set test-only TLS_DEMO_PASSWORD");
        }
        char[] password = secret.toCharArray();
        try {
            KeyStore serverKeys = loadKeys(Path.of(args[0]), password);
            KeyStore clientKeys = loadKeys(Path.of(args[1]), password);
            Certificate serverCert = serverKeys.getCertificate("server");
            Certificate clientCert = clientKeys.getCertificate("client");
            check("pkcs12PrivateKeyAvailable",
                    serverKeys.isKeyEntry("server")
                    && clientKeys.isKeyEntry("client"));
            check("serverCertificateLoaded", serverCert != null);
            check("clientCertificateLoaded", clientCert != null);
            SSLContext oneWay = serverContext(serverKeys, password, null);
            SSLContext trustedClient = clientContext(serverCert, null, password);
            check("serverContextIsTls", "TLS".equals(oneWay.getProtocol()));
            check("clientContextIsTls", "TLS".equals(trustedClient.getProtocol()));

            ServerFixture server = new ServerFixture(oneWay, false);
            try {
                check("boundOnlyToLoopback",
                        server.server.getAddress().getAddress()
                                .isLoopbackAddress());
                check("ephemeralPortAssigned", server.port() > 0);
                check("httpsConfiguratorInstalled",
                        server.server.getHttpsConfigurator() != null);
                check("configuratorUsesExpectedContext",
                        server.server.getHttpsConfigurator()
                                .getSSLContext() == oneWay);
                HttpResponse<String> response =
                        send(client(trustedClient), request(server.port()));
                check("trustedHttpsStatus200", response.statusCode() == 200);
                check("httpsSslSessionPresent", response.sslSession().isPresent());
                check("negotiatedModernTlsProtocol", modernProtocol(
                        response.sslSession().orElseThrow().getProtocol()));
                check("cipherSuiteNegotiated", !response.sslSession()
                        .orElseThrow().getCipherSuite().isBlank());
                check("serverCertificatePrincipal",
                        response.sslSession().orElseThrow()
                        .getPeerPrincipal().getName().contains("CN=localhost"));
                check("methodRead", response.body().contains("method=POST\n"));
                check("pathRead", response.body().contains("path=/secure\n"));
                check("rawQueryRead",
                        response.body().contains("query=name=Java%20TLS\n"));
                check("headerRead",
                        response.body().contains("trace=demo\n"));
                check("utf8BodyRoundTrip",
                        response.body().contains("body=" + TEXT));
                check("serverSessionShowsModernTls",
                        response.body().contains("serverProtocol=TLSv1.3")
                        || response.body().contains("serverProtocol=TLSv1.2"));
                check("oneWayDoesNotAuthenticateClient",
                        response.body().contains("clientPrincipal=none\n"));
                check("configuratorCalled", server.configured.get() > 0);
                boolean defaultTrustRejected = false;
                try {
                    send(HttpClient.newHttpClient(), request(server.port()));
                } catch (IOException expected) {
                    defaultTrustRejected = true;
                }
                check("defaultTrustRejectsSelfSigned", defaultTrustRejected);

                HttpResponse<String> wrongMethod = send(client(trustedClient),
                        HttpRequest.newBuilder(URI.create(
                                "https://127.0.0.1:" + server.port()
                                        + "/secure")).GET().build());
                check("methodNotAllowed405", wrongMethod.statusCode() == 405);
                check("methodAllowHeader",
                        wrongMethod.headers().firstValue("Allow")
                                .orElse("").equals("POST"));
            } finally {
                server.close();
            }

            SSLContext mutual = serverContext(serverKeys, password, clientCert);
            SSLContext clientWithCertificate =
                    clientContext(serverCert, clientKeys, password);
            ServerFixture mtls = new ServerFixture(mutual, true);
            try {
                HttpResponse<String> authorized = send(
                        client(clientWithCertificate), request(mtls.port()));
                check("mutualTlsStatus200", authorized.statusCode() == 200);
                check("mutualTlsModernProtocol", modernProtocol(
                        authorized.sslSession().orElseThrow().getProtocol()));
                check("mutualTlsPeerVerified",
                        authorized.body().contains("clientPrincipal=CN=demo-client"));
                check("mutualTlsBodyRoundTrip",
                        authorized.body().contains("body=" + TEXT));
                check("mutualTlsConfiguratorCalled", mtls.configured.get() > 0);
                boolean noClientCertificateRejected = false;
                try {
                    send(client(trustedClient), request(mtls.port()));
                } catch (IOException expected) {
                    noClientCertificateRejected = true;
                }
                check("mutualTlsRequiresClientCertificate",
                        noClientCertificateRejected);
            } finally {
                mtls.close();
            }
        } finally {
            Arrays.fill(password, '\0');
        }
    }
}
```

### 10.2. Compiling and Running

```bash
javac --release 17 HttpsServerTlsDemo.java
java HttpsServerTlsDemo server.p12 client.p12
```

`TLS_DEMO_PASSWORD` must match the test password used when generating the PKCS12 files. `System.getenv` returns a Java `String` that cannot be wiped completely from memory; copying to `char[]` and calling `Arrays.fill` only limits one copy and **does not replace a production secret manager**. If using `module-info`, include `requires jdk.httpserver;` and `requires java.net.http;`.

### 10.3. Exact Executed Stdout (OpenJDK 24)

```text
pkcs12PrivateKeyAvailable=true
serverCertificateLoaded=true
clientCertificateLoaded=true
serverContextIsTls=true
clientContextIsTls=true
boundOnlyToLoopback=true
ephemeralPortAssigned=true
httpsConfiguratorInstalled=true
configuratorUsesExpectedContext=true
trustedHttpsStatus200=true
httpsSslSessionPresent=true
negotiatedModernTlsProtocol=true
cipherSuiteNegotiated=true
serverCertificatePrincipal=true
methodRead=true
pathRead=true
rawQueryRead=true
headerRead=true
utf8BodyRoundTrip=true
serverSessionShowsModernTls=true
oneWayDoesNotAuthenticateClient=true
configuratorCalled=true
defaultTrustRejectsSelfSigned=true
methodNotAllowed405=true
methodAllowHeader=true
mutualTlsStatus200=true
mutualTlsModernProtocol=true
mutualTlsPeerVerified=true
mutualTlsBodyRoundTrip=true
mutualTlsConfiguratorCalled=true
mutualTlsRequiresClientCertificate=true
```

**31/31 ASSERTIONS PASS.** `check` prints `name=true` only when the condition passes, otherwise throwing `AssertionError`. The program was compiled with `javac --release 17` and executed on Windows OpenJDK 24 with temporary keystores created via `keytool` and removed afterward. Random ports and cipher suite names are omitted so output is not environment-dependent.

### 10.4. Test Groups and What They Prove

| Test group | Assertions | What Is Proven |
| --- | --- | --- |
| Keystore | `pkcs12PrivateKeyAvailable`, `serverCertificateLoaded`, `clientCertificateLoaded` | `PrivateKeyEntry` and certificates loaded |
| SSLContext | `serverContextIsTls`, `clientContextIsTls` | Uses TLS context |
| Bind | `boundOnlyToLoopback`, `ephemeralPortAssigned` | Local bind, OS-assigned port |
| Configurator | `httpsConfiguratorInstalled`, `configuratorUsesExpectedContext`, `configuratorCalled` | `HttpsServer` uses right `SSLContext` and callback |
| HTTPS | `trustedHttpsStatus200`, `httpsSslSessionPresent` | Client trusting cert connects successfully |
| TLS details | `negotiatedModernTlsProtocol`, `cipherSuiteNegotiated`, `serverCertificatePrincipal` | Protocol 1.2/1.3, cipher, and server cert |
| HTTP over TLS | `methodRead`, `pathRead`, `rawQueryRead`, `headerRead`, `utf8BodyRoundTrip` | Handler reads request properly post-handshake |
| Server session | `serverSessionShowsModernTls`, `oneWayDoesNotAuthenticateClient` | TLS version and no client cert in one-way mode |
| Trust fail | `defaultTrustRejectsSelfSigned` | Default client rejects test self-signed cert |
| HTTP status | `methodNotAllowed405`, `methodAllowHeader` | TLS succeeds but wrong-method GET returns 405+Allow |
| Mutual TLS | `mutualTlsStatus200`, `mutualTlsModernProtocol`, `mutualTlsPeerVerified`, `mutualTlsBodyRoundTrip`, `mutualTlsConfiguratorCalled` | Client cert trusted by server, HTTPS request succeeds |
| Client cert required | `mutualTlsRequiresClientCertificate` | mTLS rejects clients without a certificate |

**Limitations:** Tests demonstrate behavior on this JDK 24/provider fixture, not a production security audit. They do not test public CAs, CRL/OCSP, OCSP stapling, cert rotation, HTTP/2, TLS termination, load testing, certificate expiration, TLS fallback, or a real authZ system. The program uses `in.readNBytes(1024)` for a small payload and **must not be treated as a complete implementation for rejecting oversized bodies**; production must count bytes, return 413, and enforce timeouts and backpressure.

## 11. TLS Errors Differ from HTTP Statuses

The TLS handshake must succeed before an HTTP handler sends any response. If the server cert is untrusted, SAN mismatches the URL, ciphers/protocols do not overlap, or mTLS lacks a client identity, the client gets an `SSLHandshakeException`/`IOException`; there is **usually no HTTP 401/403**.

| Error/Symptom | Layer | Resolution |
| --- | --- | --- |
| `PKIX path building failed` | TLS trust chain | Trust the proper CA/cert chain; never trust-all |
| `No subject alternative names matching ...` | Endpoint identity | Fix URL/SAN; do not disable hostname verification |
| `handshake_failure` | TLS | Check cert, supported ciphers/protocols, `clientAuth` |
| `certificate_required` | mTLS | Client needs `KeyManagers`/client cert; server needs trust |
| `401 Unauthorized` | HTTP authentication | Check credentials/session/token |
| `403 Forbidden` | HTTP authorization | Check principal/roles/policy |
| `405 Method Not Allowed` | HTTP routing | Check method and `Allow` |
| `500 Internal Server Error` | App handler | Error handling/structured logs |

You can temporarily pass `-Djavax.net.debug=ssl:handshake` in a test environment for diagnostics, though JSSE logs can contain certificate metadata—never enable indiscriminately on production traffic. Never log private keys, passwords, bodies, or `Authorization` headers.

## 12. Production Deployment: Mandatory Considerations

- **Key/certificate issuance:** PKCS12 in the demo is self-signed. Production needs a PKI issuer, accurate SANs, proper EKU, expiry/revocation/renewal, and key rotation.
- **Key protection:** restrict file permissions, fetch keystore passwords from a secret manager, use an HSM when needed. Never keep private keys in source or public artifacts.
- **TLS policy:** TLS 1.2/1.3, cipher suites per security policy and provider; never re-enable weak algorithms blocked by `jdk.tls.disabledAlgorithms`.
- **Proper trust:** Clients use `TrustManager` with valid trust anchors and endpoint hostname checks; mTLS servers use a proper client CA / client identity allowlist.
- **Authorization:** mTLS certificates authenticate the peer only; they do not replace business authorization.
- **Resource limits:** body bytes, request duration, idle/timeouts, slow TLS handshakes, thread pools, max connections. TLS does not prevent HTTP-layer DoS.
- **Routing:** `createContext` prefix matching does not perform authZ or path security.
- **Certificate reload:** `SSLContext` is initialized from key material. Do not assume editing a `.p12` file on disk updates active TLS sessions automatically; build a tested reload/restart/edge-rotation strategy.
- **Reverse proxy:** if TLS terminates before the backend, protect the proxy-to-app hop as well and enforce trusted proxy headers.
- **Logging:** log only appropriate protocol/cipher/status/correlation IDs; never log secrets or full payloads.
- **Shutdown:** graceful `server.stop` and executor shutdown aligned with request latencies, rather than test-only `stop(0)` for every workload.
- **Runtime:** `jdk.httpserver` is a lightweight JDK-specific module and does not provide OAuth/OIDC, WAF, an HTTP/2 server stack, certificate automation, rate limits, or full monitoring out of the box.

## 13. Troubleshooting

| Issue | Possible Cause | Fix |
| --- | --- | --- |
| `HttpsServer` starts but HTTPS fails | Missing `HttpsConfigurator` or `SSLContext` lacks identity | Attach configurator and `KeyManager` |
| Server has public certificate only | Missing private key | PKCS12 `PrivateKeyEntry` |
| `TrustManager` used instead of `KeyManager` | Wrong role | `KM` for identity, `TM` for trust |
| Client rejects self-signed server cert | Cert not in trusted roots | Pin exact test cert; do not bypass |
| Client trusts cert but SAN mismatches | Hostname mismatch | Issue cert with valid SAN |
| mTLS missing client cert | Client lacks keypair | Client `KeyManagerFactory` + PKCS12 |
| Server rejects client cert | Server `TrustManager` lacks anchor | Update trusted client CA/cert |
| Calling `HttpsParameters.setNeedClientAuth` | Deprecated setter | `SSLParameters.setNeedClientAuth` |
| Using TLSv1.0/TLSv1.1 | Weak protocols disabled | TLS 1.2/1.3 |
| Cipher suites do not intersect | Hardcoded/unsupported algorithm policy | Use tested JSSE defaults/allowlist |
| Cipher suite varies across JDKs | Normal negotiation | Do not hardcode suite names in tests |
| `SSLSession.getProtocol` mistaken for HTTP | Protocol confusion | Read TLS and HTTP metadata separately |
| `configure` count differs from request count | Connection reuse | Track request metrics in `HttpHandler` |
| HTTPS works yet API returns unauthorized | TLS ≠ HTTP auth | Separate AuthN/AuthZ |
| Large bodies stall server | Missing limits | Request bytes/quotas/timeouts |
| Replaced PKCS12 file without cert changing | `SSLContext` not reloaded | Implement rotation lifecycle |
| Proxy claims HTTPS while backend is plaintext | Edge TLS termination | Encrypt and trust every hop |
| Example API exposed to whole Internet | Wrong bind interface | Loopback or gateway/ACL |
| Executor not stopped | Thread leak | Shut down per lifecycle |

## 14. Practice Exercises

**Exercise 1 — SAN:** Run `keytool -list -v -keystore server.p12 -storetype PKCS12` to inspect the SAN. Why does URL `https://127.0.0.1` require an IP SAN?

**Exercise 2 — Untrusted:** Create a client truststore containing only a different test cert. The connection must be rejected. Never fix it with trust-all.

**Exercise 3 — TLS 1.3 only:** Where supported by runtime/client, set `ssl.setProtocols(new String[] {"TLSv1.3"})` in the test and observe `SSLSession.getProtocol`. Never enable weak TLS for exercises.

**Exercise 4 — Want vs. need:** In the fixture, try `setWantClientAuth(true)` with a client without a cert; observe how it differs from `setNeedClientAuth(true)`.

**Exercise 5 — Authentication vs. authorization:** Use the mTLS certificate principal to map an identity, then apply an API resource allowlist. Never treat `CN=demo-client` itself as a role.

**Exercise 6 — Unicode body:** Send a Vietnamese payload with emoji via `HttpClient`; verify the body after the HTTPS round-trip.

**Exercise 7 — Bounded body:** Replace `readNBytes(1024)` in the demo with `MAX+1` and return 413 when `MAX` is exceeded; test 4095, 4096, and 4097 bytes and add timeouts.

**Exercise 8 — Key rotation:** Generate a second server cert with a valid SAN, rehearse updating the truststore/`SSLContext`, and compare old vs. new clients.

**Exercise 9 — HTTP vs. TLS error:** Send a GET to `/secure` after a successful TLS handshake (405), then test a client not trusting the server cert (TLS failure with no HTTP status).

**Exercise 10 — Edge TLS:** Diagram client→gateway→backend, identifying which hops are encrypted, where bytes are decrypted, and where client/service identity is needed.

## 15. Review Questions

**1. Which module does `HttpsServer` belong to?** `jdk.httpserver`.

**2. Does `SSLContext.getInstance("TLS")` already contain the server's private key?** No, it must be initialized via `init` with proper `KeyManagers`.

**3. Why never put the private key in the client's truststore?** The client only needs to trust the certificate/CA, never possess the server's private key.

**4. What is `KeyManagerFactory` used for?** Providing identity key/certificate material for a TLS endpoint.

**5. What is `TrustManagerFactory` used for?** Verifying the peer's certificate against trust anchors.

**6. Is PKCS12 still current?** Yes, it is the standard keystore type supported in Java SE 26.

**7. What is the right API to configure `HttpsServer` TLS parameters?** Inside `HttpsConfigurator.configure`, construct `SSLParameters` and call `HttpsParameters.setSSLParameters`.

**8. Why avoid calling `HttpsParameters.setProtocols`?** Deprecated since JDK 23; use `SSLParameters.setProtocols`.

**9. Are TLSv1.2 and TLSv1.3 supported by Java SE 26?** Yes, per the `SSLContext` Javadoc.

**10. Why does SAN matter?** The hostname/IP in the URL must match the names inside the certificate.

**11. Is trust-all the right way to handle self-signed tests?** No. Pin the specific test cert in the truststore.

**12. Does a one-way server necessarily know the client certificate?** No; `getPeerPrincipal` can throw `SSLPeerUnverifiedException`.

**13. What does mTLS require beyond HTTPS?** Client identity `KeyManager` and server `TrustManager`, plus `setNeedClientAuth(true)`.

**14. Does `setWantClientAuth` mandate a client cert?** No.

**15. Do you usually get HTTP 401 when the TLS handshake fails?** Usually no; the handshake fails before the HTTP handler runs.

**16. Is `getSSLSession().getProtocol()` the HTTP version?** No, it is the TLS protocol.

**17. Does HTTPS automatically block oversized bodies?** No; body/connection/time/resource limits are still required.

**18. Does a valid mTLS certificate replace authorization?** No; map the principal and enforce permissions.

**19. Does replacing `server.p12` on disk auto-reload `SSLContext`?** Do not assume so; an explicit rotation plan is needed.

**20. Does 31/31 passing tests prove production safety?** No; the lesson only verifies the tested scenarios.

## Current Official Documentation

- [Oracle Java SE 26 — HttpsServer](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpsServer.html): TLS server requiring `HttpsConfigurator` and lifecycle APIs.
- [Oracle Java SE 26 — HttpsConfigurator](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpsConfigurator.html): per-connection configuration and `SSLParameters`.
- [Oracle Java SE 24 — HttpsParameters](https://docs.oracle.com/en/java/javase/24/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpsParameters.html): methods deprecated since JDK 23.
- [Oracle Java SE 26 — SSLContext](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/javax/net/ssl/SSLContext.html): initializing key/trust managers, TLS 1.2/1.3.
- [Oracle Java SE 26 — SSLParameters](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/javax/net/ssl/SSLParameters.html): protocols, ciphers, client-auth.
- [Oracle Java SE 26 — HttpsExchange](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpsExchange.html): server-side `SSLSession`.
- [Oracle Java SE 26 — SSLSession](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/javax/net/ssl/SSLSession.html): negotiated protocol/cipher, peer principal.
- [Oracle Java SE 26 — KeyStore](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/security/KeyStore.html): PKCS12/`PrivateKeyEntry`.
- [Oracle Java SE 26 — KeyManagerFactory](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/javax/net/ssl/KeyManagerFactory.html): TLS identity.
- [Oracle Java SE 26 — TrustManagerFactory](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/javax/net/ssl/TrustManagerFactory.html): TLS trust.
- [Oracle Java SE 26 — JSSE Reference Guide](https://docs.oracle.com/en/java/javase/26/security/java-secure-socket-extension-jsse-reference-guide.html): TLS/hostname/certificate security.
- [Oracle Java SE 26 — Security Properties File](https://docs.oracle.com/en/java/javase/26/security/security-properties-file.html): TLS `disabledAlgorithms`.
- [Oracle Java SE 26 — HttpClient](https://docs.oracle.com/en/java/javase/26/docs/api/java.net.http/java/net/http/HttpClient.html): Java HTTPS client.
- [Oracle Java SE 26 — HttpServer](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpServer.html): contexts, executor, stop.
- [Oracle Java SE 26 — keytool](https://docs.oracle.com/en/java/javase/26/docs/specs/man/keytool.html): X.509/PKCS12 test certificates.

**Takeaway:** `HttpsServer` requires **PKCS12 private key/cert → `KeyManagerFactory` → `SSLContext.init` → `HttpsConfigurator` → `SSLParameters`**. Clients must enforce **`TrustManager` + hostname/SAN verification**; mTLS additionally requires a **server `TrustManager` for client certs** and `SSLParameters.setNeedClientAuth(true)`. Never call deprecated setters directly on `HttpsParameters`, never use trust-all, and never skip hostname verification. TLS protects the transport rather than replacing HTTP authentication/authorization, body limits, or certificate lifecycles. The Java 17+ demo verified both one-way HTTPS and mTLS over loopback with **31/31 assertions PASS**.
