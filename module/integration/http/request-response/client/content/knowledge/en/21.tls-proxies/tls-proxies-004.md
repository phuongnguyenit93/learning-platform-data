# SNI, ALPN, and HTTP/2 Negotiation

A Java application calls a partner API over HTTPS. On a developer machine, the request returns HTTP 200; when routed through a corporate proxy, the client uses only HTTP/1.1. Switching the address to an IP to "skip DNS" triggers a TLS certificate mismatch error. Another environment opens TLS yet returns an **HTTP/2 protocol negotiation** failure. Such symptoms are often lumped together as "SSL error," even though their root causes are completely different.

**SNI (Server Name Indication)** tells the TLS receiver **which hostname** the client wants to reach so the server can select the right configuration and certificate. **ALPN (Application-Layer Protocol Negotiation)** lets both sides choose the **application protocol** over the TLS connection, such as **h2** or **http/1.1**. **HTTP/2** is an HTTP protocol featuring binary framing, stream multiplexing, and flow control, used only when both the client and the server/hop support and negotiate it appropriately.

This lesson belongs to the **TLS and Proxies** chapter in the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module: designing reliable HTTP clients from URIs, headers, and HTTP methods/responses to authentication, timeouts, retries, and connection management; practicing JDK HttpClient, Spring RestClient/WebClient, error handling, observability, and testing anomalous networks. The focus is **SNI, ALPN, and HTTP/2 negotiation when calling services over HTTPS and proxies**.

After this lesson, you will be able to:

1. Distinguish **DNS hostname**, **SNI hostname**, **certificate SAN**, **HTTP Host / :authority**, and socket IP address.
2. Describe ClientHello, SNI, ALPN, the TLS handshake, and when HTTP/2 begins transmitting data.
3. Understand **h2**, **http/1.1**, **h2c**, and why a "prefer HTTP/2" request can fall back.
4. Configure and verify the actual protocol using **JDK HttpClient**, **Spring WebClient/Reactor Netty**, **OkHttp**, and CLI tools.
5. Analyze **forward proxies using CONNECT**, reverse proxies, TLS interception, and HTTP/2 → HTTP/1.1 hops.
6. Diagnose wrong SNI, no ALPN overlap, certificate mismatch, HTTP/2 stream resets, and proxy misconfiguration.
7. Coordinate TLS/HTTP/2 with pools, timeouts, retries, Bearer authentication, and observability without exposing credentials.
8. Design ALPN/TLS tests using a server with test certificates, measure the actual protocol, and inject deliberate faults.

> **Example Environment:** Java 17+, Spring Framework 6.x, compatible Reactor Netty, and OkHttp 4.x where test APIs are used. Syntax and options may vary by JDK version, JSSE provider, Netty TLS provider, curl/OpenSSL, and proxy. Domains ending in `example.com`/`example.test` are illustrative only. All keys, certificates, and tokens in tests must be test data; **never disable TLS verification in production**.

## 1. At Which Layers Do SNI, ALPN, and HTTP/2 Live?

An HTTPS request does not start by sending `GET`. Common sequence:

~~~mermaid
sequenceDiagram
    participant C as HTTP client
    participant DNS as DNS resolver
    participant S as TLS/HTTP server
    C->>DNS: Resolve api.example.com
    DNS-->>C: IP address
    C->>S: TCP connection to IP:443
    C->>S: TLS ClientHello: SNI=api.example.com, ALPN=[h2,http/1.1]
    Note over C,S: TLS handshake, certificate, and protocol selection
    S-->>C: TLS negotiation: ALPN=h2, matching certificate
    C->>C: Validate certificate/hostname and handshake
    C->>S: HTTP/2 connection preface + SETTINGS
    S-->>C: HTTP/2 SETTINGS
    C->>S: HEADERS stream 1: GET /v1/items, :authority=api.example.com
    S-->>C: HEADERS/DATA stream 1: 200 and body
~~~

### 1.1. Easily Confused Names

| Component | Layer | What question does it answer? | Example |
| --- | --- | --- | --- |
| **DNS hostname** | DNS / URI | Which name is looked up to find the IP to connect to? | api.example.com |
| **Socket remote address** | TCP/IP | Which IP address/port does the client connect to? | 203.0.113.20:443 |
| **TLS SNI** | TLS ClientHello | Which virtual server name does the client want? | api.example.com |
| **Certificate SAN** | X.509 + TLS validation | Is the certificate valid for the name in the URI? | DNS:api.example.com |
| **ALPN offer** | TLS handshake | Which application protocols does the client support? | h2, http/1.1 |
| **ALPN selection** | TLS handshake | Which protocol did both sides select for this connection? | h2 |
| **HTTP/1.1 Host** | HTTP/1.1 request | Which authority does the request target? | Host: api.example.com |
| **HTTP/2 :authority** | HTTP/2 HEADERS | Authority of the request/stream? | :authority=api.example.com |

These values usually align, yet are **not identical**. A DNS IP may point to a load balancer serving multiple hosts; a TLS server may use a wildcard certificate; a single HTTP/2 connection can carry many streams. Changing the **Host** header does not retroactively alter the SNI already sent during the TLS handshake.

### 1.2. Pre-Handshake vs. Post-Handshake Conditions

~~~text
Before TLS:
  URI -> DNS -> TCP.

During TLS:
  ClientHello SNI and ALPN offer.
  Server picks TLS config/certificate + ALPN.
  Client verifies certificate chain and hostname.

After TLS:
  If h2 selected: HTTP/2 preface, SETTINGS, frames/streams.
  If http/1.1 selected: HTTP/1.1 request line, headers, body.
~~~

**SNI is not HTTP Host**, **ALPN does not authenticate the user**, and **HTTP/2 does not guarantee the API returns 200**. Each layer has its own failure modes and logs.

## 2. SNI: Helping the TLS Server Pick the Right Virtual Host

On a single IP and port 443, a reverse proxy or load balancer can serve multiple domains:

~~~text
203.0.113.20:443
  api.example.com      -> certificate + HTTP route A
  billing.example.com  -> certificate + HTTP route B
  assets.example.com   -> certificate + HTTP route C
~~~

Before receiving HTTP headers, the TLS server must already choose a certificate. **SNI** is the TLS extension allowing the client to advertise the target server name right inside **ClientHello**. The server can use this hint to select the appropriate **TLS virtual host**, certificate, and policy.

### 2.1. Why Does Direct IP Access Frequently Fail?

Suppose:

~~~text
Proper URL:
  https://api.example.com/v1/items
  DNS -> 203.0.113.20
  SNI -> api.example.com
  Certificate SAN -> DNS:api.example.com

URL changed to IP:
  https://203.0.113.20/v1/items
  TCP -> same 203.0.113.20
  SNI -> DNS hostname may not be sent
  Verify hostname -> checked against IP 203.0.113.20
~~~

If the certificate lacks a matching **IP SAN**, TLS verification fails. Even when connecting over TCP to the same IP, the server may select a default certificate because it did not receive the expected SNI hostname.

**Do not fix this by disabling hostname verification.** To test a fixed IP while preserving hostname logic, use a DNS override **in test environments only** or a CLI flag supporting custom resolution, keeping the URL hostname and normal certificate validation intact.

### 2.2. SNI Selects the Server; It Does Not Authenticate Server Identity

A client can send **SNI=api.example.com**, yet a malicious server can still return a certificate for another name. The client must verify:

1. Does the certificate chain lead to a trusted anchor?
2. Is the certificate valid in date and compliant with TLS policy?
3. Does the certificate cover the hostname in the URL via SAN and the appropriate verification algorithm?
4. Are mTLS, certificate pinning, or custom enterprise policies required?

**SNI is routing information in the handshake**, not proof that the server returned the right certificate. Certificate and hostname verification remain independent and mandatory.

### 2.3. SNI and IDN Names / IP Addresses

SNI `host_name` normally represents a DNS hostname under TLS/SNI rules, not a raw IP address. For internationalized domain names (IDN), name canonicalization/Punycode/IDNA across the stack must be consistent; avoid inserting unnormalized Unicode hostnames directly into ClientHello.

When a URL uses an IP literal, many JSSE/HTTP clients omit an SNI DNS hostname; this can be valid. Do not assert "missing SNI is definitely a network error" when targeting an IP or when other ClientHello protection mechanisms are deployed.

### 2.4. Is SNI Encrypted?

In standard TLS, SNI in a traditional **ClientHello** is observable by intermediaries on the wire even though HTTP traffic after the handshake is encrypted. TLS 1.3 does not hide SNI by default. **Encrypted ClientHello (ECH)** is an additional mechanism when supported and deployed across client, server, and DNS.

Do not assume enabling TLS 1.3 hides SNI from all intermediaries, nor assume your Java/Netty/OkHttp client supports ECH automatically simply because the JDK supports TLS 1.3.

### 2.5. SNI Differs from HTTP Host and :authority

A request might carry:

~~~text
TLS SNI: api.example.com
HTTP/1.1 Host: billing.example.com
~~~

or with HTTP/2:

~~~text
TLS SNI: api.example.com
HTTP/2 :authority: billing.example.com
~~~

This situation requires an **explicit policy**. Reverse proxies may check for alignment or return **421 Misdirected Request** if a request arrives on a connection that does not match the authority. Do not introduce a mismatch to "bypass" routing or authorization; if domain fronting is ever needed, follow provider contracts and security policies rather than treating mismatched SNI and authority as valid by default.

## 3. ALPN: Choosing the Application Protocol During the TLS Handshake

**ALPN** is a TLS extension allowing client and server to agree on a mutually supported application protocol, avoiding guessing application bytes after TLS opens.

Example client preference list:

~~~text
ClientHello:
  SNI = api.example.com
  ALPN = ["h2", "http/1.1"]

Server TLS stack:
  Supported = ["http/1.1", "h2"]
  Selects = "h2" (per server policy)
~~~

The values `h2` and `http/1.1` are **ALPN protocol identifiers**, not URL paths or HTTP header values. The server chooses a mutually supported protocol according to its policy. **The client's ordering does not compel the server to choose the first item.**

### 3.1. ALPN Finishes Before the HTTP Request

After the handshake, both sides know which protocol will run over that **TLS connection**:

- If **h2** is selected, the client sends the HTTP/2 connection preface/SETTINGS and binary frames.
- If **http/1.1** is selected, the client sends the HTTP/1.1 request line + headers/body.
- If there is no overlap, behavior depends on server/transport: the handshake may fail with an ALPN error, or under compatible/legacy setups one side might proceed with HTTP/1.1 when ALPN is absent.

Never deduce "TLS handshake succeeded" means HTTP/2 was selected. Inspect the **negotiated application protocol** or **response HTTP version**.

### 3.2. Protocol Selection Scenarios

| Client offer | Server supports | Possible outcome | What to verify |
| --- | --- | --- | --- |
| h2, http/1.1 | h2, http/1.1 | **h2** when server selects h2. | Actual application protocol. |
| h2, http/1.1 | http/1.1 only | **http/1.1** if valid fallback/selection occurs. | Client fallback support. |
| h2 only | http/1.1 only | No common protocol; connection/request may fail. | ALPN and client policy. |
| http/1.1 only | Supports h2 | **http/1.1** when both allow it. | Do not blame certificates. |
| No ALPN | Legacy HTTP/1.1 server | May use HTTP/1.1. | Client stack and host policy. |
| h2 selected | Server sends HTTP/1.1 bytes | Protocol error after TLS. | Conflicting proxy/server config. |

