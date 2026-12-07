# Manual instrumentation with the API

In Java/Spring Boot applications, automatic instrumentation can generate spans for HTTP servers, HTTP clients, JDBC, and several popular libraries. However, it usually describes only technical boundaries. When you need to know which business step is slow, what the outcome of a workflow was, or how an internal operation executed, development teams need to add telemetry in source code using the OpenTelemetry API.

Manual instrumentation is the practice of explicitly calling the API to create spans, record metrics, or emit log records at meaningful points. This connects technical context with business context, while maintaining clear boundaries: create spans for meaningful units of work, record stable attributes, propagate context across asynchronous flows, and let the SDK handle sampling, processing, and exporting.

In the `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY` module, manual instrumentation complements integrating traces, metrics, and logs into Java/Spring Boot applications. This lesson focuses on using the OpenTelemetry API, the role of the SDK, structuring the API into Spring applications, and verifying that produced data is properly received by the Collector.

## 1. Where does manual instrumentation fit in the OpenTelemetry architecture?

OpenTelemetry separates the API and SDK into two layers with distinct responsibilities:

- **OpenTelemetry API** provides the interfaces application code calls to create spans, metric instruments, and log records. The API allows source code to emit telemetry without knowing the specific backend.
- **OpenTelemetry SDK** implements those interfaces and manages samplers, span processors, metric readers, log record processors, resources, and exporters.
- **Exporter** sends telemetry from the SDK to a destination, typically the OpenTelemetry Collector via OTLP.
- **Collector** receives, processes, and forwards data to backends.

```mermaid
flowchart LR
    A["Java business code"] --> B["OpenTelemetry API"]
    B --> C["OpenTelemetry SDK"]
    C --> D["Sampler / Processor / Reader"]
    D --> E["OTLP Exporter"]
    E --> F["OpenTelemetry Collector"]
    F --> G["Backend"]
    G --> H["Queries and UI"]
```

Business code only needs to know the API. The SDK is initialized in a configuration layer or provided by the Java agent. If an SDK is not installed or an exporter is not configured, API calls can still exist without error, though data will not be exported to storage.

### 1.1 When to instrument manually?

Manual instrumentation is useful when you need visibility into work that automatic libraries cannot understand, such as:

- A business step such as pricing calculation, limit checking, payment authorization, or policy evaluation.
- An internal operation that does not pass through HTTP, JDBC, or an instrumented library.
- A business metric such as completed orders, rejection count, or duration of a specific step.
- An event attached to the current trace to help operators find root causes.
- An asynchronous flow requiring trace context propagation across executors, callbacks, or queues.

Avoid creating spans for every method or line of code. If spans are too fine-grained, traces become long and hard to read, and telemetry overhead rises without increasing diagnostic value. Choose boundaries representing a unit of work with a meaningful name and duration.

### 1.2 Comparing manual API and automatic instrumentation

| Criterion | Automatic instrumentation | Manual instrumentation |
|---|---|---|
| How data is generated | Agent or library observes frameworks | Application code calls the OpenTelemetry API |
| Strongest coverage | HTTP, databases, messaging, and supported libraries | Business workflows and operations |
| Initial effort | Typically low once the agent is configured | Requires design and writing code |
| Business context | Limited to information known by the library | Can attach rich business attributes |
| Risks | May produce duplicate spans or mismatch library versions | May create too many spans or high-cardinality attributes |

Both approaches should complement each other. For instance, the Java agent creates spans for `POST /orders` and JDBC queries; application code adds `checkout.calculate-total` and `checkout.authorize-payment`. Operators gain visibility into both the technical path and business steps.

## 2. Preparing the OpenTelemetry API in a Java application

Code examples in this lesson use the OpenTelemetry Java API. Choose compatible versions of the API, SDK, and instrumentation; do not mix library versions arbitrarily.

### 2.1 Two ways to provide the SDK

In Java/Spring Boot applications, two deployment patterns are common:

1. **Using the OpenTelemetry Java agent.** The agent initializes the SDK and exporter according to environment configuration. Application code obtains the global API or is injected via an integration layer. This is convenient when already using the agent for automatic instrumentation.
2. **Initializing the SDK in the application.** The application creates SDK providers, processors/readers, and exporters in a centralized configuration, then supplies an `OpenTelemetry` instance to components that need it. This suits teams wanting to manage configuration inside the application.

Choose a single owner for the SDK lifecycle. If the Java agent already initializes the SDK, do not create an additional standalone SDK in every bean or request. Two SDKs can create separate export paths, fragmenting telemetry and complicating management. If managing the SDK yourself, initialize it once at application startup and shut down providers when the application stops.

