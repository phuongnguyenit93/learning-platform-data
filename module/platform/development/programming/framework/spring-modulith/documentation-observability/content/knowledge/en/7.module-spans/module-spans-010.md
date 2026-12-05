# Asynchronous Traces Across Application Events

## 1. Why Are Asynchronous Application Events Hard to Follow in Traces?

In a Spring Boot application designed with **Spring Modulith**, *application modules* should communicate via exposed APIs or domain events. Using `ApplicationEventPublisher` frees the publishing module from directly knowing which modules will react. For instance, `ordering` publishes `OrderPlaced`; `notification` receives the event and sends an email after the order is saved.

Challenges arise when the listener runs **asynchronously**: the HTTP request ran on one thread, whereas the listener executes on an executor thread, possibly after the request has already finished. Relying solely on the default HTTP trace, operators might see "order succeeded" without seeing the "send notification" step inside the same trace.

This lesson covers **module spans** within `SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY`: using Spring Modulith to observe interactions across application module boundaries, reading traces and event metrics, and understanding **context propagation** to verify runtime behavior.

Three questions must be kept separate from the start:

1. **Was the event published?** Trackable via logs or the `module.events.published` counter when observability is configured.
2. **Did the listener execute and complete?** Requires signals from the listener itself, logs, traces, and/or the Event Publication Registry.
3. **Is the listener span connected to the original trace?** Depends on instrumentation, the tracing backend, sampling, and trace context propagation across thread boundaries.

An incremented counter does not mean the listener succeeded; a completed listener does not mean its span was attached to the event-publishing request's trace.

### Learning Objectives

After this lesson, you will be able to:

- Explain the difference between synchronous events, `@Async`, and `@ApplicationModuleListener`.
- Read relationships among module-entry spans, trace IDs, and parent spans during asynchronous event handling.
- Configure an executor to propagate Micrometer observation/trace context using `ContextPropagatingTaskDecorator`.
- Distinguish "missing span due to lost context" from "listener never ran" or "span dropped by sampling."
- Cross-check tracing against metrics, the module graph, and the Event Publication Registry without drawing wrong conclusions about transactional guarantees.

## 2. An Order-Placement Flow Across Two Modules

Consider two modules directly under the root package `com.example.shop`:

~~~text
com.example.shop
├── ShopApplication.java
├── ordering
│   ├── OrderService.java
│   ├── OrderPlaced.java
│   └── internal
│       └── OrderRepository.java
└── notification
    ├── OrderNotificationListener.java
    └── internal
        └── EmailGateway.java
~~~

`OrderService` saves the order and publishes an event. `OrderNotificationListener` receives the event to send a notification. The diagram illustrates the **business workflow**, not static dependency direction:

~~~mermaid
sequenceDiagram
    autonumber
    actor C as HTTP client
    participant O as ordering / HTTP thread
    participant TX as Transaction manager
    participant X as Async executor
    participant N as notification / worker thread
    C->>O: POST /orders
    O->>TX: save order in transaction
    O->>TX: publishEvent(OrderPlaced)
    Note over TX: Transaction commits successfully
    TX->>X: schedule listener after commit
    O-->>C: HTTP response
    X-->>N: on(OrderPlaced)
    N->>N: send email / record outcome
~~~

The diagram illustrates logical order: the listener is scheduled once the originating transaction commits, while the actual start time depends on the executor. The HTTP response and listener execution may overlap; do not infer a strict absolute timeline from the drawing.

### 2.1. Domain Event and Publisher

A public event can use a Java record:

~~~java
package com.example.shop.ordering;

import java.util.UUID;

public record OrderPlaced(UUID orderId) {}
~~~

Service publishing the event inside a transaction:

~~~java
package com.example.shop.ordering;

import com.example.shop.ordering.internal.OrderRepository;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderService {

    private final ApplicationEventPublisher events;
    private final OrderRepository orders;

    public OrderService(ApplicationEventPublisher events, OrderRepository orders) {
        this.events = events;
        this.orders = orders;
    }

    @Transactional
    public UUID placeOrder(Order order) {
        orders.save(order);
        events.publishEvent(new OrderPlaced(order.getId()));
        return order.getId();
    }
}
~~~

