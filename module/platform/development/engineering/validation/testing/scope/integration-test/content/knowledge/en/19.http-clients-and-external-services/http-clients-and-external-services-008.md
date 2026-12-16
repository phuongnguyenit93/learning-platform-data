# TLS, Redirects, Connection Reuse, and HTTP Client Configuration

> **Chapter:** HTTP Clients and External Services  
> **Module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`  
> **Focus:** Learning to design integration tests that verify real interactions across API, service, database, messaging, and external dependencies; practicing JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation to build reliable CI suites.

An HTTP client does far more than "send a GET and read JSON." Before a body ever reaches the service, the client may look up addresses, route through proxies, open a TCP connection, perform a TLS handshake, validate certificates/hostnames, follow redirects, reuse an existing connection, wait for responses, and decide on retries. These steps typically go **unverified** if integration tests merely mock a Java interface or use `MockRestServiceServer` to intercept requests inside the JVM.

This lesson focuses on **keeping a real network boundary when needed**, configuring clients safely, and writing independent tests with clear oracles for **TLS, HTTP redirects, and connection reuse**. Examples use Java 17+, JUnit 5, Spring Boot/Spring TestContext, and test TLS servers; when combined with API/service/PostgreSQL/Redis/Kafka, side effects still require dedicated verification rather than inferring success from a single HTTP call.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish `Mockito mock`, in-process HTTP request mocking, and an **HTTP(S) server actually listening on a socket**.
2. Explain TLS handshakes, trust chains, SAN/hostname verification, SNI, truststores, client certificates (mTLS), and certificate rotation.
3. Configure and test a `java.net.http.HttpClient` using a test truststore **without disabling TLS verification**, and wire it into Spring `RestClient` via `JdkClientHttpRequestFactory`.
4. Distinguish `301/302/303/307/308` statuses, method/body behavior on redirects, sensitive headers, cross-origin transitions, loops, and TLS downgrades.
5. Understand HTTP/1.1 keep-alive, connection pooling, idle/leased/stale connections, concurrent connection limits, and HTTP/2 multiplexing.
6. Size connection/request/response/pool timeouts, retries/idempotency, and HTTP client lifecycles within the API's overall budget.
7. Design integration tests for valid TLS / untrusted CA / wrong hostname, real redirects, connection reuse, mid-request disconnects, idle timeouts, and TLS certificate rotation.
8. Run stable tests using dynamic ports, synthetic fixtures, Spring TestContext, Testcontainers/HTTP stubs, and CI; analyze what is proven versus remaining risks with the real provider.

## 1. Map the Execution Path Before Writing Tests

Suppose the Orders API must check Inventory Provider before confirming an order:

```mermaid
flowchart LR
    C["External HTTP client"] --> API["Spring MVC / OrderController"]
    API --> S["OrderService"]
    S --> H["InventoryClient: RestClient / Java HttpClient"]
    H -->|"DNS, TCP, TLS, HTTP"| P["Inventory HTTPS server"]
    S --> R["OrderRepository"]
    R --> PG[("PostgreSQL")]
    S --> O["Outbox"]
    O -.-> K[("Kafka")]
```

Test objectives must be separated:

| Question | Components that must run | What can be replaced | Oracle |
|---|---|---|---|
| Does controller map JSON/validation right? | MVC, Jackson, controller | Mock `InventoryClient`/service | HTTP status/body/validation |
| Does `InventoryClient` build right URL, headers, body? | Adapter/client library | HTTP server stub | Wire-level request received by server |
| Does client validate certificates/hostnames? | TLS stack, HTTPS socket, truststore | Server with controlled test certificates | Handshake succeeds or fails with right type |
| Does 307 preserve POST body? | HTTP redirect policy and two real endpoints | Target is local HTTPS server | Method/body at destination |
| Are connections reused in a controlled way? | Real client transport + server | Do not mock transport | Connection counts, pool metrics/connection identity |
| Does API fetch stock and persist real order? | Controller, service, Inventory adapter, PostgreSQL | Inventory provider via HTTPS stub | Committed order/outbox by request ID |
| Does Kafka consumer process events? | Real producer/broker/consumer | External provider may be stubbed | Consumer side effects in database |

A full-context `@SpringBootTest` can still use `@MockitoBean InventoryClient` and **never open an HTTPS connection**. Conversely, an adapter test using only Java `HttpClient` against a local TLS server can be a high-value integration test for the **client → network/TLS → server** boundary without booting the entire Spring application.

## 2. Choose Test Doubles That Do Not Erase the Boundary Under Test

| Technique | Real HTTP socket? | Real TLS handshake? | Good for proving | Does not prove |
|---|---|---|---|---|
| Mockito mock `InventoryClient` | No | No | Service handles mocked outcomes/exceptions | Request headers, TLS, redirects, connection pool |
| `MockRestServiceServer` with supported client | No, intercepted inside JVM | No | Request method/URI/body and response mapping | TCP/TLS, DNS, proxy, socket lifecycle |
| WireMock on local HTTP port | Yes | No | HTTP encoding, redirects, timeouts, keep-alive | Certificate trust, hostname verification |
| WireMock/`HttpsServer` on local HTTPS port | Yes | Yes | TLS trust/hostname, HTTP semantics, pooling | Production provider, CDN/ingress, and public CA ops setup |
| HTTPS server in Testcontainers | Yes | Yes | Container networking, certs, dynamic ports, transport | Live provider unless running the real provider |
| Provider staging/sandbox | Yes | Yes | Real compatibility with provider in test environment | Production availability/contracts in all scenarios |

If the requirement is testing the **TLS handshake**, use a real HTTPS server with prepared certificates. A mock throwing `SSLHandshakeException` does not prove your client's truststore or hostname verification works.

If the requirement is testing business behavior when the provider returns `503`, an HTTP stub over a socket suffices; no need to make CI depend on external networks. Always note, however, that stubs do not guarantee the live provider preserves the contract.

## 3. What Steps Does an HTTP Client Execute?

```mermaid
sequenceDiagram
    participant App as Application / InventoryClient
    participant Pool as HTTP client / connection pool
    participant DNS as DNS / Proxy
    participant Server as HTTPS provider
    App->>Pool: GET https://inventory.example.test/v1/items/BOOK-001
    Pool->>DNS: Resolve endpoint, select route/proxy if needed
    DNS-->>Pool: Address/route
    Pool->>Server: TCP connect (if no suitable connection pooled)
    Pool->>Server: TLS ClientHello, SNI, ALPN
    Server-->>Pool: Certificate chain, TLS handshake
    Note over Pool: Validate CA, SAN hostname, validity, algorithms
    Pool->>Server: Encrypted HTTP request
    Server-->>Pool: HTTP response (possibly 3xx + Location)
    Pool-->>App: Status, headers, body / exception
    Note over Pool,Server: Connection may be reused while valid
```

Not every request executes all steps: clients reuse open connections, resume TLS sessions, or multiplex HTTP/2 streams on a shared connection. When testing *connection reuse*, know whether you are measuring **TCP connections**, **TLS sessions**, or **HTTP requests**—they are distinct units.

### Three Easily Confused Timeout Layers

- **Connection establishment:** unable to open TCP/proxy connection to the provider in time.
- **TLS handshake:** TCP opened, yet TLS failed to finish in time or failed trust/certificate checks. Timeout configuration for this phase varies by transport.
- **Response/total request:** request sent, yet server failed to return headers/body in time. A single `connectTimeout` **does not** cap every phase.

When a request reuses an existing connection, `connectTimeout` may play no role because no new TCP connect occurs. Measure **end-to-end deadlines** and response-layer timeouts as well.

## 4. What Does TLS Verify?

TLS provides **encryption in transit**, **endpoint authentication** (when the client checks certificates/hostnames), and **integrity protection**. An `https://...` request is not automatically secure if code disabled certificate validation or hostname checks.

Server certificate validation typically involves:

1. Server presents the certificate chain matching the hostname/endpoint.
2. Client verifies the chain up to a CA/trust anchor in its truststore, signature algorithms, and certificate constraints.
3. Checks certificate validity window, intended key usage, and applicable PKIX rules.
4. Matches the endpoint name against **Subject Alternative Names (SAN)** for the DNS name or IP actually used.
5. Only after a valid handshake are HTTP requests transmitted over the TLS connection.

**Example:** a certificate with `SAN=DNS:inventory.example.test` is not automatically valid when calling `https://127.0.0.1:8443`, even if that IP hosts the server. IP URLs require IP-type SANs; never disable hostname verification to work around test environment mismatches.

### Essential Terminology

| Term | Meaning | Defects tests can catch |
|---|---|---|
| `truststore` | List of trust anchors/certificates trusted by the client | Test certificate untrusted → handshake fails |
| Server `keystore` | Private key and certificate chain proving server identity | Server missing private key/chain → handshake fails |
| `SAN` | Certified DNS names or IPs for the endpoint | Connecting via hostname/IP outside SAN |
| `SNI` | Server name sent by client in TLS handshake so server picks certificate | Virtual host serves wrong certificate |
| `ALPN` | Application protocol negotiation (HTTP/1.1, HTTP/2) inside TLS | Client/server disagree on protocol |
| `mTLS` | Server also requires a client certificate | Missing/rejected client cert → handshake fails |
| `certificate rotation` | Periodic replacement of certificates/keys/CAs | Client holds stale trust material, pool holds old connections |

In strict environments, chain/hostname checks also involve algorithm policies, revocation, pinning, or custom trust managers. Test these per actual design; **never claim a single passing handshake proves all possible PKI policies are enforced**.

## 5. Never Use Trust-All or Always-True Hostname Verifiers

The following snippets are **anti-patterns** when used to turn HTTPS tests "green":

```java
// DO NOT USE in application code or TLS-validation tests:
X509TrustManager trustAll = new X509TrustManager() {
    public void checkClientTrusted(X509Certificate[] chain, String authType) {}
    public void checkServerTrusted(X509Certificate[] chain, String authType) {}
    public X509Certificate[] getAcceptedIssuers() {
        return new X509Certificate[0];
    }
};

HostnameVerifier allowAnyHost = (hostname, session) -> true;
```

This strips tests of any ability to verify the client rejects forged or mismatched certificates. If using plain HTTP servers, mark those tests as **not covering TLS**; never create an illusion of coverage by turning on HTTPS while disabling validation.

### The Right Way for HTTPS in CI

