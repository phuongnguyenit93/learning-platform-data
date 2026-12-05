# Context Propagation Across Threads, Executors, and Reactive Pipelines

> **Chapter:** Observability Model  
> **Scope:** Spring Modulith in a Spring Boot application; preserving observability context as calls cross threads, executors, or Reactor pipelines.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **observability context** (observation/tracing context), **logging context** (MDC), and **business context** (such as `orderId`).
2. Explain why calls between application modules appear in the same trace when synchronous, yet lose linkage when switching to `@Async`, `Executor`, or `CompletableFuture`.
3. Use `ContextPropagatingTaskDecorator` or Micrometer `ContextSnapshot` to safely transfer context to another thread.
4. Understand the roles of Reactor `Context`, `contextWrite`, `contextCapture`, `publishOn`, `subscribeOn`, and automatic context propagation mode.
5. Read signals in traces, logs, and Actuator to verify context propagation, while recognizing limits when events are processed later or in another process.

## 2. Why Does Spring Modulith Need Context Propagation?

Spring Modulith structures a Spring Boot application into **application modules** with clear boundaries. For instance, an order request may enter `orders`, call a public API of `payments`, and publish an event for `notifications` to handle next. Spring Modulith observability records interactions at module boundaries as Micrometer observations/spans alongside Spring Boot's Actuator, metrics, and tracing mechanisms.

During synchronous execution on a single thread, the active observation is bound to the thread through a **scope**. Calling the next module can create a child span inside the same trace. However, production systems frequently offload work to thread pools or reactive schedulers:

~~~text
HTTP request
  └── orders.placeOrder()           [request thread]
        ├── payments.chargeAsync()  [executor thread]
        └── notifications.send()    [Reactor scheduler]
~~~

If context fails to follow across thread switches, business operations may still succeed while traces split apart, lose parent–child links, or worker logs lack `traceId`. That is an **observability** failure, not necessarily an order-processing failure.

Desired trace example:

~~~text
Trace T-123
  HTTP POST /orders                  span A
    orders.placeOrder                span B
      payments.charge                span C  (different thread)
      notifications.send             span D  (reactive)
~~~

Spans do not share the same `spanId`: they normally **share the same `traceId` with distinct `spanId`s** and properly linked parent–child edges. Nor does every piece of code automatically emit spans: appropriate instrumentation and trace export are required.

## 3. Understanding Context Types Properly

| Component | What does it store? | Scope and meaning |
| --- | --- | --- |
| `Observation` / tracing context | Current active observation; depending on config, span and trace info | Identifies which operation is being observed and its trace relationship |
| `ThreadLocal` | Values bound to **a single thread** | Convenient in synchronous code, does not jump automatically to thread pools |
| SLF4J MDC | Key–value pairs injected into logs, e.g., `traceId`, `spanId` | Usually backed by `ThreadLocal`; accurate MDC depends on tracing bridge and scopes |
| Micrometer `ContextSnapshot` | Snapshot of context values readable by registered accessors | Bridge to restore values in another thread or context type |
| Reactor `Context` | Immutable data attached to a **subscription/subscriber** | Should be the primary context source in reactive chains; not tied to a single thread |
| Business data | `orderId`, `customerId`, payment status, etc. | Must be passed explicitly via parameters, commands, event payloads, or persistence |

**Crucial distinction:** propagation preserves *which work is being observed*; it does not replace passing business data. Do not use MDC or tracing baggage as storage for critical business decision inputs.

Several libraries rely on `ThreadLocal` to expose the current observation in imperative code. Micrometer Context Propagation provides these concepts:

- `ThreadLocalAccessor`: knows how to read, write, and clear a specific `ThreadLocal`.
- `ContextAccessor`: reads/writes structured contexts such as Reactor `Context`.
- `ContextRegistry`: registers and looks up accessors.
- `ContextSnapshot`: captures values at **handoff time**, temporarily restores them when the task runs, and cleans up when the scope closes.

Only values with a **registered matching accessor** transfer through snapshots. Enabling propagation does not copy arbitrary custom `ThreadLocal`s, every MDC key, or arbitrary variables across your application.

## 4. How Context Works on the Same Thread

In imperative code, an observation can be created and scoped around work:

~~~java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;

public class OrderUseCase {
    private final ObservationRegistry registry;
    private final PaymentApi paymentApi;

    public OrderUseCase(ObservationRegistry registry, PaymentApi paymentApi) {
        this.registry = registry;
        this.paymentApi = paymentApi;
    }

    public void placeOrder(String orderId) {
        Observation.createNotStarted("order.place", registry)
            .observe(() -> paymentApi.charge(orderId));
    }
}
~~~

