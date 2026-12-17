# Reusing Clients, Builders, and Network Resources Across the Application Lifecycle in Spring WebClient

## 1. Why does WebClient's lifecycle directly impact reliability?

An HTTP integration service repeatedly calls the same upstreams over long periods. Each request may involve DNS resolution, TCP connect, TLS handshake, sending headers and body, receiving a response, decoding JSON, and returning a result. If the application spins up a dedicated HTTP client and network resources per call, the cost of creating and tearing down connections, event-loop threads, and sockets can dwarf business processing time.

Conversely, if a client is reused yet its connection pool is disposed prematurely, in-flight requests fail. If a shared builder is mutated at runtime, subsequently constructed clients can inherit the wrong base URL, token, filters, or timeouts. And if a client is used properly yet response bodies are left unconsumed, connection resources still remain pinned.

This lesson belongs to the **Spring WebClient** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module. The module goal is designing reliable HTTP clients for service integration: managing URIs, headers, methods, responses, authentication, timeouts, retries, connection reuse, error handling, observability, and testing abnormal networks. This lesson examines: **which objects should live per request, which should live per service, and who owns closing resources?**

After this lesson, you will be able to:

- Distinguish `WebClient`, `WebClient.Builder`, `ClientHttpConnector`, Reactor Netty `HttpClient`, `ConnectionProvider`, and `LoopResources`.
- Safely reuse a built `WebClient` across concurrent requests and subscribers.
- Use Spring Boot's provided builder, `clone()`, and `mutate()` without cross-contaminating configurations.
- Distinguish **global** Reactor Netty resources from **`ApplicationContext`-owned** resources.
- Deliberately configure pools, acquire waits, and timeouts without mistaking pool size for a total request limit.
- Ensure response body consumption, cancellation, and reactive pipelines do not leak resources.
- Write tests verifying reuse, overload, shutdown, and context restarts.

**Version context:** examples target Java 17, Spring Framework 6.1/6.2, Spring Boot 3.x, and Reactor Netty 1.1/1.2; exact APIs and defaults may shift in newer releases. Snippets focus on core principles—verify against your actual dependencies before production deployment.

## 2. Ownership model: six layers that must not be conflated

| Component | Role | Recommended lifetime scope |
|---|---|---|
| `WebClient.Builder` | **Stateful** configuration assembler; mutates base URL, headers, filters, connector, codecs | Initialize/configure at startup; never mutate concurrently across threads while building |
| `WebClient` | Built client with fluent API and **immutable** configuration | Singleton bean or shared instance per upstream/policy |
| `ClientHttpConnector` | Adapter bridging reactive requests to a specific HTTP transport | Reused alongside the client and the transport resources it references |
| Reactor Netty `HttpClient` | Transport settings: connect, TLS, response timeout, proxy, wiretap... | Configured once; shares `ConnectionProvider` and event loops |
| `ConnectionProvider` | Pools, acquires, and releases physical connections by address and protocol | Global or `ApplicationContext` scope; never created per request |
| `LoopResources` | Event-loop threads executing non-blocking I/O | Relatively fixed-count shared resources closed on application shutdown |

Some components may be backed by other HTTP libraries (Jetty reactive client, Apache, or JDK connector), so the `ConnectionProvider`/`LoopResources` details below **apply specifically to Reactor Netty**, not every `ClientHttpConnector`.

**Separate three kinds of "sharing":**

1. **Sharing `WebClient`:** multiple service methods share the same HTTP configuration.
2. **Sharing a connection pool:** multiple WebClients share one connection provider or transport resources despite differing base URLs.
3. **Sharing event loops:** many HTTP exchanges share one pool of I/O threads rather than spawning a thread per request.

These concepts are related, not identical. Two distinct WebClients can still share one pool; a newly created `WebClient` can also attach to global resources, so `WebClient.create()` does not automatically isolate a separate pool. Even so, creating a client per request complicates configuration, filters, telemetry, and lifecycle—prefer reuse.

## 3. Lifecycle from startup to shutdown

```mermaid
flowchart TD
    A["ApplicationContext initializes"] --> B["Create builders, configs, connectors"]
    B --> C["Create or join shared network resources"]
    C --> D["Build WebClient beans"]
    D --> E["Requests construct Mono/Flux"]
    E --> F{"Publisher subscribed?"}
    F -->|Not yet| G["HTTP exchange has not started"]
    F -->|Yes| H["Acquire connection / open HTTP/2 stream"]
    H --> I["Send request / receive response"]
    I --> J["Decode, consume, or release body"]
    J --> K["Eligible connection returns for reuse"]
    K --> E
    E --> L["Application begins shutdown"]
    L --> M["Stop admitting new work; drain/cancel in-flight per policy"]
    M --> N["ApplicationContext closes owned resources"]
    N --> O["Connections and event loops released"]
```

This diagram illustrates the standard path. Real executions also involve DNS, proxies, TLS, timeouts, retries, redirects, HTTP/2 multiplexing, and caching depending on transport setup.

### 3.1. Reactive publishers are usually "cold"

`WebClient` returns a `Mono` or `Flux` describing work to perform **upon subscription**. Creating a pipeline alone sends no request:

```java
Mono<BookDto> notExecutedYet = catalogClient.get()
    .uri("/api/books/{id}", "b-42")
    .retrieve()
    .bodyToMono(BookDto.class);

// In WebFlux, the framework subscribes to the publisher returned by the controller.
// Without a subscriber, no HTTP exchange normally occurs.
```

Two independent subscriptions to a cold publisher can fire **two HTTP calls**. Never reuse the same `Mono` variable across two subscriptions expecting one shared response. If you intentionally use `cache()` to share a result, evaluate TTL, invalidation, cached errors, and memory cost—that is data caching, not connection pooling.