- Generate a **test-only** CA/certificate or test server certificate with accurate SANs.
- Load the public certificate/trust anchor into the **client test truststore**—never put the server's private key into the client truststore.
- Keep trust checks and hostname verification enabled.
- Use negative certificates from another CA, mismatched hostname, expired validity, or missing client certs to test failure paths.
- Never commit production private keys, tokens, or real passwords into repositories or test logs.

With a test-only self-signed certificate, trusting **that specific certificate** via a test truststore is completely different from "trust-all." Scoped trust still catches unrecognized certificates and wrong hostnames.

## 6. Preparing Test Certificates and Truststores

For an HTTPS server at `127.0.0.1`, the certificate needs an **IP** SAN containing `127.0.0.1`. Illustrative test resources layout:

```text
src/test/resources/tls/
  server-keystore.p12      # server private key + test certificate
  client-truststore.p12    # public certificate or trusted CA
  unrelated-truststore.p12 # different CA to test connection rejection
```

These paths are **examples for the learner's project**, not files generated during this authoring pass. In real CI, generate test certificates per run via managed bootstrap scripts, or use synthetic certificates with controlled lifecycles/rotation. Never let expired test certificates silently break unrelated business suites.

Example commands to generate a self-signed learning certificate (requires OpenSSL and JDK `keytool`):

```bash
# Run in an isolated test workspace; never use in production.
openssl req -x509 -newkey rsa:3072 -sha256 -days 30 -nodes \
  -keyout server.key -out server.crt \
  -subj "/CN=localhost" \
  -addext "subjectAltName=DNS:localhost,IP:127.0.0.1"

openssl pkcs12 -export \
  -inkey server.key -in server.crt \
  -name it-https-server -out server-keystore.p12 \
  -passout pass:changeit

keytool -importcert -alias it-https-server \
  -file server.crt -keystore client-truststore.p12 \
  -storetype PKCS12 -storepass changeit -noprompt
```

**Note:** `changeit` is only an illustrative password for synthetic key material, never a production secret. If generating files per test run, pass the resolved paths to tests rather than hardcoding classpath resources. Depending on organizational rules, test private keys can be generated at runtime and excluded from Git; test-only public CAs/certificates still need ownership and versioning.

### Truststore and Keystore Are Not Interchangeable

- The server **keystore** holds the private key so the server can prove its identity. Never copy that private key to the client "for trust."
- The client **truststore** holds certificates/CAs the client accepts as trust anchors.
- Under **mTLS**, the client also has a **client keystore** with its own private key/certificate; the server has a truststore to verify client certificates.
- `.p12` files, paths, aliases, and key types are packaging formats; client hostname verification must still remain enabled.

In mTLS tests, generate **two distinct CAs and key pairs** for server and client to make mutual verification clear. Never share one certificate "for convenience" when testing client identity.

## 7. Loading a Dedicated Truststore into Java `HttpClient`

`java.net.http.HttpClient` (Java 11+) supports custom `SSLContext`. The helper below trusts only anchors inside `client-truststore.p12`; it **does not** alter JVM-wide TLS configuration.

```java
import javax.net.ssl.SSLContext;
import javax.net.ssl.TrustManagerFactory;
import java.io.InputStream;
import java.security.KeyStore;
import java.security.SecureRandom;
import java.util.Objects;

final class TestTls {
    private TestTls() {}

    static SSLContext clientContext(
            String resource, char[] password) throws Exception {
        KeyStore trust = KeyStore.getInstance("PKCS12");
        try (InputStream in = Objects.requireNonNull(
                TestTls.class.getClassLoader()
                    .getResourceAsStream(resource),
                "Missing test truststore: " + resource)) {
            trust.load(in, password);
        }

        TrustManagerFactory tmf = TrustManagerFactory.getInstance(
            TrustManagerFactory.getDefaultAlgorithm());
        tmf.init(trust);

        SSLContext tls = SSLContext.getInstance("TLS");
        tls.init(null, tmf.getTrustManagers(), new SecureRandom());
        return tls;
    }
}
```

Next, create a client reused across **multiple requests** rather than instantiating a new one per service call:

```java
import java.net.http.HttpClient;
import java.time.Duration;

SSLContext tls = TestTls.clientContext(
    "tls/client-truststore.p12", "changeit".toCharArray());

HttpClient client = HttpClient.newBuilder()
    .sslContext(tls)
    .connectTimeout(Duration.ofMillis(400))
    .followRedirects(HttpClient.Redirect.NEVER)
    .version(HttpClient.Version.HTTP_1_1)
    .build();
```

**Explanation:**

- `connectTimeout` bounds connection establishment per Java HTTP Client semantics; it **does not** replace total request timeouts.
- `followRedirects(NEVER)` forces callers to decide how to handle `3xx` responses, protecting origins and secrets; other clients or settings may have different defaults.
- `HTTP_1_1` is selected in several tests to observe keep-alive. If production uses HTTP/2, add dedicated tests for multiplexing/ALPN.
- Using a custom truststore means the client **no longer trusts default public CAs** unless included in that truststore; this is intentional isolation for test endpoints. Never alter JVM-wide trust settings to fix a single provider.

Adding a request deadline:

```java
import java.net.URI;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

HttpRequest request = HttpRequest.newBuilder()
    .uri(URI.create("https://127.0.0.1:8443/health"))
    .timeout(Duration.ofSeconds(2))
    .GET()
    .build();

HttpResponse<String> response = client.send(
    request, HttpResponse.BodyHandlers.ofString());
```

`8443` is only a sample URL; **real integration tests** must substitute the dynamic port supplied by the local server. `HttpRequest.timeout` bounds response wait per JDK API, yet workflows spanning multiple redirects/retries must enforce an **overall deadline** instead of granting a fresh budget per hop.

## 8. JUnit: Starting a Real HTTPS Server on a Dynamic Loopback Port

The JDK provides `com.sun.net.httpserver.HttpsServer` in module `jdk.httpserver`, suitable for small TCP/TLS/HTTP test servers. Under the Java module system, require `jdk.httpserver`; on standard project classpaths, ensure your JDK distribution includes that module.

Example helper serving GET `/health`:

```java
import com.sun.net.httpserver.HttpsConfigurator;
import com.sun.net.httpserver.HttpsServer;
import java.io.InputStream;
import java.net.InetSocketAddress;
import java.net.URI;
import java.nio.charset.StandardCharsets;
import java.security.KeyStore;
import java.security.SecureRandom;
import java.util.Objects;
import javax.net.ssl.KeyManagerFactory;
import javax.net.ssl.SSLContext;

final class LocalHttpsFixture implements AutoCloseable {
    private final HttpsServer server;

    private LocalHttpsFixture(HttpsServer server) {
        this.server = server;
    }

    static LocalHttpsFixture start() throws Exception {
        char[] password = "changeit".toCharArray();
        KeyStore keys = KeyStore.getInstance("PKCS12");

        try (InputStream in = Objects.requireNonNull(
                LocalHttpsFixture.class.getClassLoader()
                    .getResourceAsStream("tls/server-keystore.p12"))) {
            keys.load(in, password);
        }

        KeyManagerFactory kmf = KeyManagerFactory.getInstance(
            KeyManagerFactory.getDefaultAlgorithm());
        kmf.init(keys, password);

        SSLContext tls = SSLContext.getInstance("TLS");
        tls.init(kmf.getKeyManagers(), null, new SecureRandom());

        HttpsServer server = HttpsServer.create(
            new InetSocketAddress("127.0.0.1", 0), 0);
        server.setHttpsConfigurator(new HttpsConfigurator(tls));
        server.createContext("/health", exchange -> {
            byte[] bytes = "healthy".getBytes(
                StandardCharsets.UTF_8);
            exchange.getResponseHeaders().set(
                "Content-Type", "text/plain; charset=UTF-8");
            exchange.sendResponseHeaders(200, bytes.length);
            try (var body = exchange.getResponseBody()) {
                body.write(bytes);
            }
        });
        server.start();
        return new LocalHttpsFixture(server);
    }

    URI uri(String path) {
        return URI.create(
            "https://127.0.0.1:" +
            server.getAddress().getPort() + path);
    }

    @Override
    public void close() {
        server.stop(0);
    }
}
```

**Requirements:** the certificate in `server-keystore.p12` must have `SAN=IP:127.0.0.1` and be within its validity window. The server binds to loopback; port `0` asks the OS for a free ephemeral port, preventing CI conflicts. The server emits real headers/bodies over TCP and TLS rather than mocking responses inside the client library.

**Scope limitations:** JDK's `HttpsServer` is a lightweight test server—not Tomcat/Netty/an HTTP/2 proxy—and does not simulate full load balancers or production providers. It fits basic TLS trust/hostname and HTTP/1.1/redirect tests; testing HTTP/2 ALPN or proxy behavior requires suitable test infrastructure.

## 9. Two-Way Testing: Trusted Truststore Succeeds, Untrusted Truststore Fails

A meaningful TLS suite **must never have only the happy path**. If someone edits code to trust-all, "client calls HTTPS successfully" still passes. Negative tests must prove the client actively rejects untrusted servers.

```java
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.Test;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import javax.net.ssl.SSLHandshakeException;
import static org.assertj.core.api.Assertions.assertThat;
import static org.junit.jupiter.api.Assertions.assertThrows;

class HttpsTrustIT {
    static LocalHttpsFixture server;

    @BeforeAll
    static void start() throws Exception {
        server = LocalHttpsFixture.start();
    }

    @AfterAll
    static void stop() {
        if (server != null) server.close();
    }

    static HttpClient withTruststore(String resource)
            throws Exception {
        return HttpClient.newBuilder()
            .sslContext(TestTls.clientContext(
                resource, "changeit".toCharArray()))
            .connectTimeout(Duration.ofSeconds(1))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();
    }

    @Test
    void acceptedCertificateAndHostnameAllowsHttps()
            throws Exception {
        HttpClient client = withTruststore(
            "tls/client-truststore.p12");
        HttpRequest req = HttpRequest.newBuilder(
                server.uri("/health"))
            .timeout(Duration.ofSeconds(2))
            .GET().build();

        HttpResponse<String> response = client.send(
            req, HttpResponse.BodyHandlers.ofString());
        assertThat(response.statusCode()).isEqualTo(200);
        assertThat(response.body()).isEqualTo("healthy");
    }

    @Test
    void unrelatedCaIsRejectedBeforeHttpExchange()
            throws Exception {
        HttpClient client = withTruststore(
            "tls/unrelated-truststore.p12");
        HttpRequest req = HttpRequest.newBuilder(
                server.uri("/health"))
            .timeout(Duration.ofSeconds(2))
            .GET().build();

        assertThrows(SSLHandshakeException.class, () ->
            client.send(req, HttpResponse.BodyHandlers.ofString()));
    }
}
```

