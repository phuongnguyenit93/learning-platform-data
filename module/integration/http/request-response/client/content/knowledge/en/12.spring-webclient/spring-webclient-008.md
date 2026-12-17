# Reactor Netty HttpClient and Customizing ConnectionProvider in Spring WebClient

An application repeatedly calling HTTP APIs should not open a new TCP/TLS connection for every request, yet it must also avoid opening unbounded connections when an upstream slows down. **Spring WebClient** can use **Reactor Netty HttpClient** as its HTTP transport; **ConnectionProvider** manages acquiring and reusing connections, as well as queuing acquisition requests when the pool reaches its limit.

This is one of the most consequential decisions in building a reliable HTTP client. Too small a pool inflates wait times, while an unbounded pool or queue can overload the upstream, exhaust file descriptors, spike memory, and amplify timeouts and retries. Outages rarely stem from `webClient.get()` syntax—they stem from **the underlying transport resources**.

This lesson belongs to the **Spring WebClient** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module. Within the module scope, we design reliable HTTP clients from URIs, headers, methods, and responses through authentication, timeouts, retries, observability, connection management, and testing abnormal network scenarios. The focus here is **Reactor Netty HttpClient**, **ConnectionProvider**, integrating them with **WebClient**, tuning, and lifecycle management.

After this lesson, you will be able to:

- Distinguish **WebClient**, **ReactorClientHttpConnector**, **HttpClient**, **ConnectionProvider**, **LoopResources**, and physical connections.
- Create a dedicated `ConnectionProvider` per upstream, bounding **maxConnections**, **pendingAcquireMaxCount**, and **pendingAcquireTimeout**.
- Apply **maxIdleTime**, **maxLifeTime**, background eviction, and FIFO/LIFO reuse strategies.
- Configure **connect timeout**, **response timeout**, and **overall deadlines**, understanding why they do not substitute for one another.
- Manage pool and event-loop resources over the application lifecycle instead of creating/disposing pools per request.
- Coordinate pooling with **backpressure**, concurrency limits, retries, circuit breakers, and streaming responses.
- Observe active/idle/pending pool metrics and distinguish pool saturation from upstream response timeouts.
- Test behavior when connections stall, pools fill up, requests cancel, response bodies remain unconsumed, or servers close idle sockets.

> **Version note:** Examples use common APIs from **Spring Framework 6.x**, **Reactor Netty 1.1/1.2**, and Java 17+. Spring Boot normally manages compatible versions; avoid mixing mismatched Reactor Netty versions outside the BOM. Method names, settings, and metrics can vary by version—verify against your runtime dependencies' Javadocs. **`https://api.example.com`** is an illustrative upstream only.

## 1. WebClient connection architecture

**WebClient** is Spring's reactive HTTP client API. WebClient itself is neither a socket, a pool, nor a Netty event loop. When Reactor Netty serves as the transport, layers compose as follows:

~~~mermaid
flowchart TD
    A["Service / Gateway"] --> B["Spring WebClient"]
    B --> C["ReactorClientHttpConnector"]
    C --> D["Reactor Netty HttpClient"]
    D --> E["ConnectionProvider"]
    E --> F["Per-remote-endpoint pool"]
    F --> G["Idle / active connections"]
    D --> H["LoopResources - event loops"]
    G --> I["TCP/TLS or HTTP/2 connection"]
    H --> I
    I --> J["Proxy / API gateway / upstream"]
~~~

| Component | Primary job | What it is not |
| --- | --- | --- |
| **WebClient** | Fluent request builder, URI, headers, body inserters, status/body extraction | Does not directly dictate how many sockets open |
| **ReactorClientHttpConnector** | Bridges WebClient's SPI to Reactor Netty `HttpClient` | Not an independent pool |
| **reactor.netty.http.client.HttpClient** | HTTP transport: protocol, connect, TLS, timeouts, proxy, wiretap, handlers | Not JDK `java.net.http.HttpClient` |
| **ConnectionProvider** | Acquires/creates/reuses connections and queues pending acquire requests | Not a requests-per-second rate limiter |
| **LoopResources** | Manages Reactor Netty event-loop threads | Not a dedicated thread per request |
| **Connection** | Concrete network link; may serve multiple HTTP exchanges per protocol | Not necessarily a 1:1 match with a logical WebClient call |

**Reactor Netty HttpClient** and **JDK HttpClient** are distinct implementations with different APIs, pooling, timeouts, and threading models. Never mistakenly import `java.net.http.HttpClient` when configuring `ReactorClientHttpConnector`.

### 1.1. Requests run only upon subscription

~~~java
import reactor.core.publisher.Mono;

Mono<ProductDto> response = webClient.get()
        .uri("/v1/products/{id}", "SKU-42")
        .retrieve()
        .bodyToMono(ProductDto.class);

// The lines above only build the pipeline. Once a caller subscribes,
// the reactive chain triggers the request.
~~~

**Mono** describes deferred work, not pre-fetched data. If nobody subscribes (or returns the Mono for the framework to subscribe to), do not expect a request to hit the server. Conversely, **subscribing twice to a standard cold WebClient Mono can issue two HTTP requests**. That matters especially for POSTs and side-effecting operations.

### 1.2. One logical request is not one socket

- **HTTP/1.1 keep-alive** reuses one connection across sequential requests.
- Concurrent HTTP/1.1 requests typically require multiple connections, subject to transport limits.
- **HTTP/2** multiplexes multiple streams over a single TCP/TLS connection; stream count differs from connection count.
- A request involving redirects, retries, or authentication challenges can span multiple network exchanges or even hosts.
- A response whose status/headers arrived while its body is still streaming continues holding exchange resources.

Therefore, measure **connection count**, **pending acquires**, **logical requests**, and **total processing time** as separate quantities.

## 2. Why customize ConnectionProvider?

Conceptually, `ConnectionProvider` tracks connections per remote endpoint and state:

~~~mermaid
flowchart TD
    R["Subscribed WebClient request"] --> A{"Acquire connection"}
    A -->|"Reusable connection available"| B["Use idle connection"]
    A -->|"Pool below limit"| C["Open new connection"]
    A -->|"Limit reached"| D{"Pending queue has space?"}
    D -->|Yes| E["Wait for returned connection"]
    D -->|No| F["Fail acquire early"]
    E -->|"Timed out waiting"| G["Pending acquire timeout"]
    E -->|"Suitable connection freed"| B
    B --> H["Send / receive HTTP"]
    C --> H
    H -->|"Body finished"| I{"Connection healthy?"}
    I -->|Yes| J["Return to pool or keep using"]
    I -->|No| K["Close connection"]
~~~

This simplified model is useful for sizing limits. Real behavior also depends on HTTP/2 multiplexing, proxies, request cancellation, TLS handshakes, idle eviction, and network events. **Never assume a 200 status immediately returns the connection to the pool when headers arrive.**

Three foundational parameters:

| Parameter | Effect | Common mistake |
| --- | --- | --- |
| **maxConnections** | Caps connections the pool creates/maintains per target group per provider policy | Mistaking it for a global requests/sec cap |
| **pendingAcquireMaxCount** | Caps how many acquire requests wait when no connection is ready | Setting an enormous queue and letting callers wait indefinitely |
| **pendingAcquireTimeout** | Caps how long a request waits to acquire a connection | Confusing it with server TCP connect timeout |

In Reactor Netty, a provider typically maintains pools **per remote address/endpoint**; **`maxConnections` should not be assumed to cap total TCP connections across every hostname or across all application instances**. With 10 instances each running its own pool, total connections hitting a partner can far exceed one instance's `maxConnections`.

### 2.1. Why must the pending queue be bounded?

Suppose upstream handles at most 20 concurrent requests taking 5 seconds each. If thousands of client requests wait in line:

- Latency climbs before requests are even sent; caller deadlines may expire while sitting in the queue.
- Memory retains subscriptions, contexts, headers/bodies, and associated objects.
- When the upstream recovers, a huge backlog slams it as a fresh traffic spike.
- Requests no longer valuable to the business stay queued unless cancellation propagates cleanly.

**A bounded queue and a short, controlled acquire timeout** are generally safer than unbounded queuing. However, fail-fast errors must be classified as **local capacity / pool acquisition** failures, never labeled HTTP 503 when upstream never returned 503.

### 2.2. Is ConnectionProvider a business semaphore?

No. `ConnectionProvider` manages HTTP transport connections. It knows nothing about:

- Which calls are payments, order creations, or stock lookups.
- Per-minute API key or tenant quotas.
- Whether a request triggers heavy or light CPU load upstream.
- How many HTTP/2 streams each connection allows in every environment.
- Retries originating across multiple clients or instances.

Pair the provider with application-level **concurrency limits, rate limiters, retry budgets, and deadlines**.

## 3. Creating a custom ConnectionProvider and wiring it to WebClient

Example configuring a catalog upstream. Numbers below are **illustrative starting assumptions**, not universal optimal defaults:

~~~java
import java.time.Duration;
import io.netty.channel.ChannelOption;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.http.client.HttpClient;
import reactor.netty.resources.ConnectionProvider;

@Configuration
public class PartnerHttpConfiguration {

    @Bean(name = "partnerConnectionProvider", destroyMethod = "dispose")
    ConnectionProvider partnerConnectionProvider() {
        return ConnectionProvider.builder("partner-catalog")
                .maxConnections(64)
                .pendingAcquireMaxCount(128)
                .pendingAcquireTimeout(Duration.ofSeconds(2))
                .maxIdleTime(Duration.ofSeconds(30))
                .maxLifeTime(Duration.ofMinutes(5))
                .evictInBackground(Duration.ofSeconds(30))
                .metrics(true)
                .build();
    }

    @Bean
    WebClient partnerWebClient(
            @Qualifier("partnerConnectionProvider")
            ConnectionProvider provider) {

        HttpClient transport = HttpClient.create(provider)
                .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 2_000)
                .responseTimeout(Duration.ofSeconds(5));

        return WebClient.builder()
                .baseUrl("https://api.example.com")
                .clientConnector(
                        new ReactorClientHttpConnector(transport))
                .defaultHeader(
                        HttpHeaders.ACCEPT,
                        MediaType.APPLICATION_JSON_VALUE)
                .build();
    }
}
~~~

**What this code does:**

1. Creates a **named `ConnectionProvider`** for metric identification rather than recreating one per request.
2. Enforces finite connection and pending-acquisition limits.
3. Separates **connect timeout** from **response timeout**.
4. Supplies that provider to the `HttpClient` backing WebClient.
5. Sets a fixed base URL and `Accept` header for the upstream.
6. Declares **`destroyMethod = "dispose"`** so Spring disposes the provider on application shutdown.

**`metrics(true)`** requires compatible instrumentation (typically Micrometer) to emit metrics. Do not enable it expecting body logging; it emits resource metrics, not wiretap logs. Omit `metrics(true)` if your project has no metrics registry configured yet.

### 3.1. Why not instantiate new ConnectionProvider inside each method?

**Wrong pattern:**

~~~java
Mono<ProductDto> fetch(String id) {
    ConnectionProvider provider = ConnectionProvider.builder(
                    "temp-pool")
            .maxConnections(10)
            .build();
    HttpClient client = HttpClient.create(provider);
    WebClient webClient = WebClient.builder()
            .clientConnector(new ReactorClientHttpConnector(client))
            .build();
    return webClient.get()
            .uri("https://api.example.com/v1/products/{id}", id)
            .retrieve()
            .bodyToMono(ProductDto.class);
}
~~~

Every call spawns a new provider/pool without disposal, destroying connection reuse, leaking resources, and bypassing pool bounds. **`WebClient`, `HttpClient`, and `ConnectionProvider`** must match component/upstream lifecycles unless strict isolation is required.

### 3.2. When are multiple pools needed?