### 3.2. Create a RequestSpec per call, not a new WebClient

Recommended pattern:

```java
@Service
public class CatalogGateway {
    private final WebClient catalogClient;

    public CatalogGateway(WebClient catalogClient) {
        this.catalogClient = catalogClient;
    }

    public Mono<BookDto> findById(String id) {
        return catalogClient.get()
            .uri("/api/books/{id}", id)
            .retrieve()
            .bodyToMono(BookDto.class);
    }
}
```

Share `WebClient`, while creating request specs per invocation. URI variables, per-call headers, and bodies belong inside each request's pipeline. Never retain a mutable `RequestHeadersSpec` and share it like a reusable `WebClient`.

## 4. Baseline Spring Boot setup: inject builder, build once

In Spring Boot, `WebClient.Builder` is normally auto-configured with codecs, connector, observation, and HTTP resources tailored to your classpath and Boot config. Boot provides the builder with **prototype scope**, allowing each injection point to customize independently; avoid bypassing it with `WebClient.create()` if you want to inherit standardized application HTTP policies.

Example:

```java
@Configuration(proxyBeanMethods = false)
public class CatalogClientConfig {

    @Bean
    WebClient catalogWebClient(WebClient.Builder builder) {
        return builder
            .baseUrl("https://catalog.example")
            .defaultHeader(
                HttpHeaders.ACCEPT,
                MediaType.APPLICATION_JSON_VALUE)
            .build();
    }
}
```

In controllers and services, inject the **built `WebClient`** instead of calling `WebClient.builder()` inside every method:

```java
@Service
public class BookService {
    private final WebClient catalogWebClient;

    public BookService(
            @Qualifier("catalogWebClient") WebClient catalogWebClient) {
        this.catalogWebClient = catalogWebClient;
    }

    public Mono<BookDto> load(String bookId) {
        return catalogWebClient.get()
            .uri("/api/books/{id}", bookId)
            .retrieve()
            .bodyToMono(BookDto.class);
    }
}
```

**DI note:** when an app declares multiple `WebClient` beans, use `@Qualifier` or clear bean names to prevent injecting the wrong upstream. In Spring Boot, put cross-cutting customizations into `WebClientCustomizer` beans and upstream-specific settings on each client bean.

### 4.1. Why not build a new client per call?

**Not recommended:**

```java
public Mono<BookDto> load(String bookId) {
    return WebClient.builder()
        .baseUrl("https://catalog.example")
        .build()
        .get()
        .uri("/api/books/{id}", bookId)
        .retrieve()
        .bodyToMono(BookDto.class);
}
```

This reassembles configuration on every call: easily omitting auth filters, timeouts, tracing, codecs, and base URLs. While it may not immediately open a socket or spawn a dedicated pool if the connector joins global Reactor Netty resources, it adds allocations and muddies lifecycle ownership. Likewise, **never** instantiate a `ConnectionProvider` or `LoopResources` per call.

### 4.2. Can `WebClient.create()` still be used?

Yes. `WebClient.create()` is a valid API for apps without Spring Boot or standalone cases. In Spring Boot, however, calling it directly can **skip `WebClientCustomizer` beans and Boot's builder configuration**, so inspect codecs, connectors, SSL, observability, and filters when using it.

Do not turn "don't use `WebClient.create()`" into dogma; the core rule is **explicit configuration source and clear resource ownership**.

## 5. Immutable WebClient, mutable Builder: `clone()` and `mutate()`

### 5.1. Once built, WebClient configuration is fixed

A built `WebClient` is immutable per Spring Framework. Many threads can share the same instance to build requests. Per-call values—tenant, correlation ID, access token—belong on **individual request specs**, never mutated on the shared client or builder at runtime.

`WebClient.Builder` is stateful: methods like `baseUrl(...)`, `defaultHeader(...)`, or `filter(...)` modify that builder. Sharing one mutable builder and mutating it concurrently can leave clients constructed at different times with unintended settings.

### 5.2. Use `builder.clone()` for multi-upstream configurations

```java
WebClient.Builder commonBuilder = WebClient.builder()
    .defaultHeader(
        HttpHeaders.ACCEPT, MediaType.APPLICATION_JSON_VALUE);

WebClient catalog = commonBuilder.clone()
    .baseUrl("https://catalog.example")
    .build();

WebClient billing = commonBuilder.clone()
    .baseUrl("https://billing.example")
    .build();
```

Each cloned branch lets you customize independently without altering the source builder. In Spring Boot, clone from the **Boot-configured builder** rather than a raw `WebClient.builder()` when you want shared observation, codecs, and connectors.

Note that this **copies builder configuration**—it does not clone underlying connection pools or event loops. Derived clients can continue sharing transport resources.

### 5.3. Use `WebClient.mutate()` to derive client variants

```java
WebClient catalog = WebClient.builder()
    .baseUrl("https://catalog.example")
    .build();

WebClient catalogForBatch = catalog.mutate()
    .defaultHeader("X-Caller", "batch-worker")
    .build();
```

`mutate()` starts from a built client's configuration and returns a builder to construct a new client without altering the original. Unless you replace the connector/pool, the variant normally shares transport components with the original client.

**Avoid duplicating existing filters:**

```java
// If authFilter is already in catalog, this adds it a second time:
WebClient duplicateAuth = catalog.mutate()
    .filter(authFilter)
    .build();
```

Duplicate filters can double-send headers, double-log, or emit duplicate trace spans. Inspect the filter chain whenever using `clone()` or `mutate()`.

### 5.4. Vary headers per request, not on singleton clients

```java
public Mono<BookDto> load(String bookId, String accessToken) {
    return catalog.get()
        .uri("/api/books/{id}", bookId)
        .headers(headers -> headers.setBearerAuth(accessToken))
        .retrieve()
        .bodyToMono(BookDto.class);
}
```