Some servers reject TLS connections if ALPN is invalid; some h2-only clients fail instead of falling back. Never claim **every** HTTP/2 request falls back automatically in every environment.

### 3.3. ALPN Is Selected per TLS Connection

Once ALPN picks **h2**, the protocol does not switch mid-connection to HTTP/1.1 for another request on the **same connection**. Using another protocol requires a new connection or a separately designed protocol mechanism.

In HTTP/2, multiple requests are multiplexed as streams **over the same h2-negotiated connection**. Changing the URL path or headers does not rerun TLS ALPN.

### 3.4. h2, h2c, and h3 Are Different

| Name | Meaning | Typical negotiation mechanism |
| --- | --- | --- |
| **h2** | HTTP/2 over TLS. | ALPN identifier **h2** over TLS. |
| **http/1.1** | HTTP/1.1. | ALPN or compatible HTTP/1.1 mechanism. |
| **h2c** | HTTP/2 over cleartext, without TLS. | HTTP/1.1 Upgrade or prior knowledge in supported environments. |
| **h3** | HTTP/3 over QUIC, with TLS 1.3 integrated into QUIC. | ALPN for QUIC/TLS, **not h2 over TLS/TCP**. |

**h2c does not use TLS ALPN like h2.** If an internal server supports only cleartext HTTP/2, JDK HttpClient, WebClient, and OkHttp have differing support and constraints. Do not add `h2c` to a TLS ALPN list expecting the client to use HTTP/2.

HTTP/3 uses QUIC and differs at the connection transport layer; do not mistake a server returning `Alt-Svc: h3` for proof that the current TLS/TCP connection negotiated HTTP/3.

## 4. HTTP/2 After ALPN: Benefits and Critical Limits

HTTP/2 does not alter HTTP semantics: **GET is still GET, 404 is still 404, Authorization still protects resources**, yet byte framing differs from HTTP/1.1.

### 4.1. Binary Framing and Multiplexing

HTTP/2 carries multiple streams on one connection:

~~~mermaid
sequenceDiagram
    participant C as HTTP/2 client
    participant S as HTTP/2 server
    C->>S: HEADERS stream 1: GET /products/A
    C->>S: HEADERS stream 3: GET /products/B
    C->>S: HEADERS stream 5: GET /products/C
    S-->>C: DATA stream 3
    S-->>C: DATA stream 1
    S-->>C: DATA stream 5
    S-->>C: END_STREAM 3
    S-->>C: END_STREAM 5
    S-->>C: END_STREAM 1
~~~

Response streams can progress interleaved. This mitigates HTTP/1.1 application-level head-of-line blocking across requests on a connection, yet **does not eliminate TCP packet-loss head-of-line blocking** on that TCP connection.

### 4.2. HTTP/2 HEADERS, Pseudo-Headers, and Compression

A logical HTTP/2 request:

~~~text
:method = GET
:scheme = https
:authority = api.example.com
:path = /v1/products/SKU-42
accept = application/json
authorization = Bearer example-test-token
~~~

This is a **logical** representation for readability, not raw bytes you can type in telnet. HTTP/2 uses `HEADERS` frames and compresses headers with **HPACK** per specification.

Several connection-specific HTTP/1.1 headers such as `Connection`, `Keep-Alive`, `Upgrade`, and `Transfer-Encoding` are not used in HTTP/2 the same way; HTTP/2 has special restrictions, e.g. `TE` is permitted only with `trailers` in valid contexts.

Never manually inject legacy HTTP/1.1 transport headers into HTTP/2 requests. Standard HTTP/2 libraries handle pseudo-headers, framing, and HPACK; application code should focus on URI, method, content, authentication, and error mapping.

### 4.3. Stream Concurrency and Flow Control

HTTP/2 includes `SETTINGS_MAX_CONCURRENT_STREAMS`, connection/stream-level flow control, and other limits. Consequently:

- A single TCP connection can serve many concurrent in-flight HTTP requests.
- **Pool `maxConnections=4` does not mean at most 4 concurrent requests** under HTTP/2.
- Stream counts can be capped by the server.
- A large response body or slow downstream subscriber can trigger flow-control/buffering backpressure.
- **`flatMap(..., concurrency=8)`** remains useful to bound **in-flight logical HTTP operations** in a Reactor pipeline.

**HTTP/2 does not eliminate the need for bulkheads, rate limiters, timeouts, or memory bounds.** Multiplexing utilizes connections more efficiently; it does not give upstreams infinite capacity.

### 4.4. TLS Requirements and Cipher Suites

HTTP/2 over TLS enforces TLS version/cipher suite rules and restrictions to maintain adequate security. If TLS 1.2 selects a cipher suite disallowed by HTTP/2 policy, client and server may fail to use `h2` even though the TLS handshake still works for HTTP/1.1.

In production, prefer modern TLS configurations supported by the JDK/Netty/provider, typically including **TLS 1.3** where feasible. Never re-enable weak TLS/ciphers or disable certificate validation just to get `h2` selected. If a legacy enterprise provider only supports old TLS 1.2, review policy and upgrade paths.

### 4.5. GOAWAY, RST_STREAM, and Retry Safety

HTTP/2 uses `GOAWAY` to stop accepting new streams on a connection and `RST_STREAM` to cancel an individual stream. A reset stream is not automatically an HTTP 500/503; it can be a protocol/transport failure.

When retrying:

1. Determine whether the request/stream might have reached the upstream.
2. With HTTP/2 `GOAWAY`, the last stream ID helps the client transport evaluate safe protocol replayability.
3. Never retry a side-effecting `POST` merely because of an `RST_STREAM` or connection reset.
4. Use idempotency keys and reconciliation when outcomes are uncertain.
5. Cap attempts, backoff/jitter, and overall deadline.

**An HTTP request dispatched over HTTP/2 may already have been processed even if the response stream is lost.** TLS/ALPN success does not change this semantic.

## 5. Decision Chain: Do We Get h2 or Fall Back to HTTP/1.1?

An HTTP client seeking HTTP/2 passes through several conditions:

~~~mermaid
flowchart TD
    A["HTTP request to HTTPS origin"] --> B["DNS and TCP/CONNECT succeed"]
    B --> C["TLS ClientHello: SNI and ALPN"]
    C --> D{"TLS handshake, cert/hostname valid?"}
    D -->|No| E["TLS failure, no HTTP response"]
    D -->|Yes| F{"What did ALPN select?"}
    F -->|h2| G["HTTP/2 frames / streams"]
    F -->|http/1.1| H["HTTP/1.1 exchange"]
    F -->|No valid match| I["Fallback per policy or protocol error"]
    G --> J["Check HTTP status + body"]
    H --> J
~~~

Successful TCP connect does not mean ALPN has made a selection; ALPN selecting `h2` does not mean the request immediately succeeds. The certificate might fail hostname checks, HTTP/2 SETTINGS might be incompatible, a proxy might send malformed frames, or the resource server might return HTTP 401/429/503.

### 5.1. Layer-by-Layer Diagnostic Evidence

| Evidence | What you can conclude | What you cannot yet conclude |
| --- | --- | --- |
| DNS resolves an IP | You have an IP to attempt TCP. | Valid TLS cert, right SNI, or ALPN `h2`. |
| TCP connect succeeds | Socket to peer is open. | TLS handshake completed. |
| TLS handshake succeeds | Cipher/TLS version agreed and validation passed per policy. | Whether HTTP/2 was chosen without checking ALPN. |
| ALPN = `http/1.1` | HTTP/1.1 on this TLS connection. | Why `h2` wasn't chosen: client, server, or proxy. |
| ALPN = `h2` | Intent to speak HTTP/2 on this TLS connection. | Whether SETTINGS/frames completed cleanly or API returned 200. |
| HTTP response version = `HTTP_2` | HTTP client processed the response via HTTP/2 on the hop it connected to. | That backends behind a reverse proxy also use HTTP/2. |
| Proxy access log says `h2` | That specific hop used `h2` according to the proxy. | That end-to-end across all hops is `h2`. |

### 5.2. When Clients Prefer Rather Than Require HTTP/2

Many libraries offer a "prefer HTTP/2" setting rather than "enforce h2." When a server lacks `h2` support or TLS negotiation picks `http/1.1`, the request still succeeds over HTTP/1.1. In that case, seeing a `200` response **does not prove the system is using `h2`**.

If business requirements mandate HTTP/2, add **runtime assertions/monitoring on the actual protocol**, rather than toggling a flag and assuming the transport obeys. Still, enforcing `h2` everywhere can break legacy APIs behind proxies; test before locking down the policy.

### 5.3. Upgrading from HTTP/1.1 to HTTP/2

A safe rollout plan:

1. Verify whether your JDK/HTTP transport/SSL provider supports ALPN for `h2`.
2. Check whether reverse proxies/LBs/ingress properly advertise and serve `h2`.
3. Enable **HTTP/2 preferred** on a small cohort of clients.
4. Log/emit metrics for the **actual negotiated version**, not merely the requested version.
5. Monitor P95/P99, active streams, resets, `GOAWAY`, flow-control stalls, and pool metrics.
6. Test HTTP/1.1 fallback if the contract allows it.
7. Never alter business retry/idempotency policies simply because transport framing changed.

## 6. JDK HttpClient: Preferring HTTP/2 and Checking the Actual Version

`java.net.http.HttpClient` can prefer HTTP/2 via `HttpClient.Version.HTTP_2`. For HTTPS, the JDK HTTP client performs TLS and ALPN where supported by the stack.

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

HttpClient client = HttpClient.newBuilder()
        .version(HttpClient.Version.HTTP_2)
        .connectTimeout(Duration.ofSeconds(2))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

HttpRequest request = HttpRequest.newBuilder()
        .uri(URI.create("https://api.example.com/v1/items"))
        .timeout(Duration.ofSeconds(5))
        .header("Accept", "application/json")
        .GET()
        .build();

HttpResponse<String> response = client.send(
        request, HttpResponse.BodyHandlers.ofString());

System.out.println("HTTP version: " + response.version());
System.out.println("HTTP status:  " + response.statusCode());
~~~

`Version.HTTP_2` is a preference/desired version, **not an absolute guarantee** that the peer responds over HTTP/2. Inspect `response.version()`: it may be `HTTP_2` or `HTTP_1_1` depending on the actual negotiation.

### 6.1. Per-Request Version and Fallback

The JDK also supports hinting version on a single `HttpRequest`:

~~~java
HttpRequest request = HttpRequest.newBuilder()
        .uri(URI.create("https://api.example.com/v1/items"))
        .version(HttpClient.Version.HTTP_2)
        .GET()
        .build();
~~~

Per-request version can influence protocol selection, though availability still depends on server support, connection reuse, TLS/ALPN, and proxies. **Never treat `request.version()` as proof HTTP/2 was negotiated**; inspect `HttpResponse.version()`.

### 6.2. Avoid Overriding SSLParameters Unnecessarily

The JDK HTTP client normally configures TLS/SNI/ALPN parameters from the URI hostname automatically. Arbitrarily overriding `SSLParameters.setApplicationProtocols` via the builder or swapping `SSLContext` can conflict with how `HttpClient` manages ALPN across JDK versions.

In production applications, first:

