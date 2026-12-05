# Distinguishing Enabling Metrics from Enabling Tracing

In a Spring Boot application structured with **Spring Modulith**, saying "observability is enabled" is often not precise enough. Operators may want to know **how many events were published over a period of time**, whereas an engineer debugging an issue needs to know **which application modules a specific request traversed and where it slowed down**. The first case uses **metrics**; the second uses **tracing**. Both can originate from Micrometer Observation, yet they have **different collection pipelines, export configurations, and usage patterns**.

This lesson belongs to the **Enable Observability** chapter, within the scope of **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY**: using Spring Modulith to generate application module boundary documentation, read the module graph/Actuator, and observe module interactions via event metrics, tracing, and context propagation. The direct focus here is **distinguishing enabling metrics from enabling tracing**, configuring each independently, and verifying them separately.

> Dependency and property examples in this lesson use **Spring Boot 4.2 + Spring Modulith 2.2**. For Spring Boot 3.x or Spring Modulith 1.x/2.0 lines, certain artifact names, starters, and exporter properties may differ. Always consult documentation for the exact version pair you use.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish the questions metrics and tracing answer, their data units, and how they are stored.
2. Explain the relationship between **Micrometer Observation**, **MeterRegistry**, **Micrometer Tracing**, tracer/bridge, and exporter.
3. Describe the two signal groups Spring Modulith exposes: **domain event publication** metrics and **module entry spans**.
4. Enable metrics and inspect `/actuator/metrics` or `/actuator/prometheus` without needing a tracing backend yet.
5. Enable tracing via OpenTelemetry/OTLP and view spans on a backend, without confusing it with exposing Actuator endpoints.
6. Explain why **sampling** and **context propagation** primarily affect traces, while event counters behave differently.
7. Diagnose situations where one signal produces data while the other does not appear yet.

## 2. Metrics and Tracing Answer Different Sets of Questions

| Criterion | **Metrics** | **Tracing** |
| --- | --- | --- |
| Unit | Meter: counter, gauge, timer, histogram... | Trace consisting of spans representing observed units of work |
| How it observes | **Aggregates** numbers by name and tag set | **Per execution** whenever a span is recorded |
| Best-fit questions | "How many `OrderPlaced` events are published per minute?", "Is the error rate rising?" | "Which modules did this order cross?", "Which step was slow?", "Which span is parent/child?" |
| Identifiers | Metric name + bounded-value tags (low cardinality) | Trace ID, span ID, parent, start/end time, attributes |
| Data source | Micrometer `MeterRegistry` and compatible registry/exporter | Micrometer Tracing, tracer/bridge, trace exporter, and backend |
| Example tools | Spring Boot `/actuator/metrics`, Prometheus, Grafana dashboards | Jaeger, Zipkin, Grafana Tempo/trace UI |
| Sampling | Counters normally update every time an event is recorded; collectors may scrape/aggregate periodically | Samplers decide which traces/spans are recorded and exported |
| Limitations | Does not prove which exact steps a specific request went through | Not an exhaustive request counter if sampling drops traces |

Example:

- Metrics can show that `OrderPlaced` publications jumped from 20 to 200 per minute. From that, you know load increased, yet you **cannot pinpoint which specific request was slow** from counters alone.
- Tracing can show that one `POST /orders` request passed through `orders` and then `payments`, with the payment step consuming most of the duration. It **does not fully represent every request** if only a fraction is sampled.

You cannot conclude "enabling metrics = enabling tracing" or "enabling tracing = domain event metrics are ready". Each path requires its own **instrumentation** and **data sink**.

## 3. Components Involved When "Enabling"

A conceptual flow:

~~~mermaid
flowchart TB
    A["Spring Boot business logic<br/>orders / payments / inventory"]
    B["Spring Modulith observability<br/>event publication + module entry"]
    O["Micrometer Observation<br/>ObservationRegistry"]
    M["Micrometer Metrics<br/>MeterRegistry"]
    T["Micrometer Tracing<br/>Tracer / OpenTelemetry"]
    R["Prometheus registry<br/>/actuator/prometheus"]
    E["OTLP trace exporter"]
    P["Prometheus / Grafana<br/>metric dashboard"]
    J["Collector / Tempo / Jaeger<br/>trace search"]
    A --> B
    B --> O
    B -->|"domain event counters"| M
    O -->|"metrics observation handler (if present)"| M
    O -->|"tracing observation handler (if present)"| T
    M --> R
    R --> P
    T --> E
    E --> J
