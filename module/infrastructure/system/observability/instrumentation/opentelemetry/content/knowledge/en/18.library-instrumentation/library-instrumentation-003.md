# Passing OpenTelemetry or Tracer/Meter as Explicit Dependencies

A Java library can create spans and metrics to describe its internal operations without requiring the consuming application to know implementation details. To do this while keeping telemetry configuration ownership with the host application, the library should accept `OpenTelemetry`, `Tracer`, or `Meter` via a constructor or factory. Passing dependencies explicitly ensures the library uses the exact SDK, Resource, sampler, and exporter configured by the application.

In the `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY` module, Java/Spring Boot applications can combine automatic instrumentation with library-emitted telemetry. This lesson covers designing instrumentation APIs for libraries, choosing between accepting `OpenTelemetry` versus `Tracer`/`Meter` directly, using the OpenTelemetry API without depending on the SDK, integrating at the Spring Boot composition root, testing, and managing Context/lifecycle.

## 1. Why Should a Library Receive Telemetry via Dependency?

A library is often used across multiple applications and environments. The host application may run with a Java agent, Spring Boot starter, manually configured SDK, or with telemetry disabled. If the library initializes its own SDK or picks an exporter itself, it takes over decisions that belong to the application.

Explicit dependency passing establishes a clear boundary:

- The application decides the SDK, Resource, sampling, processors, and exporters.
- The library only receives the API needed to create spans, record measurements, or emit logs.
- The same SDK instance can receive telemetry from both automatic instrumentation and manual instrumentation.
- Tests can swap the dependency for a no-op implementation or a test-scoped SDK.
- The library can be reused without knowing the Collector endpoint or backend.

```mermaid
flowchart TD
    A[Spring Boot application] --> B[Composition root]
    B --> C[OpenTelemetry instance]
    C --> D[Tracer and Meter]
    D --> E[Library instrumentation]
    E --> F[Business spans and measurements]
    C --> G[SDK configured by application]
    G --> H[Sampler / processors / exporters]
    H --> I[OpenTelemetry Collector]
```

The library should not decide where data is sent. It only describes operations; the application-owned SDK applies unified policies across the entire process.

## 2. Using the OpenTelemetry API as a Library Dependency

An instrumentation library typically only needs `opentelemetry-api` to use `OpenTelemetry`, `Tracer`, `Meter`, `Span`, `Context`, and instrument types. There is no need to include `opentelemetry-sdk` or OTLP exporters in the library's runtime dependencies.

Maven example:

```xml
<dependency>
    <groupId>io.opentelemetry</groupId>
    <artifactId>opentelemetry-api</artifactId>
</dependency>
```

Gradle example:

```kotlin
dependencies {
    api("io.opentelemetry:opentelemetry-api")
}
```

If the OpenTelemetry API appears in the library's public constructors or public method signatures, declare the dependency in a way that matches the project's publication model so consumers can compile. Use a BOM or dependency constraints in the application build to keep OpenTelemetry API versions compatible between the library and the application.

Do not add the following dependencies to the library's runtime just to emit telemetry:

- `opentelemetry-sdk` to create providers itself.
- OTLP exporter to send data itself.
- SpanProcessor or MetricReader to manage pipelines itself.
- Java agent artifact for the library to self-attach an agent to the JVM.

SDK/exporter components may be needed in the test module, but should not become runtime requirements of the library merely because it has instrumentation APIs.

## 3. Choosing the Dependency: OpenTelemetry or Tracer/Meter?

There are two common design approaches. Choose based on the scope of responsibility and API surface the component needs.

| Passing Approach | When Appropriate | Advantages | Trade-offs |
|---|---|---|---|
| Pass `OpenTelemetry` | Component needs traces, metrics, propagators, or multiple telemetry APIs | Single dependency facade, easy to extend when the component needs more signals | Component has broader access than strictly necessary |
| Pass `Tracer` | Component only creates spans | Narrow API, clearly shows the component only needs tracing | Caller must create the proper Tracer and scope name |
| Pass `Meter` | Component only records metrics | Narrow API, easy to test and separate concerns | Caller must create the Meter with an appropriate scope |
| Pass both `Tracer` and `Meter` | Component needs traces and metrics but not the rest of OpenTelemetry | Grants only the exact capabilities needed | Constructor has an extra parameter |

