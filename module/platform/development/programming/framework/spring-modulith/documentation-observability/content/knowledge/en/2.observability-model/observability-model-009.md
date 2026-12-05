# Flow from Application Call to Telemetry Collection System

In a Spring Boot application using **Spring Modulith**, you can describe application modules and their dependency relationships with an architectural model. When the system serves real users, however, another set of questions arises: which modules did a request traverse, which step was slow, where did errors happen, and were inter-module events processed?

To answer these questions, the application must emit **telemetry**—data exposing runtime behavior such as metrics, traces, and logs—and deliver that data to systems that collect, store, and query it. This lesson walks through **the entire path from a real call to a dashboard**, highlighting the roles of Spring Modulith Insight, Spring Boot Actuator, Micrometer Observation, tracing, event metrics, exporters, collectors, and context propagation.

> **Version scope:** The dependencies and configuration below illustrate the Spring Boot 3.x ecosystem and compatible Spring Modulith versions. Endpoint names, meter names, automatic instrumentation capabilities, and certain configuration properties may vary by version. Check your project's dependency tree and version-specific documentation.

## 1. What Will You Learn?

By the end of this lesson, you will be able to:

1. Sketch the pipeline **call → instrumentation → Observation → metrics/spans/logs → export → collection system → dashboard**.
2. Distinguish data describing **module architecture** from data describing **runtime calls**.
3. Explain how Micrometer converts an observation into telemetry signals and why not every observation yields metrics, traces, and logs alike.
4. Distinguish Prometheus **scrape/pull** from OTLP **export/push**.
5. Follow both synchronous calls and asynchronous event consumers, including cases where trace context breaks.
6. Verify each link in the chain when dashboards show no data or telemetry misrepresents business behavior.

## 2. The Big Picture

Suppose an e-commerce application has three application modules:

| Module | Primary responsibility | Suggested observation points |
| --- | --- | --- |
| `order` | Receives and saves orders, publishes `OrderPlaced` | HTTP latency, order-creation time, event publication count |
| `inventory` | Checks and reserves stock | Latency, error rate, event processing count |
| `notification` | Sends customer notifications | Delivery count, failure rate, downstream latency |

When a client invokes `POST /orders`, Spring Boot can create an HTTP observation; Spring Modulith Insight can add observability for interactions across application module boundaries; the application can add business observations at critical steps. Data flows to registered handlers and out to different collection systems:

~~~mermaid
flowchart TB
    Req["Client: POST /orders"] --> Call["Spring MVC → order → inventory / event"]
    Call --> Instr["Instrumentation: Spring Boot, Modulith, app code"]
    Instr --> Obs["Micrometer ObservationRegistry"]
    Obs --> MeterH["Metrics ObservationHandler"]
    Obs --> TraceH["Tracing ObservationHandler"]
    Instr -. "Logs at business points" .-> Log["Logs + MDC traceId/spanId if present"]
    MeterH --> Meter["MeterRegistry: Timer, Counter, Gauge"]
    TraceH --> Span["Micrometer Tracing: spans"]
    Meter --> Actuator["/actuator/prometheus"]
    Actuator --> Prom["Prometheus scrape (pull)"]
    Span --> Exporter["OTLP exporter (push)"]
    Exporter --> Collector["OpenTelemetry Collector (optional)"]
    Collector --> TraceDB["Trace backend: Tempo/Jaeger/..."]
    Log --> LogAgent["Log shipper/collector"]
    LogAgent --> LogDB["Log backend"]
    Prom --> Dash["Dashboard / Alert"]
    TraceDB --> Dash
    LogDB --> Dash
~~~

This is a **typical deployment layout**, not a requirement that every system run every component. Prometheus can scrape the application directly. An OTLP exporter can send directly to a tracing backend with an OTLP receiver without a Collector. Logs require their own pipeline; enabling tracing does not automatically ship all logs to the trace backend.

Clarify three distinctions from the start:

- **Module graph / module docs**: which modules exist, which dependencies are allowed, and what the module APIs are. This is primarily **static** knowledge.
- **Instrumentation / Observation**: which operations have measurement hooks when code runs.
- **Exported telemetry**: which data is actually sent, received, stored, and queryable. This is shaped by sampling, exporter settings, scrape intervals, and network errors.

