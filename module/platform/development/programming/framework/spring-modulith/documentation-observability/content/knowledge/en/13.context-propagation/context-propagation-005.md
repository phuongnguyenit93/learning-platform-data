# spring.reactor.context-propagation

In a Spring Boot application using WebFlux or Project Reactor, a request can traverse many operators and multiple threads before completing. Micrometer Observation and Micrometer Tracing often rely on `ThreadLocal` to supply "which request/trace is currently being processed" to imperative code. However, Reactor does not guarantee that a reactive chain always executes on the same thread. When a scheduler switches work to another thread, `ThreadLocal` values do not automatically follow.

Spring Boot provides the **`spring.reactor.context-propagation`** property to choose how Reactor restores context values from Reactor Context into `ThreadLocal` when executing operators. This property is especially useful for preserving observations, traces/spans, and registered contexts across a reactive pipeline.

This lesson belongs to the **Context propagation** chapter of the `SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY` module. The module uses Spring Modulith to generate application module boundary documentation and observe interactions across parts of a Spring Boot application via the module graph, Actuator, event metrics, tracing, and context propagation. This lesson focuses on the `spring.reactor.context-propagation` property, the `limited` and `auto` modes, how Reactor Context relates to `ThreadLocal`, and the limits of this property across executors or message brokers.

After this lesson, you will be able to:

- Explain why a reactive pipeline cannot rely on the current thread to hold observation/tracing context.
- Distinguish Reactor Context from `ThreadLocal`.
- Configure `spring.reactor.context-propagation=limited` or `auto`.
- Know which operators restore `ThreadLocal` in the default mode and the scope of automatic mode.
- Use `contextWrite`, `contextCapture`, and `deferContextual` for their intended purposes.
- Distinguish Reactor propagation from propagation for `@Async`, custom executors, and messaging.
- Verify whether traces/logs preserve context across modules and thread switches.

> **Version scope:** examples use Spring Boot 3.5.x and Reactor 3.7.x. This property has existed since Spring Boot 3.2. Reactor has supported Context Propagation since 3.5; automatic mode has existed since Reactor 3.5.3. Check the documentation matching your project's Spring Boot/Reactor BOM.

## 1. Why Is Context Propagation Needed in a Reactive Pipeline?

In the imperative model, a request is typically handled on a single thread across a synchronous block of code. Logging/tracing libraries can store current state in a `ThreadLocal`:

```text
HTTP request
   |
   v
Thread http-nio-8080-exec-1
   |
   +-- Current observation
   +-- traceId = 8f19...
   +-- spanId  = a21c...
   |
   +-- call order service
   +-- call inventory service
```

As that thread continues processing, code can read current information from `ThreadLocal` without passing parameters through every method.

With Reactor, a pipeline can switch threads due to operators such as `publishOn` or `subscribeOn`. Reactive Streams also does not require a publisher to always emit signals on the same thread. For example:

```java
Mono<String> result = Mono.just("order-42")
    .publishOn(Schedulers.boundedElastic())
    .map(this::loadOrder);
```

The `map` operator may execute on a thread belonging to a different scheduler. The new thread does not automatically have the `ThreadLocal` set on the initial HTTP-receiving thread. If logging/tracing only reads `ThreadLocal`, the result can be:

- Logs in one segment have a trace ID while another segment lacks it.
- Child spans lose their expected parent–child relationship.
- MDC lacks the correlation ID in an operator running on another thread.
- An observation created in a reactive step is not linked to the observation wrapping the request.

**Context propagation** solves transferring context values between different storage mechanisms—for example, from `ThreadLocal` to Reactor Context and vice versa. It does not create traces on its own, does not automatically instrument every method, and does not replace exporter configuration.

## 2. How Does Reactor Context Differ from ThreadLocal?

These two mechanisms have different scopes and lifecycles:

| Characteristic | Reactor Context | ThreadLocal |
| --- | --- | --- |
| Attached to | Subscriber/reactive sequence | Current thread |
| Scope | Per subscription and reactive chain | Per executing thread |
| Reading in code | `deferContextual`, `ContextView` | `ThreadLocal.get()` |
| Scheduler switch | Context travels with the subscriber | Value does not automatically move to the new thread |
| Updates | Immutable context; operators create a new context | Reads/writes value on the thread |
| Best suited for | Context of a reactive pipeline | Imperative libraries needing thread-bound context |

