# Testing with Test Registries or Fake Exporters

## 1. Why Test Telemetry at the Application Level?

In a Spring Boot application using **Spring Modulith**, telemetry helps verify that modules are invoked, events are published, listeners execute, and processing steps can be traced. When observability configuration changes, the application can still start and handle business logic normally while metrics go unregistered, spans lack attributes, or exporters fail to send data as expected.

If you rely only on production dashboards, schema or exporter bugs are often discovered late. Automated tests can verify instrumentation right in CI using in-memory components:

- **Test registries** record meters/observations inside the test process to verify names, types, units, and tags.
- **Fake exporters or in-memory exporters** collect finished spans to verify span names, attributes, statuses, and trace relationships.
- **Mock endpoints or test collectors** verify export requests over real protocols when transport verification is required.

These techniques test telemetry contracts without sending test data to production Prometheus, Tempo, or logging systems.

However, a passing test registry check does not prove Prometheus can scrape the endpoint; a passing in-memory span exporter check does not prove the OTLP network exporter can reach the collector. Choose the test level matching the question you need to answer.

This lesson belongs to the **Testing** chapter of the **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY** module. This module guides using Spring Modulith to document application module boundaries and observe interactions across parts of a Spring Boot application, including the module graph, Actuator, event metrics, tracing, and context propagation.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish unit tests of instrumentation, integration tests in a Spring context, and export path tests.
2. Use `SimpleMeterRegistry` to verify metric names, types, values, and tags.
3. Use `TestObservationRegistry` to verify that observations are created and follow the right convention.
4. Use `InMemorySpanExporter` or a fake exporter to inspect spans.
5. Test Spring Modulith event metrics and module-entry observations.
6. Verify output from the Actuator Prometheus endpoint.
7. Test context propagation for async listeners.
8. Avoid tests that depend on real backends or unstable timing data.

## 2. Choosing the Right Test Level

No single test type covers the entire telemetry pipeline. Separate the questions:

| Test level | Components | Can verify | Does not verify by itself |
| --- | --- | --- | --- |
| Unit test | `SimpleMeterRegistry`, `TestObservationRegistry`, fake exporter. | Instrumentation code produces the right meters/observations/spans and metadata. | Spring auto-configuration, network export, backend ingestion. |
| Spring integration test | `@SpringBootTest`, real context registry, test exporter. | Bean wiring, Spring Modulith instrumentation, listeners, and meter registration. | Production collector/backend infrastructure. |
| Endpoint test | MockMvc/WebTestClient calling Actuator. | Metric exposition and endpoint exposure/authorization. | Periodic Prometheus scraping outside the test environment. |
| Exporter transport test | Fake OTLP receiver or test collector. | Payloads are sent over the expected protocol, endpoint, and headers. | Durability and capacity of production backends. |
| End-to-end test | Test environment with dedicated collector/backend. | Telemetry flows through the full pipeline and is queryable. | Behavior under all production loads and failure modes. |

Keep many small tests, each verifying a single contract. Reserve end-to-end tests for critical paths because they are slower and more environment-dependent.

## 3. Testing Metrics with SimpleMeterRegistry

`SimpleMeterRegistry` is Micrometer's in-memory registry. It suits unit tests because it requires no Prometheus server or exporter.

### 3.1. Creating a Metric-Recording Component

Example component recording module entry counts:

~~~java
package com.example.shop.observability;

import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.stereotype.Component;

@Component
public class ModuleInvocationMetrics {

    private final MeterRegistry registry;

    public ModuleInvocationMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    public void record(String module, String outcome) {
        registry.counter(
            "shop.module.invocations",
            "module", module,
            "outcome", outcome
        ).increment();
    }
}
~~~

The metric name and tags here form an application-defined contract. Values for `module` and `outcome` should come from a bounded set, not unique per-request IDs.

### 3.2. Writing the Unit Test

~~~java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

import static org.assertj.core.api.Assertions.assertThat;

class ModuleInvocationMetricsTest {

    @Test
    void recordsInvocationWithExpectedTags() {
        try (SimpleMeterRegistry registry = new SimpleMeterRegistry()) {
            ModuleInvocationMetrics metrics =
                new ModuleInvocationMetrics(registry);

            metrics.record("payment", "success");
            metrics.record("payment", "success");

            Counter counter = registry.find("shop.module.invocations")
                .tags("module", "payment", "outcome", "success")
                .counter();

            assertThat(counter).isNotNull();
            assertThat(counter.count()).isEqualTo(2.0);
        }
    }
}
~~~

