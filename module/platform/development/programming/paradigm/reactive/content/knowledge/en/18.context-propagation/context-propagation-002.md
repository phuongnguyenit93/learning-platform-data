# Why ThreadLocal does not automatically follow an asynchronous chain

In Java applications, information such as request ID, current user, locale, or logging data is often stored in **ThreadLocal**. This approach works conveniently when a request is processed sequentially on a single thread: a filter sets the value at the start of the request, subsequent layers read that value, and the filter removes it upon completion.

A reactive pipeline has a different lifecycle. An operation may start on one thread, continue on another thread after switching schedulers, and interleave with many other operations on the same worker. Therefore, ThreadLocal is bound to the executing thread, not to a Publisher chain or a subscription. When an asynchronous execution flow switches threads, ThreadLocal values do not automatically follow it. This is why a context propagation model tailored to the reactive pipeline lifecycle is needed.

This lesson belongs to the **Context** chapter of the **REACTIVE_PROGRAMMING** module. The module teaches thinking in asynchronous event streams, the Publisher–Subscriber contract, and Reactive Streams backpressure; learners practice **Mono**, **Flux**, operator composition, scheduler control, error handling, and pipeline testing in the Java ecosystem. We will examine the limits of ThreadLocal, how to use Reactor Context, and when to bridge with ThreadLocal-based libraries.

## ThreadLocal stores data per thread

Each thread has its own ThreadLocal storage. When `set` is called, the value is bound to the thread executing the call. When another thread calls `get` on the same ThreadLocal object, it reads that thread's own storage rather than the value set on the previous thread.

~~~java
private static final ThreadLocal<String> REQUEST_ID =
    new ThreadLocal<>();

void handleRequest() {
    REQUEST_ID.set("req-42");
    try {
        service.process();
    } finally {
        REQUEST_ID.remove();
    }
}
~~~

In a synchronous flow on a single thread, methods invoked inside `service.process()` can read the same `REQUEST_ID`. The `finally` block clears the value so the thread can be reused for the next request without carrying stale data.

This model relies on the assumption that all work needing the context runs on the same thread. Reactive pipelines do not guarantee that assumption:

- `subscribeOn` may move source execution to another worker.
- `publishOn` switches downstream signal processing to another scheduler.
- `flatMap` may run multiple inner Publishers interleaved or concurrently.
- A scheduler frequently reuses workers across different subscriptions.

ThreadLocal has no awareness of which request those operations belong to. It only knows which thread is currently reading or writing the value.

## Why does switching schedulers lose context?

Suppose code sets a request ID in ThreadLocal and reads it after a `publishOn`:

~~~java
Mono<String> result = Mono.defer(() -> {
        REQUEST_ID.set("req-42");
        return Mono.just("data");
    })
    .publishOn(Schedulers.parallel())
    .map(value -> REQUEST_ID.get());
~~~

The source may run on the subscribing thread, while `map` runs on a `parallel` worker. That worker does not have the `req-42` value set on the source thread, so `REQUEST_ID.get()` typically returns `null` or a worker-specific value if something else set it.

Even without switching schedulers, relying on ThreadLocal can still cause bugs when multiple execution flows share a worker. One callback may set a value, and another callback running on the same worker may read the wrong value if setting and clearing are not properly managed. ThreadLocal isolates data by thread, whereas the application needs isolation by subscription or request.

The diagram below illustrates the difference:

~~~mermaid
flowchart TD
    A["Request A: ThreadLocal = req-A"] --> B["Create Publisher A"]
    B --> C["publishOn: worker-1"]
    D["Request B: ThreadLocal = req-B"] --> E["Create Publisher B"]
    E --> F["publishOn: worker-1"]
    C --> G["Worker-1 is reused"]
    F --> G
    G --> H["ThreadLocal belongs to worker, not A or B"]
~~~

The core issue is not that ThreadLocal is a bad API. It fits data whose lifecycle is tied to a thread. However, request context in a reactive pipeline has a lifecycle tied to a subscription and requires a dedicated propagation mechanism.

## Reactor Context binds context to a subscription

Project Reactor provides **Context** to propagate data per subscription. Context is an immutable key-value structure: each addition or modification produces a new Context. Context is passed alongside subscription signals through the pipeline, so the data does not depend on the current thread.

Context can be written with `contextWrite` and read with `deferContextual`:

~~~java
Mono<String> greeting = Mono.deferContextual(context -> {
    String userId = context.get("userId");
    return Mono.just("Hello " + userId);
}).contextWrite(context -> context.put("userId", "user-42"));
~~~

Upon subscription, Reactor provides the Context to the `deferContextual` callback. Even if subsequent operators execute on different schedulers, the `userId` value remains bound to the current subscription.

