# PoolingHttpClientConnectionManager and Total vs. Per-Route Limits

In a service-integration application, an HTTP request does not necessarily need to open a new TCP connection. **Apache HttpClient 5** enables connection reuse through `PoolingHttpClientConnectionManager`; as a result, the application reduces connection setup and TLS handshake costs while bounding network resources. The two most commonly confused settings are the **total connection limit** and the **per-route connection limit**.

For example, if a client concurrently calls an inventory API and a payment API, setting only a total limit of `100` does not mean each service gets 100 connections; nor does it mean the services will always split connections 50/50. The pool queues requests when no matching connection is available, and waiting must have a clear deadline. If a response body is not consumed or released, pool resources can remain held longer than expected.

This lesson belongs to the **Apache HttpClient 5** chapter of the `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT` module, within the scope of building reliable HTTP clients covering URIs, headers, requests/responses, authentication, timeouts, retries, connection management, observability, and abnormal network testing. Content focuses on **Apache HttpClient 5's Classic (blocking) API**. Async and HTTP/2 APIs have their own pool management mechanisms, which are contrasted later.

## 1. The pool manages connections, not business requests directly

An HTTP client may execute thousands of requests while maintaining only a set of active connections and idle connections ready for reuse. `PoolingHttpClientConnectionManager` manages connection lifecycles by **route** and leases resources to the client during request execution.

| Concept | Meaning | Impact under high load |
| --- | --- | --- |
| **Connection** | HTTP transport channel; in typical Classic HTTP/1.1, tied to an open socket | Consumes sockets, buffers, TLS state, file descriptors, and server-side resources |
| **Route** | Path to a target, including target host and optionally proxy and tunnel/TLS layers | Connections for route A are not assumed usable for route B |
| **Lease** | Phase where a request is granted a connection to perform an exchange | A leased connection generally cannot be lent to another request at the same time in Classic HTTP/1.1 |
| **Available/idle** | Valid connection returned to the pool and eligible for reuse | Reduces new connection setup latency |
| **Pending** | Request waiting for the pool to grant a connection because limits are reached or resources are unavailable | Latency increases even before the request reaches the server |
| **MaxTotal** | Ceiling on total connections the pool may manage under strict limiting mode | Multiple routes compete for a single budget |
| **DefaultMaxPerRoute** | Default ceiling applied to each route | One route cannot consume the entire pool unless granted an override |
| **MaxPerRoute(route)** | Dedicated ceiling for a specified route | Lets critical services hold more slots than other routes |

A single **logical call** such as “check order” may spawn multiple **HTTP attempts** on retries. Each attempt may use a reused or newly opened connection; the pool does not guarantee subsequent attempts use the same socket. Pool quotas count connections, not orders, threads, or logical calls.

### Why is pooling useful?

Opening a new connection can incur DNS lookup, TCP handshake, TLS handshake, and protocol-layer setup; even with partial TLS session resumption, overhead remains. Keeping valid connections in a pool reduces latency and CPU while capping the number of sockets the application opens.

However, a pool does not create infinite processing capacity. If a backend can only handle 30 concurrent calls, raising the pool from 30 to 300 can increase latency, `429`/`503` errors, and server-side connections. Pool limits must be combined with deadlines, concurrency limits, rate limiting, and safe retry policies.

## 2. What is a route and why limit per route?

In Apache HttpClient 5 Classic, an `HttpRoute` describes the HTTP path to a target, potentially including proxies and tunneling/layering. It is not synonymous with a **URL string** or a **request path**.

Two requests:

```text
GET https://catalog.example/products/A
GET https://catalog.example/products/B
```

typically share the same direct route to `catalog.example:443`, even though their paths differ. Two requests:

```text
GET https://catalog.example/products/A
GET https://payment.example/charges/42
```

typically belong to two different routes because their target hosts differ. Likewise, do not assume a direct path and a proxied path share the same route; all components of `HttpRoute` must match when defining limit overrides.

Illustrative diagram:

```mermaid
flowchart TD
    A[Integration application] --> C[Shared CloseableHttpClient]
    C --> P[PoolingHttpClientConnectionManager]
    P --> T{MaxTotal ceiling}
    T --> R1[Route catalog.example:443]
    T --> R2[Route payment.example:443]
    T --> R3[Other routes]
    R1 --> U1[Leased and idle connections]
    R2 --> U2[Leased and idle connections]
    R3 --> U3[Leased and idle connections]
    R1 -. Exceeds route limit .-> W1[Pending: waiting for slot]
    R2 -. Exceeds route limit .-> W2[Pending: waiting for slot]
```

Routes are determined by target, proxy, and the HTTP client's actual configuration. When traffic goes through a gateway/proxy, custom route planner, or multiple network interfaces, inspect the actual route rather than constructing an `HttpRoute` solely from a hostname and expecting overrides to always match.

## 3. Understanding `maxTotal` and `defaultMaxPerRoute` accurately

Suppose a pool is configured with:

```text
maxTotal = 100
defaultMaxPerRoute = 20
```

These are two **simultaneously enforced limits**. A normal route cannot have more than 20 connections managed by the pool; the sum of connections across all routes cannot exceed 100 under strict enforcement. There is no default rule that “5 routes will automatically split 20 connections evenly”; resources are allocated based on demand, limits, and pool allocation mechanics.

For instance, when all connections are actively serving requests in Classic HTTP/1.1:

| Situation | Max connections potentially leased | Remaining requests |
| --- | --- | --- |
| Only route A has 60 concurrent requests | A at most 20 | Roughly 40 must wait or time out before being served |
| A has 15, B has 18 requests | A 15, B 18 | No waiting due to the two ceilings absent other constraints |
| A, B, C, D, E each need 20 | Total can reach 100 | Requests exceeding limits must wait |
| Six routes, each needing 20 | Total is only 100 despite demand of 120 | At least 20 requested connections cannot be granted simultaneously |
| A raised to override 50, B/C stay at 20 | A can occupy 50, B and C up to 20 each | Still subject to total ceiling 100 and actual demand |

These numbers describe **connection ceilings** to illustrate behavior, not guarantees of priority ordering, fairness, or per-request service timing. The pool may also hold idle connections; if `maxTotal` is reached and a new route needs a connection, the implementation may evict idle connections to make room. A request does not necessarily have to wait merely because the total count once hit the ceiling.

### Quick check formulas

Let `M` be the total limit, `m(r)` be the limit for route `r`, and `c(r)` be the number of connections managed by the pool for that route. Under typical strict limiting:

\[
c(r) \le m(r), \qquad \sum_r c(r) \le M
\]

Available capacity for route A also depends on connections used by other routes. When A has a per-route override of 30 but `maxTotal=25`, A cannot use more than 25 connections in the pool even with its per-route ceiling set to 30. Therefore, **both levels** must be chosen consistently.

### Can one large route starve other routes?

Yes. If A's per-route ceiling is raised to 90 out of a 100-connection pool, A can consume most of the resource during heavy load; B and C may have to wait for pool slots even before reaching their own per-route ceilings. Thus, beyond hard caps, evaluate each dependency's demand, connection hold time, and business priority.

The pool does not guarantee per-service fairness automatically. If one slow dependency holds many connections for long periods, increasing `maxTotal` may merely increase queued requests at the upstream. When strict isolation is required between services with different SLAs, design **separate clients/pools** per dependency group rather than sharing one application-wide budget, while accounting for total network resources across the entire process.

## 4. Configuring a shared Classic HttpClient 5 pool

The example below uses the `org.apache.hc.client5` API (HttpClient **5.x**) to avoid confusion with HttpClient 4.x's `org.apache.http` classes. Pool and client setup happens **once**, not on every request.

```java
import org.apache.hc.client5.http.classic.methods.HttpGet;
import org.apache.hc.client5.http.config.ConnectionConfig;
import org.apache.hc.client5.http.config.RequestConfig;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManager;
import org.apache.hc.client5.http.routing.HttpRoute;
import org.apache.hc.core5.http.HttpHost;
import org.apache.hc.core5.util.Timeout;

public final class CatalogClientExample {

    public static void main(String[] args) throws Exception {
        PoolingHttpClientConnectionManager manager =
                new PoolingHttpClientConnectionManager();

        manager.setMaxTotal(80);
        manager.setDefaultMaxPerRoute(16);

        // Direct route; proxied/tunneled routes require the matching HttpRoute.
        HttpRoute catalogRoute =
                new HttpRoute(new HttpHost("https", "catalog.example", 443));
        manager.setMaxPerRoute(catalogRoute, 32);

        // Timeout for opening a new connection. Distinct from pool wait timeout.
        manager.setDefaultConnectionConfig(ConnectionConfig.custom()
                .setConnectTimeout(Timeout.ofSeconds(2))
                .build());

        RequestConfig requestConfig = RequestConfig.custom()
                .setConnectionRequestTimeout(Timeout.ofSeconds(1))
                .setResponseTimeout(Timeout.ofSeconds(3))
                .build();

        // Client owns manager in this example; close client to release resources.
        try (CloseableHttpClient client = HttpClients.custom()
                .setConnectionManager(manager)
                .setDefaultRequestConfig(requestConfig)
                .build()) {

            HttpGet request =
                    new HttpGet("https://catalog.example/products/42");

            // Handler-based execute helps release the response entity/connection
            // when the handler finishes per the client's execution contract.
            int httpStatus = client.execute(request,
                    response -> response.getCode());

            System.out.println("HTTP status: " + httpStatus);
        }
    }
}
```

With this configuration, the pool has a total ceiling of 80, a default per-route ceiling of 16, and an override of 32 for the direct route to catalog. If the client uses a proxy, the actual route may differ from `new HttpRoute(target)`, and the limit of 32 may **not apply**; inspect the client's route planner.