This test verifies three things: the meter was registered, tag values are right, and the counter incremented the expected number of times. If a tag key or metric name changes, the test catches the contract drift.

### 3.3. Checking Type, Unit, and Cardinality

Do not assert only values. You can verify:

- Meter type is Counter, Timer, Gauge, or DistributionSummary as intended.
- Unit and description are declared properly.
- Tag keys match an allowlist.
- No tags like `traceId`, `orderId`, or `customerId` are present.
- Tag values belong to bounded categories.

For Timers, record a fixed duration:

~~~java
Timer timer = registry.timer(
    "shop.module.listener.duration",
    "module", "notification"
);

timer.record(Duration.ofMillis(25));

assertThat(timer.count()).isEqualTo(1);
assertThat(timer.totalTime(TimeUnit.MILLISECONDS)).isEqualTo(25.0);
~~~

Do not assert execution times with overly tight thresholds in unit tests. Record a deterministic duration as shown to test semantics; real performance needs dedicated benchmarks or performance tests.

## 4. Testing Observations with TestObservationRegistry

Micrometer Observation provides a unified abstraction for instrumentation. A single observation can be handled by handlers to produce metrics, spans, or log correlation.

`TestObservationRegistry` belongs to Micrometer Observation's test module and is suited for verifying the observation names and key-values emitted by instrumentation.

### 4.1. Test Dependency

With Gradle:

~~~kotlin
dependencies {
    testImplementation("io.micrometer:micrometer-observation-test")
}
~~~

Use the version managed by your project's Spring Boot/Micrometer BOM to avoid version mismatches between `micrometer-observation` and the test module.

### 4.2. Testing an Observation

~~~java
import io.micrometer.observation.Observation;
import io.micrometer.observation.tck.TestObservationRegistry;
import io.micrometer.observation.tck.TestObservationRegistryAssert;
import org.junit.jupiter.api.Test;

class ModuleObservationTest {

    @Test
    void recordsModuleIdentity() {
        TestObservationRegistry registry =
            TestObservationRegistry.create();

        Observation.createNotStarted("shop.module.entry", registry)
            .lowCardinalityKeyValue("module.identifier", "payment")
            .lowCardinalityKeyValue("module.invocation-type", "BEAN")
            .observe(() -> {
                // Execute the instrumented operation.
            });

        TestObservationRegistryAssert.assertThat(registry)
            .hasObservationWithNameEqualTo("shop.module.entry")
            .that()
            .hasLowCardinalityKeyValue("module.identifier", "payment")
            .hasLowCardinalityKeyValue("module.invocation-type", "BEAN");
    }
}
~~~

This example tests an application-created observation. Observation names and conventions in a real application must match the active instrumentation. With Spring Modulith, do not assume observation names without verifying the version and actual output.

### 4.3. Distinguishing Low-Cardinality and High-Cardinality Values

Low-cardinality key-values can serve as metric dimensions. High-cardinality key-values are better suited for traces/spans, such as a request or entity ID. Never turn a high-cardinality field into a metric tag simply because it appears in the observation context.

If conventions evolve, tests should assert the critical keys relied upon by dashboards/alerts rather than snapshotting every internal framework key. This keeps tests valuable without locking the application to implementation details.

## 5. Testing Spans with InMemorySpanExporter

For tracing, an in-memory exporter can collect finished spans so tests inspect their contents without needing a collector.

### 5.1. Test Dependencies

~~~kotlin
dependencies {
    testImplementation("io.opentelemetry:opentelemetry-sdk")
    testImplementation("io.opentelemetry:opentelemetry-sdk-testing")
}
~~~

Use the OpenTelemetry version managed consistently with your application's bridge/exporter. Avoid pulling a mismatched SDK version onto the test classpath.

### 5.2. Creating a Tracer Provider with an In-Memory Exporter

~~~java
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.context.Scope;
import io.opentelemetry.sdk.OpenTelemetrySdk;
import io.opentelemetry.sdk.trace.SdkTracerProvider;
import io.opentelemetry.sdk.trace.export.SimpleSpanProcessor;
import io.opentelemetry.sdk.testing.exporter.InMemorySpanExporter;
import org.junit.jupiter.api.Test;

import static org.assertj.core.api.Assertions.assertThat;

class ModuleSpanExportTest {