~~~

The diagram shows **data paths that can be enabled**; it does not mean every observation must emit both a counter and a span simultaneously. Notably, Spring Modulith publishes its own **event-publication metrics**; a module method producing a module entry span does not automatically produce a metric named `module.events.published`.

### 3.1. Layers to Distinguish

- **Instrumentation**: code/framework hooks marking an event or unit of work to observe; Spring Modulith instruments module entry points and domain event publications.
- **ObservationRegistry**: central hub of Micrometer Observation; appropriate handlers can turn observations into metrics/tracing data.
- **MeterRegistry**: stores and exports metrics via Simple, Prometheus, OTLP, Datadog, etc. With Prometheus, an HTTP endpoint lets an external server scrape metrics.
- **Tracer/bridge**: creates spans/trace context and delegates to OpenTelemetry or Brave.
- **Exporter/backend**: transports/stores data for querying and visualization. An OTLP collector can receive both metrics and traces, yet they are **two distinct signals** with potentially separate endpoints/pipelines and configurations.

Consequently, an application can have a `MeterRegistry` and serve metrics while **lacking a tracer/exporter**, or have a tracer while **lacking Prometheus scrape configuration**.

## 4. Which Signals Does Spring Modulith Provide Out of the Box?

When Spring Modulith observability support is enabled, two signal groups are described in the official documentation.

### 4.1. Event Publication Metrics

Spring Modulith publishes counters for domain events emitted within the application:

| Meter name in Micrometer | Meaning |
| --- | --- |
| `module.events.published` | Aggregate counter of recorded **domain event publications** |
| `module.events.published.$moduleIdentifier.$simpleEventTypeName` | Counter for a specific event type belonging to a detected module |

Documented **low-cardinality tags** on the aggregate counter include:

- `module.event.type`: type of the published domain event.
- `module.identifier`: technical ID of the relevant application module.
- `module.name`: human-readable module name.

The per-event metric carries tags such as `module.identifier` and `module.name`, and can be customized by implementing `ModulithEventMetricsCustomizer`.

For instance, `module.events.published` increments by one when an `OrderPlaced` event is published and instrumentation observes the publication. **It measures publication**, not directly whether listeners succeeded, retry counts, processing speed, or final transaction state.

Also distinguish **Micrometer names** from **exported names**: in Prometheus, dots may become underscores and counters may gain a suffix such as `_total`. Therefore, when querying, match on the **normalized metric prefix** rather than relying on a single guessed Prometheus name as your sole test assertion.

### 4.2. Module Entry Spans

Spring Modulith can instrument Spring components at an **application module's entry point/API** to create observations/spans when calls cross module boundaries. Module entry spans are documented with these attributes:

| Span attribute | Meaning |
| --- | --- |
| `module.identifier` | Technical identifier of the entered module |
| `module.name` | Module name |
| `module.invocation-type` | Entry mechanism, e.g., `bean` or `event listener` |
| `module.method` | Method at the module access point |

A trace may include an HTTP server span and nested module entry spans:

~~~text
Trace ID: <illustrative value>
HTTP POST /orders                     (server span)
└── orders.placeOrder                 (module entry span)
    └── payments.charge               (module entry span)
~~~

Span names are illustrative only. When querying a backend, rely additionally on actual `module.*` attributes and trace/span IDs.

**Key point:** a module entry span only represents an **instrumented module entry that was sampled and exported**; not every internal method spawns an entry span. Nor is it necessarily the root span of the entire trace.

## 5. Enabling Metrics: Requirements and Sample Configuration

To get **metrics exported to Prometheus**, at minimum you need:

1. Instrumentation emitting the metrics to observe; here, Spring Modulith observability.
2. A Micrometer `MeterRegistry`/Prometheus registry configured by Spring Boot.
3. Actuator configured to expose `prometheus` if using pull/scrape.
4. A Prometheus server able to reach and scrape the endpoint if you want history/dashboards.

**Gradle** example in an application already managing Spring Boot 4.2 / Spring Modulith 2.2 versions (via compatible BOM/dependency management):

