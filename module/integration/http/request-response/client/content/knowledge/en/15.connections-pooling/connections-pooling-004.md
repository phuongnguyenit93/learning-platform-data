# Distinguishing Active/Leased, Idle/Available, and Pending Connections

When a Java application makes HTTP calls to external services, the connection pool may report `leased=20`, `available=0`, `pending=35`. These three numbers are not merely technical trivia: they explain why requests have not been sent yet, why the client timed out waiting, and whether enlarging the pool will actually resolve the incident.

This lesson belongs to the **Connections and Pooling** chapter of the `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT` module. The goal is to design reliable HTTP clients covering URIs, headers, responses, and authentication through timeouts, retries, and connection management. We practice with **Apache HttpClient 5 classic**, **Spring RestClient**, **Spring WebClient/Reactor Netty**, and **JDK HttpClient on Java 21**, while examining observability, sizing, security, and abnormal network testing.

**Core takeaway:** `leased` and `available/idle` typically count **connections**, whereas `pending` typically counts **requests waiting to be granted a connection**. Never add all three together as "total open sockets."

## 1. Why does an HTTP client need a connection pool?

A new HTTPS connection may require DNS resolution, TCP setup, TLS handshake, and multiple round trips before an HTTP request can be sent. Opening a new connection for every call makes the application pay network and TLS overhead repeatedly; keeping too many connections open for too long wastes sockets, file descriptors, and memory.

A connection pool helps:

- **Reuse** still-valid connections after an HTTP exchange finishes.
- **Limit capacity** across the total pool and per route/upstream.
- **Queue waiting requests** when all permitted connections are busy.
- **Manage lifecycle**: idle connections, TTL, stale connections, closing, and shutdown.
- **Measure load pressure** placed by the application on external services.

However, a pool can also allow a slow downstream to impact other requests. When an upstream takes 800 ms instead of 100 ms to respond, the same request rate demands more concurrent connections. If capacity does not increase, `pending` grows; if capacity is raised excessively, the downstream may become overloaded.

### Where does the pool live?

| HTTP client/Framework | Pool/transport | How to observe |
|---|---|---|
| Apache HttpClient 5 classic | `PoolingHttpClientConnectionManager` | `PoolStats` with `leased`, `available`, `pending`, `max` |
| Spring RestClient/RestTemplate | `ClientHttpRequestFactory` and underlying client | Depends on Apache HC5, JDK, or chosen transport |
| Spring WebClient | `ClientHttpConnector` | If using Reactor Netty, observe `ConnectionProvider` metrics |
| JDK `java.net.http.HttpClient` (Java 21) | Internal JDK connection reuse mechanism | No public `getTotalStats()` like Apache HC5 |
| Spring Cloud OpenFeign | HTTP transport configured for Feign | Depends on Apache/OkHttp/transport, not interceptors |

A singleton `RestClient` does not mean it uses only one connection, and two `WebClient` beans do not guarantee two independent pools: they may share a connection provider.

## 2. Three fundamental states

### 2.1. Leased / active: connections currently allocated to work

When a client needs to send a request, the connection manager grants an eligible connection. In the classic HTTP/1.1 pool model, an allocated connection generally remains in the **leased** state until the exchange finishes and is released.

```text
leased = 12
  → roughly 12 connections are currently held to serve I/O
  → not yet ready to be re-leased to waiting requests
```

A leased connection may be:

1. Sending request headers or body.
2. Waiting for the upstream to process.
3. Receiving response headers/body.
4. Holding a response stream that the caller has not finished reading or closed.

`Leased` does not imply the socket is continuously transmitting data. A connection can stay leased with nearly zero network traffic for seconds because the server has not responded yet, the client is processing slowly, or the stream was left unclosed.

**High `leased` is not necessarily an error.** Under valid load, most connections may legitimately be busy. Look alongside connection hold times, `pending` count, p95/p99 latency, and error rates.

### 2.2. Available / idle: idle connections in the pool

Once the response has been consumed/closed and the connection remains reusable, the manager can transition the connection to the **available** or **idle** state.

```text
available = 5
  → 5 connections are sitting idle in the pool
  → a subsequent request can reuse one instead of creating new TCP/TLS
```

An idle connection is not guaranteed to stay alive forever. Load balancers, NATs, firewalls, or servers may close idle sockets; pools should apply TTL, max idle time, stale validation, or appropriate reconnect policies.

Do not confuse:

- **Idle in pool:** connection eligible for reuse.
- **Leased with no data flowing:** connection still actively held.
- **TCP TIME_WAIT:** OS-level socket state after closing; not pool `available`.
- **Closed socket:** no longer an available connection.

Zero idle during high traffic can be normal. High idle during zero traffic is not necessarily wrong, though holding sockets too long consumes resources.

