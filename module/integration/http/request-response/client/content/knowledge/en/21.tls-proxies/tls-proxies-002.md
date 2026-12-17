# Truststore, SSLContext, and Hostname Verification

In the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module, a reliable HTTP client must construct the right URI, method, headers, and body while authenticating the server, managing timeouts, retries, connection pools, and safely handling network failures. With HTTPS, "enabling TLS" is not enough: the client must **build a certificate chain to a trusted anchor** while also verifying that the certificate was genuinely issued for the **target hostname**.

This lesson belongs to the **TLS and Proxies** chapter and focuses on three frequently confused components:

- **Truststore:** the set of CA certificates/trust anchors the client accepts to verify a peer's certificate.
- **SSLContext:** the TLS runtime configuration combining trust managers, key managers, protocols, and security parameters.
- **Hostname verification:** checking whether the hostname in the URI matches the certificate's Subject Alternative Name (SAN).

This lesson uses Java 17+, JDK HttpClient, Apache HttpClient 5, Spring RestClient/WebClient, Reactor Netty, and OkHttp. APIs depend on the Spring/connector version; check your actual dependencies before applying.

> **Principle:** **A valid trust chain** and **matching hostname** are two independent checks. Adding a CA to a truststore does not make a certificate valid for every hostname. When using a custom SSLContext, keep default hostname verification or enable HTTPS endpoint identification; never use a trust-all manager or an always-true verifier to "fix" TLS errors.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain the TLS handshake and the role of server certificate validation in HTTPS.
2. Distinguish a truststore from a keystore and know when each is needed.
3. Understand trust anchors, certificate chains, intermediate CAs, root CAs, and PKIX path validation.
4. Explain why a trusted chain can still be rejected due to a hostname mismatch.
5. Inspect DNS/IP SANs, wildcard certificates, and SNI.
6. Create a PKCS12 truststore, load it via `KeyStore`, and initialize `TrustManagerFactory`/`SSLContext`.
7. Configure a dedicated `SSLContext` for JDK HttpClient, Apache HC5, Spring RestClient, WebClient/Reactor Netty, and OkHttp.
8. Distinguish TLS server authentication from mutual TLS (mTLS) client authentication.
9. Understand HTTP CONNECT proxies, HTTPS proxies, and TLS inspection/interception.
10. Diagnose `PKIX path building failed`, hostname mismatch, protocol/cipher mismatch, and HTTP 407.
11. Test trusted CA success, untrusted CA failure, and wrong-hostname failure using an HTTPS loopback server.
12. Plan CA/certificate rotation, observability, and credential protection.

## 2. HTTPS Verifies Two Different Things

When a client calls:

~~~text
https://orders.partner.example/v1/orders/A-42
~~~

TLS must verify that the peer at the other end of the connection has an identity matching `orders.partner.example` while protecting data in transit. For certificate-based server authentication, there are two questions:

1. **Is the certificate chain trusted?** Can a signature path be built from the server certificate through intermediate CAs to a trust anchor the client trusts?
2. **Does the certificate represent the right hostname?** Does a SAN in the certificate match the hostname or IP in the URI?

~~~mermaid
flowchart TD
    A["HTTPS URI: orders.partner.example"] --> B["Server sends certificate + chain"]
    B --> C["PKIX path validation"]
    C --> D{"Chain to trust anchor?"}
    D -- "No" --> E["TLS handshake fails: untrusted/expired/invalid chain"]
    D -- "Yes" --> F["Hostname verification: SAN matches URI?"]
    F --> G{"Valid DNS/IP SAN?"}
    G -- "No" --> H["TLS handshake fails: hostname mismatch"]
    G -- "Yes" --> I["TLS handshake completes"]
    I --> J["HTTP request/response over TLS channel"]
~~~

**The two checks do not substitute for one another.** If you import the certificate for `api-a.example` into the truststore, the client must still reject calling `api-b.example` with a certificate issued only for `api-a.example`. A truststore is not a hostname allowlist bypass.

### 2.1. What Is a Trust Chain?

A server certificate is normally signed by a CA. Typical structure:

~~~text
orders.partner.example (leaf/server certificate)
             |
             | signed by
             v
Partner Issuing CA (intermediate certificate)
             |
             | signed by
             v
Partner Root CA (trust anchor)
~~~

- **Leaf/server certificate:** the certificate the server presents for the API hostname.
- **Intermediate CA:** an intermediary CA that signs leaf or other CA certificates.
- **Root CA/trust anchor:** the trust point configured in the client or trusted by trust policy.

The server generally must send the leaf and required intermediates in the TLS handshake. The client typically already holds the root CA in its truststore. If the server omits an intermediate, the client may fail to build the path even when the root CA is trusted. The right fix is usually configuring the server to send the proper full chain, not blindly importing every leaf certificate into every client.

### 2.2. What Does PKIX Path Validation Check?

JSSE/`TrustManager` normally performs certificate path validation based on trust anchors and PKIX policy. Depending on configuration/provider, checks include:

- Certificate signatures and issuer/subject chaining.
- `NotBefore`/`NotAfter` validity windows.
- Basic Constraints: whether a CA certificate is permitted to sign other certificates.
- Key Usage / Extended Key Usage suitable for server authentication.
- Algorithm constraints and weak signatures disallowed by security policy.
- Path length constraints and other certificate constraints.
- Explicitly configured trust anchors.

**A certificate with a valid signature does not mean the client must trust it.** The truststore determines which trust anchors are allowed as roots for path validation.

### 2.3. Hostname Verification Checks SAN

Modern server certificates must include an appropriate Subject Alternative Name (SAN):

~~~text
Subject Alternative Name:
    DNS:orders.partner.example
    DNS:orders.internal.example
~~~

When the client calls `https://orders.partner.example`, hostname verification matches the DNS name in the URI against the DNS SANs. When calling by IP literal, the certificate requires a matching **IP SAN**; a DNS SAN containing the string `127.0.0.1` does not substitute for an IP SAN.

Do not rely on Common Name (CN) as the primary verification method. Modern clients must rely on SANs per the implementation's hostname verification rules.

### 2.4. Wildcard Certificates Have Limits

A certificate with SAN `DNS:*.partner.example` typically matches `orders.partner.example` or `payments.partner.example`, yet does not match `partner.example` nor `v1.orders.partner.example` under standard single-label wildcard rules. Never treat a wildcard as valid for subdomains at arbitrary depth.

### 2.5. SNI Does Not Replace Hostname Verification

**Server Name Indication (SNI)** allows the client to send the server name in the TLS handshake so the server selects the appropriate certificate/virtual host. **Hostname verification** checks whether the selected certificate is valid for the hostname the client intends to reach.

The server might return the right certificate thanks to SNI, yet that certificate could still be expired, have an untrusted chain, or have the wrong SAN. Conversely, if a client uses an IP literal instead of a hostname, SNI may not carry the expected DNS name and the server may return a default certificate.

## 3. Truststore, Keystore, and SSLContext Differ

