# Test Profile with In-Memory Registry and Exporter

## 1. Goal of the Observability Test Profile

**Spring Modulith Documentation & Observability** helps identify **application module** boundaries from source code and track inter-module interactions while a Spring Boot application runs. During testing, you need to know whether a business flow produces the right **metrics**, **observations**, and **traces/spans**, and whether it propagates context across the expected boundaries. Checking only that business logic returns the right result misses issues such as unrecorded metrics, lost trace context across thread switches, or accidentally sending telemetry from a test machine to a live system.

The lesson **Test Profile with In-Memory Registry and Exporter**, in the **Environment Configuration** chapter, guides you through building a test environment where:

- A **Spring profile** named **test** selects observability settings dedicated to tests.
- **SimpleMeterRegistry** keeps metrics in memory so counters/timers and tags can be asserted directly.
- **InMemorySpanExporter** receives spans inside the test process instead of exporting traces to an external collector.
- **ObservationRegistry** continues working with Micrometer handlers and the tracing bridge so tests capture real spans.
- Module, event, and context propagation tests produce observable telemetry without relying on a running Prometheus, Grafana, Jaeger, or OpenTelemetry Collector instance.

**Target outcome:** run an integration test with **@ActiveProfiles("test")**, invoke cross-module business logic, read metrics from the in-memory registry and spans from the in-memory exporter; demonstrate that tests are repeatable, emit no network telemetry, and distinguish instrumentation failures from business logic failures.

The examples below illustrate **Java 17+, Spring Boot 3.x, Spring Modulith, and Micrometer Tracing with the OpenTelemetry bridge**. Export configuration properties and auto-configuration details can vary across Spring Boot releases; always align Spring Modulith, Micrometer, and OpenTelemetry versions with your project's BOM.

## 2. Distinguishing Registry, Observation, Exporter, and Event Publication

When referring to a "registry" in an observability setup, be clear about which component is being tested.

| Component | Responsibility | How It Is Tested Here |
| --- | --- | --- |
| **MeterRegistry** (Micrometer Metrics) | Stores or forwards counters, timers, gauges, and measurements. | Use **SimpleMeterRegistry**, read meters directly, with no metrics backend required. |
| **ObservationRegistry** (Micrometer Observation) | Coordinates observation lifecycles and handlers, which can turn into metrics and traces. | Keep the Boot-configured registry and ensure appropriate tracing/metrics handlers are registered. |
| **Tracer** (Micrometer Tracing) | Creates spans, manages the current span, and links trace context. | Use Micrometer's OpenTelemetry bridge and an SDK running inside the test. |
| **SpanExporter** (OpenTelemetry SDK) | Receives finished spans to export to a destination. | Use **InMemorySpanExporter** to retain spans in memory. |
| **Event Publication Registry** (Spring Modulith) | Records publish/processing state of application module events for reliability. | Test separately according to the event storage configuration; **not synonymous** with MeterRegistry. |

In-memory registries and exporters **do not stub the whole application**. Business logic, the Spring application context, module boundaries, and the Micrometer API all still execute; only the telemetry sink is replaced with local memory.

~~~mermaid
flowchart LR
    T["JUnit with test profile"] --> S["OrderService"]
    S --> O["ObservationRegistry"]
    S --> M["MeterRegistry"]
    S --> E["ApplicationEventPublisher"]
    E --> L["Listener of another module"]
    O --> B["Observation handlers / tracing bridge"]
    B --> P["SDK TracerProvider"]
    P --> X["InMemorySpanExporter"]
    M --> R["SimpleMeterRegistry"]
    X --> A["Assertions on spans"]
    R --> C["Assertions on counters/timers"]
~~~

The diagram above depicts the case where a **tracing handler is registered**. Merely instantiating **InMemorySpanExporter** without wiring it into **SdkTracerProvider** and the tracing bridge yields an empty span list even when the business logic succeeds.

## 3. Sample Scenario: An Application with Two Application Modules

