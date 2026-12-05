# Distinguishing Observation, Meter, Span, and Trace

## 1. Why Must We Distinguish These Four Concepts?

In a Spring Boot application organized with **Spring Modulith**, architecture documentation can tell us which application modules exist and which module depends on which. However, when the system is running, we also need to know: which operations were actually called, how long they took, where errors occurred, and which modules a request traversed. This is the realm of **observability**.

Micrometer and Spring Boot's observability ecosystem use four concepts that frequently appear side by side:

- **Observation**: a way to mark and track an operation at the source-code level; an observation's data can be consumed by multiple handlers.
- **Meter**: an instrument that measures and aggregates quantitative metrics, such as execution count or processing duration.
- **Span**: a unit of work with start/end timestamps and tracing context.
- **Trace**: a chain or tree of linked spans describing the journey of a request or processing flow.

For example, when the `ordering` module calls the `inventory` module to reserve stock, we can wrap the reservation operation in an observation. If the corresponding handlers are configured, that observation can emit a **metric** for duration and a **span** describing the specific call. That span can become part of the **trace** handling the order request.

> **Core takeaway:** Observation is the instrumentation API for an operation; Meter serves statistical aggregation; Span records one concrete unit of work; Trace connects causally related units of work. The four concepts are not four different names for the same data.

## 2. Quick Comparison Table

| Concept | Nature | Scope / Lifecycle | Typical Information | Best Answers Question |
| --- | --- | --- | --- | --- |
| **Observation** | Micrometer API/lifecycle for observing an operation | One operation `start`ed, recording context/events/errors, then `stop`ped | Observation name, key-values, errors, events, scope | "Where in code should we instrument to emit observability data?" |
| **Meter** | Measurement/aggregator inside `MeterRegistry` | Usually long-lived, accumulating across many invocations | Counter, Timer, Gauge, DistributionSummary; name and tags | "Which module has more errors?", "Is p95 latency rising?" |
| **Span** | Record of one unit of work in a tracing system | One specific execution, with start/end | `traceId`, `spanId`, parent, duration, attributes, events, error/status | "Which operation made this execution slow?" |
| **Trace** | Collection of related spans, usually sharing `traceId` | Journey of a request/workflow | Span tree, parent-child links, ordering, and timing | "Which modules or services did this request pass through?" |

Do not confuse a **Meter** (the measurement object inside Micrometer) with a **metric sample/time series** (numbers exported by a registry or monitoring backend). A single Timer may be updated thousands of times, whereas each span represents one specific execution.

## 3. Observation: The Shared Instrumentation Point for Metrics and Tracing

### 3.1. How Does Observation Work?

Micrometer Observation provides `ObservationRegistry`, `Observation`, contexts (`Observation.Context`), conventions, and `ObservationHandler`s. A typical observation lifecycle is:

1. Create an observation with a stable name and registry.
2. Start tracking via `start()` or `observe(...)`.
3. Attach key-values, record events or errors as needed; optionally open a `Scope` to place the observation in the current context.
4. End via `stop()`, or let `observe(...)` close the lifecycle automatically.

Handlers registered with the registry are notified of that lifecycle. A **meter handler** can update a Timer or Counter; a **tracing handler** can create and finish a span. An Observation **does not guarantee** both metrics and spans are produced: the outcome depends on registered handlers, registries, tracers, and application configuration.

```mermaid
flowchart LR
    A["Application code<br/>ordering → inventory"] --> B["Micrometer Observation<br/>start / scope / error / stop"]
    B --> C["Meter ObservationHandler"]
    B --> D["Tracing ObservationHandler"]
    C --> E["MeterRegistry<br/>Timer / Counter / tags"]
    D --> F["Span<br/>traceId + spanId + attributes"]
    F --> G["Trace<br/>related spans"]
    E --> H["Actuator / Prometheus<br/>charts, alerts"]
    G --> I["Tracing backend<br/>Tempo / Jaeger / Zipkin"]
```