| Component | Typical contents | What is it for? |
| --- | --- | --- |
| **Truststore** | Trusted CA certificates/trust anchors | Verifying the peer's certificate |
| **Keystore** | Private key + certificate chain | Presenting one's own identity |
| **TrustManagerFactory** | Creates TrustManagers from a truststore | Deciding whether a peer certificate is trusted |
| **KeyManagerFactory** | Creates KeyManagers from a keystore | Selecting the local endpoint's certificate/private key |
| **SSLContext** | TrustManagers, KeyManagers, secure random, and TLS provider state | Creating TLS engines/sockets |
| **SSLParameters** | Protocols, cipher suites, endpoint identification, and TLS parameters | Configuring a TLS connection/engine |

**Rule of thumb:**

- Truststore answers: "Which CAs/certificates do I trust when a peer presents its identity?"
- Keystore answers: "Which private key/certificate do I have to present my own identity?"
- SSLContext answers: "Which trust/key material and settings will the TLS engine use?"

### 3.1. Standard One-Way HTTPS

In most ordinary HTTPS calls:

- The client has a **truststore** containing the required public CA roots.
- The server has a **keystore** containing its private key and server certificate chain.
- The client verifies the server.
- The server does not require a client certificate.

A client does not need a private key merely to make ordinary HTTPS calls.

### 3.2. Mutual TLS (mTLS)

In mTLS, both sides verify certificates:

- The client uses its truststore to verify the server.
- The client uses its keystore to present the client certificate/private key.
- The server uses its own truststore to verify the client certificate.

~~~mermaid
sequenceDiagram
    participant C as HTTP Client
    participant S as HTTPS Server
    C->>S: ClientHello + SNI
    S-->>C: Server certificate chain
    Note over C: Client TrustManager + hostname verification
    C->>S: Client certificate (if requested by server)
    Note over S: Server TrustManager verifies client cert
    S-->>C: TLS handshake completes
    C->>S: HTTP request
    S-->>C: HTTP response
~~~

**Do not confuse mTLS with Bearer tokens:** mTLS proves possession of a private key/certificate at the TLS layer; an OAuth access token carries authorization claims/rights at the application layer. A system can require both.

## 4. JDK Default Truststore vs. Custom Truststore

The JDK typically ships a default truststore `cacerts` in the Java runtime's security directory, e.g.:

~~~text
<JAVA_HOME>/lib/security/cacerts
~~~

JSSE uses the default trust configuration when creating the default `SSLContext`, depending on runtime/system properties and how the application initializes the client. Modifying the production JDK's `cacerts` file directly as a default deployment practice is discouraged because:

- JDK upgrades can overwrite the truststore.
- Multiple applications sharing the runtime can be affected unintentionally.
- It becomes hard to audit which CAs were added or removed.
- Writing into the runtime image makes deployments less reproducible.

For a partner's private CA, prefer creating a **dedicated truststore for the application/dependency** managed in your deployment pipeline, or using per-HTTP-client trust configurations.

### 4.1. A Private-CA-Only Truststore Can Break Public CA Trust

Suppose an application calls two APIs:

- `https://orders.partner.example` signed by a private Partner CA.
- `https://oauth.example.com` signed by a public CA in the JDK default truststore.

If you build a custom truststore containing only the Partner CA and use it as the sole truststore, calls to the public token endpoint can fail because public CAs are no longer in that `SSLContext`'s trust anchors.

There are three options:

1. Create a **combined truststore** containing the needed public CAs and the approved private CA.
2. Use **separate SSLContexts per dependency**: the Orders client uses the private truststore, and the OAuth client uses default public trust.
3. Design an audited, tested composite trust manager if runtime trust policy merging is genuinely required.

Never assume a custom truststore automatically "appends" to the JDK default. With `TrustManagerFactory.init(customKeyStore)`, the custom store is the sole trust source for that `TrustManager`.

### 4.2. Prefer Trusting the CA Over Importing the Leaf Certificate

With a private PKI, typically import the root CA or an approved intermediate CA as the trust anchor. Directly importing the leaf certificate introduces unintended pinning behavior: when the server renews its certificate, the client breaks even though the hostname and CA chain remain valid.

Trusting an intermediate as a trust anchor is also an explicit security decision; scope, path constraints, and rotation must be managed. Never import a certificate simply because OpenSSL reported an error; first determine the true chain and issuer.

### 4.3. Creating a PKCS12 Truststore

Example importing a fingerprint-verified CA certificate:

~~~bash
keytool -importcert \
  -alias partner-root-ca \
  -file partner-root-ca.pem \
  -keystore partner-truststore.p12 \
  -storetype PKCS12
~~~

`keytool` prompts for a password and trust confirmation. Only accept a certificate after verifying its fingerprint with the CA/operator through a trusted out-of-band channel. Never accept a certificate merely because it arrived in an email or was downloaded from the very host experiencing TLS errors.

List contents:

~~~bash
keytool -list -v \
  -keystore partner-truststore.p12 \
  -storetype PKCS12
~~~

Inspect a certificate file:

~~~bash
keytool -printcert -file partner-root-ca.pem
~~~

Passwords should not be passed directly on the command line like `-storepass ...` where they enter shell history or process lists. Use interactive prompts or appropriate secret injection mechanisms.

### 4.4. Creating a Combined Truststore

If both public roots and the private Partner CA are needed, copy an approved truststore and add the private CA to that copy. Never mutate runtime `cacerts` directly on every pod. Build/deployment should verify:

- Source JDK/runtime version of the public trust anchors.
- Approved private CA fingerprint.
- Clear, non-conflicting aliases.
- Accurate store type (`PKCS12`/`JKS`) declaration.
- Managed truststore checksum/version.
- Rotation with overlap and rollback capability.

## 5. Creating an SSLContext from a Truststore in Java

`SSLContext` is the key object for configuring TLS on an HTTP client. The following code builds a `TrustManager` from a PKCS12 truststore and initializes an `SSLContext` with only that trust material.

### 5.1. Loading a Truststore and Creating a TrustManagerFactory

~~~java
import javax.net.ssl.SSLContext;
import javax.net.ssl.TrustManagerFactory;
import javax.net.ssl.X509TrustManager;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.KeyStore;
import java.security.SecureRandom;
import java.util.Arrays;

public record ClientTls(
        SSLContext sslContext,
        TrustManagerFactory trustManagerFactory,
        X509TrustManager x509TrustManager) {

    public static ClientTls fromPkcs12(
            Path trustStorePath,
            char[] trustStorePassword) throws Exception {

        KeyStore trustStore = KeyStore.getInstance("PKCS12");
        try (InputStream in = Files.newInputStream(trustStorePath)) {
            trustStore.load(in, trustStorePassword);
        }

        TrustManagerFactory tmf = TrustManagerFactory.getInstance(
                TrustManagerFactory.getDefaultAlgorithm());
        tmf.init(trustStore);

        X509TrustManager x509 = Arrays.stream(tmf.getTrustManagers())
                .filter(X509TrustManager.class::isInstance)
                .map(X509TrustManager.class::cast)
                .findFirst()
                .orElseThrow(() ->
                        new IllegalStateException(
                                "No X509TrustManager from truststore"));

        SSLContext context = SSLContext.getInstance("TLS");
        context.init(null, tmf.getTrustManagers(), new SecureRandom());

        return new ClientTls(context, tmf, x509);
    }
}
~~~

