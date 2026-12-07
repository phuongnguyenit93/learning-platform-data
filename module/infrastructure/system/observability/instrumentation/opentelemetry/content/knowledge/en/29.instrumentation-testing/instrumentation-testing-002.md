# sdk-testing Utilities and In-Memory Exporters

OpenTelemetry instrumentation testing needs to verify that data is created accurately before being sent to a backend. Unit tests verify span names, parent-child relationships, attributes, events, and status; component tests verify metrics or log records emitted by the application.

The **opentelemetry-sdk-testing** library provides Java SDK testing utilities, including exporters and readers that store data in memory. Tests can read back exported telemetry and assert directly against the OpenTelemetry data model without needing a network or real backend.

In the **OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY** module, Java/Spring Boot applications emit traces, metrics, and logs via the Java Agent or SDK instrumentation. This lesson focuses on SDK testing tools and in-memory exporters, while clarifying which parts require integration tests with OTLP and the Collector.

## 1. Choosing the right test type for each question

| Test type | Question to answer | Appropriate tool |
|---|---|---|
| Unit test | Does manual code create the right spans, events, and attributes? | SDK fixture and `InMemorySpanExporter` |
| Component test | Does the service emit metrics/logs accurately? | `InMemoryMetricReader`, log exporter, or test appender |
| Spring integration test | Are beans, filters, interceptors, and context wired properly? | Spring Boot Test + test OpenTelemetry SDK |
| Propagation test | Does trace context cross HTTP, executors, or messaging? | Test server/client, propagator, and in-memory SDK |
| OTLP exporter test | Is data encoded and sent over OTLP properly? | Test receiver or mock server |
| Collector integration test | Does the Collector receive, process, and route telemetry accurately? | Collector test deployment/container |
| End-to-end test | Can the backend store and query telemetry? | Full observability test environment |

Do not use unit tests with in-memory exporters to conclude that the Java Agent, OTLP exporter, TLS, authentication, or Collector pipeline are working. Those components lie outside the boundary of an in-memory exporter.

## 2. Adding testing dependencies

With Gradle, add SDK testing to the test configuration using the same version family as the OpenTelemetry SDK:

~~~kotlin
dependencies {
    testImplementation(platform("io.opentelemetry:opentelemetry-bom:VERSION"))
    testImplementation("io.opentelemetry:opentelemetry-sdk")
    testImplementation("io.opentelemetry:opentelemetry-sdk-testing")
}
~~~

Replace `VERSION` with the OpenTelemetry BOM version standardized by the project. Do not mix versions across API, SDK, and SDK testing. Logs API availability may depend on the SDK version; check actual dependencies before use.

## 3. What is InMemorySpanExporter?

**InMemorySpanExporter** is a `SpanExporter` designed for testing. When a span ends and is exported by a processor, the exporter retains `SpanData` in memory so tests can read it back.

Common operations:

- Create a new exporter for the test.
- Attach the exporter to `SimpleSpanProcessor` or an appropriate processor.
- Create spans via a `Tracer`.
- End the span so the exporter receives `SpanData`.
- Read the list of finished spans and assert.
- Reset the exporter between checks if the fixture is reused.

`SimpleSpanProcessor` is generally well suited for unit tests because export occurs immediately when a span ends, making results deterministic. Production typically uses `BatchSpanProcessor` to reduce overhead. Testing with `SimpleSpanProcessor` does not prove that production batch settings are correct.

## 4. Creating a minimal test fixture for spans

JUnit 5 example creating a dedicated SDK instance and attaching `InMemorySpanExporter`:

~~~java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;
import io.opentelemetry.sdk.OpenTelemetrySdk;
import io.opentelemetry.sdk.trace.SdkTracerProvider;
import io.opentelemetry.sdk.trace.export.SimpleSpanProcessor;
import io.opentelemetry.sdk.testing.exporter.InMemorySpanExporter;
import io.opentelemetry.sdk.trace.data.SpanData;
import org.junit.jupiter.api.Test;

