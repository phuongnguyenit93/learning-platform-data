# Cancellation, Reactor Context, and Context Propagation

## 1. Context and objectives

In the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module, a reliable HTTP client must control URIs, headers, methods, responses, authentication, timeouts, retries, connections, and abnormal network conditions. This lesson belongs to the **Spring WebClient** chapter and focuses on two defining mechanisms of reactive programming: **cancellation** (terminating subscriptions) and **Reactor Context** (propagating metadata per subscription rather than per thread).

A WebFlux API gateway may receive a user request, call the Orders service via WebClient, and return `Mono<OrderDto>`. If the user disconnects or a deadline expires, the downstream HTTP call may no longer be needed. Meanwhile, a correlation ID must travel from the inbound request into outbound HTTP headers—even as Reactor hops across threads.

After this lesson, you will be able to:

- Distinguish `subscribe`, `onComplete`, `onError`, and `cancel`, and understand what cancellation means for HTTP.
- Use `doOnCancel`/`doFinally` to observe cancellation, and combine `timeout` with `retryWhen` without spawning orphaned requests.
- Store metadata in `Context` via `contextWrite`, read it via `deferContextual`, and explain why `ThreadLocal`/MDC do not propagate automatically across schedulers.
- Build an `ExchangeFilterFunction` that writes correlation IDs to WebClient headers without cross-request leakage.
- Understand limitations when propagating security context/tracing, handle body resources, and test with `StepVerifier` plus a local HTTP server.

**Illustrative versions:** Java 17+, Spring Framework 6.x, Spring Boot 3.x, Reactor 3.x, `spring-boot-starter-webflux`; Reactor Netty is the connector used in network examples. Details of automatic context propagation and connection management depend on versions and configuration; verify against your actual dependencies.

## 2. Subscription is the execution boundary

`WebClient` is a reactive HTTP API. Calling:

```java
Mono<OrderDto> result = webClient.get()
        .uri("/orders/{id}", id)
        .retrieve()
        .bodyToMono(OrderDto.class);
```

normally produces a **cold publisher**: building the pipeline does not send a request; a **`subscribe`** triggers the HTTP exchange, and subscribing again can send **a new request**. When returning a publisher from a WebFlux controller/handler, the framework subscribes to write the HTTP response to the caller.

```mermaid
sequenceDiagram
    participant U as WebFlux subscriber
    participant P as Reactor pipeline
    participant W as WebClient / connector
    participant S as HTTP upstream
    U->>P: subscribe
    P->>W: start HTTP exchange
    W->>S: HTTP request
    S-->>W: headers and body
    W-->>P: onNext / onComplete or onError
    P-->>U: result / error
    opt downstream no longer needs data
        U->>P: cancel()
        P->>W: cancel upstream
        W-->>S: attempt to stop I/O exchange
    end
```

| Situation | Signal | Meaning |
|---|---|---|
| Successful completion | `onComplete` (possibly after `onNext`) | Publisher finished; `Mono.empty()` may emit no value. |
| Failure termination | `onError(Throwable)` | Subscriber receives error, e.g., transport reset or WebClient mapping HTTP 503 to exception. |
| Cancelled | `Subscription.cancel()` | Asks upstream to stop emitting; **not** an `onError`/`onComplete` sent downstream. |

**Do not spawn nested subscriptions inside a request handler.**

```java
// Wrong: inner HTTP call is detached from the response lifecycle.
public Mono<String> wrong(String id) {
    webClient.get().uri("/orders/{id}", id)
            .retrieve().bodyToMono(String.class)
            .subscribe(value -> save(value));

    return Mono.just("ok");
}

// Right: compose and return a single publisher managed by WebFlux.
public Mono<String> right(String id) {
    return webClient.get().uri("/orders/{id}", id)
            .retrieve().bodyToMono(String.class)
            .map(value -> "order=" + value);
}
```

`save` is an illustrative method. If business requirements genuinely demand durable background execution, use a dedicated queue/job system with correlation metadata, retries, and tracked state; fire-and-forget `subscribe()` is not a reliable job mechanism.

## 3. Cancellation: halting work no longer needed

Cancellation occurs when downstream explicitly calls `cancel`, when `take(n)` receives enough elements, when `timeout` cancels a waiting source, or when an outer pipeline is cancelled. WebFlux can also cancel the request publisher when the caller disconnects, though disconnect detection timing varies by connector and I/O state: **instant detection of every disconnect is not guaranteed**.