Suppose a Spring Boot application has root package **com.example.shop**, two logical modules, and one business call:

~~~text
com.example.shop
├── ShopApplication.java
├── orders/
│   ├── OrderService.java
│   └── OrderPlaced.java
└── fulfillment/
    └── FulfillmentListener.java
~~~

**orders** accepts an order command, increments a counter, and publishes the **OrderPlaced** event. **fulfillment** listens for that event. In Spring Modulith, placing classes into module packages and exposing event types through a module's API lets the tooling detect dependency relationships. Here, the **OrderPlaced** record is declared `public` in the root package of **orders**, making it part of the API usable by other modules under default conventions.

~~~java
package com.example.shop.orders;

public record OrderPlaced(String orderId) {}
~~~

The business code creates an observation named **orders.place** and a counter **orders.placed**. Both names are defined by this exercise for stable assertions; **they are not default metric/span names guaranteed by Spring Modulith**.

~~~java
package com.example.shop.orders;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
public class OrderService {
    private final MeterRegistry meters;
    private final ObservationRegistry observations;
    private final ApplicationEventPublisher events;

    public OrderService(
            MeterRegistry meters,
            ObservationRegistry observations,
            ApplicationEventPublisher events) {
        this.meters = meters;
        this.observations = observations;
        this.events = events;
    }

    public void place(String orderId) {
        Observation.createNotStarted("orders.place", observations)
                .lowCardinalityKeyValue("module", "orders")
                .observe(() -> {
                    // In a real app: check inventory, save the order, and manage transactions.
                    events.publishEvent(new OrderPlaced(orderId));

                    Counter.builder("orders.placed")
                            .tag("result", "success")
                            .register(meters)
                            .increment();
                });
    }
}
~~~

A simple synchronous listener to observe the interaction path between the two modules:

~~~java
package com.example.shop.fulfillment;

import com.example.shop.orders.OrderPlaced;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
class FulfillmentListener {

    @EventListener
    void on(OrderPlaced event) {
        // Example: record fulfillment request for event.orderId().
    }
}
~~~

**Why use a synchronous @EventListener in the baseline example?** This metric/span test focuses on a repeatable execution path that finishes before **place()** returns. When switching to Spring Modulith's **@ApplicationModuleListener**, you must add transactions and appropriate event publication configuration; the listener typically runs asynchronously after commit. In that case, you must await completion with a bounded timeout and verify event state separately rather than assuming listener spans finish immediately.

## 4. Selecting Consistent Dependencies and Versions

The sample application needs Spring Boot, Spring Modulith observability, Actuator, the Micrometer Tracing bridge, and the SDK. In Maven, add the following dependencies under **dependencies** in a project whose versions are managed by a compatible Spring Boot BOM and Spring Modulith BOM:

~~~xml
<!-- Runtime: module design, instrumentation, and Actuator -->
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-starter-core</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-starter-observability</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>
<dependency>
    <groupId>io.micrometer</groupId>
    <artifactId>micrometer-tracing-bridge-otel</artifactId>
</dependency>

<!-- Test: verify context, modules, and in-memory spans -->
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-test</artifactId>
    <scope>test</scope>
</dependency>
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-starter-test</artifactId>
    <scope>test</scope>
</dependency>
<dependency>
    <groupId>io.opentelemetry</groupId>
    <artifactId>opentelemetry-sdk-testing</artifactId>
    <scope>test</scope>
</dependency>
~~~

If test code needs to reference **SdkTracerProvider** directly, ensure **opentelemetry-sdk** is on the test classpath (it may be pulled in transitively; declare it explicitly with **test** scope if absent). **SimpleMeterRegistry** lives in **micrometer-core**, which is normally brought in by Actuator/Micrometer. Do not arbitrarily pin an OpenTelemetry SDK version outside the BOM just to make the example compile.