### 2.2 Obtaining a Tracer and Meter

An instrumentation scope represents the library or component emitting telemetry. Scope names should be stable, usually a package name or component name; an optional version can distinguish instrumentation releases.

Example obtaining APIs from a provided `OpenTelemetry` instance:

```java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.api.metrics.Meter;

public final class CheckoutTelemetry {
    private final Tracer tracer;
    private final Meter meter;

    public CheckoutTelemetry(OpenTelemetry openTelemetry) {
        this.tracer = openTelemetry.getTracer(
            "com.example.checkout",
            "1.0.0"
        );
        this.meter = openTelemetry.getMeter(
            "com.example.checkout",
            "1.0.0"
        );
    }
}
```

If the application uses the Java agent and global API configuration, the instance can be obtained with `GlobalOpenTelemetry.get()`. Obtain `Tracer` and `Meter` once when initializing the component and reuse them. There is no need to recreate them on every request.

```java
import io.opentelemetry.api.GlobalOpenTelemetry;
import io.opentelemetry.api.OpenTelemetry;

OpenTelemetry openTelemetry = GlobalOpenTelemetry.get();
```

In environments where you configure the SDK yourself, pass `OpenTelemetry` via constructor injection. This makes business components easier to test with mock or in-memory SDKs without relying on global state in tests.

## 3. Creating manual spans for a business operation

A span is a unit of work in a trace. When creating a span manually, give it a descriptive name, select the right span kind, record useful attributes, handle errors, and always end the span.

### 3.1 Creating and properly ending a span lifecycle

Example of a checkout service with a payment authorization step. The tracer is stored in a field and reused:

```java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.context.Scope;

public void authorizePayment(String provider) {
    Span span = tracer.spanBuilder("checkout.authorize-payment")
        .setSpanKind(SpanKind.INTERNAL)
        .startSpan();

    try (Scope scope = span.makeCurrent()) {
        span.setAttribute("payment.provider", provider);
        paymentGateway.authorize();
    } catch (RuntimeException error) {
        span.recordException(error);
        span.setStatus(
            StatusCode.ERROR,
            "payment authorization failed"
        );
        throw error;
    } finally {
        span.end();
    }
}
```

Key steps in the example:

1. `spanBuilder(...)` creates a builder with a stable span name.
2. `setSpanKind(SpanKind.INTERNAL)` describes internal work inside the application.
3. `startSpan()` starts the span.
4. `makeCurrent()` sets the span as the active context within the `Scope`.
5. `setAttribute(...)` adds metadata for filtering and diagnostics.
6. On failure, `recordException(...)` records the exception and `setStatus(ERROR, ...)` marks the span as failed.
7. `end()` ends the span in the `finally` block, even if the operation throws an exception.

`Scope` must be closed to restore the previous context. The try-with-resources syntax prevents forgetting to close the scope across return paths or exceptions. Ending the span must also be guaranteed; omitting `end()` can prevent the span from being passed to the processor for export.

### 3.2 Parent-child and current context

When a span starts while a current context is already active, the new span inherits that context as its parent by default unless the builder is configured otherwise. Therefore, if an HTTP span created by the Java agent is active, a business span created during request processing becomes a child span.

```java
Span child = tracer.spanBuilder("checkout.validate-inventory")
    .startSpan();

try (Scope scope = child.makeCurrent()) {
    inventoryService.validate();
} finally {
    child.end();
}
```

There is no need to manually copy Trace ID or Span ID into attributes to build parent-child relationships. That relationship is stored in trace context. Only record IDs as separate attributes when required for specific queries and after assessing data impact.

### 3.3 Choosing the right SpanKind

OpenTelemetry defines common span kinds:

| SpanKind | Meaning | Example |
|---|---|---|
| `INTERNAL` | Internal work inside the process | Calculating order total |
| `SERVER` | Receiving and handling an external request | HTTP server receiving a request |
| `CLIENT` | Calling another system or service | HTTP client calling inventory API |
| `PRODUCER` | Creating and sending a message | Sending an OrderCreated event |
| `CONSUMER` | Receiving and processing a message | Consumer handling OrderCreated |

If HTTP server/client or messaging instrumentation already creates spans at the communication boundary, do not create another manual span with the same role just to repeat information. Create `INTERNAL` spans for inner business steps, or only create `SERVER`/`CLIENT`/`PRODUCER`/`CONSUMER` spans manually when the library is uninstrumented and the team needs to manage that boundary directly.

