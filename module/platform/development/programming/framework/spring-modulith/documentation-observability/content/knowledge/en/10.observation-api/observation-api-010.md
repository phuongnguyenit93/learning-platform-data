# Distinguishing Data Flowing to Metrics and Traces

> **Chapter:** Observation API  
> **Context:** Spring Modulith Documentation & Observability — learning how to use the module graph, Spring Boot Actuator, event metrics, tracing, and context propagation to verify a Spring Boot application with clear application module boundaries at runtime.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Describe the roles of `Observation`, `ObservationRegistry`, `Observation.Context`, and `ObservationHandler` in Micrometer.
2. Distinguish data used for **metrics** from data sent to **distributed tracing**, especially `lowCardinalityKeyValue(...)` and `highCardinalityKeyValue(...)`.
3. Explain why an `Observation` can produce a timer on metrics without necessarily having a span appear in the trace backend.
4. Read results via Spring Boot Actuator `/actuator/metrics`, correlate spans in Zipkin/Tempo/Jaeger, and recognize the impact of sampling.
5. Relate `Observation` to Spring Modulith's **module entry spans** and **event publication counters** without confusing the two mechanisms.
6. Choose operation names, tags, events, and correlation metadata with diagnostic value without exploding metric cardinality or exposing sensitive data.

## 2. One Operation, Two Ways to Observe

Suppose an HTTP request `POST /orders` is handled in the `orders` module, which then calls the `payments` module. We want to answer two distinct groups of questions:

| Question | Suitable Signal Type |
| --- | --- |
| On average, how many operations per second does the `orders` module process? | **Metrics:** rate, count, latency distribution |
| Over 5 minutes, what is the maximum duration of 95% of operations? | **Metrics:** histogram/percentile when configured |
| Which request waited on `payments` and `inventory`, and how long did each step take? | **Traces:** span chain and parent-child relationships |
| Which operation encountered an error, and what is its technical correlation ID? | **Traces** for single-execution investigation; **metrics** for aggregate error rates |
| Which modules does `orders` statically depend on? | **Module graph/Actuator modulith**, not metrics or traces |

The Micrometer **Observation API** allows a single instrumentation point to describe *an ongoing operation*. Registered `ObservationHandler` instances decide whether to turn that operation's lifecycle into timers, spans, logs, or other signals.

~~~mermaid
flowchart LR
    Code["Application code / Spring Modulith"] --> Obs["Micrometer Observation<br/>name + context + key-values + lifecycle"]
    Obs --> Registry["ObservationRegistry"]
    Registry --> MetricHandler["Meter ObservationHandler"]
    Registry --> TraceHandler["Tracing ObservationHandler"]
    MetricHandler --> Meter["MeterRegistry<br/>timer / metrics"]
    TraceHandler --> Span["Micrometer Tracing<br/>span / trace"]
    Meter --> Actuator["Actuator /metrics<br/>Prometheus / dashboard"]
    Span --> Exporter["Exporter / collector<br/>trace backend"]
~~~

The diagram illustrates a **single signal-emission point**, yet two independent export paths. Creating an `Observation` does not mean the system automatically installed Prometheus, a tracer, or a trace exporter.

## 3. Components of the Observation API

| Component | Function | Usage Notes |
| --- | --- | --- |
| `Observation` | Represents an operation with a `start → scope → stop` lifecycle; allows adding key-values and recording errors | Must ensure observation is stopped and scope is closed |
| `ObservationRegistry` | Registration and configuration point for handlers/conventions/filters; created and managed by Spring Boot when observability is integrated | Use the Spring-provided bean; avoid creating isolated registries |
| `Observation.Context` | Holds metadata for instrumentation/handlers and observation state | Data placed in context **does not automatically become a tag** |
| `ObservationHandler` | Handles observation lifecycle events | Metrics handlers and tracing handlers have different duties |
| `ObservationConvention` | Names operations and determines key-values consistently | Useful for shared instrumentation |
| `ObservationPredicate` | Accepts or skips an observation | Can cause an operation to emit no signal |
| `ObservationFilter` | Adjusts context/metadata before an observation finishes | Phase-dependent; requires understanding the lifecycle |
| `MeterRegistry` | Manages meters such as timers, counters, gauges and exports metrics | Not where spans are managed |
| `Tracer` and trace exporter | Manage spans, trace context, sampling, and export tracing data | Do not determine the application's total meter counts |

