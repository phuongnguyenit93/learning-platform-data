# No-Op Implementation When No SDK Is Installed

OpenTelemetry separates the API from the SDK so libraries and application code can call the same telemetry recording contract across diverse deployment environments. A Java library can depend on the OpenTelemetry API and create spans, metrics, or log records without forcing applications using it to install an SDK. When no SDK is registered, the API defaults to a no-op implementation: recording calls are accepted without generating telemetry for export.

This mechanism keeps instrumentation decoupled from specific observability backends. An application can run normally without telemetry enabled, then configure an SDK, Java agent, or Spring Boot integration in environments requiring observability. To use the no-op mechanism properly, you need to understand exactly which calls do nothing, what still executes in business code, and how to distinguish no-op from sampling or data delivery failures.

## 1. The API Remains Usable Without an SDK

The OpenTelemetry API defines the interfaces called by code, such as `Tracer`, `Span`, `Meter`, metric instruments, `Context`, and the Logs API. The SDK provides implementations capable of recording, processing, and exporting telemetry. If an application includes only the API without installing or registering an SDK, the default global OpenTelemetry instance operates in no-op mode.

Simple flow diagram:

```mermaid
flowchart TD
    A[Application or library] --> B[OpenTelemetry API]
    B --> C{Is an SDK registered?}
    C -->|No| D[No-op implementation]
    D --> E[No telemetry generated for export]
    C -->|Yes| F[OpenTelemetry SDK]
    F --> G[Processors / Readers]
    G --> H[Exporters]
    H --> I[Collector or backend]
```

In no-op mode:

- Obtaining a `Tracer`, creating a span, and invoking methods on the span remain valid API calls.
- A no-op span does not record attributes, events, status, or exceptions into telemetry data.
- No-op metric instruments accept `add` or `record` calls without storing measurement points.
- OpenTelemetry Logs API loggers do not produce exportable log records when backed by a no-op implementation.
- These calls do not open network connections, allocate telemetry queues, or send data to the Collector.

No-op is the default behavior of the API when no SDK implementation is present—not a miniature SDK collecting data in a disabled state. No telemetry data is buffered for later replay.

## 2. Example: Instrumenting an API-Only Library

A library should declare a dependency on `opentelemetry-api`. It should not pull in an SDK or exporter just to create spans. Maven example for a library module:

```xml
<dependency>
    <groupId>io.opentelemetry</groupId>
    <artifactId>opentelemetry-api</artifactId>
    <version>${otel.version}</version>
</dependency>
```

Library code can obtain a tracer and create spans for business operations:

```java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;

public final class CatalogLookup {
    private final Tracer tracer;
    private final ProductRepository repository;

    public CatalogLookup(ProductRepository repository, Tracer tracer) {
        this.repository = repository;
        this.tracer = tracer;
    }

    public Product findProduct(String productId) {
        Span span = tracer.spanBuilder("catalog.find_product").startSpan();
        try (Scope scope = span.makeCurrent()) {
            if (span.isRecording()) {
                span.setAttribute("catalog.lookup.type", "by_id");
            }

            // Business logic still runs even when the span is no-op.
            return repository.findById(productId);
        } catch (RuntimeException exception) {
            if (span.isRecording()) {
                span.recordException(exception);
            }
            throw exception;
        } finally {
            span.end();
        }
    }

}
```

This snippet illustrates the API boundary: the library does not initialize an SDK, choose an exporter, or know where the Collector lives. When the API uses the no-op implementation, `span.isRecording()` returns `false`; telemetry calls record nothing, while `repository.findById` executes normally.

The example accepts `Tracer` via constructor to avoid caching a no-op tracer too early and to simplify testing. The application can obtain a tracer from its configured `OpenTelemetry` instance and pass it into the library. The key point is that the library requires only the API.

## 3. No-Op Behavior per Signal

### Traces

When no SDK is present, the default tracer returns a no-op span. Operations such as `setAttribute`, `addEvent`, `setStatus`, `recordException`, and `end` do not produce exportable span records. `Span.current()` also returns a non-recording invalid span if the current context holds no valid span.

Instrumented code should still place `span.end()` in `finally` or use an equivalent `try/finally` structure. This keeps the span lifecycle correct when an SDK is enabled in another environment and avoids writing two business code branches for two modes.

`Span.isRecording()` indicates whether the current span is recording data. You can use this check to avoid expensive telemetry-only computations, such as summarizing payloads or serializing objects to strings. Never use its return value to drive business behavior, access control, or processing outcomes.

```java
if (span.isRecording()) {
    // Only compute expensive additions when the span is actually recording.
    span.setAttribute("request.summary", buildExpensiveSummary(request));
}
```

