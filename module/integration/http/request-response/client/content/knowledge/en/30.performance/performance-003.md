# Distinguishing First Call, Warm Connection, and TLS Handshake

An OrderService using Java 21 calls Inventory over HTTPS. The first call takes 230 ms; the second call to the same endpoint takes only 28 ms; after 40 seconds of idle time, the third call rises to 110 ms. One engineer concludes "TLS takes 202 ms," another assumes "warm connections always take 28 ms," and operations proposes increasing the connection pool tenfold. All three conclusions **lack evidence**: the first call may include JVM/client/class initialization, DNS lookup, TCP connect, TLS handshake, HTTP/2 negotiation, and server warm-up; the subsequent request may reuse an open socket; the final request may have to reconnect due to an idle timeout yet benefit from **TLS session resumption**.

This lesson belongs to the **Performance** chapter of module `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`—building reliable HTTP clients for service integration: URIs, headers, methods, and responses; authentication, timeouts, retries, connections; JDK HttpClient, Spring RestClient/WebClient, error handling, observability, and abnormal network testing. This lesson focuses on **distinguishing the first call, warm connections, and TLS handshakes**, avoiding confusing total latency with security session establishment latency.

Examples use **Java 21**, **Spring Framework 6.1 / Spring Boot 3.3**, **JDK HttpClient**, **Apache HttpClient 5**, **Spring RestClient**, **WebClient/Reactor Netty**, **JUnit 5**, and network measurement tools. Latency figures in this lesson are illustrative only, **not empirical benchmarks or SLOs applicable to every system**.

**Learning objectives:** After this lesson, you will be able to design proper cold/warm comparison experiments, understand when a TLS handshake actually occurs, measure individual segments of the path, distinguish TCP reuse from TLS session resumption, control pool/lifecycle behavior, and analyze p50/p95/p99 latency without sacrificing TLS verification.

## 1. Three States That Must Not Be Lumped Together as "First/Slow Request"

| State | New TCP Connection? | New TLS Handshake? | Meaning |
|---|---|---|---|
| **First call in process** | Usually yes, though not always | Usually yes for HTTPS | May include JVM/client/server warm-up |
| **Warm connection reuse** | **No**, uses live TCP socket | **No**, uses established TLS channel | Saves DNS/connect/handshake on the same connection |
| **New TCP + full TLS handshake** | Yes | Yes, full handshake | E.g., no session yet or ticket unusable |
| **New TCP + resumed TLS handshake** | Yes | Yes, abbreviated per TLS version | Not connection reuse |
| **HTTP/2 new stream on warm connection** | No | No | Multiple streams share one HTTP/2 connection |
| **New HTTP/1.1 after Connection: close/idle eviction** | Yes | Yes if HTTPS | Pool forced to reconnect |
| **TLS terminated at proxy** | Depends on hop | May occur separately at client→proxy/proxy→origin | One HTTP call spans multiple trust/network hops |

**Key point:** TLS session resumption **does not** mean the old TCP socket is still open. It is a new handshake using prior session state to reduce cost when protocol and server permit. Conversely, a request over a warm connection already encrypted with active TLS **needs no new handshake** per HTTP request.

### 1.1. "First Call" Is an Observational Description, Not a Protocol Phase

"First time" can mean several different things:

1. First HTTP request since JVM startup.
2. First request since creating **a new HttpClient instance**.
3. First request to **an origin** (scheme, host, port).
4. First request after DNS records expire / cache miss.
5. First request after the server/proxy closes an idle connection.
6. First request after TLS certificate/credential rotation.
7. First request on a new TCP connection when TLS already holds a session ticket.
8. First request after a cold deployment of the **downstream server**.

Each case has different causes and measurement techniques. Do not label a single dashboard metric `cold_tls_latency` for all of these events.

### 1.2. One Client May Open Multiple Connections

A single `HttpClient`, `RestClient`, or `WebClient` instance is typically reused, yet it can open **multiple sockets/HTTP connections** to the same downstream when concurrency increases, connections become idle/expired, proxies change, HTTP/2 max concurrent streams are hit, or routes/credentials differ. Therefore, `keeping a singleton client` is a **helpful condition**, not proof that every request travels over a warm connection.

## 2. Decomposing Latency from Application to Upstream

For a successful call returning a full body, an approximate mental model is:

\[
T_{\text{end-to-end}}
= T_{\text{app-prep}}
+ T_{\text{pool-wait}}
+ T_{\text{dns}}
+ T_{\text{tcp-connect}}
+ T_{\text{proxy}}
+ T_{\text{tls}}
+ T_{\text{request-write}}
+ T_{\text{server+network}}
+ T_{\text{response-body}}
+ T_{\text{decode+validate}}
\]

This is a **contributor model**, not a literal sum directly emitted by every HTTP library. Phases may overlap (async I/O, DNS cache, HTTP/2 multiplexing); the TLS handshake involves network round trips; request/response bytes may span multiple round trips; proxies or servers also introduce queueing.

When retries exist, you can extend it:

\[
T_{\text{logical call}}
\approx \sum_{i=1}^{A} T_{\text{attempt},i}
+ \sum_{j=1}^{A-1} T_{\text{backoff},j}
+ T_{\text{mapping/fallback}}
\]

where \(A\) is the number of HTTP attempts. In that case, an HTTP client metric for **one attempt** differs from the latency of **one logical operation**.

### 2.1. Example Timeline: First Call

```mermaid
sequenceDiagram
    autonumber
    participant App as OrderService
    participant DNS as DNS/Resolver
    participant Net as TCP/Proxy
    participant TLS as TLS endpoint
    participant API as Inventory API
    App->>App: First call: initialization, codecs (possible)
    App->>DNS: Resolve inventory.partner.example
    DNS-->>App: IP addresses
    App->>Net: TCP SYN/connect
    Net-->>App: TCP established
    App->>TLS: TLS ClientHello + handshake
    TLS-->>App: Verified TLS session + ALPN
    App->>API: HTTP request
    API-->>App: HTTP headers + body
    App->>App: Decode, validate, map result
```

### 2.2. Example Timeline: Warm Connection

```mermaid
sequenceDiagram
    participant App as OrderService
    participant Conn as Existing TCP+TLS connection
    participant API as Inventory API
    App->>Conn: Lease/reuse existing connection or H2 stream
    Conn->>API: HTTP request
    API-->>Conn: HTTP response
    Conn-->>App: Response body
    Note over App,Conn: No new DNS/TCP/TLS establishment for this exchange
```

Even when warm, pool wait, request encoding, network transit, CPU, and body decoding remain. **A warm connection does not mean requests are always fast** if upstream is slow, throttled by quota, or heavily queued.

### 2.3. Example Timeline: Reconnect with TLS Resumed

```mermaid
sequenceDiagram
    participant App as OrderService
    participant Net as New TCP connection
    participant TLS as TLS endpoint
    participant API as Inventory API
    App->>Net: New TCP connect after idle close
    Net-->>App: Connected
    App->>TLS: New ClientHello with resumable session state
    TLS-->>App: TLS resumed handshake if accepted
    App->>API: HTTP request on NEW TCP/TLS connection
    API-->>App: HTTP response
    Note over App,TLS: Faster handshake may be possible; not socket reuse
```

You cannot conclude resumption succeeded merely because reconnect time was short; you need TLS debug/event/protocol evidence.

## 3. What Makes First Calls Slow Besides TLS

### 3.1. JVM/Class Initialization and JIT

Java 21 may execute class loading, security provider/JSSE initialization, Jackson codec initialization, logging/tracing initialization, lazy bean setup, and JIT compilation during initial calls. When benchmarking an application's first call, these costs are easily conflated with DNS/TLS.

For example, `new ObjectMapper()` on the first request path building module mappings for the first time can inflate full end-to-end latency; that is not a TLS handshake.

**Practice:** Separate client/mapper initialization time from HTTP calls, pre-configuring/allocating resources before live traffic where appropriate. Measure **both** production cold startup and steady-state; do not exclude cold startup from SLOs if real users experience it.

### 3.2. DNS Resolution/Caching

- The first call to a hostname may require a DNS lookup.
- The JVM/OS/resolver may cache records per TTL and security policy.
- Cached DNS does not imply an open TCP connection exists.
- A cached DNS entry can still trigger a new TCP/TLS connection.
- DNS cache TTLs/split DNS/service discovery changes can make the "first call" on a new route slow.

Do not call `InetAddress.getByName()` before every request just to "warm DNS": this can skew DNS metrics, hit a different cache from the real code path, or use stale IPs. Test according to the actual resolver/client design.

### 3.3. TCP Connect and Network RTT

A standard TCP handshake exchanges SYN/SYN-ACK/ACK packets and is affected by RTT, congestion, packet loss, proxies/NAT/firewalls. If a server actively refuses or routing fails, it may time out before TLS. IPv4/IPv6 address selection and fallback also affect connect time.

A `connectTimeout` covers TCP connection establishment per client library semantics; it **does not automatically mean all of DNS+TLS+HTTP request fits within it**.

### 3.4. HTTPS Through a Proxy

With a forward HTTP proxy for HTTPS, the client may need to:

1. Establish TCP to the proxy.
2. Send HTTP `CONNECT host:443` to open a tunnel.
3. Perform the TLS handshake through the tunnel to the origin (or to a TLS inspection device per policy).
4. Send the HTTP request inside the encrypted channel.

An HTTPS call through a corporate proxy can incur more round trips than a direct connection. Do not classify all extra latency as "slow TLS" when proxy CONNECT/407/DNS are also involved.

### 3.5. Server-Side Cold Path

A fast TLS handshake does not guarantee a fast response. Upstream may cold-start a container, load a model, initialize a DB pool/cache, compile templates, or validate a token for the first time. A warm TCP/TLS connection can still encounter server-side cold latency.

Distinguish via TLS/network phase timing, upstream server traces, readiness/cache metrics, TTFB, and request body consumption. Never infer server coldness from a single HTTP stopwatch.

## 4. Warm Connections in HTTP/1.1: Keep-Alive and Pooling

### 4.1. What Does Connection Reuse Save?

With an HTTP/1.1 persistent connection, the client can send the next request on the same TCP+TLS socket if:

- The prior response was fully read/closed properly so the connection returns to the pool.
- The server/proxy permits keep-alive and has not closed the socket.
- The pool has not evicted it due to max idle/max lifetime/TTL.
- Route/proxy/TLS identity remain compatible.
- The client library did not open a new connection due to concurrency or per-route limits.

Under these conditions, the second request avoids paying TCP connect + TLS handshake **again**.

### 4.2. Response Body Lifecycle Is a Prerequisite

A common mistake:

```java
HttpResponse<InputStream> response = http.send(
        request, HttpResponse.BodyHandlers.ofInputStream());

// WRONG if body is never read/closed:
return response.statusCode();
```

Failing to consume/close the body can hold resources, prevent connection reuse, or cause pool saturation, depending on JDK client/protocol. Safe approach when the body is unneeded:

```java
HttpResponse<Void> response = http.send(
        request, HttpResponse.BodyHandlers.discarding());

int status = response.statusCode();
```

When reading the stream:

```java
HttpResponse<InputStream> response = http.send(
        request, HttpResponse.BodyHandlers.ofInputStream());

try (InputStream body = response.body()) {
    // Read bounded body or consume stream as contract requires.
}
```

Closing mid-body in HTTP/1.1 **may prevent socket reuse** because message framing was not consumed; closing the stream prevents leaks, rather than guaranteeing the socket will always return to the pool.

### 4.3. Idle Connections Can Die Silently

Proxies/NATs/load balancers may drop idle connections without the pool immediately knowing. Reusing a socket closed remotely can trigger a connection reset and force a reconnect. Failing before sending/receiving differs from a POST that reached upstream: **never auto-retry side-effecting operations** merely because the error occurred on a reused socket.

### 4.4. Keep-Alive Does Not Mean "Keep One Socket Forever"

Holding many idle sockets costs file descriptors, memory, NAT entries, upstream connection quotas, and impacts certificate/credential rotation. Balance pool size, max idle time, max lifetime, and connection eviction according to traffic/SLO/trust boundaries.

## 5. HTTP/2: Stream Reuse and Multiplexing Differ from HTTP/1.1 Keep-Alive

HTTP/2 allows multiple concurrent request/response streams to share **one TCP+TLS connection** after negotiation (typically via ALPN for HTTPS).