A standard handler for metrics is `DefaultMeterObservationHandler`. When attached to `ObservationRegistry`, it can create a **Timer named after the observation** when the operation stops; Observation event signals also have recording behavior depending on handler/version. With a tracing handler, the observation lifecycle can start and finish a **span**.

**Do not infer backward:** seeing `MeterRegistry` active does not prove a tracing bridge is registered; seeing traces in a backend does not prove a specific metrics registry is scraping successfully.

### 3.1. Lifecycle Matters More Than Isolated API Calls

~~~mermaid
sequenceDiagram
    participant App as Application
    participant Obs as Observation
    participant H as ObservationHandlers
    App->>Obs: createNotStarted(name, registry)
    App->>Obs: low/high cardinality key-values
    App->>Obs: start()
    Obs->>H: onStart
    App->>Obs: openScope()
    Note over App,Obs: Business code executes inside scope
    App->>Obs: error(exception) if any
    App->>Obs: close scope
    App->>Obs: stop()
    Obs->>H: onStop
    Note over H: Metrics timer completes; span closes
~~~

Instead of managing every step manually, you can use `observation.observe(() -> work())`; Micrometer manages start, scope, stop, and reports errors if the callback throws an exception per the API contract. For asynchronous work, when the callback returns may differ from when the background task actually finishes—choose the observation boundary appropriately.

## 4. Core Rule: Low Cardinality and High Cardinality

**Cardinality** is the number of distinct values a tag can take. For metrics, each combination of `meter name + tags` can create a separate time series. Making per-request unique values into metric tags causes series count to skyrocket, consuming memory and backend cost.

Micrometer divides metadata into two groups:

| Classification | Example | Goes to Metrics? | Goes to Traces? |
| --- | --- | --- | --- |
| **Low cardinality** — small, finite, controlled value set | `module.identifier=orders`, `operation=quote`, `channel=WEB` | **Yes**, as meter tags when a metrics handler consumes them | **Yes**, as span attributes/tags when a tracing handler consumes them |
| **High cardinality** — many values or practically unbounded | `operation.reference=req-7f...`, paths containing IDs | **No**, excluded from meter tags by default metrics handlers | **May appear** on spans when handler/exporter allow |
| **Data in `Observation.Context` not exposed as key-value** | Request/response objects, internal handler state | Not auto-exported | Not auto-exported |
| **Uninstrumented business data** | In-memory objects, database rows | No | No |

Spring Boot states the rule clearly: **low-cardinality tags go to both metrics and traces; high-cardinality tags go only to traces**. "Only" here refers to the **default observation metadata pipeline**, not a guarantee that the trace backend always receives every high-cardinality attribute: sampling, filters, exporters, and custom config may still drop them.

### 4.1. Method Names and Meaning

~~~java
observation.lowCardinalityKeyValue("channel", "WEB");
observation.highCardinalityKeyValue("operation.reference", "ref-8e2a");
~~~

Both calls attach metadata to the observation, yet **mark different intended uses**. Use `lowCardinalityKeyValue` when you have a stable value set and a clear statistical question. Consider `highCardinalityKeyValue` when you need to locate a specific operation in a trace, under appropriate security and retention policies.

Calling `highCardinalityKeyValue` does not make it safe to put emails, access tokens, payment data, or personal details into spans. Trace data can be shipped to external systems and retained long-term; prefer opaque technical identifiers, restrict access, and enforce organizational masking/redaction rules.

### 4.2. A Cardinality Example

Suppose each operation has 3 channels and 4 outcomes; the `shop.order.quote` metric has at most **12 tag combinations** from those two dimensions before adding common tags. If you add `orderId` across 500,000 orders, the metric can grow to millions of combinations over time. Tracing can use a technical ID to investigate an individual operation, without turning that ID into a low-cardinality metric tag.