| Architecture | Recommendation |
| --- | --- |
| Multiple endpoints on the same upstream sharing auth/timeout policies | One shared `WebClient` and pool is usually fine. |
| Separating catalog reads from payment writes | Consider distinct providers and concurrency budgets to prevent interference. |
| Upstreams with distinct proxy/TLS/CA/pinning rules | Separate transports and clients along security boundaries. |
| One API key has a lower quota than another | Add dedicated rate limiting; separate pools alone do not enforce RPS quotas. |
| Large file downloads alongside small metadata calls | Consider separate pools or bulkheads so long streams do not starve short calls. |

If multiple `HttpClient` instances share one `ConnectionProvider`, they share underlying pools per remote endpoint. Separating **`WebClient` objects** alone does not isolate network resources if they still share the same connector or provider.

## 4. ConnectionProvider tuning knobs

`ConnectionProvider` offers more options than just maximum connections. Understand each knob before adjusting it.

| Option | Practical meaning | Watch out for |
| --- | --- | --- |
| **maxConnections(n)** | Max connections managed per pool/target per implementation | Setting too high can flood upstream and exhaust sockets |
| **pendingAcquireMaxCount(n)** | Max requests queued waiting for a connection | Bounding the queue protects memory, latency, and expired callers |
| **pendingAcquireTimeout(duration)** | Max time spent waiting to acquire | Excludes connect, upload, and response time |
| **maxIdleTime(duration)** | Max idle duration in the pool | Reduces chance of reusing connections closed by server/proxy |
| **maxLifeTime(duration)** | Max total connection lifetime | Aids rotation; does not preempt an active in-flight exchange |
| **evictInBackground(duration)** | Periodic scan/eviction of expired idle connections | Adds background work; requires provider lifecycle management |
| **fifo()** | Prefers the oldest idle connection | Risks picking long-unused stale sockets |
| **lifo()** | Prefers the most recently used idle connection | May leave older idle connections unused until eviction |
| **metrics(true)** | Emits pool metrics when instrumentation is available | Watch tag cardinality and dependencies |

No single set of numbers fits every workload. A service performing small 40 ms JSON GETs behaves completely differently from an endpoint downloading 500 MiB PDFs over minutes. Size based on **concurrency, connection hold time, and upstream quotas**.

### 4.1. Preliminary sizing example

By Little's Law in steady state:

\[
L \approx \lambda W
\]

Where:

- **L** is average concurrent requests.
- **λ** is arrival rate in requests/second.
- **W** is average resource hold time in seconds.

At **100 requests/second** with an average HTTP exchange holding a connection for **0.2 seconds**, average concurrency is roughly **20**. Yet do not simply set `maxConnections` to 20 and stop:

- P95/P99 latency can be multiples of the mean.
- Traffic arrives in bursts.
- HTTP/2 multiplexing changes the request-to-connection ratio vs. HTTP/1.1.
- Streaming responses hold connections much longer.
- Each instance runs its own traffic and pool.
- Upstream capacity may sit below total client connection capacity.

Treat estimates as a starting point and **load test** to choose `maxConnections`, pending queue size, and timeouts. Never treat example values like **64/128/2s** as universal recommendations.

### 4.2. maxIdleTime vs. maxLifeTime

**`maxIdleTime`** tracks how long a connection sits unused; **`maxLifeTime`** tracks total age since creation. A busy connection can still hit `maxLifeTime` even though it rarely sits idle.

If a gateway or proxy closes idle connections after 60 seconds, setting **`maxIdleTime`** comfortably lower reduces the odds of picking up a stale socket—though it never eliminates the race completely, because the server can close the socket just as the client begins reusing it.

**`evictInBackground`** proactively cleans up idle connections during quiet periods instead of waiting for the next acquire/release. Running eviction too aggressively adds unnecessary overhead. Always test against a peer that actively closes idle connections.

### 4.3. FIFO or LIFO?

~~~text
Idle pool:
  A (idle 40s)  B (idle 10s)  C (idle 1s)

FIFO -> picks A (idle longest).
LIFO -> picks C (used most recently).
~~~

**LIFO** keeps actively used connections warm while allowing unused connections to age out to eviction; **FIFO** spreads reuse more evenly across pooled sockets. This is a secondary optimization, never a cure for missing concurrency limits or slow upstreams. Test against real load balancers and idle timeouts in your network path.

## 5. Timeouts: pool wait, connect, response, and overall deadline

A "request timed out" failure can originate from several distinct stages:

~~~text
logical request starts
    |
    v
wait to acquire connection  --> pendingAcquireTimeout
    |
    v
DNS / connect / TLS         --> connect timeout and TLS-specific timeout
    |
    v
send HTTP request           --> upload/write progress, transport timeout
    |
    v
receive headers/body        --> responseTimeout, network read behavior
    |
    v
decode / downstream         --> caller deadline and application processing budget
~~~

| Timeout | Where configured? | What it does NOT guarantee |
| --- | --- | --- |
| **pendingAcquireTimeout** | `ConnectionProvider` | Does not bound TCP connect or response download |
| **CONNECT_TIMEOUT_MILLIS** | Netty `ChannelOption` on `HttpClient` | Does not cover full DNS/TLS or overall request |
| **responseTimeout** | Reactor Netty `HttpClient` | Not an overall call deadline; streaming responses can continue while making progress |
| **SSL handshake timeout** | TLS/SSL provider configuration | Does not bound HTTP body or JSON processing |
| **Mono.timeout** | Application-layer reactive pipeline | Does not classify network cause on its own; inspect exception/cause |
| **Overall request deadline** | Upstream call policy including retry/backoff | Not automatically implied by any single timeout above |

### 5.1. responseTimeout is not a total deadline

~~~java
HttpClient transport = HttpClient.create(provider)
        .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 2_000)
        .responseTimeout(Duration.ofSeconds(5));
~~~

**`responseTimeout`** bounds waiting on network response reads per transport semantics. It catches stalled servers, yet never assume an entire call—including queue wait, DNS, upload, retries, and body processing—always finishes within 5 seconds.

With WebClient, enforce a pipeline timeout for business deadlines:

~~~java
import java.time.Duration;
import reactor.core.publisher.Mono;

Mono<ProductDto> result = webClient.get()
        .uri("/v1/products/{id}", "SKU-42")
        .retrieve()
        .bodyToMono(ProductDto.class)
        .timeout(Duration.ofSeconds(8));
