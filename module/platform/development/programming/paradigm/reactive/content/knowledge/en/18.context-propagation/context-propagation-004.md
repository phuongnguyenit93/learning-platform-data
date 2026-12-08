# Reading and writing context at subscription time

Within the **Context** chapter, this lesson explains how a Reactor pipeline reads and adds information bound to a subscriber as soon as subscription occurs. Details such as request correlation ID, current tenant, display locale, or authenticated identity often need to pass through many processing steps without adding them to the parameters of every function.

This lesson belongs to the **REACTIVE_PROGRAMMING** module. Module guidance: “Learn reactive thinking through asynchronous event streams, the Publisher–Subscriber contract, and Reactive Streams backpressure. Practice Mono, Flux, operator composition, scheduler control, error handling, and pipeline testing in the Java ecosystem.” Reactor provides `Context` and `ContextView` to store per-subscription information, along with `contextWrite` and `deferContextual` to write and read that information.

## 1. Why is per-subscription context needed?

Consider an order-processing request. Several steps in the pipeline may need the same tenant ID and trace ID:

- The query step needs the tenant to scope data.
- The logging step needs the trace ID to correlate events.
- A downstream service call needs routing or locale information.
- The result-processing step needs to retain the original request's context.

Passing every value through all methods can bloat function signatures and mix technical parameters into business data. Using `ThreadLocal` as the sole storage location may prevent the information from following the pipeline when execution switches to another thread.

Reactor Context solves this need with a key-value area bound to the subscriber. Information is propagated along the subscription and can be read at needed points in the processing chain.

```mermaid
flowchart LR
    A["Subscriber<br/>traceId, tenantId"] --> B["contextWrite"]
    B --> C["Reactor Pipeline"]
    C --> D["deferContextual"]
    D --> E["Query by tenant"]
    D --> F["Log with traceId"]
```

Context belongs to a specific subscription. Two subscribers to the same publisher can provide two different Contexts without changing the source data or sharing a global variable.

## 2. Context and ContextView

`Context` is an immutable key-value structure that Reactor passes along with the subscriber. `ContextView` is a read-only interface for operators to access existing values.

For example, declaring shared keys:

```java
private static final String TRACE_ID = "traceId";
private static final String TENANT_ID = "tenantId";
```

Context can be viewed as a small collection of information:

| Component | Role |
|---|---|
| Key | Identifies a value, e.g., `TRACE_ID` |
| Value | Information bound to the subscription, e.g., `"trace-42"` |
| `Context` | Immutable structure supporting adding, replacing, or deleting values |
| `ContextView` | Read-only view to inspect and retrieve values |

Context is not a `Map` that can be mutated in place. Operations such as `put` or `delete` create a new Context; they do not modify the old Context object.

```java
Context initial = Context.empty();

Context requestContext = initial
    .put(TRACE_ID, "trace-42")
    .put(TENANT_ID, "tenant-a");

Context updated = requestContext
    .put(TENANT_ID, "tenant-b");

Context withoutTrace = updated.delete(TRACE_ID);
```

After these transformations, `initial` remains empty, `requestContext` still holds tenant `tenant-a`, and `updated` holds tenant `tenant-b`. This is an important property that keeps subscriptions from accidentally overwriting each other's context.

Context does not accept `null` values. If a piece of information may not exist, omit the key from Context or use an explicit representation such as `Optional`, rather than trying to store `null`.

## 3. Reading context with deferContextual

`Mono.deferContextual` creates a publisher based on the subscriber's `ContextView` at subscription time. The function receiving `ContextView` is called only when the publisher is subscribed to, so it can read context data bound to that specific subscription.

```java
Mono<String> greeting =
    Mono.deferContextual(context ->
        Mono.just("Hello " + context.get("user"))
    );
```

The publisher above does not know the user's name when assembled. The name is read when a subscriber subscribes. That value can be provided using `contextWrite`:

```java
Mono<String> greeting =
    Mono.deferContextual(context ->
        Mono.just("Hello " + context.get("user"))
    )
    .contextWrite(context -> context.put("user", "Lan"));

greeting.subscribe(System.out::println);
```

The output is `Hello Lan`. `deferContextual` reads the subscriber's `ContextView`, while `contextWrite` adds the `user` key to the subscription before the source executes.