**Explanation:**

- `KeyStore.getInstance("PKCS12")` opens the matching store type.
- `KeyStore.load(...)` reads the trust material; the password is a `char[]`, avoiding `String` conversion where possible.
- `TrustManagerFactory` creates TrustManagers using the JSSE provider's default algorithm.
- `SSLContext.getInstance("TLS")` creates a context supporting TLS protocols permitted by provider/security policy.
- `context.init(null, trustManagers, ...)` configures no client private key; this is one-way HTTPS server authentication.
- `X509TrustManager` is retained for APIs like OkHttp that require passing the trust manager alongside the socket factory.
- `TrustManagerFactory` is retained for configuring Netty `SslContext` when supported by the connector.

In real applications, ensure the truststore file is readable only by the service identity and fetch passwords from a secret manager/config injection. After loading, the caller may clear the password array per ownership policy, but avoid mutating a shared array while another thread is loading the store.

### 5.2. Truststore Path Is Trusted Configuration

Never accept a truststore path from query parameters, HTTP headers, or user requests. A wrong path or tampered file alters the entire client's trust boundary. Practices:

- Place the file in a deployment mount/read-only location.
- Verify file owner/permissions.
- Check checksum/secret version at startup.
- Fail startup if the truststore cannot be loaded.
- Never silently fall back to trust-all or default if a custom truststore is broken.

### 5.3. Configuring SSLParameters

`SSLParameters` can set TLS protocols and HTTPS endpoint identification:

~~~java
import javax.net.ssl.SSLParameters;

SSLParameters sslParameters = new SSLParameters();
sslParameters.setProtocols(new String[] {
        "TLSv1.3",
        "TLSv1.2"
});
sslParameters.setEndpointIdentificationAlgorithm("HTTPS");
~~~

HTTPS endpoint identification enforces hostname checking according to HTTPS rules. Never clear the endpoint identification algorithm or write an "always true" verifier. The example TLS protocols must be supported by both the JDK/provider and the server; prefer security defaults unless specific compatibility is required.

## 6. JDK HttpClient with Custom SSLContext

JDK `java.net.http.HttpClient` allows attaching `SSLContext` and `SSLParameters`:

~~~java
import java.net.http.HttpClient;
import java.time.Duration;
import javax.net.ssl.SSLParameters;
import java.nio.file.Path;

ClientTls tls = ClientTls.fromPkcs12(
        Path.of("/run/secrets/partner-truststore.p12"),
        trustStorePassword);

SSLParameters parameters = new SSLParameters();
parameters.setProtocols(new String[] {"TLSv1.3", "TLSv1.2"});
parameters.setEndpointIdentificationAlgorithm("HTTPS");

HttpClient ordersHttp = HttpClient.newBuilder()
        .sslContext(tls.sslContext())
        .sslParameters(parameters)
        .connectTimeout(Duration.ofSeconds(2))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();
~~~

Calling the endpoint:

~~~java
import java.net.URI;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

HttpRequest request = HttpRequest.newBuilder(
        URI.create("https://orders.partner.example/v1/orders/A-42"))
        .timeout(Duration.ofSeconds(3))
        .header("Accept", "application/json")
        .GET()
        .build();

HttpResponse<String> response = ordersHttp.send(
        request, HttpResponse.BodyHandlers.ofString());
~~~

**Key points:**

- `connectTimeout` limits establishing a new connection; it does not replace response timeout or total business deadline.
- `HttpRequest.timeout` bounds a single request; it does not automatically span multiple retries.
- `followRedirects(NEVER)` prevents forwarding requests/credentials to unintended destinations; if redirects are needed, handle allowlists and auth forwarding deliberately.
- `sslContext` holds this client's trust policy; other clients can use different `SSLContext`s.
- Hostname verification must stay enabled; never treat a custom truststore as a reason to disable name checks.

### 6.1. Default SSLContext and System Properties

JSSE supports system properties like `javax.net.ssl.trustStore`, `javax.net.ssl.trustStoreType`, and `javax.net.ssl.trustStorePassword` to configure process-wide default trust material. Setting these properties can affect **multiple TLS clients** sharing the default `SSLContext`.

That is useful for apps with a global trust policy, yet dangerous when only one downstream requires a private CA. Using a dedicated custom `SSLContext` scopes the trust policy cleanly and reduces cross-impact.

Never put real passwords on the command line or in startup logs. Also do not assume changing a system property at runtime updates an already-initialized `SSLContext` or client; create a new context/client under a managed lifecycle if trust material changes.

## 7. Apache HttpClient 5 and Spring RestClient

Apache HttpClient 5 classic can use `SSLConnectionSocketFactory` with a custom `SSLContext`, the default hostname verifier, and a pooling connection manager.

### 7.1. Configuring Apache HC5

~~~java
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManager;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManagerBuilder;
import org.apache.hc.client5.http.ssl.DefaultHostnameVerifier;
import org.apache.hc.client5.http.ssl.SSLConnectionSocketFactory;
import org.apache.hc.client5.http.ssl.SSLConnectionSocketFactoryBuilder;
import org.apache.hc.core5.ssl.TLS;

SSLConnectionSocketFactory sslSocketFactory =
        SSLConnectionSocketFactoryBuilder.create()
                .setSslContext(tls.sslContext())
                .setHostnameVerifier(new DefaultHostnameVerifier())
                .setTlsVersions(TLS.V_1_3, TLS.V_1_2)
                .build();

PoolingHttpClientConnectionManager manager =
        PoolingHttpClientConnectionManagerBuilder.create()
                .setSSLSocketFactory(sslSocketFactory)
                .setMaxConnTotal(40)
                .setMaxConnPerRoute(12)
                .build();

CloseableHttpClient apache = HttpClients.custom()
        .setConnectionManager(manager)
        .disableAutomaticRetries()
        .disableRedirectHandling()
        .build();
~~~

These classes belong to Apache HttpClient 5 classic; specific APIs may be deprecated or change across newer minor releases. Check your actual dependency version. `DefaultHostnameVerifier` preserves standard hostname verification; never replace it with a verifier returning true.

**The connection manager is a shared resource** for the HTTP client across the application lifecycle. Never create a new manager/client per request. Close the client/manager with the Spring context lifecycle on shutdown.

### 7.2. Using the Apache Client in Spring RestClient

~~~java
import org.springframework.http.client.HttpComponentsClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

RestClient ordersRestClient = RestClient.builder()
        .baseUrl("https://orders.partner.example")
        .requestFactory(
                new HttpComponentsClientHttpRequestFactory(apache))
        .build();
~~~

`RestClient` uses the TLS-configured Apache HTTP engine. Spring does not alter the truststore or hostname verifier inside the Apache client; the trust policy lives in the `SSLContext`/socket factory you pass in.

