# Total, Per-Host, and Per-Route Connection Limits

## 1. The problem: using a connection pool to protect both client and upstream

An integration application often calls multiple services concurrently: catalog, payments, shipping, authentication, and partner systems. For each HTTP call, the client may need a DNS lookup, TCP connection setup, TLS handshake, sending the request, waiting for the response, and reading the response body. Constantly opening new connections consumes CPU, sockets, TLS handshakes, and latency. **Connection pooling** retains eligible connections for reuse.

However, "having a pool" does not mean the system is safe under high load. Consider an application sending 200 requests to a partner service that can only sustain 10 concurrent HTTP/1.1 connections:

- A pool without proper limits can open too many sockets, exhausting file descriptors or overloading the upstream.
- A bounded pool that does not cap waiting requests can hold hundreds of threads or `Mono`s waiting for a connection.
- A pool with **per-host** limits where distinct hostnames point to the same backend cluster can exceed the cluster's overall quota.
- A pool with **per-route** limits counts paths through proxies/tunnels by route key; a route is not synonymous with a URL path.
- Limiting TCP connections cannot replace limiting **HTTP/2 streams**, logical requests, or request rates.

This lesson belongs to the **Connections and Pooling** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module. The goal is to design reliable HTTP clients for service integration, connecting knowledge of URIs, headers, HTTP methods, responses, authentication, timeouts, retries, connection management, observability, and abnormal network testing.

**After this lesson**, you will be able to:

1. Distinguish **total**, **per-host**, and **per-route** connection limits, **idle** limits, and **concurrent call** limits.
2. Calculate how many connections can be allocated under two-level total/per-route limits and explain why queues can still grow when global slots remain available.
3. Configure Apache HttpClient 5's `PoolingHttpClientConnectionManager`, including total connections, default per-route, and specific route overrides.
4. Understand the model differences across Reactor Netty, OkHttp, JDK HttpClient, and Spring HTTP clients.
5. Combine pool caps with acquisition timeouts, business deadlines, backpressure, retry budgets, resource cleanup, and observability.
6. Run controlled tests covering multi-host, proxy route, pool saturation, and network failure scenarios.

**Version scope:** examples use Java 17, Spring Framework 6.x, Apache HttpClient 5.x, Reactor Netty 1.x, OkHttp 4.x/5.x, and JDK HttpClient. API names and defaults may vary across versions, especially for HTTP/2; always check your actual dependency versions before deploying.

## 2. First, distinguish five types of limits

| Concept | Counting unit | Meaning | Not synonymous with |
|---|---|---|---|
| **Max total connections** | TCP/TLS connections or pool entries per transport | Maximum connections managed by **one connection manager** across routes in its scope | Total calls across the entire app or cluster |
| **Max connections per route** | Connections belonging to an `HttpRoute` key | Maximum connections following a specific route | URL paths or business endpoints |
| **Max connections per host** | Connections to a remote host/destination as defined by the library | Protects pooling for a destination identified by hostname/port or another host key | Total across hosts; quota per IP/tenant |
| **Max idle connections** | **Idle** connections retained in cache/pool | Resource footprint when no request is actively using the socket | Limit on active connections |
| **Max concurrent requests/streams** | Logical HTTP calls or HTTP/2 streams | Controls the amount of in-flight work | TCP socket count; requests/second |

**Key takeaway:** do not take a number from one API and assign it to a different concept. For example, OkHttp's `ConnectionPool(5, ...)` primarily specifies **5 retained idle connections**, not "only 5 calls may run." Conversely, Apache HttpClient 5's `setMaxConnPerRoute(5)` limits connections per route for that connection manager.

### 2.1. What is a "connection"?

In HTTP/1.1, a connection normally serves one active request/response at a time. Reuse occurs after the response body is consumed/closed and the connection qualifies for keep-alive.

In HTTP/2, multiple request/response **streams** can concurrently share a single TCP/TLS connection. Therefore, 4 connections can still carry far more than 4 concurrent HTTP requests. Concurrency also depends on the stream limit advertised by the server and how the HTTP client implements HTTP/2 pooling.

In HTTP/3, the transport is no longer TCP/TLS in the HTTP/1.1 and HTTP/2 sense; concepts around "sockets/TCP connections" must be interpreted in terms of the implementation's QUIC transport. This lesson focuses on common HTTP/1.1 and HTTP/2 configurations.

### 2.2. Whose "total"?

`maxTotal=50` typically applies only to **one** connection manager or pool instance—not to:

- Multiple client beans each having their own pool.
- Multiple JVM processes, containers, or pods.
- A load balancer/gateway sitting in front of multiple services.
- Multiple different HTTP client libraries used side-by-side in the same application.

If you have 5 pods and each pod opens up to 50 connections, the theoretical total can reach **250 connections** to the upstream (excluding sidecars, proxies, and other applications). Cluster-wide quotas require capacity planning and enforcement at gateways, rate limiters, service meshes, or shared coordination mechanisms.

## 3. How does a host differ from a route?

### 3.1. Host in a URL

A URI contains the following components:

```text
https://api.example:443/catalog/books/42?lang=vi
^^^^^   ^^^^^^^^^^^ ^^^ ^^^^^^^^^^^^^^^^^ ^^^^^^^
scheme     hostname port       path           query
```

A "host" at the DNS/URL level is typically the hostname such as `api.example`; in many pools, the **remote destination (remote address)** is the combination of hostname and port. A library may also factor in the scheme or other attributes when deciding whether a connection is eligible for reuse.

`/catalog/books` and `/billing/payments` on the same host, scheme, and port can compete for the same destination's connections. If a system uses an API gateway sharing one hostname, a "per-host" quota can lump together unrelated business services.

### 3.2. A route is an HTTP transport path

In Apache HttpClient 5, `HttpRoute` describes the **connection path** to a target host, which may include:

- Target host: scheme/hostname/port.
- Proxy or proxy hop chain, when present.
- Local bind address, if specified.
- Whether the connection is secure/TLS.
- Tunneling (such as HTTP CONNECT through a proxy) and appropriate layering.

**A route is not an HTTP endpoint path.** Requests to `https://api.example/books/1` and `https://api.example/books/2` usually belong to the same direct route. Conversely, the same target hostname can take different routes if the proxy path or local address differs.

```mermaid
flowchart LR
    A["HTTP client application"] --> B{"Select network route"}
    B -->|"Direct"| C["https://catalog.example:443"]
    B -->|"HTTPS via proxy"| D["proxy.internal:8080"]
    D --> E["CONNECT catalog.example:443"]
    B -->|"Direct"| F["https://billing.example:443"]
    C --> G["Route A: direct catalog"]
    E --> H["Route B: proxied catalog"]
    F --> I["Route C: direct billing"]
```

In this model, a `per-route` quota on the manager can apply **separately** to A, B, and C even though the first two routes share the same target hostname. At the same time, all three routes compete for the manager's shared `maxTotal`.

### 3.3. Why aren't IP and host sufficient to define quotas?