### 3.4 Attributes, events, status, and links

Attributes describe a span using typed key-value pairs. Use clear, stable, and consistent names. Semantic conventions can be used when attributes describe a standardized operation type; custom business attributes should use their own namespace, such as `checkout.*` or `payment.*`.

```java
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.common.Attributes;

span.setAttribute("checkout.currency", "VND");
span.setAttribute("checkout.item_count", 3L);
span.setAttribute("checkout.expedited", false);
```

Events record notable points within a span's lifetime without necessarily needing a separate child span:

```java
span.addEvent(
    "checkout.discount-applied",
    Attributes.of(
        AttributeKey.stringKey("discount.type"), "campaign"
    )
);
```

Status represents the overall outcome of a span. By default, a span does not need to be marked `ERROR` when a normal business outcome occurs, such as a customer not qualifying for a promotion. Distinguish technical failures from valid outcomes under business rules. When an operation fails due to an exception or system error, record the exception and set the appropriate status.

Links connect a span to one or more other spans when the relationship does not fit a parent-child model, such as a batch job aggregating multiple messages from different traces. Do not force every workflow into a single parent-child tree when the real model has multiple independent sources.

### 3.5 How does sampling affect manual spans?

The sampler usually decides when the root span starts whether the trace is recorded. Manual spans created inside that trace follow the sampling decision of that context. If the trace is dropped by the sampler, spans may not be recorded or exported even though the code invokes the API.

`span.isRecording()` can be checked before performing expensive attribute calculations, though it should not be used to alter business outcomes. Sampling is an observability policy and must never affect order processing or payment logic.

## 4. Measuring with the Metrics API

Metrics complement traces with aggregated measurements. Traces help understand one specific request; metrics reveal the behavior of many requests over time.

### 4.1 Counter, UpDownCounter, and Histogram

| Instrument | Behavior | Use cases |
|---|---|---|
| Counter | Monotonically increasing only | Successful checkouts, error counts |
| UpDownCounter | Can increase or decrease | Pending tasks, active connections |
| Histogram | Records value distributions | Processing duration, payload size |
| Observable Gauge | Reads observed value at collection time | Current capacity or count from an external source |

Example creating metrics counting completed checkouts and measuring authorization duration:

```java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.api.metrics.DoubleHistogram;
import io.opentelemetry.api.metrics.LongCounter;
import io.opentelemetry.api.metrics.Meter;

public final class CheckoutMetrics {
    private final LongCounter checkoutCompleted;
    private final DoubleHistogram authorizationDuration;

    public CheckoutMetrics(OpenTelemetry openTelemetry) {
        Meter meter = openTelemetry.getMeter(
            "com.example.checkout",
            "1.0.0"
        );

        checkoutCompleted = meter.counterBuilder("checkout.completed")
            .setDescription("Number of completed checkouts")
            .setUnit("{checkout}")
            .build();

        authorizationDuration = meter.histogramBuilder(
            "checkout.authorization.duration"
        )
            .setDescription("Time spent authorizing a checkout")
            .setUnit("s")
            .build();
    }

    public void recordCheckoutCompleted(double durationSeconds) {
        Attributes success = Attributes.of(
            AttributeKey.stringKey("checkout.result"), "success"
        );
        checkoutCompleted.add(1, success);
        authorizationDuration.record(durationSeconds, success);
    }
}
```

When the operation finishes, the service invokes the encapsulated method:

```java
checkoutMetrics.recordCheckoutCompleted(durationSeconds);
```

The histogram unit is seconds because the example sets unit to `s`. If measuring in milliseconds, convert or declare the corresponding unit consistently. Metric names should describe the quantity measured; units should be stated clearly in metadata.

### 4.2 Choosing low-cardinality metric attributes

Metric attributes become time series grouping dimensions. If an attribute has millions of distinct values, the backend may have to create huge numbers of time series, driving up memory and query costs.

Attributes that usually have controllable cardinality:

- Outcomes from a finite set: `success`, `rejected`, `error`.
- Methods or operation types with a limited value set.
- Service name, environment, or deployment version.
- Predefined business categories, such as `standard`, `express`.

Avoid using user ID, order ID, session ID, request ID, or arbitrary input values as metric attributes. These values can belong in spans or logs with controlled access and retention, but are generally unsuitable as general metric labels.

### 4.3 Measuring duration properly

Measure duration using a monotonic clock to avoid drift when the system clock is adjusted. In Java, `System.nanoTime()` is suitable for computing elapsed time:

```java
long startedAt = System.nanoTime();

try {
    paymentGateway.authorize();
} finally {
    double elapsedSeconds =
        (System.nanoTime() - startedAt) / 1_000_000_000.0;

    authorizationDuration.record(elapsedSeconds);
}
```

If there is already a span for the operation, the span's timestamp and duration provide execution timing for tracing a single call. A histogram is still needed to observe duration distributions across all traffic, compute percentiles, and detect trends.

## 5. Adding manual instrumentation to Spring Boot

In a Spring Boot application, centralize instrumentation code in a component with clear responsibility. This bean holds the Tracer and Meter, while business services call methods whose names express measurement intent.

### 5.1 Creating an injectable telemetry component

The following example assumes the application already has an `OpenTelemetry` bean in the Spring context. If using the Java agent, a wrapper bean can point to the global instance initialized by the agent:

```java
import io.opentelemetry.api.GlobalOpenTelemetry;
import io.opentelemetry.api.OpenTelemetry;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OpenTelemetryConfiguration {
    @Bean
    OpenTelemetry openTelemetry() {
        return GlobalOpenTelemetry.get();
    }
}
```

If the application configures the SDK itself, this bean should return the SDK instance initialized in centralized configuration. Do not create a new SDK each time Spring requests the bean.

```java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.api.metrics.Meter;
import org.springframework.stereotype.Component;

@Component
public class CheckoutTelemetry {
    private final Tracer tracer;
    private final Meter meter;

    public CheckoutTelemetry(OpenTelemetry openTelemetry) {
        this.tracer = openTelemetry.getTracer(
            "com.example.checkout",
            "1.0.0"
        );
        this.meter = openTelemetry.getMeter(
            "com.example.checkout",
            "1.0.0"
        );
    }

    public Tracer tracer() {
        return tracer;
    }

    public Meter meter() {
        return meter;
    }
}
```

In production applications, encapsulate business methods like `recordCheckoutCompleted(...)` or `startAuthorizationSpan(...)` rather than exposing raw Meter/Tracer to every class. A narrow API helps teams keep span names, attributes, and cardinality consistent.

A service using the telemetry component:

```java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.context.Scope;
import org.springframework.stereotype.Service;

@Service
public class CheckoutService {
    private final CheckoutTelemetry telemetry;
    private final PaymentGateway paymentGateway;

    public CheckoutService(
        CheckoutTelemetry telemetry,
        PaymentGateway paymentGateway
    ) {
        this.telemetry = telemetry;
        this.paymentGateway = paymentGateway;
    }

    public void authorize(String provider) {
        Span span = telemetry.tracer()
            .spanBuilder("checkout.authorize")
            .startSpan();

        try (Scope scope = span.makeCurrent()) {
            span.setAttribute("payment.provider", provider);
            paymentGateway.authorize(provider);
        } catch (RuntimeException error) {
            span.recordException(error);
            span.setStatus(StatusCode.ERROR);
            throw error;
        } finally {
            span.end();
        }
    }
}
```

Imports for `Span`, `Scope`, and `StatusCode` must be declared in the service class. The example focuses on usage structure; in production code, avoid letting services redefine attribute names and error-handling conventions across many places.

### 5.2 Avoiding duplicate spans with automatic instrumentation

If the Java agent already creates a server span for the controller and client spans for HTTP calls, manual code should create spans for inner business steps. Example:

```text
HTTP POST /orders                 (SERVER - agent)
  checkout.validate-customer      (INTERNAL - manual)
  checkout.calculate-total        (INTERNAL - manual)
  HTTP POST /inventory/reserve    (CLIENT - agent)
  checkout.persist-order          (INTERNAL - manual)
```

If an additional manual SERVER span is wrapped around the controller while the agent already creates a SERVER span, the trace may contain two spans describing the same request. Before adding instrumentation, check which libraries the agent instruments and identify actual gaps to fill.

### 5.3 Resource and service identity

Manual instrumentation should not attach `service.name` to every span individually. Resource describes the entity emitting telemetry and is usually set when the SDK initializes or via Java agent configuration. Common values include:

- `service.name`: stable name of the service, e.g., `orders-api`.
- `service.namespace`: service group or domain, e.g., `commerce`.
- `service.version`: deployed version.
- `deployment.environment.name`: environment such as `staging` or `production`.

Set the resource once at the SDK level so traces, metrics, and logs identify the service consistently. An instrumentation scope such as `com.example.checkout` identifies which component emitted the telemetry; it does not replace the service resource.