### 7.3. Pools and Timeouts Remain Separate Responsibilities

A TLS context handles trust and handshakes—it does **not** configure timeouts or concurrency budgets. Configure separately:

- Connection request/pool acquire timeout.
- TCP connect timeout.
- Response/read timeout.
- Connection TTL/idle eviction.
- Total business deadline and retry budget.
- Max total/per-route connections.
- In-flight bulkhead per logical upstream.

Never confuse `connectionRequestTimeout` with certificate validation or TLS handshake timeout. A pool acquire timeout can happen **before the TLS handshake even begins**.

## 8. Spring WebClient and Reactor Netty

With `WebClient` backed by Reactor Netty, the TLS engine is typically Netty `SslContext`, built from trust managers or certificate chains. If the truststore was loaded via JSSE `TrustManagerFactory`, Netty can use that factory directly.

### 8.1. Creating Netty SslContext from TrustManagerFactory

~~~java
import io.netty.handler.ssl.SslContext;
import io.netty.handler.ssl.SslContextBuilder;
import reactor.netty.http.client.HttpClient;
import reactor.netty.resources.ConnectionProvider;

import java.time.Duration;

SslContext nettySslContext = SslContextBuilder.forClient()
        .trustManager(tls.trustManagerFactory())
        .protocols("TLSv1.3", "TLSv1.2")
        .build();

ConnectionProvider provider = ConnectionProvider.builder("orders")
        .maxConnections(20)
        .pendingAcquireMaxCount(40)
        .pendingAcquireTimeout(Duration.ofMillis(500))
        .build();

HttpClient reactorHttp = HttpClient.create(provider)
        .secure(ssl -> ssl.sslContext(nettySslContext))
        .responseTimeout(Duration.ofSeconds(3));
~~~

`ConnectionProvider` bounds connection resources and pending acquisitions per Reactor Netty provider/pool semantics; it does **not** replace a global in-flight bulkhead.

Reactor Netty `HttpClient` enables hostname verification under the connector's HTTPS behavior in modern releases. Keep default hostname verification; never install a custom handler/verifier disabling it. Because behavior can vary by version and SSL provider, **write an integration test with a certificate whose SAN mismatches the hostname** to prove the connector checks properly.

### 8.2. Attaching to WebClient

~~~java
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;

WebClient ordersWebClient = WebClient.builder()
        .baseUrl("https://orders.partner.example")
        .clientConnector(new ReactorClientHttpConnector(reactorHttp))
        .build();
~~~

This is a dedicated `WebClient` for Orders. Do not share a `WebClient` carrying a Bearer token or custom trust policy with arbitrary URLs without a destination allowlist. When a service calls multiple systems with different CAs or audiences, create clearly scoped clients/connectors.

### 8.3. Proxy on Reactor Netty

~~~java
HttpClient proxiedHttp = HttpClient.create(provider)
        .proxy(spec -> spec
                .type(reactor.netty.transport.ProxyProvider.Proxy.HTTP)
                .host("proxy.internal.example")
                .port(8080))
        .secure(ssl -> ssl.sslContext(nettySslContext));
~~~

This is an HTTP proxy example without credentials. If the proxy requires authentication, use protected credential configuration per the appropriate API/version; never write usernames/passwords into source code or logs. Bypass rules must be controlled so they do not inadvertently defeat egress security policy.

## 9. OkHttp and Custom Trust Manager

OkHttp requires both an `SSLSocketFactory` **and** its matching `X509TrustManager` when using custom trust material:

~~~java
import okhttp3.OkHttpClient;
import java.time.Duration;

OkHttpClient ordersOkHttp = new OkHttpClient.Builder()
        .sslSocketFactory(
                tls.sslContext().getSocketFactory(),
                tls.x509TrustManager())
        .connectTimeout(Duration.ofSeconds(2))
        .readTimeout(Duration.ofSeconds(3))
        .callTimeout(Duration.ofSeconds(5))
        .build();
~~~

Do not set a custom `hostnameVerifier` without a security-reviewed requirement. OkHttp ships a default hostname verifier; a custom truststore is never a license to skip hostname verification.

### 9.1. ConnectionPool Is Not a Truststore

OkHttp's `ConnectionPool` manages connection reuse and idle retention. It does not decide which CAs are trusted. Likewise, TLS `SSLContext` does not cap concurrent calls. TLS config, pooling, `Dispatcher`, and in-flight gates are orthogonal dimensions.

### 9.2. One Client per Trust Boundary

If Orders and Payments use different CAs or different certificate pinning policies, create separate client instances. OkHttp's `newBuilder()` shares resources like the connection pool and dispatcher from the parent client; check explicitly which components must be isolated and which can be shared.

## 10. Mutual TLS: Adding a Client Certificate via Keystore

When a server requires mTLS, the client must present a certificate and proof-of-possession of the private key during the TLS handshake. A truststore is still needed to verify the **server**.

### 10.1. Loading a Keystore and Creating a KeyManagerFactory

~~~java
import javax.net.ssl.KeyManagerFactory;
import javax.net.ssl.SSLContext;
import javax.net.ssl.TrustManagerFactory;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.KeyStore;
import java.security.SecureRandom;

static SSLContext buildMtlsContext(
        Path clientKeyStorePath,
        char[] keyStorePassword,
        char[] privateKeyPassword,
        TrustManagerFactory serverTrustManagers) throws Exception {

    KeyStore clientKeys = KeyStore.getInstance("PKCS12");
    try (InputStream in = Files.newInputStream(clientKeyStorePath)) {
        clientKeys.load(in, keyStorePassword);
    }

    KeyManagerFactory kmf = KeyManagerFactory.getInstance(
            KeyManagerFactory.getDefaultAlgorithm());
    kmf.init(clientKeys, privateKeyPassword);

    SSLContext context = SSLContext.getInstance("TLS");
    context.init(
            kmf.getKeyManagers(),
            serverTrustManagers.getTrustManagers(),
            new SecureRandom());

    return context;
}
~~~

This snippet assumes `serverTrustManagers` was initialized from a truststore trusting the server's CA. The client keystore needs a `PrivateKeyEntry` with the private key and appropriate certificate chain; merely importing the client's public certificate into a truststore is insufficient to present identity.

### 10.2. Server Must Trust the Client Certificate

mTLS is two-sided:

- The client verifies the server via the client's truststore.
- The server verifies the client certificate via the server's truststore/policy.

A client can load its keystore correctly and still fail the handshake if the server does not trust the CA issuing the client cert, the cert lacks EKU `clientAuth`, the key is expired, or the server requires a different certificate.

### 10.3. mTLS and OAuth May Both Be Required

An API may require:

1. A TLS client certificate to authenticate the workload at the transport layer.
2. An OAuth Bearer access token to check scope/audience at the application layer.

When tokens are certificate-bound, the Resource Server also checks that the token is used by the matching key/certificate. Never treat a successful mTLS handshake as authorization to call every endpoint.