```mermaid
flowchart TD
    A[Subscriber] --> B{How does it terminate?}
    B -->|Complete| C[onComplete]
    B -->|Error| D[onError]
    B -->|Cancel| E[Subscription.cancel]
    E --> F[Operator propagates cancel to source]
    F --> G[WebClient / connector attempts to abort HTTP]
    G --> H[Release body / connection per state]
    G --> I[Server may already have processed request]
```

**Critical rule:** Cancelling HTTP on the client does not guarantee the request never reached the server, does not roll back transactions, and does not undo side effects already triggered. A `POST /payments` may already be processed when the caller times out. Retries must rely on **server-supported idempotency keys** or lookup/reconciliation mechanisms—not on the client missing a response.

### 3.1. Observing `cancel` and `doFinally`

```java
import java.time.Duration;
import reactor.core.publisher.Flux;
import reactor.core.publisher.SignalType;

Flux<Long> source = Flux.interval(Duration.ofMillis(100))
        .doOnCancel(() -> System.out.println("cancel requested"))
        .doFinally(signal -> {
            if (signal == SignalType.CANCEL) {
                System.out.println("subscription cancelled");
            } else {
                System.out.println("terminal signal: " + signal);
            }
        });

// Illustrative only at a boundary owning subscriptions.
var disposable = source.subscribe(System.out::println);
disposable.dispose();
```

`doOnCancel` fires when the subscription at that position is cancelled. `doFinally` observes `ON_COMPLETE`, `ON_ERROR`, or `CANCEL` and works well for recording completion metrics. Never infer from this callback that the socket has definitely closed or that the server rolled back business work. Never perform blocking file I/O or heavy work inside callbacks that may run on I/O threads.

### 3.2. `timeout`: source sees CANCEL, caller receives error

```java
import java.time.Duration;
import reactor.core.publisher.Mono;

Mono<OrderDto> guarded = webClient.get()
        .uri("/orders/{id}", id)
        .retrieve()
        .bodyToMono(OrderDto.class)
        .doFinally(sig -> System.out.println("source: " + sig))
        .timeout(Duration.ofSeconds(2))
        .doFinally(sig -> System.out.println("caller: " + sig));
```

If two seconds elapse without completion, `timeout` **cancels upstream** and emits `java.util.concurrent.TimeoutException` downstream. Because of operator placement, `doFinally` before `timeout` observes `CANCEL`, while `doFinally` after `timeout` observes `ON_ERROR`. These are two observation points of the same event, not two separate HTTP failures.

Timeout errors must be classified separately from HTTP 408/503: when `retrieve()` receives HTTP 503, an **HTTP status** exists; when the source times out before receiving a response, there may be no status. `onErrorResume(TimeoutException.class, e -> Mono.empty())` turns errors into empty results—use it only if the contract genuinely allows it.

### 3.3. Cancel is not `Thread.interrupt()`

`Subscription.cancel()` is part of the Reactive Streams protocol and does not require interrupting a specific Java thread. With Reactor Netty, cancellation normally reaches the HTTP exchange, yet socket or HTTP/2 stream behavior depends on timing and the connector. Wrapping blocking tasks in `Mono.fromCallable(...)` also does not guarantee immediate interruption of underlying I/O upon cancellation.

Keep concepts separate: reactive cancellation, reactive timeout, socket timeout, `Future.cancel(true)` task cancellation, and server-side cancellation do not share identical contracts.

## 4. What is Reactor Context?

Reactive pipelines can switch threads across `publishOn`, `subscribeOn`, non-blocking event loops, or async callbacks. Hence values stored in Java `ThreadLocal` or SLF4J MDC **do not automatically follow** a request from start to finish.

**Reactor Context** is an immutable key/value map attached to a **subscription**, not a thread. `ContextView` provides read-only access, while `Context` provides immutable creation/update operations such as `put`.

| API | Meaning |
|---|---|
| `Context.of(key, value)` | Creates a context holding metadata. |
| `contextWrite(...)` | Supplies metadata into the context visible to **upstream** operators. |
| `Mono.deferContextual(ctx -> ...)` | Reads context at **subscription time**, not when constructing the publisher. |
| `ctx.get(...)` | Fetches a required value; throws if missing. |
| `ctx.getOrDefault(...)` | Fetches with a fallback default when metadata may be absent. |

```java
import reactor.core.publisher.Mono;
import reactor.util.context.Context;

Mono<String> flow = Mono.deferContextual(ctx ->
        Mono.just(ctx.<String>get("correlationId")))
        .contextWrite(Context.of("correlationId", "req-42"));

// Only in an example at an imperative boundary, never blocking a WebFlux event loop:
String correlationId = flow.block(); // req-42
```