Keep in mind that Java evaluates arguments before invoking a method. If you write `span.setAttribute("request.summary", buildExpensiveSummary(request))` without checking first, `buildExpensiveSummary` still executes even on a no-op span. Expressions with side effects or significant cost must be guarded appropriately.

### Metrics

When `MeterProvider` is no-op, meters and instruments created from it also behave as no-ops. Calls like `counter.add(1)`, `histogram.record(value)`, or observable measurements produce no data points for readers to collect. Calling code still runs, so keep metric calculations lightweight and avoid placing business logic inside measurement-only callbacks.

Example:

```java
import io.opentelemetry.api.GlobalOpenTelemetry;
import io.opentelemetry.api.metrics.LongCounter;
import io.opentelemetry.api.metrics.Meter;

Meter meter = GlobalOpenTelemetry.get().getMeter("com.acme.catalog", "1.0.0");
LongCounter lookups = meter.counterBuilder("catalog.lookups")
        .setUnit("{lookup}")
        .build();

// If MeterProvider is no-op, this call produces no metric data point.
lookups.add(1);
```

There is no need to check a custom configuration flag at every metric call site to know whether the SDK is enabled. Keep instrumentation clean, avoid redundant computation, and let the API/SDK implementation handle the difference.

### Logs

If an application uses the OpenTelemetry Logs API, the default logger is no-op when no SDK implements the log pipeline. Calls to emit log records send nothing anywhere. This does not automatically disable the application's standard logging framework: logs emitted via SLF4J, Logback, or Log4j still follow their own framework configurations.

Conceptual example with the Logs API:

```java
Logger logger = GlobalOpenTelemetry.get()
        .getLogsBridge()
        .get("com.acme.catalog");

logger.logRecordBuilder()
        .setSeverity(Severity.INFO)
        .setBody("Product lookup completed")
        .emit();
```

When application logs must always appear on the console or in files, continue using your existing logging framework. The OpenTelemetry Logs API and logging framework bridges are a separate telemetry path; an API no-op does not mean all application logs are suppressed.

## 4. No-Op Is Not Sampling or an Export Error

The following three scenarios share the same surface symptom—no spans visible in the backend—but differ in cause and diagnosis:

| Scenario | What Happens in the Application | Valid Trace Context? | Can Data Be Exported? |
|---|---|---|---|
| No SDK; API uses no-op | Spans and instruments do not record data | Usually no valid `SpanContext` from a no-op span | No; no data is created to export |
| SDK has a sampler dropping the span | SDK creates a non-recording span; sampling decision dropped the span | May have a valid `SpanContext` with sampled flag unset | That span is not exported as sampled; context can still propagate |
| Exporter or Collector fails | SDK may have recorded data but failed to deliver it | Yes, if a trace was created | May retry, drop, or be lost depending on processor, exporter, and queue policies |

Helpful diagnostic signs:

- If `Span.current().getSpanContext().isValid()` is `false` and `isRecording()` is `false`, a no-op span may be active or there is no valid trace context.
- If the span context is valid but the sampled flag is not set, inspect the sampler and parent context.
- If the SDK records spans yet the backend shows nothing, inspect the span processor, exporter, endpoint, authentication, TLS, and Collector pipeline.

These indicators are diagnostic hints, not substitutes for inspecting runtime configuration. An application might have an SDK without an exporter configured; spans may still be recorded inside the SDK without reaching the backend. Conversely, an exporter may be working fine while the sampler drops spans before they ever reach it.

## 5. Applications Can Enable the SDK Across Environments

The API-only library model lets each application decide whether to enable telemetry. Several deployment patterns are common:

| Environment | How the SDK Is Provided | Behavior |
|---|---|---|
| Lightweight unit tests for a library | OpenTelemetry API only | Telemetry calls run as no-ops; focus stays on business logic |
| Local application not needing telemetry | No SDK installed or registered | No telemetry generated for export |
| Staging/production using manual SDK | Application adds SDK and exporter and configures providers | API connects to configured telemetry pipelines |
| Application using Java agent | Agent initializes SDK and instrumentation at runtime | Even if the app artifact omits direct SDK dependencies, runtime still has an SDK |
| Application using Spring Boot starter/autoconfiguration | Integration initializes providers per configuration | API receives implementation from that integration |

Therefore, "not declaring an SDK dependency in `pom.xml`" does not always mean "no SDK at runtime." The Java agent can supply the SDK and instrumentation outside the application's classpath. When diagnosing no-op behavior, inspect the entire runtime: dependencies, JVM agent flags, starters, and global provider registration.

## 6. SDK Initialization Timing and the Global Instance

In applications configuring their own SDK, register the `OpenTelemetry` instance before components retrieve and cache tracers, meters, or loggers. With the Java agent, initialization normally happens before the application begins running. With a Spring Boot starter, use supported auto-configuration so providers are ready before beans needing instrumentation are created.