| Property | HTTP/1.1 | HTTP/2 |
|---|---|---|
| Concurrent requests per connection | Typically one active exchange per connection without pipelining | Multiple streams can multiplex |
| TLS handshake per HTTP request | No if keep-alive reused | No if connection already exists |
| Concurrency | Multiple connections when needed | Depends on max concurrent streams/flow control |
| Head-of-line blocking | HTTP/1.1 per connection; TCP still has HoL | Streams independent at HTTP layer, yet **TCP HoL remains** |
| Connection pooling | Usually caps total/per-route connections | Must understand streams/connection and connector policy |
| Protocol selection | HTTP/1.1 | TLS ALPN (typical) or h2c in supported environments |

Do not assume running HTTP/2 keeps every connection hot automatically: servers can still close connections, send GOAWAY, clients may open new connections or use different routes, and TCP packet loss affects all streams on that connection.

### 5.1. Checking Actual Protocol in JDK HttpClient

```java
HttpResponse<String> response =
        client.send(
            request, HttpResponse.BodyHandlers.ofString());

System.out.println(response.version());
```

The value may be `HttpClient.Version.HTTP_2` or `HTTP_1_1`. Configuring `version(HTTP_2)` as a preference **does not guarantee** the server, TLS/ALPN, or proxy negotiated HTTP/2.

### 5.2. Do Not Count TCP Sockets to Infer Request Count

One HTTP/2 socket can handle many concurrent streams; a low leased-connections chart does not mean low load. Measure active streams/requests, stream queues, flow-control pressure, p95/p99, and network errors. Conversely, an HTTP/1.1 per-route pool may have to open many sockets for 100 concurrent requests.

## 6. What Does a TLS Handshake Do and Where Is the Cost?

TLS establishes a channel involving:

- Version and cipher suite negotiation.
- Server certificate and hostname verification; optionally mTLS client certificates.
- Key exchange/establishment, transcript verification, and proof both peers possess appropriate keys.
- ALPN negotiation (e.g., h2/http1.1) where supported.
- CPU cost for encryption/signatures/verification, certificate chains, and potentially OCSP/CRL depending on config.
- **Network round trips** between client and server.

Once the handshake succeeds, HTTP application data travels inside the encrypted channel. **Record encryption still consumes CPU** on every request, which is distinct from redoing a full TLS handshake.

### 6.1. TLS 1.2 and TLS 1.3 — Simplified RTT Models

For a full handshake under typical conditions:

- **TLS 1.2**: the handshake generally requires around **2 RTT** before application data is exchanged normally.
- **TLS 1.3**: a full handshake generally requires around **1 RTT** before the client sends application data with appropriate keys.

These are **protocol models**, not absolute wall-clock formulas. Certificate validation, CPU, packet loss, network proxies, OCSP policies, and handshake variants can alter observed numbers. Do not mechanically add these RTTs to TTFB if captures already include overlapping durations.

### 6.2. TLS 1.3 Does Not Mean "Zero Handshake"

A TLS 1.3 full handshake still requires exchange and verification. In TLS 1.3, **0-RTT early data** is a separate mechanism using PSK/resumption and carries replay risks; **do not** assume Java 21 JDK HttpClient or Spring RestClient/WebClient sends HTTP requests using 0-RTT by default. Verify stack support/config and security policy; side-effecting operations like Payment POSTs should not automatically be sent over 0-RTT.

### 6.3. Mutual TLS Changes the Handshake

When the client must present a certificate and prove private-key possession, the handshake performs additional processing/verification. Do not compare an mTLS Payment endpoint against server-authenticated TLS Inventory and blame the whole difference on a "slower library"; CPU, network route, pools, server load, and cipher suites also differ.

### 6.4. RTT Count Does Not Directly Equal Total Request Time

With RTT ≈ 40 ms, a new full TCP+TLS setup incurs notable overhead compared to a warm connection. Yet a 10 MB response body, a 500 ms upstream query, or an 800 ms connection pool wait makes total duration far larger. Measure each phase instead of reading HTTP p95 and labeling all of it `TLS handshake time`.

## 7. TLS Session Resumption Is Not TCP Connection Reuse

TLS resumption leverages session state/PSK or session tickets per TLS version and server configuration to shorten the handshake **on a new connection**.

| Mechanism | New TCP Socket? | Handshake? | Conditions |
|---|---|---|---|
| Reuse existing TLS connection | No | No | Socket/TLS channel remains alive |
| TLS 1.2 session resumption | Yes | Resumed handshake | Session state/IDs/tickets accepted |
| TLS 1.3 PSK resumption | Yes | Resumed handshake | PSK/ticket accepted, matching context |
| TLS 1.3 0-RTT early data | Yes | Resumed + early data | Stack and server permit; replay safeguards |
| Full TLS handshake | Yes | Full | Not resumed or unavailable |

### 7.1. Resumption Is Not Guaranteed

Servers may not issue tickets, tickets expire, keys rotate, TLS identity changes, session caches mismatch, or security policies forbid reuse. Clients may not store/reuse session state per route; a TLS termination proxy/load balancer may switch nodes/keys. **Never use wall-clock differences to assert confidently that a session resumed.**

### 7.2. SSLContext and Session Cache

Java JSSE has `SSLSessionContext`/session caches and TLS settings; actual resumption depends on implementation, TLS version, session tickets, endpoint/hostname, SSLContext reuse, and server policy. Creating a new `SSLContext` or client per request can lose state-reuse opportunities in some codepaths, yet conversely keeping a singleton `SSLContext` does not always guarantee resumption.

### 7.3. Avoid "Optimizing" by Disabling Security

Never:

- Use a `TrustManager` accepting all certificates.
- Disable hostname verification.
- Attach a permissive global `SSLContext` to reduce handshake failures.
- Automatically drop pinning/trust policies when servers rotate certificates.
- Send idempotency-sensitive POSTs over early data without checking replay protection.

Certificate validation is the **security purpose of TLS**, not overhead you are allowed to strip. Valid optimizations prioritize keep-alive, pooling, routing, eliminating unnecessary reconnects, and secure TLS configuration.

## 8. "Warm" Has Multiple Levels: Warm Process, DNS, TCP, TLS, and Server

Proposed measurable state labels:

| Experiment Label | JVM/Client | DNS | TCP | TLS | Server |
|---|---|---|---|---|---|
| `cold-process-first-request` | New | Unknown | Unknown | Unknown | Unknown |
| `warm-process-new-client` | Warm | May be cached | Usually needs own TCP | May be full/resumed | May be warm |
| `warm-client-new-connection` | Reused client | May be cached | **New** | Full or resumed | May be warm |
| `hot-connection-sequential` | Reused | No new lookup on exchange | Reused | No new handshake | May be warm |
| `hot-http2-concurrent-stream` | Reused | No new lookup on exchange | Reused | No new handshake | May be warm |
| `idle-expired-reconnect` | Reused | May be cached | New | Full/resumed | May be warm |
| `new-origin-first-call` | Reused client | May need new lookup | New | Full/resumed per origin | May be warm |

**Measurement lesson:** Aim to compare one variable while holding the rest fixed. For example, to compare full TLS against resumed TLS, do not change the server, certificate, network route, and HTTP protocol in the same test.

### 8.1. Valid Comparison Pairs

- **First call vs immediate second call:** illustrates the difference, yet **does not pinpoint the cause**.
- **New connection full vs new connection resumed:** compares verified session state/captures.
- **Reused TCP vs new TCP:** compares connect/handshake overhead; requires proving socket reuse/creation.
- **HTTP/1.1 vs HTTP/2:** compares protocols with identical network/headers/body/concurrency, recording actual protocol.
- **Warm throughput:** measured after controlled warm-up under concurrency budgets, distinct from first-call latency.

### 8.2. Do Not Treat `curl` as Equivalent to Java Without Verification

A `curl` command has a different resolver, TLS backend, connection caching, proxy env, HTTP/2 settings, and cert store than JSSE/Apache HC5/Reactor Netty. Curl timings help decompose network paths, but do not prove `JDK HttpClient.send()` has identical handshake timing. Only compare under controlled alignment of TLS versions, route, proxy, HTTP protocol, and trust config.

## 9. Experiment Design: Measure the Same Work, Change One Condition

A reliable benchmark requires consistent **protocol, topology, load, and measurement**.

### 9.1. Data Recording Schema

For each request/operation, record:

| Field | Example | Reason |
|---|---|---|
| `downstream` | inventory | Isolate target system |
| `operation` | get-stock | Avoid mixing small GETs with file downloads |
| `iteration` | 0...99 | Identify first request and sequence |
| `client_instance_id` | client-A | Distinguish new/reused HttpClient |
| `origin` | trusted origin alias | Distinguish host/port/scheme |
| `http.version` | HTTP_1_1 / HTTP_2 | Verify actual protocol |
| `status/error_kind` | 200 / IO_ERROR | Avoid filtering out failures |
| `elapsed_ms` | 31.8 | Duration around defined exchange |
| `body_bytes` | 2048 | Verify equal payload sizes |
| `connection_id` | test-only ID | When proving socket reuse |
| `tls_handshake_evidence` | full/resumed/none/unknown | Do not guess from stopwatch |
| `phase_timing` | DNS, connect, TLS, TTFB... | If network/JSSE instrumentation exists |
| `retry_attempt` | 1,2,... | Avoid confusing retry latency |
| `pool_pending` | 0 | Separate queueing from handshakes |

Never attach `client_instance_id`, raw URLs, request IDs, or connection IDs to **Prometheus metric labels** in production: they cause high cardinality. In a **test dataset**, controlled identifiers can be logged for analysis.

### 9.2. Controlled Experiment Suite

| Experiment | Setup | What to Verify |
|---|---|---|
| A — first call | New JVM + client, 1 GET | "Cold end-to-end," not attributed solely to TLS |
| B — hot sequential | Keep client, next GET after response completes | Same socket (H1) or H2 connection, no handshake |
| C — idle reconnect | Pause past controlled server idle TTL | New socket, potentially full/resumed TLS |
| D — forced new connection | Force new connection via controlled mechanism | Handshake occurs, measure protocol |
| E — resumed handshake | Valid TLS session/ticket, new socket | Verify resumption rather than assuming |
| F — parallel H1 | 20 concurrent GETs, same pool | Pool size/queue and multiple TCP handshakes |
| G — parallel H2 | 20 concurrent streams | H2 multiplexing/flow control |
| H — slow server body | Fast headers, dripping body | TTFB differs from full-body |
| I — rotating proxy endpoint | Direct vs CONNECT | Proxy impact |
| J — high churn | Server closes/restarts connections | Rising reconnect/handshake rate |

Never use side-effecting endpoints like Payment POST to "benchmark 1,000 times"; use a **read-only synthetic endpoint** or sandbox with clear safety/idempotency semantics. Do not drive heavy load against real partner services outside permitted quotas.

### 9.3. Controlling Confounding Factors

- Fix payload, method, HTTP version, TLS versions, request headers, and response compression.
- Use the same origin and DNS route, or log DNS/remote address changes.
- Fix/record proxy, container CPU limits, network latency, and client/server load.
- Isolate JIT/client initialization using a warm-up with a recorded iteration count; do not erase real cold data if SLOs care about it.
- Repeat cold-process trials across independent runs; a single restart provides no statistical distribution.
- Randomize/interleave test scenarios in a controlled manner to avoid server load or thermal drift bias.
- Record errors/timeouts too; never drop the slowest request as an "outlier" without a measurable cause.
- Do not change connection pool size simultaneously with TLS version when trying to isolate differences.
- Align time windows and compare p50/p95/p99 with sufficient samples; p99 over 10 requests fluctuates wildly.

## 10. Java 21 JDK HttpClient: Reusing Instances for HTTPS Calls

JDK `java.net.http.HttpClient` is designed to be configured and reused, maintaining internal connection management. **Never instantiate a new client per HTTP request** for coding convenience: doing so increases resource creation cost and destroys connection reuse opportunities.

### 10.1. Creating the Client at Application Lifecycle

```java
import java.net.http.HttpClient;
import java.time.Duration;

HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofMillis(700))
        .followRedirects(HttpClient.Redirect.NEVER)
        .version(HttpClient.Version.HTTP_2)
        .build();
```