    @Test
    void capturesModuleEntrySpan() {
        InMemorySpanExporter exporter = InMemorySpanExporter.create();
        SdkTracerProvider provider = SdkTracerProvider.builder()
            .addSpanProcessor(SimpleSpanProcessor.create(exporter))
            .build();

        try {
            var openTelemetry = OpenTelemetrySdk.builder()
                .setTracerProvider(provider)
                .build();

            var tracer = openTelemetry.getTracer("shop-service");
            Span span = tracer.spanBuilder("spring.modulith.module").startSpan();

            try (Scope scope = span.makeCurrent()) {
                span.setAttribute(
                    AttributeKey.stringKey("module.identifier"),
                    "payment"
                );
                span.setAttribute(
                    AttributeKey.stringKey("module.invocation-type"),
                    "BEAN"
                );
                span.setStatus(StatusCode.ERROR, "gateway timeout");
            } finally {
                span.end();
            }

            var spans = exporter.getFinishedSpanItems();
            assertThat(spans).hasSize(1);
            assertThat(spans.get(0).getName())
                .isEqualTo("spring.modulith.module");
            assertThat(spans.get(0).getAttributes().get(
                AttributeKey.stringKey("module.identifier")
            )).isEqualTo("payment");
            assertThat(spans.get(0).getStatus().getStatusCode())
                .isEqualTo(StatusCode.ERROR);
        } finally {
            provider.close();
        }
    }
}
~~~

This test proves that the SDK invokes the exporter and the span carries the expected metadata. Because it creates the span directly via the OpenTelemetry API, it does not yet prove Spring Modulith automatically creates the right module-entry span. To test auto-instrumentation, execute module calls through the Spring application context and collect spans from the actual tracer provider used by Micrometer Tracing.

### 5.3. Fake Exporter Recording SpanData

If you want custom control over assertions or to simulate an exporter receiving spans, you can write a fake exporter implementing `SpanExporter`:

~~~java
import io.opentelemetry.sdk.common.CompletableResultCode;
import io.opentelemetry.sdk.trace.data.SpanData;
import io.opentelemetry.sdk.trace.export.SpanExporter;
import java.util.Collection;
import java.util.List;
import java.util.concurrent.CopyOnWriteArrayList;

final class RecordingSpanExporter implements SpanExporter {

    private final List<SpanData> exported = new CopyOnWriteArrayList<>();

    @Override
    public CompletableResultCode export(Collection<SpanData> spans) {
        exported.addAll(spans);
        return CompletableResultCode.ofSuccess();
    }

    @Override
    public CompletableResultCode flush() {
        return CompletableResultCode.ofSuccess();
    }

    @Override
    public CompletableResultCode shutdown() {
        return CompletableResultCode.ofSuccess();
    }

    List<SpanData> exportedSpans() {
        return List.copyOf(exported);
    }
}
~~~

This is a minimal fake exporter implementation per the OpenTelemetry SDK API; match the SDK version used in your project. `RecordingSpanExporter` only records data in-process and does not send OTLP over the network.

### 5.4. What to Assert on SpanData

- Do span name and kind match the supported convention?
- Does the resource contain `service.name` and `service.version` as expected?
- Are module identifier and invocation type present?
- Is ERROR status set when an operation fails?
- Is an exception event recorded if instrumentation policy requires it?
- Are trace ID and parent span preserved across async boundaries?
- Are unauthorized payloads, secrets, or sensitive IDs absent?

Do not assert every attribute added automatically by the SDK. Lock down only the fields belonging to the telemetry contract relied upon by consumers.

## 6. Testing Spring Modulith Event Metrics

Spring Modulith Insight/observability integration can register meters for event publications. In integration tests, verify that meters are created when events are published and test listener outcomes separately.

### 6.1. Checking Meters in the Spring Context

Example checking for the existence of the aggregate meter after publishing an event:

~~~java
@SpringBootTest
class ModulithEventMetricsIntegrationTest {

    @Autowired
    ApplicationEventPublisher events;

    @Autowired
    MeterRegistry registry;

    @Test
    void registersPublishedEventMetric() {
        events.publishEvent(new OrderPlaced(UUID.randomUUID(), Instant.now()));

        List<Meter> meters = registry.getMeters().stream()
            .filter(meter -> meter.getId().getName()
                .equals("module.events.published"))
            .toList();

        assertThat(meters).isNotEmpty();
    }
}
~~~

This example assumes the application has an `OrderPlaced` event and a compatible Insight starter configured. Metric names and tags must be verified against Actuator `/metrics` or the registry of your active version. If meters are created per event type or only under specific conditions, adjust the test to match real semantics.