- Two hostnames pointing to the same IP may be counted as **two destinations/routes**; per-host quotas do not automatically cap total load to that backend IP.
- DNS round-robin can map one hostname to multiple IPs; depending on the library, they may still share the same logical pool key.
- A shared proxy can become a bottleneck even though the pool sees many distinct target routes.
- HTTP/2 connection coalescing can reuse one connection across multiple origins if TLS, certificate, DNS/route, and implementation conditions are met. Do not assume one connection only ever serves one hostname.
- An API gateway serving multiple endpoints on one origin may need a **bulkhead per business service** distinct from the per-origin limit.

Therefore, clarify whether the requirement is to cap **sockets to a route**, **requests to an upstream logical service**, or **requests/second per partner quota** before choosing a configuration.

## 4. How do the two limit levels work together?

A pool supporting total and per-route limits will only grant an additional connection when capacity remains under **both** conditions. For route `r`, the simplified model is:

\[
C_{\mathrm{total}} \le M_{\mathrm{total}}
\]

\[
C_r \le M_r
\]

Where `C` is the number of connections within the scope being measured, and `M` is the configured limit. Idle connections may still be retained by the pool and counted toward managed capacity; when needed, the pool can evict idle connections according to policy to allocate capacity to another route. Connection selection, eviction, and fairness depend on the implementation.

**Note:** these inequalities describe the intent of a **STRICT** pool policy. Some libraries such as Apache also offer a `LAX` policy with looser enforcement characteristics; do not infer a hard absolute cap if you deliberately choose `LAX` mode.

### 4.1. Example: per-route limit blocks before total limit

Configuration:

- `maxTotal = 20`.
- `defaultMaxPerRoute = 6`.
- There are 15 calls to the Catalog route, 10 calls to Billing, and 6 calls to Shipping.
- Illustrated for HTTP/1.1, where each call holds one connection during execution, and the pool starts with no idle connections.

| Route | Calls needing execution | Max connections per route | Active connections once fully allocated | Minimum waiting calls |
|---|---:|---:|---:|---:|
| Catalog | 15 | 6 | 6 | 9 |
| Billing | 10 | 6 | 6 | 4 |
| Shipping | 6 | 6 | 6 | 0 |
| **Total** | **31** | — | **18** | **13** |

Even though the total limit is 20 and only 18 connections are used, Catalog and Billing must still wait because each route has hit its limit of 6. **The two remaining global slots do not grant extra capacity to a route that is already full.**

If a request to a fourth route arrives, it can make use of the remaining global capacity, depending on pool state and scheduling.

### 4.2. Example: total limit blocks before per-route limit

Configuration:

- `maxTotal=10`.
- `defaultMaxPerRoute=8`.
- Catalog and Billing each have 8 HTTP/1.1 calls.

If Catalog already holds 8 connections, Billing can only be granted 2 connections even though Billing's own per-route limit is 8. The remaining 6 Billing calls must wait. This is **horizontal contention between routes** for the shared global resource.

Administrators must inspect both **pending per-route** and **pending total**. Increasing per-route does not help when total is already saturated; increasing total does not help when a specific route has hit its per-route limit.

### 4.3. Overriding a specific route

Some upstreams are slower or have smaller quotas than other services. You can set a default per-route of 12 while restricting the payment route to just 4 connections. Then:

- The Payment route is capped at 4 connections even while global capacity remains.
- Other routes can still use up to the default of 12 within the total budget.
- If Payment responds slowly, Payment calls wait, without consuming every socket in the pool via unbounded connection growth.

To protect a downstream by true logical request count, a separate admission/concurrency limit is still needed at the business layer, especially when HTTP/2 multiplexing is involved.

## 5. Pool connection lifecycle and types of queues

```mermaid
flowchart TD
    A["Application issues HTTP call"] --> B["Optional admission limit / bulkhead"]
    B --> C["Request connection lease/acquire"]
    C --> D{"Suitable idle connection available?"}
    D -->|Yes| E["Reuse connection"]
    D -->|No| F{"Total and per-route capacity left?"}
    F -->|Yes| G["DNS / TCP / TLS establish new connection"]
    F -->|No| H["Pool pending acquire queue"]
    H --> I{"Granted before acquire timeout?"}
    I -->|Yes| E
    I -->|No| J["Pool acquisition timeout/error"]
    G --> K["HTTP exchange"]
    E --> K
    K --> L["Receive and consume/close response body"]
    L --> M{"Connection healthy and reusable?"}
    M -->|Yes| N["Release to idle pool"]
    M -->|No| O["Close connection"]
    N --> P["Idle TTL/eviction"]
```

There can be **multiple sequential queues**, which must not be confused:

1. Business/worker executor queue.
2. Logical-request admission/bulkhead queue.
3. Pool connection lease waiting queue.
4. Event-loop task queue or HTTP/2 stream availability queue, depending on the implementation.
5. Server-side processing queue.

A "slow" request may **never have gone out onto the network** because it was waiting for a connection. Therefore, merely increasing `connectTimeout` will not fix a `connectionRequestTimeout` that is too short, or an upstream that is already saturated.

### 5.1. Leased, available, and pending

In Apache HttpClient classic pools, these metrics generally mean:

- **Leased:** connections currently checked out to callers for use.
- **Available:** idle connections eligible for reuse if suitable.
- **Pending:** requests waiting to be granted a connection.
- **Max:** configured limit for the measured scope.

With classic HTTP/1.1, `leased` is typically close to the number of network exchanges holding connections, though it does not equal end-to-end service requests if queues or retries exist. With HTTP/2 or reactive pools, stream concurrency must also be examined; do not apply the same `1 connection = 1 call` assumption.

### 5.2. When responses are not closed

In a blocking client, a connection can stay held if the response body has not been read or closed. This is a common reason for high `leased` and low `available` even after the upstream has already sent status and headers.

Instead, process responses within a scoped cleanup:

```java
// Response handler automatically ensures response resources are released.
int status = httpClient.execute(
    new HttpGet("https://catalog.example/api/books"),
    response -> {
        int code = response.getCode();
        HttpEntity entity = response.getEntity();
        if (entity != null) {
            EntityUtils.consume(entity);
        }
        return code;
    }
);
```

This is a lifecycle example that retrieves only the status and releases the body—**not** a pattern for discarding business data. In Apache HttpClient 5, `execute(request, responseHandler)` overloads automatically handle releasing the response; `executeOpen(...)` is an API for special cases where the application needs to keep the response open and must manage closing it manually. In Spring `RestClient`/`RestTemplate`, standard response extractors manage the lifecycle, while custom streaming/callbacks must still release resources properly.

## 6. Apache HttpClient 5: clearest total and per-route configuration

Apache HttpClient 5 is an intuitive example because `PoolingHttpClientConnectionManager` manages both total and per-route limits. It fits well when a Spring `RestClient` or `RestTemplate` application uses `HttpComponentsClientHttpRequestFactory`.

### 6.1. Creating a manager with strict limits

