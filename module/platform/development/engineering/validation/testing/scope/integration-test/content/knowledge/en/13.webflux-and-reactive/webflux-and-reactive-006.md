# Reactor Context and Propagating Metadata Across Components

## 1. Why Does Reactor Context Matter in Integration Tests?

A Spring WebFlux application typically handles many concurrent HTTP requests on a small number of threads. A single request may travel from a `WebFilter` through a controller, service, R2DBC repository, `WebClient`, and on to an external HTTP dependency. Meanwhile, steps frequently execute asynchronously or hop across schedulers.

If you store `requestId` in a `ThreadLocal` like in traditional servlet code and assume later steps always read the same value, things can break. One operator may resume on another thread; conversely, multiple requests may run sequentially on the same thread. What must be preserved is **the context of each subscription stream**, not data pinned to a thread.

For example, a client sends:

~~~http
GET /orders/ORD-123 HTTP/1.1
X-Request-ID: it-abc-123
~~~

The application must use `it-abc-123` to correlate logs, attach a header to outbound HTTP calls to the Fulfillment API, and record correlation metadata in Kafka messages. If a test checks only HTTP `200` without verifying `requestId` propagation across boundaries, correlation-loss bugs can slip past CI.

The lesson **"Reactor Context and Propagating Metadata Across Components"** belongs to the **WebFlux and Reactive** chapter of module **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST**. The module covers integration testing APIs, services, databases, messaging, and external dependencies with JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation for stable CI runs.

After this lesson, you will be able to:

1. Explain Reactor's `Context`/`ContextView`, its immutability, and its subscription-bound scope.
2. Set and read a correlation ID using `contextWrite` and `deferContextual` in a pipeline.
3. Design a `WebFilter` that injects context into WebFlux flows and a `WebClient` filter that forwards correlation IDs as HTTP headers.
4. Distinguish Reactor Context, `ServerWebExchange`, Spring Security reactive context, MDC/`ThreadLocal`, and Kafka metadata.
5. Verify context across schedulers, errors, cancellation, reactive transactions, and new subscription boundaries.
6. Write JUnit tests with `StepVerifier`, `WebTestClient`, and HTTP stubs; integrate R2DBC/PostgreSQL or Kafka Testcontainers when real dependencies are in scope.

## 2. What Reactor Context Is — and Is Not

`reactor.util.context.Context` is a logically immutable key–value map bound to a **subscriber/subscription** in a Reactor chain. When you call `context.put(key, value)`, Reactor produces a new context instance containing that entry rather than mutating a shared global map.

`ContextView` is the read-only interface for code that reads context without modifying it. In modern Reactor, read it via `Mono.deferContextual(contextView -> ...)` or `Flux.deferContextual(...)`. This provides explicit access to metadata at subscription time.

| Mechanism | Lifetime | Used for | Cannot do automatically |
| --- | --- | --- | --- |
| Reactor `Context` | Per subscription | Correlation IDs, tracing metadata, reactive transaction/security context | Travel over HTTP or Kafka messages by itself |
| Java `ThreadLocal` | Per thread | Imperative library integration, legacy MDC | Survive across all schedulers and reactive boundaries |
| `ServerWebExchange.getAttributes()` | Per HTTP exchange | WebFlux request-scoped data | Automatically become Reactor Context in all pipelines |
| HTTP header | Per network request/response | Passing metadata across service boundaries | Prevent spoofing without a trust policy |
| Kafka record header | Per message | Passing correlation/trace between producer and consumer | Preserve subscription context across the broker |
| Spring `ApplicationContext` | Per application/test context | Beans, configuration, dependency injection | Safely store per-request mutable metadata |

**Do not store large business payloads or mutable fixtures in Reactor Context.** It is intended for small, stable auxiliary metadata: `requestId`, trace context, authenticated tenant, and controlled metadata. Putting a mutable `ArrayList` into context still risks state leakage; container immutability does not make referenced objects immutable.

Likewise, never treat Reactor Context as a substitute for authorization. A client-supplied `X-User-ID` is not proof of authentication. Use Spring Security Reactive and your application's trusted authentication mechanism for security context.

## 3. Core Insight: Context Flows with Subscribers, Not Threads

Reactor `Context` propagates primarily from **downstream subscribers toward upstream at subscription time**. Consequently, where `contextWrite` sits relative to the operator reading context determines what is visible.

Basic example:

~~~java
import reactor.core.publisher.Mono;
import reactor.util.context.Context;

static final String REQUEST_ID = "requestId";

Mono<String> requestIdMono =
    Mono.deferContextual(context ->
        Mono.just(context.getOrDefault(REQUEST_ID, "missing"))
    )
    .contextWrite(Context.of(REQUEST_ID, "it-123"));

// When subscribed: requestIdMono emits "it-123".
~~~

Here:

- `Mono.deferContextual` defers reading until subscription actually happens.
- `contextWrite(...)` produces a context visible to **upstream** operators.
- The value is not a static field, is not tied to a thread, and need not be threaded manually through every method signature.

### 3.1. `contextWrite` Placement Is Not Arbitrary

~~~java
Mono<String> seen = Mono.just("ignored")
    .contextWrite(Context.of(REQUEST_ID, "only-upstream"))
    .flatMap(value ->
        Mono.deferContextual(ctx ->
            Mono.just(ctx.getOrDefault(REQUEST_ID, "missing"))
        )
    );

