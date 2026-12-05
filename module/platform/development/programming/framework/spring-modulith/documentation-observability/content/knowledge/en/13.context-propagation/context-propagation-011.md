# Testing Propagation Across Multiple Modules in Spring Modulith

## 1. Why Test Context Propagation?

A Spring Boot application using **Spring Modulith** may be divided into application modules such as `ordering`, `inventory`, and `notification`. An order request starts in `ordering`, calls `inventory`'s API, or publishes an event for other modules to handle. When Micrometer Observation and tracing are enabled, each step can create an observation/span so the team can follow the same end-to-end journey.

In synchronous flows, modules usually execute on the same thread so the current observation/tracing context remains visible. But when work moves to another thread—via `@Async`, `@ApplicationModuleListener`, an executor, or a reactive pipeline—context can be lost unless properly propagated and restored.

Common consequences:

- Logs in the first module have a trace ID, while logs in the async module lack it.
- The trace viewer displays the original request and the event listener as two disconnected traces.
- The downstream module's span lacks the expected parent/child relationship.
- Correlation data such as baggage or MDC disappears in the next processing step.

**Testing propagation across multiple modules** means verifying that the required context remains present and properly linked as execution crosses module, thread, or process boundaries.

> **Core point:** a module boundary by itself does not transfer context. Propagation depends on the execution mechanism and the context accessors/executors/instrumentation in use. A test must verify trace context at each step, not merely that the event was processed.

## 2. Distinguishing Module Calls, Events, and Thread Boundaries

Before writing tests, identify how the flow traverses boundaries:

| Interaction type | Common execution mode | What to verify |
| --- | --- | --- |
| Calling a Spring bean through a module API | Synchronous on the current thread | Whether the active observation/span continues across the call |
| Publishing a Spring application event with a synchronous listener | By default, listener runs synchronously on the publishing thread | Whether the publisher's context is visible inside the listener |
| Listener with `@Async` | Listener executes on another executor/thread | Whether context is captured at submit and restored at run time |
| `@ApplicationModuleListener` | Async transactional event listener running in its own transaction | Whether the actual executor has a propagation decorator and the listener receives the right trace context |
| Reactor/WebFlux pipeline | Context usually lives in Reactor Context; may switch threads | Whether context bridges between Reactor Context and `ThreadLocal` at required operators |
| Sending messages to a broker/another service | Via headers/message metadata and across processes | Whether producer injects and consumer extracts trace context per standard |

Spring Framework processes application events **synchronously on the same thread by default**. If an `ApplicationEventMulticaster` is configured with an executor or a listener uses `@Async`, execution switches threads and needs appropriate propagation.

Spring Modulith's `@ApplicationModuleListener` is a shortcut for an async transactional event listener: it combines `@Async`, `@TransactionalEventListener`, and a `REQUIRES_NEW` transaction. Therefore, when testing this listener, treat it as an **asynchronous boundary**.

```mermaid
flowchart TD
    A["HTTP request<br/>ordering"] --> B["Call bean API<br/>inventory"]
    B --> C["Same thread<br/>context is active"]
    A --> D["Publish OrderPlaced"]
    D --> E["@ApplicationModuleListener<br/>notification"]
    E --> F["Executor / different thread"]
    F --> G["Capture + restore context<br/>if configured"]
    G --> H["Module span / listener"]
    H --> I["Publish next event<br/>if any"]
    I --> J["Next module"]
```

The diagram shows two paths: a synchronous bean call and an asynchronous listener. Only the thread-switching path needs an executor propagation mechanism; with a message broker, header inject/extract is also needed at the transport boundary.

## 3. Which Contexts Are Propagated?

### 3.1. Micrometer Context Propagation

Micrometer Context Propagation transfers data between different context models, such as:

- `ThreadLocal` in imperative code (Spring MVC).
- `Reactor Context` in reactive code (Spring WebFlux).
- Other contexts if corresponding accessors are registered.