## 11. Proxies, CONNECT Tunnels, and TLS Inspection

A proxy alters the network path without automatically altering the trust model. Distinguish three scenarios:

1. **HTTP proxy for an HTTPS destination:** the client connects to the proxy and sends `CONNECT orders.partner.example:443`; once the tunnel is established, the normal TLS handshake takes place between client and origin through the tunnel.
2. **HTTPS proxy:** the client has a separate TLS connection to the proxy; inside it, a CONNECT tunnel and TLS to the origin may be created. These are two distinct TLS layers.
3. **TLS inspection/interception proxy:** the proxy terminates TLS from the client, inspects traffic, then opens another TLS connection to the origin. The client sees a certificate signed by an enterprise proxy CA instead of the original certificate.

~~~mermaid
flowchart TD
    A["Client"] --> P["Corporate HTTP Proxy"]
    P -->|CONNECT host:443| T["TLS tunnel"]
    T --> O["Origin server"]
    A -. "TLS handshake through tunnel" .-> O
    A2["Client"] --> I["TLS inspection proxy"]
    I -->|New TLS session| O2["Origin server"]
    A2 -. "TLS terminated at proxy" .-> I
~~~

### 11.1. Standard HTTP CONNECT Tunnel

With CONNECT, the proxy only forwards bytes through the tunnel. The TLS peer the client verifies remains the origin (unless interception occurs). The certificate chain and SAN must match the origin hostname.

Example JDK `HttpClient` using `ProxySelector`:

~~~java
import java.net.InetSocketAddress;
import java.net.ProxySelector;
import java.net.http.HttpClient;

HttpClient throughProxy = HttpClient.newBuilder()
        .proxy(ProxySelector.of(
                new InetSocketAddress("proxy.internal.example", 8080)))
        .sslContext(tls.sslContext())
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();
~~~

For HTTPS destinations, JDK `HttpClient` can use CONNECT over an HTTP proxy. Proxy authentication (`407`) is a separate layer from origin authentication (`401`). If the proxy requires credentials, configure a separate authenticator restricted to `RequestorType.PROXY` and never log credentials.

### 11.2. TLS Inspection Proxy

With TLS inspection, the proxy presents a substitute certificate for `orders.partner.example`, usually signed by an enterprise inspection CA. If allowed by organizational policy, the client must trust that CA in a managed truststore.

This means **the proxy becomes part of the trust boundary**: it can view data after TLS termination. Assess data classification, compliance, credential forwarding, and which endpoints must bypass inspection.

Never install an inspection CA into every JVM/client unthinkingly. If a client handles sensitive data or uses certificate pinning or end-to-end mTLS, TLS inspection may be inappropriate or break the trust contract.

### 11.3. Proxies Do Not Replace Hostname Verification

Even when trusting an enterprise proxy CA, the client must verify that the certificate issued by the proxy has a SAN matching the origin hostname. If the proxy returns a certificate for `proxy.internal.example` on a request to `orders.partner.example`, hostname verification must fail.

### 11.4. Proxy 407 Differs from Origin 401

- **407 Proxy Authentication Required:** the proxy requires authentication to the proxy.
- **401 Unauthorized:** the origin/resource server requires authentication.
- **502/504 from proxy:** the proxy could not reach the origin or timed out waiting for it; do not automatically assume a certificate trust error.

Metrics/logging must clearly record whether an error originated at the proxy or the origin; never send a resource Bearer token in a proxy authentication header or vice versa.

## 12. Diagnosing TLS: What Each Error Typically Means

| Message/error | Possible cause | What to check |
| --- | --- | --- |
| `PKIX path building failed` | Cannot build chain to trust anchor; missing CA/intermediate, wrong CA, expired cert, or path constraints | Check server chain, issuer, truststore, and validity |
| `unable to find valid certification path` | TrustManager cannot find a trust path | Check the exact truststore used by SSLContext |
| `No subject alternative DNS name matching` | SAN does not match URI hostname | Fix hostname/SAN/certificate; do not drop verifier |
| `No subject alternative names matching IP address` | Called by IP but cert has no IP SAN | Use proper DNS hostname or issue IP SAN |
| `certificate expired / not yet valid` | Cert dates or system clock | Check NotBefore/NotAfter and clock/NTP |
| `handshake_failure` | Protocol/cipher, client cert, SNI, algorithm constraints, or peer policy | Enable controlled TLS handshake diagnostics |
| `protocol_version` | No overlapping TLS protocol | Configure compatible modern server/client protocols |
| `bad_certificate` | Peer rejected certificate or chain | Check mTLS, EKU, chain, and trust |
| `unknown_ca` | Peer does not trust the other side's CA | Check the receiving side's truststore |
| HTTP 407 | Proxy authentication | Configure proxy credentials; do not alter origin truststore |
| HTTP 502/504 from proxy | Proxy failed to reach/receive response from origin | Check route, DNS, egress, upstream |
| TLS succeeds yet HTTP 401 | TLS finished; app authentication/token failed | Check Bearer/token |
| TLS succeeds yet HTTP 403 | Authorization policy/scope/role | Check permissions; do not import a CA |

`PKIX path building failed` does not always mean "missing root CA." It could be an expired certificate, an intermediate omitted by the server, a wrong issuer, a policy-blocked algorithm, or a custom truststore that is not the one the client is actually using.

### 12.1. Checking the Certificate Chain from the Client Machine

With OpenSSL:

~~~bash
openssl s_client \
  -connect orders.partner.example:443 \
  -servername orders.partner.example \
  -showcerts \
  -verify_hostname orders.partner.example \
  -verify_return_error
~~~

`-servername` sends SNI; `-verify_hostname` checks the hostname. OpenSSL results inspect the chain/handshake, yet **do not prove** the Java process uses the same truststore, proxy route, TLS provider, or algorithm policy.

Inspecting a certificate file:

~~~bash
openssl x509 -in server.pem -noout -subject -issuer -dates -ext subjectAltName
~~~

Checking the fingerprint:

~~~bash
openssl x509 -in partner-root-ca.pem -noout -fingerprint -sha256
~~~

Compare the fingerprint against an independent trusted source, not the very endpoint under suspicion.

### 12.2. Checking a Java Truststore

~~~bash
keytool -list -v \
  -keystore partner-truststore.p12 \
  -storetype PKCS12
~~~

Inspect alias, owner/issuer, validity, SHA-256 fingerprint, and entry type. A certificate present in the store under the wrong alias/entry type or loaded from the wrong path by the app can still cause errors.

### 12.3. JSSE TLS Debug

Can be enabled temporarily in test environments:

~~~text
-Djavax.net.debug=ssl,handshake,trustmanager
~~~

Output can be verbose and contains connection/certificate metadata. Never leave it enabled in production, send raw logs to unauthorized destinations, or assume enabling debug automatically reveals the right truststore path. Pair with safe startup logging of truststore version/alias names without printing passwords or private keys.

## 13. Certificate Rotation and Truststore Lifecycle