**Common direction mistake:** Context propagates along the *subscription direction from downstream to upstream*. `contextWrite` is not a global variable assignment or `ThreadLocal` mutation for Java lines written after it.

```mermaid
flowchart BT
    A[Subscriber] --> B[contextWrite: put correlationId]
    B --> C[Upstream publisher]
    C --> D[deferContextual: read correlationId]
```

### 4.1. Context survives scheduler switches on the subscription

```java
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;
import reactor.util.context.Context;

Mono<String> flow = Mono.just("work")
        .publishOn(Schedulers.boundedElastic())
        .flatMap(ignored -> Mono.deferContextual(ctx ->
                Mono.just(ctx.<String>get("correlationId"))))
        .contextWrite(Context.of("correlationId", "req-42"));
```

`deferContextual` still reads `req-42` because it belongs to the subscription, not the thread. Two requests can share the same event-loop thread while keeping isolated contexts. Conversely, calling `subscribe()` to spawn a separate subscription or dispatching to an independent queue/`CompletableFuture` breaks context propagation unless bridged explicitly.

### 4.2. Do not treat Context as a global data store

- `Context` is immutable under updates: `put` returns a new context.
- Keep **small metadata** in Context—correlation IDs, validated tenant identifiers, or specialized reactive-chain objects. Never dump large response bodies or sensitive secrets into Context casually.
- When multiple `contextWrite` calls modify the same key, operator order determines what upstream sees. Establish one clear place to populate request metadata.
- Context does not automatically become HTTP headers. A controlled translation step is required before calling downstream.

## 5. Propagating correlation IDs from WebFlux through WebClient

Suppose an API gateway receives `GET /orders/{id}` with `X-Correlation-ID` and must forward that ID to an **allowlisted Orders API**. The design has three steps: validate the inbound header, attach Context, and read Context in the filter at subscription time.

### 5.1. Define consistent keys

```java
public final class ReactiveKeys {
    private ReactiveKeys() {}

    public static final String CORRELATION_ID = "correlationId";
}
```

Use the same key in handlers and filters. Dedicated typed/object keys help avoid collisions when multiple libraries share Context.

### 5.2. ExchangeFilterFunction reading Context at subscription time

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.reactive.function.client.ClientRequest;
import org.springframework.web.reactive.function.client.ExchangeFilterFunction;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

@Configuration(proxyBeanMethods = false)
public class PartnerWebClientConfig {

    @Bean
    WebClient partnerWebClient(WebClient.Builder builder) {
        ExchangeFilterFunction correlationFilter = (request, next) ->
                Mono.deferContextual(ctx -> {
                    String cid = ctx.getOrDefault(
                            ReactiveKeys.CORRELATION_ID, "");

                    ClientRequest.Builder outgoing =
                            ClientRequest.from(request);
                    if (!cid.isBlank()) {
                        outgoing.headers(headers ->
                                headers.set("X-Correlation-ID", cid));
                    }
                    return next.exchange(outgoing.build());
                });

        return builder
                .baseUrl("https://partner.example.com")
                .filter(correlationFilter)
                .build();
    }
}
```

**Why `Mono.deferContextual`?** Reading `ThreadLocal` or context while constructing the bean happens before any request subscription exists. Calling `next.exchange(...)` keeps the HTTP exchange in the current pipeline; **never call `subscribe()` inside the filter**.

`ClientRequest.from(...)` creates a new builder without mutating the original immutable request. `headers.set(...)` replaces any prior value, preventing duplicate IDs across interceptors.

**Security:** apply this filter only to clients with allowlisted base URLs/hosts. Never export every key from Context as outgoing headers—especially access tokens, cookies, or security objects. Inbound correlation IDs are not unconditionally trustworthy; validate character set and length to prevent header and log injection.

### 5.3. Gateway returns publisher and handler attaches Context

```java
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Component;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

@Component
public final class OrderGateway {
    private final WebClient client;

    public record OrderDto(String id, String state) {}

    public OrderGateway(@Qualifier("partnerWebClient") WebClient client) {
        this.client = client;
    }

    public Mono<OrderDto> getOrder(String id) {
        return client.get()
                .uri("/orders/{id}", id)
                .retrieve()
                .bodyToMono(OrderDto.class);
    }
}
```

```java
import java.util.UUID;
import org.springframework.http.MediaType;
import org.springframework.web.reactive.function.server.ServerRequest;
import org.springframework.web.reactive.function.server.ServerResponse;
import reactor.core.publisher.Mono;