- Keep the **URI hostname accurate**; never replace it with an IP literal to force routing.
- Use proper truststores/certificates, **never trust-all**.
- Use the `HttpClient.Version.HTTP_2` API and inspect actual `response.version()`.
- Customize `SSLParameters` only with good reason and tests confirming SNI, ALPN, and hostname validation stay intact.

### 6.3. Automatic SNI Based on URI Hostname

Example:

~~~text
Request URI:
  https://api.example.com/v1/items
Remote TCP IP:
  203.0.113.20
Expected TLS server name:
  api.example.com
Certificate SAN:
  DNS:api.example.com
~~~

When using a DNS override in tests, keep host `api.example.com` in the URI and change only the resolved IP; TLS still has the basis to send SNI and verify the certificate against the right hostname.

Never build a request to `https://203.0.113.20` and manually set `Host: api.example.com` hoping JSSE will check the certificate for that hostname. SNI/hostname verification and HTTP authority live at different layers.

### 6.4. Timeouts in TLS/ALPN Tests

JDK's `connectTimeout` covers only connection setup per client contract and must not be treated as an aggregate deadline covering DNS, TLS, pool, HTTP body, and all application retries. `HttpRequest.timeout` bounds a request per JDK semantics. When testing TLS handshake stalls, use a dedicated socket test or network fault injector plus an overall watchdog; distinguish TLS/certificate exceptions, connect timeouts, and HTTP timeouts.

When using `BodyHandlers.ofInputStream()`, `response.version()` may be known right after headers while the body is still unread. Close the `InputStream` and enforce a separate body deadline for large streams.

### 6.5. HTTP/2 Preference Does Not Grant HTTP Authorization

A request may use `h2` yet receive `401` from the resource server due to a missing Bearer token or `403` due to insufficient scope. ALPN does not replace OAuth authorization. Never put credentials in URLs just to diagnose HTTP/2; log protocol, status, route template, and trace ID, never `Authorization`.

## 7. Spring WebClient + Reactor Netty: Choosing HTTP/2 Over TLS

When `WebClient` uses Reactor Netty, the underlying transport governs SNI/ALPN and HTTP protocol. Example of a dedicated connector for a partner API:

~~~java
import java.time.Duration;
import io.netty.channel.ChannelOption;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.http.HttpProtocol;
import reactor.netty.http.client.HttpClient;
import reactor.netty.resources.ConnectionProvider;

ConnectionProvider provider =
        ConnectionProvider.builder("partner-api")
                .maxConnections(32)
                .pendingAcquireMaxCount(64)
                .pendingAcquireTimeout(Duration.ofSeconds(1))
                .build();

HttpClient transport = HttpClient.create(provider)
        .protocol(HttpProtocol.H2, HttpProtocol.HTTP11)
        .secure()
        .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 2_000)
        .responseTimeout(Duration.ofSeconds(5));

WebClient client = WebClient.builder()
        .baseUrl("https://api.example.com")
        .clientConnector(
                new ReactorClientHttpConnector(transport))
        .build();
~~~

`HttpProtocol.H2` requests HTTP/2 over TLS where supported; `HTTP11` stays in the list for HTTP/1.1 selection when the server lacks `h2`, depending on Reactor Netty release/provider. `secure()` enables TLS. For ALPN to work, both the TLS provider (JDK/OpenSSL) and the server must support it; certain versions or native transport setups have specific requirements.

**Lifecycle note:** the `provider` created here must be **disposed** on application shutdown, never recreated per HTTP request. In Spring, let bean/application lifecycle manage the pool. Never dispose a shared provider while other requests are still running.

### 7.1. H2-Only vs. H2 + HTTP/1.1 Fallback

~~~java
// Accept HTTP/2 over TLS only in supported transport configurations:
HttpClient h2Only = HttpClient.create()
        .protocol(HttpProtocol.H2)
        .secure();

// Allow choosing between HTTP/2 and HTTP/1.1:
HttpClient compatible = HttpClient.create()
        .protocol(HttpProtocol.H2, HttpProtocol.HTTP11)
        .secure();
~~~

If the upstream supports only `http/1.1`, **`h2Only` can fail** for lack of `h2` agreement, whereas **`compatible`** can proceed over HTTP/1.1. Pick based on your goal: **mandatory h2** or **prefer h2 with compatibility fallback**.

Never use `HttpProtocol.H2C` to represent "HTTPS HTTP/2": `H2C` is cleartext HTTP/2 with a different negotiation mechanism, not TLS ALPN `h2`.

### 7.2. Hostname, SNI, and SSL Configuration on Netty

With URL `https://api.example.com`, Reactor Netty/the TLS provider normally derives SNI and certificate checking from the remote request hostname as configured. If you build a custom `SslContext`, resolver, remote address, or connection factory, ensure:

1. TLS peer host/hostname verification uses the true **URI hostname**.
2. SNI sends the appropriate server name for virtual hosting.
3. The trust manager validates certificates per trust policy.
4. ALPN actually advertises `h2`/`http1.1` as intended.
5. Proxied connections still enforce the proper tunnel and HTTPS origin.

Never configure `InsecureTrustManagerFactory` to "fix" SNI or certificate mismatches in production. If a custom TLS provider lacks ALPN support, upgrade the provider/JDK/native library rather than dropping identity verification.

### 7.3. Pooling and Multiplexing

HTTP/2 can place many streams on one connection. If:

~~~text
flatMap(concurrency=64)
ConnectionProvider.maxConnections=8
HTTP protocol = h2
~~~

you cannot assume at most eight concurrent HTTP requests. Monitor **active streams**, connection counts, pending acquisitions, flow control, and upstream quotas. In HTTP/1.1, one connection typically handles one in-flight request at a time; HTTP/2 changes this relationship.

### 7.4. Timeouts and Retries in a Reactor Pipeline

~~~java
import java.time.Duration;
import reactor.core.publisher.Mono;

Mono<String> result = client.get()
        .uri("/v1/items")
        .retrieve()
        .bodyToMono(String.class)
        .timeout(Duration.ofSeconds(4));
~~~

`Mono.timeout(4s)` bounds the publisher from subscription; it does not replace connect/pool/TLS/read timeouts and does not prove ALPN. With retries:

~~~java
Mono<String> result = client.get()
        .uri("/v1/items")
        .retrieve()
        .bodyToMono(String.class)
        .retryWhen(retryPolicy)
        .timeout(Duration.ofSeconds(4));
~~~

`retryPolicy` is an application-defined Reactor `Retry`; placing `timeout` after `retryWhen` covers attempts and backoff within the `Mono`. For `POST`, never retry connection reset/`GOAWAY`/`RST_STREAM` merely because they are network errors; require an idempotency contract and replayable body.

### 7.5. Observing HTTP/2 in WebClient

`WebClient` abstracts the HTTP exchange, so `WebClient.ClientResponse` does not always offer a convenient method returning the negotiated HTTP protocol. When you need to assert ALPN/protocol accurately:

- Use a client transport exposing an explicit protocol API, such as JDK `response.version()` or OkHttp `response.protocol()` in tests.
- Instrument TLS ALPN via appropriate JSSE/Netty hooks.
- Have the server or reverse proxy log the **actual request protocol**.
- Enable controlled diagnostics, **never dumping Authorization headers or sensitive bodies**.

Do not assume calling `.protocol(H2, HTTP11)` justifies putting "HTTP/2 active" on a dashboard without measuring it.

## 8. OkHttp: Protocol Preference and Negotiated response.protocol()

OkHttp supports HTTP/2 and coordinates protocol selection via TLS/ALPN where supported by the platform. You can explicitly list preferred protocols:

~~~java
import java.io.IOException;
import java.util.List;
import java.util.concurrent.TimeUnit;
import okhttp3.OkHttpClient;
import okhttp3.Protocol;
import okhttp3.Request;
import okhttp3.Response;

OkHttpClient client = new OkHttpClient.Builder()
        .protocols(List.of(Protocol.HTTP_2, Protocol.HTTP_1_1))
        .followRedirects(false)
        .connectTimeout(2, TimeUnit.SECONDS)
        .readTimeout(5, TimeUnit.SECONDS)
        .callTimeout(8, TimeUnit.SECONDS)
        .build();

Request request = new Request.Builder()
        .url("https://api.example.com/v1/items")
        .get()
        .build();

try (Response response = client.newCall(request).execute()) {
    System.out.println("Negotiated protocol: " + response.protocol());
    System.out.println("HTTP status: " + response.code());
    if (response.body() != null) {
        String body = response.body().string();
        System.out.println("Body length: " + body.length());
    }
}
~~~

`Response.protocol()` reflects the exchange's actual protocol per OkHttp; `client.protocols()` is only the configured preference list. An HTTP/2 response returns `Protocol.HTTP_2`; fallback returns `Protocol.HTTP_1_1`. Never assume HTTP/2 merely because the request succeeded.

**In production**, do not print raw bodies containing PII. Measuring body length in the example only illustrates reading and closing the response; real applications must bound body sizes, validate schemas, and redact sensitive fields.

### 8.1. OkHttp Connection Reuse and Host Coalescing

HTTP/2 can allow connection reuse under specific conditions, including valid certificates, DNS/IP, protocol, and security constraints verified by OkHttp. **Never enable pooling/coalescing by disabling hostname verification**, as doing so can send `Authorization` to the wrong endpoint.

When an API spans multiple subdomains or sits behind a CDN/load balancer, connection reuse means fewer TLS handshakes than HTTP requests. **Do not expect SNI to be sent again per HTTP/2 stream**; SNI belongs strictly to the TLS connection's handshake.

### 8.2. OkHttp EventListener for Observing Stages

OkHttp `EventListener` exposes callbacks such as:

~~~text
dnsStart / dnsEnd
connectStart / secureConnectStart / secureConnectEnd / connectEnd
connectionAcquired / connectionReleased
requestHeadersStart / requestHeadersEnd
responseHeadersStart / responseHeadersEnd
responseBodyStart / responseBodyEnd
callEnd / callFailed
~~~

When a connection is reused, DNS/connect/TLS callbacks may not fire on **every** call. To measure TLS/ALPN handshakes, use a fresh client or connection in a controlled test; never rely on a call reusing an existing connection to assert that new SNI was sent.

### 8.3. Do Not Force HTTP/2 to Bypass Authentication

HTTP/2 still transmits `Authorization`/`Cookie` headers per HTTP semantics; changing protocols never mints tokens or grants permissions. Send **Bearer tokens** only to the right origin/audience, never forwarding them across redirects or custom interceptors targeting other hosts.

## 9. Using JSSE SSLSocket to Inspect SNI and ALPN at the Handshake Layer

When studying TLS directly, you can use `SSLSocket` to run a **handshake diagnostic** without sending HTTP:

~~~java
import java.net.InetSocketAddress;
import java.util.List;
import javax.net.ssl.SNIHostName;
import javax.net.ssl.SSLParameters;
import javax.net.ssl.SSLSocket;
import javax.net.ssl.SSLSocketFactory;

String host = "api.example.com";
int port = 443;

try (SSLSocket socket = (SSLSocket)
        SSLSocketFactory.getDefault().createSocket()) {

    SSLParameters parameters = socket.getSSLParameters();
    parameters.setServerNames(List.of(new SNIHostName(host)));
    parameters.setApplicationProtocols(
            new String[] { "h2", "http/1.1" });
    parameters.setEndpointIdentificationAlgorithm("HTTPS");
    socket.setSSLParameters(parameters);

    socket.connect(new InetSocketAddress(host, port), 2_000);
    socket.setSoTimeout(5_000);
    socket.startHandshake();

    System.out.println("TLS protocol: "
            + socket.getSession().getProtocol());
    System.out.println("ALPN selected: "
            + socket.getApplicationProtocol());
}
~~~

