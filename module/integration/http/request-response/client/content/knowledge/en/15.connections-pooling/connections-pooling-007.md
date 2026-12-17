# Evicting Expired Connections and Handling Stale Connections

An integration application calls a partner API over HTTPS at several hundred requests per second on average. During the day everything works smoothly; after a quiet lull, the first request suddenly hits `Connection reset` or `NoHttpResponseException`, while subsequent requests usually succeed. Operators raise wait timeouts and pool connection counts, yet the error keeps recurring. The cause may be a **connection sitting in the pool that was closed by the server, load balancer, or network device while idle**; unaware, the client attempts to reuse it.

This lesson belongs to the **Connections and Pooling** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module: designing reliable HTTP clients from URIs, headers, methods, responses, and authentication through timeouts, retries, connection management, observability, and network failure testing. The focus here is **evicting expired/idle connections, detecting and handling stale connections**, while preserving business safety if a request must be retried.

Java examples use Apache HttpClient 5, Spring `RestClient`, OkHttp, Reactor Netty/`WebClient`, and JDK `HttpClient`. Configuration APIs can vary across versions; cross-check your deployed dependencies and runtime. Durations and pool limits in this lesson are **illustrative analysis values**, not standard numbers for every system.

## 1. Why is connection reuse both beneficial and risky?

Each new connection may require DNS, TCP handshake, TLS handshake, proxy authentication, and HTTP negotiation. **Keep-alive/connection pooling** lets many requests reuse connections, cutting latency and CPU/socket pressure. In return, the client must manage a set of connections that outlive individual requests.

```mermaid
flowchart LR
    R["New HTTP request"] --> P{"Usable connection in pool?"}
    P -->|Yes| B["Lease/reuse connection"]
    P -->|No| N["Create TCP/TLS connection"]
    B --> X["Send request"]
    N --> X
    X --> Y{"Response consumed,<br/>connection still reusable?"}
    Y -->|Yes| I["Return to pool: idle"]
    Y -->|No| C["Close/discard connection"]
    I --> P
```

Only when responses are properly closed/consumed can the transport determine whether the connection can return to the pool. If the application neglects response bodies or holds streams open too long, connections remain **leased/in use** even though business code assumes the request is done.

A socket sitting in the pool does not mean it will stay alive forever. Servers may close connections after an idle timeout; NAT/firewalls may drop state; load balancers may swap backends; servers may initiate graceful shutdown; clients may only discover the failure upon attempting the next read/write.

## 2. Distinguishing idle, expired, stale, and broken

| Term | Meaning | Example |
| --- | --- | --- |
| **Idle connection** | Connection not currently serving a request and potentially waiting in the pool | GET response read/closed; socket retained for next use |
| **Idle time** | Duration a connection has gone unused | Socket idle for 48 seconds |
| **Max idle time / idle eviction** | Client policy discarding connections idle too long | Close after 40 seconds unused |
| **TTL / max connection lifetime** | Maximum connection age from creation regardless of how many times it was reused | A connection created 5 minutes ago will not be reused further once expired |
| **Expired connection** | Connection past its TTL, keep-alive bound, or pool expiration policy | Connection older than 5 minutes |
| **Stale connection** | Socket still appears present in the pool yet the peer or network rendered it unusable | LB silently drops idle state; next request hits reset |
| **Broken/closed connection** | Connection already errored or confirmed unusable | Read EOF, reset, write failure |
| **Leased/active connection** | Connection actively used/held by a request or stream | Long download with unclosed body |
| **Pending acquire** | Request waiting to borrow a connection because the pool hit its cap | 100 requests contending for 20 connections |

**Idle is not synonymous with stale**: a connection idle for 1 second is usually healthy. **Expired does not mean a network error occurred**: the pool can proactively evict an expired connection right before it gets used. **Stale does not require having exceeded TTL**: an LB can close a connection created 30 seconds ago even if TTL is 5 minutes.

### 2.1. Why do stale connections linger in the pool?

```mermaid
sequenceDiagram
    participant C as HTTP client / pool
    participant L as Load balancer / NAT
    participant S as API server
    C->>L: TCP/TLS connection and GET
    L->>S: Forward request
    S-->>C: HTTP 200 and full response
    Note over C: Socket transitions to idle
    Note over L: Idle timeout or network state purged
    L--xC: FIN/RST may arrive late or never reach client
    Note over C: Pool still sees connection as available
    C->>L: Reuse connection for new request
    L--xC: EOF / reset / broken pipe
    Note over C: Discard broken connection; request may fail
```

When FIN/RST arrives and is processed cleanly, the client can discard the connection without failing a request. Difficulty arises when **the failure state goes undetected**, or fails *between socket validation and request dispatch*. That is an inherent timing race in distributed systems.

## 3. Clocks that are easily confused

Suppose:

- The API gateway closes connections after **60 seconds idle**.
- The client retains idle connections up to **45 seconds**.
- Connection TTL is **5 minutes**.
- The pool checks eviction via the library's background mechanism.
- HTTP requests enforce their own SLA-based response timeouts.

```mermaid
flowchart TD
    A["Connection created at t=0"] --> B["GET completes t=2s"]
    B --> C["Idle from t=2s"]
    C --> D{"Reused by a request?"}
    D -->|Yes, before idle limit| E["Idle-age resets per pool behavior"]
    D -->|No; past 45s idle| F["Client evicts idle connection"]
    E --> G{"Past 5-minute TTL?"}
    G -->|Yes| H["Do not reuse expired connection"]
    G -->|No| C
    F --> I["Next request opens new connection"]
    H --> I
```

Setting the client's idle limit **shorter** than the known server/LB threshold reduces the chance of reusing a socket closed by the other side. For instance, 45 seconds versus 60 seconds leaves a 15-second margin. However:

1. Margins must account for jitter, clock skew, multi-hop proxies, and real policies; never treat 45/60 as a universal rule.
2. **Multiple idle timeouts** may exist: load balancer, ingress, upstream server, NAT, firewall, and client.
3. Background eviction is usually periodic **best effort**, not guaranteed to delete the socket at the exact 45-second millisecond.
4. A connection can still close unexpectedly **right after validation succeeds**; cleanup cannot guarantee zero errors.
5. HTTP/2 has multiplexed streams and signals like `GOAWAY`, yet remains vulnerable to shutdowns, idle timeouts, and network devices.

### 3.1. Five distinct time bounds

| Mechanism | Where does measurement start? | What does it end/bound? | Does not replace |
| --- | --- | --- | --- |
| **Connection TTL** | When connection is created | Max age retained for reuse | Idle timeout, read timeout |
| **Max idle time** | When connection stops being active | Time sitting idle in pool | TTL |
| **Connection acquisition timeout** | Request starts waiting for a free connection | Wait time for a lease from pool | TCP connect timeout |
| **Connect timeout** | Starting new connection setup | Waiting for TCP/transport connect per implementation | Pool wait, HTTP response |
| **Read/response timeout** | Waiting for response/reading data per transport | Waiting on server/body | TTL/eviction |
| **Overall deadline** | When business intent starts | Entire request, queue, retries, and backoff | Must not be replaced by a local stage timeout |

If the pool is out of slots, a request can **wait on acquisition** before starting TCP connect; raising connect timeout will not help. If a stale socket is detected while reading the response, raising read timeout only makes the request fail later. Measure the exact waiting stage.

### 3.2. `Keep-Alive` is not a guarantee

In HTTP/1.1, persistent connections are generally the default unless closure is requested. `Connection: close` or `Keep-Alive: timeout=...` headers can influence retention depending on server and client. Do not assume every transport honors them identically or that all headers pass unchanged through proxies.

In HTTP/2, do not use `Connection: keep-alive` with HTTP/1.1 hop-by-hop logic to "force reuse"; HTTP/2 has its own connection/stream management mechanisms. `PING`/health checks also do not eliminate the need to handle resets or `GOAWAY`.

## 4. Four complementary mechanisms

| Mechanism | When it runs | How does it help? | Limitations |
| --- | --- | --- | --- |
| **Evict expired** | Scheduled or before lease | Avoids reusing connections past TTL/expiry | Cannot predict every network-initiated close |
| **Evict idle** | During pool sweeps or pool checks | Drops underused connections, reducing stale risk and footprint | May incur extra TCP/TLS handshakes when load returns |
| **Validate after inactivity** | Before reusing a long-idle connection | Catches certain dead sockets early | Cannot catch every failure; incurs cost and races |
| **Fail-fast + conditional retry** | When an error still occurs mid-request | Recovers truly transient glitches | Unsafe for arbitrary POST/PATCH and streaming bodies |

No single `"staleTimeout"` setting solves everything. Sound policy **reduces the likelihood of reusing broken sockets, detects breakage fast, and retries only when safe**.

### 4.1. Reasonable sequence when borrowing a connection

```mermaid
flowchart TD
    A["Request needs connection"] --> B{"Free connection in pool?"}
    B -->|No| C["Wait on pool / open new connection<br/>within limits"]
    B -->|Yes| D{"Expired TTL or past idle policy?"}
    D -->|Yes| E["Discard old connection"] --> C
    D -->|No| F{"Library supports stale check<br/>after inactivity?"}
    F -->|Yes| G{"Connection appears valid?"}
    G -->|No| E
    G -->|Yes| H["Attempt sending request"]
    F -->|No| H
    C --> H
    H --> I{"I/O succeeded?"}
    I -->|Yes| J["Read/close response;<br/>decide reuse"]
    I -->|No| K["Discard broken connection,<br/>classify error"]
    K --> L{"Retry permitted?"}
    L -->|Yes, deadline left| M["New attempt / different connection"]
    L -->|No| N["Return contextual error"]
```

**Validation cannot lock down a socket's future.** A socket appearing valid at `t0` can still be closed by the LB at `t0 + 1ms`. Design adapters so residual I/O errors never cause incorrect business execution.

## 5. Apache HttpClient 5: configuring TTL, stale check, and eviction

Apache HttpClient 5 provides `PoolingHttpClientConnectionManager` and relatively explicit connection lifecycle settings. It is a common choice beneath **Spring `RestClient`/`RestTemplate`** when an app needs pool caps, proxies, and advanced TLS.

Example using Apache HttpClient **5.x** (`org.apache.hc.*` packages), **not 4.x** (`org.apache.http.*` packages):

```java
import org.apache.hc.client5.http.config.ConnectionConfig;
import org.apache.hc.client5.http.config.RequestConfig;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManager;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManagerBuilder;
import org.apache.hc.core5.util.TimeValue;
import org.apache.hc.core5.util.Timeout;

ConnectionConfig connectionConfig = ConnectionConfig.custom()
    .setTimeToLive(TimeValue.ofMinutes(5))
    .setValidateAfterInactivity(TimeValue.ofSeconds(2))
    .build();

PoolingHttpClientConnectionManager pool =
    PoolingHttpClientConnectionManagerBuilder.create()
        .setMaxConnTotal(100)
        .setMaxConnPerRoute(20)
        .setDefaultConnectionConfig(connectionConfig)
        .build();

RequestConfig requestConfig = RequestConfig.custom()
    .setConnectionRequestTimeout(Timeout.ofSeconds(2))
    .setResponseTimeout(Timeout.ofSeconds(5))
    .build();

CloseableHttpClient apacheClient = HttpClients.custom()
    .setConnectionManager(pool)
    .setDefaultRequestConfig(requestConfig)
    .evictExpiredConnections()
    .evictIdleConnections(TimeValue.ofSeconds(45))
    .build();
```

### 5.1. Meaning of each setting