- `connectTimeout` applies when establishing a connection; requests on already-open connections do not reconnect.
- `version(HTTP_2)` is a **preference**; HTTP/1.1 may still be used depending on server/ALPN/proxy.
- `Redirect.NEVER` prevents unintended redirect hops; if following `Location` manually, validate origin/credentials.
- Client instances have a lifecycle; Java 21 supports `close()`/try-with-resources on `HttpClient`, so close at application shutdown, not per request.
- From this code alone, you **cannot** know which connection is hot or TLS-resumed. You must measure.

### 10.2. Reusing the Client and Reading the Complete Body

```java
import java.net.URI;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;

URI uri = URI.create(
        "https://inventory.partner.example/v1/health");

HttpRequest request = HttpRequest.newBuilder(uri)
        .timeout(Duration.ofSeconds(4))
        .header("Accept", "application/json")
        .GET()
        .build();

HttpResponse<String> first = client.send(
        request,
        HttpResponse.BodyHandlers.ofString(
                StandardCharsets.UTF_8));

HttpResponse<String> second = client.send(
        request,
        HttpResponse.BodyHandlers.ofString(
                StandardCharsets.UTF_8));
```

Reading the full `String` body completes the exchange before the next call. With response streaming, read/close the body per lifecycle rules. **Two calls on the same client do not guarantee the same socket** if the server closes it, routing changes, HTTP/2 sends GOAWAY, or pool rules intervene.

### 10.3. Simple In-Process Measurement Probe Example

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.concurrent.TimeUnit;

public final class SequentialHttpProbe {

    public static void main(String[] args)
            throws Exception {

        // Address must be an authorized HTTPS test endpoint.
        URI uri = URI.create(
                "https://inventory.partner.example/v1/health");

        try (HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(1))
                .version(HttpClient.Version.HTTP_2)
                .build()) {

            HttpRequest request = HttpRequest.newBuilder(uri)
                    .timeout(Duration.ofSeconds(5))
                    .GET()
                    .build();

            for (int i = 0; i < 30; i++) {
                long start = System.nanoTime();

                try {
                    HttpResponse<Void> response = client.send(
                            request,
                            HttpResponse.BodyHandlers.discarding());

                    double millis = (
                            System.nanoTime() - start)
                            / 1_000_000.0;

                    System.out.printf(
                            "iteration=%d status=%d version=%s duration_ms=%.3f%n",
                            i,
                            response.statusCode(),
                            response.version(),
                            millis);

                } catch (InterruptedException ex) {
                    Thread.currentThread().interrupt();
                    throw ex;
                }
            }
        }
    }
}
```

**Probe limitations:** This is a stopwatch for GETs whose bodies are discarded, measured until the `BodyHandler` completes; it **does not** break out DNS/TCP/TLS timings. Iteration 0 may be slower for reasons beyond TLS. 30 iterations are insufficient for reliable p99; on external networks, respect quotas and inspect status codes/response body semantics. To measure **full response decoding**, use `BodyHandlers.ofString()` plus JSON validation inside the timed operation; never compare `discarding()` against a file download.

### 10.4. Creating New Clients to "Force Cold" Is an Incomplete Experiment

```java
for (int i = 0; i < 10; i++) {
    try (HttpClient oneOff = HttpClient.newHttpClient()) {
        // Execute one GET...
    }
}
```

This pattern primarily measures **new client instance + network** relative to a reused instance. It **does not guarantee** a full TLS handshake every time: JSSE session state may be shared via `SSLContext`/provider or the server may accept resumption. JVM/DNS caches remain warm, and the server side may also be warm. Testing full-vs-resumed requires a dedicated TLS testbed inspecting actual handshake evidence.

### 10.5. Do Not Recreate Clients Per Principal When Request-Local Tokens Suffice

For bearer-auth HTTP APIs, the same HTTP transport can be safely reused **provided** per-request identity headers/cookie state are isolated, TLS trust/proxy match, and there is no shared global session jar. If mTLS client certificates/private keys differ per tenant, trust boundaries may require separate clients/`SSLContext` per identity with resource caps. Never store static mutable `Authorization`/`Cookie` values across distinct users.

## 11. Proving TCP Reuse and TLS Handshakes: A Stopwatch Is Not Enough

### 11.1. Three Levels of Evidence

| Level | Observation | Valid Conclusion? |
|---|---|---|
| **Weak** | Request 2 is faster than request 1 | Only that duration decreased |
| **Moderate** | Server logs same connection ID/remote port for two HTTP/1.1 requests | Evidence of TCP reuse in the test |
| **Strong** | Packet capture/TLS debug/transport events confirm handshake and session state | Can classify full/resumed/no handshake |

Do not use "second call took 30 ms" to tag `tls_resumed=true` in metrics; rely on trustworthy event/network data.

### 11.2. Test Server Recording Connection Identifiers

In a local HTTP/1.1 testbed, the server can log the remote client IP:port per request. If **two sequential requests** arrive from the same client source IP/port and the server confirms the connection stayed open, they likely used the same TCP connection. If the remote port changes, it is a new connection. This observation has limits behind proxies/NAT/HTTP/2; a proxy hop may hide the client's real socket from the origin's source IP/port.

To verify **TLS handshakes**, add logging/events at the TLS terminator or test HTTPS server; recording remote ports alone proves neither full nor resumed handshakes.

### 11.3. JSSE TLS Debug in Test Environments

When you need to inspect handshakes in JDK/JSSE, enable targeted diagnostics on the test process:

```text
-Djavax.net.debug=ssl,handshake,session
```

**Warning:** TLS debug output can be huge, exposing hostnames, certificate details, and sensitive config/debug state; never enable it broadly in production or push raw logs to unprotected storage. Look for evidence of `ClientHello/ServerHello`, protocol version, session ticket/PSK acceptance, and negotiated ALPN, correlating with the connection/test case. An application SSL handshake log does not measure full-body HTTP or business latency.

### 11.4. JFR and TLS/Network Metrics

Java Flight Recorder can emit events related to TLS handshakes, sockets, and networking when supported/enabled; exact event names and fields depend on JDK/tooling. Use it to confirm whether a handshake occurred, its protocol/cipher, and timestamps. Verify event enablement on the actual **Java 21 runtime**; do not assume Micrometer's `http.client.requests` exports a separate TLS-handshake timer by default.

Packet captures (Wireshark/tcpdump) help inspect DNS/TCP/TLS traffic, though TLS 1.3 encrypts many handshake details and proxies complicate paths; pair captures with test terminator/JSSE debug logs. Never capture/store production packets containing sensitive data outside policy.

### 11.5. Do Not Misattribute Another Connection's Handshake

When an HTTP/2 pool opens a second connection, handshake logs may interleave with an HTTP/2 stream running **on the first connection**. Correlate using origin, transport connection IDs, timestamps, and session context; do not conclude "request 5 suffered a handshake" just because a handshake log appeared near request 5.

## 12. Spring RestClient 6.1: One Client Bean, Controlled HC5 Connection Pool

Spring `RestClient` is a synchronous API; connection management/handshakes are handled by `ClientHttpRequestFactory` and the underlying HTTP engine. Example using **Apache HttpClient 5** with Spring Boot 3.3 to give Inventory its own pool and timeouts:

### 12.1. Connection Manager and Timeouts

```java
import java.time.Duration;
import org.apache.hc.client5.http.config.ConnectionConfig;
import org.apache.hc.client5.http.config.RequestConfig;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManagerBuilder;
import org.apache.hc.core5.util.TimeValue;
import org.apache.hc.core5.util.Timeout;

var manager =
        PoolingHttpClientConnectionManagerBuilder.create()
                .setMaxConnTotal(40)
                .setMaxConnPerRoute(12)
                .setDefaultConnectionConfig(
                        ConnectionConfig.custom()
                            .setConnectTimeout(
                                    Timeout.ofMilliseconds(700))
                            .build())
                .build();

var requestConfig = RequestConfig.custom()
        .setConnectionRequestTimeout(
                Timeout.ofMilliseconds(300))
        .setResponseTimeout(Timeout.ofSeconds(3))
        .build();

CloseableHttpClient apache = HttpClients.custom()
        .setConnectionManager(manager)
        .setDefaultRequestConfig(requestConfig)
        .evictExpiredConnections()
        .evictIdleConnections(TimeValue.ofSeconds(30))
        .build();
```

- `setConnectionRequestTimeout`: **waiting to lease a connection from the pool**, not TCP connect.
- `setConnectTimeout` on connection config: TCP connection establishment, not implicitly the entire TLS handshake.
- `setResponseTimeout`: response-related timeout per HC5 semantics, **not an overall business deadline** covering retry/backoff/JSON decode.
- `setMaxConnTotal/PerRoute`: concurrency bounds per resource pool; HTTP/2 servers/scenarios have engine-specific semantics.
- `evictIdleConnections`: reduces stale sockets yet increases reconnects/handshakes if set too low; eviction is not always beneficial.
- Proper client lifecycle/shutdown must close `CloseableHttpClient`; the snippet leaves it outside a Spring bean to avoid obscuring ownership.

### 12.2. RestClient Using the Configured Request Factory

```java
import org.springframework.http.client.HttpComponentsClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

RestClient inventoryRestClient = builder.clone()
        .baseUrl("https://inventory.partner.example")
        .requestFactory(
                new HttpComponentsClientHttpRequestFactory(apache))
        .build();
```

`builder` is a **Spring-injected** `RestClient.Builder` (in Spring Boot 3.3), preserving auto-configured observation/converters when managed properly. `apache` is an application singleton/bean that must be closed on shutdown; never instantiate `CloseableHttpClient` inside each handler/request. When upstreams differ in TLS proxy/mTLS trust, do not unconditionally share a single pool or credential context.

### 12.3. Configure Per Downstream Rather Than One Unquoted Shared Pool

Inventory GETs may need a large pool and short response timeout. Payment POSTs require different idempotency, TLS identity, and timeout policies. A shared `CloseableHttpClient` works only when TLS/proxy/credentials/lifecycle and priorities align; high-load apps may require separate connection managers/bulkheads so report requests cannot starve payments.

### 12.4. Spring RestTemplate and HTTP Interface

`RestTemplate` can use the same `HttpComponentsClientHttpRequestFactory`. Spring HTTP Interface proxies delegate to underlying RestClient/WebClient adapters, so **connection reuse depends on that transport**—using a proxy does not create a new pool. Framework integration tests must confirm proper bean/factory injection.

## 13. Spring WebClient 6.1: Reactor Netty Connection Reuse and Handshakes

`WebClient` is a fluent API; Reactor Netty `HttpClient`/`ConnectionProvider` typically manages the connection pool for nonblocking HTTP exchanges. A Spring Boot–managed `WebClient.Builder` can be customized via `ReactorClientHttpConnector`.

### 13.1. Bounded Pool Configuration

```java
import io.netty.channel.ChannelOption;
import java.time.Duration;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.http.client.HttpClient;
import reactor.netty.resources.ConnectionProvider;

ConnectionProvider provider =
        ConnectionProvider.builder("pricing-outbound")
                .maxConnections(40)
                .pendingAcquireTimeout(
                        Duration.ofMillis(400))
                .maxIdleTime(Duration.ofSeconds(30))
                .maxLifeTime(Duration.ofMinutes(10))
                .build();

HttpClient netty = HttpClient.create(provider)
        .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 700)
        .responseTimeout(Duration.ofSeconds(3));

WebClient pricing = builder.clone()
        .baseUrl("https://pricing.partner.example")
        .clientConnector(new ReactorClientHttpConnector(netty))
        .build();
```

`builder` is a Spring-injected `WebClient.Builder`. The demo omits full TLS/proxy/codec configuration, tracing, DNS resolver, or connection provider shutdown. **Dispose the provider per application lifecycle**; never create it per request. Production runs must measure active/idle/pending pool counts, acquire latency, and max concurrency; never pick `maxConnections` by guesswork.

### 13.2. Reactive Publishers Do Not Open Connections When Merely Created

```java
Mono<String> publisher = pricing.get()
        .uri("/v1/health")
        .retrieve()
        .bodyToMono(String.class);

