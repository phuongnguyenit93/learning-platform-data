# Reactor Context and How It Differs from ThreadLocal Context

Reactor can shift a processing flow across multiple threads when using `publishOn`, `subscribeOn`, or other schedulers. Because of this, context bound to the current thread via `ThreadLocal` does not automatically follow the entire reactive chain. Reactor solves this need with **Reactor Context**: a data container attached to a subscription that upstream operators can read even when execution changes threads.

OpenTelemetry Java has **OpenTelemetry Context** to carry the active span, baggage, and other contextual data. By default, activating OpenTelemetry Context relies on a thread-bound `ContextStorage`. When using Reactor, instrumentation or a bridge is required to link OpenTelemetry Context with Reactor Context.

These three concepts have distinct scopes:

- Reactor Context is bound to a subscriber/subscription, not a fixed thread.
- `ThreadLocal` is bound to the current thread.
- OpenTelemetry Context carries tracing and propagation context; how the current `Context` is stored depends on `ContextStorage` and the active integration.

## 1. Why is ThreadLocal insufficient for reactive pipelines?

In the imperative model, a request usually runs on the same thread for most of its call stack. Data placed in a `ThreadLocal` can be read by functions called synchronously on that thread.

A reactive pipeline can switch threads:

```mermaid
flowchart LR
    A[HTTP request thread] --> B[subscribeOn scheduler]
    B --> C[worker thread]
    C --> D[publishOn scheduler]
    D --> E[another worker thread]
```

If a value is stored only in `ThreadLocal` on thread A, operators running on thread C or E may not see it. Thread pools also reuse threads across many subscriptions, so an uncleaned `ThreadLocal` can expose context from an earlier request to a later one.

`ThreadLocal` remains useful for imperative libraries and APIs that read data from the current thread. However, in reactive code, it should not be treated as the default mechanism for propagating context across a pipeline.

## 2. Reactor Context is bound to a subscription

Reactor Context is an immutable key-value structure attached to a subscriber. It travels along the subscription flow and can be read by operators via `deferContextual`.

Example:

```java
Mono<String> result = Mono.deferContextual(contextView -> {
    String requestClass =
        contextView.getOrDefault("request.class", "standard");

    return Mono.just("processing " + requestClass);
}).contextWrite(context -> context.put("request.class", "priority"));
```

`contextWrite` creates a new `Context` for the upstream portion of the chain. `deferContextual` reads `Context` at subscription time, not when the publisher is assembled.

This distinction matters: Reactor Context is not a global variable. Each subscription can carry its own `Context`, even if multiple subscriptions share the exact same publisher.

### 2.1 Position of contextWrite affects which operators see values

Reactor Context propagates from downstream to upstream during subscription. Accordingly, a `contextWrite` placed at the end of a chain segment supplies values to `deferContextual` operators positioned upstream of it.

```java
Mono<String> flow =
    Mono.deferContextual(ctx ->
        Mono.just(ctx.getOrDefault("tenant.tier", "standard"))
    )
    .map(tier -> "tier=" + tier)
    .contextWrite(ctx -> ctx.put("tenant.tier", "gold"));
```

If `contextWrite` is placed on a branch outside the subscription path of the operator trying to read it, that operator will not see the value. When debugging, check the placement of `contextWrite` in the chain rather than assuming it behaves like a global variable assignment.

### 2.2 Immutable Context

Operations such as `put` return a new `Context`. They do not mutate the prior `Context`.

```java
reactor.util.context.Context original =
    reactor.util.context.Context.empty();

reactor.util.context.Context withRequest =
    original.put("request.class", "priority");
```

This immutable design keeps subscriptions isolated and prevents one request from overwriting another request's `Context`.

## 3. How do ThreadLocal and Reactor Context differ?

| Criterion | ThreadLocal | Reactor Context |
| --- | --- | --- |
| Bound to | Thread | Subscriber/subscription |
| Scope | Current thread | Subscription's reactive chain |
| On thread switch | Does not propagate automatically | Remains accessible across Reactor operators |
| How to read | `ThreadLocal.get()` | `deferContextual` / `ContextView` |
| How to write | `ThreadLocal.set()` | `contextWrite` |
| Main risk | Leakage across tasks sharing a thread | Misplaced operator or missing Context in target branch |

An application may use both mechanisms. For instance, Reactor Context holds request metadata across a reactive chain; an integration may temporarily restore corresponding values into `ThreadLocal` when invoking an imperative library.

Restoring `ThreadLocal` must be tightly scoped and cleaned up after the callback. Never set a `ThreadLocal` on a worker thread and expect Reactor to clear it automatically.

## 4. OpenTelemetry Context is not Reactor Context

Both OpenTelemetry Context and Reactor Context are immutable key-value data structures, yet they are separate APIs serving different roles.

| Concept | Role | Example |
| --- | --- | --- |
| OpenTelemetry Context | Carries active span, baggage, and context propagation | `io.opentelemetry.context.Context` |
| Reactor Context | Carries per-subscription data across operators | `reactor.util.context.Context` |
| ThreadLocal | Stores values attached to the current thread | `ThreadLocal<T>` |

