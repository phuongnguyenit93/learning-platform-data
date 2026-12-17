# Avoid Creating a New Executor, Scheduler, or Client Inside Every Loop

A data-sync job runs every 200 milliseconds calling a partner HTTP API. The code looks reasonable at first glance: create an `HttpClient`, create an `ExecutorService`, send an async request, and finish the tick. Within an hour, the JVM has hundreds of threads, TCP/TLS handshakes climb, and memory and file descriptors fluctuate wildly. When the upstream slows down, ticks begin overlapping, sending more requests than the partner can process.

The usual root cause is **instantiating long-lived infrastructure inside a loop or per-call path**. Objects such as HTTP clients, connection pools, thread pools, schedulers, and event-loop resources should typically be **initialized once within a clear ownership scope**, reused across requests, and shut down properly with that lifecycle. By contrast, **requests, responses, futures, and correlation IDs** are short-lived per-operation data created and released per call.

This lesson belongs to the **Concurrency and Load** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module. The module aims at reliable HTTP client design—from URIs, headers, HTTP methods, and responses to authentication, timeouts, retries, connection management, observability, and abnormal network testing across JDK `HttpClient`, Spring `RestClient`/`WebClient`, and related transport libraries. Examples focus on Java 17 and Spring Boot 3.x, with library scopes clearly noted. **Never apply a blind "one global singleton" rule**: ownership, tenant isolation, credentials, TLS, proxies, timeouts, and shutdown rules still determine appropriate sharing boundaries.

## 1. Diagnosing the anti-pattern: spawning new "infrastructure" per request

The following snippet deliberately shows **what not to do**:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

// ANTI-PATTERN: DO NOT USE IN PRODUCTION.
for (String id : orderIds) {
    ExecutorService executor = Executors.newFixedThreadPool(8);
    HttpClient http = HttpClient.newBuilder()
        .executor(executor)
        .build();

    HttpRequest request = HttpRequest.newBuilder()
        .uri(URI.create("https://api.partner.example/v1/orders/" + id))
        .GET()
        .build();

    var response = http.sendAsync(
        request, HttpResponse.BodyHandlers.ofString());
    response.thenAccept(r -> processResult(id, r.body()));
}
```

This snippet has at least five problems:

1. **Every iteration creates a new executor**; 1,000 items can spin up 1,000 pools configured for up to 8 workers each, excluding transport threads.
2. **Every iteration creates a new HTTP client**; connection and TLS session reuse vanishes or degrades depending on transport.
3. **Executors are never shut down** by an owner, leaking threads past task completion and blocking clean application exit.
4. **Futures are unobserved/unawaited**: failed callbacks go unhandled, loops exit while I/O is still running, and `thenAccept` never reports exceptions to the caller.
5. **Direct string concatenation in the URI** risks encoding bugs and path/query injection; the snippet also omits HTTP status and body validation before calling `processResult`.

Even adding `executor.shutdown()` **inside every loop iteration** still rebuilds infrastructure repeatedly, spikes handshakes and transient queues, and risks shutting down before pipelines finish. The flaw is **placing objects in the wrong lifecycle scope**, not merely missing one cleanup line.

### 1.1. Another dangerous anti-pattern: nested schedulers

```java
// ANTI-PATTERN: method may itself be invoked periodically by another scheduler.
void syncOnce() {
    ScheduledExecutorService scheduler =
        Executors.newSingleThreadScheduledExecutor();
    scheduler.scheduleAtFixedRate(
        this::callPartner, 0, 1, TimeUnit.SECONDS);
}
```

Calling `syncOnce()` 30 times creates **30 schedulers and 30 recurring jobs**, each hitting HTTP every second—creating a **second layer of unowned schedules** nobody can stop. Do not "fix" this by picking a longer period: **schedule once**, retain the `ScheduledFuture` for cancellation, and manage ownership cleanly.

## 2. Distinguishing long-lived resources from short-lived data

| Object | Typical appropriate lifecycle | Create per iteration? | Who cleans up? |
| --- | --- | --- | --- |
| JDK `HttpClient` | Client/service/app or isolated config group | **No**, except special isolation | Runtime owner; close API depends on JDK version |
| Spring `RestClient` | Reusable bean per partner/config | **No** | Owner of request factory / transport / pool |
| Spring `WebClient` | Reusable bean with partner connector/filters/base URL | **No** | Owner of connector / `ConnectionProvider` / resources |
| OkHttp `OkHttpClient` | Shared client with pool and dispatcher | **No** | Client, pool, and dispatcher owner per lifecycle |
| Apache HC5 `CloseableHttpClient` | Bean/adapter with pool and connection caps | **No** | Bean `close()` or manager owner |
| `ExecutorService` / `ThreadPoolExecutor` | One pool per workload class / downstream group | **No** | Application owner at shutdown |
| `ScheduledExecutorService` | One scheduler / schedule group per module | **No** | Module owner; cancel jobs then shut down |
| Reactor Netty `ConnectionProvider` | Shared or partner-isolated pool | **No** | Owner disposes at shutdown when no consumers remain |
| Custom Reactor `Scheduler` | Shared scheduler per workload group | **No** | Owner disposes when app stops |
| `HttpRequest`, encoded URI | Per call with method/path/headers/body | **Yes** | GC after call finishes; avoid retaining secrets |
| `Response`, body stream, `DataBuffer` | Per network exchange | **Yes** | Caller/codec closes or releases per API |
| `CompletableFuture`, `Mono` result, cancel handle | Per logical call or stage | **Yes** | Complete/cancel/cleanup per operation |
| Correlation ID, idempotency key | Per request or **business intent**, per contract | **Yes**, though retry keys stay identical | Application policy; never global mutable state |

**Core mindset:** separate **infrastructure-owning resources** (threads, sockets, pools, schedulers) from **per-operation state** (URIs, headers, bodies, futures, timeouts). Concurrent requests safely traverse one immutable/thread-safe client; never stash user A's token or mutable request body into a field on a client shared with B.

### 2.1. Proper ownership diagram

```mermaid
flowchart TD
    L["Application lifecycle"] --> H["HTTP client / request factory"]
    L --> E["Bounded executor"]
    L --> S["Shared scheduler"]
    H --> P["Connection pool / event loops"]
    S --> J["One scheduled task with handle"]
    J --> R1["Request 1: request + future"]
    J --> R2["Request 2: request + future"]
    J --> RN["Request n: request + future"]
    R1 --> H
    R2 --> H
    RN --> H
    L --> X["Ordered shutdown"]
    X --> J
    X --> E
    X --> H
    X --> P
