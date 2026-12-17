# Distinguishing TLS Errors, Proxy Errors, and Application Errors

A Java HTTP client calls `https://inventory.example.com/v1/stock` and fails. Logs may show `SSLHandshakeException`, `PKIX path building failed`, `407 Proxy Authentication Required`, `502 Bad Gateway`, `HttpTimeoutException`, or a JSON decoding error. Calling everything an "HTTP client error" leads engineers to fix the wrong layer: raising timeouts when a certificate is invalid, retrying forever when a proxy requires auth, or disabling TLS verification to hide a configuration defect.

This lesson belongs to the **TLS and Proxies** chapter of module `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`, targeting reliable HTTP client design on **Java 21**, **Spring Framework 6.1/Spring Boot 3.3**, **JDK HttpClient**, **Spring RestClient/WebClient**, and **Apache HttpClient 5**. We will separate TLS errors, proxy errors, and application errors using **request phase, actual received response, and failure origin**, alongside timeouts, retries, security, observability, and anomalous network testing.

**Core principle:** not every error when calling an HTTPS URL is a TLS error; not every `502` proves a corporate proxy failed; and handshake failures occurring before HTTP usually **have no origin status code**.

## 1. Five Layers for Diagnosing Outbound HTTP

A direct HTTPS request typically traverses:

```mermaid
flowchart TD
    A["App prepares URI, headers, method"] --> B["DNS: resolve hostname"]
    B --> C["TCP connect:443"]
    C --> D["TLS handshake + verify certificate/hostname"]
    D --> E["HTTP request and response"]
    E --> F["Read body, decode, business validation"]
```

When traversing an **HTTP forward proxy**, a proxy negotiation phase is added:

```mermaid
flowchart TD
    A["Java HTTP client"] --> B["Select proxy / bypass rule"]
    B --> C["TCP connect to HTTP proxy"]
    C --> D["CONNECT origin.example.com:443"]
    D --> E{"Proxy grants tunnel?"}
    E -->|"407/403/502 or network error"| X["Proxy negotiation failure"]
    E -->|"200 Connection Established"| F["TLS handshake to origin through tunnel"]
    F --> G["HTTP request to origin"]
    G --> H["HTTP response and decode"]
```

This diagram assumes the proxy only relays the tunnel. If the enterprise enables **TLS inspection**, the TLS peer and certificate received by the client may belong to an authorized intermediary. With an **HTTPS proxy**, a separate TLS connection to the proxy occurs **before** `CONNECT`.

| Phase | Example errors | Origin HTTP status yet? |
|---|---|---|
| DNS | `UnknownHostException` | No |
| TCP connect | `ConnectException`, connect timeout | No |
| HTTP proxy negotiation | `407`, `CONNECT` denied, tunnel error | No; may have proxy response |
| TLS handshake | `SSLHandshakeException`, certificate error | No, if origin TLS did not finish |
| HTTP exchange | `400`, `401`, `429`, `500`, `503` | Yes, response from an HTTP hop |
| Response body/codec | Mid-stream reset, invalid JSON schema | Status may already have arrived |
| Business logic | Order not found, validation failure | Depends on API contract |

**Ask three questions:** which phase was reached? Was there an HTTP response? If yes, which hop sent it?

## 2. What Do TLS Errors Mean?

TLS guarantees transport confidentiality/integrity and peer identity authentication. A Java HTTP client refuses to proceed if the server certificate, protocol version, or mTLS policy is incompatible.

Common TLS failures:

| Symptom | Possible cause | Right action |
|---|---|---|
| `SSLHandshakeException` + `PKIX path building failed` | Cannot build trust chain to trusted CA | Check issuer, intermediate cert, truststore |
| `CertificateExpiredException` | Certificate expired | Check clock; rotate certificate properly |
| `CertificateNotYetValidException` | Certificate not yet within validity window | Check system time and issuance cycle |
| Hostname mismatch / SAN mismatch | Name in URL absent from cert identity | Fix hostname/cert SAN; never disable verify |
| `SSLProtocolException` | Incompatible TLS protocol or corrupt record | Check TLS versions/peer diagnostics |
| TLS alert `handshake_failure` | Handshake failed for any of several reasons | Inspect logs on both sides, policy/ciphers/client cert |
| TLS alert `certificate_required` | Peer wants a client certificate | Check mTLS client keypair and target hop |
| SNI/ALPN negotiation failure | Virtual host or protocol mismatch | Check hostname, TLS routing, HTTP/1.1–HTTP/2 |
| `SSLException` after handshake | TLS record error, reset, or peer close | Distinguish stream/transport vs. TLS session failure |

**Never assume a certificate expired just because the exception is `SSLHandshakeException`.** That is a broad exception family. Inspect the cause chain, safely loggable certificate details, SNI/hostname, truststore, and peer logs.

### 2.1. Truststore, Keystore, and mTLS

- **Truststore** holds trust anchors/CAs used to verify **peer** certificates.
- **Keystore holds private key and certificate chain** allowing the client to prove identity in mTLS.
- **Proxy username/password** are HTTP proxy authentication, not a TLS private key.
- **Origin Bearer token** is an API access credential, not a TLS certificate.

Example:

```text
Origin URL:
  https://inventory.example.com

Certificate SAN:
  DNS:stock.internal.example
  DNS:warehouse.internal.example

Trust chain: valid
Hostname match: NO

Conclusion: peer identity must be rejected,
even though the CA itself may be trusted.
```

The right fix is calling an endpoint hostname listed in the certificate or reissuing the certificate with the matching SAN. **Never switch to trust-all or disable hostname verification.**

### 2.2. TLS Inspection in Corporate Networks

A corporate proxy may decrypt and inspect HTTPS under an approved policy. It generates a certificate for the origin name signed by an internal CA and opens a TLS session to the client.

Things to verify:

1. Is the proxy authorized by the organization for TLS inspection on this route?
2. Which CA issued the certificate Java received?
3. Is that corporate CA approved to sit in the application's truststore?
4. Does the SAN still match the origin hostname?
5. Is there end-to-end mTLS to the origin requiring an inspection **bypass**?
6. Does certificate pinning or security policy preclude inspection?

**Arbitrarily importing a CA into a truststore expands the trust boundary**—it is never a harmless "network fix."

## 3. Proxy Errors: When Is a Request Blocked Before Origin TLS?

A proxy handles authentication, domain allowlists, routing, quotas, or `CONNECT` tunneling. A proxy failure does not imply the origin is broken.

Example HTTPS over HTTP proxy:

```http
CONNECT inventory.example.com:443 HTTP/1.1
Host: inventory.example.com:443
```

If successful, the proxy may respond:

```http
HTTP/1.1 200 Connection Established
```

**This is `CONNECT`'s 200, not HTTP 200 from the inventory API.** Only after this message does the client begin the TLS handshake to the origin inside the tunnel.

When the proxy demands auth:

```http
HTTP/1.1 407 Proxy Authentication Required
Proxy-Authenticate: Basic realm="corporate-proxy"
```

HTTP 407 asks for proxy credentials. Never send the origin Bearer token in `Proxy-Authorization`, and never substitute the proxy password for the origin's `Authorization`.

### 3.1. Proxy Failures to Distinguish

| Symptom | Possible meaning | Check |
|---|---|---|
| TCP connect refused to proxy host | Proxy service/port unreachable | Host, port, firewall, proxy DNS |
| `407 Proxy Authentication Required` | Missing or invalid proxy creds/challenge | Authenticator, scheme, secret rotation |
| `403` during `CONNECT` | Proxy policy forbids connection | ACL, hostname/port, bypass |
| `502` from proxy | Proxy failed to obtain valid upstream response | Proxy logs, proxy-side DNS/route/TLS |
| `504` from proxy/gateway | Intermediary timed out waiting on upstream | Gateway latency/timeouts, origin |
| Proxy abruptly closes tunnel | TCP reset/EOF | Proxy limits, idle timeout, network |
| Proxy redirects to portal | Captive proxy/policy | Endpoint route and trusted network |
| Internal host misrouted to proxy | Broken bypass/`no_proxy` | `ProxySelector`/route planner |

**An HTTP 502 alone does not prove the corporate proxy failed.** CDNs, API gateways, or origin reverse proxies can also emit `502`. Check route, hop/source, and access logs/traces.

### 3.2. CONNECT 407 Might Not Surface as an HttpResponse in the App

HTTP clients normally handle `CONNECT` internally. If `CONNECT` gets `407`/`403`/`502`, callers of `send(...)` or `retrieve()` **may receive a tunnel/proxy negotiation exception** without any response object carrying an origin status.

Therefore a classifier cannot merely inspect:

```java
if (response.statusCode() == 407) {
    // Does not cover all CONNECT failure paths.
}
```

Inspect exceptions/causes or transport-layer telemetry, and when available record **proxy status separately from origin response status**.

### 3.3. HTTP Proxy vs. HTTPS Proxy

- **HTTP proxy:** client–proxy link is typically unencrypted TCP HTTP; HTTPS origins go via `CONNECT` then origin TLS.
- **HTTPS proxy:** client must establish TLS **to the proxy** before `CONNECT`, followed by TLS to the origin.
- **TLS-inspecting proxy:** terminates and re-originates TLS; trust boundaries and peer identities change.

With an HTTPS proxy, **two separate TLS failures at two distinct hops** are possible. During investigation, distinguish whether proxy cert validation or origin cert validation failed.

## 4. When Do HTTP/Application Errors Occur?

If an HTTP response reaches the application, transport worked well enough to deliver a status. HTTP status represents the contract result of an HTTP hop—not a TCP/TLS exception name.

| HTTP status | Typical interpretation | Action |
|---|---|---|
| `400 Bad Request` | Invalid request syntax/contract | Fix URI, query, headers, body |
| `401 Unauthorized` | HTTP resource authentication failed | Check origin token/credentials |
| `403 Forbidden` | Not authorized | Check permissions/policy; identify hop |
| `404 Not Found` | Resource not found | Check contract and identifier |
| `409 Conflict` | Conflicting business state | Reconcile state/idempotency |
| `412 Precondition Failed` | Precondition such as `If-Match` failed | Check concurrency/ETag |
| `422 Unprocessable Content` | Syntactically valid body rejected semantically | Schema/business validation |
| `429 Too Many Requests` | Rate limited | Respect `Retry-After`/quota/deadline |
| `500 Internal Server Error` | Server failure | Monitor upstream; conditional retry |
| `502 Bad Gateway` | Gateway/proxy encountered upstream error | Diagnose originating hop |
| `503 Service Unavailable` | Temporarily unavailable | Backoff and `Retry-After` |
| `504 Gateway Timeout` | Gateway missed upstream response deadline | Do not call it a local client timeout |

### 4.1. Origin 401 vs. Proxy 407

- **401** concerns authentication for the HTTP resource at the origin or an origin-side gateway.
- **407** concerns proxy authentication, typically accompanied by `Proxy-Authenticate`.
- **`Authorization` and `Proxy-Authorization`** have distinct scopes.

If Inventory API returns `401` after TLS succeeds, refreshing the origin OAuth token per policy makes sense. If proxy `CONNECT` returns `407`, refreshing Inventory's Bearer token usually **fixes nothing**.