### 6.2. Checking Tags Without Locking Into Tag Order

Do not assert tag ordering. Inspect keys/values on `Meter.Id`:

~~~java
List<Meter.Id> ids = registry.getMeters().stream()
    .map(Meter::getId)
    .filter(id -> id.getName().equals("module.events.published"))
    .toList();

assertThat(ids).anySatisfy(id -> {
    assertThat(id.getTags())
        .extracting(Tag::getKey)
        .contains("module");
});
~~~

The `module` tag name in this example must be confirmed against your actual Spring Modulith/registry version. If upstream conventions change, update tests and consumers via controlled migration.

### 6.3. Publication Metrics Do Not Replace Listener Tests

The event publication counter only indicates that an event was published per instrumentation. It does not prove a listener completed. Test the listener using a fake collaborator:

~~~java
@Test
void listenerInvokesNotificationPort() {
    // Publish OrderPlaced via ApplicationEventPublisher in the test context.
    // Wait for async listener completion using the test's synchronization mechanism.
    // Assert fakeNotificationSender received the expected order ID.
}
~~~

This is a skeleton because how you wait depends on executor and transaction configuration. Avoid fixed `Thread.sleep()` calls; use a latch, Awaitility, or a test hook with a timeout to synchronize. If the listener uses `@ApplicationModuleListener`, test transaction boundaries and the publication registry as well when testing recovery.

## 7. Testing Module-Entry Observations in the Spring Context

Unit tests with `TestObservationRegistry` verify the convention produced by a component. To confirm Spring Modulith actually instruments module boundaries, write an integration test invoking a public bean through the Spring context.

### 7.1. Integration Test Structure

~~~java
@SpringBootTest
class ModuleEntryObservationIntegrationTest {

    @Autowired
    OrderApplicationService orders;

    @Test
    void invokesPublicModuleApi() {
        orders.placeOrder(new PlaceOrderCommand(/* test data */));

        // Collect observations/spans from the registry or test exporter
        // configured in the Spring context.
        // Assert the span's module identifier and invocation type.
    }
}
~~~

This is a skeleton: `OrderApplicationService`, the command, and the test exporter belong to your application. The test must invoke through a Spring-managed bean/proxy; direct constructor calls or self-invocation can bypass module boundary instrumentation.

### 7.2. Do Not Assume Every Method Creates a Module Span

Spring Modulith observes appropriate module entry points. A private helper method or an internal call within the same bean does not necessarily create a new module-entry span. Design tests around public module APIs and invocation types supported by the framework.

### 7.3. Testing with ObservationRegistry in the Application

If you need to collect observations instead of spans, configure the test context to use `TestObservationRegistry` or a custom `ObservationHandler` that records observations. Ensure that exact `ObservationRegistry` is the one used by Spring Modulith auto-configuration in tests; creating a separate registry and asserting against it will miss observations emitted from the application context.

With Spring Boot, observability may be reduced/disabled in certain test slices or test configurations. Check your Boot version's behavior and enable the appropriate observability test auto-configuration before concluding instrumentation is broken.

## 8. Testing Actuator Metrics Endpoints

Registry tests confirm meters exist in-process. Dashboards and Prometheus, however, read data through exposition endpoints. Therefore, include an integration test confirming metrics are exported with the right names and labels.

### 8.1. Testing the Endpoint with MockMvc

~~~java
@SpringBootTest
@AutoConfigureMockMvc
class PrometheusEndpointTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void exposesExpectedMetric() throws Exception {
        mockMvc.perform(get("/actuator/prometheus"))
            .andExpect(status().isOk())
            .andExpect(content().string(
                containsString("shop_module_invocations")
            ));
    }
}
~~~

This test assumes the Prometheus endpoint is exposed and the custom meter has already been registered. You can trigger the operation before calling the endpoint to ensure the meter is created. Exposition names are usually normalized by the registry, so verify real output rather than guessing dot conversions.

If the application uses a separate management port, MockMvc may not fully represent the management server's network path. In that case, use an HTTP test client matching your application configuration.

### 8.2. Checking Health and Modulith Endpoints

You do not need to test every Actuator endpoint in every module. Choose endpoints that serve as operational contracts:

- `/actuator/health`: health status is exposed according to policy.
- `/actuator/prometheus`: required metrics appear.
- `/actuator/modulith`: module information is accessible in authorized environments.

Test unauthorized/forbidden cases too if endpoints are secured. An endpoint returning 401 due to security policy may be correct behavior; do not treat it as an exporter bug.