### 2.3. Pending: requests waiting to be granted a connection

`Pending` is typically the number of **connection lease requests** waiting in a queue when the pool cannot immediately allocate an eligible resource.

```text
max per route = 20
leased        = 20
available     =  0
pending       = 35

→ all 20 connections are occupied
→ 35 requests are waiting for a connection lease
→ DOES NOT mean 55 TCP connections have been opened
```

A pending request may not have sent a single HTTP byte downstream. If it waits past the acquisition timeout, the request can terminate **before reaching the connect or HTTP send stage**.

Pending typically rises when:

- Request arrival rate exceeds completion rate.
- The upstream processes slowly, holding connections longer.
- Total/per-route max connections is too low for actual traffic.
- Streams or responses remain unclosed, preventing connections from returning.
- Retries occur aggressively, adding requests competing for the pool.
- A large file download endpoint occupies connections while short requests wait.

**Pending does not count sockets.** It represents queue demand and can exceed `maxConnections` if the application leaves the queue unbounded.

## 3. Lifecycle: from acquire to release

```mermaid
flowchart TD
    A["Request needs connection"] --> B{"Suitable idle connection?"}
    B -->|"Yes"| C["Lease existing connection"]
    B -->|"No"| D{"Pool capacity left?"}
    D -->|"Yes"| E["Create new connection"]
    D -->|"No"| F["Pending acquire / wait for grant"]
    F -->|"Connection returned"| C
    F -->|"Timeout expired / cancelled"| G["Acquisition failure"]
    E -->|"Connect succeeds"| H["Leased / active"]
    E -->|"Connect fails"| I["Connect/transport error"]
    C --> H
    H --> J["Send request, receive response"]
    J -->|"Complete, still reusable"| K["Release → available/idle"]
    J -->|"Error/expired/non-reusable"| L["Close/discard"]
    K -->|"Idle TTL/eviction"| L
    K --> B
```

Three critical operations are:

- **Acquire:** the request asks the manager for permission to use a connection.
- **Connect:** actually opening a new connection when no reusable connection is available.
- **Release:** returning an eligible connection to the pool after the response finishes.

Acquire timeout differs from connect timeout: a request can wait in the pool and fail before a new TCP connection is ever created. Connect timeout also differs from response timeout: opening TCP successfully does not guarantee the server replies quickly.

## 4. Total pool vs. per-route pool

Apache HttpClient 5 commonly configures two limits:

- `maxConnTotal`: overall maximum connections for the manager.
- `maxConnPerRoute`: maximum connections dedicated to a single route.

A route is not just a hostname; it can also depend on scheme, proxy, and network path. Example:

| Scope | Max | Leased | Available | Pending |
|---|---:|---:|---:|---:|
| Total connection manager | 80 | 54 | 11 | 25 |
| Inventory route | 20 | 20 | 0 | 25 |
| Pricing route | 20 | 10 | 6 | 0 |
| Payment route | 10 | 7 | 1 | 0 |

**Total `leased` 54/80 can still coincide with `pending=25`.** Inventory has hit its per-route limit even though the manager still has global capacity for other routes.

An approximate invariant in a consistent snapshot of a traditional connection pool:

```text
leased ≥ 0
available ≥ 0
pending ≥ 0
leased + available ≤ max  (for the same pool/route scope)
```

`Pending` has no `pending ≤ max` relationship, because it measures waiting requests. Metrics scraped at slightly different times may not form an atomic snapshot; do not treat them as a strict mathematical proof if each gauge has its own timestamp.

### When both available and pending are high

If total shows `available=10` and `pending=20`, the idle connections may belong to **other routes** that do not match the waiting route. Inspect per-route stats. It can also result from transient state transitions, unsynchronized metric scrapes, or HTTP/2 transports with different semantics.

Do not jump to assuming a pool bug from those two numbers alone.

## 5. HTTP/1.1 vs. HTTP/2: how many requests can one connection carry?

### HTTP/1.1

In typical Apache classic HTTP/1.1 usage, one connection serves one active HTTP exchange at a time. Keep-alive enables **sequential reuse**:

```text
TCP/TLS connection #1:
    GET /stock/A -> response A -> release
    GET /stock/B -> response B -> release
```

While A is still holding the response/connection, B must typically take another connection or wait on the pool. Hence `leased connections` usually closely tracks the number of exchanges holding connections.

### HTTP/2 multiplexing

In HTTP/2, one physical TCP/TLS connection can carry **multiple concurrent HTTP streams**:

```text
Physical HTTP/2 connection #1:
    Stream 1: GET /stock/A
    Stream 3: GET /stock/B
    Stream 5: GET /stock/C
    ...
```