| Setting | Example | How to interpret |
| --- | --- | --- |
| `setMaxConnTotal(100)` | Up to 100 connections total | Pool cap, not 100 threads |
| `setMaxConnPerRoute(20)` | Up to 20 connections per route | Prevents one upstream from taking all slots |
| `ConnectionConfig.setTimeToLive(5m)` | 5-minute TTL | Stops reusing connections past age |
| `setValidateAfterInactivity(2s)` | If idle long enough, check at lease time | Reduces some stale socket reuse; not an absolute guarantee |
| `evictExpiredConnections()` | Closes expired connections | Avoids holding aged sockets too long in pool |
| `evictIdleConnections(45s)` | Closes connections idle over 45s | Must align with upstream policies |
| `setConnectionRequestTimeout(2s)` | Wait at most 2s for a connection lease | Protects against full pools; differs from TCP connect |
| `setResponseTimeout(5s)` | Waits for response per Apache `RequestConfig` | Not an end-to-end deadline including retries |

**Version note:** `ConnectionConfig` and Apache HC5 builders evolve across minor versions; verify your project's exact dependency combination. `setResponseTimeout` differs from "reading the entire body must finish in 5 seconds" across every transport; test slow/streaming responses. This example omits an explicit TCP connect timeout; configure it on your version's request factory/connection layer.

### 5.2. A larger pool does not automatically fix stale connections

If every idle connection is closed by the LB after 60 seconds, opening 500 connections instead of 50 only creates more sockets liable to go stale. Raising `maxConnTotal` helps when **pool pending** is proven to be the bottleneck, not when failures stem from post-idle reuse.

### 5.3. Role of validation after inactivity

Apache HC5 can check a connection if it has been idle past `validateAfterInactivity` prior to reuse. A small threshold like 2 seconds **does not mean the pool pings every connection every 2 seconds**. It decides *when a lease triggers validation*; exact cost and verification method depend on the implementation.

Setting the threshold too low adds needless checks; too high misses stale sockets. Tune based on network stability, reuse rate, and post-idle error counts. Never configure "validate every request" over a rare failure without measuring load impact.

### 5.4. Lifecycle and pool cleanup threads

When enabling `evictExpiredConnections`/`evictIdleConnections` on `HttpClients.custom()`, the client may own background eviction work. You must **close `CloseableHttpClient` per application lifecycle** to release the connection manager and background tasks; never create a fresh client + eviction thread per request.

When configuring a **shared connection manager**, certain builder eviction/close behaviors differ or are skipped because the client does not own the pool. Clarify who owns and closes the manager; never let two modules close a shared pool while one still issues requests.

### 5.5. Observing pool health

```java
import org.apache.hc.core5.pool.PoolStats;

PoolStats stats = pool.getTotalStats();
int leased = stats.getLeased();
int available = stats.getAvailable();
int pending = stats.getPending();
int max = stats.getMax();

// Emit gauges safely by client/partner name, never by raw URL.
```

For multi-route adapters, inspect per-route stats where the implementation exposes appropriate APIs. Sustained `pending > 0` with `leased` near `max` signals pool pressure; resets clustered after idle gaps with `pending ≈ 0` point toward auditing stale/idle policies first.

## 6. Wiring Apache HttpClient 5 into Spring RestClient

Spring `RestClient` is a **synchronous** API. It can use `HttpComponentsClientHttpRequestFactory` to leverage a configured Apache HC5 transport.

Spring Boot example:

```java
import org.apache.hc.client5.http.config.ConnectionConfig;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManager;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManagerBuilder;
import org.apache.hc.core5.util.TimeValue;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.HttpComponentsClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

@Configuration(proxyBeanMethods = false)
public class PartnerRestClientConfiguration {

    @Bean(destroyMethod = "close")
    CloseableHttpClient partnerApacheClient() {
        ConnectionConfig config = ConnectionConfig.custom()
            .setTimeToLive(TimeValue.ofMinutes(5))
            .setValidateAfterInactivity(TimeValue.ofSeconds(2))
            .build();

        PoolingHttpClientConnectionManager manager =
            PoolingHttpClientConnectionManagerBuilder.create()
                .setMaxConnTotal(100)
                .setMaxConnPerRoute(20)
                .setDefaultConnectionConfig(config)
                .build();

        return HttpClients.custom()
            .setConnectionManager(manager)
            .evictExpiredConnections()
            .evictIdleConnections(TimeValue.ofSeconds(45))
            .build();
    }

    @Bean("partnerRestClient")
    RestClient partnerRestClient(
            RestClient.Builder builder,
            CloseableHttpClient partnerApacheClient) {

        var factory =
            new HttpComponentsClientHttpRequestFactory(partnerApacheClient);
        factory.setConnectionRequestTimeout(2_000);

        return builder
            .requestFactory(factory)
            .baseUrl("https://api.partner.example")
            .build();
    }
}
```

Example based on compatible Spring Framework/Boot and Apache HC5. Exact timeout setters on `HttpComponentsClientHttpRequestFactory` may vary across Spring versions; verify your version's API. The code configures pool/TTL/eviction; it **does not yet fully cover connect timeouts, TLS/mTLS, proxies, overall deadlines, or per-partner retries**. Those policies must still be designed into the application.

`CloseableHttpClient` is the bean owning the manager here; Spring calls `close()` when the context stops. Never close this bean at the end of a GET method, nor while other requests are running. With multiple partners, decide on separate vs. shared pools based on quota isolation, TLS/proxy, and lifecycle needs.

**Do not assume `RestClient` cleans sockets per these parameters if the application actually uses a different request factory.** Use integration tests and metrics to verify the right HTTP transport is wired into the client.

## 7. OkHttp: max idle connections is not max total connections

OkHttp uses `ConnectionPool` to retain reusable connections. Example:

```java
import java.util.concurrent.TimeUnit;
import okhttp3.ConnectionPool;
import okhttp3.OkHttpClient;

ConnectionPool pool =
    new ConnectionPool(10, 45, TimeUnit.SECONDS);

OkHttpClient client = new OkHttpClient.Builder()
    .connectionPool(pool)
    .connectTimeout(2, TimeUnit.SECONDS)
    .readTimeout(5, TimeUnit.SECONDS)
    .callTimeout(8, TimeUnit.SECONDS)
    .build();
```

In the constructor above:

- `10` is the **maximum number of idle connections the pool retains**, **not** an absolute ceiling on active connections.
- `45 seconds` is how long an idle connection is retained before becoming eligible for cleanup.
- OkHttp manages cleanup internally; there is no need to write a scheduled job calling `evictAll()` constantly.
- `connectTimeout`, `readTimeout`, and `callTimeout` protect distinct stages; do not confuse them with pool retention duration.

### 7.1. Close responses so connections actually get released

```java
import okhttp3.Request;
import okhttp3.Response;

Request request = new Request.Builder()
    .url("https://api.partner.example/v1/orders/42")
    .get()
    .build();

try (Response response = client.newCall(request).execute()) {
    if (!response.isSuccessful()) {
        throw new IllegalStateException(
            "Unexpected partner HTTP " + response.code());
    }
    String body = response.body() == null
        ? "" : response.body().string();
    // Classify empty body per API contract.
}
```

Calling `response.body().string()` suits only small, bounded bodies. For large downloads, read via streams and close `Response` when done. Failing to close responses can hold connections leased/unreusable, inflating socket counts, latency, and pool errors under load.

### 7.2. When to call `evictAll()`?

```java
int total = pool.connectionCount();
int idle = pool.idleConnectionCount();

// Call only intentionally, e.g., during shutdown or debugging.
pool.evictAll();
```

`ConnectionPool.evictAll()` evicts **idle connections**, and is not a safe way to abort in-flight requests. Never call it after every request or upon seeing a single `503`; doing so destroys connection reuse, spikes TLS handshakes, and can overload the partner. Automatic idle-limit cleanup is normally preferable.

### 7.3. OkHttp retry on connection failure

OkHttp provides `retryOnConnectionFailure(...)` to handle certain connection recovery scenarios, typically enabled by default in common versions. **This is not a general business retry policy** for `429`, `503`, or payment POSTs.

Because OkHttp can recover certain broken connections automatically, network-level request counts can differ from how many times the app called `newCall(...)`. When adding Resilience4j/Spring Retry outside OkHttp, measure **total attempts** at a stub server and ensure operations have proper idempotency.

## 8. Reactor Netty and Spring WebClient

With **WebClient backed by Reactor Netty**, `ConnectionProvider` manages the pool and policies such as idle time, max lifetime, connection count, and acquisition wait time.

Example:

```java
import java.time.Duration;
import io.netty.channel.ChannelOption;
import reactor.netty.http.client.HttpClient;
import reactor.netty.resources.ConnectionProvider;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;

ConnectionProvider provider =
    ConnectionProvider.builder("partner-orders")
        .maxConnections(80)
        .pendingAcquireMaxCount(160)
        .pendingAcquireTimeout(Duration.ofSeconds(2))
        .maxIdleTime(Duration.ofSeconds(45))
        .maxLifeTime(Duration.ofMinutes(5))
        .evictInBackground(Duration.ofSeconds(15))
        .build();

HttpClient transport = HttpClient.create(provider)
    .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 2_000)
    .responseTimeout(Duration.ofSeconds(5));

WebClient client = WebClient.builder()
    .clientConnector(new ReactorClientHttpConnector(transport))
    .baseUrl("https://api.partner.example")
    .build();
```

This snippet illustrates Reactor Netty 1.x APIs used with Spring Boot 3.x; verify exact versions. `maxConnections` usually applies per connection pool/remote endpoint managed by the provider—not as an RPS cap—while `pendingAcquireMaxCount` caps requests waiting for a lease.

### 8.1. Distinguishing the two time thresholds

`maxIdleTime(45s)` caps idle time; `maxLifeTime(5m)` caps total age. A continuously reused connection stays near zero idle yet can still exceed max lifetime. Conversely, a connection created 50 seconds ago that sat idle for 46 seconds can be evicted for idleness long before approaching TTL.

`evictInBackground(15s)` enables periodic background sweeping when supported by the API/runtime. Do not assume it guarantees every socket closes at exactly 15 seconds, nor that it sends a health-check request to the partner every 15 seconds.

### 8.2. Reactive WebClient still requires response and resource control

```java
import reactor.core.publisher.Mono;

Mono<OrderDto> result = client.get()
    .uri("/v1/orders/{id}", "42")
    .retrieve()
    .bodyToMono(OrderDto.class);
```

Normally, the pipeline processes the body and manages resources upon subscription. However, when using `exchangeToMono`/`exchangeToFlux`, consume or release the body per API; retaining a `Flux<DataBuffer>` without releasing buffers in custom handling can leak memory or cause bottlenecks even with a well-tuned connection pool.

Custom `ConnectionProvider`s should follow the application lifecycle and be **disposed cleanly** when no requests remain. Never create a new provider per request, nor arbitrarily dispose global Reactor Netty resources shared across multiple `WebClient`s.

### 8.3. Never call `block()` on an event loop to wait for connections

`WebClient` is reactive, and calling `block()` on a Netty event loop can trigger deadlocks or thread starvation. If the app has synchronous requirements, pick an appropriate imperative boundary or use `RestClient` with a bounded thread pool. A large `maxConnections` will never cure blocking the event loop.

## 9. JDK HttpClient: public API limits and internal keep-alive

`java.net.http.HttpClient` features internal connection reuse. However, in **JDK 11** the public API offers client-level connect timeout and per-request timeout; **there is no full standard equivalent to Apache's `setValidateAfterInactivity`, TTL, idle eviction, or Reactor Netty's `maxIdleTime` in the common public builder**.