This is illustrative; production code should obtain tokens via a token provider or appropriately scoped filter instead of threading raw tokens through unrelated internal methods. Never log tokens or store one user's access token as a default header on a multi-tenant singleton `WebClient`.

## 6. Reactor Netty global resources: the default choice

With Reactor Netty, `HttpClient.create()` typically joins shared resources in `reactor.netty.http.HttpResources`: shared event-loop threads and connection pools. Spring Framework recommends sharing a relatively fixed set of I/O resources instead of recreating them per request.

### 6.1. When process lifetime equals application lifetime

When the application runs in its own JVM and terminates alongside the JVM, global resources are normally reclaimed on process exit. In this setup, you generally do not need to manually `dispose` global resources per WebClient.

However, **never call**:

```java
// DO NOT call when closing one WebClient or after a request:
// HttpResources.disposeLoopsAndConnections();
```

while other clients still rely on global resources. Disposing global resources tears down **every** client sharing them, including active HTTP exchanges.

### 6.2. WARs and restarting contexts inside a single JVM

When a Spring `ApplicationContext` stops and restarts inside a live JVM (e.g., WAR deploy/redeploy, tests spinning up multiple contexts), global event loops and connections can outlive the context unless managed by a lifecycle owner.

You can register a Spring-managed `ReactorResourceFactory`:

```java
@Configuration(proxyBeanMethods = false)
class ReactorGlobalResourceConfig {

    @Bean
    ReactorResourceFactory reactorResourceFactory() {
        // useGlobalResources defaults to true.
        return new ReactorResourceFactory();
    }
}
```

In Spring Framework 6.1+, `ReactorResourceFactory` resides in `org.springframework.http.client`. This bean ties stopping global Reactor Netty resources to the `ApplicationContext` lifecycle. **Key condition:** ensure a **single clear owner** of global resources. If multiple contexts run in parallel and one tears down global resources, sibling contexts break. Never add this bean blindly if Spring Boot already manages that lifecycle.

### 6.3. Spring Boot normally manages HTTP resources for you

When using Boot's auto-configured builder and connector, Spring Boot can share HTTP resources between the WebFlux server and WebClient alongside codecs and observation config. Adding a custom resource factory bean can affect both server and client depending on Boot version and configuration.

Before replacing global resources with a custom pool in Spring Boot, answer:

1. Which connector is Boot configuring: Reactor Netty, Jetty, Apache, or JDK?
2. Who creates `ConnectionProvider` and `LoopResources`?
3. Are the server and WebClient sharing them?
4. How many `ApplicationContext` instances coexist in the JVM?
5. On stop/restart, which bean executes shutdown?

**Never apply Reactor Netty examples blindly to other connectors.** Jetty and JDK `HttpClient` expose different resource-lifecycle APIs.

## 7. When isolated resources are needed: non-global ReactorResourceFactory

Some systems must isolate a high-traffic upstream or enforce custom pool/timeout settings—for instance, calling a slow partner API without starving internal calls. In that case, use `ReactorResourceFactory` with `useGlobalResources(false)`.

Crucially, in non-global mode, **the application is responsible for ensuring related WebClients share that resource factory** and that Spring closes it cleanly. Never create a new factory per client.

### 7.1. Spring-managed isolated pools and event loops

Spring Framework 6.2 + Reactor Netty example:

```java
@Configuration(proxyBeanMethods = false)
class PartnerHttpConfig {

    @Bean
    ReactorResourceFactory partnerResources() {
        ReactorResourceFactory factory = new ReactorResourceFactory();
        factory.setUseGlobalResources(false);

        factory.setConnectionProviderSupplier(() ->
            ConnectionProvider.builder("partner-pool")
                .maxConnections(40)
                .pendingAcquireMaxCount(80)
                .pendingAcquireTimeout(Duration.ofSeconds(2))
                .maxIdleTime(Duration.ofSeconds(20))
                .maxLifeTime(Duration.ofMinutes(5))
                .build()
        );

        return factory;
    }

    @Bean
    WebClient partnerWebClient(
            WebClient.Builder builder,
            @Qualifier("partnerResources") ReactorResourceFactory resources) {

        ReactorClientHttpConnector connector =
            new ReactorClientHttpConnector(
                resources,
                httpClient -> httpClient
                    .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 800)
                    .responseTimeout(Duration.ofSeconds(3))
            );

        return builder.clone()
            .baseUrl("https://partner.example")
            .clientConnector(connector)
            .build();
    }
}
```

Primary imports:

```java
import io.netty.channel.ChannelOption;
import java.time.Duration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.http.client.ReactorResourceFactory;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.resources.ConnectionProvider;
```

Key details:

- `partnerResources` is a Spring bean managing both the connection provider and loop resources within the `ApplicationContext`.
- `setUseGlobalResources(false)` isolates resources from global `HttpResources`.
- `setConnectionProviderSupplier` constructs a factory-managed custom provider; **do not** pass an unmanaged provider via `setConnectionProvider(...)` assuming Spring automatically owns it.
- `ReactorClientHttpConnector(resources, mapper)` binds the shared factory and customizes `HttpClient` for that connector.
- `maxConnections(40)` caps active connections in that pool, **not** total requests, HTTP/2 streams, or RPS rate limits.
- `pendingAcquireMaxCount(80)` caps pending connection-acquire requests in the pool, not global business tasks.
- `pendingAcquireTimeout(2s)` bounds connection acquisition wait before failing.
- Connect timeout and response timeout govern distinct network phases and do not replace overall business deadlines.

**Spring Boot note:** defining a `ReactorResourceFactory` bean can cause Boot auto-configuration to apply that factory to both client and server depending on version. When strict client-only isolation is required without altering the server, verify Boot's auto-configuration and separate ownership/connectors carefully. The snippet demonstrates bean lifecycle principles rather than guaranteeing server isolation across all Boot versions.