import java.util.List;

import static org.junit.jupiter.api.Assertions.*;

class ReservationInstrumentationTest {

    @Test
    void exportsBusinessSpanWithExpectedAttributes() {
        InMemorySpanExporter exporter = InMemorySpanExporter.create();
        SdkTracerProvider tracerProvider = SdkTracerProvider.builder()
                .addSpanProcessor(SimpleSpanProcessor.create(exporter))
                .build();

        OpenTelemetry openTelemetry = OpenTelemetrySdk.builder()
                .setTracerProvider(tracerProvider)
                .build();
        Tracer tracer = openTelemetry.getTracer("reservation-test");

        Span span = tracer.spanBuilder("inventory.reserve").startSpan();
        try (Scope scope = span.makeCurrent()) {
            span.setAttribute("inventory.outcome", "reserved");
        } finally {
            span.end();
        }

        List<SpanData> spans = exporter.getFinishedSpanItems();
        assertEquals(1, spans.size());
        assertEquals("inventory.reserve", spans.get(0).getName());
        assertEquals(
                "reserved",
                spans.get(0).getAttributes().get(
                        io.opentelemetry.api.common.AttributeKey.stringKey(
                                "inventory.outcome"))
        );

        tracerProvider.close();
        exporter.close();
    }
}
~~~

The test creates a dedicated provider without modifying the JVM-wide `GlobalOpenTelemetry`. This isolation prevents tests from depending on execution order or another test having initialized the SDK.

In production code, `Tracer` is typically injected via constructor or obtained from an `OpenTelemetry` provider configured at the application boundary. Tests can inject a `Tracer` from the SDK fixture to verify business instrumentation.

## 5. Checking parent-child relationships

Traces must preserve proper relationships between a request span and child operations. `InMemorySpanExporter` lets you inspect the parent span ID in `SpanData`.

~~~java
Span parent = tracer.spanBuilder("http.server").startSpan();
try (Scope parentScope = parent.makeCurrent()) {
    Span child = tracer.spanBuilder("db.query").startSpan();
    child.end();
} finally {
    parent.end();
}

List<SpanData> spans = exporter.getFinishedSpanItems();
assertEquals(2, spans.size());

SpanData parentData = spans.stream()
        .filter(item -> item.getName().equals("http.server"))
        .findFirst()
        .orElseThrow();
SpanData childData = spans.stream()
        .filter(item -> item.getName().equals("db.query"))
        .findFirst()
        .orElseThrow();

assertEquals(parentData.getSpanId(), childData.getParentSpanId());
assertEquals(parentData.getTraceId(), childData.getTraceId());
~~~

The parent's Span ID must equal the child's `parentSpanId`; both must share the same Trace ID. Do not assert the order of spans in the list if export order is not part of the application contract. A span that ends earlier may be exported first.

If a child does not have the expected parent, check whether the parent span was made current in a `Scope` and whether the `Scope` was closed before the child was created.

## 6. Checking attributes, events, and status

Tests should assert operationally meaningful data:

- Stable span name.
- `SpanKind` matching the operation.
- Accurate parent and Trace ID.
- Attributes following semantic conventions or the business contract.
- Events appearing at expected times.
- Status set to `ERROR` when the operation fails.
- Exception event carrying the appropriate exception type.

Example checking status:

~~~java
Span span = tracer.spanBuilder("payment.authorize").startSpan();
try {
    throw new IllegalStateException("provider unavailable");
} catch (RuntimeException error) {
    span.recordException(error);
    span.setStatus(io.opentelemetry.api.trace.StatusCode.ERROR);
} finally {
    span.end();
}

SpanData data = exporter.getFinishedSpanItems().get(0);
assertEquals(
        io.opentelemetry.api.trace.StatusCode.ERROR,
        data.getStatus().getStatusCode());
assertFalse(data.getEvents().isEmpty());
~~~