```java
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

HttpClient client = HttpClient.newBuilder()
    .connectTimeout(Duration.ofSeconds(2))
    .version(HttpClient.Version.HTTP_2)
    .build();

HttpRequest request = HttpRequest.newBuilder()
    .uri(java.net.URI.create(
        "https://api.partner.example/v1/orders/42"))
    .timeout(Duration.ofSeconds(8))
    .GET()
    .build();

HttpResponse<String> response = client.send(
    request, HttpResponse.BodyHandlers.ofString());
```

**There are no** standard builder methods like `maxIdleConnections(...)` or `evictStaleConnections(...)` on JDK `HttpClient` akin to OkHttp or Apache HC5. Certain JDK versions have **implementation-specific** system properties for keep-alive whose scope and behavior must be checked in that version's documentation; avoid treating them as portable code contracts or "per-partner" knobs when they actually affect the entire process.

In newer JDK releases, `HttpClient`'s lifecycle API has evolved beyond JDK 11; do not copy `close()`/`shutdown()` instructions from newer versions into JDK 11 targets where those methods do not exist.

When explicit eviction/stale-validation control is needed, pick a transport offering the right pooling APIs rather than poking into JDK internals via reflection. **Regardless of library**, already-sent requests can hit sudden resets; proper error handling and safe retries remain essential.

## 10. HTTP/1.1 vs. HTTP/2: staleness does not disappear

| Property | HTTP/1.1 | HTTP/2 |
| --- | --- | --- |
| Connection reuse | Sequential/coordinated via keep-alive, per client | Multiple streams concurrently on one TCP/TLS connection |
| Idle timeout expiry | Can close pooled socket | Can also close connection if idle without traffic/keepalive |
| Server shutdown | FIN/RST or connection close | Can emit `GOAWAY` to reject new streams, then close |
| Error on a connection | Affects the request on that socket | Can impact multiple active streams |
| Required TCP connections | Depends on concurrency/limits | Often fewer via multiplexing, per max concurrent streams |
| TTL and eviction | Needs an appropriate policy | Still needs age management and rotation |

You cannot calculate HTTP/2 concurrency via "one request = one TCP connection." A pool of 10 HTTP/2 TCP connections can serve far more than 10 concurrent requests if stream limits and transport allow. Conversely, a pool with many idle sockets does not prove the upstream is fast.

If a load balancer sends `GOAWAY`, a compliant client can open a new connection for subsequent requests/streams; yet `GOAWAY` or mid-flight socket loss still carries strict rules on which requests may have been processed. Never auto-retry non-idempotent operations just because a connection error occurred.

## 11. Stale connections differ from pool exhaustion

Two failure classes are frequently conflated in incident reports:

| Symptom | Stale/reuse after idle | Pool exhaustion |
| --- | --- | --- |
| When it appears | First request after an idle gap, upstream deploy/restart | Traffic peaks or sustained slow downstream |
| Common exceptions | EOF, reset, broken pipe, no response; occasionally premature close | Lease wait timeout, pending acquire timeout |
| Pool metrics | Idle/available sockets exist, pending low; fails on reuse | Leased near max, pending high, time-to-acquire rising |
| Immediate next request | Often succeeds on a fresh connection (not guaranteed) | Likely continues waiting due to lack of slots |
| First adjustment | Check upstream idle timeouts, eviction, validation | Check leaks, latency, max per route, concurrency/backpressure |
| Common mistake | Increasing connection counts or response timeouts | Evicting every idle socket after every request |

An **unclosed response body** causes connections to stay held. It can look like "pool starvation" completely unrelated to post-idle staleness. Before enlarging a pool, audit `Response` lifecycles, streaming downloads, and reactive callbacks.

### 11.1. Other failure possibilities

Not every `Connection reset` originates from a stale pool. Other causes include:

- Server crashes, deploys/rolling restarts, or overload mid-request.
- Load balancer rotating backends or actively resetting active connections.
- Exhausted NAT tables, firewall policies, buggy proxies, or network flaps.
- TLS certificate rotation or handshake mismatches on **new connections**.
- Server closing upon receiving malformed headers/bodies.
- Client cancelling/timing out a request, causing the peer to observe a reset.

Correlate **reuse timestamps, idle duration, connect/TLS events, presence/absence of HTTP status, pool metrics, and gateway logs**. Never diagnose from a single exception line.

## 12. Retrying when reuse fails: safety is a mandatory boundary

Stale connections are often paired with the advice "just retry once." That advice is **safe only with sufficient context**.

```mermaid
flowchart TD
    A["Socket fails during send/read"] --> B{"Do we know whether the server<br/>processed the request?"}
    B -->|Definitely never sent HTTP request| C["Can open new connection;<br/>check deadline"]
    B -->|Sent or uncertain| D{"Is retry contract safe?"}
    D -->|Safe GET/HEAD, transient error| E["Bounded retry"]
    D -->|POST/PATCH with idempotency key/reconciliation| F["Follow dedup contract"]
    D -->|No| G["Do not resend;<br/>return uncertain status"]
    C --> H["Enforce budget and avoid stacked retries"]
    E --> H
    F --> H
```

### 12.1. A reset while sending POST does not prove no commit occurred

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Payment API
    C->>S: POST /payments (idempotency-key K)
    S->>S: Commit transaction
    S--xC: Response lost due to connection reset
    Note over C: Client sees only IOException;<br/>uncertain whether transaction was created
    C->>S: Query/reconcile by K if API supports it
    S-->>C: Actual transaction state