**Crucial assumption:** `unrelated-truststore.p12` contains a **different CA** (that does not trust the test server), not a copy of `client-truststore.p12`. Exception types vary by transport library: the JDK normally throws `SSLHandshakeException` on validation failure, while other libraries wrap exceptions. When switching client libraries, assert meaningful **cause chains** rather than swallowing every `IOException` as "TLS protected."

### Test Hostname Mismatch Separately

Prepare a **trusted** server certificate containing only `SAN=DNS:other.example.test`, then connect to the same loopback URL `https://127.0.0.1:<dynamic-port>`. The handshake must fail due to hostname/IP mismatch. Using a certificate from an untrusted CA to test hostnames proves nothing: the client may fail during chain validation **before** checking SANs.

If the project enforces security policies banning legacy TLS versions/ciphers, configure a server offering only disallowed settings and assert handshake failure under that policy. Do not rely silently on JDK defaults without recording runtime/version in reports.

## 10. SNI, ALPN, TLS Versions, and mTLS

### SNI: Picking the Right Server on the Same IP Address

A load balancer can serve multiple DNS names on the same IP/port, selecting certificates using `SNI` in ClientHello. If tests connect by raw IP or mismatched URLs, the server may present a default certificate. Therefore:

- **Separate** SAN hostname mismatches from SNI certificate-selection bugs.
- Virtual-host environment tests must map test DNS names cleanly to the right server without disabling hostname verification.
- Without an SNI test, a single-certificate HTTPS server proves nothing about connecting to multi-tenant provider virtual hosts.

### ALPN: HTTP/1.1 vs. HTTP/2

The TLS handshake can negotiate HTTP/2 via ALPN when both sides support it. In HTTP/2, **multiple streams** share one connection, making "20 concurrent requests must open 20 TCP sockets" false.

A JDK `HttpsServer` testing only HTTP/1.1 does not cover HTTP/2 multiplexing, GOAWAY, flow control, or stream behavior. For HTTP/2, use an HTTP/2-capable server/nginx/Netty in test infrastructure, **assert the negotiated protocol**, and verify streams/concurrency/connection reuse.

### Mutual TLS

In mTLS, besides verifying the server, the client must present its own certificate. Conceptually:

```text
Client SSLContext:
  - TrustManagers: verify server CA + SAN hostname
  - KeyManagers: client private key/certificate presented to server

Server SSLContext:
  - KeyManagers: server certificate/private key
  - TrustManagers: trusted CA that signed client certificates
  - needClientAuth = true
```

In JDK `HttpsServer`, configure `HttpsParameters` and `SSLParameters.setNeedClientAuth(true)` to require client certificates, along with appropriate server trust managers. **Do not enable the flag** while forgetting to load the client-CA truststore on the server.

Minimum matrix:

| Client credential | Server validation | Expected outcome |
|---|---|---|
| Valid certificate from right client CA | Valid server cert, matching hostname | Handshake/HTTP succeeds |
| No client cert sent | Server enforces mTLS | Handshake fails |
| Client cert signed by untrusted CA | Server validates client chain | Handshake fails |
| Expired client cert / invalid EKU | Server enforces policy | Handshake fails |
| Server cert with wrong SAN | Client still checks hostname | Handshake fails despite valid client cert |

Never use production certificates or real private keys in tests. If mTLS terminates at a proxy/ingress in front of the Spring service, adapter tests should reflect **the actual boundary** rather than assuming client certs terminate in the application.

## 11. Configuring Spring `RestClient` on a Controlled Transport

In imperative Spring MVC applications, `RestClient` (Spring Framework 6.1+; commonly Spring Boot 3.2+) is a convenient HTTP client API. **`RestClient` does not decide every TCP/TLS/pool detail on its own**: actual behavior depends on the `ClientHttpRequestFactory` and underlying HTTP engine.

An illustrative configuration using `java.net.http.HttpClient` as the transport, avoiding creating a fresh transport on every call:

```java
import java.net.http.HttpClient;
import java.time.Duration;
import javax.net.ssl.SSLContext;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

@Configuration
class InventoryClientConfiguration {

    @Bean("inventoryRestClient")
    RestClient inventoryRestClient(
            RestClient.Builder builder,
            @Qualifier("inventoryTls") SSLContext tls,
            @Value("${inventory.base-url}") String baseUrl) {

        HttpClient transport = HttpClient.newBuilder()
            .sslContext(tls)
            .connectTimeout(Duration.ofMillis(400))
            .followRedirects(HttpClient.Redirect.NEVER)
            .version(HttpClient.Version.HTTP_1_1)
            .build();

        JdkClientHttpRequestFactory requestFactory =
            new JdkClientHttpRequestFactory(transport);
        requestFactory.setReadTimeout(Duration.ofSeconds(2));

        return builder
            .baseUrl(baseUrl)
            .requestFactory(requestFactory)
            .build();
    }
}
```

**Requirements:** `inventoryTls` must be an `SSLContext` bean built from an approved truststore/SSL bundle; `inventory.base-url` must point to the right provider or test HTTPS server. `JdkClientHttpRequestFactory`/`setReadTimeout(Duration)` rely on supported Spring versions; older releases need matching request factories/config. Modern Spring Boot SSL bundles help manage keystores/truststores across supported clients, though you should still verify the final request factory actually uses the bundle.

### Why Verify the Request Factory After Configuration?

If a project includes Apache HttpClient 5 or customizers, `RestClient.Builder` might default to a different transport. The code explicitly supplies `JdkClientHttpRequestFactory` to pin the behavior under test; you cannot run tests on the JDK transport and assume Apache/OkHttp/Reactor Netty share the **same defaults** for redirects, pooling, or timeouts.

### Each Provider Should Have Its Own Policy

- Inventory API: appropriate trust anchors, connect/response deadlines, redirect policy, idempotent GET retries.
- Payment API: never auto-follow cross-origin redirects on credentialed POSTs; stricter mTLS/idempotency rules.
- Public metadata API: may allow contracted same-origin 301/308 redirects, while still checking HTTPS downgrades.

Never set JVM-wide `javax.net.ssl.trustStore` to alter trust for every outbound connection when only one provider needs a custom CA, unless that is a deliberate architectural decision tested across all clients.

### `RestClient` Handles Error Responses Differently from Transport Failures

A `503 Service Unavailable` response is a **transport-valid HTTP response**: TLS succeeded, the server returned status/body, and the client maps it per contract. `SSLHandshakeException`, `ConnectException`, timeouts, and connection resets are **transport failures**: the provider may never have received/processed the request. Classify them separately, especially when deciding whether to retry mutating requests.

## 12. Certificate Rotation and Retained Connections

When a server rotates its certificate:

1. **Existing TLS connections** already completed handshakes with the old certificate; new requests over those pooled connections may **skip re-handshaking** immediately.
2. When opening new connections, the client must trust the new certificate/CA and validate matching SANs.
3. Clients whose `SSLContext` loaded an old truststore do not automatically **reload files** when updated on disk. Many implementations require recreating the SSL context/transport or using supported reload mechanisms.
4. If an mTLS client certificate expires/rotates, old pooled connections can hide the fact that new connections fail.

Therefore, merely sending two consecutive requests over a live connection **does not prove** certificate rotation works. A rotation test must:

- Warm a connection with certificate A and confirm the first request succeeds.
- Rotate the server to certificate B via the test procedure.
- Force a **new TLS connection** or wait for the old connection to close per policy.
- If B is trusted by the current CA, expect the new handshake to succeed; if untrusted, expect rejection.
- If client trust material changed, trigger the designed reload/recreate flow and observe the outcome.

A reused connection is not proof that trust validation was bypassed; it may simply mean **no new handshake occurred**. Measure the exact phase you intend to prove.

## 13. Redirects Are Not Simply "Server Returns 302 and Client Follows"

`3xx` is an HTTP response that may carry a `Location` header directing the client to another URI. Different statuses affect methods and bodies differently:

| Status | Common meaning | Method/body behavior to test |
|---|---|---|
| `301 Moved Permanently` | Resource moved permanently | Clients historically may rewrite POST to GET; never assume uniform behavior across libraries |
| `302 Found` | Resource moved temporarily | Many clients rewrite POST to GET; verify actual implementation |
| `303 See Other` | Fetch another URI | Normally switches to GET (except HEAD), not resending original POST body |
| `307 Temporary Redirect` | Temporary move, preserve method | Compliant followers must keep method and body |
| `308 Permanent Redirect` | Permanent move, preserve method | Compliant followers must keep method and body |

**A client may be configured never to auto-follow redirects.** In that case, receiving `307` in the caller is expected. Tests must follow the provider contract and adapter redirect policy rather than forcing every `3xx` to become `200`.

### Beware of Side-Effecting POSTs

If a payment API POST to `/payments` returns `307` pointing elsewhere, following it **re-sends the body** to the destination, risking credential leaks or duplicate mutations if routes misbehave. With `301/302`, a library silently switching POST to GET drops the body and alters business semantics.

For critical mutations, **disable auto-follow by default** unless explicit rules cover allowed targets, method preservation, and idempotency. For public read-only GETs, bounded same-origin redirects may be acceptable.

### `Location` Can Be Relative or Absolute

```http
HTTP/1.1 307 Temporary Redirect
Location: /v2/inventory/BOOK-001
```

```http
HTTP/1.1 302 Found
Location: https://inventory-secondary.example.test/v1/items/BOOK-001
```

Relative URIs resolve against the current request URI. A URI starting with `//attacker.example.test/path` changes authority even without an explicit scheme; never treat it as a "safe relative path" merely because it lacks an `http://` prefix.

## 14. Redirect Policy Is a Security Boundary

Uncontrolled redirects can cause:

- **Leaking `Authorization`, cookies, or signed headers** when requests jump to another origin and client forwarding rules are loose.
- **HTTPS downgrade** to plaintext HTTP, stripping transport protection.
- **SSRF** if providers or user inputs steer clients to internal addresses, metadata services, loopback, or forbidden endpoints.
- **Unbounded redirect loops/chains** exhausting request deadlines or connections.
- **Altering POST/PUT methods/bodies** contrary to contract, causing duplicate or unsafe mutations.
- **Proxy bypasses or wrong trust policies** when redirecting across hosts.

