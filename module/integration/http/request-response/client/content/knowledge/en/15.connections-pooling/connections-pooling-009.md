# Separating Connection Pools per Downstream Target to Prevent Resource Starvation

In the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module, a reliable HTTP client must not only send accurate URIs, headers, methods, and bodies, read statuses/errors, authenticate, and apply sensible timeouts and retries. It must also **protect target services from affecting one another**: when the payments system slows down, connections and waiting queues meant for payments must never starve the entire connection capacity of the order lookup system.

This lesson belongs to the **Connections and Pooling** chapter and focuses on **separating pools per target upstream** so a single dependency cannot exhaust shared resources. We will distinguish *per-route limits*, *independent pools*, and *concurrency bulkheads*, design resource budgets, configure Apache HttpClient 5/Spring `RestClient`, Reactor Netty/Spring `WebClient`, OkHttp, and JDK `HttpClient`, and test abnormal network conditions using loopback HTTP servers.

> **Key message:** Limiting connections *per host* inside **one shared pool** does not always guarantee complete isolation. When you must ensure a slow upstream cannot exhaust another upstream's connection or queue budget, allocate **separate budgets and pools per target system**, while also capping **concurrent calls** at the application layer.

## 1. Learning objectives

After this lesson, you will be able to:

1. Explain why a single HTTP client/pool shared across multiple upstreams can cause **resource starvation**.
2. Distinguish **route**, **origin**, **host**, **logical dependency**, **pool**, **HTTP connection**, and **in-flight request**.
3. Distinguish **max total**, **max per route**, **pool acquire timeout**, **pending acquire count**, and **bulkhead semaphore** limits.
4. Design per-partner/per-service pools with explicit budgets for sockets, threads, pending requests, deadlines, and retries.
5. Configure two independent `CloseableHttpClient`/connection managers and wire them into two Spring `RestClient`s.
6. Use separate `ConnectionProvider`s for Reactor Netty `HttpClient`/Spring `WebClient`; never confuse a new `WebClient` with a new pool.
7. Understand the differences in OkHttp `ConnectionPool`, `Dispatcher`, and JDK `HttpClient` when organizing clients by upstream.
8. Prove through testing: **A holds connections long yet B continues responding**.
9. Monitor pool `leased/available/pending`, concurrency, 429/5xx, timeouts, and retries to catch incidents early.
10. Recognize when separating pools alone is not enough: shared event loops, thread pools, CPU, DNS, proxies, databases, or OS-wide socket limits.

## 2. Scenario: one slow partner bottlenecks another partner

An integration service calls three systems:

- **Orders API**: order lookups, requiring low latency.
- **Payments API**: payment creation/reconciliation, occasionally slow to respond.
- **Documents API**: large file uploads and downloads.

Suppose all three systems share **one** HTTP connection manager with at most 40 connections. During an incident, Payments occupies nearly all connections due to slow responses and retries; Orders needs only a few connections yet is forced to wait on the pool. Even though Orders itself is healthy, users experience timeouts on lookups.

~~~mermaid
flowchart TD
    R["Integration app"] --> Q["SHARED pool - max total 40"]
    Q --> P["Payments: many slow requests"]
    Q --> O["Orders: fast requests"]
    Q --> D["Documents: long downloads"]
    P -. "holds many slots" .-> Q
    D -. "holds slots long" .-> Q
    Q -. "slots full / waiting lease" .-> O
~~~

In a single shared pool with `maxTotal`, one upstream can consume most of the **overall** resources if its per-route cap is high or it spans multiple routes. Even with per-route limits, **other shared bounds** such as worker threads, executors, event loops, connection acquisition queues, or file descriptors can still degrade sibling upstreams.

The remedy is partitioning resources by **target system and functional criticality**, not merely by a single application-wide connection limit.

~~~mermaid
flowchart TD
    R["Integration app"] --> O["Orders pool: 12 connections"]
    R --> P["Payments pool: 20 connections"]
    R --> D["Documents pool: 4 connections"]
    O --> OS["Orders upstream"]
    P --> PS["Payments upstream"]
    D --> DS["Documents upstream"]
    P -. "stalled / slots exhausted" .-> PS
    O -. "dedicated budget" .-> OS
    D -. "downloads bounded" .-> DS
~~~

**Do not interpret "splitting pools" as eliminating all shared failures:** pools can still share CPU, heap, socket file descriptors, DNS resolvers, JVM threads, TLS stacks, proxies, network interfaces, and NAT ports. Pool separation is **one bulkhead layer** that must pair with other protective controls.

## 3. Align on exact terminology before designing

| Term | Meaning | Example |
| --- | --- | --- |
| **Upstream/dependency** | Target system at the business level | Partner X's Payments system |
| **Origin** | Typically identified by scheme, host, port | `https://pay.example:443` |
| **Route** | Path the HTTP engine takes to the target, possibly including target, proxy, TLS layering | Route to Payments via proxy |
| **HTTP connection** | Transport connection that can be kept and reused | TCP/TLS connection |
| **Pool** | Component managing and allocating connections with limits and lifecycle policies | Apache pooling manager, Reactor Netty provider |
| **Leased/active** | Connection currently handling an exchange or held by client | 18/20 connections busy |
| **Available/idle** | Living, idle connection waiting for reuse | 2 idle connections |
| **Pending** | Requests waiting to be granted a connection from the pool | 25 requests waiting |
| **Per-route limit** | Connection limit for one route in a pool | Max 10 connections to Orders route |
| **Global pool limit** | Total connection cap managed by a manager | 40 total connections |
| **Concurrency bulkhead** | Application-layer limit on active HTTP tasks | Max 12 concurrent Payments calls |
| **Queue bound** | Limit on tasks waiting for a slot | Max 24 pending requests |

A **logical upstream** does not necessarily map to a single host. Payments might span two hosts/regions behind a proxy. Conversely, two business services might **share one host** behind an API gateway, such as `/orders` and `/payments`. Relying solely on hostname or per-route caps cannot separate budgets for two functions sharing an origin.

### 3.1. HTTP/1.1 and HTTP/2 differ

With **HTTP/1.1**, one connection at a time typically processes one request/response sequentially in common client setups; an unconsumed response body can keep the connection unavailable to the next request.

With **HTTP/2**, multiple **streams** can travel concurrently over a single connection if client and server negotiate HTTP/2. Thus **20 TCP connections do not equal 20 in-flight requests**: one HTTP/2 connection can serve many requests depending on concurrent stream limits, flow control, and implementation.

Consequences:

- A connection cap **is not automatically a concurrency cap** across all protocols.
- A large response stream or very slow consumer can still exert flow-control and memory pressure.
- When using HTTP/2, monitor **active streams/requests**, stream hold times, concurrency, and memory alongside socket counts.
- Never configure a pool and assume request count cannot exceed `maxConnections`.
- Connection reuse/coalescing can vary across HTTP clients and TLS/authority settings; verify isolation on the actual transport.

An **application-layer bulkhead semaphore** remains valuable whenever in-flight requests per logical dependency must be bounded, regardless of HTTP/1.1 or HTTP/2.