```

This diagram shows **logical ownership**, not a mandate to create all three (client, executor, scheduler) when your library already manages the underlying execution facility.

## 3. Why continuous re-creation causes load failures

An HTTP client typically owns or references non-trivial resources: connection pools, dispatchers, transport connectors, event-loop threads, route caches, TLS contexts, and metrics. Exact resource ownership varies by library: **not every `new HttpClient` immediately allocates threads/sockets**, yet instantiating independent objects destroys reuse and causes repeated allocations under traffic.

Consider a simple model:

- A job processes `500` order IDs per run.
- Each ID creates a new client and fires a GET.
- The job runs every `30` seconds.
- Each client/pool retains idle connections per transport defaults.

After `10` runs, the code has allocated **5,000 client instances**. That does not mean exactly 5,000 open sockets, yet infrastructure objects and opportunities for opening fresh sockets/workers scale with item volume rather than remaining bounded by configuration.

### 3.1. Commonly observed symptoms

| Symptom | Likely mechanism | What to measure |
| --- | --- | --- |
| Thread count rises after every job run | Executors/schedulers never shut down | Live thread count and thread names over time |
| TCP/TLS handshakes spike | Fresh clients/pools bypass connection reuse | New connections, handshakes/s, p95 connect time |
| File descriptors / sockets grow | Connections kept idle, unclosed bodies, pool leaks | Open FDs, `ESTABLISHED`/`TIME_WAIT`, pool stats |
| Heap/GC climbs during backlogs | Per-executor queues, futures holding callbacks/payloads | Heap, allocation rate, pending queue depth |
| p99 spikes when downstream slows | Unbounded fan-out, pool acquire or queue wait | Queue wait, leased/pending connections, latency |
| Slow or hanging app shutdown | Live workers or scheduled tasks remaining | Thread dumps and executor state |
| Partner sees unexpected RPS spikes | Duplicate recurring schedules or nested retries | Request attempts per logical operation |
| Workers still running after timeout | Timed out future without cancelling transport | Post-timeout in-flight calls, cleanup metrics |

**Never diagnose solely from raw TCP connection count.** HTTP/2 multiplexes streams, `TIME_WAIT` naturally rises under short-lived connections, and clients pool/keep-alive differently. Combine metrics, thread dumps, ownership audits, and tests to pinpoint causes.

### 3.2. The cost is not just performance

A client built ad-hoc inside a loop easily omits:

- Partner TLS truststores, hostname verification, and mTLS config.
- Default headers, token-refresh filters, and credential scopes.
- Connection pool limits, per-route caps, and shared proxies.
- Connect/read timeouts, overall deadlines, and circuit breakers.
- Micrometer / Observation / tracing interceptors.
- Unified retry and idempotency policies in a single adapter.

This makes it a **reliability and security issue**, not merely CPU/RAM waste. An ad-hoc client may silently fall back to unhardened transport defaults.

## 4. JDK HttpClient: build once, create HttpRequest per call

In Java 17, `java.net.http.HttpClient` is designed to be **shared and reused across concurrent requests**. Builder settings (HTTP version, proxy, TLS, redirects, connect timeout, optional executor) are fixed at build time; each `HttpRequest` carries its own URI, method, and headers.

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.concurrent.CompletableFuture;

public final class PartnerOrderGateway {
    private final HttpClient http;
    private final URI baseUri;

    public PartnerOrderGateway(HttpClient http, URI baseUri) {
        this.http = java.util.Objects.requireNonNull(http);
        this.baseUri = java.util.Objects.requireNonNull(baseUri);
    }

    public CompletableFuture<String> getOrder(String orderId) {
        // Production: validate orderId against partner grammar,
        // use URI builder/encoding per contract (never raw concat).
        if (!orderId.matches("[A-Za-z0-9_-]{1,64}")) {
            return CompletableFuture.failedFuture(
                new IllegalArgumentException("Invalid order ID"));
        }

        URI uri = baseUri.resolve("/v1/orders/" + orderId);
        HttpRequest request = HttpRequest.newBuilder(uri)
            .timeout(Duration.ofSeconds(4))
            .header("Accept", "application/json")
            .GET()
            .build();

        return http.sendAsync(
                request, HttpResponse.BodyHandlers.ofString())
            .thenApply(response -> {
                if (response.statusCode() != 200) {
                    throw new PartnerHttpStatusException(
                        response.statusCode());
                }
                String body = response.body();
                if (body == null || body.isBlank()) {
                    throw new InvalidPartnerResponseException();
                }
                return body;
            });
    }

    public static final class PartnerHttpStatusException
            extends RuntimeException {
        private final int status;
        public PartnerHttpStatusException(int status) {
            super("Partner HTTP " + status);
            this.status = status;
        }
        public int status() { return status; }
    }

    public static final class InvalidPartnerResponseException
            extends RuntimeException {
        public InvalidPartnerResponseException() {
            super("Partner HTTP 200 missing required JSON body");
        }
    }
}
```

Build the client **outside the loop**:

```java
HttpClient http = HttpClient.newBuilder()
    .connectTimeout(Duration.ofSeconds(2))
    .version(HttpClient.Version.HTTP_2)
    .followRedirects(HttpClient.Redirect.NEVER)
    .build();

PartnerOrderGateway gateway = new PartnerOrderGateway(
    http, URI.create("https://api.partner.example"));

for (String orderId : orderIds) {
    CompletableFuture<String> result = gateway.getOrder(orderId);
    // Feed into an in-flight bounded coordinator instead of
    // spawning untracked futures unboundedly.
}
```

**Important:** this fixes **client lifecycle**, not concurrent request volume. If `orderIds` holds 100,000 items, firing `sendAsync` for every item at once still overloads the system. Pair with admission control / concurrency limits and tracked futures (covered later).

### 4.1. Never pass a fresh executor into builder per request

```java
// ANTI-PATTERN:
HttpClient http = HttpClient.newBuilder()
    .executor(Executors.newCachedThreadPool())
    .build();
```

Running this inside a per-request helper leaks an unclosed executor per call. When an explicit executor is needed, share it across the lifecycle with a clear owner responsible for shutdown. **Not every JDK `HttpClient` requires a custom executor**: letting the JDK use its default executor is often better than spinning up uncontrolled pools. Base executor decisions on app profile, callback blocking behavior, JDK version, and tests.

### 4.2. Lifecycle differences across JDK versions

In Java 17, convenience lifecycle methods like `HttpClient.close()` / `shutdown()` do not share the same API contract added in later JDKs. Do not write `try (HttpClient c = ...)` expecting Java 17 sources to compile. On newer JDKs, check version docs for `close`/`shutdown` behavior with in-flight requests.

On Java 17, **reuse the client for the application lifetime**, bound requests/responses, and shut down **application-created executors** at app exit. Never use reflection to forcibly "close" JDK client internals.

## 5. OkHttp: share client and pool, create Call per request

OkHttp's `OkHttpClient` is built for sharing: calls reuse its connection pool, thread dispatcher, and route settings. A fresh `Call` is created per HTTP request, and each `Response` must be closed.

```java
import java.io.IOException;
import java.util.concurrent.TimeUnit;
import okhttp3.ConnectionPool;
import okhttp3.Dispatcher;
import okhttp3.OkHttpClient;
import okhttp3.Request;
import okhttp3.Response;

ConnectionPool connectionPool =
    new ConnectionPool(10, 45, TimeUnit.SECONDS);
Dispatcher dispatcher = new Dispatcher();
dispatcher.setMaxRequests(64);
dispatcher.setMaxRequestsPerHost(16);

OkHttpClient shared = new OkHttpClient.Builder()
    .connectionPool(connectionPool)
    .dispatcher(dispatcher)
    .connectTimeout(2, TimeUnit.SECONDS)
    .readTimeout(5, TimeUnit.SECONDS)
    .callTimeout(8, TimeUnit.SECONDS)
    .build();

for (String path : approvedPaths) {
    Request request = new Request.Builder()
        .url("https://api.partner.example" + path)
        .get()
        .build();
    try (Response response = shared.newCall(request).execute()) {
        if (!response.isSuccessful()) {
            throw new IOException("Partner HTTP " + response.code());
        }
        // Small body: read fully inside response scope.
        String body = response.body() == null
            ? "" : response.body().string();
        process(body);
    }
}
```

This illustrative snippet sits in a method declaring `throws IOException`, with `approvedPaths` strictly allowlisted and `process` representing application logic. **Never concatenate untrusted user paths raw** as a production URI strategy. The loop here is **sequential**; for parallelism, use `enqueue(...)` or bounded concurrency orchestration.

### 5.1. Three distinct OkHttp limits

| OkHttp setting | Effect | Does not mean |
| --- | --- | --- |
| `ConnectionPool(10, 45s)` | Retains up to 10 **idle** connections per example | Does not cap all active connections at 10 |
| `Dispatcher.setMaxRequests(64)` | Caps async requests running via dispatcher | Does not block excess synchronous caller threads calling `execute()` |
| `Dispatcher.setMaxRequestsPerHost(16)` | Caps async requests per host | Does not replace cluster/tenant-wide rate limits |

In OkHttp, these dispatcher limits primarily govern **asynchronous calls**; do not rely on `maxRequests` as a hard gate across arbitrary synchronous callers invoking `execute()`. Synchronous calls need application-level concurrency/thread pool bounds.

### 5.2. Close only what should be closed

```java
try (Response response = shared.newCall(request).execute()) {
    // Read/stream and close response here.
}
```

Never call `shared.connectionPool().evictAll()` or `shared.dispatcher().executorService().shutdown()` **after every call**, as those are shared resources serving concurrent calls. `evictAll()` drops idle sockets; shutting down the dispatcher breaks subsequent async calls.

When shutting down an application that **exclusively owns** the OkHttp client/pool/dispatcher, follow your version's cleanup guidance: stop admitting new calls, wait/cancel active calls per policy, evict idle connections, and shut down application-owned executors/dispatchers if appropriate. If `newBuilder()` clients share a pool, **never let one client tear down the pool while siblings still use it**.

### 5.3. When multiple client configurations are needed

```java
OkHttpClient withShorterTimeout = shared.newBuilder()
    .callTimeout(2, TimeUnit.SECONDS)
    .build();
```

`newBuilder()` shares the parent's connection pool and dispatcher per OkHttp design, making it handy for timeout variations. Still, **never call it inside a loop** merely to swap headers or tokens—set headers on `Request.Builder` per call. For partners needing separate TLS, proxies, or credential isolation, use separate clients/pools with clear ownership instead of sharing everything.