Inside `observe(...)`, the observation enters scope so instrumented components can read the current context. If `PaymentApi` is an exposed API of the `payments` module instrumented by Spring Modulith, the call can create a module span nested under the running operation's context. The observation completes even if the callback throws an exception, per Micrometer's `observe` semantics.

This illustrates **a single synchronous thread**. As soon as work is handed off to another thread, never assume `ObservationRegistry.getCurrentObservation()` inside the worker matches the caller thread.

## 5. Thread Handoffs and Executors: Where Context Is Commonly Lost

Consider this example:

~~~java
// Running on request thread with an active observation.
executor.execute(() -> paymentApi.charge(orderId));
~~~

Calling `execute` only places a `Runnable` onto a queue. The receiving worker thread has its own `ThreadLocal` storage, possibly reused from an earlier task. By default, a Java `Executor` has no idea it should carry observations, MDC, or other contexts from the submitting thread. Using `new Thread(...)` or `CompletableFuture.supplyAsync(...)` on the common pool creates the exact same boundary.

### 5.1. Prefer `ContextPropagatingTaskDecorator` with Spring

When an application configures its own `ThreadPoolTaskExecutor`, attach the task decorator directly to that executor. The example below applies to Spring Framework 6.1+ and compatible Spring Boot versions:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.support.ContextPropagatingTaskDecorator;
import org.springframework.scheduling.annotation.EnableAsync;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration(proxyBeanMethods = false)
@EnableAsync
class AsyncConfiguration {

    @Bean("moduleTaskExecutor")
    ThreadPoolTaskExecutor moduleTaskExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(12);
        executor.setQueueCapacity(100);
        executor.setThreadNamePrefix("module-");
        executor.setTaskDecorator(new ContextPropagatingTaskDecorator());
        executor.initialize();
        return executor;
    }
}
~~~

Another bean can submit work through the configured executor:

~~~java
import java.util.concurrent.CompletableFuture;
import org.springframework.scheduling.annotation.Async;
import org.springframework.stereotype.Service;

@Service
class PaymentWorker {

    @Async("moduleTaskExecutor")
    public CompletableFuture<Void> chargeAsync(String orderId) {
        // Here the observation context is restored if it was
        // captured on the caller thread and has an appropriate accessor.
        performCharge(orderId);
        return CompletableFuture.completedFuture(null);
    }

    private void performCharge(String orderId) {
        // Illustrative business logic.
    }
}
~~~

An `@Async` call must pass **through a Spring proxy** (e.g., from another bean). Self-invocation via `this.chargeAsync(...)` inside the same bean bypasses `@Async`. The decorator only affects tasks submitted to **that configured executor**. If events or tasks run on another executor, inspect that executor's actual configuration.

Recent Spring Boot versions offer built-in properties to enable context propagation on the auto-configured `AsyncTaskExecutor`. Exact property names and activation behavior vary by version; configuring the decorator explicitly as shown above clarifies the runtime path. Avoid defining multiple executors while configuring propagation only on an unused one.

### 5.2. With `CompletableFuture`, Pass the Executor to Every Async Stage

~~~java
CompletableFuture
    .supplyAsync(() -> loadInvoice(orderId), moduleTaskExecutor)
    .thenApplyAsync(this::calculateFee, moduleTaskExecutor)
    .thenAcceptAsync(this::storeResult, moduleTaskExecutor);
~~~

If any `*Async(...)` stage **omits the executor**, that stage can run on the common pool and miss `moduleTaskExecutor`'s decorator. Non-`Async` stages follow different thread-selection rules and should not rely on a specific thread to hold observability state.

### 5.3. Using Non-Spring-Managed `Executor`s

Micrometer `ContextSnapshot` lets you capture context on the submitting side and restore it inside a `Runnable`. The pattern below focuses on the propagation mechanism; it requires `io.micrometer:context-propagation` and registered accessors:

~~~java
import io.micrometer.context.ContextSnapshot;
import io.micrometer.context.ContextSnapshotFactory;
import java.util.concurrent.Executor;

void submitPayment(Executor executor, String orderId) {
    // Capture while still on the thread holding the active observation.
    ContextSnapshot snapshot =
        ContextSnapshotFactory.builder().build().captureAll();

    executor.execute(() -> {
        try (ContextSnapshot.Scope ignored = snapshot.setThreadLocals()) {
            paymentApi.charge(orderId);
        }
        // Scope automatically restores/clears modified values.
    });
}
~~~