## 5. Java Example: One Observation Emitting Two Kinds of Metadata

The following example lives in the `orders` module of a Spring Boot application. We have a service with two controlled labels and a technical reference code for trace lookup.

~~~java
package com.example.shop.orders;

import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import org.springframework.stereotype.Service;

@Service
public class OrderQuoteService {

    public enum Channel {
        WEB, MOBILE, API
    }

    private final ObservationRegistry observationRegistry;

    public OrderQuoteService(ObservationRegistry observationRegistry) {
        this.observationRegistry = observationRegistry;
    }

    public String createQuote(String opaqueReference, Channel channel) {
        return Observation
            .createNotStarted("shop.order.quote", observationRegistry)
            .contextualName("quote order")
            .lowCardinalityKeyValue("module.identifier", "orders")
            .lowCardinalityKeyValue("order.channel", channel.name())
            .highCardinalityKeyValue("operation.reference", opaqueReference)
            .observe(() -> calculateQuote());
    }

    private String calculateQuote() {
        // Simulates operation only; not a real pricing system.
        return "QUOTE_READY";
    }
}
~~~

**Line-by-line analysis:**

1. `"shop.order.quote"` is an observation name with fixed variation. With the default metrics handler, this typically becomes the **Timer name**.
2. `contextualName("quote order")` is a meaningful name when viewing traces; the displayed span name depends on the tracing convention/handler.
3. `module.identifier=orders` and `order.channel=WEB/MOBILE/API` are low cardinality: they can create distinct meter time series and also appear on spans.
4. `operation.reference` has many values: intended solely for finding spans/traces, not for Timer labels.
5. `observe(...)` opens scope for code inside the callback and stops the observation when the callback ends; if an error is thrown, the API handles error reporting per the lifecycle.

In production code, verify `opaqueReference` contains no sensitive data; if reference-based lookup is unneeded, omit the high-cardinality attribute altogether. Never pass raw tokens, emails, phone numbers, or sensitive values merely to demonstrate tracing.

### 5.1. Viewing the Same Operation from Two Angles

Suppose you ran `createQuote("ref-a1", Channel.WEB)` and `createQuote("ref-b2", Channel.MOBILE)`. **The table below is a conceptual expectation, not live measured output:**

| Property | Metrics Timer `shop.order.quote` | Corresponding Span |
| --- | --- | --- |
| Operation name | `shop.order.quote` (meter name) | May display `quote order` per contextual name |
| `module.identifier` | `orders` | `orders` |
| `order.channel` | `WEB` or `MOBILE` | `WEB` or `MOBILE` |
| `operation.reference` | **Absent** from default tags | May show `ref-a1`, `ref-b2` on exported spans |
| Timing | COUNT, total time, max value, and histogram if configured | Start/end timestamps and duration of each span |
| Identity | Meter identity = name + tags | `traceId`, `spanId`, parent relationship |

Metrics let you compare averages/rates/percentiles across many calls; traces let you inspect which modules a specific execution entered and where it waited. Tracing commonly uses sampling, so **the number of spans received by the backend can be lower than the count recorded by the timer**.

## 6. What Metrics Handlers Actually Record

When `DefaultMeterObservationHandler` is registered in `ObservationRegistry`, the primary output of a completed observation is a **Timer** carrying the observation name.

| Data | How It Enters the Meter | When Visible |
| --- | --- | --- |
| Observation name | Meter name, e.g., `shop.order.quote` | When the handler creates/records the meter |
| Low-cardinality key-values | Timer tags (one name can split into multiple series) | When the timer is recorded |
| High-cardinality key-values | **Not** used as meter tags | Absent from default metrics |
| Start–stop interval | Timer duration statistics | After the observation completes |
| Error reported to observation | Handler may attach an `error` tag by error type | After a failed operation, depending on error reporting |
| `Observation.event(...)` | Some versions/handlers may create dedicated event counters by observation/event name | Only when supported by the handler and signaled |
| Long task timer | Separately configured/supported, not default in every version | When enabled and handler tracks active tasks |

