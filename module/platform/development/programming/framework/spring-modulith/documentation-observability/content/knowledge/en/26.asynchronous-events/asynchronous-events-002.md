# When to Start a Span for a Listener

## 1. The Problem to Solve

This lesson belongs to the **Asynchronous Events** chapter of the **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY** module. With Spring Modulith, we can both describe **application module boundaries** (module graph, Actuator) and observe **actual interactions between modules** (Micrometer Observation, tracing, event metrics). When one module publishes an event and another receives it asynchronously, the key question is:

> **Should the span measuring a listener's work start when the event is published, when the transaction commits, when the task is submitted to the executor, or when the listener actually runs?**

The answer for a **span measuring listener processing time** is: **start when the listener invocation actually executes on the worker thread (or immediately at the interceptor wrapping that invocation), and stop when the measured processing completes or fails**. The time the event spends waiting for commit or waiting in the executor is a separate measurement; do not inadvertently add it to the listener's business execution time.

This is a measurement-design principle. For **automatic spans created by Spring Modulith**, the exact start/end points also depend on the interceptors, proxies, and instrumentation scope of the version in use. For **custom spans created with Micrometer**, you explicitly choose the exact block of code to measure.

### Objectives

After this lesson, you will be able to:

- Distinguish between the **publisher** span, the **listener** span, and the wait time before the listener executes.
- Define accurate span boundaries for `@EventListener`, `@TransactionalEventListener`, and `@ApplicationModuleListener`.
- Use Spring Modulith Observability to identify a **module entry span** for an event invocation; explain when a custom observation is needed.
- Configure **context propagation** across `@Async`/`TaskExecutor` so related spans can belong to the same trace.
- Inspect traces, the module graph, metrics, and retry/failure scenarios without confusing event publication counts with successful processing counts.

## 2. Distinguishing Three Clocks

Consider a Spring Boot application where the `orders` module publishes `OrderPlaced`, and the `inventory` module listens to reserve stock. With an asynchronous listener, a request can finish before inventory reservation completes.

~~~mermaid
sequenceDiagram
    autonumber
    participant H as HTTP request
    participant O as orders
    participant DB as Transaction / Registry
    participant Q as Async executor
    participant I as inventory listener
    H->>O: placeOrder()
    activate O
    O->>DB: Save order and publishEvent(OrderPlaced)
    Note over O,DB: t0: event created inside transaction
    DB-->>O: Register post-commit handling
    O->>DB: commit
    Note over DB,Q: t1: commit succeeded
    DB->>Q: Schedule listener
    Note over Q: t2: task submitted
    deactivate O
    Q->>I: Start execution on worker
    activate I
    Note over I: t3: listener span starts
    I->>I: Reserve stock, persist data, call API
    Note over I: t4: processing finished or threw error
    deactivate I
~~~

There are three distinct intervals:

| Measurement | Start Point | End Point | Meaning |
| --- | --- | --- | --- |
| **Publisher span** | Start of the event-publishing business operation | Publisher-side operation ends | Execution time of the publishing module; may include transaction/commit depending on the instrumented layer |
| **Event-to-listener lag** | When the event is created/recorded, or at commit, per metric definition | When the listener starts | Delivery latency until processing begins, consisting of different segments depending on the origin timestamp |
| **Listener execution span** | Right before the listener processing block being observed (`t3`) | When that processing block returns or fails (`t4`) | Execution duration of the listener |

Be explicit about the lag baseline. If `occurredAt` is set when the event is created before commit, `listenerStart - occurredAt` includes **uncommitted transaction time** plus **execution wait time**. It is not solely queue wait time. To measure pure executor wait time, record when the task was submitted (`t2`) or instrument at the executor layer.

**Numerical example:** an event is created at 10:00:00.000, committed at 10:00:00.120, submitted at 10:00:00.125, listener starts at 10:00:00.500 and ends at 10:00:00.570.

- Event-to-listener lag from event creation: **500 ms**.
- Executor waiting from submission: **375 ms**.
- Listener execution: **70 ms**.

If you start the listener span at `publishEvent()` and stop it when the listener finishes, the span is **570 ms** long and easily misleads trace readers into thinking inventory reservation is very slow, when most of that time was spent waiting. You can create **a separate span/observation** for the delivery lifecycle or a delivery-lag metric if that is actually what you want to observe.

## 3. Listener Invocation Timing Depends on Listener Type

Different annotations can change both the execution thread and the point within the transaction lifecycle.