// Downstream flatMap does NOT automatically see "only-upstream".
// Here the result is "missing" unless the final subscriber supplies context.
~~~

`contextWrite` affects the upstream portion of that pipeline segment. The safest placement is at the **stream registration boundary**, such as at the end of a `WebFilter` chain or outside newly created event handling, verified with tests rather than guessed from line order.

### 3.2. Reading Context at Subscription Time

Do not try to read context into a global variable in a singleton service's constructor. One Spring singleton serves thousands of requests. Instead:

~~~java
public Mono<String> currentRequestId() {
    return Mono.deferContextual(ctx ->
        Mono.just(ctx.getOrDefault(REQUEST_ID, "no-request-id"))
    );
}
~~~

Each subscription can observe a different context. Two `StepVerifier` runs subscribing to the same publisher with different initial contexts must yield independent results.

## 4. Tracing Correlation IDs Through WebFlux

Suppose a service queries orders via R2DBC and calls an HTTP Fulfillment API for delivery status. Later, another workflow may publish events to Kafka. The goal is carrying the correlation ID from the inbound request to all relevant components.

~~~mermaid
sequenceDiagram
    actor Client
    participant F as WebFilter
    participant C as WebFlux Controller
    participant S as Reactive Service
    participant DB as PostgreSQL / R2DBC
    participant W as WebClient
    participant API as Fulfillment stub
    Client->>F: GET /orders/123, X-Request-ID=it-123
    F->>F: Validate / generate requestId
    Note over F,S: Context[requestId]=it-123 within same reactive subscription
    F->>C: Continue filter chain
    C->>S: findOrder(123)
    S->>DB: findById(123)
    DB-->>S: Order row
    S->>W: fetchDeliveryStatus(123)
    W->>API: HTTP GET, X-Request-ID=it-123
    API-->>W: JSON response
    W-->>S: delivery status
    S-->>C: OrderView
    C-->>Client: 200 + X-Request-ID=it-123
~~~

Notice the differences:

- From `WebFilter` to service and `WebClient` **within the same Reactor chain**, Reactor Context can carry the value.
- From `WebClient` to the Fulfillment API **over HTTP**, you must actively copy context into a header. Reactor Context does not automatically cross the network.
- From producer to Kafka or broker to consumer, convert it to a **message header** and restore context when starting the new processing flow.
- PostgreSQL does not store request IDs automatically. If an audit row needs a correlation ID, the application must write it explicitly into a column or designed audit mechanism.

## 5. `WebFilter`: Normalizing and Writing Request IDs into Reactor Context

`WebFilter` is the natural place to handle metadata arriving at the web boundary. The example below uses `X-Request-ID`, accepting only ASCII alphanumeric characters, dots, underscores, and hyphens up to length 64, generating a UUID if absent or invalid.

~~~java
import java.util.UUID;

import org.springframework.stereotype.Component;
import org.springframework.web.server.ServerWebExchange;
import org.springframework.web.server.WebFilter;
import org.springframework.web.server.WebFilterChain;

import reactor.core.publisher.Mono;

final class RequestContextKeys {
    static final String REQUEST_ID = "requestId";
    private RequestContextKeys() {}
}

@Component
public class RequestIdWebFilter implements WebFilter {

    @Override
    public Mono<Void> filter(
            ServerWebExchange exchange, WebFilterChain chain) {

        String inbound = exchange.getRequest()
            .getHeaders()
            .getFirst("X-Request-ID");

        String requestId =
            inbound != null
                && inbound.matches("[A-Za-z0-9._-]{1,64}")
                ? inbound
                : UUID.randomUUID().toString();

        exchange.getResponse()
            .getHeaders()
            .set("X-Request-ID", requestId);

        return chain.filter(exchange)
            .contextWrite(context ->
                context.put(RequestContextKeys.REQUEST_ID, requestId)
            );
    }
}
~~~

**Explanation:**

1. `requestId` is a local variable inside the `filter(...)` invocation, not a mutable field on the singleton bean.
2. `contextWrite` wraps the publisher returned by `chain.filter(exchange)`, so upstream operators handling the request can access the value.
3. The response header helps clients and logs correlate the request; it does not prove outbound `WebClient` forwarded the header.
4. Regex constrains format and length only. **It does not turn a client-supplied ID into trusted identity or authorization.** Infrastructure can always generate an internal ID and store inbound IDs as secondary metadata when needed.
5. If clients may supply IDs, two clients could intentionally reuse the same ID. Correlation IDs aid tracing and never replace unique transaction IDs or duplicate-request protection.

### Why Not Store It in a `ThreadLocal` Inside `WebFilter`?

~~~java
// Insufficient to guarantee access across the whole reactive chain:
static final ThreadLocal<String> REQUEST_ID = new ThreadLocal<>();

REQUEST_ID.set(requestId);
return chain.filter(exchange);
~~~

This risks failing because operators need not run on the same thread; and without precise cleanup, data from one request can leak into the next request reusing that thread. With Micrometer tracing and MDC, use the library's context propagation integration rather than setting `ThreadLocal` manually and assuming every scheduler preserves it.

## 6. Controllers and Services Reading Context Properly