~~~gradle
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'

    // Already includes Modulith Actuator and Modulith observability.
    runtimeOnly 'org.springframework.modulith:spring-modulith-starter-insight'

    // This registry is needed if you want Prometheus to scrape metrics.
    runtimeOnly 'io.micrometer:micrometer-registry-prometheus'
}
~~~

If the project only needs metrics/module instrumentation, you can replace `spring-modulith-starter-insight` with `spring-modulith-observability-core` and add the appropriate Spring Boot Actuator starter for HTTP endpoints. Verify your project's library versions before changing dependencies.

Minimal `application.yml` for a metrics lab:

~~~yaml
spring:
  application:
    name: shop-modulith

management:
  endpoints:
    web:
      exposure:
        include: health,info,metrics,prometheus
~~~

After starting the application and actually publishing a domain event, verify:

~~~bash
# List metric names currently recorded by Micrometer.
curl -fsS http://localhost:8080/actuator/metrics

# View the aggregate domain event counter (if instrumented and data exists).
curl -fsS http://localhost:8080/actuator/metrics/module.events.published

# Search for Spring Modulith metrics in Prometheus scrape output.
curl -fsS http://localhost:8080/actuator/prometheus | grep 'module_events_published'
~~~

`/actuator/metrics` returns JSON for diagnostics and meter discovery. `/actuator/prometheus` returns the scrape format understood by Prometheus; it is **not an endpoint for looking up a trace**.

Notes:

- A metric name may not appear in `/actuator/metrics` until code triggers the corresponding event and the meter is registered.
- If the Prometheus registry is missing or the endpoint is not exposed, `/actuator/prometheus` may return 404/unavailable even while `/actuator/metrics` works.
- Seeing a counter increment indicates a publication was recorded; to know whether a listener finished, inspect events, publication registry/logs, or dedicated processing-status metrics.

### 5.1. Can You Enable Metrics Without Enabling Tracing?

**Yes.** `MeterRegistry` and the Prometheus registry work fine when the application declares no tracer/exporter. You will still have event counters and other Spring Boot/Micrometer metrics, with no expectation that **module entry traces** appear in a tracing backend.

When using Micrometer's **Simple in-memory registry**, you can read `/actuator/metrics` even without Prometheus installed; however, the Simple registry is meant for local checks and does not replace historical storage and alerting systems.

### 5.2. If You Want to Export Metrics via OTLP

Prometheus pull/scrape is only one option. You can use `io.micrometer:micrometer-registry-otlp` and configure:

~~~yaml
management:
  otlp:
    metrics:
      export:
        url: http://localhost:4318/v1/metrics
~~~

Metrics are then **pushed** to the OTLP collector/backend on the registry's schedule, rather than via `/actuator/prometheus`. The URL above assumes a collector accepting OTLP/HTTP on port 4318; a running collector is required to observe the data.

## 6. Enabling Tracing: Requirements and Sample Configuration

To get **module entry spans in a trace backend**, you need:

1. Spring Modulith instrumentation to create observations at module entry points.
2. Micrometer Tracing and a compatible tracer implementation.
3. An enabled exporter configured to send to a trace collector/backend.
4. An execution passing through an instrumented entry point that is **sampled**.
5. Proper trace context propagation if spans must connect across threads, HTTP/messaging, or async listeners.

**Gradle** example for OpenTelemetry + OTLP:

~~~gradle
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'

    // Spring Modulith instruments module entry points.
    runtimeOnly 'org.springframework.modulith:spring-modulith-starter-insight'

    // Spring Boot 4: tracer + OpenTelemetry SDK and OTLP export.
    runtimeOnly 'org.springframework.boot:spring-boot-starter-opentelemetry'
}
~~~

Sample `application.yml` for practice:

~~~yaml
spring:
  application:
    name: shop-modulith

management:
  tracing:
    sampling:
      probability: 1.0
  opentelemetry:
    tracing:
      export:
        otlp:
          endpoint: http://localhost:4318/v1/traces

  # Use this configuration if the lab only wants to export traces, without exporting
  # extra metrics over OTLP pulled in by the OpenTelemetry starter.
  otlp:
    metrics:
      export:
        enabled: false
~~~

**Part-by-part explanation:**