```java
import java.time.Duration;

import org.apache.hc.client5.http.HttpRoute;
import org.apache.hc.client5.http.config.RequestConfig;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManager;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManagerBuilder;
import org.apache.hc.core5.http.HttpHost;
import org.apache.hc.core5.pool.PoolConcurrencyPolicy;
import org.apache.hc.core5.util.Timeout;

PoolingHttpClientConnectionManager manager =
    PoolingHttpClientConnectionManagerBuilder.create()
        .setPoolConcurrencyPolicy(PoolConcurrencyPolicy.STRICT)
        .setMaxConnTotal(60)
        .setMaxConnPerRoute(12)
        .build();

// Dedicated override for direct route to partner.example:443.
HttpRoute partnerRoute = new HttpRoute(
    new HttpHost("https", "partner.example", 443)
);
manager.setMaxPerRoute(partnerRoute, 4);

RequestConfig requestConfig = RequestConfig.custom()
    .setConnectionRequestTimeout(Timeout.ofSeconds(1))
    .setResponseTimeout(Timeout.ofSeconds(3))
    .build();

CloseableHttpClient apacheClient = HttpClients.custom()
    .setConnectionManager(manager)
    .setDefaultRequestConfig(requestConfig)
    .build();
```

**Meaning of each parameter:**

- `setPoolConcurrencyPolicy(STRICT)` requires the policy to strictly enforce pool limits rather than assuming every policy acts as a hard cap.
- `setMaxConnTotal(60)` sets the manager's total connection budget.
- `setMaxConnPerRoute(12)` sets the default maximum of 12 connections per route.
- `setMaxPerRoute(partnerRoute, 4)` overrides that specific route down to 4.
- `setConnectionRequestTimeout(1s)` limits how long a caller **waits for a lease from the pool**, distinct from TCP connect timeout.
- `setResponseTimeout(3s)` configures the response timeout per Apache HTTP client semantics; it is not an overall business deadline.

The code above does **not** yet set connect timeout or TLS handshake timeout; those must be added to `ConnectionConfig`/`SocketConfig`/`TlsConfig` or the corresponding transport config for your version. Do not use `responseTimeout` to replace an overall deadline spanning queues, redirects, retries, and business processing.

### 6.2. Overriding the exact actual route, especially with proxies

Suppose real requests go through an internal proxy. A route constructed via `new HttpRoute(new HttpHost("https","partner.example",443))` is a **direct route**; it will not necessarily match the route the client builds when using an HTTP CONNECT proxy.

Therefore, the override must use an **`HttpRoute` matching the actual path** (target, proxy, tunnel, TLS, and other attributes) or configure a per-route resolver if supported by your version. If configured with the wrong route, requests may still fall back to the default per-route limit of 12 and the override of "4" will have no effect.

Verify using:

- The HTTP route produced by the route planner / proxy configuration.
- Pool stats keyed by the routes actually appearing at runtime.
- Stub/proxy tests sending concurrent requests and observing leased connection counts.
- Comparing routes reported in metrics against the route passed to `setMaxPerRoute`.

### 6.3. Wiring into Spring RestClient

In Spring, manage the connection manager and underlying `HttpClient` according to the **application lifecycle**, never creating new ones per method:

```java
@Configuration(proxyBeanMethods = false)
class HttpClientConfig {

    @Bean(destroyMethod = "close")
    CloseableHttpClient apacheHttpClient() {
        PoolingHttpClientConnectionManager manager =
            PoolingHttpClientConnectionManagerBuilder.create()
                .setPoolConcurrencyPolicy(
                    PoolConcurrencyPolicy.STRICT)
                .setMaxConnTotal(60)
                .setMaxConnPerRoute(12)
                .build();

        manager.setMaxPerRoute(
            new HttpRoute(
                new HttpHost("https", "partner.example", 443)),
            4);

        RequestConfig requestConfig = RequestConfig.custom()
            .setConnectionRequestTimeout(
                Timeout.ofSeconds(1))
            .setResponseTimeout(
                Timeout.ofSeconds(3))
            .build();

        return HttpClients.custom()
            .setConnectionManager(manager)
            .setDefaultRequestConfig(requestConfig)
            .build();
    }

    @Bean
    RestClient catalogRestClient(
            CloseableHttpClient apacheHttpClient) {
        return RestClient.builder()
            .baseUrl("https://catalog.example")
            .requestFactory(
                new HttpComponentsClientHttpRequestFactory(
                    apacheHttpClient))
            .build();
    }
}
```

Required Spring imports include `@Configuration`, `@Bean`, `RestClient`, and `HttpComponentsClientHttpRequestFactory`. This is an illustrative setup: projects should define bean names/qualifiers and lifecycle ownership clearly, avoiding accidentally creating duplicate `CloseableHttpClient` beans with overlapping policies.

**Lifecycle:** the `CloseableHttpClient` bean is closed when the Spring context stops, thereby closing resources owned by this HTTP client/connection manager. Never call `apacheHttpClient.close()` after individual API requests.

### 6.4. Sharing a manager across RestTemplate or OpenFeign

`RestTemplate` and `RestClient` merely orchestrate the HTTP API; connection limits live in the **request factory/backend**. If two Spring clients use the same `CloseableHttpClient`/manager, they share that manager's global and per-route quotas.

With OpenFeign, behavior depends on the Feign transport selected. If using Apache HttpClient 5 via the official integration and configured with the same connection manager, limits come from that manager. If switched to OkHttp or another default client, Apache's `setMaxConnTotal` settings do not automatically apply.

**Never** configure `maxTotal` on one Apache bean and assume every HTTP call in the JVM flows through that bean.

### 6.5. Observing pool stats

```java
import org.apache.hc.core5.pool.PoolStats;

PoolStats total = manager.getTotalStats();

int leased = total.getLeased();
int available = total.getAvailable();
int pending = total.getPending();
int max = total.getMax();

PoolStats partner = manager.getStats(partnerRoute);
```

These counters are snapshots at the moment they are read and may change immediately afterward. Use cardinality-bounded metrics/gauges per host/route and time-series data for diagnosis rather than reading once at error time.

Diagnostic patterns:

- `leased` near `max`, `pending` rising: **pool saturation** or response bodies being held open too long.
- `available` high on other routes, `pending` high on the partner route: a **per-route cap** is likely causing waits, not a lack of global capacity.
- `leased` fails to drop after responses finish: check body cleanup and incomplete calls.
- Pool has plenty of connections yet upstream returns 503: the downstream may be overloaded; increasing `total` can make things worse.

## 7. Reactor Netty: maxConnections usually applies per remote host

Spring `WebClient` backed by Reactor Netty pools via `ConnectionProvider`. In Reactor Netty 1.x reference documentation, a shared provider creates a fixed pool **per remote host**, typically understood as hostname + port. Therefore, `maxConnections(20)` normally means **20 connections per destination pool**, not a hard cap of 20 TCP connections across all hostnames managed by the provider.

### 7.1. Configuring ConnectionProvider

```java
ConnectionProvider partnerProvider =
    ConnectionProvider.builder("partner-http")
        .maxConnections(12)
        .pendingAcquireMaxCount(24)
        .pendingAcquireTimeout(Duration.ofSeconds(1))
        .maxIdleTime(Duration.ofSeconds(20))
        .maxLifeTime(Duration.ofMinutes(5))
        .build();

HttpClient nettyHttpClient = HttpClient.create(partnerProvider)
    .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 800)
    .responseTimeout(Duration.ofSeconds(3));

WebClient partnerClient = WebClient.builder()
    .baseUrl("https://partner.example")
    .clientConnector(
        new ReactorClientHttpConnector(nettyHttpClient))
    .build();
```

Meaning:

- `12` is the active connection capacity **per destination pool** in typical Reactor Netty configurations.
- `24` is the number of acquire requests **allowed to queue** once that destination's pool reaches capacity.
- Wait up to 1 second to acquire, then fail if no slot becomes available.
- `maxIdleTime` and `maxLifeTime` help avoid keeping connections around too long.
- Connect and response timeouts cover network stages distinct from acquire timeout.

**Do not** claim that a `ConnectionProvider` with `maxConnections(12)` guarantees total connections across all hosts will never exceed 12. If `WebClient` calls three remote addresses and each destination allocates up to 12 connections, the overall total can exceed 12.

### 7.2. Spring lifecycle for custom providers

The snippet above illustrates the mechanism. In a real application, a custom provider must be disposed when no clients use it any longer. For example, exposing the provider as a Spring bean:

```java
@Bean(destroyMethod = "dispose")
ConnectionProvider partnerConnectionProvider() {
    return ConnectionProvider.builder("partner-http")
        .maxConnections(12)
        .pendingAcquireMaxCount(24)
        .pendingAcquireTimeout(Duration.ofSeconds(1))
        .build();
}
```

Pass this bean into the shared connector/`WebClient`. **Never dispose the provider after each request**, because other HTTP exchanges may still be using it. If you want Spring to manage both event loops and providers at the `ApplicationContext` level, use `ReactorResourceFactory` with the appropriate global/non-global policy and verify how it interacts with Spring Boot auto-configuration.

### 7.3. HTTP/2 has distinct pool and stream semantics

With HTTP/2, Reactor Netty manages HTTP/2 connections and streams differently from HTTP/1.1. It can open multiple streams on a single connection and exposes HTTP/2-level settings such as max concurrent streams.

Therefore:

- `maxConnections=12` does not simply equate to "at most 12 running requests."
- A low total connection count **does not prove** low concurrency.
- Peer-advertised stream limits can cause queuing or trigger opening additional connections depending on the implementation.
- Enforcing a hard cap of 12 logical calls to a partner requires bulkhead/admission logic, not just provider configuration.

### 7.4. Limiting by logical upstream

If three domain names `a.partner.example`, `b.partner.example`, and `c.partner.example` actually share a single partner quota, apply **one quota at the service adapter** covering all three hostnames. Per-destination connection caps do not inherently understand that business grouping.

Similarly, if a single gateway hostname serves both catalog and billing with different SLOs, a per-host pool cap alone can allow catalog traffic to starve billing. Consider per-logical-service bulkheads or separate connection providers with clear ownership.

## 8. OkHttp: ConnectionPool and Dispatcher are not maxTotal/perRoute

OkHttp is frequently misunderstood in discussions about "max connections per host."

### 8.1. ConnectionPool controls idle retention

```java
ConnectionPool connectionPool =
    new ConnectionPool(8, 5, TimeUnit.MINUTES);

OkHttpClient okHttpClient = new OkHttpClient.Builder()
    .connectionPool(connectionPool)
    .build();
```

`8` specifies the **maximum number of idle connections to retain**, not "at most eight active connections" or "at most eight requests." Under rising load, OkHttp can open more active connections as demanded by traffic and transport conditions.

### 8.2. Dispatcher limits asynchronous calls

```java
Dispatcher dispatcher = new Dispatcher();
dispatcher.setMaxRequests(40);
dispatcher.setMaxRequestsPerHost(8);

OkHttpClient client = new OkHttpClient.Builder()
    .connectionPool(connectionPool)
    .dispatcher(dispatcher)
    .build();
```

These numbers limit the **asynchronous calls scheduled to run** via `enqueue()` within the dispatcher's scope, both globally and per hostname. They are **not** active connection limits and do not apply the same way to synchronous `execute()` calls.

For example, if 50 threads directly call `execute()` targeting the same hostname, `maxRequestsPerHost=8` **does not automatically prevent** 50 logical calls from running concurrently. An application-layer concurrency gate or a transport/architecture with explicit quotas is needed.

`maxRequestsPerHost` keys on the URL hostname in dispatcher logic, not Apache's `HttpRoute`. Different hostnames pointing to the same backend will not share a per-host call cap. With HTTP/2, multiple async calls can share one connection; the dispatcher limit remains a **call** limit, not a stream/socket cap.

### 8.3. What if you need a hard max on total active connections?

OkHttp does not provide a direct configuration pair equivalent to `PoolingHttpClientConnectionManager.setMaxConnTotal` and `setMaxConnPerRoute` across all calls. If a business requirement states "never send more than N concurrent requests to the partner," wrap **both sync and async paths** with a semaphore/bulkhead (with proper lifecycle release), or choose an HTTP client/backend that supports hard connection caps.

Do not try to repurpose `maxIdleConnections` as a concurrency protection mechanism.

## 9. JDK HttpClient: keep-alive pool size is not a hard active cap

JDK `java.net.http.HttpClient` is the built-in option in modern Java:

```java
HttpClient client = HttpClient.newBuilder()
    .connectTimeout(Duration.ofMillis(800))
    .version(HttpClient.Version.HTTP_2)
    .build();
```

Applications should reuse `HttpClient` rather than creating a new instance per call.

A common OpenJDK/Oracle implementation property is:

```text
jdk.httpclient.connectionPoolSize
```

According to Java SE documentation, this limits the number of connections retained in the **HTTP/1.1 keep-alive cache**. A value of `0` usually means an unlimited cache; it does **not** mean "max active TCP connections process-wide = 0," nor is it a per-route configuration like Apache's.

Do not set:

```text
-Djdk.httpclient.connectionPoolSize=5
```

and claim JDK HttpClient will limit concurrent HTTP requests to 5. With `sendAsync()` or multiple threads calling `send()`, concurrency must be bounded at the caller layer if required. Implementation-specific JVM system properties can also vary in semantics or read-time behavior across versions; do not treat them as a standard runtime load-throttling API.

## 10. Quick comparison across HTTP clients

| Library/configuration | "Total connections" | "Per host/route" | Waiting queue | Notes |
|---|---|---|---|---|
| Apache HttpClient 5 `PoolingHttpClientConnectionManager` | `setMaxConnTotal` on manager; use `STRICT` for hard cap | `setMaxConnPerRoute` and `setMaxPerRoute(HttpRoute, n)` | Waits for lease, bounded by connection-request timeout | Route includes target/proxy; not URL path |
| Reactor Netty `ConnectionProvider` | `maxConnections` is usually **per remote-destination pool**, not total across all hosts | Remote host/address key (usually hostname+port) | `pendingAcquireMaxCount`, `pendingAcquireTimeout` | Separate stream semantics under HTTP/2 |
| OkHttp `ConnectionPool` | `maxIdleConnections` **idle only** | Not a hard active per-route cap | Does not replace admission control | Dispatcher limits async calls, not connections |
| OkHttp `Dispatcher` | `maxRequests` for async calls | `maxRequestsPerHost` per async hostname | Queued async calls, not bounded admission by default | `execute()` is not gated like `enqueue()` |
| JDK `HttpClient` | No public pool cap pair equivalent to Apache in builder | No per-route API equivalent in builder | Caller must enforce limits if hard quota is needed | `connectionPoolSize` refers to HTTP/1.1 idle cache |
| Spring `RestClient` / `RestTemplate` | Depends on `ClientHttpRequestFactory` | Depends on backend | Depends on backend | Spring API itself is not a pool manager |
| Spring `WebClient` | Depends on `ClientHttpConnector` | Depends on Reactor Netty/Jetty/... | Depends on backend/reactive pipeline | Non-blocking does not mean unbounded concurrency is safe |
| Spring Cloud OpenFeign | Depends on Feign `Client` backend | Depends on backend | Depends on backend | Declarative interface does not enforce physical quotas |