Never assume every library automatically strips sensitive headers cross-origin; verify against the **exact client version in use**. When redirects are unneeded, the clearest, safest choice is `NEVER` and treating `3xx` as an explicit response decision.

### Example Same-Origin Redirect Policy for GET

This code permits only HTTPS matching scheme, host, and effective port of the prior URI, rejecting userinfo and cross-origin targets:

```java
import java.net.URI;

final class RedirectPolicy {
    private RedirectPolicy() {}

    private static int effectiveHttpsPort(URI uri) {
        return uri.getPort() == -1 ? 443 : uri.getPort();
    }

    static URI requireSameHttpsOrigin(URI from, String location) {
        URI to = from.resolve(URI.create(location)).normalize();

        if (!"https".equalsIgnoreCase(from.getScheme()) ||
            !"https".equalsIgnoreCase(to.getScheme()) ||
            from.getHost() == null || to.getHost() == null ||
            from.getUserInfo() != null || to.getUserInfo() != null ||
            !from.getHost().equalsIgnoreCase(to.getHost()) ||
            effectiveHttpsPort(from) != effectiveHttpsPort(to)) {
            throw new IllegalArgumentException(
                "Redirect target is outside approved HTTPS origin");
        }
        return to;
    }
}
```

**Limitation:** this is an illustrative helper for **same-origin GET**, not a complete SSRF firewall. When clients accept URLs from untrusted input, validate initial endpoints, DNS resolution/IP ranges, proxy policies, URL encoding, userinfo, credentials, and actual connections. Never trust a hostname merely because it shares a domain suffix; compare hosts explicitly.

### Manual Redirects with Hop Limits and Cycle Detection

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.HashSet;
import java.util.Set;

static HttpResponse<String> sendSameOriginGet(
        HttpClient client, URI first)
        throws IOException, InterruptedException {
    URI current = first;
    Set<URI> seen = new HashSet<>();

    for (int hop = 0; hop <= 3; hop++) {
        if (!seen.add(current)) {
            throw new IllegalStateException("Redirect loop: " + current);
        }
        var req = HttpRequest.newBuilder(current)
            .timeout(Duration.ofSeconds(2))
            .GET().build();
        var response = client.send(
            req, HttpResponse.BodyHandlers.ofString());
        int status = response.statusCode();

        if (status < 300 || status >= 400) {
            return response;
        }
        String location = response.headers()
            .firstValue("Location")
            .orElseThrow(() -> new IllegalStateException(
                "3xx response without Location"));
        if (hop == 3) {
            throw new IllegalStateException("Too many redirects");
        }
        current = RedirectPolicy.requireSameHttpsOrigin(
            current, location);
    }
    throw new IllegalStateException("Unexpected redirect state");
}
```

This snippet treats any `3xx` as a redirect candidate; production code should follow only **contract-approved statuses** (e.g., 301, 302, 303, 307, 308) and handle `304 Not Modified` or `300 Multiple Choices` separately. Also, a **per-hop** timeout does not enforce a total deadline—three hops can multiply the budget. Enforce an overall deadline using `Clock`/monotonic time alongside header/body limits.

Crucially, this helper is **GET-only**; never use it to auto-replay mutating POSTs. Where contracted POST redirects are permitted, write explicit cases for `307/308` body preservation and idempotency.

## 15. Testing Redirects Against a Real HTTPS Server

To test HTTP redirects, responses must come from a **real server**. A Mockito mock returning `307` proves nothing about whether the client sends a second request, preserves method/body, or leaks headers.

### Adding Two Routes to the HTTPS Fixture

Inside `LocalHttpsFixture.start()` from section 8, register **before calling `server.start()`**:

```java
// GET or POST /move307 returns a relative Location.
server.createContext("/move307", exchange -> {
    exchange.getResponseHeaders().set("Location", "/target");
    exchange.sendResponseHeaders(307, -1);
    exchange.close();
});

// Destination actually reads method/body from the second HTTP request.
server.createContext("/target", exchange -> {
    String method = exchange.getRequestMethod();
    String requestBody = new String(
        exchange.getRequestBody().readAllBytes(),
        StandardCharsets.UTF_8);
    String result = method + "|" + requestBody;
    byte[] bytes = result.getBytes(StandardCharsets.UTF_8);
    exchange.sendResponseHeaders(200, bytes.length);
    try (var out = exchange.getResponseBody()) {
        out.write(bytes);
    }
});
```

This is an **extension** to the HTTPS test server, not a standalone file. When integrating, keep the local certificate SAN/truststore from earlier sections and import `StandardCharsets`.

### JDK Client `Redirect.NEVER`: Does Not Send a Second Request

```java
HttpClient noRedirect = HttpClient.newBuilder()
    .sslContext(TestTls.clientContext(
        "tls/client-truststore.p12",
        "changeit".toCharArray()))
    .followRedirects(HttpClient.Redirect.NEVER)
    .build();

HttpRequest request = HttpRequest.newBuilder(
        server.uri("/move307"))
    .timeout(Duration.ofSeconds(2))
    .POST(HttpRequest.BodyPublishers.ofString("order=123"))
    .build();

HttpResponse<String> first = noRedirect.send(
    request, HttpResponse.BodyHandlers.ofString());
assertThat(first.statusCode()).isEqualTo(307);
assertThat(first.headers().firstValue("Location"))
    .contains("/target");
```

**Proven:** the HTTP client received the `307` and `Location` over TLS, and `NEVER` did not auto-follow. To prove `/target` was never called, add a **server-side request counter** and assert 0; status alone could be fooled by a misconfigured endpoint returning `307` later.

### JDK Client `Redirect.NORMAL`: 307 Preserves Method and Body

```java
HttpClient follow = HttpClient.newBuilder()
    .sslContext(TestTls.clientContext(
        "tls/client-truststore.p12",
        "changeit".toCharArray()))
    .followRedirects(HttpClient.Redirect.NORMAL)
    .build();

HttpResponse<String> result = follow.send(
    request, HttpResponse.BodyHandlers.ofString());
assertThat(result.statusCode()).isEqualTo(200);
assertThat(result.body()).isEqualTo("POST|order=123");
```

**Proven:** with the tested JDK HTTP client version and settings, same-origin HTTPS `307` sent a second request preserving method and body. This test does not prove Apache HttpClient 5, Spring `RestTemplate` with another factory, or WebClient Reactor Netty share the exact same policy.

### Essential Redirect Matrix

| Scenario | Source response | Mandatory oracle |
|---|---|---|
| Relative Location | `307 Location: /target` | Correct origin/path, POST/body preserved when following is allowed |
| `303` after POST | `303 Location: /result` | GET to result when policy permits following |
| `301/302` POST | Method may change per transport | Record exact behavior; do not infer from `307` |
| Cross-origin | `302` to different host/port | No Authorization/cookie leak; rejected if not allowlisted |
| HTTPS → HTTP | `302 Location: http://...` | No downgrade when policy forbids it |
| Redirect loop | A → B → A | Stops at hop limit/cycle detection; never hangs |
| Missing Location | `302` lacking Location | Controlled error; never calls random URL |
| Redirect to internal endpoint | `Location` uses private/internal IP | SSRF policy rejects outside allowlist |
| Non-replayable body | `307` + streaming request body | Must not auto-resend unreplayable publishers; clear error/handling |

## 16. Redirects and Bearer Tokens: Inspecting Requests Arriving at the Destination

For clients carrying `Authorization: Bearer ...`, measure **whether the destination server received the header**, not just the final client status. A solid test setup:

1. HTTPS server A returns `302` or `307` with `Location` pointing to server B on another dynamic port.
2. Server B records method, path, and **header names** alongside a synthetic marker, never storing real tokens.
3. Client uses its real redirect policy and sends a request with synthetic token `integration-token`.
4. If policy forbids cross-origin, assert client **never sends a request to B**.
5. If a business case allows cross-origin redirects, assert exactly which credentials are stripped or regenerated per allowlist rather than forwarding all headers blindly.

An **origin** comprises scheme, hostname, and effective port. Two endpoints sharing a hostname on different ports are **different origins**. In CI, two HTTPS servers both bound to `127.0.0.1` on distinct dynamic ports suffice to test port-level same-origin policies.

When redirects happen before caller code sees `Location`—such as an auto-following client bypassing application checks—validating **only the initial URL** is insufficient. Enforce policy at the transport layer or disable auto-follow and handle redirects explicitly.

### Avoid "Fixing" Test Failures by Weakening Security

If a staging provider returns a redirect outside the allowlist, the test must **FAIL with sanitized target details** so the team reviews the contract. Never add wildcard hosts, switch to `Redirect.ALWAYS`, or disable TLS verification just to make the request succeed.

## 17. What Is HTTP/1.1 Connection Reuse Really?

With HTTP/1.1, client and server can keep a TCP connection open after one request and reuse it for subsequent requests, cutting TCP/TLS handshake cost and latency. Keep in mind:

- HTTP/1.1 enables **persistent connections** by default unless either peer closes; do not treat `Connection: keep-alive` as a 100% guarantee of reuse.
- Connections are reused only when **route, proxy, TLS identity, protocol, and state** allow. Different hostnames do not share a connection by default.
- Response bodies must be **fully consumed or closed via the proper API**; leaving an `InputStream` open prevents sockets from returning to the pool in many implementations.
- Servers can close connections after idle timeouts, `Connection: close`, restarts, or network faults.
- Clients keep **multiple connections** per concurrency/pool limits; reuse does not mean "only one connection for the whole app."
- Under HTTP/2, one connection carries multiple concurrent streams; request counts do not map 1:1 to TCP sockets.

```mermaid
sequenceDiagram
    participant App as Application
    participant Pool as Shared HTTP client / pool
    participant Inv as HTTPS Inventory
    App->>Pool: Request A
    Pool->>Inv: TCP + TLS handshake (connection #1)
    Pool->>Inv: HTTP/1.1 GET A
    Inv-->>Pool: 200 + body (connection stays open)
    Pool-->>App: Read full body, return connection to pool
    App->>Pool: Request B same origin
    Pool->>Inv: HTTP/1.1 GET B on connection #1
    Inv-->>Pool: 200 + body
    Pool-->>App: Return connection to pool
```

Never instantiate a new `HttpClient`/`RestClient`/Apache `CloseableHttpClient` per request and expect pooling to work. Depending on transport, creating a new client spins up separate executors, DNS caches, pools, and TLS sessions. Manage clients or connection managers **as bean lifecycles**, shared appropriately per provider/security policy and closed cleanly when the application context shuts down.