Reactor Context is a subscriber-bound context source, not a global map and not a `ThreadLocal`. Inside a pipeline, you can read values using `Mono.deferContextual` or `Flux.deferContextual`:

```java
Mono<String> orderId = Mono.deferContextual(context ->
    Mono.just(context.get("orderId"))
).contextWrite(context -> context.put("orderId", "ORD-42"));
```

In this example, `contextWrite(...)` adds a value to the context that upstream operators can read. Operator placement matters: Reactor Context propagates with subscription from downstream to upstream, so do not place `contextWrite` and expect every operator appearing after it in top-to-bottom source order to see the same value.

### The Context Propagation Library as a Bridge

Micrometer Context Propagation provides the core abstractions:

- **`ThreadLocalAccessor`:** reads, writes, and restores a `ThreadLocal` value.
- **`ContextAccessor`:** lets the library understand a map-like context, such as Reactor Context.
- **`ContextRegistry`:** registers accessors so the library knows which keys need conversion.
- **`ContextSnapshot`:** a snapshot of context values that can be restored in another execution.

Reactor Core integrates this SPI starting in Reactor 3.5 and provides an accessor for Reactor Context. When `io.micrometer:context-propagation` is on the classpath alongside Reactor Core, you do not need to call Reactor's internal accessor manually.

```mermaid
flowchart LR
    TL["Current ThreadLocal"]
    SNAP["ContextSnapshot"]
    RC["Reactor Context"]
    RESTORE["Restore ThreadLocal"]
    OP["Operator running on another thread"]
    TL --> SNAP --> RC
    RC --> RESTORE --> OP
```

The library does not replace `ThreadLocal` or Reactor Context. It bridges context whenever code crosses the boundary between those two mechanisms.

### Accessors for Micrometer Tracing

For observations managed by Spring Boot, the Micrometer ecosystem provides corresponding context integration. However, if your application creates **Spans directly** or uses **application-managed Baggage**, Micrometer Tracing requires registering the corresponding accessors so Context Propagation knows how to read and restore them:

```java
ContextRegistry.getInstance().registerThreadLocalAccessor(
    new ObservationAwareSpanThreadLocalAccessor(tracer));
ContextRegistry.getInstance().registerThreadLocalAccessor(
    new ObservationAwareBaggageThreadLocalAccessor(observationRegistry, tracer));
```

This is an example for self-managed spans/baggage; import the right packages and use constructors matching your project's Micrometer Tracing version. Do not re-register accessors that the framework already auto-configures. In a Reactor pipeline, span/baggage values must be placed into Reactor Context under the corresponding key/accessor if the application manages context manually.

## 3. What Does spring.reactor.context-propagation Control?

In Spring Boot, configuration is placed under the `spring.reactor` prefix:

```yaml
spring:
  reactor:
    context-propagation: limited
```

Two key values:

- `limited`: default mode. Reactor restores `ThreadLocal` from Reactor Context within selected operators, primarily `handle` and `tap`.
- `auto`: enables automatic context propagation. Reactor restores `ThreadLocal` from Reactor Context across all operators in the reactive chain.

Example enabling automatic mode:

```yaml
spring:
  reactor:
    context-propagation: auto
```

This property configures **ThreadLocal restoration behavior inside Reactor operators**. It does not enable/disable Reactor Context itself. You can still use `contextWrite` and `deferContextual` in both modes.

| Question | `limited` | `auto` |
| --- | --- | --- |
| Is it Spring Boot's default mode? | Yes | No |
| Restores `ThreadLocal` around `handle`/`tap`? | Yes, if context propagation is on the classpath and context is present | Yes |
| Restores `ThreadLocal` in all operators? | No | Yes |
| Must enable hook manually when using Spring Boot property? | No | No, Boot configures it via the property |
| Performance impact | Fewer restoration points | Can add overhead due to broad restoration scope |
| Suitable when | Want bounded behavior and explicitly use Reactor Context | Application needs `ThreadLocal` available throughout the reactive chain |

Only these two modes exist in Spring Boot's property within this scope. Do not invent values like `off`, `disabled`, or `manual` if your version's configuration enum does not support them.

### Limited Mode: Restoration in Selected Operators

In the default mode, when Context Propagation is on the classpath and subscriber Context contains matching data, Reactor integrates `ThreadLocal` restoration around user callbacks passed to `handle` and `tap`. `ThreadLocal`s with registered accessors are restored inside the callback. Example:

```java
Mono<String> result = Mono.just("hello")
    .handle((value, sink) -> {
        // ThreadLocal is restored inside the handle callback
        sink.next("trace=" + TRACE_ID.get());
    });
```

That **does not mean** every callback like `map`, `filter`, or `doOnNext` sees `ThreadLocal`. If imperative code inside those operators relies on `ThreadLocal`, choose an explicit way to access context or evaluate automatic mode.

### Auto Mode: Restoration Across All Operators

In automatic mode, Reactor restores `ThreadLocal`s from the subscriber's context when executing operators, even when the pipeline switches threads. This mode lets libraries that read `ThreadLocal` (such as logging/tracing) see the current context in more places.

Automatic mode applies only to **new subscriptions** created after the hook is enabled. Therefore, configure the property at application startup before reactive pipelines start subscribing. Do not enable the hook late after the application has already started many subscriptions and expect existing subscriptions to change behavior.

If using Reactor directly without Spring Boot property management, the corresponding API is `Hooks.enableAutomaticContextPropagation()`. Call this API once during application startup. In Spring Boot, prefer `spring.reactor.context-propagation=auto` as the single source of truth; do not call the hook manually again just to repeat the same setting.

## 4. Spring Boot Configuration Examples

### Configuring in application.yml

Place the property in the shared configuration file if the application uses the same mode across all environments:

```yaml
spring:
  application:
    name: shop-modulith
  reactor:
    context-propagation: auto
```

Or use `limited`:

```yaml
spring:
  reactor:
    context-propagation: limited
```

Because `limited` is the default, you can omit it if your team accepts default behavior. Declaring it explicitly is sometimes helpful so readers know the project's intentional choice.

### Splitting by Profile

Profiles can be used to test and benchmark performance:

```yaml
# application-local.yml
spring:
  reactor:
    context-propagation: auto
```

```yaml
# application-production.yml
spring:
  reactor:
    context-propagation: limited
```

This is only an example of per-environment configuration, **not a recommendation that production must always use limited**. Production mode must be chosen based on how the application accesses `ThreadLocal`, observability requirements, and realistic load benchmarks. If code relies on `ThreadLocal` across operators, picking `limited` without updating the code can drop context in some places.

### Properties Do Not Replace Dependencies

For Reactor and Micrometer to exchange context, the application needs compatible libraries, notably:

- `reactor-core` on a version line supporting Context Propagation.
- `io.micrometer:context-propagation`.
- Appropriate Spring Boot/Micrometer Observation and Tracing if propagating observation or trace context.

Spring Boot starters managing dependencies generally supply compatible versions. Avoid manually adding mismatched versions to the classpath, as that can cause SPI/API conflicts. If you only use Reactor Context internally and do not need `ThreadLocal` bridging, you can use Reactor Context without enabling automatic `ThreadLocal` restoration.

## 5. Using contextWrite and deferContextual

The most natural approach in reactive code is **writing and reading context directly**, rather than relying on `ThreadLocal`.

```java
import reactor.core.publisher.Mono;

class OrderReactiveService {

    Mono<String> describeOrder() {
        return Mono.deferContextual(context -> {
            String correlationId = context.get("correlationId");
            return Mono.just("processing order, correlation=" + correlationId);
        });
    }

    Mono<String> process(String correlationId) {
        return describeOrder()
            .contextWrite(context -> context.put("correlationId", correlationId));
    }
}
```

`contextWrite` attaches a value to the subscription's Reactor Context. `deferContextual` reads the context at subscription time, not when the publisher is constructed.

Multiple context values can be combined:

```java
Mono<String> result = Mono.deferContextual(context ->
    Mono.just(
        "module=" + context.get("module") +
        ", correlation=" + context.get("correlationId")
    )
).contextWrite(context -> context
    .put("module", "order")
    .put("correlationId", "REQ-2026-42")
);
```

In reactive code, this is usually the clearest pattern because context data travels with the subscription regardless of which thread runs an operator.

### Do Not Call Nested subscribe() Inside Services

A common mistake is calling `subscribe()` inside a service, creating a detached pipeline:

```java
// Avoid: creates an independent subscription, hard to keep correlation with the calling pipeline.
Mono<Order> placeOrder() {
    inventory.reserve().subscribe();
    return payment.capture().thenReturn(new Order());
}
```

