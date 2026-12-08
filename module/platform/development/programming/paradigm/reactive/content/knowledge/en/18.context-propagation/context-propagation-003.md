# Reactor Context and propagation direction across the chain

A reactive request often needs to carry metadata across multiple processing steps: a request ID for logging, a tenant ID to select data, authentication info to call another service, or a trace context to link spans. Pipelines can switch across multiple schedulers and threads, so relying on `ThreadLocal` as in synchronous code easily causes metadata to disappear or be attached to the wrong request. Reactor provides `Context` to bind data to a subscription and allow operators to read context along the proper execution flow.

This lesson belongs to the **Context** chapter of the `REACTIVE_PROGRAMMING` module. The module teaches reactive thinking through asynchronous event streams, the Publisher–Subscriber contract, and Reactive Streams backpressure; learners practice `Mono`, `Flux`, operator composition, scheduler control, error handling, and pipeline testing in the Java ecosystem. The focus here is Reactor Context, context propagation direction in an operator chain, and how to place `contextWrite` so data appears where it needs to be read.

After this lesson, you will be able to:

- Explain that Context belongs to a subscription and does not depend on a specific thread.
- Read Context using `deferContextual` and `transformDeferredContextual`.
- Write or transform Context using `contextWrite`.
- Predict the Context propagation direction when multiple `contextWrite` calls are present.
- Understand Context scope inside `flatMap` and nested subscriptions.
- Distinguish Reactor Context from `ThreadLocal`, business data, and stream payloads.
- Test metadata across `publishOn`, `subscribeOn`, and operator boundaries.

## 1. Why does a pipeline need a per-subscription Context?

In a synchronous application, a request typically runs on a single thread for most of its lifetime. Logging or security libraries can store a request ID or user information in `ThreadLocal`. When code moves to reactive, a request may start on one thread, continue on another after `publishOn`, and move to yet another worker. A single thread may handle many requests interleaved.

Therefore, `ThreadLocal` is not a safe place to represent metadata bound to a subscription. It binds data to the current thread, whereas reactive needs to bind data to each subscriber's execution flow.

Reactor Context solves this:

- Context is associated with the subscriber/subscription.
- Operators can read Context while processing the subscription.
- Context does not need to stay on the same thread to remain accessible.
- Each subscription has its own Context; different subscribers do not automatically share a Context.

Example of an API requiring a request ID:

```java
Mono<String> response = Mono.deferContextual(context -> {
    String requestId = context.get("requestId");
    return Mono.just("Processing request " + requestId);
});

Mono<String> request = response
    .contextWrite(context -> context.put("requestId", "req-42"));
```

When subscribing to `request`, `deferContextual` reads the value `req-42`. This value is not an `onNext` element emitted through the operators; it is metadata accompanying the subscription.

## 2. Context is an immutable structure

Reactor Context has a key-value interface and is designed to be immutable. Operations like `put`, `delete`, or `putAll` return a new Context rather than mutating the existing object.

```java
Context base = Context.empty();

Context requestContext = base
    .put("requestId", "req-42")
    .put("tenantId", "tenant-a");

Context updatedContext = requestContext
    .put("requestId", "req-43");
```

`requestContext` retains `req-42`; `updatedContext` has `req-43`. The immutable design prevents operators from accidentally modifying another subscriber's Context.

Context is suitable for small metadata that remains stable throughout the request lifecycle, such as:

- `requestId`, `traceId`, or correlation ID.
- Tenant or data region for routing.
- Verified principal or authentication information.
- Locale or information for logging/observability.

Do not use Context to carry large payloads, lists of results, or continuously mutating business state. Business data should flow through `onNext` so types and data dependencies remain explicit. Context is also not an application-wide shared store; it is scoped to a subscription.

### Key types and value types

Context is usually accessed by key. To reduce typos or key collisions, group keys into constants or use a dedicated key type:

```java
final class ContextKeys {
    static final String REQUEST_ID = "requestId";
    static final String TENANT_ID = "tenantId";

    private ContextKeys() {}
}
```

When reading with `get`, the key must exist; otherwise, Reactor throws an error when the operator executes. You can use `hasKey` or `getOrEmpty` to handle optional metadata:

```java
Mono<String> requestId = Mono.deferContextual(context ->
    Mono.just(context.getOrDefault(ContextKeys.REQUEST_ID, "unknown"))
);
```

For required values, reading directly with `get` helps detect missing metadata early. For optional values, use an API with a default or check the key to make behavior explicit.

## 3. Reading Context with `deferContextual`

`deferContextual` takes a function invoked on subscription. The function receives a `ContextView`, a read-only view of the current Context, and returns a Publisher.