```

For payment POSTs, resending an identical body **does not prevent duplicates by itself**. You need a server-supported idempotency key or a status-check endpoint keyed by intent ID; never generate a fresh key when retrying the same business operation.

### 12.2. Retry matrix by HTTP method and failure

| Scenario | Retryable? | Conditions |
| --- | --- | --- |
| GET after reuse hits reset, no response | Usually yes | Finite attempts, truly transient error, deadline remains |
| HEAD hits network failure | Usually yes | Respects quotas and upstream policies |
| PUT with same payload, same URI | Potentially per idempotent semantics | Consider `If-Match`, lost updates, and body replay |
| DELETE gets reset then `404` next time | Per contract | "Already absent" may mean done, though not universally |
| Payment POST after reset | Not by default | Idempotency key/reconciliation |
| PATCH incrementing a quantity | Not by default | Only if contract guarantees dedup/idempotent semantics |
| One-shot upload stream body | Possibly not | Byte source must be cleanly replayable before retrying |
| `503` with `Retry-After` | Not automatically | Honor budget, method, and server contract |
| TLS hostname/certificate mismatch | Usually no | Persistent config error is not cured by retries |

**Retry budgets must span all layers:** transport connection recovery, HTTP client retries, Resilience4j/Spring Retry, and service wrappers. If each layer retries three times, actual attempts multiply dramatically. Test against HTTP stubs and instrument request attempt metrics.

### 12.3. End-to-end time budget

Suppose a business operation has a 3-second deadline: you cannot configure a 2-second connect timeout, 5-second response timeout, plan three retries, and still promise completion within 3 seconds. Designs must account for:

\[
T_{\mathrm{total}}\approx T_{\mathrm{queue}}+
\sum_{i=1}^{n}(T_{\mathrm{connect},i}+T_{\mathrm{response},i})
+\sum_{i=1}^{n-1}T_{\mathrm{backoff},i}.
\]

This is a simplified analytical model; in practice timeout stages can overlap alongside TLS/DNS/body streaming. The key is setting an **overall deadline** and stopping when budget runs out.

## 13. Observing the pool and finding root causes from data

Measure meaningful metrics:

| Category | Metric | Meaning |
| --- | --- | --- |
| Pool | `leased/active` | Busy connections |
| Pool | `available/idle` | Connections eligible to be borrowed |
| Pool | `pending acquire` | Requests waiting for a connection slot |
| Pool | `max connections per route` | Active pool limit |
| Timing | Time to acquire connection | Separates pool wait from TCP connect |
| Timing | DNS/connect/TLS/TTFB/body time | Isolates latency sources |
| Eviction | Idle/expired/closed counts (if supported) | Evaluates cleanup policies |
| Failure | EOF, reset, broken pipe, timeout | Classifies transport failures |
| Reuse | Connection reused/new (if instrumented) | Correlates failures with post-idle reuse |
| Business | Retry attempt, HTTP method, outcome | Counts attempts and business impact |

Standardized log example:

```text
partner=shipping-api
method=GET
route=/v1/orders/{id}
attempt=1
connection_reused=true
idle_before_reuse_ms=55780
pool_pending=0
transport_error=connection_reset
http_status=absent
elapsed_ms=95
trace_id=<trace-id>
```

Include fields like `connection_reused` and `idle_before_reuse_ms` only when the transport/`EventListener` or instrumentation genuinely provides reliable values. **Never fabricate synthetic observability data** when the library does not expose the event. When an error produced no HTTP response, leave `http_status` absent instead of inventing `500` or `503`.

### 13.1. Signals requiring investigation

1. Reset rate jumps after 60 seconds of zero traffic, yet drops when pool idle eviction is set to 45 seconds.
2. Connection acquisition latency climbs during peak hours while `leased≈max` and `pending` is large: fix pool exhaustion, not merely staleness.
3. TLS handshake frequency spikes sharply after cutting idle limit from 5 minutes to 1 second: overly aggressive eviction.
4. Request timeouts rise when the server slows down while pool `pending` stays low: inspect upstream latency/bodies, not just connection counts.
5. Memory/file descriptors climb even after requests finish: hunt for response/stream leaks or repeated client/pool instantiation.

### 13.2. Cardinality and security

Never use raw URIs containing order IDs/customer IDs, tokens, or sensitive queries as metric labels. Use bounded route templates like `/v1/orders/{id}` and low-cardinality partner identifiers. Never log `Authorization`, cookies, private keys, or full response bodies just to investigate stale connections.

## 14. Step-by-step troubleshooting workflow

**Scenario:** the application sees a 1% connection reset rate whenever traffic resumes after a quiet lull.

1. **Identify which layer failed.** Is there an HTTP status? An actual `503` is an HTTP response—never conflate it with a pre-response reset.
2. **Correlate with idle duration.** After how much inactivity do errors occur? Do they happen on fresh connections or only reused ones?
3. **Map the topology.** Client → corporate proxy → ingress/LB → service mesh → upstream: which hops enforce idle timeouts? Check actual configs, not assumptions.
4. **Audit response lifecycles.** Are there unclosed bodies/streams, unconsumed callbacks, overly long leases, or clients recreated per request?
5. **Verify the wired transport.** Are eviction/TTL settings actually attached to the client calling the partner?
6. **Set idle limits with a buffer.** If the LB is confirmed at 60 seconds, test client idle eviction at 45 seconds; measure the trade-off in handshake rate and latency.
7. **Consider validate-after-inactivity** if supported by the library and data shows it reduces stale socket reuse.
8. **Run controlled load and idle pauses.** Simulate server/LB idle TCP closes; monitor exceptions, request attempts, and server-side writes.
9. **Verify retry policy.** GETs may retry once within deadline; side-effecting POSTs only when permitted by contract.
10. **Roll out incrementally.** Compare error rates, pool pending, handshake latency, resource usage, and duplicate requests; keep a rollback plan ready.

**Avoid hasty "fixes":** "disable keep-alive completely," "set every timeout to 5 minutes," or "retry every request 10 times." Those trade visible errors for higher latency, connection churn, or duplicate business records.

## 15. Testing stale connections with HTTP stubs and network fault injection

Pure Java mocks throwing `IOException` from an HTTP client method **are insufficient** to prove a pool actually evicts expired/stale connections. You need at least a real HTTP/HTTPS stub server—and ideally a proxy controlling TCP connections and idle timeouts.

### 15.1. Small unit test for manual idle eviction in OkHttp

This test demonstrates **explicit idle eviction** and checks resource lifecycle. It **does not prove** simulating a stale socket silently closed by a load balancer.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;
import java.util.concurrent.TimeUnit;
import okhttp3.ConnectionPool;
import okhttp3.OkHttpClient;
import okhttp3.Request;
import okhttp3.Response;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.Test;

class ConnectionPoolEvictionTest {
    @Test
    void manualEvictionRemovesIdleConnections() throws Exception {
        MockWebServer server = new MockWebServer();
        server.enqueue(new MockResponse()
            .setResponseCode(200)
            .setBody("OK"));
        server.start();

        ConnectionPool pool =
            new ConnectionPool(5, 2, TimeUnit.MINUTES);
        OkHttpClient client = new OkHttpClient.Builder()
            .connectionPool(pool)
            .build();

        try {
            Request request = new Request.Builder()
                .url(server.url("/health"))
                .get()
                .build();

            try (Response response = client.newCall(request).execute()) {
                assertEquals(200, response.code());
                assertEquals("OK", response.body().string());
            }

            // All responses closed; evictAll removes only idle connections.
            pool.evictAll();
            assertEquals(0, pool.idleConnectionCount());
        } finally {
            pool.evictAll();
            server.shutdown();
        }
    }
}
```