### 4.2. Application Errors Can Happen Even with Status 200

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"sku":"SKU-100","available":"unknown"}
```

If the DTO expects `available` as an integer, JSON deserialization fails or breaks the contract. Here TLS and HTTP routing succeeded, yet the **body/contract** is invalid.

Never blindly trigger network retries on decoding errors; they are typically persistent schema or upstream payload bugs.

## 5. DNS and TCP Failures Are a Separate Category

Do not lump DNS/TCP failures under TLS or proxy simply because the URL is HTTPS.

### DNS Failure

Java can throw `UnknownHostException` when a needed hostname fails to resolve. Yet through a proxy:

- The client normally resolves the **proxy hostname** to open TCP.
- The proxy may resolve the origin hostname.
- A proxy-side origin DNS failure may surface as `502` or a proxy exception rather than a client-side `UnknownHostException`.

Check **which hop actually performs DNS resolution**.

### TCP Connect Failure

`ConnectException` indicates connection refused or TCP setup errors. When connecting to a proxy, that reflects the route to the proxy; when direct, the route to the origin.

Never confuse connect timeout with:

- Proxy `CONNECT` timeout.
- TLS handshake timeout.
- HTTP response timeout.
- HTTP `504 Gateway Timeout` returned by a gateway.

Do not increase `connectTimeout` when a certificate chain is untrusted: the handshake will still fail.

## 6. Decision Tree to Classify Errors by Phase

```mermaid
flowchart TD
    A["HTTP client call fails"] --> B{"Received HTTP response from API/gateway?"}
    B -->|"Yes"| C{"Have status and body?"}
    C -->|"401/403/400/422"| D["HTTP auth/authorization/contract"]
    C -->|"429/5xx"| E["HTTP rate limit/server/gateway"]
    C -->|"2xx yet decode failed"| F["Decode / application contract"]
    C -->|"Other"| G["Handle per API contract"]
    B -->|"No"| H{"Which phase failed?"}
    H -->|"DNS / TCP"| I["Network route/connect"]
    H -->|"Proxy CONNECT/auth"| J["Proxy negotiation"]
    H -->|"TLS handshake"| K["TLS certificate/identity/protocol"]
    H -->|"Local timeout"| L["Acquire/connect/handshake/response"]
    H -->|"Body stream / reset"| M["Transport I/O; headers may have arrived"]
    H -->|"Unknown"| N["UNKNOWN; gather more evidence"]
```

A solid classifier should:

1. Prioritize **observed HTTP responses** when a status is present.
2. Walk the **cause chain**, not only the outermost message.
3. Capture **proxy route** and failing phase when transport instrumentation exists.
4. Omit `http.status_code` when the request fails before HTTP.
5. Distinguish **local timeouts** from HTTP 408/504.
6. Avoid attributing source solely from status 502/504.

With streaming responses, the client can receive status 200 and hit a mid-body reset. Record **observed status 200 plus body I/O failure**, rather than logging a complete 200 response.

## 7. Java 21 JDK HttpClient: Direct and Proxied Calls

### 7.1. Direct HTTPS

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofMillis(700))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

HttpRequest request = HttpRequest.newBuilder(
                URI.create("https://inventory.example.com/v1/stock"))
        .timeout(Duration.ofSeconds(2))
        .header("Accept", "application/json")
        .GET()
        .build();

HttpResponse<String> response =
        client.send(request, HttpResponse.BodyHandlers.ofString());

System.out.println("Status = " + response.statusCode());
```

If `send()` throws before returning an `HttpResponse`, no status can be read from `response`. For instance, SSL handshake failures occur before any origin HTTP exchange starts.

### 7.2. HTTPS via HTTP Proxy

```java
import java.net.InetSocketAddress;
import java.net.ProxySelector;
import java.net.http.HttpClient;
import java.time.Duration;

HttpClient proxyClient = HttpClient.newBuilder()
        .proxy(ProxySelector.of(
                new InetSocketAddress("proxy.corp.internal", 3128)))
        .connectTimeout(Duration.ofMillis(700))
        .build();
```

This configures a fixed proxy without authentication, bypasses, truststores, or mTLS. When the origin URL is HTTPS over an HTTP proxy, the client normally runs `CONNECT` before origin TLS.

Do not assume JDK `HttpClient`, curl, Apache HC5, and Reactor Netty interpret `HTTP_PROXY`/`HTTPS_PROXY`/`NO_PROXY` alike. Check the `ProxySelector`/route planner actually wired into your **real client**.

### 7.3. Choosing the Right Credential Source

- Origin Bearer tokens authenticate to Inventory API in the origin HTTP request.
- Proxy credentials satisfy proxy authentication.
- TLS truststores hold trusted CAs.
- mTLS client keystores hold the client's private key/certificate.

Never pass proxy passwords in URI queries, never log `Authorization` or `Proxy-Authorization`, and never send origin tokens to untrusted proxies. Under corporate TLS inspection, review policies because the proxy can read app payloads after terminating TLS.

## 8. Java Exception Taxonomy and Cause Chains

| Exception | Likely association | Notes |
|---|---|---|
| `SSLHandshakeException` | TLS handshake/certificate/mTLS | Not enough alone for root cause |
| `SSLPeerUnverifiedException` | TLS peer identity | May involve peer verification |
| `SSLProtocolException` | TLS protocol | Needs alert/log context |
| `SSLException` | Other TLS failure | May be wrapped in `IOException` |
| `UnknownHostException` | DNS | Could be the proxy hostname |
| `ConnectException` | TCP connect | Verify which hop was targeted |
| `HttpConnectTimeoutException` | JDK connect timeout | Subtype of `HttpTimeoutException` |
| `HttpTimeoutException` | JDK request timeout | Not HTTP 504 |
| `SocketTimeoutException` | Socket I/O timeout | Determine phase from transport |
| `IOException` | Broad transport/proxy/stream error | Do not assume TLS automatically |
| `InterruptedException` | Caller/task interruption | Restore interrupt flag and abort |

**Ordering trap:** `HttpConnectTimeoutException` is a subtype of `HttpTimeoutException`, and SSL exceptions are subtypes of `IOException`. Catch specific types before general ones.

JDK example:

```java
import java.io.IOException;
import java.net.http.HttpConnectTimeoutException;
import java.net.http.HttpTimeoutException;
import javax.net.ssl.SSLHandshakeException;

try {
    HttpResponse<String> response = client.send(
            request, HttpResponse.BodyHandlers.ofString());

    handleHttpStatusAndBody(response);

} catch (SSLHandshakeException ex) {
    throw new TlsFailure("TLS handshake failed", ex);

} catch (HttpConnectTimeoutException ex) {
    throw new TransportFailure("Connect timed out", ex);

} catch (HttpTimeoutException ex) {
    throw new TransportFailure("Request timed out", ex);

} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
    throw new TransportFailure("Operation interrupted", ex);

} catch (IOException ex) {
    throw new TransportFailure("Network I/O failed", ex);
}
```

`TlsFailure`, `TransportFailure`, and `handleHttpStatusAndBody` are application-defined types/methods. The snippet illustrates catch ordering, not a standalone program.

### 8.1. Cause Chains Can Be Wrapped by Frameworks

A Spring client may throw `ResourceAccessException` wrapping `SSLHandshakeException` deeper in the cause chain. Reactor Netty may throw proxy-connect-specific exceptions. Never inspect only the top-level message and stop.

Minimal classifier:

```java
import java.net.ConnectException;
import java.net.UnknownHostException;
import java.net.http.HttpConnectTimeoutException;
import java.net.http.HttpTimeoutException;
import javax.net.ssl.SSLException;
import javax.net.ssl.SSLHandshakeException;

enum FailureKind {
    TLS_HANDSHAKE, TLS_OTHER, DNS,
    CONNECT_TIMEOUT, REQUEST_TIMEOUT,
    TCP_CONNECT, OTHER_TRANSPORT
}

static FailureKind classify(Throwable error) {
    for (Throwable cause = error;
            cause != null; cause = cause.getCause()) {

        if (cause instanceof SSLHandshakeException) {
            return FailureKind.TLS_HANDSHAKE;
        }
        if (cause instanceof SSLException) {
            return FailureKind.TLS_OTHER;
        }
        if (cause instanceof HttpConnectTimeoutException) {
            return FailureKind.CONNECT_TIMEOUT;
        }
        if (cause instanceof HttpTimeoutException) {
            return FailureKind.REQUEST_TIMEOUT;
        }
        if (cause instanceof UnknownHostException) {
            return FailureKind.DNS;
        }
        if (cause instanceof ConnectException) {
            return FailureKind.TCP_CONNECT;
        }
    }
    return FailureKind.OTHER_TRANSPORT;
}
```

This classifier is only a starting point: it **does not yet distinguish proxy `407`, gateway `502`, response body errors, or cancellation**. In production, add phase/route/response status checks, cycle-safe cause walking, and unit/integration tests using real exceptions from your pinned HTTP transport version.

## 9. Spring RestClient: HTTP Response Errors vs. Transport Errors

Spring Framework 6.1's `RestClient.retrieve()` converts 4xx/5xx responses into HTTP exceptions by default, while I/O problems surface via `ResourceAccessException` or appropriate wrappers.

```java
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientResponseException;
import org.springframework.web.client.ResourceAccessException;

public final class InventoryGateway {
    private final RestClient client;

    public InventoryGateway(RestClient client) {
        this.client = client;
    }

    public StockDto getStock(String sku) {
        try {
            return client.get()
                    .uri("/v1/stock?sku={sku}", sku)
                    .retrieve()
                    .body(StockDto.class);

        } catch (RestClientResponseException ex) {
            // Actual HTTP status from an HTTP hop.
            throw new InventoryHttpFailure(
                    ex.getStatusCode().value(), ex);

        } catch (ResourceAccessException ex) {
            // DNS/TCP/TLS/proxy tunnel/timeout may sit in cause.
            throw new InventoryTransportFailure(ex);
        }
    }
}
```

`StockDto` and the exception classes are application-defined. With custom `exchange(...)` or `onStatus(...)` handlers, flows and exceptions can differ.

**Never map every `ResourceAccessException` to status 503.** If TLS failed before an HTTP response, there is no origin HTTP status.

### 9.1. Apache HttpClient 5 Through an HTTP Proxy

Illustrative Spring Boot 3.3 setup:

```java
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.core5.http.HttpHost;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.HttpComponentsClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

@Configuration
public class InventoryClientConfiguration {

    @Bean(destroyMethod = "close")
    CloseableHttpClient inventoryApacheClient() {
        return HttpClients.custom()
                .setProxy(new HttpHost(
                        "http", "proxy.corp.internal", 3128))
                .build();
    }

    @Bean
    RestClient inventoryRestClient(
            RestClient.Builder builder,
            CloseableHttpClient inventoryApacheClient) {
        return builder
                .baseUrl("https://inventory.example.com")
                .requestFactory(
                        new HttpComponentsClientHttpRequestFactory(
                                inventoryApacheClient))
                .build();
    }
}
```

This template omits proxy auth, bypass, TLS/mTLS, timeouts, and pool tuning—configure them per security and upstream requirements. If some destinations go direct, do not apply a global proxy to that client without a route planner or separate clients.

`CONNECT` failures in Apache HC5 may be wrapped/represented per transport version. Test that `407`/`403` during `CONNECT` is never logged as an HTTP `401` from the origin.

## 10. Spring WebClient and Reactor Netty

With `retrieve()`, Spring `WebClient` typically emits `WebClientResponseException` for error HTTP status codes and `WebClientRequestException` for request-execution failures (transport, tunnel, DNS, TLS, timeout, etc.).

