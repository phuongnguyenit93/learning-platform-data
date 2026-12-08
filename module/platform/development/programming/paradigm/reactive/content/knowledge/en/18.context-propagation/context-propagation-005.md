# Propagating request tracking IDs across child streams and execution boundaries

A request in a reactive application typically flows through multiple steps: receiving an HTTP request, reading data, calling dependent services, switching to another scheduler, writing an audit record, and returning a response. When an error or latency occurs, operations teams need to know which logs and operations belong to the same request.

A tracking ID (correlation ID or trace ID) provides this link. In Project Reactor, the appropriate way to carry metadata along a subscription is **Reactor Context**. Context is bound to the subscriber and subscription, so it can travel with signals across operators and scheduler boundaries without depending on the current thread.

This lesson explains how to place a tracking ID into Context at the request boundary, read it in inner Publishers, preserve it across `publishOn` and `flatMap`, integrate with ThreadLocal-based logging, and test context propagation.

Types such as `Order`, `OrderView`, `Inventory`, `UserProfile`, and the clients in the examples are illustrative domain types defined by the application; code snippets focus on Context handling and may require additional imports depending on the project.

## 1. Why is propagating a tracking ID needed?

Suppose a request creates the following pipeline:

~~~mermaid
flowchart LR
    A["HTTP request"] --> B["Load order"]
    B --> C["Load customer"]
    C --> D["Check inventory"]
    D --> E["Write audit"]
    E --> F["HTTP response"]
~~~

Each step may run on a different thread or invoke an inner Publisher. If logs only record the thread name, finding lines belonging to the same request becomes difficult. If each method generates a new ID, logs are no longer linked together.

A tracking ID generated or accepted at the application ingress boundary and propagated through the entire pipeline helps:

- Correlate logs from multiple processing steps into one request flow.
- Locate slow operations or failures within a specific request.
- Forward metadata to called clients or services when required by the protocol.
- Avoid passing technical parameters through every business method signature.
- Distinguish concurrent subscriptions even when they interleave on the same scheduler.

A tracking ID is processing metadata. It usually fits Context better than becoming a field in every business object.

## 2. Reactor Context is bound to a subscription

Reactor Context is an immutable key-value structure bound to the subscriber. It is used to propagate metadata through a pipeline, such as trace ID, tenant ID, or observability information.

A few characteristics to remember:

- Context belongs to a subscription, not to a thread.
- Each subscription has its own Context; two concurrent requests do not overwrite each other's Context.
- Context is immutable. Operations such as `put` create a new Context rather than mutating the existing object.
- Context can traverse Reactor operators and scheduler boundaries.
- Context does not automatically become `ThreadLocal` or MDC.
- Context should hold small, stable metadata; it should not be used to store large business objects.

You can define a shared key:

~~~java
final class TraceContext {
    static final String TRACE_ID = "app.traceId";

    private TraceContext() {}
}
~~~

Namespaced key names are recommended to reduce the risk of colliding with keys from other libraries or modules. In larger systems, keys can be grouped in a constants class or use a custom key type following application conventions.

## 3. Putting trace ID into Context at the request boundary

At the HTTP layer, the tracking ID may be read from a header sent by a gateway or newly generated if the request does not have one. Incoming headers must be validated for length and allowed characters before being used in logs.

Example with Spring WebFlux `WebFilter`:

~~~java
import java.util.UUID;
import org.springframework.web.server.ServerWebExchange;
import org.springframework.web.server.WebFilter;
import org.springframework.web.server.WebFilterChain;
import reactor.core.publisher.Mono;

final class TraceIdWebFilter implements WebFilter {
    @Override
    public Mono<Void> filter(
            ServerWebExchange exchange,
            WebFilterChain chain) {

        String supplied = exchange.getRequest()
            .getHeaders()
            .getFirst("X-Request-Id");

        String traceId = isValid(supplied)
            ? supplied
            : UUID.randomUUID().toString();

        exchange.getResponse()
            .getHeaders()
            .set("X-Request-Id", traceId);

        return chain.filter(exchange)
            .contextWrite(context ->
                context.put(TraceContext.TRACE_ID, traceId)
            );
    }

    private boolean isValid(String value) {
        return value != null
            && value.length() <= 128
            && value.matches("[A-Za-z0-9._-]+");
    }
}
~~~

`contextWrite` puts the trace ID into the Context of the subscription handling the request. Operators upstream of this boundary can read that value. Returning the response header lets the client and server logs reference the same ID.