### 8.3. Checking Schema Instead of Snapshotting Entire Output

Prometheus exposition can add meters or reorder lines. Instead of comparing the entire response as a rigid snapshot, verify:

- Important metric names exist.
- Types/comments if required by contract.
- Required label keys/values.
- Values increment after test actions.
- Absence of high-cardinality labels or sensitive data.

This reduces false positives when the framework adds internal meters.

## 9. Testing Transport with a Fake OTLP Receiver

In-memory exporters verify spans before hitting the network. If you need to confirm the OTLP exporter actually sends requests to an endpoint, spin up a fake receiver or test collector in an integration environment.

### 9.1. When Do You Need a Fake Receiver?

A fake receiver is helpful when you need to test:

- Correct endpoint URL and protocol (OTLP/gRPC or OTLP/HTTP).
- Requests go to the right path/port.
- TLS, headers, or authentication metadata are configured.
- Batch exports occur after flush/shutdown.
- Exporter reacts appropriately to HTTP errors or unavailable receivers.

You do not need a fake receiver for every unit test. Use it for critical export configurations and changes that could break transport.

### 9.2. Test Model

~~~mermaid
sequenceDiagram
    participant T as Test
    participant A as Spring Boot app
    participant E as OTLP exporter
    participant F as Fake OTLP receiver
    T->>F: start local test endpoint
    T->>A: invoke module API
    A->>E: finish span
    E->>F: POST OTLP payload
    F-->>E: success response
    T->>F: inspect captured request
    F-->>T: request and decoded spans
~~~

You can use MockWebServer/WireMock or an OpenTelemetry Collector running in a test container. With OTLP/HTTP, the receiver must handle the content type and protobuf/JSON encoding sent by the exporter. With OTLP/gRPC, use a fake gRPC server or a real collector inside a test container.

### 9.3. What to Assert

- Request hits the right endpoint/path.
- Payload contains expected spans, trace IDs, and required attributes.
- Resource attributes carry service identity.
- Exporter flush completes before the test ends.
- Receiver returns a success response.
- When the receiver returns errors, the application/exporter handles failures per configured behavior.

Do not assert only that an HTTP request was sent. A request can reach the receiver with an empty payload, missing spans, or undecodable data.

### 9.4. Limitations of Fake Receivers

Fake receivers do not fully simulate batching, backpressure, tail sampling, queue persistence, or load resilience of a production collector. Those characteristics require dedicated testing against a compatible collector/backend, typically in staging or performance environments.

## 10. Testing Context Propagation for Async Listeners

Spring Modulith can process events through asynchronous listeners. When a task moves to another executor thread, thread-local context such as observation scope, trace context, or MDC can be lost if the executor does not propagate context.

### 10.1. Configuring an Executor with Context Propagation

In Spring Framework, you can use `ContextPropagatingTaskDecorator` on the appropriate executor:

~~~java
@Bean
ThreadPoolTaskExecutor applicationTaskExecutor() {
    ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
    executor.setCorePoolSize(2);
    executor.setMaxPoolSize(4);
    executor.setQueueCapacity(100);
    executor.setThreadNamePrefix("module-event-");
    executor.setTaskDecorator(new ContextPropagatingTaskDecorator());
    executor.initialize();
    return executor;
}
~~~

This is an illustrative configuration. Confirm that listeners actually use this executor; declaring the bean does not automatically guarantee every asynchronous listener uses it. Some Spring Modulith versions or configurations have dedicated executor mechanisms.

### 10.2. Checking Parent-Child Relationships

Tests should start an operation with a parent span, run async work via the executor, and collect spans with a fake exporter. Then verify:

- Was the listener span exported?
- Does the span share the parent's trace ID?
- Does the listener's parent span ID point to the expected span, or is there an appropriate link per message-processing semantics?
- Are module attributes and invocation type still present?
- Is the scope closed after the task finishes, preventing context leaks to the next task?

Across message brokers or process boundaries, do not expect thread-local context to travel over the network automatically. Trace context must be injected into message headers on the producer and extracted on the consumer; tests must verify header propagation explicitly.

### 10.3. Avoid Tests Based Solely on Log Text

Log MDC is one way to observe correlation, but asserting span parent/child relationships directly is more reliable for confirming trace continuity. You can add log tests verifying traceId/spanId appear in structured logs, but never use log regexes as the sole proof of trace relationships.

## 11. Testing Failures and Exporter Behavior

A fake exporter can simulate various outcomes to check how instrumentation behaves.

