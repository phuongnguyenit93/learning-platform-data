# The Three Pillars: Logging, Metrics, and Tracing

In a Spring Boot application structured with **Spring Modulith**, application modules such as `orders`, `inventory`, and `notifications` run inside a single process while maintaining distinct functional boundaries. When an error occurs, knowing that HTTP returned `500` is not enough: you need to know **what happened, how widespread it is, and which modules the execution flow traversed**. The three pillars of observability—**logging, metrics, and tracing**—answer those three groups of questions.

Lesson objectives:

- Distinguish the value, data units, and limitations of logging, metrics, and tracing.
- Relate each pillar to application modules, domain events, and Actuator tooling in Spring Modulith.
- Understand how `traceId`/`spanId` link logs to traces, how metrics use tags, and how asynchronous execution affects context propagation.
- Design a workflow to investigate a cross-module failure using all three signals.

## 1. Why Are All Three Pillars Needed?

Consider an order-placement flow:

1. A client calls `POST /orders`.
2. The `orders` module saves the order and publishes the `OrderPlaced` domain event.
3. The `inventory` module receives the event and reserves stock.
4. The `notifications` module receives the event and sends a notification.

When notification delivery suddenly slows down, each pillar provides a distinct lens:

| Pillar | Typical Data | Suited Questions | Key Caveats |
| --- | --- | --- | --- |
| **Logging** | Timestamped event records with severity level and context | "Which order failed? What was the exception? Did the listener run?" | Searching logs is hard without structured formatting and correlation IDs; overly verbose logs increase cost and risk leaking data. |
| **Metrics** | Aggregated numerical values over time: counters, gauges, timers/histograms | "When did errors spike? Which module's P95 rose? How is event publication rate trending?" | Metrics do not tell the exact full story of a single request; high-cardinality tags cause series explosion. |
| **Tracing** | Related spans in a trace representing a chain of operations and durations | "Which module boundaries did the request cross? Which step accounted for most latency?" | Traces may be sampled and can split when context is lost across threads, queues, or other processes. |

The three signals reinforce one another: **metrics** detect anomalies system-wide; **tracing** isolates the path and slow segment; **logging** explains the events and business context within that segment.

```mermaid
flowchart LR
    A["HTTP POST /orders"] --> B["orders"]
    B -->|"OrderPlaced"| C["inventory listener"]
    B -->|"OrderPlaced"| D["notifications listener"]
    B -.-> L["Logs: business events, errors, traceId"]
    C -.-> L
    D -.-> L
    B -.-> M["Metrics: counts, latency, error rate"]
    C -.-> M
    D -.-> M
    B -.-> T["Traces: spans at module boundaries"]
    C -.-> T
    D -.-> T
```

This diagram illustrates **signal sources**, not that all three data types appear automatically just by splitting packages into modules. Logging needs sensible log statements; metrics need instrumentation and a registry; tracing needs a tracer/exporter and proper context. Spring Modulith adds visibility into **module boundaries** and **published events** on top of Spring Boot/Micrometer's observability foundation.

## 2. Logging: What Happened?

### 2.1. What Makes a Useful Log Entry

An investigation-friendly log entry should answer: **when**, **what severity**, **which component**, **what operation**, **what outcome**, and **which request it belongs to**. In a multi-module application, include the module name or a logger/package clear enough to identify the module. When tracing is enabled, include `traceId` and `spanId` to locate logs belonging to the same trace.

| Log Level | Typical Usage |
| --- | --- |
| `ERROR` | Processing failed and requires intervention or investigation; accompanied by a contextual exception. |
| `WARN` | Abnormal condition where the system can continue, such as a retry or invalid input data. |
| `INFO` | Notable business milestones, such as order accepted or event published. |
| `DEBUG`/`TRACE` | Diagnostic details, usually enabled selectively under control. |

Java example (condensed to focus on logging and events):