public final class OrderHandler {
    private final OrderGateway gateway;

    public OrderHandler(OrderGateway gateway) {
        this.gateway = gateway;
    }

    public Mono<ServerResponse> getOrder(ServerRequest request) {
        String incoming =
                request.headers().firstHeader("X-Correlation-ID");

        String cid = incoming != null
                && incoming.matches("[A-Za-z0-9_-]{1,64}")
                ? incoming : UUID.randomUUID().toString();

        return gateway.getOrder(request.pathVariable("id"))
                .flatMap(order -> ServerResponse.ok()
                        .contentType(MediaType.APPLICATION_JSON)
                        .bodyValue(order))
                .contextWrite(ctx -> ctx.put(
                        ReactiveKeys.CORRELATION_ID, cid));
    }
}
```

`contextWrite` sits **downstream** of the gateway, allowing the upstream filter to read the ID when WebFlux subscribes to the returned publisher. In larger apps, ID creation/validation often lives in a `WebFilter` or shared instrumentation; this example highlights the propagation boundary.

When executing multiple HTTP calls via `Mono.zip(...)` or `flatMap(...)` inside the same chain, all properly composed branches receive the correlation ID through Context. Never manually `subscribe()` to individual calls expecting context to carry over.

## 6. MDC, tracing, and Reactor Context are not the same

| Mechanism | Scope | Notes |
|---|---|---|
| Reactor Context | Per subscription | Per-request metadata across Reactor operators. |
| MDC / `ThreadLocal` | Current thread | Adds fields to logs emitted on that thread. |
| Distributed tracing (W3C `traceparent`) | Cross-process | Trace/span IDs and context propagated over HTTP headers by instrumentation. |

**Do not treat `X-Correlation-ID` as a complete replacement for tracing.** When Spring Boot Micrometer Observation/Tracing is enabled, prefer Boot-provided builders/instrumentation and verify real trace headers on the wire. Custom correlation headers only supplement per service contracts.

Example populating MDC from signal context **for a single log statement**, preventing leaks onto event-loop callbacks:

```java
import org.slf4j.MDC;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import reactor.core.publisher.Mono;

public final class ContextLogger {
    private static final Logger LOG =
            LoggerFactory.getLogger(ContextLogger.class);

    public static <T> Mono<T> attachLog(Mono<T> source) {
        return source.doOnEach(signal -> {
            if (signal.isOnNext() || signal.isOnError()) {
                String cid = signal.getContextView()
                        .getOrDefault(ReactiveKeys.CORRELATION_ID, "unknown");

                try (MDC.MDCCloseable ignored =
                             MDC.putCloseable("correlationId", cid)) {
                    LOG.info("Reactive signal: {}", signal.getType());
                }
            }
        });
    }
}
```

`try`-with-resources cleans MDC immediately after the log call. Never call `MDC.put(...)` inside `doOnSubscribe` expecting it to survive `publishOn`. Micrometer Context Propagation and Reactor automatic propagation hooks can bridge values when `ThreadLocalAccessor` beans are registered and enabled for your version; **never assume every `ThreadLocal` propagates automatically**.

For authentication details, use Spring Security reactive APIs (`ReactiveSecurityContextHolder`). Never forward authentication objects or credentials from Context to unauthorized downstreams. When dispatching work to message brokers, `CompletableFuture` callbacks, or standalone executors, decide explicitly **which metadata is allowed** and pass it via parameters, message headers, or configured bridges.

## 7. Timeouts, retries, and cancellation must share one budget

An HTTP pipeline can be re-executed by `retryWhen`. With a standard WebClient request, **resubscribing can initiate a new HTTP exchange**. Therefore, retrying is not merely "re-reading the result"—it can make the upstream execute the business operation again.

| Situation | Should retry? | Conditions |
|---|---|---|
| GET receives HTTP 503 or 429 | Possibly | Bounded attempts, backoff/jitter, honor `Retry-After` if feasible, within deadline. |
| GET hits transient connection error | Possibly | Assess cause, limits, and upstream recovery likelihood. |
| HTTP 400, 401, 403 | Normally no | Fix input, token/scope; avoid infinite retries. |
| Untrusted TLS certificate | Never retry blindly | Fix truststore, certificate, or hostname verification. |
| Transaction-creating POST loses response | Not by default | Only when upstream supports idempotency/reconciliation and body is replayable. |
| Downstream cancelled subscription | No | Honor cancellation; never spawn detached subscriptions to continue. |

### 7.1. Conditional GET retry example

```java
import java.time.Duration;
import org.springframework.web.reactive.function.client.WebClient;
import org.springframework.web.reactive.function.client.WebClientResponseException;
import reactor.core.publisher.Mono;
import reactor.util.retry.Retry;

