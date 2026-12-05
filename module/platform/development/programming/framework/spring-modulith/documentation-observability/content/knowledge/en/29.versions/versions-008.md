# Checking Micrometer or Tracer Bridge Changes

## 1. Objective and Problem Statement

In a Spring Boot application using **Spring Modulith**, source code defines **application modules** and dependency boundaries, while **Micrometer**, **Actuator**, and the tracing system supply runtime evidence of interactions between modules. After upgrading Spring Boot, Spring Modulith, or Micrometer, or switching the **tracer bridge** from Brave to OpenTelemetry (or vice versa), business operations may still succeed while metrics vanish, spans rename, asynchronous listeners lose trace IDs, or dashboards stop linking operations together.

The lesson **Checking Micrometer or Tracer Bridge Changes** in the **Versions** chapter of **Spring Modulith Documentation & Observability** helps pinpoint whether a failure lies in dependencies, instrumentation, propagation, or telemetry export. The focus is **reproducible before/after evidence comparison**, covering the module graph, Actuator, event metrics, tracing, and context propagation.

After this lesson, you can:

1. Record pre- and post-upgrade version sets from the actually resolved dependency tree.
2. Distinguish **MeterRegistry**, **ObservationRegistry**, **Micrometer Tracing**, bridges, and exporters.
3. Write a canary test verifying counters, active spans, and exported span data.
4. Verify context propagation across HTTP, **@Async**, post-commit events, and retries.
5. Cross-check the source module graph against runtime evidence without confusing dependency direction with event flow.
6. Propose rollout and rollback plans grounded in compatibility tests rather than mere application startup.

Illustrative examples use the **Java 17+, Spring Boot 3.x, Spring Framework 6.x, Spring Modulith, and Micrometer Tracing** ecosystem. Minor/patch versions vary with your Spring Boot/BOM release; in practice, consult the **compatibility matrix and release notes for your project's exact version** instead of assuming any single number is the latest.

## 2. Reading the Observability Architecture Correctly

Each participating component serves a distinct role:

| Component | Role | Signals of a version change |
| --- | --- | --- |
| **Spring Modulith core/docs/test** | Analyzes application modules, verifies boundaries, outputs module graphs. | Detected modules, dependency graph, or `verify()` outcomes change. |
| **Spring Modulith observability** | Integrates module interaction observation into Micrometer infrastructure. | Missing or altered observations/spans for inter-module interactions. |
| **Micrometer Observation** | Manages observations, lifecycle, context, and handlers. | Observations exist yet no longer convert to metrics/spans as before. |
| **Micrometer Core** | Meter API, counters/timers/gauges, and **MeterRegistry**. | Meter names, measurements, or tags change. |
| **Micrometer Tracing** | **Tracer**, **Span**, scope, and propagation abstractions. | Current span, trace ID, or parent/link differs from expectations. |
| **Tracer bridge** | **micrometer-tracing-bridge-otel** or **micrometer-tracing-bridge-brave**. | Tracer uses a different backend/scope/propagator. |
| **SDK and exporter** | OpenTelemetry SDK/SpanExporter or Brave reporter; sends spans to backend. | Spans created yet fail to reach collector. |
| **Context propagation** | Captures/restores context across thread switches; injects/extracts over HTTP or messages. | Listener starts an isolated trace; MDC loses values. |
| **Actuator** | Exposes health, metrics, and metadata per configuration/endpoints. | Endpoint, access permissions, or exposure config changed. |

~~~mermaid
flowchart TD
    M["Module interaction / HTTP / event"] --> O["Micrometer ObservationRegistry"]
    O --> MH["Metrics ObservationHandler"]
    O --> TH["Tracing ObservationHandler"]
    MH --> MR["MeterRegistry"]
    MR --> ME["Metrics exporter / SimpleMeterRegistry"]
    TH --> TR["Micrometer Tracer"]
    TR --> B{"Tracer bridge"}
    B --> OT["OpenTelemetry SDK"]
    B --> BR["Brave"]
    OT --> OE["OTLP / in-memory SpanExporter"]
    BR --> BE["Zipkin/Brave reporter"]
    CP["Context propagation"] --> O
    CP --> TR