A practical rule: a public library-level instrumentation factory can accept `OpenTelemetry`, then create `Tracer` and `Meter` internally; smaller components can accept `Tracer` or `Meter` directly. Avoid passing a broad facade merely for convenience if a component only needs a small API.

## 4. Receiving OpenTelemetry via Constructor

Example of a catalog library that needs to create spans and metrics when looking up products:

```java
public final class CatalogInstrumentation {
    private final Tracer tracer;
    private final LongCounter lookups;
    private final DoubleHistogram lookupDuration;

    public CatalogInstrumentation(OpenTelemetry openTelemetry) {
        Objects.requireNonNull(openTelemetry, "openTelemetry");

        this.tracer = openTelemetry.getTracer(
            "com.example.catalog.instrumentation",
            "1.4.0"
        );

        Meter meter = openTelemetry.getMeter(
            "com.example.catalog.instrumentation",
            "1.4.0"
        );

        this.lookups = meter.counterBuilder("catalog.lookups")
            .setDescription("Number of product lookups")
            .setUnit("{lookup}")
            .build();

        this.lookupDuration = meter.histogramBuilder("catalog.lookup.duration")
            .setDescription("Duration of product lookups")
            .setUnit("s")
            .build();
    }
}
```

The constructor receives the `OpenTelemetry` facade provided by the application. The library creates the API instruments once and retains them for reuse; do not create a new Tracer, Meter, or instrument per request.

### 4.1. Instrumentation Scope

The name `com.example.catalog.instrumentation` identifies the library's instrumentation scope. Version `1.4.0` describes the version of the instrumentation/module emitting telemetry, not the `service.version` of the consuming application.

The scope name should be stable across calls. Do not construct scope names from request IDs, tenant IDs, or class instances. If a library has independent instrumentation modules, each module can use its own scope name so operators can distinguish the telemetry source.

### 4.2. Do Not Store Per-Request State on OpenTelemetry Fields

`OpenTelemetry`, `Tracer`, `Meter`, and instruments are typically shared dependencies that can be held in singleton/service instances. Do not store request-specific `Span`, `Scope`, or Context in shared fields. Spans and Scopes belong to a specific operation and must be closed according to their proper lifecycle.

## 5. Receiving Tracer or Meter Directly

If a component only needs tracing, passing `Tracer` expresses a narrow dependency:

```java
public final class CatalogLookup {
    private final Tracer tracer;

    public CatalogLookup(Tracer tracer) {
        this.tracer = Objects.requireNonNull(tracer, "tracer");
    }

    public Product find(String productCode) {
        Span span = tracer.spanBuilder("catalog.product.find").startSpan();
        try (Scope scope = span.makeCurrent()) {
            return loadProduct(productCode);
        } finally {
            span.end();
        }
    }

    private Product loadProduct(String productCode) {
        // Product retrieval logic.
        return null;
    }
}
```

The caller is responsible for creating the Tracer with the appropriate instrumentation scope name/version:

```java
Tracer tracer = openTelemetry.getTracer(
    "com.example.catalog.instrumentation",
    "1.4.0"
);
CatalogLookup lookup = new CatalogLookup(tracer);
```

If the component only needs metrics, `Meter` can be passed similarly:

```java
public final class QueueMetrics {
    private final LongUpDownCounter inFlight;

    public QueueMetrics(Meter meter) {
        this.inFlight = meter.upDownCounterBuilder("catalog.queue.in_flight")
            .setDescription("Number of tasks currently being processed")
            .setUnit("{task}")
            .build();
    }

    public void taskStarted() {
        inFlight.add(1);
    }

    public void taskFinished() {
        inFlight.add(-1);
    }
}
```

Do not let both the caller and the library create two instruments for the same measurement without reason. Establish a single owner for defining metric names, descriptions, units, and attributes.

## 6. Do Not Use GlobalOpenTelemetry as an Implicit Dependency in Libraries

`GlobalOpenTelemetry.get()` can be useful at the composition root of a legacy application or an integration point that cannot receive dependencies. However, a reusable library should not call the global registry in multiple places.

Problems when using global lookup inside a library:

- Dependencies are hidden from constructors and public APIs.
- Hard to test because tests must mutate global state.
- Initialization order affects results if the library is instantiated before the SDK sets the global instance.
- Two libraries may depend on different global configurations and cannot be controlled independently.
- Hard to run multiple telemetry pipelines or multiple OpenTelemetry instances in the same JVM when a use case requires it.

Preferred design:

```java
public CatalogClient(Tracer tracer, Meter meter) {
    this.tracer = tracer;
    this.meter = meter;
}
```

The application decides how to obtain the dependencies and passes them into the constructor. If legacy support is needed, an adapter/factory can be provided in the application integration module where the global lookup is performed once and turned into an explicit dependency. Do not scatter global lookups across every class in the library.

## 7. Attaching Business Spans to the Current Context

When a library is called inside an already instrumented request, the current Context usually contains a parent span. A span created by the library automatically uses the current Context as its parent unless another parent is specified.

```java
Span span = tracer.spanBuilder("catalog.product.find")
    .setSpanKind(SpanKind.INTERNAL)
    .startSpan();

try (Scope scope = span.makeCurrent()) {
    return repository.find(productCode);
} finally {
    span.end();
}
```

`startSpan()` creates the span but does not automatically make it current. `makeCurrent()` opens a Scope so child instrumentations, such as JDBC or HTTP client instrumentation, see the new business span. Closing the Scope restores the previous Context; `end()` finishes the span.

Do not hold a Scope across multiple requests or close a Scope on a different thread than the one that opened it. Use try-with-resources to guarantee Context restoration when an exception occurs.

## 8. Complete Example: Library Creating Spans and Metrics

A method can record lookup counts, measure duration, and create a span for the operation. Attributes must have low cardinality; do not put product codes into metric attributes if nearly every product code is unique.

```java
public final class CatalogInstrumentation {
    private static final Attributes LOOKUP_ATTRIBUTES = Attributes.of(
        AttributeKey.stringKey("catalog.source"), "primary"
    );

    private final Tracer tracer;
    private final LongCounter lookups;
    private final DoubleHistogram duration;

    public CatalogInstrumentation(OpenTelemetry openTelemetry) {
        String scopeName = "com.example.catalog.instrumentation";
        String scopeVersion = "1.4.0";

        this.tracer = openTelemetry.getTracer(scopeName, scopeVersion);
        Meter meter = openTelemetry.getMeter(scopeName, scopeVersion);

        this.lookups = meter.counterBuilder("catalog.lookups")
            .setDescription("Number of product lookups")
            .setUnit("{lookup}")
            .build();

        this.duration = meter.histogramBuilder("catalog.lookup.duration")
            .setDescription("Duration of product lookups")
            .setUnit("s")
            .build();
    }

    public Product find(String productCode, ProductRepository repository) {
        Span span = tracer.spanBuilder("catalog.product.find")
            .setSpanKind(SpanKind.INTERNAL)
            .startSpan();
        long startedAt = System.nanoTime();

        lookups.add(1, LOOKUP_ATTRIBUTES);
        try (Scope scope = span.makeCurrent()) {
            Product product = repository.find(productCode);
            span.setAttribute("catalog.result", product == null ? "miss" : "hit");
            return product;
        } catch (RuntimeException error) {
            span.recordException(error);
            span.setStatus(StatusCode.ERROR, "Catalog lookup failed");
            throw error;
        } finally {
            duration.record(
                (System.nanoTime() - startedAt) / 1_000_000_000.0,
                LOOKUP_ATTRIBUTES
            );
            span.end();
        }
    }
}
```

The example uses `System.nanoTime()` for monotonic duration measurement rather than wall-clock timestamps for duration calculations. `catalog.result` has two values, `hit` and `miss`, keeping cardinality bounded. `productCode` is not put into metric attributes or the span name.

If `repository.find()` is already auto-instrumented by JDBC instrumentation to create a client/database span, the business span `catalog.product.find` acts as the parent grouping the lookup step. Do not create an additional manual database span duplicating the span created by the agent.

## 9. Composition Root in Spring Boot

The composition root is where the application instantiates and wires objects together. This is the right place to obtain OpenTelemetry from the starter/agent or the application's SDK configuration, and pass dependencies into the library.

Example if the application has an `OpenTelemetry` bean provided by an integration:

```java
@Configuration
class CatalogConfiguration {
    @Bean
    CatalogInstrumentation catalogInstrumentation(OpenTelemetry openTelemetry) {
        return new CatalogInstrumentation(openTelemetry);
    }
}
```