| Listener Registration | Typical Execution Timing | Thread | What to Measure |
| --- | --- | --- | --- |
| Default `@EventListener` | Inside the `publishEvent()` call | Same thread, synchronous | The span can nest directly under the publisher if tracing is active |
| Default `@TransactionalEventListener` | `AFTER_COMMIT` phase, once the publishing transaction commits successfully | Usually the same thread unless `@Async` is added | Start the span when the callback is actually invoked, not at publish time |
| `@Async @TransactionalEventListener` | After commit, then dispatched via an executor | Worker thread | Span starts on the worker; trace context must be propagated |
| `@ApplicationModuleListener` | Shorthand for `@Async` + `@TransactionalEventListener` + `@Transactional(propagation = REQUIRES_NEW)` | Worker thread, new transaction | Span starts at listener entry, or inside the listener body if measured manually |

`@ApplicationModuleListener` is Spring Modulith's recommended way to integrate modules via events, isolating the receiving module's unit of work from the initial transaction. When a commit rolls back, the `AFTER_COMMIT` callback does not run. When the listener runs in a new transaction, **the publisher's transaction context is not transferred to the worker**; a new transaction is intentional. **Trace context**, by contrast, is observability context that can be propagated across threads with proper configuration.

Also distinguish: if you configure `ApplicationEventMulticaster` with a custom executor, listener behavior can differ from defaults. `@TransactionalEventListener` also relies on transaction synchronization, so do not assume all listener kinds run on the same thread pool or all run after commit.

## 4. What Spans Does Spring Modulith Create?

Spring Modulith supports observing interactions across application modules. With appropriate runtime configuration, instrumented calls entering a **module entry** can create Micrometer spans, including calls delivered via event listeners. According to Spring Modulith documentation, the module entry span group includes these attributes:

| Attribute | Meaning |
| --- | --- |
| `module.identifier` | Module identifier |
| `module.name` | Display name of the module |
| `module.invocation-type` | Invocation type: `event listener` or `bean` |
| `module.method` | Method that was invoked |

When searching traces, filter by `module.invocation-type=event listener` and match the receiving module's `module.identifier`. This confirms **runtime interaction paths** alongside the declared module graph.

**Do not assume every method with `@EventListener` automatically gets a span.** Instrumentation depends on modules recognized by Spring Modulith, intercepted entry points, tracing configuration, proxies, and sampling. Spring Framework itself does not create an `Observation` for every `@EventListener` by default. If a span is missing, first check instrumentation scope and the actual call path; only create a manual observation when you need to measure an additional specific code block.

Spring Modulith also publishes counters such as `module.events.published` and per-module/per-event metrics. **An event-published counter does not measure listener duration, nor does it prove processing succeeded.** When diagnosing incidents, combine event metrics, the Event Publication Registry, and traces.

## 5. Configuring the Observability Foundation

Required building blocks:

1. Spring Boot Actuator, Micrometer Observation, and an appropriate tracing bridge/exporter to ship traces to an observability backend.
2. Spring Modulith Insight starter (or equivalent Actuator/Observability components) to observe module boundaries.
3. The `@Async` executor configured with **context propagation**.
4. A listener with concrete business work to measure and a trace collector configured to receive data.

Core Maven dependencies example (letting the Spring Boot and Spring Modulith BOMs manage compatible versions):

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.modulith</groupId>
        <artifactId>spring-modulith-starter-insight</artifactId>
        <scope>runtime</scope>
    </dependency>

    <!-- Example Micrometer Tracing bridge to OpenTelemetry -->
    <dependency>
        <groupId>io.micrometer</groupId>
        <artifactId>micrometer-tracing-bridge-otel</artifactId>
    </dependency>
    <!-- Add an OTLP exporter matching your selected Spring Boot version -->
</dependencies>
~~~

The example above shows **one integration approach**. Starter names, exporter setup, and configuration properties can differ across Spring Boot 3.x/4.x and Spring Modulith 1.x/2.x; stay within a single version family supported by your project BOM. Simply adding `spring-modulith-starter-insight` does not mean traces are exported unless tracing and an exporter are also configured.

In a development environment, you can use an observability configuration like:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,modulith
  tracing:
    sampling:
      probability: 1.0 # Only set 100% for verification in test environments
~~~

The `/actuator/modulith` endpoint exposes module structure and dependencies (such as `EVENT_LISTENER` types); **the Actuator module graph does not provide a processing timeline for individual events**. Timelines must be read from traces or timestamped metrics. Restrict operational endpoint access according to environment policies.

### Propagating Context Across Worker Threads

With `@Async`, the current trace/observation typically lives in `ThreadLocal` and does not automatically appear on the worker thread. `ContextPropagatingTaskDecorator` can copy **registered propagated observation contexts** from task submission time to execution time.