`Order` and `OrderRepository` are illustrative domain components to be implemented in a real application. The key point is that `publishEvent(…)` occurs **inside the transaction**, enabling `@TransactionalEventListener`-style listeners to fire at the appropriate phase. Under the default `AFTER_COMMIT` phase, without an active transaction, listeners normally will not run unless `fallbackExecution` is explicitly configured.

### 2.2. Asynchronous Listener Using Spring Modulith

Spring Modulith provides `@ApplicationModuleListener`:

~~~java
package com.example.shop.notification;

import com.example.shop.ordering.OrderPlaced;
import com.example.shop.notification.internal.EmailGateway;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
public class OrderNotificationListener {

    private final EmailGateway emailGateway;

    public OrderNotificationListener(EmailGateway emailGateway) {
        this.emailGateway = emailGateway;
    }

    @ApplicationModuleListener
    public void on(OrderPlaced event) {
        emailGateway.sendOrderConfirmation(event.orderId());
    }
}
~~~

In this example, `EmailGateway` is an integration port implemented by the `notification` module. The `@ApplicationModuleListener` annotation is shorthand for **`@Async` + `@TransactionalEventListener` + `@Transactional(propagation = REQUIRES_NEW)`**. Therefore:

- The listener reacts **after the event-publishing transaction commits successfully**, following `@TransactionalEventListener`'s default phase.
- The listener is scheduled asynchronously when `@Async` processing is enabled with a suitable executor.
- The listener can run inside a **separate transaction**, decoupled from the order-placement transaction.

To enable `@Async` in a standard Spring application, enable async processing, e.g., with `@EnableAsync` on a configuration class. Never equate "method has the annotation" with "actually running on another thread"; verify configuration and observe thread names at runtime.

## 3. Traces, Spans, and Active Context

In the Spring Boot ecosystem, **Micrometer Observation** models an execution scope. When `ObservationRegistry` is paired with a tracing bridge and exporter, instrumented observations create **spans** viewable in Zipkin, Jaeger, Grafana Tempo, or an equivalent backend.

| Concept | Meaning |
| --- | --- |
| **Trace** | A set of linked spans describing one logical processing flow. |
| **Trace ID** | Identifier linking spans belonging to the same trace. |
| **Span ID** | Identifier of a specific span. |
| **Parent span ID** | Parent/child link showing which execution scope created or triggered another. |
| **Current span/observation** | The span/observation currently active in the executing context. |
| **Context propagation** | Carrying trace/observation info to another execution context, e.g., HTTP thread to executor thread. |
| **Sampling** | Decides which traces/spans are recorded or exported; can leave gaps when inspecting data. |

In synchronous calls, code usually runs on the same thread, so `ThreadLocal`-based context stays intact along the call stack. When `@Async` hands a task off to another thread, `ThreadLocal` values from the publishing thread **do not automatically appear** on the worker thread. Without propagation, the listener may start a different trace, lose active trace metadata, or fail to produce expected spans.

## 4. How Does Spring Modulith Create Module-Entry Spans?

Spring Modulith provides observability support to intercept calls entering Spring components belonging to an **application module's API** and create Micrometer Observations/spans for boundary interactions. With an event listener inside the instrumented scope, traces can reveal entry into the `notification` module.

Tags documented by Spring Modulith for *module entry spans*:

| Tag | Purpose |
| --- | --- |
| `module.identifier` | Technical identifier of the module, e.g., `notification`. |
| `module.name` | Display name of the application module. |
| `module.method` | Method executed at the module entry point. |
| `module.invocation-type` | Invocation type, documented as **`event listener`** or **`bean`**. |

Here, `module.invocation-type` classifies the interaction for trace analysis, **not** its processing outcome. Never conclude from an `event listener` tag that an event was redelivered, committed, or succeeded.