Compose publishers instead so Reactor manages the same subscription:

```java
Mono<Order> placeOrder() {
    return inventory.reserve()
        .then(payment.capture())
        .thenReturn(new Order());
}
```

Composition keeps Reactor Context attached to the processing chain. It also clarifies error handling, cancellation, and completion ordering. However, context propagation does not replace transaction design or business idempotency.

## 6. Using contextCapture When the Source Is ThreadLocal

Sometimes an imperative library has already set a value in `ThreadLocal` before the reactive pipeline is subscribed to. `contextCapture()` uses Micrometer Context Propagation to snapshot `ThreadLocal`s with registered accessors at **subscription time** and place their values into Reactor Context.

Illustrative example:

```java
import io.micrometer.context.ContextRegistry;
import reactor.core.publisher.Mono;

class CorrelationContext {

    static final String KEY = "correlationId";
    static final ThreadLocal<String> CORRELATION_ID = new ThreadLocal<>();

    static {
        ContextRegistry.getInstance().registerThreadLocalAccessor(
            KEY,
            CORRELATION_ID::get,
            CORRELATION_ID::set,
            CORRELATION_ID::remove
        );
    }

    Mono<String> readCapturedValue() {
        return Mono.deferContextual(context ->
            Mono.just(context.getOrDefault(KEY, "missing"))
        ).contextCapture();
    }
}
```

Sequence:

1. An imperative block sets `CORRELATION_ID.set("REQ-42")`.
2. The publisher is subscribed to while the `ThreadLocal` value is still present.
3. `contextCapture()` snapshots the value via the registered accessor.
4. The value is placed into Reactor Context.
5. Upstream operators can read that value via `deferContextual`.

**Important:** accessors should be registered once at an appropriate initialization point, not repeatedly per request. In real applications, prefer the accessors provided by Spring/Micrometer for observation/tracing instead of re-registering existing accessors yourself.

In automatic mode, blocking operators such as `Mono.block()` and certain imperative-bridging APIs can perform capture transparently according to Reactor's mechanics. Even so, do not call `block()` inside a WebFlux request pipeline just to extract context; compose reactive publishers instead.

## 7. Example Observing ThreadLocal Across a Scheduler

To see the difference between the two modes clearly, suppose a `ThreadLocal` is registered with `ContextRegistry`:

```java
import io.micrometer.context.ContextRegistry;
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

class ContextPropagationDemo {

    static final String KEY = "correlationId";
    static final ThreadLocal<String> CORRELATION_ID = new ThreadLocal<>();

    static {
        ContextRegistry.getInstance().registerThreadLocalAccessor(
            KEY,
            CORRELATION_ID::get,
            CORRELATION_ID::set,
            CORRELATION_ID::remove
        );
    }

    Mono<String> run() {
        return Mono.deferContextual(context ->
            Mono.delay(java.time.Duration.ofMillis(10))
                .map(ignored -> "reactor=" + context.get(KEY)
                    + ", threadLocal=" + CORRELATION_ID.get())
        )
        .subscribeOn(Schedulers.parallel())
        .contextWrite(context -> context.put(KEY, "REQ-42"));
    }
}
```

Expected conceptual outcomes:

| Mode | `context.get(KEY)` | `CORRELATION_ID.get()` in `map` callback |
| --- | --- | --- |
| `limited` | `REQ-42` | Typically `null` because `map` is not in the default restore group |
| `auto` | `REQ-42` | `REQ-42` when the accessor is registered and subscription is new |

This illustrates the mechanism and should not be used as a benchmark. Reactor Context is readable in both modes; the difference is whether `ThreadLocal` is restored for that callback.

If you move the callback to `handle` in limited mode, Reactor can restore `ThreadLocal` within the callback scope when context holds matching data. That is why limited mode remains useful for pipelines designed to access `ThreadLocal` at deliberate points.

### Warning About ThreadLocal Leakage

Thread pools reuse threads across requests. If a previous request's `ThreadLocal` value is not cleaned up, the next request can see stale data. Context Propagation manages set/restore/clear for registered accessors; when writing custom accessors, honor the restore and clear contract.

Reactor automatic mode treats Reactor Context as the source of truth. If a key is absent from Context, the corresponding `ThreadLocal` value must be reset so it does not leak to another subscriber. Never maintain an ad-hoc `ThreadLocal` outside any accessor and expect Reactor to know how to clean it up.