## 4. Three common isolation tiers

### 4.1. Tier 1: one shared pool with per-route limits

Apache HttpClient 5 example:

~~~java
var manager = PoolingHttpClientConnectionManagerBuilder.create()
        .setMaxConnTotal(40)
        .setMaxConnPerRoute(10)
        .build();
~~~

The per-route limit of `10` prevents **one route** from using more than 10 connections in this setup. Routes still share the **max total of 40**, and multiple routes belonging to one upstream can consume larger slices of the budget. As workloads grow, routes still compete for the total limit, transport resources, and threads.

**Best suited when:** multiple upstreams have comparable reliability/load profiles, total limits are rarely reached, and strict isolation is not required.

### 4.2. Tier 2: a dedicated pool per logical upstream

Example:

- Orders: manager A, max total 12.
- Payments: manager B, max total 20.
- Documents: manager C, max total 4.

When Payments fills all 20 connections and Payments pending requests climb, Orders retains its **own** connection budget as long as other shared resources are not exhausted.

**Best suited when:** downstreams have different stability profiles; critical paths must be protected; endpoints involve long polling, streaming, or large uploads/downloads; or services share a hostname yet require business-level isolation.

### 4.3. Tier 3: dedicated pool + concurrency bulkhead + bounded queue

A separate pool alone is insufficient if:

- Requests tie up waiting threads for too long.
- HTTP/2 permits many streams on one connection.
- Too many async tasks accumulate waiting to acquire.
- Retries generate unbounded extra requests.
- Each service spans multiple routes inside the same provider.

Add a **concurrent call cap**, bounded queue, deadlines, and fail-fast behavior.

| Isolation layer | What does it protect? | What it does not automatically protect |
| --- | --- | --- |
| Per-route connection limit | Connection count of a single route | Total pool, other paths on same host, request/stream concurrency |
| Dedicated connection pool | Connection budget and acquisition queue for a client group | CPU, event loops, shared threads, OS-wide socket totals |
| Semaphore bulkhead | Concurrent logical calls to a dependency | Physical sockets if one call triggers multiple exchanges |
| Bounded queue + acquire timeout | Prevents unbounded pending accumulation | Does not replace overall deadlines or rate limiting |
| Rate limiter | QPS/throttling against a dependency | Concurrent calls holding connections for a long time |
| Circuit breaker | Sheds requests when upstream repeatedly fails | Does not replace timeouts and response cleanup |
| Deadline + retry budget | Prevents hung requests and prolonged load amplification | Does not automatically fix a slow upstream |

## 5. Choosing pool boundaries: host, route, or business domain?

**There is no universal "one host = one pool" rule for every application.** Base your decision on **which failure domains can impact each other**.

### 5.1. Separating by partner system

When `orders.partner-a.example` and `payments.partner-b.example` are two providers with different SLAs and rate limits, separate pools contain partner A's failures within A's budget.

### 5.2. Separating by criticality even behind one gateway

Suppose two functions call `https://api.example` on different paths:

~~~text
https://api.example/v1/orders/*
https://api.example/v1/reports/export/*
~~~

A per-route cap may treat **both** as the same route. Long file exports can occupy most connections/streams, delaying Orders. Create **separate clients/pools per logical service**—or at minimum separate concurrency bulkheads—to protect Orders.

### 5.3. Separating by traffic profile

- Short lookups (small JSON): latency-sensitive, short timeouts, small but well-headroomed pool.
- Streaming/SSE/long polling: hold streams long, need dedicated slots/concurrency and cancellation.
- File uploads/downloads: large bodies, distinct bandwidth and connection hold times.
- Batch/background: lower priority, isolated queues and concurrency.
- Payments/writes: strict retries/idempotency, side-effect monitoring.

Splitting by **risk profile** can matter more than splitting solely by hostname. Still, creating too many pools increases total idle sockets, threads, and memory, complicating operations. Choose the minimum number of pools needed to protect critical flows.

### 5.4. Proxies, DNS, and multiple routes

A proxied upstream produces a different route than a direct call. DNS failover, multiple IPs, cross-origin redirects, or service discovery can also shift backend pool boundaries. **Never tie business isolation to a route key you have not verified on the real transport.** Use fixed service names/configurations as ownership boundaries, then verify where real requests travel.

## 6. Budgeting connections, pending counts, and concurrency

Before configuring, estimate load and resources:

- `λ`: incoming requests per second to the upstream.
- `W`: average duration a request holds the resource, in seconds.
- `L`: average concurrent requests.

In a stable system, Little's Law approximates:

\[
L \approx \lambda W
\]

For example, an upstream receiving **40 requests/second** where each request holds an HTTP/1.1 connection for roughly **0.2 seconds** averages around **8** active connections. Yet **8 is not enough pool capacity for peak load**: consider p95/p99 latency, bursts, retries, and safety margins while respecting downstream capacity limits.

### 6.1. An illustrative budget

| Upstream | Characteristics | Planned max connections | Max logical in-flight | Pending cap |
| --- | --- | ---: | ---: | ---: |
| Orders | Short JSON, critical | 12 | 12 | 24 |
| Payments | Data writes, variable latency | 20 | 16 | 16 |
| Documents | Large files, long hold times | 4 | 4 | 4 |
| **Total** | Illustrative local budget | **36** | **32** | **44** |

These numbers are **design examples**, not optimal defaults for every application. Measure your traffic, check HTTP/2, request fan-outs, replica counts, and file descriptor limits. A service running 20 pods at 36 connections/pod can open up to **720 connections** downstream even when pools inside each pod are cleanly isolated.

### 6.2. Top-down budgeting

Suppose the maximum budget for partner connections **per instance** is 60, leaving reserve headroom:

\[
\sum_i C_i \le C_{\mathrm{budget}} - C_{\mathrm{reserve}}
\]

Where `Ci` is upstream `i`'s pool limit, and `reserve` covers auxiliary connections, health checks, traffic shifts, and OS overhead. **Do not spend every file descriptor on HTTP client pools**: the JVM also opens database sockets, inbound server sockets, logs, and other resources.

Also ask how many **connections/QPS the upstream permits across all replicas**, because "each pod configured to 20" does not mean "the whole system is capped at 20."

### 6.3. Do not simply plug p99 directly into pool sizing

`λ × W` is helpful for **averages** and sanity checks, while p99 latency cannot replace actual concurrency/queue measurements or burst simulations. Load test, monitor leased/pending counts, and analyze failure behavior when one dependency slows down 10×. Adjust limits incrementally rather than treating sample numbers as "fixed best practices."

### 6.4. Fail fast instead of unbounded pending

When Payments fills all connection slots:

1. Allow requests to wait briefly in a bounded queue.
2. If the queue is full or acquire times out, return a structured "dependency saturated" error at the **integration layer**.
3. Avoid holding threads or memory indefinitely.
4. For idempotent operations, callers may retry within budget if policy allows.
5. For payments, never automatically replay requests without knowing the prior execution state.