CAs and certificates do not last forever. Rotation must avoid a window where clients trust only the old certificate while the server has already switched to the new one.

A safe plan usually includes:

1. Receive notice of the new CA/intermediate through a trusted channel.
2. Verify fingerprint, issuer, validity, policy, and hostname scope.
3. Add the new CA to the truststore **before** the server switches.
4. Deploy the new truststore version to instances.
5. Test connections to the new endpoint and the old endpoint during overlap.
6. Switch the server certificate as scheduled.
7. Monitor handshake errors and connection reuse.
8. After the overlap window, remove the old trust anchor once no dependencies remain.
9. Maintain a rollback procedure and audit trail.

### 13.1. Replacing the Truststore File Does Not Automatically Update an Existing SSLContext

Once an application has loaded a truststore into a `KeyStore` and created `TrustManagerFactory`, `SSLContext`, HTTP client, and connection pool, replacing the file on disk **does not guarantee** existing clients automatically reload certificates. You may need to:

- Recreate the `SSLContext` and client/connector.
- Gracefully swap client beans and drain old connections.
- Roll out pod restarts.
- Use a library-supported and tested trust reload mechanism.

Never shut down a shared connection pool abruptly while requests are in flight; rotation lifecycle requires graceful shutdown/connection draining.

### 13.2. Truststore Password and Private Key Password Are Two Pieces of Information

PKCS12 can protect both the store and private key entries. `KeyStore.load` uses the store password; `KeyManagerFactory.init` uses the password to access the private key. The two passwords may match or differ depending on configuration, yet must be managed independently and never hardcoded.

### 13.3. Revocation: OCSP/CRL

Certificate revocation may be checked via CRL/OCSP depending on the JSSE provider and runtime configuration. **Do not assume every JDK HTTP client performs all forms of revocation checks required by organizational policy by default.** If revocation enforcement is needed, define the mechanism, responder availability, stapling/policy, and test behavior when responders are unavailable.

## 14. Certificate Pinning Does Not Replace PKIX and Hostname Verification

Certificate/public-key pinning can restrict trust to an expected key or certificate. However, pinning introduces an availability/rotation risk:

- Server rotates to a valid certificate/key before the client updates its pin → outage.
- Pinning only the leaf certificate → renewals routinely break clients.
- Pinning a single key → private key loss/compromise creates recovery deadlocks.
- Pinning does not replace hostname verification, expiry, chain policy, or authorization.

If pinning is truly needed, include a **backup/next pin**, a pre-cutover rotation workflow, tests for both keys, and emergency rollback. Never use pinning as an excuse to skip certificate chain or hostname checks.

## 15. Never Use Trust-All or an Always-True Hostname Verifier

A common anti-pattern when developers hit `PKIX path building failed`:

~~~java
// ANTI-PATTERN - DO NOT USE.
javax.net.ssl.TrustManager[] trustAll = {
    new javax.net.ssl.X509TrustManager() {
        public java.security.cert.X509Certificate[] getAcceptedIssuers() {
            return new java.security.cert.X509Certificate[0];
        }
        public void checkClientTrusted(
                java.security.cert.X509Certificate[] chain,
                String authType) {}
        public void checkServerTrusted(
                java.security.cert.X509Certificate[] chain,
                String authType) {}
    }
};
~~~

If `checkServerTrusted` does nothing, the client accepts server certificates without verifying the chain. If combined with an always-true hostname verifier, an attacker can impersonate the server and capture Bearer tokens and client data.

**The right fix** is to identify the actual CA/chain, add the verified trust anchor, fix the SAN/hostname, or configure the proxy/PKI properly. Never disable TLS verification in production, tests, or copy-pasted sample code.

## 16. Testing HTTPS with MockWebServer

TLS tests must prove at least three cases:

1. **Trusted CA + matching hostname:** handshake succeeds.
2. **Untrusted CA:** handshake fails.
3. **Trusted CA + wrong hostname:** chain may be trusted, yet hostname verification fails.

You can use `MockWebServer` and `okhttp-tls` (e.g., version 4.12.x) to generate test certificates with explicit SANs. Tests use fake certificates only on loopback; never use test CAs for production trust.

### 16.1. Creating an HTTPS Test Server with a localhost SAN

~~~java
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.tls.HandshakeCertificates;
import okhttp3.tls.HeldCertificate;
import java.net.InetAddress;

HeldCertificate serverCertificate =
        new HeldCertificate.Builder()
                .addSubjectAlternativeName("localhost")
                .build();

HandshakeCertificates serverTls =
        new HandshakeCertificates.Builder()
                .heldCertificate(serverCertificate)
                .build();

MockWebServer server = new MockWebServer();
server.useHttps(serverTls.sslSocketFactory(), false);
server.start(InetAddress.getByName("127.0.0.1"), 0);
~~~

`HeldCertificate` and `HandshakeCertificates` come from the `okhttp-tls` test dependency. This certificate is self-signed/test-only; its SAN contains only `localhost`, not `127.0.0.1`.

### 16.2. Creating a Client SSLContext That Trusts the Test Certificate

~~~java
import javax.net.ssl.SSLContext;
import javax.net.ssl.TrustManagerFactory;
import java.security.KeyStore;
import java.security.SecureRandom;

KeyStore testTrustStore = KeyStore.getInstance("PKCS12");
testTrustStore.load(null, null);
testTrustStore.setCertificateEntry(
        "mock-server",
        serverCertificate.certificate());

TrustManagerFactory testTmf = TrustManagerFactory.getInstance(
        TrustManagerFactory.getDefaultAlgorithm());
testTmf.init(testTrustStore);

SSLContext testSslContext = SSLContext.getInstance("TLS");
testSslContext.init(
        null, testTmf.getTrustManagers(), new SecureRandom());
~~~

The in-memory store trusts only the newly generated test certificate. That suffices to test the trust chain, yet **hostname verification must stay enabled**. Never put test certificates into production truststores.

### 16.3. JDK HttpClient with Trusted Certificate and Matching Hostname

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import javax.net.ssl.SSLParameters;
import java.time.Duration;

import okhttp3.mockwebserver.MockResponse;
import org.junit.jupiter.api.Test;

class TlsTrustAndHostnameTest {

    @Test
    void trustsTestCaAndAcceptsMatchingSan() throws Exception {
        // server, serverCertificate, testSslContext are created
        // as in the two setup snippets above.
        server.enqueue(new MockResponse()
                .setResponseCode(200)
                .setBody("secure"));

        SSLParameters parameters = new SSLParameters();
        parameters.setEndpointIdentificationAlgorithm("HTTPS");

        HttpClient client = HttpClient.newBuilder()
                .sslContext(testSslContext)
                .sslParameters(parameters)
                .connectTimeout(Duration.ofSeconds(2))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        URI url = URI.create(
                "https://localhost:" + server.getPort() + "/secure");
        HttpRequest request = HttpRequest.newBuilder(url)
                .timeout(Duration.ofSeconds(3))
                .GET()
                .build();

        var response = client.send(
                request, HttpResponse.BodyHandlers.ofString());

        assertEquals(200, response.statusCode());
        assertEquals("secure", response.body());
    }
}
~~~