public final class ReadOnlyItemClient {
    private final WebClient client;

    public ReadOnlyItemClient(WebClient client) {
        this.client = client;
    }

    public Mono<String> fetch(String id) {
        return client.get()
                .uri("/items/{id}", id)
                .retrieve()
                .bodyToMono(String.class)
                .retryWhen(Retry.backoff(2, Duration.ofMillis(150))
                        .filter(ReadOnlyItemClient::isTemporaryStatus))
                .timeout(Duration.ofSeconds(4));
    }

    private static boolean isTemporaryStatus(Throwable error) {
        if (error instanceof WebClientResponseException response) {
            int status = response.getStatusCode().value();
            return status == 429 || status == 503;
        }
        return false;
    }
}
```

`Retry.backoff(2, ...)` allows **at most two retries after the initial attempt**, meaning up to **three HTTP attempts**. Placing `timeout(4s)` **outside** `retryWhen` caps total wait across attempts and backoff from subscription onward. Placing `timeout` inside retry grants each attempt its own budget, stretching total elapsed time beyond expectations.

This example is intentionally pedagogical: it omits `Retry-After`, cluster-wide jitter/rate caps, and granular network-error filtering. Production systems need business deadlines, bounded backoff, `Retry-After` handling, and concurrency/bulkhead limits.

**Cancelling during backoff:** if downstream cancels while waiting between retries, Reactor cancels the subscription and pending backoff timer per normal operator mechanics. Never implement retries with manual `subscribe()` loops or detached timers, because those attempts escape the caller's cancellation.

### 7.2. `timeout` combined with fallback can erase error meaning

```java
Mono<OrderGateway.OrderDto> flow = gateway.getOrder("42")
        .timeout(Duration.ofSeconds(2))
        .onErrorResume(java.util.concurrent.TimeoutException.class,
                error -> Mono.empty());
```

This converts a timeout into an **empty result**. Whenever an API distinguishes "order does not exist" (404) from "upstream unreachable" (timeout), an empty fallback is wrong. Map to a structured error with safe metadata, record a timeout metric, and return an honest status to the caller instead of faking success.

### 7.3. Cancellation does not replace transport request timeouts

- **Connect timeout** protects opening new connections.
- **Response/read timeout** protects response/I/O operations per connector semantics.
- **Reactive `timeout(Duration)`** bounds publisher execution at the operator's position.
- **Business deadline** covers pool wait, connect/TLS, body send, body receive, parsing, retries, and remaining steps.

For instance, an upstream trickling tiny chunks every second may never trip per-read timeouts, yet a 100 MiB download could drag on excessively. Enforce end-to-end deadlines alongside body and concurrency policies to avoid pinning resources forever.

## 8. Transport, connection pools, and real HTTP cancellation

`WebClient` uses a `ClientHttpConnector`. Reactor Netty is common in Spring WebFlux; never use blocking `RestClient`/`RestTemplate`'s `HttpComponentsClientHttpRequestFactory` to configure `WebClient`.

Explicit Reactor Netty example:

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
public class PartnerTransportConfig {

    @Bean(destroyMethod = "dispose")
    ConnectionProvider partnerPool() {
        return ConnectionProvider.builder("partner-pool")
                .maxConnections(40)
                .pendingAcquireTimeout(Duration.ofSeconds(1))
                .build();
    }

    @Bean
    WebClient partnerNetworkClient(
            WebClient.Builder bootBuilder, ConnectionProvider partnerPool) {

        HttpClient httpClient = HttpClient.create(partnerPool)
                .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 2000)
                .responseTimeout(Duration.ofSeconds(5));

        return bootBuilder
                .baseUrl("https://partner.example.com")
                .clientConnector(new ReactorClientHttpConnector(httpClient))
                .build();
    }
}
```