// Publisher may not have executed the network exchange yet.
// The HTTP call starts upon subscribe.
String result = publisher.block();
```

This code only illustrates **laziness**. In reactive applications, **never call `block()` on a Reactor event loop**; use `flatMap`/operators, `StepVerifier` in tests, or a dedicated blocking boundary. When benchmarking, measure from **subscription** to terminal completion/cancellation, never the time spent constructing the `Mono`.

### 13.3. WebClient Must Consume/Release the Response Body

A WebClient pipeline with `bodyToMono(Dto.class)` decodes the body and completes; a `Flux<DataBuffer>` response body requires managing backpressure/cancellation/release when handled manually downstream. If the application cancels mid-body or fails to consume the response inside `exchangeToMono/Flux` per contract, the connection may not return to the pool or buffers may be retained. **Do not treat a singleton `WebClient` as proof of good connection reuse when the body lifecycle is broken.**

### 13.4. Reactor Netty Response Timeout Does Not Equal End-to-End Timeout

Reactor Netty's `responseTimeout(Duration)` governs response I/O semantics; it **does not** cover all retries, application processing, pool acquisition, or arbitrary downstream work. Enforce a deadline at the logical operation layer (e.g., Reactor `timeout` placed around the appropriate publisher) alongside a bounded retry budget. Within a reactive chain, timeout/cancellation also triggers cleanup semantics.

### 13.5. Should HTTP/1.1 vs HTTP/2 on WebClient Be Verified?

Yes. Protocol support/configuration varies by Reactor Netty/TLS/ALPN; to test HTTP/2, configure both the client and local server to genuinely negotiate HTTP/2 and confirm the protocol via server/transport logs. Do not assume `WebClient` uses HTTP/2 by default merely because the HTTPS service supports it.

## 14. Which Timeout Measures Connection vs. Which Timeout Measures Response?

| Timeout/Budget | Start/End (Conceptual) | Guaranteed to Cover Handshake? |
|---|---|---|
| Pool acquire timeout | Waiting for a resource in the pool | No; before sending/establishment |
| DNS resolver timeout | Resolving IP/route | No; depends on resolver |
| TCP connect timeout | TCP connect start → established | Does not cover all of TLS |
| Proxy CONNECT timeout | Creating a tunnel through a proxy | Does not cover origin TLS |
| TLS handshake timeout | TLS negotiation/authentication | Only if transport has a dedicated policy |
| Response timeout | Waiting for/reading response per client | Not TLS-only |
| Request timeout | One HTTP exchange per client definition | Often spans multiple phases without separating them |
| Full body consumption deadline | Reading complete body/stream | Typically longer than TTFB |
| Overall logical deadline | Entire adapter call, retries/backoff/decode | Application-level |

### 14.1. JDK HttpClient

`HttpClient.Builder.connectTimeout(...)` primarily governs new connections; `HttpRequest.Builder.timeout(...)` sets the per-API request timeout. When a request reuses an open socket, connect timeout is not triggered again. If the response uses `ofInputStream()`, separate the body-reading deadline if needed: `send()` completing with an `InputStream` handler does not necessarily mean the body has been fully consumed.

### 14.2. Apache HC5/RestClient

Distinguish `connectionRequestTimeout` (pool lease), `connectTimeout` (TCP connect), and `responseTimeout` (waiting for response). Verify against your specific HC5 version and request factory. A connection timeout error may originate in DNS/TCP/proxy/TLS at another layer; never label every such error `TLS_HANDSHAKE_TIMEOUT` without evidence.

### 14.3. Reactor Netty/WebClient

You typically need separate connector connect timeout, response timeout, pool pending acquire timeout, and overall Reactor publisher timeout. The same total request deadline can cut off during the TLS handshake, response headers, or body streaming; classify by phase when evidence exists rather than guessing from exception messages.

### 14.4. Deadlines Include Retries

For example, if checkout has 3 seconds, the first Inventory call takes 300 ms, the first Pricing call takes 2 seconds, and retry backoff takes 400 ms, Payment is nearly out of deadline. Never reset the 3-second budget on every attempt. Warm connections save setup time, yet they never replace the rule that **every business operation must have an overall time budget**.

## 15. TLS Security and Performance Must Go Hand in Hand

### 15.1. Server Certificate/Hostname Verification

The question is not "how to drop validation for speed," but:

- Does the truststore contain the right CA/chain without causing lengthy PKIX errors?
- Does the hostname match SANs, and is SNI sent to the right origin?
- Are TLS versions/cipher suites compatible to avoid negotiation failures?
- Is certificate rotation coordinated with graceful connection rotation?
- Are mTLS client certs/keys isolated per identity properly?
- Is proxy TLS termination/inspection authorized and trusted properly?

**Never disable hostname verification or accept all certificates to measure cold handshakes.** Benchmarking with an insecure configuration represents neither production security nor latency.

### 15.2. Certificate Rotation and Warm Sockets

An established TLS channel does not automatically "re-verify new certs" on every HTTP request; if a server rotates its certificate, existing connections may continue until closed while new connections use the new certificate. Hence rotation, session resumption, and max connection lifetime/idle eviction must be tested against trust policies. Never keep a warm connection open indefinitely if it hides credential/cert rotation.

### 15.3. TLS Session Resumption Cache and Account Isolation

Session reuse carries security/identity implications (especially with client certificates, session tickets, and proxy identities). Reuse within the same TLS security context; never mix user delegation state or distinct mTLS identities onto one connection just to optimize handshakes. Credential updates sometimes require controlled close/reconnect.

### 15.4. TLS 0-RTT Carries Its Own Replay Risk

TLS 1.3 0-RTT early data introduces replay risk requiring server-side anti-replay mechanisms. An outbound payment POST or side-effecting operation must never enable early data lightly just to shave an RTT. **The Java 21/Spring examples in this lesson do not configure 0-RTT**; never claim 0-RTT is on or off solely from the name TLS 1.3. Verify actual stack support and policy.

## 16. Practical Measurement of DNS, TCP, and TLS Phases with Independent Tools

### 16.1. curl Timing — A Network Path Cross-Check Tool

One way to extract phase timings from curl:

```bash
curl --silent --show-error --output /dev/null \
  --write-out "dns=%{time_namelookup}s tcp=%{time_connect}s tls=%{time_appconnect}s ttfb=%{time_starttransfer}s total=%{time_total}s\n" \
  --http1.1 \
  https://inventory.partner.example/v1/health
```

These fields are **elapsed times since transfer start**, not isolated segments ready for naive addition. For direct HTTPS, `time_appconnect - time_connect` can sometimes yield a useful estimate of post-connect SSL/TLS time; proxies, redirects, DNS, connection reuse, and TLS backends can make simple subtraction inaccurate or misleading.

Each `curl` invocation is a new process with a different resolver/TLS stack from Java. Use it for **network cross-checking**, not to replace a Java benchmark with a shared instance/pool.

### 16.2. Proxies/Redirects Can Turn One Request into Multiple Exchanges

HTTP 301/302/307/308, 407 proxy authentication, or DNS fallback can add hops and TLS handshakes. If curl and RestClient have differing redirect policies, total latency differences do not mean "Java is warmer than curl." Log the full redirect chain/response statuses and ensure Authorization/Cookies are never forwarded to hosts outside the allowlist.

### 16.3. JDK Network/TLS Diagnostics

- JSSE debug for handshakes/sessions during controlled tests.
- JFR events if supported and enabled on the runtime.
- HTTP client implementation logs at an appropriate level with secrets redacted.
- Server-side listener/connection logs and TLS terminator metrics.
- Packet captures in permitted environments.
- Distributed traces: client spans + proxy/server spans, though by default they **lack** full DNS/TCP/TLS detail.

Never read "SocketTimeoutException" in an app log and assume the full TLS handshake was slow; that exception can occur during TCP connect, waiting for response/body, pooling, or network resets depending on the API.

## 17. Local HTTPS Testing with JDK HttpsServer and Java 21 HttpClient

Goal: send two sequential GETs to the same HTTPS loopback endpoint, read both responses completely, record **source ports** observed at the server, and observe whether connection reuse occurred. Use only properly configured trusted test certificates; **never** enable trust-all or disable hostname verification.

### 17.1. Preparing TLS Materials in Tests

A secure HTTPS test requires:

- Test server private key + certificate with a Subject Alternative Name (SAN) matching the URI hostname/IP; e.g., IP SAN `127.0.0.1` if accessed via `https://127.0.0.1`.
- Server `SSLContext` initialized from a test keystore.
- Client `SSLContext` initialized from a truststore **trusting only that test CA/certificate**.
- Test certs/keys with safe provenance and lifecycle—never production private keys.
- Test server bound to an ephemeral port and shut down in `finally`.

Never require an "accept all" trust manager; doing so breaks TLS trust testing and hides real PKIX/hostname bugs.

### 17.2. JUnit 5 Example with a Trusted SSLContext Fixture

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import com.sun.net.httpserver.HttpsConfigurator;
import com.sun.net.httpserver.HttpsServer;
import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicInteger;
import javax.net.ssl.SSLContext;
import org.junit.jupiter.api.Test;

class TlsConnectionReuseTest {
    @Test
    void observesTcpReuseAcrossTwoSequentialGets()
            throws Exception {

        // These fixtures must use certificates/truststores
        // matching IP SAN 127.0.0.1, never trust-all.
        SSLContext serverTls = TestTlsMaterials.serverContext();
        SSLContext clientTls = TestTlsMaterials.clientContext();

        HttpsServer server = HttpsServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);
        server.setHttpsConfigurator(
                new HttpsConfigurator(serverTls));

        AtomicInteger requestCount = new AtomicInteger();
        Set<Integer> remotePorts =
                ConcurrentHashMap.newKeySet();

        server.createContext("/health", exchange -> {
            requestCount.incrementAndGet();
            remotePorts.add(
                    exchange.getRemoteAddress().getPort());

            byte[] payload = "{}".getBytes(
                    java.nio.charset.StandardCharsets.UTF_8);

            exchange.getResponseHeaders().set(
                    "Content-Type", "application/json");
            exchange.sendResponseHeaders(200, payload.length);
            try (var out = exchange.getResponseBody()) {
                out.write(payload);
            }
        });