~~~

Here **`timeout(8s)`** bounds the publisher from subscription to completion; on expiration, cancellation should propagate down to the network subscription. In pipelines with retries, **`timeout` placement** is critical (section 9).

### 5.2. Never mislabel local timeouts as HTTP 408 or 504

- **HTTP 408**: an HTTP peer sent a response stating it did not receive the complete request in time.
- **HTTP 504**: a gateway sent a response stating it timed out waiting on its upstream.
- **Pending acquire timeout**: the client could not obtain a connection in time; nothing may have been sent.
- **Connect timeout**: establishing the connection timed out; normally no response was received.
- **Response timeout**: transport error waiting on response/read; the request may already have been sent and processed by the server.
- **Mono.timeout**: pipeline deadline error; can occur across any phase.

Accurate classification drives **retries**, **circuit breakers**, and **root-cause debugging**. On side-effecting POSTs, timing out after sending never proves the server did not commit.

## 6. Lifecycle of ConnectionProvider and event loops

A shared **`ConnectionProvider`** is a long-lived resource. Disposing it tears down pools and connections; doing so while requests are in flight causes unexpected failures.

### 6.1. Managing via Spring beans

From section 3:

~~~java
@Bean(name = "partnerConnectionProvider", destroyMethod = "dispose")
ConnectionProvider partnerConnectionProvider() {
    return ConnectionProvider.builder("partner-catalog")
            .maxConnections(64)
            .pendingAcquireMaxCount(128)
            .pendingAcquireTimeout(Duration.ofSeconds(2))
            .build();
}
~~~

Spring invokes the destroy method when the owning `ApplicationContext` closes. Never call **`provider.dispose()`** after individual WebClient calls. On shutdown, stop admitting new work, allow in-flight requests to finish or cancel within a drain budget, and then release resources.

Two WebClients in a gateway may reference the same provider; disposing it on behalf of one client breaks the other. Document clearly **who owns each resource** and **who shuts it down**.

### 6.2. ConnectionProvider is not LoopResources

Reactor Netty also runs **event-loop threads** for I/O, typically supplied via shared **`HttpResources`/`LoopResources`**. Creating a custom `ConnectionProvider` **does not automatically create separate event-loop threads**.

In Spring applications, **`ReactorResourceFactory`** manages Reactor Netty resources tied to the Spring lifecycle, whether using global resources or isolated ones. If used, stay consistent with how `ReactorClientHttpConnector` is constructed, and avoid using global resources while manually disposing a provider referenced elsewhere.

When dedicated event-loop isolation is genuinely required, Reactor Netty supports configuring **`LoopResources`** on `HttpClient`, though that is an architectural decision: adding event-loop threads never fixes blocking callbacks, upstream rate limits, or pool starvation.

### 6.3. Never block Netty event loops

Common mistake:

~~~java
Mono<ProductDto> result = webClient.get()
        .uri("/v1/products/{id}", id)
        .retrieve()
        .bodyToMono(ProductDto.class)
        .map(product -> {
            try {
                Thread.sleep(2_000); // WRONG: blocks the reactive execution thread.
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
                throw new IllegalStateException("Interrupted", ex);
            }
            return product;
        });
~~~

This compiles cleanly, yet is an **anti-pattern**: **`sleep`/blocking directly inside `map`/`doOnNext`** stalls the event-loop thread and slows unrelated requests. In production code, never perform synchronous waits or sleep inside reactive callbacks.

When a blocking API must be called, offload cleanly onto an appropriate scheduler:

~~~java
import reactor.core.scheduler.Schedulers;

Mono<EnrichedProduct> result = webClient.get()
        .uri("/v1/products/{id}", id)
        .retrieve()
        .bodyToMono(ProductDto.class)
        .publishOn(Schedulers.boundedElastic())
        .map(product -> blockingEnrichment(product));
~~~

**`blockingEnrichment`** is application-defined; this merely illustrates isolating unavoidable blocking work. **`boundedElastic`** itself is bounded; do not dump unbounded slow work onto it. Prefer fully non-blocking APIs wherever available.

## 7. Connection pools, streaming, and backpressure

A WebClient call may receive response headers quickly while a large response body streams for minutes. During that entire window, the connection or HTTP stream can remain occupied.

Small DTO example:

~~~java
Mono<ProductDto> result = webClient.get()
        .uri("/v1/products/{id}", id)
        .retrieve()
        .bodyToMono(ProductDto.class);
~~~

NDJSON item-by-item example when the server provides a compatible content type and codec:

~~~java
import org.springframework.http.MediaType;
import reactor.core.publisher.Flux;

Flux<EventDto> events = webClient.get()
        .uri("/v1/events")
        .accept(MediaType.APPLICATION_NDJSON)
        .retrieve()
        .bodyToFlux(EventDto.class)
        .doOnNext(event -> processEvent(event));
~~~

**`EventDto`** and **`processEvent`** belong to application code. This works incrementally only if the server streams in a format the JSON decoder parses progressively; not every JSON array splits identically across converters.

Key principles:

1. An unsubscribed **`Flux`** opens no network request; subscribing starts the pipeline.
2. Receiving status/headers **does not mean the body has been consumed**.
3. Once the body is fully consumed, the connection usually becomes eligible for reuse if transport permits.
4. On caller cancellation or timeout, the transport may close the connection/stream instead of returning it to the pool; never assume reuse in every case.
5. **Backpressure** communicates pipeline demand, not total byte or concurrent-request caps.
6. With slow downstream consumers, avoid unbounded queues between the network and the consumer.

### 7.1. Using exchangeToMono with proper response lifecycle

~~~java
import org.springframework.web.reactive.function.client.WebClientResponseException;
import reactor.core.publisher.Mono;

Mono<ProductDto> result = webClient.get()
        .uri("/v1/products/{id}", id)
        .exchangeToMono(response -> {
            int status = response.statusCode().value();

            if (status == 404) {
                return Mono.empty();
            }
            if (!response.statusCode().is2xxSuccessful()) {
                return response.createException()
                        .flatMap(Mono::error);
            }
            return response.bodyToMono(ProductDto.class);
        });
