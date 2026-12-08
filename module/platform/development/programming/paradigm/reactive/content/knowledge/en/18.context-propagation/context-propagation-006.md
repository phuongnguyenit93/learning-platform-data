# Connecting context with logging, security, and tracing

A reactive request may pass through multiple publishers, switch threads via schedulers, call external services, and combine results from several sources. When investigating an error or checking access permissions, the application needs to know which request, user, and trace those steps belong to. In synchronous applications, this information is often placed in `ThreadLocal`, such as logging's MDC or `SecurityContextHolder`. However, reactive pipelines do not guarantee that a request always runs on the same thread. Relying on `ThreadLocal` alone can drop correlation IDs, log against the wrong request, or read an incorrect security context.

Reactor provides Reactor Context to carry data along with a subscription. Context allows operators to read metadata such as request ID, tenant ID, or information needed by library integrations. Reactive Spring Security uses this mechanism to supply `SecurityContext`; Micrometer Context Propagation and tracing integrations help connect reactive context with ThreadLocal-based libraries. Understanding how these layers collaborate keeps logging, security, and tracing consistent across `Mono`/`Flux` pipelines.

## 1. Why is ThreadLocal insufficient for reactive pipelines?

ThreadLocal binds data to the current thread. This works well in a request-per-thread model: one request runs on one thread, and subsequent method calls can read data from that ThreadLocal.

In Reactor, a pipeline can switch threads:

~~~java
Mono<Result> result = service.load()
    .publishOn(Schedulers.parallel())
    .map(this::transform);
~~~

The source may emit on one thread, while the `map` step executes on another scheduler. With `flatMap`, multiple inner publishers can run concurrently. A request does not necessarily have a single thread throughout its lifetime. If a request ID is placed in ThreadLocal before subscribing and read inside `map`, the value may not exist on the thread running `map`. If a thread is reused, a leftover value from a previous task may also be seen by another task unless properly restored and cleared.

Main risks:

- **Lost correlation:** logs in asynchronous steps lack request ID or trace ID.
- **Misattributed context:** thread pools reuse threads and retain values from previous tasks.
- **Identity leakage:** business code reads a ThreadLocal from the wrong request and applies incorrect permissions.
- **Hard to test:** outcomes depend on schedulers and how threads are scheduled.

ThreadLocal still has a role in legacy logging or tracing libraries, but it must be connected to the reactive context model in a controlled manner.

## 2. Reactor Context is metadata bound to a subscription

Reactor Context is an immutable key-value structure propagated with a subscription. It is not the stream's payload and does not change the data type emitted by the publisher. Context is well-suited for carrying metadata across the pipeline, for example:

- Request ID or correlation ID.
- Verified tenant ID.
- Principal information or `SecurityContext` managed by Spring Security.
- Trace/span context and baggage provided by a tracing library.
- Technical flags or diagnostic information needed by operators.

Context is created or updated with `contextWrite`, and read via `deferContextual` or from a `Signal` in certain hooks. For example:

~~~java
Mono<String> requestDescription = Mono.deferContextual(context -> {
    String requestId = context.get("requestId");
    return Mono.just("Processing request " + requestId);
});

Mono<String> result = requestDescription
    .contextWrite(context -> context.put("requestId", "req-42"));
~~~

`deferContextual` defers reading context until subscription time. `contextWrite` adds the request ID to that subscription's Context. On subscribe, the value is read from Context and used to produce the result.

### Context is not a shared mutable map

Operations `put`, `delete`, and `putAll` create a new Context. One subscription can have its own Context without modifying another subscription's Context. This is critical when many requests run concurrently.

~~~java
Flux<String> descriptions = Flux.just("A", "B")
    .flatMap(name ->
        Mono.deferContextual(context ->
            Mono.just(name + " / " + context.get("requestId"))
        )
        .contextWrite(context ->
            context.put("requestId", "req-" + name)
        )
    );
~~~

Each inner publisher writes a distinct request ID within its own Context scope. There is no need for a global mutable variable to track the current ID. In real pipelines, Context should be set at the request boundary and overridden only within intentional scopes.

## 3. Context propagation direction and contextWrite placement

A frequent point of confusion is that data flows from publisher to subscriber, whereas Context is supplied from subscriber upstream to publisher when the subscription is established. Hence, `contextWrite` is usually placed downstream of the operator that needs to read Context.

~~~java
Mono<String> pipeline = Mono.deferContextual(context ->
        Mono.just(context.get("correlationId"))
    )
    .contextWrite(context ->
        context.put("correlationId", "corr-1001")
    );