**This is only a TLS probe, not an HTTP/2 client.** If the socket reports ALPN `h2`, you **cannot** then write raw HTTP/1.1 strings like `GET / HTTP/1.1` onto that socket; you would have to implement the HTTP/2 preface/framing/HPACK or use a standard HTTP client library.

`EndpointIdentificationAlgorithm("HTTPS")` and the default trust manager ensure the handshake enforces JSSE hostname/certificate validation. Never remove the hostname verification line to force a test with a misnamed certificate to pass. If connecting to an IP to test a different hostname, adjust socket/peer-host creation and carefully verify security semantics rather than merely changing SNI.

### 9.1. What Does getApplicationProtocol() Return?

Depending on the handshake and JSSE provider, `SSLSocket.getApplicationProtocol()` returns the selected protocol string, an empty string when no ALPN selection occurred, or an API-lifecycle-appropriate state. Call it only **after `startHandshake()` succeeds** for clear interpretation.

If the probe sees `h2` while another HTTP client uses `http/1.1`, compare:

- Same hostname/IP/port/proxy?
- Same TLS versions/cipher policy?
- Same ALPN offer/order and SSL provider?
- Same client certificate/truststore?
- Reusing a previously negotiated connection?

### 9.2. Do Not Turn a Probe into Production Code

A raw TCP/TLS socket probe lacks **HTTP connection pooling, retries, status handling, redirects, streaming response cleanup**, and business observability. Use the probe to diagnose TLS/ALPN issues, then fix your primary HTTP transport configuration rather than copying probe code to hand-roll an HTTP/2 client.

## 10. Forward Proxy: HTTP CONNECT Builds a TLS Tunnel

When an application in a corporate network must traverse a **forward proxy**, the HTTPS sequence may look like:

~~~mermaid
sequenceDiagram
    participant C as Java HTTP client
    participant P as Forward proxy
    participant O as api.example.com
    C->>P: TCP to proxy
    C->>P: CONNECT api.example.com:443 HTTP/1.1
    P-->>C: 200 Connection Established
    Note over C,O: TCP tunnel through proxy
    C->>O: TLS ClientHello via tunnel: SNI=api.example.com, ALPN=[h2,http/1.1]
    O-->>C: TLS handshake and ALPN=h2
    C->>O: HTTP/2 HEADERS/DATA via tunnel
    O-->>C: HTTP/2 response via tunnel
~~~

In a **non-decrypting CONNECT tunnel**, the proxy merely opens a tunnel; the TLS handshake and ALPN between client and **origin** happen **inside the tunnel**. HTTP/1.1 `CONNECT` to the proxy **does not mean the HTTPS connection to the origin is forced down to HTTP/1.1**.

### 10.1. Two Different Protocols Can Coexist

~~~text
Client -> Proxy:
  CONNECT api.example.com:443 HTTP/1.1

Inside tunnel Client -> Origin:
  TLS ALPN = h2
  HTTP/2 GET /v1/items
~~~

If a tool logs `CONNECT HTTP/1.1`, that is the control protocol on the **proxy hop**, not proof of the HTTP application protocol **inside the tunnel**. Analyze each connection layer accurately.

### 10.2. Proxy Authentication Differs from Origin Authentication

~~~http
CONNECT api.example.com:443 HTTP/1.1
Host: api.example.com:443
Proxy-Authorization: Basic example-encoded-proxy-credential
~~~

`Proxy-Authorization` is for the forward proxy; `Authorization: Bearer ...` is for the resource API inside the HTTPS tunnel. Never send the origin access token in `Proxy-Authorization`, and never send proxy credentials in `Authorization` to the origin.

The proxy may return **407 Proxy Authentication Required**, which is a proxy response—not a **401** from the resource server. If proxy configuration is wrong, do not rotate OAuth access tokens trying to "fix 407."

### 10.3. JDK HttpClient Through a Proxy

~~~java
import java.net.InetSocketAddress;
import java.net.ProxySelector;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

HttpClient client = HttpClient.newBuilder()
        .proxy(ProxySelector.of(
                new InetSocketAddress("proxy.example.net", 3128)))
        .version(HttpClient.Version.HTTP_2)
        .connectTimeout(Duration.ofSeconds(2))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

HttpRequest request = HttpRequest.newBuilder()
        .uri(URI.create("https://api.example.com/v1/items"))
        .timeout(Duration.ofSeconds(6))
        .GET()
        .build();

HttpResponse<String> response = client.send(
        request, HttpResponse.BodyHandlers.ofString());

System.out.println("Actual HTTP version: " + response.version());
~~~

This snippet illustrates proxy selection, **without setting proxy credentials**. If the proxy requires authentication, configure an `Authenticator` or library-supported proxy auth mechanism and protect secrets properly. `ProxySelector`, OS settings, and environment variables can govern proxies per scheme; in production, confirm real requests actually traverse the intended proxy. Never set a JVM-wide proxy that bypasses internal hosts, no-proxy rules, or SSRF protection.

### 10.4. CONNECT Tunnel Is Not a Reverse Proxy

A **forward proxy** is used by the client to reach the Internet; a **reverse proxy** sits in front of the resource server receiving requests from clients. Both can exist on the same path:

~~~text
HTTP client -> Corporate forward proxy -> Public reverse proxy -> Backend API
                (CONNECT tunnel)           (TLS termination / LB)
~~~

When a reverse proxy terminates TLS, the ALPN seen by the client is negotiated between the client and the **reverse proxy**, not necessarily the protocol the reverse proxy uses when calling the backend.

## 11. Reverse Proxies, TLS Termination, and Per-Hop ALPN

For instance, an API gateway serving HTTP/2 to clients while speaking HTTP/1.1 to the backend:

~~~mermaid
flowchart LR
    C["Client"] -->|"TLS + ALPN h2"| R["Reverse proxy / ingress"]
    R -->|"HTTP/1.1 keep-alive"| B["Backend service"]
~~~

In that architecture:

- **The client sees HTTP/2** on its connection to the reverse proxy.
- **The reverse proxy may log HTTP/2 downstream and HTTP/1.1 upstream**.
- The backend **does not need** ALPN/h2 support to serve requests.
- Many client HTTP/2 streams can translate into multiple HTTP/1.1 connections/requests to the backend.
- TLS may exist only on client → reverse proxy or also be re-enabled on reverse proxy → backend.

Therefore, "client `response.version() = HTTP_2`" **does not prove** the backend service receives HTTP/2.

### 11.1. TLS Re-Encryption Starts a Fresh Handshake

~~~text
Hop A: Client -> Reverse proxy
  SNI = api.example.com
  ALPN = h2
  Certificate = api.example.com

Hop B: Reverse proxy -> Backend
  SNI = backend.internal.example
  ALPN = http/1.1 or h2 per policy
  Certificate = backend.internal.example
~~~

Each TLS hop has **its own ClientHello/SNI/ALPN/certificate validation**. The proxy can change SNI when calling upstream, yet must still verify the backend certificate per policy. If the backend uses another virtual host, missing upstream SNI can trigger certificate errors or misrouting even while Hop A is healthy.

### 11.2. Connection Reuse Is a Per-Hop Decision

A single HTTP/2 connection from client to ingress can stay open for a long time with many streams. Ingress may open a **pool of HTTP/1.1 connections** to the backend. Concurrency, connection counts, pending acquisitions, and timeouts at each hop can differ widely.

Never set `maxConnections=8` on the client and assume the backend sees at most eight concurrent requests. The load balancer may fan out requests, cache, retry, or serve many other clients; gather metrics at both ingress and backend.

### 11.3. HTTP/2 Ingress and HTTP/1.1 Upstream Can Alter Headers

HTTP/2 requests carry pseudo-headers `:method`, `:scheme`, `:authority`, `:path`. The reverse proxy must translate them into semantically accurate HTTP/1.1 request lines and headers when calling the backend. Bugs mapping `:authority → Host`, redirect URLs, forwarded headers, or path rewriting can cause **400/421**, wrong-host routing, and authentication failures.

`X-Forwarded-Host`, `Forwarded`, or `X-Forwarded-Proto` should be trusted by the backend only when arriving from trusted proxies that sanitize incoming headers. Never let an attacker forge forwarded headers to bypass origin/tenant checks.

## 12. TLS Interception: The Proxy Becomes the Client's TLS Peer

Some enterprise proxies or security appliances do not merely CONNECT tunnel—they **intercept and decrypt TLS**. Diagram:

~~~mermaid
flowchart LR
    C["Client"] -->|"TLS 1: SNI=api.example.com, ALPN negotiated with proxy"| P["Enterprise TLS interception proxy"]
    P -->|"TLS 2: SNI=api.example.com, ALPN negotiated with origin"| O["Origin API"]
~~~

Here, the proxy acts as a **TLS server toward the client** and a **TLS client toward the origin**. Usually an **enterprise CA** must be trusted in the truststore for the certificate the proxy presents to the client. From a TLS perspective, these are two separate connections.

### 12.1. Why Only HTTP/1.1 in a Corporate Environment?

This can happen:

~~~text
Client -> TLS inspection proxy:
  ALPN selects http/1.1

TLS inspection proxy -> Origin:
  ALPN selects h2
~~~

Or vice versa. Thus, origin support for `h2` does not ensure the client sees `h2` if the interception proxy **advertises only `http/1.1`** on the client → proxy leg.

When investigating:

1. Compare the negotiated protocol **bypassing the proxy** in an authorized test environment.
2. Confirm whether the enterprise proxy actually terminates TLS.
3. Inspect the peer certificate received by the client: is the CA issuer the enterprise CA?
4. Record ALPN on both hops if logs are available.
5. Check proxy product/version and HTTP/2 support on client/upstream sides.
6. Never disable trust validation to get past a misconfigured proxy appliance.

### 12.2. Proxy-Issued Certificates: When Are They Trusted?

An enterprise can authorize trust for an enterprise CA on managed hosts. Seeing a certificate signed by an enterprise CA is acceptable under organizational trust policy **if and only if**:

- The CA is authorized and installed in a controlled manner.
- Hostname verification remains active.
- The proxy enforces security controls and restricts sensitive data logging.
- The API contract allows TLS interception.

For financial APIs, mTLS, or certificate pinning, interception may be **prohibited or incompatible**. If an app uses pinning, a proxy-minted certificate should cause the connection to be rejected per policy. Never strip pinning or hostname verification arbitrarily.

### 12.3. Bearer Tokens Passing Through TLS Interception

When a proxy decrypts HTTPS, it can read `Authorization: Bearer ...` unless additional protections exist. Therefore require:

- Approval under data classification and vendor/enterprise policy.
- Redaction and tight access controls on proxy logs.
- Protection on the proxy-to-origin TLS hop.
- Consideration of mTLS/DPoP sender-constrained tokens where the threat model calls for it.
- Never sending tokens to the proxy or out-of-contract hosts.

**Downgrading HTTP/2 to HTTP/1.1 does not itself leak tokens**, yet TLS interception and proxy logging expand credential exposure surfaces.

### 12.4. Transparent Proxies, Egress Gateways, and Service Meshes

A service mesh or egress gateway may intercept traffic via iptables/sidecars even when the client has no `ProxySelector` configured. These environments can perform TLS origination, internal mTLS, upstream HTTP/2, or HTTP/1.1 downgrade under their own policies.