Thus `active.connections=1` and `active.requests=30` can both be true simultaneously. Physical connection count does not equal active streams or active method calls. HTTP/2 also has max concurrent streams, flow control, and its own protocol bounds.

**Do not mechanically apply the HTTP/1.1 pool notion `leased = number of requests` to every HTTP/2 transport.** When using Reactor Netty, JDK HttpClient, or Apache async with HTTP/2, verify whether "active/pending" metrics count physical connections, streams, or acquire requests in your exact version.

## 6. Pool sizing with Little's Law

Little's Law for a system in steady state:

\[
L = \lambda W
\]

Where:

- \(L\): average concurrent requests in a stage.
- \(\lambda\): average throughput, requests/second.
- \(W\): average duration a request spends in that stage.

Suppose Inventory receives 100 requests/second, and each request holds an HTTP/1.1 connection for 200 ms on average:

\[
L = 100 \times 0{,}2 = 20
\]

Average demand is already near 20 connections. If the pool's `max per route=20`, bursts, network jitter, or tail latency will cause `pending` even during normal operations.

If the downstream slows from 200 ms to 800 ms:

\[
L = 100 \times 0{,}8 = 80
\]

Average concurrency demand jumps to 80 requests. Raising the pool from 20 to 80 **is not automatically right** if the downstream can only process 20 concurrent requests: adding connections may slow the service down further and push queuing onto the server.

Limitations of this estimate:

- Applies to **averages and steady state**; does not accurately predict p99 or bursts.
- Must measure **connection hold duration**, not just server computation time.
- With HTTP/2, a single physical connection can handle many requests.
- If queues grow without bound, the system is no longer in steady state.

Sizing decisions require measuring throughput, connection hold time, pool occupancy, response latency, and upstream load capacity.

## 7. Distinguishing three stage-specific timeouts

| Timeout | Protects stage | Example |
|---|---|---|
| **Connection request/acquisition timeout** | Waiting for pool to grant a connection | Request #21 waits 300 ms for a lease on a pool of max=20 |
| **Connect timeout** | Establishing a new connection | TCP connect fails to finish within 700 ms |
| **Response/read timeout** | Waiting for response or data per transport | Server received request but stopped returning response |
| **Business deadline** | Total across multiple calls, retries, backoff, JSON decode, DB | Checkout flow must finish within 1,500 ms |

If a request sits pending and times out **before being granted a connection**, increasing connect timeout will not help. If an already-reused connection is used and the server responds slowly, connect timeout does nothing; you need response timeout and an overall flow deadline.

HTTP `504 Gateway Timeout` is an **HTTP response with a status code**, distinct from local connect/acquisition/response timeouts thrown as exceptions by the HTTP client. When no response exists, never manually label the outcome `http.status_code=504`.

## 8. Apache HttpClient 5 classic: configuring the pool

An Apache HC5 example combining connection limits, TTL, and timeouts:

```java
import org.apache.hc.client5.http.config.ConnectionConfig;
import org.apache.hc.client5.http.config.RequestConfig;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManager;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManagerBuilder;
import org.apache.hc.core5.util.TimeValue;
import org.apache.hc.core5.util.Timeout;

public final class InventoryPoolFactory {

    public record Resources(
            PoolingHttpClientConnectionManager manager,
            CloseableHttpClient client) {}

    public static Resources create() {
        ConnectionConfig connection = ConnectionConfig.custom()
                .setConnectTimeout(Timeout.ofMilliseconds(700))
                .setSocketTimeout(Timeout.ofSeconds(3))
                .setTimeToLive(TimeValue.ofMinutes(5))
                .build();

        PoolingHttpClientConnectionManager manager =
                PoolingHttpClientConnectionManagerBuilder.create()
                        .setDefaultConnectionConfig(connection)
                        .setMaxConnTotal(80)
                        .setMaxConnPerRoute(20)
                        .build();

        RequestConfig requests = RequestConfig.custom()
                .setConnectionRequestTimeout(
                        Timeout.ofMilliseconds(300))
                .setResponseTimeout(Timeout.ofSeconds(2))
                .build();

        CloseableHttpClient client = HttpClients.custom()
                .setConnectionManager(manager)
                .setDefaultRequestConfig(requests)
                .evictExpiredConnections()
                .evictIdleConnections(TimeValue.ofSeconds(30))
                .build();

        return new Resources(manager, client);
    }
}
```

Values are illustrative. Breakdown:

- `setMaxConnTotal(80)` caps total connections.
- `setMaxConnPerRoute(20)` caps each route regardless of remaining total capacity.
- `setConnectionRequestTimeout(300ms)` caps waiting for a pool lease.
- `setConnectTimeout(700ms)` applies when opening new connections.
- `setResponseTimeout(2s)` is the request's response waiting policy.
- `setSocketTimeout(3s)` is the default socket I/O timeout, not the overall business deadline.
- `setTimeToLive(5 minutes)` caps connection age.
- `evictIdleConnections(30s)` cleans up connections idle for too long; does not interrupt an actively leased request just for running long.