Do not confuse the two classes named `Context`. When writing Java files that reference both APIs, use fully qualified names or selective imports to avoid confusion.

OpenTelemetry Context is typically activated on a thread via `makeCurrent()`. In a reactive pipeline, an operator can execute across different threads. Without an integration, calling `Span.current()` in an operator after a scheduler switch can return an invalid or unexpected span.

## 5. Integrating OpenTelemetry with Reactor

When using the Java agent or compatible instrumentation, OpenTelemetry can instrument Reactor operators and propagate OpenTelemetry Context through the reactive chain. Exact mechanics depend on the agent, Reactor, and instrumentation versions in use.

If an integration already handles propagation, prefer it over wrapping operators manually. This reduces the risk of malformed nested `Scope`s, duplicate context propagation, or forgotten restoration.

When using a self-managed SDK or a pipeline lacking Reactor instrumentation, an application may need an explicit bridge between OpenTelemetry Context and Reactor Context. The bridge must capture `Context` at the right boundary, store it inside Reactor Context, and re-activate it inside callbacks that invoke imperative code or OpenTelemetry APIs.

### 5.1 Example: carrying OpenTelemetry Context inside Reactor Context

The following example shows a manual bridge for a synchronous block inside a reactive pipeline:

```java
import io.opentelemetry.context.Scope;
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

private static final Object OTEL_CONTEXT_KEY = "otel.context";

public Mono<Inventory> loadInventory(String sku) {
    io.opentelemetry.context.Context captured =
        io.opentelemetry.context.Context.current();

    return Mono.deferContextual(view -> {
        io.opentelemetry.context.Context otelContext =
            view.getOrDefault(OTEL_CONTEXT_KEY, captured);

        return Mono.fromCallable(() -> {
            try (Scope scope = otelContext.makeCurrent()) {
                return inventoryRepository.load(sku);
            }
        }).subscribeOn(Schedulers.boundedElastic());
    }).contextWrite(context ->
        context.put(OTEL_CONTEXT_KEY, captured)
    );
}
```

In this example:

- OpenTelemetry Context is captured when the method is called, while the desired request context is current.
- That context snapshot is stored in Reactor Context.
- `deferContextual` reads the snapshot at subscription time.
- The `Callable` can run on a `boundedElastic` worker.
- `makeCurrent()` activates OpenTelemetry Context on that worker while invoking the repository.
- `try-with-resources` closes the `Scope` on that same worker.

This snippet only wraps the synchronous imperative call. If a downstream operator also needs `Span.current()`, that operator likewise needs instrumentation or a corresponding context activation block. Never hold a `Scope` open across the entire reactive chain.

### 5.2 When is a manual bridge unnecessary?

If the Java agent or framework already propagates context through Reactor, do not add a manual bridge on the same chain without verifying behavior first. Duplicate bridges can produce unnecessary nested `Scope`s or overwrite `Context`.

Before writing a custom bridge, verify:

- Whether the agent loads Reactor instrumentation.
- Whether your Reactor version is within the supported range.
- Whether Trace IDs survive `publishOn` and `subscribeOn`.
- Whether child spans keep the right parent after scheduler switches.
- Whether logs inside operators emit the right trace ID and span ID.

## 6. Baggage inside Reactor Context

Baggage is OpenTelemetry data that can cross service boundaries when a matching propagator is configured. Reactor Context merely helps retain OpenTelemetry Context inside a reactive chain; it does not automatically turn arbitrary data into baggage.

For example, capture an OpenTelemetry Context containing baggage and store that `Context` in Reactor Context. When the `Context` is re-activated on a worker, `Baggage.current()` can read that baggage.

Never dump the entire Reactor Context into baggage. Reactor Context can hold internal objects, large payloads, or sensitive data that must not cross the network. Select only small, vetted key-value pairs that genuinely need cross-service propagation.

## 7. ThreadLocal accessors and Micrometer Context Propagation

Some imperative libraries still require reading `ThreadLocal`s while running inside a Reactor application. Micrometer Context Propagation provides a mechanism to register accessors that capture values from `ThreadLocal`s and restore them from a matching context.

With Reactor, integration depends on the Reactor version and the context propagation library. Reactor includes context propagation features, including an automatic propagation mode when enabled. Check version compatibility and activation details in your deployed version's documentation.

Concepts to distinguish:

- **ThreadLocalAccessor:** defines how to read, set, and reset a `ThreadLocal` value.
- **ContextRegistry:** registry where accessors participating in propagation are registered.
- **Reactor Context:** storage holding subscription-scoped values.
- **Automatic context propagation:** restores registered values into `ThreadLocal`s around supported callbacks.

Automatic propagation does not mean every `ThreadLocal` in the JVM is copied automatically. Only registered accessors and supported integration points participate.