- `spring-boot-starter-opentelemetry` provides the tracing + OTLP path in Spring Boot 4.2. This is the choice for the example, not the only option: Spring Boot also supports Brave/Zipkin via `spring-boot-starter-zipkin`.
- `management.tracing.sampling.probability: 1.0` requests 100% sampling in the lab for easy verification. Per Spring Boot 4.2 documentation, the default probability is only around **0.1**; in production, tune it based on traffic/cost.
- `management.opentelemetry.tracing.export.otlp.endpoint` sets the **trace destination**. For OTLP/HTTP, the collector must expose `/v1/traces`.
- In Spring Boot 4, the OpenTelemetry starter can also pull in an **OTLP metrics** export registry; `management.otlp.metrics.export.enabled: false` prevents a tracing-only lab from emitting extra OTLP metrics. This property **does not disable all internal Spring Boot metric instrumentation**.
- Even with `spring-modulith-starter-insight`, without a backend/collector or with a misconfigured exporter, **no traces will be found in the UI**.

### 6.1. Does Tracing Require Exposing an HTTP `/actuator/tracing` Endpoint?

**There is no standard `/actuator/tracing` HTTP endpoint to list all traces the way `/actuator/metrics` exposes metrics.** Traces are typically sent by an exporter to Zipkin, Tempo, Jaeger, or an OpenTelemetry Collector and queried using the corresponding tracing tool.

`/actuator/modulith` outputs **module architecture JSON**, not a history of module entry spans. Reaching `/actuator/modulith` only confirms the module model endpoint works, not that trace exporting is working.

### 6.2. When Do Spans Appear?

Suppose the application has `orders` and `payments` modules; an API bean in `orders` calls an API bean in `payments`. If instrumentation covers the entry points, sampling keeps the trace, and the collector is running, the backend can record:

~~~text
traceId=abc...             (illustrative)
└── HTTP POST /orders
    └── module.identifier=orders
        └── module.identifier=payments
~~~

Check the `module.identifier`, `module.invocation-type`, and `module.method` tags rather than searching solely by fixed span names. Actual span names depend on conventions and versions.

If only HTTP traces appear without module entry spans, check the Modulith observability dependency, whether the target bean entry point is instrumented, how code calls the bean, sampling, and the exporter; do not jump to concluding the system never crossed into another module.

## 7. Three Configuration Modes Side by Side

| Mode | Dependencies / Data Path | How to Verify | What Not to Expect |
| --- | --- | --- | --- |
| **Metrics only** | Modulith instrumentation + Micrometer `MeterRegistry` + compatible registry (Prometheus/OTLP) | `/actuator/metrics`, `/actuator/prometheus`, or metrics backend | No automatic traces in Jaeger/Tempo |
| **Tracing export only** | Modulith instrumentation + tracer bridge + OTLP/Zipkin exporter; OTLP metrics export may be disabled | Query trace ID/spans/module tags in tracing backend | No automatic Prometheus endpoint |
| **Metrics + tracing** | Both data paths configured; e.g., Prometheus for metrics and OTLP for traces | Metrics increment on event publish; traces appear when requests are sampled | Event counters and trace counts do not necessarily match |

**Example enabling both:** using Spring Modulith insight starter, Prometheus registry, and Spring Boot OpenTelemetry starter.

~~~gradle
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    runtimeOnly 'org.springframework.modulith:spring-modulith-starter-insight'
    runtimeOnly 'io.micrometer:micrometer-registry-prometheus'
    runtimeOnly 'org.springframework.boot:spring-boot-starter-opentelemetry'
}
~~~

~~~yaml
spring:
  application:
    name: shop-modulith

management:
  endpoints:
    web:
      exposure:
        include: health,info,metrics,prometheus,modulith
  tracing:
    sampling:
      probability: 1.0
  opentelemetry:
    tracing:
      export:
        otlp:
          endpoint: http://localhost:4318/v1/traces
  # This example uses Prometheus for metrics and OTLP for traces:
  otlp:
    metrics:
      export:
        enabled: false
~~~

**Remember:** `include: ...` controls HTTP Actuator exposure. It **does not enable a tracer** and **does not replace registry/exporter dependencies**. Endpoint reachability also depends on management access settings, Spring Security, and networking.

### 7.1. Domain Event Example Producing Metrics Data

An application module publishes a domain event:

~~~java
// com/example/shop/orders/OrderPlaced.java
package com.example.shop.orders;

