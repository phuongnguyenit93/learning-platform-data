# Keep-Alive, Idle Timeout, Time-to-Live, and Server-Closed Connections

## 1. Context: why does a connection that worked fine fail on the next request?

This lesson belongs to the **Connections and Pooling** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module. In service integration applications, an HTTP client must choose URIs, methods, headers, handle responses, and authenticate, while controlling **timeouts, retries, and connection lifecycle** to operate reliably amid network and upstream changes.

Suppose the Orders service uses a pooled HTTP client to call the Inventory API. The first request returns 200 quickly. Forty seconds later, the client borrows the same TCP connection to send the second request and hits `Connection reset` or `NoHttpResponseException`. The server did not necessarily crash: **the server, reverse proxy, load balancer, or firewall may have proactively closed the idle connection** while the client still kept it in the pool.

To explain this scenario, four concepts must be separated:

- **Keep-alive / persistent connection:** permits reusing a connection across multiple HTTP exchanges.
- **Idle timeout:** how long a connection remains *unused* before either side may close it.
- **Time-to-live (TTL) / max lifetime:** the maximum age of a connection, typically measured from creation, **not reset simply because the connection just served a request**.
- **Server closes connection:** the server or an intermediate hop has the right to terminate the TCP/TLS connection regardless of how long the client wishes to reuse it.

After this lesson, you will be able to distinguish these timeouts, understand pool connection states, configure Apache HttpClient 5 and Reactor Netty appropriately, recognize JDK `HttpClient` limitations, design safe retries, and test scenarios where connections close between two requests.

**Scope:** HTTP/1.1, fundamental differences in HTTP/2, Java 17+, and Spring Framework/Spring Boot compatible with Apache HttpClient 5 and Reactor Netty. Configuration API names depend on specific versions; the code below mainly illustrates common Apache HttpClient 5.x and Reactor Netty 1.x APIs.

## 2. Lifecycle of an HTTP connection

When HTTP/1.1 uses persistent connections and requests/responses have well-defined body boundaries, a single TCP connection can serve **multiple HTTP requests sequentially**. A pooled connection roughly moves through these states:

```mermaid
stateDiagram-v2
    [*] --> Connecting: Open new TCP/TLS
    Connecting --> Leased: Connect succeeds
    Leased --> Idle: Response finishes and is released
    Idle --> Leased: Borrowed for next request
    Idle --> Closed: Idle eviction / TTL / peer closed
    Leased --> Closed: I/O error / peer closed / non-reusable
    Connecting --> Closed: Connect/TLS failure
    Closed --> [*]
```

At runtime, a pool may simultaneously contain:

| State/metric | Meaning |
|---|---|
| **Leased / active** | Connection currently used by an exchange, or serving streams depending on transport. |
| **Available / idle** | Connection returned to the pool and eligible for re-allocation if still valid. |
| **Pending** | Requests waiting for an available connection or capacity to open a new one. |
| **Expired / evicted / closed** | Connection removed due to age, idleness, error, or management policy. |

When many requests target an upstream concurrently, the **connection pool** reduces new TCP/TLS handshakes, yet also becomes a resource that must be bounded. A 20-connection pool with a very slow upstream can force the 21st request to wait and hit `connection request timeout` even though the server never returned HTTP 503.

### 2.1. Keep-alive is not a permanent connection

HTTP/1.1 defaults to persistent connections when both sides can determine message boundaries and do not request closing. For HTTP/1.1 communication:

- `Connection: close` signals that the connection will not be kept for subsequent HTTP exchanges.
- `Connection: keep-alive` is normally unnecessary in HTTP/1.1; it may appear in certain legacy/compatibility configs, and is not a command forcing the server to keep sockets open forever.
- `Keep-Alive: timeout=...` is an advisory hint in some HTTP/1.x implementations; it is **not a binding guarantee** that every proxy/client/server will honor that exact value.
- When a body cannot be independently framed and relies on connection closure to signal completion, that connection cannot be reused like a response with valid `Content-Length` or chunked framing.

A connection can be closed immediately after a response even though the request succeeded. This is completely different from HTTP status 500.

### 2.2. HTTP/2 does not use the same header model

HTTP/2 typically **multiplexes multiple streams over one TCP/TLS connection**. Consequently, you cannot infer "at most 20 concurrent HTTP/2 requests" from "20 connections" the way you might with Classic HTTP/1.1. Concurrency is also bounded by max concurrent streams and transport behavior.

In HTTP/2:

- `Connection` and HTTP/1.1-style hop-by-hop headers are not used to control persistence in the same way.
- A server can send **GOAWAY** to announce it will not accept new streams on that connection. The client can open a new connection for subsequent requests.
- An HTTP/2 stream can be reset without necessarily closing the entire TCP connection.
- Servers/proxies still enforce idle timeouts, max connection age, and graceful shutdown policies.

This lesson uses Apache HttpClient 5 **Classic** as the primary HTTP/1.1 example. With `WebClient`/Reactor Netty, behavior depends on the configured HTTP version and connector. Do not copy HTTP/1.1 assumptions about socket counts or `Connection: close` directly onto HTTP/2.

### 2.3. TCP keepalive differs from HTTP keep-alive

**TCP `SO_KEEPALIVE`** is a kernel-level feature that probes long-inactive TCP connections, typically using OS-controlled intervals. It is **not**:

- an HTTP persistent connection policy;
- an HTTP connection pool TTL;
- a request/read timeout;
- a business heartbeat;
- a guarantee of fast dead-socket detection within application SLAs.