Explicitly configure an executor for listeners:

~~~java
package com.example.modulith.config;

import java.util.concurrent.Executor;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.support.ContextPropagatingTaskDecorator;
import org.springframework.scheduling.annotation.EnableAsync;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
@EnableAsync
class AsyncListenerConfiguration {

    @Bean(name = "taskExecutor")
    Executor taskExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(8);
        executor.setQueueCapacity(100);
        executor.setThreadNamePrefix("modulith-event-");
        executor.setTaskDecorator(new ContextPropagatingTaskDecorator());
        executor.initialize();
        return executor;
    }
}
~~~

The bean name `taskExecutor` allows `@Async` infrastructure to pick it up as the default executor when no higher-priority executor config exists. If the application defines multiple executors, verify which executor **is actually used by `@ApplicationModuleListener`**; decorating the wrong executor will not help listener traces. In Spring Boot versions that support `spring.task.execution.propagate-context` for the auto-configured executor, you can use that property instead of manual executor configuration. Do not blindly enable both.

**Context propagation only restores contexts that have registered accessors** (notably Micrometer Observation/Tracing when tracing is configured). It does not implicitly transfer the transaction, entity manager, arbitrary `ThreadLocal` values, or the request's security context. In particular, never use a shared trace ID as evidence that the listener shares a transaction.

## 6. Example: Timing the Listener Span Correctly

Suppose the `orders` module publishes an event after saving an order in a transaction, and the `inventory` module reserves stock after commit.

Place the event in the publishing module's public API so the receiving module can reference it legitimately:

~~~java
package com.example.shop.orders;

import java.time.Instant;
import java.util.UUID;

// occurredAt is recorded when the event is created, before transaction commit.
public record OrderPlaced(UUID orderId, Instant occurredAt) {}
~~~

Publisher in `orders`:

~~~java
package com.example.shop.orders;

import java.time.Clock;
import java.time.Instant;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderService {
    private final ApplicationEventPublisher publisher;
    private final Clock clock;
    private final OrderRepository orders;

    public OrderService(
            ApplicationEventPublisher publisher, Clock clock,
            OrderRepository orders) {
        this.publisher = publisher;
        this.clock = clock;
        this.orders = orders;
    }

    @Transactional
    public void place(UUID orderId) {
        orders.insertPending(orderId); // Provided by the application repository.
        publisher.publishEvent(new OrderPlaced(orderId, Instant.now(clock)));
    }
}
~~~

Measure a processing block inside the listener using `ObservationRegistry`. This example measures **from starting inventory reservation until reservation completes**; it does not measure from event publication.

~~~java
package com.example.shop.inventory;

import com.example.shop.orders.OrderPlaced;
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
public class InventoryOnOrderPlaced {
    private static final Logger log =
            LoggerFactory.getLogger(InventoryOnOrderPlaced.class);

    private final InventoryService inventory;
    private final ObservationRegistry observations;
    private final Clock clock;

    public InventoryOnOrderPlaced(
            InventoryService inventory,
            ObservationRegistry observations,
            Clock clock) {
        this.inventory = inventory;
        this.observations = observations;
        this.clock = clock;
    }

    @ApplicationModuleListener
    public void on(OrderPlaced event) {
        // Passed commit and dispatched by the executor to the processing thread.
        Instant listenerStartedAt = Instant.now(clock);
        long eventToListenerLagMs =
                Math.max(0L, Duration.between(
                        event.occurredAt(), listenerStartedAt).toMillis());

        // Record a separate metric/histogram for lag if needed;
        // do not use individual order IDs as low-cardinality tags.
        log.debug("OrderPlaced delivery lag (ms): {}", eventToListenerLagMs);

        Observation work = Observation
                .createNotStarted("inventory.order-placed.handle", observations)
                .lowCardinalityKeyValue("listener", "inventory-order-placed")
                .lowCardinalityKeyValue("module", "inventory");

        // This is when the manual span/observation starts.
        work.start();
        try (Observation.Scope scope = work.openScope()) {
            // Business method must be idempotent when events are redelivered.
            inventory.reserveOnce(event.orderId());
        } catch (RuntimeException ex) {
            work.error(ex);
            throw ex; // So the registry recognizes processing failed.
        } finally {
            // Stop on both success and failure paths.
            work.stop();
        }
    }
}
~~~

`Clock`, `OrderRepository`, and `InventoryService` are application service beans whose implementations are omitted to focus on span timing; configure a `Clock.systemUTC()` bean if the application does not already have one.

Key points to read carefully:

- **`@ApplicationModuleListener`** ensures the listener is wired to Spring Modulith's async/transactional machinery; `on(...)` runs in the post-commit branch.
- **`Observation.createNotStarted(...)`** only prepares the observation; **`work.start()`** records the start timestamp. **`work.openScope()`** binds this observation to the current thread context so child calls can see it.
- **`work.error(ex)`** marks the error and then **rethrows** the exception. If you swallow the error, the registry may assume the listener succeeded and skip the corresponding retry mechanism.
- **`work.stop()`** in `finally` marks completion even when an exception occurs. Forgetting to stop can lead to missing or inaccurate durations/traces.
- If Spring Modulith **already creates a module entry span** for the listener, the manual observation above can act as a **child span** measuring `reserveOnce(...)` specifically. Avoid adding `@Observed` or another identical outer wrapper span, or the trace will contain redundant spans representing the same thing.
- Because `@Transactional(REQUIRES_NEW)` is typically applied via an interceptor wrapping the method body, a span started **inside** `on(...)` will not necessarily capture transaction begin/commit time. To measure the entire listener invocation, rely on the module entry span or outer instrumentation around the call.

If you only want to observe the overall runtime of the entire listener and Spring Modulith already creates a module entry span, you **do not need** to create a manual observation; prefer viewing the existing span. Only add custom spans when isolating a critical sub-operation or a distinct metric.

## 7. Parent-Child Relationships and Asynchronous Trace Context

A span has two independent aspects: **timing** (start/end) and **causality** (trace/span IDs).

### When Context Is Propagated Properly

~~~mermaid
flowchart TB
    A["HTTP request span<br/>orders / placeOrder"] --> B["Commit transaction<br/>and schedule event"]
    B -. "Propagate trace context at submit" .-> C["Worker thread"]
    C --> D["Module entry span<br/>inventory listener"]
    D --> E["Custom work span<br/>reserveOnce"]
~~~

If the executor propagates context from submission to the worker and tracing still has a valid parent reference, the listener span can share the publisher's `traceId` and exhibit an accurate causal parent-child relationship. The parent span **may already have finished** by the time the listener runs; that does not make the child span invalid.

If the executor does **not** propagate context, the listener can still produce a span, but as the **root span of a different trace** or without the expected trace context. You then lose the ability to follow the full cross-module flow within a single trace. The fact that the listener still runs its business logic correctly does not mean context was preserved.

### When an Event Is Reprocessed After Restart

A retry or re-publication minutes later no longer has the original `ThreadLocal` context. The Event Publication Registry manages **durability and processing state** of publications, and does not automatically guarantee restoring the full distributed trace context after a restart. To link the event back to the original request, consider:

- Storing a stable **correlation ID**/event ID in business metadata (logged under proper controls).
- Starting a new trace per attempt and linking related executions via IDs or span links if your tracing stack supports them and context data is intentionally persisted.
- Never reusing an open span from an old request or keeping a span open across hours of backlog.

**Trace context and business correlation are two different kinds of data.** Correlation lets you find all attempts for the same event even across multiple traces. During reprocessing, idempotency at the target service is what prevents reserving stock twice.

## 8. What Does a Listener Span Not Measure?

There are multiple operational goals; each requires the right measurement.

| Question | Recommended Source / Measurement | Misconception to Avoid |
| --- | --- | --- |
| How long does a listener take to process? | Module entry span or custom `Observation` around processing | Do not add executor wait time into business/CPU execution time |
| How delayed is the event? | Duration from event `occurredAt` to start; dedicated queue metric when submission time is captured | Event-to-listener lag includes pre-commit duration |
| How many events were published? | `module.events.published` and corresponding event metrics | A counter does not confirm listener success |
| Has a publication completed? | Event Publication Registry / publication status | Published does not mean completed |
| Which modules depend on which? | Module graph documentation, `/actuator/modulith` | Architectural relationships do not reveal runtime latency |
| Why did an attempt fail? | Error span + logs with correlation ID + publication status | A successful HTTP request does not guarantee the async listener succeeded |

**Cardinality note:** putting `module.identifier`, listener name, and event type into bounded tags is appropriate; never put `orderId`, `customerId`, UUIDs, or trace IDs into **low-cardinality metric tags**. Those IDs belong in logs/audits or policy-controlled trace metadata.

## 9. Testing Span Start and End Timing

Set up a test environment with an observable tracer/exporter (or an in-memory registry/collector) and a listener that can simulate delays. Test observable behavior at the integration level rather than asserting on internal framework interceptor classes.