```java
import java.util.UUID;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

record OrderPlaced(UUID orderId) {}

@Service
class PlaceOrderService {
    private static final Logger log = LoggerFactory.getLogger(PlaceOrderService.class);
    private final ApplicationEventPublisher events;

    PlaceOrderService(ApplicationEventPublisher events) {
        this.events = events;
    }

    void place(UUID orderId) {
        // Assume validation and order persistence succeeded.
        log.info("order.accepted orderId={}", orderId);
        events.publishEvent(new OrderPlaced(orderId));
        log.info("order.event.published type=OrderPlaced orderId={}", orderId);
    }
}
```

The message "event published" only confirms the publisher executed the publish call. It **does not prove** that asynchronous listeners finished reserving stock or sending email. Knowing processing outcomes requires logs/metrics/tracing on the consumer side and, when reliability guarantees are required, a dedicated event-completion tracking mechanism.

### 2.2. Correlation IDs Linking Logs to Traces

With **Micrometer Tracing**, Spring Boot can populate `traceId` and `spanId` into MDC (Mapped Diagnostic Context) and display correlation IDs in logs. An illustrative example:

```text
2026-11-27 09:12:08 INFO [7fa3...c912-2b4e...08a1] orders.PlaceOrderService - order.accepted orderId=...
2026-11-27 09:12:08 INFO [7fa3...c912-c961...a325] inventory.ReservationHandler - stock.reserved orderId=...
```

Sharing the same `traceId` lets you gather logs across related spans; `spanId` identifies the specific operation writing the log. These two values are **different** from business IDs: `orderId` is a domain identifier, whereas `traceId` identifies an observed execution journey. The trace snippets in the example are illustrative; do not assume every asynchronous listener retains the same `traceId` by default.

To keep logs searchable and aggregatable:

- Use SLF4J `{}` placeholders and avoid string concatenation or printing whole objects that may contain secrets.
- Record stable, meaningful keys such as `eventType`, `module`, and `outcome`; configure JSON logging if your log collector supports it.
- Log exceptions **deliberately** at the handling boundary; avoid printing the same stack trace repeatedly across multiple layers.
- Avoid logging passwords, tokens, payment details, and unnecessary personal data. Correlation IDs link records together, so copying entire payloads into logs is unnecessary.

## 3. Metrics: How Frequently Is It Happening?

Metrics provide compact, easily aggregated data suitable for alerting. Three common types are:

- **Counter:** increments with each occurrence, such as published events or failed requests. To assess speed or intensity, compute a **rate** over a time window rather than looking only at cumulative totals.
- **Gauge:** a snapshot of a current value, such as queued tasks or active connections.
- **Timer/Histogram:** measures durations; computes throughput, averages, and percentiles like P95/P99 when supported by the backend and configuration.

### 3.1. Spring Modulith Observing Domain Events

When observability support matching your Spring Modulith version is enabled, the framework provides metrics for **published domain events**. According to Spring Modulith 2.x documentation:

| Metric (Micrometer name) | Meaning |
| --- | --- |
| `module.events.published` | Aggregate counter of domain event publications, with tags such as `module.identifier`, `module.name`, and `module.event.type`. |
| `module.events.published.$moduleIdentifier.$simpleEventTypeName` | Counter for a specific event type of a specific module, customizable with additional tags via the appropriate API. |

This reflects **event publication rate**, not how many listeners succeeded, how many events were consumed once, or how much work finished. For instance, if the `OrderPlaced` counter grows normally while successful notifications drop, check listeners, retries, and event processing state.

Metric names exported to Prometheus are usually normalized differently from Micrometer names (for example, dots become underscores and counters gain appropriate suffixes). When building dashboards, inspect the actual series names emitted by the exporter.

### 3.2. Cardinality: Choosing the Right Tags

A metric like `orders.validation` with a `result=accepted|rejected` tag is sound because the value set is small and bounded. Attaching `orderId`, `userId`, or raw URLs with per-request IDs to a metric is dangerous: each tag combination can create a new time series, consuming memory and increasing monitoring costs.

Guidelines:

| Good as a Metric Tag (low cardinality) | Better Kept in Controlled Logs/Traces (high cardinality) |
| --- | --- |
| `module=orders`, `event=OrderPlaced`, `result=success|failure` | `orderId`, `requestId`, paths containing dynamic IDs |
| `region=ap-southeast-1`, `operation=reserve` | Email, payload contents, tokens (sensitive data should not be logged) |

In **Micrometer Observation**, `lowCardinalityKeyValue(...)` can be used for both metrics and traces; `highCardinalityKeyValue(...)` is reserved for traces. Even though traces tolerate high-cardinality values, still evaluate privacy and payload size.

### 3.3. Measuring a Custom Business Operation

You can use `ObservationRegistry` to create an observation for a critical block not already instrumented:

```java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;

class StockValidator {
    private final ObservationRegistry registry;

    StockValidator(ObservationRegistry registry) {
        this.registry = registry;
    }

    void validateStock(Runnable validation) {
        Observation.createNotStarted("inventory.stock.validation", registry)
            .lowCardinalityKeyValue("module", "inventory")
            .observe(validation);
    }
}
```

With suitable observation handlers configured, this emits both a duration metric and a corresponding span. Measure **meaningful operations**: avoid wrapping a method already observed by the framework, which can produce duplicate spans/metrics and clutter dashboards.

## 4. Tracing: Where Did a Request Go and How Long Did It Take?

A **trace** describes an execution journey; each **span** is an operation with a start time, end time, status, and attributes. Spans typically form a parent/child hierarchy; for asynchronous work, relationships may be represented as a continuing trace, a span link, or a separate trace depending on infrastructure and context propagation.

- **`traceId`:** identifies the entire linked journey.
- **`spanId`:** identifies a single operation within the journey.
- **Span attributes/tags:** describe the operation, such as module name or invocation type.
- **Sampling:** retains only a fraction of traces to control cost; not finding a trace does not prove the operation never executed.

### 4.1. Spans at Application Module Boundaries

Spring Modulith can instrument calls to **Spring components in an application module's API**, creating spans that reflect cross-module interactions. With corresponding observability support, a module-entry span may include:

| Span Attribute | What It Helps Read |
| --- | --- |
| `module.identifier` | Which module was called. |
| `module.name` | Display name of the module. |
| `module.invocation-type` | Bean call or event listener. |
| `module.method` | Boundary method executed. |

An illustrative flow in a tool like Zipkin, Grafana Tempo, or Jaeger:

```text
Trace: HTTP POST /orders
  ├─ HTTP server span
  └─ orders: place(UUID)
       └─ inventory: reserve(OrderPlaced)  [if trace context is linked]
```

Not every internal method in `orders.internal` gets its own span automatically. Boundary instrumentation only surfaces **observed runtime interactions**; it does not replace the full source-code dependency graph.

In asynchronous event handling, a listener may run after the HTTP request has finished. Therefore, do not assume listener spans always sit neatly under the HTTP span as shown above; verify actual context propagation and trace-linking behavior for your configuration.

### 4.2. Context Propagation Across Thread Switches

Tracing information and MDC are normally bound to the active context on the **current thread**. An `@Async` method, custom executor, or asynchronous listener may execute on a different thread. Without context transfer, typical symptoms are:

1. Publisher logs contain `traceId`, while listener logs lack it or show a different traceId.
2. In the tracing backend, the journey splits into disconnected segments.
3. You cannot reliably trace from the HTTP request to the event-processing duration.

In Spring Framework/Spring Boot with Micrometer Context Propagation, you can configure `ContextPropagatingTaskDecorator` on application-managed executors:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.support.ContextPropagatingTaskDecorator;