Even when TCP keepalive is enabled, default OS probe intervals can be far longer than a 1–5 second HTTP call SLO. To curb stale connection errors, rely on **HTTP client idle/max-lifetime management and properly layered timeouts**. TCP keepalive is only a supplementary signal where appropriate.

## 3. Idle timeout: who is counting idle time?

There are **multiple independent idle timeouts** along an HTTP path. For example, the path might be:

```mermaid
flowchart LR
    C[HTTP Client / Pool] --> P[Corporate proxy]
    P --> L[Load Balancer]
    L --> G[API Gateway]
    G --> S[Upstream server]
```

Each hop can enforce its own policy. A TCP connection from the client to the load balancer is **not necessarily the same connection** as the one from the load balancer to the backend; each side can have its own pool and timers.

| Timer | Controlled by | Typical start point | Result upon expiration |
|---|---|---|---|
| **Client pool max idle time** | HTTP client/connection manager | From when the connection becomes idle in the pool | Client discards the idle connection; next request uses another. |
| **Server keep-alive idle timeout** | HTTP server | From when the previous exchange completed with no new request | Server closes the idle connection, usually gracefully. |
| **Proxy/LB idle timeout** | An intermediate hop | Based on activity tracked by that hop, possibly asymmetric per direction | Closes socket or drops state; sometimes without notifying client cleanly. |
| **TCP/network idle timeout** | NAT/firewall/network infrastructure | From last observed packet per device rules | State is dropped; client socket may become half-open. |
| **Streaming/read inactivity timeout** | HTTP transport | Time without receiving data or between I/O stages | Active request can fail; **distinct** from pool idle. |

**Key distinction:** a connection slowly transferring a response body may still be **leased/active** in the pool. Pool `maxIdleTime` is not a tool to cap the duration of an active request; it normally applies while a connection is *idle* or checked prior to reuse.

### 3.1. Concrete example: server closes before client

Suppose the server has a 30-second idle timeout while the client retains idle connections up to 90 seconds:

```text
t=0s    GET /inventory returns 200, connection returns to client pool
t=30s   Server sees connection idle too long and closes it
t=40s   Client borrows old connection, expecting to reuse it
        -> May hit EOF/connection reset, or pool detects and opens a new one
```

Not every request at `t=40s` fails. If the client has already read the FIN, performed a stale connection check, or discarded the broken socket before use, it can **open a new connection and succeed**. Failures often hinge on a race condition between the server closing the socket and the client borrowing it again.

One risk-reduction strategy is setting **the client's max idle time shorter than the shortest idle timeout along the path**, with a buffer for clocks, scheduling, and jitter. For example, if upstream/proxy idle is known to be around 60 seconds, you might start evaluating 20–30 seconds on the client. That is a value **to test and measure**, not a universal rule for every environment.

### 3.2. What if the server closes after the client already sent the request?

There are two important cases:

1. **Graceful close after response:** the server sends the complete HTTP response along with `Connection: close` (for HTTP/1.1) or closes after finishing transmission. The client receives a valid result but must not reuse the connection.
2. **Close/reset mid-exchange:** the server/proxy closes while receiving the request or sending the response body. The client may see EOF, `SocketException`, `Connection reset`, `NoHttpResponseException`, or a framework-wrapped exception.

In case 2, the fact that a response started does not mean the full body was read. For uploads/POSTs, **not receiving a response does not prove the request caused no side effects**. Idempotency or reconciliation is required before retrying.

## 4. Time-to-live (TTL): absolute lifetime differs from idle

**Connection TTL** (also called `maxLifeTime` in some libraries) normally caps how long a connection can exist from the moment it was created. Each time the connection successfully serves a request, it **does not reset the TTL clock**.

Suppose a client is configured with:

- `maxIdleTime = 30s`;
- `maxLifeTime = 120s`.

| Time | State | Conclusion |
|---|---|---|
| `t=0s` | Connection created and serves first request | Age = 0. |
| `t=20s` | Request finishes, connection is released | Idle timer starts from that release. |
| `t=45s` | Borrowed again after 25s idle | Still under `maxIdle` 30s and age 45s under TTL 120s. |
| `t=50s` | Connection returned to pool | Idle timer restarts from `t=50s`; **TTL still counts from `t=0s`**. |
| `t=85s` | Connection idle for 35 seconds | Exceeded `maxIdle`; should be discarded before reuse. |
| `t=125s` | Hypothetical connection used continuously, never idle over 30s | Exceeded TTL 120s; should not be re-leased per pool lifetime policy. |

**Note:** depending on the implementation, TTL/`maxIdle` is checked on **lease/release** or by background eviction, not necessarily closing the socket at the exact 120-second mark. A connection serving a long request may continue until the exchange finishes, then be closed upon release. Never rely on TTL as a hard timer to abort an active request.

### 4.1. Why do we need TTL when idle timeout already exists?

Idle timeout only catches idle sockets. A connection receiving steady traffic and rarely sitting idle can live for a very long time. TTL helps:

- Refresh connections to reduce reliance on long-lived sockets when operational policy requires it.
- Allow newly created connections to pick up updated DNS results over time—**without guaranteeing DNS caches refresh immediately**.
- Reduce the chance clients keep hitting an old backend after infrastructure changes, alongside proper rollouts/draining.
- Bound the age of certain transport state, depending on how TLS/sessions/proxies behave.