**Acquire timeout** bounds waiting for a pool slot, distinct from **TCP connect timeout**, **response/read timeout**, and **overall deadline**.

## 7. Apache HttpClient 5: two genuinely independent pools

Apache HttpClient 5 classic provides `PoolingHttpClientConnectionManager` with total and per-route limits. To isolate two upstreams, create **two separate connection managers** and attach each to **one shared `CloseableHttpClient`** per partner.

### 7.1. Factory example creating an independent client

~~~java
import org.apache.hc.client5.http.config.RequestConfig;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManagerBuilder;
import org.apache.hc.core5.util.Timeout;

public final class PartnerClients {
    private PartnerClients() {}

    public static CloseableHttpClient create(int maxConnections) {
        if (maxConnections < 1) {
            throw new IllegalArgumentException("maxConnections < 1");
        }

        var manager =
                PoolingHttpClientConnectionManagerBuilder.create()
                        .setMaxConnTotal(maxConnections)
                        .setMaxConnPerRoute(maxConnections)
                        .build();

        RequestConfig requestConfig = RequestConfig.custom()
                .setConnectionRequestTimeout(Timeout.ofSeconds(1))
                .setResponseTimeout(Timeout.ofSeconds(5))
                .build();

        return HttpClients.custom()
                .setConnectionManager(manager)
                .setDefaultRequestConfig(requestConfig)
                .disableAutomaticRetries()
                .disableRedirectHandling()
                .build();
    }
}
~~~

Usage:

~~~java
CloseableHttpClient ordersClient = PartnerClients.create(12);
CloseableHttpClient paymentsClient = PartnerClients.create(20);

// Reuse each client throughout the application lifecycle.
// Never recreate inside each service method calling the API.
// At application shutdown: close both clients to release managers/sockets.
~~~

**Key points:**

- Calling `create(...)` twice builds **two distinct manager objects**, not two variables pointing to the same manager.
- `setMaxConnTotal` caps total connections for each manager.
- `setMaxConnPerRoute` caps one route inside that manager; because each client targets one system in this example, the two limits match for clarity.
- `setConnectionRequestTimeout` caps **waiting to lease a connection**, not TCP connect timeout.
- `setResponseTimeout` configures response waiting per HttpClient 5/transport semantics; **not an overall deadline across retries, redirects, or streaming**.
- `disableAutomaticRetries` ensures the application layer owns retry policy—crucial for POST/payments.
- `disableRedirectHandling` prevents the client from automatically following `Location` to another upstream without verifying security boundaries.

**TCP connect timeout** must be configured on the appropriate connection manager/connection configuration layer for your HttpClient 5 version; never equate it with pool acquire timeout. Depending on the 5.x branch, the exact setter may differ, so check the matching Javadoc and test it.

### 7.2. Do not "split pools" by creating two HttpClients sharing one manager

Example that **fails to isolate**:

~~~java
var sharedManager =
        PoolingHttpClientConnectionManagerBuilder.create()
                .setMaxConnTotal(30)
                .setMaxConnPerRoute(20)
                .build();

CloseableHttpClient orders = HttpClients.custom()
        .setConnectionManager(sharedManager)
        .build();

CloseableHttpClient payments = HttpClients.custom()
        .setConnectionManager(sharedManager)
        .build();
~~~

These two client objects **share one connection manager and the same total budget of 30**. Closing one client can also tear down the shared manager unless shared lifecycles are explicitly configured, causing hard-to-reproduce bugs. For clear isolation, create separate managers and assign an owner to close each one.

### 7.3. A per-route cap is not a reservation

A shared pool with `maxTotal=30` and `defaultMaxPerRoute=20` **does not reserve 10 connections for Orders**. When Payments spans multiple routes or other routes occupy slots, Orders still competes for the total pool. To guarantee an upstream an independent budget, give it a dedicated manager; if you merely want to bound individual routes inside a shared pool, per-route caps can suffice in some situations.

### 7.4. Tracking connection counts

On an Apache manager, you can inspect total stats:

~~~java
var stats = manager.getTotalStats();
int leased = stats.getLeased();
int available = stats.getAvailable();
int pending = stats.getPending();
int max = stats.getMax();
~~~

This snippet assumes you hold a reference to the **exact manager of the corresponding upstream**. Once each service has its own manager, you can tag metrics `downstream=orders` or `downstream=payments` without having to infer routes/URIs from aggregate stats.

Metrics to distinguish:

- **Rising `leased`:** many connections busy, possibly from higher request rate or latency.
- **Rising `pending`:** many requests waiting for connections, risking pool saturation.
- **Rising `available`:** many idle connections; may be normal, though excessive idle pools consume sockets/FDs.
- **Hitting `max` continuously:** do not immediately jump to enlarging the pool; check upstream latency, retry storms, unconsumed bodies, thread scheduling, and queues.

## 8. Spring RestClient: binding each service to the right pool

`RestClient` is a fluent synchronous HTTP API. For isolation, create **separate request factories** backed by **separate Apache HttpClients** for each upstream. Simply creating two `RestClient` objects over the same underlying transport/pool **provides no isolation**.

Spring configuration example:

~~~java
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.HttpComponentsClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

@Configuration(proxyBeanMethods = false)
public class PartnerRestClientsConfig {

    @Bean(name = "ordersApache", destroyMethod = "close")
    CloseableHttpClient ordersApache() {
        return PartnerClients.create(12);
    }

    @Bean(name = "paymentsApache", destroyMethod = "close")
    CloseableHttpClient paymentsApache() {
        return PartnerClients.create(20);
    }

    @Bean("ordersRestClient")
    RestClient ordersRestClient(
            @Qualifier("ordersApache") CloseableHttpClient apache) {
        return RestClient.builder()
                .baseUrl("https://orders.partner.example")
                .requestFactory(
                        new HttpComponentsClientHttpRequestFactory(apache))
                .build();
    }

    @Bean("paymentsRestClient")
    RestClient paymentsRestClient(
            @Qualifier("paymentsApache") CloseableHttpClient apache) {
        return RestClient.builder()
                .baseUrl("https://payments.partner.example")
                .requestFactory(
                        new HttpComponentsClientHttpRequestFactory(apache))
                .build();
    }
}
~~~

**One Java client is not one socket.** Clients and managers are shared across many requests; the pool manages multiple connections within its limits. When Spring `ApplicationContext` shuts down, both `CloseableHttpClient` beans are closed, releasing their underlying resources.

**Lifecycle note:** `HttpComponentsClientHttpRequestFactory` also participates in destroy/lifecycle callbacks and can interact with the connection manager. When using explicit `CloseableHttpClient` beans, define **a clear ownership policy** so a manager is never closed prematurely while another client shares it. Dedicated managers prevent most conflicts, though shutdown/restart integration tests remain essential.

### 8.1. Do not unintentionally stack retries across layers

If `RestClient` runs over Apache while the service layer uses Resilience4j/Spring Retry, check Apache's `disableAutomaticRetries()` or configure retries explicitly. Otherwise, one business call can spawn multiple physical HTTP attempts inside the transport and then be retried again at the service layer.