## 8. Distinguishing Reactor Propagation from @Async and Executors

The `spring.reactor.context-propagation` property controls only **Reactor operators**. It does not automatically configure every thread pool in the application.

In Spring Boot, `@Async` or `AsyncTaskExecutor` is a separate execution path:

| Execution type | Appropriate configuration |
| --- | --- |
| Reactor `Mono/Flux` | `spring.reactor.context-propagation=limited/auto` |
| `@Async` using auto-configured `AsyncTaskExecutor` | `spring.task.execution.propagate-context=true` when propagation is needed |
| Application-created `AsyncTaskExecutor` | Attach `ContextPropagatingTaskDecorator` to the executor |
| Plain `ExecutorService` | Use an appropriate Context Propagation wrapper/snapshot |
| Message broker across processes | Propagate trace context via message headers, e.g., W3C Trace Context |

Configuration example for `@Async` using Spring Boot's auto-configured executor:

```yaml
spring:
  task:
    execution:
      propagate-context: true
```

If you configure your own `ThreadPoolTaskExecutor`, attach the decorator to the executor itself:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.TaskDecorator;
import org.springframework.core.task.support.ContextPropagatingTaskDecorator;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration(proxyBeanMethods = false)
class AsyncExecutorConfiguration {

    @Bean
    TaskDecorator contextPropagatingTaskDecorator() {
        return new ContextPropagatingTaskDecorator();
    }

    @Bean
    ThreadPoolTaskExecutor applicationTaskExecutor(TaskDecorator decorator) {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(16);
        executor.setQueueCapacity(100);
        executor.setThreadNamePrefix("application-");
        executor.setTaskDecorator(decorator);
        return executor;
    }
}
```

This code shows the decorator attached to a specific executor. Merely registering a `ContextPropagatingTaskDecorator` bean does not guarantee every application-defined executor automatically uses it.

For message brokers, the Reactor property does not transmit context over the network. Producers and consumers need proper instrumentation and propagation headers. A trace ID can continue across a message if both producer and consumer support it; if reprocessed later, the system may also start a new trace and link via event ID/business key.

## 9. Combining with Spring Modulith and Tracing

Spring Modulith helps observe interactions across application module boundaries. Suppose the `order` module calls reactive APIs on `inventory` and then `payment`:

```mermaid
sequenceDiagram
    participant HTTP as WebFlux controller
    participant O as order module
    participant I as inventory module
    participant P as payment module
    participant T as Trace backend

    HTTP->>O: POST /orders (trace T1)
    O->>I: reserve() - Mono
    Note over O,I: Reactor Context carries Observation/trace context
    I-->>O: result
    O->>P: capture() - Mono
    P-->>O: result
    O->>T: export spans of T1
```

When modules return publishers composed in the same reactive chain, Reactor Context can travel with the subscription. Spring Boot/Micrometer can restore observation/tracing `ThreadLocal`s as needed based on the propagation mode.

However, distinguish carefully:

- The property does not create new spans. It **maintains existing context** while Reactor runs operators.
- The property does not automatically instrument every method or module. Modulith observability and the corresponding handlers/tracing bridges are still required.
- The property does not replace the module graph or `ApplicationModules.verify()`. The graph checks static structure; a trace reflects a single execution.
- The property does not automatically propagate context over a broker or into another process.
- If code calls nested `subscribe()`, spawns detached publishers, or crosses into unbridged imperative APIs, context relationships may not match expectations.

A trace showing `order → inventory → payment` spans proves a runtime journey was recorded. To conclude architectural dependencies are valid, you still must inspect the module graph and public dependency rules.

## 10. Testing Context Propagation

Do not simply enable `auto` and glance at one random trace to conclude the configuration is right. Verify behavior at thread-switch points.

### Testing Reactor Context

Use Reactor Test/`StepVerifier` to verify context is read inside the pipeline:

```java
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

class ReactorContextTest {