Trade-off: too short a TTL causes connection churn, extra TCP/TLS handshakes, higher CPU/latency, and synchronized reconnects across pods. Too long a TTL can delay adaptation to endpoint changes. Measure before and after tuning rather than mechanically picking "as small as possible."

### 4.2. Server keep-alive duration differs from client TTL

Servers may also enforce **max connection age**, maximum requests per connection, or other recycling policies. A server is under no obligation to keep a TCP connection open until the client's TTL expires. Client TTL is a client-side bound; it is **not a promise** from the partner.

With HTTP/2, the server can use `GOAWAY`/graceful drain to rotate old connections, prompting the client to open new ones. With HTTP/1.1, a `Connection: close` response signals the server will not allow reuse afterward.

## 5. Stale connections, FIN, RST, and race conditions

When the server closes a connection, the client may or may not observe it immediately depending on timing:

```mermaid
sequenceDiagram
    participant C as Client pool
    participant N as TCP / network
    participant S as Server
    C->>S: GET /a
    S-->>C: 200 OK
    Note over C,S: Connection sits idle
    S-->>N: FIN (orderly close)
    N-->>C: FIN may arrive before reuse
    alt Client detects closure
        C->>C: Discard connection, create new socket
    else Race as client borrows old socket
        C->>N: GET /b on connection assumed alive
        N-->>C: EOF / RST / I/O error
    end
```

**FIN** typically indicates one side has cleanly closed its transmit direction. **RST** indicates a TCP reset, which can occur when a socket/state is no longer valid or an intermediary device resets it. In practice, **silent drops** also occur: NAT/firewalls purge mappings without sending FIN/RST to the client. The client-side socket can still appear open until the next I/O operation stalls and times out.

### 5.1. Stale validation lowers probability; it does not eliminate races

Some HTTP clients/pools support **validate after inactivity**: if a connection has been idle long enough, check whether it still appears valid before re-leasing it. This helps when servers routinely close idle sockets.

However, passing validation **does not guarantee** the server will not close immediately afterward; a race still exists between validation and sending the request. Production designs must therefore combine:

1. Client max idle aligned with servers/proxies.
2. Validate-after-inactivity where supported by the transport.
3. Appropriate TTL/eviction and shutdown management.
4. Connect/read/deadline timeouts.
5. Bounded retries **only for safe requests**, with idempotency for side-effecting operations.

Do not label every connection reset a "load balancer bug" without first separating normal server closes, stale reuse, TLS, DNS, and pool contention.

### 5.2. Server graceful shutdown must coordinate with the client

When a backend instance prepares to shut down:

- Stop accepting new requests via readiness/discovery or drain policies.
- Give in-flight requests time to finish within the shutdown budget.
- Signal no connection reuse where supported by the protocol (for example, `Connection: close` for HTTP/1.1, `GOAWAY` for HTTP/2).
- Close sockets appropriately; do not hold connections indefinitely merely because clients keep them open.
- Clients observe the closure and open/use other connections for subsequent requests.

This is a **two-sided** responsibility: well-tuned client pools cannot compensate for missing graceful draining on servers, ingresses, or service registries.

## 6. Timeouts that look similar yet protect different stages

| Type | When does it start? | Effect when expired | What not to use it for |
|---|---|---|---|
| Connection acquire / pool lease timeout | Request waiting to borrow a connection | Call fails because no connection was leased in time | Does not measure server read timeout. |
| Connect timeout | Opening a new connection | Fails when connection is not established within limit | Does not cover all DNS, TLS, body, and retries across all transports. |
| Response/read timeout | Waiting for response or I/O per library semantics | Active request may fail | Does not guarantee an overall deadline across all chunks/attempts. |
| **Pool maxIdleTime** | Connection becomes idle in pool | Idle connection discarded/not reused | Does not abort an active HTTP request already using a connection. |
| **Connection TTL/maxLifeTime** | Connection created | Aged connection discarded per pool policy | Not `readTimeout` or a business deadline. |
| Server/proxy idle timeout | Server/proxy hop observes no activity | Closes socket/mapping | Client cannot control this solely via request timeouts. |
| Business deadline | Start of an operation | Halts entire operation if not completed in time | Does not exist automatically from setting three client timeouts. |

**Example:** A request spending 1 second waiting on the pool, 1 second on connect/TLS, 2 seconds on response, and retrying twice can exceed 8 seconds even though `readTimeout` is 3 seconds per stage. If the overall SLA is 4 seconds, the business layer must enforce a 4-second deadline spanning queuing, backoff, and body handling.

**Do not confuse network `idleTimeout` with body transfer speed:** a server can trickle small chunks steadily to keep a connection active for a very long time. Pool idle timeout will not catch this slow-response pattern. You need response timeouts and end-to-end deadlines.

## 7. Configuring Apache HttpClient 5 Classic with idle eviction and TTL

This is a practical choice when Spring `RestClient` or `RestTemplate` uses **`HttpComponentsClientHttpRequestFactory`**. Apache HttpClient 5 Classic provides explicit settings for pooling, connection lifetime, validate-after-inactivity, and eviction.

Example for Spring Boot 3.x, Java 17+, and a compatible Apache HttpClient 5.x version:

```java
import org.apache.hc.client5.http.config.ConnectionConfig;
import org.apache.hc.client5.http.config.RequestConfig;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManagerBuilder;
import org.apache.hc.core5.util.TimeValue;
import org.apache.hc.core5.util.Timeout;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.HttpComponentsClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

@Configuration(proxyBeanMethods = false)
public class InventoryHttpClientConfiguration {

    @Bean(destroyMethod = "close")
    CloseableHttpClient inventoryApacheClient() {
        ConnectionConfig connectionConfig = ConnectionConfig.custom()
                .setConnectTimeout(Timeout.ofSeconds(2))
                .setTimeToLive(TimeValue.ofMinutes(5))
                .setValidateAfterInactivity(TimeValue.ofSeconds(2))
                .build();

        var pool = PoolingHttpClientConnectionManagerBuilder.create()
                .setMaxConnTotal(80)
                .setMaxConnPerRoute(20)
                .setDefaultConnectionConfig(connectionConfig)
                .build();

        RequestConfig requestConfig = RequestConfig.custom()
                .setConnectionRequestTimeout(Timeout.ofSeconds(1))
                .setResponseTimeout(Timeout.ofSeconds(5))
                .build();

        return HttpClients.custom()
                .setConnectionManager(pool)
                .setDefaultRequestConfig(requestConfig)
                .evictExpiredConnections()
                .evictIdleConnections(TimeValue.ofSeconds(25))
                .disableAutomaticRetries()
                .disableRedirectHandling()
                .build();
    }

    @Bean
    RestClient inventoryRestClient(
            RestClient.Builder bootBuilder,
            CloseableHttpClient inventoryApacheClient) {

        var factory = new HttpComponentsClientHttpRequestFactory(
                inventoryApacheClient);

        return bootBuilder
                .baseUrl("https://inventory.example.com")
                .requestFactory(factory)
                .build();
    }
}
```

**Line-by-line highlights:**

- `setTimeToLive(5m)` in `ConnectionConfig` caps connection age per Apache policy; continuous use does not rejuvenate old connections.
- `setValidateAfterInactivity(2s)` tells the pool to check a connection after an inactive gap before reusing it, depending on implementation/version.
- `evictExpiredConnections()` and `evictIdleConnections(25s)` enable cleanup of expired or overly idle connections; for a non-shared connection manager, the Apache builder may manage an eviction worker tied to the client lifecycle. **Close the client** to release workers/sockets.
- `setConnectionRequestTimeout(1s)` limits waiting for a connection from the pool; it does not mean the server was slow for 1 second.
- `setConnectTimeout(2s)` covers opening new connections; `setResponseTimeout(5s)` covers responses/I/O per Apache semantics.
- `setMaxConnTotal(80)` and `setMaxConnPerRoute(20)` bound connection counts; **they do not replace application-layer concurrency limits**.
- `disableAutomaticRetries()` delegates retry responsibility to a single business layer. If internal retries are kept enabled, count all physical attempts to avoid multiplying retries with Spring Retry/Resilience4j.
- `disableRedirectHandling()` tightly controls credential handling when responses redirect to another host.

**Version warning:** `ConnectionConfig` and `PoolingHttpClientConnectionManagerBuilder` belong to Apache HttpClient 5. TLS and eviction API names/capabilities can vary across 5.x releases. Verify your pinned dependency versions; never confuse them with Apache HttpClient 4.x's `org.apache.http.*` packages.

### 7.1. Idle eviction does not promise closing sockets at exactly second 25

Eviction runs periodically or at checkpoints and only when a connection is genuinely idle. Therefore:

- A connection idle for 26 seconds **may** have been evicted or discarded on borrow, but never assert millisecond-exact socket close timing.
- A request actively streaming data for 30 seconds should not be considered pool-idle just because `idle eviction = 25s`.
- If the connection manager is marked *shared* across multiple Apache clients, ownership for closing the manager and running eviction must be configured explicitly so two clients do not implicitly claim ownership.
- Figures like 25 seconds / 5 minutes are illustrative only: compare against server keep-alive timeouts, proxies/LBs, and reuse goals.

### 7.2. Do not use the pool to mask unclosed responses

With HTTP/1.1, pooling only reuses well when response bodies are **consumed or closed** per contract. If code holds an `InputStream` without reading/closing it, the connection can remain leased until resources run out.

When using standard Spring `RestClient`/`RestTemplate`, Spring handles responses via its pipeline. With streaming responses or low-level APIs, ensure streams are closed and temp files cleaned up on HTTP 404, timeouts, cancellations, and disk write errors—never rely on idle eviction to cure response leaks.

## 8. Configuring Reactor Netty for Spring WebClient

Spring `WebClient` uses `ClientHttpConnector`, **not** Classic `HttpComponentsClientHttpRequestFactory`. With Reactor Netty, `ConnectionProvider` provides dedicated settings for **maxIdleTime** and **maxLifeTime**.

```java
import java.time.Duration;
import io.netty.channel.ChannelOption;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.http.client.HttpClient;
import reactor.netty.resources.ConnectionProvider;

@Configuration(proxyBeanMethods = false)
public class InventoryWebClientConfiguration {

    @Bean(destroyMethod = "dispose")
    ConnectionProvider inventoryConnectionProvider() {
        return ConnectionProvider.builder("inventory-pool")
                .maxConnections(40)
                .pendingAcquireTimeout(Duration.ofSeconds(1))
                .maxIdleTime(Duration.ofSeconds(25))
                .maxLifeTime(Duration.ofMinutes(5))
                .evictInBackground(Duration.ofSeconds(15))
                .build();
    }

    @Bean
    WebClient inventoryWebClient(
            WebClient.Builder bootBuilder,
            ConnectionProvider inventoryConnectionProvider) {

        HttpClient nettyClient = HttpClient
                .create(inventoryConnectionProvider)
                .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 2000)
                .responseTimeout(Duration.ofSeconds(5));

        return bootBuilder
                .baseUrl("https://inventory.example.com")
                .clientConnector(
                        new ReactorClientHttpConnector(nettyClient))
                .build();
    }
}
```