## 6. Spring RestClient: configure beans, never `RestClient.create()` inside loops

`RestClient` is Spring Framework 6.1's **blocking** HTTP API. In Spring Boot 3.2+, inject Boot's `RestClient.Builder` to inherit auto-configured customizations and build a client per partner. Once built, `RestClient` is safe to share across calls; **the builder** is mutable configuration state, not a per-request holder.

```java
import java.net.URI;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.ResponseEntity;
import org.springframework.web.client.RestClient;

@Configuration(proxyBeanMethods = false)
public class PartnerRestConfiguration {
    @Bean("partnerRestClient")
    RestClient partnerRestClient(RestClient.Builder builder) {
        return builder
            .baseUrl("https://api.partner.example")
            .build();
    }
}

public final class SpringOrderGateway {
    private final RestClient rest;

    public SpringOrderGateway(RestClient rest) {
        this.rest = rest;
    }

    public ResponseEntity<String> find(String orderId) {
        if (!orderId.matches("[A-Za-z0-9_-]{1,64}")) {
            throw new IllegalArgumentException("Invalid orderId");
        }
        return rest.get()
            .uri("/v1/orders/{id}", orderId)
            .retrieve()
            .toEntity(String.class);
    }
}
```

Register `SpringOrderGateway` as a bean injecting `@Qualifier("partnerRestClient")` (or matching bean/config). Bind base URLs and timeouts via `@ConfigurationProperties` per environment; literals here keep the example readable. **Using Boot's `RestClient.Builder` does not automatically guarantee HTTP pooling**—socket reuse depends on the underlying `ClientHttpRequestFactory`.

### 6.1. Wiring pooled Apache HttpClient 5 into RestClient

When total/per-route caps, TTLs, and stale-connection eviction are needed, configure Apache HC5:

```java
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
public class PartnerApacheConfiguration {

    @Bean(destroyMethod = "close")
    CloseableHttpClient partnerApacheHttpClient() {
        PoolingHttpClientConnectionManager manager =
            PoolingHttpClientConnectionManagerBuilder.create()
                .setMaxConnTotal(100)
                .setMaxConnPerRoute(20)
                .build();

        return HttpClients.custom()
            .setConnectionManager(manager)
            .evictExpiredConnections()
            .evictIdleConnections(TimeValue.ofSeconds(45))
            .build();
    }

    @Bean("partnerApacheRestClient")
    RestClient partnerApacheRestClient(
            RestClient.Builder builder,
            CloseableHttpClient partnerApacheHttpClient) {
        return builder
            .requestFactory(
                new HttpComponentsClientHttpRequestFactory(
                    partnerApacheHttpClient))
            .baseUrl("https://api.partner.example")
            .build();
    }
}
```

`CloseableHttpClient` closes **at application shutdown**, not after each loop iteration; the manager/pool is created once when the bean initializes. This snippet covers pool sizing only—it **still needs** connect/read/acquisition timeouts, TLS/mTLS, proxies, circuit breakers, and overall deadlines matched to your Apache HC5 and Spring Boot versions.

**Never register both** `partnerRestClient` and `partnerApacheRestClient` from separate examples targeting the same partner ambiguously. Choose one wiring pattern in production and verify real transport behavior in integration tests.

### 6.2. RestTemplate and legacy clients

`RestTemplate` can also be shared safely once configuration is complete and its request factory is thread-safe; never mutate interceptors or message converters while threads use it. Avoid calling `new RestTemplate()` or `new HttpComponentsClientHttpRequestFactory(...)` inside iterations, especially if each constructs a fresh connection manager.

Shared pools offer strong reuse, yet partners with distinct proxies, TLS rules, or credentials require separate clients/factories with clear ownership so credentials or trust stores never mix.

## 7. Spring WebClient: never recreate event loops or ConnectionProvider per call

`WebClient` is a reactive HTTP client. Calling `WebClient.builder().build()` per loop iteration allocates redundant configuration objects; **far worse** is creating and abandoning a new `ConnectionProvider`, `LoopResources`, or Reactor Netty `HttpClient` each time without disposing it. Reactor Netty uses shared default global resources in standard wiring—do not assume `WebClient.create()` always builds a new thread pool, yet never rely on that to skip pool management.

### 7.1. Dedicated WebClient and provider per partner

```java
import java.time.Duration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.http.client.HttpClient;
import reactor.netty.resources.ConnectionProvider;

@Configuration(proxyBeanMethods = false)
public class PartnerWebClientConfiguration {

    @Bean(destroyMethod = "dispose")
    ConnectionProvider partnerConnectionProvider() {
        return ConnectionProvider.builder("partner-api")
            .maxConnections(80)
            .pendingAcquireMaxCount(160)
            .pendingAcquireTimeout(Duration.ofSeconds(2))
            .maxIdleTime(Duration.ofSeconds(45))
            .maxLifeTime(Duration.ofMinutes(5))
            .evictInBackground(Duration.ofSeconds(15))
            .build();
    }

    @Bean("partnerWebClient")
    WebClient partnerWebClient(
            WebClient.Builder builder,
            ConnectionProvider partnerConnectionProvider) {
        HttpClient transport =
            HttpClient.create(partnerConnectionProvider)
                .responseTimeout(Duration.ofSeconds(4));

        return builder
            .clientConnector(new ReactorClientHttpConnector(transport))
            .baseUrl("https://api.partner.example")
            .build();
    }
}
```

`ConnectionProvider` is constructed **once** for the partner and disposed when the Spring context shuts down. Validate exact APIs against your Reactor Netty version and avoid abrupt shutdowns that sever requests needing graceful drain. When sharing global Reactor Netty resources, **never dispose global event loops** from one adapter while other `WebClient`s remain active.

### 7.2. Reactive composition builds a pipeline per call, not a new client

```java
import reactor.core.publisher.Mono;

public final class ReactiveOrderGateway {
    private final WebClient webClient;

    public ReactiveOrderGateway(WebClient webClient) {
        this.webClient = webClient;
    }

    public Mono<String> load(String orderId) {
        return webClient.get()
            .uri("/v1/orders/{id}", orderId)
            .retrieve()
            .bodyToMono(String.class);
    }
}
```

Returning **a new `Mono` per logical call** is completely normal—it describes the asynchronous operation, while `WebClient`, its connector, and its pool are reused. Never call `block()` on Reactor Netty event loops, and never spin up unbounded `subscribe()` loops lacking handles, cancellation, or in-flight limits.

### 7.3. `retryWhen` does not require a fresh Scheduler per attempt

```java
import java.time.Duration;
import reactor.util.retry.Retry;

Mono<String> result = webClient.get()
    .uri("/v1/orders/{id}", "order-42")
    .retrieve()
    .bodyToMono(String.class)
    .retryWhen(
        Retry.backoff(2, Duration.ofMillis(150))
            .maxBackoff(Duration.ofMillis(600))
            .jitter(0.5))
    .timeout(Duration.ofSeconds(2));
```

`Retry.backoff` uses Reactor's scheduling facilities per version/config; never allocate `Schedulers.newParallel("retry-...")` per request just to wait on backoff. When a custom scheduler is genuinely needed, construct it **once for the application lifetime** and dispose on shutdown. Remember that production `retryWhen` must filter status codes/exceptions and enforce budgets, idempotency, and deadlines rather than retrying every error.

## 8. ExecutorService: share it, yet keep it bounded

Moving from "new `newFixedThreadPool` per request" to "one shared `newFixedThreadPool`" is only step one; **it still is not load-safe**. `Executors.newFixedThreadPool(16)` uses an unbounded work queue by design, piling up tasks endlessly when downstreams slow. A shared pool with an unbounded queue still causes OOMs and multi-minute latency spikes.

### 8.1. Initialize a bounded executor once

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

ThreadPoolExecutor partnerBlockingExecutor =
    new ThreadPoolExecutor(
        16, 16,
        0L, TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<>(64),
        new ThreadPoolExecutor.AbortPolicy());