When debugging, map the path:

~~~text
Java HttpClient / WebClient
  -> Sidecar (if any)
  -> Egress gateway (if any)
  -> Forward proxy (if any)
  -> CDN/Ingress/Reverse proxy
  -> Backend API
~~~

A metric showing "h2 enabled" at the sidecar does not prove the Java client negotiated `h2` with the same TLS peer. **ALPN is negotiated per connection**, and hop counts depend on the real topology.

## 13. HTTP/2 Connection Coalescing, SNI, and :authority

When a client calls multiple origins sharing infrastructure, some HTTP/2 clients can perform **connection coalescing**: reusing one HTTP/2 connection for multiple origins if all security, authority, and protocol constraints are met.

Example:

~~~text
Initial TLS connection opened:
  SNI = api.example.com
  Certificate SAN = api.example.com, files.example.com
  ALPN = h2

HTTP/2 stream 1:
  :authority = api.example.com

HTTP/2 stream 3:
  :authority = files.example.com
  (only if client/server permit coalescing)
~~~

**No new SNI is sent for stream 3**, because the TLS handshake occurred when the connection opened. The server can inspect `:authority` and decide whether to serve it on that connection.

### 13.1. Coalescing Requires More Than a Shared IP

Client libraries generally check:

- The connection already uses **h2** and is healthy.
- The certificate is valid for the second origin.
- DNS/IP or route constraints are compatible per the client implementation.
- Proxy/TLS settings do not conflict.
- Security policy and whether the client permits coalescing.

**Never adopt a rule like "same IP means reuse the connection across all domains."** If two tenants or APIs have distinct policies, maintain client/pool isolation. Even protocol-compliant coalescing must preserve authorization and data isolation.

### 13.2. HTTP 421 Misdirected Request

A server may return **421 Misdirected Request** when receiving a request on a connection unsuitable for the target authority. This can happen when client coalescing/routing, reverse proxies, or TLS virtual hosts disagree.

When seeing 421:

1. Record **requested origin, connection SNI, ALPN, certificate SAN, and `:authority`/Host**.
2. Inspect connection pooling/coalescing and DNS/CDN routing.
3. Check whether a proxy misrouted virtual hosts or upstream SNI.
4. If the library retries 421 on a fresh connection per HTTP semantics, verify body replayability and prevent loops.
5. For side-effecting operations, avoid blind retries unless you know whether the request was processed.

`421` is an **actual HTTP response status** (unlike a TLS exception). Do not mislabel it as "SSL handshake failed" merely because SNI is involved.

### 13.3. Authorization Must Still Be Isolated per Origin

Even if an HTTP/2 connection is allowed to serve two origins, an access token for `api.example.com` must never be sent to `files.example.com`. Token audience and scope remain per request. Application interceptors/filters must pick tokens by request origin/registration, never by the reused connection.

If `WebClient` or `OkHttp` shares a pool across hosts, verify the **Authorization header per stream/request**, especially across redirects, coalescing, or absolute URI overrides. **TLS connection reuse never transfers OAuth permissions between APIs.**

### 13.4. When Separate Pools Are Needed

Consider separating HTTP clients/providers by:

- Upstreams with different credentials and token audiences.
- Long streaming downloads vs. short-SLA JSON lookups.
- Tenants/operations requiring strict isolation.
- Different proxy routes, truststores, or client certificates.
- TLS certificate pinning or mTLS requirements.
- Distinct ALPN/protocol and timeout policies.

Splitting pools is not a universal fix, yet it makes trust and resource boundaries explicit. If one provider is shared across origins with different security policies, review pooling/coalescing design thoroughly.

## 14. Tools to Observe SNI and ALPN: OpenSSL, curl, and Logs

When an HTTP client fails, do not rush to change TLS versions or disable certificate checks. Verify the **exact hostname, IP, proxy, and TLS peer** the client connects to.

### 14.1. OpenSSL s_client: Probing SNI and ALPN

Example TLS diagnostic to an origin:

~~~bash
openssl s_client \
  -connect api.example.com:443 \
  -servername api.example.com \
  -alpn h2,http/1.1 \
  -verify_return_error
~~~

Look for lines like:

~~~text
subject / issuer / certificate chain
TLS protocol (e.g. TLSv1.3)
ALPN protocol: h2
Verify return code: 0 (ok)
~~~

Exact output depends on OpenSSL version and server. Seeing `ALPN protocol: http/1.1` alone does not tell you why the server declined `h2`; check TLS termination/proxies and server config.

**Do not treat `Verify return code` alone as sufficient for hostname verification**: depending on options and OpenSSL version, `s_client` may check only the certificate chain by default. To enforce hostname checking explicitly:

~~~bash
openssl s_client \
  -connect api.example.com:443 \
  -servername api.example.com \
  -verify_hostname api.example.com \
  -verify_return_error \
  -alpn h2,http/1.1
~~~

Never pass `-verify_hostname` with a host different from SNI and assume the handshake validated the right target identity. When testing a specific IP, keep `-servername` and `-verify_hostname` set to the real domain while passing the IP to `-connect` if needed; confirm you hit the same server/route production uses.

### 14.2. Comparing With and Without SNI

~~~bash
# Send exact SNI:
openssl s_client -connect api.example.com:443 \
  -servername api.example.com -alpn h2,http/1.1

# Omit SNI per tool flag:
openssl s_client -connect api.example.com:443 \
  -noservername -alpn h2,http/1.1
~~~

`-noservername` requires an OpenSSL version supporting it; other versions use different flags. If certificates/ALPN differ between the two tests, the server is likely selecting virtual hosts via SNI. Still check DNS load balancing, wildcard certs, and proxy paths before jumping to conclusions.

**Security note:** `-noservername` is a diagnostic experiment, not a production setting. Never disable SNI or hostname verification on a Java client to "match the test."

### 14.3. curl: Observing Client-Side HTTP Version

~~~bash
curl --version
curl --verbose --http2 --max-time 10 https://api.example.com/v1/items
curl --verbose --http1.1 --max-time 10 https://api.example.com/v1/items
~~~

Depending on the curl build, `--http2` requires libcurl built with HTTP/2/ALPN support. Curl verbose logs usually display the ALPN offer, selection, and HTTP version used. To print the version concisely:

~~~bash
curl --silent --output /dev/null \
  --write-out 'http_version=%{http_version}\n' \
  --http2 https://api.example.com/v1/items
~~~

The shell example uses `/dev/null` (Linux/macOS); on Windows, use the shell's equivalent (`NUL` / `$null`). An HTTP/2 version reported by curl reflects the protocol **seen by the client**, not proof that the backend behind an ingress also uses `h2`.

**Never run verbose mode with real Bearer tokens when output might enter CI logs.** Depending on version/options, curl prints request headers and sensitive data. Use public test endpoints or synthetic tokens, and redact before sharing output.

### 14.4. curl --resolve: Pinning an IP While Preserving URL Hostname

When suspecting DNS/LB returns multiple distinct IPs:

~~~bash
curl --verbose --http2 --max-time 10 \
  --resolve api.example.com:443:203.0.113.20 \
  https://api.example.com/v1/items
~~~

`--resolve` supplies a `host:port → IP` mapping to curl while keeping the URL `https://api.example.com`, allowing SNI and hostname verification to continue using the domain. `203.0.113.20` is a documentation example IP, not a real endpoint to connect to.

Never replace the URL with `https://203.0.113.20` plus an HTTP `Host` header expecting TLS peer identity to stay right. Keeping the URL hostname and overriding resolution is much cleaner to interpret.

### 14.5. Inspecting Through a Forward Proxy

~~~bash
curl --verbose --http2 --max-time 10 \
  --proxy http://proxy.example.net:3128 \
  https://api.example.com/v1/items
~~~

Here the proxy URL is illustrative. Curl may log:

~~~text
CONNECT api.example.com:443 HTTP/1.1
HTTP/1.1 200 Connection established
ALPN: server accepted h2
using HTTP/2
~~~

`CONNECT HTTP/1.1` and `using HTTP/2` do not contradict each other: they belong to two different protocols/hops. If the proxy intercepts TLS, ALPN `h2` may be negotiated between **client and proxy**, not directly with the origin. Inspect the certificate issuer and topology.

### 14.6. About --proxy-http2 and HTTPS Proxies

Some curl versions support **HTTP/2 to an HTTPS proxy** via `--proxy-http2`, which is distinct from `--http2` for the origin HTTP transfer. With an HTTPS proxy, two ALPN negotiations happen across two connections:

~~~text
Client --TLS/ALPN--> HTTPS proxy
Client --TLS/ALPN inside CONNECT tunnel--> HTTPS origin
~~~

Never confuse enabling HTTP/2 on the proxy hop with enabling `h2` on the origin hop. Actual support depends on the curl/proxy build and CONNECT mode; do not use `--proxy-http2` unless the tool supports it.

### 14.7. JSSE / Netty Debug Must Be Environment-Bounded

Some Java setups support TLS handshake diagnostics:

~~~text
-Djavax.net.debug=ssl:handshake
~~~

Output can be huge and contain certificate details, server names, protocol identifiers, and sensitive data in certain modes. Enable only in isolated test environments, time-box it, redact before sharing, and **never enable raw wiretap dumps of traffic/Authorization in production** just to inspect ALPN.

## 15. Error Matrix for SNI, ALPN, HTTP/2, and Proxies

| Symptom | Layer to inspect | Possible cause | Evidence to gather |
| --- | --- | --- | --- |
| **unknown host / DNS error** | DNS | Resolver fails to return IP; proxy DNS differs. | URI host, DNS logs, proxy resolution policy. |
| **connection refused** | TCP | Port not listening or firewall actively rejects. | Connect exception, actual address/port. |
| **connect timeout** | TCP | Network drops SYN or route unresponsive. | Incomplete TCP connect. |
| **`SSLHandshakeException` / `certificate_unknown`** | TLS | Wrong cert chain; truststore missing CA. | Certificate issuer, chain, trust policy. |
| **`No subject alternative DNS name matching`** | TLS identity | URI hostname absent from SAN. | URL host, SAN, hostname verifier. |
| **Wrong/omitted SNI causing default cert** | TLS virtual hosting | URL uses IP or wrong custom TLS peer host. | ClientHello SNI, server cert, vhost logs. |
| **`no_application_protocol` / ALPN failure** | TLS ALPN | No overlapping application protocol. | Client ALPN offer, server ALPN support. |
| **TLS succeeds yet HTTP/1.1 used** | Protocol selection | Server/proxy didn't pick h2; client offered only h1. | Negotiated ALPN, actual HTTP version. |
| **TLS ALPN `h2`, immediate response failure** | HTTP/2 framing | Peer failed to send valid HTTP/2 preface/SETTINGS. | Protocol error, frame debug on test server. |
| **`421 Misdirected Request`** | HTTP routing | Coalescing/authority mismatches virtual host. | SNI, `:authority`, cert SAN, reverse proxy route. |
| **`407 Proxy Authentication Required`** | Proxy auth | Missing/wrong proxy credentials. | Proxy response before tunnel. |
| **`401 Unauthorized`** | Resource authentication | Missing/invalid/expired access token. | `WWW-Authenticate` Bearer challenge. |
| **`403 Forbidden`** | Resource authorization | Insufficient scope/permissions. | Access token audience/scope, auth policy. |
| **`RST_STREAM` / `GOAWAY`** | HTTP/2 stream/connection | Shutdown, overload, protocol error, or cancel. | HTTP/2 frame reason, stream IDs, server logs. |
| **`429 Too Many Requests`** | Upstream quota | Rate limit exceeded. | `Retry-After`, attempted request rate. |
| **`502/503/504`** | HTTP gateway/upstream | Backend error/overload/downstream timeout. | Proxy/backend logs, status source. |
| **Read timeout mid-body** | HTTP body/transport | Server stall, flow control, or proxy buffering. | Headers received? Bytes received? Per-hop timings. |
| **Pool acquire timeout** | Local client pool | Exhausted connection/stream capacity or leak. | Active/idle/pending; was request sent? |