| Reactor Netty setting | Role |
|---|---|
| `maxConnections(40)` | Caps pool connections per provider policy; does not implicitly cap total waiting publishers. |
| `pendingAcquireTimeout(1s)` | Caps how long requests wait to acquire a connection when the pool is busy. |
| `maxIdleTime(25s)` | Caps how long a connection sits idle before becoming ineligible for reuse. |
| `maxLifeTime(5m)` | Caps connection age from creation, even if reused frequently. |
| `evictInBackground(15s)` | Schedules periodic pool scans to evict connections eligible for removal. |
| `CONNECT_TIMEOUT_MILLIS` | TCP connect timeout for new connections. |
| `responseTimeout(5s)` | Response/I/O timeout per Reactor Netty; not an overall deadline across retries. |

**Do not equate `maxIdleTime` with the maximum duration of a `Flux`:** an active stream can emit data continuously; capping total download time requires business `timeout`/deadlines and body/resource management. If a downstream cancels the publisher, the connector attempts to release the exchange; the socket may be reused, closed, or the stream reset depending on timing and protocol.

**Boot integration:** use the Boot-provided builder to preserve compatible customizers and observations. However, setting `clientConnector(...)` explicitly can override the default connector, so verify TLS, proxies, mTLS, metrics, and managed resource usage. Application-created providers must have explicit shutdown lifecycles.

### 8.1. HTTP/2 requires understanding stream-level limits

If the connector negotiates HTTP/2, one connection can serve multiple streams. `maxConnections` alone does not describe total concurrent requests. Meanwhile, the server may send `GOAWAY` or reset streams per policy. When sizing, measure active streams, actual connections, pending requests, and throughput—not just socket counts as in HTTP/1.1.

## 9. JDK HttpClient: reuse the client, but do not assume every pool knob exists

`java.net.http.HttpClient` performs internal connection reuse. However, in **JDK 11** the public API provides a client-level connect timeout and per-request timeout; **there is no direct standard public builder equivalent to Apache's `setValidateAfterInactivity`, TTL, idle eviction, or Reactor Netty's `maxIdleTime`**.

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

**There are no** standard builder methods `maxIdleConnections(...)` or `evictStaleConnections(...)` on JDK `HttpClient` like in OkHttp or Apache HC5. Some JDK releases expose **implementation-specific** system properties related to keep-alive, whose scope and applicability must be checked in that version's documentation; avoid turning them into portable code contracts or "per-partner" tuning when they actually affect the entire JVM process.

In newer JDK releases, `HttpClient` lifecycle management has evolved beyond JDK 11; do not copy `close()`/`shutdown()` snippets from newer releases into projects targeting JDK 11 where those methods do not exist.

When explicit eviction/stale validation controls are required, choose a transport exposing appropriate pooling APIs rather than manipulating JDK internals via reflection. **Regardless of library choice**, already-sent requests can still hit sudden resets; proper error handling and safe retries remain essential.

### 9.1. JDK timeouts and lifecycle timeouts

`connectTimeout` does not replace response timeout, does not cap application retry attempts, and may not apply when a request reuses an existing connection. `HttpRequest.Builder.timeout` bounds the request per JDK semantics; when a streaming body is returned for continued reading, you must still separately manage consuming the stream, closing resources, and enforcing end-to-end deadlines.

An `IOException` due to connection reset is not HTTP 503. With `send()`, `InterruptedException` is a cancellation control signal for the calling thread: propagate it if the API permits, or restore the interrupt flag via `Thread.currentThread().interrupt()` when translating exceptions; never retry a request after receiving an interrupt signal.

## 10. Servers, proxies, and load balancers closing connections: who decides?

Consider a deployment topology:

```text
Service A --(pool A->LB)--> Load Balancer --(pool LB->B)--> Service B
```

A single request can involve **two independent TCP connections**. If B closes an idle connection to the LB, client A may not see its own socket close right away. If the LB closes A's side of the connection, A may observe EOF/RST on the next reuse attempt.

Common operational settings on upstreams/proxies include:

- **HTTP server keep-alive timeout**: how long the server keeps a connection idle after a response.
- **Upstream keepalive/connection pooling**: how long a proxy keeps backend sockets open.
- **Listener/connection idle timeout** on the load balancer.
- **Maximum connection age / maximum requests per connection**, if supported.
- **Read/write timeout** while an exchange is active.
- **Graceful shutdown/drain timeout** when an instance is removed from service.

Property names in Tomcat, Jetty, Netty, Nginx, Envoy, and cloud LBs are not strictly equivalent. For example, `keepalive_timeout` in a reverse proxy may govern the **client-facing side**, while the upstream pool uses a separate setting. Identify the **exact hop and connection direction** before comparing values.

### 10.1. Choosing max idle from the shortest hop

Suppose you know:

- Client-facing load balancer idle timeout: 60 seconds.
- Downstream API gateway idle timeout: 45 seconds.
- Server B idle timeout: 30 seconds.

**Do not automatically pick 30 seconds for pool A** if A connects directly to the LB and the LB terminates TCP connections separately. Instead, determine **which connection path pool A actually holds** and which hops can close that specific socket. B's 30-second timeout primarily affects the LB→B pool if TCP is terminated independently on each side.