Do not assert the entire exception message if the message contains dynamic or sensitive data. Checking exception type, status, and necessary attributes is more stable.

## 7. Tests must not rely on GlobalOpenTelemetry

`GlobalOpenTelemetry` is a JVM-level singleton. If one test calls `setGlobal` and another does the same, execution order can break tests or cause one test to accidentally use another test's exporter.

Prefer:

1. Creating a dedicated `OpenTelemetrySdk` in the fixture.
2. Injecting `Tracer`, `Meter`, or `Logger` into the class under test.
3. Keeping the exporter and provider scoped per test or per test class with a clear lifecycle.
4. Closing the provider/exporter after tests.
5. Using `GlobalOpenTelemetry` only when testing global SDK initialization itself; reset via supported APIs and do not run concurrently with other tests mutating global state.

Do not initialize a new SDK per request in production code. A dedicated fixture is a test-time choice for state isolation.

## 8. InMemoryMetricReader for testing metrics

Metrics are not exported via the same mechanism as spans. **InMemoryMetricReader** is a test reader that collects `MetricsData` from `SdkMeterProvider` without sending data over the network.

Counter creation example:

~~~java
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.metrics.LongCounter;
import io.opentelemetry.api.metrics.Meter;
import io.opentelemetry.sdk.OpenTelemetrySdk;
import io.opentelemetry.sdk.metrics.SdkMeterProvider;
import io.opentelemetry.sdk.testing.exporter.InMemoryMetricReader;
import io.opentelemetry.sdk.metrics.data.MetricsData;

InMemoryMetricReader reader = InMemoryMetricReader.create();
SdkMeterProvider meterProvider = SdkMeterProvider.builder()
        .registerMetricReader(reader)
        .build();

OpenTelemetrySdk sdk = OpenTelemetrySdk.builder()
        .setMeterProvider(meterProvider)
        .build();

Meter meter = sdk.getMeter("checkout-test");
LongCounter counter = meter.counterBuilder("orders.created").build();
counter.add(1, Attributes.of(
        AttributeKey.stringKey("outcome"), "success"));
counter.add(1, Attributes.of(
        AttributeKey.stringKey("outcome"), "success"));

MetricsData metricsData = reader.collectAllMetrics();
assertFalse(metricsData.getResourceMetrics().isEmpty());
~~~

Tests can traverse `ResourceMetrics`, `ScopeMetrics`, and `Metric` to verify metric name, data type, Resource, and dimensions. For Sum metrics, check `LongSumData` or `DoubleSumData` respectively; for histograms, check `HistogramData` and points.

Do not merely assert that a metric exists. Verify:

- Metric name and unit.
- Instrument type and aggregation.
- Attribute keys/values have a finite value set.
- Count or sum changes accurately after the operation.
- Resource attributes reflect the right service/environment.
- No unintended user ID, order ID, or high-cardinality values appear.

## 9. Reading metric points and checking cardinality

The following example illustrates checking metric names and dimensions after collection. How specific data points are retrieved depends on the aggregation type:

~~~java
MetricsData data = reader.collectAllMetrics();

boolean found = data.getResourceMetrics().stream()
        .flatMap(resource -> resource.getScopeMetrics().stream())
        .flatMap(scope -> scope.getMetrics().stream())
        .anyMatch(metric -> metric.getName().equals("orders.created"));

assertTrue(found, "orders.created metric should be exported");
~~~

For counters, use the corresponding data type to verify total count; for histograms, verify observation counts and bucket counts. Do not force all metric data into a single type because gauge, sum, and histogram have different data models.

To test cardinality, run multiple operations with different input values but the same dimension group. Assert that the number of attribute sets remains within the expected finite set. If a user ID is added to a dimension, each user can generate a new time series and the test will catch the unintended growth.

## 10. In-memory log exporter