@Configuration(proxyBeanMethods = false)
class ObservabilityContextConfiguration {
    @Bean
    ContextPropagatingTaskDecorator contextPropagatingTaskDecorator() {
        return new ContextPropagatingTaskDecorator();
    }
}
```

In Spring Boot versions that support the `spring.task.execution.propagate-context` property, you can enable context propagation for the auto-configured `AsyncTaskExecutor` per that version's documentation. For custom-built executors, ensure the decorator is **actually attached to the executor running the listener**. For Reactor, context propagation differs from standard executors and provides `spring.reactor.context-propagation=auto` in supported versions.

Note: propagating `ThreadLocal` across threads **within the same application** does not automatically propagate traces across a message broker or to another service. Over HTTP, use client builders instrumented by Spring Boot; over message brokers, configure the trace context inject/extract mechanism of your messaging library. Never fake trace continuity by manually editing `traceId` strings in logs.

## 5. Connecting Spring Boot Actuator, Spring Modulith, and Monitoring Systems

### 5.1. Configuration Layers with Distinct Roles

| Component | Role |
| --- | --- |
| Spring Boot Actuator | Provides operational endpoints like `/actuator/health`, `/actuator/metrics`, and observability integration. |
| Micrometer Metrics/Observation | Captures measurements and observations and forwards them to registries/handlers. |
| Micrometer Tracing + tracer/exporter | Creates, propagates, and exports traces to a tracing backend. |
| Spring Modulith Actuator | Exposes application module structure at `/actuator/modulith`. |
| Spring Modulith Observability | Adds module-interaction spans and domain event publication metrics. |
| Prometheus/Grafana/Zipkin/Tempo… | Collects, stores, queries, or visualizes operational signals. |

If you are using Spring Modulith 2.x, a common starting point is the `spring-modulith-starter-insight` dependency, which combines Modulith's Actuator and observability support. In Gradle, the project should manage compatible Spring Boot / Spring Modulith versions via plugin or BOM:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-actuator'
    runtimeOnly 'org.springframework.modulith:spring-modulith-starter-insight'
    runtimeOnly 'io.micrometer:micrometer-registry-prometheus'
    // Add the tracer/exporter matching your Spring Boot version.
}
```

This example omits a tracer exporter: **to view traces in a backend, you still must add and configure a tracing system**. For Spring Boot 4.x, the documentation guides you toward OpenTelemetry/OTLP or Zipkin starters; dependency combinations and property names may differ in Spring Boot 3.x. Always consult documentation for your exact project version instead of copying configuration verbatim across major versions.

In a development environment, you can expose the needed Actuator endpoints:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,metrics,prometheus,modulith
  tracing:
    sampling:
      probability: 1.0  # Only for full visibility during hands-on labs
