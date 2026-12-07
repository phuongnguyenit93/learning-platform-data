# Attributes and Context When Recording Measurements

In the OpenTelemetry Metrics API, a measurement can carry **attributes** and **Context**. Attributes describe the measurement so the backend can group and aggregate data, such as HTTP method, route template, or operation type. Context carries the current execution context, typically including the active span and Baggage. These two serve distinct purposes: attributes define metric data dimensions, while Context helps the SDK correlate measurements with execution context—for instance, creating exemplars with trace/span IDs when supported by the pipeline.

In the `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY` module, Java/Spring Boot applications need to record metrics with useful dimensions while retaining the ability to link measurements to corresponding traces. This article covers selecting attributes, passing Context when recording Counter/Histogram/UpDownCounter, how the current Context is used, handling asynchronous boundaries, and considerations around cardinality, Baggage, and sensitive data.

## 1. Distinguishing Attributes, Resource, and Context

Three concepts frequently appear alongside a measurement, each with a separate role:

| Component | Question Answered | Example |
|---|---|---|
| Resource attributes | Which entity emits the telemetry? | `service.name=checkout-api`, `service.version=2.8.0` |
| Measurement attributes | Which group of operations does the measurement belong to? | `http.request.method=GET`, `http.route=/orders/{orderId}` |
| Context | In which execution context was the measurement recorded? | Current active span, Baggage attached to Context |

Resource usually stays stable over the process lifetime. Measurement attributes can vary per operation but should have a controlled set of values. Context is an internal cross-cutting structure; it is not a set of metric dimensions and is not automatically converted into attributes.

For example, `service.name=checkout-api` identifies the service emitting the metric. `http.request.method=GET` and `http.route=/orders/{orderId}` classify the request. Context may contain the server span handling that request, giving the SDK an opportunity to attach trace-linked exemplars.

## 2. Attributes Describe and Group Measurements

Attributes are a set of typed key-value pairs. In OpenTelemetry Java, create them using `Attributes` and corresponding `AttributeKey` instances:

```java
Attributes requestAttributes = Attributes.of(
    AttributeKey.stringKey("http.request.method"), "GET",
    AttributeKey.stringKey("http.route"), "/orders/{orderId}",
    AttributeKey.stringKey("app.request.class"), "interactive"
);
```

Keys should follow Semantic Conventions when standard attributes exist. For example, HTTP method and route template allow metrics to be interpreted consistently across services. Custom attributes should use a clear namespace such as `app.*` to avoid collisions with conventions or other instrumentations.

### 2.1. Choosing the Right Data Type

| Type | AttributeKey | Example |
|---|---|---|
| String | `AttributeKey.stringKey(...)` | `http.request.method=GET` |
| Integer | `AttributeKey.longKey(...)` | `retry.count=2` |
| Floating-point | `AttributeKey.doubleKey(...)` | `cache.hit_ratio=0.95` |
| Boolean | `AttributeKey.booleanKey(...)` | `feature.enabled=true` |

Keep data types consistent for the same key. Do not record the string `"2"` at one place and the integer `2` at another; backends may treat them as two different data types or reject schema-violating data.

### 2.2. Attributes Determine Cardinality

Every attribute combination can create a separate time series. If a metric has `method`, `route`, and `outcome` dimensions, the number of series depends on the value combinations across those three dimensions. Adding nearly unique IDs can cause series count to grow with every request.

Prefer:

- HTTP methods from a small value set.
- Route templates instead of actual URLs.
- Stable operation names.
- Outcomes or status classes with finite value sets.
- Region, worker pool, or request class when there is a clear operational need.

Avoid `request.id`, `trace.id`, `user.id`, email, order ID, query strings, and payload contents as metric attributes. Those values can be helpful in traces or logs under appropriate policies, but are generally unsuitable as metric dimensions.

## 3. Context Carries Execution Context

OpenTelemetry `Context` is an immutable structure carrying cross-cutting data along an execution path. When tracing is enabled, the current Context typically contains the active span. It can also carry Baggage or values attached by instrumentation.

```java
Context context = Context.current();
Span currentSpan = Span.current();
```

`Context.current()` reads the active context on the current execution path. `Span.current()` retrieves the span bound to that context. These calls do not create new spans and do not add attributes to metrics.

A Context can be made current within a scope using `makeCurrent()`:

```java
Span span = tracer.spanBuilder("order.submit").startSpan();
try (Scope scope = span.makeCurrent()) {
    processOrder();
} finally {
    span.end();
}
```

When recording a measurement inside this scope, the API can use the current Context if you call an overload without an explicit Context parameter. Closing the `Scope` restores the prior Context.

## 4. Recording Measurements with Attributes and Context

Synchronous instruments such as Counter, UpDownCounter, and Histogram provide overloads accepting attributes and Context. Example with `LongCounter`:

```java
LongCounter requests = meter.counterBuilder("app.http.requests")
    .setDescription("Number of HTTP requests processed")
    .setUnit("{request}")
    .build();

Context measurementContext = Context.current();
requests.add(1, requestAttributes, measurementContext);
```

With Histogram, you can record duration and pass the same context:

```java
DoubleHistogram duration = meter.histogramBuilder("app.http.request.duration")
    .setDescription("HTTP request processing duration")
    .setUnit("s")
    .build();

duration.record(elapsedSeconds, requestAttributes, measurementContext);
```

With UpDownCounter:

```java
LongUpDownCounter inFlight = meter
    .upDownCounterBuilder("app.http.requests.in_flight")
    .setDescription("Number of HTTP requests currently being processed")
    .setUnit("{request}")
    .build();

inFlight.add(1, requestAttributes, measurementContext);
```

Context is passed with the measurement so the SDK can leverage it during processing, such as for exemplar sampling. It does not turn `trace_id` or `span_id` into regular metric attributes. If you do not need to select a specific context, you can use the overload without a Context parameter; the API uses the current Context per the instrument's contract.

## 5. Exemplars Link Metrics to Traces

An exemplar is a representative measurement sample attached to metric data. When supported by the exemplar filter and pipeline, the SDK can retain linking metadata, typically including the measured value, timestamp, and trace/span ID from Context. Backends can display exemplars so operators can jump from an anomalous metric to a specific trace.

For example, a dashboard shows a spike in the request latency histogram. An exemplar with a trace ID allows opening the trace of a representative request to inspect which service or dependency slowed down the operation.

```mermaid
flowchart TD
    A[Request starts] --> B[Current span in Context]
    B --> C[Record histogram with attributes and Context]
    C --> D[SDK aggregation and exemplar filter]
    D --> E[Metric datapoint plus exemplar when selected]
    E --> F[Collector / metrics backend]
    F --> G[Metric chart]
    G --> H[Open linked trace]
```

An exemplar is not a full trace, nor is every measurement guaranteed to carry a trace ID. Exemplar availability depends on the SDK, exemplar filter, reader/exporter, protocol, and backend. Some filters retain exemplars only when Context has a sampled span; if the span is not recording or the trace is not sampled, an exemplar may not be created.

To use trace correlation effectively:

1. Set the current span properly during the operation.
2. Record measurements while the corresponding Context is still active.
3. Pass Context explicitly if measurements are recorded where the current Context is no longer present.
4. Verify exemplar support in the SDK, exporter, and backend.
5. Confirm the backend preserves trace ID/span ID and links to the trace store.

Do not add trace ID as a metric attribute as a substitute for exemplars. Doing so creates massive cardinality and usually makes metrics substantially more expensive.

## 6. Current Context vs. Explicitly Passed Context

Two common ways to record measurements:

```java
// Use current Context.
requests.add(1, requestAttributes);

// Pass explicitly captured Context.
requests.add(1, requestAttributes, capturedContext);
```

Using current Context fits synchronous code executing within a `Scope`. Explicit passing fits when ensuring a measurement binds to a specific context or when code runs on an execution path where the current Context is no longer the original operation's context.

Context must be captured at the right moment. Calling `Context.current()` after the request scope has closed may yield a context that no longer holds the desired span.

### 6.1. Example in a Spring Boot Service

```java
@Service
class OrderMetrics {
    private final LongCounter submittedOrders;
    private final DoubleHistogram processingDuration;

    OrderMetrics(OpenTelemetry openTelemetry) {
        Meter meter = openTelemetry.getMeter("com.example.orders");
        this.submittedOrders = meter.counterBuilder("app.orders.submitted")
            .setDescription("Number of orders submitted")
            .setUnit("{order}")
            .build();
        this.processingDuration = meter
            .histogramBuilder("app.orders.processing.duration")
            .setDescription("Order processing duration")
            .setUnit("s")
            .build();
    }

    void recordSubmission(double elapsedSeconds, String channel) {
        Attributes attributes = Attributes.of(
            AttributeKey.stringKey("order.channel"), channel
        );
        Context context = Context.current();

        submittedOrders.add(1, attributes, context);
        processingDuration.record(elapsedSeconds, attributes, context);
    }
}
```

The example assumes `channel` comes from a controlled set of values. The constructor receives the shared `OpenTelemetry` instance provided by the Spring starter or SDK configuration. Do not create a new MeterProvider inside the bean just to record two measurements.

If `recordSubmission()` is called inside the active business span, that Context can be used for exemplars. If the method is called after the operation has exited the span scope, pass the context captured from the original operation or adjust where the measurement is recorded.

## 7. Context Across Asynchronous Boundaries

Thread-local Context does not automatically propagate across every executor or thread pool. When a measurement is recorded inside a callback running on a worker thread, `Context.current()` may be the root context or belong to a different request than the one that submitted the task.

You can capture Context before submission and wrap the task:

```java
Context capturedContext = Context.current();

executor.execute(capturedContext.wrap(() -> {
    requests.add(1, requestAttributes);
}));
```

The wrapper makes the captured context current while the task runs, then restores the worker thread's previous context when the task finishes. You can also pass `capturedContext` directly into the measurement overload:

```java
executor.execute(() -> {
    requests.add(1, requestAttributes, capturedContext);
});
```

Explicit passing lets the SDK receive the right context even if the callback does not make it current. However, if the task creates child spans or internal instrumentation relies on current context, you still need `capturedContext.wrap(...)` or an explicit `Scope`.