These rows describe common scopes, **not absolute rules for every version/transport**. For wrapper frameworks, verify the concrete backend before defining SLOs or reading metrics.

## 11. Need a hard quota for logical calls: add admission/bulkhead

If the Partner API contract states "no more than 6 concurrent requests per application instance," socket limits alone are insufficient under HTTP/2 or when retries occur. Enforce the quota before executing the HTTP call.

### 11.1. Blocking example using two Semaphores

```java
public final class PartnerGateway {
    private final RestClient restClient;
    private final Semaphore globalSlots =
        new Semaphore(24, true);
    private final Semaphore partnerSlots =
        new Semaphore(6, true);

    public PartnerGateway(RestClient restClient) {
        this.restClient = restClient;
    }

    public BookDto loadBook(String id) {
        if (!globalSlots.tryAcquire()) {
            throw new BulkheadFullException("all-upstreams");
        }

        boolean partnerAcquired = false;
        try {
            partnerAcquired = partnerSlots.tryAcquire();
            if (!partnerAcquired) {
                throw new BulkheadFullException("partner");
            }

            return restClient.get()
                .uri("/api/books/{id}", id)
                .retrieve()
                .body(BookDto.class);
        } finally {
            if (partnerAcquired) {
                partnerSlots.release();
            }
            globalSlots.release();
        }
    }
}
```

`BookDto` and `BulkheadFullException` are application-defined types. `tryAcquire()` here **rejects early** without creating a waiting queue. If bounded waiting is desired, use `tryAcquire(timeout, TimeUnit)` and handle interrupts, deadlines, and acquisition ordering carefully to avoid holding a global slot uselessly.

**Especially important:** every code path must go through the same gateway. If another controller calls `RestClient` directly bypassing the semaphore, the quota no longer covers the entire application. This limits **logical calls within one JVM**, and does not automatically aggregate across all pods.

### 11.2. Reactive example: acquire at subscription time

In reactive code, do not acquire a permit at **Mono creation time** and release when subscription ends, because the publisher might never be subscribed to or might be subscribed to multiple times. Use `Mono.defer`:

```java
private final Semaphore partnerSlots =
    new Semaphore(6, true);

public Mono<BookDto> loadBook(String id) {
    return Mono.defer(() -> {
        if (!partnerSlots.tryAcquire()) {
            return Mono.error(
                new BulkheadFullException("partner"));
        }

        return partnerWebClient.get()
            .uri("/api/books/{id}", id)
            .retrieve()
            .bodyToMono(BookDto.class)
            .doFinally(signal -> partnerSlots.release());
    });
}
```

`doFinally` runs on completion, error, or cancellation. Each subscription gets its own acquire/release pair. In production, consider fairness, schedulers, non-blocking rate limiters, metrics, and context propagation; a Java `Semaphore` can work for non-blocking `tryAcquire`, though it does not replace a full reactive admission solution.

### 11.3. Concurrency limits do not replace rate limits

If an upstream limits **100 requests/second** rather than 6 in-flight requests, a time-window rate limiter is required. Six HTTP/2 streams can complete rapidly and emit thousands of requests/second. Conversely, a 100 requests/second rate limiter does not necessarily stay below 6 concurrent requests if latency spikes.

A reliable system may require **three guardrails**:

- Rate limit per partner contract.
- Concurrency/bulkhead per logical request.
- Connection pool caps and acquire timeouts for transport resources.

Each guardrail serves a distinct purpose; configuring one does not solve the other two.

## 12. How to choose the numbers?

There is no universal "maxTotal=100 is best" for every service. Start from real measurements:

1. **Traffic demand:** requests/second, bursts, route/host counts, concurrent callers.
2. **Latency:** p50, p95, p99 per upstream and endpoint.
3. **Upstream capacity:** connection limits, concurrent requests, request rate, maximum streams.
4. **Local resources:** file descriptors, ephemeral ports, memory, thread pools, event-loop CPU.
5. **Protocol type:** HTTP/1.1, HTTP/2, and multiplexing levels.
6. **Body lifecycle:** streaming, large downloads, SSE, and connection hold times.
7. **Retries and redirects:** increase the ratio of attempts/exchanges to logical operations.

### 12.1. Little's Law for initial estimation

For a stable system, the average relationship is:

\[
L = \lambda \times W
\]

Where:

- `L` is the average concurrent work within the measured scope.
- `\lambda` is the average throughput (requests/second).
- `W` is the average time a request spends in that scope (seconds).

For example, an upstream receiving 120 requests/second where each call takes an average of 0.15 seconds requires on average roughly:

\[
120 \times 0{,}15 = 18 \text{ concurrent requests}
\]

The number **18** represents average concurrency, **not automatically 18 TCP connections**. HTTP/1.1 may be closer than HTTP/2, while queuing and retries affect actual duration. Always load test with bursts and p95/p99; never pick a cap solely from averages.

### 12.2. Raising pool size does not guarantee faster performance

Suppose an upstream begins slowing down above 10 concurrent requests. Raising per-route from 10 to 30 can either:

- Increase throughput if the upstream still had spare capacity and the pool was genuinely the bottleneck.
- **Or** cause longer server queues, higher p99, 503s, and retry storms if the upstream is already saturated.

Plot **throughput vs. concurrency**, tail latency, and error rate to find the optimal threshold. When response latency climbs sharply while throughput stays flat, you should typically **limit admission** instead of endlessly raising `maxTotal`.

### 12.3. Choosing total and per-route intentionally

If three upstreams have peak demands of 10, 8, and 4 HTTP/1.1 connections respectively, you might start testing with:

- Global total around the sum of demands plus reasonable headroom within local resource limits.
- Default per-route not exceeding the weakest upstream's capacity if left un-overridden.
- Specific overrides for partners with smaller quotas.
- Connection request timeout shorter than the overall business deadline.
- Bounded admission limits so threads do not wait indefinitely in the pool.
- Fault testing where one upstream stalls while the other two remain healthy.

Do not use the combined demand across all pods to set the limit on every single pod. Calculate **quota per instance** based on replica counts and autoscaling bounds.

## 13. Layered timeouts and response when the pool saturates

### 13.1. Four durations that are commonly confused

| Stage | Timeout to examine | If expired |
|---|---|---|
| Waiting for pool lease/acquire | `connectionRequestTimeout` or `pendingAcquireTimeout` | Request may not have opened a socket or sent HTTP |
| TCP connect | Connect timeout | Failed during connection establishment |
| TLS handshake | TLS/handshake timeout depending on transport | Failed to establish secure channel |
| Receiving response headers/body | Response/read timeout | Server/network slow or body stalled |
| Total business operation | Business deadline/call timeout | May span queues, retries, decoding, and other work |

