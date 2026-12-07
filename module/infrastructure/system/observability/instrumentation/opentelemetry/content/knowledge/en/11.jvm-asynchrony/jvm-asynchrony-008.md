# Assembly Time, Subscription Time, and Reactive Completion

In Java/Spring Boot applications using Reactor or Spring WebFlux, a `Mono`/`Flux` chain is normally assembled before any actual work runs. Code calling `map`, `flatMap`, or `retryWhen` primarily describes how data will be processed; the publisher starts executing only when a subscriber subscribes. Data then flows through signals such as `onNext`, `onError`, `onComplete`, or terminates via cancellation.

This lifecycle directly impacts OpenTelemetry. Creating a span at assembly time can cause multiple subscriptions to share one span or cause the span to end before data is processed. Opening a `Scope` and holding it across an asynchronous chain can span multiple threads and leak context. Spans should be created at the proper subscription boundary, context propagated across scheduler boundaries, and spans ended when the publisher completes, errors, or is cancelled.

Within module `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`, this lesson connects the JVM reactive lifecycle with span lifecycles. We examine assembly, subscription, signal emission, and termination; handling multiple subscriptions, retries, cancellation, and thread switches; and distinguishing Reactor Context from OpenTelemetry Context.

## 1. Four stages in the reactive lifecycle

A reactive publisher typically passes through the following phases:

| Phase | What happens | Impact on tracing |
|---|---|---|
| Assembly | Application calls `map`, `flatMap`, `filter`, `retryWhen` to define the pipeline | Business work has not necessarily run; do not start spans here by default |
| Subscription | Subscriber subscribes and triggers processing | Appropriate moment to start a span per publisher execution |
| Signal processing | `onNext`, `onError`, `onComplete` pass through operators; threads may switch | Callbacks need accurate context where they run |
| Termination | Publisher completes, errors, or is cancelled | End the span exactly once and record the corresponding outcome |

Diagram of a `Mono` chain:

```mermaid
sequenceDiagram
    participant App as Spring service
    participant P as Mono publisher
    participant S as Subscriber
    participant O as OpenTelemetry span
    App->>P: Assemble pipeline (assembly)
    Note over App,P: No business work running yet
    App->>S: subscribe()
    S->>O: Create span for execution
    S->>P: Request data
    P-->>S: onNext / onComplete
    P-->>S: or onError
    S->>O: Record outcome and end span
```

With a cold publisher, each subscription normally initiates a new execution. With a hot publisher, multiple subscribers may observe a single actively emitting source. Span boundaries must therefore reflect what is actually being measured: one subscription, one request, one retry attempt, or a shared source stream.

## 2. Why should spans not be created at assembly time?

The following snippet creates a span when the method is called:

```java
public Mono<Order> createOrder(CreateOrderCommand command) {
    Span span = tracer.spanBuilder("order.create").startSpan();

    return orderRepository.save(Order.from(command))
            .doFinally(signal -> span.end());
}
```

This code can cause several problems:

- If the publisher is subscribed to multiple times, separate executions share one span.
- The span starts before the subscriber actually runs the pipeline, so its duration may include idle wait outside the work being measured.
- If the publisher is never subscribed to, the span may never end.
- If the publisher is cached or shared, a single span no longer corresponds to a specific request.

For work measured per subscription, use `Mono.defer` or `Flux.defer` to create the span upon subscription:

```java
public Mono<Order> createOrder(CreateOrderCommand command) {
    return Mono.defer(() -> {
        Span span = tracer.spanBuilder("order.create").startSpan();

        return orderRepository.save(Order.from(command))
                .doFinally(signal -> span.end());
    });
}
```

Every subscription to this publisher invokes `defer`'s supplier, allowing each run to create its own span. In real applications, add parent context, record exceptions/status, and restore context in callbacks as shown in the sections below.

## 3. Capturing parent context at the right boundary

When an HTTP request enters WebFlux, server instrumentation may already have extracted `traceparent` and activated a server span. If a service method is invoked under that context, you can capture parent context before returning the publisher:

```java
public Mono<Order> createOrder(CreateOrderCommand command) {
    Context parentContext = Context.current();

    return Mono.defer(() -> {
        Span span = tracer.spanBuilder("order.create")
                .setParent(parentContext)
                .startSpan();

        Context spanContext = parentContext.with(span);
        // Build publisher and bind span lifecycle in subsequent steps.
        return buildOrderPipeline(command, span, spanContext);
    });
}
```