Core abstractions:

| Component | Role |
| --- | --- |
| `ThreadLocalAccessor` | Reads/writes a `ThreadLocal` value |
| `ContextAccessor` | Reads/writes a map-like context type such as Reactor Context |
| `ContextRegistry` | Registers the accessors in use |
| `ContextSnapshot` | Captures context values and restores them during execution |
| `ContextSnapshotFactory` | Creates snapshots according to the registry and configuration |

The library does not automatically transfer **arbitrary `ThreadLocal` variables**. Only contexts supported/registered via accessors are captured and restored. Spring Boot, Micrometer Tracing, and logging integrations provide bridges for observation, tracing, and MDC according to configuration.

### 3.2. Trace Context Is Not Transaction Context

When saying "propagate context," specify clearly which data must be preserved:

| Context type | Propagable via Micrometer mechanisms? | Notes |
| --- | --- | --- |
| Observation/tracing context | Yes, when corresponding accessors/handlers exist | Used to continue traces and link spans |
| MDC/log correlation | Yes, when logging context accessor is integrated | Useful for consistent trace IDs in logs |
| Baggage | Possibly, if baggage is configured and accessors support it | Do not put secrets or high-cardinality values into metric tags |
| Custom `ThreadLocal` | Only when a corresponding accessor is registered | Not propagated by default |
| Thread-bound transaction/resources | **Must not be treated as transferred** | Spring transactions are usually thread-bound; async listeners should open their own transaction by design |
| Security context | Depends on dedicated Spring Security strategies/wrappers | Do not assume Micrometer's `TaskDecorator` replaces security configuration |

In particular, `@ApplicationModuleListener` runs in its own transaction. Context propagation can continue the trace ID, yet **does not transfer the original transaction** to the listener thread. These two requirements have separate goals and must be tested separately.

## 4. Setting Up an Executor with Context Propagation

### 4.1. Using an Application-Configured Executor

With Spring Framework 6.1 and later, `ContextPropagatingTaskDecorator` can capture context at task submission and restore it during task execution.

Example executor configuration:

```java
package com.example.shop.config;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.TaskExecutor;
import org.springframework.core.task.support.ContextPropagatingTaskDecorator;
import org.springframework.scheduling.annotation.EnableAsync;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration(proxyBeanMethods = false)
@EnableAsync
class AsyncConfiguration {

    @Bean(name = "taskExecutor")
    TaskExecutor taskExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(2);
        executor.setMaxPoolSize(8);
        executor.setQueueCapacity(100);
        executor.setThreadNamePrefix("module-async-");
        executor.setTaskDecorator(new ContextPropagatingTaskDecorator());
        return executor;
    }
}
```

Key points:

- `ContextPropagatingTaskDecorator` must be attached to **the exact executor used by `@Async`**.
- The `taskExecutor` bean name is commonly resolved by Spring as the default executor; if your application uses custom qualifiers/executors, attach the decorator to the corresponding executor.
- Do not merely declare a decorator bean and assume every executor in the app is wrapped automatically. For custom executors, calling `setTaskDecorator(...)` directly makes the attachment explicit.
- The decorator incurs capture/restore cost. Spring Framework advises weighing overhead when running huge volumes of tiny tasks.

### 4.2. Using Spring Boot's Auto-Configured AsyncTaskExecutor

On Spring Boot versions supporting this property, you can enable propagation for the auto-configured executor:

```yaml
spring:
  task:
    execution:
      propagate-context: true
```

Properties and auto-configuration behavior vary across Spring Boot versions. Check the reference documentation for your exact project version. If your application creates its own executor, configuring `ContextPropagatingTaskDecorator` directly on that executor is clearer.

### 4.3. Reactor/WebFlux

In reactive pipelines, context usually resides in `Reactor Context` rather than being pinned to a thread. Spring Boot provides the property:

```yaml
spring:
  reactor:
    context-propagation: auto
```