This test uses compatible OkHttp/`MockWebServer` versions and JUnit 5. Avoid asserting the pool always holds exactly 1 idle connection before `evictAll()`: the server or transport may choose not to keep the socket open. What to verify is that after eviction, zero **idle** connections remain in the pool.

### 15.2. Recipe to reproduce stale connections deterministically

To test close to real incidents, place a testing HTTP/TCP proxy (such as Toxiproxy or a controllable TCP proxy) between the client and HTTP server:

1. Have the client send a first GET through the proxy, receive `200`, close the response, and return the connection to the pool.
2. Let the connection sit idle, then instruct the proxy to **close the idle socket** abruptly without sending HTTP `Connection: close`.
3. Have the client send a second GET after the idle gap but before eviction removes the socket.
4. Observe: did the transport detect the dead socket before sending? Did it open a new connection automatically? Did the caller receive an exception?
5. Repeat with idle eviction shorter than the proxy's close threshold.
6. Repeat with the proxy closing the connection **while the server is processing the request**, verifying retry rules for uncertain server states.

Measure not only "did the final call succeed," but also new connections opened, HTTP requests received by the server, latency, pool pending, and actual exceptions.

### 15.3. Recommended test matrix

| Test | Simulation | Expectation |
| --- | --- | --- |
| Normal connection reuse | Multiple sequential GETs, keep-alive server | No unnecessary new connections opened |
| Expired TTL | Connection kept longer than max lifetime | Pool does not reuse expired connection |
| Idle eviction | Connection idle past threshold | Idle socket removed per cleanup mechanism |
| Stale after LB idle close | Proxy drops TCP during zero traffic | Client does not hang; stale discarded, errors classified |
| Validate after inactivity | Lease connection after configured idle gap | Reduces broken socket reuse; no absolute guarantee |
| Post-validation race | Proxy resets right after validation step | Caller still handles I/O failure safely |
| Acquire timeout | Low max connections, slow requests | Pending bounded and errors reported at right layer |
| Unclosed response body | Stream left open | Test catches connection not returning to pool |
| `GET` after reset | Transient fault, deadline remains | Bounded retry if allowed by policy |
| Committed POST, lost response | Stub persists transaction then resets | No duplicate transaction without idempotency |
| `429`/`503` HTTP responses | Stub returns status, optionally `Retry-After` | HTTP status preserved, distinct from stale socket |
| HTTP/2 `GOAWAY` / stream reset | Server stops accepting new streams | Library rotates connections per semantics |
| Invalid TLS certificate | HTTPS stub with wrong trust | Hostname/certificate validation never disabled |
| Rotating DNS/upstream instance | Backend changes | Old connections not kept indefinitely; policy fits topology |
| App shutdown | Multiple in-flight requests | Stop new work, drain/cancel per contract, owner closes pool |
| Combined idle + burst load test | Quiet period then sudden concurrency spike | No handshake/retry storms, pending bounded |

### 15.4. Which tests belong at which tier?

- **Unit tests:** configuration selection, exception mapping, retry budgets, and idempotency logic.
- **HTTP stub integration tests:** verify the real client uses the right request factory/connection provider, opens/closes responses, and handles statuses.
- **Fault-injection tests:** simulate FIN/RST, silent close, proxy idle timeouts, half-close, and mid-body resets.
- **Staging/load tests:** validate behavior alongside TLS, load balancers, service meshes, and real upstream limits.

Never run fault injection or intentionally reset connections against a partner's production environment without authorization. Keep tests strictly isolated using mock data and test endpoints.

## 16. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Treating `idle` and `expired` as the same concept | Wrong TTLs, evicting or keeping connections improperly | Separate connection age from inactivity duration |
| Thinking TTL prevents stale sockets | Sockets still reset before TTL | Combine idle policy, validation, and error handling |
| Setting client idle timeout longer than LB needlessly | Reusing connections already closed by LB | Check upstream thresholds and leave a safety margin |
| Setting idle timeout extremely short | TCP/TLS handshake storms and latency spikes | Measure trade-offs; never cripple reuse blindly |
| Treating stale validation as an absolute guarantee | Failing to handle post-validation races | Always classify I/O failures per request |
| Sending `Connection: close` on every request | Loses keep-alive/pooling, raises costs | Use only for brief diagnostics when needed |
| Growing the pool endlessly upon `Connection reset` | More sockets/resources and wider stale exposure | Measure pending/leased and find root cause |
| Not closing responses/streams | Keeps connections leased, triggers pool exhaustion | Read/close properly in streaming and callbacks |
| Creating new clients/pools per request | Zero reuse, leaks threads/sockets | Reuse clients per partner and lifecycle |
| Calling `evictAll()` on every HTTP `503` | Connection churn without fixing server overload | Separate HTTP statuses from network errors |
| Using `readTimeout` instead of idle eviction | Requests fail slower while stale sockets persist | Configure the right timeout type |
| Unconditionally retrying POST after reset | Duplicate orders/payments | Idempotency keys and reconciliation |
| Stacking retries across layers without counting attempts | Request explosions during outages | One unified policy with a total budget |
| Using OkHttp max idle as max active | Fails to cap real concurrency | Dedicated dispatcher/limits for the workload |
| Disposing pool while app still runs requests | Self-inflicted network failures | Drain and shut down by owner |
| Only mocking exceptions in unit tests | Unknown whether pool actually cleans sockets | HTTP stubs + fault injection over real transports |