    @Test
    void contextIsAvailableAcrossScheduler() {
        Mono<String> publisher = Mono.deferContextual(context ->
            Mono.delay(java.time.Duration.ofMillis(10))
                .map(ignored -> context.get("correlationId"))
        )
        .contextWrite(context -> context.put("correlationId", "REQ-42"));

        StepVerifier.create(publisher)
            .expectNext("REQ-42")
            .verifyComplete();
    }
}
```

This test checks Reactor Context; it does not check `ThreadLocal` restoration. Context belongs to the subscription and does not require `spring.reactor.context-propagation=auto` to be read this way.

### Testing ThreadLocal Restoration

Create a test-only accessor for a `ThreadLocal`, then run the same pipeline under two profiles or two configurations:

- With `limited`, test inside `handle`/`tap` and inside `map` to observe the restoration boundary.
- With `auto`, test inside `map` after the scheduler switches threads.
- Run consecutive subscriptions with different context values to confirm the first request's value does not leak into the next.
- Use `StepVerifier.withVirtualTime` if the test needs virtual time, remembering to initialize schedulers and subscriptions in a virtual-time-compatible manner.

A custom test can verify:

```text
Subscription 1:
  Reactor Context correlationId = REQ-1
  operator reads ThreadLocal = REQ-1

Subscription 2:
  Reactor Context correlationId = REQ-2
  operator reads ThreadLocal = REQ-2

After completion:
  ThreadLocal on worker thread no longer holds REQ-1/REQ-2 outside scope
```

Final values depend on how the accessor restores state and how the thread pool is managed. Do not verify by reading `ThreadLocal` from an arbitrary thread after the pipeline finishes; assert inside the callback where propagation is expected.

### Testing Observations and Traces

In an integration environment:

1. Send a request to a WebFlux endpoint.
2. Create a business observation in the `order` module.
3. Compose reactive calls to `inventory` and `payment`.
4. Insert `publishOn(Schedulers.parallel())` or an async operator to force a thread switch.
5. Verify logs contain a consistent trace ID in instrumented callbacks.
6. Verify the trace backend shows proper parent–child relationships without unexpected orphan spans.
7. Repeat with appropriate sampling; do not conclude context is lost merely because a trace was not sampled.

## 11. Performance Impact and Mode Selection

Automatic propagation is convenient because many imperative libraries still read `ThreadLocal`. Yet restoring `ThreadLocal` around every operator has a cost. The impact depends on:

- Number of operators in the pipeline.
- Number of registered accessors and values to capture/restore.
- Frequency of thread/scheduler switches.
- Workload type and concurrent request volume.
- Active logging, metrics, and tracing handlers.

There is no universal claim that `auto` is always slower by a fixed percentage or always faster than passing parameters manually. Reactor recommends measuring application behavior under expected load. If performance is a top priority, design code to use Reactor Context directly or pass explicit arguments where suitable instead of reading `ThreadLocal` in every operator.

| Scenario | Recommended direction |
| --- | --- |
| Reactive code reads context via `deferContextual` | Keep `limited`, as `ThreadLocal` restoration at every operator is unnecessary |
| Imperative libraries need trace/MDC in many operators | Try `auto`, benchmark performance, and verify cleanup |
| Only a few callbacks need `ThreadLocal` | `limited` with `handle`/`tap` or deliberate bridging |
| High-load pipeline with many operators | Benchmark `limited` vs `auto`; consider explicit context passing |
| `@Async` or custom executors | Configure executor propagation separately; do not rely on the Reactor property |

**Practical recommendation:** start with the default `limited` mode unless your application requires otherwise; pick `auto` when there is a clear need and tests prove `ThreadLocal` must be present in other operators. Never change modes just to "make errors go away" without identifying the context source and where context was lost.

## 12. Common Issues

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| Trace ID present in controller but lost in `map` | Using `limited` mode; `map` is not a default restore operator | Check property, try `auto`, or use Reactor Context directly |
| `deferContextual` cannot find key | `contextWrite` placed in wrong position or mismatched key | Check propagation direction and key name |
| `contextCapture()` brings no value into Context | `ThreadLocal` absent at subscribe time or missing accessor | Check subscription timing and `ContextRegistry` |
| `auto` enabled yet still no trace | Missing tracing bridge/handler/exporter, sampling, or uncreated context | Check `ObservationRegistry`, Micrometer Tracing, exporter, and backend |
| Next request sees previous request's ID | Accessor fails to reset or custom `ThreadLocal` code is wrong | Check reset/restore and run consecutive subscriptions |
| `@Async` lacks continuous trace | Confused Reactor property with executor propagation | Use `spring.task.execution.propagate-context` or decorator |
| Custom executor does not propagate | Decorator not attached to the actual executor | Check `setTaskDecorator(...)` configuration |
| Broker listener starts a new trace | Context not propagated in message headers or consumer instrumentation | Check W3C Trace Context and producer/consumer config |
| Enabling `auto` reduces throughput | Overhead of restoring `ThreadLocal` across many operators | Benchmark, review accessor count, narrow scope |
| Spans exist but do not appear in backend | Sampling/exporter/collector/backend issue | Check sampling, OTLP, network, and collector health |

### Diagnostic Flow

```mermaid
flowchart TD
    A["Lost observation/trace in reactive flow"] --> B{"Does Reactor Context have the key?"}
    B -->|No| C["Check contextWrite/contextCapture and operator placement"]
    B -->|Yes| D{"Reading Reactor Context or ThreadLocal?"}
    D -->|Reactor Context| E["Check deferContextual and subscription"]
    D -->|ThreadLocal| F{"Propagation mode"}
    F -->|limited| G["Try handle/tap or consider auto"]
    F -->|auto| H["Check accessor, hook, subscription timing, cleanup"]
    H --> I["Check Observation/Tracing handlers and exporter"]