Never create a new client/manager per HTTP request. Create once at the adapter/application scope and close cleanly at shutdown.

### TTL does not replace response timeout

Connection TTL is the maximum age a connection may be kept/reused by the manager; it does not mean an HTTP operation cannot run longer than TTL. Response timeout governs waiting for the reply. Idle timeout applies only to connections **no longer leased**, so it will not terminate a response body stream holding a leased connection open too long.

## 9. Reading PoolStats: leased, available, pending, max

Apache HC5 exposes `PoolStats` from the connection manager:

```java
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManager;
import org.apache.hc.core5.pool.PoolStats;

public final class PoolInspector {
    public static void snapshot(
            PoolingHttpClientConnectionManager manager) {
        PoolStats stats = manager.getTotalStats();
        System.out.printf(
                "leased=%d available=%d pending=%d max=%d%n",
                stats.getLeased(),
                stats.getAvailable(),
                stats.getPending(),
                stats.getMax());
    }
}
```

Example:

```text
leased=12 available=8 pending=0 max=80
leased=20 available=0 pending=26 max=80
leased=9  available=11 pending=0 max=80
```

In the second snapshot, total `max=80` yet `leased` is only 20. Why is `pending=26`? Inventory may have hit **`max per route=20`**; total stats do not explain everything. Inspect stats for the actual route:

```java
// route is an org.apache.hc.client5.http.HttpRoute
// matching the scheme/target/proxy used by the transport.
PoolStats routeStats = manager.getStats(route);

int leased = routeStats.getLeased();
int available = routeStats.getAvailable();
int pending = routeStats.getPending();
int maximum = routeStats.getMax();
```

The `route` variable in the example comes from the appropriate route configuration and is not standalone complete code. In practice, routes can involve proxies, TLS tunnels, and targets; never assume all connections to a hostname share the same route.

**Measure both total and per-route**, especially when a client calls multiple upstreams.

### When do the numbers signal an incident?

| Snapshot/trend | What may be happening | Next check |
|---|---|---|
| High `leased`, low `pending`, good p95 | Normal load | Monitor; do not rush to enlarge pool |
| `leased=max`, high `pending`, rising latency | Pool saturation | Separate upstream bottleneck from client resource leak |
| `leased=max` persistently despite low traffic | Unclosed streams/responses | Audit code paths and connection release |
| High `available`, high `pending` | Different routes or unsynchronized metrics | Check route stats and timestamps |
| High `idle` during low traffic | Pool keeping many sockets | TTL/idle eviction/resource cost |
| `pending` spikes after retries | Retry amplification | Bound attempts, jitter, bulkhead |
| Low `leased` yet high request timeouts | Delay outside pool or different transport | DNS/connect/response/body decoding/CPU |

Never treat a single snapshot as conclusive proof. Measure trends and correlate with throughput, connection hold durations, and error counts.

## 10. Response body lifecycle governs connection release

An unconsumed or unclosed HTTP response can keep a connection in the `leased` state. This is especially important with streaming responses or APIs returning raw resources directly.

Classic API example with a response handler:

```java
import java.io.IOException;
import org.apache.hc.client5.http.classic.methods.HttpGet;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.core5.http.io.entity.EntityUtils;

public final class InventoryGateway {
    private final CloseableHttpClient http;

    public InventoryGateway(CloseableHttpClient http) {
        this.http = http;
    }

    public String readStockJson(String uri) throws IOException {
        return http.execute(new HttpGet(uri), response -> {
            int status = response.getCode();
            if (status != 200) {
                throw new IOException("Inventory HTTP " + status);
            }
            if (response.getEntity() == null) {
                throw new IOException("Inventory body missing");
            }
            return EntityUtils.toString(response.getEntity());
        });
    }
}
```

The classic client's response handler manages consuming/closing the response per the API mechanism to release the connection. This is only a lifecycle example; production code should preserve HTTP status/error metadata in domain errors, cap body size, and validate `Content-Type` and JSON schema.

**Anti-pattern:** obtaining a `CloseableHttpResponse` or `InputStream` and returning early without closing it. When many requests do this, `leased` stops dropping, `available=0`, and `pending` rises even though the server already sent data.

```text
Request A receives headers but caller leaves stream open
Pool max=1, leased=1
Request B on same route → pending=1
B waits past acquisition timeout → local acquire error
```

**Do not fix this by endlessly increasing acquisition timeout.** Audit whether the code releases resources properly first; only then evaluate pool size and SLA.

