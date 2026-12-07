# Separating Unit Measurement Tests from Integration Tests Through Receiving Systems

## Why Separate These Two Types of Tests?

A Micrometer measurement can be accurate inside the application's registry and still fail to reach the monitoring system. Conversely, an endpoint can return data while the meter miscounts business events. These two issues live at different layers and require different testing strategies.

**Unit measurement tests** focus on in-process instrumentation: whether meters are registered with the right name, type, unit, and tags; whether Counters increment properly; whether Timers record counts and durations accurately; whether Gauges reflect state; and whether filters block out-of-scope meters.

**Integration tests through receiving systems** verify that data flows through application configuration, registry exporters, transport, receivers, and backends. For instance, Prometheus scrapes the endpoint and stores series; OpenTelemetry Collector receives OTLP metrics and forwards them to a backend; the receiving system can query the delivered values.

In the `OBSERVABILITY_INSTRUMENTATION_MICROMETER` module, meters such as Counter, Gauge, Timer, and DistributionSummary instrument Java applications, integrate with Spring Boot, and export metrics to monitoring systems. A sound testing strategy must prove both: instrumentation records properly inside the application, and the pipeline delivering data to consumers works properly.

Do not mock the entire `MeterRegistry` in a single test and claim the exporter has been tested. Nor is it necessary to spin up both Prometheus and a Collector for every simple Counter test. Each layer should verify its own responsibility.

## Map of Testing Layers

| Layer | Components under test | Typical tools | Conclusion supported |
|---|---|---|---|
| Unit test | Meter recording logic and meter semantics | `SimpleMeterRegistry` | Instrumentation code registers and updates meters properly |
| Spring integration test | Auto-configuration, binders, Observation/AOP, and Actuator endpoints | Spring Boot Test, `MockMvc`, `WebTestClient` | Application configures registry and publishes exposition properly |
| Exporter integration test | Payload delivery via HTTP/gRPC or scrape contract | Mock HTTP receiver, test server, real registry | Exporter constructs requests with right protocol, path, and payload |
| End-to-end test | Receiver, Collector, backend, and data querying | Prometheus/Collector/backend in containers or test environment | Receiving system actually stores and queries the metric |

Layers can share fixtures, yet they do not replace each other. Fast, stable unit tests should run frequently; integration tests verify framework configuration; end-to-end tests are fewer in number but essential to confirm the real pipeline before releases or major configuration changes.

## Unit Testing with SimpleMeterRegistry

### Testing Counters

`SimpleMeterRegistry` stores meters in memory and sends nothing externally. It fits testing instrumentation code without networking or backends.

Example component:

~~~java
public final class OrderMetrics {

    private final Counter completed;
    private final Counter failed;

    public OrderMetrics(MeterRegistry registry) {
        this.completed = Counter.builder("orders.completed")
            .description("Committed orders")
            .baseUnit("orders")
            .register(registry);

        this.failed = Counter.builder("orders.failed")
            .description("Failed order attempts")
            .baseUnit("attempts")
            .register(registry);
    }

    public void recordCompleted() {
        completed.increment();
    }

    public void recordFailure() {
        failed.increment();
    }
}
~~~

Unit test verifying recorded counts:

~~~java
@Test
void recordsOrderOutcomes() {
    SimpleMeterRegistry registry = new SimpleMeterRegistry();
    OrderMetrics metrics = new OrderMetrics(registry);

    metrics.recordCompleted();
    metrics.recordCompleted();
    metrics.recordFailure();

    assertThat(registry.get("orders.completed").counter().count())
        .isEqualTo(2.0);

    assertThat(registry.get("orders.failed").counter().count())
        .isEqualTo(1.0);
}
~~~

This test confirms the component records the right counts into the registry. It does not confirm what metric name the Counter is exported under in Prometheus or what the OTLP payload looks like.

Create a separate registry for each test and close it after use if the implementation manages resources requiring cleanup. Do not share a global registry across independent tests because old counts and meters can pollute results.