The controller can return `Mono<OrderView>` while the service accesses metadata via `deferContextual`. Avoid forcing controllers to pass `requestId` through business parameters when used solely for tracing, though passing an explicit `CorrelationMetadata` object can be sensible when flows are complex or cross non-Reactor APIs.

~~~java
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import reactor.core.publisher.Mono;

@RestController
@RequestMapping("/orders")
class OrderQueryController {

    private final OrderQueryService service;

    OrderQueryController(OrderQueryService service) {
        this.service = service;
    }

    @GetMapping("/{orderId}")
    Mono<ResponseEntity<OrderView>> get(
            @PathVariable String orderId) {

        return service.find(orderId)
            .map(ResponseEntity::ok);
    }
}
~~~

Illustrative service:

~~~java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Service;

import reactor.core.publisher.Mono;

@Service
class OrderQueryService {

    private static final Logger log =
        LoggerFactory.getLogger(OrderQueryService.class);

    private final ReactiveOrderRepository repository;
    private final FulfillmentClient fulfillment;

    OrderQueryService(
            ReactiveOrderRepository repository,
            FulfillmentClient fulfillment) {
        this.repository = repository;
        this.fulfillment = fulfillment;
    }

    Mono<OrderView> find(String orderId) {
        return Mono.deferContextual(contextView -> {
            String requestId = contextView.getOrDefault(
                RequestContextKeys.REQUEST_ID,
                "missing"
            );

            return repository.findById(orderId)
                .switchIfEmpty(Mono.error(
                    new OrderNotFoundException(orderId)
                ))
                .flatMap(order ->
                    fulfillment.deliveryStatus(orderId)
                        .map(status -> new OrderView(
                            order.id(), status
                        ))
                )
                .doOnNext(view ->
                    log.info("requestId={} orderId={} status={}",
                        requestId, orderId, view.deliveryStatus())
                );
        });
    }
}
~~~

`ReactiveOrderRepository`, `FulfillmentClient`, `OrderView`, and the exception are **hypothetical** application types that must align with real contracts. The repository is expected to return `Mono<Order>` and the client `Mono<String>`. If the application enforces "not found returns 404", provide an appropriate error handler for `OrderNotFoundException`.

**Key point:** `repository.findById` and `fulfillment.deliveryStatus` must be composed into the returned publisher. Never call `subscribe()` manually inside the service to "trigger" a call while returning another publisher; that spawns a separate subscription and can lose ordering, context, errors, and request cancellation.

## 7. `WebClient`: Converting Reactor Context into Outbound HTTP Headers

Reactor Context propagates through Reactor operators, **yet remote services never receive Java Context objects**. To forward correlation IDs to another HTTP service, set a header or use compatible trace propagation.

Example using a `WebClient` `ExchangeFilterFunction`. The Fulfillment endpoint points to an HTTP stub/preview environment via `clients.fulfillment.base-url`:

~~~java
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.reactive.function.client.ClientRequest;
import org.springframework.web.reactive.function.client.WebClient;

import reactor.core.publisher.Mono;

@Configuration
class FulfillmentWebClientConfig {

    @Bean
    WebClient fulfillmentWebClient(
            WebClient.Builder builder,
            @Value("${clients.fulfillment.base-url}") String baseUrl) {

        return builder
            .baseUrl(baseUrl)
            .filter((request, next) ->
                Mono.deferContextual(context -> {
                    String requestId = context.getOrDefault(
                        RequestContextKeys.REQUEST_ID,
                        ""
                    );

                    ClientRequest.Builder forwarded =
                        ClientRequest.from(request);

                    if (!requestId.isBlank()) {
                        forwarded.headers(headers ->
                            headers.set("X-Request-ID", requestId)
                        );
                    }

                    return next.exchange(forwarded.build());
                })
            )
            .build();
    }
}
~~~

An adapter using this client:

~~~java
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Component;
import org.springframework.web.reactive.function.client.WebClient;

import reactor.core.publisher.Mono;

@Component
class HttpFulfillmentClient implements FulfillmentClient {

    private final WebClient webClient;

    HttpFulfillmentClient(
            @Qualifier("fulfillmentWebClient") WebClient webClient) {
        this.webClient = webClient;
    }

    @Override
    public Mono<String> deliveryStatus(String orderId) {
        return webClient.get()
            .uri("/deliveries/{id}/status", orderId)
            .retrieve()
            .bodyToMono(DeliveryStatusResponse.class)
            .map(DeliveryStatusResponse::status);
    }
}
~~~

`DeliveryStatusResponse` is a hypothetical DTO matching JSON from the Fulfillment API. Production code must also configure timeouts, HTTP error mapping, and retries per contract.

**Why use `Mono.deferContextual` inside the filter?** Because the filter attaches to **each subscription's** pipeline rather than reading a global variable when the `WebClient` bean is constructed. A single `WebClient` singleton can thus execute concurrent requests carrying distinct `requestId` values.

Use `headers.set(...)` instead of appending with `header(...)` when the goal is **a single final value**, preventing duplicate headers if the initial request already had `X-Request-ID`. Explicitly decide precedence between caller headers and web-boundary values.

### Avoid "Forwarding the Entire Context"

Send only explicitly allowed headers. Reactor Context can hold security/transaction objects or runtime-internal tokens; never serialize the entire context to JSON, headers, or logs. For distributed tracing across services, consider W3C `traceparent`/`tracestate` managed by observability tooling, alongside `X-Request-ID` as an additional business correlation ID.