~~~

**`exchangeToMono`** enables per-status branching. Per Spring WebClient's contract, once the Mono returned by the callback terminates, the framework releases unconsumed body data; never retain **`ClientResponse`** or **`DataBuffer`** to read outside that lifecycle. When using **`exchangeToFlux`**, consume or cancel the Flux through completion.

Never use the legacy/low-level **`exchange()`** API carelessly and neglect the response body. Unreleased bodies keep connections pinned and spike **pending acquires**.

### 7.2. Limiting in-memory data sizes

WebClient configures codec buffer caps:

~~~java
WebClient webClient = WebClient.builder()
        .clientConnector(new ReactorClientHttpConnector(transport))
        .codecs(configurer -> configurer.defaultCodecs()
                .maxInMemorySize(256 * 1024))
        .build();
~~~

Codec limits apply to codec buffering steps; **they do not cap total HTTP response bytes across streaming pipelines**. When downloading files or NDJSON, count bytes/records explicitly, bound downstream buffers, and enforce disk quotas.

When handling **`DataBuffer`/Netty `ByteBuf`** directly, respect reference counts and ownership. Never use a `DataBuffer` after callback release; use **`DataBufferUtils`** or standard codecs and handle error/cancel branches properly.

## 8. Bounding concurrency before requesting connections

Firing 10,000 requests at once into a `ConnectionProvider` with a finite queue protects the transport, yet will not make an unbounded workload stable. Bound concurrent requests upstream in the pipeline:

~~~java
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

Flux<ProductDto> products = Flux.fromIterable(productIds)
        .flatMap(id -> webClient.get()
                .uri("/v1/products/{id}", id)
                .retrieve()
                .bodyToMono(ProductDto.class),
                8); // Max 8 concurrent inner publishers in this operator.
~~~

Setting **`concurrency = 8`** caps concurrent inner subscriptions inside this `flatMap` pipeline. It is **not** a global cap across all threads, service instances, or other WebClients; for global concurrency limits, use a shared semaphore/bulkhead.

### 8.1. ConnectionProvider and rate limiters do not replace each other

| Policy | What it limits |
| --- | --- |
| `ConnectionProvider` `maxConnections` | Physical connections in the pool/target |
| `pendingAcquireMaxCount` | Pending requests waiting to acquire a connection |
| `flatMap` concurrency / semaphore | Active logical operations within an application scope |
| Token bucket / rate limiter | Requests initiated per time window/quota |
| Circuit breaker | Temporarily sheds calls when upstream errors spike |
| Retry budget | Extra traffic allowed from retries |

Suppose an API allows at most **100 requests/second**. Even a 10-connection pool can blast thousands of requests/second when responses take a few milliseconds—requiring a rate limiter. Conversely, a 100-connection pool cannot execute 100 concurrent requests cleanly if upstream caps HTTP/2 streams or is overloaded.

### 8.2. Avoid huge multi-layer queues

If the app has a work queue, followed by a bulkhead queue, followed by a pending-acquire queue, total queuing delay can exceed caller deadlines long before execution. Good designs establish **one or a few clear admission-control points** so overload fails fast instead of piling up stale requests.

## 9. Retries, backoff, and deadlines must not multiply load without bound

In WebClient, errors surface as **`WebClientResponseException`** for 4xx/5xx via `retrieve`, **`WebClientRequestException`** or other network exceptions when no response arrived, or **codec** errors when decoding fails.

A GET policy might retry 502/503/504, while excluding 401/403, malformed payloads, and arbitrary timeouts under one blanket rule.

~~~java
import java.time.Duration;
import org.springframework.web.reactive.function.client.WebClientResponseException;
import reactor.core.publisher.Mono;
import reactor.util.retry.Retry;

Mono<ProductDto> result = webClient.get()
        .uri("/v1/products/{id}", id)
        .retrieve()
        .bodyToMono(ProductDto.class)
        .retryWhen(
                Retry.backoff(2, Duration.ofMillis(200))
                        .maxBackoff(Duration.ofSeconds(2))
                        .jitter(0.5)
                        .filter(error ->
                                error instanceof WebClientResponseException ex
                                        && (ex.getStatusCode().value() == 502
                                        || ex.getStatusCode().value() == 503
                                        || ex.getStatusCode().value() == 504)))
        .timeout(Duration.ofSeconds(8));
~~~

In this example:

- **`Retry.backoff(2, ...)`** permits at most **2 retries** after the initial call (3 attempts total), not 2 total attempts.
- **`retryWhen`** matches only the chosen HTTP 502/503/504 exceptions.
- **`jitter(0.5)`** reduces synchronized retry storms across instances.
- **`timeout(8s)`** sits **after `retryWhen`**, bounding the entire sequence including attempts and backoff waits.
- This snippet intentionally omits **`Retry-After`** handling; for upstreams sending that header, honor the delay within budget rather than treating this snippet as a complete retry engine.

Retrying while the pool is already saturated worsens contention. Before retrying a pool acquisition failure, check whether it signals **local overload** requiring fail-fast or rate limiting instead of additional load.

### 9.1. HTTP 429 and Retry-After

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 30
~~~

**`Retry-After`** can be non-negative decimal seconds or an HTTP-date. If the upstream asks to wait 30 seconds while the caller has 5 seconds left on its deadline, **never shorten the wait to 1 second and retry anyway**. Return a meaningful error or, if the workflow supports it, schedule a deduplicated deferred job.

`ConnectionProvider` neither parses **`Retry-After`** nor tracks API key quotas, so rate-limit and retry policies live at a higher layer. Retries also require method idempotency: GET is far easier to retry than **an order-creating POST**. Even if a response body truncates or the client times out, the POST may have committed on the server—use idempotency keys or reconciliation.

### 9.2. How different retries affect connections