### Connection Reuse Differs from TLS Session Resumption

Opening a new TCP connection while TLS session resumption shortens the handshake **is not** TCP socket reuse. Tests counting full TLS handshakes do not automatically prove socket reuse; tests counting TCP accepts do not verify session caches or client auth rotation.

### How Connection Reuse Can Distort TLS Test Results

If a server swaps its certificate after request A, request B may not validate the new certificate when reusing an **already-handshaken connection**. To test a new certificate, force a **new TLS handshake** instead of merely hitting the same URL again.

## 18. Pooling and Resource Limits

An HTTP client may configure total max connections, per-route limits, idle eviction, max connection lifetime, pending acquisition queues, and timeouts. **Parameter names and semantics depend on transport**; never assume JDK HttpClient, Apache HttpClient 5, Reactor Netty, and OkHttp expose identical knobs.

| Setting | What it controls | Risk when misconfigured |
|---|---|---|
| Max total connections | Total managed sockets | Too low queues requests; too high exhausts file descriptors/upstream |
| Max per route/host | Concurrent sockets to one provider | Bottleneck or overloads provider |
| Acquire/pending timeout | Waiting for a free pooled socket | Infinite waits or slow failure responses |
| Connect timeout | Time to establish TCP/proxy socket | Hangs when provider is unreachable |
| Response/read timeout | Waiting for headers/body per transport | Stalled provider ties up threads/sockets |
| Max idle time | How long unused connections stay open | Stale sockets and memory/FD leaks |
| Max connection lifetime | Maximum socket age in pool | Sockets outlive server rotation |
| Validate after inactivity | Checks for stale socket pre-reuse where supported | First request after idle hits reset |
| TLS session cache | Speeds handshakes on new sockets | Can mask cert changes if test measures wrong phase |
| HTTP/2 max streams | Concurrent streams per socket | Queuing/GOAWAY or non-HTTP/1.1 bottlenecks |

**Not all of these knobs are exposed on JDK HTTP Client's public builder.** When explicit per-route pool limits, leased/pending metrics, and eviction policies matter, Apache HttpClient 5 can be more convenient; whenever changing transports, re-run redirect/TLS/response-handling tests.

### Pooling Alone Does Not Prevent Overload

If a service receives 200 concurrent requests while max per-route is 10, 190 requests queue up. The pool caps open sockets, yet **does not guarantee callers get replies before their deadlines**. Pair pools with queue/acquire timeouts, concurrency budgets, bounded retries/circuit breakers, and load shedding aligned to SLOs.

## 19. Configuring and Observing a Connection Pool with Apache HttpClient 5

Spring `RestClient` can run on Apache HttpClient 5 via `HttpComponentsClientHttpRequestFactory`. Unlike mocking `InventoryClient`, this keeps real HTTP transport while exposing **leased/available/pending** connection stats from the pooling manager.

### Illustrative Lifecycle-Managed Pool Code

```java
import java.net.URI;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManager;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManagerBuilder;
import org.apache.hc.core5.pool.PoolStats;
import org.springframework.http.client.HttpComponentsClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

PoolingHttpClientConnectionManager pool =
    PoolingHttpClientConnectionManagerBuilder.create()
        .setMaxConnTotal(8)
        .setMaxConnPerRoute(2)
        .build();

try (CloseableHttpClient apache = HttpClients.custom()
        .setConnectionManager(pool)
        .build()) {
    RestClient client = RestClient.builder()
        .requestFactory(
            new HttpComponentsClientHttpRequestFactory(apache))
        .build();

    URI health = URI.create(
        "http://127.0.0.1:" + localHttpPort + "/health");
    for (int i = 0; i < 3; i++) {
        String result = client.get()
            .uri(health)
            .retrieve()
            .body(String.class);
        assertThat(result).isEqualTo("healthy");
    }

    PoolStats stats = pool.getTotalStats();
    assertThat(stats.getLeased()).isZero();
    // With an HTTP/1.1 server keeping connections open and fully read bodies,
    // you can also assert stats.getAvailable() >= 1.
}
```

**Requirements:** this snippet needs JUnit/AssertJ imports, Apache HttpClient **5.x**, Spring Framework support for `HttpComponentsClientHttpRequestFactory`, and a local HTTP server returning `healthy` on dynamically assigned `localHttpPort`. Plaintext **HTTP connections only measure pooling**—never cite them as TLS evidence. For HTTPS pooling, configure TLS trust/hostname checks on the Apache connection manager and test separately.

Closing `CloseableHttpClient` at scope end frees the pool here. In Spring Boot production, `CloseableHttpClient` is typically a **singleton bean with a shutdown lifecycle** rather than created inside each method. When asserting `getAvailable()`, control server keep-alive: if the server closes proactively, available can be 0 even though the client works properly.

### Can You Measure TCP Reuse Directly?

In a simple HTTP/1.1 test server, handlers can record `exchange.getRemoteAddress().getPort()` per request. Two requests observed on the **same remote TCP port** within the same lifetime support socket reuse. However:

- A client may legitimately open a new connection if the server closed or idle time expired.
- Proxies/NATs can decouple server-observed remote ports from client sockets.
- HTTP/2 streams share connections, yet JDK `HttpsServer` does not represent HTTP/2.
- Pool metrics `leased`, `available`, and server accept counts measure different things—pick the right oracle.

A test targeting **pool reuse under stable server keep-alive** can assert accepted connections ≤ a small threshold. Ordinary API contract tests should not fail just because a TCP port changed while both sides obeyed the contract.

### Testing for Connection Leaks

A high-value scenario:

1. Server returns responses with sizable bodies; client calls multiple times, including error responses.
2. Tests always **consume/close response bodies**, or explicitly cancel on timeout.
3. After requests finish, assert `leased` returns to 0 promptly; zero unclosed streams.
4. Confirm subsequent requests still succeed even with a low per-route pool cap.

With raw Java `HttpClient` using `BodyHandlers.ofInputStream()`, callers must close the body stream. With `BodyHandlers.ofString()`, the body is read fully before returning, simplifying reuse tests in small examples. With reactive WebClient, consume/release bodies per Reactor Netty rules and avoid fire-and-forget subscriptions that drop lifecycle management.

## 20. Pool Saturation, Stale Connections, and HTTP/2

### Pool Saturation

Suppose per-route max is 2, the server takes 1 second per request, and the client fires 10 concurrent requests. Expected behavior:

- Two requests hold leased connections.
- Eight requests wait in the pending queue.
- Some requests hit acquire/request deadlines and fail cleanly.

If a test checks only `status=200` for one call, it never catches overload. Integration tests should observe pending/leased metrics, wait durations, response statuses, and load-shedding rules per acceptance criteria.

### Stale Pooled Connections After Idle

A server may close an idle socket before the client notices. The next request hits `Connection reset` or opens a fresh socket; the client may retry **only if safe** and supported by the transport. Practical test:

1. Warm a connection and confirm the first request succeeds.
2. Server actively closes the socket or injects a reset on the route.
3. Send a second request on the reused client (do not create a new client).
4. Observe bounded retry/reconnect; for GETs, recovery after reconnect may be expected per policy; for POSTs, never replay uncontrollably.
5. Verify the pool leaks zero leased connections after failure.

To ensure you actually test **stale reuse**, verify the socket stayed pooled before the server closed it; if the server always sends `Connection: close`, you only tested opening new connections.

### HTTP/2 Multiplexing

Under HTTP/2, one connection carries multiple concurrent requests as streams. HTTP/1.1 rules like "max per-route = concurrent requests" no longer translate 1:1. Verify:

- ALPN actually negotiated `h2` instead of silently falling back to HTTP/1.1.
- Stream concurrency across one or more connections per client/server settings.
- Request cancellation, GOAWAY, stream resets, and connection-level failures.
- Timeouts and retries aligned to stream vs. connection failures.

If production uses HTTP/1.1, do not force HTTP/2 just because a library supports it; pick the protocol matching your architecture and test what actually runs.

## 21. Timeout Budgets for External Service Calls

A Spring MVC request may call Inventory over HTTPS, PostgreSQL, and write an outbox. To respond within SLA, budget **total time** rather than setting a timeout on only one layer.

Hypothetical 1,200 ms budget:

```text
Total API budget:                        1,200 ms
  Request validation + routing:             80 ms
  DNS / connect / TLS:                     250 ms
  Inventory response:                      400 ms
  PostgreSQL transaction:                  300 ms
  Serialization / safety margin:           170 ms
```

These numbers are **illustrative only**, not universal SLOs. If a client follows 3 redirects with `timeout=2s` per hop, a single call can exceed 1,200 ms several times over. Adding retries makes overruns worse.

### Separating Each Timeout Type

| Timeout/failure | When it occurs | What to verify |
|---|---|---|
| DNS failure/timeout | Cannot resolve host | Controlled failure, no infinite retry |
| Connect timeout | TCP/proxy fails to connect | Bounded failure before deadline |
| TLS handshake timeout | TCP open, TLS stalls | Transport timeout configured, resources freed |
| Read/response timeout | Server received request, delays headers/body | Threads/connections not held forever |
| Pool acquisition timeout | No free connection | Fail fast/load-shed or bounded queue |
| Redirect chain timeout | Multiple hops burn budget | Overall deadline not reset per hop |
| Total request timeout | Overall call hits deadline | Zero retries past remaining time |

**Common oversight:** `connectTimeout` in Java clients is not `readTimeout`; a reused connection may skip TCP connect altogether. With Spring `RestClient`, verify `JdkClientHttpRequestFactory.setReadTimeout(...)` or your transport's equivalent is configured for your version.

### Slow-Server Tests Must Measure the Real Boundary

Let the HTTPS test server accept the request and **delay the response** while the client enforces a finite timeout. Repeatable pattern:

- Server handler signals a `CountDownLatch` once the request arrives, then waits on another latch or controlled delay.
- JUnit submits the request via `Future`, waits for the arrival latch before observing the timeout.
- Assert an exception caused by `HttpTimeoutException`/transport response timeout and verify total elapsed time respects CI-tolerant budgets.
- In `finally`, release latches and shut down responses/servers cleanly so workers never hang.

Simply calling `Thread.sleep(1000)` on the test thread does not slow down the provider. And a server-returned `503` is an HTTP response **distinct** from a transport timeout—test both separately.

## 22. Retry + Redirect + Connection Reset: Risk of Duplicate Calls