| Scenario | How to simulate | What to verify |
| --- | --- | --- |
| Export succeeds | In-memory/recording exporter returns success. | Span is collected exactly once. |
| Export fails | Fake exporter returns a failure result. | Error is recorded per SDK/bridge; test does not confuse with an uncreated span. |
| Exporter shutdown | Close provider after finishing spans. | Flush/shutdown is called and test does not drop spans by exiting too early. |
| Collector unavailable | Fake receiver returns error or does not listen. | Retry/timeout and logging match real configuration. |
| Invalid payload | Test receiver rejects the request. | Protocol/schema errors are observed rather than treated as success. |
| Sampling drops trace | Use a sampler with an explicit drop rate. | Test distinguishes intentional drops from export failures. |

Do not assume the OpenTelemetry SDK retries all errors the same way. Behavior depends on span processors, exporters, retry layers, and bridges. If retry needs testing, place retries in a layer with an explicit contract and test that layer's policy.

### 11.1. Fake Exporter Returning Failure

A fake exporter can return a failure result to test the error branch:

~~~java
import io.opentelemetry.sdk.common.CompletableResultCode;
import io.opentelemetry.sdk.trace.data.SpanData;
import io.opentelemetry.sdk.trace.export.SpanExporter;
import java.util.Collection;

final class FailingSpanExporter implements SpanExporter {

    @Override
    public CompletableResultCode export(Collection<SpanData> spans) {
        return CompletableResultCode.ofFailure();
    }

    @Override
    public CompletableResultCode flush() {
        return CompletableResultCode.ofSuccess();
    }

    @Override
    public CompletableResultCode shutdown() {
        return CompletableResultCode.ofSuccess();
    }
}
~~~

Tests with this exporter should confirm that errors are handled at the proper layer (SDK/exporter/bridge) without claiming spans reached a backend. Do not write tests assuming retries if the active processor does not retry.

### 11.2. Sampling and Exporting Are Two Separate Decision Points

If the sampler returns DROP, the exporter may receive zero spans. If the sampler returns RECORD_AND_SAMPLE while the exporter fails, the span is created but fails to ship. Tests must observe both the sampling decision and exporter invocations to distinguish the two cases.

## 12. Isolating Tests and Avoiding Flaky Tests

Telemetry often involves long-lived registries, executors, and contexts. If tests share mutable state, outcomes can depend on execution order.

### 12.1. Creating a Fresh Registry per Test

- Use a dedicated registry for each unit test.
- Close the registry after the test completes.
- Never hold static MeterRegistries or stateful exporters shared across tests.
- Reset exporters and fake receivers when reusing fixtures.
- Do not assert absolute counter values if another test can write to the same registry.

### 12.2. Closing Tracer Providers and Exporters

Providers must be flushed/closed when tests end so spans reach exporters before assertions run. With batch processors, you may need to call force flush or wait for completion with a timeout; with simple processors, export is more synchronous but lifecycle should still be managed.

Do not leave threads or exporters alive across multiple test classes. That can hang the test suite or produce stray spans.

### 12.3. Avoid Fixed Thread.sleep Calls

Async listeners, batch exporters, and collectors have variable latency. Use:

- CountDownLatch or CompletableFuture with a timeout.
- Awaitility to wait for specific conditions.
- Test hooks indicating listener completion.
- Flush APIs when synchronizing exporters.

If a condition is not met before timeout, the test should fail with helpful diagnostics instead of bumping sleep durations to arbitrary values.

### 12.4. Using a Fixed Clock for Timestamps

When testing event metadata or log timestamps, inject Clock and use `Clock.fixed` so tests do not depend on CI machine wall-clock time. For durations, record a fixed Duration into Timers; do not compare real elapsed test time against overly tight thresholds.

## 13. Recommended Testing Matrix

| Contract | Unit test | Spring integration | Export/transport |
| --- | --- | --- | --- |
| Metric name/type/tags | `SimpleMeterRegistry` | Check MeterRegistry in context | Check `/actuator/prometheus` exposition |
| Observation name/convention | `TestObservationRegistry` | Collect observations from app registry | No network needed if checking convention only |
| Module-entry span | Test span convention separately | Call public module API via Spring context | In-memory exporter or fake OTLP receiver |
| Event publication metric | Check custom meter | Publish event and check Modulith meter | Check Prometheus exposition |
| Listener outcome | Test listener/collaborator | Publish event, wait for listener, and check side effects | No exporter needed unless testing traces |
| Trace propagation | Test context API | Async listener with real executor in test context | Collect parent/child spans from exporter |
| OTLP transport | Not suitable | App context with test exporter | Fake receiver/test collector |
| Log correlation | Test formatter/encoder | Write logs through app context | Log appender/agent/backend test when needed |