### Desired Trace When Context Propagates Properly

An **illustrative** shape:

~~~text
Trace T-123 (same trace ID across linked regions)
├── HTTP POST /orders
│   └── module-entry: ordering / placeOrder(...)
└── module-entry: notification / on(OrderPlaced)
    module.identifier = notification
    module.invocation-type = event listener
~~~

The important point is that **the listener span can be linked back to the event-publishing flow via trace context**. Exact tree placement, parent/child structure, and start/end timing depend on when context was captured, the tracing bridge, open observations, and how the listener is instrumented; an asynchronous listener can start after the HTTP span ends. Thus the diagram above **does not guarantee** every backend renders that exact two-branch tree.

### Trace Splitting When Context Is Not Propagated

~~~text
Trace T-123:
  HTTP POST /orders
    module-entry: ordering / placeOrder(...)

Trace T-987 or span not exported:
  module-entry: notification / on(OrderPlaced)
~~~

If you observe this, you cannot yet conclude the listener never ran. First verify threads and context propagation to the executor, confirm the tracer/exporter work, and verify both branches were sampled.

## 5. Common Confusion: Synchronous Events vs. Asynchronous Listeners

By default, without async configuration, Spring's `ApplicationEventPublisher` dispatches events synchronously to listeners on the current thread. A regular `@EventListener` can run directly inside the publisher's call stack.

With `@ApplicationModuleListener`, execution is designed as **after-commit transactional + async**:

| Criterion | Default `@EventListener` | `@ApplicationModuleListener` |
| --- | --- | --- |
| Execution thread | Usually same thread as publisher. | Can be a different executor thread due to `@Async`. |
| Execution timing | At `publishEvent` time, synchronously. | After the originating transaction commits successfully. |
| Separate transaction | Not created merely by being a listener. | Uses its own transaction with `REQUIRES_NEW`. |
| Impact on HTTP latency | Synchronous listener time can prolong the request. | Typically decouples background work from response wait time. |
| Trace context propagation need | Fewer thread boundaries. | Requires special attention to propagation across executors. |
| No-lost-event guarantee | Not guaranteed across all failures on its own. | Also needs reliability mechanisms such as Event Publication Registry when required. |

If you write `@Async` without enabling async processing, the method may never be dispatched to an executor. If you use `@TransactionalEventListener` and publish the event **outside a transaction**, the listener may not run by default. Check both before blaming tracing.

## 6. Configuring Spring Modulith Observability

### 6.1. Module Observability Dependencies

In a project using a compatible BOM between Spring Boot and Spring Modulith, you can use the Insight Starter to enable both Actuator and observability:

~~~kotlin
dependencies {
    runtimeOnly("org.springframework.modulith:spring-modulith-starter-insight")
}
~~~

If you only need module instrumentation without the `/actuator/modulith` endpoint, Spring Modulith 2.x also provides:

~~~kotlin
dependencies {
    runtimeOnly("org.springframework.modulith:spring-modulith-observability-core")
}
~~~

These examples use Gradle Kotlin DSL and assume dependency versions are managed by a BOM/plugin. **Artifact names and tracer configuration differ between Spring Modulith 1.x and 2.x as well as Spring Boot 3.x and 4.x**; consult documentation for your exact versions.

The Insight Starter provides instrumentation, yet viewing traces requires a compatible **Micrometer Tracing bridge, exporter, and tracing backend**. In Spring Boot 4.x, an example configuration exporting OpenTelemetry/OTLP can use:

~~~kotlin
dependencies {
    runtimeOnly("org.springframework.modulith:spring-modulith-starter-insight")
    implementation("org.springframework.boot:spring-boot-starter-opentelemetry")
}
~~~

With Spring Boot 3.x, common choices are the Micrometer Tracing bridge for OpenTelemetry or Brave with a matching exporter. Never copy starter/tracing properties verbatim from Boot 4.x into a Boot 3.x project.

In a test environment, you can configure:

~~~yaml
management:
  tracing:
    sampling:
      probability: 1.0  # easy to observe all requests in small lab exercises
  endpoints:
    web:
      exposure:
        include: "health,metrics,modulith"
~~~

100% sampling is a **dev/test** setting, typically unsuitable for production due to ingestion and storage costs. Exposing Actuator over HTTP does not create a trace exporter, and `/actuator/modulith` is a **module structure** endpoint, not an endpoint returning traces.

## 7. Propagating Context Across Thread Switches with `ContextPropagatingTaskDecorator`

This is the most critical step when connecting an asynchronous event listener's trace to the originating trace. Spring Framework provides `ContextPropagatingTaskDecorator` to **capture** active context values when a task is scheduled and **restore** them while the task executes on the executor thread.

With `@Async` using an application-defined `ThreadPoolTaskExecutor`, for example:

~~~java
package com.example.shop;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.support.ContextPropagatingTaskDecorator;
import org.springframework.scheduling.annotation.EnableAsync;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration(proxyBeanMethods = false)
@EnableAsync
class AsyncExecutionConfiguration {

    @Bean(name = "taskExecutor")
    ThreadPoolTaskExecutor taskExecutor() {
        var executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(8);
        executor.setQueueCapacity(100);
        executor.setThreadNamePrefix("modulith-event-");
        executor.setTaskDecorator(new ContextPropagatingTaskDecorator());
        return executor;
    }
}
~~~

Points to remember:

1. `@EnableAsync` enables `@Async` processing.
2. `ThreadPoolTaskExecutor` is where the listener is scheduled; the bean name `taskExecutor` makes the app use it as the default executor for `@Async` when no explicit qualifier is specified.
3. `setTaskDecorator(new ContextPropagatingTaskDecorator())` captures and restores context across thread boundaries.
4. `io.micrometer:context-propagation` must be on the classpath (it may already be pulled in transitively by observability/tracing dependencies). If the class is missing, add the dependency and verify the BOM.
5. If the application configures **multiple executors** or `@Async("otherExecutor")`, attach the decorator to the **actual executor used by the listener**, not just any arbitrary executor.

`ContextPropagatingTaskDecorator` transfers context, yet on its own it **creates no new business span**, guarantees no trace export, and does not solve event reliability. To observe queue wait time, add appropriate instrumentation or metrics: a listener's module-entry span typically measures **listener execution duration**, not the full wait time in the queue.

### 7.1. When Using Spring Boot's Auto-Configured Executor

Spring Boot can auto-configure an `AsyncTaskExecutor` and wire `TaskDecorator` beans depending on version and configuration. Spring Boot 3.5 documentation shows declaring the bean:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.support.ContextPropagatingTaskDecorator;

@Configuration(proxyBeanMethods = false)
class TraceContextConfiguration {
    @Bean
    ContextPropagatingTaskDecorator contextPropagatingTaskDecorator() {
        return new ContextPropagatingTaskDecorator();
    }
}
~~~

**This is an alternative to defining your own executor above.** If the application already defines a custom executor, check whether it actually picks up the decorator bean or needs `setTaskDecorator(…)` explicitly. Some newer Spring Boot releases also offer `spring.task.execution.propagate-context` for the auto-configured executor. Do not rely on that property on Spring Boot versions that do not support it.

### 7.2. Why Does the Decorator Work?

~~~mermaid
flowchart LR
    HTTP["HTTP thread: current observation T-123"]
    Capture["TaskDecorator: capture context"]
    Queue["Executor queue"]
    Restore["Worker thread: restore context"]
    Listener["notification.on(OrderPlaced)"]
    Span["Module entry observation / span"]
    HTTP --> Capture --> Queue --> Restore --> Listener --> Span
~~~

When the listener runs, context has already been restored onto the worker thread; instrumentation can use that context to link the span to the existing trace. Prerequisites are a **valid active context at capture time** and enabled observation/tracing components.

## 8. How to Verify Traces Across Application Events

### 8.1. Running a Reproducible Flow

In the dev environment:

1. Start the application with Spring Modulith observability, tracing bridge, and exporter.
2. Configure the `@ApplicationModuleListener`, enable `@EnableAsync`, and use an executor with context propagation.
3. Send an order-creation request, ensuring `OrderService` runs inside a transaction and commits.
4. Read logs to verify both publisher and listener ran; log `orderId` as a business correlation key.
5. Open the tracing backend, find the corresponding HTTP trace, and inspect the `ordering` and `notification` module-entry spans if instrumented.
6. Compare trace IDs, start/end timestamps, and span types; if the listener span is missing, investigate per section 10.

Illustrative request example:

~~~bash
curl -X POST http://localhost:8080/orders \
  -H "Content-Type: application/json" \
  -d '{"sku":"BOOK-1","quantity":1}'
~~~

Real application URLs, payloads, and controllers will differ. If the tracing backend or exporter is unconfigured, a successful `curl` does not prove traces were collected.

### 8.2. Log Correlation to Check When Spans Are Missing

When Micrometer `Tracer` is on the classpath, you can log `traceId` and `orderId` at the handler site:

~~~java
import io.micrometer.tracing.Span;
import io.micrometer.tracing.Tracer;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

// Place this inside the listener where Tracer is injected.
private static final Logger log =
    LoggerFactory.getLogger(OrderNotificationListener.class);

private final Tracer tracer;

private void logTrace(OrderPlaced event) {
    Span span = tracer.currentSpan();
    String traceId = span == null ? "none" : span.context().traceId();
    log.info("stage=notification orderId={} traceId={}",
        event.orderId(), traceId);
}
~~~

This is an **illustrative snippet**, not a complete class: add constructor injection for `Tracer` and call `logTrace(event)` inside the listener to try it. `Tracer` only exists when the project has matching tracing infrastructure; the Insight Starter alone is not enough.

When comparing two log lines, ask:

- Is `orderId` the same? That links steps at the business level.
- Is `traceId` the same? That links spans via tracing context.
- Is the thread name different? That confirms the listener actually ran asynchronously.
- Are there errors in the listener or exporter? Logging a trace ID does not guarantee the span was stored by the backend.

**Never use `orderId` values or personal info as low-cardinality metric tags**: unbounded values put heavy pressure on metrics systems. Keep correlation IDs in logs/traces in compliance with the application's data protection policies.

### 8.3. Reading Traces Properly

**Illustrative** timeline description, not a real captured trace:

~~~text
Time →
HTTP request       [-----------]
  ordering entry     [-------]
  commit                       |
async task queue               ........
notification entry                  [--------]

[---] = instrumented span, "........" = wait time that may lack a span.
~~~

Because the listener runs in a separate task, `notification` can start **after** the `ordering` span has finished. Whether timestamps overlap does not by itself determine whether spans share a trace ID. And a span carrying `module.invocation-type=event listener` only confirms that the corresponding code region was recorded, not that the event was processed strictly once.

## 9. What Do Metrics, Module Graph, and Event Publication Registry Add?

Traces help investigate a single execution, yet thoroughly verifying a system requires combining sources:

| Source | Answers the question | What it cannot prove |
| --- | --- | --- |
| `/actuator/modulith` / module graph | Which modules are recognized and which dependencies exist? | Whether a specific event executed. |
| `module.events.published` | How many instrumented domain event publications occurred? | Whether listeners succeeded. |
| Module-entry spans | Which module entry points were recorded, how long they took, and how traces linked? | Exactly-once event delivery or global transaction state. |
| Logs with correlation keys | Connect business context and errors across steps. | Automatically replacing event recovery mechanisms. |
| Event Publication Registry | Tracks publications for transactional listeners and helps process incomplete events. | Automatically guaranteeing retry spans stay in the initial request's trace. |
| `ApplicationModules.verify()` | Checks supported static boundary/dependency rules. | Listener latency at runtime. |

### 9.1. Event Publication Registry Is Not Tracing

Spring Modulith provides the **Event Publication Registry** to record event publications to transactional event listeners and mark completion when a listener finishes. Depending on version and configuration, incomplete or failed publications can be replayed via recovery mechanisms.

