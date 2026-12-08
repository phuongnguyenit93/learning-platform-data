# Request context and data accompanying the subscription lifecycle

In the `REACTIVE_PROGRAMMING` module, we learn how to organize asynchronous event streams according to the Publisher–Subscriber contract and Reactive Streams backpressure mechanism, while practicing `Mono`, `Flux`, operators, schedulers, error handling, and pipeline testing in the Java ecosystem. When a request passes through multiple processing steps, those steps often need to share certain metadata such as correlation ID, tenant, current user, locale, or deadline. Passing all metadata as parameters to every function bloats method signatures and forces intermediate operators to know about information outside their responsibility.

Reactor provides **Context** to attach metadata to a subscription. Context accompanies the subscriber's subscription lifecycle and can be read by upstream sources or operators. As a result, components in the pipeline can access request information without placing metadata into every `onNext` element.

Context has a different role from business data. `Order`, `Payment`, or `TemperatureReading` are data emitted through the stream; `traceId`, `tenantId`, or authentication information are metadata describing the processing context of the subscription. Distinguishing these two groups keeps the pipeline clear, easy to test, and avoids leaking metadata into payloads unnecessarily.

## 1. Context is attached to a subscription

In Reactive Streams, a Publisher can be subscribed to by multiple subscribers. Each subscriber creates its own subscription with its own lifecycle. Reactor Context is attached to that subscriber, so the same Publisher can be consumed in different contexts.

For example, a Publisher that creates a greeting based on the current user:

```java
static final String USER_ID = "userId";

Mono<String> greeting = Mono.deferContextual(context ->
    Mono.just("Hello " + context.get(USER_ID))
);
```

The `greeting` Publisher does not fix a single user at assembly time. Each subscription provides its own Context:

```java
Mono<String> forAlice = greeting
    .contextWrite(Context.of(USER_ID, "alice"));

Mono<String> forBob = greeting
    .contextWrite(Context.of(USER_ID, "bob"));
```

Two subscriptions can receive two different results even though they start from the same Publisher definition. Context is not a global variable shared across all requests; it is data attached to the subscriber executing the subscription.

```mermaid
flowchart TD
    P[Publisher greeting] --> S1[Subscription A]
    P --> S2[Subscription B]
    S1 --> C1[Context: userId = alice]
    S2 --> C2[Context: userId = bob]
    C1 --> R1[Output: Hello alice]
    C2 --> R2[Output: Hello bob]
```

Context does not emit additional `onNext` signals to carry metadata. It is part of the execution context that Reactor provides to operators during subscription and signal processing.

## 2. `Context` and `ContextView`

Reactor has two commonly used types:

- `Context` is an immutable data structure used to build or update context.
- `ContextView` is a read-only interface, typically provided to callbacks that need to access metadata.

An initial Context can be created using `Context.of`:

```java
Context requestContext = Context.of(
    "traceId", "trace-7f31",
    "tenantId", "tenant-acme"
);
```

`Context` is immutable: operations such as `put` return a new Context without modifying the original instance. This allows each subscription to create its own context version without accidentally mutating another subscription's metadata.

```java
Context base = Context.of("traceId", "trace-7f31");
Context withTenant = base.put("tenantId", "tenant-acme");
```

After these statements, `base` still contains only `traceId`; `withTenant` contains both keys. You must not put `null` into Context. If a piece of metadata is not yet present, omit that key or use a value type that explicitly represents absence.

When reading Context, use `ContextView`:

```java
Mono<String> trace = Mono.deferContextual(context ->
    Mono.just(context.getOrDefault("traceId", "no-trace"))
);
```

`get(key)` requires the key to exist and will throw an error if it is absent. `getOrDefault(key, defaultValue)` is suitable when the metadata is optional. If a missing key violates the request contract, use `get` so the failure surfaces clearly instead of silently falling back to a default value.

## 3. Adding metadata to the pipeline with `contextWrite`

`contextWrite` adds or updates Context that upstream operators can read during subscription. For example:

```java
static final String TRACE_ID = "traceId";

Mono<String> loadProfile() {
    return Mono.deferContextual(context -> {
        String traceId = context.get(TRACE_ID);
        return profileClient.fetch(traceId);
    });
}

Mono<Profile> profile = loadProfile()
    .contextWrite(context -> context.put(TRACE_ID, "trace-42"));
```