In `auto` mode, Spring Boot enables restoration of `ThreadLocal` values across reactive operators per context propagation integration. Tests should include a scheduler-switching operator (such as `publishOn`) and verify that observation/tracing context remains visible downstream.

## 5. Multi-Module Model for Testing

Suppose an e-commerce application has three modules:

```text
com.example.shop
├── ordering
│   ├── OrderManagement
│   └── OrderPlaced
├── inventory
│   └── InventoryManagement
└── notification
    └── OrderNotificationListener
```

Business flow:

1. `ordering` handles a request and publishes `OrderPlaced`.
2. `inventory` receives the event, reserves stock, and publishes `StockReserved`.
3. `notification` receives `StockReserved` and sends a notification.
4. Listeners are declared with `@ApplicationModuleListener`, so they run asynchronously, each in its own transaction.

```mermaid
sequenceDiagram
    participant HTTP as HTTP / test
    participant O as ordering
    participant I as inventory
    participant N as notification
    participant T as Tracer

    HTTP->>O: placeOrder()
    O->>T: Observation / span A
    O->>I: publish OrderPlaced
    Note over I: Async listener, different thread
    I->>T: Span B
    I->>I: reserve stock
    I->>N: publish StockReserved
    Note over N: Async listener, different thread
    N->>T: Span C
    N->>N: send notification
```

When propagation works properly, spans A, B, and C can share the same `traceId` with proper parent/child links. If each async boundary drops context, B or C may no longer belong to the original trace.

## 6. Designing Propagation Tests

A reliable test should verify the following properties:

| Check | Expected assertion |
| --- | --- |
| Context present at entry | Tracer has an active span and non-empty trace ID |
| Context across synchronous bean call | Target module observes the same trace ID |
| Context across async listener | Listener receives the same trace ID after the executor switches threads |
| Span relationships | Trace backend/exporter shows child span in the right trace with appropriate parent/ancestors |
| Forwarding to subsequent module | Third module continues the same trace ID after the second async hop |
| Post-task context cleanup | Reused thread pool does not carry old trace IDs into new tasks |
| Transaction semantics | Async listener runs in its own transaction; trace propagation is not confused with transaction propagation |

**Do not just compare thread names.** A task can run on a different thread with valid propagation, or run on the same thread after context was already closed. Trace IDs, span ancestry, and destination context are stronger evidence.

### 6.1. Reading Current Trace in the Target Module

In application code or a test probe, you can read the active span via Micrometer Tracing:

```java
package com.example.shop.inventory;

import io.micrometer.tracing.Span;
import io.micrometer.tracing.Tracer;
import org.springframework.stereotype.Component;

@Component
final class TraceContextReader {

    private final Tracer tracer;

    TraceContextReader(Tracer tracer) {
        this.tracer = tracer;
    }

    String currentTraceId() {
        Span current = tracer.currentSpan();
        return current == null ? null : current.context().traceId();
    }
}
```

`Tracer.currentSpan()` returns the active span in the thread's scope. If no span is active, it returns `null`. Tests require a configured Micrometer Tracing bridge/test tracer; having only `ObservationRegistry` without a tracing handler is not enough to expect a trace ID.

### 6.2. Probe for Capturing Results from Async Listeners

A test probe can use `BlockingQueue` or `CountDownLatch` to receive results without `Thread.sleep`:

```java
package com.example.shop.notification;

import java.time.Duration;
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.LinkedBlockingQueue;
import java.util.concurrent.TimeUnit;

import io.micrometer.tracing.Span;
import io.micrometer.tracing.Tracer;

public class TraceProbe {

    public record SeenTrace(String traceId, String spanId) {}

    private final Tracer tracer;
    private final BlockingQueue<SeenTrace> seen = new LinkedBlockingQueue<>();

    public TraceProbe(Tracer tracer) {
        this.tracer = tracer;
    }

    public void record() {
        Span current = tracer.currentSpan();
        seen.add(current == null
                ? new SeenTrace(null, null)
                : new SeenTrace(
                        current.context().traceId(),
                        current.context().spanId()));
    }

    public SeenTrace await(Duration timeout) throws InterruptedException {
        SeenTrace result = seen.poll(timeout.toMillis(), TimeUnit.MILLISECONDS);
        if (result == null) {
            throw new AssertionError("Timed out waiting for listener trace");
        }
        return result;
    }
}
```