The diagram shows **configurable branches**, not an assertion that Spring Boot always generates both telemetry types for every observation. Metrics and traces are usually exported through separate pipelines.

### 3.2. Example Creating an Observation in Spring Boot

Suppose the `checkout` application module calls a payment port. We instrument the operation boundary to get consistent names and labels:

```java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import org.springframework.stereotype.Service;

@Service
public class CheckoutService {

    private final ObservationRegistry observationRegistry;
    private final PaymentPort paymentPort;

    public CheckoutService(ObservationRegistry observationRegistry,
                           PaymentPort paymentPort) {
        this.observationRegistry = observationRegistry;
        this.paymentPort = paymentPort;
    }

    public void submit(String orderId) {
        Observation.createNotStarted("checkout.payment", observationRegistry)
                .contextualName("checkout authorize payment")
                .lowCardinalityKeyValue("module", "checkout")
                .lowCardinalityKeyValue("operation", "authorize")
                .observe(() -> paymentPort.authorize(orderId));
    }

    public interface PaymentPort {
        void authorize(String orderId);
    }
}
```

In this example:

- `checkout.payment` is the stable **observation name**, shared across invocations.
- `module=checkout` and `operation=authorize` are labels with few possible values, making them suitable as metric tags.
- `observe(...)` wraps a single execution, manages the observation lifecycle, and records exceptions if the operation fails.
- If metrics are integrated, a duration measurement can be exported with those tags; if tracing is integrated, a corresponding span can be created.

Avoid manually creating another `Timer` and separate span for the same operation if Observation is already instrumented by suitable handlers, as that can double-count measurements or produce redundant spans.

### 3.3. Low Cardinality and High Cardinality

Observation distinguishes two kinds of key-values:

| Type | Reasonable Examples | How to Use |
| --- | --- | --- |
| **Low cardinality** | `module=checkout`, `operation=authorize`, `outcome=success/failure` | Bounded number of label combinations; suitable for metric tags and can also appear on spans |
| **High cardinality** | Per-execution reference ID with many distinct values | Can be useful as span attributes if the tracing handler supports it; **should not be used as metric tags** |

If you attach `orderId`, `userId`, full URLs containing IDs, or timestamps as Timer labels, the metrics backend can generate a huge number of time series, consuming memory and storage cost. For trace attributes as well, filter out personal data, tokens, and sensitive fields; high cardinality is not a license to record everything.

Additionally, `Observation.Scope` sets the active observation on the current execution thread. When crossing to another thread or message broker, the active scope is **not automatically** carried along; this is why context propagation is needed later.

## 4. Meter: Measuring Trends and Operational Health

### 4.1. Common Meter Types

Micrometer Metrics manages meters via `MeterRegistry`. Each meter is identified by a name and tag set, and collectors such as Prometheus scrape measurements from the registry through the corresponding integration.

| Meter | Meaning | Example in a Modulith Application |
| --- | --- | --- |
| `Counter` | Monotonically increasing count | Number of failed payments, number of events processed |
| `Timer` | Invocation count and duration distribution/statistics | Duration of `inventory.reserve`, duration of event handler execution |
| `Gauge` | Value measured at the time of observation | Number of pending publications, queue size |
| `DistributionSummary` | Distribution of non-time measurements | Event payload size or row count in a batch |

Depending on the registry and distribution configuration, a Timer can provide count, total duration, max, histograms, or percentiles. **p95 does not appear automatically in every system**: you must enable appropriate statistics or run histogram queries in a supporting backend.

### 4.2. Example Recording Meters Directly

When you only need a count or statistic that does not fit neatly into an observation lifecycle, you can use the metrics API directly:

```java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

public class PaymentMetrics {
    private final Counter failedPayments;
    private final Timer authorizationTimer;

    public PaymentMetrics(MeterRegistry registry) {
        this.failedPayments = Counter.builder("checkout.payment.failed")
                .tag("module", "checkout")
                .register(registry);

        this.authorizationTimer = Timer.builder("checkout.payment.duration")
                .tag("module", "checkout")
                .register(registry);
    }

    public void recordFailure() {
        failedPayments.increment();
    }

    public void timeAuthorization(Runnable action) {
        authorizationTimer.record(action);
    }
}
```