You can check for a key before reading to handle cases where context is not supplied:

```java
Mono<String> currentTenant =
    Mono.deferContextual(context -> {
        if (!context.hasKey(TENANT_ID)) {
            return Mono.error(
                new IllegalStateException("Missing tenantId")
            );
        }

        String tenantId = context.get(TENANT_ID);
        return Mono.just(tenantId);
    });
```

If the key is absent, the pipeline emits an error according to the chosen policy. If the key exists, the publisher emits the corresponding value.

When a valid default exists, `getOrDefault` can be used:

```java
Mono<String> locale =
    Mono.deferContextual(context ->
        Mono.just(context.getOrDefault("locale", "vi"))
    );
```

This is suitable for optional information such as locale or display format. For tenant ID or authenticated identity, it is usually better to require the key and fail if missing, rather than silently picking a default value.

## 4. Adding context with contextWrite

`contextWrite` creates a Context update boundary in the pipeline. The operator receives the current Context and returns a new Context; Reactor uses that new Context for upstream operators during subscription.

```java
Mono<Order> order =
    Mono.deferContextual(context -> {
        String tenantId = context.get(TENANT_ID);
        return orderRepository.findByTenant(tenantId, orderId);
    })
    .contextWrite(context ->
        context.put(TENANT_ID, "tenant-a")
    );
```

Here, `contextWrite` adds the tenant to Context before `deferContextual` runs. The repository reads the tenant from Context and executes the appropriate query.

Multiple values can be added at once:

```java
Mono<Result> result =
    service.execute(command)
        .contextWrite(context -> context
            .put(TRACE_ID, traceId)
            .put(TENANT_ID, tenantId)
            .put("locale", "vi")
        );
```

Each subscription can supply a different Context:

```java
Mono<String> currentTenant =
    Mono.deferContextual(context ->
        Mono.just(context.get(TENANT_ID))
    );

currentTenant
    .contextWrite(context -> context.put(TENANT_ID, "tenant-a"))
    .subscribe(value -> log.info("A: {}", value));

currentTenant
    .contextWrite(context -> context.put(TENANT_ID, "tenant-b"))
    .subscribe(value -> log.info("B: {}", value));
```

The two subscriptions read two different tenants. The `currentTenant` publisher can be reused; Context data is supplied separately for each subscriber.

## 5. Understanding Context propagation direction

A common point of confusion is that data and Context travel in opposite directions:

- Data signals `onNext` travel from upstream to downstream.
- Context is propagated from the downstream subscriber upstream during subscription.

Therefore, `contextWrite` is typically placed to the right of the operator reading Context so it updates information visible to operators on the left.

```java
Mono<String> value =
    Mono.deferContextual(context ->
        Mono.just(context.get("mode"))
    )
    .contextWrite(context ->
        context.put("mode", "fast")
    );
```

Order diagram:

```mermaid
flowchart LR
    A["deferContextual<br/>(reads mode)"] --> B["contextWrite<br/>(writes mode=fast)"] --> C["Subscriber"]
    C -. "Context propagates upstream" .-> B
    B -. "Updated Context" .-> A
    A -->|"onNext flows downstream"| C
```

You can read the expression left-to-right to follow the data flow, but when determining what Context an upstream operator sees, remember that Context propagates backward from the subscriber. A `contextWrite` affects only what is upstream of its placement; it does not mutate a global Context variable for all downstream operators.

For example, in the chain:

```java
source
    .contextWrite(context -> context.put("role", "worker"))
    .map(this::toView);
```

Context is updated for `source` upstream. Do not assume a downstream operator like `map` will read the just-written value by accessing Context directly. If an operator needs to read Context, use a Context-capable API and place the `contextWrite` boundary in a position matching the propagation direction.

## 6. Combining Context with defer and flatMap

`defer` postpones publisher creation until subscribe time, but does not pass `ContextView` directly to its callback. When you need to read Context while creating a publisher, use `deferContextual`.

```java
Mono<String> fromContext =
    Mono.deferContextual(context -> {
        String traceId = context.get(TRACE_ID);
        return Mono.just("trace=" + traceId);
    });
```

When you need to call another publisher based on Context data, you can return that publisher from the callback:

```java
Mono<OrderView> orderView =
    Mono.deferContextual(context -> {
        String tenantId = context.get(TENANT_ID);

        return orderRepository.findByTenant(tenantId, orderId)
            .map(OrderView::from);
    })
    .contextWrite(context -> context
        .put(TENANT_ID, tenantId)
        .put(TRACE_ID, traceId)
    );
```

Context is read at subscription time, and then the tenant value is used to build the query publisher. This style is useful when technical parameters needed to invoke a service are provided per subscription.

Inner publishers created within a Reactor pipeline generally continue receiving Context from the current subscriber. Thus, a `flatMap` step can create another publisher that still reads the subscription's Context:

```java
Mono<String> result =
    Mono.just(orderId)
        .flatMap(id ->
            Mono.deferContextual(context -> {
                String traceId = context.get(TRACE_ID);
                return orderService.load(id)
                    .map(order -> traceId + ":" + order.id());
            })
        )
        .contextWrite(context -> context.put(TRACE_ID, "trace-99"));
```

Context does not need to be passed as a parameter through every lambda. However, if an inner publisher is subscribed to independently by calling `subscribe()` manually, it creates a new subscription and does not automatically inherit the parent pipeline's Context. Return the publisher from `flatMap` or a combining operator instead of manually subscribing inside a callback.

## 7. Context stays with the subscription across scheduler switches

Reactor Context is bound to the subscriber, not directly to a specific thread. When a pipeline shifts execution across schedulers using `publishOn` or `subscribeOn`, Reactor operators can still access the subscription's Context.

```java
Mono<String> tracedResult =
    Mono.just("request")
        .publishOn(Schedulers.parallel())
        .flatMap(value ->
            Mono.deferContextual(context ->
                Mono.just(context.get(TRACE_ID) + ":" + value)
            )
        )
        .contextWrite(context ->
            context.put(TRACE_ID, "trace-202")
        );
```

Even though processing after `publishOn` may run on a thread from the parallel scheduler, the inner publisher still reads `TRACE_ID` from Context. Switching schedulers does not automatically clear Context.

This differs from `ThreadLocal`. ThreadLocal stores values per physical thread; when a pipeline switches to another thread, ThreadLocal values do not automatically move with it. Reactor Context propagates with the subscription and is the right choice for carrying metadata across reactive execution boundaries.

If integrating a legacy library that requires ThreadLocal, use an appropriate bridge mechanism and explicit configuration. Do not assume all ThreadLocals are automatically synchronized with Reactor Context. When using a context-propagation library, check the application's accessor configuration and propagation mode.

## 8. Updating and removing context information

Because Context is immutable, changing a value requires returning a new Context from `contextWrite`:

```java
Mono<String> operation =
    Mono.deferContextual(context ->
        Mono.just(context.get("locale"))
    )
    .contextWrite(context ->
        context.put("locale", "en")
    );
```

A key can be removed with `delete`:

```java
.contextWrite(context -> context.delete("temporaryToken"))
```

Deletion also only creates a new Context for what is upstream of that boundary. It does not alter the Context of other subscriptions.

If you need to merge a pre-built Context, use the appropriate Context-combining operations. Avoid storing continuously mutating business state in Context. Context is best suited for small, relatively stable metadata throughout a subscription, such as trace ID, tenant ID, locale, or authenticated security information.

Do not store large collections, buffers, or shared mutable objects in Context. Putting a mutable object in Context does not make that object immutable; references can still point to the same object and be mutated from multiple places.

## 9. Practical application: trace ID and tenant ID

A request-processing pipeline can receive tenant and trace ID at the application boundary and place them into Context. Deeper steps use them without adding technical parameters to every function:

```java
Mono<OrderView> handleRequest(
        String tenantId,
        String traceId,
        String orderId) {

    return Mono.deferContextual(context -> {
        String currentTenant = context.get(TENANT_ID);
        String currentTrace = context.get(TRACE_ID);

        log.info("Starting processing trace={}", currentTrace);

        return orderRepository
            .findByTenant(currentTenant, orderId)
            .map(OrderView::from);
    })
    .contextWrite(context -> context
        .put(TENANT_ID, tenantId)
        .put(TRACE_ID, traceId)
    );
}
```