import java.util.UUID;

public record OrderPlaced(UUID orderId) {}
~~~

~~~java
// com/example/shop/orders/OrderService.java
package com.example.shop.orders;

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
        // Business code to persist the order is omitted for this example.
        events.publishEvent(new OrderPlaced(orderId));
    }
}
~~~

When the method is called via the API bean along an instrumented path, **two kinds of data can appear with distinct meanings**:

- **Metric:** publishing `OrderPlaced` updates domain event counts recorded under `module.events.published`.
- **Trace:** entering `orders` can produce a module entry span showing duration and position in the trace, if the tracer and sampling allow.

Do not infer from "metric increased by 1" that "tracing has exactly 1 span", because **a single request can emit multiple spans or multiple events**, and traces can be dropped by sampling.

## 8. Sampling: A Crucial Difference

**Tracing sampling** controls the fraction of traces retained/exported. In Spring Boot 4.2:

~~~yaml
management:
  tracing:
    sampling:
      probability: 0.1
~~~

This targets roughly a 10% sampling probability for root traces under the default sampler and parent sampling policy. It is a probabilistic rate, not a guarantee that every 10 requests produce exactly 1 trace. When trace context arrives from upstream, the parent-based sampler also respects the parent's sampling decision.

**Event counters** are aggregated numbers recorded when publications are instrumented; they do not drop to "10% of publishes" simply because `management.tracing.sampling.probability: 0.1` is set. Scrape intervals, aggregation, and metric export mechanics can still make dashboard resolution differ from instantaneous event publishing.

Qualitative comparison:

| Phenomenon | Metrics | Tracing |
| --- | --- | --- |
| 1000 `OrderPlaced` publishes occur during measurement window | Counter records instrumented publications (an increase around 1000 may be observed if no metric data is lost) | Cannot assume 1000 related traces/spans exist |
| Lowering sampling from 1.0 to 0.1 | Does not automatically drop the domain event counter to 10% | Fewer traces are stored; harder to catch a specific request |
| Trace backend temporarily loses connectivity | An independent metrics backend can keep operating | Traces may fail to export/display |
| Prometheus stops scraping | Metrics in Prometheus may have gaps even while the app keeps incrementing meters | Trace exporter/backend can keep operating |

**Do not use UI trace counts as an exact total request count when sampling is active.** To measure overall traffic volume, use appropriate request counters/timers.

## 9. How Does Context Propagation Fit In?

A trace is meaningful when related spans are linked by a **trace context**. In synchronous calls on the same thread, context usually carries forward automatically. Across `@Async`, async application event listeners, queues, or HTTP calls to another service, context must be propagated across the handoff boundary.

For example, in Spring Boot 4.2, if the application uses `@Async` with the framework-auto-configured `AsyncTaskExecutor`:

~~~yaml
spring:
  task:
    execution:
      propagate-context: true
~~~

If using a custom executor, configure `ContextPropagatingTaskDecorator` on that executor per Spring Boot documentation. For HTTP, use Spring Boot auto-configured `RestClient.Builder` or `WebClient.Builder` to support propagation rather than instantiating bare clients that bypass configuration.

~~~mermaid
sequenceDiagram
    autonumber
    participant R as HTTP request
    participant O as Orders
    participant B as Async executor
    participant I as Inventory listener
    R->>O: placeOrder()
    Note over O: Trace context is active
    O->>B: publish / schedule
    B-->>I: handle(OrderPlaced)
    Note over I: Trace relationship depends on<br/>actual context propagation
~~~

Without propagation, a listener span **may land in a separate trace**, appear as a new root, or lack the expected context. This mainly hampers reading **a transaction's end-to-end trace**, while the **event publication counter** can still increment because the event was published.

Do not assume every async listener automatically becomes a child span of the publisher just from toggling the property above. Check the actual executor used, listener/transaction mechanics, commit timing, and instrumentation.

## 10. Workflow to Verify Each Signal Independently

### Step A — Verify Metrics First

1. Confirm Modulith observability dependencies and `MeterRegistry`/Prometheus registry are present.
2. Start the application and confirm Actuator exposes `metrics`/`prometheus`.
3. Trigger a business flow that **publishes a domain event** (e.g., placing an order).
4. Query `GET /actuator/metrics/module.events.published` and compare the counter before and after.
5. If using Prometheus, confirm scrape data and an `UP` target, then read charts using normalized meter names/tags.