```java
Mono<String> greeting = Mono.deferContextual(context -> {
    String user = context.get("user");
    String locale = context.getOrDefault("locale", "vi");

    return Mono.just("Hello " + user + " (" + locale + ")");
});

Mono<String> result = greeting.contextWrite(context -> context
    .put("user", "An")
    .put("locale", "vi")
);
```

`ContextView` does not provide operations to mutate the Context. This fits the role of reading metadata inside an operator. If a required key like `user` is missing, `get("user")` fails rather than silently producing an invalid value.

### Reading Context mid-chain with `transformDeferredContextual`

When you want a group of operators to read Context and transform a Publisher based on metadata, you can use `transformDeferredContextual`:

```java
Mono<Order> order = orderSource
    .transformDeferredContextual((source, context) -> {
        String tenantId = context.get("tenantId");
        return source.filter(item -> item.tenantId().equals(tenantId));
    });

Mono<Order> tenantOrder = order
    .contextWrite(context -> context.put("tenantId", "tenant-a"));
```

The function is called per subscription with the source Publisher and that subscription's `ContextView`. The example of filtering orders by tenant illustrates how Context influences operator chain construction. In a real system, tenant authorization should be enforced in a trusted data access layer; filtering in the pipeline does not replace security checks at the database or service level.

## 4. Writing Context with `contextWrite`

`contextWrite` creates or transforms the Context visible to upstream operators. This is the most common source of confusion: Context data propagates in the opposite direction to operator declaration order.

```java
Mono<String> result = Mono.deferContextual(context ->
        Mono.just(context.get("requestId"))
    )
    .map(id -> "request=" + id)
    .contextWrite(context -> context.put("requestId", "req-100"));
```

When the subscriber subscribes, the subscription process travels from downstream upstream. `contextWrite` receives the subscriber's Context, creates a new Context, and passes that Context toward the source. Because `deferContextual` is upstream of `contextWrite`, it reads `requestId`.

Direction diagram:

```text
Publisher declaration order:

source.deferContextual(...)
        |
        v
      map(...)
        |
        v
 contextWrite(...)
        |
        v
     subscriber

Data signal direction:          source  ------------------> subscriber
Context direction on subscribe: source  <------------------ subscriber
```

Remember the two opposite directions:

- `onNext`, `onComplete`, `onError` flow from upstream to downstream.
- Context is supplied from the subscriber toward upstream during subscribe.

Therefore, `contextWrite` is usually placed downstream of the operator that needs to read Context. If `contextWrite` is placed upstream of a Context-reading operator, that modification does not automatically flow downstream for the later operator to see.

## 5. Multiple `contextWrite` calls and precedence rules

When there are multiple `contextWrite` operators, each operator transforms the Context it receives from downstream before forwarding it upstream. Consequently, a `contextWrite` closer to the source can overwrite a key set by a downstream `contextWrite`.

```java
Mono<String> value = Mono.deferContextual(context ->
        Mono.just(context.get("mode"))
    )
    .contextWrite(context -> context.put("mode", "source-side"))
    .contextWrite(context -> context.put("mode", "subscriber-side"));
```

The result is `source-side`:

1. The subscriber starts with the initial Context.
2. The last `contextWrite` in the chain (closer to downstream) adds `mode=subscriber-side`.
3. The new Context continues upstream.
4. The `contextWrite` closer to the source writes `mode=source-side`.
5. `deferContextual` reads the final Context and sees `source-side`.

If two `contextWrite` calls use different keys, the keys coexist:

```java
Mono<String> metadata = Mono.deferContextual(context ->
        Mono.just(context.get("requestId") + "/" + context.get("tenantId"))
    )
    .contextWrite(context -> context.put("requestId", "req-7"))
    .contextWrite(context -> context.put("tenantId", "tenant-b"));
```

The result is `req-7/tenant-b`. Each step creates a new Context and adds its respective key.

For readability, avoid writing the same key in multiple places unless there is a clear reason. If a key can be overridden, clearly define which place is the authoritative source and test the final value.

## 6. Context scope in `flatMap`

`flatMap` creates subscriptions for inner Publishers. Reactor propagates the current subscription's Context to the inner Publishers so they can read metadata such as request ID or tenant ID.

```java
Mono<List<Order>> orders = userIdSource
    .flatMap(userId -> Mono.deferContextual(context -> {
        String tenantId = context.get("tenantId");
        return orderRepository.findByUserAndTenant(userId, tenantId).collectList();
    }))
    .contextWrite(context -> context.put("tenantId", "tenant-a"));
```

The inner Publisher reads `tenantId` from the subscription's Context. This allows per-request metadata to flow through nested steps without adding parameters to every lambda.

A `contextWrite` placed inside an inner Publisher is scoped to that inner subscription:

```java
Flux<Result> results = ids.flatMap(id ->
    Mono.deferContextual(context ->
        service.load(id, context.get("requestId"))
    )
    .contextWrite(context -> context.put("operation", "load-item"))
);
```