`ContextView` supplied to context-reading code is a read-only interface. When writing is needed, use `contextWrite` downstream of the pipeline segment that needs to read the value. Context propagates in the opposite direction to data: from the Subscriber upstream toward the Publisher during subscribe.

For example:

~~~java
Mono<String> user = Mono.deferContextual(context ->
        Mono.just(context.get("userId"))
    )
    .map(id -> "Processing " + id)
    .contextWrite(context -> context.put("userId", "user-42"));
~~~

Placing `contextWrite` after operators that need to read Context makes the value available as subscription travels upstream through those operators. If `contextWrite` is placed in a branch or position outside the subscription scope of the reading segment, that segment will not see the written key.

## Context is not a global variable

Context is created and bound to a subscription. Two subscriptions can use the same key with different values:

~~~java
Mono<String> currentUser = Mono.deferContextual(context ->
    Mono.just(context.get("userId"))
);

Mono<String> alice = currentUser
    .contextWrite(context -> context.put("userId", "alice"));

Mono<String> bob = currentUser
    .contextWrite(context -> context.put("userId", "bob"));
~~~

The subscription for `alice` reads `alice`; the subscription for `bob` reads `bob`. The two values do not overwrite each other even though they share the same pre-declared Publisher.

This characteristic is useful for:

- Request correlation IDs such as `traceId` or `correlationId`.
- Authenticated user identity within a request scope.
- Current locale or tenant of an operation.
- Information for logging, metrics, or tracing.

Do not use Context as a large data store or a shared mutable object. Context is designed to carry small contextual references per subscription. If you place a mutable object in Context and mutate it from multiple callbacks, the application still has to manage synchronization and shared state itself.

## Reading Context at different places in the pipeline

`deferContextual` is useful when you need to create a Publisher based on the context at subscribe time:

~~~java
Mono<Account> account = Mono.deferContextual(context -> {
    String tenantId = context.get("tenantId");
    return accountRepository.findForTenant(tenantId, accountId);
}).contextWrite(context -> context.put("tenantId", "tenant-7"));
~~~

Context can be read inside signal-observing operators via `Signal.getContextView()`:

~~~java
Mono<Account> account = accountRepository.findById(accountId)
    .doOnEach(signal -> {
        if (signal.isOnNext()) {
            String traceId = signal.getContextView()
                .getOrDefault("traceId", "unknown");
            logger.info("traceId={} account loaded", traceId);
        }
    })
    .contextWrite(context -> context.put("traceId", "trace-42"));
~~~

This allows logging with subscription-scoped values without manually setting ThreadLocal inside callbacks. For logging libraries that rely on ThreadLocal-based MDC, a context propagation bridge is needed if MDC is expected to be restored in each callback.

## Context flows through stream-combining operators

Context is propagated per subscription, so Reactor operators can preserve context when transitioning through inner Publishers. For example:

~~~java
Mono<String> result = Mono.just("order-42")
    .flatMap(orderId ->
        Mono.deferContextual(context -> {
            String tenant = context.get("tenantId");
            return orderService.load(tenant, orderId);
        })
    )
    .contextWrite(context -> context.put("tenantId", "tenant-7"));
~~~

The inner Publisher created inside `flatMap` can read the Context of the current subscription. This allows underlying services to receive request context without passing the same parameter through every method signature.

However, Context is only propagated within the Reactor subscription scope. When offloading work to an independent execution mechanism such as spawning a raw thread, submitting a Runnable to an executor outside Reactor, or invoking a callback API without context propagation integration, context will not appear there automatically. When crossing such boundaries, pass data explicitly or use an appropriate bridge tool.

## Bridging with ThreadLocal and external libraries

Some libraries still read information from ThreadLocal. Common examples are MDC in logging or security APIs that store the principal per thread. If an application needs to integrate them with Reactor, the **Micrometer Context Propagation** ecosystem can be used to register how known ThreadLocals are read and restored.

An illustrative accessor for MDC can be registered with `ContextRegistry`:

~~~java
ContextRegistry.getInstance().registerThreadLocalAccessor(
    "requestId",
    () -> MDC.get("requestId"),
    value -> MDC.put("requestId", value),
    () -> MDC.remove("requestId")
);
~~~

After registering the accessor and adding a compatible context-propagation dependency, current ThreadLocal values can be captured into Reactor Context at subscribe time using `contextCapture()`:

~~~java
Mono<String> result = service.call()
    .contextCapture();
~~~

`contextCapture()` collects values from registered ThreadLocals via their accessors and places them into the subscription's Context. It does not automatically discover every ThreadLocal in the application; only registered accessors participate in this process.

Reactor also has a mode that automatically restores ThreadLocals in callbacks. It can be enabled with:

~~~java
Hooks.enableAutomaticContextPropagation();
~~~