The sample reads the status and discards body content to illustrate returning the connection; in real business code, inspect the status, parse the body, and enforce payload size limits per contract. Handler-based `execute(request, responseHandler)` is recommended because the client can complete/release the response after the handler runs; if using an API that returns `CloseableHttpResponse`, the caller must close the response properly.

**Never instantiate the manager inside a per-request method**: doing so creates a separate pool per call, forfeiting reuse, increasing handshakes, and making total connections hard to control. Place the client/manager in shared configuration with an explicit lifecycle, such as a Spring bean.

### Where does each configuration option take effect?

| API | Effect |
| --- | --- |
| `manager.setMaxTotal(80)` | Pool-wide connection ceiling |
| `manager.setDefaultMaxPerRoute(16)` | Default ceiling for routes without an override |
| `manager.setMaxPerRoute(route, 32)` | Custom ceiling for **that exact specified route** |
| `ConnectionConfig.setConnectTimeout(...)` | Maximum time for establishing a new connection, transport-dependent |
| `RequestConfig.setConnectionRequestTimeout(...)` | Maximum time waiting to lease a connection from the manager |
| `RequestConfig.setResponseTimeout(...)` | Response wait time per HttpClient 5 Classic semantics |
| `client.close()` | Releases the client and resources it owns |

Do not equate max connections to max threads in a 1:1 formula across all systems. In Classic HTTP/1.1 blocking, an active request typically holds both a connection and a thread during I/O; however, idle connections, request queues, proxies, retries, and other layers also exist. In async/HTTP/2, the relationship between requests and connections differs even further.


## 5. Waiting to lease a connection: requests can time out before hitting the network

Imagine 50 concurrent requests targeting one HTTP/1.1 route whose per-route limit is only 10. The first ten requests can be granted connections, while the rest **wait to lease**. Waiting does not mean they have already sent requests upstream. If the application waits indefinitely, a traffic spike or slow server can exhaust threads and inflate latency.

```mermaid
sequenceDiagram
    participant App as Request-sending thread
    participant Pool as Connection manager
    participant API as Upstream API
    App->>Pool: Lease connection for route A
    Note over Pool: Route A already has 10 connections leased
    Pool-->>App: Pending, waiting for slot
    alt A connection is returned in time
        Pool-->>App: Grant connection
        App->>API: HTTP request
        API-->>App: HTTP response
        App->>Pool: Return connection after handling response
    else Pool wait times out
        Pool-->>App: Acquire timeout error
        Note over API: This request was never sent from the awaited slot
    end
```

**Pool wait time** differs from **connect** and **response** times:

- `connectionRequestTimeout`: maximum wait for the manager to grant a connection before the request can execute on that connection.
- `connectTimeout`: time for establishing a new TCP connection; requests reusing a connection skip this step.
- `responseTimeout`: time waiting for a response according to Classic transport semantics.
- **Total business deadline:** total time the application permits from the start of a logical call until a result is produced, covering pool wait, connect, reading the response, data processing, and any retry attempts.

For example, if an API's SLA is 800 ms and pool wait already consumed 500 ms, setting a 1-second response timeout will not meet the SLA. You must budget the deadline and cap total retries.

**Do not equate an acquire timeout with an upstream timeout.** A request rejected because pool wait expired may not have sent a single byte over the network. Conversely, a response timeout can occur **after the server has already received and processed the request**. For order/payment-creating POSTs, do not automatically retry uncertain outcomes unless the API supports idempotency.

### When adjusting limits, which parameter should change?

| Observation | Questions to answer before tuning |
| --- | --- |
| `pending` rises, `leased` hits per-route ceiling while total pool still has headroom | Does this route need a higher override? Can the upstream handle more concurrency? |
| `pending` across multiple routes and `leased+available` nears `maxTotal` | Is the total pool too small, or are idle connections/unreleased responses holding capacity? |
| `leased` high, many read timeouts | Is the server slow, or is the HTTP client holding response bodies without releasing them? |
| `available` high while another route has `pending` | Which route own the idle connections? Can new routes open connections after eviction? |
| Very high `maxTotal`, yet upstream returns many `429`/`503`s | Adding connections can make things worse; reduce concurrency/rate instead of expanding unconditionally |
| Timeouts when `pending` is near 0 | Likely DNS, TCP, TLS, or upstream issue, not a pool limit bottleneck |

Never rely solely on raising `connectionRequestTimeout` as a fix. It merely lets requests **wait longer**, risking worker thread exhaustion; the goal is controlling load and addressing the underlying cause of the backlog.

## 6. Inspecting pool state per route with `PoolStats`

`PoolingHttpClientConnectionManager` exposes both total and per-route statistics. Common methods:

```java
import org.apache.hc.client5.http.routing.HttpRoute;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManager;
import org.apache.hc.core5.http.HttpHost;
import org.apache.hc.core5.pool.PoolStats;

// manager is the connection manager created and given to CloseableHttpClient.
PoolStats total = manager.getTotalStats();

System.out.printf(
        "total: leased=%d, available=%d, pending=%d, max=%d%n",
        total.getLeased(),
        total.getAvailable(),
        total.getPending(),
        total.getMax());

HttpRoute directCatalog = new HttpRoute(
        new HttpHost("https", "catalog.example", 443));

PoolStats catalog = manager.getStats(directCatalog);

System.out.printf(
        "catalog: leased=%d, available=%d, pending=%d, max=%d%n",
        catalog.getLeased(),
        catalog.getAvailable(),
        catalog.getPending(),
        catalog.getMax());
```

In this snippet, `manager` is the variable initialized in the previous section, and the statistics code runs in a scope with access to it. When the actual route involves a proxy/tunnel, pass the **exact matching route object**; otherwise per-route stats may read 0 even while requests to that hostname are active.

Metric concepts:

| `PoolStats` field | Explanation | When to alert |
| --- | --- | --- |
| `leased` | Number of connections currently borrowed | Consistently near the route's `max` during peak hours |
| `available` | Number of idle connections in the pool | Too many idle connections waste resources; too few under steady load may indicate churn |
| `pending` | Number of requests waiting to lease a connection | Sustained growth signals a bottleneck right inside the client |
| `max` | Quota reported by the manager for the queried scope | Cross-check configured limits applied to the route |

`leased + available` is the number of connections managed by the pool at the moment of the snapshot; `pending` is **not** a count of open network connections. Metrics are point-in-time snapshots and can change immediately after being read; do not use them as a transactional check to manually allocate connections outside the manager.

For comprehensive monitoring, also track:

- HTTP request rate, response statuses, p50/p95/p99 latency, and timeout rate by route template.
- **Acquire**, connect, TLS handshake, and response read times if instrumentation supports them.
- Connection creation/close rate, reset/EOF errors, and retry rate.
- Thread/executor queues, CPU, memory, file descriptors, and server-side socket counts.
- Logical call count versus HTTP attempt count; rising retries can push `leased` up even when business traffic is flat.

Avoid using URLs containing IDs, tokens, or sensitive queries as metric labels. Aggregate by controlled service/route names; include request IDs or correlation IDs in logs/traces under appropriate security policies.

## 7. Hard limits and allocation modes: STRICT vs. LAX

In HttpClient 5 versions supporting the builder policy, pooling can use `PoolConcurrencyPolicy.STRICT` or `PoolConcurrencyPolicy.LAX`. They govern how the pool balances limits and allocation:

- **STRICT:** aims to strictly honor configured connection ceilings under contention; suitable when total and per-route caps are important resource constraints.
- **LAX:** may prioritize throughput/flexibility and allow exceeding some limits under contention; should not be chosen when strict hard limits must be enforced.

Example explicit configuration via builder:

```java
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManager;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManagerBuilder;
import org.apache.hc.core5.pool.PoolConcurrencyPolicy;

PoolingHttpClientConnectionManager manager =
        PoolingHttpClientConnectionManagerBuilder.create()
                .setPoolConcurrencyPolicy(PoolConcurrencyPolicy.STRICT)
                .setMaxConnTotal(80)
                .setMaxConnPerRoute(16)
                .build();
```

This code is **an alternative initialization** to the constructor and `setMaxTotal`/`setDefaultMaxPerRoute` in section 4; do not create both managers in the same configuration. Builder APIs and policies may vary slightly across minor versions; pin a library version and consult its Javadoc. If using `LAX`, test limit behavior under load rather than assuming the hard formulas in section 3 always hold.

Reuse ordering modes such as `LIFO`/`FIFO` are separate from concurrency policy: they determine which idle connection is picked first, not `maxTotal` or `maxPerRoute`. Tune policies only after collecting measurements on load, latency, connection lifecycle, and upstream bottlenecks.

## 8. Connection lifecycle: idle time, TTL, and response bodies

A successfully established connection **is not guaranteed to live forever**. Servers, proxies, NATs, or load balancers may close idle connections; TLS sessions can expire; endpoints can change after DNS updates. The pool must handle aged, broken, and no-longer-useful idle connections.

Commonly confused durations:

- **Time to live (TTL):** expected maximum age of a connection from creation; prevents keeping one connection alive across too many requests for too long.
- **Max idle time:** how long a connection may remain idle before becoming eligible for removal from the pool.
- **Validate after inactivity:** re-checks an idle connection after a period of inactivity if supported by the transport; this does not eliminate all races where the server closes the connection.
- **Response/read timeout:** applies to an active attempt using a connection; not how long a connection lives in the pool.
- **Connection request timeout:** how long a request may wait to *be granted* a connection; does not control the age of a leased connection.

Connection configuration can be set on the manager:

```java
import org.apache.hc.client5.http.config.ConnectionConfig;
import org.apache.hc.core5.util.TimeValue;
import org.apache.hc.core5.util.Timeout;

manager.setDefaultConnectionConfig(ConnectionConfig.custom()
        .setConnectTimeout(Timeout.ofSeconds(2))
        .setTimeToLive(TimeValue.ofMinutes(5))
        .setValidateAfterInactivity(TimeValue.ofSeconds(5))
        .build());
```