In current Micrometer Observation releases, `DefaultMeterObservationHandler` docs describe Timer `<observation-name>`, Counter `<observation-name>.<event-name>` for `Observation.event(...)`, and optional LongTaskTimer `<observation-name>.active`. Do not assume every observation automatically creates all meter kinds across every version combination.

**Timing note:** duration in a Timer is one sample per completed operation. A Timer can provide `COUNT`, `TOTAL_TIME`, and `MAX`; histograms/percentiles depend on distribution configuration. A Timer does not tell you which trace an operation belonged to or the `orderId` of a specific call.

### 6.1. How High Cardinality Harms Metrics

A meter is typically distinguished by `name + tags`. If `operation.reference` has one million distinct values, the registry may have to maintain an enormous number of meters/time series. This affects application memory, scrape time, ingestion cost, and query cost. Design using finite groups:

~~~text
Good:  order.channel = WEB | MOBILE | API
Good:  outcome       = SUCCESS | REJECTED | ERROR
Avoid: order.id      = ORD-00001 | ORD-00002 | ...
Avoid: request.url   = /orders/1 | /orders/2 | ...
~~~

When an HTTP route is needed, use a template `/orders/{id}` as the statistical tag rather than a path containing IDs. When investigating an order, use safe correlation in traces/logs with proper access controls.

## 7. What Tracing Handlers Actually Record

When a tracing handler/bridge is installed, an observation can be represented as a span. Typically involved data:

| Data | In Trace/Span | Limitations |
| --- | --- | --- |
| Operation name / contextual name | Span name | May be overridden by convention/handler |
| Low-cardinality key-values | Span attributes/tags | Only exported when handler/exporter support them |
| High-cardinality key-values | Span attributes/tags | Not a license to record sensitive data |
| Start/end, duration | Span timestamps and duration | Read along the waterfall of a single execution |
| Current trace context | `traceId`, `spanId`, parent/links | Requires propagation not to break across thread hops |
| Errors/exceptions | Error metadata or span status depending on instrumentation | Not guaranteed to include full stack traces for all errors |
| Event signals | May appear as span events when supported by tracing handler | Not equivalent to Spring application event publication |

**Simplified** example of a span in a quote-creation request:

~~~yaml
traceId: "61ba9472a8c84eaa88555d08f7811620"
spanId: "83aa5501277a9b12"
parentSpanId: "6c51539fbb9c0ca0"
name: "quote order"
durationMs: 18
attributes:
  module.identifier: "orders"
  order.channel: "WEB"
  operation.reference: "ref-a1"
~~~

This is an **illustrative model**, not a canonical Zipkin/OTLP/Jaeger payload. An actual span might not be exported if dropped by a sampler, collector is unreachable, bridge is missing, or filtering/redaction rules exist. `traceId` and `spanId` are trace identifiers, **not default low-cardinality metric tags**.

### 7.1. Sampling Does Not Reduce Metrics

Setting `management.tracing.sampling.probability=0.1` causes only a fraction of operations to be recorded in the tracing backend. However, metrics timers can still record **every completed observation** if the meter handler is active. Therefore:

- If a Timer shows `COUNT=1,000` while only ~100 spans appear in the backend, sampling is a reasonable explanation.
- If spans exist but lack certain Operation tags, inspect tracing conventions, filters, collectors, and exporters.
- If both Timer and spans are missing, check whether instrumentation actually created the observation or whether an `ObservationPredicate` dropped it.

Never use span counts in the backend as the exact total request count. Traces are detailed, typically sampled telemetry; metrics are time-aggregated telemetry.

## 8. Applying to Spring Modulith: Module Entry and Event Metrics

In Spring Modulith, observability instruments **Spring components belonging to an application module's API**. When a call enters an observed point, the framework creates a Micrometer Observation and, with a suitable tracing pipeline, emits a module entry span.

Spring Modulith documentation lists the module entry keys:

| Key on Module Span | Meaning |
| --- | --- |
| `module.identifier` | Technical module identifier |
| `module.name` | Human-readable module name |
| `module.method` | Method executed at module entry |
| `module.invocation-type` | Invocation kind, such as `bean` or `event listener` |

These keys help locate individual module invocations in traces. Do not assume **all four keys** necessarily appear in the exact same form on every timer: the observation convention's low/high cardinality lists and handlers determine whether they become **metric tags**. Verify against runtime telemetry and the API of your actual Spring Modulith release.

### 8.1. Synchronous Example Across a Module Boundary

~~~mermaid
sequenceDiagram
    participant HTTP as HTTP Server
    participant Orders as orders module
    participant Payments as payments module
    participant Handlers as Observation handlers
    HTTP->>Orders: placeOrder()
    Note over Orders: Instrumented module entry observation
    Orders->>Payments: authorize()
    Note over Payments: Instrumented module entry observation
    Payments->>Handlers: Observation lifecycle
    Note over Handlers: Timer/metric tags and span/trace tags
    Payments-->>Orders: Result
    Orders-->>HTTP: Response
~~~

A trace can show that calling `orders.placeOrder` led to `payments.authorize`, while metrics show how often `payments` was instrumented and the latency of those operations over a time window. Having the same module identifier appear in both signal types **does not mean each timer series corresponds one-to-one with a span in the backend**.

### 8.2. Event Publication Counters Are Not Observation Timers

Spring Modulith also provides metrics counting published domain events:

- `module.events.published`, an aggregate counter carrying `module.identifier`, `module.name`, `module.event.type` tags.
- `module.events.published.$moduleIdentifier.$simpleEventTypeName`, a per-event-type counter that can be enriched via `ModulithEventMetricsCustomizer`.

These are **event publication counters** provided by Spring Modulith with their own naming and key conventions. Do not assume they are created by calling `Observation.event(...)` from the `shop.order.quote` example above. Nor should publish counters be taken as proof that listeners succeeded.

| Signal | What It Measures | Example Question |
| --- | --- | --- |
| Module entry span | One call entering an instrumented module API | Which request triggered this payment call? |
| Timer created from Observation | Frequency and duration of an observed operation | What is the quote operation latency by channel? |
| Event publication counter | Number of domain event publications by module/type | How many `OrderPlaced` events did `orders` publish? |
| Event Publication Registry | Lifecycle of publications to transactional listeners | Which publications are still incomplete? |
| Module graph / Actuator `modulith` | Detected modules and dependencies | Whose event types does the `notifications` module depend on? |

These signals **complement** each other; they do not replace one another.

## 9. Minimal Configuration to Verify Both Outputs

### 9.1. Metrics/Actuator Part

In a Spring Boot project with compatible dependency management, metrics generally rely on Actuator:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>
~~~

When Prometheus is needed, add the registry:

~~~xml
<dependency>
    <groupId>io.micrometer</groupId>
    <artifactId>micrometer-registry-prometheus</artifactId>
    <scope>runtime</scope>
</dependency>
~~~

In a learning environment, expose the needed endpoints:

~~~yaml
# application-dev.yml
management:
  endpoints:
    web:
      exposure:
        include: "health,metrics,prometheus"
~~~

If not using Prometheus, omit `prometheus` from `include`. Secure management endpoints in production environments; `exposure` only controls which HTTP paths are published, whereas authentication/authorization must be configured separately.

### 9.2. Spring Modulith and Tracing Part

If you want module entry spans and Actuator module metadata, you can use the Spring Modulith Insight starter:

~~~xml
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-starter-insight</artifactId>
    <scope>runtime</scope>
</dependency>
~~~

It provides Modulith observability/Actuator support, but **exporting traces** still requires installing a Micrometer Tracing bridge, exporter, and collector config matching the **Spring Boot generation in use**. For example, Spring Boot 3.x typically uses matching Micrometer Tracing + exporter artifacts; Spring Boot 4.x has its own OpenTelemetry starter. Never mix configurations across major versions without checking the BOM.

