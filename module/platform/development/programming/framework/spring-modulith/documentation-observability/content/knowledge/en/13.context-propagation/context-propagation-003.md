# Propagating Observations Across a Reactor Pipeline

## 1. Why Is Context Propagation Needed in Reactor?

In the **Context propagation** chapter of the **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY** module, we explore how to preserve observability context when a business flow traverses multiple application modules in a Spring Boot application. A single request may move from the `order` module to `payment`, pass through several Reactor operators, switch threads via `publishOn` or `subscribeOn`, and then invoke an imperative library that needs to read a `ThreadLocal`.

The issue arises because **Reactor does not guarantee that a pipeline always runs on the same thread**. A value stored in a `ThreadLocal` on the request-receiving thread may not be present on the thread executing the next step. If observation or tracing context is lost, logs may miss the trace ID, spans may fail to attach to the right parent, and module spans become hard to stitch into a single business flow.

Reactor addresses context via **Reactor Context** attached to a subscriber. Micrometer Context Propagation provides a bridge between Reactor Context and other context forms, especially `ThreadLocal`. As a result, observation and trace contexts can flow through reactive pipelines and be restored whenever imperative code needs to read them.

**Learning Objectives**

1. Distinguish Reactor Context, `ThreadLocal`, `Observation.Context`, and `ObservationRegistry`.
2. Use `contextWrite` and `deferContextual` to write and read data directly in Reactor Context.
3. Understand `ThreadLocalAccessor`, `ContextRegistry`, `ContextSnapshot`, and `contextCapture`.
4. Distinguish Reactor/Spring Boot's default `limited` mode from `auto` mode.
5. Configure observation/tracing context propagation across scheduler switches.
6. Verify context propagation in flows involving Spring Modulith module spans and asynchronous processing.

## 2. Four Concepts to Distinguish

| Concept | Scope | Characteristics |
| --- | --- | --- |
| **Reactor Context** | A reactive subscription | Immutable context bound to the subscriber; operators can read it via `deferContextual` or `transformDeferredContextual` |
| **`ThreadLocal`** | One thread at a time | Value bound to a thread; does not automatically move when the pipeline switches schedulers/threads |
| **`Observation.Context`** | A single Micrometer Observation | Holds name, key-values, errors, and state of an observation; used by `ObservationHandler`s |
| **`ObservationRegistry`** | Application observability infrastructure | Manages predicates, conventions, filters, and handlers; not a per-request context store |

Reactor Context and Observation Context are **not the same object**. An integration can place observability context into Reactor Context to travel through the pipeline. Micrometer Context Propagation restores the corresponding values into `ThreadLocal` when an operator or imperative library needs to access them.

### Why Isn't ThreadLocal Enough?

Suppose an HTTP request is handled on thread `reactor-http-nio-2`. A `traceId` value is placed in a `ThreadLocal` on that thread. After `publishOn(Schedulers.parallel())`, a callback may run on thread `parallel-3`. The new thread has its own `ThreadLocal`, so `TRACE_ID.get()` can return `null`.

```mermaid
flowchart LR
    A["HTTP request<br/>reactor-http-nio-2"] --> B["ThreadLocal<br/>traceId = abc"]
    B --> C["publishOn(parallel)"]
    C --> D["parallel-3"]
    D --> E["ThreadLocal.get()<br/>null if not propagated"]
    C --> F["Reactor Context<br/>traceId = abc"]
    F --> G["deferContextual()<br/>reads abc"]
```

**Reactor Context is the right source of context for reactive code.** `ThreadLocal` is a compatibility mechanism for imperative libraries and current-thread-based APIs. Context Propagation bridges these two worlds rather than turning `ThreadLocal` into the primary data store of a reactive flow.

## 3. Reactor Context: Writing and Reading in a Pipeline

### 3.1. Writing Context with contextWrite

`contextWrite` creates a new Context for the **upstream** portion of the pipeline relative to that operator. Remember that subscription flows downstream to upstream, so the placement of `contextWrite` can make context visibility differ from a naive left-to-right reading of the code.