You do not need to run every cell on every pull request. Pick tests matching the altered schema or pipeline segment; keep at least one integration test for critical auto-configuration points.

## 14. Common Mistakes When Testing Telemetry

| Symptom | Possible cause | How to resolve |
| --- | --- | --- |
| Counter stays at 0 | Test queries wrong tags, uses a different registry from component, or code never called instrumentation. | Use the same registry instance; check meter IDs and invoke the operation before asserting. |
| Meter missing in Spring test | Auto-configuration disabled, registry not created, or test slice excluded dependency. | Check application context and dependencies; use a full integration test when needed. |
| TestObservationRegistry sees no observations | Component uses a different ObservationRegistry. | Inject the same registry into components and tests; do not create a separate registry. |
| No spans in InMemorySpanExporter | Span not ended, sampler dropped it, different provider used, or processor not flushed. | Check sampling, tracer provider, span lifecycle, and flush. |
| Test sees spans without module attributes | Test created spans manually instead of going through module instrumentation. | Call public module API via Spring context and verify auto-instrumentation. |
| Span parent ID lost in async listener | Executor does not propagate context or message headers not injected/extracted. | Check task decorator and boundary propagation. |
| Prometheus endpoint returns 404 | Endpoint not exposed or registry dependency missing. | Check Actuator, registry, and management exposure config. |
| Metric test passes but endpoint lacks metric | Registry has meter but exporter filter/endpoint suppresses it. | Check naming conventions, filters, and exposition output. |
| Test passes alone, fails in full suite | Static registry/exporter or executor shares mutable state. | Create isolated fixtures, reset, and close resources after each test. |
| Async test passes intermittently | Uses fixed sleep or does not wait for listener/exporter completion. | Use latch/Awaitility/flush with timeout. |
| Fake OTLP receiver receives no requests | Exporter not flushed, wrong protocol/path/port, or sampler dropped spans. | Check exporter config, sampling, endpoint, and shutdown lifecycle. |
| Export failure test passes falsely | Test only checks span creation, not exporter result/error. | Assert failures at the right exporter/SDK layer and do not assume backend delivery. |

### 14.1. Do Not Mock All of Micrometer

Mocking MeterRegistry or ObservationRegistry may help in a very narrow unit test, yet mocks usually fail to preserve real registry semantics, meter identity, tag matching, or handler lifecycles. For metric/observation contracts, real in-memory test registries provide stronger evidence.

### 14.2. Do Not Turn Tests into Copies of Implementation

If production code changes how a Counter is created while preserving the metric contract, tests should care only about name/type/tags/value. Avoid asserting internal method call order or entire object graphs when consumers do not depend on them.

### 14.3. Do Not Test Networking with an In-Memory Exporter

An in-memory exporter proves the SDK invokes the exporter in-process. It does not test DNS, TLS, the OTLP protocol, authentication, collector pipelines, or backend ingestion. When transport is the target, use a fake receiver/test collector.

## 15. Pre-Merge Checklist

1. **Choose the right test level:** unit, Spring integration, endpoint, or transport.
2. **Metric contract:** name, type, unit, description, and tags are verified.
3. **Observation contract:** observation name and key low-cardinality keys are confirmed.
4. **Trace contract:** span name, attributes, status, resource, and parent/link are verified.
5. **Spring Modulith:** module-entry observations are created when invoking public module APIs.
6. **Event metrics:** publication meters are registered; listener outcomes are tested separately.
7. **Actuator:** required endpoints return expected data and security behavior is verified.
8. **Exporter:** in-memory/fake exporters are used for appropriate assertions.
9. **Transport:** fake OTLP receivers or test collectors are used when protocol/config changes.
10. **Async context:** trace context propagates properly across executors or message boundaries.
11. **Isolation:** registries, exporters, executors, and fake servers have explicit lifecycles.
12. **Determinism:** use Clock.fixed, fixed durations, and synchronization with timeouts.
13. **Cardinality/privacy:** never emit unique IDs or sensitive data into metric labels.
14. **Consumers:** critical dashboard/alert queries still match the schema.
15. **CI:** tests require no production credentials or backends.

## 16. Hands-On Exercises

### Exercise 1 — Metric Unit Test