With `CompletableFuture`, Spring `@Async`, and Reactor, inspect the executor or context bridge in use. Do not assume downstream callbacks still execute in the original request's context simply because the initial step captured it properly.

## 8. Context Does Not Automatically Become Metric Attributes

Context can carry Baggage or other metadata, yet the Metrics API does not automatically convert all of those values into attributes. This is an intentional boundary:

- Attributes are explicitly selected when recording measurements and become metric dimensions.
- Context carries execution context, which the SDK may use for exemplars or related processing.
- Baggage can propagate across service boundaries when a propagator is enabled, but does not become metric dimensions by default.

If you need to copy a Baggage value into a metric, explicitly decide which keys are allowed, which data types are valid, and whether cardinality is acceptable. Never blindly copy all Baggage into Attributes. A key safe to propagate among a group of services may still be unsuitable as a metric dimension.

For example, `tenant.tier` with three values `free`, `standard`, `premium` can be a useful dimension if policy permits. `tenant.id` may have millions of values and is typically unsuitable. If per-tenant analysis is required, consider traces/logs with appropriate access controls and retention.

## 9. Attributes and Context Across Different Metric Types

| Instrument | Recording Measurement | Role of Attributes | Role of Context |
|---|---|---|---|
| Counter | `add(value, attributes, context)` | Groups event counts | Context for exemplars if pipeline supports |
| UpDownCounter | `add(delta, attributes, context)` | Groups positive/negative changes | Associates measurement with execution context |
| Histogram | `record(value, attributes, context)` | Groups value distributions | Enables exemplars linking data points to traces |
| Observable instrument | Callback records observations per matching API | Observation dimensions | Context depends on callback/API and SDK mechanism; do not assume callback carries a request context |

With observable instruments, callbacks typically execute during collection cycles independent of the original request. Do not attach the Context of an already-finished request to a callback just to produce exemplars. Use the callback API appropriate to your version and pass context only if the observation's semantics genuinely bind to a still-valid execution context.

## 10. Security and Data Quality

Both Attributes and Context can carry sensitive information if an application injects data indiscriminately. Metric attributes are often retained for long periods and widely accessible on dashboards.

Principles to follow:

1. Do not use tokens, passwords, session IDs, or personal data as metric attributes.
2. Do not copy all Baggage into metric dimensions.
3. Use only necessary attribute keys with clear conventions.
4. Keep value sets small for frequently used dimensions.
5. Use route templates instead of actual URLs.
6. Do not add `trace_id` or `span_id` as attributes; use exemplars for trace correlation where supported.
7. Capture Context before async boundaries and restore it properly across its lifecycle.
8. Verify Context does not leak across requests when thread pools reuse workers.

## 11. Common Mistakes

| Symptom | Possible Cause | Fix |
|---|---|---|
| Metric has too many time series | Attributes contain IDs or dynamic URLs | Use bounded dimensions and route templates |
| No exemplars | No span in Context, trace unsampled, or pipeline unsupported | Check Scope, exemplar filter, and backend |
| Exemplar points to wrong trace | Used another task's Context or captured too late | Capture Context at the root operation and pass the right context |
| Async measurement lacks trace correlation | Worker thread did not receive Context | Wrap tasks or pass Context explicitly |
| Baggage unexpectedly appears as metric dimensions | Automatically copying baggage into Attributes | Use an explicit allowlist of keys and values |
| Same key has different data types | Inconsistent `AttributeKey` or value types | Standardize schema and data types |
| Previous request's Context leaks to next request | Scope not closed or wrapper failed to restore | Use try-with-resources and verify executor integration |

## 12. Implementation Workflow in Java/Spring Boot

1. Define Resource attributes used to identify the service and instance.
2. Select measurement attributes driven by operational questions; prefer Semantic Conventions.
3. Audit cardinality and sensitive data before adding each key.
4. Create instruments once and reuse them in beans/services.
5. Record measurements within the proper operation scope using current Context or passing captured Context.
6. When using async executors, capture context before submission and wrap tasks or pass context explicitly.
7. Verify whether the SDK/exporter/backend supports exemplars and trace correlation.
8. Confirm metrics do not contain trace IDs as dimensions and Baggage is not copied indiscriminately.
9. Test synchronous, asynchronous, error, and consecutive requests on the same worker thread.
10. Verify dashboards can navigate from a metric exemplar to the corresponding trace.

## 13. Key Takeaways

- Resource attributes identify the emitting source; measurement attributes group measurements; Context carries execution context.
- Attributes are metric dimensions and require low cardinality and consistent data types.
- Context can contain the active span and Baggage; it does not automatically become metric attributes.
- Counter, UpDownCounter, and Histogram can accept an explicit Context when recording measurements.
- Context enables the SDK to create exemplars with trace/span IDs when supported by the exemplar filter and pipeline.
- Exemplars connect a measurement to a trace; they do not replace metric attributes and are not full traces.
- Use current Context inside synchronous Scopes; capture and pass explicitly across executor/async boundaries.
- Do not add trace IDs to metric dimensions or copy all Baggage into Attributes.