In production, the system may additionally use **micrometer-registry-prometheus**, **micrometer-registry-otlp**, an OTLP trace exporter, or a Zipkin exporter. Network exporters are unnecessary for tests and must be disabled or replaced under the test profile. **spring-modulith-starter-observability** adds observability for module interactions, but it does not turn a unit test into a complete tracing pipeline without a registry, bridge, and handlers.

## 5. Separating Test Configuration from Real Environments

Create **src/test/resources/application-test.yml** (on the test classpath):

~~~yaml
spring:
  application:
    name: modulith-shop-test

management:
  tracing:
    sampling:
      probability: 1.0
  otlp:
    metrics:
      export:
        enabled: false
  endpoints:
    web:
      exposure:
        include: health,info
~~~

Purpose of these settings:

1. **@ActiveProfiles("test")** activates the settings in **application-test.yml** during the test; a profile does not activate automatically just because the file exists.
2. 100% sampling ensures the test can inspect created spans. This is a **test-only setting**, not a production sampling recommendation.
3. Disables OTLP metric export under Spring Boot 3.x configuration if the Micrometer OTLP registry is on the runtime classpath. If the project includes Prometheus, Zipkin, or another trace exporter, disable or replace the corresponding exporter according to your Boot version.
4. Limits which Actuator endpoints are exposed over HTTP in tests. Tests read **MeterRegistry** and **InMemorySpanExporter** directly, so there is no need to expose **/actuator/metrics** externally.

Do not mistake **management.tracing.enabled=false** as a way to prepare a span test: that setting can remove tracing handlers, leaving the in-memory exporter empty. Keep tracing enabled and replace the export path with an in-memory implementation.

**Version note on properties:** Spring Boot changes exporter property names across versions. If your project uses a property other than **management.otlp.metrics.export.enabled**, consult configuration metadata for your exact version and verify no network exporter remains active. A test profile alone is not proof that no outbound telemetry requests occur.

## 6. Creating the Test Registry and In-Memory Span Exporter

In **src/test/java/com/example/shop/TelemetryTestConfiguration.java**, define test-only beans. The goal is to use **SimpleMeterRegistry** for metrics and wire **InMemorySpanExporter** into **SdkTracerProvider**. The **OpenTelemetry** bean is then picked up by the tracing bridge when configured compatibly.

~~~java
package com.example.shop;

import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.sdk.OpenTelemetrySdk;
import io.opentelemetry.sdk.testing.exporter.InMemorySpanExporter;
import io.opentelemetry.sdk.trace.SdkTracerProvider;
import io.opentelemetry.sdk.trace.export.SimpleSpanProcessor;
import io.opentelemetry.sdk.trace.samplers.Sampler;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Primary;

@TestConfiguration(proxyBeanMethods = false)
public class TelemetryTestConfiguration {

    @Bean
    @Primary
    SimpleMeterRegistry testMeterRegistry() {
        return new SimpleMeterRegistry();
    }

    @Bean
    InMemorySpanExporter testSpanExporter() {
        return InMemorySpanExporter.create();
    }

    @Bean(destroyMethod = "close")
    SdkTracerProvider testTracerProvider(InMemorySpanExporter exporter) {
        return SdkTracerProvider.builder()
                .setSampler(Sampler.alwaysOn())
                .addSpanProcessor(SimpleSpanProcessor.create(exporter))
                .build();
    }

    @Bean
    @Primary
    OpenTelemetry testOpenTelemetry(SdkTracerProvider provider) {
        return OpenTelemetrySdk.builder()
                .setTracerProvider(provider)
                .build();
    }
}
~~~

**SimpleMeterRegistry** stores measurements for querying via **registry.get(...)** without sending them anywhere. **InMemorySpanExporter** records finished span data, exposing **getFinishedSpanItems()** and **reset()**. **SimpleSpanProcessor** exports spans synchronously as soon as they finish, which suits small tests and avoids batch exporter delays. **SdkTracerProvider** is closed when the ApplicationContext shuts down.