**Never** lump everything into "SSL error" or "HTTP 503." A TLS exception occurs **before an HTTP response status**, while HTTP 421/429/503 are **real HTTP responses**. Accurate error taxonomy drives retries, circuit breakers, and alerts.

### 15.1. Why Do 421 and 502 Appear After Enabling HTTP/2?

Typical causes:

1. Client coalesces requests across virtual hosts that the reverse proxy disallows.
2. `:authority` is mapped to the wrong `Host` by the proxy.
3. Ingress enables `h2` over TLS while the upstream pool/protocol is incompatible.
4. Server sends malformed HTTP/2 frames or lacks properly sequenced SETTINGS.
5. Proxy tries to forward HTTP/1.1 connection-specific headers.
6. Client/server has a bug in HTTP/2 stream lifecycle on retries/redirects.

Resist disabling TLS validation or setting infinite socket limits. Compare **HTTP/1.1 and HTTP/2 against the exact same host/certificate/route** and record protocol/authority per hop.

### 15.2. Why Is HTTP/1.1 Still Faster Than h2 in Some Benchmarks?

HTTP/2 multiplexes streams and saves connections in many workloads, yet results depend on:

- Server implementation and concurrent stream limits.
- Body sizes and flow control.
- TCP packet loss and latency.
- Proxy buffering and translation.
- Connection reuse and TLS session resumption.
- HPACK header compression, CPU, and thread scheduling.
- Load level, retry rate, and warm-up behavior.

Do not treat **"h2 is always faster than h1"** as a law of nature. Benchmark identical requests for p95/p99, successful throughput, CPU/heap, error rate, and connection counts. HTTP/2 reduces connection overhead, yet packet loss on one TCP connection can stall many streams simultaneously.

### 15.3. Warnings About TLS Timeouts

If TCP connects yet the peer sends no handshake bytes, the failure may be a **TLS handshake timeout or overall deadline** depending on the HTTP library. A server slow to send response headers **after the TLS handshake** does not trigger TLS timeout; that is an **HTTP response wait**.

Conversely, an invalid certificate normally fails validation **as soon as the handshake runs**, rather than timing out. Tests should record phase evidence:

~~~text
dns_complete=true
tcp_connected=true
tls_handshake_started=true
tls_handshake_finished=false
http_request_sent=false
failure_kind=tls_handshake_timeout
~~~

Never assign `http_status=504` when the client itself timed out during the handshake and received no HTTP response.

## 16. Testing ALPN and Hostname with MockWebServer + OkHttp

`MockWebServer` can act as an HTTPS server on loopback to test actual HTTP protocol negotiation and certificate validation. With OkHttp 4.x, `okhttp-tls` provides `HeldCertificate` and `HandshakeCertificates` to generate **test-only** certificates and a scoped client truststore.

Test goals:

1. TLS server uses a certificate with SAN `api.example.test`.
2. Both server and client allow `h2`/`http/1.1`.
3. Test DNS maps `api.example.test` to loopback without altering the URI hostname.
4. Client verifies the TLS certificate using **test trust material**, not trust-all.
5. Real response arrives over HTTP/2, confirmed via `response.protocol()`.
6. Response body/connection are closed and server shuts down cleanly.

### 16.1. JUnit 5 Integration Test: TLS + ALPN h2

Required dependencies in **test scope**: JUnit Jupiter, `okhttp`, `mockwebserver`, and `okhttp-tls` at compatible versions (e.g., all 4.x). Do not mix MockWebServer 4.x APIs with 5.x packages/structures without updating imports.

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.net.InetAddress;
import java.util.List;
import java.util.concurrent.TimeUnit;
import okhttp3.Dns;
import okhttp3.HttpUrl;
import okhttp3.OkHttpClient;
import okhttp3.Protocol;
import okhttp3.Request;
import okhttp3.Response;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.tls.HandshakeCertificates;
import okhttp3.tls.HeldCertificate;
import org.junit.jupiter.api.Test;

class Http2AlpnIntegrationTest {

    @Test
    void negotiatesHttp2ForTrustedHostname() throws Exception {
        HeldCertificate serverIdentity =
                new HeldCertificate.Builder()
                        .commonName("api.example.test")
                        .addSubjectAlternativeName("api.example.test")
                        .build();

        HandshakeCertificates serverTls =
                new HandshakeCertificates.Builder()
                        .heldCertificate(serverIdentity)
                        .build();

        HandshakeCertificates clientTls =
                new HandshakeCertificates.Builder()
                        .addTrustedCertificate(
                                serverIdentity.certificate())
                        .build();

        MockWebServer server = new MockWebServer();
        server.useHttps(serverTls.sslSocketFactory(), false);
        server.setProtocols(List.of(
                Protocol.HTTP_2, Protocol.HTTP_1_1));
        server.start();

        Dns testDns = hostname -> {
            if ("api.example.test".equals(hostname)) {
                return List.of(
                        InetAddress.getByName("127.0.0.1"));
            }
            return Dns.SYSTEM.lookup(hostname);
        };

        OkHttpClient client = new OkHttpClient.Builder()
                .dns(testDns)
                .sslSocketFactory(
                        clientTls.sslSocketFactory(),
                        clientTls.trustManager())
                .protocols(List.of(
                        Protocol.HTTP_2, Protocol.HTTP_1_1))
                .followRedirects(false)
                .connectTimeout(2, TimeUnit.SECONDS)
                .callTimeout(5, TimeUnit.SECONDS)
                .build();

        try {
            server.enqueue(new MockResponse()
                    .setResponseCode(200)
                    .setBody("ok"));

            HttpUrl url = server.url("/v1/health")
                    .newBuilder()
                    .host("api.example.test")
                    .build();

            Request request = new Request.Builder()
                    .url(url)
                    .get()
                    .build();

            try (Response response =
                    client.newCall(request).execute()) {
                assertEquals(Protocol.HTTP_2,
                        response.protocol());
                assertEquals(200, response.code());
                assertNotNull(response.body());
                assertEquals("ok", response.body().string());
            }

            assertEquals(1, server.getRequestCount());
        } finally {
            client.connectionPool().evictAll();
            client.dispatcher().executorService().shutdown();
            server.shutdown();
        }
    }
}
~~~

**Boundary explanations:**

- `HeldCertificate` generates a fake cert solely for testing.
- `HandshakeCertificates serverTls` holds the test server's certificate/private key; `clientTls` trusts only that certificate.
- `testDns` overrides resolution for the test hostname; the URL retains `api.example.test`, so hostname verification runs against that name.
- `server.setProtocols(...)` enables HTTP/2 ALPN on the server when supported by the TLS provider.
- `response.protocol() == HTTP_2` proves real HTTP/2 for the exchange.
- **No** `hostnameVerifier((host, session) -> true)`, **trust-all**, or SSL certificate bypass.

**Evidence limit:** passing this test proves TLS/hostname validation and HTTP/2 negotiation work for this host/cert. It **does not directly prove specific SNI wire bytes were transmitted**: to assert SNI bytes, use a TLS server callback recording requested server names, a test packet capture, or `s_client` probes against a multi-vhost server.

### 16.2. Testing HTTP/1.1 Fallback

Using the same certificate setup and test DNS, change the server protocol list **before `server.start()`**:

~~~java
server.setProtocols(List.of(Protocol.HTTP_1_1));
~~~

Keep the client:

~~~java
clientBuilder.protocols(List.of(
        Protocol.HTTP_2,
        Protocol.HTTP_1_1));
~~~

`clientBuilder` is the `OkHttpClient.Builder` in the test variant. When the server offers only HTTP/1.1, the actual response should report `Protocol.HTTP_1_1` when fallback is supported:

~~~java
assertEquals(Protocol.HTTP_1_1, response.protocol());
~~~

Use a **fresh server/client fixture** for this check instead of mutating protocols on an already-running server/connection. If the client reuses an already-open `h2` connection, the fallback test may fail to measure a fresh handshake.

### 16.3. Negative Test: Certificate Mismatches Hostname

Another test issues a certificate containing only `api.example.test`, yet requests `other.example.test` via DNS override to the same loopback IP. Prove:

- TCP connect can still succeed.
- The TLS handshake can receive the server certificate.
- **Hostname verification must reject**, even though the server presented a certificate chaining to a client-trusted cert.
- No HTTP 200 response is delivered to the caller.

**Never disable hostname verification to make a test pass.** Assert that the exception/cause indicates an SSL/peer identity failure matching your actual OkHttp/JSSE version—never confuse it with HTTP 404.

### 16.4. Negative Test: h2-Only Client vs. http/1.1-Only Server

With a TLS client **advertising only `h2`** (if the client library permits that config) against a server **accepting only `http/1.1`**, verify that negotiation fails or yields no `h2` result. Some OkHttp client builders require `HTTP_1_1` in the protocol list depending on version; test `h2`-only via **Reactor Netty** or a TLS probe supporting it explicitly instead of forcing an invalid config into OkHttp.

Inspect the exception/protocol reason rather than merely measuring request latency in milliseconds.

### 16.5. Proxies Can Alter Test Outcomes

The fixture above uses OkHttp's DNS override and a loopback mock TLS server **without a corporate proxy** in its default setup. If your CI environment sets a system proxy, configure proxy/no-proxy explicitly for test hosts so requests are not misrouted; never rely on production DNS. To test CONNECT or TLS inspection, build a **dedicated proxy fixture** with clearly documented hop counts and trust policies.

## 17. Testing SNI and ALPN Stage by Stage

A solid suite does more than assert **response 200**. It includes control cases showing which exact stage failed.

