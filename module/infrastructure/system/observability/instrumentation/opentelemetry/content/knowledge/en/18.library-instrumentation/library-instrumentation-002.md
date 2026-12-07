# API Dependency and Behavior When Users Do Not Install an SDK

A Java library can create spans, record metrics, or enrich logs with context for applications using OpenTelemetry. However, the library should not force every application to install an SDK, choose an exporter, or send telemetry to a specific Collector. The proper design is to depend on the **OpenTelemetry API**, while the host application decides whether to install and configure an SDK.

If the application does not install an SDK or register a recording-capable implementation, the OpenTelemetry API provides default no-op implementations. Instrumentation calls remain safe and business logic continues executing, while spans/metrics/logs are not recorded or exported. This is an important characteristic that enables a library to be used across many environments: from production applications with telemetry to unit tests or small applications that do not need observability.

## 1. Distinguishing API and SDK

OpenTelemetry separates the instrumentation interface from the data collection implementation:

| Component | Responsibility | Who Should Own It? |
|---|---|---|
| OpenTelemetry API | Provides `Tracer`, `Meter`, `Logger`, `Span`, `Context`, and interfaces to instrument code | Both libraries and applications can depend on it |
| OpenTelemetry SDK | Records spans, aggregates metrics, processes logs, performs sampling, and manages pipelines | Host application or runtime platform |
| Exporter | Converts telemetry to OTLP or another destination | Configured by application/runtime |
| OpenTelemetry Collector | Receives, processes, filters, and routes telemetry | Operated by the observability platform |

An internal HTTP client library can create a `catalog.lookup` span via the API. The library does not need to know whether the application uses the Java agent, Spring Boot starter, a manual SDK, or no SDK at all. When the application has an SDK, the span is recorded according to the application's configuration. When there is no SDK, the APIs default to no-op mode.

```mermaid
flowchart TD
    L[Java Library] --> A[OpenTelemetry API]
    A --> N{Does application have a registered SDK?}
    N -->|Yes| S[OpenTelemetry SDK]
    S --> E[Exporter]
    E --> C[Collector / Backend]
    N -->|No| Z[No-op implementation]
    Z --> R[Business logic still runs]
```

## 2. Minimal Dependency of a Library

A library that only instruments via the API should declare a dependency on `opentelemetry-api`. Do not include `opentelemetry-sdk`, OTLP exporters, or SDK autoconfigure as required library dependencies just to create a tracer.

Maven example:

```xml
<dependency>
    <groupId>io.opentelemetry</groupId>
    <artifactId>opentelemetry-api</artifactId>
</dependency>
```