```

Meaning:

- At most **16** concurrent workers dedicated to this partner group's blocking workload.
- Up to **64** queued tasks; beyond that, `AbortPolicy` rejects via `RejectedExecutionException`.
- Bounded queue prevents unchecked memory growth.
- This **is not** an HTTP connection pool; transport may enforce separate `max connections` / `pending acquire` caps.
- Size workers and queues against real downstream latency/quotas rather than assuming 16/64 suits every workload.

### 8.2. Submitting from CompletableFuture

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.RejectedExecutionException;

CompletableFuture<String> result;
try {
    result = CompletableFuture.supplyAsync(
        () -> partnerRestClient.get()
            .uri("/v1/orders/{id}", "order-42")
            .retrieve()
            .body(String.class),
        partnerBlockingExecutor);
} catch (RejectedExecutionException ex) {
    result = CompletableFuture.failedFuture(ex);
}

result.whenComplete((value, error) -> {
    if (error != null) {
        recordFailure(error);
    } else {
        process(value);
    }
});
```

`partnerRestClient`, `recordFailure`, and `process` are application components. Keep callbacks free of slow/blocking work on uncontrolled completion threads; offload heavy post-processing onto managed executors with proper shutdown.

`CompletableFuture.supplyAsync` moves **blocking** execution onto a worker—it **does not turn `RestClient` into non-blocking transport**. When supporting thousands of concurrent requests, prefer `HttpClient.sendAsync` or `WebClient` with in-flight caps and backpressure.

### 8.3. Never treat ThreadPoolExecutor as an "unbounded holding pen"

```java
// ANTI-PATTERN inside high-traffic endpoints:
ExecutorService executor = Executors.newCachedThreadPool();
for (Request r : requests) {
    executor.submit(() -> blockingCall(r));
}
```

`newCachedThreadPool` expands worker threads aggressively when tasks block. Although it shrinks when idle, it imposes **no small fixed concurrency ceiling** like a bulkhead. Reserve it only for carefully bounded designs, never as a default for slow HTTP integrations.

### 8.4. `CallerRunsPolicy` can break SLAs

When the queue fills, `CallerRunsPolicy` executes the task on **the submitting thread**. If the caller is an HTTP event loop or fast servlet handler thread, pushing a blocking downstream call onto it can stall the entire server. Never pick `CallerRunsPolicy` just to dodge exceptions; implement explicit load shedding instead.

## 9. ScheduledExecutorService: schedule once, never multiply jobs

Schedulers fit periodic polling, controlled token refreshes, cache cleanup, or module maintenance. **They are not HTTP clients and never replace request timeouts.**

### 9.1. One scheduler and one recurring task

```java
import java.util.concurrent.Executors;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

public final class PartnerPollingJob implements AutoCloseable {
    private final ScheduledExecutorService scheduler =
        Executors.newSingleThreadScheduledExecutor();
    private final AtomicBoolean started = new AtomicBoolean();
    private final PartnerOrderGateway gateway;
    private ScheduledFuture<?> periodicTask;

    public PartnerPollingJob(PartnerOrderGateway gateway) {
        this.gateway = gateway;
    }

    public void start() {
        if (!started.compareAndSet(false, true)) {
            return; // Calling start() again will not register a second schedule.
        }
        periodicTask = scheduler.scheduleWithFixedDelay(
            this::safePollOnce,
            0, 30, TimeUnit.SECONDS);
    }

    private void safePollOnce() {
        try {
            // Application-defined bounded polling:
            // avoid firing unbounded futures fire-and-forget.
            enqueueBoundedPollingWork(gateway);
        } catch (RuntimeException ex) {
            recordPollingFailure(ex);
        }
    }

    @Override
    public void close() {
        if (periodicTask != null) {
            periodicTask.cancel(false);
        }
        scheduler.shutdown();
        try {
            if (!scheduler.awaitTermination(5, TimeUnit.SECONDS)) {
                scheduler.shutdownNow();
            }
        } catch (InterruptedException ex) {
            scheduler.shutdownNow();
            Thread.currentThread().interrupt();
        }
    }
}
```

`enqueueBoundedPollingWork` and `recordPollingFailure` are application methods to implement (this is a structural skeleton, not standalone compilable until those two methods exist). `PartnerOrderGateway` from Section 4 reuses the shared client. In framework-managed apps, prefer **injecting a shared scheduler/service** over letting each `PartnerPollingJob` instantiate its own scheduler if multiple job instances can exist. Here the instance is the **sole owner** of its scheduler and manages full shutdown.

### 9.2. Fixed rate vs. fixed delay?

| API | Next execution schedule | When a run takes too long |
| --- | --- | --- |
| `scheduleAtFixedRate` | Ideal grid `t0, t0+p, t0+2p...` | Delayed runs fire back-to-back once free; **for the same recurring task**, executions do not overlap |
| `scheduleWithFixedDelay` | Waits **delay** after prior run finishes | Steady rest gap after work completes; suits polling without strict clock alignment |
| `schedule(...)` | Runs once after delay | Must explicitly reschedule under control to repeat |

**Subtle detail:** a single `ScheduledFuture` created by `scheduleAtFixedRate` **never runs two copies of itself concurrently** per `ScheduledThreadPoolExecutor` contract, yet it can "catch up" with zero-gap back-to-back runs. **Different scheduled tasks** can run concurrently on multi-threaded pools.

For HTTP polling, `scheduleWithFixedDelay` generally avoids catch-up bursts. However, if the job body merely calls `sendAsync(...)` and returns immediately, the scheduler thinks the task finished while the HTTP request is still in flight; fixed delay **does not cap in-flight async HTTP calls**. Add tracking/bulkheads or await completion within a controlled timeout.

### 9.3. Unhandled exceptions can silence recurring schedules

Per `ScheduledExecutorService` contract, if a recurring execution throws an uncaught exception, subsequent runs are **suppressed**. Wrap `safePollOnce` with scoped error handling and metrics/alerts—without swallowing `InterruptedException` or hiding fatal JVM errors.

### 9.4. Spring @Scheduled needs no inner scheduler

```java
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component
public final class StockRefreshTask {
    private final StockRefreshService refreshService;

    public StockRefreshTask(StockRefreshService refreshService) {
        this.refreshService = refreshService;
    }

    @Scheduled(fixedDelayString = "30000")
    public void refresh() {
        refreshService.refreshWithBoundedConcurrency();
    }
}
```

`StockRefreshService` is an application service with an illustrative method. Enable Spring scheduling (e.g., `@EnableScheduling`), enforce concurrency/timeouts inside the service, and monitor job duration and failures. Never instantiate `new ScheduledThreadPoolExecutor(...)` inside `refresh()`: Spring already manages the trigger schedule.

Across multiple replicas/pods, **each pod** can execute `@Scheduled`. When cluster-wide single-instance execution is required, add distributed locks, leader election, queues, or a centralized scheduler; a Spring singleton bean **is not a cluster singleton**.

## 10. Async polling pitfall: a single schedule can still overlap HTTP requests

Suppose a scheduler triggers every 500 ms:

```java
// ANTI-PATTERN without an in-flight bound.
void pollOnce() {
    gateway.getOrder("snapshot-42")
        .thenAccept(this::updateLocalCache);
}
```

`getOrder` returns a `CompletableFuture` as soon as the HTTP call starts; `pollOnce` exits before the network responds. If the partner takes 5 seconds, **10 overlapping requests** pile up even though the Java scheduler method itself never overlapped.

**A single schedule is not enough**: explicitly decide whether concurrent overlapping polls are allowed. For status polling, usually **skip ticks while the previous poll is still in flight** or queue at most one pending check.

### 10.1. Shared gate preventing overlapping async polls

```java
import java.util.Objects;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicLong;
import java.util.function.Supplier;

public final class AsyncPollingGate {
    private final Supplier<CompletableFuture<?>> operation;
    private final AtomicBoolean inFlight = new AtomicBoolean();
    private final AtomicLong skippedTicks = new AtomicLong();

    public AsyncPollingGate(Supplier<CompletableFuture<?>> operation) {
        this.operation = Objects.requireNonNull(operation);
    }

    public void trigger() {
        if (!inFlight.compareAndSet(false, true)) {
            skippedTicks.incrementAndGet();
            return;
        }

        try {
            CompletableFuture<?> future =
                Objects.requireNonNull(operation.get());
            future.whenComplete((value, error) -> {
                try {
                    if (error != null) {
                        recordPollingFailure(error);
                    }
                } finally {
                    inFlight.set(false);
                }
            });
        } catch (RuntimeException error) {
            inFlight.set(false);
            throw error;
        }
    }

    public boolean isInFlight() {
        return inFlight.get();
    }

    public long skippedTicks() {
        return skippedTicks.get();
    }

    private void recordPollingFailure(Throwable error) {
        // Production: redacted, non-blocking logging/metrics.
        // Never log raw URLs, tokens, cookies, or response bodies.
    }
}
```