### 7.2. Supplier lifecycle and context restarts

`ReactorResourceFactory` tracks lifecycle: stopping the context stops its managed resources; restarting creates fresh instances from suppliers. Avoid caching `factory.getConnectionProvider()`/`getLoopResources()` directly inside another singleton expecting those references to stay valid across restarts. Let `ReactorClientHttpConnector` and Spring lifecycle manage references through documented APIs.

If managing a `ConnectionProvider` manually, invoke `dispose()`/`disposeLater()` only when **no client references that provider anymore**. Never dispose a provider from response-handling code.

## 8. Connection pool size is not permitted concurrent requests

At least three distinct limits exist:

| Limit | What does it measure? | Does NOT replace |
|---|---|---|
| `maxConnections` | Connections managed by the pool per address/protocol | Logical request cap, HTTP/2 streams, rate limit |
| `pendingAcquireMaxCount` | Callers queued waiting to acquire a pooled connection | Upstream pipeline backpressure or total business queue |
| `pendingAcquireTimeout` | Max wait to acquire per provider config | Connect/TLS/response timeouts or overall deadline |

`maxIdleTime`, `maxLifeTime`, and background eviction control connection retention to avoid stale idle sockets. Avoid setting idle lifetimes longer than upstream or load-balancer idle timeouts, or the network will reset connections underneath the client.

### 8.1. HTTP/1.1 vs. HTTP/2

In typical HTTP/1.1, one connection serves one active request/response at a time. Rising concurrency pushes TCP connection count up.

In HTTP/2, many requests multiplex as streams over **a single connection**. Reactor Netty enforces HTTP/2 connection/stream management, including peer-advertised stream limits. Thus a dashboard showing `active connections=1` can still correspond to many concurrent in-flight requests.

Never assume `maxConnections=40` limits active requests to 40. Measure **logical request concurrency** at the adapter and enforce bulkheads, semaphores, or rate limiters when downstream specifies request quotas.

### 8.2. Concurrency and rate limits also differ

- **Concurrency limit:** how many requests are actively executing right now.
- **Rate limit:** how many requests may start per time window (e.g., requests/second).
- **Pool size:** how many physical connections may be allocated.

A partner API allowing 100 requests/second can still be overwhelmed even with a 10-connection pool. Conversely, a server supporting only 10 concurrent requests can still overload over HTTP/2 on 2 TCP connections.

Apply admission control and backpressure according to **the upstream contract** rather than relying on pooling as your sole throttle.

## 9. Event loops are precious: avoid blocking operations

Reactor Netty uses event-loop threads to handle non-blocking sockets. One event loop serves many connections/requests, so stalling it on databases, files, `Thread.sleep`, or `block()` slows down unrelated exchanges.

### 9.1. Do not block inside reactive chains

Avoid:

```java
public Mono<BookDto> loadAndEnrich(String id) {
    return catalogWebClient.get()
        .uri("/api/books/{id}", id)
        .retrieve()
        .bodyToMono(BookDto.class)
        .map(book -> {
            // WRONG: blocking I/O inside map can stall the event loop.
            return slowBlockingLookup(book);
        });
}
```

This illustrates broken code; `slowBlockingLookup` is a hypothetical blocking method—never structure production code this way. `map` should run fast, non-blocking transforms. Brief CPU work is fine, while lengthy operations must leave the event loop.

### 9.2. Wrap blocking work with `boundedElastic`

When a blocking library is unavoidable:

```java
Mono<EnrichedBook> enriched = catalogWebClient.get()
    .uri("/api/books/{id}", id)
    .retrieve()
    .bodyToMono(BookDto.class)
    .flatMap(book ->
        Mono.fromCallable(() -> blockingLegacyLookup(book))
            .subscribeOn(Schedulers.boundedElastic())
    );
```

`blockingLegacyLookup` is an illustrative synchronous function and `EnrichedBook` is an example DTO. `boundedElastic` isolates blocking work from I/O event loops, yet remains bounded in threads and queues and cannot deliver infinite throughput. Prefer genuinely non-blocking clients when available.

### 9.3. Never use `block()` in WebFlux flows

`block()` can make sense at the boundary of an imperative/CLI program with clear lifecycles and deadlines, yet **never** inside WebFlux controllers, filters, or Reactor event-loop callbacks. It risks deadlocks, blocking exceptions, and severe throughput drops.

If an entire application is imperative Spring MVC without reactive composition, `RestClient` or JDK `HttpClient` may be simpler. Choose WebClient for real concurrency and reactive semantics, not merely fluent syntax.

## 10. Response bodies, `DataBuffer`, and connection reuse

WebClient decodes responses using reactive codecs. On standard paths:

```java
Mono<BookDto> book = catalogWebClient.get()
    .uri("/api/books/{id}", id)
    .retrieve()
    .bodyToMono(BookDto.class);
```

Spring and the connector manage body decoding and resource release when the pipeline terminates cleanly. Lower-level APIs shift consumption/release responsibility toward the application.

### 10.1. Prefer `retrieve()` when you only need DTOs

`retrieve()` with `bodyToMono`/`bodyToFlux` fits most cases. 4xx/5xx responses map to `WebClientResponseException` by default, and `onStatus(...)` tailors errors per contract.

### 10.2. `exchangeToMono()` and body release

When branching by status:

```java
Mono<BookDto> result = catalogWebClient.get()
    .uri("/api/books/{id}", id)
    .exchangeToMono(response -> {
        if (response.statusCode().is2xxSuccessful()) {
            return response.bodyToMono(BookDto.class);
        }
        if (response.statusCode().value() == 404) {
            return Mono.empty(); // Only when API permits not-found -> empty.
        }
        return response.createError();
    });
```