Automatic mode requires a compatible context-propagation integration and should be enabled during application startup before creating the subscriptions to which it applies. Restoration capabilities and scope depend on the Reactor version and the Micrometer Context Propagation library. Check the documentation for your specific version and test actual scheduler boundaries.

Bridging is helpful when integrating legacy libraries, but ThreadLocal should not be turned into the primary context store of an entire reactive application. Prefer Reactor Context for request data; use a bridge at the boundary with libraries that require ThreadLocal.

## Things to keep in mind when using Context

**Context is immutable:** operations such as `put` and `delete` return a new Context. You must use the returned value in the update function:

~~~java
// Correct: return the new Context.
.contextWrite(context -> context.put("traceId", "trace-42"))
~~~

Do not treat Context as a mutable map expecting other subscriptions to see modifications.

**Context is subscription-scoped:** each subscribe can supply its own set of values. Do not assume a Publisher declared once has only a single fixed Context.

**`contextWrite` order matters:** Context travels upstream on subscribe. Place `contextWrite` downstream of the reading operator so that operator sees the required key.

**Do not confuse Context with emitted data:** Context does not replace `onNext` elements. Business data that the Subscriber needs to process and display should still flow through the Publisher's element type; Context is for auxiliary information tied to the subscription.

**Do not store arbitrary secrets:** Context can be read by operators and libraries in the pipeline. Put only necessary information into it, and avoid logging the entire Context or placing passwords, raw tokens, and sensitive data into easily observable values.

## Testing Context with StepVerifier

You can verify that a Publisher reads the right Context:

~~~java
Mono<String> userId = Mono.deferContextual(context ->
    Mono.just(context.get("userId"))
);

StepVerifier.create(
        userId.contextWrite(context ->
            context.put("userId", "user-42"))
    )
    .expectNext("user-42")
    .verifyComplete();
~~~

You can verify that two subscriptions do not accidentally share values:

~~~java
StepVerifier.create(
        userId.contextWrite(context -> context.put("userId", "alice"))
    )
    .expectNext("alice")
    .verifyComplete();

StepVerifier.create(
        userId.contextWrite(context -> context.put("userId", "bob"))
    )
    .expectNext("bob")
    .verifyComplete();
~~~

To verify that Context is present in the subscription, `StepVerifier` provides `expectAccessibleContext()`:

~~~java
Mono<String> source = Mono.deferContextual(context ->
    Mono.just(context.get("traceId"))
);

StepVerifier.create(
        source.contextWrite(context -> context.put("traceId", "trace-42"))
    )
    .expectAccessibleContext()
    .contains("traceId", "trace-42")
    .then()
    .expectNext("trace-42")
    .verifyComplete();
~~~

When testing context propagation to ThreadLocal, run tests in a configuration with the corresponding accessors and propagation mode enabled. Verify the value inside callbacks after a scheduler switch, and confirm that the ThreadLocal value is cleared or restored after the callback so it does not leak to other work sharing the worker.

## Common misconceptions

| Misconception | Consequence | Correct understanding |
|---|---|---|
| ThreadLocal follows the Publisher | Value can be lost after switching threads | ThreadLocal is bound to a thread; Context is bound to a subscription |
| Using `publishOn` to propagate context | Only switches the scheduler processing signals | Use Reactor Context or an appropriate bridge |
| Context is a shared mutable map | Subscriptions can affect each other's state if holding mutable objects | Context is immutable; updates return a new Context |
| `contextCapture()` captures every ThreadLocal | Values without an accessor will not be collected | Register an accessor for each ThreadLocal type that needs bridging |
| Cancellation or executors outside Reactor retain Context | Context can be lost across independent execution boundaries | Pass explicitly or integrate context propagation |
| Context replaces business data | Subscriber does not receive data via `onNext` | Use Context for metadata; use Publisher elements for data |

## Design principles

When request context needs to be propagated through a reactive pipeline, determine:

1. Which information belongs to the request or subscription rather than a thread?
2. Which operators need to read that information, and can they use `deferContextual` or `ContextView`?
3. Is `contextWrite` placed downstream of the reading operators?
4. Does work cross out of the Reactor subscription to an external executor or callback?
5. Does the integrated library require ThreadLocal, or does it offer an API accepting explicit context?
6. If a bridge is needed, which accessors are registered and when are values captured/restored?
7. Do tests cover scheduler switches, multiple subscriptions, and ThreadLocal cleanup after callbacks?

ThreadLocal does not automatically follow an asynchronous chain because it stores data per thread, whereas reactive pipelines require per-subscription context. Reactor Context solves in-pipeline context propagation; Micrometer Context Propagation can bridge to libraries that still depend on ThreadLocal. Clearly separating these two mechanisms keeps request context consistent across schedulers without unintentionally sharing data between tasks reusing the same thread.
