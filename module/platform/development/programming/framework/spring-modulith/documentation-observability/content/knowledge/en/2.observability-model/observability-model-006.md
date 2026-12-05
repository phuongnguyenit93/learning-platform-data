# Aggregated Metrics and Detailed Traces

In a Spring Boot application structured with **Spring Modulith**, knowing that the system contains `order`, `payment`, and `inventory` modules is not enough to understand how they actually interact at runtime. When users report "checkout is slow," we must answer two distinct questions:

1. **Is the overall system behaving abnormally?** Over the past 5 minutes, did `OrderPlaced` events spike, did processing durations cross thresholds, or did error rates increase?
2. **Where exactly did a slow transaction go?** Which HTTP request called `order`, then touched `payment`, and how long did `inventory` processing take?

**Metrics** answer the first question with time-series aggregates. **Traces** answer the second question with a causally linked span tree of a single execution. Combining both signals verifies the operational behavior of application modules; module diagrams and dependency rules are still verified separately via architectural analysis.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish metrics, time series, traces, spans, trace IDs, and sampling in the context of application modules.
- Recognize the two signal groups Spring Modulith provides: **published-event counters** and **module API entry spans**.
- Enable Actuator, Prometheus, and a tracing backend to observe processing flows.
- Read metrics first to narrow down scope, then inspect a trace to pinpoint slow or failing execution segments.
- Separate the limits of event-publication metrics from event-listener outcomes; recognize tracing context breaks across async flows.

## 2. Two Resolutions of the Same Activity

| Aspect | Aggregated metrics | Detailed traces |
| --- | --- | --- |
| Observation unit | Time series of values, e.g., events/sec or p95 latency | One trace consisting of multiple spans for a single execution |
| Typical questions | "Which module emits the most events?", "Did errors rise after deploy?" | "Which module slowed down this request?", "Which call is the parent of the failing span?" |
| Data granularity | Aggregated across many executions; groupable by tags | Describes order, timing, parent–child links, attributes, and status of each span |
| Cost | Typically suited for continuous monitoring if tag cardinality stays bounded | Can be storage-heavy; sampling is usually applied |
| What cannot be inferred directly | Cannot tell the exact path a single transaction took | One isolated trace does not represent system-wide latency distributions or error rates |

Illustrative example: metrics show `OrderPlaced` publication rate jumping from 15 to 90 events/sec. That alone does not prove the system is slow. If HTTP p95 latency increases at the same time, open a trace of a slow request to see whether time was spent in `payment`, an external call, or an `inventory` listener.

```mermaid
flowchart LR
    A["Order request"] --> B["order"]
    B --> C["payment"]
    B --> D["Publish OrderPlaced"]
    D --> E["inventory listener"]
    B -.-> M["Metrics: rate and trend"]
    D -.-> M
    A -.-> T["Trace: span tree of one request"]
    C -.-> T
    E -.-> T
```

**Key point:** event metrics provided by Spring Modulith count **event publications**. Never automatically interpret that value as completed orders, finished listeners, or durably persisted events. To measure processing outcomes, also observe listeners, the Event Publication Registry (if configured), or custom business metrics.

## 3. Default Signals from Spring Modulith

### 3.1. Event Publication Counters

Within its observability support, Spring Modulith records published domain events via these meters:

| Micrometer meter name | Meaning |
| --- | --- |
| `module.events.published` | Aggregated counter of event publications; sliceable by module and event-type tags |
| `module.events.published.$moduleIdentifier.$simpleEventTypeName` | Dedicated counter for each module and event type combination; customizable with extra tags |

**Low-cardinality keys** documented by Spring Modulith:

- For `module.events.published`: `module.event.type`, `module.identifier`, `module.name`.
- For per-event meters: `module.identifier`, `module.name`.

*Low cardinality* means tag values come from a bounded set, such as module names or event type names. Avoid putting `orderId`, emails, UUIDs, payload contents, or random request IDs into metric tags: each new value creates a new time series, bloating your monitoring backend. High-cardinality details belong in traces/logs only when necessary and after security review.

**Reading counters properly:** a counter increments per published event, yet its cumulative value resets to 0 on application restarts. On dashboards, query `rate()` or `increase()` over a time window rather than comparing raw counter values far apart.

### 3.2. Spans for Module Calls

When Spring Modulith observability is enabled, calls through **Spring components belonging to an application module's public API** are instrumented, producing Micrometer spans that enter traces. Module entry spans can carry these attributes:

| Span attribute | Contents |
| --- | --- |
| `module.identifier` | Technical identifier of the module |
| `module.name` | Module name |
| `module.invocation-type` | Invocation kind, e.g., `bean` or `event listener` |
| `module.method` | Executed method |

This is **not** a tool that auto-instruments every Java method, internal call, SQL query, or business step. How detailed a trace becomes depends on Spring instrumentation, HTTP clients, data-access libraries, and custom spans you add.

A **trace** has one `traceId`; each **span** has a `spanId`, start time, duration, and usually a `parentSpanId`. Parent–child links represent an operation chain; with async processing, that chain stays continuous only if tracing context propagates properly.

## 4. Practical Example: Observing an Order Flow

Suppose an application has three application modules:

- `order` accepts requests and publishes `OrderPlaced`.
- `payment` exposes payment APIs for `order`.
- `inventory` subscribes to `OrderPlaced` via an event listener.

Abbreviated event type in the `order` module's API:

```java
// com.example.shop.order.OrderPlaced
package com.example.shop.order;

import java.util.UUID;

public record OrderPlaced(UUID orderId) {}
```

The `order` module publishes the event after completing the portion aligned with the application's transaction rules:

```java
// com.example.shop.order.OrderService
package com.example.shop.order;

import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
public class OrderService {

    private final ApplicationEventPublisher events;

    public OrderService(ApplicationEventPublisher events) {
        this.events = events;
    }

    public void placeOrder(UUID orderId) {
        // Minimal example: validation, persistence, and transactions omitted.
        events.publishEvent(new OrderPlaced(orderId));
    }
}
```