~~~

When subscription begins, `contextWrite` updates the Context visible to upstream operators. `deferContextual` lies upstream, so it reads `corr-1001`.

Conceptual diagram:

~~~mermaid
flowchart LR
    A[Subscriber] -->|Subscription and Context| B[contextWrite]
    B -->|Updated Context| C[deferContextual]
    C -->|onNext / onError / onComplete| B
    B --> D[Subscriber receives signals]
~~~

Context travels upstream opposite to subscription; data signals travel in the reverse direction. That is why `contextWrite` is not like a data `map` operation. It alters the metadata readable by upstream operators.

### Ordering of multiple contextWrite calls

When there are multiple `contextWrite` operators, their order in the operator chain affects the final value observed upstream. A Context closer to the subscriber is applied before the subscription continues upstream; an upstream `contextWrite` can further update or overwrite keys before the source operator reads them. If the same key is written in multiple places, make ownership of that key explicit and avoid implicit overwrites.

Use constants for keys rather than scattering string literals:

~~~java
static final String REQUEST_ID = "requestId";
static final String TENANT_ID = "tenantId";
~~~

If typed values and collision avoidance are needed, use a dedicated key object or wrapper type. Avoid generic keys like `user` or `id` in shared libraries if there is any risk of colliding with another component's context.

## 4. Putting correlation ID into Context at the request boundary

Correlation IDs are typically extracted from a validated header or generated at the gateway/server. Put them into Context at the request-handling boundary so inner services and operators can read the same value.

Illustrative WebFlux handler example:

~~~java
Mono<ServerResponse> handle(ServerRequest request) {
    String requestId = validatedRequestId(request);

    return orderService.findOrder(request.pathVariable("id"))
        .flatMap(order -> ServerResponse.ok().bodyValue(order))
        .contextWrite(context ->
            context.put(REQUEST_ID, requestId)
        );
}
~~~

`validatedRequestId` represents validation or ID generation logic at the HTTP boundary. Do not trust arbitrary client-supplied header values without length limits, valid character checks, and anti-spoofing policies. Correlation IDs are for observability; they are not proof of user authentication.

In Spring WebFlux, Context can be set in a `WebFilter` so all subsequent publishers receive shared metadata. Exact implementation depends on how the application constructs responses and manages the filter chain; what matters is attaching Context to the publisher returned from the filter rather than writing to ThreadLocal and hoping the thread stays unchanged.

## 5. Bridging Context into logs with MDC

SLF4J's MDC usually relies on ThreadLocal. Reactor Context does not automatically mean MDC is populated on every thread. Two approaches are commonly used:

1. Read Context at the logging site and open an MDC scope for the duration of the log call.
2. Use Micrometer Context Propagation to connect Reactor Context with the logging library's ThreadLocal, according to suitable configuration and version.

With the first approach, you can use `doOnEach` to read the signal's Context and temporarily set MDC:

~~~java
Flux<Order> loggedOrders = orderService.findOrders()
    .doOnEach(signal -> {
        if (!signal.isOnNext()) {
            return;
        }

        String requestId = signal.getContextView()
            .getOrDefault(REQUEST_ID, "unknown");

        try (MDC.MDCCloseable ignored =
                 MDC.putCloseable("requestId", requestId)) {
            log.info("Received order {}", signal.get());
        }
    });
~~~

`MDC.putCloseable` restores/removes the MDC value after the log block, preventing the value from leaking into the next task using the same thread. Place the hook where the signal has the desired Context; a downstream `contextWrite` can supply Context to an upstream hook.

Do not set MDC once at the beginning of a request and assume it survives until the end of the pipeline. If a callback runs on another thread, MDC may not travel with it. Also avoid performing lengthy work inside a callback while keeping MDC open; scope it strictly to the logging operation.

## 6. Automatically restoring ThreadLocal with Micrometer Context Propagation

Many legacy observability and logging libraries still read ThreadLocal. Micrometer Context Propagation provides a mechanism to capture and restore registered ThreadLocal values so they can interoperate with Reactor Context.

Common components:

- `ThreadLocalAccessor`: describes how to read, set, and remove a ThreadLocal.
- `ContextRegistry`: registers accessors so the library can capture/restore them.
- `contextCapture()`: captures registered ThreadLocals at subscribe time and puts their values into Reactor Context.
- `Hooks.enableAutomaticContextPropagation()`: enables automatic context propagation restoration for new subscriptions in Reactor when the application has configured compatible dependencies and accessors.