Some connection config settings can be applied per route depending on the version's API. Example values are illustrative, **not universal defaults**. When an expired connection is detected and transitioned to closed depends on how the pool checks and cleans resources.

To clean up unused connections over long periods, enable `HttpClientBuilder` eviction mechanisms or invoke the manager's idle/expired cleanup operations at managed intervals. When enabling background eviction, ensure the client/manager is closed on application shutdown so threads and sockets are not left behind.

### Reading and closing responses determines reuse capability

A common cause of pool exhaustion is code that inspects the response status without handling/closing the entity per contract. In Classic HttpClient 5:

```java
// Recommended approach: response handler.
// The library can automatically release the response when the handler returns.
String body = client.execute(new HttpGet(
                "https://catalog.example/products/42"),
        response -> {
            int status = response.getCode();
            // Illustrative only for small text bodies; enforce size limits in practice.
            String text = response.getEntity() == null
                    ? "" : org.apache.hc.core5.http.io.entity.EntityUtils
                            .toString(response.getEntity());

            if (status < 200 || status >= 300) {
                throw new IllegalStateException(
                        "Catalog returned HTTP " + status);
            }
            return text;
        });
```

This snippet assumes `client` is an active `CloseableHttpClient`. The handler processes the response within a clear scope, and `EntityUtils.toString(...)` loads the body into RAM; **do not use this for large or unbounded responses**. In production code, validate media types, enforce size limits, and map errors appropriately.

If using `executeOpen(...)`/`CloseableHttpResponse`, close it with `try-with-resources` and handle/close the content stream. Closing a response early before the body is fully consumed may cause the connection to be closed instead of reused; that is still better than leaking resources, though choosing a suitable body-reading strategy preserves reuse.

Things to check when the pool repeatedly drains despite a fast upstream: requests stuck streaming, unclosed responses, large downloads, transactions holding threads, or handlers doing heavy CPU work before returning the connection. Pool limits only expose the bottleneck; they do not fix prolonged response lifecycles on their own.


## 9. Integrating the Apache HttpClient 5 pool with Spring `RestClient`

Spring Framework 6.1+ provides the synchronous `RestClient`; when paired with `HttpComponentsClientHttpRequestFactory`, HTTP transport runs through **Apache HttpClient 5 Classic**. Thus a `PoolingHttpClientConnectionManager` configured in this module can be shared across calls made by `RestClient`.

Example shared bean configuration:

```java
import org.apache.hc.client5.http.config.RequestConfig;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManager;
import org.apache.hc.core5.util.Timeout;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.HttpComponentsClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

@Configuration
class IntegrationHttpConfig {

    @Bean(destroyMethod = "close")
    CloseableHttpClient sharedApacheClient() {
        PoolingHttpClientConnectionManager manager =
                new PoolingHttpClientConnectionManager();

        manager.setMaxTotal(100);
        manager.setDefaultMaxPerRoute(20);

        RequestConfig requestConfig = RequestConfig.custom()
                .setConnectionRequestTimeout(Timeout.ofSeconds(1))
                .setResponseTimeout(Timeout.ofSeconds(3))
                .build();

        return HttpClients.custom()
                .setConnectionManager(manager)
                .setDefaultRequestConfig(requestConfig)
                .build();
    }

    @Bean
    RestClient catalogRestClient(CloseableHttpClient sharedApacheClient) {
        return RestClient.builder()
                .baseUrl("https://catalog.example")
                .requestFactory(new HttpComponentsClientHttpRequestFactory(
                        sharedApacheClient))
                .build();
    }
}
```

Each call to `catalogRestClient.get().uri(...).retrieve()...` creates a new HTTP request, yet those requests share the underlying HTTP client/connection manager. `destroyMethod = "close"` ensures the client closes when the Spring context stops; in this setup, the client owns the manager. If actively sharing a single manager across **multiple** `CloseableHttpClient` instances, agree on ownership and do not close the manager while another client still uses it.

Do not assume `RestClient` always uses Apache: the default request factory can vary depending on classpath libraries and Spring configuration. To control pooling, **explicitly specify the request factory** as shown.

### Do not mechanically apply Classic configuration to `WebClient`

Spring `WebClient` can use Reactor Netty, Jetty, or an Apache **async** connector. When using Reactor Netty, pooling is configured via `reactor.netty.resources.ConnectionProvider`, **not** a Classic `PoolingHttpClientConnectionManager` instance. Apache HttpClient 5 async has managers such as `PoolingAsyncClientConnectionManager` and a different I/O model. If the transport uses HTTP/2 multiplexing, one connection can carry multiple streams, so the Classic HTTP/1.1 rule of thumb “N concurrent requests need N connections” no longer applies.