~~~

**Crucial distinction:** a bridge only connects the Micrometer Tracing abstraction to a specific tracing system. A bridge does **not** equate to an exporter; having a bridge on the classpath does not prove spans are exported. Likewise, Spring Modulith can produce an accurate module graph with zero runtime traces if instrumentation is missing or the tracing pipeline is disconnected.

Switching bridges also does not automatically convert the prior system's reporter: Brave span reporting and OpenTelemetry's **SpanExporter** are distinct mechanisms. Never leave both bridges on the runtime classpath as a "fallback."

## 3. Creating a Comparable Baseline

Before changing dependencies, capture data from the exact **running artifact**. A single service name on a dashboard can represent multiple deployments, profiles, and sampling rates.

| Group | Before change | After change | How to verify |
| --- | --- | --- | --- |
| Build | Git revision, build ID, Java, Boot, Modulith | Target revision and BOM | Match exact artifact and deployment timestamp. |
| Classpath | Micrometer Core/Observation/Tracing, bridge, SDK, exporter | Newly resolved set | Dependency tree, effective build. |
| Configuration | Profile, sampling, propagation, exporter address | Effective configuration | Startup logs and live beans/properties. |
| Module source | `ApplicationModules.verify()` and module graph | Equivalent output | Evaluate boundary violations separately. |
| Metrics | Names, tags, counter/timer measurements | New names/tags/measurements | Run identical scenario and call counts. |
| Tracing | TraceId, spanId, parentSpanId/link, span name | Raw spans from new build | Inspect exporter/test collector; account for sampling. |
| Events | Event ID, consumer, status, retry count | Post-upgrade behavior | Correlate event publications and business outcomes. |
| HTTP/messaging | Outbound and inbound headers | Actual headers | Inspect W3C/B3 and carriers. |

Sample test record template:

~~~text
scenario: POST /orders -> publish OrderPlaced -> billing listener
source_revision: <actual-commit>
runtime_revision: <actual-commit>
runtime_profile: integration
sampling: 1.0 (test only)
bridge: otel
metric: orders.placed{result="success"}
span: orders.place -> billing.on-event
event_outcome: billing finished processing
trace_evidence: <trace-id-or-link-from-test>
~~~

The strings above illustrate formatting only, not collected data. If a dashboard shows no spans due to sampling or retention, record **insufficient evidence** rather than assuming inter-module calls never happened.

## 4. Managing Version and Dependency Compatibility

### 4.1. Using Matching BOMs

The **Spring Boot BOM** typically manages Micrometer and OpenTelemetry dependencies; the **Spring Modulith BOM** manages Modulith artifacts. Choose the Modulith BOM from your project's **Spring Boot compatibility matrix**, avoiding ad-hoc individual library overrides without verification.

The Maven snippet below assumes the project already uses the Boot parent or imports the Boot BOM, and declares a Modulith version property in the build configuration:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.modulith</groupId>
            <artifactId>spring-modulith-bom</artifactId>
            <version>CHOOSE_COMPATIBLE_MODULITH_VERSION</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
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
</dependencies>
~~~

**CHOOSE_COMPATIBLE_MODULITH_VERSION** is a placeholder to replace with a verified valid version, not a literal version to copy verbatim. If selecting Brave, swap in **micrometer-tracing-bridge-brave** and configure the matching tracing backend. Never ship both bridges in production to "compare automatically."

### 4.2. Inspecting Resolved Dependencies

In Maven or Gradle projects, run the appropriate inspection commands:

~~~bash
./mvnw dependency:tree -Dverbose
./mvnw help:effective-pom
~~~