`contextWrite` appears downstream of `deferContextual` in how the pipeline is written, yet Context propagates upstream during subscribe. Therefore, `deferContextual` upstream sees the added `traceId`.

Multiple metadata entries can be provided at once:

```java
Mono<Profile> profile = loadProfile()
    .contextWrite(Context.of(
        TRACE_ID, "trace-42",
        "tenantId", "tenant-acme",
        "locale", Locale.forLanguageTag("vi-VN")
    ));
```

If you need to add a key while preserving keys supplied by the subscriber, use the function form:

```java
Mono<Result> result = source
    .contextWrite(context -> context.put("component", "profile-service"));
```

The function form receives the existing Context and returns a new Context. This is appropriate when a layer only wants to add metadata within its own responsibility without replacing the entire request context.

### Context propagation direction

Context flows in the opposite direction to data signals. When subscribing, the subscriber at the end of the pipeline provides the Context; `contextWrite` operators modify the Context before subscribing upstream. When data is emitted, `onNext` flows from upstream to downstream.

```mermaid
flowchart TD
    A[Subscriber] -->|subscribe + Context| B[contextWrite]
    B -->|Updated Context| C[Upstream deferContextual]
    C -->|onNext data| D[Downstream operator]
    D --> E[Subscriber receives result]
```

Because the propagation direction differs, the placement of `contextWrite` is critical. Placing it after a source in the expression chain makes the Context available to that source; placing it in a branch that does not belong to the subscription reading the Context will not automatically provide metadata to another branch.

## 4. Reading Context with `deferContextual`

`deferContextual` creates a Publisher based on the current subscription's Context. It is useful when you need to read metadata before choosing a source or constructing the next call.

For example, querying a repository by tenant:

```java
static final String TENANT_ID = "tenantId";

Mono<Order> findOrder(String orderId) {
    return Mono.deferContextual(context -> {
        String tenantId = context.get(TENANT_ID);
        return orderRepository.findByTenantAndId(tenantId, orderId);
    });
}

Mono<Order> order = findOrder("order-100")
    .contextWrite(Context.of(TENANT_ID, "tenant-acme"));
```

Here, `tenantId` is request metadata used to scope the query. If the tenant is part of the business data or needs independent validation at the repository, it should still be passed through the appropriate business API; Context does not replace access control checks or data constraints.

A pipeline can read Context at multiple points:

```java
Mono<Receipt> createOrder(CreateOrder command) {
    return Mono.deferContextual(context -> {
        String tenantId = context.get(TENANT_ID);
        String traceId = context.getOrDefault(TRACE_ID, "no-trace");

        return orderService.create(tenantId, command)
            .flatMap(order -> receiptService.create(order, traceId));
    });
}
```

Callbacks should read only the keys they need. Keys should be defined centrally as constants or dedicated key types to avoid typos and name collisions across libraries.

## 5. Context flowing through `flatMap` and inner Publishers

When an operator such as `flatMap` creates inner Publishers, Reactor propagates the subscriber's Context to the inner branch subscriptions according to pipeline semantics. Therefore, `deferContextual` inside an inner Publisher can read the request metadata:

```java
Flux<Receipt> receipts = orderIds
    .flatMap(orderId -> Mono.deferContextual(context -> {
        String tenantId = context.get(TENANT_ID);
        return receiptRepository.findByTenantAndOrderId(
            tenantId, orderId
        );
    }), 8)
    .contextWrite(Context.of(TENANT_ID, "tenant-acme"));
```

All inner Publishers created within this subscription can access `tenantId`. The concurrency parameter `8` limits the number of concurrently active branches; Context does not alter demand rules or the concurrency limit of `flatMap`.

If each element requires different metadata, that metadata is usually element-level data and should be passed via the payload or parameters of the mapping function. Context is suitable for information shared across the entire subscription, such as tenant, trace ID, or deadline. Do not overwrite the shared Context in each branch merely to carry per-element data because branches may execute concurrently.

## 6. Context and thread switching via Scheduler

Context is bound to a subscription, not to a specific thread. Therefore, `publishOn` or `subscribeOn` can switch callbacks to another thread while Context remains readable through the Reactor API.