Versions can be managed using the OpenTelemetry BOM in the project's `dependencyManagement`:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>io.opentelemetry</groupId>
            <artifactId>opentelemetry-bom</artifactId>
            <version>${otel.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
```

With Gradle, declare the API with the appropriate scope:

```kotlin
dependencies {
    api("io.opentelemetry:opentelemetry-api:$otelVersion")
}
```

If OpenTelemetry types are only used inside the implementation and do not appear in public method signatures, `implementation(...)` can be used instead of `api(...)`. If the library's public API accepts or returns `OpenTelemetry`, `Tracer`, `Span`, or other OpenTelemetry types, the dependency needs to be visible to consumers on the compile classpath; in Gradle, `api(...)` is usually the appropriate choice.

Do not bundle or relocate `io.opentelemetry.*` classes into the library's JAR. Shading the API can create two different class definitions in the same JVM, making objects from the SDK incompatible with the types relocated by the library. Let the application's dependency resolution manage a single compatible set of versions.

## 3. Do Not Pull the SDK into a Library Just to Create a Tracer

A library should not create `SdkTracerProvider`, `SdkMeterProvider`, `SdkLoggerProvider`, exporters, or Collector endpoints on its own. Those decisions belong to the application because they affect the entire process:

- Sampling determines which traces are kept.
- Resource identifies `service.name`, version, and environment.
- Exporters determine where data goes, over which protocol, and with what credentials.
- MetricReader/SpanProcessor manage collection, batching, timeouts, and shutdown.
- Collector/backend belongs to the organization's operational architecture.

If a library adds an SDK or registers a global provider itself, applications may pull in unexpected dependencies, end up with multiple SDKs in the same JVM, or export data to an endpoint the user did not choose. Good library instrumentation only emits measurements via the API; the host application decides how to process them.

## 4. Constructor Injection Is an Explicit Way to Receive OpenTelemetry

For libraries whose objects are instantiated by the application, accepting `OpenTelemetry` via the constructor makes the dependency explicit, easy to test, and free of global singleton coupling.

```java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.api.trace.Tracer;

public final class CatalogClient {
    private final Tracer tracer;

    public CatalogClient(OpenTelemetry openTelemetry) {
        this.tracer = openTelemetry.getTracer(
                "com.acme.catalog-client", "2.1.0");
    }

    public Product findProduct(String productCode) {
        // Create span for library operation in the example below.
        return performLookup(productCode);
    }

    private Product performLookup(String productCode) {
        // Call catalog service.
        return new Product(productCode);
    }
}
```

In this example, the application passes the `OpenTelemetry` instance it owns. The library retrieves a `Tracer` with a stable instrumentation scope name, typically the package or artifact name, and the library's version. Do not use `service.name` as the instrumentation scope name: the service name describes the application emitting telemetry, while the scope name describes the instrumentation component generating telemetry.

When the library is used in Spring Boot, the application can inject the `OpenTelemetry` bean into the configuration creating `CatalogClient`. The library does not need a direct Spring dependency if it is meant to be reused in non-Spring Java applications.

## 5. Instrumentation Runs Safely Without an SDK

A more complete example for an operation in the library:

```java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;

public Product findProduct(String productCode) {
    Span span = tracer.spanBuilder("catalog.lookup")
            .setSpanKind(SpanKind.CLIENT)
            .startSpan();

    try (Scope scope = span.makeCurrent()) {
        span.setAttribute("catalog.operation", "lookup");
        return performLookup(productCode);
    } catch (RuntimeException exception) {
        span.recordException(exception);
        span.setStatus(StatusCode.ERROR);
        throw exception;
    } finally {
        span.end();
    }
}
```

When an SDK is present, the span can be recorded, sampled, and forwarded to an exporter. When using the no-op implementation, `startSpan()`, `makeCurrent()`, `setAttribute()`, `recordException()`, and `end()` remain safe; they do not produce stored telemetry. The `try/finally` block is still required because it manages lifecycle properly in both modes.

Do not make business operations depend on whether a span is recording. For example, do not skip a database call just because `span.isRecording()` returns `false`. `isRecording()` is only appropriate for avoiding expensive attribute computations when data will not be recorded:

```java
if (span.isRecording()) {
    span.setAttribute("catalog.result.size", calculateExpensiveSize(result));
}
```

Computing `calculateExpensiveSize` here only serves telemetry; the business result must not depend on whether the attribute is created.

## 6. No-op Behavior When No SDK Is Installed

When only the OpenTelemetry API is present and no SDK/implementation is registered, the global API provides default no-op implementations. Observable behaviors typically include:

| API | Behavior When Using No-op Implementation |
|---|---|
| `OpenTelemetry.getTracer(...)` | Returns a no-op tracer |
| `Tracer.spanBuilder(...).startSpan()` | Creates a no-op span, records no span data |
| `Span.current()` | Returns the current span; invalid SpanContext if the current Context does not contain a valid span |
| `span.setAttribute(...)`, `addEvent(...)`, `recordException(...)` | Does not store attributes, events, or exceptions in telemetry |
| `span.end()` | Safe, does not export the span |
| `Meter` and instruments | Recording calls are no-ops; no metric data is exported |
| Logs API | Log calls via the no-op implementation do not produce exported log telemetry |
| Default Propagators | Does not form a meaningful propagation pipeline if no real propagator is configured |

This does not cause the application to fail merely because no SDK is installed. The library still executes business logic, returns results, and throws exceptions according to its normal contract. Only telemetry is not recorded.

Do not promise users that logs/spans will appear in the backend simply because they added `opentelemetry-api`. To collect and export data, the application needs a properly configured SDK or runtime such as the Java agent/starter, along with an exporter and a receiving destination.

## 7. GlobalOpenTelemetry and SDK Registration Timing

`GlobalOpenTelemetry` provides a global access point for components that do not receive `OpenTelemetry` via a constructor. When the application initializes the SDK, the integration can register the global instance so libraries retrieve the same implementation.

Example of a library using the global instance when injection is not possible:

```java
import io.opentelemetry.api.GlobalOpenTelemetry;
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.api.trace.Tracer;

OpenTelemetry openTelemetry = GlobalOpenTelemetry.get();
Tracer tracer = openTelemetry.getTracer("com.acme.legacy-client", "1.0.0");
```

If no SDK has been registered yet, `GlobalOpenTelemetry.get()` returns the default no-op implementation. Calling the global instance too early and caching the tracer can cause the library to keep holding a no-op tracer even if the application attempts to register an SDK later. Therefore:

- The application should initialize/register the SDK before libraries begin creating instrumentation.
- Libraries should prefer constructor injection whenever possible.
- Avoid calling `GlobalOpenTelemetry.set(...)` from a library.
- Do not call `buildAndRegisterGlobal()` in library initialization code.
- If using global access, document that the SDK must be configured before instantiating library components.

The global singleton can be restricted to single registration in a JVM. This is another reason libraries must not usurp registration of the global instance. The application or runtime integration must own that operation.

## 8. Constructor Injection vs. Global Access: Which to Choose?

| Criterion | Constructor Injection | `GlobalOpenTelemetry.get()` |
|---|---|---|
| Is the dependency explicit? | Yes, via constructor | No, it is a hidden dependency |
| Unit testing | Easy to pass no-op or a dedicated test SDK | Requires managing global state |
| Multiple differently configured instances in one JVM | Well supported | Limited by the global singleton |
| Compatibility with legacy libraries lacking injection points | Requires changing object creation API | Can be convenient |
| Initialization timing | When the application creates the object | Depends on global registration and retrieval timing |

Prefer injection for new library APIs. Global access can be a practical choice for legacy libraries or instrumentation designed for global runtime integration, but the library must not register an SDK itself or mutate the application's global state.

## 9. Do Not Alter Business Logic When Telemetry Is Disabled

No-op behavior is only meaningful if instrumentation does not change the library's contract. Avoid:

- Throwing exceptions when no SDK is present.
- Requiring users to supply a Collector endpoint to invoke business functionality.
- Skipping business operations when a span is not recording.
- Using a span ID or trace ID as a transaction key or business identifier.
- Using metric recording as a condition to update business state.
- Introducing side effects in attribute computation functions or observable callbacks.

When telemetry is enabled, exporter or Collector failures should also not break business requests when the library only records instrumentation. The observability pipeline must be configured to handle errors independently according to SDK/exporter and runtime policies.

## 10. Dependency Hygiene and Version Compatibility

A library reused by multiple applications may encounter different OpenTelemetry API versions. To reduce conflicts:

- Use a BOM or dependency management to control OpenTelemetry modules within the same build.
- Do not pin SDK/exporter versions in the library unless truly necessary.
- Do not repackage the OpenTelemetry API inside the JAR.
- Avoid depending on experimental/incubator APIs without a clear reason and compatibility commitment.
- Verify binary compatibility when upgrading API versions.
- Do not require applications to use the same exporter or backend as the library.

If the library's public API exposes OpenTelemetry types, the API version becomes part of the dependency contract. Document the minimum compatible version and test against supported versions. If OpenTelemetry is solely an implementation detail, keep it in an internal dependency scope to reduce compile constraints for consumers.

## 11. Integrating the API in Metrics and Logs Libraries

The same principles apply to other signals.

Counter example:

```java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.api.metrics.LongCounter;
import io.opentelemetry.api.metrics.Meter;

public final class CatalogMetrics {
    private final LongCounter lookups;

    public CatalogMetrics(OpenTelemetry openTelemetry) {
        Meter meter = openTelemetry.getMeter("com.acme.catalog-client", "2.1.0");
        this.lookups = meter.counterBuilder("catalog.lookups")
                .setDescription("Total number of catalog lookups")
                .setUnit("{lookup}")
                .build();
    }

    public void recordLookup() {
        lookups.add(1);
    }
}
```

When there is no SDK, calling `add(1)` remains safe but produces no exported metric. Do not use the metric recording result to determine whether a lookup succeeded.

For logs, a library can emit logs via SLF4J following application conventions, or use the OpenTelemetry Logs API if explicitly required. Do not emit the same log twice through both an SLF4J bridge and the OTel Logs API without deduplication design. If users do not install a Logs SDK or suitable bridge, no-op log telemetry does not replace a standard logging framework.

## 12. Testing the Library in Both Modes

A good library needs to work properly both when telemetry is unconfigured and when an SDK is present.

### Testing Without an SDK

- Include only the OpenTelemetry API on the test classpath or use `OpenTelemetry.noop()` to explicitly supply a no-op implementation.
- Instantiate the library object and invoke business methods.
- Verify results and exceptions still adhere to the contract.
- Verify there are no network requests to a Collector and no required SDK dependencies.
- Verify instrumentation does not change results when `Span.isRecording()` is false.

Example:

```java
CatalogClient client = new CatalogClient(OpenTelemetry.noop());

Product product = client.findProduct("SKU-42");

assertEquals("SKU-42", product.code());
```

This example assumes `CatalogClient`'s constructor accepts `OpenTelemetry` and lookup logic is suitably stubbed/mocked for the test. The goal is to verify that no-op telemetry does not obstruct business functionality.

### Testing With an SDK

- Use a test SDK or in-memory exporter to verify spans are created with the right name and kind.
- Check attributes, events, status, and parent context.
- Check metric instrument names, units, and attributes.
- Verify exceptions do not prevent `span.end()`.
- Verify the library does not create a global SDK or send data to unintended endpoints.

There is no need to run a production Collector for every unit test. Separate integration tests can verify the exporter and Collector when needed.

## 13. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Library depends on `opentelemetry-sdk` | Imposes an implementation and bloats dependencies for all consumers | Depend only on the API if the library only instruments |
| Library creates its own exporter/Collector endpoint | Application loses control of pipeline and credentials | Let the host application configure export |
| Library registers global SDK | Conflicts with agent/starter or application SDK | Do not set global in the library |
| Retrieving global tracer before SDK is registered | May cache a no-op tracer | Initialize SDK early or use constructor injection |
| Assuming API dependency exports telemetry automatically | No data in backend | Application needs an SDK/runtime and exporter |
| Business logic depends on `isRecording()` | Functionality changes when telemetry is off | Only use recording state for telemetry optimization |
| Using trace ID as a business ID | Incorrect behavior when no-op or trace is unsampled | Use a dedicated business identifier |
| Shading/relocating OpenTelemetry API | Type incompatibility between library and SDK | Use regular dependencies, do not repackage the API |
| Library and application use conflicting API versions | Runtime errors or binary incompatibility | Use a BOM and verify dependency convergence |

## Checklist for Library Authors

- [ ] Depend only on `opentelemetry-api` when instrumenting.
- [ ] Do not pull SDK, exporters, or Collector config into required dependencies.
- [ ] Prefer receiving `OpenTelemetry` via constructor or factory.
- [ ] If using the global instance, do not register or mutate the global SDK.
- [ ] Use stable instrumentation scope name and version.
- [ ] Business logic still runs when all instruments are no-op.
- [ ] Do not use trace/span IDs as business data or transaction keys.
- [ ] Only check `isRecording()` to avoid expensive telemetry calculations.
- [ ] Use try/finally or try-with-resources to manage spans and Scope.
- [ ] Do not shade/relocate OpenTelemetry API classes.
- [ ] Manage API versions and test binary compatibility.
- [ ] Test both no-op mode and SDK-enabled mode.

A library should depend on the OpenTelemetry API to provide instrumentation without dictating how the application collects or exports data. When users do not install an SDK, the no-op implementation allows the library to continue functioning normally without producing telemetry. When users enable the Java agent, Spring Boot starter, or a custom SDK, those same API calls can be recorded according to the application's configuration. A clear API/SDK boundary keeps libraries reusable, testable, and avoids taking over observability management from consumers.