This snippet illustrates **alternative or supplemental instrumentation for a different case**; avoid both measuring `checkout.payment` via an Observation handler and recording a manual Timer for the exact same scope without deliberate reason. Metric names, tag sets, and export mechanisms should follow project conventions.

### 4.3. What Can a Meter Answer and What Can It Not?

If over 15 minutes we see errors from `inventory` rising and high-percentile processing latency climbing, metrics reveal an **anomalous trend** and trigger alerts. Yet a Timer value does not disclose which specific request was slow, which method called it beforehand, or which step blocked it. Investigating a single execution requires spans/traces or other correlation data.

**Metrics do not equal tracing.** An application can record comprehensive Timers/Counters without emitting a single trace; conversely, tracing can operate even if no meter exists for a specific operation.

## 5. Span: A Granular Observable Execution Step

A **span** typically represents a unit of work with a start and end time: receiving an HTTP request, executing a business command, querying a database, calling an external HTTP service, or running an event listener. Typical span fields include:

- `traceId`: identifier of the trace the span belongs to.
- `spanId`: unique identifier of the span within the trace.
- `parentSpanId`: parent span, if any; helps reconstruct the work tree.
- Name, start/end time, duration, attributes, events, and error/status info depending on instrumentation.
- Span context can be **propagated** so subsequent operations continue the same trace.

Example of a span with **illustrative** data:

```text
name          = inventory.reserve
traceId       = 4bf92f3577b34da6a3ce929d0e0e4736
spanId        = 00f067aa0ba902b7
parentSpanId  = 7d3a2f29e0c9f111
duration      = 84 ms
attributes    = {module: "inventory", operation: "reserve"}
```

Two calls to `inventory.reserve` may update **the same Timer**, whereas each call gets its **own span** if traced and selected by sampling. A span can also have child spans: `inventory.reserve` calls the database and child spans represent the queries.

A span is the small building block for investigating latency and errors; by itself, it does not describe the request's full journey.

## 6. Trace: A Journey Across Multiple Spans

A **trace** is a collection of spans linked by tracing context, typically sharing a `traceId`. Parent-child relationships show where operations originated; timestamps show order and overlap. A trace does not have to be a straight line, nor does it always begin at HTTP.

Suppose an order is processed along this flow:

```mermaid
flowchart TD
    A["HTTP POST /orders<br/>server span"] --> B["ordering.placeOrder<br/>internal span"]
    B --> C["inventory.reserve<br/>internal span"]
    C --> D["database UPDATE stock<br/>client span"]
    B --> E["publish OrderPlaced<br/>producer/internal span"]
    E -. "if context is propagated" .-> F["notification.onOrderPlaced<br/>consumer span"]
```

If tracing and propagation are configured at every point, the spans above can share a trace ID while each keeps its own span ID. When events are processed asynchronously after commit or via a broker, **do not assume** the listener continues the original trace: you need proper context propagation/restoration. Some systems choose to start a new trace and record a **span link** to represent the asynchronous relationship; the approach depends on libraries, architecture, and sampling policy.

Traces let you compare durations across steps, for instance: total request 900 ms, `inventory.reserve` taking 650 ms, database query taking 620 ms. This gives a concrete investigation lead that `ordering`'s p95 metric alone cannot show.

**Note:** Not every span is exported. Sampling may retain only a subset of traces; missing instrumentation can leave "gaps" in the tree. A trace missing a span does not prove the corresponding operation never ran.

## 7. How the Four Concepts Work Together in Spring Modulith

With Spring Modulith, the **application module** is the unit for organizing and enforcing logical boundaries inside a monolith. Documentation/module graph generation describes **designed structure and dependencies**; runtime observability provides evidence of **execution paths**.

A typical workflow:

1. From the module graph, verify that `ordering` is permitted to interact with `inventory`'s published API.
2. Instrument interactions at module boundaries, either through Spring Modulith observability or Micrometer Observation at key business points.
3. Monitor Timers/Counters to spot latency or error rates across low-cardinality labels.
4. When an anomaly occurs, open a representative trace to inspect spans and pinpoint which work consumed time or raised errors.
5. Cross-check runtime findings against module structure and architecture tests to spot invalid dependencies or unintended interactions.

Spring Modulith can observe interactions at application module boundaries when integrated and configured appropriately. **The exact scope of framework-generated spans/metrics depends on version and active instrumentation**: not every method call inside a module automatically emits a span, and actual metric/span names should be verified in the running application.

| Question to Answer | Appropriate Signal |
| --- | --- |
| "Is `ordering` architecturally allowed to depend on `inventory`?" | Module graph, dependency rules, and Spring Modulith architecture tests |
| "Is the error rate calling `inventory` rising during peak hours?" | Counter/Timer or metrics tagged by module, operation, and outcome |
| "Why was order request X slow?" | Trace of the request, inspecting spans and step durations |
| "Which database call triggered the error?" | Corresponding span, error attributes, and logs with correlation ID |
| "Was the event published and completely processed by listeners?" | Event publication/handler state, event processing metrics, logs; traces assist investigation when propagated |

An event publication persisted for durable processing **does not automatically equal** a span or a metric. Use Spring Modulith's publication tracking mechanism to verify processing status; use traces to analyze execution flow; and use metrics to monitor trends.

## 8. Observing via Spring Boot Actuator and a Tracing Backend

### 8.1. Required Components

Depending on the Spring Boot version, an observability setup typically includes:

- **Spring Boot Actuator**: provides metrics/observation infrastructure and management endpoints like `/actuator/metrics`.
- **Micrometer metrics registry** matching your collector (such as a Prometheus registry): provides the metrics export path.
- **Micrometer Tracing bridge** and matching exporter (such as OpenTelemetry/OTLP): creates and sends spans to a tracing backend.
- **Spring Modulith observability** if you want to observe the module interactions supported by that integration; still verify instrumentation and sampling conditions.

Having Actuator or creating an `Observation` **is not enough** to conclude spans are reaching a tracing system. The tracing bridge, exporter, endpoint, and sampling each play distinct roles.

### 8.2. Reference Actuator and Sampling Configuration

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health, metrics, prometheus
  tracing:
    sampling:
      probability: 1.0