Here `operation` can invoke `gateway.getOrder("snapshot-42")`. `trigger()` is called by a scheduler or `@Scheduled`, **creating zero threads, schedulers, or HTTP clients**. While a network future stays pending, new ticks increment `skippedTicks` and return without spawning extra requests.

Limitations to understand:

- A **never-completing** future leaves `inFlight=true` forever. Enforce HTTP timeouts, end-to-end deadlines, and shutdown cancellation.
- `CompletableFuture.orTimeout` completes the future wrapper without guaranteeing the transport closed; releasing the gate purely on wrapper timeout lets an old call keep holding sockets. For strict **physical network** bounds, tie gates to original transport handles and cleanup.
- `AsyncPollingGate` prevents overlap within **one instance**. Multi-pod deployments have independent gates; cluster-wide single execution needs distributed coordination.
- If `recordPollingFailure` throws, `finally` still resets the flag while the callback completes exceptionally. Keep production observers non-blocking and defensive so they never mask original errors.
- Use one gate per **polling target**; never share one global boolean across unrelated partners with independent quotas/lifecycles.

### 10.2. Why not create a Timer inside every failure callback?

```java
// ANTI-PATTERN: every failure leaks a new timer/scheduler.
void retryLater() {
    Executors.newSingleThreadScheduledExecutor()
        .schedule(this::pollOnce, 1, TimeUnit.SECONDS);
}
```

Every error spawns an unowned scheduler that never shuts down—10,000 failures create 10,000 schedulers. Always schedule retries onto a **pre-existing, managed shared scheduler**, or use standard HTTP/reactive backoff facilities. Retain handles to scheduled retries so cancelling the operation stops pending retries cleanly.

## 11. Schedulers for delay/backoff: share one and retain cancellation handles

Never call `Thread.sleep(...)` on an event-loop thread to wait for retries, and never allocate a fresh `ScheduledExecutorService` per attempt. One shared scheduler serves many lightweight delayed tasks cleanly under bounded concurrency.

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.TimeUnit;

public final class SharedDelay {
    private final ScheduledExecutorService scheduler;

    public SharedDelay(ScheduledExecutorService scheduler) {
        this.scheduler = scheduler;
    }

    public ScheduledFuture<?> schedule(
            Runnable action, long delayMillis) {
        if (delayMillis < 0) {
            throw new IllegalArgumentException("Negative delay");
        }
        return scheduler.schedule(
            action, delayMillis, TimeUnit.MILLISECONDS);
    }
}
```

Usage:

```java
ScheduledFuture<?> retryTask =
    sharedDelay.schedule(
        () -> startPermittedRetry(),
        250);

// When the logical operation cancels before retry starts:
retryTask.cancel(false);
```

`sharedDelay` and `startPermittedRetry` are application components. `ScheduledFuture.cancel(false)` prevents **unstarted scheduled actions** from running; it does not abort an already-dispatched HTTP call. Before dispatching inside the scheduled callback, **re-verify** cancellation, deadline, retry budget, `Retry-After`, concurrency permits, and idempotency. Never schedule retries unconditionally for every HTTP error.

### 11.1. Reactor already provides delay mechanisms

In `WebClient`, `Retry.backoff(...)`, `Mono.delay(...)`, and Reactor operators handle delays using library schedulers. Never create `Schedulers.newBoundedElastic(...)` or `Schedulers.newParallel(...)` per HTTP method invocation just for backoff.

When a dedicated blocking scheduler is genuinely needed, inject a singleton-owned bean, share it, and dispose once on shutdown. Never call `dispose()` on shared global `Schedulers.boundedElastic()` as if one HTTP request owned it.

### 11.2. No scheduler replaces an overall deadline

A retry timer scheduled 5 seconds out when the caller has only 2 seconds remaining must be cancelled or skipped upon firing. A scheduler is merely a timer; **it never decides whether an operation is still worth running or safe to retry**. Use jittered backoff and bounded attempts/budgets to prevent synchronized retry bursts.

## 12. Resource lifecycles in Spring Boot: the owner closes, consumers never do

Spring Boot DI separates **configuration lifetime** from **request lifetime**. Singleton beans scoped to the `ApplicationContext` own executors, schedulers, and connection providers. Controllers and services inject those beans without creating new infrastructure.

### 12.1. Declaring executors and schedulers as beans

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.Executors;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class PartnerExecutionConfiguration {

    @Bean(name = "partnerBlockingExecutor", destroyMethod = "shutdown")
    ThreadPoolExecutor partnerBlockingExecutor() {
        return new ThreadPoolExecutor(
            16, 16, 0, TimeUnit.MILLISECONDS,
            new ArrayBlockingQueue<>(64),
            new ThreadPoolExecutor.AbortPolicy());
    }

    @Bean(name = "partnerScheduler", destroyMethod = "shutdown")
    ScheduledExecutorService partnerScheduler() {
        return Executors.newScheduledThreadPool(2);
    }
}
```

This is a **basic configuration pattern** without full graceful-drain awaiting. Spring invokes `shutdown()` via `destroyMethod`; to await in-flight tasks and cancel active HTTP calls cleanly, add a lifecycle coordinator or configure `ThreadPoolTaskExecutor` / `ThreadPoolTaskScheduler` per your Spring version and shutdown policy.

**Never** let a service call `partnerScheduler.shutdown()` after handling a request, since other consumers share that bean. The `ApplicationContext`/lifecycle coordinator owns shutdown; consumers cancel only **their own scheduled tasks**.

### 12.2. Distinguishing singleton beans from cluster singletons

| Scope | Meaning | Misconception risk |
| --- | --- | --- |
| Singleton bean in one Spring `ApplicationContext` | One instance per context and bean name | Not one instance across the cluster |
| One HTTP client per partner | Shared URL/TLS/proxy/auth setup for that partner | Never share with partners using different trust/credentials |
| HTTP request | Per-call headers/body/correlation/idempotency | Never store this mutable state inside a singleton |
| Per-replica scheduled job | One `ScheduledFuture` per process | Every other pod still runs the same schedule |
| Distributed job ownership | Single active cluster owner via lock/leader/queue | Needs leases/fencing and crash recovery |

When multiple modules share a transport pool, define clearly **who owns `close`/`dispose`**, who sets limits, and who controls timeouts/TLS. One module calling `shutdownNow()` on a shared executor while another still runs causes a self-inflicted outage.

### 12.3. Never mutate shared builders concurrently

`RestClient.Builder`, `WebClient.Builder`, and `OkHttpClient.Builder` are configuration objects, not necessarily thread-safe under concurrent mutation. Build immutable/configured clients **at startup** and invoke calls concurrently; never reuse a shared mutable builder inside request handlers to swap `baseUrl`, `Authorization`, or timeouts per user.

Specifically:

- Never set **user A's** token into a mutable global `defaultHeader("Authorization", ...)` and overwrite it with user B's token concurrently.
- Never apply user-controlled URI hosts onto a shared credential-bearing client (risking SSRF and token/cookie leakage).
- For token refresh, use a thread-safe, tenant/account-scoped token provider/interceptor/filter instead of rebuilding clients whenever tokens rotate.

## 13. When do you genuinely need multiple HTTP clients or executors?

"Do not create inside every loop" **is not** "everything must share one global client". Separate resources are warranted when boundaries differ:

| Requirement | Justified separation scope |
| --- | --- |
| Partners A and B require different TLS truststores / mTLS certs | Separate configured HTTP transports/clients |
| One partner requires a dedicated HTTP proxy | Separate client / request factory |
| Low quota for Payments, high quota for Catalog | Separate pools, concurrency gates, and rate limiters per partner |
| Slow batch jobs alongside low-latency online APIs | Separate executors and bulkheads |
| Slow maintenance jobs must not block token refresh | Independent schedulers per workload ownership |
| Strict tenant or user session isolation | Per-request credentials or lifecycle-managed clients per isolation boundary |
| Resources scoped to a **single finite, one-off** batch run | Create one client/pool for the batch and close cleanly afterward |

The key rule: **instance counts scale with finite configuration/ownership boundaries**, never linearly with requests, ticks, or loop iterations.

### 13.1. Criteria for shared vs. dedicated pools

Share a pool when:

- Partners share identical TLS/proxy/transport policies with strict credential isolation.
- Quotas and traffic profiles align without one downstream chronically overloading.
- Ownership is clear and tied to `ApplicationContext` shutdown.

Dedicate a pool when:

- One partner must never consume another partner's connection quota.
- Trust/security boundaries differ.
- Dedicated metrics, timeouts, and pool caps are needed to meet SLAs.

**Dedicated pools never justify per-request instantiation.** Each dedicated pool is still created once at configuration time and monitored.

## 14. Timeouts and cancellation: stopping the logical request is not enough to clean up all resources

An HTTP call traverses multiple phases:

```mermaid
flowchart LR
    A["Caller"] --> Q["Executor / queue"]
    Q --> P["Acquire pool connection"]
    P --> C["DNS + TCP/TLS connect"]
    C --> S["Send request + wait response"]
    S --> B["Consume/decode body"]
    B --> R["Release response/connection"]
    X["Timeout / cancel"] -. "best effort" .-> Q
    X -. "HTTP cancellation<br/>if adapter supports" .-> C
    X -. "cleanup body / handler" .-> R
```

**Never rely on one timeout for everything:**

| Duration | Protects | Impact on ownership |
| --- | --- | --- |
| Executor queue timeout | Avoids unbounded task-slot waits | Does not abort already-running tasks without cancel |
| Connection acquire timeout | Avoids unbounded pool-slot waits | Shared pool stays healthy for later calls |
| Connect timeout | Caps slow TCP/TLS handshakes | Does not tear down the whole pool/client |
| Response/read timeout | Caps stalled server/body reads | Response/stream must still clean up |
| Overall deadline | Useful lifetime of the **logical operation** including retries/backoff | Stops new attempts; cancels via handles if available |

`Future.get(timeout)` bounds only how long **the caller waits**, not sockets or workers. `CompletableFuture.cancel(true)` does not guarantee interrupting blocking suppliers. `OkHttp Call.cancel()`, WebClient subscription cancellation, and transport exchange cancellation are distinct mechanisms with different guarantees and limits.

### 14.1. Close responses, never the shared client

With OkHttp, use `try (Response response = ...)`. With Apache HC5 or raw streams, consume/close entities and streams per API. With WebClient, use `bodyToMono`/`exchangeToMono` per contract and ensure low-level `DataBuffer`s are released.

No connection pool survives **leaving response bodies open**: leased connections never return to the pool, spiking pending acquisitions. This leak frequently accompanies per-loop client creation, compounding load incidents.

### 14.2. Cancelling a POST is not a rollback

If a payment POST reached the server and committed, a client timeout followed by cancelling the future/socket **never proves the server did not commit**. Never retry with a new key simply because the worker stopped. Use server-enforced idempotency keys or reconciliation APIs, keeping the same key across **one business intent**.

Reusing an HTTP client does not make POSTs idempotent—it merely manages connections properly. Retry policies must consider HTTP method, body replayability, status, overall deadline, quotas, and business contracts together.

## 15. Shutdown order: stop admitting new work before tearing down infrastructure

On application shutdown:

1. **Stop accepting new logical requests** from ingress/schedulers (or fail readiness probes).
2. **Cancel recurring scheduled tasks** so no new HTTP calls spawn.
3. **Stop submitting work** to executors and drain within a deadline.
4. **Await in-flight HTTP calls** long enough for orderly cleanup; cancel owned calls/subscriptions where needed.
5. **Close module-owned HTTP transports/connection pools** without closing resources used by other modules.
6. **Shut down module-owned executors, schedulers, and event loops**, checking for any lingering workers.

```mermaid
flowchart TD
    A["SIGTERM / ApplicationContext shutdown"] --> B["Stop ingress + new schedules"]
    B --> C["Cancel ScheduledFuture / stop enqueue"]
    C --> D["Drain in-flight calls within deadline"]
    D --> E{"Deadline left?"}
    E -->|Yes| F["Close responses + complete tasks"]
    E -->|No| G["Cancel owned calls / interrupt workers"]
    F --> H["Close owned HTTP client/pool"]
    G --> H
    H --> I["Shutdown owned executor/scheduler/resources"]
```

### 15.1. Graceful executor shutdown helper example

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.TimeUnit;

public static void shutdownOwnedExecutor(
        ExecutorService executor) {
    executor.shutdown(); // Reject new tasks.
    try {
        if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
            executor.shutdownNow(); // Best-effort interrupt.
            if (!executor.awaitTermination(2, TimeUnit.SECONDS)) {
                reportWorkersStillRunning();
            }
        }
    } catch (InterruptedException ex) {
        executor.shutdownNow();
        Thread.currentThread().interrupt();
    }
}
```

`reportWorkersStillRunning()` is an application monitoring hook; place this helper in a suitable lifecycle class. `shutdownNow()` only **attempts to interrupt** workers and cannot unblock all blocking I/O immediately—transports still need finite timeouts and cancellation handles. Never shut down an executor owned by Spring or another subsystem simply because one service bean finished.

### 15.2. Kubernetes and containers

Under finite container termination grace periods, the entire drain-and-shutdown sequence must **fit inside that window** with margin for in-flight I/O. Never configure operation timeouts longer than the grace period expecting clean drainage. During scale-down, multiple pods stopping together can trigger retry/connection spikes on remaining pods—coordinate readiness probes, load balancing, and retry policies.

## 16. Observability: catching in-loop creation before an outage

Track resource metrics **over time and per partner**, not just as point-in-time snapshots:

| Signal | Interpretation | Anomaly indicator |
| --- | --- | --- |
| JVM live / daemon threads | Threads alive per executor group | Climbs with request/tick count while traffic stays flat |
| Executor active / queued / rejected | Worker pressure and backlog | Queue grows steadily, rejections rise |
| Registered scheduled tasks | Recurring schedules and owners | Total schedules grow after each job cycle |
| HTTP clients / pools created | Infrastructure objects instantiated | Scales with logical requests instead of config |
| Pool leased / available / pending | Busy, idle, and waiting connections | Pending rises while leased hits max |
| New TCP/TLS connections/s | New connection setup cost | Handshakes spike after a client-creation refactor |
| Open file descriptors / sockets | OS resource consumption | Long-term climb failing to return to baseline |
| HTTP attempt rate | Traffic hitting partner | Rises from duplicate polling or retries |
| Cancellations/timeouts & in-flight | Are expired tasks still running? | Old in-flight calls fail to drop after cancel |
| GC allocation rate / heap | Object, queue, and callback churn | Rising churn and retained futures |

Libraries **do not automatically emit "created" counters** for every object. Instrument factories/bean creation explicitly or inspect with profilers/tracing—never assume `pool_created=1` without measuring.

### 16.1. Useful structured log fields

```text
partner=orders-api
operation=poll-orders
route=/v1/orders/{id}
job_instance=orders-poll-v1
http_client_scope=application
schedule_registered=true
inflight_calls=12
pool_pending=2
executor_active=8
executor_queued=10
retry_attempt=1
http_status=absent
trace_id=<trace-id>
```

This is an **illustrative format**, not guaranteed OpenTelemetry/Micrometer field names. `http_status=absent` applies only when **no HTTP response arrived**; if `429` or `503` was received, preserve the real status instead of labeling it a connection error. Never put raw order IDs, user IDs, URL queries, tokens, or cookies into metric labels; use controlled route templates and partner names.

### 16.2. Comparing two incident graphs

**Scenario A: continuously creating new clients.**

Threads, FDs, and handshakes climb with iteration counts. Fragmented per-client pools obscure metrics while idle clients sit unused. Search for `new HttpClient`, `new OkHttpClient`, `WebClient.Builder`, and pool factories inside loops, callbacks, filters, or retry handlers.

**Scenario B: one shared client with unbounded fan-out.**

Client count stays flat while pool leased/pending, executor queues, and in-flight requests spike when upstream slows. Add bulkheads, rate limits, and deadlines—fixing client lifecycle alone won't solve it.

Both bugs can coexist; fixing client lifecycles is necessary yet **not sufficient** for load stability.

## 17. Testing: prove resources are created once and verify real HTTP calls

Mocking a `fetch()` method never catches pool or executor creation inside loops. Combine:

1. **Deterministic unit tests** for factory/owner counts, single schedule registration, and admission control.
2. **HTTP stub integration tests** with real clients verifying calls and request counts.
3. **Load and fault-injection tests** measuring threads, connections, queues, and cleanup after timeouts/resets.

### 17.1. JUnit 5 + MockWebServer: multiple calls through one Gateway instance

Test using JDK `HttpClient`, `PartnerOrderGateway` from Section 4, and OkHttp `MockWebServer`:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import java.net.URI;
import java.net.http.HttpClient;
import java.util.concurrent.TimeUnit;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.Test;

class SharedHttpClientTest {
    @Test
    void reusesGatewayAndClientAcrossMultipleCalls() throws Exception {
        MockWebServer server = new MockWebServer();
        for (int i = 0; i < 5; i++) {
            server.enqueue(new MockResponse()
                .setResponseCode(200)
                .setBody("{\"ok\":true}"));
        }
        server.start();

        try {
            HttpClient client = HttpClient.newHttpClient();
            URI baseUri = server.url("/").uri();
            PartnerOrderGateway gateway =
                new PartnerOrderGateway(client, baseUri);

            for (int i = 0; i < 5; i++) {
                String body = gateway.getOrder("order-" + i)
                    .get(3, TimeUnit.SECONDS);
                assertEquals("{\"ok\":true}", body);
            }

            assertEquals(5, server.getRequestCount());
        } finally {
            server.shutdown();
        }
    }
}
```