## 8. Context Survives Scheduler Hops; `ThreadLocal` Does Not by Default

Example using `publishOn` to switch schedulers:

~~~java
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;
import reactor.util.context.Context;

Mono<String> pipeline =
    Mono.deferContextual(ctx ->
        Mono.just(ctx.<String>get(RequestContextKeys.REQUEST_ID))
    )
    .publishOn(Schedulers.boundedElastic())
    .map(value -> value + "-done")
    .contextWrite(Context.of(
        RequestContextKeys.REQUEST_ID, "it-456"
    ));

// Result: "it-456-done".
~~~

Reactor Context travels with the subscription, so `publishOn`/`subscribeOn` within **the same Reactor pipeline** preserves context. By contrast, a `ThreadLocal` in an imperative library does not automatically follow onto worker threads.

### 8.1. Context Propagation and Micrometer

In modern Spring Boot/WebFlux stacks, observability can use Micrometer Context Propagation to bridge certain `ThreadLocal` values with Reactor Context. Depending on Reactor versions and dependencies, mechanisms such as `Hooks.enableAutomaticContextPropagation()` and `contextCapture()` exist.

Understand their limits:

- They work only per **supported mechanism/version and registered `ThreadLocalAccessor`**; enabling hooks does not mean every `ThreadLocal` bridges automatically.
- `contextCapture()` snapshots bridged `ThreadLocal` values at the appropriate point into Reactor Context; it does not carry data automatically across HTTP or Kafka.
- Automatic context propagation aids tracing/logging; it **does not replace** proper context key design, subscription scoping, and ownership.
- Enabling a global hook in a single test can affect the whole suite sharing the JVM. Prefer application-level config or a unified test harness rather than toggling global hooks ad hoc in parallel tests.

For critical business values, prefer explicit `deferContextual` or passing explicit value objects rather than relying on MDC side effects.

### 8.2. Logging: Do Not Treat MDC as the Source of Truth

When you simply need `requestId` in logs, the service in Section 6 logs the value read directly from `ContextView`. If logging frameworks must attach trace IDs automatically on every line, configure observability/context propagation properly and verify it with dedicated tests. Do not conclude context was lost just because MDC is empty, nor assume context is intact merely because the thread name did not change.

## 9. When Context Gets Lost or Fails to Propagate

Cases to watch carefully:

| Situation | What can happen | How to handle |
| --- | --- | --- |
| Calling `subscribe()` inside a service | Creates a detached subscription outside request errors/cancellation/context | Return and compose publishers; pass metadata explicitly if truly detached |
| `CompletableFuture` or third-party callbacks | Non-Reactor callbacks may not retain subscriber context | Pass metadata explicitly as arguments/structs or bridge intentionally |
| `ExecutorService.submit(...)` | `ThreadLocal` is not copied automatically; Reactor Context does not reach runnables | Pass correlation ID explicitly or use verified propagation adapters |
| `Sinks.Many` events handled by another subscriber | Consumers have their own subscriptions and contexts | Embed correlation ID in the event or populate context at the target subscriber |
| Kafka / HTTP over network | Context exists only inside the current reactive process | Write outbound headers, verify them, and reconstruct context inbound |
| `cache()`/`share()` on context-dependent sources | Work/responses can be shared across requests depending on operator/lifetime | Avoid caching request-scoped data without isolated keys |
| Saving `ContextView` in a static field | Cross-request metadata leakage | Keep data strictly within subscription scope |
| Mutating `System.setProperty`/MDC in parallel tests | Process/thread-wide state contamination | Use per-test contexts and strict test isolation |

### Antipattern Example: Detached `subscribe()` Outside the Request Flow

~~~java
Mono<Void> process(String orderId) {
    auditService.writeAudit(orderId).subscribe(); // Wrong for guaranteed flows.
    return repository.markProcessed(orderId);
}
~~~

The risk goes beyond "context might get lost": audit errors bypass responses and tests, cancellation ignores the audit task, and transaction/execution ordering can break. Better:

~~~java
Mono<Void> process(String orderId) {
    return auditService.writeAudit(orderId)
        .then(repository.markProcessed(orderId));
}
~~~

If true fire-and-forget semantics are required, use a queue/outbox with explicit lifecycle and retries rather than calling `subscribe()` and assuming delivery is guaranteed.

## 10. Reactor Context and Spring Reactive Transactions

Reactive transactions in Spring typically rely on Reactor Context to bind transaction state to the subscription. This differs sharply from imperative models that rely on `ThreadLocal`.

| Stack | Technology | Transaction context | Testing conditions |
| --- | --- | --- | --- |
| Imperative JDBC/JPA | `DataSourceTransactionManager`/JPA transaction manager | Typically thread-bound | Test with matching thread/transaction; never block event loop with JDBC |
| Reactive R2DBC | `R2dbcTransactionManager`/reactive transaction manager | Bound via Reactor Context | Pipeline subscribed, un-detached, reactive driver used |
| Reactive MongoDB or other reactive stores | Corresponding reactive transaction manager | Per reactive context/provider | Verify real provider transaction support |
| Kafka broker + outbound HTTP | Do not share DB transaction automatically | Message headers/metadata | Use outbox, idempotency, and retries rather than assuming distributed rollback |

Example service using reactive repositories and `TransactionalOperator`:

~~~java
import org.springframework.stereotype.Service;
import org.springframework.transaction.reactive.TransactionalOperator;

import reactor.core.publisher.Mono;

@Service
class ReactiveOrderCommandService {

    private final ReactiveOrderRepository orders;
    private final ReactiveOutboxRepository outbox;
    private final TransactionalOperator tx;

    ReactiveOrderCommandService(
            ReactiveOrderRepository orders,
            ReactiveOutboxRepository outbox,
            TransactionalOperator tx) {
        this.orders = orders;
        this.outbox = outbox;
        this.tx = tx;
    }

    Mono<Order> create(Order draft) {
        return orders.save(draft)
            .flatMap(saved ->
                outbox.save(OutboxEvent.forOrder(saved))
                    .thenReturn(saved)
            )
            .as(tx::transactional);
    }
}
~~~

This snippet is a design skeleton; define `Order`, repositories, entities, and R2DBC configuration accordingly. Both operations must use the same reactive transaction manager and compatible resources/connections to share a transaction; `TransactionalOperator` does not enroll arbitrary databases or brokers into a distributed transaction.

**Do not do the following:**

- Wrap a reactive pipeline in an imperative/JPA `@Transactional` manager and expect R2DBC connections to join automatically.
- Insert `block()` on a WebFlux event-loop thread to wait for JDBC/HTTP responses; this causes starvation or blocking exceptions.
- Fork off with `subscribe()` inside a transaction assuming the transaction covers that branch.
- Read `requestId` from Reactor Context assuming it is automatically persisted in DB audit rows: write it explicitly when required by contract.

To verify real commit/rollback, use PostgreSQL Testcontainers with matching R2DBC config and read state from a reactive connection after the publisher completes. For Kafka paths, an outbox persisted in the same DB transaction plus a separate publisher is far easier to guarantee than treating `repository.save()` and `KafkaSender.send()` as a single atomic transaction.

## 11. Propagating Correlation IDs Through Kafka and Restoring Context

An HTTP request subscription does not survive across a Kafka broker. Kafka stores **record bytes and headers**, not internal Reactor `Context`. Producers must attach allowed correlation IDs to metadata. When a consumer receives a record, it starts a **new processing subscription** and can repopulate context from validated headers.

Diagram:

~~~mermaid
flowchart LR
    A["HTTP Request Context: it-789"] --> B["OrderService"]
    B --> C["Outbox with correlationId"]
    C --> D["Kafka Producer: header X-Request-ID"]
    D --> E[("Kafka Topic")]
    E --> F["Consumer reads header"]
    F --> G["New Reactor Context: it-789"]
    G --> H["Reactive handler / WebClient"]
~~~

Reactor Kafka pseudocode example:

~~~java
Flux<Void> processRecords(KafkaReceiver<String, OrderEvent> receiver) {
    return receiver.receive()
        .concatMap(record -> {
            String requestId = readAndValidateRequestId(
                record.headers()
            );

            return handler.process(record.value())
                .contextWrite(ctx -> ctx.put(
                    RequestContextKeys.REQUEST_ID, requestId
                ))
                .doOnSuccess(ignored ->
                    record.receiverOffset().acknowledge()
                );
        });
}
~~~

This is **conceptual code needing concrete types, imports, exception policy, and consumer config**; real APIs may handle acknowledgment differently. `KafkaReceiver.receive()` returns a `Flux` of records, while this method returns `Flux<Void>` solely to depict sequential processing. Never copy raw `headers()` blindly into Context assuming trust: parse, length-bound, and validate metadata provenance.

**Design decisions required separately:** should failed records be acked? Acking too early loses messages; never acking while retrying forever stalls the pipeline. Retry/DLQ policies, offset commits, idempotency, and ordering must be defined by business rules and tested on a real Kafka broker when within test scope.

When a test producer injects an event into Kafka Testcontainers, the input record itself is fixture setup; the consumer writing to the DB or calling an HTTP stub is the **output** to assert. Do not cite test-thread context as proof the consumer received the ID; verify the actual record headers and downstream processing.

## 12. Direct Testing with `StepVerifier`

`reactor-test` provides `StepVerifier` to verify publishers, including Reactor Context. This is a fast test layer before booting Spring, Docker, or brokers.

### 12.1. Context Populated via `contextWrite`

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;
import reactor.test.StepVerifier;
import reactor.util.context.Context;

class RequestContextOperatorTest {

    @Test
    void readsRequestIdEvenAfterSchedulerSwitch() {
        Mono<String> value =
            Mono.deferContextual(ctx ->
                Mono.just(ctx.<String>get(
                    RequestContextKeys.REQUEST_ID
                ))
            )
            .publishOn(Schedulers.boundedElastic())
            .map(requestId -> requestId + "-ok")
            .contextWrite(Context.of(
                RequestContextKeys.REQUEST_ID, "it-001"
            ));

        StepVerifier.create(value)
            .expectNext("it-001-ok")
            .verifyComplete();
    }

    @Test
    void differentSubscriptionsCanUseDifferentContext() {
        Mono<String> source = Mono.deferContextual(ctx ->
            Mono.just(ctx.getOrDefault(
                RequestContextKeys.REQUEST_ID, "missing"
            ))
        );

        StepVerifier.create(
            source.contextWrite(Context.of(
                RequestContextKeys.REQUEST_ID, "request-A"
            ))
        ).expectNext("request-A").verifyComplete();

        StepVerifier.create(
            source.contextWrite(Context.of(
                RequestContextKeys.REQUEST_ID, "request-B"
            ))
        ).expectNext("request-B").verifyComplete();
    }
}
~~~