```java
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

Mono<String> pipeline =
        Mono.deferContextual(context ->
                Mono.just("correlationId=" + context.get("correlationId")))
            .publishOn(Schedulers.parallel())
            .contextWrite(context ->
                    context.put("correlationId", "req-2026-001"));

String result = pipeline.block();
// correlationId=req-2026-001
```

`deferContextual` reads the subscription's Context when the publisher executes. `publishOn` may change the thread executing the downstream portion, yet Reactor Context still travels with the subscriber. Hence reactive code can still read `correlationId` without relying on `ThreadLocal`.

### 3.2. Reading Context with deferContextual

```java
Mono<String> currentRequest =
        Mono.deferContextual(context -> {
            String requestId = context.getOrDefault(
                    "correlationId", "unknown");
            return Mono.just("Handling " + requestId);
        });

String value = currentRequest
        .contextWrite(context ->
                context.put("correlationId", "req-42"))
        .block();
```

The result is `Handling req-42`. `deferContextual` is suitable when you need to read context at subscription time, especially when a pipeline is constructed upfront and executed later.

### 3.3. Context Is Immutable and Subscriber-Scoped

`contextWrite(context -> context.put(...))` does not mutate a shared global map. It creates a new Context instance containing the new key-value pair for the upstream pipeline. Different subscriptions can have different contexts even when reusing the same declared publisher.

**Do not use Reactor Context to store a mutable object shared across requests.** Prefer small, immutable, meaningful values such as correlation IDs, normalized tenant keys, security context, or framework-managed observability data.

## 4. Micrometer Context Propagation Bridges Context and ThreadLocal

The `io.micrometer:context-propagation` library provides these abstractions:

| Component | Role |
| --- | --- |
| `ThreadLocalAccessor` | Reads, sets, and resets a `ThreadLocal` value by key |
| `ContextAccessor` | Reads/writes to a map-like context |
| `ContextRegistry` | Registers accessors so the library knows which contexts/keys can be propagated |
| `ContextSnapshot` | Captures context values at a point in time and restores them within an execution scope |

Since Reactor Core 3.5.0, Reactor integrates the Context Propagation SPI. `ReactorContextAccessor` is loaded via `ServiceLoader` when both `reactor-core` and `io.micrometer:context-propagation` are on the runtime classpath. Typically, you do not need to instantiate or invoke `ReactorContextAccessor` yourself.

### 4.1. Registering a ThreadLocalAccessor

Suppose a legacy library needs to read a correlation ID via `ThreadLocal`:

```java
import io.micrometer.context.ContextRegistry;

public final class CorrelationContext {

    private CorrelationContext() {}

    private static final ThreadLocal<String> CORRELATION_ID =
            new ThreadLocal<>();

    public static String get() {
        return CORRELATION_ID.get();
    }

    public static void set(String value) {
        CORRELATION_ID.set(value);
    }

    public static void clear() {
        CORRELATION_ID.remove();
    }

    public static void registerAccessor() {
        ContextRegistry.getInstance().registerThreadLocalAccessor(
                "correlationId",
                CORRELATION_ID::get,
                CORRELATION_ID::set,
                CORRELATION_ID::remove);
    }
}
```

Call `registerAccessor()` once during application initialization, before any pipeline needing propagation is subscribed to. In a real application, register accessors in centralized configuration and avoid registering the same key repeatedly. When writing tests that use the singleton `ContextRegistry`, clean up accessors after tests so they do not affect other tests.

**Note:** `ThreadLocal` is used here only to illustrate integration with imperative libraries. In pure reactive code, prefer passing data through Reactor Context instead of reading/writing `ThreadLocal`.

### 4.2. contextCapture: Capturing ThreadLocal at Subscribe Time

`contextCapture()` takes a snapshot of registered `ThreadLocal`s and places their values into Reactor Context when the subscription starts. Upstream operators can then read those values.