**Important prerequisite:** verify that the tracing bridge actually uses the test **OpenTelemetry** bean and that **ObservationRegistry** has a span-creating handler. This depends on auto-configuration and the classpath of your Boot version. If the project manually configures **Tracer**, **OpenTelemetrySdk**, **SpanProcessor**, or another auto-configuration still instantiates a real exporter, adjust the beans or test configuration so only the intended test path remains. **@Primary** only controls injection precedence; it does not guarantee another exporter has stopped running.

Never place **TelemetryTestConfiguration** in **src/main/java**: a mock/test bean accidentally loaded in production would prevent traces from reaching the real collector.

## 7. Writing an Integration Test to Verify Real Metrics and Spans

Create **src/test/java/com/example/shop/TelemetryProfileTest.java**:

~~~java
package com.example.shop;

import com.example.shop.orders.OrderService;
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import io.opentelemetry.sdk.testing.exporter.InMemorySpanExporter;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.annotation.Import;
import org.springframework.test.context.ActiveProfiles;

import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest
@ActiveProfiles("test")
@Import(TelemetryTestConfiguration.class)
class TelemetryProfileTest {

    @Autowired OrderService orders;
    @Autowired SimpleMeterRegistry metrics;
    @Autowired InMemorySpanExporter spans;

    @Test
    void capturesMetricAndSpanWithoutRemoteCollector() {
        spans.reset();

        Counter existing = metrics.find("orders.placed")
                .tag("result", "success")
                .counter();
        double before = existing == null ? 0.0 : existing.count();

        orders.place("ORD-TEST-001");

        Counter counter = metrics.get("orders.placed")
                .tag("result", "success")
                .counter();
        assertThat(counter.count()).isEqualTo(before + 1.0);

        assertThat(spans.getFinishedSpanItems())
                .anySatisfy(span ->
                        assertThat(span.getName()).isEqualTo("orders.place"));
    }
}
~~~

**Why does the test check both?** The metric assertion proves **OrderService** recorded the order count. The span assertion proves the **Observation** flowed through the tracing handler/bridge to the SDK and the in-memory exporter. If the tracing bridge is removed from the classpath or tracing is accidentally disabled by a property, business logic and counters may still succeed, yet **the span assertion will fail**. That is a valuable signal for catching misconfigurations.

The test uses a **delta** instead of asserting the counter equals an absolute `1`, because the same ApplicationContext may be reused across multiple test methods. Meanwhile, **spans.reset()** clears prior spans before this invocation. If multiple tests run in parallel and share a context/exporter, isolate the context, synchronize access, or attach unique correlation attributes to avoid cross-test interference. Do not run tests in parallel if they call **reset()** on the same exporter.

If a test only creates **orders.place** via manual instrumentation, it verifies the **tracing pipeline**, which is not yet enough to prove Spring Modulith's automatically generated **module-to-module spans**. To test module spans, enable Modulith observability and add assertions for the **orders → fulfillment** interaction span after verifying the exact semantics/naming in your framework version.

## 8. Testing Failures and Signals That Must Not Be Faked

In real business logic, distinguish success and failure using bounded tags:

~~~java
Counter.builder("orders.placed")
        .tag("result", "failure")
        .register(meters)
        .increment();
~~~

Use the snippet above only in genuine failure branches; never increment the failure counter on a successful request. An additional test can pass an invalid **orderId** and assert that the **result=failure** counter increments by one, the exception or response preserves business semantics, and the span records the error if the handler supports exception recording.

Conditions to distinguish:

| Condition | Metric | Span | Interpretation |
| --- | --- | --- | --- |
| Business logic succeeds; registry and bridge work | Present | Present | Sample measurement pipeline works. |
| Tracing bridge not loaded | May be present | Absent | Inspect **Tracer**, **ObservationRegistry** handlers, and classpath. |
| Sampling set to 0 | May be present | Not recorded/exported | Span test has no signal; set test sampling to 1.0. |
| No observation created in tested path | Manual counter may still increment | May be absent | Test did not traverse instrumented code. |
| Async span not finished yet | May be present | Not exported yet | Await completion with a timeout; do not immediately assume span loss. |
| In-memory exporter created but not wired into active provider | Present | Empty list | Check how Spring Boot builds **OpenTelemetry** and span processors. |
| Real exporter also active | Present | May be present | Even if tests pass, telemetry may leak outbound; audit exporter bean sources. |