In OpenTelemetry Java SDK versions that support the Logs API and its corresponding testing exporter, you can use **InMemoryLogRecordExporter** with **SimpleLogRecordProcessor** to retain `LogRecordData` in memory.

Wiring pattern:

~~~java
import io.opentelemetry.sdk.testing.exporter.InMemoryLogRecordExporter;
import io.opentelemetry.sdk.logs.SdkLoggerProvider;
import io.opentelemetry.sdk.logs.export.SimpleLogRecordProcessor;

InMemoryLogRecordExporter logExporter =
        InMemoryLogRecordExporter.create();

SdkLoggerProvider loggerProvider = SdkLoggerProvider.builder()
        .addLogRecordProcessor(
                SimpleLogRecordProcessor.create(logExporter))
        .build();

OpenTelemetrySdk sdk = OpenTelemetrySdk.builder()
        .setLoggerProvider(loggerProvider)
        .build();
~~~

Obtain a `Logger` from the Logs Bridge, emit a log record, and read the `LogRecordData` received by the exporter. APIs for reading records and initializing loggers may vary by version; use signatures from your project's exact SDK testing artifact.

In supported Logs API versions, a `Logger` is obtained from the SDK Logs Bridge, then a `LogRecordBuilder` is used to set body, severity, and attributes before calling emit. Inspect records using the corresponding in-memory exporter API of the exact version instead of assuming getter names are identical across versions.

When testing logs, verify body, severity, timestamp, Resource, instrumentation scope, and trace context when there is an active span. Logs emitted outside a span context may lack a Trace ID/Span ID; tests should not require IDs on every log.

If the application uses an SLF4J/Logback bridge, test the full path from the logging facade through the appender/bridge to the OpenTelemetry Logs SDK. An in-memory log exporter only verifies the SDK receiving records; it does not prove that a Logback encoder or appender attached context properly.

## 11. Testing log-trace correlation in the same test

A test can create a span, emit a log within the span context, and confirm the log record carries the corresponding Trace ID/Span ID. Exact steps depend on the logging bridge or Logs API version.

Procedure:

1. Create a span and call `makeCurrent`.
2. Emit a log while the span is active.
3. End the span and close the scope.
4. Read `SpanData` from `InMemorySpanExporter`.
5. Read `LogRecordData` from the in-memory log exporter.
6. Compare the log's Trace ID and Span ID against the span's `SpanContext`.

If the log is emitted from another thread, the test must verify context propagation to the executor or reactive pipeline. Do not use manual `ThreadLocal` tricks to force a Trace ID into logs; doing so can mask real context propagation bugs.

## 12. Shared test fixtures and lifecycle

A good fixture creates a fresh exporter/provider for each test or resets state explicitly:

~~~java
class TelemetryTestFixture implements AutoCloseable {
    final InMemorySpanExporter spanExporter =
            InMemorySpanExporter.create();
    final SdkTracerProvider tracerProvider =
            SdkTracerProvider.builder()
                    .addSpanProcessor(
                            SimpleSpanProcessor.create(spanExporter))
                    .build();
    final OpenTelemetrySdk openTelemetry =
            OpenTelemetrySdk.builder()
                    .setTracerProvider(tracerProvider)
                    .build();

    Tracer tracer(String scopeName) {
        return openTelemetry.getTracer(scopeName);
    }

    @Override
    public void close() {
        tracerProvider.close();
        spanExporter.close();
    }
}
~~~

JUnit tests can create the fixture in `@BeforeEach` and close it in `@AfterEach`, or use try-with-resources if the fixture implements `AutoCloseable`. Do not share a single mutable exporter across parallel tests without isolation.

If using `BatchSpanProcessor` instead of `SimpleSpanProcessor`, flush before asserting because export runs asynchronously. Call `forceFlush` on the provider and wait for completion within a timeout. Avoid fixed sleeps because they slow down tests and still do not guarantee the exporter has flushed.

## 13. Spring Boot integration tests with a test SDK