Suppose an email-sending listener fails; retrying the event a few minutes later may run inside **a brand-new execution**, long after the original HTTP request ended. In that case, do not assume the retry span must be a direct child of the old HTTP span. Use a **business correlation ID** or properly protected metadata to connect original history with retry attempts, while reading publication states separately.

**Trace continuity** and **reliability** are two separate concerns: context propagation connects spans across related steps; the registry tracks and recovers event delivery to listeners. A system can get one right while still missing the other.

### 9.2. When Events Leave the Process

`ApplicationEventPublisher` and `@ApplicationModuleListener` in this example are **in-process Spring Boot** event mechanisms. If an event crosses Kafka, RabbitMQ, or another service, you need **trace context inject/extract via message headers** following standards supported by your tracing stack (such as W3C Trace Context) plus producer/consumer instrumentation. `ContextPropagatingTaskDecorator` only addresses **in-process task/thread** boundaries; it does not carry context across brokers or networks.

## 10. Troubleshooting by Observed Symptoms

| Symptom | Possible causes | Checks and fixes |
| --- | --- | --- |
| Event counter rises but listener never runs | Transaction rolled back; published outside transaction; listener unregistered; bean not scanned. | Check `@TransactionalEventListener`, transaction boundaries, component scan, exceptions, and async config. |
| Listener runs on HTTP thread | `@EnableAsync` not enabled; async proxy bypassed; misconfiguration. | Check `@EnableAsync`, `@ApplicationModuleListener`, bean proxies, and thread names. |
| Listener runs with `traceId=none` | No tracing bridge/context; executor lacks propagation; no active span. | Check tracer, `TaskDecorator` on the actual executor, capture timing, and logging. |
| Publisher and listener have different trace IDs | Context lost across thread switch; listener started a new trace; delayed replay. | Check context propagation, executor, or whether the source was a separate retry. |
| Same trace ID yet listener span missing | Listener outside instrumentation scope; observation filtered or span not exported. | Check observability dependencies, module boundaries, sampling, exporter, and backend. |
| Listener span present without HTTP span | Different HTTP server instrumentation or sampling, incomplete trace query, or event published outside an HTTP request. | Check event origin, trace ID, and HTTP tracing configuration. |
| Slow listener yet no queue time visible | Module-entry spans typically only measure listener execution time. | Add queue depth/wait-time metrics or dedicated observations if wait time matters. |
| Listener invoked again producing duplicate business spans | Event retry/republication, at-least-once delivery, or duplicate publishing logic. | Check Event Publication Registry, attempts, idempotency keys, and business records. |
| No traces visible in Zipkin/Tempo | Missing exporter, wrong URL, collector error, dropped by sampling, or backend unreached. | Check tracing dependencies, exporter endpoint, exporter logs, and sampling config. |

### Priority Verification Workflow

When a `notification` span is missing, do not tweak tracing settings blindly right away. Verify sequentially: **the listener actually ran**, **which thread it ran on**, **an active trace context existed when the task was scheduled**, **the decorator is attached to the actual executor**, **module instrumentation created an observation**, and only then check **sampling and exporter**. This prevents confusing business, async, and observability bugs.

## 11. Limitations and Design Principles

1. **Spans are evidence of instrumented regions.** Missing spans do not mean zero execution; they can stem from sampling, config, proxies, or thread boundaries.
2. **A trace can contain asynchronous work after the HTTP response.** Do not use request end time to rule out after-commit processing.
3. **Only use 100% sampling for small verification checks.** In production, choose probability based on traffic, cost, retention policy, and incident analysis needs.
4. **Do not confuse queue latency with listener duration.** To measure from publish to listener start, record enqueue/dequeue timestamps intentionally.
5. **Context propagation has overhead.** `ContextPropagatingTaskDecorator` helps across thread boundaries yet adds overhead, especially for tiny high-frequency tasks; benchmark sensitive workloads.
6. **Avoid high-cardinality tags and sensitive data.** Never put email addresses, customer info, or order IDs into unbounded metric tags.
7. **Make listeners idempotent under retries.** Tracing helps investigate behavior, not prevent duplicate emails or double charges.
8. **Verify module boundaries in source code.** Use `ApplicationModules.verify()` and `Documenter` alongside the Actuator graph, metrics, and traces to validate architecture.