Not seeing an interaction in the tracing UI **does not prove** the interaction did not occur; the call site may lack instrumentation or the trace may have been dropped by sampling.

## 3. Stage 1 — Runtime Execution and Instrumentation

**Instrumentation** wraps an operation to record its start, completion, latency, errors, and contextual metadata. It can come from frameworks, libraries, or custom code:

1. **Spring Boot**: HTTP server/client instrumentation and libraries supporting Micrometer Observation.
2. **Spring Modulith Insight**: observability of application module interactions at boundaries detected by Spring Modulith, when supported by the corresponding version/starter.
3. **Business instrumentation**: custom observations or counters tracking logic such as stock reservation or event handling.
4. **Application logs**: logs explicitly written by developers or libraries at key milestones.

Spring Modulith can generate module graphs/boundary documentation from application structure. Runtime observability adds the view of "modules currently executing," yet **the module graph is not a telemetry stream** and does not prove a module ran. Conversely, seeing a module span in a trace does not replace architectural constraint verification via tests.

Consider these operations:

~~~text
HTTP POST /orders
    |
    v
order.placeOrder()           [instrumented if supported/configured]
    |
    +--> inventory.check()   [synchronous call via module API]
    |
    +--> publish OrderPlaced
             |
             +--> inventory listener   [may run async after commit]
             +--> notification listener
~~~

An internal Java call within the same bean, self-invocation, or code bypassing the appropriate instrumentation/proxy layer may **produce no separate span**. Verify the actual execution point rather than guessing from source diagrams.

## 4. Stage 2 — Micrometer Observation as the Bridge

**Micrometer Observation** models a unit of work uniformly and dispatches lifecycle events to `ObservationHandler` instances registered in `ObservationRegistry`. Metadata can include:

- **Name**: identifies the operation kind, such as `shop.inventory.reserve`.
- **Low-cardinality key values**: attributes with a small distinct value set, e.g., `application.module=inventory`, suitable for metric tags.
- **High-cardinality key values**: attributes with many distinct values, more appropriate for traces when needed and permitted; avoid using them as metric tags.
- **Error, start/stop, context**: tracks how the operation started and ended, and which observation is active.

Example adding a custom observation around stock reservation:

~~~java
package com.example.shop.inventory;

import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import org.springframework.stereotype.Service;

import java.util.UUID;

@Service
public class InventoryService {

    private final ObservationRegistry observations;

    public InventoryService(ObservationRegistry observations) {
        this.observations = observations;
    }

    public void reserve(UUID orderId) {
        Observation.createNotStarted("shop.inventory.reserve", observations)
                .lowCardinalityKeyValue("application.module", "inventory")
                .lowCardinalityKeyValue("operation", "reserve")
                .observe(() -> persistReservation(orderId));
    }

    private void persistReservation(UUID orderId) {
        // Actual stock reservation and business error handling here.
    }
}
~~~

`observe(...)` starts and stops the observation around the callback; if the callback throws an exception, the observation lifecycle records the error per Micrometer semantics. `persistReservation` is a placeholder for real logic, not a solution for transactions, retries, or data consistency.

**Do not blindly wrap every method.** If Spring Modulith or framework instrumentation already measures the same operation, adding another observation creates duplicate spans/timers or unnecessary nesting. Only instrument points that answer concrete operational questions.

### From Observation to Distinct Signals

~~~mermaid
flowchart LR
    O["Observation: inventory.reserve"] --> R["ObservationRegistry"]
    R --> M["MeterObservationHandler"]
    R --> T["TracingObservationHandler"]
    M --> MR["MeterRegistry → Timer/metric"]
    T --> TR["Tracer → Span"]
~~~

Observation start/stop events are translated into telemetry by handlers. Without a meter handler/registry, an observation will not produce meters. Without a tracing bridge/exporter, an observation will not export traces. **Nor does an Observation automatically emit business logs**.

## 5. Stage 3A — Aggregated and Scraped Metrics

Metrics answer time-aggregated questions such as requests per second, listener error rates, average processing time, and p95 latency.

| Meter | Meaning | Example |
| --- | --- | --- |
| **Counter** | Counts occurrences of an event | Number of failed event executions |
| **Timer** | Records execution count and duration | Duration of `inventory.reserve` |
| **Gauge** | Instantaneous value | Number of pending publications, if backed by a status source |
| **DistributionSummary** | Distribution of a non-time quantity | Number of items per order |