Never share an opened scope across threads. Always **capture before submitting**, **restore at execution**, and **close in `try-with-resources`**. Never call `ThreadLocal.set(...)` manually and forget `remove()`: thread pools reuse threads and can leak context from previous requests.

## 6. Reactive Pipelines: Context Attaches to Subscriptions, Not Threads

A Reactor chain can switch threads via `publishOn` or `subscribeOn`:

- `publishOn(scheduler)` changes which scheduler downstream operators use to process signals.
- `subscribeOn(scheduler)` determines which scheduler handles subscription and upstream source execution.
- Neither guarantees preserving the original caller thread's `ThreadLocal`.

Reactor `Context` travels with the subscriber and is read via `deferContextual` (or equivalent context-reading APIs). Switching schedulers does not discard `Context`:

~~~java
import java.time.Duration;
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

Mono<String> buildNotification(String correlationId) {
    return Mono.delay(Duration.ofMillis(10))
        .publishOn(Schedulers.parallel())
        .flatMap(tick -> Mono.deferContextual(ctx ->
            Mono.just("correlationId=" + ctx.get("correlationId"))
        ))
        .contextWrite(ctx -> ctx.put("correlationId", correlationId));
}
~~~

This snippet stores an application ID purely for illustration; **do not** assume Spring Boot or Spring Modulith creates this `"correlationId"` key automatically. In Reactor, `contextWrite` supplies values to **operators upstream of the write**, and `deferContextual` reads them upon subscription. An unsubscribed `Mono` has not executed any reactive work yet.

### 6.1. Bridging `ThreadLocal` to Reactor `Context`

Micrometer Context Propagation connects accessors with Reactor:

1. `ThreadLocalAccessor` reads values from the active scope on the imperative side.
2. `contextCapture()` captures values with **registered accessors** at subscription time and copies them into Reactor `Context`.
3. Inside the Reactor flow, supported operators or automatic mode restore `ThreadLocal`s from Reactor `Context` when invoking imperative code.

Example at an imperative → reactive boundary:

~~~java
Mono<String> result = reactivePaymentApi
    .checkStatus(orderId)
    .map(this::formatStatus)
    .contextCapture();

// Capture occurs at subscription time; the thread performing
// subscription must hold the context to inject into Reactor.
~~~

**Avoid this misconception:** having `contextCapture()` does not guarantee `MDC.get("traceId")` is populated inside every `map`. In Reactor's default mode, `ThreadLocal` restoration happens only in supported operators (notably `handle` and `tap`). To read an application value inside a pipeline, prefer Reactor `Context` instead of relying on the current thread.

### 6.2. Automatic Context Propagation Mode

In Spring Boot versions supporting the following setting, you can enable Reactor's automatic mode:

~~~yaml
spring:
  reactor:
    context-propagation: auto
~~~

Reactor also provides `Hooks.enableAutomaticContextPropagation()` to activate at startup, **before creating subscriptions that need observation**. Let Spring Boot manage the hook when using the Boot property; there is no need to enable it twice.

Comparing both modes:

| Mode | Scope of restoring `ThreadLocal` from Reactor `Context` | When appropriate? |
| --- | --- | --- |
| `limited` (default in many Boot releases) | Supported operators, notably `handle` and `tap` | Explicit control over bridging points; prefers low measured overhead |
| `auto` | Restores context across operators via automatic hooks | Applications mixing many imperative APIs that depend on tracing/MDC |

`auto` mode **does not synthesize source context** nor make arbitrary `ThreadLocal`s propagatable. Appropriate accessors, context placed into Reactor `Context`, and configured tracing infrastructure are still required. Continuous restoration carries overhead; benchmark latency, throughput, and behavior under realistic load before enabling it application-wide.

### 6.3. A Tricky Boundary: Calling `subscribe()` Manually

When a service calls `mono.subscribe()` directly, it creates a subscription lifecycle detached from the driving request. That complicates error handling, cancellation, transactions, and capture timing. In WebFlux applications, prefer **returning `Mono`/`Flux` to the caller** so the framework manages subscriptions. If you intentionally detach background work, decide explicitly whether to propagate the current context or start an independent causally linked operation.

## 7. Typical Flow Across Modules

The diagram below depicts the **logical flow** and where context must be carried. Actual trace appearance depends on instrumentation and tracing integration:

~~~mermaid
sequenceDiagram
    participant HTTP as HTTP request
    participant Orders as orders module
    participant Queue as Decorated executor
    participant Payments as payments module
    participant Reactor as Reactor pipeline
    participant Notifications as notifications module
    HTTP->>Orders: placeOrder()
    Note over HTTP,Orders: Observation / trace T active in request scope
    Orders->>Queue: submit(Runnable + captured snapshot)
    Note over Queue: Restore observation when task begins
    Queue->>Payments: charge(orderId)
    Payments-->>Queue: result
    Note over Queue: Close scope / restore thread state
    Orders->>Reactor: compose Mono/Flux
    Note over Reactor: Propagate via Reactor Context on subscribe
    Reactor->>Notifications: notify(orderId)
    Notifications-->>HTTP: Result through processing chain
~~~

Key boundaries to distinguish:

- **Module boundary**: Spring Modulith knows which component belongs to which module and can instrument calls into module APIs to create module-entry spans.
- **Thread boundary**: a task decorator or snapshot carries the active observation to the worker thread.
- **Reactive boundary**: Reactor `Context` and Context Propagation carry data across operators/schedulers.
- **Process or durable-event boundary**: an in-memory `ContextSnapshot` **cannot cross** Kafka, HTTP, database event publications, or restarts by itself; use trace headers or metadata along with rules for starting new traces.

For Spring Modulith event listeners—especially async listeners or events replayed after application startup—never assume an observation from the original request is still alive. Check the executor the listener uses and the tracing policy of the event channel. When events cross durable boundaries, continuing the same trace vs. starting a new trace with a **link/correlation** is an explicit architectural choice.

## 8. Observing Results with Spring Modulith, Actuator, and Tracing

### 8.1. Required Components

To observe module interactions at runtime, configure Spring Modulith observability—such as `spring-modulith-starter-insight` or the corresponding observability artifacts. The insight starter combines Actuator metadata and observability; to **export** traces, also configure Micrometer Tracing with the bridge/exporter matching your backend (Zipkin, OpenTelemetry/OTLP, Tempo, etc.). Keep versions aligned via your project's BOM.

`/actuator/modulith` exposes **static** module structure and dependency information; traces expose interactions **that actually executed**. The Actuator endpoint does not verify whether context propagated across threads.

Spring Modulith can attach module span tags like `module.identifier`, `module.name`, `module.method`, and `module.invocation-type`, plus domain event publication metrics (such as `module.events.published`). These signals pinpoint modules, yet **an incrementing event counter does not prove trace context propagated properly**.

### 8.2. Minimal Verification Procedure

1. Enable tracing/exporter in a test environment and ensure requests are sampled; for full visibility during lab testing, you can set `management.tracing.sampling.probability=1.0` **in test environments only**.
2. Send a request entering `orders`, delegating to `payments` via the executor, and running a Reactor branch.
3. Open the trace in your tracing UI: locate instrumented spans, verify continuous `traceId` across boundaries, and check span hierarchy.
4. Compare against disabling the decorator or skipping Reactor context bridging in tests; business tasks may still run, while worker observability context is missing or splits into a separate trace.
5. Check logs for `traceId`/`spanId` if a tracing bridge and log pattern are configured. Distinguish **MDC missing from logs** from **traces genuinely disconnected**.

You can also directly test observation handoff on a decorated executor with this small test (assuming `registry` and `moduleTaskExecutor` are configured beans with context propagation):

~~~java
import io.micrometer.observation.Observation;
import java.util.concurrent.atomic.AtomicReference;

Observation parent = Observation.start("example.request", registry);
AtomicReference<Observation> seenInWorker = new AtomicReference<>();

try (Observation.Scope ignored = parent.openScope()) {
    moduleTaskExecutor.submit(
        () -> seenInWorker.set(registry.getCurrentObservation())
    ).get();
} finally {
    parent.stop();
}

// Test assertion: worker sees the captured observation.
assertSame(parent, seenInWorker.get());
~~~

This test verifies **observation context handoff** across the executor. It does not prove exporters, sampling, MDC, and the tracing UI are fully configured. To test trace continuity end-to-end, add tests with a tracing bridge and real spans.

## 9. Diagnosing Broken Context