        server.start();
        try (HttpClient client = HttpClient.newBuilder()
                    .sslContext(clientTls)
                    .version(HttpClient.Version.HTTP_1_1)
                    .build()) {

            URI url = URI.create(
                    "https://127.0.0.1:"
                    + server.getAddress().getPort()
                    + "/health");

            HttpRequest request =
                    HttpRequest.newBuilder(url).GET().build();

            HttpResponse<Void> first = client.send(
                    request,
                    HttpResponse.BodyHandlers.discarding());
            HttpResponse<Void> second = client.send(
                    request,
                    HttpResponse.BodyHandlers.discarding());

            assertEquals(200, first.statusCode());
            assertEquals(200, second.statusCode());
            assertEquals(2, requestCount.get());

            System.out.println(
                    "Observed source ports: " + remotePorts);
            // Same port in a controlled HTTP/1.1 test is
            // evidence of socket reuse. If two ports appear,
            // investigate keep-alive, idle/close, or pool rules.

        } finally {
            server.stop(0);
        }
    }
}
```

`TestTlsMaterials.serverContext()/clientContext()` are **hypothetical test fixtures** that must be implemented with real keystores/truststores; the snippet will not compile without those helpers. `HttpsServer` resides in module `jdk.httpserver` under JPMS. This built-in test server suits HTTP/1.1 illustrations, **not** an HTTP/2 or TLS resumption compliance harness.

**Proper interpretation:** Two requests and one observed remote source port in a controlled test constitute strong evidence of TCP reuse, yet do not isolate nanosecond TLS handshake timing. Two different source ports show the connection changed; determining full vs resumed handshake requires JSSE/TLS terminator evidence. Behind NAT/proxies, server-side ports may not reflect the client's socket.

### 17.3. Creating a Controlled Reconnect Scenario

In a separate test, the server can send `Connection: close` over HTTP/1.1 or close the connection after the response to force the client onto a new TCP socket. **Set the header on the server**, not via `HttpRequest.Builder.header(...)` in JDK HttpClient, because `Connection` is a restricted header in many JDK implementations.

Observe:

1. First GET completes.
2. Server confirms the previous socket closed.
3. Second GET travels over a new TCP connection.
4. JSSE/TLS diagnostics show what handshake occurred—full, resumed, or unknown.
5. Never assume "new TCP = full TLS," as session resumption may happen.

### 17.4. Why Not Simply Assert One Source Port?

Even with the same client, networks/servers may close sockets after responses, or a test harness may have different keep-alive settings. If CI enforces `assertEquals(1, remotePorts.size())` every run, tests can flake by asserting behavior **not strictly guaranteed by the `HttpClient` API**. Dedicated performance tests can define a persistent-connection harness contract and treat non-reuse as failure; general unit suites should log diagnostics and assert functional behavior/results. Resumption testing belongs in a testbed with tighter TLS instrumentation.

## 18. Building Histograms to Compare Cold and Warm with Sufficient Samples

A single run of 1 cold GET and 1 warm GET cannot establish p95/p99. Collect two populations under controlled conditions.

### 18.1. Illustrative Experiment Scenario

1. Start a **dedicated test server** with fixed cert, route, payload, and steady load.
2. Fix the response body (e.g., 1 KiB JSON) and HTTP version.
3. Run 50–100 independent cold-process trials, starting a fresh process/client per trial per protocol and recording first-call latency.
4. Warm up with 50 calls on the same client, then collect several hundred to thousands of warm calls (depending on p99 target and variance).
5. Separate scenarios forcing new TCP full/resumed handshakes, verified via TLS evidence rather than guesses.
6. Shuffle/repeat in randomized order to reduce server load/time-of-day effects.
7. Report sample counts, failures, method, status, bytes, protocol, pool size, TLS version, server CPU, RTT, and network environment.
8. Compute p50/p95/p99 **separately per population**; never merge test phases.

**Never fire thousands of concurrent requests and call the result single hot-connection latency**: high concurrency introduces pool waits and server queueing. Test sequential and concurrent paths **separately**.

### 18.2. Simulated Results (Not Actual Measurements)

| Population | Request Count | p50 | p95 | p99 | Evidence |
|---|---:|---:|---:|---:|---|
| New JVM + first GET | 100 | 184 ms | 263 ms | 301 ms | First-call end-to-end |
| New TCP + full TLS | 100 | 135 ms | 190 ms | 240 ms | Full handshake verified |
| New TCP + resumed TLS | 100 | 88 ms | 123 ms | 169 ms | Resumption verified |
| Hot HTTP/1.1 TCP+TLS | 1,000 | 30 ms | 48 ms | 72 ms | Same server-side TCP conn observed per sequence |
| Hot HTTP/2 stream | 1,000 | 28 ms | 53 ms | 83 ms | H2 negotiated, stream reuse |
| After idle close | 100 | 93 ms | 147 ms | 195 ms | New connection (resumption sometimes) |

These numbers are **fabricated to practice reading tables**, not benchmarks of Java 21 or TLS 1.3. Never subtract `184 - 30 = 154 ms` and label it TLS handshake time: the difference includes JVM, DNS, TCP, proxy, server cache, negotiated protocol, and more.

### 18.3. Calculating Relative Improvement

With cold p50 of 184 ms and hot p50 of 30 ms, relative difference can be expressed as:

\[
\text{relative reduction}
=\frac{184-30}{184}\times100\%
\approx83.7\%
\]

However, this is **the percentage reduction in end-to-end latency between two populations**. Do not report "TLS was optimized by 83.7%." Nor should you add/subtract two percentiles as an exact per-request phase breakdown.

### 18.4. Why Can p99 Be Poor Despite Good Pool Reuse?

- Connection pool full, many requests waiting for a lease.
- Upstream server tail latency and DB queries.
- Packet loss, TCP retransmissions, or proxy throttling.
- DNS fallback/connect attempts or TLS renegotiation/resumption variances on new connections.
- JSON decode/GC/direct-memory pressure.
- Retry/backoff after 429/503.
- Deadline/cancellations and metric exclusions.
- Connections closed due to idle/stale timeouts forcing reconnects.

Hence dashboards need **p99 alongside pool pending, retry counts, TLS handshake counts, connection churn, and errors**, not just "HTTP client" p99.

## 19. Little's Law, Pool Sizing, and Connection Creation Cost

A long-term steady-state capacity heuristic is **Little's Law**:

\[
L=\lambda W
\]

where \(L\) is average operations in the system, \(\lambda\) is average throughput (operations/s), and \(W\) is average residence time (s).

If a downstream serves 600 GET/s and each request occupies the HTTP service path for 80 ms:

\[
L\approx600\times0.08=48
\]

Roughly 48 requests are active along the HTTP path on average; with HTTP/1.1, a per-route pool of 10 sockets will bottleneck if each connection serves one exchange at 600/s. **This is not a formula mandating `maxConnPerRoute=48`**: response time also includes queueing, network, retries, and workload burstiness; H2 multiplexing serves multiple streams/socket; upstream rate quotas constrain connection expansion.

### 19.1. Pool Too Small

- Acquire wait rises.
- Logical HTTP operation p95/p99 climbs even when server responses are fast.
- Threads/virtual threads or reactive publishers sit pending.
- Requests may time out before hitting the network.
- Many engineers mistake pool wait timeouts for slow TLS handshakes because the first request after a burst times out.

### 19.2. Pool Too Large

- Many concurrent TLS handshakes during bursts.
- Higher CPU/signature/certificate validation overhead.
- Sudden spikes in upstream load/rate quota consumption.
- Higher file descriptors, memory, NAT entries, and load balancer state.
- H2 may open excessive connections with no real throughput gain.
- Expanding the pool may simply shift the bottleneck from the client to the server/DB.

### 19.3. Measuring Churn and Connection Warm-Up Ratio

A useful indicator:

\[
\text{new connection ratio}
=\frac{\#\text{new TCP connections}}{\#\text{HTTP requests}}
\]

And separately:

\[
\text{TLS handshake ratio}
=\frac{\#\text{TLS handshakes}}
{\#\text{HTTPS requests}}
\]

Ratios are meaningful only within the same scope: origin, window, client fleet, HTTP version, and counting method. One new HTTP/2 connection can serve hundreds of requests, making a low ratio normal. Session resumption does not drop handshake count to zero for new TCP; it only reduces the **type/cost** of the handshake.

### 19.4. Idle TTL Is a Trade-Off, Not "Smaller Is Better"

If pool idle eviction runs after 10 seconds while traffic to a partner arrives every 15 seconds, nearly every call reconnects. Extending idle time to 5 minutes reduces cold calls, yet holds unused sockets and risks hitting a shorter upstream idle policy. Measure incoming call interval distributions, upstream keep-alive timeouts, NAT/proxy policies, and resource costs before choosing TTLs.

### 19.5. Virtual Threads Still Need Pools/Bulkheads

Java 21 virtual threads simplify blocking HTTP concurrency, yet they do not turn TCP/TLS handshakes, sockets, or upstream quotas into unlimited resources. Never spawn 100,000 virtual threads hitting a downstream hoping a hot pool solves everything; configure per-dependency concurrency caps, deadlines, queues, and retry budgets.

## 20. TTFB, Full-Body, and Decoder: When to Measure Without Fooling Yourself

On the exact same warm HTTPS connection, a 100 MiB report GET may receive headers in 40 ms while consuming the body takes several seconds.

### 20.1. Three Distinct Timestamps

| Timestamp | Example | Meaning |
|---|---|---|
| Response headers received | 40 ms | May reflect server TTFB |
| Body fully consumed | 5 s | Network transfer/buffering/streaming |
| DTO/file validated and published | 5.2 s | User-visible operation complete |

JDK `BodyHandlers.ofInputStream()` can return the response object as soon as the stream is ready, before the body is read. Hence timing `send()` differs from timing through `stream.readAllBytes()`. `ofString()` typically consumes the full body before returning `HttpResponse`.

### 20.2. WebClient Mono/Flux

- `bodyToMono(Dto.class)` typically waits for enough data to decode one object.
- `bodyToFlux(DataBuffer.class)` may emit chunks before the full body completes.
- Timing `WebClient.get().retrieve()...` **before subscribe** measures only construction.
- Timing through `doFinally` measures to complete/error/cancel per publisher boundary.
- When a downstream subscriber cancels, release DataBuffers/connectors properly; never mark "success" just because headers returned 200.

### 20.3. Do Not Mix File Streaming with JSON Lookups

If one `http.client.requests` metric combines 20 ms JSON GETs and 300 s file downloads, the aggregated p95/p99 represents neither. Low-cardinality `downstream/operation` labels separate distributions. When needed, add separate full-transfer duration and byte throughput metrics.

### 20.4. Response Compression Can Skew Observations

A gzip response that is small on the wire yet decompresses to massive JSON can shift the bottleneck from network to CPU/memory/codec; TLS handshake duration stays unchanged while full operation p95 rises. Test with compression on/off and actual decoded byte caps; never rely solely on `Content-Length` (which reflects compressed bytes or may be absent).

## 21. Causes of Connection Recreation

| Trigger | New TCP? | New TLS? | What to Verify |
|---|---|---|---|
| Server/ALB idle timeout | Yes on next request | Yes for HTTPS | Idle close logs, source port, handshake |
| Client pool max idle | Yes | Yes | Eviction policy |
| Client max lifetime/TTL | Yes | Yes | Connection aging |
| DNS host/IP change | Possibly | Yes if new endpoint/socket | Resolver/route changes |
| TLS credential rotation | Possibly needed | Yes | SSLContext/key material reload |
| Proxy route/credential change | Yes | May add tunnel TLS | Proxy connection logs |
| HTTP/2 GOAWAY | Possibly | Yes on replacement | GOAWAY/transport logs |
| HTTP/2 stream concurrency reached | May open extra conn or queue | Yes if new | H2 settings/pool |
| Network reset | Yes after failure | Yes on reconnect | TCP reset/timeout |
| Unconsumed request/response body | May cause pool starvation/new conn | Yes if new | Body lifecycle |
| Client shutdown / pool closed | Yes | Yes | Lifecycle |
| Different URI host | Usually separate route | Yes for HTTPS | Origin rules |
| Retry on HTTP 503 | Not necessarily | Not necessarily | Same/new connection per retry |

### 21.1. Never Share Cookies/Tokens to "Optimize" TLS Reuse

An HTTP connection can carry per-request user authentication, yet **CookieStore**, proxy credentials, or mTLS client identities must be partitioned by principal/tenant/route. Never chase warm connections by forwarding user A's cookies to user B or reusing client TLS identities across incompatible tenants.

### 21.2. A TLS Handshake Per Request Is Often Just a Symptom

If debug logs show a new handshake on nearly every GET, check for:

- App instantiating a new `HttpClient` per request.
- `Connection: close` from server or intermediate proxy.
- Failure to read/close response bodies properly.
- Idle TTL far shorter than request intervals.
- Proxy/load balancer connection-closing policies.
- Pool max lifetime set too low.
- Mismatched origin/route/credential contexts.
- Transport bugs/versions/lifecycles.
- Load test generator creating one client per iteration.

Fix the root cause before "weakening TLS security" or randomly inflating pool size.

## 22. Metrics to Monitor in Production

Break down data by **downstream and operation**, never pooling all hosts together.

| Metric | Unit | Helps Detect |
|---|---|---|
| `http.client.requests` count/rate | calls / req/s | Total HTTP attempts |
| HTTP client p50/p95/p99 | ms/s | Tail latency |
| Logical outbound operation duration | ms/s | Retry/backoff/validation |
| New TCP connections | connections/s | Churn |
| Active/idle/pending connections | count | Pool saturation |
| Pool acquire latency p95/p99 | ms | Client-side wait |
| TLS full handshakes | events/s | Cold setup cost |
| TLS resumed handshakes | events/s | Session resumption effectiveness |
| TLS handshake failures | events/s | Cert/trust/negotiation issues |
| TLS handshake duration | ms | Only when phase is accurately measured |
| HTTP protocol | H1/H2 | Comparing topologies |
| Retry attempts/backoff | count/ms | Amplification |
| DNS lookup duration/failures | ms/count | Resolver/caching issues |
| Connect duration/failures | ms/count | Network path |
| Response headers/body duration | ms | Server vs transfer |
| Decoded response bytes | bytes | Payload overhead |
| Breaker/bulkhead rejects | count | Non-HTTP failures |
| JVM GC/CPU | %/pause | Classloading/decoder/client CPU |

**Not every client exposes all metrics by default.** JDK HttpClient does not automatically export all TLS phase metrics to Spring Actuator. Apache HC5, Reactor Netty, and TLS terminators have different APIs/events; read available telemetry or instrument dedicated testbeds rather than inventing fake metric names.

### 22.1. Spring Boot 3.3 HTTP Observation

With auto-configured `RestClient.Builder`/`WebClient.Builder` and Actuator/Micrometer, you may observe `http.client.requests`. It measures HTTP exchanges along the defined observation boundary, **not exclusively TLS handshake duration by default**.

### 22.2. Prometheus p95/p99 by Client Hostname

When classic percentile histograms are enabled for the timer, illustrative PromQL:

```promql
histogram_quantile(
  0.95,
  sum by (client_name, le) (
    rate(http_client_requests_seconds_bucket[5m])
  )
)
```

```promql
histogram_quantile(
  0.99,
  sum by (client_name, le) (
    rate(http_client_requests_seconds_bucket[5m])
  )
)
```

The `client_name` label from Spring HTTP client observation conventions typically represents the hostname; actual exported names/labels depend on Micrometer/Prometheus versions. To group by logical downstream (inventory/pricing/payment), use a trusted low-cardinality tag/config instead of raw dynamic hostnames. These queries **cannot isolate TLS** if the HTTP timer records only total exchange duration.

### 22.3. Handshake Ratio and Success-Only Bias

A dashboard counting only successful TLS handshakes misses handshake timeouts and PKIX failures. If a server suffers a cert mismatch, p95 across successful HTTP requests may appear fine because failures never yield HTTP 200. Track handshake **attempts, failures, and timeouts**, plus logical operation errors. Never fabricate status 503 for a pre-HTTP TLS failure.

## 23. Playbook: Diagnosing Sudden First-Request or p99 Spikes

When an application reports "first HTTP client call is very slow":

1. **Identify the type of first call:** first in process, new client, new origin, or reconnect after idle?
2. **Define the stopwatch:** before acquiring a permit, before `HttpClient.send()`, up to headers, or through body completion?
3. **Check method/status/body bytes:** small GET or file download, any redirects?
4. **Check HTTP protocol:** is H1/H2 as expected? Did H2 ALPN negotiate or fall back to H1?
5. **Check DNS:** cache misses, slow resolution/IPv6 fallback, IP rotation?
6. **Check TCP:** new connects, connection resets, connect timeouts, firewalls/NAT?
7. **Check proxy:** HTTPS CONNECT/407/TLS inspection/same route?
8. **Check TLS debug/certs:** evidence of full/resumed/no handshake, session tickets/trust failures?
9. **Check source port/connection ID** from test/server/transport logs to prove reuse.
10. **Check client lifecycle:** is a client/`SSLContext`/connector being created per request?
11. **Check body lifecycle:** are streams/DataBuffers consumed/closed/released?
12. **Check idle/max-lifetime policies:** mismatched client/server/proxy TTLs?
13. **Check pool acquire:** queue during bursts, leased/pending, concurrency quota?
14. **Check server cold side:** application DB/cache/JIT, TTFB, and server spans.
15. **Check retries:** do 429/503/backoff inflate logical latency above attempt latency?
16. **Check cancellation/deadlines:** ended by HTTP request timeout or overall operation deadline?
17. **Check security:** cert rotation, SNI/SAN, mTLS, truststore, proxy identity?
18. **Compare cold/warm populations:** adequate samples, same server payload/route, non-overloaded generator.
19. **Test one mitigation at a time:** reuse client, tune TTL, fix body close, pool/bulkhead—never disable TLS.
20. **Re-measure:** p50/p95/p99, handshake/connect ratio, new connections, errors, CPU, memory.
21. **Document conclusion with evidence:** "new TCP + full TLS occurred at t=..." beats "TLS seems slow."

### 23.1. Symptom, Hypothesis, and Verification Table

| Symptom | Hypothesis to Test | Evidence/Test |
|---|---|---|
| Only request 0 is slow; subsequent ones are fast | JVM/Jackson lazy init, DNS/TCP/TLS setup | Cold-process trials, phase instrumentation |
| Every request is as slow as the first | No connection reuse or server always slow | TCP source ports, handshake counts, body cleanup |
| Requests slow after 30 s idle | Server/proxy/client idle close | Idle TTL matrix, connection-close logs |
| Second call fast despite new TCP | TLS session resumption or server cache | Confirm new socket + TLS session evidence |
| High H2 concurrency p99 climbs | Stream cap, flow control, TCP loss | Active streams, GOAWAY, flow metrics |
| H1 pool pending climbs | Low `maxConnPerRoute` or slow body | Pool lease/pending, body completion |
| TLS handshake failures spike | Truststore/cert/SNI/proxy rotation | PKIX errors, handshake logs, cert chain |
| TLS resumed rate drops after deploy | Session cache/ticket or context changes | JSSE session/terminator events |
| Response p95 good, checkout p95 bad | Retry backoff, app queue, decode | Logical span vs HTTP attempt span |
| HTTP 503 drops yet timeouts rise | Server overload or retry path | 429/503, network phases, client deadline |
| Direct curl fast, Java slow | Different TLS backend, DNS, protocol, proxy, client init | Align test settings and endpoint |
| 0 HTTP errors yet many logical failures | Circuit breaker OPEN/reject | Logical rejects + breaker states |
| Many new connections and rising CPU | Pool churn/TLS handshake storm | Connection lifecycle and CPU profile |
| First request slow after cert change | Validation/session resumption changes | Test new TLS handshakes, trust context |

### 23.2. When Is Real TLS Instrumentation Needed?

- When cold-connection cost dominates latency and you need to prove an improvement.
- When p99 climbs alongside handshake rate/new TCP connections.
- When distinguishing full vs resumed TLS to optimize caching/termination.
- When experiencing TLS handshake failures, certificate rotation, or mTLS bottlenecks.
- When proxies/ALBs cause unintended session resets.

If a system sees only 10 req/day, 120 ms TLS may be entirely acceptable; optimizing pooling could cost more than it saves. Evaluate based on traffic, SLO, risk, and complexity.

## 24. Load Tests: Cold-Start Benchmarks Differ from Steady-State Throughput

An HTTP load generator has its own HTTP client pool and TLS connection reuse; **how the generator is configured affects results**.

### 24.1. Closed-Loop vs Open-Loop

**Closed-loop:** Each worker sends a request, waits for a response, then sends the next. When the server slows down, the generator throttles its own arrival rate, hiding queueing and tail latency under load.

**Open-loop:** The generator emits traffic at a target arrival rate regardless of response time (within resource budgets), suitable for simulating bursts/overload and avoiding coordinated omission. Yet it requires managing in-flight requests/queues and safe load caps.

A benchmark showing p99=100 ms under closed-loop does not prove p99 stays 100 ms at 1,000 req/s open-loop. Use tools/harnesses that capture scheduled-vs-observed timings when analyzing coordinated omission.

### 24.2. Warm-Up Must Be Described, Not Silently Discarded

Two reporting modes:

- **Startup/cold p50/p95/p99:** traffic right after deploy/horizontal scale-up, including first handshakes/JVM warming.
- **Steady-state p50/p95/p99:** post warm-up with stabilized clients/pools.

If the first user request after deployment is very slow, you cannot report only a rosy steady-state and pretend the problem doesn't exist. Conversely, never use first-call overhead to judge a warm pool's throughput without describing the sample.

### 24.3. Concurrency Ramps Can Trigger a TLS Thundering Herd

When 1,000 virtual users send their first GET to an upstream simultaneously:

- The pool opens many new TCP connections if capacity permits.
- Client/server TLS CPU and network RTT surge simultaneously.
- Pending acquire queues grow if the pool is bounded.
- Proxies/ALBs may throttle or add latency.
- Retries on handshakes/503s can amplify load.

For realistic testing, use controlled ramp-up, max connection/in-flight budgets, and monitor client CPU, server CPU, TLS termination metrics, network routes, and upstream quotas. **Never** solve this with unlimited pools or trust-all TLS.

### 24.4. Measuring Error Rates Alongside Latency

A service timing out after 2 seconds can make success-only p99 appear lower as slow calls are excluded. Report:

- Attempt success/error counts.
- HTTP 4xx/429/5xx and transport/TLS failures.
- Timeout/cancel/retry rates.
- p50/p95/p99 for all attempts and success-only where needed.
- Logical operation p95/p99 (including retries/backoff).
- Achieved throughput and requested load.
- Pool pending/in-flight, new TCP connections, handshake counts.

A load test showing "1000 req/s" on a dashboard with 30% failures should not be called 1000 req/s of successful throughput.

## 25. Case Study: Inventory 100 ms Then 25 ms, Payment 3 Seconds

### 25.1. Context

OrderService calls:

- **Inventory GET**: small JSON response, read frequently, service-authenticated HTTPS.
- **Pricing POST quote**: JSON response, rate-quoted with bounded retries per contract.
- **Payment POST charge**: side effect, mTLS, no automatic retry on unknown outcome.
- **Reporting GET**: large file streaming, infrequent calls, long deadline.

An aggregated dashboard shows outbound p95 at 110 ms, yet Payment p99 is 4 seconds. One engineer proposes "warming all connections every 10 seconds," while another wants to force TLS 1.2 because its handshake seemed "faster" in one trial.

### 25.2. Illustrative Data Measured from a Testbed (Simulated)

| Dependency/Operation | First Request | Hot Connection p50 | Hot p95 | New TCP/s | TLS Evidence |
|---|---:|---:|---:|---:|---|
| Inventory GET | 220 ms | 25 ms | 40 ms | 1 | Mostly reusable; cold TLS full |
| Pricing quote | 260 ms | 115 ms | 460 ms | 3 | Some reconnects; retries/429 |
| Payment charge | 350 ms | 260 ms | 2,800 ms | 0.2 | mTLS, tail from upstream/deadline |
| Reporting file | 190 ms TTFB | 2 s full body | 60 s full transfer | 0.01 | Streaming duration dominates |

These numbers are **simulated data for practicing analysis**, not Java, Spring, or partner baselines.

### 25.3. Issue-by-Issue Analysis

**Inventory:** First 220 ms vs hot 25 ms is worth investigating; decompose DNS/TCP/TLS/JVM. High request frequency supports reuse; sound optimizations include keeping the client/pool alive, finishing body reads, and tuning idle TTLs. Never label the 195 ms difference as handshake time without verification.

**Pricing:** Hot p95 is still 460 ms, so optimizing TLS handshakes alone is insufficient; check 429s/retries, quotas, pool pending, and upstream response times. If quote POST has side effects, do not blindly raise retries to "lower p99."

**Payment:** Full TLS/mTLS adds latency on new connections, yet hot p95 of 2.8 s shows most of the tail cannot be explained by handshakes alone. A timeout after sending a POST leaves remote outcome unknown; never replay the charge with a new key.

**Reporting:** 190 ms to first byte looks "fast" while full transfers are long; instrumenting TTFB alone hides disk/network throughput. Measure body completion/checksums and bounded memory separately.

### 25.4. Proper Prioritized Action Plan

1. Verify HTTP client/connection reuse and phase timing for Inventory in a testbed.
2. Inspect Pricing failures/retries/429s and concurrency budget.
3. Track Payment unknown outcomes, mTLS negotiation, and downstream server spans; prioritize safety.
4. Separate Reporting streaming timers from small JSON metrics.
5. Test one pool/idle-timeout change at a time and compare before/after under identical load.
6. Never proactively send synthetic Payment POSTs to "keep TLS warm"; that carries side effects/quotas/security risks.
7. After changes, report throughput, errors, p50/p95/p99, handshake ratio, and connection counts together.

### 25.5. Operational Decision Flowchart

```mermaid
flowchart TD
    A["First request or p99 slow"] --> B{"New TCP connection?"}
    B -->|"No"| C["Pool wait / server / body / decode / retry"]
    B -->|"Yes"| D{"TLS handshake evidence?"}
    D -->|"Unclear"| E["Add JSSE/terminator/network instrumentation"]
    D -->|"Yes"| F{"Full or resumed?"}
    F -->|"Full"| G["Session/ticket/TLS policy + network RTT"]
    F -->|"Resumed"| H["Measure remaining TCP/proxy/server path"]
    E --> I["Re-run controlled benchmark"]
    G --> I
    H --> I
    C --> I
    I --> J["Compare samples, errors, tail and SLO"]