```java
Mono<String> result = Mono.deferContextual(context ->
        Mono.just(context.get(TRACE_ID))
    )
    .publishOn(Schedulers.parallel())
    .map(traceId -> "processed-" + traceId)
    .contextWrite(Context.of(TRACE_ID, "trace-99"));
```

`deferContextual` reads the subscription's Context. `publishOn` shifts downstream signals to a worker of the `parallel` scheduler; switching threads does not lose Context inside the Reactor pipeline. Downstream operators can also access Context using `deferContextual` or callbacks that provide a `Signal` containing a `ContextView`.

This differs from `ThreadLocal`. `ThreadLocal` stores data per current thread; when a pipeline switches threads, a callback may see a different value or no value at all. Reactor Context stores metadata per subscription, so it does not depend on whether the thread remains the same.

If a legacy library only reads `ThreadLocal`, do not assume Reactor Context automatically synchronizes values into it in every configuration. You must use a context propagation integration mechanism appropriate for your Reactor version and libraries, and configure accessors/hooks according to your stack's documentation. Whenever possible, prefer APIs that accept metadata explicitly or read Reactor Context directly.

## 7. Logging and tracing from Context

Trace ID is a typical example of metadata that needs to accompany an entire request. It can be read at a reactive step and included in logs:

```java
Mono<Order> order = orderService.find(orderId)
    .doOnEach(signal -> {
        if (signal.isOnNext()) {
            String traceId = signal.getContextView()
                .getOrDefault(TRACE_ID, "no-trace");
            log.info("trace={} order={}", traceId, signal.get());
        }
    })
    .contextWrite(Context.of(TRACE_ID, incomingTraceId));
```

`doOnEach` receives a Reactor `Signal<T>`; `getContextView()` lets you read the Context attached to the signal. In the example, logging occurs only on `onNext`, so `signal.get()` has a value. If you also log `onError` or `onComplete`, you must check the signal type before accessing the payload.

Context can hold a trace ID, but creating spans, ending spans, and propagating traces over HTTP or a message broker still require proper instrumentation. Simply putting a `traceId` string into Context does not automatically create a distributed trace or add headers to network requests.

## 8. Context in shared sources and multiple subscribers

With a cold Publisher, each subscription can typically have its own Context and execute the source independently. However, when sharing a source using `share`, `publish`, `replay`, or a multicast mechanism, multiple subscribers may consume the same upstream subscription. An upstream subscription has only one Context at a time; it cannot simultaneously represent the distinct tenant or trace of multiple subscribers.

For example, if reading `tenantId` is placed upstream of a multicast boundary, you must determine which subscription owns the Context used to execute the source. Do not assume each downstream subscriber will cause the upstream source to run with its own Context.

When loaded data needs to be shared, you can separate the shared loading part from the subscriber-dependent processing part:

```java
Flux<Product> sharedProducts = productRepository.findAll()
    .cache();

Flux<ProductView> views = sharedProducts
    .flatMap(product -> Mono.deferContextual(context -> {
        String locale = context.getOrDefault("locale", "vi-VN");
        return productViewService.toView(product, locale);
    }));
```

Here, product data is shared. Building `ProductView` happens downstream according to each subscriber's Context. This approach works when the shared data does not depend on individual user tenants or permissions. If the underlying query must filter by tenant or authorization, do not share a cache across tenants; partition the cache by a safe key or create separate sources per Context.

## 9. Context does not replace payloads or security mechanisms

Context is suited for cross-cutting metadata along a subscription, not as a container for all data. Use payloads or regular parameters when a value:

- Is part of a business event or outcome.
- Differs between individual elements within the same Flux.
- Needs to be persisted, serialized, or sent to another system as official business data.
- Needs to be explicitly visible in the API signature to express business dependencies.

Do not use Context as proof that a request has been authenticated. If storing a principal or permission information in Context, that value must be produced at a trusted authentication boundary, and downstream layers must still perform appropriate authorization checks. Avoid storing unnecessary secrets, avoid logging tokens, and never let client-supplied data directly determine tenant or access permissions.

Context is also not a persistent store. It exists per subscription and is not automatically written to a database, transferred across processes, or restored after an application restart.

## 10. Testing Context per subscription