### Reading the full body does not always mean the connection is reusable

When the server sends `Connection: close` or the link resets, the connection may be closed/discarded after the response even if the application read everything properly. Thus `available` does not necessarily rise after every request; what matters is that **`leased` is released** and resources are managed cleanly.

With gzip/chunked/streaming responses and custom decoders, clarify who owns the stream, who closes it on errors or cancellation, and whether the client can reuse the connection afterward.

## 11. Wiring Apache HC5 pool to Spring RestClient

Spring Framework 6.1 `RestClient` is a synchronous facade; to leverage the Apache HC5 pool, attach `HttpComponentsClientHttpRequestFactory` to `RestClient`.

```java
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.HttpComponentsClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

@Configuration
public class RestInventoryConfiguration {

    @Bean(destroyMethod = "close")
    CloseableHttpClient inventoryApacheClient() {
        return InventoryPoolFactory.create().client();
    }

    @Bean
    RestClient inventoryRestClient(
            RestClient.Builder bootBuilder,
            CloseableHttpClient inventoryApacheClient) {

        return bootBuilder
                .baseUrl("https://inventory.example.com")
                .requestFactory(
                        new HttpComponentsClientHttpRequestFactory(
                                inventoryApacheClient))
                .build();
    }
}
```

This pattern illustrates wiring the transport. To read `PoolStats`, hold **the exact same manager instance** via a lifecycle-managed bean/holder rather than creating a second manager just to read metrics.

`RestTemplate` can similarly use the Apache HC5 factory. Never call `setRequestFactory(...)` on a shared `RestTemplate` serving concurrent requests just to "swap pools" per host.

A single shared `RestClient` can serve multiple concurrent requests. The counts of leased/idle/pending connections are governed by the **Apache HTTP client/manager**, not merely the number of `RestClient` beans.

## 12. Reactor Netty and WebClient: active, idle, pending acquire

For Spring `WebClient` backed by Reactor Netty, `ConnectionProvider` manages and measures the connection pool. Example:

```java
import io.netty.channel.ChannelOption;
import java.time.Duration;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.http.client.HttpClient;
import reactor.netty.resources.ConnectionProvider;

ConnectionProvider pool =
        ConnectionProvider.builder("inventory-pool")
                .maxConnections(40)
                .pendingAcquireMaxCount(80)
                .pendingAcquireTimeout(Duration.ofMillis(300))
                .maxIdleTime(Duration.ofSeconds(30))
                .maxLifeTime(Duration.ofMinutes(5))
                .metrics(true)
                .build();

HttpClient transport = HttpClient.create(pool)
        .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 700)
        .responseTimeout(Duration.ofSeconds(2));

WebClient inventory = WebClient.builder()
        .baseUrl("https://inventory.example.com")
        .clientConnector(new ReactorClientHttpConnector(transport))
        .build();
```

| API | Meaning |
|---|---|
| `maxConnections(40)` | Connection cap per connection provider/strategy |
| `pendingAcquireMaxCount(80)` | Limits **pending acquires**, does not open 80 extra sockets |
| `pendingAcquireTimeout(300ms)` | Maximum time waiting to acquire a connection |
| `maxIdleTime(30s)` | Policy for idle connections |
| `maxLifeTime(5 minutes)` | Maximum connection age |
| `metrics(true)` | Enables pool metrics if supported by registry config |
| Netty `CONNECT_TIMEOUT_MILLIS` | Limits opening a new connection |
| Netty `responseTimeout` | Limits waiting for response per transport semantics |

In Reactor Netty, you may encounter metric names such as:

```text
reactor.netty.connection.provider.active.connections
reactor.netty.connection.provider.idle.connections
reactor.netty.connection.provider.pending.connections
reactor.netty.connection.provider.max.connections
reactor.netty.connection.provider.max.pending.connections
```

Actual exported names depend on the Reactor Netty version, registry, and Micrometer/Prometheus naming transformations. Do not assume every dashboard uses the same names; inspect the metrics actually registered at runtime.

**Important:** when HTTP/2 is active, one physical connection can carry many streams. Never equate `active connections` with concurrent HTTP requests.

### Lifecycle of a custom provider

If the application creates its own `ConnectionProvider`, dispose it when the application context stops, for example:

```java
import org.springframework.context.annotation.Bean;
import reactor.netty.resources.ConnectionProvider;

@Bean(destroyMethod = "dispose")
ConnectionProvider inventoryConnectionProvider() {
    return ConnectionProvider.builder("inventory-pool")
            .maxConnections(40)
            .pendingAcquireMaxCount(80)
            .build();
}
```

Never call `dispose()` inside `getStock()`; other requests may be using the pool. Unless there is a clear reason to manage resources manually, prefer letting Spring Boot manage default Reactor Netty resources and lifecycle.