`operation` is added for the inner branch and can be read by operators upstream inside that branch. This change does not write back to the parent subscription's Context or to other `flatMap` branches. Each inner subscription has its own Context scope.

Do not store shared mutable state in Context and mutate it from multiple `flatMap` branches. Even though Context is immutable, an object stored as a value can still be mutable. If multiple branches hold the same mutable reference, race conditions can still occur. Prefer immutable values or state with dedicated synchronization.

## 7. Context is independent of schedulers

Context belongs to the subscription, not to a thread. Therefore, Context-reading operators can still retrieve metadata after `publishOn` or `subscribeOn`:

```java
Mono<String> pipeline = Mono.deferContextual(context ->
        Mono.just("requestId=" + context.get("requestId"))
    )
    .publishOn(Schedulers.parallel())
    .map(value -> value + ", stage=parallel")
    .publishOn(Schedulers.single())
    .flatMap(value -> Mono.deferContextual(context ->
        Mono.just(value + ", tenant=" + context.get("tenantId"))
    ))
    .contextWrite(context -> context
        .put("requestId", "req-42")
        .put("tenantId", "tenant-a")
    );
```

The two Context read points sit in different execution regions, yet both read metadata from the same subscription. `publishOn` changes the thread processing signals; it does not lose the subscription's Context.

This is a key difference from `ThreadLocal`. If downstream code directly calls `ThreadLocal.get()` after a scheduler switch, the value may not exist on the new thread or may belong to another task that used that thread. Context provides per-subscription metadata explicitly.

## 8. Reactor Context and ThreadLocal

Context and ThreadLocal have different ownership models:

| Characteristic | Reactor Context | `ThreadLocal` |
|---|---|---|
| Bound to | Subscriber/subscription | Current thread |
| Across scheduler boundaries | Remains accessible per subscription | Does not automatically transfer to another thread |
| Updates | Immutable; operations return a new Context | Typically mutates the value bound to the thread |
| Scope | One pipeline/subscription | Any code running on that thread can access it |
| Best suited for | Reactive metadata such as request ID, tenant, tracing | Synchronous libraries or legacy APIs depending on threads |

Do not use Context and ThreadLocal interchangeably without care. If a legacy library requires ThreadLocal, a bridge may be needed to capture/restore metadata at the appropriate boundary.

### Integration with Micrometer Context Propagation

In the modern Reactor ecosystem, the Micrometer Context Propagation library can help connect Reactor Context with ThreadLocal-based contexts. Registered `ThreadLocalAccessor` instances describe how to read and write each ThreadLocal. Reactor provides mechanisms such as `contextCapture()` and automatic context propagation mode to support capture/restore within configured scopes.

Illustrative example when the application has registered suitable accessors:

```java
Hooks.enableAutomaticContextPropagation();

Mono<String> result = legacyService.call()
    .contextCapture()
    .publishOn(Schedulers.parallel())
    .map(this::format);
```

This is an integration illustration, not a complete configuration for every application. You need a compatible Micrometer Context Propagation dependency, registered accessors for each ThreadLocal, and a propagation mode suitable for your Reactor version. Automatic mode should be enabled at application startup before creating pipelines to which it applies. Do not assume every ThreadLocal is automatically captured if no accessor is registered or propagation is not configured.

For new code, prefer reading Context directly via `deferContextual` or passing data via parameters. The ThreadLocal bridge is primarily useful when integrating legacy libraries or APIs that cannot be changed.

## 9. Practical example: request ID across multiple services

Suppose a request calls a customer profile service, then queries orders. Each step needs to log with the same request ID:

```java
Mono<CustomerSummary> loadSummary(String customerId) {
    return customerService.find(customerId)
        .flatMap(customer -> orderService.findRecent(customer.id())
            .collectList()
            .map(orders -> new CustomerSummary(customer, orders)))
        .doOnEach(signal -> {
            if (signal.isOnNext()) {
                String requestId = signal.getContextView()
                    .getOrDefault("requestId", "unknown");
                log.info("requestId={} summary ready", requestId);
            }
        });
}

Mono<CustomerSummary> request = loadSummary("customer-9")
    .contextWrite(context -> context.put("requestId", "req-2026-42"));
```

`doOnEach` receives a `Signal` and can read the `ContextView` attached to that signal. Because Context is propagated from the subscriber upstream, operators inside `loadSummary` can access the same metadata. When using `doOnEach`, check the signal type before reading data or logging to avoid treating terminal signals as elements.

Another approach is reading Context right at the service boundary using `deferContextual`:

```java
Mono<Customer> findCustomer(String customerId) {
    return Mono.deferContextual(context -> {
        String requestId = context.get("requestId");
        return customerRepository.findById(customerId)
            .doOnNext(customer -> log.info(
                "requestId={} customer={}", requestId, customer.id()
            ));
    });
}
```