Both subscriptions share `source` yet receive distinct contexts. This provides useful protection against storing `requestId` in mutable static or singleton fields.

### 12.2. Initial Context from `StepVerifierOptions`

To verify a publisher receives context from its subscriber without embedding `contextWrite` directly in production-shaped chains:

~~~java
import reactor.test.StepVerifier;
import reactor.test.StepVerifierOptions;
import reactor.util.context.Context;

Mono<String> source = Mono.deferContextual(ctx ->
    Mono.just(ctx.get(RequestContextKeys.REQUEST_ID))
);

StepVerifier.create(
    source,
    StepVerifierOptions.create()
        .withInitialContext(Context.of(
            RequestContextKeys.REQUEST_ID, "it-from-test"
        ))
)
.expectNext("it-from-test")
.verifyComplete();
~~~

This fits unit/component tests of reactive methods expecting Reactor Context. However, it **does not prove** `WebFilter` actually injects the ID or `WebClient` sends the HTTP header. Test those boundaries at the appropriate layers.

### 12.3. Testing Error Paths and Cancellation

~~~java
StepVerifier.create(
    Mono.deferContextual(ctx ->
        Mono.error(new IllegalStateException(
            "request=" + ctx.get(RequestContextKeys.REQUEST_ID)
        ))
    ).contextWrite(Context.of(
        RequestContextKeys.REQUEST_ID, "it-error"
    ))
)
.expectErrorMatches(error ->
    error instanceof IllegalStateException
    && error.getMessage().contains("it-error")
)
.verify();
~~~

In real applications, **never expose request IDs or sensitive data carelessly in public error messages**. This snippet merely demonstrates that error signals still arise inside a context-bearing pipeline.

Cancellation is also a valid termination signal. Use `doFinally(signalType -> ...)` to observe `CANCEL`, `ON_ERROR`, and `ON_COMPLETE` when cleanup or logging is needed, without expecting JUnit teardown to run if the whole JVM is killed.

## 13. `WebTestClient`: Verifying Context at the Web Boundary

`WebTestClient` can dispatch requests to test-bound WebFlux handlers/controllers or to a real HTTP server, depending on setup. With `@WebFluxTest`, it usually tests the WebFlux slice **without opening a TCP port for the SUT**.

Example probe endpoint dedicated to verifying `RequestIdWebFilter` sets context:

~~~java
import java.util.Map;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Mono;

@RestController
class ContextProbeController {

    @GetMapping("/context-probe")
    Mono<Map<String, String>> contextProbe() {
        return Mono.deferContextual(ctx ->
            Mono.just(Map.of(
                "requestId",
                ctx.getOrDefault(
                    RequestContextKeys.REQUEST_ID, "missing"
                )
            ))
        );
    }
}
~~~

WebFlux slice test:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.reactive.WebFluxTest;
import org.springframework.context.annotation.Import;
import org.springframework.test.web.reactive.server.WebTestClient;

@WebFluxTest(controllers = ContextProbeController.class)
@Import(RequestIdWebFilter.class)
class RequestIdWebFilterTest {

    @Autowired WebTestClient client;

    @Test
    void forwardsRequestHeaderIntoReactorContext() {
        client.get()
            .uri("/context-probe")
            .header("X-Request-ID", "it-web-123")
            .exchange()
            .expectStatus().isOk()
            .expectHeader()
                .valueEquals("X-Request-ID", "it-web-123")
            .expectBody()
            .jsonPath("$.requestId")
                .isEqualTo("it-web-123");
    }
}
~~~

`@Import(RequestIdWebFilter.class)` explicitly selects the filter under test. If Spring Security is on the test context, requests must also satisfy authentication/authorization rules. Avoid duplicate filter registration from scanning and explicit imports in real configuration.

**Test scope:** proves the request header passes through `WebFilter` into the Reactor Context observed by the controller. Does not prove outbound HTTP headers, R2DBC queries, or Kafka headers. Keep real adapters and test those boundaries with stubs/containers.

## 14. Testing Outbound `WebClient` with an HTTP Stub

To verify correlation IDs actually go out over HTTP, run the real `HttpFulfillmentClient` with the filtered `WebClient` from Section 7, pointing `clients.fulfillment.base-url` to a dynamic-port HTTP stub. Do not replace `FulfillmentClient` itself with Mockito in this test, as that bypasses filters and serialization.

One approach using WireMock:

~~~java
// Pseudocode: stub started before Spring context resolves baseUrl.
stub.stubFor(get(urlEqualTo("/deliveries/ORD-123/status"))
    .willReturn(okJson("""
        {"status":"READY"}
        """)));

// Calling the client within a Reactor subscription carrying context:
Mono<String> status = fulfillmentClient
    .deliveryStatus("ORD-123")
    .contextWrite(Context.of(
        RequestContextKeys.REQUEST_ID, "it-http-123"
    ));

StepVerifier.create(status)
    .expectNext("READY")
    .verifyComplete();