This probe is a **test fixture**, not necessarily a production bean. The listener calls `probe.record()` when starting so the test captures the trace context on the listener's own thread.

## 7. Testing Synchronous Bean Calls Between Modules

The synchronous path serves as a baseline: it confirms tracing is initialized and module instrumentation works before testing async execution.

Example:

```java
package com.example.shop.inventory;

import org.springframework.stereotype.Service;

@Service
public class InventoryManagement {

    private final TraceContextReader traceContext;

    public InventoryManagement(TraceContextReader traceContext) {
        this.traceContext = traceContext;
    }

    public String reserve(String sku) {
        return traceContext.currentTraceId();
    }
}
```

The `ordering` module calls the `inventory` API bean and returns the trace ID observed by the target module:

```java
package com.example.shop.ordering;

import com.example.shop.inventory.InventoryManagement;
import org.springframework.stereotype.Service;

@Service
public class OrderManagement {

    private final InventoryManagement inventory;

    public OrderManagement(InventoryManagement inventory) {
        this.inventory = inventory;
    }

    public String placeOrder(String sku) {
        return inventory.reserve(sku);
    }
}
```

The test creates a root observation and compares the trace ID observed inside the target module:

```java
package com.example.shop;

import java.util.concurrent.atomic.AtomicReference;

import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import io.micrometer.tracing.Span;
import io.micrometer.tracing.Tracer;

import com.example.shop.ordering.OrderManagement;
import org.springframework.beans.factory.annotation.Autowired;
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest
class SynchronousModulePropagationTest {

    // Dependencies injected from Spring test context.
    @Autowired ObservationRegistry registry;
    @Autowired Tracer tracer;
    @Autowired OrderManagement orders;

    @Test
    void keepsTraceAcrossSynchronousModuleCall() {
        AtomicReference<String> sourceTraceId = new AtomicReference<>();
        AtomicReference<String> targetTraceId = new AtomicReference<>();

        Observation.createNotStarted("test.order-flow", registry).observe(() -> {
            Span source = tracer.currentSpan();
            assertThat(source).isNotNull();
            sourceTraceId.set(source.context().traceId());

            targetTraceId.set(orders.placeOrder("SKU-42"));
        });

        assertThat(targetTraceId.get())
                .isEqualTo(sourceTraceId.get());
    }
}
```

This is an **illustrative test skeleton**; you may use field injection as above or constructor injection per your project's conventions. A prerequisite is that a tracing handler is attached to `ObservationRegistry` so `test.order-flow` creates an active span.

If the synchronous test yields no trace ID, fix tracing infrastructure first; do not jump to diagnosing executors yet.

## 8. Testing Propagation Across `@ApplicationModuleListener`

### 8.1. Listener in the Notification Module

`@ApplicationModuleListener` is designed for asynchronous, transactional integration listeners. Example:

```java
package com.example.shop.notification;

import com.example.shop.ordering.OrderPlaced;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
public class OrderNotificationListener {

    private final TraceProbe probe;

    public OrderNotificationListener(TraceProbe probe) {
        this.probe = probe;
    }

    @ApplicationModuleListener
    public void on(OrderPlaced event) {
        probe.record();
        // Send notification or perform notification module work.
    }
}
```

In this example, `OrderNotificationListener` is a test-source-only fixture imported into the test context; real production listeners can be verified with spies or an appropriate test recorder.

Published event:

```java
package com.example.shop.ordering;

public record OrderPlaced(String orderId) {}
```

This annotation runs the listener asynchronously in its own transaction. Without context propagation enabled on the active executor, trace context may no longer exist when `on` executes.

### 8.2. Test Structure

The test must create a parent observation, publish the event **inside a committed transaction**, wait for the listener, and compare trace IDs:

The test context must load the executor with `ContextPropagatingTaskDecorator` from section 4.1, or enable the propagation property for the auto-configured `AsyncTaskExecutor` if supported by your Spring Boot version. If tests use a different executor than the application, assertions will not verify the production configuration.

```java
package com.example.shop;

import java.time.Duration;
import java.util.concurrent.atomic.AtomicReference;

import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import io.micrometer.tracing.Span;
import io.micrometer.tracing.Tracer;

import org.springframework.beans.factory.annotation.Autowired;
import org.junit.jupiter.api.Test;
import org.springframework.context.annotation.Bean;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Import;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.transaction.support.TransactionTemplate;
import com.example.shop.notification.OrderNotificationListener;
import com.example.shop.notification.TraceProbe;
import com.example.shop.ordering.OrderPlaced;

import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest
@Import(OrderNotificationListener.class)
class AsyncModulePropagationTest {

    @Autowired ObservationRegistry observationRegistry;
    @Autowired Tracer tracer;
    @Autowired ApplicationEventPublisher events;
    @Autowired TransactionTemplate transactionTemplate;
    @Autowired TraceProbe traceProbe;

    @TestConfiguration
    static class ProbeConfiguration {

        @Bean
        TraceProbe traceProbe(Tracer tracer) {
            return new TraceProbe(tracer);
        }
    }

    @Test
    void keepsTraceAcrossAsyncModuleListener() throws Exception {
        AtomicReference<String> sourceTraceId = new AtomicReference<>();

        Observation.createNotStarted("test.order-flow", observationRegistry)
                .observe(() -> {
                    Span source = tracer.currentSpan();
                    assertThat(source).isNotNull();
                    sourceTraceId.set(source.context().traceId());

                    transactionTemplate.executeWithoutResult(status ->
                            events.publishEvent(new OrderPlaced("order-1001")));
                });

        TraceProbe.SeenTrace listenerTrace = traceProbe.await(Duration.ofSeconds(5));

        assertThat(listenerTrace.traceId()).isEqualTo(sourceTraceId.get());
    }
}
```

The fields in this example denote injected dependencies, not static state. Tests must use a database/transaction manager matching application configuration.

**Why is a transaction commit required?** `@ApplicationModuleListener` is a transactional event listener. If the test method itself is annotated with `@Transactional` and the test framework rolls back the transaction afterward, the listener may not fire as expected. Use `TransactionTemplate` to commit the transaction in tests, or use Spring Modulith's `Scenario` to trigger stimulus events and await outcomes.

**Why await with a timeout?** Async listeners can run after the publisher returns. `CountDownLatch`, `BlockingQueue`, or Awaitility lets you wait with a bound and fail clearly; `Thread.sleep` only slows tests down and proves nothing about listener completion.

### 8.3. Verify Parent–Child Relationships, Not Just Trace ID

Asserting the same `traceId` proves the listener stays in the same trace. To verify parent–child relationships:

1. Use a tracing test reporter/exporter in tests to collect finished spans.
2. Locate the root span `test.order-flow` and the corresponding module/listener spans.
3. Confirm they share the same trace ID.
4. Check `parentSpanId` on the listener span or verify the ancestor chain matches your design.
5. If intermediate spans exist from HTTP/module instrumentation, check **the ancestry path** instead of assuming the listener's direct parent is always the root span.

A matching trace ID with the wrong parent can still produce an unintended trace tree. Conversely, a span with the right parent might be dropped by sampler/exporter settings and never reach the backend; tests should use a non-sampling exporter or deterministic test configuration.

## 9. Testing a Propagation Chain Across Three Modules