Per Spring Framework, once the publisher returned by `exchangeToMono`/`exchangeToFlux` completes, any unconsumed body is checked and released to avoid memory/connection leaks. Hence, **never** return `ClientResponse` to decode later downstream. When building error exceptions, read the body **inside the callback** or call `response.createError()`.

### 10.3. Manual `DataBuffer` requires extra care

With `Flux<DataBuffer>`, buffers may be pooled and reference-counted. If application code inspects individual `DataBuffer` items and skips or queues them, understand the release contract. Never call `DataBufferUtils.release(buffer)` on a buffer another layer still needs; conversely, never omit release when the application is the final owner.

For large files, use proper streaming APIs and official `DataBufferUtils` patterns, verifying cancellation, errors, and cleanup. Never assume `bodyToMono(byte[].class)` is memory-safe for all payloads.

### 10.4. Streaming/SSE holds connections longer

A `bodyToFlux(EventDto.class)` or SSE stream can run for minutes or hours, keeping its connection and processing resources bound to the active subscription. Applications holding hundreds of streams need:

- Caps on concurrent streams/subscriptions.
- Slow-consumer and backpressure controls.
- Idle heartbeats, timeouts, and reconnect logic per contract.
- Cancellation when users leave sessions.
- Clean teardown when upstream closes or the context shuts down.

Never apply a short JSON-request timeout unmodified to an SSE stream designed to stay open continuously.

## 11. Timeouts, cancellation, and retries within one budget

A well-tuned connection pool cannot protect against slow servers, invalid tokens, or runaway retries. Separate timeout layers clearly:

| Timeout / limit | Primary phase | Illustrative configuration |
|---|---|---|
| Pool acquire | Waiting for connection from provider | `pendingAcquireTimeout(Duration)` |
| TCP connect | Opening a new socket | `ChannelOption.CONNECT_TIMEOUT_MILLIS` |
| TLS handshake | Establishing TLS | SSL config on Reactor Netty |
| Response timeout | Waiting on response data per transport semantics | `HttpClient.responseTimeout(Duration)` |
| Per-operation reactive timeout | Waiting for publisher completion | Reactor `Mono.timeout(Duration)` |
| Overall business deadline | Request arrival to final outcome including non-HTTP steps | Service/adapter budget |
| Retry count / backoff | Attempt caps and wait intervals | Reactor Retry or resilience layer |

Two-level timeout example:

```java
Mono<BookDto> response = catalogWebClient.get()
    .uri("/api/books/{id}", id)
    .retrieve()
    .bodyToMono(BookDto.class)
    .timeout(Duration.ofSeconds(4));
```

`timeout(Duration)` here bounds waiting for the publisher to terminate, **not** replacing TCP connect, TLS handshake, or pending acquire settings. It cancels the subscription on expiration without guaranteeing the server never received or processed the call.

### 11.1. Bounded retries

Pair retries with idempotency and error classification. Example retrying **GET** on HTTP 503:

```java
Mono<BookDto> result = catalogWebClient.get()
    .uri("/api/books/{id}", id)
    .retrieve()
    .bodyToMono(BookDto.class)
    .retryWhen(
        Retry.backoff(2, Duration.ofMillis(200))
            .filter(error ->
                error instanceof WebClientResponseException ex
                    && ex.getStatusCode().value() == 503
            )
    )
    .timeout(Duration.ofSeconds(5));
```

Here `retryWhen` permits up to two **retries** after the initial attempt; `timeout` placed afterward caps the overall retry chain per Reactor operator semantics. Numbers are illustrative only; real systems must factor in server quotas, backoff jitter, overall deadlines, body replayability, and side effects.

Never blindly repeat timed-out POST/PATCH calls. The server may have processed the command before the response dropped; use idempotency keys, reconciliation, or API-documented deduplication.

### 11.2. Do not confuse cancellation with rollback

When downstream cancels, the connector can abort the network exchange and reclaim/close resources where possible. Yet **cancellation never reverses a transaction** already committed upstream. When responses drop after placing an order, retries must follow the business contract.

## 12. Builder settings to standardize

Beyond network resources, `WebClient.Builder` settings govern HTTP consistency:

| Builder property | Purpose | Risk if misconfigured |
|---|---|---|
| `baseUrl(...)` | Root host/path | Crossed upstreams, wrong tenant, or SSRF |
| `defaultHeader(...)` | Default headers | Cross-user token leakage |
| `filter(...)` | Auth, tracing, error mapping | Duplicate filters, consumed body not restored |
| `clientConnector(...)` | Network transport | Unmanaged new pools/event loops |
| `codecs(...)` | JSON, buffering, media types | Memory spikes or schema-invalid decoding |
| `observationRegistry(...)` | Micrometer Observation/traces | Lost telemetry or duplicate spans |
| `uriBuilderFactory(...)` | Encoding and URI templates | Double-encoding or corrupt raw paths |

### 12.1. Decode buffer limits

In common Spring WebFlux codecs, default in-memory buffering caps around **256 KiB** (verify on your Spring version). Exceeding it raises `DataBufferLimitException`.

Intentionally raising the cap for a size-verified JSON endpoint:

```java
WebClient reports = builder.clone()
    .baseUrl("https://reports.example")
    .codecs(configurer ->
        configurer.defaultCodecs()
            .maxInMemorySize(2 * 1024 * 1024))
    .build();
```

This is not advice to "raise indefinitely to silence errors". If bodies can span hundreds of megabytes, paginate or stream within contract size caps; raising `maxInMemorySize` merely postpones memory exhaustion.

### 12.2. Avoid mutating configuration at runtime

Mutating a shared builder inside request callbacks corrupts subsequent clients, including default headers and filter order. Standardize configuration at startup, build immutable `WebClient` beans, and pass per-request state via `RequestSpec`.