A "timeout" error should record the **stage** whenever possible. Retrying a request that failed `pendingAcquire` due to pool saturation pushes yet another request into the queue and makes recovery harder.

### 13.2. Deadline calculation example

Suppose a business operation must complete within 4 seconds. If each attempt is allowed:

- Up to 2 seconds waiting for the pool.
- Up to 2 seconds to connect.
- Up to 3 seconds waiting for a response.
- Two additional retries.

Then the theoretical maximum total duration far exceeds 4 seconds without a **shared deadline** at the adapter/service layer. Budget according to remaining time:

- Do not enqueue or acquire new calls once the deadline has expired.
- Shorten attempt timeouts to the remaining budget where the transport supports it.
- Bound retries/backoff within the deadline.
- Cancel work that is no longer valuable, while remembering that cancellation **does not prove** the server rolled back a write operation.

### 13.3. Pool acquire failure is not HTTP 503

When a pool rejects a request because the pending queue is full or acquire times out, **no HTTP response may have been received**. This is a **client-side resource saturation** error, distinct from an HTTP 503 actually returned by the upstream.

Do not record 503 in metrics for all pool errors. Preserve outcomes such as `pool_acquire_timeout` or `pool_pending_limit`; the outer API layer can map this to an appropriate HTTP response, while logs and traces preserve the internal root cause.

## 14. Idle timeout, TTL, and server-closed connections

Limiting connection counts is only half the problem. A connection left idle too long may have already been closed by a proxy or load balancer. A client holding a socket it believes is still alive will encounter a reset or premature close on reuse.

Relevant policies:

- **Max idle time:** how long a connection may remain idle.
- **Max lifetime/TTL:** maximum age of a connection from creation, whether busy or not.
- **Validate after inactivity/stale check:** re-validating an idle connection before reuse as supported by the transport.
- **Keep-alive policy:** how long the server and client permit a connection to stay alive.
- **Idle eviction:** purging idle/expired connections according to policy.

**Do not** set idle timeout much longer than the load balancer's known idle timeout and expect pool reuse to always succeed. Conversely, do not set it so low that it triggers unnecessary TCP/TLS handshakes. Measure `new connections/sec` and reuse ratio when tuning policies.

A connection actively streaming a response body is not "released" merely because `maxIdleTime` elapses: **idle** time only starts when the connection is not leased to an exchange per transport semantics. Check backend documentation for how TTL/eviction applies to active connections.

## 15. Lifecycle and pool sharing in Spring applications

### 15.1. One or a few shared HTTP clients by policy

In Spring:

- `RestClient`/`RestTemplate` should share the same request factory if you want them to share an Apache pool.
- `WebClient` should use a connector/resource factory explicitly managed by `ApplicationContext` or Boot.
- OpenFeign requires verifying the actual HTTP backend rather than inferring pooling from the `@FeignClient` annotation.
- JDK `HttpClient` and `OkHttpClient` should be reused across methods, not recreated per request.

If resource isolation is needed for an upstream with a small quota or long-lived streaming, you can create a **dedicated** pool for that upstream; however, the sum across multiple pools can exceed the process socket budget if not planned carefully.

### 15.2. Shutdown and redeploy

When `ApplicationContext` stops:

1. Stop accepting new HTTP work.
2. Give in-flight requests a chance to complete or cancel them according to the graceful shutdown deadline.
3. Close underlying clients/connection providers **owned** by the context.
4. Do not close shared resources if other contexts/clients still depend on them.
5. Ensure restarts instantiate fresh resources without holding references to disposed pools.

With Reactor Netty global resources, calling `dispose()` because one `WebClient` is "no longer needed" can break other clients. With a bean-owned Apache `CloseableHttpClient`, setting `destroyMethod="close"` on the right bean is critical. Avoid conflicting container-owned and manually-owned lifecycles.

### 15.3. Response bodies and leaks

Every success, 4xx, 5xx, parse error, cancellation, and streaming branch must properly manage body/resource cleanup. Even with a large per-route cap, if connections are not released, `leased` keeps growing and new callers queue and time out.

Monitor connection hold times and audit code paths that:

- Return an `InputStream` outside a scope that has already closed the response.
- Call raw Feign `Response` without closing it.
- Fail to consume/discard bodies in a custom `WebClient` exchange.
- Read an error body for logging and forget to release/re-read it.
- Run long CPU-bound callbacks while holding a connection slot.

## 16. Observability and operations: which metrics actually prove the pool is healthy?

### 16.1. Apache HC5 PoolStats

| Metric | Source | Meaning |
|---|---|---|
| `http.pool.leased` | `getTotalStats().getLeased()` | Connections currently leased |
| `http.pool.available` | `getTotalStats().getAvailable()` | Available idle connections |
| `http.pool.pending` | `getTotalStats().getPending()` | Requests waiting for a lease |
| `http.pool.max` | `getTotalStats().getMax()` | Manager max |
| `http.pool.route.pending` | `getStats(route).getPending()` | Saturation on a specific route |
| `http.pool.route.max` | `getStats(route).getMax()` | Active limit for that route |

Capture snapshots tagged with **stably identified** upstream/route labels; never attach raw queries or path IDs as metric labels.

### 16.2. Reactor Netty

Common `ConnectionProvider` metrics when Micrometer is enabled:

- `reactor.netty.connection.provider.active.connections`.
- `reactor.netty.connection.provider.idle.connections`.
- `reactor.netty.connection.provider.pending.connections`.
- `reactor.netty.connection.provider.pending.connections.time`.
- `reactor.netty.connection.provider.max.connections`.

Exact metric names/labels depend on version; HTTP/2 requires additional stream/request concurrency metrics so sockets and work are not conflated.

### 16.3. End-to-end observability

Beyond the pool, you must also have:

- HTTP request rate, p50/p95/p99, and error rate per upstream.
- Active logical requests and admission rejections.
- Separated connect/TLS/response timeouts and pool acquisition timeouts.
- Retry counts/attempts and consumed retry budget.
- Connection create/close rate and reuse ratio if instrumented.
- JVM thread counts, event-loop CPU, and socket/file descriptor pressure.
- Upstream 429, 503, and `Retry-After`.
- Trace ID/correlation ID linking ingress to outbound calls.

Never log tokens, cookies, URLs containing PII, or raw sensitive bodies. Metric labels must stay low-cardinality; per-route metrics should map to stable service names or route templates rather than dynamic tenant IDs.

### 16.4. Reading the dashboard

| Symptom | Initial hypothesis | What to verify |
|---|---|---|
| Pending rising, total leased near max | Global pool saturated | `maxTotal`, calls holding connections, upstream latency |
| Pending rising on one route, total still has room | Per-route cap | Route stats, exact proxy/direct route key |
| Available large while route pending rises | Idle connections belong to other routes, ineligible for reuse, or policy mismatch | Per-route stats, route mapping, eviction |
| Low TCP connections with high concurrency | HTTP/2 multiplexing | Stream concurrency and request metrics |
| Timeouts after raising `maxTotal` | Upstream already overloaded or response bodies held | p99, 429/503, leased duration, retries |
| Socket count jumps after deploy | Multiple pool/client instances | Bean lifecycle, thread/connection counts, shutdown |
| Pool acquire timeout but upstream sees no request | Waiting inside client | Admission + lease queue + timeout |
| Multiple requests to same IP exceed quota | Host aliases or different proxy routes | Logical upstream grouping, gateway limits |