Having metrics data **does not verify tracing**. Proceed independently to Step B.

### Step B — Verify Tracing

1. Confirm Micrometer Tracing and a tracer/exporter (e.g., `spring-boot-starter-opentelemetry`) are present.
2. Check that the collector/backend is running and the exporter address is accurate.
3. In the lab, set `management.tracing.sampling.probability: 1.0`.
4. Invoke a flow crossing at least one application module's API.
5. Search traces by service name, timestamp, and attributes such as `module.identifier` or `module.method`.
6. If only HTTP spans appear, check Modulith instrumentation, Spring bean call paths, sampling, and recognized methods.
7. If an async listener has a detached trace, check context propagation.

Seeing traces properly **does not prove domain event metrics are being exported either**. You can only observe what is instrumented and wired to a collection path.

### Step C — Cross-Check with Module Graph and Actuator

If `GET /actuator/modulith` is available, it returns the application model, including module names, base packages, and dependencies. Use it to understand **structural constraints** and pick flows to verify. Do not confuse the module graph with event counters or trace history.

## 11. Common "Enabled but Nothing Shows Up" Issues

| Symptom | Possibilities to Check | Resolution Path |
| --- | --- | --- |
| `/actuator/metrics` exists, no `module.events.published` | No domain event published yet, instrumentation missing, meter not registered | Exercise the event-publishing branch; check Modulith observability |
| `/actuator/prometheus` returns 404 | Missing Prometheus registry or endpoint not exposed/enabled | Check `micrometer-registry-prometheus` dependency and `management.endpoints.web.exposure.include` |
| Prometheus shows metrics, Jaeger/Tempo has no traces | Missing tracer/exporter, unreachable collector, or trace dropped by sampling | Check tracing starter, OTLP endpoint, backend, and sampling |
| Jaeger/Tempo shows HTTP spans, no module entry spans | Missing Modulith instrumentation or call did not cross an instrumented entry point | Check `spring-modulith-observability-core` / `starter-insight` and Spring bean call flow |
| Traces exist, event metrics are missing | No domain event published, metrics registry/export pipeline unconfigured, counter absent | Check event publishing and meter/registry independently |
| Event counter increases, yet inventory is not updated | Metric only measures publication; listener may have failed or not run | Inspect event publication registry, logs, and listener tracing |
| Async listener span has a different trace ID | Context not propagated across executor/transport | Check `spring.task.execution.propagate-context`, decorators, client builders |
| Sampling set to 1.0, still no traces | Sampling cannot fix a broken exporter or an unexecuted instrumentation point | Check network/backend/exporter and actual execution |
| Added OpenTelemetry starter and see unexpected OTLP metrics export | Starter pulls in the OTLP metrics registry | If unwanted, set `management.otlp.metrics.export.enabled: false` |

### 11.1. Two Kinds of "Enabled" Often Confused

**Enabling instrumentation** means the application is capable of recording events/operations. **Enabling export/exposure** means sending or exposing data where users can query it. Either half can be missing:

~~~text
Instrumentation present + exporter missing      -> Backend receives no data.
Exporter present + no matching events           -> Expected metric/span is absent.
Both present + low trace sampling               -> Metric may increment, yet traces are hard to find.
~~~

This explains most "added the dependency, but the dashboard is still empty" cases.

### 11.2. Notes on Tags and Cost

Metrics should use **low-cardinality** tags such as module ID, event type, or outcome; avoid putting `orderId`, email, tokens, dynamic URLs, or unbounded user values into metric tags. Every new tag combination can generate another time series and increase storage cost.

In tracing, attributes can carry finer details for per-request investigation, yet you must still strip sensitive data, bound payload sizes, and apply appropriate sampling/retention. Allowing high-cardinality tags in traces **never justifies logging PII or secrets**.

### 11.3. Endpoint Authorization

`/actuator/metrics`, `/actuator/prometheus`, and `/actuator/modulith` can reveal operational activity or internal structure. In production, expose only what is needed, restrict network access, and protect endpoints with Spring Security/appropriate admin permissions. For Prometheus, grant scrape access to the collector rather than opening unnecessary actuator endpoints publicly.

## 12. Guided Practice Exercises