~~~bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency micrometer-tracing --configuration runtimeClasspath
./gradlew dependencyInsight --dependency opentelemetry --configuration runtimeClasspath
~~~

Save **before/after dependency trees** so reviewers can verify:

- **micrometer-core**, **micrometer-observation**, and **micrometer-tracing** resolve to compatible versions with no unexpected legacy overrides.
- The OTel/Brave bridge aligns with the active **micrometer-tracing**.
- OpenTelemetry API, SDK, and exporters do not mix version lines via transitive dependencies.
- The Spring Modulith observability starter matches Spring Framework/Boot.
- **io.micrometer:context-propagation** is present if code snapshots/restores context across executors.
- No redundant bridge or dual SDKs/reporters emit spans down unintended pipelines.
- Test dependencies such as **opentelemetry-sdk-testing** do not leak onto the production classpath.

**Compile PASS is insufficient:** **NoSuchMethodError**, missing handlers, or lost parent traces may surface only at runtime. If you intentionally override a version for security reasons, document the override scope and run full observability compatibility tests.

## 5. Typical Failures After Switching Tracer Bridges

| Case | Likely cause | How to verify |
| --- | --- | --- |
| Counter exists, no spans | Tracing handler unregistered, missing bridge, wrong sampling or exporter. | Canary Observation + `currentSpan` + in-memory exporter. |
| Spans exist in-process, dashboard empty | OTLP/Zipkin endpoint, TLS, auth, collector, sampling, or retention. | Inspect SDK/exporter logs and test collector. |
| Two `Tracer` beans or SDKs | Duplicate bridge or auto-configuration; custom bean competes with starter pipeline. | Inspect bean definitions and dependency tree. |
| HTTP service B starts a new trace | Producer injects W3C while consumer reads only B3, or headers stripped. | Capture headers and align propagators on both ends. |
| `@Async` listener starts a new trace | Executor fails to restore context; task submitted outside scope. | Log current span at submit and listener entry; inspect executor. |
| MDC has `traceId`, spans disconnected | Copied MDC string only without propagating Micrometer/OpenTelemetry context. | Check **`Tracer.currentSpan()`** and actual spans. |
| Span/timer renamed or tags changed | Observation convention/instrumentation version changed. | Compare raw span attributes/meter IDs; read migration notes. |
| Event retries spawn multiple spans | At-least-once delivery, multiple listener attempts, or replay. | Track **eventId + consumer + attempt** and publication status. |

When migrating from Brave to OTel, verify **sampler**, **propagator**, and **reporter/exporter** together. Swapping only the Maven bridge artifact while leaving legacy exporter settings can leave the app producing spans that never reach the backend.

## 6. Anchoring a Stable Canary Measurement for Regression Testing

Before relying on Spring Modulith's automatic spans (whose naming can evolve across versions), write a **canary** that explicitly creates an observation and counter inside the **orders** module.

~~~java
package com.example.shop.orders;

import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import io.micrometer.tracing.Span;
import io.micrometer.tracing.Tracer;
import java.util.concurrent.atomic.AtomicReference;
import org.springframework.stereotype.Service;

@Service
public class ObservationProbe {
    private final MeterRegistry meters;
    private final ObservationRegistry observations;
    private final Tracer tracer;

    public ObservationProbe(MeterRegistry meters,
                            ObservationRegistry observations,
                            Tracer tracer) {
        this.meters = meters;
        this.observations = observations;
        this.tracer = tracer;
    }

    public String record() {
        AtomicReference<String> traceId = new AtomicReference<>();

        Observation.createNotStarted("orders.probe", observations)
                .lowCardinalityKeyValue("module", "orders")
                .observe(() -> {
                    meters.counter("orders.probe.calls",
                            "module", "orders",
                            "result", "success").increment();

                    Span current = tracer.currentSpan();
                    traceId.set(current == null
                            ? null
                            : current.context().traceId());
                });

        return traceId.get();
    }
}
~~~