The snippet below illustrates counting event-processing outcomes explicitly:

~~~java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;

class EventProcessingMetrics {

    private final MeterRegistry meters;

    EventProcessingMetrics(MeterRegistry meters) {
        this.meters = meters;
    }

    void record(String consumerModule, String outcome) {
        Counter.builder("shop.module.event.processed")
                .tag("consumer.module", consumerModule)
                .tag("outcome", outcome) // success | failure
                .register(meters)
                .increment();
    }
}
~~~

Restrict `consumerModule` to the known module list and `outcome` to a small outcome set such as `success` and `failure`. **Never** use `orderId`, `userId`, email, `traceId`, or exception messages as metric tags. They generate huge numbers of time series and drive up memory and storage overhead.

With `micrometer-registry-prometheus` and Actuator configured, the application exposes metrics at `/actuator/prometheus`. Prometheus actively sends HTTP GET requests to **scrape** that endpoint periodically:

~~~text
Spring Boot application
  └─ MeterRegistry
      └─ /actuator/prometheus  <-- HTTP GET / scrape --  Prometheus
                                                       └─ time series / query / alert
~~~

`/actuator/metrics` lets you inspect meters and spot-check values in Actuator format; it is **distinct** from `/actuator/prometheus`, which formats data specifically for Prometheus scraping.

A timer usually tracks count and total time; computing percentiles with Prometheus histograms requires enabling appropriate distribution histograms. Never assume every timer automatically publishes histogram buckets or supports system-wide p95 queries.

## 6. Stage 3B — Traces and Spans Following a Specific Request

A **trace** represents the instrumented units of work belonging to one request or shared-context operation. A **span** is one timed segment; it has a `spanId`, normally belongs to a `traceId`, and can have parent–child relationships:

~~~text
traceId = 8be3... (illustrative)

HTTP POST /orders                  140 ms
└─ order.placeOrder                105 ms
   ├─ inventory.checkAvailability   30 ms
   └─ persistence.saveOrder         55 ms
~~~

This example shows **instrumented steps**, not fixed span names or timings emitted by Spring Modulith. Summing nested span durations directly can exceed request time due to overlapping intervals.

When a `TracingObservationHandler` is active, Micrometer Tracing converts observations into spans and carries tracing context. With an OpenTelemetry bridge, the exporter ships spans over the configured protocol, typically **OTLP**.

~~~mermaid
sequenceDiagram
    participant U as Client
    participant A as Spring Boot / Modulith
    participant O as ObservationRegistry
    participant T as Tracer / OTLP exporter
    participant C as Collector
    participant B as Tracing backend

    U->>A: POST /orders
    A->>O: HTTP observation start
    O->>T: Start HTTP span
    A->>O: Module observation start
    O->>T: Start module span
    A->>O: Module observation stop
    O->>T: End module span
    A-->>U: HTTP response
    A->>O: HTTP observation stop
    O->>T: End HTTP span
    T-->>C: Export spans via OTLP
    C-->>B: Export to backend
~~~

Key reminder: **ending a span does not mean the backend has received it**. Exporters may batch sends across the network and through a Collector. With sampling, a portion of traces may be dropped to control cost. Even when the backend is empty, business logic may still run normally.

## 7. Stage 3C — Logs as a Separate Pipeline

Logs are written by the application wherever detailed context is needed: business decisions, exceptions, retries, or event states. When the logging framework supports MDC and tracing context is active, logs can include `traceId`/`spanId`:

~~~text
INFO  traceId=8be3... module=order event=OrderPlaced result=published
WARN  traceId=8be3... module=inventory operation=reserve result=retryable-failure
~~~

This is an illustrative log sample; producing similar output requires configuring your logging pattern / structured logging, MDC, and actual context propagation.

~~~text
Application logger
    → stdout / file / structured logs
    → log shipper or collector
    → log backend
    → query by traceId, module, and timestamp
~~~

Enabling an OTLP exporter for traces **does not automatically** ship all logs to the tracing backend. To look up the same transaction in both systems, your log pipeline must preserve correlation fields; if trace context was lost across a thread switch, logs may lose `traceId`.

Log only what is necessary; never write access tokens, passwords, personal data, or sensitive order contents into logs or span attributes. Trace IDs correlate telemetry signals—they are not business idempotency keys.