// Assert at the HTTP stub:
stub.verify(1, getRequestedFor(
    urlEqualTo("/deliveries/ORD-123/status")
).withHeader("X-Request-ID", equalTo("it-http-123")));
~~~

This is **illustrative code** needing WireMock imports, server setup/teardown, and version-appropriate bean wiring. When testing retry policies, the stub can return `503` then `200` via scenarios; assert request counts and timeouts. Never use a fixed `Thread.sleep(...)` to guess when an async call finished: `StepVerifier.verifyComplete()` awaits publisher completion per contract, bounded by a test timeout to avoid hanging forever.

### Dynamic Configuration in Spring TestContext

~~~java
@DynamicPropertySource
static void fulfillmentUrl(DynamicPropertyRegistry registry) {
    registry.add(
        "clients.fulfillment.base-url",
        fulfillmentStub::baseUrl
    );
}
~~~

`fulfillmentStub` must be started **before** Spring constructs the outbound client needing the URL; align JUnit extension lifecycles, `@BeforeAll`, and context loading. If a stub is shared across methods/classes, reset its request journal at the right scope rather than resetting the whole server while parallel tests run.

With `@SpringBootTest(RANDOM_PORT)`, `WebTestClient` can call a real HTTP server; with `@WebFluxTest`, handlers usually run in-process. Pick the setup matching what you want to prove.

## 15. Databases, Kafka, and CI Boundaries

In integration testing, Reactor Context is **one part** of end-to-end path quality. Also design fixtures, transactions, and environment isolation.

### 15.1. PostgreSQL and R2DBC Testcontainers

If a service uses R2DBC reactive repositories, configure the R2DBC connection to PostgreSQL Testcontainers properly. Do not assume JDBC's `spring.datasource.url` automatically configures `spring.r2dbc.url`; they are two separate connection paths. Exact service-connection mechanisms and dependency/test setup depend on Spring Boot and Testcontainers versions.

When testing transactions:

1. Create fixtures with unique customer/order IDs, committed and visible to reactive connections.
2. Invoke real WebFlux HTTP or real reactive service beans, ensuring the publisher is subscribed.
3. Verify committed/rolled-back rows and outbox rows with appropriate queries.
4. Clean up only rows owned by the test, or tear down an isolated DB/schema.
5. Never put reactive transaction rollback on a JUnit method expecting it to undo an HTTP server transaction running on another subscription.

### 15.2. Kafka Does Not Share Reactor Context with Consumers

With Kafka Testcontainers, verify producer headers, topic/key/payload, and that the consumer creates context for its new flow. Use a unique `eventId` per test, isolated consumer group IDs, and clear offset policies. `requestId` aids observability and never suffices for idempotency or event uniqueness.

### 15.3. Parallelism and Cleanup

| Resource | Recommended isolation | Avoid |
| --- | --- | --- |
| HTTP request context | Per-request/subscription ID | Static mutable fields on singleton services |
| `WebClient` request | Header built from subscription context | Reading `ThreadLocal` assuming it works on all schedulers |
| R2DBC fixture | Unique request key/schema/DB | `DELETE`/`TRUNCATE` of other tests' data |
| Kafka event | Unique `eventId`, group/topic, or namespace | Reusing old groups/offsets and reading stale records |
| WireMock journal | Dedicated stub or filter by correlation header | `resetAll()` on a shared stub used in parallel |
| Reactive background work | Compose publisher or lifecycle-managed queue/outbox | Unmonitored fire-and-forget `subscribe()` |
| CI job resources | `runId` and fallback/TTL cleanup | Relying on `@AfterEach` always running if a runner is killed |

## 16. Common Pitfalls and Diagnostics

| Symptom | Possible cause | Useful check |
| --- | --- | --- |
| `requestId=missing` inside service | `contextWrite` placed on the wrong side or omitted from subscription | `StepVerifier` with `withInitialContext`; check operator order |
| WebFlux response has ID yet `WebClient` omits header | Set response header only; forgot outbound filter | WireMock verification of actual outbound request headers |
| Context works in isolation yet mixes under concurrency | Stored ID in static field or misused `ThreadLocal` | Two concurrent requests with distinct IDs |
| ID missing in MDC after `publishOn` | MDC/`ThreadLocal` not bridged | Read via `deferContextual` to distinguish Context from MDC |
| Errors swallowed on external API calls | Detached `subscribe()` instead of composition | `StepVerifier` checking terminal error |
| `WebClient` never hits stub | Wrong endpoint, wrong bean injected, unsubscribed publisher | Inspect bean config; verify stub; `StepVerifier` |
| DB query never runs | `Mono`/`Flux` created without subscribing | Subscribe via `StepVerifier`/`WebTestClient`; no `block()` in production |
| Partial transaction commit | Detached `subscribe()` or missing reactive transaction manager | Testcontainers PostgreSQL; inject fault between two writes |
| Kafka consumer lacks correlation ID | Forgot to write/read Kafka header or forgot new `contextWrite` | Verify producer headers and consumer output |
| Suite flakes when run in parallel | Shared stub journal/fixture/context cache | Unique IDs, resource scoping, explicit cleanup |
| Trace ID empty in logs | Context propagation/`ThreadLocalAccessor` unconfigured | Compare explicit logging from `ContextView` against MDC |
| Publisher test hangs | Infinite stream or missing timeout/cancellation | Use `StepVerifier.thenCancel()`, timeouts, lifecycle cleanup |