This verifies **code wiring reuses one client/gateway across the loop** and the server receives 5 real HTTP requests. It **does not prove all 5 reused one TCP socket**; keep-alive, HTTP/2, server policies, and transport decide socket reuse. To verify wire-level connection reuse, attach event listeners, network traces, or server connection metrics.

### 17.2. Deterministic unit test: scheduler registers job only once

Test single-registration **without waiting 30 seconds** by using a long initial delay and inspecting the scheduler queue directly:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.ScheduledThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;
import org.junit.jupiter.api.Test;

class ScheduleOnceTest {
    @Test
    void repeatedStartDoesNotRegisterMoreTasks() {
        ScheduledThreadPoolExecutor scheduler =
            new ScheduledThreadPoolExecutor(1);
        AtomicBoolean started = new AtomicBoolean(false);

        try {
            Runnable registerOnce = () -> {
                if (started.compareAndSet(false, true)) {
                    scheduler.scheduleWithFixedDelay(
                        () -> {}, 1, 1, TimeUnit.HOURS);
                }
            };

            registerOnce.run();
            registerOnce.run();
            registerOnce.run();

            assertEquals(1, scheduler.getQueue().size());
        } finally {
            scheduler.shutdownNow();
        }
    }
}
```

This tests the **single-registration pattern**, rather than `PartnerPollingJob` from Section 9 directly. In production classes, inject the scheduler or extract registration to count `scheduleWithFixedDelay` calls via a fake/mock. When cancelling `ScheduledFuture`s, configure queue removal if needed (e.g., `setRemoveOnCancelPolicy(true)` on `ScheduledThreadPoolExecutor`).

### 17.3. Unit test: gate skips ticks while HTTP future is still pending

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;

class AsyncPollingGateTest {
    @Test
    void skipsTicksUntilPreviousFutureCompletes() {
        CompletableFuture<Void> first = new CompletableFuture<>();
        AtomicInteger startedCalls = new AtomicInteger();

        AsyncPollingGate gate = new AsyncPollingGate(() -> {
            startedCalls.incrementAndGet();
            return first;
        });

        gate.trigger();
        gate.trigger();
        gate.trigger();
        assertEquals(1, startedCalls.get());
        assertEquals(2, gate.skippedTicks());
        assertTrue(gate.isInFlight());

        first.complete(null);
        assertFalse(gate.isInFlight());

        gate.trigger();
        assertEquals(2, startedCalls.get());
    }
}
```

Zero `Thread.sleep` calls or scheduling races are needed; state transitions deterministically via `complete(...)`. When integrating real HTTP, add timeout/cancellation tests verifying whether underlying sockets stay open after wrapper completion.

### 17.4. Unit test: bounded executor rejects when full

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;