## 17. Analysis of three common incidents

### 17.1. Global headroom available yet one route times out

**Context:** Apache HC5 configured with `maxTotal=40`, `maxPerRoute=5`. Partner API slows down under 50 concurrent callers.

**Observation:** `getTotalStats().getLeased()` is only 8, while Partner route shows `getStats(route).getLeased()=5` and high `getPending()`.

**Likely cause:** the partner route has hit its quota; remaining global slots cannot help that route specifically.

**Remediation:** verify the Partner API's real capacity before increasing `per-route`. If the server can only sustain 5 concurrent requests, add admission/bulkhead controls to reject or bound waiting rather than adding connections. If the server has headroom, adjust `per-route` and test p95/p99 and error rates.

### 17.2. Two hostnames sharing one backend break the partner's quota

**Context:** a partner exposes two hostnames `api-a.partner.example` and `api-b.partner.example`, both fronted by a single gateway limited to 10 concurrent requests.

**Observation:** each hostname opens up to 10 connections, causing the gateway to receive more than 10 concurrent requests and return 429/503.

**Cause:** per-host/per-destination quotas do not know the two hostnames belong to the same logical upstream.

**Remediation:** create a shared logical partner bulkhead (10 or fewer), a quota-aligned rate limiter, and pool caps matching network needs. Across multiple pods, enforce cluster-wide limits at the gateway/partner or via distributed quotas; a per-pod semaphore is insufficient.

### 17.3. Pool is full even though the server sent responses quickly

**Context:** Apache client invokes a GET file download and reads it incrementally. Headers arrive early, yet the application takes 30 seconds processing the stream; new calls wait to acquire.

**Cause:** the connection remains **leased** for body streaming and is not released upon receiving headers.

**Remediation:** enforce separate concurrency limits for streaming, consume/close bodies, avoid CPU-heavy processing directly inside the network read path, and set appropriate deadlines. **Never** assume receiving HTTP 200 means the connection has returned to the pool.

## 18. Deterministic testing of connection limits

A good test must observe **real connections**, not merely the count of successful HTTP requests. Use MockWebServer, WireMock, a stub server with TCP connection instrumentation, or Apache pool stats. Pure Spring mock-layer tests do not prove TCP pooling.

### 18.1. Test matrix

| Test | Setup / simulation | What to verify |
|---|---|---|
| Per-route cap HTTP/1.1 | `MaxTotal=10`, `PerRoute=2`, server holds body | At most 2 connections leased for route; pending increases |
| Global cap | `MaxTotal=3`, `PerRoute=3`, two routes | Total leased never exceeds 3 under `STRICT` |
| Per-route override | Default=6, partner override=1 | Partner receives only 1 concurrent connection |
| Direct vs. proxied route | Same target, one branch via proxy | Route keys differ; override matches actual route |
| Two URL paths on same origin | `/books` and `/orders` | Share the same route cap if direct target/proxy policy matches |
| Two host aliases on same IP | Appropriate DNS/stub | Do not assume per-host cap = per-IP cap |
| Connection reuse | Two sequential requests with body closed | Socket can be reused when keep-alive is eligible |
| Unclosed body | Hold response body | Leased rises and pending acquisitions appear |
| Acquire timeout | Server holds connection, low timeout | Client fails before sending a connection |
| Pending max count | Full queue | Additional acquisitions rejected per policy |
| Idle eviction | Connection idle for a long period | Connection cleaned up per idle/TTL policy |
| HTTP/2 multiplexing | HTTP/2 server with multiple streams | Request count can exceed TCP connection count |
| Retry storm | 503 with multiple callers | Attempt budget, pending, and latency stay bounded |
| Shutdown/restart | Spring context closed then recreated | No leaked pools/sockets |
| Proxy reset | Proxy cuts idle connection | Proper recovery/error classification |

### 18.2. Latch-based per-route test without fixed sleeps

Recommended test flow:

1. Stand up an HTTP/1.1 stub server capable of blocking request handling via a `CountDownLatch`.
2. Create a `STRICT` Apache manager with `maxTotal=8`, `maxPerRoute=2`.
3. Use an `ExecutorService` to run 5 GETs to the same route, **reading/closing responses only after the latch opens**.
4. Wait until the server confirms two requests have arrived (with a test safety deadline).
5. Assert `manager.getStats(route).getLeased()` does not exceed 2; assert `getPending()` is positive during the wait phase.
6. Release one response; wait for the next request to be served and verify connections never exceed the cap.
7. Close all responses, clients, and executors; assert `pending` drops to 0 after completion within a reasonable wait.

**Do not** use `Thread.sleep(100)` as proof that the limit worked. CPU/CI scheduling, network jitter, and connection reuse can make such tests flaky. Use latches, deadline-bounded polling conditions, and server/pool stats at exact checkpoints.

### 18.3. Distinguishing three test tiers

- **Gateway unit tests:** fake HTTP outcomes, verifying bulkhead semaphores and retry policies.
- **Client/transport integration tests:** real HTTP stubs, pool stats, timeouts, connection counts, and cleanup.
- **Load tests:** multiple routes, bursts, HTTP/2, upstream saturation, autoscaling, and p95/p99 SLOs.

Unit testing only code that computes `maxTotal` without real HTTP traffic does not prove the pool enforces the expected limits. Conversely, counting only successful requests does not prove socket reuse or correct proxy route matching.

## 19. Misconceptions to avoid

1. **"Max total = maximum requests for the entire JVM."** False if clients use separate pools or HTTP/2 multiplexing.
2. **"Per-route = per URL path."** False: an Apache route is the network path to a target/proxy.
3. **"Per-host = per IP."** False: hostname aliases can point to the same backend.
4. **"Max idle = max active."** False, especially for OkHttp and JDK keep-alive caches.
5. **"One connection = one request."** Not true with HTTP/2.
6. **"Two global slots are free, so a full route can run two more requests."** False, the per-route cap still applies.
7. **"Raising `maxTotal` fixes every pending timeout."** False if a per-route limit is full or the upstream is slow.
8. **"Raising `maxPerRoute` is a good fix when the server returns 503."** It can worsen the overload.
9. **"Pool acquire timeout is connect timeout."** False: acquisition occurs before establishing or sending on a connection.
10. **"Connection limits automatically cap requests/second."** False: rate limiting is distinct from concurrency.
11. **"OkHttp Dispatcher limits active TCP connections."** False, it schedules async calls.
12. **"OkHttp Dispatcher also gates `execute()`."** Not in the same way as `enqueue()` calls.
13. **"`jdk.httpclient.connectionPoolSize=5` limits 5 active calls."** False: that property relates to the HTTP/1.1 keep-alive cache.
14. **"Reactor `maxConnections=20` is total across all hosts."** Not in the common per-remote-host pool model.
15. **"Having a pool means having a bounded request queue."** Not necessarily; admission must be explicitly designed.
16. **"The connection is released once response headers arrive."** False while the body still holds the socket.
17. **"A POST timeout means the server did not execute it."** False; idempotency and reconciliation are required.
18. **"One pod sets a quota of 20, so 20 pods still total 20."** False; per-instance quotas multiply by replica count.
19. **"All Spring `RestClient`s share the same pool."** Only if their request factories/backends are explicitly shared.
20. **"Creating a new pool per request balances load better."** It usually fragments resources and breaks reuse.