### Exercise 1 — Choosing the Right Signal

For each question below, choose **metrics** or **tracing**:

1. "Over the past 15 minutes, how many `OrderPlaced` events were published?"
2. "Why did the specific request with trace ID X take 2 seconds?"
3. "Is a given event type being published more frequently than yesterday?"
4. "Did an entry into `payments` have a parent–child relationship with `orders`?"
5. "Did publishing event Y guarantee the listener succeeded?"

**Hints:** (1) metrics; (2) tracing; (3) metrics; (4) tracing; (5) cannot be concluded solely from a publication counter or dependency graph; inspect listener/registry status accordingly.

### Exercise 2 — Enabling Metrics Without Requiring a Tracer

Starting from a Spring Boot + Spring Modulith skeleton, add the Prometheus registry and Modulith instrumentation, expose `metrics,prometheus`, publish a domain event, and locate the `module.events.published` counter. Note the exact metric name in `/actuator/metrics` and its normalized name in Prometheus. Explain why seeing no traces in Zipkin/Tempo is completely expected.

### Exercise 3 — Enabling Tracing and Comparing Sampling

Add the OpenTelemetry starter and run an OTLP collector/backend. Invoke the same business flow with sampling `1.0` and `0.1` over two sufficiently long runs; find module entry spans and note the difference. **Do not claim an exact 1/10 ratio** because sampling is probabilistic and can be influenced by parent context.

Then inspect the event publication counter. Explain why lowering sampling does not automatically reduce it by 90%.

### Exercise 4 — Asynchronous Flow

Create an event listener running on a separate executor. Compare trace IDs/parent IDs on the publisher and listener with proper context propagation configured versus missing. Base conclusions on **observed trace data**; at the same time inspect the publication counter to recognize that the two signals report different things.

### Exercise 5 — Dashboard Diagnostics

Suppose the operations team reports: "`/actuator/prometheus` has `module_events_published`, yet the `payments` module does not show up in the tracing UI." Write a diagnostic checklist of at most 6 steps: checking tracer, exporter, backend, sampling, Modulith module entry instrumentation, and whether `payments` was actually invoked.

## 13. Review Questions

1. How do `MeterRegistry` and `Tracer` address two different types of data?
2. Does the `module.events.published` metric measure **publication** or **listener completion**?
3. Can `module.identifier` appear as both a metric tag and a span attribute? If so, how do the purposes of the two signals differ?
4. Is adding `spring-modulith-starter-insight` alone enough to get traces in Tempo?
5. Why does `management.endpoints.web.exposure.include=metrics,prometheus` not automatically enable tracing?
6. Why can a metric increment while its related trace cannot be found?
7. What does sampling `0.1` mean; does it cut event counters by 90%?
8. If a trace breaks at `@Async`, what configuration should be checked?
9. Why is OTLP metrics configuration different from OTLP traces configuration?
10. Can `/actuator/modulith` be used to list request history?

## 14. Takeaways

**Metrics show trends/aggregates; tracing shows the journey of a single execution.** In Spring Modulith, event publication counters and module entry spans are complementary datasets: counters help detect shifts in event publishing, while spans help analyze crossings at module boundaries.

To **enable metrics**, you need instrumentation, a `MeterRegistry`, and a metric export/scrape path. To **enable tracing**, you need instrumentation, a tracer/bridge, suitable sampling, an exporter/backend, and context propagation across thread or transport boundaries. **Actuator/module graphs** complement this with a structural view rather than replacing either operational signal.

### References

- [Spring Modulith — Production-ready Features: Observing Application Modules, Module Entry Span, Observability Metrics](https://docs.spring.io/spring-modulith/reference/production-ready.html).
- [Spring Boot — Actuator Metrics: MeterRegistry, Prometheus, and OTLP](https://docs.spring.io/spring-boot/reference/actuator/metrics.html).
- [Spring Boot — Actuator Tracing: Micrometer Tracing, exporters, sampling](https://docs.spring.io/spring-boot/reference/actuator/tracing.html).
- [Spring Boot — Observability: ObservationRegistry and context propagation](https://docs.spring.io/spring-boot/reference/actuator/observability.html).
- [Spring Boot — Common Application Properties: OTLP tracing/metrics endpoints](https://docs.spring.io/spring-boot/appendix/application-properties/index.html).