Idle eviction may be checked when a connection is borrowed or via background cleanup if enabled; never assume `maxIdleTime=30s` guarantees the socket closes at exactly the 30-second millisecond mark.

## 13. JDK HttpClient: reuses connections but does not expose Apache-like PoolStats

Java 21 `java.net.http.HttpClient` performs internal connection reuse where eligible. However, its public API does not expose `getLeased()`/`getAvailable()`/`getPending()` equivalents to Apache HC5's manager.

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofMillis(700))
        .build();

HttpRequest request = HttpRequest.newBuilder(
                URI.create("https://inventory.example.com/v1/stock"))
        .timeout(Duration.ofSeconds(2))
        .GET()
        .build();

HttpResponse<String> response =
        client.send(request, HttpResponse.BodyHandlers.ofString());
```

If concurrency needs to be capped with JDK `HttpClient`, place a bulkhead/semaphore in the adapter. **That is application-level admission control, not an internal pool observability API.**

```java
import java.io.IOException;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;

public final class BoundedInventoryClient {
    private final HttpClient client;
    private final Semaphore permits = new Semaphore(20, true);

    public BoundedInventoryClient(HttpClient client) {
        this.client = client;
    }

    public HttpResponse<String> call(HttpRequest request)
            throws IOException, InterruptedException {
        if (!permits.tryAcquire(300, TimeUnit.MILLISECONDS)) {
            throw new IllegalStateException(
                    "Inventory admission limit reached");
        }
        try {
            return client.send(
                    request, HttpResponse.BodyHandlers.ofString());
        } finally {
            permits.release();
        }
    }
}
```

`tryAcquire(300ms)` is not a "JDK pool acquisition timeout"; it is the **semaphore permit wait time**. If callers receive streaming responses such as `BodyHandlers.ofInputStream()` and keep the stream open after `send()` returns, hold the permit until the stream is actually closed if you want to bound the entire body-reading lifecycle.

## 14. Retries and pending: a load-amplification loop

When a downstream slows down, connections remain leased longer; the pool fills up; `pending` climbs; requests hit acquisition timeouts. If the adapter immediately retries every acquisition timeout, it lengthens the queue even more.

```mermaid
flowchart TD
    A["Slow upstream"] --> B["Longer leases"]
    B --> C["Pool hits max"]
    C --> D["Pending rises"]
    D --> E["Acquisition timeout"]
    E --> F["Unbounded retries"]
    F --> C
    F --> A