Even so, an LB may close a client-facing connection due to upstream state or its own policies; the reliable approach is to **verify** using packet captures, metrics, and environment tests rather than guessing from conceptual diagrams.

### 10.2. DNS and load balancing for long-lived connections

An HTTP client may resolve DNS when opening a connection. When a DNS record changes, **existing connections still route to the old socket/destination**; only new connections resolve again according to policy. Pool TTL can encourage opening fresh connections, yet JVM/OS DNS caches and load balancers still maintain independent timers.

If backend rollouts rely on DNS updates, combine graceful draining, reasonable connection lifetimes, DNS caching, and readiness/health checks. Do not slash pool TTL to 1 second expecting every request to jump immediately to the new IP.

## 11. Retrying when the server closes a connection: safe vs. unsafe

### 11.1. GETs can be retried, within bounds

For read-only GETs (having no side effects per contract), if a stale connection resets **before receiving a response**, retrying once on a fresh connection is often viable. Even then, ensure:

1. Retry only whitelisted failures (certain connection resets/EOF/timeouts, HTTP 429/503 per policy)—**never retry every `Exception`**.
2. Cap attempts and overall deadline; apply backoff/jitter where appropriate.
3. Never retry after cancellation or interruption.
4. Record reason/attempt metrics and actual HTTP request counts.
5. Never use retries to mask a misconfigured idle timeout causing failures on most requests after idle gaps.

**Note:** HTTP libraries may perform **internal** retries when they deem a request replayable. Never enable multiple stacked retry layers without knowing total possible attempts.

### 11.2. Side-effecting POST/PUT cannot be inferred from socket closure

Example:

```mermaid
sequenceDiagram
    participant C as Payment client
    participant S as Payment server
    C->>S: POST /payments
    S->>S: Commit transaction
    S--xC: Socket closes before client receives response
    Note over C: Unknown whether POST succeeded
    C->>S: Retry without idempotency key
    S->>S: May create a second transaction
```

If the upstream committed while the client only saw `Connection reset`, a retry can create duplicates. You need a **server-supported idempotency key**, durable request state, or a status lookup/reconciliation mechanism. Simply "switching to a new connection" or "hitting a different server instance" does not magically make a POST safe.

`PUT` is defined as idempotent at the HTTP semantics level, yet still depends on server implementation and whether the request body is replayable. A one-shot `InputStream` upload may not be retryable after failure even for `PUT`. Verify API contracts and body replayability before deciding.

### 11.3. When the response body breaks mid-read

A `200 OK` whose headers arrived before the socket closed mid-body cannot be treated as a complete result. For large JSON/CSV/files:

- Detect truncated data via HTTP framing/decoders, checksums, or validation.
- Never publish a `.part` file as a finished artifact.
- Close streams and clean up temp files on error/cancellation.
- If download resume is supported, use `Range`/`ETag`/`If-Range` strictly per contract rather than stitching chunks across different resource versions.

When using Spring `RestTemplate.execute` or JDK `BodyHandlers.ofInputStream()`, remember failures can occur **inside the body-reading loop**, not only during the initial send.

## 12. Observability: distinguishing a healthy pool, stale races, and slow upstreams

Useful metrics:

| Metric/trace | Interpretation |
|---|---|
| Pool leased, idle/available, pending | Distinguish connection reuse from pool-wait congestion. |
| Total connections created/closed/evicted (if available) | Detect churn when TTL/idle is set too low. |
| Connection reuse rate / TCP/TLS handshake rate | Measure keep-alive value vs. new connection cost. |
| Connection request timeout | Requests unable to lease a connection in time; distinct from response timeout. |
| Connect, TLS, read/response timeouts | Pinpoint the failing stage. |
| Connection reset, EOF, stale reuse, retry attempts | Detect races between client reuse and server/proxy closes. |
| Idle duration before failed reuse | Hints at a deterministic upstream idle threshold. |
| Request latency p50/p95/p99 and throughput | Measure the effect of pool sizing, new connections, and retries. |
| HTTP status, method, endpoint template, upstream | Separate real server HTTP 503s from transport errors. |
| Unclosed files/streams and unfinished downloads | Detect response leaks causing `leased` to creep upward. |

**How to read common patterns:**

- **High leased + high pending:** pool saturation or requests holding responses too long; check upstream latency and stream leaks.
- **Very high handshake rate + rising latency:** `maxIdle`/TTL too short or server closing sockets too aggressively.
- **Resets occurring primarily after 60–65 seconds of zero traffic:** suspect an upstream/LB idle timeout around that mark; confirm via tests and metrics.
- **Resets occurring mid-body transfer:** not merely an idle policy; inspect upstream crashes, gateways, network issues, load shedding, and shutdowns.
- **HTTP 503 rising alongside pool pending:** two independent causes may be present; do not collapse them into one error type.

Only attach low-cardinality labels such as upstream, HTTP method, route template, and outcome. Never use raw request IDs, URLs containing tokens, sensitive file paths, or ever-changing `IP:port` pairs as unbounded metric labels. Specific instances belong in traces/logs governed by proper access and retention policies.

## 13. Local testing: server proactively closing connections after responses

An easy-to-reproduce **graceful connection close** example using JDK `HttpServer`. The server returns 200 with `Connection: close` (HTTP/1.1), while the client executes two GETs using the same `HttpClient`.