Before tuning pools in a Spring application, identify which request factory/connector is **actually running**. Do not configure an Apache Classic manager expecting it to tune a `WebClient` backed by Reactor Netty.

## 10. Choosing limits from load measurements

No single `maxTotal`/`maxPerRoute` pair is optimal for every system. Base choices on traffic rate, upstream latency, bursts, upstream limits, and server resources.

Suppose a service calls `inventory.example` at an average rate of 200 requests/second and an average connection hold time of 250 ms. By Little's Law, the average number of active requests is roughly:

\[
L = \lambda W = 200 \times 0.25 = 50
\]

With **Classic HTTP/1.1**, an initial estimate might suggest around 50 active connections to handle that average load without excessive queuing. However, that number **is not directly the recommended pool size**:

- Average latency does not reflect p95/p99 or bursts; connection hold time can also exceed server processing time due to body download, decoding, or client-side delays.
- If the upstream only permits 30 concurrent calls, raising the pool to 60 will not make it handle 60 calls; throttle concurrency/rate instead.
- A pool shared across routes has a total cap; traffic from other routes must be factored in.
- Retries generate extra attempts, pushing network traffic above business call volume.
- With multiple application replicas, **total upstream load** equals all replicas combined: 10 replicas × 40 connections each can open hundreds of connections to one service.

### Practical tuning workflow

1. Set explicit bounded baselines for `maxTotal`, `defaultMaxPerRoute`, and `connectionRequestTimeout`; verify the effective values directly.
2. Run realistic load tests, including spikes and slow endpoints; measure `leased`, `available`, `pending`, acquire time, p95/p99 latency, and errors.
3. If a route frequently hits its ceiling while the upstream still has headroom and the total pool has capacity, increment **per-route** limits step by step.
4. If multiple routes need more connections and both application and upstream resources permit, consider increasing **maxTotal**; do not raise only per-route limits.
5. If the upstream becomes overloaded or `429`/`503` errors rise, lower concurrency and apply rate limiting, circuit breakers, or bulkheads instead of raising the pool further.
6. Compare outcomes via throughput, latency, error rate, and resource utilization; lock limits in deployment configuration and monitor post-release.

**Trade-off example:** A total pool of 100 with 4 routes each capped at 40 does not guarantee each route can hold 40 slots simultaneously. If strict resource guarantees per service matter, consider splitting business groups into independent clients/pools, each with its own budget. Total process connections then equal the **sum of budgets** across pools, which should be monitored centrally.

### Controlling queued requests

Classic HTTP clients commonly use threads for blocking calls. While waiting for a lease, a thread can remain occupied before any request is sent; growing `pending` counts indicate a need to bound **tasks submitted to executors** or apply application-layer backpressure. Setting `maxTotal` alone does not create a bounded queue at every layer.

Enforce concurrent call limits via semaphores/bulkheads or bounded-queue executors where appropriate; enforce an overall deadline to avoid accumulating stale work. Check which errors the client retries automatically under current settings, as simultaneous retries can trigger a “thundering herd.”

## 11. Common failure scenarios in pool configuration

| Symptom | Possible cause | How to verify and adjust |
| --- | --- | --- |
| Only one API is slow and `pending` is high | Low per-route ceiling, response holding connection too long, or slow upstream | Compare `getStats(route)`, latency, and unreleased responses |
| Multiple routes waiting even though none hit their per-route cap | Total pool saturated | Inspect `getTotalStats()`, idle connections, and other routes' demand |
| Configured `setMaxPerRoute` but behavior unchanged | Configured `HttpRoute` differs from actual route (proxy, scheme, port, tunnel) | Check route planner and query stats for the actual route |
| Connections constantly recreated, TLS handshakes rising | Creating client/manager per request, server closing keep-alive, overly short TTL/idle | Verify client lifecycle, idle times, headers/proxy, and connection churn |
| `leased` stays high despite fast server | Unclosed streaming/response entity, handler processing too long | Inspect body-reading code, response lifecycle, and thread dumps |
| `connectionRequestTimeout` yet upstream sees no requests | Pool slots exhausted during acquire | Monitor pending/acquire time; do not blame upstream |
| HTTP `Read timed out` while pool has free slots | Slow server, response never arrives, network fault | Check response timeout, upstream timing, and traces |
| Raising `maxTotal` worsens latency | Upstream overloaded or client host resource-starved | Compare p99, sockets, CPU, FDs, 429/503s, and queues |
| Many connection reset errors after deploy/restart | Stale idle connections, load balancer closing sockets, DNS changes | Tune idle/TTL; handle connection errors and safe retries |
| One tenant/route hogs resources | Shared pool lacks isolation or route override is too high | Use separate concurrency limits, per-route caps, or dedicated pools |

**Critical pitfall:** the pool manages **connections**, not whether a request succeeded or failed on the server. When a failure occurs after sending a request—especially a non-idempotent `POST`—the client must not assume it is safe to replay solely because a socket reset or timed out. Use server-supported idempotency keys, operation ID reconciliation, or UNKNOWN-state workflows.