| # | Scenario | Server/client config | What to verify |
| --- | --- | --- | --- |
| 1 | Matching SNI host | URI host and cert SAN match. | TLS handshake + hostname validation succeed. |
| 2 | No SNI sent to multi-vhost server | TLS test server has a different default cert. | Observe default cert/vhost; do not assume HTTP bug. |
| 3 | Wrong SNI host | TLS virtual host mismatch. | Different cert/route; hostname validation obeys policy. |
| 4 | URI switched to IP literal | Cert has only DNS SAN. | Hostname mismatch; do not bypass with trust-all. |
| 5 | DNS override keeping hostname | URL keeps hostname; IP goes to loopback. | Cert/SNI match right host and request succeeds. |
| 6 | Client + server support `h2` | Common ALPN `h2`. | Response version is HTTP/2. |
| 7 | Server `h1` only | Client allows `h2`/`h1`. | Negotiated `http/1.1`/valid fallback. |
| 8 | Client `h2`-only, server `h1`-only | Disjoint ALPN lists. | Fails per policy; do not fabricate HTTP 500. |
| 9 | ALPN `h2` yet server sends `h1` bytes | Test peer intentionally violates protocol. | HTTP/2 protocol error after TLS. |
| 10 | TLS 1.2 cipher banned by HTTP/2 policy | Deliberate TLS test setup. | `h2` not selected, or handshake/protocol fails per stack. |
| 11 | Untrusted SSL chain | Test cert absent from truststore. | Cert validation failure. |
| 12 | Expired certificate | Expired test cert. | Certificate failure, not HTTP 401. |
| 13 | HTTP/2 server `GOAWAY` | Server sends `GOAWAY`. | Client handles stream lifecycle and retry safety. |
| 14 | HTTP/2 stream `RST_STREAM` | Server cancels one stream. | Per-stream error; do not treat as 503 blindly. |
| 15 | Server lowers concurrent stream limit | `SETTINGS` caps streams. | Pool/admission behavior and pending waits. |
| 16 | Reverse proxy `h2` -> backend `h1` | Separate frontend/backend configs. | Client `h2`, backend `h1`; both hops measured. |
| 17 | Non-decrypting CONNECT tunnel | Forward proxy passes TLS bytes. | Proxy CONNECT `h1` and origin ALPN `h2` coexist. |
| 18 | TLS inspection proxy picks `h1` | Proxy issues enterprise-CA cert. | Client protocol `h1` even if origin supports `h2`. |
| 19 | Proxy missing authentication | Forward proxy returns 407. | Not confused with resource API 401. |
| 20 | Wrong upstream TLS SNI at reverse proxy | Proxy re-encrypts TLS to backend. | Backend cert/route fails while client-front TLS stays healthy. |
| 21 | `h2` coalescing across two virtual hosts | Cert SAN matches, server routing differs. | 421 or policy-defined behavior; no token leak. |
| 22 | Bearer token on redirect to foreign host | Client follows checked policy. | `Authorization` never reaches non-allowlisted host. |
| 23 | 429/503 over `h2` | Server returns real HTTP status. | Retry/status handler separates from TLS errors. |
| 24 | Slow body/flow-control stall | Server stalls `DATA` stream. | Response/overall timeout; stream released. |
| 25 | Many HTTP/2 streams on one connection | Server multiplexing. | Track streams/in-flight separately from sockets. |
| 26 | App shutdown with active streams | Controlled server/client close. | `GOAWAY`/cleanup; zero pool leaks. |

### 17.1. Which Test Proves Which Evidence?

| Tool/test | Can confirm | Should not infer |
| --- | --- | --- |
| **JUnit MockWebServer HTTPS** | Actual HTTP protocol, cert trust, status/body, request count. | Exact SNI wire bytes without capture. |
| **JSSE SSLSocket** | TLS version, cipher, ALPN selection, handshake failure. | HTTP/2 SETTINGS/framing without HTTP library. |
| **OpenSSL s_client** | Peer TLS cert, SNI/ALPN per options, chain validation. | Business API success or all backend hops. |
| **curl --http2** | Client protocol to TLS peer; HTTP response. | Whether backend behind reverse proxy also uses `h2`. |
| **Reverse proxy access log** | Protocol and route of the hop logged by the proxy. | Any other hop without instrumentation. |
| **MockRestServiceServer in-memory** | Header/status handler and DTO mapping. | TCP, TLS, ALPN, HTTP/2 over sockets. |
| **Network fault injection** | TCP/TLS stalls, packet loss, resets when properly configured. | Certificate/hostname validation if checks are disabled. |
| **Load/soak test** | Throughput, latency, stream/connection saturation. | Deterministic correctness of every handshake edge case. |

### 17.2. Synchronizing Tests Without Relying on Sleep

When tests need concurrent streams or stalled TLS handshakes, use `CountDownLatch`, `CompletableFuture`, or test-server events rather than `Thread.sleep` to guess ordering. Bound overall test timeouts, close sockets/streams, and release event loops/providers in `finally`.

### 17.3. How to Prove a Proxy Truly Intercepts TLS

Check the peer certificate seen by the client, proxy policies, logs, and—where authorized—compare ALPN directly against the origin in an isolated test network. Never assume a proxy intercepts TLS simply because a corporate proxy URL exists: a standard CONNECT tunnel cannot inspect HTTP payloads inside TLS.

## 18. Observability and Capacity Planning for HTTP/2

When moving from HTTP/1.1 to HTTP/2, familiar metrics change meaning:

- **Active connections** may drop even as total in-flight HTTP requests stay constant or grow.
- **Streams per connection** becomes a key signal.
- **Pool pending acquire** can still occur despite few connections, depending on transport stream capacity.
- **TLS handshake count** may drop due to connection reuse.
- **`GOAWAY`/`RST_STREAM`** must be classified distinctly from HTTP status codes.
- **Per-request response time** must still be measured; do not watch only connection lifetime.

### 18.1. Sample Dashboard Metrics

| Metric / attribute | Purpose |
| --- | --- |
| `http.client.requests` by operation/route | Logical HTTP requests and response status. |
| `http.client.protocol` or actual version | Distinguishes `h2` vs. `http/1.1` on the measured hop. |
| `tls.handshake.duration` | Spots rising TLS handshake latency or failures. |
| `tls.handshake.failure_kind` | Classifies cert/SNI/ALPN/timeout failures. |
| `tls.alpn.selected` | Tracks `h2`/`http/1.1` share by target/proxy. |
| `http2.active_streams` | Active streams running on `h2` connections. |
| `http2.stream_resets` / `goaway` | Signals cancellations, overload, shutdowns, or protocol errors. |
| `connection.pool.active` / `idle` / `pending` | Transport resource health. |
| `connection.pool.acquire_latency` | Time waiting for connection/stream capacity. |
| `http.client.response.duration` p95/p99 | Operation tail latency. |
| `http.client.retry_attempts` | Traffic amplification after protocol/transport failures. |
| `proxy.connect.duration` / `error` | Measures proxy CONNECT where instrumented. |
| `resource.response.status` | Distinguishes real 421/401/429/503/504 from upstream/proxy. |

These metric names are **illustrative conceptual labels**, not a promise that Micrometer/Reactor Netty emits those exact names out of the box. Use the observation conventions and metrics your library version actually produces, adding custom metrics where needed.

### 18.2. Measuring Protocol per Hop

A helpful trace in a topology with a reverse proxy:

~~~text
operation: catalog.getItem
client_origin: api.example.com
client_tls_server_name: api.example.com
client_negotiated_protocol: h2
proxy_front_protocol: h2
proxy_upstream_protocol: http/1.1
backend_protocol: http/1.1
http_status: 200
total_latency: 185ms
~~~

**Do not assume** the client can know `proxy_upstream_protocol` and `backend_protocol` from `HttpResponse.version()` alone. Those fields require proxy/backend instrumentation and correlation IDs. With a non-intercepting HTTPS CONNECT tunnel, the forward proxy may know only the CONNECT target, not the inner HTTP application protocol.

### 18.3. Cardinality and Sensitive Data

Never place full URLs, query strings with signed tokens, `Authorization` headers, client secrets, raw certificate private keys, or JWT payloads into metric labels. Use:

~~~text
upstream = catalog
route = /v1/items/{id}
http_method = GET
protocol = h2
failure_kind = none
proxy_route = corporate-egress
~~~

Hostnames can be sensitive if they expose tenants or internal systems; choose labels per security policy. If storing certificate details for troubleshooting, restrict access and retention. Never log TLS session secrets outside an approved lab.

### 18.4. Sizing with Latency, Throughput, and Stream Capacity

In a steady-state system, **Little's Law** helps estimate:

\[
\text{in-flight requests} \approx
\text{successful request throughput/second}
\times \text{mean response duration/second}
\]

Suppose a client handles 200 requests/second with an average response time of 100 ms: average in-flight requests are roughly **20**. That does not equal the number of TCP connections required:

- In HTTP/1.1, one connection normally carries one in-flight request at a time.
- In HTTP/2, one connection can carry many streams (bounded by server `SETTINGS` and client policy).
- Tail latency, bursts, connection churn, retries, and proxy pooling shift behavior away from average estimates.

**Never take "20 concurrent requests" and set `maxConnections=20` across all protocols.** Measure real request concurrency, `h2` stream capacity, and proxy/backend limits.

### 18.5. Benefits and Trade-offs of One Very Large h2 Connection

Some workloads benefit from keeping few TCP/TLS connections, reducing handshakes and overhead. However:

1. TCP packet loss on one connection impacts all its streams.
2. `GOAWAY`/connection drops affect many requests simultaneously.
3. Flow control on one or more streams can create pressure.
4. If a proxy/gateway sets a low max concurrent streams cap, requests queue or must open more connections.
5. Token/certificate rotations may require managed connection churn.

Do not force all traffic onto **one** HTTP/2 connection if upstream/transport limits cannot sustain that load. Tune based on benchmarks and logs from both sides.

### 18.6. Retrying When Connections Are Reused

If a long-lived HTTP/2 connection resets, many streams can fail near-simultaneously, causing synchronized retries that overload the upstream. Apply:

- Exponential backoff with jitter.
- Max attempts cap and overall deadline.
- Retries only for idempotent/replayable operations.
- Rate limiters/bulkheads per upstream, including retry attempts.
- Never treat local pool acquire timeout as HTTP 503.
- Track `GOAWAY`/`RST_STREAM` at the transport layer rather than aggregating everything into 5xx.

## 19. Common Mistakes When Configuring SNI, ALPN, and Proxies

| Mistake | Consequence | Proper practice |
| --- | --- | --- |
| Changing HTTPS URL from hostname to IP to "fix DNS." | SNI and hostname verification can fail. | Keep URL hostname; use safe DNS override in tests. |
| Editing only the HTTP `Host` header to pick TLS cert. | TLS picked the cert before reading HTTP headers. | Keep SNI, URI host, and SAN aligned. |
| Disabling hostname verification on name mismatch. | Risk of connecting to a spoofed TLS peer. | Fix cert SAN/URI/SNI/trust policy. |
| Using trust-all when a proxy uses an enterprise CA. | Loses server identity verification. | Install trusted CA per policy and keep hostname verification. |
| Treating SNI as authentication. | Server can return an invalid certificate. | Always validate chain + hostname. |
| Assuming TLS 1.3 encrypts SNI automatically. | ClientHello metadata can still be observed. | Evaluate ECH separately where needed and supported. |
| Setting `HTTP_2` and claiming HTTP/2 is active. | Server/proxy may choose `http/1.1`. | Measure actual `response.version`/`protocol`. |
| Using `h2c` to enable HTTP/2 over HTTPS. | Wrong negotiation mechanism. | Use **h2** via TLS ALPN. |
| Assuming `curl --http2` guarantees `h2`. | May fall back or lack build support. | Check actual protocol / curl build. |
| Assuming `CONNECT HTTP/1.1` means origin uses HTTP/1.1. | Confuses proxy control hop with TLS tunnel. | Measure ALPN inside the tunnel. |
| Assuming reverse proxy `h2` means backend uses `h2`. | Misses HTTP/1.1 upstream bottlenecks. | Instrument every hop. |
| Auto-following redirects and forwarding `Authorization`. | Leaks Bearer token to another host. | Revalidate origin/host/audience; restrict redirects. |
| Sharing a cert SAN to let all credentials coalesce. | Leaks tokens across wrong audiences/tenants. | Per-request token selection; pool isolation when needed. |
| Treating HTTP/2 one connection = one request. | Wrong sizing and pool saturation diagnosis. | Count streams and in-flight operations. |
| Raising `maxConnections` infinitely to "fix" stream stalls. | More sockets still hit quotas and can trigger 503. | Measure stream flow control and upstream capacity. |
| Adding `Connection: keep-alive` to every HTTP/2 request. | Invalid/unneeded header in `h2`. | Let standard transport manage framing. |
| Parsing HTTP/2 bytes with an HTTP/1.1 text parser. | Protocol error or unreadable data. | Use an HTTP/2-aware client. |
| Retrying every `RST_STREAM` like a `GET`. | `POST` may have committed, causing duplicates. | Idempotency, retry budget, and uncertain-outcome handling. |
| Treating `421` as a TLS handshake exception. | Misdiagnoses the layer. | `421` is an HTTP response; inspect coalescing/authority. |
| Treating HTTP `407` as OAuth `401`. | Pointless token refreshes. | Separate proxy authentication from resource authentication. |
| Enabling verbose wiretap/handshake logs in prod with creds. | Leaks `Authorization`/cert details/PII. | Redaction and test-only diagnostics. |
| Testing on `localhost` and claiming prod DNS SNI works. | `localhost`/IP have special SNI behavior. | Test with fake DNS hostname and matching cert SAN. |
| Running `h2` tests with TLS trust-all. | Masks the very failures tests should catch. | Narrowly scoped test CA/cert trust. |
| Treating a `200` response as proof of ALPN `h2`. | HTTP/1.1 also returns 200. | Assert actual negotiated protocol. |
| Assuming TLS handshake success means HTTP/2 `SETTINGS` worked. | Framing/proxy misconfigs surface after TLS. | Verify `SETTINGS`, frames, and stream lifecycle. |