When credentials or endpoints change over time, use token providers, controlled service-discovery/URI policies, and designed config refresh mechanisms. Never rebuild entire pools just to rotate an access token.

## 13. When should pools be isolated per upstream?

Not every WebClient needs a custom pool, nor should every upstream spin up private event loops by default.

### 13.1. Share resources by default

Benefits of global/shared resources:

- Bounded event-loop count.
- Fewer pools and better connection reuse.
- Simpler metrics collection and shutdown control.
- Lower risk of thread or file-descriptor explosion.

### 13.2. Isolate only for concrete requirements

Consider a dedicated pool/connector when:

- An upstream has vastly different connection quotas.
- Proxy, TLS, or security policies differ.
- Long-lived streaming traffic could starve short-lived calls.
- Independent pending-acquire limits are needed to stop noisy neighbors.
- Network boundaries or lifecycles are genuinely independent.

Even then, separate pools can still share event loops where sensible. Splitting pools alone does not enforce an application-wide bulkhead—still enforce logical concurrency and retry limits in adapters.

### 13.3. Selection matrix

| Scenario | Recommended approach |
|---|---|
| Spring Boot WebFlux app making standard REST calls | Inject Boot-configured builder; build shared WebClient beans |
| Multiple upstreams with uniform policy | Separate WebClient beans via `clone`/`mutate`, keeping shared connector/resources |
| Upstream with tiny connection quota | Custom `ConnectionProvider`/connector with tight max connections and pending acquire |
| WAR / restarting contexts in one JVM | Manage global resources via one explicit Spring lifecycle owner |
| Isolated non-global resources needed | `ReactorResourceFactory` with `useGlobalResources(false)`, managed by context |
| One-shot CLI tool | Create client/resources at startup; dispose on completion before JVM exit |
| Long-lived streaming integration | Dedicated subscription caps, cancellation/heartbeat/cleanup, tailored resources |

## 14. Observing connections, pending acquires, event loops, and latency

### 14.1. Essential metrics

Reactor Netty integrates metrics with Micrometer when enabled with a registry. Common names:

| Metric | Meaning |
|---|---|
| `reactor.netty.connection.provider.total.connections` | Total connections in the provider/pool |
| `reactor.netty.connection.provider.active.connections` | Acquired connections currently in use |
| `reactor.netty.connection.provider.idle.connections` | Idle connections in the pool |
| `reactor.netty.connection.provider.pending.connections` | Pending connection-acquire requests |
| `reactor.netty.connection.provider.pending.connections.time` | Time spent waiting to acquire |
| `reactor.netty.connection.provider.max.connections` | Pool max connection limit |

Exact metric names and tags vary by Reactor Netty version, HTTP version, and instrumentation setup. Also monitor HTTP client request duration, statuses, retries, timeouts, circuit breakers, pending business tasks, and event-loop saturation.

Enabling provider metrics in pool config:

```java
ConnectionProvider provider =
    ConnectionProvider.builder("catalog-pool")
        .maxConnections(40)
        .metrics(true)
        .build();
```

This snippet assumes **clear application ownership** of the provider; register shutdown/`dispose` on the proper lifecycle and never instantiate it per request.

### 14.2. Separating pool saturation from upstream slowness

| Observation | Likely cause | Next check |
|---|---|---|
| Pending acquires rising, active near max | Pool saturated or slow upstream holding connections | Upstream p95/p99, concurrency, response body lifecycle |
| Low active, high pending | Possibly separate per-host pools or unscoped metrics | Pool tags/hosts, actual provider/connector |
| Many idle connections yet high timeouts | Connect/TLS/response failures or stale validation | Transport spans, connect/response timeouts |
| High event-loop CPU, rising latency | Blocking work or heavy CPU on event loop | Thread dumps, BlockHound in tests, schedulers |
| Steady connection count yet huge request volume | HTTP/2 multiplexing or efficient pooling | Stream concurrency and HTTP request metrics |
| Many client instances and duplicate filters | Building clients per call or unchecked `mutate()` | Startup config, bean scopes, filter chains |
| Leftover threads/sockets after redeploy | Resources outside `ApplicationContext` lifecycle | Global ownership, custom provider disposal |

Never equate socket count directly with throughput. Logical HTTP exchanges, HTTP/2 streams, and TCP connections are three distinct measurements.

### 14.3. Safe logging and tracing

Record bounded-cardinality dimensions such as upstream name, HTTP method, route template, status class, and error category. Never put request IDs, user IDs, full URLs with queries, Authorization headers, or sensitive bodies into metric labels.

Use trace IDs to correlate requests across services. When adding custom logging or instrumentation filters, verify they do not consume bodies needed downstream, duplicate observations, or expose tokens.

## 15. Testing reuse and lifecycle

Mocking `WebClient` to return `Mono.just(book)` does not prove connection pooling works. Test at two layers: application behavior via stubbed responses, and transport/lifecycle integration via real HTTP servers like MockWebServer or WireMock.

### 15.1. Testing one WebClient across multiple calls

A practical test can:

1. Start a local HTTP stub server.
2. Create one `WebClient` pointing to the stub's base URL.
3. Send two sequential requests and consume their bodies completely.
4. Assert both requests reached the server and decoded properly.
5. With HTTP/1.1 keep-alive enabled, inspect transport instrumentation or server connection IDs to verify socket reuse if required.
6. Close resources cleanly at test end per ownership.

**Important:** two passing requests alone do not prove they shared the same socket; inspect connection-level events when confirming reuse.

### 15.2. Testing publisher coldness

```java
Mono<BookDto> operation = catalogWebClient.get()
    .uri("/api/books/{id}", "b-42")
    .retrieve()
    .bodyToMono(BookDto.class);

// Without a subscription, no request normally leaves.
// Once StepVerifier subscribes, a fresh HTTP exchange starts.
StepVerifier.create(operation)
    .expectNextMatches(book -> "b-42".equals(book.id()))
    .verifyComplete();
```