```java
import com.sun.net.httpserver.HttpServer;

import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.concurrent.atomic.AtomicInteger;

public final class ServerCloseDemo {

    public static void main(String[] args) throws Exception {
        AtomicInteger count = new AtomicInteger();

        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);

        server.createContext("/ping", exchange -> {
            byte[] body = ("call-" + count.incrementAndGet())
                    .getBytes(StandardCharsets.UTF_8);
            exchange.getResponseHeaders().set("Content-Type", "text/plain");
            exchange.getResponseHeaders().set("Connection", "close");
            try {
                exchange.sendResponseHeaders(200, body.length);
                try (var out = exchange.getResponseBody()) {
                    out.write(body);
                }
            } finally {
                exchange.close();
            }
        });

        server.start();

        try {
            URI uri = URI.create("http://127.0.0.1:"
                    + server.getAddress().getPort() + "/ping");

            HttpClient client = HttpClient.newBuilder()
                    .version(HttpClient.Version.HTTP_1_1)
                    .connectTimeout(Duration.ofSeconds(2))
                    .build();

            for (int i = 1; i <= 2; i++) {
                HttpRequest req = HttpRequest.newBuilder(uri)
                        .timeout(Duration.ofSeconds(3))
                        .GET()
                        .build();
                HttpResponse<String> response = client.send(
                        req, HttpResponse.BodyHandlers.ofString());

                if (response.statusCode() != 200
                        || !response.body().equals("call-" + i)) {
                    throw new AssertionError("Unexpected response");
                }
            }
            System.out.println("PASS: two successful calls");
        } finally {
            server.stop(0);
        }
    }
}
```

What this test demonstrates:

- The server can complete a response and request **no connection reuse**.
- Both requests still succeed because the HTTP client opens a new connection when needed.
- **Do not assert that the client reused the same socket**: the server instructed closure, and the JDK/HTTP transport opens a new socket as needed.
- `Connection: close` is an **HTTP/1.1** example; do not use this pattern to test HTTP/2.

This program uses the JDK's `jdk.httpserver` module; modularized Java applications must declare the appropriate module requirement. This tests **graceful close**, not yet a **silent idle timeout/stale connection race**.

### 13.1. Testing stale idle connections requires a socket-controlling server/proxy

For failures that only occur when a socket closes after an idle period, tests should use MockWebServer, WireMock with fault injection, a testing proxy such as Toxiproxy, or a local TCP server capable of closing sockets abruptly. Design:

1. Create an explicitly configured client/pool, send the first GET to open and release a connection.
2. Have the test server/proxy proactively close the idle connection (graceful FIN or forced reset) while the client may still hold the socket idle.
3. Send the second GET **after a predetermined idle gap**.
4. Record new TCP connection counts, response success/failure, exceptions/causes, and actual received attempts.
5. Repeat with client `maxIdle` shorter than the server's close threshold; compare stale reuse rates and handshake rates.
6. Attempt closing the socket **right as** the client re-borrows it: verify idempotent retry policy rather than demanding identical outcomes from a race condition.

**Do not use a `Thread.sleep(...)` and claim `Connection reset` is guaranteed.** The client may observe the FIN and discard the connection prior to reuse, or the HTTP library may perform built-in recovery for GETs. For deterministic tests, use precise socket/proxy fault injection and inspect both final outcomes and requests actually received by the upstream.

### 13.2. Essential production test matrix

| Scenario | Expectation to prove |
|---|---|
| Send 100 sequential GETs to the same host | Connection reuse occurs when permitted; handshake rate drops. |
| Server sends `Connection: close` after 200 response | Request succeeds while socket is not retained for reuse. |
| Server closes idle connection before client | Client detects/stale-checks or handles error per policy; no infinite retries. |
| NAT/proxy silent drop | Request fails or times out within bounds; correct failing stage observed. |
| Client `maxIdle` lower than upstream idle | Stale reuse error rate drops, trading off higher connection churn. |
| Short TTL under continuous requests | Connections rotate per lifetime policy instead of becoming eternal sockets. |
| HTTP/2 `GOAWAY` or stream reset | Client handles connection/stream per connector; does not confuse with HTTP/1.1 headers. |
| Response file truncated mid-body | Partial file is never published; temp deleted and error preserved. |
| POST committed yet response lost | No duplicate execution without idempotency. |
| Per-route pool too small for concurrency | Pending/lease timeouts recorded, not confused with HTTP 503. |
| Server graceful shutdown/rolling deployment | Active requests have a chance to finish; new requests avoid draining nodes. |
| Misconfigured TLS certificate/proxy | Never disable TLS verification just to pass tests; report clear transport errors. |
| Application shutdown while requests remain | Pools, eviction workers, and connections released cleanly. |

## 14. Choosing initial parameters and trade-offs

A system typically balances three goals: **effective reuse**, **few stale connections**, and **not holding resources too long**.

Suppose operational measurements show the load balancer closes client-facing connections after roughly 60 seconds idle, and the application sends bursty short requests:

| Pilot parameter | Illustrative value | Why it is only a starting point |
|---|---|---|
| Client max idle | 20–30 seconds | Shorter than the measured 60s idle with a buffer; trades off more handshakes. |
| Client TTL | 2–5 minutes | Refreshes connections periodically; never set blindly below real needs. |
| Validate after inactivity (if supported) | 1–5 seconds | Reduces stale socket reuse; verify overhead and effectiveness. |
| Max connections per route | Based on actual concurrency/SLO | Too small causes pending; too large pushes load onto upstream. |
| Connect/response timeout | Based on upstream latency distribution | Never use one blanket value for every endpoint/download. |
| Overall operation deadline | Based on business SLO | Must deduct pool wait, handshakes, body, and retries. |