```java
import org.springframework.web.reactive.function.client.WebClient;
import org.springframework.web.reactive.function.client.WebClientResponseException;
import org.springframework.web.reactive.function.client.WebClientRequestException;
import reactor.core.publisher.Mono;

Mono<StockDto> getStock(WebClient client, String sku) {
    return client.get()
            .uri("/v1/stock?sku={sku}", sku)
            .retrieve()
            .bodyToMono(StockDto.class)
            .onErrorMap(WebClientResponseException.class, ex ->
                    new InventoryHttpFailure(
                            ex.getStatusCode().value(), ex))
            .onErrorMap(WebClientRequestException.class, ex ->
                    new InventoryTransportFailure(ex));
}
```

`StockDto` and `Inventory...` types are application-defined. When using `exchangeToMono` with custom status handlers, semantics depend on your code.

### 10.1. Reactor Netty with an HTTP Proxy

```java
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.http.client.HttpClient;
import reactor.netty.transport.ProxyProvider;

HttpClient transport = HttpClient.create()
        .proxy(spec -> spec
                .type(ProxyProvider.Proxy.HTTP)
                .host("proxy.corp.internal")
                .port(3128));

WebClient inventoryClient = WebClient.builder()
        .baseUrl("https://inventory.example.com")
        .clientConnector(new ReactorClientHttpConnector(transport))
        .build();
```

This omits proxy credentials, bypass, SSL context, timeouts, and connection pooling. When `CONNECT` fails, errors may surface as transport exceptions rather than `WebClientResponseException(407)`. Do not retry every `WebClientRequestException`, since TLS trust or proxy auth issues require fixing configuration.

## 11. Timeouts Can Occur at Multiple Phases

```text
Caller
  1) Wait on semaphore/bulkhead
  2) Wait on connection pool slot
  3) DNS and TCP connect to proxy/origin
  4) Proxy authentication and CONNECT tunnel
  5) TLS handshake
  6) Send HTTP request
  7) Wait for HTTP response headers/body
  8) Decode JSON, validate, run business logic
```

| Timeout | Meaning | Not synonymous with |
|---|---|---|
| Bulkhead wait | Waiting for admission permit | Connect timeout |
| Connection acquisition | Waiting on connection pool | HTTP 504 |
| TCP connect | Opening TCP to selected hop | TLS trust failure |
| Proxy tunnel | Waiting for `CONNECT` negotiation | Origin HTTP response |
| TLS handshake | Waiting for TLS negotiation | Application outcome |
| Response/read | Waiting for response or bytes | Server rollback |
| Business deadline | Sum across attempts/steps | Any single transport timer |

Never assume `connectTimeout` across every HTTP client includes the TLS handshake. Coverage depends on transport/version and explicit settings.

**Examples:**

- Proxy TCP unreachable: `ConnectException` to proxy.
- Proxy `CONNECT 200`, bad TLS chain: TLS error.
- TLS succeeds, API returns `503`: HTTP error.
- API returns `200`, bad JSON: contract/decode error.
- Local request timeout: exception with no HTTP status, unless a response arrived earlier.

## 12. Secure TLS Configuration and Preventing Credential Leaks

### 12.1. Never Disable TLS Verification

Wrong "fixes":

- Trusting all X.509 certificates.
- Disabling hostname validation.
- Allowing weak TLS/ciphers against policy.
- Downgrading HTTPS to HTTP without approval.
- Copying unverified truststores/CAs from the Internet.
- Logging private keys, proxy passwords, or Bearer tokens.
- Automatically retrying with an insecure client after the secure client fails.

Such workarounds allow **connections to succeed against unauthenticated peers**. For payment or user-data APIs, that leaks tokens and payloads.

### 12.2. JVM Truststore

Common JVM properties:

```text
-Djavax.net.ssl.trustStore=/secure/config/corporate-trust.p12
-Djavax.net.ssl.trustStoreType=PKCS12
```

Fetch passwords from a secret manager rather than putting plaintext in source or logged command lines. Track when `SSLContext`/clients initialize; mutating system properties after an HTTP client has started does not guarantee it picks up new TLS material.

### 12.3. mTLS and Two TLS Hops

When a client connects to an **HTTPS proxy** and tunnels to an **HTTPS origin**, two separate TLS sessions exist. If the origin demands mTLS, the origin's client certificate must be presented in the **right session**. TLS inspection can break end-to-end mTLS and requires bypass or an approved architecture.

Never try fixing `certificate_required` by entering a proxy username/password. Identify which TLS peer requested the client certificate.

### 12.4. SSRF, Redirects, and Proxy Bypass

If URIs can be influenced by users, control schemes, hosts, ports, redirects, and DNS rebinding per threat model. Proxies alone do not prevent SSRF. Enforce origin allowlists and never forward Bearer tokens across redirects to different hosts.

Specifically test whether `localhost`/internal networks actually bypass the proxy under your library's config.

## 13. Retries: Which Failures Should and Should Not Be Retried?

| Scenario | Default | Reason |
|---|---|---|
| PKIX / expired cert / hostname mismatch | **Do not retry** | Security/config issues do not self-heal in seconds |
| Proxy `407` | **Do not retry blindly** | Must fix credentials/challenge scheme |
| Proxy denies `CONNECT 403` | **No** | Policy blocks destination |
| HTTP `400`/`422` | **No** | Request/contract error |
| HTTP `401`/`403` | Usually no; bounded token refresh only | Avoid auth retry storms |
| HTTP `429` | Possibly | Honor `Retry-After`/quota/deadline |
| HTTP `502`/`503`/`504` on safe `GET` | Possibly | Bounded backoff/jitter/max attempts |
| Connect reset/timeout on safe `GET` | Possibly | May be transient |
| Local timeout after Payment `POST` | Do not auto-retry | Remote outcome may be UNKNOWN |
| JSON schema mismatch | Usually no | Payload/contract needs fixing |
| Caller cancellation | No | Caller no longer wants result |
| Local pool acquire timeout | Do not retry aggressively | Can worsen pool congestion |

**HTTP `502` or `504` does not prove the server never received or committed a `POST`.** A gateway might have forwarded the request to the origin and then lost the response. To retry side-effecting operations, use a fixed idempotency key per transaction intent per contract alongside reconciliation.