Example registering a custom ThreadLocal:

~~~java
ContextRegistry.getInstance().registerThreadLocalAccessor(
    REQUEST_ID,
    requestIdThreadLocal::get,
    requestIdThreadLocal::set,
    requestIdThreadLocal::remove
);
~~~

API names and overloads should be checked against the Micrometer Context Propagation version in the application's dependency management. Once the accessor is registered, `contextCapture()` can bring current ThreadLocal values into Reactor Context at subscribe time:

~~~java
Mono<Result> result = service.load()
    .contextCapture();
~~~

If using automatic context propagation, the hook configuration is usually enabled once at application startup, not repeatedly per request:

~~~java
Hooks.enableAutomaticContextPropagation();
~~~

Enable this mechanism according to the guidelines for your Reactor/Micrometer versions and test across scheduler boundaries, callbacks, and integrated libraries. Automatic propagation can incur capture/restore overhead; register only ThreadLocals that are genuinely needed. Do not treat it as a guarantee for every custom executor or callback not integrated with the propagation mechanism.

### When to use contextCapture?

`contextCapture()` is useful when an imperative library places metadata into a ThreadLocal before subscribing to a publisher, and the pipeline needs to carry that metadata into Reactor Context. It captures at subscribe time, not at publisher assembly time. If the ThreadLocal value changes after the publisher is subscribed to, the captured Context does not automatically reflect that change.

In new applications, prefer passing metadata through Reactor Context and bridge to ThreadLocal only at boundaries requiring integration. This clarifies ownership and avoids depending on thread state.

## 7. Security: reading SecurityContext from reactive context

Spring Security WebFlux stores `SecurityContext` in Reactor Context so identity is preserved across asynchronous pipelines. In reactive code, use `ReactiveSecurityContextHolder` to retrieve authentication information:

~~~java
Mono<String> currentUsername =
    ReactiveSecurityContextHolder.getContext()
        .map(SecurityContext::getAuthentication)
        .filter(Authentication::isAuthenticated)
        .map(Authentication::getName);
~~~

This snippet reads the `Authentication` bound to the current subscription. It does not need to assume the request always runs on the thread that originally authenticated it.

In a Spring Security application, the filter chain is responsible for authenticating and establishing `SecurityContext`. Normally, business code should read the context provided by the framework rather than creating or overwriting authentication itself. If tests or a special integration need to set the context manually, Spring Security provides helpers such as `ReactiveSecurityContextHolder.withAuthentication(authentication)` to attach an `Authentication` to Context:

~~~java
Mono<String> secured = currentUsername
    .contextWrite(
        ReactiveSecurityContextHolder.withAuthentication(authentication)
    );
~~~

Use manual setup only within controlled boundaries, such as tests or adapters that have already verified identity. Do not take a username from an arbitrary header and set it as an `Authentication`. Context is a data-transport mechanism; it does not authenticate the data placed inside it.

### Do not transfer reactive SecurityContext to ThreadLocal arbitrarily

`SecurityContextHolder` in the imperative model typically relies on ThreadLocal. In WebFlux, do not call this imperative API to fetch the principal in an arbitrary callback and assume it is accurate. Use `ReactiveSecurityContextHolder` in reactive pipelines. If you must call an imperative library requiring `SecurityContextHolder`, use the context propagation mechanism supported by Spring/Micrometer and keep the restoration scope narrow. Never store `Authentication` in static fields or mutable singletons.

## 8. Distributed tracing: trace context and spans

Distributed tracing links operations across multiple services into a single trace. An HTTP request may create a server span, query a database creating a client span, and call another service creating additional spans. When pipelines switch threads or combine multiple publishers, trace context must be propagated properly so child spans belong to the right trace and parent.

In the modern Spring ecosystem, Micrometer Observation and Micrometer Tracing integrate with Reactor and WebFlux. Spring Boot typically configures observation/tracing components based on dependencies and application settings. Prefer the stack's official instrumentation rather than generating trace IDs manually or attaching spans via ThreadLocal yourself.

Concepts to distinguish:

| Concept | Purpose |
| --- | --- |
| Trace ID | Identifies the entire journey of a request across multiple services |
| Span ID | Identifies a specific operation within a trace |
| Parent span | Links the current operation to the operation that invoked it |
| Baggage | Metadata propagated alongside the trace according to propagation policies |
| Correlation ID | Application identifier used to search logs or correlate events; may differ from trace ID |