Capturing here is valid only when the service method is called at a boundary where the request's OpenTelemetry Context is active. If the application uses a Reactor context bridge, the parent can be provided via Reactor `Context` instead of the current `ThreadLocal`. Never call `Context.current()` on an arbitrary thread after the pipeline has switched schedulers and assume it still reflects the originating request context.

`setParent(parentContext)` explicitly sets the span's parent. `parentContext.with(span)` creates a new OpenTelemetry Context holding the newly created span. That context can be activated inside synchronous callbacks or stored in Reactor Context for operators to consume.

## 4. Scopes must wrap only synchronous callbacks

`Span.makeCurrent()` returns a `Scope` bound to the current thread. A `Scope` must be closed on the same thread and within a short block. Never open a `Scope` before returning a `Mono` and hold it open while the publisher runs; the pipeline may continue on other threads or schedulers.

Appropriate pattern for a synchronous callback:

```java
private void recordOrderEvent(Context spanContext, Span span) {
    try (Scope scope = spanContext.makeCurrent()) {
        span.addEvent("order.persisted");
        logger.info("Order persisted");
    }
}
```

When the callback finishes, `Scope` restores the prior context on that thread. If the next signal runs on another thread, that callback needs its own context propagation and activation. Having a `Scope` in one callback does not automatically give all callbacks in the chain the same `ThreadLocal` context.

## 5. Example: managing spans per subscription and signal

The following example creates one span per subscription, carries `spanContext` so callbacks can activate the right context, records errors on `onError`, and ends the span in `doFinally`:

```java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.Scope;
import reactor.core.publisher.Mono;
import reactor.core.publisher.SignalType;

public Mono<Order> createOrder(CreateOrderCommand command) {
    Context parentContext = Context.current();

    return Mono.defer(() -> {
        Span span = tracer.spanBuilder("order.create")
                .setParent(parentContext)
                .startSpan();
        Context spanContext = parentContext.with(span);

        Mono<Order> work;
        try (Scope scope = spanContext.makeCurrent()) {
            work = orderRepository.save(Order.from(command));
        }

        return work
                .doOnEach(signal -> {
                    if (signal.isOnNext()) {
                        try (Scope scope = spanContext.makeCurrent()) {
                            span.addEvent("order.persisted");
                        }
                    } else if (signal.isOnError()) {
                        try (Scope scope = spanContext.makeCurrent()) {
                            span.recordException(signal.getThrowable());
                            span.setStatus(StatusCode.ERROR);
                        }
                    }
                })
                .doFinally(signalType -> {
                    try (Scope scope = spanContext.makeCurrent()) {
                        if (signalType == SignalType.CANCEL) {
                            span.addEvent("order.processing.cancelled");
                        }
                    } finally {
                        span.end();
                    }
                });
    });
}
```

This pattern illustrates business callback handling. In production, if the repository or reactive driver is auto-instrumented, use supported integration/context propagation so driver spans become proper children when the publisher is actually subscribed to. Calling `repository.save()` inside a `Scope` only activates context while obtaining the publisher; it does not carry `ThreadLocal` across the entire asynchronous execution.

If the application already uses the OpenTelemetry Java Agent with Reactor instrumentation, the agent can propagate OpenTelemetry Context across supported operators. In that case, avoid adding duplicate manual bridges. If managing propagation manually, store the context in Reactor Context and re-activate it inside callbacks interacting with `ThreadLocal`-based APIs.

## 6. Reactor Context and OpenTelemetry Context are separate mechanisms

Reactor `Context` is immutable metadata attached to a subscription. It propagates along the pipeline and can be read in operators supporting `deferContextual` or `Signal.getContextView()`. OpenTelemetry `Context` is OpenTelemetry's context, typically activated on the current thread via `Context.makeCurrent()`.

The two contexts can be bridged, yet they are not automatically identical across every configuration. A bridge or instrumentation can store OpenTelemetry Context in Reactor Context and restore it in callbacks. Without a bridge, `Context.current()` may return the current thread's context rather than the subscription's context.

Example explicitly storing context in Reactor Context:

```java
private static final String OTEL_CONTEXT_KEY = "otel-context";

public Mono<Order> loadOrder(String orderId) {
    return Mono.defer(() -> {
        Context parent = Context.current();
        Span span = tracer.spanBuilder("order.load")
                .setParent(parent)
                .startSpan();
        Context spanContext = parent.with(span);

        return orderRepository.findById(orderId)
                .doOnEach(signal -> {
                    Context signalContext = signal.getContextView()
                            .getOrDefault(OTEL_CONTEXT_KEY, spanContext);
                    try (Scope scope = signalContext.makeCurrent()) {
                        if (signal.isOnError()) {
                            span.recordException(signal.getThrowable());
                            span.setStatus(StatusCode.ERROR);
                        }
                    }
                })
                .doFinally(signal -> span.end())
                .contextWrite(context -> context.put(
                        OTEL_CONTEXT_KEY, spanContext));
    });
}
```

This code illustrates storing OpenTelemetry Context in Reactor Context and restoring it inside `doOnEach`. Span creation sits inside `Mono.defer`, so each subscription receives its own span. Here `Context.current()` must be invoked at subscription time on a thread where the parent context is already restored; if the WebFlux boundary lacks a bridge, obtain the parent from Reactor Context populated by the request entry layer. In applications using the Java Agent or Micrometer Context Propagation, prefer official integrations and verify supported Reactor/Spring Boot versions.

`contextWrite` affects the context seen by upstream operators when subscription executes. Place it appropriately in the chain; downstream operators cannot read changes added upstream as if it were a mutable variable. When using `deferContextual`, verify operator order and `contextWrite` placement with a focused test.

## 7. `defer`, `deferContextual`, and `doOnSubscribe`

Operators execute at different times:

| Operator | When it runs | Appropriate use |
|---|---|---|
| `Mono.just(value)` | Value is evaluated at assembly time | Emitting an already computed value |
| `Mono.defer(supplier)` | Calls supplier per subscription | Creating per-execution spans or resources |
| `Mono.deferContextual(fn)` | On subscribe, with subscriber's Reactor Context | Reading subscription-bound metadata |
| `doOnSubscribe` | When subscriber subscribes at that operator's position | Observing subscription events, not replacing lazy pipeline creation |
| `doOnNext` | When a value is emitted | Synchronous side effects for `onNext` signals |
| `doOnError` | When an error occurs | Synchronous error recording; does not recover like `onErrorResume` |
| `doFinally` | On complete, error, or cancel | Resource cleanup and ending the span |

`doOnSubscribe` is useful for counting subscriptions or logging, though not always the best place to create a span. `defer` makes per-subscription execution creation explicit. `deferContextual` fits when logic must read Reactor Context at subscription time.

Do not write `Mono.just(expensiveCall())` expecting `expensiveCall()` to be deferred until subscription; Java evaluates the argument before calling `Mono.just`. Use `Mono.fromCallable(...)` or `Mono.defer(...)` to defer execution.

## 8. Ending spans on complete, error, or cancel

Reactive publishers have three common terminal outcomes:

- `onComplete`: the publisher finishes normally.
- `onError`: the publisher terminates with an error.
- `cancel`: the subscriber no longer wants data and cancels the subscription.

`doFinally` receives a `SignalType` covering all three cases. It is the natural place to release resources or invoke `span.end()` exactly once. If an exception needs recording, do so in `doOnError` or `doOnEach` before `doFinally` ends the span.

Cancellation is not necessarily an error. It can occur when a client disconnects, an upstream caller times out, or an operator stops requesting items. You can record a `cancelled` event or attribute, without automatically assigning `StatusCode.ERROR` to every cancellation. Decide according to business semantics and your application's observability policy.

If multiple `doFinally` branches or wrapper layers interact with the span, avoid calling `end()` multiple times. Assign one owner for the span lifecycle and have other layers only record events/attributes.

## 9. Retries create multiple subscriptions

`retry` and `retryWhen` work by resubscribing to the source publisher on qualifying errors. Therefore, where you create the span determines whether it represents the entire operation or each individual attempt.

- A span created outside the retried publisher represents the whole operation across all attempts.
- A span created inside `Mono.defer` on the retried source is created afresh for each attempt.
- You can use both levels: an enclosing business span and a child span per attempt.