In an environment with a trusted gateway, clearly specify which component is allowed to supply the trace ID. Do not trust an arbitrary header from the Internet if that value could contain control characters, sensitive data, or cause confusion when querying logs. You can replace it with a server-generated trace ID or use a tracing standard managed by infrastructure.

## 4. Reading Context with deferContextual

To read Context, use `deferContextual`. The function receives a `ContextView`, which can only read keys currently present in the subscription:

~~~java
import reactor.core.publisher.Mono;

Mono<String> currentTraceId = Mono.deferContextual(contextView ->
    Mono.just(contextView.get(TraceContext.TRACE_ID))
);
~~~

`deferContextual` defers reading until subscription time. Thus, each subscription can receive its own trace ID.

`getOrDefault` can be used when metadata is optional:

~~~java
Mono<String> currentTraceId = Mono.deferContextual(contextView ->
    Mono.just(
        contextView.getOrDefault(TraceContext.TRACE_ID, "trace-missing")
    )
);
~~~

If the trace ID is required, use `get` to detect missing configuration early. If it may be absent in certain internal call paths, use `getOrEmpty` or `getOrDefault` and define clear fallback behavior.

Do not read Context when constructing the pipeline using a global variable or store the value in a static field. A pipeline can be reused across many subscriptions; values must be read within the corresponding subscription.

## 5. Context accompanies inner Publishers

When a step creates an inner Publisher using `flatMap`, the subscriber's Context is propagated to the inner execution. Thus, the inner Publisher can use `deferContextual` to retrieve the same trace ID without adding parameters to the mapper.

~~~java
Mono<OrderView> loadOrderView(String orderId) {
    return orderRepository.findById(orderId)
        .flatMap(order ->
            Mono.deferContextual(contextView -> {
                String traceId =
                    contextView.get(TraceContext.TRACE_ID);

                return inventoryClient.check(order.productId())
                    .flatMap(stock ->
                        auditClient.record(
                            traceId,
                            order.id(),
                            stock.available()
                        ).thenReturn(new OrderView(order, stock))
                    );
            })
        );
}
~~~

The `flatMap` mapper creates an inner Publisher per order. `deferContextual` reads Context when the inner Publisher is subscribed to. The inventory check and audit recording steps can use the same trace ID.

Context can be read at multiple layers if needed:

~~~java
Mono<Order> findOrder(String orderId) {
    return Mono.deferContextual(contextView -> {
        String traceId = contextView.get(TraceContext.TRACE_ID);
        log.debug("trace={} load order={}", traceId, orderId);
        return orderRepository.findById(orderId);
    });
}
~~~

However, avoid repeating Context reads and logging in every method. Place instrumentation at meaningful boundaries: receiving requests, calling external services, key data operations, and error handling. Context helps carry metadata; it does not require every business function to know about tracing.

## 6. Context persists across publishOn and subscribeOn

`publishOn` moves processing of subsequent operators to the specified scheduler. `subscribeOn` affects where the subscription process and source requests begin executing. These two operators can cause signals to be handled on different threads, yet Reactor Context remains attached to the subscriber.

~~~java
Mono<String> result = Mono.deferContextual(contextView -> {
        String traceId = contextView.get(TraceContext.TRACE_ID);
        return Mono.fromCallable(() -> blockingLookup(traceId));
    })
    .subscribeOn(Schedulers.boundedElastic())
    .publishOn(Schedulers.parallel())
    .map(value -> "result=" + value);
~~~

In the example, `deferContextual` reads Context when the subscription runs. Blocking work moves to `boundedElastic`; processing after `publishOn` moves to `parallel`. Switching threads does not lose keys in Reactor Context.

Two concepts must be distinguished:

- **Reactor Context:** metadata bound to a subscription, readable via `deferContextual`.
- **ThreadLocal:** data bound to the current thread, valid only on the thread where it was set unless a separate propagation mechanism exists.

If code calls `MDC.get("traceId")` after a `publishOn`, the value may be missing or may be a stale value from thread reuse. Reactor Context remaining intact does not mean ThreadLocal is automatically restored as well.

## 7. Placement of contextWrite is critical

Context propagates from the downstream subscriber upstream. `contextWrite` creates the Context seen by upstream operators. Therefore, its position in the operator chain determines where the key can be read.

The standard pattern is placing `contextWrite` at the end of the returned pipeline:

~~~java
Mono<String> pipeline = Mono.deferContextual(contextView ->
        Mono.just(contextView.get(TraceContext.TRACE_ID))
    )
    .map(traceId -> "trace=" + traceId)
    .contextWrite(context ->
        context.put(TraceContext.TRACE_ID, "req-42")
    );