`GlobalOpenTelemetry.set(...)` is meant for the application or integration that owns global registration; shared libraries should not call it. The global instance follows the API's one-time registration rule. If a class retrieves and caches a tracer from the no-op instance before the SDK is registered, that cached tracer will not retroactively turn into an SDK-managed tracer. Avoid initializing instrumentation too early in static initializers when the application uses manual SDK registration.

For application code needing strict control, pass `OpenTelemetry`, `Tracer`, or `Meter` via constructor/dependency injection. This clarifies SDK ownership and facilitates testing with appropriate implementations. Regardless of whether global access or injection is chosen, initializing and closing the SDK remain the application's responsibility.

## 7. Keeping No-Op from Affecting Business Behavior

No-op applies only to the OpenTelemetry implementation. It does not automatically disable Java code executed before or inside an API call. Therefore:

- Never place database writes, network calls, or business state mutations inside expressions passed as attributes.
- Never assume `span.isRecording()` indicates a request succeeded or a user is authorized to perform an operation.
- Never use the presence of a metric to control business execution flow.
- Avoid building large payloads or running extra queries solely for telemetry when a span is not recording.
- Ensure `try/finally`, closing `Scope`, and releasing resources work properly in both modes.

Example to avoid:

```java
// Bad: extra query may run even when the span is no-op.
span.setAttribute("customer.segment", customerService.loadSegment(customerId));
```

Prefer writing:

```java
if (span.isRecording()) {
    span.setAttribute("customer.segment", customerService.loadSegment(customerId));
}
```

Even the second example is appropriate only if reading the segment is genuinely needed for diagnostics and complies with data policies. `isRecording()` is an instrumentation cost optimization, not a security or access-control mechanism.

## 8. Testing Both Modes

A well-instrumented library should work properly without an SDK and emit proper telemetry when an application enables an SDK.

**API-only/no-op testing:**

1. Run tests with the API dependency and no SDK registered.
2. Invoke instrumented business methods.
3. Verify business outcomes, exceptions, and side effects remain accurate.
4. Confirm tests run without needing a Collector or backend.
5. Verify expensive telemetry computations are skipped when spans are not recording.

**SDK-enabled testing:**

1. Configure a test SDK or in-memory exporter.
2. Invoke the same business methods.
3. Verify span names, attributes, events, statuses, and parent-child relationships.
4. Verify metric instruments record expected values, units, and attributes.
5. If testing logs, confirm log records carry expected severity, body, and context.

Unit tests do not require a production backend. Use an in-memory exporter and test SDK to validate data before running higher-level integration tests with a Collector. When tests use the global instance, manage state across tests carefully since global registration follows a one-time rule; dependency injection typically makes test isolation much easier.

## 9. Common Mistakes

- **Libraries depending directly on the SDK:** forces host applications into a telemetry setup even when they only want business logic. Ordinary libraries should depend only on the API.
- **Libraries registering a global SDK themselves:** can conflict with the agent, starter, or host application configuration.
- **Confusing API-only artifacts with an enabled agent:** the artifact lacks a direct SDK dependency, yet the Java agent supplies an SDK at runtime.
- **Expecting no-op data to be replayed later:** no-op neither stores nor buffers telemetry; only operations occurring after an active SDK is in place can be recorded.
- **Using `isRecording()` for business logic:** sampling or no-op can flip this condition; it exists purely to optimize instrumentation cost.
- **Computing expensive attributes before API calls:** Java evaluates arguments even if the telemetry method is a no-op.
- **Blaming the Collector when no SDK is active:** verify from the API/SDK first, then inspect exporters and the Collector.
- **Assuming the logging framework is disabled:** an OpenTelemetry Logs API no-op does not alter SLF4J, Logback, or Log4j.

## Implementation Checklist

- [ ] Libraries use the OpenTelemetry API and do not initialize SDKs or exporters themselves.
- [ ] The application or integration takes responsibility for registering the SDK and configuring pipelines.
- [ ] The SDK initializes before instrumented code retrieves and caches tracers/meters/loggers.
- [ ] Business code never depends on `isRecording()` or telemetry recording outcomes.
- [ ] Expensive attribute computations run only when actually recording.
- [ ] No-op is understood as producing no telemetry with no replay of prior data.
- [ ] Sampling, exporter failures, and Collector failures are diagnosed separately from no-op.
- [ ] Unit tests run without an SDK; integration tests verify telemetry with an SDK enabled.
- [ ] The Logs API is distinguished from the standard logging framework.

No-op allows instrumented libraries to keep a stable API contract without imposing observability infrastructure on consuming applications. Applications can enable an SDK with their own configuration whenever traces, metrics, and logs are needed. Without an SDK, business logic continues running while telemetry is neither created, stored, nor sent; understanding this boundary helps you design independent libraries and diagnose observability setup accurately in Java/Spring Boot.