**Do not apply these numbers without measuring:** server/proxy idle timers may be lower, higher, or non-fixed. Request traffic, HTTP/2 multiplexing, proxy termination, replica counts, and TLS handshake costs all shift the optimum.

One practical sizing rule: if throughput is 100 requests/second and average latency of an HTTP/1.1 call is around 200 ms, average busy concurrent connections may approximate `100 × 0.2 = 20` via the throughput-latency-concurrency relationship. However, p99, bursts, route counts, body-reading time, and retries raise peak demand higher. Never use that average formula as your final pool config without load testing.

## 15. Hands-on exercise

**Context:** A Payment Gateway service calls Inventory using Spring `RestClient` + Apache HttpClient 5. Traffic traverses a cloud load balancer; network inspection shows the LB typically closes idle connections after roughly 45 seconds. The application handles:

- 50 GETs/second at peak, with quiet gaps between bursts.
- Occasional HTTP 503s when the upstream is overloaded.
- Side-effecting POSTs creating reservations.
- A 3-second business deadline for GETs; export file requests have a different deadline.

Complete the following:

1. Explain why the first request after an idle gap can fail even though the prior request succeeded, and distinguish FIN, RST, and silent drop.
2. Configure an Apache pool with `maxConnTotal`, `maxConnPerRoute`, TTL, idle eviction, validate-after-inactivity, connection request timeout, connect timeout, and response timeout. Never create a new client per request.
3. Choose a client `maxIdle` for testing **shorter** than the LB's idle timeout, then load test to measure handshake rate, p95/p99, resets/EOF, and idle connection counts; tune from data.
4. Write network tests with HTTP/1.1 `Connection: close`, followed by a fault-injection server/proxy proactively resetting idle connections without relying on vague timing.
5. Classify HTTP 503, no-response, connection reset, pool lease timeout, and TLS handshake failure. Log correlation IDs without logging `Authorization` or PII bodies.
6. Implement a GET retry policy bounded by the 3-second deadline and backoff; never retry POSTs lacking an upstream-supported idempotency key.
7. Test shutting down a server during a rolling deployment; ensure in-flight responses are handled properly and closed connections are purged from the pool.
8. Verify zero leaked response streams/temp files during large downloads or server resets mid-body.
9. Compare Apache Classic against `WebClient`/Reactor Netty and JDK `HttpClient`: how do public idle/TTL APIs differ? When should you avoid relying on internal pool knobs?

**Acceptance criteria:** idle and TTL are clearly distinguished; connections may be closed by servers/proxies before the client expects; TTL is never used as a request timeout; connection leaks are detected; retries occur only when safe and bounded; test metrics prove pool adjustments improve operations without excessive connection churn.

## 16. Common mistakes

- **"HTTP/1.1 requires sending `Connection: keep-alive` to reuse."** False: persistent connections are normal HTTP/1.1 behavior when conditions hold; the header does not guarantee sockets stay open forever.
- **"Enabling TCP `SO_KEEPALIVE` eliminates idle timeout errors."** False: TCP keepalive and HTTP pool idle/TTL belong to different layers.
- **"Client TTL is 5 minutes, so the server must keep the socket 5 minutes."** False: servers/proxies have the right to close sooner.
- **"Idle eviction of 30 seconds will kill a 60-second file download."** False: leased/active is not pool-idle.
- **"Validation succeeded, so the connection definitely won't reset."** False: races still exist between validation, the request, and server closure.
- **"No HTTP response means the request never reached the server."** False, especially for committed POSTs.
- **"Retrying every connection reset is safe."** False: you must consider idempotency, whether the request body is replayable, and deadlines/cancellations.
- **"If the pool is too small, just raise `maxConnections` endlessly."** False: that can overload the upstream and explode socket counts.
- **"Add `Connection: close` in HTTP/2 to avoid stale sockets."** False: HTTP/2 does not use that header the HTTP/1.1 way.
- **"Leaving response streams open doesn't affect the pool."** False: connections can stay leased and cause resource exhaustion.
- **"Changing DNS immediately sends existing connections to the new IP."** False: open sockets remain bound to their connected endpoint.
- **"Testing only with Spring mocks is enough."** False: mock transports create no TCP sockets and cannot prove reuse, FIN/RST, TLS, or idle eviction.

## 17. Summary and self-check questions

- **HTTP keep-alive** enables connection reuse and reduces TCP/TLS handshakes, but does not force servers to hold sockets indefinitely.
- **Pool idle timeout** measures how long a connection sits idle; **TTL/`maxLifeTime`** measures connection age from creation. Neither replaces **read timeouts** or **business deadlines**.
- **Servers/proxies/LBs can close connections before the client.** FIN, RST, silent drops, and reuse races can produce I/O errors even when earlier requests succeeded.
- **Apache HttpClient 5** and **Reactor Netty** expose public pool idle/TTL/eviction settings; JDK `HttpClient` has a different public API and should not be assumed equivalent.
- Reliability does not come from a single timer: it requires pool sizing, proper response lifecycles, timeouts, safe retries, idempotency, and real-socket testing.

**Self-check questions:** If server idle is 30s and client `maxIdle` is 90s, is the second request at 40s guaranteed to fail? Why does a 2-minute TTL behave differently from a 30s idle timeout under continuous requests? Why can a pool with very short idle eviction degrade p95 latency? How does HTTP/2 `GOAWAY` differ from HTTP/1.1 `Connection: close`? If a POST finishes sending and the connection resets before a response arrives, why must you reconcile or use idempotency instead of retrying immediately?