For OpenTelemetry, prefer the Java agent or official compatible integrations. If building a custom bridge with Micrometer, avoid registering two mechanisms that both manage OpenTelemetry Context without understanding their exact ordering and scope.

## 8. contextCapture and contextWrite

These two mechanisms serve different purposes:

| API | Purpose |
| --- | --- |
| `contextWrite(...)` | Writes or transforms Reactor Context for upstream operators |
| `deferContextual(...)` | Reads Reactor Context at subscription time |
| `contextCapture()` | Captures values from registered `ThreadLocalAccessor`s into Reactor Context at subscription time |
| OpenTelemetry `Context.wrap(...)` | Activates an OpenTelemetry Context inside a callback or task |

`contextCapture()` is not the same as `Context.wrap(...)`. One interacts with Reactor/Micrometer context propagation; the other is OpenTelemetry's callback wrapper for activating OpenTelemetry Context.

If using Reactor's automatic propagation, verify whether `contextCapture()` is still needed in a given case. Do not stack every API defensively at once, as multiple capture/restore layers make debugging hard.

## 9. Avoid reading ThreadLocal directly inside operators

The following example is unsafe if the pipeline can switch threads:

```java
private static final ThreadLocal<String> REQUEST_CLASS =
    new ThreadLocal<>();

Mono<String> flow = Mono.just("start")
    .publishOn(Schedulers.parallel())
    .map(value -> value + ":" + REQUEST_CLASS.get());
```

The thread executing `map` may differ from the thread that called `REQUEST_CLASS.set(...)`. The result can be `null` or a stale value belonging to a different request if the thread pool leaked state.

For data needed only within the reactive chain, use Reactor Context:

```java
Mono<String> flow = Mono.deferContextual(ctx ->
    Mono.just("request=" + ctx.get("request.class"))
)
.publishOn(Schedulers.parallel())
.contextWrite(ctx -> ctx.put("request.class", "priority"));
```

If an imperative library strictly requires `ThreadLocal`, integrate an accessor/context propagation or wrap the exact callback instead of reading `ThreadLocal` directly inside operators.

## 10. Common errors when propagating Context across Reactor

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Trace ID lost after `publishOn` | OpenTelemetry Context not bridged across Reactor | Enable matching instrumentation or use a verified bridge |
| `ThreadLocal` returns `null` in operator | Operator executes on a different thread | Use Reactor Context or an accessor |
| Subsequent request reads wrong `ThreadLocal` | `ThreadLocal` not cleaned on worker | Use managed capture/restore mechanisms |
| `deferContextual` misses key | `contextWrite` misplaced or on another subscription branch | Check Context propagation direction and operator placement |
| Child span has wrong parent | OpenTelemetry Context lost or overwritten | Inspect Context snapshot and Reactor integration |
| Baggage never reaches target service | Stored only in Reactor Context without propagator injection | Configure baggage propagator and inspect headers |
| Duplicate spans created | Both agent and manual bridge instrument the flow | Establish a single primary propagation mechanism |
| Context persists after task ends | `Scope` unclosed or `ThreadLocalAccessor` fails to reset | Use `try-with-resources` and check cleanup |

## 11. End-to-end verification in Spring WebFlux

A test should cross at least one scheduler boundary:

1. Send an HTTP request to a WebFlux endpoint.
2. Confirm the server span is created.
3. Read the trace ID inside an operator before switching schedulers.
4. Use `publishOn` or `subscribeOn` to switch threads.
5. Verify OpenTelemetry Context remains active in callbacks after the thread switch.
6. Invoke an instrumented HTTP client or database operation.
7. Confirm the child span has the right parent.
8. Emit a log inside the callback and verify trace ID/span ID.
9. Send multiple concurrent requests to detect Context cross-talk across subscriptions.
10. Verify no `ThreadLocal` or `Scope` remains leaked after completion.

Do not test only a single sequential request. Context bugs typically surface when multiple subscriptions run concurrently or worker threads are reused.

## 12. Design principles

- Use Reactor Context for data bound to a reactive subscription.
- Use `ThreadLocal` only for imperative libraries with strict thread scope.
- Use OpenTelemetry Context to carry spans, baggage, and tracing metadata.
- Prefer compatible agent/instrumentation for Reactor propagation whenever possible.
- Build manual bridges only when capture and activation points are clearly defined.
- Never keep a `Scope` open across a reactive chain or across multiple threads.
- Never assume `publishOn` and `subscribeOn` propagate `ThreadLocal`.
- Never copy the entire Reactor Context into baggage.
- Test concurrent subscriptions and thread reuse.
- Keep one clear owner responsible for restoring OpenTelemetry Context to avoid duplicate bridges.

Reactor Context lets contextual data travel with a subscription rather than depending on a fixed thread. `ThreadLocal` still serves imperative APIs, while OpenTelemetry Context carries tracing state. When all three mechanisms are integrated cleanly, Java/Spring Boot applications can switch schedulers while keeping trace parents, baggage, and log correlation intact without leaking context across requests.