In a test environment, you can temporarily enable full sampling:

~~~yaml
management:
  tracing:
    sampling:
      probability: 1.0
~~~

Only raise sampling for easier verification; production must account for traffic, cost, data policy, and trace storage capacity. Configuring sampling **does not replace** an exporter and does not expose a trace UI at `/actuator/metrics`.

### 9.3. Recommended Verification Flow

1. Send a request that executes `OrderQuoteService.createQuote(...)` while also passing through at least one public module API instrumented by Modulith.
2. Check `/actuator/metrics/shop.order.quote` after the operation finishes.
3. Locate the corresponding trace in the tracing backend, inspecting spans with module tags and the `quote order` span if instrumented and sampled.
4. Confirm `order.channel` appears in both meter tags and span attributes (if the matching handlers are active).
5. Confirm `operation.reference` is absent from metric tags, yet visible in exported spans when config permits.

## 10. Reading Metrics in Actuator

After invoking `createQuote(...)` at least once:

~~~bash
curl -i http://localhost:8080/actuator/metrics
curl -i http://localhost:8080/actuator/metrics/shop.order.quote
~~~

**Illustrative** Timer response example:

~~~json
{
  "name": "shop.order.quote",
  "measurements": [
    {"statistic": "COUNT", "value": 2.0},
    {"statistic": "TOTAL_TIME", "value": 0.04},
    {"statistic": "MAX", "value": 0.027}
  ],
  "availableTags": [
    {"tag": "module.identifier", "values": ["orders"]},
    {"tag": "order.channel", "values": ["WEB", "MOBILE"]},
    {"tag": "error", "values": ["none"]}
  ]
}
~~~

Values and time units here **only illustrate how to read the response**; Actuator returns `baseUnit` or other fields depending on meter/version and reflects your application's actual measurements. When computing durations, verify the unit before assuming milliseconds.

What to look for:

- `COUNT`: number of samples recorded by the Timer.
- `TOTAL_TIME`: sum of durations for the selected samples.
- `MAX`: maximum duration tracked by the meter over the registry's window/time decay.
- `availableTags`: tag dimensions available for filtering. **`operation.reference` is absent.**

Filtering by a specific channel:

~~~bash
curl -i "http://localhost:8080/actuator/metrics/shop.order.quote?tag=module.identifier:orders&tag=order.channel:WEB"
~~~

Actuator uses the **original Micrometer meter name** in the URL path, not the Prometheus-normalized name. If a metric is missing, verify the operation actually executed and finished, the Registry has a meter handler, the endpoint is exposed, and requests reach the right instance/management port.

### 10.1. Check Real Prometheus Names Before Writing Queries

With the Prometheus registry:

~~~bash
curl -s http://localhost:8080/actuator/prometheus
~~~

Timers may export under Prometheus-convention series such as `shop_order_quote_seconds_count`, `shop_order_quote_seconds_sum`; exact names depend on the registry and base unit. Example assuming the exporter emits these series:

~~~promql
# Operation completion rate, grouped by module and channel.
sum by (module_identifier, order_channel) (
  rate(shop_order_quote_seconds_count[5m])
)
~~~

~~~promql
# Average duration over 5 minutes, in seconds.
sum(rate(shop_order_quote_seconds_sum[5m]))
/
sum(rate(shop_order_quote_seconds_count[5m]))
~~~

This is **illustrative PromQL based on assumed names**. Always inspect actual series/label names on the scrape endpoint or Prometheus UI. If p95/p99 are needed, configure appropriate histograms/percentiles; never take `MAX` in Actuator and call it p95.

## 11. Reading the Same Operation in a Tracing Backend

In Zipkin, Tempo, Jaeger, or an equivalent tool, search for the quote-creation request trace by time and service name. An ideal span tree might look like:

~~~text
Trace: 61ba9472...
└── HTTP POST /orders/quotes
    └── orders module entry
        └── quote order
            └── payments module entry (if operation calls this module)
~~~

In practice, the span count depends on instrumentation. If `quote order` runs inside a module entry span, it can become a child; if it runs outside any active scope, it can become the root span of a new trace.