Information is added to Context at the request boundary. The query reads the tenant from the current subscription, and logging uses the trace ID to correlate events.

Context does not authenticate a tenant or grant access permissions by itself. Tenant and identity values must be verified at a trusted boundary before being placed into Context; the repository and business layer still must enforce proper access checks. Context is only a vehicle for propagating information within the pipeline, not a standalone security mechanism.

Similarly, trace IDs should be generated or obtained from a trusted tracing system. Do not treat an arbitrary value from a request as a trusted identifier if the system needs uniqueness or anti-spoofing guarantees.

## 10. Testing Context with StepVerifier

Reading and writing Context can be tested using `StepVerifier`. Use `expectAccessibleContext` to verify that the subscriber receives the right key-value pairs:

```java
Mono<String> trace =
    Mono.deferContextual(context ->
        Mono.just(context.get(TRACE_ID))
    );

StepVerifier.create(
        trace.contextWrite(context ->
            context.put(TRACE_ID, "trace-test")
        )
    )
    .expectAccessibleContext()
    .contains(TRACE_ID, "trace-test")
    .then()
    .expectNext("trace-test")
    .verifyComplete();
```

Two independent subscriptions can be tested:

```java
Mono<String> tenant =
    Mono.deferContextual(context ->
        Mono.just(context.get(TENANT_ID))
    );

StepVerifier.create(
        tenant.contextWrite(context ->
            context.put(TENANT_ID, "tenant-a")
        )
    )
    .expectNext("tenant-a")
    .verifyComplete();

StepVerifier.create(
        tenant.contextWrite(context ->
            context.put(TENANT_ID, "tenant-b")
        )
    )
    .expectNext("tenant-b")
    .verifyComplete();
```

Another test can verify that a missing key is handled properly:

```java
StepVerifier.create(
        Mono.deferContextual(context -> {
            if (!context.hasKey(TENANT_ID)) {
                return Mono.error(
                    new IllegalStateException("missing tenant")
                );
            }
            return Mono.just(context.get(TENANT_ID));
        })
    )
    .expectErrorMessage("missing tenant")
    .verify();
```

These tests help detect misplaced `contextWrite` calls, forgotten required keys, or accidental Context sharing between subscriptions.

## 11. Common mistakes when using Context

- **Confusing Context with ThreadLocal.** Context follows the subscriber; ThreadLocal follows the physical thread.
- **Placing `contextWrite` on the wrong side.** Context propagates from downstream upstream, so Context-reading operators generally need to sit upstream of updates.
- **Trying to mutate Context in place.** Operations like `put` and `delete` return a new Context; you must return that result from the `contextWrite` function.
- **Reading a nonexistent key.** `get(key)` can raise an error if the key is absent; use `hasKey`, `getOrDefault`, or emit a clear business error.
- **Storing null values.** Context does not support null values; represent absence by omitting the key or using an appropriate data type.
- **Manually subscribing inside a pipeline.** A new subscription does not automatically inherit the parent pipeline's Context; return the publisher from `flatMap` or a combining operator.
- **Storing mutable state or large data.** Context should hold small, stable, request-scoped metadata.
- **Treating Context as an authorization mechanism.** Context only transports data; authentication and authorization must still be enforced by the appropriate business layer.

## 12. Practice exercise

A reactive API processes order lookup requests. Each subscription has two required pieces of metadata: `tenantId` and `traceId`. The repository needs the tenant ID to query, and logging steps need the trace ID.

Build a pipeline satisfying these requirements:

1. Declare stable keys for tenant ID and trace ID.
2. Use `contextWrite` to add both values at the subscription boundary.
3. Use `deferContextual` to read the tenant ID when starting the query.
4. Inside a `flatMap` step, read the trace ID to create log information or a trace-tagged result.
5. Switch the pipeline through `publishOn(Schedulers.parallel())` and verify Context remains readable after the scheduler boundary.
6. If tenant ID or trace ID is missing, emit a clear error.
7. Use `StepVerifier` to test two subscriptions with two different tenants and one missing-key case.

After practicing, explain why Context belongs to the subscriber, why `contextWrite` is usually placed after the Context-reading operator in a pipeline expression, and why Context still follows the subscription when the execution thread changes.