This makes it explicit that metadata is read at the service boundary. Avoid reading Context too deeply in every function if only certain layers need metadata; passing explicit parameters can be clearer when data is genuinely a business input.

## 10. Testing Context and propagation direction with StepVerifier

`StepVerifier` supports supplying Context for a subscriber via `StepVerifierOptions`. This allows testing a Publisher that requires metadata without placing `contextWrite` inside the Publisher itself.

### Subscriber-provided Context

```java
Mono<String> requestId = Mono.deferContextual(context ->
    Mono.just(context.get("requestId"))
);

StepVerifier.create(
        requestId,
        StepVerifierOptions.create()
            .withInitialContext(Context.of("requestId", "test-42"))
    )
    .expectNext("test-42")
    .verifyComplete();
```

The test confirms that the source reads the initial Context supplied by the subscriber.

### Testing downstream `contextWrite`

```java
StepVerifier.create(
        Mono.deferContextual(context -> Mono.just(context.get("tenant")))
            .map(String::toUpperCase)
            .contextWrite(context -> context.put("tenant", "tenant-a"))
    )
    .expectNext("TENANT-A")
    .verifyComplete();
```

### Testing override order

```java
StepVerifier.create(
        Mono.deferContextual(context -> Mono.just(context.get("mode")))
            .contextWrite(context -> context.put("mode", "near-source"))
            .contextWrite(context -> context.put("mode", "near-subscriber"))
    )
    .expectNext("near-source")
    .verifyComplete();
```

The test confirms that the `contextWrite` closer to the source is applied later as Context travels upstream and therefore overwrites the value for the same key.

### Testing across scheduler boundaries

```java
StepVerifier.create(
        Mono.deferContextual(context -> Mono.just(context.get("requestId")))
            .publishOn(Schedulers.parallel())
            .map(id -> "seen=" + id)
            .publishOn(Schedulers.single())
            .flatMap(value -> Mono.deferContextual(context ->
                Mono.just(value + ", tenant=" + context.get("tenantId"))
            ))
            .contextWrite(context -> context
                .put("requestId", "req-8")
                .put("tenantId", "tenant-c")
            )
    )
    .expectNext("seen=req-8, tenant=tenant-c")
    .verifyComplete();
```

The test confirms that metadata remains accessible across multiple scheduler boundaries. Avoid asserting specific thread names because schedulers may pick different workers across runs.

## 11. Common pitfalls

| Pitfall | Consequence | Fix |
|---|---|---|
| Thinking Context flows from upstream to downstream | Operators after `contextWrite` do not automatically see writes placed before them. | Remember Context flows from subscriber to upstream on subscribe. |
| Placing `contextWrite` before a source expecting later operators to read it | The change only affects its upstream region. | Place `contextWrite` downstream of the operator that needs to read Context. |
| Using multiple `contextWrite` for the same key without considering order | The final value may be overwritten unexpectedly. | Define the authoritative owner and test the order. |
| Using Context to hold large payloads or shared mutable state | Increases overhead and can introduce race conditions. | Pass payloads via `onNext`; use immutable values for metadata. |
| Assuming Context automatically becomes ThreadLocal | Legacy library code may fail to read metadata after a scheduler boundary. | Use Context directly or configure Micrometer Context Propagation. |
| Assuming `flatMap` shares all Context changes outward | `contextWrite` in an inner publisher has its own scope. | Treat each inner subscription's Context as an independent scope. |
| Calling `get` on an optional key that may be absent | Pipeline errors when the key does not exist. | Use `hasKey`, `getOrEmpty`, or `getOrDefault`. |
| Using Context instead of clear business parameters | Dependencies become hidden and hard to read during maintenance. | Put only cross-cutting metadata in Context; important business data should be passed explicitly. |

## 12. Context design checklist

Before putting metadata into Context, verify:

- Is this value request/subscription metadata or a business payload?
- Are keys standardized using constants or a dedicated type?
- Is the value required or optional; is the behavior when missing clearly defined?
- Is `contextWrite` placed downstream of operators that need to read Context?
- Are multiple `contextWrite` calls writing the same key, and is the override order intentional?
- Does Context continue to be read properly inside `flatMap` inner Publishers?
- Do scheduler boundaries expose incorrect assumptions about ThreadLocal?
- If integrating legacy libraries, are accessors and context propagation configured compatibly?
- Do tests cover initial Context, overrides, inner publishers, and multiple schedulers?

Reactor Context lets metadata travel with the subscription instead of depending on a thread. Once you understand the upstream propagation direction of Context, placement of `contextWrite`, and scope of nested Publishers, you can pass request ID, tenant, or tracing metadata cleanly through `Mono`/`Flux` pipelines, even when execution switches schedulers. Keep Context for small metadata, use immutable data, and test the boundaries where context is written or read.