You can use `StepVerifierOptions.withInitialContext` to supply an initial Context for a subscriber:

```java
Mono<String> greeting = Mono.deferContextual(context ->
    Mono.just("hello-" + context.get(USER_ID))
);

StepVerifier.create(
        greeting,
        StepVerifierOptions.create()
            .withInitialContext(Context.of(USER_ID, "alice"))
    )
    .expectNext("hello-alice")
    .verifyComplete();

StepVerifier.create(
        greeting,
        StepVerifierOptions.create()
            .withInitialContext(Context.of(USER_ID, "bob"))
    )
    .expectNext("hello-bob")
    .verifyComplete();
```

The two test runs subscribe to the same Publisher with different Contexts and receive corresponding outputs. This confirms that metadata is bound to the subscription, not stored statically in a global variable of the Publisher.

You can test Context added via `contextWrite`:

```java
Mono<String> trace = Mono.deferContextual(context ->
    Mono.just(context.get(TRACE_ID))
).contextWrite(context -> context.put(TRACE_ID, "trace-test"));

StepVerifier.create(trace)
    .expectNext("trace-test")
    .verifyComplete();
```

Beyond data results, `StepVerifier` also supports asserting the accessible Context on a subscription:

```java
StepVerifier.create(
        greeting,
        StepVerifierOptions.create()
            .withInitialContext(Context.of(USER_ID, "alice"))
    )
    .expectAccessibleContext()
    .contains(USER_ID, "alice")
    .then()
    .expectNext("hello-alice")
    .verifyComplete();
```

In the last example, the `alice` Context must be provided to the subscriber, such as via `StepVerifierOptions` as in the first example. `expectAccessibleContext()` verifies the subscription's Context contract; `then()` transitions back to verifying data signals.

## 11. Common pitfalls

| Mistake | Consequence | How to handle |
|---|---|---|
| Reading Context as if it flows with `onNext` | Confusing subscription metadata with element data | Use `deferContextual` or `Signal.getContextView()` |
| Placing `contextWrite` on the wrong side of a boundary | Operators needing metadata do not see the key | Remember Context flows upstream during subscribe |
| Using `ThreadLocal` as the source of truth | Metadata can be lost when switching schedulers | Use Reactor Context or a configured propagation integration |
| Storing per-element data in Context | Concurrent branches may use the wrong metadata | Put per-element data in the payload |
| Sharing a tenant-filtered source with a shared cache | Risk of data leakage across tenants | Partition sources/caches by security scope |
| Assuming multicast keeps separate upstream Context per subscriber | One upstream subscription has only one Context | Place subscriber-dependent processing downstream of the sharing boundary |
| Storing secrets and logging the entire Context | Sensitive information exposure | Read and log only permitted keys |

## 12. Request Context design checklist

When introducing metadata into a reactive pipeline, determine:

1. **Which metadata belongs to the whole request?** For example, trace ID, tenant ID, locale, authenticated principal, or deadline.
2. **Which metadata belongs to individual elements?** If a value varies across elements, put it in the payload or function parameters.
3. **Who creates the Context?** Create it at a trusted boundary such as a WebFilter, controller adapter, or message listener after authenticating and validating the request.
4. **Which operators need to read the Context?** Use `deferContextual` for deferred sources or `Signal.getContextView()` for signal-observing callbacks.
5. **Where is the Context added?** Use `contextWrite` at the subscriber boundary so upstream operators needing metadata can read it.
6. **Does the pipeline share upstream?** Check `share`, `cache`, and multicast operators, and avoid using a single upstream Context for multiple subscribers with distinct metadata.
7. **Are there scheduler switches?** Reactor Context remains attached to the subscription; separately verify `ThreadLocal` integrations if using legacy libraries.
8. **Are multiple subscribers tested?** Use `StepVerifierOptions.withInitialContext` to confirm Context does not leak between subscriptions.

Reactor Context enables metadata to follow the subscription lifecycle without turning it into the payload of every element. By understanding Context as data attached to the subscriber, knowing how to add it with `contextWrite`, read it with `deferContextual`, and place sharing boundaries properly, you can pass trace, tenant, and request information cleanly through `Mono`/`Flux` pipelines. Context still must be created from trusted sources, properly scoped, and tested per subscription to prevent data leakage across requests.