To test propagation across **consecutive boundaries**, build a chain:

```text
test observation
    └── ordering: publish OrderPlaced
          └── inventory: @ApplicationModuleListener
                └── publish StockReserved
                      └── notification: @ApplicationModuleListener
```

In the test fixture:

- The `inventory` listener records its trace ID in the first probe and publishes `StockReserved`.
- The `notification` listener records its trace ID in the second probe.
- The test starts a root observation, publishes `OrderPlaced` in a committed transaction, and awaits both probes.

Minimum assertions:

```java
assertThat(inventoryTrace.traceId()).isEqualTo(sourceTraceId);
assertThat(notificationTrace.traceId()).isEqualTo(sourceTraceId);
assertThat(inventoryTrace.spanId()).isNotBlank();
assertThat(notificationTrace.spanId()).isNotBlank();
```

To verify every boundary, collect spans via an exporter and assert the trace tree. Do not check only the final probe: if an intermediate module failed to create a span while context survived, the final check could pass without proving intermediate module instrumentation worked.

```mermaid
flowchart LR
    A["test root span"] --> B["ordering"]
    B --> C["inventory listener<br/>traceId = A"]
    C --> D["StockReserved"]
    D --> E["notification listener<br/>traceId = A"]
    E --> F["assert ancestry + completion"]
```

For module slice tests, `@ApplicationModuleTest` boots only the module under test by default. To test cross-module flows, choose a bootstrap mode with direct/all dependencies or use `@SpringBootTest` for the full application context. Spring Modulith `Scenario` can publish events transactionally and await async listener events/state changes.

## 10. Negative Control: Proving Tests Catch Lost Context

A good propagation test suite should include a **negative control** to confirm assertions do not pass trivially.

In an isolated test configuration:

1. Use an executor without `ContextPropagatingTaskDecorator` or temporarily disable the propagation property.
2. Run the same async scenario.
3. Confirm the listener does not receive the original trace ID or the span loses the expected trace ancestry.
4. Re-enable propagation and confirm the test passes.

Do not use this negative control in production configuration. The goal is to prove tests detect regressions if the decorator is removed or the executor is replaced by an unconfigured bean.

Another critical test is **thread reuse isolation**:

- Submit task A inside trace A and wait for the listener to finish.
- Submit task B inside trace B on the same executor.
- Confirm listener B sees trace B and never trace A.

The task decorator must close the scope/restore previous values after the task finishes. If context remains on the pooled thread, subsequent requests can inherit the wrong trace or log correlation.

## 11. Reactor and Message Brokers

### 11.1. Reactor/WebFlux

In reactive flows, never assume a single fixed thread processes the entire pipeline. Reactor Context is the appropriate context store for reactive chains; Context Propagation bridges to/from `ThreadLocal` when needed.

A test should:

1. Create an observation/trace at the entry point.
2. Build a pipeline with at least one scheduler switch, such as `publishOn`.
3. Read trace context inside an operator that invokes a module API.
4. Confirm trace ID and span ancestry remain accurate.
5. Run the test with `spring.reactor.context-propagation=auto` if that matches application configuration.

Do not write assertions relying on thread names; schedulers can switch threads while Reactor Context remains intact.

### 11.2. Message Brokers or Cross-Process Services

`ContextPropagatingTaskDecorator` only handles in-process propagation across task executors. When sending messages to Kafka, RabbitMQ, JMS, or calling another service over HTTP, context must be **injected into a carrier** on the producer and **extracted** on the consumer.

With W3C Trace Context, typical headers are:

```text
traceparent
tracestate
```

Producer tests:

- Start a trace.
- Publish a message.
- Verify trace context headers are added to message metadata.

Consumer tests:

- Receive a message carrying headers.
- Extract context and create a continuing span.
- Verify the trace ID is preserved and the span has an appropriate parent/link.