| Setting | Meaning | Does not guarantee |
|---|---|---|
| `maxConnections(40)` | Caps connections in this pool | Does not cap all pending work in the service layer. |
| `pendingAcquireTimeout(1s)` | Caps waiting to borrow a connection when pool is busy | Not server request-processing time. |
| `CONNECT_TIMEOUT_MILLIS` | Caps TCP connect for new connections | Does not cover full DNS/TLS/body/retry phases. |
| `responseTimeout(5s)` | Reactor Netty response/I/O timeout | Not an overall deadline across retries and full pipeline. |
| Reactor `timeout(...)` | Caps publisher wait at operator site | Does not roll back upstream operations. |

**Lifecycle:** application-created pools must be disposed at shutdown, never after individual calls. Supplying an explicit `clientConnector` can **replace the Spring Boot-managed connector**, so verify TLS, proxy, mTLS, observation, and resource sharing requirements yourself. Using Boot's `WebClient.Builder` preserves compatible customizers, though overridden connectors do not automatically inherit all replaced transport settings.

**Resource isolation:** slow streaming downloads should not exhaust connections/pending slots needed by latency-sensitive transactional calls. Consider per-upstream clients/pools and **application-level concurrency caps** rather than merely raising max connections.

### 8.1. After cancellation, is the connection returned to the pool?

Reactor Netty concludes the HTTP exchange/response according to its runtime state. Depending on when cancellation hits, HTTP version, and how much body arrived, the connection may return to the pool, be closed, or reset an HTTP/2 stream. **Never assume cancellation always closes the socket immediately.** Observe leased/idle/pending metrics, connection reuse, and server disconnects in integration tests.

If handling `ClientResponse` or `DataBuffer` directly, consume or release bodies per contract. `exchangeToMono`/`exchangeToFlux` help for status-dependent body handling; avoid retaining unconsumed bodies or passing pooled buffers into unmanaged lifecycles. When handling `DataBuffer` manually, call `DataBufferUtils.release` whenever you own the buffer—including on cancellation and error paths.

## 9. Safe context propagation with streams, external jobs, and tracing

### 9.1. Attaching context to multiple concurrent HTTP calls

```java
Mono<String> combined = Mono.zip(
                inventoryClient.fetch("item-1"),
                pricingClient.fetch("item-1"))
        .map(tuple -> "inventory=" + tuple.getT1()
                + ", price=" + tuple.getT2())
        .contextWrite(ctx -> ctx.put(
                ReactiveKeys.CORRELATION_ID, "req-42"));
```

When clients return publishers reading Context inside the same chain, downstream Context reaches all branches of `zip`. The condition is **never calling `subscribe()` separately** on a branch or spawning detached tasks outside the chain. `inventoryClient` and `pricingClient` denote illustrative gateways whose `fetch` returns `Mono<String>`.

### 9.2. Starting a new subscription does not inherit old Context

```java
// Wrong: spawning a side HTTP call inside onNext.
return gateway.getOrder("42")
        .doOnNext(order ->
                auditClient.send(order).subscribe())
        .then();
```

If auditing is a **business step that must finish before returning the response**, compose it:

```java
return gateway.getOrder("42")
        .flatMap(order -> auditClient.send(order))
        .then();
```

Here `auditClient.send(order)` returns `Mono<?>`. Using `flatMap` keeps errors, cancellation, and Reactor Context flowing through a single subscription chain. If auditing must survive caller cancellation, build an explicit durable job/queue with its own metadata and retries rather than calling `subscribe()` inside handlers.

### 9.3. Separating trace metadata from sensitive data

- A correlation ID is request metadata, never proof of authentication.
- Never copy `SecurityContext` or Bearer tokens blindly into every outgoing header. Send tokens only to authorized target hosts and scopes.
- When Micrometer tracing is active, verify real `traceparent`/baggage HTTP headers instead of inventing conflicting custom trace headers.
- MDC on event-loop threads can bleed across requests unless cleaned immediately after callbacks; never rely on bare `MDC.put` across multi-scheduler pipelines.
- When handing work to message brokers or non-Reactor callbacks, decide **which metadata is permitted** and pass it explicitly in message/request fields rather than leaking an entire `Context`.

## 10. Testing with StepVerifier

`reactor-test` provides `StepVerifier` to assert reactive signals. These tests verify Reactor semantics, not sockets or TLS.

### 10.1. Context survives `publishOn`

```java
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;
import reactor.test.StepVerifier;
import reactor.util.context.Context;

class ContextPropagationTest {

    @Test
    void contextSurvivesThreadSwitch() {
        Mono<String> flow = Mono.just("work")
                .publishOn(Schedulers.boundedElastic())
                .flatMap(ignored -> Mono.deferContextual(ctx ->
                        Mono.just(ctx.<String>get("correlationId"))))
                .contextWrite(Context.of("correlationId", "req-42"));

        StepVerifier.create(flow)
                .expectNext("req-42")
                .verifyComplete();
    }
}
```