A client cannot tell whether the provider processed a request before the connection reset. Consider a charge-creation POST:

```mermaid
sequenceDiagram
    participant A as Payment client
    participant P as Payment provider
    A->>P: POST /charges, idempotency-key K
    P->>P: Persist charge successfully
    P--xA: TCP reset before response reaches client
    Note over A: Unknown whether provider committed
    A->>P: Retry POST with same K per policy
    P-->>A: Returns existing charge / identical result
```

**Never** infer from `IOException` that the provider never saw the request. For side-effecting mutations, retry only when idempotency is supported, the request body is replayable, the server deduplicates, and the client preserves the **same idempotency key** per operation.

| Request type | Normally safe to retry? | Conditions |
|---|---|---|
| Read-only GET | Often yes, bounded | No hidden side effects, deadline and rate limits respected |
| Contractually idempotent PUT | Possibly, bounded | Re-applies identical state with appropriate conditional headers |
| DELETE | Depends on contract/status | Handle 404/204 and dependent side effects |
| Resource-creating POST | **Not by default** | Idempotency key / durable server deduplication |
| POST via 307/308 | With caution | Body/method/credentials preserved per policy, destination approved |
| TLS certificate validation error | Never blindly auto-retry | Fix trust/identity/config or controlled rotation policy |

### `Retry-After` and Circuit Breakers

Servers can return `429` or `503` with `Retry-After`. Clients must bound retries/backoff, respect total deadlines, and distinguish which statuses are retryable per contract. Circuit breakers stop hammering dead providers, yet do not automatically provide valid business fallbacks. Tests must verify *attempt counts*, *request IDs*, and *side effects*, not only final success.

## 23. Proxies, DNS, NAT, and Network Zones

An HTTP client in a host JUnit JVM and one inside an application **container** may require different URLs:

| Where is the client? | Where is the HTTPS server? | Endpoint to use |
|---|---|---|
| Host JUnit JVM | JDK `HttpsServer` on same host | `https://127.0.0.1:<dynamic-port>` with matching IP SAN |
| Host Spring Boot | WireMock/Testcontainers HTTPS server | `server.getHost()` + `server.getMappedPort(...)` or API-provided URL |
| Spring Boot in Docker network | HTTPS container on same Docker network | Network alias + **internal port**, cert SAN for alias name |
| Spring Boot behind corporate proxy | External provider | Proxy settings, HTTPS CONNECT, appropriate trust rules |
| CI runner with outbound blocked | Staging provider | Local unit/HTTP tests run here; live integration in separate pipeline |

**Never confuse `localhost` inside a container with the host or another Redis/PostgreSQL container.** When connecting to `https://inventory-mock:8443` over a Docker network, the certificate needs `SAN=DNS:inventory-mock` (or matching DNS name); a cert with only `127.0.0.1` fails hostname verification even when container routing works.

### HTTP CONNECT Through Proxies

For HTTPS URLs, a client may send `CONNECT host:port` to an HTTP proxy to establish a tunnel, then run TLS inside that tunnel. Direct tests against a local HTTPS server **do not verify** proxy auth, proxy allowlists, proxy-side DNS resolution, or proxied connection reuse. If production mandates a proxy, add an integration scenario with a real test proxy and matching TLS inspection/CA rules.

### DNS Changes Across Deployments

A connection pool can keep sockets open to an old IP even after DNS updates. A test that "changes DNS and calls again" proves nothing if the client reuses a socket; control when new connections open and test resolver/TTL policies. From a local IP test, **never** claim real provider DNS failover was tested.

## 24. Combining Real TLS Client with Orders API and PostgreSQL

To prove Spring Boot **actually uses the configured HTTPS adapter**, build an integration scenario spanning:

```mermaid
flowchart LR
    JT["JUnit TestRestTemplate"] -->|"HTTP to RANDOM_PORT"| API["Orders Spring MVC"]
    API --> S["Real OrderService"]
    S --> I["Real InventoryClient / RestClient"]
    I -->|"Verified TLS"| H["Test HTTPS server"]
    S --> R["Real OrderRepository"]
    R --> P[("PostgreSQL Testcontainers")]
    S --> O[("Outbox table")]
```

With this setup, only the **production Inventory provider** is replaced by a test-owned HTTPS server; Spring adapters, TLS trust/hostname checks, HTTP methods/headers, and business services remain real. Unlike `@MockitoBean InventoryClient`, this fails whenever certificates go untrusted, base URLs break, redirect policies misbehave, or responses fail to decode.

### Adding an Endpoint to the Local HTTPS Server

In `LocalHttpsFixture.start()` before `server.start()`, add a mock provider handler:

```java
server.createContext("/api/inventory/", exchange -> {
    String path = exchange.getRequestURI().getPath();
    boolean correctMethod = "GET".equals(
        exchange.getRequestMethod());
    boolean hasSku = path.length() >
        "/api/inventory/".length();

    if (!correctMethod || !hasSku) {
        exchange.sendResponseHeaders(400, -1);
        exchange.close();
        return;
    }
    byte[] json = "{\"available\":true}".getBytes(
        StandardCharsets.UTF_8);
    exchange.getResponseHeaders().set(
        "Content-Type", "application/json");
    exchange.sendResponseHeaders(200, json.length);
    try (var body = exchange.getResponseBody()) {
        body.write(json);
    }
});
```

When scope includes `Authorization`/correlation headers, the handler should **capture and assert** the synthetic headers sent rather than unconditionally returning 200 and claiming auth was tested.

### Injecting Dynamic Endpoints via Spring TestContext

Assuming the project defines `POST /orders`, `OrderService`, `InventoryClient` using bean `inventoryRestClient`, and migrations creating `orders` and `outbox_events`. Test skeleton:

```java
import com.fasterxml.jackson.databind.JsonNode;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.annotation.DirtiesContext;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import java.util.Map;
import java.util.UUID;
import static org.assertj.core.api.Assertions.assertThat;

@Testcontainers
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class OrdersInventoryTlsIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("orders_it")
            .withUsername("it")
            .withPassword("it");

    static final LocalHttpsFixture inventoryHttps;

    static {
        try {
            inventoryHttps = LocalHttpsFixture.start();
        } catch (Exception e) {
            throw new ExceptionInInitializerError(e);
        }
    }

    @DynamicPropertySource
    static void endpoints(DynamicPropertyRegistry p) {
        p.add("spring.datasource.url", postgres::getJdbcUrl);
        p.add("spring.datasource.username", postgres::getUsername);
        p.add("spring.datasource.password", postgres::getPassword);
        p.add("inventory.base-url", () ->
            inventoryHttps.uri("/").toString());
    }

    @Autowired TestRestTemplate http;
    @Autowired JdbcTemplate jdbc;

    @Test
    void ordersApiCallsHttpsInventoryAndCommits() {
        String requestId = "it-" + UUID.randomUUID();
        String sku = "BOOK-001"; // Requires committed DB fixture.

        ResponseEntity<JsonNode> response = http.postForEntity(
            "/orders",
            Map.of("requestId", requestId,
                   "sku", sku, "quantity", 2),
            JsonNode.class);

        assertThat(response.getStatusCode())
            .isEqualTo(HttpStatus.CREATED);
        assertThat(response.getBody()).isNotNull();
        UUID orderId = UUID.fromString(
            response.getBody().path("orderId").asText());

        Long saved = jdbc.queryForObject(
            "SELECT COUNT(*) FROM orders " +
            "WHERE id = ? AND request_id = ?",
            Long.class, orderId, requestId);
        Long outbox = jdbc.queryForObject(
            "SELECT COUNT(*) FROM outbox_events " +
            "WHERE aggregate_id = ? AND event_type = ?",
            Long.class, orderId, "OrderCreated");

        assertThat(saved).isEqualTo(1L);
        assertThat(outbox).isEqualTo(1L);
    }

    @AfterAll
    static void closeLocalTlsServer() {
        inventoryHttps.close();
    }
}
```

**Prerequisites and limitations:** this is an educational code skeleton, **not compiled/executed** in a concrete repository. It requires application classes, DTOs, DB migrations, and a **committed SKU fixture** matching your schema; the snippet does not seed `BOOK-001` or assume a fixed `Products` table structure. It needs an `inventoryTls` bean pointing to the test truststore, a server certificate with IP SAN `127.0.0.1`, and Spring/JUnit/Jackson/JDBC/AssertJ/Testcontainers on the runtime classpath.

Because `@SpringBootTest(RANDOM_PORT)` handles HTTP on server threads, **do not put `@Transactional` on the test hoping to roll back server-committed rows**. Use unique request IDs, per-scenario cleanup, or disposable PostgreSQL containers; with class-scoped containers, `@DirtiesContext` prevents cached contexts from hitting stopped endpoints.

### Evidence and Gaps

| Observation | Accurate conclusion |
|---|---|
| API returns `201` from dynamic-port server | HTTP request traversed Spring MVC/server |
| HTTPS stub logs Inventory GET | Adapter sent real request over TLS to test server |
| Dedicated TLS test rejects untrusted cert | Client actually rejects untrusted chains |
| PostgreSQL has order/outbox for request ID | Real service/DB persisted rows on happy path |
| No Kafka broker/consumer in test | **Cannot** conclude events were published/consumed |
| Inventory HTTPS stub always returns `available=true` | **Cannot** conclude production provider compatibility across all responses/statuses |

To catch Inventory redirect bugs in the real app, add `307/303/cross-origin` scenarios to this HTTPS stub and assert **real RestClient bean** behavior. Pure JDK `HttpClient` tests in section 15 prove only that the chosen transport behaves that way; if app wiring swaps transports, add an **application integration test** hitting the same route.

## 25. Testing TLS Misconfigurations Inside the Spring Application Context

Run the HTTPS fixture with two independent contexts/scenarios:

| Scenario | Setup | Expected |
|---|---|---|
| Valid test certificate | Truststore trusts server; SAN matches URL | `InventoryClient` receives response |
| Untrusted certificate | Client truststore lacks CA/server cert | TLS handshake fails; service maps error per contract |
| SAN mismatch | Trusted chain, URL hostname differs from SAN | Hostname verification fails, HTTP handler not invoked |
| Expired certificate | Signed chain past validity window | Handshake fails under active verification policy |
| mTLS missing client cert | Server requires client certificate | Handshake fails; no protected side effects |
| TLS downgrade redirect | HTTPS server sends `Location: http://...` | Rejected when policy forbids downgrade |
| Client trust rotation | Server swaps to new cert/CA, client reloads per design | New connection accepts/rejects per policy |