If a component only needs Tracer and Meter, the composition root can pass narrow APIs:

```java
@Configuration
class CatalogConfiguration {
    @Bean
    CatalogLookup catalogLookup(OpenTelemetry openTelemetry) {
        Tracer tracer = openTelemetry.getTracer(
            "com.example.catalog.instrumentation", "1.4.0"
        );
        return new CatalogLookup(tracer);
    }
}
```

Whether the starter provides an `OpenTelemetry` bean directly depends on the integration/version. If no bean exists, the application needs to provide an adapter at the composition root based on the current SDK ownership mechanism. With the Java agent, the application's integration point can fetch the global instance once and pass it into beans; the library still does not need to know the global registry exists.

Do not create a new SDK or exporter inside a `@Bean` factory if the starter/agent already owns the pipeline. Spring beans only wire API facades and instrumentation objects together.

## 10. Testing the Library Without a Collector

Passing explicit dependencies makes testing simpler. The library can receive a no-op implementation when tests do not verify telemetry, or use the OpenTelemetry SDK test dependency to assert spans and metrics are created properly.

Principles:

- `opentelemetry-sdk` and in-memory exporters belong only in test scope.
- No need to start a real Collector for unit tests checking span names, attributes, or statuses.
- Test that spans are ended both when operations succeed and when exceptions are thrown.
- Test instrumentation scope name/version if that is a contract to maintain.
- Test metric names, units, descriptions, and attribute cardinality.
- Do not mutate the global singleton in tests if the class receives dependencies via constructor.

Example test structure with `InMemorySpanExporter`:

```java
InMemorySpanExporter exporter = InMemorySpanExporter.create();
SdkTracerProvider provider = SdkTracerProvider.builder()
    .addSpanProcessor(SimpleSpanProcessor.create(exporter))
    .build();

OpenTelemetry openTelemetry = OpenTelemetrySdk.builder()
    .setTracerProvider(provider)
    .build();

CatalogInstrumentation instrumentation = new CatalogInstrumentation(openTelemetry);
// Invoke the operation under test.
// Then inspect exporter.getFinishedSpanItems().
```

This snippet uses the SDK and in-memory exporter for testing, not as a runtime configuration of the library. When the test completes, close the provider and clean up the exporter according to the test fixture lifecycle.

## 11. No-op and Applications Without Telemetry Enabled

A reusable library should behave correctly even when telemetry is not enabled. The OpenTelemetry API has no-op implementations so instrumentation calls do not alter business outcomes when there is no recording SDK.

An application can provide no-op APIs for tests or environments that do not need telemetry. If the library requires the dependency via constructor, the caller must pass a valid instance; avoid accepting `null` and checking for null on every span write.

Do not write business logic that depends on `span.isRecording()` or export results. Sampling can make a span non-recording; the application must still execute the operation normally.

## 12. Propagating Context When the Library Runs Asynchronously

The current Context is typically stored per thread in Java. If the library offloads work to an executor, Context does not automatically follow the task in all cases. Context can be captured at submission time and wrapped around the Runnable:

```java
Context captured = Context.current();
executor.execute(captured.wrap(() -> {
    libraryWorker.process(item);
}));
```

If a component needs an explicit parent context, it can accept `Context` as a parameter to the async operation or capture it in the calling API. The captured Context must correspond to the operation that created the task. Do not store a request's Context in a shared field to reuse for subsequent requests.

With `CompletableFuture`, Spring `@Async`, or Reactor, check the existing executor and integration. If the Java agent/starter already propagates Context for that executor, avoid wrapping it unnecessarily a second time. With Reactor, use a bridge compatible with Reactor Context rather than assuming ThreadLocal always holds across scheduler thread switches.

## 13. Managing Exceptions, Attributes, and Span Lifecycle

A library should record errors at the operation boundary it owns. If an operation throws an exception and fails, it can call `recordException()` and set status `ERROR`. `recordException()` does not set status automatically and does not end the span.

```java
Span span = tracer.spanBuilder("catalog.refresh").startSpan();
try (Scope scope = span.makeCurrent()) {
    refreshCatalog();
} catch (CatalogException error) {
    span.recordException(error);
    span.setStatus(StatusCode.ERROR, "Catalog refresh failed");
    throw error;
} finally {
    span.end();
}
```