```

`/actuator/prometheus` only works when a Prometheus registry and corresponding endpoint are present; `/actuator/modulith` requires Modulith Actuator support. Listing an ID under `include` does not conjure an endpoint that is not on the classpath. In real environments, expose only needed endpoints and protect access; 100% sampling is usually unsuitable for high traffic.

### 5.2. Reading the Module Graph Alongside Telemetry

The `/actuator/modulith` endpoint describes the **module structure and dependencies** detected by Spring Modulith while the application is running, for example:

```json
{
  "orders": {
    "basePackage": "com.example.shop.orders",
    "displayName": "Orders",
    "dependencies": []
  },
  "inventory": {
    "basePackage": "com.example.shop.inventory",
    "displayName": "Inventory",
    "dependencies": [
      {
        "target": "orders",
        "types": ["EVENT_LISTENER"]
      }
    ]
  }
}
```

This is **hypothetical sample data**, not the scan output of a specific live application. The graph answers "which module structurally depends on which"; traces answer "in this recorded execution, where did the operation go"; event metrics answer "how many events were published"; logs answer "which exact action succeeded or failed." Only by combining all of these sources can you verify modular architecture in operations.

## 6. An Incident Investigation Workflow Using All Three Pillars

**Scenario:** Since 09:00, customers report that order confirmation emails arrive late. HTTP `POST /orders` still returns `201`.

| Step | Signal / Action | Reasonable Interpretation |
| --- | --- | --- |
| 1. Narrow scope | Dashboard shows P95 for the notification flow rising while order success rate remains steady. | The issue likely occurs after order acceptance; root cause is not yet proven. |
| 2. Check events | `module.events.published` for `OrderPlaced` continues rising steadily. | The publisher is still emitting events; this metric **does not confirm** listener completion. |
| 3. Follow traces | Sampled traces show the `notifications` segment taking longer or missing. | If a slow span is present: isolate inside the listener; if missing: check sampling, instrumentation, and context propagation first. |
| 4. Read related logs | Search by `traceId`, then by `orderId` in authorized business logs. | Can distinguish timeouts, retries, email service connection errors, or simply split traces. |
| 5. Cross-check boundaries | Inspect `/actuator/modulith` and docs/module graph to identify actual dependencies. | Verify whether interactions match module design or reveal unintended coupling. |

An evidence-backed conclusion looks like: "Between 09:00 and 09:15, the email-sending duration metric spiked; sampled request traces show the `notifications` listener waiting on the email service; logs sharing the correlation ID record timeouts followed by retries." Do not conclude "Spring Modulith dropped events" merely because a listener log is absent.

## 7. Self-Verification on a Sample Application

Walk through these steps in order:

1. **Identify structure:** use `/actuator/modulith` (when configured) to inspect module names and dependencies via beans/event listeners; compare against the team's designed API boundaries.
2. **Publish an event:** call the order endpoint, verify the publisher log, and then cross-check the listener log. Distinguish "published" from "finished processing."
3. **Inspect metrics:** query `/actuator/metrics` or `/actuator/metrics/module.events.published` once registered; repeat the request and watch the counter change. If using Prometheus, check the actual series name on `/actuator/prometheus`.
4. **Inspect traces:** enable an exporter and tracing backend for your version; query the request's trace and look for module-boundary spans along with `module.identifier` and `module.invocation-type` if recorded.
5. **Test thread switching:** run the listener asynchronously and compare correlation IDs before and after; configure context propagation on the right executor and re-run. Verify the change directly in logs and the tracing UI.
6. **Check data hygiene:** verify `orderId` is not attached as a metric tag; secure Actuator endpoints and reduce sampling and log verbosity when moving from a demo to a loaded environment.

### Common Observability Failure Modes

| Symptom | First Things to Check |
| --- | --- |
| `/actuator/modulith` returns `404` | Is Modulith Actuator/Insight present; is the endpoint exposed; are application modules detected? |
| `module.events.published` is missing | Is Modulith observability enabled; are domain events published via an instrumented mechanism; is the metric registered/exported? |
| Logs exist without `traceId` | Are a tracer and suitable sampling configured; does the log pattern include correlation IDs; is context propagated across new threads? |
| HTTP trace exists without module spans | Is Modulith observability enabled; does the call actually pass through a module API component; was the trace sampled or split by async context? |
| Time-series count spikes sharply | Check metric tags for dynamic IDs, raw URIs, user details, or unbounded values. |

## 8. Key Takeaways

- **Logging** helps explain individual events and failures, especially when enriched with correlation IDs.
- **Metrics** reveal trends, magnitude, and anomalies; the **event published** metric only measures publication time.
- **Tracing** reveals the path and duration of instrumented and recorded operations; continuity across async execution depends on context propagation.
- **Spring Modulith** adds architectural meaning to signals: the module graph/Actuator shows boundaries and dependencies; module-entry spans and event metrics reflect part of runtime interactions.
- **Micrometer Observation** bridges metrics and tracing in Spring Boot; tag design, sampling, and data protection determine observability quality.

## References

- [Spring Modulith — Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): application module Actuator, observability spans, event metrics.
- [Spring Boot — Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html): the three pillars, `ObservationRegistry`, cardinality, and context propagation.
- [Spring Boot — Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html): tracer/exporter, sampling, correlation IDs, and propagation.
- [Spring Modulith — Fundamentals](https://docs.spring.io/spring-modulith/reference/fundamentals.html): APIs, module internals, and dependencies between application modules.

> **Version note:** APIs, artifacts, and configuration properties can change across Spring Boot and Spring Modulith lines. When implementing, prioritize the documentation for the exact version your project uses.