Backoff needs a cap, jitter, and max attempts. With `Retry-After`, never retry earlier than requested; if remaining deadline is insufficient, abort retries.

## 14. Structured Error Model

Designing an adapter error taxonomy:

```java
public enum FailureKind {
    DNS,
    TCP_CONNECT,
    PROXY_AUTH_REQUIRED,
    PROXY_TUNNEL,
    TLS_TRUST,
    TLS_IDENTITY,
    TLS_NEGOTIATION,
    CONNECT_TIMEOUT,
    RESPONSE_TIMEOUT,
    HTTP_AUTH,
    HTTP_RATE_LIMIT,
    HTTP_GATEWAY_OR_SERVER,
    HTTP_CONTRACT,
    RESPONSE_BODY_IO,
    DECODE,
    CANCELLED,
    UNKNOWN
}

public record OutboundFailure(
        String downstream,
        String operation,
        FailureKind kind,
        Integer originHttpStatus,
        Integer proxyConnectStatus,
        String safeMessage,
        String traceId) {}
```

Seeing `502` alone is not enough to populate `proxyConnectStatus=502`; populate it only when instrumentation genuinely captured that status during `CONNECT`. For HTTP responses after TLS, store status under a field reflecting the verified source, or `observedHttpStatus` if the hop source is uncertain.

A useful error model separates:

- **Phase:** `DNS` / `CONNECT` / `PROXY_TUNNEL` / `TLS_HANDSHAKE` / `HTTP` / `BODY` / `DECODE`.
- **Source hop:** `CLIENT` / `EXPLICIT_PROXY` / `API_GATEWAY` / `ORIGIN` / `UNKNOWN`.
- **Was there an HTTP response?** Status/headers/body per contract?
- **Is retry safe?** Based on operation, idempotency, and deadline—not `Kind` alone.
- **Is the remote outcome certain?** Especially for side-effecting `POST`s.

Never expose raw exception messages to end users if they reveal internal hostnames, sensitive URIs, or unnecessary certificate internals.

## 15. Observability: Log the Exact Phase and Preserve Source

Useful metric/trace dimensions:

| Field (illustrative) | Example | Purpose |
|---|---|---|
| `downstream.service` | `inventory` | Logical partner |
| `operation` | `get-stock` | Use case |
| `http.request.method` | `GET` | Safe/idempotent |
| `url.template` | `/v1/stock?sku={sku}` | Avoids exposing SKU |
| `proxy.name` | `corporate-egress` | Logical route |
| `failure.phase` | `tls_handshake` | Pinpoints failing phase |
| `failure.kind` | `TLS_TRUST` | Classification |
| `exception.type` | `SSLHandshakeException` | Observed class |
| `observed.http.status` | `503` if present | Actual status |
| `proxy.connect.status` | `407` if genuinely observed | Separates proxy from origin |
| `duration.ms` | `800` | Latency/timeout |
| `retry.attempt` | `1,2,3` | Retry amplification |
| `tls.peer.issuer` | `ApprovedCorpCA` | Trust root when loggable |

Field names are a suggested schema, not automatically emitted by every Java/Spring/OTel library. Never log raw `Authorization`, `Proxy-Authorization`, cookies, secret keys, customer identifiers, or payment bodies. Keep cardinality bounded with service/operation/URI-template names.

### A Good Diagnostic Record

```text
Operation: inventory.getStock
Route: Java → HTTP proxy → origin HTTPS
Failure phase: TLS handshake after CONNECT
Exception: SSLHandshakeException
Origin HTTP status: unavailable
CONNECT response: 200 (verified from transport logs)
Hypothesis: Java truststore lacks approved enterprise CA
Next step: cross-check certificate chain/SAN/truststore
Do NOT: trust-all or retry continuously
```

**Separate observed facts from hypotheses.** If `CONNECT 200` was not observed, never state it as a fact.

## 16. Practical Scenarios

### A. Java Hits PKIX While curl Returns 200

```text
Java: SSLHandshakeException: PKIX path building failed
curl: HTTP/1.1 200 OK
```

Likely causes: JVM and curl use different trust roots; curl takes a different route; or curl had TLS verification disabled (bad). Compare identical origin hostname, proxy route, issuer/SAN, system clock, and actual CA stores. Never conclude Java's library is buggy merely because curl succeeded.

### B. Proxy Returns 407 on HTTPS Call

```text
CONNECT inventory.example.com:443
→ 407 Proxy Authentication Required
→ Origin TLS has not started
```

Fix proxy authentication with the right mechanism and secret; do not refresh the origin OAuth token or import new certificates to fix `407`.

### C. CONNECT 200 Followed by SSLHandshakeException

```text
CONNECT → 200 Connection Established
TLS → SSLHandshakeException
```

The proxy tunnel opened; the error sits in the subsequent TLS handshake (or at a TLS inspection peer). Check truststore, certificate SAN, hostname, SNI, mTLS, and TLS protocol.

### D. TLS Succeeds, HTTP 503 with Retry-After

```http
HTTP/1.1 503 Service Unavailable
Retry-After: 2
```

This is an HTTP response; safe `GET`s may retry per policy after the server-specified delay if deadline remains. Do not modify CA/truststores.

### E. Payment POST Loses Response After Sending

```text
POST /payments → client sent payload
Proxy/gateway returns no response, client times out
Local outcome: UNKNOWN
```

Never assume Payment did not create the transaction. Persist the idempotency key and reconcile by payment ID/operation ID instead of submitting a brand-new transaction.

### F. Gateway Returns 504 vs. Client Timeout

```text
Case 1: HTTP/1.1 504 Gateway Timeout
        → Actual HTTP response exists

Case 2: Java HttpTimeoutException
        → Local request timeout, no origin status
```

Never assign `http.status_code=504` in Case 2.