```

Mitigations:

1. Cap retry attempts and apply backoff with jitter.
2. Cap pending queues and request concurrency.
3. Do not retry when the business deadline is nearly exhausted.
4. Respect `Retry-After`/quotas when the upstream returns `429` or `503`.
5. Avoid stacking multiple retry layers (proxy, SDK, service) without a unified overall budget.
6. Apply bulkheads/circuit breakers where appropriate.

With `POST /payments`, a response timeout occurring **after sending the request** can mean the upstream already executed the payment. Never generate a new idempotency key simply because the connection was released or the request timed out. Reconcile state per contract before retrying.

Conversely, an **acquisition timeout before obtaining a connection and before sending any request** provides stronger evidence that the attempt performed no HTTP I/O; even then, retries must still consider deadlines and quotas.

## 15. Observing the pool to locate bottlenecks

A useful dashboard should include:

| Metric/attribute | Meaning | Notes |
|---|---|---|
| `pool.leased` / `active.connections` | Connections currently in use | Not synonymous with bytes/second |
| `pool.available` / `idle.connections` | Idle connections | Not TCP `TIME_WAIT` |
| `pool.pending` | Requests waiting for allocation | Queue demand, not sockets |
| `pool.max.total` / `max.route` | Capacity limits | Inspect both total and per-route |
| `pool.acquire.duration` | Lease wait duration | P95/p99 reveals queuing |
| `pool.acquire.timeout.count` | Timeouts before sending | Distinct from response timeouts |
| `http.client.duration` | Latency per operation | Tag by endpoint template |
| `http.status_code` | Actual received status | Do not map local timeouts to 504 |
| `failure.kind` | ACQUIRE/CONNECT/RESPONSE/TLS/DECODE | Diagnoses the exact layer |
| `retry.attempts` | Number of attempts | Detects retry storms |
| `request.inflight` | Active business requests | Distinct from physical connection count |

Avoid metric labels containing raw URLs, SKUs, order IDs, access tokens, or customer IDs. Use low-cardinality route/endpoint templates and downstream service names. In diagnostic logs, keep safe trace/request IDs, elapsed time, HTTP status if present, and exception cause.

A useful alert might look at **sustained pending + high leased/max per-route + rising p95 acquisition duration** rather than simply alerting on "leased > 10."

### Short diagnostic workflow

1. Identify metric scope: total, per route, HTTP/1.1 vs. HTTP/2.
2. Check upstream p95/p99 and connection hold durations.
3. Compare `leased/max` and `pending` over time.
4. Audit whether response body lifecycles/streams close properly.
5. Inspect bursts, retries, fan-out, virtual threads, or request queues.
6. Verify whether the upstream actually has capacity for more connections.
7. Only then adjust max limits, timeouts, idle TTL, or split pools.

**Enlarging the pool is not always a fix**: if a downstream has at most 20 workers, raising max from 20 to 200 may only dump more load on the server and increase tail latency.

## 16. Testing the three states with controlled scenarios

### 16.1. Test matrix

| Scenario | Setup | Expectation |
|---|---|---|
| Normal keep-alive | Multiple sequential GETs | Connections reused when eligible |
| Max per-route=1 | Request A holds response/body | `Leased=1` while A holds it |
| Request B arrives for same route | A still holds connection | B stays `pending`, not yet sent |
| B waits past acquisition timeout | Pool still at max | B fails before sending HTTP |
| A closes body properly | Completes response | `Leased` drops, pending can be served |
| A forgets to close stream | Intentionally hold response open in test | Pool starvation, `pending` rises |
| Server `Connection: close` | Server forbids keep-alive | Connection discarded, no idle reuse |
| Peer closes idle socket | Load balancer/server closes after idle | Client detects stale socket, handles cleanly |
| Connect stall | Proxy/network fault injection | Connect timeout, not confused with acquire |
| Server accepts then delays headers | Slow handler response | Response timeout |
| Gateway returns `504` | Complete HTTP 504 response | Classified as HTTP error with status |
| Per-route exhaustion | Route A full, B still has quota | Distinguished in route stats |
| Total exhaustion | Multiple routes fill total | Routes may all experience pending |
| Retry storm | Transient failures, aggressive retries | Queue bounded, does not grow indefinitely |
| Cancellation | Cancel request while waiting/streaming | Pool does not hold resources indefinitely |
| HTTP/2 concurrent streams | Multiple streams on a connection | Requests not conflated with physical connections |
| Shutdown while in-flight | Stop app with running requests | Resources released cleanly per lifecycle |

### 16.2. Apache pool max=1 scenario

Use a mock HTTP server controlling response bodies with a latch:

1. Initialize connection manager with `maxConnTotal=1` and `maxConnPerRoute=1`.
2. Request A hits `/slow-body`; the server returns headers but intentionally holds the rest of the body.
3. Client A keeps the response stream open under test control; observe `getTotalStats().getLeased()` at 1 at the right checkpoint.
4. Request B hits the same route; with no free connection, `getPending()` rises to 1.
5. Hold A past B's acquisition timeout; B must fail with an acquire error, and the mock server **must not receive request B**.
6. Close response A in `finally`; send C to confirm the pool works again.
7. Verify zero leaks and no lingering pending count.

Do not hard-code that `available=1` immediately after A closes: the connection may have already been borrowed by B/C or closed by the server. What matters is that the resource is released cleanly and subsequent requests can proceed.

Use latches/barriers rather than `Thread.sleep()` alone to avoid flaky tests; cleanup must execute even when assertions fail.

### 16.3. Separating acquisition, connect, and response timeouts in tests

- **Acquisition timeout:** pool `max=1` and connection held; B cannot even send its request.
- **Connect timeout:** requires network/proxy simulating a **true connect stall**. A handler sleeping after accepting TCP does not test this timeout.
- **Response timeout:** server receives the request and holds response headers/body past the threshold.
- **HTTP 504:** mock returns HTTP status 504; this is **not** a local timeout exception.
- **TLS failure:** HTTPS mock presents an untrusted certificate; never disable certificate verification in production to pass tests.

These are distinct failure modes requiring distinct tests.

## 17. Composite scenario: Inventory, Pricing, and Payment

An `OrderService` integrates three partners:

| Route | Leased | Available | Pending | Max per route |
|---|---:|---:|---:|---:|
| Inventory | 20 | 0 | 45 | 20 |
| Pricing | 4 | 8 | 0 | 20 |
| Payment | 7 | 1 | 0 | 10 |

Inventory has reached `max per route` and built a large queue. Nothing in this table proves the overall HTTP client lacks total connections. Actions to take:

1. Check Inventory's response latency and connection hold durations.
2. Inspect for streaming responses, batch fan-outs, or retry storms.
3. Confirm whether traffic uses HTTP/1.1 or HTTP/2 and whether metrics count the right entities.
4. If Inventory genuinely has higher throughput capacity, consider raising `per-route max` **within allowed limits** and measuring p95/p99.
5. If the downstream is overloaded, reducing concurrency and adding backoff/bulkhead/valid caching is usually better than enlarging the pool.
6. Keep Payment's policy separate; when a `POST` times out, use idempotency/reconciliation rather than retrying like an Inventory GET.

Initial configuration template **for illustration only**:

```text
Inventory:
  max per route:          20
  acquire timeout:       250 ms
  connect timeout:       600 ms
  response timeout:    1,200 ms
  retry: bounded GET, backoff + jitter