| Scenario | What to Observe |
| --- | --- |
| Publish event and transaction commits | Listener starts after commit; listener span starts when method/work executes and ends after work completes |
| Transaction rolls back | `AFTER_COMMIT` listener does not run; no span exists for a listener execution that never happened |
| Executor waits a long time while work is fast | Large event-to-listener lag, short listener execution span |
| Intentional sleep inside `reserveOnce(...)` | Custom work span duration increases accordingly |
| Listener throws an exception | Span is marked with error and ended; publication is not marked completed |
| Context propagation enabled | Listener span carries trace context linked to the publisher when submitted in an active context |
| Context propagation disabled in test | Trace linkage on the worker may be lost; exact outcome depends on other active instrumentation |
| Resubmit after failure or restart | A new span exists for the new attempt, and correlation ID ties attempts together |
| Module entry span already instrumented | Avoid creating another full-listener span with the same purpose; verify `module.invocation-type` and `module.identifier` |

An important test for **timing boundaries**:

1. Limit the thread pool to a single worker and temporarily occupy it with a dummy task so the second event queues up.
2. Publish the second event, commit, and measure `event-to-listener lag`.
3. Release the worker and measure the start-to-end duration of the second listener.
4. Verify that **lag increases significantly** due to queuing, while **listener execution duration** reflects only the actual work.

Do not merely use `Thread.sleep` inside the listener to simulate queue delay: sleeping inside the listener lengthens the **execution span**, defeating the test's purpose. Use a constrained pool configuration in the test environment instead.

### Tips for Inspecting Live Traces

In Zipkin/Grafana/Tempo or your trace backend:

- Look up traces by `traceId` from the request or by correlation ID saved in logs.
- Compare the start timestamp of the `inventory` span against the commit/task-submit timestamps in logs.
- Filter by `module.invocation-type=event listener` if using module entry spans.
- Inspect span ordering and gaps on the timeline; note that trace exporters/samplers may not collect every span.
- When a listener span is missing, check sampling, exporter setup, listener registration, the executor, and instrumentation scope before concluding the listener did not run.

## 10. Common Design Mistakes

**Creating a span at `publishEvent()` and keeping it open until the async listener finishes.** The span conflates transaction, queue, and business logic, making latency hard to analyze. If you want to measure the whole pipeline, define a separate metric or span whose name accurately reflects that scope.

**Starting a span on the publisher thread and stopping it on the listener thread.** Scopes and contexts are thread-bound; passing span/scope objects arbitrarily across threads easily corrupts relationships or breaks resource lifecycles. Propagate trace context via context propagation, then start the appropriate span on the listener's execution path.

**Manually propagating only MDC.** Copying a `traceId` string for logs does not create span relationships or replace `Observation`/Micrometer context propagation. Use the mechanism designed for tracing.

**Creating duplicate spans because Modulith, `@Observed`, and manual `Observation` all wrap the same method.** Traces end up with multiple nested levels sharing names/durations. Define clear roles: module entry for module boundaries; manual spans only for sub-tasks that need focused measurement.

**Treating traces as an event delivery guarantee.** Traces show executions that were instrumented; the Event Publication Registry and retry mechanisms provide durability, while idempotency ensures correctness on redelivery.

**Ignoring actual versions and wired beans.** `@Async` relies on the executor Spring selects; tracing dependencies and annotation instrumentation vary by version. When configuration has no effect, check which beans are injected/selected and verify project library versions.

## Self-Check Questions

1. If an event is created at `t0`, commits at `t1`, and the listener starts at `t3`, which timestamp should be used to accurately measure listener processing duration? Why?
2. Why does `@ApplicationModuleListener` differ from a synchronous `@EventListener` in transaction and thread behavior?
3. If a listener span exists but has a different trace ID from the publisher trace, which layer would you inspect first?
4. When does creating a manual `Observation` inside a listener add useful information, and when does it just create a duplicate span?
5. Why can't the `module.events.published` metric be used as the count of successfully processed events?
6. After a restart, how can you link a retry attempt's new trace back to the original business operation?
7. How would you design a test that isolates executor wait time from listener execution time?

## References

- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html): semantics of `@ApplicationModuleListener`, transactions, and the Event Publication Registry.
- [Spring Modulith — Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): Modulith actuator, module entry spans, and event metrics.
- [Spring Boot — Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html): Micrometer Observation, tracing, and context propagation over `@Async`.
- [Spring Framework — Observability](https://docs.spring.io/spring-framework/reference/integration/observability.html): default instrumentation limits of Spring events.
- [Micrometer Tracing — Configuring](https://docs.micrometer.io/tracing/reference/configuring.html): relationship between Observation, Tracing, and context propagation.