```java
import reactor.core.publisher.Mono;
import java.time.Duration;

CorrelationContext.set("req-100");

Mono<String> pipeline =
        Mono.delay(Duration.ofMillis(10))
            .map(ignored -> "event created for " +
                    CorrelationContext.get())
            .contextCapture();

String result = pipeline.block();

CorrelationContext.clear();
```

The snippet above illustrates capturing context at subscription time. However, in the default **limited mode**, `ThreadLocal` is not restored across every operator; `map` is not among the operators that automatically restore it in that mode. Therefore, the example above should not be used to claim that `map` will always read `req-100`. The next section explains proper usage per mode.

### 4.3. contextWrite: Writing Directly Instead of Capturing ThreadLocal

If the value is already available in reactive code, write it directly into Reactor Context:

```java
Mono<String> pipeline =
        Mono.deferContextual(context ->
                Mono.just(context.get("correlationId")))
            .contextWrite(context ->
                    context.put("correlationId", "req-200"));
```

`contextWrite` requires neither `ThreadLocal` nor `contextCapture`. This is usually the cleanest approach when the information originates from a reactive flow.

## 5. Reactor's Two Context Propagation Modes

Reactor supports two modes when working with Micrometer Context Propagation:

| Mode | Default | ThreadLocal restoration behavior |
| --- | --- | --- |
| **Limited** | Yes | Only selected operators, typically `handle` and `tap`, restore `ThreadLocal` from Reactor Context inside callbacks; requires context to have been captured or written into Reactor Context |
| **Automatic** | No | Restores `ThreadLocal` for callbacks of all operators in the reactive chain based on Reactor Context |

Both modes rely on Reactor Context as the data carrier flowing with the subscriber. The difference lies in **the scope of operators wrapped to restore `ThreadLocal`**.

### 5.1. Limited Mode: Reactor's Default

In limited mode:

- `contextCapture()` can capture registered `ThreadLocal`s at subscription time.
- `contextWrite()` can explicitly put values into Reactor Context.
- Operators `handle` and `tap` restore `ThreadLocal` for their respective callbacks when appropriate context is present.
- A callback in `map` or `doOnNext` does not automatically receive `ThreadLocal` simply because Reactor Context holds the value.

Example:

```java
CorrelationContext.set("req-limited");

Mono<String> pipeline = Mono.delay(Duration.ofMillis(10))
        .handle((ignored, sink) ->
                sink.next("correlationId=" + CorrelationContext.get()))
        .contextCapture();

String result = pipeline.block();
// In limited mode: handle callback receives restored ThreadLocal.

CorrelationContext.clear();
```

`handle` is one of the supported operators in limited mode. `contextCapture` captures the value at subscription, and Reactor Context is then used to restore `ThreadLocal` inside the `handle` callback.

### 5.2. Automatic Mode: Restoring Across All Operators

Automatic mode allows operators in a reactive chain to access registered `ThreadLocal`s backed by Reactor Context, including `map`, `doOnNext`, and other callbacks. This mode is enabled via:

```java
import reactor.core.publisher.Hooks;

// Call once at application startup, before subscriptions that require it.
Hooks.enableAutomaticContextPropagation();
```

The hook is global to Reactor and **applies only to new subscriptions** created after it is enabled. So if you enable it manually, call it at application startup—not late inside a request.

Example with `map`:

```java
CorrelationContext.set("req-auto");

Mono<String> pipeline = Mono.delay(Duration.ofMillis(10))
        .map(ignored ->
                "correlationId=" + CorrelationContext.get())
        .contextCapture();

String result = pipeline.block();
// In automatic mode: map callback can read req-auto.

CorrelationContext.clear();
```

This second method only demonstrates the behavior when automatic mode has been enabled **prior to subscription**. In Spring Boot, configure `spring.reactor.context-propagation=auto` from startup. When using blocking operators in automatic mode, Reactor can capture `ThreadLocal`s automatically; `contextCapture()` in the example clarifies intent and remains compatible with explicit capture.

### 5.3. Automatic Mode Has Overhead