**orders.probe.calls** is a counter incremented explicitly in code. **orders.probe** is an observation processed by Micrometer's registered handlers. If the tracing handler and bridge are active, the observation creates a span; **`currentSpan()`** inside the observation must expose an active span context. If the counter increments while **`traceId == null`**, inspect the tracing handler and bridge before blaming Spring Modulith.

An observation may also produce a timer via the metrics handler according to convention. A **manual counter** and an **observation timer** are two separate measurements; do not assume every observation automatically creates a counter with the same name.

In particular, avoid putting **orderId**, **traceId**, emails, or `eventId` into metric tags: they carry high cardinality. Use bounded tags such as **module**, **operation**, and **result**; place correlation identifiers in protected traces and logs.

## 7. Integration Testing with OpenTelemetry's In-Memory Exporter

With **micrometer-tracing-bridge-otel**, tests can use **InMemorySpanExporter** to verify real spans finish and export in memory without an external collector. With Brave, use Brave's corresponding test span handler; **InMemorySpanExporter** does not capture spans from a Brave pipeline.

The test classpath requires **spring-boot-starter-test**, **opentelemetry-sdk-testing**, and a compatible **opentelemetry-sdk** version. Sample test configuration:

~~~java
package com.example.shop;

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
class InMemoryTracingConfig {

    @Bean
    InMemorySpanExporter spanExporter() {
        return InMemorySpanExporter.create();
    }

    @Bean(destroyMethod = "close")
    SdkTracerProvider tracerProvider(InMemorySpanExporter exporter) {
        return SdkTracerProvider.builder()
                .setSampler(Sampler.alwaysOn())
                .addSpanProcessor(SimpleSpanProcessor.create(exporter))
                .build();
    }

    @Bean
    @Primary
    OpenTelemetry openTelemetry(SdkTracerProvider provider) {
        return OpenTelemetrySdk.builder()
                .setTracerProvider(provider)
                .build();
    }
}
~~~

A test exercising the probe:

~~~java
package com.example.shop;

import static org.assertj.core.api.Assertions.assertThat;

import com.example.shop.orders.ObservationProbe;
import io.micrometer.core.instrument.MeterRegistry;
import io.opentelemetry.sdk.testing.exporter.InMemorySpanExporter;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.annotation.Import;
import org.springframework.test.context.ActiveProfiles;

@SpringBootTest
@ActiveProfiles("test")
@Import(InMemoryTracingConfig.class)
class TracerBridgeRegressionTest {

    @Autowired ObservationProbe probe;
    @Autowired MeterRegistry metrics;
    @Autowired InMemorySpanExporter spans;

    @Test
    void recordsMetricAndFinishedSpan() {
        spans.reset();

        var previous = metrics.find("orders.probe.calls")
                .tags("module", "orders", "result", "success")
                .counter();
        double before = previous == null ? 0.0 : previous.count();

        String traceId = probe.record();

        assertThat(metrics.get("orders.probe.calls")
                .tags("module", "orders", "result", "success")
                .counter().count()).isEqualTo(before + 1.0);
        assertThat(traceId).isNotBlank();

        assertThat(spans.getFinishedSpanItems())
                .anySatisfy(span -> {
                    assertThat(span.getName()).isEqualTo("orders.probe");
                    assertThat(span.getTraceId()).isEqualTo(traceId);
                });
    }
}
~~~

In **src/test/resources/application-test.yml**, enable 100% sampling:

~~~yaml
management:
  tracing:
    sampling:
      probability: 1.0
~~~

**Mandatory test preconditions:** **ObservationRegistry** must have the tracing observation handler; the Micrometer bridge must use **the exact OpenTelemetry SDK** wired to the in-memory exporter. **@Primary** only prioritizes bean injection—it does not disable network exporters or fix conflicting auto-configurations when multiple SDKs exist. Inspect active beans and disable real exporters in the `test` profile using the properties matching your Boot version.