Check **attributes of the quote span**:

~~~text
module.identifier = orders
order.channel     = WEB
operation.reference = ref-a1   # only if safely sent
~~~

The first two attributes are low cardinality; the last is high cardinality. All three **can** appear on an exported span, whereas the Timer only splits by the first two attributes and other shared tags.

**Parent-child relationships are not guaranteed automatically:** using `@Async`, `Executor`, or a Reactor scheduler can drop the active observation from the new thread. Spring Boot integrates Micrometer Context Propagation; configure or decorate executors and propagate Reactor Context appropriately whenever an asynchronous boundary exists. For durable events or message brokers, protocol-specific trace headers/correlation metadata are also required.

## 12. Common Misconceptions

| Symptom or Claim | Accurate Explanation |
| --- | --- |
| "Every `Observation` definitely becomes a span." | No; you need a tracing handler/bridge, exporter, sampling, and proper instrumentation points |
| "Span backend shows 100 records, so only 100 operations ran." | Not necessarily; a sampler may have kept only a fraction |
| "High-cardinality tags should also be exported to Prometheus for easy search." | No; that easily creates huge numbers of time series and violates classification intent |
| "Low-cardinality keys only exist in metrics." | With Spring Boot/Micrometer tracing, they can also be attached to spans |
| "Everything in `Observation.Context` automatically becomes span tags." | No; handlers/conventions decide which metadata is exported |
| "`module.events.published` is a timer generated from `shop.order.quote`." | No; that is Spring Modulith's event publication counter |
| "Having a module graph guarantees module spans exist." | No; the graph shows dependencies, while spans require execution and observability |
| "Having a trace while logs lack `traceId` means the trace is broken." | It may simply be missing log correlation/MDC or context on the logging thread |
| "A span missing its parent means the module graph is wrong." | Usually check trace context propagation and instrumentation |
| "Any multi-value key is allowed in traces." | Trace backends still have security, retention, and storage cost constraints |

### 12.1. Checking Metadata Safety

Before adding a key, ask:

1. Is the goal dashboard aggregation or investigating individual runs?
2. Is the number of distinct values bounded by an enum/contract?
3. Could the value contain personal data, secrets, or data subject to deletion rules?
4. How long does the tracing/metrics system retain data, and who can access it?
5. If we skip collecting that key, is there a safer alternative such as a synthetic correlation ID or access-controlled audit log?

Information needed to execute business logic must travel via parameters, command/event payloads, or official persistence. Observation context is **not** a place to store essential business state.

## 13. Hands-On Exercise: Proving Separate Metadata Paths

**Problem:** A Spring Boot application has `orders` and `payments` modules; `orders` instruments the `shop.order.quote` operation. There are three channels `WEB`, `MOBILE`, `API`, and each request carries a safe synthetic correlation reference.

Steps:

1. Add Spring Boot Actuator and, if module entry spans are desired, the Spring Modulith Insight starter; configure compatible metrics and tracing exporters.
2. Create the `OrderQuoteService` bean per Section 5. Use only synthetic references like `ref-demo-001` in learning environments.
3. Invoke the operation 5 times: 3 WEB, 1 MOBILE, 1 API. Wait for observations to complete.
4. Query `GET /actuator/metrics/shop.order.quote`; record `COUNT` and `availableTags`, then filter by `order.channel:WEB`.
5. Verify **there is no `operation.reference` in meter tags**.
6. Enable tracing in a test environment with appropriate exporter and sampling. Find a recorded trace and verify `order.channel` alongside `operation.reference` if the backend does not filter that attribute.
7. Lower sampling in the test environment; compare recorded trace counts against metric sample counts. Explain why the numbers can differ.
8. If there are calls over `@Async` or Reactor, proactively test parent/child relationships; apply appropriate context propagation where needed.

Sample reconciliation table:

| Observation | Expectation with Full Infrastructure | Reason |
| --- | --- | --- |
| Timer `shop.order.quote` | `COUNT=5`, assuming no other calls/resets | Meter handler records one sample per completed operation |
| Filter `order.channel:WEB` | `COUNT=3` | Low cardinality splits the meter by channel |
| Tag `operation.reference` on metrics | Does not appear | High cardinality does not become a default metric tag |
| Span `quote order` | Findable when sampled and exporter works | Tracing handler creates the span |
| Attribute `operation.reference` on span | May display depending on configuration | High cardinality is intended for traces |
| Edge `orders → payments` on graph | Unchanged simply by adding observations | Graph represents static dependencies |

**Completion criteria:** you can point out the two metadata sets coming from the same observation; explain export conditions for metrics and traces; never count spans to infer total request volume; never put high-cardinality keys into metric tags; and distinguish custom operations from Modulith's event publication metrics.

## 14. Review Questions

1. Does having an `ObservationRegistry` in Spring Boot guarantee a tracing exporter is present?
2. Why is `module.identifier` suited as a low-cardinality key while `orderId` usually is not?
3. Does `highCardinalityKeyValue("operation.reference", "...")` create a Prometheus series per reference?
4. When `Observation.observe(...)` finishes, what meter type does the default metrics handler typically record?
5. Why can a Timer's `COUNT` be higher than the number of spans found in the tracing backend?
6. Is data in `Observation.Context` automatically exported externally?
7. What is the difference between `module.events.published` and a Timer like `shop.order.quote`?
8. Why might an asynchronous event listener's span not belong to the same trace as the event-publishing request?
9. To inspect one specific request, do you use metrics or traces? To compute p95 latency across millions of requests, which source do you use?

**Suggested answers:** (1) No; separate handlers/bridge and exporter are required. (2) Module identifiers are finite whereas order IDs grow with business volume. (3) Not with the default metrics handler. (4) Timer. (5) Sampling/collectors/instrumentation can drop traces. (6) No; a convention/handler must expose data as appropriate key-values. (7) A counter counting domain event publications differs from a Timer measuring custom operation duration. (8) Trace context was lost or not propagated across the async boundary, or the listener ran in a retry after the original request ended. (9) Traces to investigate a single run; metrics histograms/percentiles for large-scale latency distribution.

## 15. Summary

The **Observation API** lets you instrument a single operation and use multiple handlers to emit observability telemetry. The single most important rule for separating data paths:

~~~text
Observation name + duration + LOW CARDINALITY keys
                │
                ├── Metrics handler  → Timer / meter tags / dashboard
                │
                └── Tracing handler  → Span / attributes / trace backend

HIGH CARDINALITY keys ────────────────→ Trace attributes (if exported)
                                        Not added to default metric tags
~~~

In Spring Modulith, understanding these paths helps you interpret **module entry spans**, read **event publication metrics**, query Actuator, and evaluate context propagation without equating the module graph with runtime activity. Always verify real output in the running application because every export path depends on versions, handlers, sampling, registries, and exporters.

### References

- [Spring Boot — Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html): `ObservationRegistry`, low/high cardinality key-values, context propagation.
- [Micrometer — Observation Components](https://docs.micrometer.io/micrometer/reference/observation/components.html): Context, handlers, timers, spans, and observation lifecycle.
- [Micrometer — Observation Introduction](https://docs.micrometer.io/micrometer/reference/observation/introduction.html): observation API, conventions, and key-value semantics.
- [Micrometer — High Cardinality Tags Detector](https://docs.micrometer.io/micrometer/reference/concepts/high-cardinality-tags-detector.html): cardinality risks when designing metric tags.
- [Spring Boot — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): querying Actuator and exporting data to monitoring systems.
- [Spring Boot — Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html): Micrometer Tracing, sampling, and exporters.
- [Spring Modulith — Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): module entry spans, module metadata, and event publication counters.

> **Version note:** examples target current Spring Boot/Spring Modulith/Micrometer generations; certain handlers, timer configurations, tracing bridges, or exporters differ across major versions. When implementing, consult documentation matching your project's exact version and BOM. This lesson was authored at STEP 4; deep Content QA belongs to a separate step.