## 8. Context Propagation Preserves Linkage Across Steps

**Context propagation** carries tracing/observation context across execution boundaries. It directly determines whether a span belongs to the same trace as the originating request.

### Synchronous Calls

If an incoming request carries a W3C `traceparent` header and instrumentation supports it, the server extracts the trace context; child observations on the same execution thread continue the active trace:

~~~text
Request thread [traceId=A]
   order.placeOrder [traceId=A]
       inventory.checkAvailability [traceId=A]
~~~

Having an active context does not mean every Java function becomes a span; instrumentation at measurement points is still needed.

### Asynchronous Listeners After Commit

With `OrderPlaced`, a listener in `inventory` can run on another executor after the order-creation transaction commits:

~~~mermaid
flowchart LR
    Order["Request thread: order, trace A"] --> Event["publish OrderPlaced"]
    Event --> Queue["Executor / task queue"]
    Queue --> Listener["inventory listener"]
    Event -. "Capture / restore tracing context" .-> Listener
~~~

Without context propagation, listener logs can lose the trace ID or start a fresh trace. On supported Spring Framework/Micrometer versions, `ContextPropagatingTaskDecorator` transfers context on **the executor actually running the listener**. If events pass through Kafka/RabbitMQ, producer/consumer instrumentation must inject/extract trace headers.

Distinguish four concepts:

| Concept | What does it solve? | What does it not solve? |
| --- | --- | --- |
| Trace context | Links or correlates spans/logs | Does not guarantee transaction commit |
| Transaction context | Commits/rolls back data within a transaction scope | Does not automatically follow async threads |
| Event ID / idempotency key | Identifies or prevents duplicate processing per business rules | Does not replace the request trace |
| Spring Modulith Event Publication Registry (if configured) | Tracks pending/completed publications and supports reliable event handling | Not a telemetry collector and does not replace metrics/traces |

For async tasks decoupled from the initial request lifecycle, use trace links or business correlation keys instead of assuming an unbroken parent–child span tree. Tracing context neither transfers transactions nor guarantees exactly-once event processing.

## 9. Stage 4 — Exporting Telemetry Out of the Application

Once metrics and spans are generated, verify the **transport mechanisms**, not just instrumentation.

| Property | Metrics with Prometheus | Traces with OTLP |
| --- | --- | --- |
| Source data | MeterRegistry | Tracer/span exporter |
| Transfer point | `/actuator/prometheus` | OTLP receiver endpoint |
| Transfer direction | Prometheus actively scrapes (pull) | Application actively exports (push) |
| Cadence | On scrape schedule | When exporter flushes, usually batched |
| Common storage | Prometheus / compatible backend | Tempo, Jaeger / tracing backend |
| Strongest analysis | Error rates, latency, trends, alerting | Path and errors of a sampled request |

### Role of the OpenTelemetry Collector

The Collector is an optional intermediary that receives, processes, and exports telemetry:

~~~text
OTLP Receiver  →  Processor (batch/filter/transform)  →  Exporter  →  Backend
~~~

A Collector can simplify exporter config inside apps, apply processing policies, and fan out to multiple backends. It **does not infer Spring Modulith's module graph** or understand what `OrderPlaced` means in your business domain. It processes only the attributes and signals sent by instrumentation.

### Illustrative Dependencies and Configuration

Maven example using appropriate version management for Spring Boot and Spring Modulith:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.modulith</groupId>
        <artifactId>spring-modulith-starter-insight</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>
    <dependency>
        <groupId>io.micrometer</groupId>
        <artifactId>micrometer-registry-prometheus</artifactId>
    </dependency>
    <dependency>
        <groupId>io.micrometer</groupId>
        <artifactId>micrometer-tracing-bridge-otel</artifactId>
    </dependency>
    <dependency>
        <groupId>io.opentelemetry</groupId>
        <artifactId>opentelemetry-exporter-otlp</artifactId>
    </dependency>
</dependencies>
~~~

Some starters already pull in transitive dependencies, so inspect your dependency tree to avoid redundant declarations. **Development environment** configuration example:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,metrics,prometheus
  tracing:
    sampling:
      probability: 1.0
  otlp:
    tracing:
      endpoint: http://localhost:4318/v1/traces
~~~

In this example:

- The Prometheus registry and Actuator endpoint are prerequisites for Prometheus-format scraping.
- `sampling.probability: 1.0` captures every trace during lab exercises; **production** usually tunes this for traffic and cost policies.
- The OTLP/HTTP endpoint is where the exporter pushes traces, assuming a receiver listens at that address. Adding configuration without running the Collector/backend will still yield no visible traces.
- You can expose `/actuator/modulith` when supported by your dependencies and version to inspect application module metadata; that endpoint is **not** a metrics or trace export endpoint.

Actuator endpoints must be protected with authentication/authorization or network restrictions, especially in production.

## 10. Following One Transaction Across the Entire System

Scenario: a customer places an order successfully, HTTP returns `201`, yet `inventory`'s stock-reservation task fails after commit.

~~~mermaid
sequenceDiagram
    participant Client
    participant Order as order
    participant Inventory as inventory listener
    participant Obs as Micrometer
    participant Prom as Prometheus
    participant Trace as Tracing backend

    Client->>Order: POST /orders
    Order->>Obs: HTTP + order observations
    Order->>Order: Save, publish OrderPlaced, commit
    Order-->>Client: 201 Created
    Note over Order,Inventory: Listener may run async after commit
    Order-->>Inventory: OrderPlaced
    Inventory->>Obs: inventory processing observation
    Inventory->>Inventory: reserve → exception
    Inventory->>Obs: Record error, stop observation
    Note over Obs,Prom: Prometheus scrapes MeterRegistry via endpoint
    Note over Obs,Trace: Tracing exporter sends spans via OTLP pipeline
~~~

The last two notes intentionally contrast **Prometheus scraping** with **tracing export**. `ObservationRegistry` does not actively push HTTP requests to Prometheus or the tracing backend.

Signals to cross-check:

| Layer | Evidence to look for | Meaning and limitations |
| --- | --- | --- |
| HTTP | Status `201`, latency, HTTP span | Request succeeded per HTTP contract; **does not prove** post-commit listener succeeded |
| `order` | Event-publication observation/logs | Order creation was instrumented; confirm publication/commit via real data |
| Publication registry (if enabled) | Pending, completed, failed publications | Reveals event lifecycle; does not replace stock reservation state |
| `inventory` | Error timer/counter, exception logs, listener span | Listener executed and failed; counts may include retries |
| Prometheus | Rising error rate, latency shifts | Shows trends; does not directly identify which order ID failed |
| Trace backend | Recorded/sampled spans and step timings | Shows a concrete path; may omit async branches |
| Business database | Order and reservation state | Ultimate proof of business outcome |

A healthy-looking HTTP dashboard can still hide a broken post-commit event flow. Therefore, maintain **dedicated metrics/traces/logs on consumers**, and when high reliability is required, reconcile publications against actual business state.

## 11. Verifying the Pipeline Stage by Stage

Never assume all observability works simply because dependencies exist in Maven. Verify end-to-end from source to destination.

| Stage | How to verify | Expected result |
| --- | --- | --- |
| Call → observation | Trigger an instrumented API; inspect logs or local meters | Operation is recorded |
| Observation → meter | Inspect `/actuator/metrics` | Relevant meter appears after the operation runs |
| Meter → scrape endpoint | Inspect `/actuator/prometheus` | Output appears in Prometheus format |
| Scrape → Prometheus | Check scrape target and query real metrics | Target is up, time series advance |
| Observation → span | Verify tracing bridge, sampler, and hook | Spans appear for sampled requests |
| Span → OTLP receiver | Check endpoint, connectivity, collector logs/metrics | Receiver accepts payloads or logs specific errors |
| Collector → tracing backend | Query by trace ID / timestamp | Spans appear after expected export delay |
| Log → log store | Query by trace ID or correlation key | Logs preserve linking fields |
| Event → consumer | Trigger both success and failure in tests | Metrics, logs, publication state, and business state match reality |

Example local commands:

~~~bash
curl http://localhost:8080/actuator
curl http://localhost:8080/actuator/metrics
curl http://localhost:8080/actuator/prometheus
~~~

If `/actuator/prometheus` returns `404`, the registry may be missing, the endpoint unexposed, or versions mismatched. If the endpoint works yet your custom meter is absent, trigger the operation first: many meters are only registered on first execution.

To query Prometheus, use the meter names **actually exported**. For instance, a timer may expose counts as `*_seconds_count` and total duration as `*_seconds_sum`. Illustrative conceptual query once metric names are verified:

~~~promql
sum(rate(shop_inventory_reserve_seconds_count[5m]))
~~~

This is an **illustrative** metric name, not a default Spring Modulith name. Exact naming, suffixes, tags, and histograms depend on the registry and configuration. `histogram_quantile` queries are meaningful only when matching histogram buckets are actually exported.

## 12. When Telemetry Is Missing: Where to Look?

| Symptom | Possibilities to check | Next step |
| --- | --- | --- |
| No new meters | Uninstrumented, observation never ran, missing handler/registry | Trigger the business path; inspect registry and meters in the app |
| Visible in `/actuator/metrics` but missing in Prometheus | Wrong Prometheus registry, endpoint, or scrape target | Check `/actuator/prometheus`, scrape target, and access permissions |
| Metrics present, traces missing | Missing tracing bridge, sampling, exporter, or receiver error | Inspect tracing config, sampler, OTLP path, and backend |
| Only HTTP spans, missing module spans | Modulith integration disabled or call outside instrumented scope | Check starter, proxies, call sites, and versions |
| Spans break at listener | Context not propagated across executor/broker | Check actual executor and context inject/extract mechanics |
| Collector receives spans, backend is empty | Collector exporter pipeline error, auth, or backend rejection | Inspect Collector receiver/processor/exporter and backend logs |
| Traces exist, logs lack `traceId` | MDC or log pattern/pipeline missing fields | Inspect logging config and propagation across the pipeline |
| Metrics explode in series count | User ID, order ID, or dynamic values used as tags | Replace tags with bounded value sets |
| HTTP succeeds, listener fails | Async post-commit processing | Instrument consumer separately and check publication/business state |

Diagnose in the **order data travels**: if the app has not created meters/spans, check instrumentation; if the app created them yet the Collector does not receive them, check exporters/networking; if the Collector receives them yet dashboards are empty, check the backend/queries.

## 13. Self-Verification Lab Exercise

Create an example with at least two modules, one synchronous inter-module API call, and one asynchronously processed event.

1. **Define the business flow:** sketch `order`, `inventory`, the `OrderPlaced` event, and the listener point that may run post-commit.
2. **Add measurement points:** use built-in instrumentation and add an `Observation` if needed. Use only bounded-cardinality labels.
3. **Send a request:** record the timestamp, HTTP status, and a test correlation key. Locate the meters in Actuator.
4. **Verify Prometheus:** inspect `/actuator/prometheus`, check the scrape target, and query the execution rate of an operation. Compare against actual processed counts.
5. **Verify tracing:** inspect HTTP spans and module-boundary spans; explain which steps lack spans and how sampling applies.
6. **Verify async:** trigger the listener; check whether trace ID/logs link to the original request or require propagation/correlation IDs.
7. **Inject controlled test failures:** make the listener throw an exception; compare error metrics, logs, publication state (if configured), and business database state.
8. **Break one collection link deliberately:** temporarily point to a wrong OTLP endpoint or pause scraping in tests; observe symptoms, fix it, and verify data returns.

At the end, compile a table with **signals emitted**, **what the observability stack showed**, **valid conclusions**, and **things that still cannot be concluded**.

### Self-Check Questions

1. Why can `/actuator/prometheus` have metrics while the tracing backend remains empty?
2. What is the fundamental difference between Prometheus scraping and an OTLP exporter?
3. Is the absence of an `inventory` span sufficient to prove that module did not run?
4. Why can an event consumer fail after HTTP returns `201`?
5. Can `traceId` replace an idempotency key for retries?
6. When should you investigate context propagation versus missing instrumentation?
7. A Collector receives spans yet the backend displays no traces: which stages must you check?

## 14. Summary

Observability in Spring Modulith is **a data processing and transport pipeline**:

**Application call → HTTP/module/event instrumentation → Micrometer Observation → meters/spans/logs → exposition or exporter → scraper/collector → backend → queries and alerts.**

The module graph defines **intended** boundaries; Actuator, Micrometer, and tracing show **measured** behavior; exporters and collectors carry telemetry to analysis tools; logs and business state help interpret incidents. Understanding every stage—for both synchronous calls and asynchronous events—lets you pinpoint missing telemetry and use operational signals to validate modular architecture with solid evidence.