Adapt this test to run two subscriptions with distinct IDs to prove metadata is not stored in static mutable state. If a key may be missing, use `getOrDefault(...)` since `ctx.get(...)` throws when absent.

### 10.2. Verifying cancellation reaches the source

```java
import java.util.concurrent.atomic.AtomicReference;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.core.publisher.SignalType;
import reactor.test.StepVerifier;

import static org.junit.jupiter.api.Assertions.assertEquals;

class CancellationTest {

    @Test
    void cancelPropagatesUpstream() {
        AtomicReference<SignalType> observed = new AtomicReference<>();

        Flux<String> source = Flux.<String>never()
                .doFinally(observed::set);

        StepVerifier.create(source)
                .thenCancel()
                .verify();

        assertEquals(SignalType.CANCEL, observed.get());
    }
}
```

`Flux.never()` never terminates on its own, allowing clean cancellation testing without `Thread.sleep` or slow servers. This verifies **Reactor cancellation at the source**, yet does not prove a network connector released connections since no HTTP request was made.

### 10.3. Testing WebClient filters and context headers

Use a fake `ExchangeFunction` (no network) or a local HTTP server to test the `Mono.deferContextual` filter:

1. Attach the filter from section 5 to WebClient.
2. Return a `Mono` from `retrieve().bodyToMono(...)` with `contextWrite(Context.of(CORRELATION_ID, "req-42"))` at the end of the chain.
3. Assert the outbound request carries exactly **one** `X-Correlation-ID: req-42`.
4. Subscribe again with ID `req-43` and confirm `req-42` never leaks.
5. Test missing keys and invalid inbound correlation IDs to verify only validated values are sent.

Fake exchanges validate Context/header logic, yet cannot measure connection pooling, TLS, or socket cancellation; test those over a real network path.

## 11. Integration testing: cancelling while an HTTP body is streaming

Spin up a local HTTP server with WireMock, MockWebServer, or Reactor Netty server to script responses. One test endpoint emits `200` headers and body chunks every 200 ms; another stalls before failing after several seconds.

| Scenario | Expectation |
|---|---|
| GET JSON returning 200 | Valid body, `ON_COMPLETE`, and correlation ID reaches server. |
| Server returns 404/503 | `WebClientResponseException` with status; distinct from DNS/TLS errors. |
| Server stalls headers | Timeout produces appropriate failure; upstream cancelled along chain. |
| Multi-part SSE/body, downstream needs only first item | `take(1)` or cancel stops receiving further items; transport cleans up per lifecycle. |
| Server drops socket mid-body | Read/decode error observed; partial download never reported as success. |
| Caller cancels POST after server committed | No blind retry; idempotency/reconciliation handles it. |
| Two concurrent requests with distinct correlation IDs | No cross-contamination across context, MDC, logs, or headers. |
| Cancel during retry backoff | No new attempt fires after cancellation. |
| 100 requests against bounded pool | Measure pending, acquire timeouts, connections, and thread/event-loop pressure. |
| SSL handshake failure | Classified as TLS error, not fake HTTP 503. |
| Cancel download then issue next API call immediately | Pool retains no stuck connections or buffers. |

**Note:** When a WebFlux handler relies on detecting client disconnects, never write tests assuming TCP teardown instantaneously turns into cancellation. Detection latency depends on connector, streaming state, and socket status. Measure state/metrics over realistic windows and enforce cleanup contracts.

### 11.1. Suggested hands-on test

- Use a local HTTP test server emitting a large chunked body.
- Have WebClient return `Flux<String>` or `Flux<DataBuffer>`; release properly if handling `DataBuffer` directly.
- Take only the first few elements via `take(n)` and terminate the subscription.
- Inspect `doFinally`, active connections, pending acquires, and confirm a subsequent request succeeds.
- Repeat with delayed headers, socket resets, and 503s; verify attempt counts and timeouts.
- If writing downloads to disk, confirm `.part` files are cleaned up on cancellation.

## 12. Observability and security

A reliable reactive HTTP client tracks all termination outcomes rather than misreporting cancellations as server errors.