In Spring Boot, you can provide an OpenTelemetry test bean so services receive `Tracer` via dependency injection. Test configuration should be isolated from production configuration and loaded only in a test profile or `@TestConfiguration`.

Illustrative example:

~~~java
@TestConfiguration
class TelemetryTestConfiguration {

    @Bean
    InMemorySpanExporter spanExporter() {
        return InMemorySpanExporter.create();
    }

    @Bean(destroyMethod = "close")
    SdkTracerProvider tracerProvider(InMemorySpanExporter exporter) {
        return SdkTracerProvider.builder()
                .addSpanProcessor(SimpleSpanProcessor.create(exporter))
                .build();
    }

    @Bean
    OpenTelemetry openTelemetry(SdkTracerProvider tracerProvider) {
        return OpenTelemetrySdk.builder()
                .setTracerProvider(tracerProvider)
                .build();
    }
}
~~~

This is an illustrative wiring pattern. Adjust bean names, conditional configuration, and lifecycle to match how the application configures OpenTelemetry. If application auto-configuration also creates an SDK provider, exclude or override the right bean to prevent two providers from instrumenting the same operation.

In Spring tests, invoke endpoints/services through the application context and assert spans from the exporter. This approach can verify filters, interceptors, service beans, and custom instrumentation if those components share the same test `OpenTelemetry` bean.

## 14. Testing HTTP instrumentation and context propagation

`InMemorySpanExporter` only receives spans exported by the test SDK provider. It does not instrument HTTP servers/clients by itself. To test HTTP boundaries:

- Use a test server/client and the corresponding instrumentation.
- Send requests with a valid `traceparent` to test extraction.
- Verify the server span has a parent context from `traceparent`.
- Check client spans and propagation headers to downstream services.
- Check response/error statuses and route templates.

If using the Java Agent, the agent initializes its own global SDK and exporter. A test SDK bean in Spring does not replace the provider managed by the agent. You can run the agent in an integration test against an OTLP test receiver or test Collector instance to verify the actual agent pipeline.

## 15. Testing async context

Context propagation must be verified at real boundaries, not only on a single thread:

| Boundary | What the test must verify |
|---|---|
| Executor/ThreadPool | Child span has the right Trace ID and valid parent span |
| `CompletableFuture` | Callback receives the right context after thread switches |
| Reactor | Context is preserved across operators and scheduler boundaries |
| Message producer | Trace context is injected into message metadata |
| Message consumer | Context is extracted and consumer span links properly |
| Scheduled job | Job starts a new trace or links to the source per design |

A simple test using `Scope` on the same thread only tests the scope API. It does not prove instrumentation propagates context across thread pools or message brokers.

## 16. Testing error paths and exceptions

Instrumentation should be tested on both success and failure paths:

- Span has status `ERROR` when the operation fails per policy.
- Exception event contains exception type and stack trace when allowed.
- Error attributes contain no secrets or personal data.
- Span ends even when an exception is thrown.
- Scope is closed and context is restored.
- Retries/fallbacks emit spans or events as designed.

Failure tests often uncover issues missed by happy-path tests, such as a span not ended in `finally` or a `Scope` left open when an exception occurs.

## 17. Resetting exporters and avoiding test cross-contamination

If an exporter is reused within the same test class, reset data before each test using the exporter's reset API. However, creating a fresh exporter per test is usually clearer and safer.

Do not:

- Use a static mutable exporter across an entire suite.
- Assert total span counts when tests run in parallel.
- Depend on test execution order.
- Read the exporter before the batch processor flushes.
- Leave providers running after tests complete.
- Let a global SDK persist across tests without an explicit lifecycle.

If a test suite runs in parallel, each test should have its own provider and exporter. If you need to test concurrency within the same component, that test must actively determine how to collect spans and distinguish each request's Trace ID.

## 18. What do in-memory exporters NOT test?

In-memory tools are valuable but have clear boundaries:

| Not verifiable with in-memory exporters alone | Complementary verification |
|---|---|
| OTLP protobuf/JSON encoding over network | OTLP test receiver or mock server |
| TLS, mTLS, and certificate rotation | Integration test with TLS endpoints |
| Authentication and authorization | Test backend/receiver with auth enabled |
| DNS, load balancer, and network timeouts | Test in an equivalent network environment |
| Collector receiver/processors/exporters | Collector integration test |
| Backend indexing, retention, and queries | Backend test environment |
| Java Agent instrumentation | Run JVM with agent and test receiver |
| Production batch queue behavior | Test with `BatchSpanProcessor` and `forceFlush` |
| Resource detection on host/container | Integration test in target environment |

An in-memory exporter verifies that data reached the exporter in-process. It does not prove data left the JVM, passed through the Collector, or was stored in the backend.

## 19. Common errors when using SDK testing

| Symptom | Possible cause | Fix |
|---|---|---|
| Exporter has no spans | Span was not ended or sampler dropped it | Check lifecycle and sampler |
| Exporter has span but missing attribute | Attribute set after span end or wrong key | Set attributes before end and use standard keys |
| Wrong parent span ID | Parent `Scope` not active when creating child | Check `makeCurrent` and `Scope` lifecycle |
| Flaky pass/fail test | Using `BatchSpanProcessor` and asserting before flush | Call `forceFlush` and await result |
| Test affected by another test | Shared global SDK/exporter | Use isolated provider/exporter |
| Metric does not appear | Collection not called or reader/provider not wired | Check `registerMetricReader` and `collectAllMetrics` |
| Log missing trace context | Log emitted outside active span or bridge not connected | Check context and logging bridge |
| Two duplicate spans | Agent and custom instrumentation both create a span | Verify instrumentation ownership |
| Tests pass but production loses telemetry | OTLP/Collector/backend untested | Add integration and end-to-end tests |

## 20. Testing strategy in CI

A CI pipeline can separate testing into tiers:

1. **Unit tests:** test custom spans, attributes, events, status, and metric instruments with in-memory tools.
2. **Component tests:** run service beans or Spring context with a test SDK to verify wiring.
3. **Propagation tests:** test HTTP, executor, Reactor, and messaging context.
4. **Exporter tests:** send telemetry to an OTLP test receiver to verify protocol and payload.
5. **Collector tests:** run a test Collector config to verify processors and routing.
6. **End-to-end tests:** send marker requests and query traces/logs/metrics in a test backend environment.

Keep unit tests fast and free of infrastructure dependencies. Tiers requiring network or containers can run in separate integration jobs. If the integration environment is unavailable, clearly report which tests did not run rather than marking the entire telemetry suite as passing.

## 21. Instrumentation test writing checklist

1. Use the same OpenTelemetry BOM/version family for SDK and SDK testing.
2. Create an isolated SDK and in-memory exporter per test or fixture with a clear lifecycle.
3. Verify span name, `SpanKind`, Trace ID, Span ID, and parent relationship.
4. Verify attributes, events, status, and exceptions.
5. Use `InMemoryMetricReader` to verify metric name, type, points, and dimensions.
6. Use the in-memory log exporter when supported by the Logs SDK version; if using SLF4J/Logback, test the appender/bridge as well.
7. Test happy paths, error paths, retries, and async context.
8. Flush batch processors before asserting; do not use fixed sleeps.
9. Close providers/exporters and avoid global mutable state.
10. Add OTLP receiver, Collector, and backend tests for layers not covered by in-memory tools.

With **OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY**, SDK testing tools and in-memory exporters let you accurately verify the telemetry produced by Java/Spring Boot code without needing a real backend. `InMemorySpanExporter` fits spans, `InMemoryMetricReader` fits metrics, and the in-memory log exporter can verify the Logs SDK when supported by the version. Use them for unit/component tests, then separately test HTTP propagation, OTLP export, Collector, and backend with integration tests to prove the entire telemetry path.