Automatic mode restores and cleans up `ThreadLocal`s around operator callbacks. It is convenient when multiple imperative libraries depend on `ThreadLocal`, but it can add overhead on the reactive hot path. Performance depends on operator count, accessor count, thread-switching frequency, and real workload.

Reactor must also **clear `ThreadLocal` values when a key is absent from Context** so data from an earlier subscription does not leak into new work reusing the same thread. Do not bypass cleanup rules or leave `ThreadLocal`s populated after a request completes.

There is no single best choice for every system. Measure latency, throughput, and resource usage under representative load before deciding to enable automatic mode application-wide.

## 6. Spring Boot Configuration for Reactor

Spring Boot uses the `spring.reactor.context-propagation` property to choose the mode for Reactor operators. The default value is `limited`.

### 6.1. Enabling Automatic Mode in application.yml

```yaml
# src/main/resources/application.yml
spring:
  reactor:
    context-propagation: auto
```

With this configuration, Spring Boot enables Reactor automatic context propagation at application startup. This is the preferred configuration approach in Spring Boot applications rather than invoking the global hook in multiple places.

If you want to keep the default limited mode, you can state it explicitly:

```yaml
spring:
  reactor:
    context-propagation: limited
```

### 6.2. Enabling Manually Without Auto-Configuration

In a Reactor application not managed by Spring Boot:

```java
import reactor.core.publisher.Hooks;

public class ReactorApplication {

    public static void main(String[] args) {
        Hooks.enableAutomaticContextPropagation();
        // Initialize and run the application after the hook is enabled.
    }
}
```

You do not need both `spring.reactor.context-propagation: auto` and manual `Hooks.enableAutomaticContextPropagation()` calls scattered across code. Choose a single, easy-to-control initialization mechanism.

### 6.3. Dependencies

Reactor Core has integrated the Context Propagation SPI since version **3.5.0**. To use the `ThreadLocal` bridge, the runtime needs both:

```groovy
dependencies {
    implementation 'io.projectreactor:reactor-core'
    implementation 'io.micrometer:context-propagation'
}
```

In Spring Boot projects, these dependencies are usually managed by the BOM or appropriate starters; avoid pinning custom versions unnecessarily. Inspect the dependency tree/runtime classpath to verify `io.micrometer:context-propagation` is present. Reactor automatically loads `ReactorContextAccessor` via `ServiceLoader` when the SPI is available.

## 7. Propagating Observation and Trace Context Across Reactor Pipelines

### 7.1. Observation Is Preserved in Reactor Context

Micrometer Observation creates an observability context for the current operation. In imperative applications, observability components can look up the current observation via `ThreadLocal`. In reactive applications, subscriber-bound context is how context stays stable when pipelines switch threads.

Micrometer/Spring Boot integrates Context Propagation to move essential observation/tracing values between Reactor Context and `ThreadLocal`. When reactive code uses `deferContextual`, it can read data directly from Context; when an imperative library calls `ObservationRegistry` or tracing APIs relying on current context, automatic/limited restoration restores registered `ThreadLocal` accessors within supported operator scopes.

**Do not manually store the entire `Observation.Context` in an arbitrary `ThreadLocal`** if Micrometer/Spring already provides integration. Use the injected `ObservationRegistry` and the framework-configured context propagation mechanism.

### 7.2. A Business Flow Across Modules

Suppose an order-placement request calls the `order` module, then calls `payment`, and continues through a Reactor pipeline:

```java
package com.acme.shop.order;

import com.acme.shop.payment.PaymentOperations;
import java.util.UUID;
import org.springframework.stereotype.Service;
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

@Service
public class OrderFacade {

    private final PaymentOperations payment;

    public OrderFacade(PaymentOperations payment) {
        this.payment = payment;
    }

    public Mono<String> place(UUID orderId) {
        return payment.authorize(orderId)
                .publishOn(Schedulers.parallel())
                .map(receipt -> "order=" + orderId
                        + ", paid=" + receipt.accepted());
    }
}
```