The listener in `inventory` can use `@ApplicationModuleListener` (Spring Modulith's transactional/asynchronous event listener model):

```java
// com.example.shop.inventory.InventoryOnOrderPlaced
package com.example.shop.inventory;

import com.example.shop.order.OrderPlaced;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class InventoryOnOrderPlaced {

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        // Invoke stock reservation logic for event.orderId().
    }
}
```

With instrumentation enabled and a tracing backend running, an illustrative trace for a synchronous request might show:

```text
HTTP POST /orders                 420 ms
└─ module order: placeOrder        405 ms
   ├─ module payment: authorize    280 ms
   └─ publish OrderPlaced           10 ms
```

If `inventory` handles the event **asynchronously**, the listener span may appear later under a different context or even in a separate trace if context is not propagated. Do not sketch a guaranteed parent–child link across thread boundaries as a built-in certainty of Spring Modulith. In such cases, inspect listener traces, the Event Publication Registry, and correlated logs.

### Combining Both Signals for Investigation

1. **Detect:** dashboards plot `module.events.published` rates by `module.identifier` and `module.event.type`, combined with Spring Boot HTTP latency/error metrics and custom business timers.
2. **Isolate:** identify which event type or operation spiked and the anomalous time window. Publish counters alone do not show processing times or listener errors.
3. **Drill down:** locate traces of corresponding slow or failing requests; inspect `module.method`, `module.invocation-type`, span durations, parent–child links, and errors.
4. **Reconcile:** if listeners fail while publish counters continue rising, that is completely possible: "published" is not "processed." Check publication state and handler outcome metrics.
5. **Verify the fix:** monitor p95/p99 and error rates over a sufficiently long window and inspect multiple traces after the change; a single fast trace does not prove system-wide latency improved.

## 5. Configuring Observability in Spring Boot

The example below targets **Spring Boot 4.x + Spring Modulith 2.2.x** and assumes the project already manages Spring Boot dependency versions. On Spring Boot 3.x, choose a compatible Spring Modulith release line (e.g., 1.4.x for Boot 3.5) and configure tracer dependencies per the Boot 3.x documentation; starter names may differ.

In Gradle (Groovy DSL), import the BOM to align Spring Modulith artifact versions:

```groovy
dependencies {
    implementation platform("org.springframework.modulith:spring-modulith-bom:2.2.0")

    implementation "org.springframework.modulith:spring-modulith-starter-core"
    runtimeOnly "org.springframework.modulith:spring-modulith-starter-insight"

    runtimeOnly "io.micrometer:micrometer-registry-prometheus"
    implementation "org.springframework.boot:spring-boot-starter-zipkin"
}
```

Role of each component:

- `spring-modulith-starter-core`: foundation for detecting application modules.
- `spring-modulith-starter-insight`: bundles Spring Modulith Actuator and observability instrumentation, including Spring Boot Actuator.
- `micrometer-registry-prometheus`: formats metrics for Prometheus scraping.
- `spring-boot-starter-zipkin`: exporter/tracer option sending traces to Zipkin on Boot 4.x; replaceable with OpenTelemetry/OTLP depending on your infrastructure.

Development configuration in `application.yml`:

```yaml
spring:
  application:
    name: shop-modulith

management:
  endpoints:
    web:
      exposure:
        include: "health,info,metrics,prometheus,modulith"
  tracing:
    sampling:
      probability: 1.0
```

`probability: 1.0` captures all traces during **local testing**. In production, pick a sampling rate balanced for traffic, cost, and diagnostic needs; recent Spring Boot releases sample only a fraction of requests by default. Run a Zipkin backend and configure the exporter/endpoint appropriately for your environment—otherwise spans may be created without appearing in the UI.

Three key endpoints:

| HTTP endpoint | Purpose |
| --- | --- |
| `GET /actuator/modulith` | View detected modules and dependencies as an architectural reference |
| `GET /actuator/metrics/module.events.published` | Inspect the meter by Micrometer name; appears only once matching events have been recorded |
| `GET /actuator/prometheus` | Expose metric series for Prometheus scraping |

Do not expose internal Actuator endpoints to the public Internet without proper access controls.

### 5.1. Reading Prometheus Series

With the Prometheus registry, counter names and tags are conventionally normalized from dots to underscores; you may see `module_events_published_total` with labels such as `module_identifier` and `module_event_type`. Check the **actual series names** at `/actuator/prometheus` because naming details can vary across Micrometer/registry versions.

Example PromQL for event publication rate per second:

```promql
sum by (module_identifier, module_event_type) (
  rate(module_events_published_total[5m])
)
```

Query for events published over 30 minutes (approximate based on scraped data):

```promql
sum by (module_identifier) (
  increase(module_events_published_total[30m])
)
```

Both queries measure **published events**, not listener processing success. To measure reservation latency, place an appropriate timer on the reservation operation; to measure failure rates, use listener outcome metrics or application-managed publication state.

### 5.2. Adding Detail in the Right Places

Spring Modulith does not automatically measure the latency of every business step. Use a Micrometer `Timer` for a processing block you want to track:

```java
package com.example.shop.inventory;

import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.stereotype.Service;

@Service
class InventoryReservation {

    private final MeterRegistry registry;

    InventoryReservation(MeterRegistry registry) {
        this.registry = registry;
    }

    void reserve(String sku) {
        Timer.Sample sample = Timer.start(registry);
        String result = "success";

        try {
            // Check and reserve inventory.
            performReservation(sku);
        } catch (RuntimeException exception) {
            result = "failure";
            throw exception;
        } finally {
            sample.stop(
                Timer.builder("inventory.reservation.duration")
                    .tag("result", result)
                    .register(registry)
            );
        }
    }

    private void performReservation(String sku) {
        // Example logic.
    }
}
```

The `result` tag has two expected values: `success` and `failure`. Do not add `sku` or `orderId` as tags if their value sets are large. Once exported to Prometheus, a timer produces `_count`, `_sum`, and optionally histogram/percentile series if distribution stats are enabled; **p95 does not exist automatically** just because you recorded a Timer. To compute p95 from Prometheus histograms, enable histogram buckets and apply `histogram_quantile()` over the buckets.

To inspect an external call *inside* a module, add a manual Micrometer `Observation` around the target block:

```java
Observation.createNotStarted("inventory.warehouse.call", observationRegistry)
    .lowCardinalityKeyValue("dependency", "warehouse")
    .observe(() -> warehouseClient.reserve(orderId));
```

This example assumes `observationRegistry` and `warehouseClient` are available. With a tracing bridge configured, the observation can produce a span; avoid wrapping the exact same boundary that Spring Modulith already instruments, as duplicate spans add noise to traces.

## 6. Sampling and Context Propagation

### How Sampling Affects Reading Traces

Trace sampling decides which traces are recorded/exported to the backend. Metrics are independent of whether a specific transaction's trace was stored. Therefore:

- A counter can increment even when you cannot find a trace for the event that just happened.
- One trace with a slow span does not indicate how frequently slowness occurs across the whole system.
- Investigating rare errors may require tuning sampling or targeted sampling rules, weighing cost and privacy.

### Context Across Asynchronous Boundaries

Micrometer Tracing normally tracks the active context using mechanisms suited to the execution model. When handing off from a request thread to `@Async`, a custom executor, `CompletableFuture`, a message broker, or a reactive pipeline, `traceId` and parent span may no longer transfer automatically.

To minimize observability gaps:

1. Prefer executors and HTTP clients managed by Spring Boot with compatible context propagation.
2. For custom executors, consider `ContextPropagatingTaskDecorator` or Micrometer Context Propagation at the handoff boundary; verify with real traces.
3. For network/message-broker communication, pass trace context headers using supported standards (such as W3C Trace Context) with sender/receiver instrumentation.
4. If work is truly decoupled in time or semantics, a separate trace or **span link** can fit better than forcing an artificial parent–child hierarchy.

**Never pass trace IDs as metric tags.** Trace IDs have extreme cardinality. To jump from an anomaly on a dashboard to a trace, use your monitoring platform's metric–trace linking (such as exemplars when supported) or filter by time range, service, module, and span attributes.

## 7. Complete Diagnostic Walkthrough

Suppose after a deployment, operations notices `POST /orders` p95 latency jumped from **250 ms to 900 ms** (hypothetical numbers):

| Step | Evidence | Permissible conclusion |
| --- | --- | --- |
| Check HTTP metrics | p95 increased; HTTP errors did not clearly rise | Latency degraded; offending module is still unknown |
| Check `module.events.published` | `OrderPlaced` rate is nearly unchanged | Event publication volume does not show abnormal load |
| Open a slow trace | `payment.authorize` span takes ~700 ms | Evidence points to investigating calls inside `payment` |
| Inspect deeper spans | Outbound payment gateway span accounts for most of the 700 ms | Suspect is the external dependency; verify across multiple traces and dependency metrics |
| Compare module graph | `order` depends on `payment` API as designed | Valid structural dependency does not guarantee low runtime latency |
| After fix | p95 drops over a sufficient window; traces show shorter dependency spans | Empirical evidence shows the change improved latency |

If instead `module.events.published` climbs while orders fail to reserve stock, examine **listener errors and publication status** rather than blaming event publication based on the counter alone.

## 8. Mistakes to Avoid

| Mistake | Accurate understanding |
| --- | --- |
| "Counter increased, so the event listener succeeded." | The counter measures publication; listener success must be measured/checked separately. |
| "Spring Modulith creates spans for every method." | Instrumentation targets supported module entry points; deeper detail requires extra instrumentation. |
| "No trace means the code didn't run." | Sampling, exporters, backends, or context propagation can cause traces to be absent. |
| "This trace is fast, so the system isn't slow anymore." | Use metric distributions across many transactions to assess overall performance. |
| "A trace between two modules proves the dependency is valid." | Traces reflect observed execution; architectural compliance must be checked via the module model and verification. |
| "Adding orderId as a metric tag makes debugging easier." | Causes time-series explosion; use correlation fields in traces/logs per data policies. |

## 9. Post-Practice Self-Check

- [ ] `/actuator/modulith` lists the expected modules and dependencies.
- [ ] After publishing a domain event, `/actuator/metrics/module.events.published` contains data.
- [ ] `/actuator/prometheus` exposes the relevant series and Prometheus scrapes them.
- [ ] The tracing backend receives traces from requests entering module APIs and displays `module.*` tags.
- [ ] Traces identify slow spans; metric dashboards assess impact across many requests.
- [ ] Tested an async event flow and verified whether trace context propagated as designed.
- [ ] Never confused published-event counts with successful handler executions, and never used high-cardinality IDs as metric tags.

## References

- [Spring Modulith — Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): Actuator, module-entry spans, event publication metrics, and official tags.
- [Spring Modulith — Fundamentals](https://docs.spring.io/spring-modulith/reference/fundamentals.html): application module APIs, internal implementations, and dependencies.
- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html): `@ApplicationModuleListener` and Event Publication Registry.
- [Spring Boot — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): Prometheus, timers, histograms, and exporting metrics.
- [Spring Boot — Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html): tracers, sampling, exporters, and propagation.
- [Spring Framework — Observability Support](https://docs.spring.io/spring-framework/reference/integration/observability.html): Observation, tag cardinality, and tracing.