### Testing Timers with Deterministic Data

Do not time a very short block of code in real time and assert the result must equal an exact number. The scheduler, JIT, GC, and clock resolution cause actual durations to fluctuate.

To verify recording and unit conversion, record deterministic durations directly:

~~~java
@Test
void recordsTimerCountAndTotalTime() {
    SimpleMeterRegistry registry = new SimpleMeterRegistry();
    Timer timer = Timer.builder("orders.processing")
        .register(registry);

    timer.record(50, TimeUnit.MILLISECONDS);
    timer.record(150, TimeUnit.MILLISECONDS);

    assertThat(timer.count()).isEqualTo(2);
    assertThat(timer.totalTime(TimeUnit.MILLISECONDS))
        .isCloseTo(200.0, within(0.001));
}
~~~

This test verifies the Timer's count and total time. Another test can invoke the business method via `Timer.record(Runnable)` to verify the code block ran and the Timer updated, checking only count and that duration is greater than 0 or within a reasonable range.

If completely deterministic timing tests are needed, use a mock clock or time-control utilities supported by the Micrometer version in use. Avoid relying on long sleeps to generate durations.

### Testing DistributionSummary

`DistributionSummary` fits values such as payload size, batch size, or record count in a batch:

~~~java
@Test
void recordsDistributionValues() {
    SimpleMeterRegistry registry = new SimpleMeterRegistry();
    DistributionSummary summary =
        DistributionSummary.builder("request.payload.size")
            .baseUnit("bytes")
            .register(registry);

    summary.record(100);
    summary.record(200);
    summary.record(500);

    assertThat(summary.count()).isEqualTo(3);
    assertThat(summary.totalAmount()).isEqualTo(800.0);
    assertThat(summary.max()).isEqualTo(500.0);
}
~~~

This test verifies recorded values in a simple registry. It does not inspect histogram buckets or percentiles produced by an exporter. Those must be checked in a registry configured for distributions or at the exposition/exporter layer.

### Testing Gauges and Data Source Lifecycles

Gauges typically hold a weak reference to the observed object. Tests must keep a strong reference to the source throughout verification:

~~~java
@Test
void gaugeReflectsCurrentQueueDepth() {
    SimpleMeterRegistry registry = new SimpleMeterRegistry();
    AtomicInteger queueDepth = new AtomicInteger(4);

    Gauge.builder(
            "jobs.queue.depth",
            queueDepth,
            AtomicInteger::get
        )
        .register(registry);

    Gauge gauge = registry.get("jobs.queue.depth").gauge();
    assertThat(gauge.value()).isEqualTo(4.0);

    queueDepth.set(9);

    assertThat(gauge.value()).isEqualTo(9.0);
}
~~~

This test confirms the Gauge reads current state from the source object. If the source object is garbage collected, the test may fail or the Gauge will cease providing useful values. In the application, the component owning the Gauge must keep the source alive long enough.

### Checking Tags and Cardinality

Tests must verify that tags carry categorical meaning and have a finite set of values. Do not create tags from request IDs, user IDs, or order IDs merely to make test lookups convenient.

You can check the meter count after repeated updates to the same identity:

~~~java
@Test
void repeatedUpdatesReuseTheSameMeter() {
    SimpleMeterRegistry registry = new SimpleMeterRegistry();
    Counter counter = Counter.builder("orders.completed")
        .tag("outcome", "success")
        .register(registry);

    for (int i = 0; i < 1_000; i++) {
        counter.increment();
    }

    assertThat(registry.getMeters()).hasSize(1);
    assertThat(counter.count()).isEqualTo(1_000.0);
}
~~~

Another test can create meters across valid tag values and assert the meter count fits within the expected budget. If a test deliberately puts unique IDs into tags to demonstrate cardinality growth, do so strictly inside an isolated registry and never carry that convention into production.

### Testing MeterFilter

`MeterFilter` can be tested with a simple registry:

~~~java
@Test
void deniesMetersOutsideTheAllowedGroup() {
    SimpleMeterRegistry registry = new SimpleMeterRegistry();

    registry.config()
        .meterFilter(MeterFilter.denyNameStartsWith("debug."));

    registry.counter("debug.internal.events").increment();
    registry.counter("orders.completed").increment();

    assertThat(registry.find("debug.internal.events").counter())
        .isNull();

    assertThat(registry.find("orders.completed").counter())
        .isNotNull();
}
~~~

This test verifies that the filter applies to the registry. If the filter policy is configured by Spring Boot via properties, add a Spring integration test to confirm properties bind properly and the filter is registered.

## Unit Testing Service Instrumentation

A service can accept `MeterRegistry` via constructor and invoke Counters/Timers at the right business points. Tests can use a real `SimpleMeterRegistry` to assert both business outcomes and meters.

For example:

~~~java
class CheckoutServiceTest {

    private final SimpleMeterRegistry registry =
        new SimpleMeterRegistry();

    private final OrderMetrics metrics = new OrderMetrics(registry);

    @Test
    void incrementsCompletedOnlyAfterSuccessfulCommit() {
        CheckoutService service = new CheckoutService(
            command -> new Order("order-1"),
            metrics
        );

        service.checkout(new CheckoutCommand());

        assertThat(registry.get("orders.completed").counter().count())
            .isEqualTo(1.0);
    }
}
~~~

This example demonstrates testing metric recording tied to business outcomes. In real tests, database or repository dependencies should be replaced by fakes or in-memory fixtures when testing service logic alone. If transaction commit behavior must be verified, write an integration test with the appropriate transaction manager and database.

Do not use metrics as the source of truth for business data. Counters reside in memory and lack database transaction durability. Business tests must still assert authoritative results from the service or repository.

## Spring Boot Integration Tests

### Testing Auto-Configuration and Binders

Spring Boot can automatically register meters for the JVM, HTTP server, DataSource, caches, executors, and other supported components. Integration tests must boot a real `ApplicationContext` to verify dependencies, bean conditions, and properties.

For example:

~~~java
@SpringBootTest
class BuiltInMetricsIntegrationTest {

    @Autowired
    MeterRegistry registry;

    @Test
    void registersExpectedJvmMeter() {
        assertThat(registry.find("jvm.memory.used").gauge())
            .isNotNull();
    }
}
~~~

Meter names and types must be verified against the Spring Boot/Micrometer version and test setup. Do not assume all applications share identical binders or meters; classpath and bean conditions determine the actual set.

If a test needs to verify DataSource or cache metrics, create the corresponding bean in the context and confirm the binder bound it. Do not check only whether the dependency class is on the classpath.

### Testing Enable/Disable Configuration

You can create a context with specific properties:

~~~java
@SpringBootTest(properties = {
    "management.metrics.enable.jvm.memory.used=false"
})
class DisabledMetricIntegrationTest {

    @Autowired
    MeterRegistry registry;

    @Test
    void disabledMeterIsNotRegistered() {
        assertThat(registry.find("jvm.memory.used").gauge())
            .isNull();
    }
}
~~~

Illustrative example; property names, meter names, and meter types must match the application version. Also verify that filters or other registries do not alter the outcome.

### Testing Observation and AOP

If instrumentation uses `Observation`, tests must inject `ObservationRegistry` from the Spring context and verify the metrics handler is configured. Recording an Observation in an empty registry does not automatically create a Timer.

If using `@Timed` or `@Counted`, tests must invoke the Spring bean through its proxy. Do not instantiate the service with `new` when verifying AOP. Inspect aspect beans, proxy type, self-invocation, and post-call meters.

These tests verify integration inside the application. They do not prove the exporter delivered data to an external receiver.

## Testing Application Exposition

### `PrometheusMeterRegistry.scrape()`

With a Prometheus registry, you can inspect the generated exposition:

~~~java
@Test
void exposesPrometheusSamples() {
    PrometheusMeterRegistry registry =
        new PrometheusMeterRegistry(PrometheusConfig.DEFAULT);

    registry.counter(
        "orders.completed",
        "outcome",
        "success"
    ).increment(3);

    String exposition = registry.scrape();

    assertThat(exposition)
        .contains("orders_completed_total")
        .contains("outcome=\"success\"");
}
~~~

Exact metric names depend on the naming convention and registry version. Inspect meaningful samples and labels rather than depending on the entire exposition string when formatting can vary.

`scrape()` confirms `PrometheusMeterRegistry` can produce exposition text. It does not start a Prometheus server, scrape the application endpoint, or store series in Prometheus TSDB.

### Testing Actuator Endpoints

With Spring Boot, the Prometheus endpoint is typically exposed via web exposure configuration and the matching registry dependency:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: health,metrics,prometheus
~~~

An integration test can call the endpoint with `MockMvc` or `WebTestClient`:

~~~java
@SpringBootTest
@AutoConfigureMockMvc
class PrometheusEndpointTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void returnsPrometheusExposition() throws Exception {
        mockMvc.perform(get("/actuator/prometheus"))
            .andExpect(status().isOk())
            .andExpect(content().string(
                containsString("orders_completed")
            ));
    }
}
~~~

Before calling the endpoint, the test must trigger a business event or register a meter with a known value. If the endpoint is unexposed or the Prometheus registry dependency is absent, the test should reflect the actual application configuration.

`MockMvc` tests the endpoint inside the application. It does not prove an external Prometheus server scraped this endpoint successfully.

## Testing Exporters with a Mock Receiver

### When to Use a Mock HTTP Receiver

For push registries such as OTLP/HTTP, a mock HTTP server can confirm the exporter sends requests to the right endpoint using the right method, content type, and payload. This is useful for verifying URL settings, headers, test TLS, or HTTP errors without a full backend.

Items to verify:

- Requests are sent to the right path, typically `/v1/metrics` for OTLP metrics.
- Transport matches configuration: OTLP/HTTP vs. OTLP/gRPC.
- Content type and encoding match the exporter.
- Resource attributes such as `service.name` appear in the payload.
- Metric names, units, attributes, and data points are right.
- Histograms or temporality match configuration.
- Exporter handles error responses and timeouts according to its policy.

With a mock HTTP receiver, merely verifying a request arrived does not prove the payload is accepted by a Collector or backend. If you need to verify payload structure, decode OTLP protobuf or use a receiver capable of parsing and validating metric data.

### Note the Export Interval

`OtlpMeterRegistry` typically exports on a step/interval schedule. Tests must configure an appropriate interval and await requests arriving at the receiver with bounded waiting. Do not assume incrementing immediately sends a synchronous HTTP request.

Avoid using a short fixed `Thread.sleep` and concluding the exporter failed. Use Awaitility or bounded-timeout polling to await an observable condition while keeping test duration bounded.

Do not close the registry before the expected export cycle has occurred, unless the test specifically targets shutdown behavior. Verify how your registry version flushes or stops its scheduler upon `close`.

## End-to-End Tests Through Receiving Systems

### Prometheus Pull Pipeline

With Prometheus, the application exposes a metrics endpoint and Prometheus actively scrapes it. End-to-end tests should run both the application and Prometheus in a test environment:

1. Start the application with the Prometheus registry and exposed endpoint.
2. Start Prometheus with a scrape target pointing to the application endpoint.
3. Send a deterministic workload to the application.
4. Wait for at least one successful scrape after the workload finishes.
5. Query the Prometheus HTTP API for expected metrics and labels.
6. Verify values match the workload and meter semantics.

You can use Testcontainers or a dedicated test container setup. When querying, distinguish cumulative counter metrics from windowed `rate`/`increase` functions. A missed scrape or downed target is not a code instrumentation bug; it is a scrape pipeline issue.