| Event | Likely consequence | Action |
| --- | --- | --- |
| Complete HTTP 503, body consumed | Connection can be reused | Evaluate backoff, deadline, upstream load |
| Connect timeout | No connection established for this exchange | Check DNS/network; avoid aggressive retries |
| Pool acquire timeout | No connection granted in time | Inspect active/pending; cut concurrency or size properly |
| Network reset mid-body | Connection usually cannot be reused | Cancel/clean up response; assess retry safety |
| Mid-stream cancellation | May close active connection/stream | Release resources; never assume server rollback |
| Concurrent retries across many GETs | Multiplies attempts and pool pressure | Retry budgets, backoff, jitter, circuit breakers |

## 10. HTTP/1.1, HTTP/2, and ConnectionProvider

**Reactor Netty HttpClient** supports multiple HTTP versions depending on configuration, TLS, and upstream support. The negotiated protocol alters connection usage.

| Property | HTTP/1.1 | HTTP/2 |
| --- | --- | --- |
| Concurrent requests | Typically requires proportional connections | Multiplexes multiple streams per connection |
| Unknown-length request body | Uses chunked transfer coding | Uses DATA frames; no `Transfer-Encoding: chunked` |
| Backpressure/flow control | Coupled to I/O and connection | Connection- and stream-level flow control |
| HTTP requests vs. connections | Not identical, though closer 1:1 under concurrency | Can diverge dramatically via multiplexing |
| Tuning `maxConnections` | Directly shapes socket concurrency | Not directly equal to concurrent streams |

Never enable HTTP/2 in config and assume every call automatically runs over HTTP/2. TLS/ALPN negotiation, proxies, server support, and fallbacks can leave the actual protocol on HTTP/1.1. When sizing capacity, observe the **actual negotiated protocol** and stream/connection counts where metrics support it.

### 10.1. HTTP/2 does not bypass rate limits

A single HTTP/2 connection can carry many streams, keeping pool active connections low while application concurrency is high. Seeing only 1–2 active connections does not mean the upstream is lightly loaded. Still track request rate, in-flight operations, response latency, and 429/503 rates.

When a proxy terminates HTTP/2 and speaks HTTP/1.1 downstream, the upstream maintains its own pool and limits. Client-side tuning alone cannot explain end-to-end path behavior.

## 11. TLS, proxies, DNS, and protecting connection targets

`ConnectionProvider` manages resources—it does not validate whether a URI is safe to call. If the application accepts user-influenced URLs, guard against **SSRF**, unintended internal IP access, and credential leakage.

Guidelines:

1. **Base URLs** must come from trusted configuration; user data belongs strictly in path/query variables.
2. Use **`UriBuilder`** to encode path/query parts properly; never concatenate raw strings.
3. Enforce HTTPS schemes, host/port allowlists, and destination IP checks per policy, especially against DNS rebinding.
4. Control transport auto-redirects and **re-validate destinations on every hop** if host changes are possible.
5. Never forward **`Authorization`, `Cookie`, API keys, or request bodies** to unapproved origins.
6. Maintain proper TLS certificate and hostname verification; **never install a trust-all TrustManager** to work around cert errors.
7. Behind corporate proxies, measure proxy hop latency and verify proxy routing, DNS, and connection limits.

### 11.1. TLS and connection reuse

New HTTPS connections incur TCP connect plus TLS handshake costs. Pooling reuses authenticated sessions, avoiding repeated handshakes. However, proxies, load balancers, server restarts, or lifetime policies still close sockets; clients must tolerate failures when a reused socket turns stale.

**Never disable TLS verification** or pin dynamic IPs solely to "keep the pool stable". Where certificate pinning or mTLS is required, configure SSL contexts securely, manage cert lifecycle, and test rotation.

### 11.2. DNS is not a pool metric

DNS failures, TCP connect timeouts, TLS handshake timeouts, and pool acquisition timeouts are **distinct failure classes**. DNS caching, proxy routing, and resolved IPs can also map one hostname to changing physical endpoints over time. Do not lump all of them into "connection pool exhausted"; inspect exception causes and phase timings.

## 12. Metrics and tracing for ConnectionProvider

Tuning without metrics is guesswork. When instrumentation is enabled with a compatible registry, Reactor Netty exposes pool metrics; exact names depend on version.

| Metric group | What to watch | How to interpret |
| --- | --- | --- |
| **Active connections** | Currently acquired/active connections per pool definition | Sustained highs near cap indicate saturation; factor in HTTP/2 multiplexing |
| **Idle connections** | Idle connections in the pool | Low idle with high active signals tight capacity; persistent high idle suggests reviewing lifetime/keepalive |
| **Pending acquisitions** | Requests queued for a connection | Sustained highs indicate queue pressure and rising caller latency |
| **Pending acquire time** | Time spent waiting to acquire | Rising P95/P99 indicates contention or slow upstream responses |
| **Pool errors/timeouts** | Pending-capacity rejections, acquire timeouts, closes/resets | Separates local overload from network faults |
| **HTTP client response time** | Latency of HTTP exchanges | Slow responses hold connections longer |
| **Connect/TLS timing** | Cost of opening new sockets | Diagnoses connection churn and stale sockets |

Reactor Netty metrics commonly live under **`reactor.netty.connection.provider.*`** or **`reactor.netty.http.client.*`**; verify actual names and tags in your runtime version. Never hardcode dashboards against guessed metric names and mistake missing metrics for zero errors.

### 12.1. Saturation example

~~~text
Time A:
  active = 20, idle = 40, pending = 0
  p95 acquire = 1 ms

Time B:
  active = 64, idle = 0, pending = 110
  p95 acquire = 1.7 s, timeout rate climbing
~~~

With a pool cap of 64, pattern B shows severe pressure. Yet **do not immediately raise `maxConnections`** without first checking:

- Is the upstream slow or returning 503?
- Are response bodies/streams unconsumed or failing to cancel?
- Is blocking code stalling the event loop?
- Is a retry wave multiplying request volume?
- Are too many instances hitting a low-quota upstream simultaneously?
- Are HTTP/2 stream limits or proxies throttling traffic?
- Is the pending queue delaying requests past expired business deadlines?

Only after pinpointing the cause should you decide between **reducing concurrency, bounding retries, fixing response handling**, or increasing capacity with evidence.

### 12.2. Avoiding high-cardinality metrics and sensitive logs