This example assumes `PaymentOperations.authorize` returns `Mono<PaymentReceipt>`. When `order` calls `payment` and the chain continues past `publishOn`, Reactor Context travels with the subscription. If observation/tracing context has been properly placed in Reactor Context, module observations and trace context can remain correlated across the pipeline, even when operators execute on different threads.

**Important to verify:** A module span created around a method call returning `Mono` may wrap only publisher creation time or wrap subscription/execution depending on the integration and version. Do not assume async execution time always falls inside the publisher-returning method's span. Inspect actual span start/end timestamps and the trace tree of your Spring Modulith version; if you need to measure the full reactive execution, use reactive-aware instrumentation.

### 7.3. Trace Diagram When Context Is Propagated Properly

```mermaid
sequenceDiagram
    participant C as HTTP client
    participant O as order API
    participant R as Reactor Context
    participant P as payment API
    participant S as Scheduler thread
    C->>O: POST /orders
    O->>R: Create reactive pipeline / attach observation context
    R->>P: Call payment API
    P-->>R: Mono<PaymentReceipt>
    R->>S: publishOn(parallel)
    Note over R,S: Reactor Context remains attached to subscriber
    S->>S: Restore ThreadLocal if mode/accessor supports it
    S-->>C: Response
```

Without context propagation, reactive code may still complete normally, yet the current span/observation inside an imperative library running on a scheduler thread can be missing. Therefore, check **both Reactor Context values and `ThreadLocal` values** when integrating legacy code.

## 8. Verifying with a Reactor Example Using ThreadLocal

The following example registers an accessor, captures a `ThreadLocal`, and reads it inside an operator. Use `handle` to verify limited mode:

```java
import io.micrometer.context.ContextRegistry;
import java.time.Duration;
import reactor.core.publisher.Mono;

public class ContextPropagationExample {

    private static final ThreadLocal<String> REQUEST_ID =
            new ThreadLocal<>();

    static {
        ContextRegistry.getInstance().registerThreadLocalAccessor(
                "requestId",
                REQUEST_ID::get,
                REQUEST_ID::set,
                REQUEST_ID::remove);
    }

    public static String runLimitedMode() {
        REQUEST_ID.set("req-limited-001");
        try {
            return Mono.delay(Duration.ofMillis(10))
                    .handle((ignored, sink) ->
                            sink.next(REQUEST_ID.get()))
                    .contextCapture()
                    .block();
        } finally {
            REQUEST_ID.remove();
        }
    }
}
```

In limited mode, `contextCapture()` captures `req-limited-001` into Reactor Context; `handle` restores `ThreadLocal` in the callback so the result is the captured value. Replacing `handle` with `map` can yield `null` for `ThreadLocal` in limited mode because `map` is not among the automatically restored operators.

In automatic mode, `map` can be used:

```java
public static String runAutomaticMode() {
    REQUEST_ID.set("req-auto-001");
    try {
        return Mono.delay(Duration.ofMillis(10))
                .map(ignored -> REQUEST_ID.get())
                .contextCapture()
                .block();
    } finally {
        REQUEST_ID.remove();
    }
}
```

This second method only demonstrates the behavior when automatic mode has been enabled **prior to subscription**. In Spring Boot, configure `spring.reactor.context-propagation=auto` from startup. When using blocking operators in automatic mode, Reactor can capture `ThreadLocal`s automatically; `contextCapture()` in the example clarifies intent and remains compatible with explicit capture.

### Testing Reactor Context Without Reading ThreadLocal

```java
Mono<String> readContext =
        Mono.delay(Duration.ofMillis(10))
            .publishOn(Schedulers.parallel())
            .flatMap(ignored ->
                    Mono.deferContextual(context ->
                            Mono.just(context.get("requestId"))))
            .contextWrite(context ->
                    context.put("requestId", "req-reactive-001"));
```

This snippet requires neither `ContextRegistry` nor a `ThreadLocal` accessor. `requestId` is always read from Reactor Context. This is the preferred approach if all participating components are reactive and can accept explicit context.

## 9. Testing Context Propagation