## 12. Testing total and per-route limits

The most useful tests force the pool into **real contention**, then observe which requests proceed and which wait. Use MockWebServer, WireMock, or a custom HTTP test server; avoid relying on public services or arbitrary sleeps when latches/barriers can control ordering deterministically.

### Scenario A — hitting the per-route ceiling

Configure `maxTotal=10`, `defaultMaxPerRoute=1`, `connectionRequestTimeout=300 ms`. Create a test server that accepts the first request and holds the response incomplete so the first request keeps the connection leased. Once the server confirms receipt of the first request, fire a second request to the **same route**.

Expected results:

1. The first request reaches the server and holds the connection.
2. The second request **waits to lease**, with `pending > 0` observable during the wait window.
3. If no slot is returned before the deadline, the second request fails with an acquire timeout error.
4. The server receives the second request only if the pool actually grants a slot; if the second request times out during acquire, do not assume the server processed it.
5. Let the server finish the first request, consume/close the response, and verify `leased` drops and the connection is reused if still valid.

Avoid asserting a single exception class across all minor versions; verify the error type thrown by your specific HttpClient 5 version and clearly distinguish acquire timeouts from response timeouts.

### Scenario B — total ceiling blocking another route

Configure `maxTotal=1` and `defaultMaxPerRoute=2`, and set up **two distinct routes** (for example, two test servers on two ports). Hold one request open on route A, then send another request to route B.

Even though B has not reached its per-route limit of 2, B still **cannot acquire another concurrent connection** while the total limit of 1 is held by A (under STRICT policy). This test proves both limits operate simultaneously.

### Scenario C — per-route override

Configure `maxTotal=8`, `defaultMaxPerRoute=2`, and `setMaxPerRoute(routeA, 5)`. Use controllably slow requests on both routes:

- Route A needs 5 concurrent requests: can be granted up to 5 connections if total capacity permits.
- Route B needs 5 concurrent requests: gets at most 2 connections simultaneously; the remainder wait.
- Once 5 are active on A and 2 on B, total in use is 7; outcomes depend on actual request timing—do not infer fairness from arrival order.

The test should assert relevant limits from `getStats(route)` and server behavior, and release all held requests before finishing.

### Scenario D — unreleased body

Create a streaming endpoint sending a slow or long body. With `maxPerRoute=1`:

1. Call the API to obtain `CloseableHttpResponse` without reading to completion or closing; the second request will have to wait.
2. Add `try-with-resources` and close/consume the response, then repeat.
3. Confirm no unintended prolonged `leased` count remains. If closed early before the body is fully read, the connection may be closed and recreated, yet it will not leak.

Ensure tests use proper timeouts so they never hang indefinitely.

### Scenario E — proxy/route and abnormal network

Run a test through a configured proxy or route planner. Apply `setMaxPerRoute` to a direct route, then observe that if traffic actually routes through the proxy, the custom route stats do not match. Fix the configuration to limit the actual route. Also simulate the proxy closing idle connections, the server returning `503`, or truncated responses; confirm the pool discards broken connections and the client honors retry/idempotency contracts.

### Scenario F — STRICT vs. LAX policy

If the library version supports both policies, run the same stress test on both, measuring actual max leased connections and latency. In environments requiring strict bounds, tests must verify connection counts do not exceed granted limits under STRICT. Never set parameters by intuition from a single short run; results depend on request patterns and schedulers.


## 13. Design exercise: one client calling three services

An ordering application uses Apache HttpClient 5 Classic to call:

- `inventory.example`: typically ~250 requests/second, average response 120 ms, occasionally spiking to 900 ms; stock lookup API.
- `payment.example`: ~20 requests/second, average response 300 ms; API capable of creating financial transactions.
- `profile.example`: ~50 requests/second, average response 100 ms; buyer profile lookup.

Suppose a test configuration uses `maxTotal=64`, `defaultMaxPerRoute=8`, with overrides of 32 for inventory and 12 for payment. All three targets are assumed to be direct HTTPS routes (no proxy).

### Initial analysis

By Little's Law, estimate average concurrency from load and response time:

| Route | Average estimate `RPS × seconds` | Test limit | Notes |
| --- | ---: | ---: | --- |
| Inventory | `250 × 0.12 = 30` | 32 | Near ceiling even at average load; spikes/high latency will easily raise pending |
| Payment | `20 × 0.30 = 6` | 12 | Headroom for load growth, but must respect upstream capacity |
| Profile | `50 × 0.10 = 5` | 8 | Likely enough at average load, check peaks and p99 |
| **Total average** | **41** | **64** | Total ceiling has headroom, yet individual routes can still bottleneck |

Estimates are based on averages and exclude queues, retries, and body processing. Production settings cannot be finalized from this table alone.

Suppose during a peak, 40 inventory requests, 10 payment requests, and 20 profile requests contend for connections simultaneously. Due to per-route limits, the pool can serve at most 32 inventory, 10 payment, and 8 profile calls concurrently (50 total); the rest **wait** even though `maxTotal=64` is not exhausted. Therefore, raising `maxTotal` to 128 **will not resolve** this waiting without examining per-route ceilings.