**Do not mock the entire MeterRegistry or Tracer with Mockito** if the goal is to verify meter registration, counter increments, span creation, and real trace linking. Plain mocks only prove a method was called; testing with an in-memory registry and exporter verifies the actual telemetry emitted by the instrumentation layer.

## 9. Context Propagation Across Module and Thread Boundaries

For a synchronous call on the same thread, the current context is typically accessed by Micrometer via scope/thread-local state. When an event is processed asynchronously, context does not transfer automatically to another thread. Without handling this, you may observe:

~~~text
HTTP request -> orders.place [trace A]
                        |
                        +-- async listener -> fulfillment [independent trace B]
~~~

To verify causal chains, explicitly configure and test **context propagation**, or rely on **eventId/correlationId** when continuous traces cannot be guaranteed. With Spring Framework 6.1+ and the **io.micrometer:context-propagation** dependency, you can create a context-propagating executor:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.TaskExecutor;
import org.springframework.core.task.support.ContextPropagatingTaskDecorator;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
class AsyncObservationConfig {

    @Bean("observedExecutor")
    TaskExecutor observedExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(2);
        executor.setThreadNamePrefix("observed-");
        executor.setTaskDecorator(new ContextPropagatingTaskDecorator());
        executor.initialize();
        return executor;
    }
}
~~~

An executor bean only takes effect for tasks **actually executed on that executor**. With **@Async** or **@ApplicationModuleListener**, inspect which executor the framework selects, transaction commit timing, listener lifecycle, and publication/retry mechanics. Simply adding a new bean will not automatically switch every listener onto that executor.

A propagation test can follow these steps:

1. Open a root observation in **orders** and capture the current trace ID / span ID.
2. Submit a task to the configured executor that creates and finishes an observation for **fulfillment**.
3. Wait for the **Future** to complete or use **Awaitility** with a bounded timeout; check that the in-memory exporter received all expected spans.
4. Verify **traceId** and **parentSpanId** (or span link) relationships match the design. Do not assume every async consumer must be a child span: events delivered through brokers or replay mechanisms may use span links or correlation IDs.
5. Re-run with a non-propagating executor to verify the test can actually catch context loss; restore the configuration before finishing.

**Testing caveat:** a test setup using **SimpleSpanProcessor** does not guarantee the full production pipeline preserves context across HTTP, messaging, transactions, or brokers. Dedicated transport-boundary tests are needed to check propagation headers (such as **traceparent**) when required by the system.

## 10. Observing Modules via Spring Modulith Under the Test Profile

**Spring Modulith** analyzes module structure from source code; runtime observation shows which interactions actually occurred during test scenarios. Both forms of evidence complement each other:

| Verification Type | Tool | What Is Confirmed |
| --- | --- | --- |
| Static module architecture | **ApplicationModules.of(ShopApplication.class).verify()** | Validates boundaries and dependencies detectable by the framework. |
| Events and business behavior | **OrderService** and listener tests | Confirms events are published and handled correctly for a given scenario. |
| Counters/timers | **SimpleMeterRegistry** | Confirms measurements are recorded with expected names and tags. |
| Traces/spans | **InMemorySpanExporter** | Confirms observations create spans with expected names/context and finish in the SDK. |
| Runtime module interactions | Modulith observability + contextual spans/logs | Provides evidence of interaction paths **that actually executed**; span names depend on framework version. |

You can write an independent test to verify source structure:

~~~java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleBoundaryTest {
    @Test
    void respectsDeclaredModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

Spring Modulith's **Documenter** can generate a module graph to help reviewers understand dependencies, but that graph is a **source-code graph**, not a list of runtime spans. A dependency present in source code without a corresponding span in a test may simply mean that branch was not exercised. Conversely, an empty exporter does not mean a module does not exist.

With **@ApplicationModuleTest**, you can narrow the ApplicationContext to a single module plus selected dependencies for faster tests. However, if your goal is **end-to-end** verification of the exporter, bridge, and cross-module events together, a **@SpringBootTest** with explicit test configuration is often easier to reason about. Both test levels can be used for different goals.

## 11. Stability and Isolation of Telemetry Tests

### 11.1. Avoid Network and Wall-Clock Dependencies

When the goal is strictly telemetry verification, do not spin up a mock collector on a random HTTP port if **InMemorySpanExporter** already suffices. Network tests should be reserved for dedicated tests of the OTLP protocol, retries, TLS, or collection infrastructure. An in-memory exporter minimizes flakiness from timeouts, port collisions, DNS, proxies, and batch flushing.

When you need to test **OTLP delivery over HTTP**, an actual mock endpoint (such as a stub server) is the right tool; **InMemorySpanExporter** does not validate HTTP/protobuf payloads or collector compatibility/authentication.

### 11.2. Keep Tests Isolated

- Use **@ActiveProfiles("test")** and **@Import(TelemetryTestConfiguration.class)** on tests. Never enable the **test** profile via production environment variables.
- Reset the exporter before measuring, or use separate contexts if multiple tests share a tracer.
- When measuring counters/timers, assert **deltas** or use a fresh registry instead of assuming test execution order.
- Avoid fixed sleeps for async listeners; wait on a clear completion condition with a bounded timeout.
- Avoid putting **orderId**, email, userId, traceId, or arbitrary values into metric tags, which causes high cardinality. Those identifiers belong in protected logs/traces with masking applied as needed.
- Close **SdkTracerProvider**, registries, and executors on context shutdown to prevent lingering background threads or leaked resources.

### 11.3. Auditing the Effective Configuration

If a test unexpectedly sends telemetry to a real endpoint, check in order:

1. Do startup logs show **test** as the active profile?
2. Was **TelemetryTestConfiguration** imported, and are the in-memory beans actually present in the context?
3. Is another OTLP/Zipkin exporter on the classpath auto-configuring itself?
4. Which beans are being injected for **OpenTelemetry**, **Tracer**, **ObservationRegistry**, and **MeterRegistry**?
5. Do the tracing sampler, auto-configuration conditions, and exporter properties match the **running Boot version**?

Do not rely solely on a passing test to claim no telemetry leaves over the network. You can verify further by inspecting registered exporter beans or running tests in a CI environment that blocks outbound network traffic.

## 12. Common Errors and How to Fix Them

| Symptom | Likely Cause | How to Verify |
| --- | --- | --- |
| **NoSuchBeanDefinitionException: MeterRegistry** | Missing Micrometer/Actuator or test configuration not imported. | Check dependencies, the **SimpleMeterRegistry** bean, and the active profile. |
| Counter always 0 | Execution did not reach the increment; test queries the wrong name/tag or a different registry. | Verify **orders.placed**, **result=success**, and the registry injected into the service. |
| **getFinishedSpanItems()** is empty | Missing tracing bridge or handler, sampling set to 0, exporter not attached to provider, or span not ended. | Check **Tracer**, **ObservationRegistry**, **SdkTracerProvider**, and completion order. |
| Spans present but wrong trace ID | Thread switch without context propagation; multiple root traces; retry/replay. | Inspect executor, propagation, span links, and correlation IDs. |
| Slow test with connection timeouts | Network exporter still configured; listener unfinished; backend unreachable. | Check exporter auto-configuration, outbound network activity, and listener state. |
| One test class affects another | Shared context holds a registry/exporter retaining results from previous tests. | Reset in a controlled way, use deltas, and isolate parallel test runs. |
| **@ApplicationModuleListener** not invoked as expected | Missing transaction commit, missing event infrastructure, unregistered handler, or async work still pending. | Check transaction boundaries, event publication, and log/event IDs. |
| Actuator shows values, assertions read wrong data | Multiple MeterRegistry/CompositeMeterRegistry instances or mismatched tags. | Identify the registry used by the service and the exact meter identity. |
| Compilation error on test exporter | OpenTelemetry version mismatch or missing **opentelemetry-sdk-testing**. | Inspect dependency tree and BOM; import **InMemorySpanExporter** from the right package. |

Never "fix" an empty-span test by deleting the assertion. If the learning objective is verifying tracing, that failure signals a link in the pipeline is unconfigured or unexecuted.

## 13. Practice Workflow and Completion Criteria

Follow this sequence:

1. **Set the baseline:** create two modules **orders** and **fulfillment**; configure **OrderService** to emit observation **orders.place**, counter **orders.placed**, and event **OrderPlaced**.
2. **Wire observability:** add Actuator, Spring Modulith observability, the Micrometer Tracing bridge, and version-compatible test dependencies.
3. **Isolate the environment:** place settings in **src/test/resources/application-test.yml**, activate via **@ActiveProfiles("test")**, and ensure network exporters are inactive during tests.
4. **Register in-memory fakes:** create **SimpleMeterRegistry** and **InMemorySpanExporter**, attach the exporter to the SDK tracer provider, and confirm the bridge picks up that SDK.
5. **Run the test:** invoke **orders.place("ORD-TEST-001")**, then assert the counter increments by one and the exporter contains span **orders.place**.
6. **Test intentional failure:** temporarily disconnect the tracing bridge in an isolated test setup to verify the span test fails; restore it and verify PASS.
7. **Extend:** replace the synchronous listener with an async one using proper transactions; verify context propagation via trace/span IDs and track event publication to completion.
8. **Verify module boundaries:** run **ApplicationModules.verify()** and, if helpful, Documenter to compare source relationships against the interaction paths measured in tests.

### Sample Evidence Table

| Item | Sample Evidence | Expected |
| --- | --- | --- |
| Active profile | **test** | True |
| Metric | **orders.placed{result="success"}** | Increments by 1 per successful call |
| Observation | **orders.place** | Starts and ends within the sample call |
| Trace exporter | **InMemorySpanExporter** | Contains finished spans without an external collector |
| Module interaction | **orders → fulfillment** | Evidenced once the listener actually executes |
| Source boundary | **ApplicationModules.verify()** | Zero violations against declared rules |
| Network telemetry | No network exporter registered in tests | Zero outbound export to a real collector |

The rows above represent **lab expectations**, not outputs from a pre-run application. When submitting, fill in actual assertion/test outputs and note if any span was omitted due to missing instrumentation or sampling.

### Self-Check Questions

1. Why can **SimpleMeterRegistry** verify counter increments yet not capture spans on its own?
2. Why might creating an **InMemorySpanExporter** bean still yield zero spans?
3. What is the difference between **ObservationRegistry**, **MeterRegistry**, and Spring Modulith's **Event Publication Registry**?
4. Why can **management.tracing.enabled=false** cause tracing tests to fail?
5. Why must both **@ActiveProfiles("test")** and **@TestConfiguration** be explicitly configured?
6. When using **@ApplicationModuleListener**, why must you consider transaction commits, async completion, and propagation?
7. What does testing with an in-memory exporter prove, and what testing is still missing before concluding that production OTLP works?

**Deliverables to submit:** an isolated **test** profile, in-memory registry and exporter configuration, test assertions showing real metrics/spans captured in memory, evidence of module boundary verification, and notes on async handling/context propagation. This way, Spring Modulith Documentation & Observability can be verified repeatably in test environments while preserving the meaning of the module graph, Actuator, event metrics, and tracing in a Spring Boot application.