### OTLP Push Through OpenTelemetry Collector

With OTLP, the application sends metrics to the Collector. An end-to-end test can:

1. Start the Collector with an OTLP receiver matching the protocol and port.
2. Configure the metrics pipeline and an exporter to a queryable test backend.
3. Start the application with the Micrometer OTLP registry pointing to the Collector.
4. Drive a workload with deterministic counts and outcomes.
5. Wait for the registry to export and the Collector to process data.
6. Query the backend to verify metrics, resource attributes, tags, and values.
7. Inspect export or receiver errors if data fails to appear.

Example minimal OTLP/HTTP receiver configuration in Collector:

~~~yaml
receivers:
  otlp:
    protocols:
      http:
        endpoint: 0.0.0.0:4318

processors:
  batch:

exporters:
  debug:
    verbosity: detailed

service:
  pipelines:
    metrics:
      receivers: [otlp]
      processors: [batch]
      exporters: [debug]
~~~

The debug exporter is suitable for smoke tests or viewing payloads in logs. For automated assertions, forward to a queryable test exporter/backend or use a dedicated test receiver. Simply seeing debug logs does not prove metrics were persisted in a production-like backend.

If using OTLP/gRPC, the Collector must open the gRPC protocol and the exporter must use the same transport. Do not point an HTTP exporter at a gRPC port or confuse the traces endpoint with the metrics endpoint.

### The Receiving Backend Is the Final Standard of the Pipeline

An integration test may confirm HTTP requests were sent, yet the backend can still reject data due to schema, resource, label, or temporality issues. For critical changes to exporters, Collectors, or backends, run at least one end-to-end test that can query received data.

If the backend lacks a convenient query API, use a test receiver capable of parsing payloads and asserting metric data. The goal is confirming data reaches the receiving boundary and is interpreted properly, not merely confirming a socket opened.

## Checking Histograms, Units, and Resource Attributes

An exporter or backend test must verify more than metric names:

- **Metric name:** is the name after `NamingConvention` right?
- **Unit:** does Timer export durations in the unit expected by the backend?
- **Attributes/tags:** are keys and values accurate without containing unique IDs?
- **Resource:** are `service.name`, `service.instance.id`, and `environment` accurate?
- **Histogram:** do bucket boundaries, count, and sum match?
- **Temporality:** does cumulative or delta match what the backend expects?
- **Timestamp:** do timestamps fall within the test run window?
- **Exemplars:** if enabled, are trace links exported properly without creating metric tags?

Do not compare raw exposition across different registries as though they share the same naming convention. Prometheus may normalize names and units; OTLP uses its own metric data structure. Compare based on meter semantics and post-ingestion backend data.

## Testing Pipeline Failures and Resilience

An observability system must also be tested when receivers or backends experience failures. Scenarios to include:

- Receiver not running or DNS unresolvable.
- HTTP 4xx/5xx or gRPC error status.
- Invalid TLS certificates or authentication.
- Network timeouts or connection resets.
- Collector overloaded or queue full.
- Backend temporarily rejecting data.
- Application shutting down while data is waiting to export.

The goal is confirming telemetry failures follow the application's chosen policy and do not break business operations. With asynchronous exporters, errors may be logged or retried without propagating to request threads; exact behavior depends on the registry/exporter.

Do not claim that every exporter always retries or always fails open. Check the implementation, retry/queue/timeout configuration, and inspect logs/health in the version in use. If business requirements demand independence from the metrics backend, tests must prove requests still complete when the metrics receiver is down.

Also test shutdown: whether final data exports per the registry's lifecycle, whether shutdown timeouts are appropriate, and whether the application cleanly stops schedulers/exporters.

## Avoiding Flaky or Hard-to-Maintain Tests