## 17. Case-study exercises

**Scenario 1:** A load balancer enforces a 90-second idle timeout while the client keeps idle connections for 3 minutes. After every long quiet period, the first GET hits a reset and the next GET succeeds. What changes do you propose?

**Hint:** measure idle durations and confirm the LB actually closes TCP at 90 seconds. Test a client max idle **shorter than 90 seconds with a reasonable margin**, enable stale validation if supported by the transport, and test race cases too. GETs may retry finitely within the overall deadline; watch handshake rates to avoid over-aggressive eviction.

**Scenario 2:** A pool has max 20 connections, `leased=20`, `pending=120`, and lease waits climb to 5 seconds. Should eviction config be the first thing you change?

**Hint:** no. Those symptoms point to pool saturation or requests/responses holding connections too long. Inspect upstream latency, unclosed bodies, concurrency/rate limits, and acquisition timeouts; raise pool limits only after understanding downstream quotas.

**Scenario 3:** OkHttp is configured with `ConnectionPool(10, 45, SECONDS)`. Can at most 10 concurrent requests use connections?

**Hint:** no. `10` caps **retained idle connections** in this configuration, not concurrent running requests or total active sockets. Cap concurrency via dispatcher/application controls.

**Scenario 4:** Apache HC5 uses `validateAfterInactivity(2s)` yet occasionally still hits resets. Is the config wrong?

**Hint:** not necessarily. Validation cannot prove a socket stays alive until send/read completes; a proxy can close right after the check. Verify test conditions, reuse metrics, and safe I/O error/retry design.

**Scenario 5:** A payment POST times out after uploading the entire body, and app code wants to retry suspecting a stale socket. What should you do?

**Hint:** do not auto-retry on a hunch. The server may have already committed. Use a server-supported idempotency key or query/reconcile state. Bound retries per contract and deadline.

**Scenario 6:** A system migrates from HTTP/1.1 to HTTP/2; TCP connection count drops while concurrent requests rise. Should `maxConnections` equal total concurrent requests?

**Hint:** not necessarily. HTTP/2 multiplexes many streams per connection; stream limits and implementation dictate true concurrency. Measure utilization, queues, response latency, and upstream capacity before tuning.

**Scenario 7:** A team sees `Connection reset` and enables `Connection: close` for every request; reset rates fall while TLS CPU and p99 double. Why?

**Hint:** connection reuse was eliminated; every request opens a fresh TCP/TLS connection, adding CPU and latency. The right fix is managing idle/expired/reuse lifecycles and residual errors rather than disabling pooling unless that trade-off is intentionally accepted.

## 18. Pre-production operations checklist

### Pools and lifecycles

- [ ] Identified the real HTTP transport beneath JDK `HttpClient`, Apache HC5, OkHttp, `RestClient`, or `WebClient`.
- [ ] Reused one HTTP client/pool per partner and shut it down by its proper owner.
- [ ] Distinguished TTL, max idle, stale validation, acquisition timeout, connect/read timeouts, and overall deadline.
- [ ] Verified idle timeouts of key servers, load balancers, proxies, and NATs; left sensible buffers.
- [ ] Enabled expired/idle eviction per library capability and tested that it works on the real client.
- [ ] Avoided assuming validate-after-inactivity prevents all races and resets.
- [ ] Configured pool/per-route limits, pending acquire bounds, concurrency, and rate limits matching downstream capacity.
- [ ] Consumed or closed response bodies/streams promptly with zero leaked leased connections.
- [ ] Avoided assuming HTTP/2 is immune to staleness/`GOAWAY`; applied appropriate stream-level semantics.

### Reliability and observability

- [ ] Distinguished `Connection reset`/EOF/timeouts lacking responses from HTTP `429`/`503` responses with status codes.
- [ ] Configured retry budgets, overall deadlines, backoff, and attempt caps across all layers.
- [ ] Enforced idempotency contracts or reconciliation before retrying side-effecting POST/PATCH calls.
- [ ] Verified request bodies are truly replayable; streams/hot publishers are never blindly re-sent.
- [ ] Instrumented `leased`/`idle`/`pending`/connection acquire metrics and error classifications by route template, not raw URI.
- [ ] Benchmarked the trade-off between stale reset rate and TCP/TLS handshake cost when lowering idle timeouts.
- [ ] Added unit, integration, and fault-injection tests for expired sockets, stale reuse, LB idle closes, mid-body resets, and shutdowns.
- [ ] Prepared rollout/rollback plans for config changes; never disrupt production connections without authorization.
- [ ] Ensured telemetry never exposes tokens, cookies, private keys, customer IDs, or sensitive payloads.

**Remember:** **Evicting expired connections** stops aged connections from lingering; **idle eviction** shrinks the window during which idle sockets may be closed by the network; **stale validation** catches some broken sockets before reuse. No mechanism offers an absolute guarantee because the network can drop connections at any moment. A reliable HTTP client combines well-tuned pools and timeouts, proper response closure, observability of reuse errors, and **retries only when permitted by the business contract**.