### Boundary-by-Boundary Diagnostic Method

1. Confirm HTTP input carries a valid `X-Request-ID` or the filter generates a new one.
2. In `WebFilter`, verify the response header and ensure `contextWrite` wraps the right publisher.
3. In controllers/services, use `Mono.deferContextual` and write a test proving the same ID arrives.
4. In `WebClient`, verify the request header on the HTTP stub.
5. In the DB, read persisted results from another connection after commit if needed.
6. In Kafka, assert real record headers, then start a processing subscription carrying reconstructed context.
7. Run two concurrent requests with different IDs to expose cross-request leakage.
8. Inspect error/timeout/cancellation reports; never catch and ignore all exceptions just to turn CI green.

## 17. Practice Exercise: Tracing an Order Through WebFlux

An application handles `POST /orders`, writes order and outbox via R2DBC/PostgreSQL, calls the Fulfillment API via `WebClient`, publishes `OrderCreated` to Kafka, and another consumer records delivery status. Every request must carry `X-Request-ID` and every external call and event must be traceable.

**Tasks:**

1. Write a `WebFilter` validating/generating the correlation ID, writing it into Reactor Context, and setting the response header.
2. Write a service using `Mono.deferContextual` to log the request ID and compose `repository.save` with `WebClient` **without calling `subscribe()` manually**.
3. Write an `ExchangeFilterFunction` adding the ID to outbound HTTP headers without forwarding the entire Context.
4. Write a `StepVerifier` test verifying the ID across `publishOn` and across separate subscriptions with distinct IDs.
5. Write a `@WebFluxTest`/`WebTestClient` test verifying the header reaches the controller via Context.
6. Write an HTTP stub integration test verifying the real outbound `X-Request-ID` header.
7. For Kafka Testcontainers, describe how to write the correlation ID to record headers and restore Context in the new consumer subscription.
8. Prove the order/outbox transaction commits and rolls back cleanly over R2DBC PostgreSQL, without claiming the DB transaction can roll back sent Kafka records.
9. Run two requests in parallel with distinct IDs and assert zero cross-talk at the HTTP stub or Kafka headers.

### Solution Guide

| Step | Expected design |
| --- | --- |
| Web boundary | Local `requestId`, validate/normalize, `chain.filter(exchange).contextWrite(...)` |
| Service | `Mono.deferContextual`, compose publishers, and propagate errors |
| Outbound HTTP | `WebClient` filter `Mono.deferContextual` → `ClientRequest.headers.set(...)` |
| Operator test | `StepVerifier`, two distinct contexts, no global mutable state |
| Web test | `WebTestClient` asserting response header and body ID |
| HTTP test | WireMock/HTTP stub verifying header/path and retry behavior |
| Messaging | Producer record header; consumer parses then `contextWrite` on new pipeline |
| DB transaction | Reactive transaction manager/`TransactionalOperator`, PostgreSQL Testcontainers |
| CI | Unique fixture IDs, unique Kafka group IDs, bounded timeouts, scoped cleanup |

**Reasoning check:** does a `StepVerifier` test proving `Mono.deferContextual` reads `requestId` suffice to conclude the Fulfillment system receives the matching HTTP header? **No.** Outbound propagation is only verified when the real adapter sets the header and an HTTP stub verifies the request over the network.

## 18. Review Checklist for Reactor Context in Integration Tests

- [ ] Distinguishes Reactor Context from `ThreadLocal`, MDC, `ServerWebExchange`, and HTTP/Kafka headers.
- [ ] Keeps metadata small and scoped without unintended secrets or mutable fixtures.
- [ ] Places `contextWrite` on the right side so upstream operators can read it.
- [ ] Reads via `deferContextual` at subscription time rather than global mutable state.
- [ ] `WebFilter` normalizes request IDs and validates client-supplied inputs.
- [ ] Services/controllers return and compose `Mono`/`Flux` without uncontrolled fire-and-forget `subscribe()`.
- [ ] `WebClient` has a filter translating only allowed metadata into HTTP headers.
- [ ] Does not assume Context propagates automatically across the network, Kafka, or detached subscriptions.
- [ ] Kafka consumer reconstructs Context after validating record headers.
- [ ] With Spring Security Reactive, never treats client headers as proof of authorization.
- [ ] With reactive transactions, dependencies use compatible reactive transaction managers and drivers.
- [ ] Never calls `block()` on the WebFlux event loop "just to be sure".
- [ ] `StepVerifier` checks context, errors, schedulers, and cancellation where relevant.
- [ ] `WebTestClient` verifies `WebFilter`/controllers; HTTP stubs verify outbound `WebClient`.
- [ ] PostgreSQL/Kafka Testcontainers cover boundaries requiring real interactions.
- [ ] Parallel requests never mix IDs, fixtures, or stub journals.
- [ ] Defines timeouts, cleanup, and resource teardown strategies when CI fails.

**Core principle:** Reactor Context is **subscription-scoped** metadata that preserves values across reactive chains, even across scheduler hops. Yet it is not a network header, not an authentication mechanism, and does not automatically cross into a new subscription. For reliable integration tests, verify each step in turn: context set at the web boundary, read inside the pipeline, explicitly forwarded over HTTP/Kafka, and reconstructed on the receiving side — while verifying databases, transactions, fixtures, and side effects at their real boundaries.