| Practice | Problem | Alternative |
|---|---|---|
| Mocking the entire `MeterRegistry` | Fails to test registry semantics, filters, or meters | Use `SimpleMeterRegistry` for unit tests |
| Using `SimpleMeterRegistry` to claim OTLP works | Registry sends nothing over network | Test exporter with a receiver |
| Checking only Prometheus `scrape()` | No Prometheus server scraping and storing data | Run Prometheus and query API |
| Asserting entire exposition string | Fragile when formatting/naming changes | Parse samples or assert required names/labels |
| Fixed sleep for OTLP step | Test flakes with machine speed and scheduler | Await condition with timeout |
| Shared global registry across tests | Meters/counts leak across tests | Separate registry per test |
| Comparing Timer to absolute test wall time | Scheduler and GC make results fluctuate | Record deterministic durations or use tolerance |
| Putting run ID into metric tags | Cardinality grows on every run | Use DB fixtures, logs, or test context |
| Testing only that HTTP request was sent | Backend may reject payload | Test Collector/queryable backend |
| Never testing receiver down | Unknown impact on business logic | Test timeouts, receiver errors, and shutdown |

## Workflow for Selecting Testing Layers

For each instrumentation change, follow this workflow:

1. **Define the meter contract:** name, type, unit, tags, and measured events.
2. **Unit tests:** use `SimpleMeterRegistry` to verify counts, durations, values, and filters.
3. **Service tests:** verify meters record on the right business branches, including success/failure.
4. **Spring integration tests:** verify binders, Observation/AOP, properties, and registry auto-configuration.
5. **Endpoint tests:** test the application's Actuator or Prometheus exposition.
6. **Exporter tests:** confirm protocol, path, headers, resource, and payload reaching a mock receiver.
7. **End-to-end tests:** run Prometheus or Collector/backend and query received metrics.
8. **Failure tests:** stop the receiver or induce timeouts to verify behavior when the pipeline fails.
9. **Cleanup:** close test registries, containers, and servers to avoid thread or port leaks.
10. **Report:** record dependency versions, registry config, workload, export wait times, and reconciliation results.

There is no need to run the full backend stack for every simple Counter edit. However, changes to exporters, endpoints, resource attributes, temporality, or Collector settings require integration testing at the appropriate layer.

## Checklist for Separating Unit Tests and Integration Tests

Before completing metrics testing, confirm:

1. Do unit tests use a real in-memory registry rather than mocking the entire API?
2. Are Counter, Timer, Gauge, and DistributionSummary tested per their own semantics?
3. Do Timer tests use deterministic durations or reasonable tolerances?
4. Do Gauge tests maintain strong references to data sources?
5. Are tags and cardinality tested using bounded value sets?
6. Are `MeterFilter` and binders tested on the right registry/context?
7. Do Spring integration tests boot a real `ApplicationContext`?
8. Do Observation/AOP tests invoke beans via context/proxies when needed?
9. Do endpoint tests distinguish application exposition from real server scraping?
10. Do exporter tests verify protocol, path, payload, and resource attributes?
11. Do end-to-end tests query metrics in the receiving system?
12. Do tests await step/export/scrape using bounded-timeout conditions?
13. Are histograms, units, temporality, and label semantics verified?
14. Are receiver failures and their impact on business operations tested?
15. Are test registries, servers, and containers cleaned up?

## Conclusion

Unit tests and integration tests answer two different questions. Unit tests with `SimpleMeterRegistry` confirm instrumentation registers and records meters properly inside the application. Integration tests through Spring Boot, endpoints, exporters, receivers, and backends confirm data is transported and interpreted accurately in the receiving system.

Use the in-memory registry to quickly verify Counters, Timers, Gauges, DistributionSummaries, tags, and filters; use the Spring context to verify binders, Observation/AOP, and Actuator; use a mock receiver to verify the exporter contract; and use Prometheus or OpenTelemetry Collector with a queryable backend for end-to-end tests. Wait for exports/scrapes using bounded-timeout conditions, test receiver errors, and clean up test resources. Separating layers properly keeps tests fast and stable while still proving the entire telemetry path when needed.