### 19.1. Identifying Failures with Three Questions

When HTTP/2 fails, answer in order:

1. **Is the TCP/TLS peer right?** Verify URI host, DNS/IP, proxy, certificate, SNI, and hostname verification.
2. **What did ALPN select?** Verify client offer, server policy, and actual negotiated protocol on the hop the client sees.
3. **Is the HTTP/2 exchange valid?** Verify connection preface, `SETTINGS`, frames/streams, `:authority`, `GOAWAY`/`RST_STREAM`, status, and body.

Following this order avoids "fixing" an HTTP/2 flow-control issue by disabling TLS validation or swapping the wrong Bearer token.

### 19.2. Short Scenario Exercises

**Scenario A:** JDK `HttpClient` gets 200 with `response.version()=HTTP_1_1`, yet partner docs say HTTP/2 is supported. Check whether the client sent ALPN `h2`, hostname/SNI are right, the TLS peer is an intermediary ingress/proxy, and ingress has `h2` enabled downstream. A 200 response does not guarantee `h2`.

**Scenario B:** Connecting by IP throws hostname mismatch, while the domain URL works. Most likely URI host/SNI and certificate SAN no longer align on the IP. Keep the domain URL and use a controlled DNS override if testing a specific IP; do not disable verification.

**Scenario C:** Curl through a forward proxy logs `CONNECT HTTP/1.1` followed by `ALPN h2`. There is no contradiction: CONNECT governs the tunnel, while ALPN happens in TLS inside the tunnel or at an intercepting TLS peer depending on the proxy.

**Scenario D:** After enabling HTTP/2, an API returns `421 Misdirected Request`. Check `:authority`, TLS connection coalescing, SNI, and ingress vhost mapping. Do not assume 421 is a connect timeout.

**Scenario E:** The service mesh reports `h2`, yet the Java app uses HTTP/1.1. Mesh → backend may be `h2` while Java → sidecar is `h1`; measure each hop and security boundary.

## 20. Production Implementation Checklist

1. **Keep the HTTPS URI hostname accurate**; never swap it for an IP just to bypass DNS.
2. **Distinguish four names**: DNS host, SNI, certificate SAN, and HTTP `Host`/`:authority`.
3. **Ensure trust chain and hostname verification**; never trust-all or disable verification.
4. **Enforce modern TLS policy** per org/JDK/partner standards; never revive weak ciphers to trigger `h2`.
5. **Use ALPN `h2` and `http/1.1` intentionally** when preferring `h2` with fallback; use `h2`-only only when mandated and tested.
6. **Never confuse `h2c` with `h2`**; cleartext HTTP/2 is not HTTPS HTTP/2.
7. **Measure actual negotiated HTTP protocol** via `response.version`/`response.protocol` or instrumentation.
8. **Separate proxy CONNECT from origin HTTP**; never infer origin protocol from a `CONNECT HTTP/1.1` line.
9. **Diagram TLS termination/re-encryption per hop**, noting SNI/ALPN/certs separately when multiple hops exist.
10. **Prevent proxies from forwarding `Authorization`/`Cookie` to wrong origins**; scope credentials by audience, scope, and trust boundary.
11. **Verify approved TLS interception** and ensure it does not violate mTLS/pinning/data policies.
12. **Do not equate connection count with stream count**; HTTP/2 multiplexing needs in-flight/stream metrics.
13. **Set finite pool/pending acquisition timeouts** and monitor active/idle/pending.
14. **Use `flatMap` concurrency, bulkheads, and rate limiters matching upstream capacity**, preventing unbounded multiplexed load.
15. **Configure proper connect/TLS/response/overall deadlines** and classify errors by phase.
16. **Retry safely with idempotency/replayability**, especially around `GOAWAY`/`RST_STREAM` or lost `POST` responses.
17. **Inspect HTTP/2 framing/`SETTINGS`/proxy headers** on protocol errors; never fix by disabling TLS.
18. **Test both `h2` success and `h1` fallback** with proper test HTTPS certificates and SANs.
19. **Test wrong/missing SNI**, invalid certs, non-overlapping ALPN, and 421 in mock fixtures.
20. **Test proxy CONNECT/tunnel and TLS interception separately**, never collapsing them into one case.
21. **Restrict debug logs/wiretaps** and redact `Authorization`, signed URLs, cookies, and TLS diagnostics.
22. **Ensure cleanup** of SSL sockets, `HttpResponse` bodies, Reactor Netty providers, test proxies, and certificate fixtures.
23. **Measure throughput/p99/stream resets/`GOAWAY`** after migrating to `h2`, not just HTTP 200 rates.
24. **Evaluate coalescing/connection reuse** against origin/cert/tenant/credential separation.
25. **Maintain an operational fallback to HTTP/1.1** if upstream/proxy `h2` proves unstable and the contract permits it.

### Self-Check Questions

1. At what stage of the TLS handshake does SNI appear, and why can't you replace it using only the HTTP `Host` header?
2. Does ALPN selecting **h2** mean the HTTPS request succeeded? Which steps remain?
3. When a URL switches from `api.example.com` to `203.0.113.20`, why can cert validation fail even though it's the same IP?
4. Does TLS 1.3 encrypt SNI by default? What role does ECH play?
5. Is ALPN selection per request or per TLS connection?
6. How does `h2` differ from `h2c` and `h3` in transport and negotiation?
7. Why does JDK `HttpClient.Version.HTTP_2` not replace checking `HttpResponse.version()`?
8. In OkHttp, how do `client.protocols()` and `Response.protocol()` differ?
9. Why can an HTTP/1.1 `CONNECT` through a forward proxy still lead to an HTTP/2 request at the origin?
10. Can a reverse proxy serve `h2` to clients while using `h1` to the backend? Why?
11. How does TLS interception alter the TLS peer/certificate and ALPN per hop?
12. Does HTTP/2 `maxConnections=4` guarantee at most four concurrent HTTP requests?
13. Does HTTP/2 coalescing resend SNI for each new `:authority`?
14. How does HTTP 421 differ from a TLS handshake failure?
15. Should origin A's Bearer token be sent automatically to origin B over a coalesced connection?
16. Why can disabling the trust manager in an `h2` test hide a critical defect?
17. Which API proves the actual HTTP/2 protocol in a `MockWebServer` TLS test?
18. To prove which SNI a real `ClientHello` contained, what extra evidence is needed beyond a 200 response?
19. Why must reset HTTP/2 streams not trigger unconditional `POST` retries?
20. Which two metrics should be added when migrating from HTTP/1.1 to HTTP/2 to avoid misreading connection utilization?

**Conclusion:** **SNI** helps the TLS server identify the virtual host to pick a TLS configuration, **ALPN** selects the application protocol over the TLS connection, and **HTTP/2** runs streams, frames, and flow control after the handshake. With proxies, each **TLS/HTTP hop** can use a different protocol: HTTP/1.1 `CONNECT` does not preclude `h2` inside the tunnel, and ingress `h2` does not guarantee backend `h2`. A reliable HTTP client must **verify TLS identity, measure the actual protocol, scope credentials to the right origin, understand multiplexing/pooling, cap load, and test failure modes at the right layer**.

### References

- [RFC 6066 — TLS Extensions, Server Name Indication](https://www.rfc-editor.org/rfc/rfc6066) — SNI extension and TLS virtual hosting.
- [RFC 7301 — TLS Application-Layer Protocol Negotiation Extension](https://www.rfc-editor.org/rfc/rfc7301) — ALPN offer/selection.
- [RFC 8446 — TLS 1.3](https://www.rfc-editor.org/rfc/rfc8446) — TLS handshake and cryptographic protections.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113) — HTTP/2 frames, streams, flow control, TLS requirements, and ALPN `h2`.
- [RFC 7541 — HPACK: Header Compression for HTTP/2](https://www.rfc-editor.org/rfc/rfc7541) — HTTP/2 header compression.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) — methods, authority, 421 Misdirected Request, and retry implications.
- [RFC 2817 — Upgrading to TLS Within HTTP/1.1](https://www.rfc-editor.org/rfc/rfc2817) — historical CONNECT/Upgrade semantics; cross-reference current HTTP Semantics.
- [RFC 9000 — QUIC Transport](https://www.rfc-editor.org/rfc/rfc9000) — transport for HTTP/3.
- [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114) — HTTP/3 and QUIC protocol mapping.
- [Java SE 21 — HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html) — HTTP/2 preference, proxy, TLS parameters.
- [Java SE 21 — HttpResponse](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpResponse.html) — negotiated `response.version()`.
- [Java SE 21 — SSLParameters](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/javax/net/ssl/SSLParameters.html) — SNI, ALPN, endpoint identification.
- [Java SE 21 — SSLSocket](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/javax/net/ssl/SSLSocket.html) — TLS handshake and `getApplicationProtocol()`.
- [Spring Framework — WebClient](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html) — WebClient and Reactor Netty connector.
- [Reactor Netty — HTTP Client](https://projectreactor.io/docs/netty/release/reference/http-client.html) — H2/H2C/HTTP11, TLS, pooling, and proxies.
- [OkHttp — HTTPS](https://square.github.io/okhttp/features/https/) — TLS, certificates, and hostname verification.
- [OkHttp — MockWebServer](https://square.github.io/okhttp/features/mockwebserver/) — HTTP/HTTPS test fixture.
- [OkHttp — TLS Testing](https://square.github.io/okhttp/features/https/#self-signed-server-certificates) — `HandshakeCertificates`/`HeldCertificate` for testing.
- [OpenSSL — s_client manual](https://docs.openssl.org/3.0/man1/openssl-s_client/) — SNI, ALPN, and certificate diagnostics.
- [curl — HTTP/2](https://curl.se/docs/http2.html) — HTTP/2 support and command-line behavior.