Do not use correlation ID as a replacement for trace ID if the tracing system already has its own identifiers. Also avoid putting personal data, tokens, or sensitive information into baggage because it can be transmitted across many services and appear in telemetry.

### Do not create spans manually if instrumentation already handles it

If WebClient, database drivers, or the framework are already instrumented, each request may already create appropriate spans. Manually creating extra spans for the same operation can duplicate traces or distort their structure. Create manual spans/Observations only when a specific business operation warrants separate measurement and is not covered by automatic instrumentation.

If a callback outside Reactor needs trace context, verify whether the adapter integrates with Micrometer Context Propagation. If not, bridge context at the callback boundary using the appropriate API; never pass a global ThreadLocal shared across requests.

## 9. Context across publishOn, subscribeOn, and flatMap

Reactor Context is bound to a subscription, not fixed to a thread. Therefore, scheduler operators like `publishOn` and `subscribeOn` do not lose Reactor Context inside a Reactor pipeline:

~~~java
Mono<String> result = Mono.deferContextual(context ->
        Mono.just(context.get(REQUEST_ID))
    )
    .publishOn(Schedulers.parallel())
    .map(requestId -> "processed " + requestId)
    .contextWrite(context ->
        context.put(REQUEST_ID, "req-900")
    );
~~~

Context remains readable in Reactor operators after switching schedulers. This differs from ThreadLocal: ThreadLocal must be restored on the executing thread if imperative libraries want to read it.

With `flatMap`, each inner publisher inherits subscriber context according to Reactor semantics. If you need to add branch-specific metadata, use `contextWrite` on the inner publisher:

~~~java
Flux<Result> results = ids.flatMap(id ->
    service.load(id)
        .contextWrite(context ->
            context.put("operationId", "load-" + id)
        )
);
~~~

Branch-specific Context records the operation ID without altering another branch's Context. Avoid storing a shared mutable object in Context and mutating it concurrently across branches; an immutable Context does not make objects stored inside it immutable.

## 10. Designing safe Context keys and data

Context is passed along the subscription, so any data placed in it can be read by upstream operators. Store only what is needed for processing and observability.

Recommendations:

- Use clearly named keys or dedicated key objects to avoid collisions.
- Use small, immutable data types with lifetimes matching the request.
- Distinguish verified metadata from client-supplied data.
- Do not store passwords, access tokens, refresh tokens, or secrets in Context.
- Do not use Context as a replacement for a database, cache, or state store.
- Do not store large collections or resource-heavy object graphs.
- Do not rely on a tenant/user key alone to grant access; authorization must still be checked in services/repositories.
- Clearly define where each key is set and where overrides are allowed.

Context can carry a verified tenant ID so a repository can add filtering conditions. Nevertheless, the repository must still validate tenant scope at the data access boundary; never trust an arbitrary tenant ID unless it originates from a verified identity.

## 11. Example combining correlation logging and security context

A service may need to read the username from Spring Security and the request ID from Reactor Context for logging:

~~~java
Mono<Order> loadOrder(String orderId) {
    return Mono.zip(
            ReactiveSecurityContextHolder.getContext()
                .map(SecurityContext::getAuthentication)
                .map(Authentication::getName),
            Mono.deferContextual(context ->
                Mono.just(context.getOrDefault(REQUEST_ID, "unknown"))
            )
        )
        .doOnNext(tuple -> {
            try (MDC.MDCCloseable ignored =
                     MDC.putCloseable("requestId", tuple.getT2())) {
                log.info("User {} loading order {}",
                    tuple.getT1(), orderId);
            }
        })
        .then(orderRepository.findById(orderId));
}
~~~

This illustrates reading both types of context in one pipeline. In real applications, avoid calling `subscribe()` inside services; return the publisher to the caller so the framework manages subscription and cancellation. If authorization must be enforced, verify order access against the principal before returning data. Logging the username does not replace an authorization check.

A generally better design uses a dedicated authorization service before querying data:

~~~java
Mono<Order> loadAuthorizedOrder(String orderId) {
    return authorizationService.currentUserCanRead(orderId)
        .filter(Boolean::booleanValue)
        .switchIfEmpty(Mono.error(new AccessDeniedException("Access denied")))
        .then(orderRepository.findById(orderId));
}
~~~

Context helps carry principal and request metadata; business logic still must verify permissions in the appropriate place.

## 12. Testing Reactor Context