## 17. Integration Testing and Fault-Injection Matrix

| Test | Setup | What it verifies |
|---|---|---|
| Self-signed server cert | Mock HTTPS with untrusted test CA | TLS trust failure |
| Expired cert | Expired test cert | TLS validation failure |
| Wrong hostname SAN | Host mismatches cert | TLS identity failure |
| No shared TLS protocol | Disjoint client/server versions | TLS negotiation failure |
| Missing client cert on mTLS | HTTPS server requires cert | TLS/mTLS failure |
| Valid mTLS | Matching client keystore + server truststore | HTTP exchange succeeds |
| Proxy returns `407` on `CONNECT` | Mock proxy auth | Proxy failure; no fabricated origin status |
| Proxy blocks `CONNECT` | `403`/deny | Proxy policy failure |
| Proxy cannot reach origin | `CONNECT 502` | Proxy/gateway failure |
| Proxy TCP connect refused | Proxy port has no listener | TCP failure to proxy |
| Invalid proxy DNS | Bad proxy hostname | Client-side DNS failure |
| Origin unresolvable at proxy | Proxy cannot reach origin | Gateway/proxy error or tunnel exception |
| Bad HTTPS proxy cert | TLS to proxy fails | TLS failure on proxy hop |
| Untrusted TLS inspection CA | Proxy mints substitute cert | Trust failure |
| Bypass `localhost` | Local server + proxy running | `localhost` never touches proxy |
| Origin HTTP `401` | Server returns `401` | Origin auth error |
| Origin HTTP `429`/`503` | Includes `Retry-After` | HTTP status + deadline policy |
| Gateway HTTP `504` | Complete HTTP response returned | HTTP `504`, not local timeout |
| Server delays headers | Accepts TCP then sleeps/latches | Response timeout, not connect timeout |
| TLS peer stalls handshake | Accepts TCP, never completes TLS | TLS handshake timeout/failure per transport |
| HTTP `200` JSON schema error | DTO fails deserialization | Decode/contract error |
| Reset mid-body read | Headers + partial body sent | Body I/O failure |
| Certificate rotation | Swap cert on new connections | Proper CA/hostname validation |
| Disjoint HTTP/2 ALPN | Server supports only specific version | Negotiation/fallback verified |
| Payment `POST` commits then loses response | Mock records txn then resets | Remote unknown + idempotency |

### 17.1. Tests Must Never Disable TLS Verification

Create a test CA and test certificates with valid/invalid SANs per scenario. Put the test CA in a test truststore for positive cases; never trust-all across tests because doing so **stops testing TLS identity and trust**.

Use mock proxies recording `CONNECT` counts/statuses; ensure `Proxy-Authorization` or Bearer tokens never enter test snapshots.

### 17.2. Test Timeouts at the Exact Phase

An HTTP handler accepting TCP and sleeping before sending headers **does not** test connect timeout—it tests response timeout. To test connect timeout, inject faults at TCP connect. To test TLS handshake timeout, have the server accept TCP without completing TLS. To test proxy `CONNECT` timeout, have the proxy stall negotiation. To test pool acquisition timeout, exhaust connection slots.

### 17.3. Test Leaks and Cleanup

When an HTTPS stream delivers headers then resets mid-body, the adapter must close/release the response instead of leaving the HTTP pool slot leased forever. In `WebClient` with manual `DataBuffer` handling, verify contract-compliant release. In JDK `BodyHandlers.ofInputStream`, the caller must close the `InputStream`.

## 18. On-Call Incident Triage Procedure

1. **Capture operation/trace:** downstream name, HTTP method, URI template, proxy route (no secrets).
2. **Was there a response?** Actual status, headers, and body status; separate `CONNECT` from origin responses.
3. **Inspect cause chain:** SSL, proxy, DNS, TCP, timeout, or decode.
4. **Identify the hop:** client→proxy, proxy→origin, TLS with proxy, TLS with origin, or gateway.
5. **Check config:** DNS/port, `ProxySelector`/bypass, truststore, client keystore, TLS policy, token.
6. **Check recent changes:** certificate rotation, secret rotation, proxy/firewall changes, deploys.
7. **Assess retry safety:** safe `GET`/`HEAD` vs. side-effecting Payment `POST`.
8. **Fix the right layer:** fix certificates, proxy creds, routes, or contracts—never disable TLS verification.
9. **Test on exact version:** JVM 21, Apache HC5, Reactor Netty, or active request factory.
10. **Monitor after fix:** TLS failures, proxy `407`s, HTTP `5xx`, timeouts, retry attempts, and latency.

Not every incident calls for bumping timeouts; fixing the failing phase is usually faster and safer.

## 19. Capstone Scenario: OrderService Calling Inventory, Pricing, and Payment

Three outbound adapters configured independently:

```mermaid
flowchart TB
    O["OrderService"] --> I["Inventory Gateway"]
    O --> P["Pricing Gateway"]
    O --> M["Payment Gateway"]
    I --> IP["Corporate HTTP proxy + TLS trust policy"]
    P --> PD["Direct HTTPS + HTTP retry policy"]
    M --> PM["Private route + mTLS + idempotency"]
    IP --> IA["Inventory API"]
    PD --> PA["Pricing API"]
    PM --> MA["Payment API"]
```

Suppose simultaneously:

- **Inventory:** TLS handshake fails because the TLS inspection proxy's CA is not yet trusted by the appropriate truststore.
- **Pricing:** HTTP `503` with `Retry-After` after TLS succeeds.
- **Payment:** `POST` sent; client hits local timeout with unknown remote outcome.

Proper actions:

1. Inventory: verify proxy route, issuer/SAN, and approved CA; never retry PKIX or use trust-all.
2. Pricing: safe `GET` can retry within limits, honoring `Retry-After` and deadline.
3. Payment: never retry with a new idempotency key; mark `UNKNOWN` and reconcile.
4. Log TLS failures, HTTP statuses, and remote-outcome uncertainty distinctly.
5. Never share a single global `catch(Exception) retry()` policy across all three.
6. Test routes, truststores, and mTLS independently and ensure Bearer/proxy credentials stay on their intended hops.

**A reliable HTTP client must know whether to fix TLS, proxy, or application before deciding whether to retry.**

## 20. Common Mistakes

| Mistake | Consequence | Right approach |
|---|---|---|
| Calling every HTTPS failure "TLS" | Wrong root cause | Inspect phase and response |
| Blaming corporate proxy for every HTTP 502 | Misidentifies source | Check hop/trace/gateway |
| Treating `407` like `401` | Sends wrong credentials | Separate proxy and origin auth |
| Treating `CONNECT 200` as API success | Misreads status | Wait for TLS + origin HTTP response |
| Using trust-all on PKIX failures | Breaks security boundary | Fix CA chain/truststore |
| Disabling hostname verification | MITM exposure | Issue cert with right SAN/hostname |
| Putting proxy password in `Authorization` | Leaks secret to origin | Use proxy-specific auth |
| Checking only `exception.message` | Misses cause chain/wrappers | Typed classification and phase |
| Recording HTTP 504 on local timeout | Corrupts metrics | Status absent when no response arrived |
| Raising connect timeout to cure PKIX | Does not solve trust | Inspect certificates |
| Retrying `407` indefinitely | Auth storm | Fail fast and fix credentials |
| Retrying `POST` response timeout blindly | Duplicate payments | Idempotency/reconciliation |
| Assuming curl and JVM share truststores | Misdiagnosis | Compare runtime/proxy/roots |
| Not testing proxy bypass | Local traffic hits proxy | `ProxySelector` tests |
| Ignoring TLS inspection | Misreads peer certificate | Identify trust boundary |
| Logging raw tokens and error bodies | Secret leak | Redact / security-safe logging |
| Sleeping server handler to test connect timeout | Tests wrong phase | Inject faults at TCP |
| Leaving response stream unclosed on error | Pool starvation | Release/close resources |

## 21. Self-Check Questions

1. Which phases does an HTTPS request pass through before decoding JSON?
2. For HTTPS through an HTTP proxy, does `CONNECT` occur before or after TLS to the origin?
3. How does HTTP `CONNECT 200` differ from API HTTP `200`?
4. Why does `SSLHandshakeException` normally lack an HTTP origin status?
5. Does `SSLHandshakeException` always mean an expired certificate?
6. What should `PKIX path building failed` prompt you to check?
7. How does a truststore differ from a client keystore?
8. Why can a certificate from a valid CA still fail with hostname mismatch?
9. How does a TLS inspection proxy alter peer identity?
10. How can an HTTPS proxy create two TLS handshakes?
11. How do HTTP `401` and `407` differ in target party and credentials?
12. Why might a Java client not return an `HttpResponse(407)` when `CONNECT` is rejected?
13. Does an HTTP `502` prove the corporate proxy failed?
14. How does HTTP `504` differ from `HttpTimeoutException`?
15. How does proxy DNS differ from origin DNS when using `CONNECT`?
16. Why doesn't `connectTimeout` always bound the entire TLS/HTTP exchange?
17. Why must you never send an origin Bearer token in `Proxy-Authorization`?
18. On which hops can mTLS failures occur with an HTTPS proxy?
19. Why does `WebClientRequestException` generally differ from `WebClientResponseException`?
20. Can Spring `ResourceAccessException` contain `SSLHandshakeException` in its cause chain?
21. If status is `200` yet JSON violates the schema, how is it classified?
22. When is retrying HTTP `503`/`429` reasonable?
23. Why should TLS trust failures never be retried automatically?
24. If a Payment `POST` times out after sending, can the client be certain the remote side didn't charge?
25. Which test proves `CONNECT 407` occurred before the origin received any request?
26. Why does a handler sleeping after TCP accept fail to test connect timeout?
27. Which metadata is needed to distinguish phase and source hop?
28. Why must you not attach `http.status_code=504` on a purely local timeout?
29. What risks can faulty proxy bypass or redirect handling create?
30. Which distinct policies do the Inventory, Pricing, and Payment gateways require?

## 22. References

- **RFC 9110:** [HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110), covering `CONNECT`, 401, 407, 502, 503, 504, and `Retry-After`.
- **RFC 9112:** [HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112), HTTP/1.1 message formatting.
- **RFC 8446:** [TLS 1.3](https://www.rfc-editor.org/rfc/rfc8446), TLS handshakes, alerts, and sessions.
- **Java SE 21:** [HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html), [ProxySelector](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/ProxySelector.html), [Authenticator](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/Authenticator.html).
- **Java SE 21 TLS:** [SSLHandshakeException](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/javax/net/ssl/SSLHandshakeException.html), [SSLContext](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/javax/net/ssl/SSLContext.html).
- **Spring Framework 6.1:** [REST clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html), including `RestClient`/`WebClient` and status handling.
- **Apache HttpClient 5:** Documentation for proxies, route planners, credentials, and TLS matching your version.
- **Reactor Netty:** [HTTP Client](https://projectreactor.io/docs/netty/release/reference/http-client.html), configuring proxies, SSL, connection pools, and timeouts.

**Key Takeaway:** **TLS errors** arise when negotiating/securing the TLS connection or verifying peer identity fails; **proxy errors** arise when route selection, `CONNECT`, proxy auth/policy, or intermediary connections fail; **application/HTTP errors** concern response status/body/contract after an HTTP exchange. DNS, TCP, timeouts, and decoding are distinct groups. Diagnose by **phase, response presence, and source hop**, never disable TLS verification, never mix proxy and origin credentials, retry per idempotency and deadlines, and test proxy tunnels, certificate trust, mTLS, responses, and anomalous network faults.