**Never introduce order dependency:** the wrong-truststore case must not share a singleton HTTP client holding a pooled TLS connection from the valid-truststore case and assume it will re-handshake. Create independent clients/`SSLContext`s or force new connections so failures genuinely stem from TLS validation.

### Observing HTTP Side Effects

If the handshake aborts before the request is sent, the server HTTP handler **must record zero request bodies**. However, TLS handshaking did occur at the transport layer, so socket accept/TLS error logs may appear. If tests only assert HTTP `500` from Orders API, you cannot tell TLS failures apart from DNS, timeout, or upstream `500`s; inspect cause chains or test probes without logging secrets.

## 26. Risk-Based HTTP Client Test Matrix

Projects do not need to run every network scenario on every pull request. Yet you must know **what is proven and what remains at risk** to set appropriate gates by service criticality.

| ID | Scenario | Condition/fault | Oracle | Not yet proven |
|---|---|---|---|---|
| `HTTP-01` | Valid HTTPS | Matching truststore + SAN | TLS + GET 200/valid body | Live provider |
| `HTTP-02` | Untrusted CA | Client truststore differs from server cert | Handshake fails before HTTP handler | Hostname mismatch if CA failed first |
| `HTTP-03` | Wrong SAN | Trusted cert, different hostname | Handshake fails for right reason | mTLS client certs |
| `HTTP-04` | Valid mTLS | Valid server and client certs | Request reaches server handler | Certificate rotation |
| `HTTP-05` | mTLS missing client cert | Server requires client auth | Handshake fails | Production provider ACLs |
| `HTTP-06` | 307 redirect | Same-origin HTTPS, replayable POST | Destination receives POST + intact body | Cross-origin policy |
| `HTTP-07` | 303 redirect | POST receives `303` | GET after redirect if permitted | 301/302 behavior across other libraries |
| `HTTP-08` | Cross-origin Location | Two local HTTPS ports | Rejected or no credential leak | Out-of-test proxy policy |
| `HTTP-09` | HTTPS → HTTP redirect | Location points to plaintext | No downgrade per contract | Proxy TLS inspection |
| `HTTP-10` | Loop A→B→A | Server returns cyclic redirects | Max hops/cycle detection, no hang | Valid long chains |
| `HTTP-11` | Normal HTTP/1.1 reuse | Server keep-alive, multiple GETs | Pool leased→0, accepts/reuse match setup | HTTP/2 |
| `HTTP-12` | Stale socket | Server closes idle socket | Subsequent request reconnects within bounds | DNS failover |
| `HTTP-13` | Pool saturated | N requests > max per route | Acquire queue/timeout per policy | Production traffic patterns |
| `HTTP-14` | Slow response | Server holds response after request | Total timeout, no leaked connections | Real network packet loss |
| `HTTP-15` | TCP reset post-mutation | Server processes then closes pre-response | No blind POST retry; idempotency | Live payment provider semantics |
| `HTTP-16` | Rotate server certificate | Existing pooled connection + new connection | New handshake enforces active trust policy | Fleet-wide production rotation |
| `HTTP-17` | HTTP → DB integration | Orders API + Inventory HTTPS stub + PostgreSQL | Order/outbox committed per request ID | Kafka consumer |
| `HTTP-18` | Live provider contract | Provider-run staging/sandbox | Real contract request/response | Production SLA/incidents |

### Prioritizing by Risk

- **Mandatory early:** valid CA/SAN, rejecting wrong CA, preventing downgrades/cross-origin credential leaks, bounded timeouts.
- **Crucial under high traffic:** connection reuse/leaks, pool saturation, stale idle sockets, and bounded retries.
- **Crucial for mutations:** redirect method/body preservation, idempotency keys, and responses lost after provider commits.
- **Crucial with internal PKI:** mTLS, certificate rotation, trust material reloads, SNI.
- **Crucial for business integration:** public API → real service → HTTPS adapter → DB state.

High-cost or sandbox-dependent cases can run in dedicated pipelines, yet never use that as an excuse to drop **all** transport tests from CI.

## 27. Common Failures and Isolation Guide

| Symptom | Possible cause | What to check |
|---|---|---|
| `PKIX path building failed` | Truststore missing CA/chain, wrong trust material | Log cert chain/alias metadata without private keys, check client `SSLContext` |
| `No subject alternative names matching ...` | URL host/IP missing from SAN | Actual URL, DNS vs. IP SAN, reverse proxy/SNI |
| HTTPS works with "trust all" | TLS validation disabled | Negative CA/SAN mismatch tests must fail |
| TLS passes locally, fails in CI | Expired test cert, differing clock/JDK/truststore | Validity window, JDK runtime, test truststore bootstrap |
| Request receives 302 instead of 200 | Client does not follow redirects | Redirect policy and `Location` |
| Redirect turns POST into GET | 301/302/303 or transport rewrites | Capture method/body at target; verify status contract |
| Credentials arrive at server B | Auto-following cross-origin or shared headers | Origin checks, `Authorization` propagation |
| Redirect loop or long timeout | Unbounded hops or missing overall deadline | Redirect chain logging, max hops, per-hop vs. overall timeout |
| Passes alone, `Connection refused` in parallel | Fixed port or stopped fixture server | Dynamic ports, Spring context/cache lifecycle |
| `Connection pool shut down` | Client/pool closed while other requests active | Bean lifecycle, never use try-with-resources per request |
| `Pool timeout` despite healthy server | Leaked response bodies or low per-route limit | Leased/pending metrics, body closing, concurrency |
| First request after idle resets | Server closed stale socket | Idle eviction, stale validation, safe retries |
| Cert rotated yet old client still passes | Pooled TLS socket did not re-handshake | Force new connection, test trust material rotation |
| GET succeeds yet DB side effect wrong | Test covered only adapter with mocked service/DB | Full-path integration with PostgreSQL |
| Kafka lacks event despite HTTP 201 | Outbox publisher/consumer didn't run or failed | Dedicated broker integration, query outbox/event ID |
| JDK client test passes, Spring app fails | App uses a different request factory/transport | Inspect bean wiring and real outgoing requests |
| Budget exceeded despite `connectTimeout` | Time spent in response/pool/redirect/retries | End-to-end budget and per-stage timings |

### Collecting Layered Evidence

When a transport test fails, capture in test logs/metrics:

1. Normalized URI **without credentials** and resolved origin.
2. DNS/proxy route and TCP connect metadata outcome.
3. TLS handshake success/failure, server SAN/issuer/test alias, and negotiated protocol if available.
4. HTTP status, `Location`, and redirect hop/attempt count.
5. Pool stats `leased/available/pending` alongside request duration.
6. Outbound method, correlation ID, and **masked** idempotency key—never raw secrets.
7. Business outcomes in PostgreSQL/outbox/Kafka when within test scope.

Never log private keys, bearer tokens, raw `Authorization` headers, session cookies, or raw customer payloads to debug TLS. For certificate failures, subject/issuer/SAN/validity usually suffice to spot trust/hostname bugs; still follow internal data policies for artifacts.

## 28. Guided Hands-On Exercises

**Context:** Orders service calls Inventory over HTTPS on `POST /orders`. The client configures `RestClient` with JDK HttpClient or Apache HttpClient 5. The provider can return `307` during endpoint migrations, uses internal certificates, and occasionally closes idle sockets. Orders persists orders/outboxes in PostgreSQL while a Kafka publisher runs in the background.

### Exercise 1 — Designing the TLS Matrix

Create a dynamic-port local HTTPS server with certificate `SAN=IP:127.0.0.1` and two truststores: trust A containing the server certificate, trust B lacking it.

Tasks:

1. Connect with trust A: assert HTTP `200` and expected body.
2. Connect with trust B: assert handshake fails and the HTTP handler receives no request.
3. Generate a trusted cert with a mismatched SAN: assert hostname verification fails.
4. Explain why trust B **does not** prove SAN mismatch checking works.

**Solution direction:** chain validation and hostname checks must be tested independently; chain failures abort before hostname verification. Never use trust-all/allow-any-host to "fix" tests.

### Exercise 2 — Redirects and Credential Protection

Server A accepts `POST /reserve` with body `{"sku":"BOOK-001"}` and returns `307 Location: /reserve-v2`. Server B on another port returns `302 Location: http://127.0.0.1:...`.

Tasks:

1. With `Redirect.NEVER`, assert A returns `307` and zero requests reach target.
2. With a policy allowing **same-origin 307**, assert target receives POST with intact body.
3. With `303`, verify target receives GET per policy.
4. On redirects to another port or plaintext HTTP, assert the policy rejects them.
5. Attach a synthetic marker bearer token to verify no token leaks to unauthorized targets.
6. Set up A→B→A and verify hop limit/cycle detection.

**Solution direction:** redirect status, origin, and transport policy all shape behavior. Never assert just "eventually returned 200," which masks credential leaks or method changes.

### Exercise 3 — Why Is a Connection Reuse Test Flaky?

A developer sends two GETs using two `new HttpClient` instances and asserts the server accepts one TCP connection; the test intermittently fails.

Explain why:

- Creating new clients creates separate pools; no reuse is possible.
- Servers may close sockets or idle timeouts may expire.
- TLS session resumption is not TCP connection reuse.
- Client/HTTP version and server keep-alive must be controlled in tests.
- Choose pool metrics/accept counts in controlled fixtures instead of assertions coupled to out-of-scope infrastructure.

**Fix task:** use one shared client/pool bean, read full bodies, send sequential requests, and record pool leased/available stats and server accepts. If testing resource leaks, assert `leased` returns to 0 after consuming responses; if testing reuse, control HTTP/1.1 keep-alive and inter-request timing.

### Exercise 4 — Timeouts and POST Retries

A provider commits a charge yet drops the TCP socket before the response reaches the client. Auto-retrying can double-charge if the provider lacks idempotency.

Requirements:

1. Build a test HTTP server recording side effects keyed by idempotency key.
2. Send `POST`, drop the response, and observe client failure.
3. Retry only when contract allows while preserving the idempotency key.
4. Assert total **logical charges** equals one—not merely HTTP attempt count.
5. Enforce an overall deadline covering retries and redirect hops.

**Solution direction:** a network exception after POST is an **unknown outcome**; never assume the server did nothing. Idempotency must live in the provider/server or durable storage, not solely in client retry loops.

### Exercise 5 — Full-Path HTTP → HTTPS Inventory → PostgreSQL