~~~

Here, `deferContextual` sits upstream of `contextWrite`, so it sees `req-42`.

Conversely, a `contextWrite` placed before a downstream operator does not automatically make Context appear inside that operator's callback. Read the operator chain in subscription order: Context flows from the end of the chain toward the start, not downward like a data element.

You can visualize this as:

~~~text
Subscriber
   |
   v
contextWrite(put traceId)   -- creates Context for upstream
   |
   v
map(...)
   |
   v
deferContextual(...)        -- reads traceId
   |
   v
Source
~~~

When multiple `contextWrite` operators exist, the one closer to the subscriber can add or override keys seen by upstream. If two layers share a key, establish clear ownership rules so one layer does not unintentionally alter another layer's trace ID.

## 8. Context and ThreadLocal/MDC in logging

Many logging libraries obtain metadata from MDC, which is based on ThreadLocal. Reactor Context does not automatically update MDC in every configuration. There are two common approaches.

### Explicit approach: read Context at the logging site

For a specific logging callback, you can read Context from `Signal` and set MDC for the scope of that callback. You must restore or remove the value after logging because threads may be reused:

~~~java
import org.slf4j.MDC;
import reactor.core.publisher.Signal;

static void logWithTrace(Signal<?> signal) {
    if (!signal.isOnNext()) {
        return;
    }

    String traceId = signal.getContextView()
        .getOrDefault(TraceContext.TRACE_ID, "trace-missing");

    String previous = MDC.get("traceId");
    MDC.put("traceId", traceId);
    try {
        log.info("Received result {}", signal.get());
    } finally {
        if (previous == null) {
            MDC.remove("traceId");
        } else {
            MDC.put("traceId", previous);
        }
    }
}
~~~

The helper can be attached to the pipeline:

~~~java
Mono<Order> order = orderRepository.findById(orderId)
    .doOnEach(MyLogging::logWithTrace);
~~~

The callback above illustrates setting MDC just for that log statement. Do not set MDC and leave it present after the callback finishes, as another task may reuse the same thread and pick up the wrong trace ID.

### Integrated approach: Micrometer Context Propagation

In applications using Micrometer Context Propagation, accessors can be registered to map a ThreadLocal such as MDC into the Context Propagation mechanism. Reactor supports this integration in compatible versions; applications can enable automatic context propagation via `Hooks.enableAutomaticContextPropagation()` at startup.

Exact integration details depend on the Reactor version, Micrometer version, and registered accessors. Enable the hook only after configuring accessors and verifying ThreadLocal restoration scope. This is an application-level configuration and should not be toggled per request.

Even when using an automatic bridge, Reactor Context should remain the pipeline's primary metadata source. MDC is merely a temporary projection so the logging library can read metadata on the executing thread.

## 9. Propagating metadata to external services

Context does not automatically become an HTTP header on outgoing requests. If a target service needs the correlation ID, read Context and place the value into the request at the client boundary:

~~~java
Mono<Inventory> checkInventory(String productId) {
    return Mono.deferContextual(contextView -> {
        String traceId =
            contextView.get(TraceContext.TRACE_ID);

        return webClient.get()
            .uri("/inventory/{id}", productId)
            .header("X-Request-Id", traceId)
            .retrieve()
            .bodyToMono(Inventory.class);
    });
}
~~~

Here, `deferContextual` reads the tracking ID of the current subscription. `WebClient` receives the header explicitly. If the system uses a distributed tracing standard such as W3C Trace Context, use the corresponding tracing instrumentation to propagate `traceparent` and span context instead of inventing a custom header protocol.

Do not send internal metadata externally without care. Only transmit fields agreed upon in the service contract, avoiding placing tokens, credentials, or sensitive data into tracking headers.

## 10. Context in error handling and cancellation

Context remains useful when a pipeline enters an error-handling branch. You can read the trace ID inside `onErrorResume` to enrich logs or build a domain error carrying a correlation ID:

~~~java
Mono<Order> result = orderRepository.findById(orderId)
    .onErrorResume(error ->
        Mono.deferContextual(contextView -> {
            String traceId =
                contextView.getOrDefault(TraceContext.TRACE_ID, "unknown");

            log.error("trace={} failed to load order={}",
                traceId, orderId, error);

            return Mono.error(
                new OrderLoadException(traceId, orderId, error)
            );
        })
    );
~~~

Context does not convert errors into data, nor does it alter terminal signal rules. It only provides metadata for recording or deciding how to handle the situation.