At the same time, do not immediately raise the inventory route limit to 100: the upstream may overload when response times jump from 120 ms to 900 ms. Compare pending counts, p99 latency, error rates, and server limits, while considering timeouts and bulkheads. Payment needs its own retry and idempotency policy; do not apply inventory GET retry rules to payment POSTs.

### Practice questions

1. If only the inventory route has rising `pending` while `getTotalStats()` shows many free total slots, which limit should you check first?
2. If `maxTotal=64` and other routes together can hold all 64 leased connections, does raising `maxPerRoute(inventory)` alone guarantee extra connections?
3. Are two GET requests with different paths on the same scheme/host/port two separate routes by default?
4. If the client uses a proxy, why might `setMaxPerRoute(new HttpRoute(target), 32)` not affect actual requests?
5. If `pending=30` while `leased=8` matches the route's ceiling, have all 30 pending requests already reached the upstream?
6. If code fails to close streaming responses, will increasing the pool fix the root problem?
7. Between an acquire timeout and a response timeout on a payment POST, which error more safely indicates whether the attempt reached the server? What conditions must still be checked?

**Suggested answers:** (1) Per-route limit and connection hold time. (2) No; the total cap and other routes still contend for resources. (3) No, paths do not create separate routes on their own. (4) A route includes proxy/tunnel/layers; it must match the route planner. (5) No; pending means no connection has been granted yet. (6) No; bodies/responses must be released properly. (7) An acquire timeout on an attempt that never received a connection usually indicates that attempt was not sent over a connection, whereas a response timeout after sending can leave business outcome UNKNOWN; all prior attempts of the logical call must still be accounted for.

## 14. Checklist for implementing `PoolingHttpClientConnectionManager`

- [ ] Confirm you are using **Apache HttpClient 5 Classic**, the `org.apache.hc.client5` packages, and the actual request factory.
- [ ] Share one or a few pools with clear lifecycles; never create a new `CloseableHttpClient` per request.
- [ ] Configure both `maxTotal` and `defaultMaxPerRoute`; only override `setMaxPerRoute` based on measurements.
- [ ] Verify the real `HttpRoute`: scheme, host, port, proxy/tunnel, and routing policy.
- [ ] If strict limits are required, configure/verify the **STRICT** policy for your library version.
- [ ] Set `connectionRequestTimeout` so requests do not wait indefinitely on the pool; distinguish it from connect/response timeouts and the overall deadline.
- [ ] Read/close response entities properly; prefer response handlers where appropriate.
- [ ] Configure TTL/idle cleanup and close the client/pool on shutdown; test connection resets caused by proxies/LBs.
- [ ] Measure `leased`, `available`, `pending`, and `max` both globally and per route; track p95/p99, retries, threads, and upstream saturation.
- [ ] Bound concurrency and queues at the application layer; avoid raising connections when the upstream is already overloaded.
- [ ] Test hitting per-route limits, total limits, route overrides, unclosed responses, and interrupted networks.
- [ ] For side-effecting operations, design retries/idempotency per API contract without equating timeouts with business failures.
- [ ] If using Spring, explicitly configure `HttpComponentsClientHttpRequestFactory` with `RestClient`; do not misapply a Classic manager to a Reactor Netty or Apache async `WebClient`.

### References

- [Apache HttpComponents Client 5](https://hc.apache.org/httpcomponents-client-5.5.x/) — versioned documentation and Javadoc for Apache HttpClient 5.
- [Apache HttpClient 5 Javadoc: PoolingHttpClientConnectionManager](https://hc.apache.org/httpcomponents-client-5.5.x/current/httpclient5/apidocs/org/apache/hc/client5/http/impl/io/PoolingHttpClientConnectionManager.html) — total/per-route limits, stats, and connection manager lifecycle.
- [Apache HttpClient 5 Javadoc: RequestConfig](https://hc.apache.org/httpcomponents-client-5.5.x/current/httpclient5/apidocs/org/apache/hc/client5/http/config/RequestConfig.html) — connection request timeout, response timeout, and request options.
- [Apache HttpClient 5 Javadoc: ConnectionConfig](https://hc.apache.org/httpcomponents-client-5.5.x/current/httpclient5/apidocs/org/apache/hc/client5/http/config/ConnectionConfig.html) — connect timeout, TTL, and validate-after-inactivity.
- [Apache HttpComponents Core 5](https://hc.apache.org/httpcomponents-core-5.3.x/) — `HttpHost`, `PoolStats`, `Timeout`, and pool policies.
- [Spring Framework — REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html) — `RestClient`, client request factories, and Apache HttpClient integration.
- [Spring Framework — WebClient](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html) — reactive HTTP connectors, distinguishing Classic and async transports.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112) — HTTP/1.1 protocol, connection persistence, and message framing.