class BoundedExecutorTest {
    @Test
    void rejectsThirdTaskWhenWorkerAndQueueAreFull()
            throws Exception {
        ThreadPoolExecutor executor = new ThreadPoolExecutor(
            1, 1, 0, TimeUnit.MILLISECONDS,
            new ArrayBlockingQueue<>(1),
            new ThreadPoolExecutor.AbortPolicy());
        CountDownLatch running = new CountDownLatch(1);
        CountDownLatch release = new CountDownLatch(1);

        try {
            executor.execute(() -> {
                running.countDown();
                try {
                    release.await();
                } catch (InterruptedException ex) {
                    Thread.currentThread().interrupt();
                }
            });

            assertTrue(running.await(2, TimeUnit.SECONDS));
            executor.execute(() -> {}); // Second task fills queue.

            assertThrows(
                RejectedExecutionException.class,
                () -> executor.execute(() -> {}));
            assertEquals(1, executor.getQueue().size());
        } finally {
            release.countDown();
            executor.shutdownNow();
        }
    }
}
```

This confirms the pool rejects excess backlog cleanly. In production HTTP adapters, map `RejectedExecutionException` to **local overload/admission rejection**, never faking an upstream HTTP `503`.

### 17.5. Additional test matrix

| Scenario | What to verify |
| --- | --- |
| 1,000 iterations, 1 shared client | Client/pool instance counts do not grow with call count |
| 100 parallel calls | Concurrency/pool pending stays within configured limits |
| Scheduler `start()` called 10 times | Only one recurring job is registered |
| Polling tick faster than HTTP latency | Gate/bulkhead prevents overlap or bounds queueing |
| Periodic task throws exception | Schedule resilience and error alerts fire properly |
| Executor queue full | Rejections/throttling occur; no secondary unbounded pools spawned |
| Idle connection dropped | Client opens a fresh connection instead of rebuilding entire client |
| HTTP `429`/`503` | Preserves real status; honors `Retry-After` and deadlines |
| Connect/read timeout | Worker/future terminates or cancels cleanly via transport |
| Unclosed response body | Catches leased connection leaks / pool exhaustion |
| Future cancelled mid-HTTP | No fresh retries launched; real network cleanup measured |
| Shutdown mid-batch | Stops new schedules, drains/cancels owned calls, closes pools by owner |
| Multiple Spring `ApplicationContext`s in tests | No cross-context singleton or shared-resource collisions |
| Multi-pod `@Scheduled` | No duplicate business work when cluster-wide single owner required |
| TLS/mTLS and redirects | Shared client never leaks credentials to wrong origin |
| Token refresh + multiple tenants | No `Authorization`/Cookie leakage across requests |
| HTTP/2 multiplexing | Measures streams/concurrency rather than inferring from TCP sockets |
| Fallbacks + retries + polling | Attempts stay within budget |

## 18. Incident runbook: rising thread counts and outbound calls

**Scenario:** after deploy, the app gains 50 live threads every 5 minutes, outbound HTTP connections climb, p99 degrades, and the partner reports quota exhaustion.

1. **Trace request paths:** check for polling jobs, consumers, or endpoints running on a 5-minute cycle. Count logical executions vs. network attempts.
2. **Inspect thread dumps / profiles:** group thread names, stack traces, and owners; spot growing `ScheduledThreadPoolExecutor`, `ThreadPoolExecutor`, OkHttp dispatchers, or Reactor Netty resources.
3. **Audit resource creation sites:** look for `HttpClient.newBuilder().build()`, `new OkHttpClient.Builder().build()`, `Executors.new...`, or `ConnectionProvider.builder(...)` inside loops, callbacks, filters, or retry handlers.
4. **Verify cleanup:** confirm executors, schedulers, and clients have explicit owners and destroy hooks, and check for unclosed responses/streams.
5. **Measure backlogs:** check pool leased/pending, executor active/queued, in-flight futures, and acquire durations to separate leaks from load saturation.
6. **Shed load safely:** cap job concurrency and retries per policy instead of creating more clients.
7. **Refactor ownership:** move clients, pools, executors, and schedulers into startup-once configuration injected into jobs, adding overlap gates.
8. **Add timeouts/deadlines and cancel handles:** prevent stalled futures from pinning resources indefinitely.
9. **Run HTTP stub + load tests:** verify single instance counts, request totals, connection reuse, CPU/TLS handshakes, shutdown, and fault recovery.
10. **Roll out with observability:** compare p95/p99, live threads, sockets, GC allocation, pool pending, rejected tasks, and attempt rates, keeping rollback ready.

**Never blindly raise max threads and connections.** If the root cause is spawning a new scheduler each tick, raising limits only postpones the crash. If the root cause is a slow downstream or saturated pool, fixing client lifecycle alone is not enough—add bulkheads, timeouts, rate limits, and retry policies.

## 19. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| `Executors.newFixedThreadPool(...)` per HTTP call | Thread/queue leaks, broken shutdown | One owner-managed bounded executor |
| `Executors.newSingleThreadScheduledExecutor()` per retry | Accumulating timers and threads | Shared scheduler with task handle |
| `@Scheduled` method creating another recurring scheduler | Unstoppable duplicate jobs | Let Spring schedule once |
| Assuming `scheduleAtFixedRate` prevents overlapping async HTTP | Fire-and-forget callback returns before I/O | Gate/bulkhead tied to future completion |
| Singleton scheduler with unbounded queues | Backlog grows when downstream stalls | Admission control and deadlines |
| Uncapped `newCachedThreadPool` for blocking HTTP | Thread explosion | Bounded `ThreadPoolExecutor` |
| `CallerRunsPolicy` on server event loops | Blocks event loop | Explicit rejection/load shedding |
| `new HttpClient` / `new OkHttpClient` per iteration | Lost reuse, pool/handshake churn | Shared client per config |
| Creating `ConnectionProvider` per `WebClient` call | Pool/event-loop resource churn | Lifecycle-managed provider bean |
| Closing shared pool after one request | Breaks concurrent calls | Consumers close only their own response/Call |
| Failing to close `Response`/body streams | Pool exhaustion, memory/socket leaks | `try-with-resources` or API release |
| Global client holding mutable user token/header | Cross-thread/cross-tenant leaks | Per-call headers, scoped token provider |
| Letting threads mutate a shared builder | Wrong base URLs or credentials | Build client once as immutable config |
| Rebuilding client on every token refresh | Connection churn | Refresh via token provider, keep client |
| `Future.orTimeout` without cancelling transport | Late I/O keeps occupying pool | Transport timeouts + cancel handles and cleanup |
| Retrying every `5xx` across multiple layers | Amplifies outbound load | Single retry owner, budget/deadline |
| Pod-local singleton scheduler expected to run cluster-once | Duplicate business work across pods | Distributed lock / leader election / queue |
| Sizing pools from `connectionCount` without HTTP/2 streams | Misconfigured pool caps | Measure in-flight, streams, and queues per transport |
| Unit tests mocking only `fetch()` | Misses in-loop resource allocation | Instrument factories, HTTP stubs, and load tests |

## 20. Case exercises

**Scenario A.** A `for` loop processes 2,000 items, calling `Executors.newSingleThreadExecutor()`, submitting a GET, and never shutting down. Does this only raise CPU?

**Answer:** No. Executors, threads, and queues scale with item count, exhausting OS/JVM resources, blocking clean shutdown, and leaving concurrent requests unbounded. Use a shared bounded executor—or better, a concurrency-bounded async HTTP API.

**Scenario B.** A team switched to one `ScheduledExecutorService`, yet firing `sendAsync` every 100 ms when responses take 2 seconds still causes overlapping requests. Why?

**Answer:** The scheduled task returns immediately after launching the async call rather than waiting for completion. One scheduler does not cap in-flight network operations. Add a completion-tracked gate, permit, or bounded queue.

**Scenario C.** Does OkHttp `ConnectionPool(10, 45, SECONDS)` cap active running calls at 10?

**Answer:** No. `10` caps retained **idle connections**, not active synchronous or asynchronous calls. Control concurrency via Dispatcher / application limiters, accounting for HTTP/2 multiplexing.

**Scenario D.** Spring's `RestClient.Builder` is injected, and code calls `builder.baseUrl(urlFromUser).build()` per incoming request. Name two bugs.

**Answer:** Multiple threads can race mutating the shared builder; creating new clients churns resources and introduces SSRF and credential-leak risks when base URLs come from untrusted input. Build clients per partner at startup and pass validated/encoded per-call URIs and headers.

**Scenario E.** An `@Scheduled` job runs on 6 pods. Each pod registers only one recurring schedule, yet the partner receives 6 identical requests per tick. Is this the in-loop scheduler bug?

**Answer:** Not necessarily. Each pod has its own JVM singleton, so six pods run six schedules without distributed coordination. If only one cluster-wide execution is permitted, add distributed locking, leader election, queues, or a centralized scheduler.

**Scenario F.** `Future.get(2, SECONDS)` times out, code calls `future.cancel(true)` and shuts down the executor. Does that prove the partner never processed the POST?

**Answer:** No. Future timeouts/cancellations prove neither transport termination nor lack of server commit. Pair HTTP client timeouts/cancel handles with idempotency keys and reconciliation for side-effecting POSTs.

**Scenario G.** After refactoring, client instances dropped from 1,000 to 1, yet `pool_pending` and p99 remain high under load. Should you create 10 clients to eliminate pending waits?

**Answer:** Not hastily. Inspect pool limits, downstream latency/quotas, response body lifecycles, retries, and concurrency. Adding clients multiplies pool limits and risks overloading the upstream. Consider bounding concurrency, batching, rate limiting, and adding isolated pools only where isolation is truly required.

**Scenario H.** Each customer has a distinct token—should you build a separate `OkHttpClient` per request to attach the token?

**Answer:** Not by default. Pass `Authorization` headers per request or use a thread-safe, properly isolated authenticator/token provider; never store user tokens in mutable global default headers. Create separate clients only when security/transport boundaries genuinely require them with managed lifecycles.

**Scenario I.** A recurring task throws an exception on its third run and stops executing afterward. What happened?

**Answer:** Per the `ScheduledExecutorService` contract, an uncaught exception in a recurring execution suppresses all future runs. Wrap executions in controlled error handling with logs, metrics, and alerts without swallowing interruption/shutdown signals.

## 21. Production implementation checklist

### Ownership and lifetime

- [ ] Every HTTP client, connection pool, executor, scheduler, and Reactor resource has **one clear owner**.
- [ ] None of these long-lived resources are created inside `for`/`while` loops, request handlers, callbacks, interceptors, retry handlers, or `@Scheduled` ticks.
- [ ] Requests, headers, futures, retry keys, and responses are scoped per operation; none sit in global mutable fields.
- [ ] Partners with distinct truststores, proxies, credentials, or pool quotas live in separate isolation boundaries.
- [ ] No shared resource receives `shutdown()`, `dispose()`, or `evictAll()` after individual HTTP calls.
- [ ] Shutdown APIs verified against exact Java, Spring, OkHttp, Reactor, and HC5 versions.

### Concurrency and timeouts

- [ ] Bounded executors cap workers and queues with explicit rejection/admission policies.
- [ ] Scheduled jobs register once per owner, keeping `ScheduledFuture` handles for cancellation.
- [ ] Async polling uses gates, bulkheads, or bounded queues so slow partners never cause request overlaps.
- [ ] Event loops never block on `join()`, `get()`, or `Thread.sleep()`.
- [ ] Connection/pool acquire timeouts, connect/read timeouts, overall deadlines, cancellation, and cleanup are all configured.
- [ ] Retries have a single owner, bounded attempts, retry budgets, jitter, and `Retry-After` compliance.
- [ ] Side-effecting POST/PATCH calls never retry blindly after timeouts; idempotency and reconciliation are enforced.
- [ ] Shutdown sequence: halt new work, cancel schedules, drain/cancel owned calls, then close responses, pools, and executors in order.

### Security, observability, and testing

- [ ] Mutable builders never swap `baseUrl` or user tokens on shared clients.
- [ ] URIs, headers, and bodies are validated, encoded, and scoped per partner without SSRF or `Authorization`/Cookie leaks.
- [ ] Metrics track client factories, pools, threads, schedulers, active/queued/pending counts, TCP/TLS handshakes, memory, and retry attempts.
- [ ] HTTP stubs test real requests and confirm resource factories initialize once per owner.
- [ ] Unit tests cover single registration, async polling gates, and bounded executor rejections.
- [ ] Integration/fault tests simulate HTTP `429`/`503`, resets, slow responses, TLS errors, stale sockets, and shutdown.
- [ ] Load tests verify p95/p99, throughput, retries, and resource counts stay **flat across many job cycles**, not just the first 30 seconds.

**Takeaway:** **HTTP clients, executors, schedulers, connection pools, and event-loop resources are lifecycle-managed infrastructure**, not per-iteration scratch data. Construct them **once per configuration/ownership boundary**, reuse them under bounded concurrency and queues, allocate **fresh requests/futures per call**, and clean up per lifecycle. Even a single scheduler cannot stop overlapping async calls—you still need **gates/bulkheads, timeouts, cancellation, backpressure, and metrics**. Resilience under load does not come from spawning more threads, but from **explicitly controlling which resources are created, which work is admitted, and when work must stop**.