```

**No branch in this flowchart permits dropping certificate validation.** Maintain identical security levels across baseline and optimized paths.

## 26. Verification Matrix for Connection/TLS Performance Correctness

| ID | Scenario | Setup | What to Verify |
|---|---|---|---|
| P01 | JVM cold first GET | Fresh process | Total end-to-end diff; do not conclude TLS-only |
| P02 | Same client immediate GET | Two sequential GETs | Body complete; connection evidence |
| P03 | New HttpClient per request | Separate instances | Extra init/churn; do not assume full TLS |
| P04 | HTTP/1.1 forced close | Server sends Connection: close | New TCP on next request |
| P05 | Idle TTL shorter than gap | Wait beyond controlled TTL | Reconnect and latency distribution |
| P06 | Proxy closes idle | Proxy harness | Reconnection even if client pool idle |
| P07 | TLS session ticket accepted | Test TLS terminator | New TCP + resumed handshake |
| P08 | TLS session ticket rejected | Server policy/test mode | New TCP + full handshake |
| P09 | TLS 1.2 full vs TLS 1.3 full | Controlled protocol | RTT and security policy |
| P10 | Invalid TLS handshake cert | Test truststore missing cert | Fail closed, no fake HTTP status |
| P11 | Hostname SAN mismatch | Test cert wrong SAN | SSL handshake/verification fails |
| P12 | mTLS missing client cert | Test server requires mTLS | Auth/TLS failure |
| P13 | Cert rotation | Switch test cert/CA | Policy and connection reload behavior |
| P14 | HTTP/2 ALPN | H2-enabled test server | Negotiated H2 actually used |
| P15 | H2 GOAWAY | Controlled server sends GOAWAY | Reconnect/stream retries with limits |
| P16 | H2 many concurrent streams | Stream concurrency limit | Queue and throughput measurement |
| P17 | H1 pool max=2 | 10 concurrent slow GETs | Pending acquire and deadline |
| P18 | H1 pool max=20 | Same workload | New conn/handshakes vs queue |
| P19 | Response body ignored | Stream not consumed | Pool pressure/leak regression |
| P20 | Response body consumed | Draining/closing | No leaked resources, reuse possible |
| P21 | Slow response headers | Server delays first byte | TTFB/response timeout classification |
| P22 | Slow streaming body | Fast headers, slow chunks | Full-body vs headers latency |
| P23 | CPU-heavy JSON decode | Large valid payload | Distinguish decoder vs TLS setup |
| P24 | Compressed response | Small wire gzip/large decode | CPU and memory budget |
| P25 | DNS cache miss/hit | Controlled resolver | Correct DNS attribution |
| P26 | IPv6 fail, IPv4 fallback | Controlled networking | Connect path latency |
| P27 | Proxy CONNECT | Test forward proxy | Tunnel/auth overhead |
| P28 | Redirect new origin | 302 to allowlisted host | Second TLS origin, no credential leak |
| P29 | Status 503 then 200 | Retry policy | Two HTTP attempts, one logical call |
| P30 | Payment POST timeout after body | Simulated remote commit | No blind replay; reconcile |
| P31 | Circuit breaker OPEN | Logical call rejected | No HTTP/TLS attempt |
| P32 | Cold server-side cache | Same client warm TCP | Long server TTFB despite no TLS |
| P33 | Throttled client CPU | Fixed server | TLS/decoder CPU influence |
| P34 | Many simultaneous cold calls | Ramp load | Handshake storm/CPU/pool behavior |
| P35 | No traffic after idle | Idle connection eviction | No data vs slow reconnect |
| P36 | Metric output | Prometheus/Actuator | HTTP p95 not mislabeled TLS phase |
| P37 | TLS debug disabled in prod | Logging config review | No sensitive verbose logs |
| P38 | Test endpoint has real cert trust | HTTPS loopback | No trust-all shortcuts |

### 26.1. Mandatory Assertions for Functional/Performance Tests

Do not rely solely on `elapsedMs < threshold`, as CI environments are noisy. Add assertions for **deterministic behavior**:

- Exact HTTP request count matching the scenario.
- Correct request method, URI, TLS hostname/trust, and payload.
- Response body consumed/closed.
- No hung threads/connections left after the test.
- Expected new socket/reuse events observed when the harness controls them.
- Full/resumed handshake classification backed by evidence.
- No extra retries beyond budget.
- No tokens/PII/TLS secrets emitted in logs.
- No weak protocols or disabled verification used to meet performance targets.

### 26.2. Performance SLA Thresholds Must Separate CI from Controlled Environments

An `assertTrue(firstCallMillis < 100)` on a laptop/shared CI runner will flake. Instead use:

- **Functional CI:** tests verifying configuration/reuse/lifecycle/error classification.
- **Controlled perf lab:** measure distributions, confidence intervals, and regressions under stabilized load/network.
- **Staging soak/load:** verify pool resource pressure, retry rates, tail latency, and error budgets.
- **Production monitoring:** per-downstream p95/p99, cold reconnect ratios, TLS failures, and SLOs.

### 26.3. Running Experiments Is Distinct from Academic QA

Snippets in this lesson are illustrative; no test/build commands were executed while authoring content. When implementing hands-on labs, supply test keystores/fixtures, test dependencies, and sandbox infrastructure per security policy; executing tests belongs to project implementation, while Content QA in the training pipeline is STEP 6.

## 27. Common Mistakes and Fixes

| Mistake | Consequence | Fix |
|---|---|---|
| "Request 1 – Request 2 = TLS handshake time" | Conflates JVM, DNS, TCP, warm server, caches | Measure phases and TLS evidence |
| Creating a new HttpClient per request | Pool churn, setup overhead | Reuse client per lifecycle |
| "A singleton client means a single socket" | Misunderstands concurrency/pools | Measure actual connections/streams |
| Confusing new TCP resumed TLS with a warm connection | Miscounts handshakes | Separate socket reuse from session resumption |
| Assuming TLS 1.3 = 0-RTT | Wrong protocol/security model | 0-RTT is separate; check support/replay policy |
| Forcing TLS 1.2 to be "fast" from one sample | May lower security/skew conclusions | Compare controllably while keeping TLS security baseline |
| Disabling certificate validation/hostname verification | Credential interception, MITM | Proper truststore/SAN/CA |
| Using permissive TrustManager in tests | Masks PKIX bugs | Test CA/cert with proper SAN |
| Setting HTTP `Connection: close` from JDK request | Restricted header/wrong behavior | Server-driven close in harness |
| Not consuming/closing response stream | Pool leak, missed reuse | Drain/close per lifecycle |
| Treating HTTP 200 as complete response body | Wrong for streaming | Measure full-body consumption |
| Calling `block()` on Reactor event loop | Blocks/throttles event loop | Reactive operators or right boundary |
| Timing WebClient Mono before subscribe | Timer measures only publisher creation | Measure subscription→terminal |
| Using one HTTP stopwatch to measure DNS/TLS separately | Lacks phase evidence | JSSE/TLS terminator/packet captures |
| Logging raw TLS/headers in production | Leaks hosts/certs/secrets, log bloat | Local diagnostics, redacted |
| Averaging cold+hot p95s | Broken percentile aggregation | Recompute from samples/hist buckets |
| Computing p99 from 5 requests | Noisy, near maximum | Increase samples, show counts |
| Filtering timeouts out of latency | Artificially rosy p99 | Measure failures/logical outcomes |
| Measuring only warm and claiming first calls are fast | Ignores cold-start experience | Separate cold and steady dashboards |
| Doing a TLS handshake on every request | Wastes CPU/RTT | Reuse client + connections |
| Holding idle sockets indefinitely | FD/NAT/resource cost, hard rotation | Appropriate TTL/idle settings |
| Setting idle timeout unusually low | New connection/handshake storm | Compare request intervals vs upstream TTL |
| Growing pool indefinitely when p99 rises | Upstream overload/concurrency leak | Measure pending, quota, bulkhead |
| Treating connect timeout as TLS handshake timeout | Wrong timeout scope | Document boundaries per timeout |
| Treating JDK HttpClient `HTTP_2` preference as negotiated H2 | Misreports protocol | Inspect `HttpResponse.version()` |
| Few HTTP/2 sockets means low load | Forgets multiplexed streams | Measure active streams/requests |
| Warm connections are always fast | Misses server slowness/GC/body | Measure TTFB/full-body/decoder |
| `curl time_appconnect` is isolated handshake duration | Cumulative timing, proxy | Controlled decomposition |
| Curl is fast so Java client has a "bug" | Differing stack/protocol/DNS | Align configuration/topology |
| Retrying every IOException on Payment POST | Duplicate side effects | Idempotency/reconciliation |
| Putting user tokens in global default headers | Cross-user credential leak | Per-request scoped auth |
| Sharing one CookieManager across users | Cross-tenant session leak | Partition session state |
| Circuit breaker OPEN with 0 HTTP errors = healthy | Zero network requests, logical failures | Measure rejects/operation failures |
| Benchmarking with production credentials | Privacy/side effects/quota risk | Local test server/sandbox |
| Measuring average latency only | Hides p95/p99 tails | Distributions and sample counts |

## 28. Optimization Decision Table by Real Bottleneck

| Measured Evidence | Optimization Direction to Test | What to Avoid |
|---|---|---|
| New TCP/TLS on almost every call | Reuse client, fix body close, tune idle/lifetime | Disabling TLS |
| Frequent/high-latency DNS lookups | Resolver/DNS cache policy, stable discovery | Hardcoding IPs arbitrarily, breaking DNS rotation |
| High pool pending acquire p99 | Bounded pool sizing, bulkhead, cut body hold time | Unlimited connections |
| High full-handshake TLS CPU during cold bursts | Ramp-up, reduce churn, resumption per stack policy | 0-RTT on side-effecting POSTs |
| TLS failures after cert rotation | Truststore/CA/SAN/mTLS reload workflow | Trust-all manager |
| High warm connection p99, few handshakes | Server latency, DB, rate quota, GC, body | Raising SSL session cache blindly |
| HTTP/1.1 throughput blocked by pool | Tune per-route pool, consider H2 if supported | Assuming H2 is always faster |
| HTTP/2 stream queueing/GOAWAY | Tune connector/protocol, server limits | Blindly adding sockets without measuring |
| Slow response body download | Streaming, compression, byte throughput | Blaming body latency on TLS |
| Retry/backoff elongating logical p99 | Retry predicate, budget, jitter, quota | Retrying every 503 across multiple layers |
| Idle reconnects after 30 seconds | Align client/server/proxy idle policies | Keeping forever regardless of resource cost |
| Payment timeout after POST | Reconcile remote state/idempotency | Blind charge replay |
| Slow startup first request from JVM | App lifecycle warm-up/readiness if SLO needs it | Attributing everything to TLS |
| Good load-test p99 yet bad real p99 | Check closed-loop/coordinated omission | Looking solely at achieved throughput |
| High p99 on one downstream | Split metrics per dependency/operation | Averaging all client latencies |

**Priority order:** ensure correctness and security → define measurement boundaries → isolate bottlenecks → tune policies/lifecycles → re-measure → guard with tests and SLOs. Never optimize with "tricks" that compromise identity, TLS trust, or HTTP idempotency.

## 29. Guided Hands-On Exercises

### Exercise A — First Call, Hot Connection, and Reconnect

**Goal:** Distinguish all 3 states with Java 21.

1. Use a local HTTPS test server with a SAN certificate and proper client truststore (as in section 17).
2. Create one `HttpClient`, send GET 1, then GET 2 immediately after reading the body and closing the response properly.
3. Record `System.nanoTime()` duration, HTTP version, request count, and remote source port.
4. Have the server send `Connection: close`, then repeat GET 3 to force a new TCP connection.
5. Collect TLS handshake diagnostics to distinguish resumed/full where supported by server/client.
6. Report: endpoint/HTTP version/TLS version, status, body bytes, durations, ports, handshake classification, and evidence.

**Pass criteria:** Do not call GET 2 "TLS resumed" if it reused **the same socket**. Do not call GET 3 "full TLS" if you only proved a new socket without TLS evidence.

### Exercise B — RestClient Connection Pool and Idle Eviction

**Goal:** Compare pool wait against network time.

1. Use Spring Boot 3.3 RestClient + Apache HC5 with per-route max 2 against a slow local HTTP test server.
2. Send 10 concurrent GETs where each response holds its body ~200 ms.
3. Measure total latency, request count, and pool pending acquisition/leased if instrumented by the engine.
4. Increase max per-route to 8 (keeping all other parameters fixed).
5. Compare request throughput, p95, new TCP connections, and CPU—not average latency alone.
6. Return a table concluding whether "pool wait is/isn't the bottleneck" backed by numbers.

**Pass criteria:** Do not assume a larger pool is always better; if the server is slow or quota-limited, raising the pool may fail to improve tail latency or may increase errors.

### Exercise C — WebClient and Full Body

**Goal:** Avoid confusing response headers with full transfer.

1. Use `WebClient` to receive a streamed response from a local test server returning headers immediately but sending body chunks slowly.
2. Measure events when headers arrive and when the Flux/Mono completes.
3. Use `StepVerifier` to verify completion and cancellation.
4. Ensure DataBuffers/connections are released upon cancellation.
5. Compare p95 body consumption against p95 HTTP observation per actual client instrumentation.

**Pass criteria:** Clearly state which Timer measures headers and which Timer measures the full body. Never measure `Mono` construction time and label it "HTTP latency."

### Exercise D — TLS Must Not Be Traded Off for Insecure Performance

**Goal:** Verify TLS trust while evaluating handshakes.

1. Local server uses a valid certificate matching the test truststore.
2. Client with the right truststore: succeeds.
3. Client untrusting the CA or with mismatched SAN hostname: SSL verification fails.
4. Verify a failed TLS handshake produces no fake HTTP response code.
5. If JSSE debug is enabled, keep output in a protected test environment and turn off debug afterward.
6. Write no trust-all managers and never disable hostname verification.

**Pass criteria:** Tests use no insecure workarounds to boost latency; conclusions cite cert/handshake evidence.

## 30. Implementation, Measurement, and Review Checklist

- [ ] Clearly distinguish first JVM call, first client instance, first origin, and reconnect.
- [ ] Never label cold/hot duration difference as TLS handshake time.
- [ ] Separate TCP reuse, full TLS handshake, and TLS session resumption.
- [ ] Know typical RTT differences between TLS 1.2 full handshakes and TLS 1.3 full handshakes.
- [ ] Do not assume 0-RTT is enabled or safe for POSTs.
- [ ] Capture evidence of negotiated HTTP/1.1 or HTTP/2 protocol.
- [ ] Record HTTP response status, size, and body-consumption boundary.
- [ ] Reuse JDK HttpClient and close it per application lifecycle.
- [ ] Never create RestClient/WebClient/SSLContext/connection pools per request.
- [ ] Configure Apache HC5 total/per-route limits and pool acquire timeout.
- [ ] Configure Reactor Netty connection/pending limits and sensible max idle/lifetime.
- [ ] Never mix mTLS identities or user session/cookie stores across scopes.
- [ ] Consume/close/release response bodies/streams/DataBuffers.
- [ ] Do not assume servers/proxies always keep idle sockets alive.
- [ ] Account for DNS cache, IPv4/IPv6, proxy CONNECT, and redirect chains.
- [ ] Keep TLS cert/SAN/hostname verification and mTLS policies intact.
- [ ] Never use trust-all managers or disable TLS for optimization.
- [ ] Include tests proving socket reuse or reconnects in a controlled harness.
- [ ] Conclude full/resumed TLS only with handshake/session evidence.
- [ ] When needed, use JSSE debug/JFR/terminator logs in permitted environments.
- [ ] Never log secrets or verbose TLS logs broadly in production.
- [ ] Separate pool wait, connect, TLS, response headers, full body, and decoding.
- [ ] Do not mistake connect timeout for a handshake deadline.
- [ ] Enforce an overall operation deadline spanning retries/backoffs and cancellation.
- [ ] Never blindly retry side-effecting POSTs, especially payments.
- [ ] Maintain per-downstream/operation metrics and a clear error taxonomy.
- [ ] Report p50/p95/p99 with sample counts and consistent measurement boundaries.
- [ ] Report cold process and warm steady-state separately when SLOs require.
- [ ] Never average percentiles improperly across instances/populations.
- [ ] Never filter timeouts out of metrics to make performance look good.
- [ ] Collect active/idle/pending connections, new TCPs, and TLS attempt metrics where supported.
- [ ] Monitor retry/circuit-breaker/bulkhead observations to avoid "no HTTP = healthy."
- [ ] Hold method/body/status, DNS/proxy/TLS, and load fixed during benchmarks.
- [ ] Check traffic quotas/sandboxes; never stress production or real Payment endpoints.
- [ ] Test request counts, connection lifecycles, forced idle closes, and cert mismatches.
- [ ] When tuning pool/idle timeouts, measure before/after under identical conditions.
- [ ] Consult official docs and verify client versions/runtime behavior.
- [ ] Knowledge content is documented; academic Content QA is a separate pipeline step.

## 31. Self-Check Questions

1. What are at least several distinct meanings of "first HTTP call"?
2. Why is the first call typically slower than the second call?
3. Can you state `T_first - T_second = T_TLS_handshake`? Why or why not?
4. How does reusing a TCP+TLS connection differ from TLS session resumption?
5. Does TLS session resumption open a new TCP connection?
6. How many RTTs does a TLS 1.3 full handshake typically require in the simplified model?
7. How many RTTs does a TLS 1.2 full handshake typically require in the simplified model?
8. Why should you not assume Java 21 JDK HttpClient sends 0-RTT by default?
9. What risk does 0-RTT pose to a Payment POST?
10. How does an mTLS client certificate affect the handshake?
11. How can JVM class initialization/JIT/codec startup disguise attribution to TLS?
12. Does a DNS cache hit prove a TCP connection is warm?
13. Can a warm TCP socket still exhibit slow upstream responses?
14. What steps does proxy CONNECT add before origin TLS?
15. Why must you not use a permissive TrustManager to measure "fast TLS"?
16. What conditions does HTTP/1.1 keep-alive require to reuse a connection?
17. What can an unread/unclosed response stream do to a connection pool?
18. How does JDK `BodyHandlers.discarding()` differ from `ofInputStream()`?
19. Does HTTP/2 multiplexing run a separate TLS handshake per stream?
20. At which layer does HTTP/2 still suffer TCP head-of-line blocking?
21. Does configuring `version(HTTP_2)` in JDK guarantee HTTP/2?
22. How can you inspect the actual response protocol in JDK HttpClient?
23. Can a single `HttpClient` instance open multiple TCP connections?
24. When does a server/proxy close an idle socket?
25. How do you prove TCP reuse in a local H1 testbed?
26. Why is the same remote port insufficient to prove full vs resumed handshakes?
27. What tools can capture true TLS handshake evidence?
28. Why not enable JSSE debug broadly in production?
29. How do JFR TLS events and HTTP timers differ in measurement scope?
30. Is client connect timeout the same as TLS handshake timeout?
31. How do pool acquire timeout and TCP connect timeout differ?
32. Does creating a WebClient `Mono` mean the request has been sent?
33. Why should you never call `block()` on a Reactor event loop?
34. How does setting Reactor Netty `maxIdleTime` too low affect latency?
35. At which layer must RestClient with Apache HC5 configure its pool?
36. What lifecycle should closing Apache `CloseableHttpClient`/`ConnectionProvider` follow?
37. Is a 5-minute p99 from 8 requests as reliable as one from 20,000 requests?
38. Why does full-response p95 differ from time-to-headers p95?
39. Does retry backoff belong to HTTP attempt latency or logical operation latency?
40. Can an OPEN circuit breaker drive HTTP request rate to zero while the application still errors?
41. How does Little's Law apply—and find limits—with HTTP/2?
42. When a per-route pool is too small, which latency increases?
43. Why do unlimited connections fail to guarantee lower p99?
44. What factors can invalidate TLS session tickets?
45. Does certificate rotation cause existing warm TLS connections to automatically re-verify certs?
46. How can direct curl and JDK HttpClient use different TLS/DNS/proxy stacks?
47. Is curl's `time_appconnect` a cumulative elapsed phase or isolated handshake duration?
48. What do handshakes per second and the new-connections-per-request ratio reveal?
49. How do you test forced reconnects without adding the restricted `Connection` header from a JDK request?
50. Why does a Payment POST timeout not mean payment failed?
51. Why must performance tests hold status, method, body bytes, and TLS config fixed?
52. What is coordinated omission in a closed-loop benchmark?
53. When cold p50 is high and warm p99 is also high, which systems should you investigate?
54. When comparing two configurations, why should you not average percentiles across separate populations?
55. Why maintain a separate SLO for cold-startup traffic?

## 32. Official Documentation and Technical Standards

The sources below serve as **API and semantics references**; they do not replace running tests against your project's specific JDK, Spring, HTTP library, and TLS terminator versions.

- **Java SE 21 HttpClient:** [HttpClient Javadoc](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html) — building, reuse, `connectTimeout`, HTTP versions, lifecycle.
- **Java SE 21 HttpRequest:** [HttpRequest.Builder](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpRequest.Builder.html) — URI/method/request timeout; check restricted headers.
- **Java SE 21 HttpResponse:** [HttpResponse.BodyHandlers](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html) — `ofString`, `discarding`, `ofInputStream`, and body consumption.
- **Java Secure Socket Extension (JSSE):** [Oracle Java 21 JSSE Reference Guide](https://docs.oracle.com/en/java/javase/21/security/java-secure-socket-extension-jsse-reference-guide.html) — SSLContext, SSLSession, certificates, trust management, and TLS diagnostics.
- **TLS 1.3:** [RFC 8446](https://www.rfc-editor.org/rfc/rfc8446) — handshakes, PSK resumption, session tickets, 0-RTT/replay considerations.
- **TLS 1.2:** [RFC 5246](https://www.rfc-editor.org/rfc/rfc5246) — TLS 1.2 full/abbreviated handshakes.
- **HTTP Semantics:** [RFC 9110](https://www.rfc-editor.org/rfc/rfc9110) — request methods, statuses, idempotency, connection behavior context.
- **HTTP/1.1:** [RFC 9112](https://www.rfc-editor.org/rfc/rfc9112) — HTTP/1.1 message framing, persistence/connection management.
- **HTTP/2:** [RFC 9113](https://www.rfc-editor.org/rfc/rfc9113) — streams, multiplexing, flow control, GOAWAY.
- **Spring Framework 6.1 RestClient:** [REST Clients Reference](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html) and [RestClient.Builder Javadoc](https://docs.spring.io/spring-framework/docs/6.1.x/javadoc-api/org/springframework/web/client/RestClient.Builder.html) — request factories/builders.
- **Spring WebClient:** [WebClient Reference](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html) — reactive HTTP clients, connectors, and body lifecycles.
- **Spring Boot 3.3:** [Actuator Metrics](https://docs.spring.io/spring-boot/3.3/reference/actuator/metrics.html) — `http.client.requests` observation and auto-configured builders.
- **Apache HttpClient 5:** [Apache HttpComponents Client 5](https://hc.apache.org/httpcomponents-client-5.5.x/index.html) — connection managers, connection and response timeouts, pooling.
- **Reactor Netty:** [HTTP Client Reference](https://projectreactor.io/docs/netty/release/reference/http-client.html) — `ConnectionProvider`, `responseTimeout`, TLS/transport config, and lifecycle.
- **Micrometer:** [Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html), [Histogram/Percentiles](https://docs.micrometer.io/micrometer/reference/concepts/histogram-quantiles.html) — percentiles/p95/p99 and aggregation boundaries.
- **Prometheus:** [Histograms and Summaries](https://prometheus.io/docs/practices/histograms/), [histogram_quantile](https://prometheus.io/docs/prometheus/latest/querying/functions/#histogram_quantile) — percentiles from classic histogram buckets.
- **Java Flight Recorder:** [JFR Runtime Guide for JDK 21](https://docs.oracle.com/en/java/javase/21/jfapi/flight-recorder.html) — flight recording/event APIs; verify TLS events on your runtime.

**Version note:** With Spring Boot 3.3 + Spring Framework 6.1/Java 21, actual HTTP client request factories and transport versions depend on dependency management (BOM). Verify HttpClient SSLContext/HTTP version, Apache HC5 timeout overloads, Reactor Netty pool semantics, JFR event availability, and Prometheus exporters in the real project. Never treat demo code as a complete handshake test suite when TLS fixtures do not exist or have not been run.

**Key takeaway:** **First call, warm connection, and TLS handshake are three distinct concepts.** The first request may carry many costs beyond TLS; a request over a warm TCP/TLS socket **performs no new handshake**, whereas a request on a new TCP socket may use **TLS session resumption** yet still performs an abbreviated handshake. With Java 21, reuse HttpClient/RestClient/WebClient instances with bounded connection pools; consume/close response bodies per lifecycle; and observe DNS, TCP, proxy CONNECT, TLS, ALPN, HTTP protocol, TTFB, full body, and server work separately as needed. Conclude full/resumed handshakes solely from **protocol evidence**, never from stopwatch differences. Measure cold and warm as two separate populations, monitor p50/p95/p99 alongside sample counts, errors, pool pending, and retries; optimize based on actual bottlenecks **without disabling certificate verification, leaking credentials, or auto-retrying side-effecting POSTs**.