Do not only assert return values; verify context across scheduler boundaries and ensure tests do not depend on leftover global state.

Example with Reactor Test:

```java
import static org.assertj.core.api.Assertions.assertThat;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;
import reactor.test.StepVerifier;

class ReactorContextTests {

    @Test
    void contextSurvivesSchedulerSwitch() {
        Mono<String> pipeline =
                Mono.deferContextual(context ->
                        Mono.just(context.get("correlationId")))
                    .publishOn(Schedulers.parallel())
                    .contextWrite(context ->
                            context.put("correlationId", "req-test-1"));

        StepVerifier.create(pipeline)
                .expectNext("req-test-1")
                .verifyComplete();
    }
}
```

This test verifies **Reactor Context**, not `ThreadLocal` restoration. To verify `ThreadLocal`, register an accessor and assert the value inside `handle` (limited) or `map` (automatic) after enabling the proper mode before subscribing.

**Testing notes:**

- Automatic mode is a global hook; enable it in test setup or application configuration before creating subscriptions, rather than toggling it arbitrarily across parallel tests.
- Clean up `ThreadLocal` in `finally` and deregister accessors per test setup when using the global `ContextRegistry`.
- Use real schedulers in integration tests when verifying thread switches; tests running purely on a single thread cannot detect propagation bugs.
- Do not assert exact thread names; Reactor may pick different threads depending on the scheduler and load.

## 10. Context Propagation and Spring Modulith Module Spans

Spring Modulith can instrument Spring components belonging to an **application module's API**, creating module entry observations/spans when another module calls that API. Typical attributes include:

| Key | Meaning |
| --- | --- |
| `module.identifier` | Module identifier |
| `module.name` | Display name |
| `module.method` | Method at the module entry point |
| `module.invocation-type` | Invocation type, e.g., bean or event listener |

When a reactive pipeline traverses `order` → `payment` → `inventory`, Reactor Context and Micrometer Context Propagation help preserve trace/observation context across scheduler switches. This helps keep module spans in the right trace when the corresponding instrumentation creates observations and propagation is configured.

### Do Not Confuse the Module Graph with a Trace

- The module graph represents **static dependencies** between modules.
- A module span represents **a single instrumented invocation**.
- Context propagation carries context through a pipeline; it does not create dependencies or make unexecuted code appear on a trace.

If a trace lacks a `payment` span, check whether the bean is part of the module API, whether the call actually occurred, and whether instrumentation is active before suspecting Reactor Context. If the span exists but is disconnected from the trace, inspect context propagation, subscription boundaries, scheduler switches, and async handoffs.

### Reactive Methods Returning Mono/Flux

A Java method returning `Mono` or `Flux` usually only describes a pipeline; actual work happens when the publisher is subscribed to. Therefore distinguish:

1. **Method invocation**: when the API bean method is called and the publisher is constructed.
2. **Subscription/execution**: when the pipeline runs and may switch threads.
3. **Terminal signal**: `complete`, `error`, or `cancel` ending the subscription.

If a module entry observation only wraps the method invocation, it may end before the publisher completes. Context propagation preserves observation/trace context once it is placed in Reactor Context, but **does not automatically extend the observation lifecycle**. When you need to measure the entire reactive operation, use reactive-aware observation/instrumentation and verify that the span closes on the terminal signal.

## 11. Situations Not Solved Automatically

| Situation | Why context can be lost | Approach |
| --- | --- | --- |
| `publishOn` to another scheduler | `ThreadLocal` does not follow threads | Use Reactor Context and Micrometer Context Propagation |
| Imperative code reading `ThreadLocal` in `map` under limited mode | `map` does not auto-restore `ThreadLocal` in limited mode | Use `handle`/`tap` appropriately or switch to auto after evaluation |
| `ThreadLocal` set after pipeline was subscribed | `contextCapture` already captured before set | Set context before subscription or use `contextWrite` |
| Custom `ThreadLocal` without registered accessor | Library does not know how to capture/restore that key | Register a `ThreadLocalAccessor` |
| Creating a new `ObservationRegistry` with `create()` in a service | New registry lacks Boot's handlers/propagation config | Inject the auto-configured registry |
| Calling a library callback on a separate executor | Executor does not use Reactor's propagation mechanism | Use an executor/task decorator or snapshot |
| Event replayed after restart | Original subscription/`ThreadLocal`/trace context has ended | Use a durable correlation ID and a new trace for replay |
| Context contains sensitive data | Propagation may expose data to log/trace handlers | Propagate only needed data; enforce access/retention policies |
| An operator replaces Context improperly | May drop the subscriber's Context | Prefer standard Reactor operators; inspect `contextWrite`/transform boundaries |