## 12. Practice Exercises

**Exercise 1 — Spot the difference:** Create two listeners handling the same event, one synchronous `@EventListener` and one `@ApplicationModuleListener`. Log thread names and execution timestamps. Explain why results differ when the transaction commits.

**Exercise 2 — Reproduce lost context:** In a test environment, configure an async executor without `ContextPropagatingTaskDecorator` and observe traces/logs when publishing `OrderPlaced`. Then enable the decorator on that exact executor and compare trace IDs. Note the tracing bridge and sampling used.

**Exercise 3 — Read the span:** In your tracing backend, find the span with `module.identifier=notification` and `module.invocation-type=event listener` (if instrumented). Compare span duration with email-sending time; explain the limits of the data.

**Exercise 4 — Transaction rollback:** Force the order transaction to roll back after publishing the event. Check whether the `@ApplicationModuleListener` gets called and explain using the `AFTER_COMMIT` phase. Perform only in a test environment.

**Exercise 5 — Retry:** Simulate a failing listener in an environment with the Event Publication Registry. Track publication state and exercise configured resubmission. Explain why the retry's trace can differ from the original trace while business correlation keys must persist.

### Self-Check Questions

**Question 1.** Which annotations does `@ApplicationModuleListener` replace in common configurations?

**Answer:** It is a shorthand for `@Async`, `@TransactionalEventListener`, and `@Transactional(propagation = REQUIRES_NEW)`.

**Question 2.** Why can a listener run successfully yet show up in a different trace?

**Answer:** Because `ThreadLocal`-based context does not automatically transfer across executor threads; without propagation, the listener can start a new trace or omit expected spans.

**Question 3.** Does `ContextPropagatingTaskDecorator` guarantee events will not be lost?

**Answer:** No. It propagates observation/trace context across thread switches; Event Publication Registry and retry/idempotency mechanisms solve the separate reliability problem.

**Question 4.** Can we conclude the listener succeeded if `module.events.published` increases?

**Answer:** No. The counter reflects recorded publications; listener outcome signals or publication status are needed to conclude processing succeeded.

**Question 5.** If a listener is resubmitted after an application restart, must it share the original HTTP request's trace ID?

**Answer:** No. It is a new execution; use a business correlation key to connect attempts rather than relying entirely on the original parent span.

## 13. References

- [Spring Modulith – Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html): `ApplicationEventPublisher`, `@ApplicationModuleListener`, transaction phases, and Event Publication Registry.
- [Spring Modulith – Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): `spring-modulith-starter-insight`, module-entry spans, event metrics, and span labels.
- [Spring Boot – Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html): Micrometer Observation and context propagation across async executors.
- [Spring Boot 3.5 – Observability](https://docs.spring.io/spring-boot/3.5/reference/actuator/observability.html): `ContextPropagatingTaskDecorator` guidance for Boot 3.x.
- [Spring Boot – Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html): tracing bridges, sampling, exporters, and trace context.
- [Spring Framework – Observability Support](https://docs.spring.io/spring-framework/reference/integration/observability.html): instrumentation scope, event handling, and context propagation.
- [Spring Framework – ContextPropagatingTaskDecorator](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/core/task/support/ContextPropagatingTaskDecorator.html): how the decorator wraps tasks and execution cost.

**Takeaway:** to trace an asynchronous application event in Spring Modulith, verify **all three links**: the event was published and the listener executed in the right phase; request context was propagated across the executor thread; instrumentation/tracer/exporter created and stored the span. Module graphs, event metrics, traces, and the Event Publication Registry offer distinct pieces of evidence that must be cross-checked rather than treating one signal as proof for the entire system.