```

## 13. Hands-On Exercise

**Scenario:** a Spring Boot WebFlux application uses Spring Modulith with `order`, `inventory`, and `payment` modules. An order-creation request calls the two modules via a reactive pipeline. You want trace ID and correlation ID preserved across schedulers.

1. Build a WebFlux endpoint returning `Mono<OrderResult>`.
2. Put `correlationId` into Reactor Context using `contextWrite` and read it with `deferContextual`.
3. Run the pipeline with `publishOn(Schedulers.parallel())`; confirm Reactor Context is still readable.
4. Create a test-only `ThreadLocal` and register a `ThreadLocalAccessor` via `ContextRegistry`.
5. With `spring.reactor.context-propagation=limited`, inspect the value inside `handle` and `map`. Explain the difference.
6. Switch to `auto`, run a new subscription, and confirm `ThreadLocal` is restored inside other operators.
7. Send multiple concurrent requests with different correlation IDs; verify values never mix between requests.
8. Create a business observation `shop.order.place` and enable tracing. Check whether the trace preserves relationships when calling `inventory`/`payment` through reactive composition.
9. Offload a step to `@Async`. Configure `AsyncTaskExecutor` propagation and explain why the Reactor property is not enough.
10. Write a short conclusion: which profile uses `limited`, which uses `auto`, and which benchmark/test evidence backs the decision.

**Completion criteria:** ability to distinguish Reactor Context from `ThreadLocal`, configure properties properly, accurately explain the limits of `limited`/`auto`, prove context crosses schedulers, and avoid confusing Reactor propagation with executors or message brokers.

## References

- [Spring Boot 3.5 — Observability / Context Propagation](https://docs.spring.io/spring-boot/3.5/reference/actuator/observability.html): `spring.reactor.context-propagation` property and configuration for `@Async`/`AsyncTaskExecutor`.
- [Spring Boot 3.5 — Common Application Properties](https://docs.spring.io/spring-boot/3.5/appendix/application-properties/index.html): property type and `limited` default; `spring.task.execution.propagate-context` setting.
- [Spring Boot 3.5 — Task Execution and Scheduling](https://docs.spring.io/spring-boot/3.5/reference/features/task-execution-and-scheduling.html): how Spring Boot selects `AsyncTaskExecutor` and integrates executors.
- [Project Reactor — Context-Propagation Support](https://projectreactor.io/docs/core/release/reference/advanced-contextPropagation.html): limited mode, automatic mode, `contextWrite`, and `contextCapture`.
- [Micrometer Context Propagation — Purpose](https://docs.micrometer.io/context-propagation/reference/purpose.html): `ThreadLocalAccessor`, `ContextAccessor`, `ContextRegistry`, and `ContextSnapshot`.
- [Micrometer — Instrumenting](https://docs.micrometer.io/micrometer/reference/observation/instrumenting.html): propagating observation context in reactive and imperative code.
- [Micrometer Tracing — Configuring with Observation](https://docs.micrometer.io/tracing/reference/configuring.html): context propagation for spans and baggage.

**Takeaway:** `spring.reactor.context-propagation` controls `ThreadLocal` restoration inside Reactor operators. Reactor Context remains the subscriber-bound context; `@Async`, custom executors, and message brokers have their own propagation mechanisms. Verify the exact execution boundary where context is lost before choosing `auto`.