Metric labels should use **upstream name**, **route template**, **method**, **status family**, and stable pool name. Never attach raw URLs with product IDs, emails, tokens, or arbitrary queries to metric tags, which explodes cardinality.

**Wiretap / DEBUG network logging** can expose sensitive headers and bodies if misconfigured. Enable it only for targeted debugging with strict scope/duration limits and redaction for `Authorization`/`Cookie`—never as default production monitoring.

## 13. Testing ConnectionProvider and HttpClient in practice

Testing pool settings requires **transport over real sockets**. A **mocked WebClient** or **mocked HTTP exchange** never opens connections and cannot prove `maxConnections`, `pendingAcquireTimeout`, idle eviction, or HTTP/2 multiplexing. Use **Reactor Netty `HttpServer`**, **MockWebServer**, or **WireMock** matching your project dependencies.

### 13.1. Basic test with Reactor Netty HttpServer

Example with JUnit 5 and `StepVerifier`:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.time.Duration;
import io.netty.channel.ChannelOption;
import org.junit.jupiter.api.Test;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;
import reactor.netty.DisposableServer;
import reactor.netty.http.client.HttpClient;
import reactor.netty.http.server.HttpServer;
import reactor.netty.resources.ConnectionProvider;
import reactor.test.StepVerifier;

class ReactorNettyPoolTest {
    @Test
    void requestUsesConfiguredTransport() {
        DisposableServer server = HttpServer.create()
                .host("127.0.0.1")
                .port(0)
                .route(routes -> routes.get("/health",
                        (req, res) -> res.sendString(Mono.just("ok"))))
                .bindNow();

        ConnectionProvider pool = ConnectionProvider.builder("test-pool")
                .maxConnections(2)
                .pendingAcquireMaxCount(2)
                .pendingAcquireTimeout(Duration.ofSeconds(1))
                .build();

        try {
            HttpClient transport = HttpClient.create(pool)
                    .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 1_000)
                    .responseTimeout(Duration.ofSeconds(2));

            WebClient client = WebClient.builder()
                    .baseUrl("http://127.0.0.1:" + server.port())
                    .clientConnector(
                            new ReactorClientHttpConnector(transport))
                    .build();

            StepVerifier.create(client.get()
                            .uri("/health")
                            .retrieve()
                            .bodyToMono(String.class))
                    .expectNext("ok")
                    .verifyComplete();
        } finally {
            pool.dispose();
            server.disposeNow();
        }
    }
}
~~~

This is a **local TCP integration test** (plaintext HTTP used strictly on loopback for testing). It proves WebClient routes through the configured `HttpClient`/connector and decodes responses. **It does not yet test pool limits under contention**, as only one request runs; test saturation scenarios separately below.

### 13.2. Key test matrix

| Scenario | What to observe |
| --- | --- |
| Single GET returning **200** | Request traverses configured `HttpClient`/connector; body decodes |
| Sequential GETs | Connection reused; no new pool created per call |
| Concurrent GETs exceeding HTTP/1.1 `maxConnections` | Pending acquires rise; sockets stay bounded |
| Pending queue full | Excess requests rejected cleanly |
| Pending acquire timeout expires | Local acquire error emitted; no fabricated HTTP 503 |
| Slow server response | `responseTimeout`/deadline fires per configured scope |
| Server sends headers then stalls body | 200 status not treated as complete; body timeout/cancel fires |
| Upstream closes idle socket | Client recovers cleanly instead of failing repeatedly on stale sockets |
| `maxIdleTime` and eviction | Expired idle connections evicted per lifecycle |
| `maxLifeTime` expires | Connections rotated rather than kept forever (respecting active exchanges) |
| Caller cancels while waiting in pool | Pending acquire cancelled; request not sent unexpectedly |
| Caller cancels mid-stream | Network resources cleaned up; connection not pinned forever |
| Flux with slow downstream | No unbounded `DataBuffer` buildup; backpressure/cancellation handled |
| HTTP/2 on same endpoint | Multiplexing differs from HTTP/1.1; do not equate requests with sockets |
| Burst of 429/503 with retries | Total attempts capped; no retry storm |
| Context shutdown | Pool disposed cleanly after draining; no leaked sockets or threads |

### 13.3. Testing pool saturation

A test scenario can:

1. Build **`ConnectionProvider.maxConnections(1)`**, **`pendingAcquireMaxCount(1)`**, and a short `pendingAcquireTimeout`, e.g., 100 ms.
2. Have an HTTP/1.1 server hold the first response longer than 100 ms.
3. Fire **three concurrent requests** to the same host, ensuring all three request connections simultaneously.
4. Observe: one acquires the connection, at most one waits, the overflow request is rejected, and the waiting request hits acquire timeout if held past 100 ms.
5. Verify **three concurrent connections were never opened**, server request count matches reality, and all resources clean up.

Exact outcomes depend on scheduler timing and races, so synchronize with latches/barriers rather than relying purely on `Thread.sleep` to guess ordering. For HTTP/2, stream limits can alter behavior: force HTTP/1.1 in tests aimed at single-exchange-per-connection socket limits.

### 13.4. Testing network errors distinct from pool errors

Simulate with a stub server:

- Unresolvable DNS, connect failure, and TLS handshake errors (no HTTP status).
- 503 with `Retry-After` actually returned by the server.
- Server closing the socket after sending part of the body.
- Simulated proxy/nginx closing idle keep-alive sockets.
- Infinite stream with caller cancellation.
- 302 pointing to a forbidden host, asserting **zero requests hit that host**.
- POST processed by the server with lost response, verifying policy prevents duplicate side effects.

With **MockWebServer**, match the mock artifact version to your OkHttp test dependency. With **Reactor Netty `HttpServer`**, never share undisposed test resources across cases needing isolation.

## 14. Real-world scenario: Catalog API and Export API

Suppose an application syncs data from two endpoints:

~~~text
GET /v1/products/{id}       Small JSON, low latency, high volume.
GET /v1/exports/{jobId}     Large file, streaming over minutes.
~~~

If both share an unrestricted pool logically, long downloads can starve small GETs of connections, especially over HTTP/1.1. Design separation:

| Component | Catalog reads | Export downloads |
| --- | --- | --- |
| **WebClient** | Dedicated small-request/response client | Dedicated streaming client |
| **ConnectionProvider** | Low-latency pool and queue | Smaller pool/queue sized for allowed concurrent downloads |
| **Timeouts** | Short overall deadline | Download-appropriate business deadline with progress checks |
| **Response body** | Size-bounded DTO | `Flux<DataBuffer>` or streamed file write with disk quota |
| **Retries** | Bounded GET retries on 502/503/504 | Partial downloads require server-supported Range/ETag or resumable protocol |
| **Rate limits** | Per API key quota | Dedicated per-endpoint quota if applicable |

Splitting into two pools is not always better: if the same upstream enforces a low total connection cap, two separate pools can push **total connections over the upstream quota**. Coordinate with global concurrency limits or gateway policies.

### 14.1. Warning signs requiring tuning

An export batch triggers:

~~~text
active pool = maxConnections
idle = 0
pending climbs from 0 toward maxPending
p99 product lookup jumps from 100ms to 4s
upstream HTTP 503/504 increases
~~~

Do not immediately double the pool size. Check:

1. Are export responses streamed incrementally and cancelled when callers disconnect?
2. Is a layer calling **`collectList()`** or **`bodyToMono(byte[].class)`** to buffer entire files in RAM?
3. Does export concurrency have its own cap?
4. Has the upstream already hit its quota, where adding connections only makes overload worse?
5. Are retries or redirects multiplying requests?
6. Do acquire timeouts and deadlines match low-latency lookup SLAs?

A sound remedy may be **isolating an export bulkhead/pool**, lowering download concurrency, eliminating full-file buffering, keeping total RPS within quota, and prioritizing low-SLA lookups—verified with metrics and load tests.

## 15. Reactor Netty HttpClient operational checklist

1. **Verify actual transport**: Is WebClient running on Reactor Netty or another connector? Do not confuse with JDK `HttpClient`.
2. **Manage WebClient/HttpClient/ConnectionProvider across application lifecycle**, never per request.
3. **Set finite `maxConnections`, `pendingAcquireMaxCount`, and `pendingAcquireTimeout`** aligned with demand and upstream capacity.
4. **Tune `maxIdleTime`, `maxLifeTime`, and eviction** against proxy/load-balancer keep-alive settings.
5. **Understand FIFO/LIFO** and measure impact; never use it as a substitute for timeouts or concurrency control.
6. **Separate timeout layers**: acquire, connect, TLS, response, overall deadline.
7. **Never block event loops** with `Thread.sleep` or blocking I/O inside reactive callbacks.
8. **Cap concurrency at the application layer**; pools are neither rate limiters nor cross-instance quotas.
9. **Consume or release response bodies cleanly**, especially with `exchangeToMono/Flux` and custom `DataBuffer` handling.
10. **Retry conditionally** by status, idempotency, `Retry-After`, retry budget, and deadline; never retry all exceptions.
11. **Validate URIs, redirects, credentials, and TLS**; `ConnectionProvider` does not prevent SSRF.
12. **Monitor active/idle/pending/acquire time, latency, and errors**, without logging sensitive payloads or tokens.
13. **Test over real sockets** for pool saturation, timeouts, cancellation, stale connections, and streaming.
14. **Verify negotiated HTTP version**, especially where HTTP/2 multiplexing decouples socket count from request count.
15. **Shut down cleanly**, disposing providers/loop resources only after work drains and no component references them.

### Self-check questions

1. Why does `maxConnections(64)` not mean the application is limited to 64 HTTP requests/second?
2. How does `pendingAcquireTimeout` differ from connect timeout and `responseTimeout`?
3. If HTTP/2 multiplexes 100 streams over one connection, is active connection count alone enough to judge upstream load?
4. Why should you never construct a `ConnectionProvider` inside every API call method?
5. If a 200 status arrives yet the caller neither reads nor cancels the body, what can happen to the connection pool?
6. When the pool is already saturated, what problem can increasing retry attempts cause?
7. If the server returns `Retry-After: 60` while the caller has 4 seconds of deadline remaining, what should the client do?
8. Why is a test that merely mocks `WebClient` insufficient to prove `maxConnections` or idle eviction?

**Conclusion:** **Reactor Netty HttpClient** serves as the HTTP transport in a Spring WebClient setup; **ConnectionProvider** enables connection reuse, caps physical connections, and bounds pending acquire requests. Still, a pool never replaces overall deadlines, backpressure, concurrency/rate limits, idempotent retries, or security controls. A resilient integration configures all of these layers together, manages resource lifecycles cleanly, and verifies behavior with **metrics and real-network tests**.

### References

- [Spring Framework — WebClient](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html) — creating WebClient, connectors, `retrieve`/`exchangeToMono`, and body handling.
- [Spring Framework — WebClient Configuration](https://docs.spring.io/spring-framework/reference/web/webflux-webclient/client-builder.html) — `clientConnector`, Reactor Netty resources, codecs.
- [Spring Framework — ReactorClientHttpConnector API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/http/client/reactive/ReactorClientHttpConnector.html) — bridge to Reactor Netty.
- [Spring Framework — ReactorResourceFactory API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/http/client/ReactorResourceFactory.html) — Reactor Netty resource lifecycle.
- [Reactor Netty — HTTP Client](https://projectreactor.io/docs/netty/release/reference/http-client.html) — `HttpClient`, timeouts, TLS, transport, metrics, and connection provider.
- [Reactor Netty — ConnectionProvider API](https://projectreactor.io/docs/netty/release/api/reactor/netty/resources/ConnectionProvider.html) — builder, pool sizing, pending acquire, dispose.
- [Reactor Core — Backpressure](https://projectreactor.io/docs/core/release/reference/coreFeatures/simple-ways-to-create-a-flux-or-mono-and-subscribe-to-it.html) — Publisher/subscription and reactive pipelines.
- [Reactor Core — Retry](https://projectreactor.io/docs/core/release/reference/coreFeatures/error-handling.html) — `retryWhen`, backoff, and error handling.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) — status codes, `Retry-After`, redirects, idempotency.