For Payments, **never automatically retry POST** solely on a response timeout. The server may have already processed it, so you need an idempotency key per contract and a status-query mechanism.

### 8.2. Response handlers/bodies and pool reuse

Classic Apache HttpClient offers `HttpClientResponseHandler` to process responses inside a safe lifecycle. With `RestClient`, Spring handles responses through its message converters and status handlers; you do not pass an Apache response handler directly into the fluent API.

When calling lower-level Apache APIs, never leave response streams unclosed; when using Spring `exchange(...)` with raw responses, read/close the stream within the callback scope. **A large response body read too slowly is also a pool slot held too long.**

## 9. Reactor Netty: a separate ConnectionProvider per WebClient

In reactive Spring `WebClient`, the underlying pool is usually managed by **Reactor Netty `ConnectionProvider`**. A new `WebClient.builder().build()` does not automatically mean an **independent pool**; two `WebClient`s can share a connector, provider, or global resources.

To isolate connection budgets for Orders and Payments, create **two separate `ConnectionProvider`s** and pass them to **two Reactor Netty `HttpClient`s**:

~~~java
import java.time.Duration;
import io.netty.channel.ChannelOption;
import reactor.netty.http.client.HttpClient;
import reactor.netty.resources.ConnectionProvider;

ConnectionProvider ordersProvider = ConnectionProvider.builder("orders")
        .maxConnections(12)
        .pendingAcquireMaxCount(24)
        .pendingAcquireTimeout(Duration.ofMillis(500))
        .maxIdleTime(Duration.ofSeconds(30))
        .build();

ConnectionProvider paymentsProvider = ConnectionProvider.builder("payments")
        .maxConnections(20)
        .pendingAcquireMaxCount(16)
        .pendingAcquireTimeout(Duration.ofMillis(500))
        .maxIdleTime(Duration.ofSeconds(30))
        .build();

HttpClient ordersHttp = HttpClient.create(ordersProvider)
        .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 1000)
        .responseTimeout(Duration.ofSeconds(3));

HttpClient paymentsHttp = HttpClient.create(paymentsProvider)
        .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 1000)
        .responseTimeout(Duration.ofSeconds(5));
~~~

**Configuration breakdown:**

- `ConnectionProvider.builder("orders")` and `builder("payments")` create two independent providers when each call instantiates a new instance.
- `maxConnections(12)` caps connections **per remote-address/route pool under the provider model**, not necessarily **a global cap of 12 across all hosts** that `HttpClient` might call.
- `pendingAcquireMaxCount(24)` caps pending acquire requests for the corresponding pool; analyze fan-outs across multiple addresses and application concurrency carefully.
- `pendingAcquireTimeout(...)` stops requests from waiting too long for a lease; does not replace connect/read timeouts.
- `maxIdleTime(...)` manages idle connections; together with eviction and server keep-alive, it affects reuse.
- `responseTimeout(...)` bounds response I/O wait per Reactor Netty; not a deadline spanning retries across multiple subscriptions.
- `CONNECT_TIMEOUT_MILLIS` applies when opening a new TCP connection; TLS handshakes have separate timeouts/configurations where required.

**Extremely important:** provider pools are normally partitioned per **remote host/address**, so a single provider calling multiple hosts can create separate pools and max caps per address. To cap **total calls** across a multi-host logical dependency, add a semaphore/bulkhead layer above it.

### 9.1. Attaching providers to WebClient

~~~java
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;

WebClient ordersWebClient = WebClient.builder()
        .baseUrl("https://orders.partner.example")
        .clientConnector(new ReactorClientHttpConnector(ordersHttp))
        .build();

WebClient paymentsWebClient = WebClient.builder()
        .baseUrl("https://payments.partner.example")
        .clientConnector(new ReactorClientHttpConnector(paymentsHttp))
        .build();
~~~

After long-lived use, dispose providers at application shutdown. When declared as Spring beans:

~~~java
@Bean(name = "ordersProvider", destroyMethod = "dispose")
ConnectionProvider ordersProvider() {
    return ConnectionProvider.builder("orders")
            .maxConnections(12)
            .pendingAcquireMaxCount(24)
            .pendingAcquireTimeout(Duration.ofMillis(500))
            .build();
}
~~~

This snippet is a **configuration fragment inside a `@Configuration` class** with proper `@Bean` imports, not a standalone Java class. Create a matching bean for Payments and inject the appropriately named provider into `HttpClient.create(provider)` before building `WebClient`.

**Resource ownership:** when a provider is shared across `HttpClient`s, never dispose it while any request or `WebClient` still uses it. Tie shutdown to the application lifecycle, never per call.

### 9.2. Separating pools does not guarantee separating event loops

Two `ConnectionProvider`s isolate **connection pools and queues**, yet Reactor Netty may still use **shared event-loop resources**. If a listener/event-loop thread is blocked by CPU-heavy work, `block()`, or a long synchronous callback, Orders still suffers despite its dedicated socket budget.

Never block an event loop with large file parsing, blocking JDBC, `Thread.sleep`, or long synchronous calls. Use appropriate schedulers/I/O models or separate workloads at the service level when reliability demands it. Pool isolation does not replace **thread/CPU isolation**.

### 9.3. Observing saturation

Reactor Netty exposes active/idle/pending connection metrics per connection provider when metrics are enabled. Exact meter names/labels depend on Reactor Netty and Micrometer versions, so inspect your runtime's actual metrics. Give providers distinct names like `orders` and `payments` to track which upstream hits ceilings; avoid arbitrary URL or tenant ID labels.

## 10. OkHttp: ConnectionPool differs from Dispatcher

OkHttp has `ConnectionPool` and `Dispatcher`. These two concepts are often misunderstood:

| Component | What it actually controls | Not synonymous with |
| --- | --- | --- |
| `ConnectionPool(maxIdleConnections, keepAliveDuration, unit)` | Number of **idle connections** retained for reuse and their idle lifetime | **Not max active connections** |
| `Dispatcher.setMaxRequests(...)` | Limit on **asynchronous** requests executing via dispatcher | Not connection pool size |
| `Dispatcher.setMaxRequestsPerHost(...)` | Limit on concurrent async requests per host | Does not gate synchronous `Call.execute()` the way it schedules async calls |
| `OkHttpClient.Builder.callTimeout(...)` | Deadline for a single OkHttp `Call` | Not a business deadline if retrying multiple Calls |
| `OkHttpClient.Builder.connectionPool(...)` | Selects which pool object is used | Does not create a complete business bulkhead |

### 10.1. Creating independent clients

~~~java
import java.util.concurrent.TimeUnit;
import okhttp3.ConnectionPool;
import okhttp3.Dispatcher;
import okhttp3.OkHttpClient;

Dispatcher ordersDispatcher = new Dispatcher();
ordersDispatcher.setMaxRequests(12);
ordersDispatcher.setMaxRequestsPerHost(12);

Dispatcher paymentsDispatcher = new Dispatcher();
paymentsDispatcher.setMaxRequests(16);
paymentsDispatcher.setMaxRequestsPerHost(16);