Payment:
  max per route:          10
  acquire timeout:       200 ms
  connect timeout:       700 ms
  response timeout:    2,000 ms
  retry: must follow idempotency contract
  timeout outcome: UNKNOWN, requires reconciliation
```

Select real numbers based on SLAs, p95/p99 load, quotas, and upstream capacity; business deadlines must still account for queuing, retries, serialization, and DB work.

## 18. Common mistakes

1. **Summing `leased + available + pending` as connection count.** `Pending` counts waiting requests.
2. **Treating `leased` as actively transferring bytes.** It may simply be holding a stream.
3. **Treating `idle` like TCP `TIME_WAIT`.** Those belong to two different layers.
4. **Looking only at total stats.** A route can exhaust before the overall pool fills up.
5. **Ignoring HTTP/2 multiplexing.** One connection can serve multiple streams.
6. **Enlarging the pool without measuring the downstream.** Can overload the upstream.
7. **Forgetting to close response bodies.** Pool starvation will appear.
8. **Raising connect timeout to cure pending.** Acquire may not have reached connect yet.
9. **Using idle TTL to bound running requests.** Idle is not leased.
10. **Leaving pending queues unbounded.** Backlogs increase latency and memory usage.
11. **Retrying every timeout immediately.** Can create a load-amplification loop.
12. **Closing shared clients/pools per request.** Breaks lifecycle and connection reuse.
13. **Using JDK HttpClient and assuming public `PoolStats` exists.** The API is not equivalent to Apache's.
14. **Failing to verify release after cancellation.** Resources may remain held abnormally.
15. **Treating HTTP 504 as an acquire timeout.** HTTP status codes and client errors differ.
16. **Inferring physical connections from request count in HTTP/2.** Wrong unit of measurement.

## 19. Self-check questions

1. What entities do `leased/active`, `available/idle`, and `pending` count?
2. Why does `pending=50` not mean 50 additional TCP sockets were opened?
3. When `max per route=20`, `leased=20`, `pending=10`, where is the 21st request waiting?
4. Is an idle connection guaranteed to still be alive when reused?
5. When a response stream remains unclosed, why can the connection stay `leased`?
6. How does `max total` differ from `max per route`?
7. Why can the total pool still have capacity while one route shows `pending`?
8. What fields does `PoolingHttpClientConnectionManager.getTotalStats()` provide?
9. How does HTTP/2 multiplexing change the relationship between requests and physical connections?
10. How does pending acquisition timeout differ from connect timeout and response timeout?
11. What distinct roles do idle timeout, connection TTL, and response timeout play?
12. How do you compute \(L=\lambda W\) at 100 rps and 200 ms connection hold time?
13. Why is raising `maxConnections` not always the fix for high `pending`?
14. Why does Java 21 `HttpClient` not expose `PoolStats` like Apache classic?
15. What does a `Semaphore` wrapping JDK HTTP calls limit?
16. With response streaming, when should the permit be released?
17. When a gateway returns 504, why must it not be recorded as a local connect timeout?
18. When request B is pending acquire and has not been sent yet, has the upstream received B?
19. Does a payment POST timeout indicate that the server rolled back?
20. Who is responsible for closing a custom Reactor Netty `ConnectionProvider`?
21. Why does a mock handler sleeping after accepting a connection fail to test connect timeout?
22. What test proves a response was released and the subsequent request can run?
23. Which metrics are useful for diagnosing pool saturation?
24. Why avoid using raw URIs or customer IDs as metric labels?
25. When should you separate pools or bulkheads per upstream?

**Remember:** **Leased/active** represents connections currently in use or held for an HTTP exchange; **available/idle** represents idle connections eligible for reuse; **pending** represents requests waiting for the pool to grant a connection. Apache HttpClient 5 classic enables observation via `PoolStats` at total and per-route levels; Reactor Netty uses `ConnectionProvider` and metrics; JDK `HttpClient` has no equivalent public `PoolStats` API. Configure stage-appropriate acquisition/connect/response timeouts, close responses following their lifecycle, control concurrency and retries, understand HTTP/2 multiplexing, and test states over real HTTP transports. When these metrics are interpreted properly, pools become protective shields for integration systems rather than queues hiding failures.