This assumes Reactor Test and illustrative DTOs; the server fixture must return valid JSON. To assert zero requests before subscription vs. one after, check the stub's request counter rather than asserting only the DTO.

### 15.3. Verifying two WebClients can share resources

Build two WebClient beans with distinct base URLs sharing one `ReactorResourceFactory` or resource-sharing connector. Use instrumentation to verify the connection provider and event loops follow the intended lifecycle. **Never** demand two different hosts share one TCP socket; "sharing a provider" does not mean "sharing every socket".

### 15.4. Testing acquire queues and timeouts

1. Create a custom pool with `maxConnections=1`, `pendingAcquireMaxCount=1`, and a short pending timeout.
2. Have the stub server hold the first response behind a latch/barrier.
3. Launch at least three concurrent requests targeting the same destination/pool.
4. Verify the second request waits to acquire and the overflow request fails promptly.
5. Release the first response, verify its body is consumed, and confirm the connection is reusable.
6. Assert actual server request counts, error types, bounded timings, and pending metrics.
7. Finally cancel subscriptions and close contexts/factories so the test never hangs.

Never rely on `Thread.sleep(100)` as primary synchronization, as CI and schedulers fluctuate. Use latches, `StepVerifier`, and protective test timeouts.

### 15.5. Testing shutdown and context restarts

This is the core of lifecycle testing:

| Scenario | What to verify |
|---|---|
| Spring context closes | Resources managed by the resource factory shut down |
| Context restarts in same JVM | Fresh connection provider/loops work; requests succeed again |
| Two clients share custom resources | Closing one client bean does not tear down resources still needed |
| Global resources disposed while a client remains active | Impact is visible—confirm this never occurs in production |
| Shutdown while requests are in flight | Controlled drain/cancellation within shutdown deadline |
| Sequential tests spinning multiple contexts | No lingering orphaned threads or sockets |

When using Spring Boot auto-configuration, never conclude lifecycle works merely because the WebClient bean was destroyed. Inspect actual providers, event loops, and shutdown behavior.

### 15.6. Network fault injection

Scenarios to test:

- DNS failure, TCP connection refused.
- Slow TLS handshake or untrusted certificate.
- Proxy/load balancer closing idle sockets before the client does.
- Server sends headers then stalls or truncates the body.
- Upstream returns 429/503 triggering backoff retries.
- Caller cancels subscription while waiting to acquire.
- Oversized JSON body triggering `DataBufferLimitException`.
- 1,000 requests hitting one upstream under a tight concurrency cap.

Measure outcomes, exception types, pending queues, active/idle connections, durations, retry counts, cancellations, and post-shutdown leaks.

## 16. Architecture example: two upstreams, one application lifecycle

Suppose a system calls:

- **Catalog API:** short JSON GETs, steady volume, can reuse global connector.
- **Partner API:** booking POSTs, tight connection quota, occasionally slow responses, needs isolated pool and idempotency keys.

Reasonable design:

```mermaid
flowchart TD
    A["Spring ApplicationContext"] --> B["Catalog WebClient singleton"]
    A --> C["Partner WebClient singleton"]
    B --> D["Boot-managed / global Reactor Netty resources"]
    C --> E["Partner ReactorResourceFactory (non-global)"]
    E --> F["Bounded Partner ConnectionProvider"]
    E --> G["Partner LoopResources"]
    H["Service methods"] --> B
    H --> C
    H --> I["Business deadline / retry / idempotency"]
    A --> J["Context shutdown"]
    J --> D
    J --> E
```

Operational rules:

1. Never construct clients inside individual service methods.
2. Catalog uses Boot's builder and shared resources.
3. Partner uses a custom connector with explicit resource ownership; verify Boot does not accidentally alter server resources.
4. Booking POSTs carry idempotency keys and never retry blindly after timeouts.
5. Admission control governs request concurrency/rate, not just TCP connections.
6. Observability separates upstream name and error category without putting booking IDs into metric labels.
7. Shutdown stops new bookings, drains/cancels in-flight work within a deadline, and then closes the resource factory.

## 17. Common misconceptions

1. **"WebClient is a connection."** False: WebClient holds configuration and creates requests; connectors/providers manage connections.
2. **"Using one WebClient means using one TCP connection."** False: pools hold many connections, and HTTP/2 carries many streams.
3. **"Every `WebClient.create()` creates its own event loops."** Not necessarily: Reactor Netty uses global resources by default.
4. **"Since global resources exist, creating WebClient per request is fine."** No: it duplicates configuration, filters, and objects and obscures lifecycle control.
5. **"`WebClient.Builder` is immutable and freely shareable."** False: builders are mutable, unlike built `WebClient` instances.
6. **"`mutate()` modifies the original WebClient."** False: it returns a derived builder; the original stays unchanged.
7. **"`clone()` clones an independent TCP pool."** False: it clones builder configuration without separating underlying physical resources.
8. **"`maxConnections` caps HTTP/2 request count."** False: concurrent streams differ from physical connections.
9. **"Increasing `maxConnections` always reduces latency."** False: overloaded upstreams and deep pending queues can worsen latency.
10. **"`pendingAcquireTimeout` alone serves as a business deadline."** False: connect, response, decoding, and retries still remain.
11. **"Dispose global `HttpResources` whenever one call finishes."** False: it breaks all other clients sharing them.
12. **"Reactive means blocking can never occur."** False: application code can still call `block()` or blocking libraries in the wrong place.
13. **"Cancelling a Mono means the POST rolled back."** False: upstream may already have committed.
14. **"`exchangeToMono` can return `ClientResponse` to read the body elsewhere."** Wrong: unconsumed body data is auto-released once the callback publisher completes.
15. **"Raising `maxInMemorySize` indefinitely handles every large file."** False: use streaming and explicit memory budgets.
16. **"Mocking a client to return `Mono.just` proves pooling."** False: test against a real transport.
17. **"Closing `ApplicationContext` always closes every manually created resource."** False: only resources wired with proper ownership/lifecycle hooks are managed.