When downstream cancels a subscription, upstream sources receive cancellation per protocol. Do not rely on an `onComplete` callback to observe all termination cases; cancellation is not a normal completion signal. If you need to observe completion, error, and cancellation, use `doFinally` to receive `SignalType`, combined with Context in an appropriate hook or by capturing the trace ID before starting work.

## 11. Testing Context with StepVerifier

`StepVerifier` supports verifying a subscription's Context. You can test that keys are set and read in the pipeline:

~~~java
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

@Test
void contextWritePropagatesTraceIdUpstream() {
    Mono<String> traceId = Mono.deferContextual(contextView ->
        Mono.just(contextView.get(TraceContext.TRACE_ID))
    ).contextWrite(context ->
        context.put(TraceContext.TRACE_ID, "req-42")
    );

    StepVerifier.create(traceId)
        .expectAccessibleContext()
        .contains(TraceContext.TRACE_ID, "req-42")
        .then()
        .expectNext("req-42")
        .verifyComplete();
}
~~~

You can verify Context is preserved in inner Publishers and across schedulers:

~~~java
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;
import reactor.test.StepVerifier;

@Test
void contextPreservedInInnerPublisherAcrossScheduler() {
    Mono<String> nested = Mono.just("order-1")
        .publishOn(Schedulers.parallel())
        .flatMap(orderId ->
            Mono.deferContextual(contextView ->
                Mono.just(
                    orderId + ":" +
                    contextView.get(TraceContext.TRACE_ID)
                )
            )
        )
        .contextWrite(context ->
            context.put(TraceContext.TRACE_ID, "req-99")
        );

    StepVerifier.create(nested)
        .expectNext("order-1:req-99")
        .verifyComplete();
}
~~~

The test verifies that the inner Publisher reads Context after `publishOn` shifts execution to another scheduler.

Additional scenarios worth testing:

- Each concurrent subscription receives its own trace ID.
- Missing required keys are detected according to the chosen policy.
- `contextWrite` overrides keys according to ownership rules.
- Inner Publishers created by `flatMap` read the parent subscription's Context.
- `publishOn` and `subscribeOn` do not lose Reactor Context.
- Outgoing headers to external services contain the correct tracking ID.
- MDC is restored or cleared after callbacks so values do not leak between tasks.
- Error branches record the right trace ID and cancellation is observed separately from completion.

## 12. Common design mistakes

| Practice | Consequence | Remedy |
|---|---|---|
| Using ThreadLocal as the sole storage for trace ID | Value may be lost or mixed up when switching threads. | Store metadata in Reactor Context; use a bridge when MDC is needed. |
| Placing `contextWrite` on the wrong side of an operator | `deferContextual` does not see the intended key. | Remember Context travels from downstream upstream. |
| Reading Context at pipeline assembly time instead of subscribe time | Multiple subscriptions may share a stale value. | Use `deferContextual` at the point where reading is needed. |
| Storing the entire request or session in Context | Retains large object graphs and extends data lifetime. | Store only IDs or small, immutable metadata. |
| Assuming Context automatically generates HTTP headers | Target services do not receive the correlation ID. | Map Context to headers at the client boundary. |
| Leaving MDC populated after a callback | Reused threads may carry stale trace IDs. | Restore or clear MDC inside `finally`. |
| Using a static trace ID for all requests | Concurrent requests have their logs merged. | Set a separate Context per subscription. |

## 13. Propagation design workflow

When adding a correlation ID to a Reactor application, you can implement it in this sequence:

1. Identify the boundary that creates or receives the trace ID, usually a WebFilter or message consumer.
2. Validate format and length if the ID originates externally.
3. Put the ID into Reactor Context using `contextWrite`.
4. Read the ID using `deferContextual` where calling services, recording audits, or writing logs.
5. Preserve Context across operators and schedulers; do not rely on thread names.
6. Translate to MDC or HTTP headers only at integration boundaries requiring that metadata.
7. Test concurrent subscriptions, inner Publishers, errors, and cancellation.
8. Monitor to ensure callbacks, subscriptions, and caches do not retain request context past its required lifetime.

In the reactive Java ecosystem, Reactor Context provides a way to propagate per-subscription metadata across child streams and execution boundaries. The correlation ID is set once at the request boundary, read at the steps that need it, and kept isolated across concurrent requests. By clearly separating Context from ThreadLocal, placing `contextWrite` properly, and testing propagation, tracing `Mono` and `Flux` pipelines becomes consistent without passing technical parameters through every business layer.