Structural outline example:

```java
public Mono<PartnerResult> callPartner(Request request) {
    Context parent = Context.current();

    return Mono.defer(() -> {
        Span operation = tracer.spanBuilder("partner.call")
                .setParent(parent)
                .startSpan();
        Context operationContext = parent.with(operation);

        Mono<PartnerResult> attempts = Mono.defer(() -> {
            Span attempt = tracer.spanBuilder("partner.call.attempt")
                    .setParent(operationContext)
                    .startSpan();
            Context attemptContext = operationContext.with(attempt);

            return partnerClient.call(request)
                    .doOnError(error -> {
                        try (Scope scope = attemptContext.makeCurrent()) {
                            attempt.recordException(error);
                            attempt.setStatus(StatusCode.ERROR);
                        }
                    })
                    .doFinally(signal -> attempt.end());
        }).retryWhen(retryPolicy);

        return attempts
                .doOnError(error -> {
                    try (Scope scope = operationContext.makeCurrent()) {
                        operation.setAttribute("app.operation.outcome", "failure");
                        operation.setStatus(StatusCode.ERROR);
                    }
                })
                .doOnSuccess(result -> {
                    try (Scope scope = operationContext.makeCurrent()) {
                        operation.setAttribute("app.operation.outcome", "success");
                    }
                })
                .doFinally(signal -> operation.end());
    });
}
```

This illustrates the structure: `operation` is created once per outer subscription; `attempt` is recreated each time `retryWhen` resubscribes to the inner publisher. Add client instrumentation context handling appropriate to your actual framework and version. If `partnerClient` is auto-instrumented, check whether the automatic client span already represents each attempt to avoid creating duplicate spans.

When all attempts fail, attempt spans record individual call errors and the business span records the final failure outcome. If one attempt fails and a later attempt succeeds, the failed attempt keeps `ERROR`, while the business span can complete normally and record a recovery event.

## 10. How cold, hot, cache, and share affect spans

Not every publisher maps one subscription to one independent business execution:

| Publisher type | Behavior | Tracing note |
|---|---|---|
| Cold publisher | Each subscriber triggers a fresh execution | `defer` can create a separate span per subscription |
| Hot publisher | Emits items independently of any specific subscriber | Spans may describe either the source stream or individual subscribers; pick clear boundaries |
| `cache()` | Caches signals so subsequent subscribers replay without re-running the source | Do not create a new source-call span if cached work does not re-execute |
| `share()`/`publish().refCount()` | Multiple subscribers may share a single upstream subscription | One upstream span may represent the shared source rather than each subscriber |

If you create a span at assembly time and attach it to a `cache()`d publisher, later subscribers may observe an already-ended span or share a span that misrepresents their requests. Decide whether you want to measure the upstream call, each subscriber, or each request before choosing where to start the span.

## 11. Scheduler switches and callbacks

Operators like `publishOn` and `subscribeOn` can change execution threads. `ThreadLocal` context does not follow onto the new thread automatically without instrumentation or a context propagation bridge.

In Spring Boot applications:

- OpenTelemetry Java Agent can instrument Reactor and supported concurrency libraries.
- Micrometer Context Propagation can bridge `ThreadLocal` values with Reactor Context when properly configured.
- Manual callbacks can capture `io.opentelemetry.context.Context` and activate it with `makeCurrent()` within the callback scope.
- Never keep a `Scope` open across `publishOn`, `subscribeOn`, or an incomplete publisher.

Example showing a synchronous callback after a scheduler switch:

```java
Context captured = Context.current();

return source
        .publishOn(Schedulers.boundedElastic())
        .doOnNext(value -> {
            try (Scope scope = captured.makeCurrent()) {
                logger.info("Processed value");
                recordValue(value);
            }
        });
```

This snippet restores context only inside the `doOnNext` callback; it does not automatically instrument all operators or libraries invoked inside the publisher. If the agent/bridge already restores context, do not wrap the same callback again without a specific reason. Inspect traces and logs after scheduler switches to verify context accuracy.

## 12. Spring WebFlux and HTTP boundaries

In Spring WebFlux, server instrumentation typically creates the server span and connects the request context to the reactive pipeline. When a handler returns a `Mono` or `Flux`, processing can continue after the handler method has returned. Therefore:

1. Do not end the request span just because the handler method returned a publisher.
2. Let the WebFlux/Java Agent integration own the server span lifecycle when configured.
3. Custom business spans should end on the terminal signal of the publisher representing that operation.
4. For `WebClient` outbound calls, verify client instrumentation and context propagation across Reactor.
5. For client disconnects or timeouts, check cancellation signals and how the framework represents HTTP outcomes.

Do not create a second manual server span for the same request if the agent already instruments WebFlux. You can add business-layer spans such as `order.create` or `payment.authorize` for richer semantics.

## 13. Testing lifecycles with StepVerifier

Reactor Test's `StepVerifier` helps test publisher completion, errors, and cancellation. You can use it to confirm spans end on the right terminal paths and context survives scheduler switches.

Test structure example:

```java
StepVerifier.create(service.createOrder(command))
        .expectNextMatches(order -> order.id() != null)
        .verifyComplete();

StepVerifier.create(service.createOrder(invalidCommand))
        .expectError(ValidationException.class)
        .verify();

StepVerifier.create(service.longRunningOperation())
        .thenCancel()
        .verify();
```

In real tests, pair this with an in-memory exporter or test span processor to verify:

- One subscription creates the expected number of spans.
- Two independent subscriptions create two spans when intended by design.
- Parent span ID and trace ID stay accurate across `publishOn`/`subscribeOn`.
- `onError` records the exception and status before the span ends.
- `onComplete` ends the span cleanly.
- Cancellation ends the span and leaves no `Scope` leaked to the next task.
- Retries produce one business span and the expected number of attempt spans per policy.

Do not inspect log lines alone. Inspect exported span data, including parent IDs, status, events, and end timestamps.

## 14. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Creating span at assembly time | Multiple subscriptions share a span or span never ends | Create span inside `defer` at execution boundary |
| Ending span when handler returns `Mono` | Span ends before reactive work finishes | End on terminal signal via `doFinally` or integration |
| Holding `Scope` across the entire pipeline | `Scope` can cross multiple threads | Activate `Scope` only inside synchronous callbacks |
| Assuming Reactor Context is OTel Context | `Context.current()` may lose parent after scheduler switch | Use agent/bridge or propagate context explicitly |
| Creating span outside `retryWhen` when wanting per-attempt data | Individual attempt durations/errors invisible | Create attempt spans inside the resubscribed publisher |
| Creating span only inside retry when wanting total duration | No enclosing span summarizing the full retry sequence | Add a business span enclosing the retry |
| Neglecting cancellation handling | Spans or resources may leak unclosed | Use `doFinally` and distinguish `CANCEL` from `ERROR` |
| Creating spans duplicating Java Agent | Duplicate entries in trace tree | Clarify agent-owned boundaries vs. business spans |
| Misunderstanding `cache`/`share` | Span count mismatches source executions | Scope spans to source, subscriber, or request intentionally |

## 15. Workflow for designing reactive tracing in Spring Boot

1. Determine whether the publisher is cold, hot, cached, or shared, and choose the unit to measure.
2. Define span boundaries: request, business operation, attempt, or shared source.
3. Capture parent context at the request boundary or extract it from bridged Reactor Context.
4. Create spans inside `defer`/`deferContextual` when one span per subscription is required.
5. Never hold `Scope` across asynchronous waits; activate context specifically inside callbacks that need it.
6. Verify Reactor/Java Agent/Micrometer integrations propagate context across used schedulers and libraries.
7. Record exceptions/status in `onError`, events or outcomes as needed, and end the span in `doFinally`.
8. Distinguish cancellation from business failures; end spans across every terminal path.
9. For retries, place the business span outside and attempt spans inside the resubscribed publisher.
10. Test completion, error, cancellation, multiple subscriptions, and scheduler switches with `StepVerifier` and a test exporter.

With `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`, the core principle is tying span lifecycles to reactive execution lifecycles. Assembly describes work; subscription starts an execution; signals flow through callbacks that may switch threads; completion, error, or cancellation ends the publisher. Creating spans at the right subscription boundary, propagating OpenTelemetry Context across supported boundaries, and ending spans on terminal signals ensures traces accurately reflect asynchronous execution in Java/Spring Boot applications.