`StepVerifier` supports creating subscriptions with an initial Context via `StepVerifierOptions`. This lets you verify that a publisher reads metadata correctly without requiring ThreadLocal:

~~~java
Mono<String> requestId = Mono.deferContextual(context ->
    Mono.just(context.get(REQUEST_ID))
);

StepVerifier.create(
        requestId,
        StepVerifierOptions.create()
            .withInitialContext(Context.of(REQUEST_ID, "test-42"))
    )
    .expectNext("test-42")
    .verifyComplete();
~~~

You can test branch-specific Context for each inner publisher:

~~~java
Flux<String> values = Flux.just("A", "B")
    .flatMap(value ->
        Mono.deferContextual(context ->
            Mono.just(value + ":" + context.get("branch"))
        )
        .contextWrite(context ->
            context.put("branch", value)
        )
    );

StepVerifier.create(values)
    .expectNextCount(2)
    .verifyComplete();
~~~

If you need to verify output order, use `expectNext` with specific values or `expectNextMatches`. With `flatMap`, result ordering may be non-deterministic when inner publishers are asynchronous; tests should assert strict order only when the pipeline guarantees it, such as with `concatMap` or synchronous sources.

### Testing the ThreadLocal bridge

When using Micrometer Context Propagation, test explicitly:

1. ThreadLocal values are captured at subscribe time as expected.
2. Values are restored when callbacks run on a different scheduler.
3. ThreadLocals are reset after callbacks so they do not leak to subsequent tasks.
4. Two concurrent subscriptions do not see each other's values.
5. Cancellation and errors still restore thread state cleanly.

These tests must run against the application's actual schedulers and libraries. A test running only synchronous `Mono.just` is not enough to prove the context bridge works across `publishOn`, `flatMap`, or external library callbacks.

## 13. Common pitfalls

- **Using ThreadLocal as the primary context in reactive code:** threads can change; use Reactor Context for per-subscription metadata.
- **Placing `contextWrite` in the wrong position:** operators needing Context may sit downstream of the write; remember Context propagates upstream along subscription.
- **Treating Context as payload:** Context carries subscription metadata, not replacements for values emitted via `onNext`.
- **Storing mutable objects in Context:** concurrent branches may mutate the same object; prefer immutable values.
- **Setting MDC without restoring it:** thread pool reuse can cause later request logs to pick up the wrong request ID.
- **Assuming `publishOn` transfers ThreadLocal:** schedulers switch threads; ThreadLocal needs a dedicated bridge.
- **Setting Authentication from an untrusted header:** Context does not authenticate identity; let Spring Security authenticate and establish `SecurityContext`.
- **Using imperative `SecurityContextHolder` in WebFlux:** use `ReactiveSecurityContextHolder` or a supported bridge mechanism.
- **Generating trace IDs manually when tracing already manages them:** can break parent/child links or produce duplicate traces.
- **Putting secrets in baggage or Context:** metadata can propagate widely and appear in logs/telemetry.
- **Using Context instead of authorization:** permissions must be checked at business and data-access layers.
- **Assuming external callbacks automatically receive Reactor Context:** integrations outside Reactor need adapters or a context propagation bridge.

## 14. Request context design workflow

Before adding metadata to a pipeline, determine:

1. Is the information a business payload or subscription metadata?
2. Which source creates and validates the value?
3. Which key is used, and which component owns it?
4. Which operators need to read the value?
5. Are there ThreadLocal-based libraries that require a bridge?
6. Does logging need request ID, trace ID, or both?
7. Has Spring Security established `SecurityContext` in reactive context?
8. Is tracing already managed by automatic instrumentation?
9. Is there sensitive data or mutable objects that must be excluded from Context?
10. Do tests cover scheduler switches, `flatMap`, concurrency, errors, and cancellation?

Reactor Context provides the foundation for carrying per-subscription metadata through asynchronous pipelines. `contextWrite` sets data, `deferContextual` reads data, and hooks such as `doOnEach` can use a signal's Context for logging. Reactive Spring Security relies on Context to hold `SecurityContext`; Micrometer Context Propagation connects Reactor to ThreadLocal when legacy libraries require MDC or imperative state; Micrometer Tracing/Observation maintains traces and spans across asynchronous boundaries. Keep Context small, immutable, sourced from trusted boundaries, and test bridging across threads. When metadata, security, and tracing are bound to the proper subscription, `Mono`/`Flux` pipelines can switch schedulers and execute concurrently while retaining request context.