**SimpleSpanProcessor** exports immediately upon span completion, fitting synchronous canaries. For async listeners, wait for task completion with explicit conditions and timeouts. Never run tests in parallel if they reset a shared in-memory exporter, as one test could clear another's spans.

This canary verifies the **Observation → Tracer/bridge → exporter** path; it does not yet prove Spring Modulith's automatic inter-module spans or OTLP over HTTP. Write dedicated tests for those.

## 8. Checking Context Propagation During Upgrades

### 8.1. Across HTTP and Messaging

Both communication endpoints must agree on the active propagation format. Common formats:

| Format | Key headers | Failures to test |
| --- | --- | --- |
| **W3C Trace Context** | **traceparent**, optionally **tracestate** | Producer sends yet consumer fails to extract, or proxy strips header. |
| **B3 single** | **b3** | Consumer reads only B3 multi or W3C. |
| **B3 multi** | **X-B3-TraceId**, **X-B3-SpanId**, and related headers | Some headers blocked or mismatched. |
| **Baggage** | Per tracing stack convention | Needed values dropped or sensitive data leaked. |

Example structurally valid W3C request:

~~~http
POST /api/orders HTTP/1.1
Host: shop.example.test
Content-Type: application/json
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01

{"orderId":"ORD-TEST-001"}
~~~

After switching bridges, inspect **outbound** headers on HTTP/messages and **inbound** headers at the consumer. Do not guess the default format from the bridge name: propagator settings, Spring Boot version, instrumentation, and client/server libraries jointly determine it. If both W3C and B3 must be supported during a transition, verify read/write behavior at both ends via integration tests.

### 8.2. Across Executors and Async Events

Within a single process, current context normally binds to a scope/thread. When **@Async** runs on another thread, **`ThreadLocal` does not copy automatically**. Spring Framework 6.1+ and **io.micrometer:context-propagation** provide **ContextPropagatingTaskDecorator**:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.support.ContextPropagatingTaskDecorator;
import org.springframework.scheduling.annotation.EnableAsync;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
@EnableAsync
class ModuleAsyncConfig {
    @Bean("moduleEventExecutor")
    ThreadPoolTaskExecutor moduleEventExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(2);
        executor.setMaxPoolSize(4);
        executor.setThreadNamePrefix("module-event-");
        executor.setTaskDecorator(new ContextPropagatingTaskDecorator());
        executor.initialize();
        return executor;
    }
}
~~~

Illustrative listener:

~~~java
@Async("moduleEventExecutor")
@EventListener
public void on(OrderPlaced event) {
    // Create observation in listener; compare traceId against publisher.
}
~~~

Place the listener method inside a Spring bean and import the matching annotations. **The decorator applies only to tasks submitted through this executor.** If Spring Modulith's **@ApplicationModuleListener** uses a different executor, declaring this bean alone will not fix it.

Events processed **after transaction commit** require separate evaluation: the publisher's observation scope may already have closed before the callback submits the task. The decorator only propagates context that is still active at submission time; it cannot resurrect a closed parent scope. For events over a broker, retries, or post-restart replays, propagate context via message headers or use span links/correlation IDs per policy.

In a simple scenario submitting the task while the publisher span is still active, assert:

~~~text
publisher.traceId == listener.traceId
listener.parentSpanId == publisher.spanId
~~~

If intermediate spans, after-commit callbacks, or messaging sit in between, the immediate parent may differ. Verify **ancestor relationships, span links, or correlation IDs** rather than forcing every event to be a direct child of the HTTP request span.

**Note:** copying **MDC** may display `traceId` in logs without restoring the span scope. Always check **`Tracer.currentSpan()`** and exported spans to confirm real propagation.

## 9. Spring Modulith Module Graph and Event Metrics After Changes

The source module graph and runtime telemetry represent different concepts:

~~~text
Source:  billing --(references OrderPlaced)--> orders
Runtime: orders --(publishes OrderPlaced)--> billing
Tracing: orders.place --> billing.on-event (if context/link exists)
~~~

The source and runtime arrows can point in opposite directions because one represents **Java type dependencies** and the other represents **event flow**. Do not mistake this for architecture drift.

Verify source structure with **ApplicationModules**:

~~~java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTest {
    @Test
    void checksDependencies() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

If the project uses **Documenter** for module graphs or Actuator for module metadata, capture snapshots from the **exact running revision**. Passing **`ApplicationModules.verify()`** only proves source boundary rules hold; it does not prove runtime spans are created or exported.

To verify events after an upgrade, inspect business state and the event publication registry (when configured), correlating **eventId + consumer + attempt + status**. One event can reach multiple consumers and one consumer can retry, so publication count does not necessarily equal listener span/timer count. Nor does a missing span prove an event was never delivered.

If Spring Modulith's internal observation/span names change between versions, verify the new version's contract before updating dashboards or tests. Avoid coupling applications to internal implementation names unless stability is guaranteed; prioritize evidence of module identity, trace linkage, outcomes, and accurate event counts.

## 10. Symptom-Based Triage

| Symptom | Check first |
| --- | --- |
| **NoClassDefFoundError** or **NoSuchMethodError** | Resolved dependencies/BOM; mixed Micrometer or SDK versions. |
| Counter exists, timer observation missing | Metrics observation handler and meter conventions. |
| Metrics exist, spans empty | Tracing handler, bridge, sampler, SDK, and exporter. |
| Canary produces spans, collector receives none | URL/protocol/auth/TLS, OTLP/Zipkin reporter, network, sampling/retention. |
| HTTP client and server have two `traceId`s | Trace headers, W3C/B3 propagators, and instrumentation on both ends. |
| `@Async` listener gets a new `traceId` | Actual executor, `ContextPropagatingTaskDecorator`, and submission timing. |
| Post-commit listener starts a new root span | Publisher scope closed before callback; choose lifecycle-appropriate linkage. |
| Logs show `traceId`, spans missing | MDC copied independently, sampling, or disconnected bridge. |
| Dashboard loses metrics after version bump | Meter name/tag/unit changed, dashboard filters, or exporter. |
| Module graph differs while business logic unchanged | Source revision, module detection rules, and named interfaces. |
| Event metrics exist yet spans missing | Whether listener ran, instrumentation created spans, and exporter/sampling settings. |

Inside-out investigation order:

1. **Business logic:** did the request and event actually execute? Did the listener succeed, retry, or remain pending?
2. **Instrumentation:** were observations and spans created and finished inside the process?
3. **Registry/bridge:** which **MeterRegistry**, **ObservationRegistry**, **Tracer**, and SDK instances are injected?
4. **Propagation:** was context available at submission/extraction across threads, HTTP, and messages?
5. **Export:** did the exporter send properly and did the collector receive it?
6. **Presentation:** do dashboard queries, filters, sampling, tags, retention, and access permissions still match?

Never "fix" issues by deleting span assertions or leaving production sampling at 100% indefinitely. Every fix should prove exactly which layer was restored.

## 11. Acceptance Matrix and Rollback Plan

| Scenario | Before/after evidence | Expectation |
| --- | --- | --- |
| Synchronous canary | Counter, current `traceId`, in-memory finished span | Both metrics and tracing pipelines work. |
| HTTP inbound/outbound | Captured propagation headers, server trace | Both sides link per the chosen standard. |
| Inter-module event | Publication/handler status, observation/span | Event processed properly with runtime evidence. |
| Async executor | Thread, trace ID, parent/link | Context preserved on the thread actually running the task. |
| After-commit/replay | Event ID, attempt, span links/correlation | Causal links align with lifecycle. |
| Module source | `ApplicationModules.verify()`, Documenter graph | Boundaries verified on the exact same revision. |
| Live collector | Exporter logs, spans/metrics in test collector | Protocol, TLS/auth, and endpoint work. |

Execute changes under control:

1. Save **baseline** dependency tree, active profile, configuration, module graph, metrics/spans, and event state.
2. Select Spring Boot/Modulith/Micrometer versions using BOMs and the target version's release/migration notes.
3. Change only **one major group per step** (e.g. upgrade BOM first, swap bridge second) to isolate regressions.
4. Remove obsolete bridges/exporters and inspect the resolved classpath.
5. Run canary, architecture, async/event, and integration tests against a test collector.
6. Compare raw metrics/spans, names/tags, propagation headers, event outcomes, and cost/cardinality.
7. Deploy to staging or canary with safe sampling, retention, and guardrails.
8. On failure, roll back the **verified compatible artifact and configuration together**, rather than downgrading one arbitrary library.

Review report template:

~~~text
Application revision: <git-commit>
Before Boot/Modulith/Micrometer BOMs: <versions>
After Boot/Modulith/Micrometer BOMs: <versions>
Before tracer bridge: <otel|brave>
After tracer bridge: <otel|brave>
Sampling and propagation: <settings>
Canary metric/span: PASS|FAIL, <evidence>
Async and HTTP context: PASS|FAIL, <trace/header evidence>
Module graph verification: PASS|FAIL, <test report>
Event delivery: PASS|FAIL, <publication evidence>
Collector integration: PASS|FAIL, <test collector evidence>
Remaining gaps: <not instrumented|not observed|not yet verified>
Rollback artifact/config: <known-good reference>
~~~

When gathering evidence, redact user data and secrets from headers and logs; control trace access and retention. Never place `traceId`/`eventId`/`orderId` into metric tags where they inflate cardinality.

## 12. Exercises and Self-Check Questions

### Hands-On

1. Capture the resolved dependency tree of a Spring Boot + Spring Modulith project. Record exact versions of **micrometer-core**, **micrometer-observation**, **micrometer-tracing**, the bridge, and SDK/exporter.
2. Implement **ObservationProbe** in the `orders` module. Use the **test** profile, **SimpleMeterRegistry**, and **InMemorySpanExporter** to verify counters and spans.
3. On an isolated test branch, simulate a missing tracing handler/bridge and observe counters succeeding while spans fail. Restore the proper configuration.
4. Add an **@Async** listener and record trace IDs before and after wiring the context decorator onto the active executor; compare parent/link.
5. Send **traceparent** from an HTTP client to a consumer and verify extraction; then test a mismatch where the consumer expects a different propagation format.
6. Handle an event after commit or via retry; distinguish event delivery from trace linkage, recording event IDs and attempts.
7. Generate the module graph, run **`ApplicationModules.verify()`**, and compare the source graph against runtime evidence from the exact same revision.
8. Build an acceptance and rollback table for migrating from the Brave bridge to the OpenTelemetry bridge.

### Self-Check

- How do **Micrometer Observation**, **MeterRegistry**, and **Micrometer Tracing** differ?
- Does a bridge replace the SDK/exporter? How do you verify which tracer is actually active?
- Why can counters increment while spans remain absent after an upgrade?
- When migrating from B3 to W3C Trace Context, what must you check on both producer and consumer?
- Why is copying MDC alone insufficient to link traces across an executor?
- Why are post-commit or replayed events not necessarily direct children of the HTTP span?
- Why does a valid module graph not prove the exporter is working?
- Why do the resolved dependency tree and runtime artifacts matter more than reading declared version strings alone?

**Deliverables:** before/after version and dependency table, canary metrics/spans, HTTP and async context tests, module graph and boundary checks, test collector export evidence, and a rollout/rollback decision. This approach keeps **Spring Modulith Documentation & Observability** accurately reflecting application module boundaries and live interactions even as Micrometer or the tracer bridge changes.