This is a test method fragment inside a test class; `server` and `testSslContext` must be initialized in setup/test scope before use. The certificate's `localhost` SAN must match the host of `server.url(...)`. Never remove `setEndpointIdentificationAlgorithm("HTTPS")` to make a test pass easily.

### 16.4. Trusted CA with Wrong Hostname Must Fail

Use the same server certificate and truststore, yet call by IP `127.0.0.1` when the certificate only has DNS SAN `localhost`:

~~~java
URI wrongHost = URI.create(
        "https://127.0.0.1:" + server.getPort() + "/secure");

HttpRequest request = HttpRequest.newBuilder(wrongHost)
        .timeout(Duration.ofSeconds(3))
        .GET()
        .build();

assertThrows(java.io.IOException.class, () ->
        client.send(request, HttpResponse.BodyHandlers.ofString()));

assertEquals(0, server.getRequestCount());
~~~

This fragment uses the truststore-configured client from the previous test. The handshake must be blocked before any HTTP request is processed; exact exception wrapping can vary by JDK/provider, so asserting `IOException` is more resilient than demanding one specific subtype. Ensure the test server binds IPv4 loopback when calling `127.0.0.1`.

### 16.5. Untrusted CA Must Fail

Create a client using the default truststore or another test truststore **not containing** `serverCertificate`. Call the `localhost` URL. The self-signed certificate chain is untrusted, so the handshake must fail. This test is distinct from hostname mismatch: here the hostname matches, yet the trust anchor is absent.

### 16.6. Testing with OkHttp

With the same test certificate, `HandshakeCertificates` can create the client trust manager:

~~~java
import okhttp3.OkHttpClient;
import okhttp3.tls.HandshakeCertificates;

HandshakeCertificates clientCertificates =
        new HandshakeCertificates.Builder()
                .addTrustedCertificate(serverCertificate.certificate())
                .build();

OkHttpClient client = new OkHttpClient.Builder()
        .sslSocketFactory(
                clientCertificates.sslSocketFactory(),
                clientCertificates.trustManager())
        .build();
~~~

Never configure a `hostnameVerifier` returning true. Hostname mismatch tests must continue to fail. To test Apache HC5 or WebClient, reuse the test CA while creating the corresponding `SSLContext` or Netty `SslContext`; never assume an OkHttp test proves every connector shares the same behavior.

## 17. Deployment Diagnostic Toolkit

A sound investigation follows this order:

1. Confirm the exact URI hostname the client is calling.
2. Confirm the process's route/proxy/DNS.
3. Inspect the certificate the server returns via SNI.
4. Check SAN, validity, issuer, and intermediate chain.
5. Check the truststore file/path/type/alias the client actually loads.
6. Check protocol/cipher/ALPN and mTLS requirements.
7. Verify hostname verification is still enabled.
8. Check differences between local laptop, container image, and production runtime.

### 17.1. Safe Startup Logging

You may log:

- Truststore logical name/version/checksum.
- Store type (`PKCS12`).
- Number of trusted entries.
- Approved alias names (if non-sensitive).
- JDK version, TLS provider, and configured protocols.
- Logical downstream and proxy route.

Never log truststore passwords, private keys, raw keystores, Bearer tokens, or full headers.

### 17.2. Distinguishing TLS Errors from HTTP Errors

If the TLS handshake has not completed, there is typically **no HTTP status** from the origin. Never report "the API returned 401" when the client never got past TLS. Conversely, once HTTP 401/403 is received, TLS succeeded; check application auth/authorization rather than importing a CA.

### 17.3. ALPN and HTTP/2

ALPN negotiates the application protocol such as HTTP/1.1 or HTTP/2 during the TLS handshake. If TLS succeeds yet HTTP/2 is not selected, the client may fall back to HTTP/1.1 depending on engine/policy. Do not confuse an ALPN mismatch with a hostname mismatch. Proxies, TLS inspection, and custom SSL providers can affect negotiation.

## 18. Quick Decision Table

| Symptom | Truststore? | Hostname? | Proxy/TLS? | First step |
| --- | --- | --- | --- | --- |
| `PKIX path building failed` | Possibly | Usually not primary cause | Possibly inspection CA | Inspect chain, trust anchor, intermediate, expiry |
| SAN DNS mismatch | Not necessarily | **Yes** | Proxy may issue wrong SAN | Use right hostname / issue right certificate |
| IP SAN mismatch | Not necessarily | **Yes** | Possibly calling IP via proxy | Use DNS hostname or IP SAN |
| `unknown_ca` in mTLS | Receiving side's truststore | Possibly | TLS termination impact | Determine which cert the peer distrusts |
| `protocol_version` | No | No | Possible TLS interception | Check protocol overlap / JDK policy |
| 407 | Not origin trust | No | **Proxy auth** | Configure proxy credentials |
| 401 after TLS | No | No | TLS finished | Check Bearer/token |
| 403 after TLS | No | No | TLS finished | Check scope/authorization |
| 502/504 from proxy | Not necessarily | Not necessarily | Proxy route/upstream | Check egress/DNS/upstream |

## 19. Common Mistakes

**"Importing the CA automatically fixes hostname verification."** No. Chain trust and SAN hostname are two independent checks.

**"Truststore and keystore are the same file format, so they mean the same thing."** No. A truststore verifies the peer; a keystore holds the local identity's private key/certificate.

**"An ordinary HTTPS client needs a client certificate."** No. mTLS applies only when required by the server/contract.

**"We can use trust-all to bypass self-signed certificates."** Unsafe. Trust a verified test/private CA in a dedicated truststore instead.

**"An always-true hostname verifier only affects tests."** No. If copied to production, the client can accept a spoofed server and leak Bearer tokens.

**"Matching certificate CN is enough."** Never rely on CN; check DNS/IP SANs under hostname verification.

**"Using an IP instead of a hostname doesn't affect TLS."** It does. IP literals require a matching IP SAN; SNI can also change.

**"If the server doesn't send the intermediate, just import the root again."** Does not address the root cause. Fix the server full chain or path per PKI.

**"A custom truststore automatically appends to default cacerts."** Not by default; a custom TrustManager normally uses only anchors in that store. Combine public/private trust deliberately.

**"A private-only truststore can still reach all public sites."** Not if public roots are absent from that trust configuration.

**"Replacing the truststore file on disk automatically reloads SSLContext."** Not guaranteed. Already-created clients can retain old trust managers.

**"An HTTPS proxy always sees the payload."** No. A standard CONNECT tunnel forwards TLS; only a TLS inspection proxy terminates and re-establishes TLS.

**"Proxy 407 is an origin certificate error."** No. 407 is proxy authentication; origin 401/403 is at the application layer.

**"mTLS success means API access is granted."** No. Tokens, scopes, and authorization are still checked separately.

**"JDK HttpClient, Apache, WebClient, and OkHttp automatically share the same custom truststore."** No. Each client/connector must be configured with its respective SSLContext/TrustManager.