Do not manually copy a `traceId` string into the payload and consider that complete propagation. Proper format inject/extract is needed so the tracing backend reconstructs span relationships. For messages processed multiple times or fanned out, span link/parent semantics depend on broker semantics and instrumentation.

## 12. Distinguishing Propagation from Event Publication Registry

These mechanisms solve distinct problems:

| Mechanism | Question answered | What it does not prove |
| --- | --- | --- |
| **Context propagation** | Does the listener continue the caller's trace/log context? | That the event was durably persisted or the listener succeeded |
| **Event Publication Registry** | Which publications are pending, in-progress, completed, or failed? | That trace context was properly propagated across threads |
| **Tracing spans** | Which modules did an execution pass through, and with what parent/child structure? | That every event publication succeeded |
| **Metrics** | How do throughput, latency, and error rates change over time? | That a specific event finished processing |

Spring Modulith's Event Publication Registry tracks the lifecycle of transactional listener publications. States such as `PUBLISHED`, `PROCESSING`, `COMPLETED`, or `FAILED` describe **event processing**, not trace context values.

A listener can:

- Receive an event and succeed while trace context was lost.
- Receive the right trace context yet throw an exception, marking the publication `FAILED`.
- Never be invoked because the transaction did not commit, even though the publisher constructed the event in memory.

Therefore, propagation tests should accompany event-lifecycle tests whenever business requirements depend on both.

## 13. Common Pitfalls When Testing

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| Synchronous module test has no trace ID | Missing tracing bridge/handler or root observation created no span | Inspect `Tracer.currentSpan()` right at the entry point |
| Bean call has trace, async listener does not | Executor lacks context decorator/property | Identify the actual executor used by `@Async` |
| `@ApplicationModuleListener` does not run in test | Event not published in a committed transaction or test rolled back | Use `TransactionTemplate`/`Scenario` and await the listener |
| Listener gets a different trace ID than root | Context not captured/restored or a new root span started | Check task decorator, parent span, and tracing instrumentation |
| Same trace ID but wrong parent span | Context set, yet span scope/ancestry differs from design | Inspect exported spans and `parentSpanId` |
| Test passes sometimes, times out sometimes | Flaky synchronization, async listener, or test exits too early | Use latch/Awaitility with timeout; avoid `Thread.sleep` |
| Test passes only when run in isolation | Shared executor/probe or context leaked across tests | Reset probes, isolate test contexts, test thread reuse |
| Old trace ID appears in new request | `ThreadLocal` not restored/cleared properly | Test two consecutive tasks on the same executor |
| Reactor pipeline loses context after `publishOn` | Reactor context propagation not enabled/configured | Check Reactor Context and version-specific property |
| Message consumer creates a new trace | Producer failed to inject or consumer failed to extract header | Inspect `traceparent` in message headers |
| Publication `COMPLETED` but no trace | Event processing completed, yet tracing exporter/sampling dropped span | Test tracing independently of the publication registry |
| Trace exists but publication `FAILED` | Context propagation works, listener business logic failed | Inspect exceptions, transactions, and publication status |

## 14. Recommended CI Testing Workflow

A practical test suite can be layered as follows:

1. **Context reader unit test:** verify the helper reading the current span returns the value or `null` when a scope has or lacks a span.
2. **Synchronous integration test:** create a root observation, call a bean API in another module, confirm matching trace IDs.
3. **Async listener integration test:** publish an event inside a committed transaction, await the listener, confirm trace ID matches the root.
4. **Multi-hop test:** traverse at least two async module boundaries and check trace IDs at each module.
5. **Negative control:** omit the decorator in a test context to prove assertions catch regressions.
6. **Thread reuse test:** run two consecutive traces on the same executor to verify zero context leakage.
7. **Broker contract test:** if cross-process communication exists, verify trace header inject/extract.

With Spring Modulith, `@ApplicationModuleTest` tests modules in isolation or with dependencies; `Scenario` helps trigger events and await async listeners. For cross-module propagation, choose a bootstrap mode including the participating modules or use `@SpringBootTest` for the full application context.