```

The configuration above is **illustrative for a test environment**: a Prometheus registry must be present for `/actuator/prometheus` to exist. `probability: 1.0` keeps all traces during learning/testing, whereas in production you should pick a sampling rate based on traffic, cost, and operational needs. Your tracing backend/exporter and span destination must be configured according to your stack; no default Actuator endpoint replaces a trace viewer.

Check metrics:

```bash
curl http://localhost:8080/actuator/metrics
curl http://localhost:8080/actuator/metrics/checkout.payment
curl http://localhost:8080/actuator/prometheus
```

`/actuator/metrics` lists meters currently in the registry; `/actuator/metrics/{name}` returns details for a registered name. `checkout.payment` appears only if the corresponding instrumentation/handler actually created a meter with that name. Prometheus names may be normalized and suffixed by measurement type; never assume series names are identical to observation names.

To view **traces**, trigger a request, look up the `traceId` in logs configured with correlation or directly in your tracing backend, then open the trace and inspect its spans. Backends like Tempo, Jaeger, or Zipkin support this workflow, depending on your deployment.

### 8.3. Verifying with a Concrete Scenario

Example order placement traversing `ordering → inventory`:

1. Send multiple valid requests and a few intentional error requests to generate telemetry.
2. Open `/actuator/metrics` to confirm the call-count/duration meters are registered; inspect tags and values after sending requests.
3. Open a sampled trace; check `traceId`, span names, parent/child relationships, and execution durations.
4. If there is an asynchronous event listener, verify whether the listener continues the trace or creates a span link as designed.
5. Compare module/operation names in runtime telemetry against the module graph. If expected data is missing, verify whether that point was actually instrumented.

A metric may show `inventory` is slow across the board, while a trace provides a concrete example of the path and offending step. The two signals complement each other.

## 9. Context Propagation: Preventing Broken Traces

**Context propagation** carries tracing/observation context across execution boundaries. Information such as the trace ID, active span ID, and baggage (when used) must be transferred to where work resumes and restored into the right scope. Merely copying a `traceId` string for logging **does not automatically create** parent/child relationships between spans.

Common situations that break context:

- Using `@Async`, `Executor`, `CompletableFuture`, or spawning a new thread without context capture/restore.
- Switching into a Reactor/reactive pipeline without configuring runtime-compatible propagation.
- Publishing events through a queue/broker without injecting trace context into message headers or extracting it at the consumer.
- Spring Modulith listeners running asynchronously or post-transaction, after the original processing scope has ended.

Depending on your stack, you can use **Micrometer Context Propagation**, appropriate wrappers/task decorators, Spring observability support, or messaging client instrumentation to transfer context. Across HTTP/message boundaries between processes, W3C Trace Context (e.g., the `traceparent` header) is a standard mechanism. Exact configuration depends on libraries and versions; verify on a real trace.

**Baggage** carries extra contextual data across steps, but it does not replace span attributes, does not propagate everywhere by default, and must be bounded by privacy policies. Never place passwords, access tokens, or personal data in baggage.

## 10. Common Interpretation and Operational Mistakes

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Timer metrics exist, but no traces | Missing tracing bridge/exporter; dropped by sampling; backend not receiving; operation lacks a tracing handler | Check tracing config, span export, sampling, and a test request |
| Traces exist, but expected metrics are missing | Missing meter handler/registry; metric not yet emitted; endpoint not exposed; wrong meter name | Check `/actuator/metrics`, registry, name/tags, and test traffic |
| Trace stops before the event listener | Context not propagated across async/event/broker; listener runs on separate thread | Check context in producer/consumer and capture/extract mechanism |
| Metrics consume high memory or create too many series | Tags contain IDs, dynamic URLs, or near-unique values | Audit low-cardinality keys and bound label value sets |
| Duration or call count is counted twice | Double instrumentation via both an Observation handler and a manual Timer | Inventory all instrumentation points and unify conventions |
| Trace is missing several processing steps | Uninstrumented, proxy bypassed, sampling, exporter error, or scope not held | Verify each instrumentation point and trace context during execution |
| Trace shows the "right" path, yet boundary violations are suspected | Traces only record instrumented paths and do not prove all static dependencies are valid | Inspect the module graph and run architecture rule tests independently |

In operations, set **metric alerts** for trends, use **traces** to isolate executions, use **logs with correlation IDs** to read error details, and use **Spring Modulith architecture tests** to enforce module boundaries. Each source of evidence has its own limits.

## 11. Remembering Through a Concrete Scenario

An order API's latency rises from a few hundred milliseconds to several seconds:

- **Observation**: code instrumented around `ordering.placeOrder` and `inventory.reserve` serves as a unified telemetry emission point.
- **Meter**: a Timer shows the p95 of `inventory.reserve` climbing over time with `module=inventory`, establishing scope and trend.
- **Span**: in a specific slow request, the `inventory.reserve` span is unusually long and contains a database child span taking most of that time.
- **Trace**: places that span inside the `HTTP → ordering → inventory → database` journey, revealing relationships between operations and the primary culprit step.

When modules interact via asynchronous events, verify propagation and event-processing status before assuming all steps sit in a single trace. Equally, observed traces never replace verifying module dependencies from Spring Modulith's structure.

**Mental model to keep:** mark **one operation** with an Observation; aggregate **many operations** with a Meter; inspect **one execution step** with a Span; reconstruct **one processing journey** with a Trace.