**"Pool acquire timeout is TLS handshake timeout."** No. Waiting for a pool slot happens before a connection can even begin.

**"TLS debug should stay on forever in production."** No. Output is huge and can include sensitive metadata; enable only under tight control.

**"Pinning the leaf certificate is best for every API."** No. Rotation regularly breaks leaf pins; pinning requires key overlap/backup planning and does not replace PKIX/hostname verification.

## 20. Production Checklist

- [ ] Know the actual URI hostname and the process's DNS/proxy route.
- [ ] Distinguish truststore, keystore, `TrustManagerFactory`, `KeyManagerFactory`, and `SSLContext`.
- [ ] Truststore contains only fingerprint-verified CAs/trust anchors.
- [ ] Server sends the complete leaf/intermediate chain per PKI.
- [ ] Certificates are unexpired, with valid EKU/key usage and acceptable algorithms.
- [ ] Hostname verification is enabled and based on DNS/IP SANs.
- [ ] No trust-all TrustManager or always-true hostname verifier is used.
- [ ] Custom truststores do not accidentally drop required public roots.
- [ ] Truststores/keystores are mounted read-only, versioned, and secret-managed.
- [ ] `SSLContext` is scoped per logical downstream where trust boundaries differ.
- [ ] JDK HttpClient is configured with `SSLContext` and HTTPS endpoint identification.
- [ ] Apache HC5 uses version-appropriate `SSLConnectionSocketFactory`/`DefaultHostnameVerifier`.
- [ ] Spring RestClient uses a request factory with verified TLS policy.
- [ ] WebClient/Reactor Netty uses a Netty `SslContext` compatible with trust managers and hostname verification.
- [ ] OkHttp custom socket factory is paired with its matching `X509TrustManager`.
- [ ] mTLS client certificate sits in the keystore and the server trusts the client CA.
- [ ] Proxy CONNECT, HTTPS proxy, and TLS inspection are clearly distinguished.
- [ ] Proxy CAs are trusted only per policy; hostname checks are never bypassed.
- [ ] 407/401/403/TLS handshake failures have distinct metrics/error taxonomy.
- [ ] TLS protocols/ciphers follow modern security policy; never enable obsolete TLS as a "quick fix."
- [ ] CA/certificate rotation, overlap, and rollback procedures exist.
- [ ] Untrusted CA, trusted CA/matching SAN, and wrong hostname have been tested.
- [ ] mTLS is tested if required by the system.
- [ ] TLS debug is enabled only for bounded windows without exposing secrets/tokens.
- [ ] Timeouts, pools, retries, and business deadlines are configured separately outside TLS.

## 21. Comprehensive Hands-On Exercise

You have two upstreams:

- Orders uses a private Partner CA and HTTPS/HTTP2.
- The OAuth Authorization Server uses a public CA.
- Staging routes through a corporate HTTP proxy; production has a set of workloads requiring mTLS.

Implement:

1. Draw the certificate chain for Orders consisting of leaf, intermediate, and root; explain which certificates the server must send and which the client trusts.
2. Create a PKCS12 truststore containing the fingerprint-verified private root CA.
3. Create an `SSLContext` from the truststore and configure `SSLParameters.setEndpointIdentificationAlgorithm("HTTPS")`.
4. Configure a dedicated JDK HttpClient for Orders; prove the public token endpoint still uses appropriate trust configuration.
5. Attach Apache HC5 `SSLConnectionSocketFactory`/`DefaultHostnameVerifier` to Spring `RestClient` and verify separate pool/timeouts.
6. Build a Netty `SslContext` from `TrustManagerFactory`, attach it to Reactor Netty `WebClient`, and test SAN mismatch.
7. Configure OkHttp's custom socket factory with the matching `X509TrustManager`.
8. Create a test certificate with SAN `localhost` and test HTTPS success with a trusted test CA.
9. Call the same server via `127.0.0.1` when the certificate only has DNS SAN `localhost`; verify the handshake fails.
10. Create a client that does not trust the test CA; verify PKIX path validation fails.
11. Simulate a server omitting the intermediate; compare fixing server full chain vs. importing extra certificates on the client.
12. Test expired/not-yet-valid certificates and investigate clock/NTP.
13. Configure an mTLS keystore for the client, a truststore for the server, and verify handshake failure when the client certificate is missing.
14. Use a standard HTTP CONNECT proxy; confirm the TLS peer remains the origin.
15. Simulate a TLS inspection CA in staging and evaluate data/security boundaries before trusting it.
16. Simulate proxy 407, origin 401, hostname mismatch, and proxy 504; record distinct metrics.
17. Build a combined public/private truststore, test both upstreams, and compare with a private-only store.
18. Plan CA rotation overlap, rollout, connection draining, and rollback.
19. Inspect JDK TLS debug in a local test; strip secrets/headers from logs.
20. Verify TLS behavior after upgrading JDK/Apache/Reactor Netty versions.

### Self-Check Questions

**1.** What is a truststore used for?  
**Answer:** It holds the trust anchors/CAs a client accepts when verifying a peer's certificate.

**2.** How does a keystore differ from a truststore?  
**Answer:** A keystore typically holds an endpoint's own private key and certificate chain; a truststore holds CAs/certificates used to verify peers.

**3.** What is an `SSLContext`?  
**Answer:** A TLS context combining key managers, trust managers, provider, and secure random to create TLS engines/sockets.

**4.** If the chain is trusted but the hostname is wrong, will HTTPS succeed?  
**Answer:** No. Hostname verification must match the SAN against the hostname/IP in the URI.

**5.** Why can an IP literal fail even if the DNS SAN is valid?  
**Answer:** An IP requires a matching IP SAN; a DNS SAN of `localhost` does not represent the IP `127.0.0.1`.

**6.** What material does an mTLS client need?  
**Answer:** A truststore to verify the server and a keystore containing the client private key/certificate chain to present client identity.

**7.** Does a custom truststore containing only a private CA trust public CAs by default?  
**Answer:** Not by default. If both are needed, build a combined truststore or configure explicit separate trust policies.

**8.** Does an HTTP CONNECT proxy see the plaintext TLS payload?  
**Answer:** No in a standard TLS tunnel; only a TLS inspection proxy terminates TLS and opens a separate TLS session to the origin.

**9.** How do 407 and 401 differ?  
**Answer:** 407 is proxy authentication; 401 is origin/resource authentication.

**10.** Why never use trust-all or an always-true hostname verifier?  
**Answer:** They disable peer verification, creating man-in-the-middle risk and exposing Bearer tokens/credentials.

> **Key Takeaway:** An HTTPS client needs both **trust chain** and **hostname verification**. The truststore decides which CAs are trusted; `SSLContext` feeds trust/key material into the TLS runtime; hostname verification checks that the certificate matches the URI host. mTLS adds client identity via a keystore, while proxies can introduce additional trust boundaries. Configure per HTTP engine, test CA/hostname checks with a local HTTPS server, and manage rotation deliberately—**never disable TLS verification to mask errors**.