Write a `@SpringBootTest(RANDOM_PORT)` using PostgreSQL Testcontainers, the HTTPS Inventory fixture, and `@DynamicPropertySource` passing dynamic base URLs. Do not mock `InventoryClient` or `OrderRepository`.

Oracles:

- Inventory server proves it received exact HTTP method/path/synthetic headers.
- TLS client validates the right CA and hostname.
- Orders API returns the contracted response.
- PostgreSQL has exact order/outbox rows linked by `requestId`.
- Do not claim Redis/Kafka work unless actually exercised.

**Extension task:** swap the HTTPS server cert for an untrusted certificate; verify Orders API commits no order when Inventory cannot be checked per policy. Verify contract-aligned exception mapping rather than asserting generic `500`.

### Exercise 6 — TLS Certificate Rotation

When the server swaps certificate A for B while the client holds a pooled TLS connection, design a test:

1. First request over connection A succeeds.
2. Force a new connection and test behavior with B.
3. When B is outside the truststore, the new handshake fails even if the old connection survived briefly.
4. Update the truststore and trigger transport reload/recreation per design.
5. Force another new connection and assert success when B has valid SAN/CA.

**Solution direction:** never treat a request over a warmed connection as proof the new certificate is trusted; this is a **handshake boundary** problem.

### Exercise 7 — Reviewing Client Configuration

Inspect the flawed snippet:

```java
HttpClient client = HttpClient.newBuilder()
    .followRedirects(HttpClient.Redirect.ALWAYS)
    .connectTimeout(Duration.ofSeconds(30))
    .build();
// New client created on every HTTP request inside the service.
// Payment POST lacks an idempotency key; no overall deadline.
```

Propose fixes:

- Share the client via bean lifecycle rather than creating per request.
- Use `Redirect.NEVER` or an allowlist policy capping hops and forbidding HTTPS downgrades.
- Manage truststore/hostname verification without trust-all.
- Bound request, pool/acquire, and response deadlines within budget.
- Retry only safe operations with confirmed idempotency.
- Test against real TLS servers, not just Mockito exceptions.
- Emit diagnostic metrics/logs free of secrets.

### Hands-On Acceptance Criteria

| Area | Evidence required |
|---|---|
| TLS | Positive and negative trust/hostname cases against a real HTTPS server |
| Redirects | Status/method/body/Location, allowed origins, and credential isolation |
| Connection reuse | Shared client, pool lifecycle, transport-appropriate metrics or connection identity |
| Timeouts | Bounded deadlines across connect/response/pool/redirects/retries |
| Retries/idempotency | Zero duplicate side effects when responses are lost |
| Spring integration | Real beans/request factories, dynamic endpoints, PostgreSQL oracles |
| CI isolation | Dynamic ports, test cert lifecycles, cleanup, zero secret exposure |
| Scope | Clear statement of what is and is not verified relative to live providers and messaging |

## 29. Operating HTTP Client Suites in CI

For TLS, redirect, and connection reuse tests, **repeatability** matters just as much as assertion count. Tests can pass locally and fail in CI if test certs expire, `localhost` differs from container hostnames, redirect targets hardcode ports, or HTTP clients close while final requests are still running.

### Isolation Principles

| Resource | Organization | What not to do |
|---|---|---|
| Local HTTPS server | Bind loopback + port `0`; read URI post-startup | Hardcode `localhost:8443` across parallel tests |
| Test certs and truststores | SAN matching test hostnames, synthetic CA, valid lifetime | Copy production private keys into test resources |
| SSL contexts | Per-provider/test scenario, hostname verification intact | Global trust-all or altering JVM-wide SSL defaults |
| HTTP client/pool | Clear lifecycle; close on test/class/context end | Instantiate per request or close mid-flight |
| Redirect targets | Dynamic ports and separate request journals | Point to uncontrolled external providers |
| Proxies/fault injectors | Reset in `finally`, isolated endpoints | Let one fault break unrelated suites |
| PostgreSQL/Redis/Kafka | Testcontainers lifecycles aligned with Spring contexts | Stop class A's container while class B reuses context |
| Request/event IDs | Synthetic and unique per scenario | Share idempotency keys across independent tests |
| Spring profiles | Explicit TLS/client factory/timeout test config | Accidentally run JDK locally and another transport in CI |
| Diagnostic artifacts | Metadata/diffs with secret redaction | Log tokens/cookies/private keys/raw customer bodies |

### Why Inspect Test Reports and Configuration Traces?

If a test is named `HttpsHandshakeIT` yet CI reports **0 tests executed**, it proves nothing. After runs, inspect JUnit reports and real behavior:

- Which test classes/methods executed; were any skipped?
- Did the HTTPS server start and bind a dynamic port cleanly?
- Is Spring's request factory JDK, Apache, or another transport?
- Did negative TLS trust/hostname cases **actually fail where expected**?
- On redirects, did the target server receive the request and synthetic credential marker?
- On pools, did `leased` connections return to zero after responses/exceptions?
- In full-path tests, did the database persist the exact committed state?

### Illustrative Run Commands

If configured with Maven Failsafe for `*IT` classes:

```bash
./mvnw "-Dit.test=HttpsTrustIT" verify
./mvnw "-Dit.test=OrdersInventoryTlsIT" verify
```

If configured with a Gradle `integrationTest` task:

```bash
./gradlew integrationTest --tests "com.example.http.HttpsTrustIT"
./gradlew integrationTest --tests "com.example.orders.OrdersInventoryTlsIT"
```

These commands are **illustrative examples for learners**, not commands run during authoring. Maven `verify` may run other checks before Failsafe; Gradle tasks and package names must match the real project. Check output to confirm the targeted classes actually executed.

### Failure Report Template for Transport Tests

```text
Test: InventoryTlsIT.untrustedCertificateIsRejected
Boundary: InventoryClient -> test HTTPS server
Transport: JDK HttpClient / JdkClientHttpRequestFactory
Target: https://127.0.0.1:<dynamic-port>/api/inventory/BOOK-001
Expected: SSL validation rejects unrelated test CA
Observed: ... exception type and sanitized cause chain ...
Certificate: test alias, issuer, SAN, validity (no private key)
Redirect policy: NEVER
Pool: leased=..., pending=...
Not proven: production provider, Kafka consumer, DNS failover
```

This is a **formatting template**, not an actual test run. In production logs, hostnames or aliases may also be sensitive; follow organizational data-handling policies. Never print Authorization headers or tokens in failure output.

## 30. End-of-Lesson Checklist

- [ ] Identified the exact boundary under test: adapter mapping, TCP/TLS, redirects, pool, or full API → DB flow.
- [ ] When claiming HTTPS coverage, tests use a **real** TLS server rather than just Mockito exceptions.
- [ ] Truststores and server keystores keep distinct roles; server private keys are never given to clients.
- [ ] Test server certificates carry SANs matching the exact DNS/IP the client calls.
- [ ] Tests cover both valid chains **and** untrusted chains.
- [ ] Hostname mismatch tests run independently of unknown-CA failures.
- [ ] Never use trust-all or allow-any-host to force tests green.
- [ ] When mTLS is required, tests cover valid, missing, and untrusted client certificates.
- [ ] When SNI/ALPN/HTTP/2 are needed, test servers support those exact protocols.
- [ ] Java `HttpClient`/Spring `RestClient` use the intended `SSLContext` and request factory.
- [ ] JDK client defaults are not blindly assumed for Apache HttpClient, Reactor Netty, or `RestTemplate`.
- [ ] Clients are reused across their lifecycle rather than spawning new pools per request.
- [ ] Redirect policies are explicit; never assume every `3xx` must be followed.
- [ ] `301/302/303/307/308` method/body differences are tested per contract.
- [ ] Relative `Location` resolution and absolute/cross-origin targets are verified.
- [ ] HTTPS downgrades, redirect loops, and out-of-allowlist targets are rejected per policy.
- [ ] Authorization/cookies/signed headers never leak to unauthorized origins.
- [ ] Mutating POSTs do not auto-retry or follow redirects blindly without idempotency.
- [ ] Connection reuse is verified with appropriate socket/pool evidence, distinct from TLS resumption.
- [ ] Response bodies/streams are consumed or closed properly with zero leaked leased connections.
- [ ] Idle/stale connection and pool saturation tests use finite timeouts.
- [ ] HTTP/2 multiplexing is not measured via HTTP/1.1 socket-count assumptions.
- [ ] Connect/read/acquire/overall timeouts fit the total API budget; retries/redirect hops never reset budgets infinitely.
- [ ] Certificate rotation is tested on **new connections**, not only warmed TLS sockets.
- [ ] Dynamic ports, Docker aliases, SNI hostnames, and certificate SANs align across JVMs/containers.
- [ ] Fault injectors/HTTPS servers clean up in `finally`/`@AfterAll` without breaking parallel tests.
- [ ] Spring TestContext cache never points to stopped servers/containers.
- [ ] When business writes are in scope, PostgreSQL state is verified by request ID post-response.
- [ ] HTTPS stubs are never claimed as production provider proof, nor outbox rows as Kafka consumer proof.
- [ ] CI confirms tests actually executed, logs are sanitized, and TLS/redirect/client policy changes are reviewed.

## 31. Summary

**TLS, redirects, and connection reuse are core parts of HTTP client integration behavior**, not low-level details you can infer from Mockito returning valid JSON. TLS tests must verify certificate chains, hostnames, and real mTLS/SNI requirements; redirect tests must inspect what actually reaches the destination, whether methods/bodies mutate, and whether credentials leak; connection reuse tests must track socket/pool lifecycles and distinguish HTTP/1.1 from HTTP/2.

In Spring Boot, exact behavior depends on the HTTP transport and `ClientHttpRequestFactory`. Configure trust, redirects, timeouts, pooling, and retries **at the right layer**, run test HTTPS servers on dynamic ports, and assert both happy and failure paths. When combined with Orders API, PostgreSQL, or Kafka, continue verifying **committed business state and consumer side effects** at each boundary rather than treating a single HTTP `200` as end-to-end proof.

**Self-reflection questions:** If a certificate is trusted yet has the wrong SAN, will your client reject it? If a server returns `307` pointing elsewhere, where do the POST body and bearer token go? If a pooled socket closes between two requests, does the client recover within deadline without duplicating mutations? Answering these with **integration tests that observe real behavior** rather than guessing from annotations gives you a solid foundation for safe, reliable HTTP client suites in CI.