### Distinguishing from @Async

`spring.reactor.context-propagation` applies to Reactor pipelines. For `@Async` using `AsyncTaskExecutor`, Spring Boot has a separate setting:

```yaml
spring:
  task:
    execution:
      propagate-context: true
```

If you configure a custom `AsyncTaskExecutor`, attach `ContextPropagatingTaskDecorator` to the executor actually running the tasks. This is **a separate propagation path**; enabling Reactor auto mode does not automatically wrap custom executors.

## 12. Performance and Data Safety

Context propagation keeps traces/logs contextualized, but has costs:

- **Every operator** automatically wrapped in automatic mode may incur `ThreadLocal` snapshot/restore operations.
- Some accessors can execute expensive logic on capture or reset; register only necessary accessors.
- Do not put large objects, request payloads, entity graphs, or sensitive data into Context.
- Do not use Reactor Context as a global cache or a place to share mutable state across requests.
- Context is not durable storage; if correlation must survive retries/restarts, record a correlation ID in a durable event/record according to security policies.

Benchmark with realistic pipelines and schedulers, comparing limited against auto under expected load. Do not choose a mode solely based on the convenience of a toy example.

## 13. Workflow for Diagnosing Lost Context

Suppose `POST /orders` produces an `order` module span, but when execution moves to `payment` on another scheduler, logs lose the trace ID.

| Step | Check | Expected outcome |
| --- | --- | --- |
| 1 | Confirm the app has `reactor-core` and `micrometer-context-propagation` | Reactor has the Context Propagation SPI |
| 2 | Check `spring.reactor.context-propagation` | Know whether limited or auto is active; default is limited |
| 3 | Verify context entered Reactor Context | Use `contextWrite` or `contextCapture` with registered accessors |
| 4 | Check which operator reads `ThreadLocal` | Limited only restores in `handle`/`tap`; auto restores across operators |
| 5 | Check subscription timing | Auto hook must be enabled before subscribe; `contextCapture` captures at subscribe time |
| 6 | Check custom executors/callbacks | Use appropriate propagation outside Reactor |
| 7 | Check span backend | Tracer, exporter, sampling, and trace tree are working |
| 8 | Check cleanup | `ThreadLocal` is reset so data does not leak to other requests |

### Symptom Table

| Symptom | Common cause | Action |
| --- | --- | --- |
| `deferContextual` cannot find key | `contextWrite` placed in wrong position or key missing | Check context flow direction and subscription |
| `ThreadLocal.get()` is `null` in `map` | Running in limited mode | Use `handle`/`tap` or intentionally enable auto |
| `contextCapture()` finds no value | `ThreadLocal` not set before subscribe or missing accessor | Set value before subscription and register accessor |
| Auto enabled but existing pipeline unchanged | Hook only applies to new subscriptions | Enable hook before creating subscriptions |
| Logs show an old trace ID from another request | `ThreadLocal` not properly reset | Check accessor resetter and cleanup |
| Module span does not cover the pipeline | Observation ends when method returns publisher | Use reactive-aware instrumentation |
| Trace splits after event replay | Event runs in a new subscription/trace | Use correlation ID and a new trace for replay |

## 14. Practice Exercise

A WebFlux service has this pipeline:

```java
Mono<String> pipeline =
        Mono.deferContextual(ctx ->
                Mono.delay(Duration.ofMillis(5))
                    .map(ignored -> "context=" + ctx.get("requestId")
                            + ", threadLocal=" + REQUEST_ID.get()))
            .publishOn(Schedulers.parallel())
            .contextWrite(ctx -> ctx.put("requestId", "req-77"));
```

Assume `REQUEST_ID` has a registered `ThreadLocalAccessor`, but `ThreadLocal` has not been captured yet.

**Questions**

1. Can `deferContextual` read `requestId`? Why?
2. In limited mode, can you expect `map` to read `REQUEST_ID` by default?
3. If `map` is replaced with `handle` and `contextCapture()` is added at the right place, what changes?
4. If `spring.reactor.context-propagation=auto` is configured, how is `ThreadLocal` restored?
5. Why should you not use a custom `ThreadLocal` as the primary context source for an entire reactive pipeline?
6. If `OrderFacade.place()` returns `Mono<Receipt>`, is a module span created around the method call guaranteed to last until the publisher completes?

**Answer Key**

1. Yes; `contextWrite` puts the key into Reactor Context and `deferContextual` reads subscriber-bound context, independent of `ThreadLocal`.
2. No; limited mode does not automatically restore `ThreadLocal` in `map`.
3. `contextCapture` copies the registered `ThreadLocal` value at subscription into Reactor Context; `handle` is an operator that supports restoration in limited mode.
4. Automatic mode restores registered `ThreadLocal`s from Reactor Context around operator callbacks.
5. `ThreadLocal` is thread-bound whereas Reactor pipelines can switch threads; use Reactor Context as the reactive data source.
6. Not guaranteed; publisher-creation method duration differs from subscription/execution duration. Reactive-aware instrumentation and actual trace verification are needed.

## 15. Key Takeaways

**Reactor Context stores subscription-scoped data; Micrometer Context Propagation bridges capture/restore when interacting with `ThreadLocal` or other context mechanisms.** `contextWrite` writes values explicitly, `deferContextual` reads values in the pipeline, and `contextCapture` captures registered `ThreadLocal`s at subscription time.

Reactor defaults to **limited mode**, restoring `ThreadLocal` only in selected operators like `handle` and `tap`. **Automatic mode** restores across all operators and can be enabled via `spring.reactor.context-propagation=auto` in Spring Boot; manual hooks apply only to new subscriptions and must be enabled at startup. Benchmark performance, verify cleanup, and avoid placing sensitive data in context.

With Spring Modulith, context propagation helps maintain correlation between module observations/spans when reactive pipelines switch schedulers. However, it does not create dependencies, does not guarantee event listener success, and does not automatically extend an observation to cover the publisher's lifetime. To verify architecture at runtime, combine **module graph**, **module entry spans**, **event metrics**, **Reactor Context**, and **trace context** according to their proper roles.

## References

1. [Spring Boot – Observability: Context Propagation](https://docs.spring.io/spring-boot/reference/actuator/observability.html): `spring.reactor.context-propagation` property, auto mode, and propagation for `@Async`.
2. [Spring Boot – Application Properties](https://docs.spring.io/spring-boot/appendix/application-properties/): default value `spring.reactor.context-propagation=limited`.
3. [Reactor – Context-Propagation Support](https://projectreactor.io/docs/core/release/reference/advanced-contextPropagation.html): `contextWrite`, `contextCapture`, limited/automatic mode, and `ThreadLocal` restoration.
4. [Reactor – Hooks API](https://projectreactor.io/docs/core/release/api/reactor/core/publisher/Hooks.html): `Hooks.enableAutomaticContextPropagation()`.
5. [Micrometer Context Propagation – Purpose](https://docs.micrometer.io/context-propagation/reference/purpose.html): `ThreadLocalAccessor`, `ContextRegistry`, `ContextSnapshot`, and context-transfer cases.
6. [Micrometer Context Propagation – Usage](https://docs.micrometer.io/context-propagation/reference/usage.html): capturing, restoring, and integrating context mechanisms.
7. [Spring Modulith – Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): module entry observations/spans and application module observability.