## 20. Pre-production deployment checklist

- [ ] Identify the actual transport: Apache HC5, Reactor Netty, OkHttp, JDK, or another backend.
- [ ] Distinguish max total connections, per route, per host, max idle, and logical request concurrency.
- [ ] For Apache HC5, configure `maxTotal`, default per-route, and specific route overrides where needed.
- [ ] If hard caps are required, verify the pool concurrency policy (for example, `STRICT`).
- [ ] Verify the exact `HttpRoute` when proxies, tunnels, or local bind addresses are involved.
- [ ] Do not confuse route with HTTP path or logical service name.
- [ ] For Reactor Netty, understand `maxConnections` per remote-destination pool and bounded pending acquire.
- [ ] For OkHttp, never use `maxIdleConnections` as an active cap; understand `Dispatcher` is async-only.
- [ ] For JDK HttpClient, never use keep-alive cache properties as concurrency throttles.
- [ ] Enforce admission/bulkheads per logical upstream and rate limiters when contracts require them.
- [ ] Bound pending queues and align acquisition timeouts with the business deadline.
- [ ] Set separate connect/TLS/read/response timeouts alongside an overall budget including retries.
- [ ] Bound retries and enforce idempotency policies for POST/PATCH/DELETE per contract.
- [ ] Always consume/close response bodies, including on error statuses, cancellations, and streaming.
- [ ] Align idle TTL/keep-alive policies with load balancers and proxies.
- [ ] Never create new clients or connection managers per request.
- [ ] Assign resource shutdown to the proper `ApplicationContext`/bean owner; never dispose shared pools prematurely.
- [ ] Monitor total and per-route `leased`/`available`/`pending`/`max`; HTTP/2 also needs stream metrics.
- [ ] Monitor logical concurrency, p95/p99 latency, 429/503, retries, and rejected admissions.
- [ ] Test with real HTTP stubs for two hosts, proxy routes, slow bodies, acquire timeouts, and reuse.
- [ ] Load test with multiple pods sharing an upstream; is the aggregate quota respected?
- [ ] Never emit secrets, dynamic tenant IDs, or URLs containing PII as metric labels.

## 21. Self-check questions

1. Explain why Apache's `setMaxConnTotal(50)` and `setMaxConnPerRoute(10)` are two distinct limit levels.
2. If global usage is 18/20 connections while one route is at 6/6, can an additional connection be granted to that route?
3. How does an Apache route differ from a URL path? How does a CONNECT proxy complicate per-route configuration?
4. Do two hostnames resolving to the same IP necessarily share a single per-host limit?
5. With HTTP/2, why can 5 TCP connections serve more than 5 concurrent requests?
6. What does OkHttp's `ConnectionPool(8, 5, TimeUnit.MINUTES)` limit? Why is it not a hard active connection cap?
7. Does `Dispatcher.maxRequestsPerHost` directly throttle `execute()` calls?
8. What type of connection does `jdk.httpclient.connectionPoolSize` control? Why shouldn't it be used as max active connections?
9. With Reactor Netty `maxConnections(12)`, can three remote hosts cause the provider's total connections to exceed 12?
10. When pool pending rises while total available connections still exist, what causes should be checked?
11. How does `connectionRequestTimeout` differ from `connectTimeout`?
12. Why can an unclosed response body cause pool exhaustion?
13. Why must a business deadline cover pool acquire, connect, response, and retries?
14. Why is a separate logical request bulkhead still needed when connections support HTTP/2 multiplexing?
15. An application has 8 pods, each with `maxTotal=30`. How high can total connections climb if every pod calls the same upstream?
16. Describe a latch-based test proving `maxPerRoute=2` without relying on fixed timing sleeps.
17. If an upstream continuously returns 503, what side effect can increasing per-route from 10 to 100 cause?
18. When should you separate a dedicated connection provider for an upstream, and when should you share it?
19. List the metrics needed to distinguish pool saturation from high server latency.
20. Why is testing a single HTTP 200 GET insufficient to verify connection limits and lifecycle?

## 22. References

- **Apache HttpComponents Client 5 — Connection management:** total connection and per-route caps, idle expiry/TTL, and pooling manager. https://hc.apache.org/httpcomponents-client-5.6.x/connection-management.html
- **Apache HttpClient 5 — PoolingHttpClientConnectionManagerBuilder:** `setMaxConnTotal`, `setMaxConnPerRoute`, pooling concurrency policy. https://hc.apache.org/components/httpcomponents-client-5.6.x/current/httpclient5/apidocs/org/apache/hc/client5/http/impl/io/PoolingHttpClientConnectionManagerBuilder.html
- **Apache HttpClient 5 — HttpRoute:** target, proxy, secure, tunnel, and local address. https://hc.apache.org/httpcomponents-client-5.6.x/current/httpclient5/apidocs/org/apache/hc/client5/http/HttpRoute.html
- **Reactor Netty — HTTP Client Reference, Connection Pool:** per-remote-host connection provider, pending queue, timeouts, HTTP/2, and metrics. https://projectreactor.io/docs/netty/release/reference/http-client.html
- **Reactor Netty — ConnectionProvider Javadoc:** `maxConnections`, `pendingAcquireMaxCount`, resource ownership, and disposal. https://docs.spring.io/projectreactor/reactor-netty/docs/current/api/reactor/netty/resources/ConnectionProvider.html
- **OkHttp — Connections:** connection reuse, HTTP/1.1, and HTTP/2. https://square.github.io/okhttp/features/connections/
- **OkHttp — API ConnectionPool and Dispatcher:** idle connection retention, asynchronous call scheduling, and per-host calls. https://square.github.io/okhttp/
- **Java SE — java.net.http module properties:** `jdk.httpclient.connectionPoolSize` for HTTP/1.1 keep-alive cache; implementation properties. https://docs.oracle.com/en/java/javase/24/docs/api/java.net.http/module-summary.html
- **Spring Framework — REST Clients:** `RestClient`, `RestTemplate`, `ClientHttpRequestFactory`, and HTTP backend selection. https://docs.spring.io/spring-framework/reference/integration/rest-clients.html
- **Spring Framework — WebClient Configuration:** Reactor Netty resources and connector lifecycle. https://docs.spring.io/spring-framework/reference/web/webflux-webclient/client-builder.html
- **RFC 9113 — HTTP/2:** multiplexing, stream lifecycle, and concurrency. https://www.rfc-editor.org/rfc/rfc9113
- **RFC 9110 — HTTP Semantics:** connections, HTTP representations, and safe/idempotent methods. https://www.rfc-editor.org/rfc/rfc9110

**Remember:** **Total**, **per-host**, and **per-route** limits control *connection resources within a pool's scope*—they do not automatically control *all logical requests or request rates*. To build a reliable HTTP client, measure each limit in its true scope, separate HTTP/1.1 from HTTP/2, gate work with admission/bulkheads, configure multi-stage timeouts, close bodies properly, and test multiple hosts and routes under real load.