## 6. Propagating context across async flows and service boundaries

Context propagation ensures spans created across different components stay linked to the same trace. On synchronous threads, OpenTelemetry Java uses the current context attached to the thread within a scope. When switching to executors or callbacks, context is not automatically propagated across every asynchronous API.

### 6.1 Propagating context across Executors

The current context can be captured and used to wrap a Runnable before submitting it to an executor:

```java
Context parentContext = Context.current();

executor.execute(parentContext.wrap(() -> {
    Span span = tracer.spanBuilder("checkout.async-risk-check")
        .startSpan();

    try (Scope scope = span.makeCurrent()) {
        riskService.check();
    } catch (RuntimeException error) {
        span.recordException(error);
        span.setStatus(StatusCode.ERROR);
        throw error;
    } finally {
        span.end();
    }
}));
```

Context is captured at task creation time and activated while the Runnable executes. Skipping this step can leave the new span without its intended parent and split the trace. Some frameworks or instrumentations already propagate context automatically; do not double-wrap if the framework handles it.

### 6.2 Propagating context over HTTP or messaging

For HTTP, W3C Trace Context typically uses the `traceparent` header to carry Trace ID, Span ID, and trace flags. Automatic HTTP instrumentation usually extracts context from incoming requests and injects context into outgoing requests. If building a custom client or uninstrumented messaging adapter, use `TextMapPropagator` to inject and extract context with a carrier.

Conceptual example using a header map as carrier:

```java
Map<String, String> headers = new HashMap<>();

TextMapPropagator propagator =
    openTelemetry.getPropagators().getTextMapPropagator();

TextMapSetter<Map<String, String>> setter =
    (carrier, key, value) -> carrier.put(key, value);

propagator.inject(Context.current(), headers, setter);
```

On the receiving side, use a getter to read headers and extract context before starting the span:

```java
TextMapGetter<Map<String, String>> getter =
    new TextMapGetter<>() {
        @Override
        public Iterable<String> keys(Map<String, String> carrier) {
            return carrier.keySet();
        }

        @Override
        public String get(Map<String, String> carrier, String key) {
            return carrier.get(key);
        }
    };

Context extracted = propagator.extract(
    Context.root(),
    incomingHeaders,
    getter
);

Span span = tracer.spanBuilder("message.process")
    .setParent(extracted)
    .setSpanKind(SpanKind.CONSUMER)
    .startSpan();

try (Scope scope = span.makeCurrent()) {
    messageHandler.handle(message);
} finally {
    span.end();
}
```

These examples illustrate the propagation API; real adapters must use the actual carrier and headers of the running protocol. Do not construct `traceparent` via string concatenation or parse Trace IDs manually. Let the propagator handle it according to the configured W3C standard.

Baggage can carry extra metadata, but data travels across multiple services and may be exported into telemetry. Do not put tokens, credentials, personal data, or sensitive data into baggage.

## 7. Logs and trace correlation

Logs record detailed events, while spans provide timing structure and relationships within a request. When a log is emitted while a span is active, logging integration can attach Trace ID and Span ID to correlate logs with traces.

In Spring Boot, applications usually continue using SLF4J with Logback or existing logging frameworks. The OpenTelemetry Java agent or a suitable bridge can integrate log records and trace context depending on configuration and version. Verify the logs pipeline separately: seeing a log line in the console does not prove it has been exported via OpenTelemetry.

Example logging inside a span scope:

```java
try (Scope scope = span.makeCurrent()) {
    logger.info("Starting payment authorization");
    paymentGateway.authorize();
    logger.info("Payment authorization completed");
}
```

When logging correlation is working, logs can carry the Trace ID and Span ID of the current span. There is no need to concatenate IDs into message strings manually. Prefer structured fields or MDC managed by the integration, and verify the actual format and exporter.

If emitting log records directly via the OpenTelemetry Logs API, check the support level of your OpenTelemetry Java API/SDK version and logging integration. Avoid emitting logs in parallel across multiple export paths without a deduplication policy, because the same event can appear multiple times in the backend.

## 8. Testing manual instrumentation

Instrumentation is part of observability behavior and should be tested with checks confirming span names, parent-child relationships, attributes, and recorded metrics. Connecting to a real backend is not necessary for every unit test.

### 8.1 Using InMemorySpanExporter

The OpenTelemetry testing library provides an in-memory exporter to capture completed spans. Example initializing a tracer provider for tests:

The in-memory classes reside in the `opentelemetry-sdk-testing` test artifact; imports are omitted in the example to focus on configuration.

```java
InMemorySpanExporter exporter = InMemorySpanExporter.create();

SdkTracerProvider tracerProvider = SdkTracerProvider.builder()
    .addSpanProcessor(SimpleSpanProcessor.create(exporter))
    .build();

OpenTelemetry openTelemetry = OpenTelemetrySdk.builder()
    .setTracerProvider(tracerProvider)
    .build();
```

After invoking the business method, inspect completed spans:

```java
List<SpanData> spans = exporter.getFinishedSpanItems();

assertThat(spans)
    .anySatisfy(span -> {
        assertThat(span.getName())
            .isEqualTo("checkout.authorize-payment");
        assertThat(span.getStatus().getStatusCode())
            .isEqualTo(StatusCode.ERROR);
    });
```

Tests verifying ERROR status need to trigger the error branch of the method. For the success branch, assert span name, attributes, and parent span. Tests should close the provider afterward to release resources.

### 8.2 Checking metrics in tests

An in-memory metric reader from the OpenTelemetry SDK can collect metric points without a backend. Tests should verify:

- Instruments are created with the expected name and unit.
- Counters increment the expected number of times after invoking business logic.
- Histograms receive measurements and carry appropriate attributes.
- Attributes do not contain high-cardinality IDs.
- Metrics are exported as configured by the reader on flush or collect.

When testing code that uses global OpenTelemetry, reset global state between tests or prefer injecting an isolated instance. If multiple tests mutate the global provider concurrently, results may depend on execution order and produce flaky failures.

## 9. Common mistakes in manual instrumentation

| Symptom | Possible cause | Resolution |
|---|---|---|
| Span does not appear | SDK not configured, sampler dropped trace, or span never ended | Check SDK, sampler, span lifecycle, and exporter |
| Span has no parent | Context not active or lost across thread switches | Use Scope and wrap tasks with Context |
| Trace has duplicate spans | Agent and manual instrumentation both create the same boundary | Clarify each span's responsibility; keep manual spans for business steps |
| Span does not report error | Exception swallowed or status not set | Record exception and set ERROR when operation truly fails |
| Metrics explode in time series | High-cardinality attributes | Remove variable IDs; use finite value sets |
| Logs not linked to trace | Logging integration lacks trace context | Check agent, bridge, MDC, and log exporter configuration |
| Collector receives no telemetry | Wrong exporter, endpoint, protocol, or network | Inspect OTLP and receiver configuration |
| Data missing from dashboard | Wrong backend or query | Query the backend directly before checking dashboards |

Several principles help reduce errors:

- Create and end spans within the same control structure that guarantees cleanup.
- Close Scope immediately after the code region needing context.
- Reuse shared Tracer and Meter instances per instrumentation scope rather than recreating them per request.
- Use stable span and metric names describing the operation rather than dynamic values.
- Follow semantic conventions whenever applicable conventions exist.
- Never let sampling or exporting affect business outcomes.
- Never record sensitive data in spans, logs, or baggage.
- Test context propagation across thread, HTTP, and messaging boundaries.

## 10. Rollout process in a Spring Boot service

When adding manual instrumentation to a running service, follow these steps:

1. **Define operational questions.** Pick business steps requiring visibility and decide whether traces, metrics, or logs are needed.
2. **Audit existing instrumentation.** Check whether the Java agent or libraries already create spans at HTTP, database, and messaging boundaries.
3. **Design names and attributes.** Choose stable span names, appropriate span kinds, low-cardinality attributes, and semantic conventions where possible.
4. **Centralize APIs in a shared component.** Initialize Tracer/Meter once and inject into services needing instrumentation.
5. **Ensure context.** Verify synchronous scopes and propagation across executors, HTTP, or messaging.
6. **Test with in-memory data.** Verify spans, status, attributes, parent-child links, and metrics.
7. **Verify export path.** Confirm the SDK exporter sends valid OTLP to the Collector, then inspect backend and UI.
8. **Monitor cost and quality.** Track span counts, metric cardinality, log volume, and sensitive data.

Manual instrumentation is valuable when data is created at the right spots, has consistent names and attributes, preserves context, and answers concrete operational questions. In Java/Spring Boot applications, let automatic instrumentation describe supported library boundaries while the OpenTelemetry API supplies the business steps the system needs to understand clearly. When the API, SDK, and Collector are configured under a single model, traces, metrics, and logs support diagnosing cross-service requests far more effectively.