| Symptom | Common cause | Verification and fix |
| --- | --- | --- |
| `@Async` method does not run on expected pool | Self-invocation within same bean, missing `@EnableAsync`, or bypassing Spring proxy | Inspect caller bean, thread names, and actual executor |
| Worker runs without active observation | Executor lacks decorator, wrong pool used, or task submitted after source scope closed | Trace submission path; capture inside source scope; decorate target pool |
| `CompletableFuture` loses context on second stage | `thenApplyAsync`/`supplyAsync` falls back to common pool | Pass propagating executor to every async stage |
| Custom `ThreadLocal` is not transferred | No `ThreadLocalAccessor` registered | Register an accessor or pass business data explicitly |
| Reactor `Context` has value, `MDC` inside `map` is empty | `limited` mode; operator does not restore or bridge missing | Read via `deferContextual`; consider `auto` and check accessors |
| `contextCapture()` captures nothing | No active source scope at **subscription time**, or accessor unregistered | Check subscription thread/timing and context creation |
| Event processed after restart starts new trace | In-memory scope does not survive durable boundaries | Use trace/message headers, correlation metadata, or trace links |
| No traces visible in backend | Missing tracer/exporter, sampled out, uninstrumented endpoint, or collector failure | Check tracing config and collector before blaming propagation |
| Logs of two requests mix IDs | Manual `ThreadLocal`/MDC assignment not cleaned up at end of task | Restore inside closeable scopes; avoid manual state management |

**Common mistake:** assuming Spring Modulith only needs to draw a module graph. The module graph answers "which module depends on which"; runtime traces answer "which calls actually ran, how long they took, and which request triggered them." Context propagation is what keeps async execution stitched into that observability story.

## 10. Limitations and Design Decisions

- **Correctness first, observability second:** `orderId`, data versions, and payment details must flow through explicit inputs/outputs or contracts. Context propagation is supporting infrastructure only.
- **Keep sensitive data out of baggage, MDC, and tags:** prefer opaque technical IDs without PII; avoid high-cardinality tags in metrics.
- **Measure overhead:** per-task capture/restore has small overhead; benchmark `auto` mode on long pipelines under load and weigh against explicit ID passing.
- **Watch lifecycles:** background threads can outlive requests; an ended parent observation does not mean async work finished. Design timeouts, error handling, and trace links appropriately for background jobs.
- **Do not confuse thread propagation with distributed tracing:** across HTTP or message brokers, context requires protocol carriers/headers and instrumentation; an in-JVM decorator solves local thread boundaries only.
- **Do not expect identical traces across durable events:** for post-commit work, retries, or replays, a new trace with correlation/links often reflects reality better than forcing attachment to an ended span.

## 11. Suggested Hands-On Lab

Build a Spring Boot application with three modules: `orders`, `payments`, and `notifications`. `orders` handles `POST /orders`, invokes `payments` via `@Async("moduleTaskExecutor")`, and runs a `Mono` pipeline in `notifications` using `publishOn`. Configure Spring Modulith observability with a test tracing backend.

Follow these steps in order:

1. **Baseline:** run with an undecorated executor; at boundaries, log thread names and `registry.getCurrentObservation()` in tests. Note where context disappears.
2. **Executor:** add `ContextPropagatingTaskDecorator`; verify the worker sees the observation captured at submission time.
3. **Reactor:** write an illustrative correlation ID into Reactor `Context` via `contextWrite`; read it after `publishOn` with `deferContextual`. To support MDC/ThreadLocal-dependent APIs, enable automatic propagation and verify accessors.
4. **Trace:** inspect a trace containing instrumented module spans; identify `traceId`, each `spanId`, parent–child links, and durations.
5. **Counter-check:** send one `CompletableFuture` stage to the common pool or read MDC inside an unrestored operator; explain why results differ from Reactor `Context`.

**Completion criteria:** you can explain capture, restore, and cleanup timing; reproduce context loss across thread switches; fix the executor boundary; demonstrate Reactor `Context` surviving scheduler switches; and never confuse trace context with business identifiers.

## 12. Key Takeaways

In a Spring Modulith application, module-boundary instrumentation tells you *which module is being entered*, while context propagation preserves links between steps across execution models. For imperative code, think **capture → submit → restore → close**. For Reactor, think **subscription → Reactor Context → operators**. For messages or durable events, think **carriers/metadata and causal links across separate executions**.

### References

- [Spring Modulith – Production-ready Features: Actuator, observability, and module spans](https://docs.spring.io/spring-modulith/reference/production-ready.html)
- [Spring Boot – Actuator Observability: Context Propagation](https://docs.spring.io/spring-boot/reference/actuator/observability.html)
- [Micrometer Context Propagation – Purpose](https://docs.micrometer.io/context-propagation/reference/purpose.html)
- [Micrometer Context Propagation – Examples](https://docs.micrometer.io/context-propagation/reference/usage.html)
- [Project Reactor – Context-Propagation Support](https://projectreactor.io/docs/core/release/reference/advanced-contextPropagation.html)

> **Version note:** syntax and auto-configuration capabilities can vary across Spring Boot, Spring Framework, Reactor, and Spring Modulith release lines. Use compatible versions managed by your project's BOM and consult the corresponding reference guides when implementing.