OkHttpClient ordersClient = new OkHttpClient.Builder()
        .connectionPool(new ConnectionPool(
                6, 5, TimeUnit.MINUTES))
        .dispatcher(ordersDispatcher)
        .callTimeout(3, TimeUnit.SECONDS)
        .build();

OkHttpClient paymentsClient = new OkHttpClient.Builder()
        .connectionPool(new ConnectionPool(
                10, 5, TimeUnit.MINUTES))
        .dispatcher(paymentsDispatcher)
        .callTimeout(5, TimeUnit.SECONDS)
        .build();
~~~

This uses common **OkHttp 4.x** Java APIs; when using 5.x, verify matching dependencies and APIs.

**Two critical warnings:**

1. `new ConnectionPool(6, ...)` means retaining at most **6 idle connections**—**not** capping active requests or sockets at 6.
2. `Dispatcher` bounds concurrency of **async enqueued calls**. Synchronous `Call.execute()` is not "queued by Dispatcher" like `enqueue()`; if synchronous calls need a bulkhead, add an application-layer semaphore/concurrency limiter.

Thus this snippet establishes independent resource ownership, **not a strict max-sockets model** equivalent to an Apache connection pool. When a hard cap is required, combine a tested bulkhead or select an HTTP engine supporting hard connection caps.

### 10.2. The `newBuilder()` trap

~~~java
OkHttpClient base = new OkHttpClient.Builder()
        .connectionPool(new ConnectionPool())
        .build();

OkHttpClient copy = base.newBuilder().build();
~~~

`newBuilder()` typically **shares the original client's `ConnectionPool` and `Dispatcher`** to reuse connections and settings. Creating `copy` this way **does not isolate resources**. To isolate, explicitly supply a fresh `new ConnectionPool(...)` and `new Dispatcher()` to the new builder or construct an independent `new OkHttpClient.Builder()` as shown earlier.

**Lifecycle:** close the response body after every call (for instance `try (Response response = client.newCall(request).execute())`). Only when retiring an exclusively owned client should you shut down its dispatcher executor and evict idle connections per application lifecycle. Never shut down resources still used by another client.

### 10.3. HTTP/2 makes connection counts diverge even further from concurrency

OkHttp can use HTTP/2 when transport/server conditions permit. Multiple streams on one connection can drive in-flight request counts well above idle/active socket counts, so protecting an upstream requires capping **logical calls/concurrency** at the appropriate layer rather than only tuning `ConnectionPool`.

## 11. JDK HttpClient: separate client and semaphore per downstream

JDK `java.net.http.HttpClient` performs internal connection reuse, and you can instantiate a dedicated instance per upstream to minimize pool sharing. However, the standard JDK `HttpClient` API **does not directly provide** a simple knob equivalent to Apache's `setMaxConnTotal`/`perRoute` for active sockets per target system.

Use **one `HttpClient` per dependency** when configuration/connection-reuse isolation is needed, paired with a **semaphore bulkhead** to bound logical calls.

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;

public final class LimitedJdkCaller {
    private final HttpClient client;
    private final Semaphore permits;

    public LimitedJdkCaller(int maxConcurrentCalls) {
        if (maxConcurrentCalls < 1) {
            throw new IllegalArgumentException("maxConcurrentCalls < 1");
        }
        this.client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(2))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();
        this.permits = new Semaphore(maxConcurrentCalls, true);
    }

    public String get(URI uri) throws Exception {
        if (!permits.tryAcquire(500, TimeUnit.MILLISECONDS)) {
            throw new IllegalStateException("Upstream bulkhead full");
        }
        try {
            HttpRequest request = HttpRequest.newBuilder(uri)
                    .timeout(Duration.ofSeconds(4))
                    .GET()
                    .build();

            HttpResponse<String> response = client.send(
                    request, HttpResponse.BodyHandlers.ofString());

            if (response.statusCode() != 200) {
                throw new IllegalStateException(
                        "Upstream HTTP " + response.statusCode());
            }
            return response.body();
        } finally {
            permits.release();
        }
    }
}
~~~

This pattern is a **synchronous JDK client** using `BodyHandlers.ofString()` so the body is fully read before releasing the permit. Do not apply it naively to streaming:

- If using `BodyHandlers.ofInputStream()`, hold the permit **until the caller finishes reading/closing the stream**.
- If using `sendAsync()`, release the permit via completion/cancellation lifecycle hooks—**never** immediately when `sendAsync()` returns the `CompletableFuture`.
- On Java 21+, `HttpClient` adds lifecycle closing methods; Java 17 has a different API/lifecycle. Check your JDK version instead of calling `close()` blindly where it will not compile.

**Security:** if callers can supply arbitrary `URI`s, validate scheme/host/port/allowlists before sending, and guard against redirects/SSRF. A semaphore does not replace destination validation.

## 12. Bulkheads are more than just connection pools

A single upstream request can consume multiple resource types:

~~~mermaid
flowchart LR
    A["Logical request"] --> B["Permit / concurrency slot"]
    B --> C["Pending pool acquire"]
    C --> D["TCP/TLS connection or HTTP/2 stream"]
    D --> E["Response body consumption"]
    E --> F["Release permit + connection/stream"]
~~~

Determine **which stages the permit covers**. For streaming HTTP response bodies, releasing the permit right after receiving **headers** lets the downstream remain tied up on the connection/stream while the application admits a flood of new calls. Hold the permit until the stream completes, closes, or is cancelled.

### 12.1. Synchronous bulkhead

With `RestClient` or blocking JDK `HttpClient`, `Semaphore.tryAcquire(timeout)` can wrap the entire call and body processing. Requirements:

- Acquire the permit before the network call.
- Never wait indefinitely for a permit.
- Release the permit in `finally`.
- Do not hold the permit during retry backoff when no HTTP call is running unless policy explicitly requires it (avoiding needlessly blocking other callers).
- Cap concurrent calls **per upstream**; never use one shared semaphore if isolation is desired.

### 12.2. Reactive bulkhead

With `WebClient`, never call blocking `Semaphore.acquire()` on a Reactor event loop. Use a Reactor-aware operator or bulkhead that **releases on completion/error/cancel**, such as `usingWhen` or a Resilience4j Reactor integration. Guard against double-releasing permits during cancellation races.

If rolling a custom reactive semaphore, thoroughly test `onError`, `onComplete`, `cancel`, retries/resubscriptions, and permit cleanup when a downstream never subscribes. Prefer well-tested bulkhead libraries over writing complex concurrent primitives from scratch.

### 12.3. Do not use oversized bounded queues to mask overload

A queue of 10,000 requests may simply turn an upstream outage into heap pressure and mass timeouts. Aim for **bounded waiting + fail fast + backpressure**, clear caller errors, and appropriate retry policies—rather than trying to enqueue every request.

## 13. Timeouts and retries must align with pool boundaries

Separating pools shrinks the blast radius, yet retries can still trigger a **retry storm inside an isolated pool**:

- Payments slows down; all 20 connections are busy.
- 200 requests queue on the pool.
- After a 5-second timeout, callers retry.
- Pending climbs further, prolonging pool saturation.
- Independent Orders stays healthy unless shared CPU/threads saturate, while Payments compounds its own outage.

A reliable retry policy requires:

1. **Error classification:** HTTP 429/503 differ from 400/401/415; timeouts do not guarantee the server did not process the call.
2. **Idempotency:** GETs can usually be retried within bounds; state-mutating POSTs need keys/contracts or reconciliation. For instance, an `Idempotency-Key` header only deduplicates when **the server implements and honors** its semantics; preserve the exact key and payload across attempts of one operation.
3. **Body replayability:** one-shot streaming uploads/`InputStream`s may not be replayable.
4. **Attempt limit and overall deadline:** all retries and backoffs must fit within budget.
5. **Backoff + jitter:** prevent synchronized retry bursts after an outage.
6. **`Retry-After`:** parse delta-seconds/HTTP-date when provided by the server, bounded by deadline.
7. **Connection acquire behavior:** never retry immediately and endlessly when the pool is full; saturation normally calls for backpressure or a circuit breaker.
8. **Layer ownership:** Apache automatic retries + Spring Retry + gateway retries can multiply attempts; never stack layers unintentionally.

**Do not treat pool acquire timeout as a "definitely retryable transient network glitch."** When a pool fills because requests are running slow, immediate retries usually just lengthen the queue.

### 13.1. Distinguishing four timeouts

| Timeout | Example source | Question |
| --- | --- | --- |
| Pool acquire | Apache `connectionRequestTimeout`, Netty `pendingAcquireTimeout` | How long to wait for a slot? |
| TCP connect | JDK `connectTimeout`, Netty `CONNECT_TIMEOUT_MILLIS` | How long to open a new connection? |
| Response/read | Apache `responseTimeout`, Netty `responseTimeout`, OkHttp `readTimeout` | How long to wait for response/bytes? |
| Total deadline | JDK request timeout, OkHttp `callTimeout`, Reactor operators + business deadline | How long for one attempt or the entire business operation? |

Timeout APIs carry different semantics and may apply to a single attempt or an entire Call; never assume equivalence just because they share unit seconds. **Total deadlines across multi-attempt business flows** normally belong at the orchestration layer.

## 14. Reading/closing response bodies: prerequisite for pools to function

When a response holds onto a connection, the pool cannot grant that connection to another request. Thus curing starvation is not just enlarging pools; you must **consume and release entities/bodies properly**.

| Client API | Safe usage | Common trap |
| --- | --- | --- |
| Apache HttpClient 5 classic | `client.execute(request, HttpClientResponseHandler<T>)` | Holding raw response/stream unclosed |
| Spring `RestClient` | `retrieve().body(...)`, `toEntity(...)`, or read inside `exchange(...)` | Returning raw `InputStream` outside callback |
| Spring `WebClient` | `retrieve().bodyToMono/Flux`, `exchangeToMono/Flux` handled in callback | Failing to consume/release body; failing to release raw `DataBuffer` |
| OkHttp | `try (Response response = call.execute()) { ... }` | Forgetting `Response.close()` |
| JDK `HttpClient` | `BodyHandlers.ofString/ofByteArray`; close stream handlers | `ofInputStream()` left open indefinitely |

### 14.1. Apache response handler

~~~java
import org.apache.hc.client5.http.classic.methods.HttpGet;
import org.apache.hc.core5.http.io.entity.EntityUtils;

String result = ordersClient.execute(
        new HttpGet("https://orders.partner.example/v1/health"),
        response -> {
            if (response.getCode() != 200) {
                throw new IllegalStateException(
                        "Orders HTTP " + response.getCode());
            }
            return response.getEntity() == null
                    ? ""
                    : EntityUtils.toString(response.getEntity());
        });
~~~

The handler ensures the response is processed inside `execute`'s managed resource lifecycle. Never read multi-GB bodies via `EntityUtils.toString(...)`; this snippet suits small payloads and needs size bounds in production.

### 14.2. WebClient needing status code without body

~~~java
Mono<Integer> code = ordersWebClient.get()
        .uri("/v1/health")
        .exchangeToMono(response ->
                response.releaseBody()
                        .thenReturn(response.statusCode().value()));
~~~

This sits in a context with `ordersWebClient` and `reactor.core.publisher.Mono` imported. `releaseBody()` explicitly discards the body. For streaming `Flux`, maintain proper lifecycles until complete/error/cancel; never retain raw `ClientResponse` to read after the callback finishes.

### 14.3. Long-running streams must have separate budgets

SSE, gRPC-like streaming, very long NDJSON, or large downloads can hold connections/streams for **minutes or hours**. If they share a pool with critical lookups, lookups can stall even though streaming is healthy. Separate traffic classes or set distinct concurrency caps with explicit cancellation handling.

## 15. Isolation test: upstream A hangs, B still responds

A trustworthy test must demonstrate **resource separation**, not merely inspect configuration. Stand up two loopback HTTP servers:

- Server **A** accepts a request and waits on a latch before returning its body.
- Server **B** responds immediately.
- Client A has its own manager capped at 1 connection; Client B has its own manager capped at 1 connection.
- While A holds its connection, B still returns `"B-OK"`.

### 15.1. Java 17+ and Apache HttpClient 5 example

~~~java
import com.sun.net.httpserver.HttpServer;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

import org.apache.hc.client5.http.classic.methods.HttpGet;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.core5.http.io.entity.EntityUtils;

public final class PoolIsolationProbe {

    private static void reply(
            com.sun.net.httpserver.HttpExchange exchange,
            String value) throws java.io.IOException {

        byte[] bytes = value.getBytes(StandardCharsets.UTF_8);
        exchange.sendResponseHeaders(200, bytes.length);
        try (var output = exchange.getResponseBody()) {
            output.write(bytes);
        }
    }

    public static void main(String[] args) throws Exception {
        CountDownLatch aArrived = new CountDownLatch(1);
        CountDownLatch releaseA = new CountDownLatch(1);

        HttpServer serverA = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);
        serverA.createContext("/slow", exchange -> {
            try {
                aArrived.countDown();

                if (!releaseA.await(5, TimeUnit.SECONDS)) {
                    reply(exchange, "A-TIMEOUT");
                    return;
                }
                reply(exchange, "A-OK");
            } catch (InterruptedException interrupted) {
                Thread.currentThread().interrupt();
                exchange.close();
            }
        });