If an exception is handled and the overall operation still succeeds, it is not necessary to mark the overall span as `ERROR`. Avoid recording the same throwable multiple times on the same span if other instrumentation already recorded it.

Attributes should describe the operation using controlled values. Do not put tokens, passwords, payloads, PII, or high-cardinality IDs into span/metric attributes. Span names must be stable and not contain values from a specific invocation.

## 14. Version Compatibility and API Boundaries

A library exposing the OpenTelemetry API in public signatures should manage versions intentionally. If the library and application pull in different API versions, dependency resolution may select a single version, while runtime compatibility still depends on binary/API changes.

Best practices:

1. Choose the minimum OpenTelemetry API version that the library needs.
2. Use a BOM or dependency constraints to align OpenTelemetry artifacts in the application.
3. Avoid forcing consumers to use a specific SDK/exporter.
4. Do not expose classes from `opentelemetry-sdk` in the library's public API.
5. Document that the instrumentation scope version is the library/module version, not the service version.
6. Test against the Spring Boot/Java and agent versions the project claims to support.

If a library must support multiple telemetry APIs or observability systems, keep the public interface narrow to reduce coupling. Do not build custom wrappers around every OpenTelemetry class if the wrapper adds no useful abstraction or contract.

## 15. Common Pitfalls

| Symptom | Possible Cause | Fix |
|---|---|---|
| Library emits no telemetry | Caller passed no-op or an API instance without an SDK | Check composition root and SDK ownership |
| Library span becomes a root span | Current Context has no parent or Scope was not opened | Check caller context and `makeCurrent()` |
| Library Resource differs from application | Library created its own SDK/provider | Receive OpenTelemetry/Tracer/Meter from the application |
| Cannot unit test independently | Class calls global singleton or initializes an exporter | Pass dependencies via constructor and use test SDK |
| Too many unnecessary instrumentation scopes | Creating Tracer/Meter per request or ID | Create once with a stable scope name/version |
| Span ends before async work finishes | Calling `end()` right after submitting task | Keep span open until the operation actually completes |
| Trace breaks when executor switches threads | Context was not captured/restored | Wrap tasks or use compatible integration |
| Duplicate spans with Java agent | Library creates spans for already auto-instrumented HTTP/JDBC operations | Only create spans for distinct business boundaries |
| Application pulls in unexpected SDK/exporters | Library declares SDK/exporter at runtime | Depend only on the API at library runtime |

## 16. Adoption Process for Java Libraries

1. Identify required telemetry: tracing, metrics, or both.
2. Add `opentelemetry-api` as a dependency, managing versions via BOM/constraints.
3. Design constructors/factories accepting explicit `OpenTelemetry`, `Tracer`, or `Meter`.
4. Create Tracer/Meter/instruments once with a stable instrumentation scope name/version.
5. Select business operations with diagnostic value and create spans at proper boundaries.
6. Use the current Context as parent; open and close Scopes in the proper execution path.
7. Record metrics with low-cardinality attributes and clear units/descriptions.
8. Capture/restore Context when crossing into executors or async boundaries.
9. Let the application own the SDK, Resource, sampler, processors, and exporters.
10. Test using no-op or an in-memory SDK; do not require a Collector for unit tests.
11. Inspect actual traces in a Spring Boot application to avoid duplicate spans with the agent.

## 17. Key Takeaways

- Libraries should receive `OpenTelemetry`, `Tracer`, or `Meter` via constructor/factory instead of looking up a global SDK themselves.
- `opentelemetry-api` is usually the required runtime dependency; SDK and exporters belong to the application.
- Pass `OpenTelemetry` when a component needs multiple APIs; pass `Tracer`/`Meter` when you want a narrow dependency.
- Create Tracer, Meter, and instruments once with a stable instrumentation scope name/version.
- The Spring Boot composition root is responsible for wiring the SDK instance into the library.
- Do not create a second SDK/provider/exporter or scatter global lookups inside the library.
- Use current Context and Scope so business spans attach to the right parent; capture Context across async boundaries.
- Test using no-op or in-memory SDKs without needing a Collector for unit tests.
- Do not create spans duplicating automatic instrumentation, and do not put sensitive or high-cardinality data into attributes.