Write a component recording a counter of module invocations by module and outcome. Use SimpleMeterRegistry to confirm metric name, counter value, and tags. Add a test ensuring unique IDs are not used as tags.

### Exercise 2 — Testing Observation Conventions

Create an observation for an operation in the payment module. Use TestObservationRegistry to verify observation name, module identifier, and invocation type. Temporarily alter a key and observe the test catching schema drift.

### Exercise 3 — Testing Spans with a Fake Exporter

Use InMemorySpanExporter to capture spans. Assert span name, module identifier, service resource, and ERROR status. Then change the sampler to drop spans and explain why the exporter receives no data.

### Exercise 4 — Testing Spring Modulith Event Metrics

Publish OrderPlaced in a SpringBootTest. Verify that the event publication meter is registered. Force the listener to fail in the test environment and confirm that publication metrics cannot represent listener completion.

### Exercise 5 — Testing Module-Entry Spans

Call a module's public API through a Spring-managed bean. Collect observations/spans from the application context's registry/exporter. Confirm module identifier and invocation type. Compare with calling a constructor directly to understand why the proxy boundary matters.

### Exercise 6 — Testing OTLP Transport

Start a fake OTLP/HTTP receiver or test collector. Emit a span from the application context, flush the exporter, and inspect the payload decoded by the receiver. Make the receiver return an error to test the error path.

### Exercise 7 — Async Context Propagation

Create a parent span, publish an event through an async listener, and capture the listener span. Check trace ID, parent span ID, or link per semantics. Disable context propagation in the test to observe the difference.

### Self-Check Questions

**Question 1.** When should you use SimpleMeterRegistry?

**Answer:** When you need to test metrics in memory—such as name, type, tags, and value—without requiring Prometheus or a network exporter.

**Question 2.** What does TestObservationRegistry verify?

**Answer:** It verifies that observations are created with the expected names and key-values; the registry must be the actual instance used by the components.

**Question 3.** Does InMemorySpanExporter prove OTLP export works?

**Answer:** No. It captures spans in-process; a fake OTLP receiver or test collector is needed to verify transport.

**Question 4.** Why must module-entry span tests invoke public APIs through the Spring context?

**Answer:** Because Spring Modulith instrumentation is tied to module boundaries and Spring-managed invocations; calling an object directly can bypass proxies and observations.

**Question 5.** Does an event publication counter prove a listener succeeded?

**Answer:** No. You must inspect listener side effects/outcomes and publication state separately.

**Question 6.** Why avoid Thread.sleep in async tests?

**Answer:** Execution times fluctuate; sleeping does not prove completion and produces flaky tests. Use latches, Awaitility, or flush with timeouts.

**Question 7.** When is a fake OTLP receiver needed?

**Answer:** When you need to verify exporter endpoints, protocols, headers, payloads, and error behavior across a network boundary.

## 17. References

- [Micrometer — Testing](https://docs.micrometer.io/micrometer/reference/observation/testing.html): testing Observations with test registries.
- [Micrometer — SimpleMeterRegistry](https://docs.micrometer.io/micrometer/reference/concepts/registry.html): in-memory registry and meter lifecycle.
- [Micrometer — Observation](https://docs.micrometer.io/micrometer/reference/observation/introduction.html): Observation API, handlers, and conventions.
- [OpenTelemetry Java — In-memory exporter](https://github.com/open-telemetry/opentelemetry-java/tree/main/sdk/testing): test exporters and SDK testing utilities.
- [OpenTelemetry Java — Trace SDK](https://opentelemetry.io/docs/languages/java/sdk/): tracer providers, span processors, and exporters.
- [Spring Boot — Testing](https://docs.spring.io/spring-boot/reference/testing/index.html): testing application contexts and auto-configuration.
- [Spring Boot — Actuator Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): metrics endpoints and Prometheus exposition.
- [Spring Framework — Context Propagation](https://docs.spring.io/spring-framework/reference/integration/observability.html): context propagation and observability integration.
- [Spring Modulith — Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): module-entry observations and event metrics.
- [Spring Modulith — Application Events](https://docs.spring.io/spring-modulith/reference/events.html): event publication registry and listener behavior.

**Takeaway:** use test registries to verify meter and observation contracts; use in-memory/fake exporters to verify span data; use fake receivers or test collectors when verifying transport. With Spring Modulith, invoke public module APIs through the Spring context to verify auto-instrumentation, and test event publication separately from listener outcomes. Tests must isolate registries, manage exporter lifecycles, and synchronize async work with timeout-bounded conditions.