| Metric/trace | Value |
|---|---|
| `upstream`, HTTP method, route template | Group by service; never use raw user IDs as metric labels. |
| HTTP statuses 2xx/4xx/429/5xx | Separate server error responses from network/timeout failures. |
| `onComplete`, `onError`, `cancel` | Reveal actual completion, failure, and cancellation rates. |
| Pipeline timeout, response timeout, connection acquire timeout | Pinpoint which phase stalled. |
| Retry attempts, reason, remaining deadline | Catch retry storms or duplicate requests. |
| Pool active/idle/pending, bytes sent/received | Catch resource leaks or runaway streams. |
| Correlation ID, trace/span ID | Correlate inbound and outbound without logging tokens or PII. |

Never log Authorization headers, cookies, passwords, sensitive response contents, or raw queries holding secrets. Bound length and allowed characters on client-supplied correlation headers to prevent log injection. When tagging metrics by endpoint, use **route templates** rather than paths with individual IDs.

## 13. Practical exercise

**Context:** A WebFlux gateway handles `GET /orders/{id}`, calls the Orders API, and returns JSON. Total end-to-end budget is **2 seconds**. Callers occasionally disconnect, and Orders API may return 503 or stream slowly. The gateway also calls `POST /payments`, which cannot be rolled back merely by cancelling.

**Requirements:**

1. Use Spring Boot's `WebClient.Builder` to create per-upstream clients; add a filter reading Context at subscription time and sending `X-Correlation-ID` only to allowlisted hosts.
2. Create a `WebFilter`/handler that reads, validates, or generates correlation IDs and applies `contextWrite` across the chain.
3. Have the gateway return `Mono<OrderDto>`, **never calling `subscribe()` or `block()` in WebFlux handlers**.
4. Enforce a 2-second overall timeout, pool/concurrency bounds, and conditional GET retries with explicit attempt and backoff caps.
5. Explain how `doFinally(CANCEL)` before `timeout` differs from `doFinally(ON_ERROR)` after `timeout` for the same failure.
6. For payment POSTs, design server-supported idempotency keys or reconciliation; never retry solely because the caller cancelled.
7. Write `StepVerifier` tests verifying Context across `publishOn` and source cancellation; test the filter with two correlation IDs ensuring zero leakage.
8. Write local network tests for chunked bodies, slow headers, 503s, disconnects, and pool saturation; observe connection and buffer cleanup.

**Acceptance criteria:** Context stays isolated per subscription, headers go only to allowed hosts, no orphaned HTTP jobs exist, cancellation is not mistaken for rollback, timeouts/retries share a budget, telemetry distinguishes cancel/error/timeout, and real tests verify resource release.

## 14. Mistakes to avoid and summary

- **Calling `subscribe()` in a controller or filter:** spawns a detached subscription, severing cancellation and context.
- **Using `ThreadLocal` as the sole request context:** reactive chains hop across threads.
- **Assuming `contextWrite` flows top-down:** Context flows along subscription from downstream to upstream.
- **Reading Context when building beans:** per-request Context does not exist yet; use `deferContextual` at subscription time.
- **Treating `cancel` as an exception sent downstream:** `cancel` emits no `onError` downstream; `timeout` cancels upstream and emits `TimeoutException` downstream.
- **Treating POST cancellation as rollback:** the server may already have executed side effects; use idempotency/reconciliation.
- **Unbounded retries or retrying after downstream cancelled:** amplifies load and creates duplicate side effects.
- **Setting timeouts only per attempt:** stacked attempts/backoff can exceed the overall deadline.
- **Dumping all Context entries into HTTP headers:** leaks unauthorized tokens or internal metadata.
- **Skipping buffer release on cancellation:** risks leaking pooled memory in custom streaming code.
- **Using Reactor unit tests to claim sockets closed:** verify with real HTTP network integration tests.
- **Blocking the event loop with `block()` or sync I/O:** increases latency and stalls unrelated requests.

**Key takeaway:** `WebClient` executes requests within a reactive subscription. Cancellation propagates upstream to halt unneeded work, yet **does not guarantee the upstream never processed the request**. `Reactor Context` is bound to subscriptions and should be read via `deferContextual`; filters translate allowed metadata onto HTTP headers. Timeouts, retries, pooling, body lifecycle, and abnormal-network tests ultimately determine whether your client is truly reliable.

**Self-check:** Why does `Context` survive `publishOn` while MDC can get lost? Which signals do `doFinally` operators upstream and downstream of `timeout` observe? Why can `retryWhen` resubscription send a second HTTP request? When cancelling `POST /payments` while waiting for a response, what mechanism prevents double-charging? Why is a `StepVerifier` cancellation test insufficient to prove no connections leaked?