## 18. Production WebClient checklist

- [ ] Each upstream/policy uses a built `WebClient` with a clear lifecycle.
- [ ] Spring Boot apps inject the auto-configured `WebClient.Builder` wherever appropriate.
- [ ] Shared builders are never mutated concurrently.
- [ ] `clone()`/`mutate()` are used deliberately without duplicating filters.
- [ ] Per-user tokens are never stored in default headers of multi-tenant singletons.
- [ ] Actual HTTP connector is verified: Reactor Netty, Jetty, Apache, or JDK.
- [ ] Connection provider, event loops, and resource factories each have a single clear owner.
- [ ] Shared/global resources are never disposed while active clients still use them.
- [ ] Custom resource factories set `useGlobalResources(false)` when isolation is truly needed.
- [ ] Custom resource factory impact on Boot server auto-configuration has been verified.
- [ ] Pools define bounded max connections, pending queue, and acquire timeout matching capacity.
- [ ] Concurrency/rate admission limits exist independently of pooling where upstream requires.
- [ ] Event loops never execute blocking I/O; blocking libraries are properly offloaded.
- [ ] Response bodies are consumed/released properly across errors, cancellations, and streaming.
- [ ] Codec buffering enforces clear memory caps; large files use streaming.
- [ ] Timeouts are separated across acquire, connect, response, operation, and overall deadline.
- [ ] Retries are bounded with backoff and idempotency for write operations.
- [ ] Metrics cover active/idle/pending connections, latency, and timeouts.
- [ ] Secrets and PII never appear in logs, traces, or metric labels.
- [ ] Tests cover subscription, reuse, pool saturation, cancellation, and resource shutdown/restart.
- [ ] Real network fault tests exist rather than relying solely on `Mono.just` mocks.

## 19. Self-check questions

1. What distinguishes `WebClient` from `WebClient.Builder` regarding mutability and thread safety?
2. Why is injecting Boot's auto-configured builder usually preferable to plain `WebClient.create()`?
3. What objects do `builder.clone()` and `webClient.mutate()` produce? Do they automatically open fresh TCP sockets?
4. How do `ConnectionProvider` and `LoopResources` differ?
5. If three WebClients share global Reactor Netty resources, should one component call `HttpResources.disposeLoopsAndConnections()` when it stops using its client?
6. What risk arises when a WAR app redeploys repeatedly inside one JVM if global resources are not tied to the context lifecycle?
7. How does `ReactorResourceFactory.setUseGlobalResources(false)` change resource ownership, and what disposes them?
8. Does `maxConnections=10` cap concurrent HTTP/2 requests at 10? Explain.
9. How does `pendingAcquireMaxCount` differ from `pendingAcquireTimeout`?
10. Why is calling `block()` on a WebFlux event loop dangerous, and how should unavoidable blocking I/O be offloaded?
11. Why does merely creating a `Mono<BookDto>` not prove an HTTP request was sent?
12. With `exchangeToMono`, what happens to an unconsumed response body after the callback's publisher completes?
13. A booking POST times out and the subscription cancels: can you immediately retry? What business contract is required?
14. Suggest a way to test a pool with `maxConnections=1` and pending queue 1 without relying on fixed `Thread.sleep` waits.
15. If event-loop threads linger after closing the context, which resource layers and ownership boundaries should you inspect?

## 20. References

- **Spring Framework — WebClient Configuration:** builder, immutable WebClient, `mutate`, codecs, and Reactor Netty resources. https://docs.spring.io/spring-framework/reference/web/webflux-webclient/client-builder.html
- **Spring Framework — WebClient Exchange:** `exchangeToMono`/`exchangeToFlux`, consuming and auto-releasing response bodies. https://docs.spring.io/spring-framework/reference/web/webflux-webclient/client-exchange.html
- **Spring Framework — WebClient Retrieve:** `bodyToMono`/`bodyToFlux`, status handlers, and default errors. https://docs.spring.io/spring-framework/reference/web/webflux-webclient/client-retrieve.html
- **Spring Boot — Calling REST Services:** auto-configured prototype `WebClient.Builder`, customization, and resource sharing. https://docs.spring.io/spring-boot/reference/io/rest-client.html
- **Spring Framework — ReactorResourceFactory Javadoc:** managing `LoopResources` and `ConnectionProvider` per `ApplicationContext`. https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/http/client/ReactorResourceFactory.html
- **Spring Framework — ReactorClientHttpConnector Javadoc:** Reactor Netty connector and constructors taking a resource factory. https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/http/client/reactive/ReactorClientHttpConnector.html
- **Reactor Netty — HTTP Client Reference:** connection pooling, HTTP/2, metrics, timeouts, and disposal. https://projectreactor.io/docs/netty/release/reference/http-client.html
- **Project Reactor — Reactor Core Reference:** cold publishers, cancellation, schedulers, `boundedElastic`, and retries. https://projectreactor.io/docs/core/release/reference/
- **Spring Framework — WebClient Testing:** testing responses, connectors, and HTTP clients. https://docs.spring.io/spring-framework/reference/testing.html

**Conclusion:** Reuse **immutable `WebClient`** instances, configure **`WebClient.Builder` at startup**, share or isolate **connection pools and event loops deliberately**, and bind **shutdown ownership to the right `ApplicationContext`/process lifecycle**. Achieving true HTTP client reliability also requires disciplined response-body management, backpressure, timeouts, retries, observability, and testing under abnormal network conditions.