Keep heavy integration tests proportional to what is needed. Do not force a single monolithic test to prove the module graph, event durability, transaction semantics, tracing exporter, and every executor at once. Separating assertions per mechanism makes failures far easier to localize.

## 15. Self-Check Exercises

**Exercise 1.** `ordering` calls `inventory`'s bean synchronously and the trace ID is preserved. Then `inventory` publishes an event to `notification`'s `@ApplicationModuleListener`, yet the listener has no current span. What should you inspect first?

**Hint:** Check which executor `@Async` uses and whether context propagation is configured on that executor. Also confirm the event was published in a committed transaction and the listener actually ran.

**Exercise 2.** A test only asserts that two modules share the same thread name. Why does this fail to prove propagation?

**Hint:** Thread names do not verify observation/tracing context. Verify trace ID, span ID, and parent/ancestors in the trace.

**Exercise 3.** An async listener has the same trace ID as the publisher, yet the Event Publication Registry reports `FAILED`. Is that contradictory?

**Hint:** No. Propagation only proves context was transferred; publication status reflects listener outcome. A listener can preserve the trace and still throw an exception.

**Exercise 4.** Two tasks run sequentially on the same pooled thread. Task B receives Task A's trace ID. What does this indicate?

**Hint:** The context scope was not restored/cleared properly, or the executor/task wrapper is misconfigured. Add a thread reuse isolation test and inspect the decorator.

**Exercise 5.** The application sends a message to another service. Is configuring `ContextPropagatingTaskDecorator` in the sending service enough?

**Hint:** No. The decorator only bridges threads within one process; producer and consumer must also inject/extract trace context via message headers.

## 16. Summary

To **test propagation across multiple modules**, progress from simple to complex:

- Verify tracing context works within a root observation.
- Test synchronous bean calls between two modules.
- Test `@Async` and `@ApplicationModuleListener` through an executor with `ContextPropagatingTaskDecorator` or the corresponding Boot setting.
- Use committed transactions and bounded timeouts when awaiting async listeners.
- Compare trace IDs across modules, then verify span ancestry with a test exporter/backend.
- Test multiple async boundaries, Reactor pipelines, and message headers if used by the application.
- Run negative controls and thread-reuse tests to catch lost or leaked context.

Micrometer Context Propagation bridges registered contexts across `ThreadLocal`, Reactor Context, and task execution. Spring Modulith provides event/module integration; Spring Boot and Micrometer provide observation/tracing infrastructure. By testing each layer separately and properly, teams can confirm **whether traces truly continue across modules**, while keeping transaction and event-publication lifecycle checks distinct.

### References

- [Spring Boot — Observability, Context Propagation](https://docs.spring.io/spring-boot/reference/actuator/observability.html): propagation across threads/reactive pipelines, properties for auto-configured executors, and `TaskDecorator`.
- [Micrometer Context Propagation — Purpose](https://docs.micrometer.io/context-propagation/reference/purpose.html): `ThreadLocalAccessor`, `ContextAccessor`, `ContextRegistry`, and `ContextSnapshot`.
- [Spring Framework — Observability Support, Application Events](https://docs.spring.io/spring/reference/7.0/integration/observability.html): default synchronous event listeners and context propagation with executors/async.
- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html): async listeners, `@ApplicationModuleListener`, and Event Publication Registry.
- [Spring Modulith — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html): `@ApplicationModuleTest`, bootstrap modes, and `Scenario` for testing async events.
- [Micrometer Tracing — Span and Baggage Scopes](https://docs.micrometer.io/tracing/reference/context-contracts.html): current span, scope, and baggage.
- [Spring Framework — ContextPropagatingTaskDecorator API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/core/task/support/ContextPropagatingTaskDecorator.html): task wrapping mechanism and overhead limits for tiny tasks.