        HttpServer serverB = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);
        serverB.createContext("/fast", exchange -> reply(exchange, "B-OK"));

        serverA.start();
        serverB.start();

        ExecutorService executor = Executors.newSingleThreadExecutor();
        try (CloseableHttpClient clientA = PartnerClients.create(1);
             CloseableHttpClient clientB = PartnerClients.create(1)) {

            String urlA = "http://127.0.0.1:"
                    + serverA.getAddress().getPort() + "/slow";
            String urlB = "http://127.0.0.1:"
                    + serverB.getAddress().getPort() + "/fast";

            Future<String> slowA = executor.submit(() ->
                    clientA.execute(new HttpGet(urlA), response ->
                            EntityUtils.toString(response.getEntity())));

            if (!aArrived.await(2, TimeUnit.SECONDS)) {
                throw new AssertionError("A did not receive request");
            }

            // A is still occupying manager A's slot.
            String fastB = clientB.execute(
                    new HttpGet(urlB),
                    response -> EntityUtils.toString(response.getEntity()));

            if (!"B-OK".equals(fastB)) {
                throw new AssertionError("B was impacted");
            }

            releaseA.countDown();
            String aResult = slowA.get(3, TimeUnit.SECONDS);

            if (!"A-OK".equals(aResult)) {
                throw new AssertionError("A returned wrong result");
            }

            System.out.println("PASS: slow A did not block B");
        } finally {
            releaseA.countDown();
            executor.shutdownNow();
            serverA.stop(0);
            serverB.stop(0);
        }
    }
}
~~~

**Assumptions:** `PartnerClients.create(1)` is the helper from Section 7 creating a **new manager per call** with compatible Apache HttpClient 5 dependencies. The Java module system may require `requires jdk.httpserver;` if running on the module path.

This test proves **B does not wait on manager A's slot**. It does not prove B always meets its latency SLA under all conditions, because JVM thread scheduling, OS, and network remain shared resources. Benchmarking requires measuring many samples with reasonable latency thresholds and realistic load.

### 15.2. Negative test: using one shared manager with max=1

To make **why pool separation matters** crystal clear, build a variant:

1. Create **one** `PoolingHttpClientConnectionManager` with `maxTotal=1` and `maxPerRoute=1`.
2. Attach **that same manager** to Client A and Client B (within test scope, managing lifetime properly).
3. Have A hold the connection without responding yet.
4. Have B send a GET; request B must wait or hit **connection request timeout**, even though B targets a different route.
5. Release A and verify B proceeds if it has not timed out.

**Caution:** never let Client A close the shared manager while B is still using it. For this demo, manage the manager through one owner or configure `setConnectionManagerShared(true)` per API, then close the manager after the test. In production, avoid ambiguous ownership.

### 15.3. Testing multiple routes, same host, and HTTP/2

Beyond testing A/B on different ports, test **same host, different paths**. Two paths can share one route where per-route limits do not distinguish them. Build separate pools/bulkheads per logical dependency to prove a long download does not block short GETs.

When testing HTTP/2 multiplexing, use a test server genuinely supporting h2/TLS ALPN and measure **concurrent streams**. Do not infer HTTP/2 simply because the client configured `HTTP_2` while the server fell back to HTTP/1.1.

## 16. Network and resource failure test matrix

| Scenario | Setup | Observation/assertion |
| --- | --- | --- |
| A slow, B normal | A holds response; B fast GET | B uses separate pool, zero pending from A |
| Shared manager `maxTotal=1` | A holds connection | B must wait/timeout on pool despite distinct host |
| Per-route cap on shared pool | A heavy traffic, B light | A stays under route cap, yet global pool is still shared |
| Same host, different paths | A long download, B lookup | Per-route does not isolate by path automatically |
| HTTP/2 multiple streams | Real h2 server | Connection count differs from request concurrency |
| Pool pending full | Request burst > limits | Fail fast; pending does not grow unboundedly |
| Pool acquire timeout | All slots busy | Pool wait failure, distinct from connect timeout |
| Connect timeout | Target refuses/drops TCP | Network error, not treated as an HTTP status |
| Response timeout | Server withholds headers/body | Transport-specific exception; resources cleaned up |
| 429/503 | Upstream overloaded | Bounded retries with backoff/`Retry-After` |
| POST response lost | Server writes then drops response | No duplicate business retries |
| Unclosed streaming body | Consumer holds stream | Leased/pending rises; test verifies fix via close/cancel |
| Multiple app replicas | Scale out pods | Verify aggregate upstream connection budget |
| DNS/proxy change | Route shifts | Do not mechanically assume hostname equals pool key |
| Cross-origin redirect | `Location` to another host | No leaked tokens; proper route/pool budget |
| Shutdown | `AppContext` closes clients/providers | Zero lingering idle sockets or threads |
| Load spike | Input exceeds concurrency | Critical upstreams preserve headroom |

Do not merely mock `client.get(...)` and declare isolation proven; observing **connection manager stats, server request counts, and latency under controlled load** is an essential part of verification.

## 17. Observability for multiple pools

Separate pools are generally easier to operate because every metric maps clearly to a dependency:

| Metric | Meaning | Action when unhealthy |
| --- | --- | --- |
| `pool.leased` / `active` | Connections currently in use | Inspect body hold time, response latency, retries |
| `pool.available` / `idle` | Reusable connections | Inspect overprovisioning and idle retention |
| `pool.pending` | Requests waiting to acquire | Investigate saturation, bursts, slow downstreams |
| `pool.max` | Current connection cap | Check against socket budgets and upstream caps |
| `pool.acquire.duration` | Time waiting for a slot | Separate from connect and response times |
| `http.client.inflight` | Active logical calls | Essential because HTTP/2 runs multiple streams per connection |
| `http.client.duration` | Latency by dependency, method, route template | Inspect p95/p99 and timeout distributions |
| `http.client.status` | 429/5xx, 4xx per upstream | Check quotas and contracts |
| `retry.attempts` | Extra attempts per business operation | Prevent retry amplification |
| `bulkhead.rejected` | Requests rejected due to full slots/queues | Indicates need for backpressure/capacity |
| `connection.open.failures` | DNS/TCP/TLS issues | Never equate with HTTP 500 |

Recommended low-cardinality labels: `downstream=orders`, `method=GET`, `route=/v1/orders/{id}`, `status_class=5xx`. Avoid labels containing raw URIs, user IDs, emails, tokens, or idempotency keys; logs/traces must redact `Authorization`/`Cookie` and sensitive bodies.

### 17.1. Symptoms and how to distinguish them

**Orders pending high, Payments normal:** Orders pool may be too small or Orders upstream slow. Check Orders' own leased/pending counts and response timings.

**Orders and Payments pending both high:** inspect shared resources (CPU, event loops, threads, proxies, file descriptors, DNS), retry amplification, or overall concurrency problems. Splitting pools cannot cure every bottleneck.

**High `leased` without QPS growth:** may reflect slow body reads, long streams, body leaks, connection stalls, or rising upstream latency. Never raise `maxConnections` before finding the cause.

**Plenty of `available` yet high timeouts:** could be connect/TLS failures, route mismatches, pending in a different sub-pool, slow server processing, or thread deadlocks; never conclude "pool has free sockets so timeouts are impossible."

## 18. Deployment and operations checklist

Before shipping pool separation to production:

- [ ] Identify logical upstreams and critical vs. long-running traffic groups.
- [ ] Choose pool boundaries by dependency, not merely DNS hostname.
- [ ] Measure traffic, latency, bursts, body sizes, and connection hold times.
- [ ] Budget total connections **per instance and across replicas**.
- [ ] Confirm per-route and total pool caps have the expected semantics in your HTTP engine version.
- [ ] Create **dedicated managers/providers** for each group requiring isolation.
- [ ] Avoid silently sharing pools via `newBuilder()`, global providers, or shared managers.
- [ ] Add per-upstream concurrency bulkheads, especially for HTTP/2 and streaming.
- [ ] Enforce bounded pending queues, acquire timeouts, and fail-fast behavior.
- [ ] Configure connect, response/read timeouts, and overall business deadlines.
- [ ] Bound retries with backoff/jitter, `Retry-After`, and idempotency policies.
- [ ] Ensure response bodies are consumed/closed/cancelled cleanly per lifecycle.
- [ ] Assign clear ownership for shutting down clients, providers, connection managers, and executors.
- [ ] Monitor active/leased/idle/pending/acquire duration per dependency.
- [ ] Test one upstream hanging or dropping connections while sibling upstreams keep working.
- [ ] Load test concurrency across multiple replicas so aggregate upstream capacity is respected.
- [ ] Check proxies, redirects, TLS, and ensure zero credential leaks across destinations.
- [ ] Never log tokens, PII, financial payloads, or raw URIs containing sensitive data.

## 19. Common mistakes

**"Having `maxConnPerRoute` isolates all upstreams completely."** False. The total pool and shared resources are still contested; different paths on the same host can share a route.

**"Separating two `RestClient` objects guarantees two connection pools."** False. Check the underlying request factory, HTTP engine, and actual manager.

**"`ConnectionProvider.maxConnections(20)` means at most 20 sockets for the whole app."** Not necessarily. Reactor Netty usually pools per remote destination, so one provider can hold multiple pools; other clients/providers open additional connections.

**"OkHttp `ConnectionPool(10, ...)` caps active requests at 10."** False. It controls retained idle connections, not a hard cap on active calls.

**"OkHttp `Dispatcher` limits synchronous `Call.execute` just like `enqueue`."** False. Dispatcher settings govern async request scheduling; synchronous calls need a dedicated bulkhead for hard concurrency caps.

**"OkHttp `newBuilder()` creates a new pool."** Not by default. It normally shares the `ConnectionPool` and `Dispatcher` unless explicitly replaced.

**"JDK `HttpClient` has `setMaxConnPerRoute` like Apache."** The standard API lacks an equivalent knob; isolate `HttpClient` instances per upstream and apply semaphore/concurrency limits.

**"HTTP/2 one connection = one request."** False. Many streams share one connection, so logical in-flight limits are still required.

**"Enlarging the pool fixes all timeouts."** False. It may simply mask body leaks, slow downstreams, retry storms, or shared CPU bottlenecks.

**"Connection acquire timeout is TCP connect timeout."** False. One waits for a pool slot; the other waits to establish a new network connection.

**"Dedicated pools guarantee A can never affect B."** Not absolute. Event loops, threads, FDs, proxies, DNS, and CPU may still be shared.

**"Once response headers arrive, the connection returns to the pool."** Not necessarily. Streaming or unclosed bodies keep holding the connection or stream.

**"Retrying continuously when the pool pending queue is full helps."** It usually enlarges the queue; apply backpressure, circuit breakers, deadlines, and fail fast.

**"Create a new client/pool per API call for isolation."** Never. Pools must be **reused within an upstream's scope** and closed at application shutdown, never created and closed per request.

## 20. Comprehensive exercise

You operate a Java application calling three partners: Orders (latency-sensitive), Payments (transaction writes), and Documents (file streaming). Implement the following:

1. Measure QPS, p95/p99 latency, pool `leased/pending`, and waiting requests for each upstream.
2. Build a **one pool per upstream** architecture with concrete connection caps and timeouts aligned to measured budgets.
3. With Apache HC5, create three separate `PoolingHttpClientConnectionManager`s and `CloseableHttpClient`s, wiring them into Spring `RestClient`s via `HttpComponentsClientHttpRequestFactory`.
4. With `WebClient`/Reactor Netty, create separate `ConnectionProvider`s and verify providers are not implicitly shared.
5. Add concurrency bulkheads for Documents streaming and Payments; guarantee permit release on completion, error, and cancellation.
6. Using the slow Server A test from Section 15, verify Orders B keeps responding while all of A's slots are leased.
7. Build a negative test with one shared manager (`maxTotal=1`); observe B hitting pending/acquire timeout while A holds the connection.
8. Enable HTTP/2 if supported by your test server and observe request concurrency diverging from connection count.
9. Simulate Payments returning 503 or timing out after POST; confirm no duplicate transaction retries and no queue budget overrun.
10. Scale the application to multiple replicas; calculate aggregate possible connections per upstream to avoid exceeding partner quotas/SLAs.
11. Collect metrics tagged by dependency name without raw URIs or user IDs as labels.
12. Run chaos tests: A hangs, A DNS fails, A resets TCP, A sends oversized bodies; verify B stays unaffected aside from known shared bottlenecks.

### Self-check questions

**Question 1.** Why does `maxConnPerRoute` not guarantee complete isolation?  
**Answer:** Routes still share `maxTotal` and other shared resources; a single upstream with multiple routes or different paths on the same host can compete for the budget.

**Question 2.** To give two Spring `RestClient`s independent pools with Apache HttpClient 5, what must be separated?  
**Answer:** Create two separate connection managers and two separate `CloseableHttpClient`s, then attach them to two request factories/`RestClient`s for their respective upstreams.

**Question 3.** With Reactor Netty, does creating a new `WebClient` guarantee a new pool?  
**Answer:** No. Check the connector and `ConnectionProvider`; supply a dedicated provider for true pool isolation.

**Question 4.** Does OkHttp `ConnectionPool(maxIdle=10, ...)` limit concurrent calls to 10?  
**Answer:** No. It primarily caps idle connections; concurrency must be managed via an appropriate dispatcher or bulkhead.

**Question 5.** Why does HTTP/2 require bulkheads beyond connection counts?  
**Answer:** A single connection can carry multiple concurrent streams, so request concurrency does not equal connection count.

**Question 6.** When a download response body remains unclosed, how can the connection be affected?  
**Answer:** It may stay held/ineligible for reuse, causing `leased`/`pending` to climb and leading to saturation.

**Question 7.** How does pool acquire timeout differ from read timeout?  
**Answer:** Acquire timeout limits waiting for a connection slot; read/response timeout covers waiting for response/bytes during an HTTP exchange.

**Question 8.** If Payments has its own pool yet the application blocks the entire Reactor event loop, is Orders guaranteed to be unaffected?  
**Answer:** No. Pool isolation does not separate CPU, event loops, or thread resources; avoid blocking and protect shared resources.

> **Remember:** Separating pools per **logical target system** establishes dedicated connection and queue budgets so one upstream's failure cannot consume another's resources. However, **a per-route cap is not a reservation**, **connection caps do not always equal request concurrency**, and **separate pools do not isolate every shared resource**. Combine dedicated pools, bounded queues, semaphore bulkheads, timeouts/deadlines, semantically safe retries, and slow-A/fast-B tests to prove resilience against cascading failures.
