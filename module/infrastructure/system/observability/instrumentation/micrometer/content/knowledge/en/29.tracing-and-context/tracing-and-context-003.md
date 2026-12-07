# Distinguishing MeterRegistry, ObservationRegistry, and Trace Export Configuration

Micrometer uses two registries with different responsibilities. MeterRegistry manages meters such as Counter, Gauge, Timer, and DistributionSummary, and serves as the integration point with a registry implementation for exporting metrics. ObservationRegistry manages the Observation lifecycle, current scope, conventions, predicates, and ObservationHandlers. One handler can turn an Observation into metrics; a tracing handler can turn an Observation into a span.

Therefore, ObservationRegistry is not where metrics are stored, and MeterRegistry is not where traces are created or exported. Both registries can participate in the same instrumentation flow: the application creates an Observation, a metrics handler records meters into MeterRegistry, a tracing handler creates spans via Micrometer Tracing, and an exporter sends spans to a collector or backend.

This lesson belongs to the OBSERVABILITY_INSTRUMENTATION_MICROMETER module. This module teaches how to instrument Java applications with Micrometer using counters, gauges, timers, distribution summaries, and controlled tags; integrate with Spring Boot, export metrics to monitoring systems, control cardinality, test instrumentation, and interpret operational measurements.

## Learning Objectives

After this lesson, you will be able to:

- Distinguish the roles and lifecycles of MeterRegistry and ObservationRegistry.
- Explain Observation, Observation.Context, ObservationConvention, and ObservationHandler.
- Describe how one Observation generates metrics and tracing spans through different handlers.
- Distinguish a metrics registry from a tracing bridge and a span exporter.
- Select dependencies for Prometheus, OTLP, OpenTelemetry, or Zipkin.
- Configure trace sampling and export endpoints in Spring Boot.
- Understand why configuring OTLP metrics does not automatically enable OTLP trace export.
- Control low-cardinality and high-cardinality attributes.
- Test metrics and traces independently per pipeline.

## 1. Two Registries Solve Two Different Problems

MeterRegistry is where meters are registered and retrieved. A meter has a name, type, tags, and metadata; the registry implementation converts the data into the format or protocol of the monitoring system.

ObservationRegistry manages Observations created in the application. It holds configuration for conventions, predicates, and handlers, and supports retrieving the current in-scope Observation. ObservationRegistry itself does not store time series and does not send spans to a backend.

| Criterion | MeterRegistry | ObservationRegistry |
| --- | --- | --- |
| Purpose | Manage and export metrics | Coordinate the Observation lifecycle |
| Primary objects | Counter, Gauge, Timer, DistributionSummary | Observation and Observation.Context |
| Common APIs | counter(), timer(), gauge(), register() | createNotStarted(), start(), observe(), openScope() |
| Configuration | MeterFilter, common tags, naming convention | ObservationHandler, ObservationConvention, ObservationPredicate |
| Output | Metrics via registry exporter or scrape endpoint | Observation events for handlers |
| Exports traces on its own? | No | No; requires a tracing handler and exporter |
| Stores metrics on its own? | Yes, through the registry's meters | No |

Both registries can be injected into the same component:

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.observation.ObservationRegistry;
import org.springframework.stereotype.Component;

@Component
public class CheckoutInstrumentation {

    private final MeterRegistry meterRegistry;
    private final ObservationRegistry observationRegistry;

    public CheckoutInstrumentation(
            MeterRegistry meterRegistry,
            ObservationRegistry observationRegistry
    ) {
        this.meterRegistry = meterRegistry;
        this.observationRegistry = observationRegistry;
    }
}
```

In Spring Boot, these beans are usually auto-configured. In a standalone Java application, create and configure them according to the handlers and exporters you want to use.

## 2. MeterRegistry Manages Metrics

MeterRegistry is the central abstraction of Micrometer Metrics. An application can register meters directly:

```java
Counter completed = meterRegistry.counter(
        "checkout.completed",
        "channel", "web"
);

Timer paymentDuration = meterRegistry.timer(
        "checkout.payment.duration",
        "provider", "card"
);

completed.increment();

paymentDuration.record(() -> paymentService.pay());
```

MeterRegistry can be:

- SimpleMeterRegistry for testing or holding measurements in memory.
- PrometheusMeterRegistry for exposing data via a scrape endpoint.
- OtlpMeterRegistry for exporting metrics via OTLP.
- Another registry implementation such as Datadog, Graphite, or Wavefront.
- CompositeMeterRegistry for distributing the same recordings to multiple member registries.

MeterRegistry focuses on metrics. It does not manage parent-child relationships between spans, trace context, propagation headers, or the Observation lifecycle.

### How Are Metrics Exported?

Common flow with Prometheus:

```mermaid
flowchart LR
    A["Counter / Timer / Gauge"] --> B["MeterRegistry"]
    B --> C["PrometheusMeterRegistry"]
    C --> D["/actuator/prometheus"]
    E["Prometheus server"] -->|"scrape"| D
    D --> E
```

With OTLP metrics:

```mermaid
flowchart LR
    A["Counter / Timer / Gauge"] --> B["OtlpMeterRegistry"]
    B --> C["OTLP metrics exporter"]
    C --> D["OpenTelemetry Collector"]
    D --> E["Metrics backend"]
```

The exporter and backend can differ, but the recording point remains MeterRegistry. When using CompositeMeterRegistry, one recording can be sent to multiple member registries.

## 3. ObservationRegistry Coordinates Observations

An Observation represents an operation to observe, such as processing a checkout, querying a repository, or calling a payment service. ObservationRegistry is where you configure handlers that receive events when an Observation starts, opens a scope, records an error, or stops.

Key components:

| Component | Role |
| --- | --- |
| Observation | Represents an observed operation |
| Observation.Context | Holds shared data across the Observation lifecycle |
| ObservationRegistry | Manages configuration and the current Observation |
| ObservationHandler | Reacts to lifecycle events |
| ObservationConvention | Standardizes names, contextual names, and key-values |
| ObservationPredicate | Decides whether an Observation is created or processed |
| Observation.Scope | Sets an Observation as current within an execution scope |

One Observation can be handled by multiple handlers. For example, one handler creates a Timer and another creates a span. Consequently, business instrumentation only needs to declare one Observation and can still produce multiple telemetry types.

```mermaid
flowchart TD
    A["Application creates Observation"] --> B["ObservationRegistry"]
    B --> C["Observation lifecycle"]
    C --> D["ObservationHandler"]
    D --> E["DefaultMeterObservationHandler"]
    D --> F["TracingObservationHandler"]
    E --> G["MeterRegistry"]
    G --> H["Metrics exporter"]
    F --> I["Micrometer Tracer"]
    I --> J["Span exporter"]
```

ObservationRegistry does not decide the metrics or trace backend. It coordinates handlers; each handler connects to its corresponding abstraction.

## 4. One Observation Can Produce Both Metrics and Traces

Example creating an Observation for a checkout flow:

```java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;

public final class CheckoutService {

    private final ObservationRegistry observationRegistry;

    public CheckoutService(ObservationRegistry observationRegistry) {
        this.observationRegistry = observationRegistry;
    }

    public CheckoutResult checkout(CheckoutCommand command) {
        return Observation.createNotStarted(
                        "checkout.process",
                        observationRegistry
                )
                .lowCardinalityKeyValue("channel", command.channel())
                .highCardinalityKeyValue("order.id", command.orderId())
                .observe(() -> processCheckout(command));
    }

    private CheckoutResult processCheckout(CheckoutCommand command) {
        // Validate, process payment, and create order
        return CheckoutResult.completed();
    }
}
```

The code creates an Observation, attaches key-values, and wraps business logic with observe(). The handlers configured on ObservationRegistry decide how it is processed:

- A meter handler can create a Timer for checkout duration and attach low-cardinality key-values as metric tags.
- A tracing handler can create a span, attach appropriate details, and link it to the current trace.
- A logging or custom handler can use the context to enrich logs with metadata.

Without a meter handler, an Observation does not automatically create a Timer. Without a tracing handler, an Observation does not automatically create a span either. Calling observe() simply emits lifecycle events to the registered handlers.

### Direct Metrics vs. Metrics from Observation

There are two common ways to instrument:

| Approach | API | When appropriate |
| --- | --- | --- |
| Record meters directly | MeterRegistry.counter(), Timer.record() | Measuring an event or state with clear metric semantics |
| Instrument via Observation | Observation.createNotStarted(...).observe(...) | Measuring a business operation that may need metrics, traces, and shared context |

There is no need to convert every Counter or Gauge to an Observation. For example, queue depth is a current state well suited to a direct Gauge. A request or business operation with execution duration usually fits Observation because it can produce both a Timer and a span.

## 5. ObservationHandler Connects Observations to the Corresponding Registry

ObservationHandler receives events from the Observation lifecycle. Typical handlers include:

- DefaultMeterObservationHandler translates Observations into meters in MeterRegistry.
- Micrometer Tracing handlers translate Observations into spans via Tracer.
- Custom handlers can update MDC, write logs, or add metadata for an internal system.

With Spring Boot, the appropriate handlers are usually auto-configured when the corresponding dependencies are on the classpath. If an application only adds Actuator and a Prometheus registry, metrics can be exported, but tracing spans will not necessarily exist. To produce spans, add a suitable tracing bridge and exporter.

In a standalone application, configure ObservationRegistry and the desired handlers manually. Avoid creating a new ObservationRegistry inside each service if the goal is to share application-wide configured tracing, metrics, and context.

### ObservationConvention and ObservationPredicate

ObservationConvention determines the Observation name, contextual name, and standardized key-values. For example, a convention might use the name `checkout.process`, add low-cardinality key `operation=checkout`, and high-cardinality key `order.id`.

ObservationPredicate allows skipping an Observation conditionally. For example, health check operations or certain internal requests can be excluded from instrumentation if they add no analytical value.

Conventions and predicates belong to ObservationRegistry; MeterFilter belongs to MeterRegistry. Do not confuse these two mechanisms:

| Mechanism | Where applied | Purpose |
| --- | --- | --- |
| ObservationConvention | When creating an Observation | Standardize names and key-values |
| ObservationPredicate | When evaluating an Observation | Skip unnecessary Observations |
| MeterFilter | When registering meters | Accept, deny, map, and configure meters |
| MeterRegistryCustomizer | When configuring the registry | Common tags and shared policies |

## 6. Tracing Requires a Micrometer Tracing Bridge and Exporter

Micrometer Tracing provides an abstraction so applications and instrumentation do not depend directly on Brave- or OpenTelemetry-specific APIs. A bridge translates the Micrometer Tracing abstraction to a concrete tracer implementation.

Components in the pipeline:

| Component | Responsibility |
| --- | --- |
| ObservationRegistry | Coordinates the Observation lifecycle |
| TracingObservationHandler | Translates an Observation into a tracing operation |
| Micrometer Tracer | Abstraction for creating and managing spans |
| Tracing bridge | Connects Micrometer Tracing to Brave or OpenTelemetry |
| Span exporter/reporter | Sends spans out of the process |
| Collector/backend | Receives, processes, stores, and queries traces |

Two common choices:

- OpenTelemetry bridge: use `micrometer-tracing-bridge-otel`, paired with a corresponding exporter such as `opentelemetry-exporter-otlp`.
- Brave bridge: use `micrometer-tracing-bridge-brave`, paired with a reporter such as `zipkin-reporter-brave`.

Simply adding a tracing bridge does not guarantee spans are sent out. You need a configured exporter or reporter and a reachable receiving endpoint.

### OTLP Metrics Registry Is Not an OTLP Trace Exporter

This is a frequent point of confusion during configuration:

- `micrometer-registry-otlp` is a registry that exports metrics over OTLP.
- `micrometer-tracing-bridge-otel` connects Micrometer Tracing to OpenTelemetry.
- `opentelemetry-exporter-otlp` sends spans over OTLP.

If an application only adds `micrometer-registry-otlp`, the backend can receive metrics, but that does not cause it to receive traces. To export both, configure the metrics pipeline and the tracing pipeline separately.

## 7. Configuration in Spring Boot

Spring Boot Actuator can auto-configure MeterRegistry and ObservationRegistry. When the corresponding tracing bridge and exporter are on the runtime classpath, Boot can configure Tracer, propagation, and the appropriate ObservationHandlers.

Example with Gradle, using Prometheus for metrics and OpenTelemetry OTLP for traces:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-actuator")

    runtimeOnly("io.micrometer:micrometer-registry-prometheus")

    runtimeOnly("io.micrometer:micrometer-tracing-bridge-otel")
    runtimeOnly("io.opentelemetry:opentelemetry-exporter-otlp")
}
```

Spring Boot dependency management should manage compatible versions. Do not upgrade Micrometer Tracing, bridges, or OpenTelemetry exporters individually without checking the BOM and compatibility matrix for your Boot version.

If using Brave and Zipkin, replace the tracing dependencies with:

```kotlin
dependencies {
    runtimeOnly("io.micrometer:micrometer-tracing-bridge-brave")
    runtimeOnly("io.zipkin.reporter2:zipkin-reporter-brave")
}
```

Do not put both bridges into the same application unless there is an explicit reason and separate configuration. A typical application should pick one tracer implementation to avoid creating multiple unnecessary tracing pipelines.

### Sampling and Zipkin Endpoint

Example sampling and Zipkin exporter configuration in Spring Boot:

```properties
management.tracing.sampling.probability=0.1
management.zipkin.tracing.endpoint=http://zipkin:9411/api/v2/spans
```

A sampling probability of 0.1 requests sampling roughly 10% of new traces under the sampler policy. The right value depends on traffic volume, storage cost, and investigation needs. In development environments you can raise the rate for easier observation; production should be chosen based on budget and operational needs.

With the OpenTelemetry OTLP exporter, you can configure the endpoint via properties supported by your Spring Boot version or use standard OpenTelemetry SDK environment variables when the exporter is configured to read them:

```bash
OTEL_EXPORTER_OTLP_TRACES_ENDPOINT=http://otel-collector:4318/v1/traces
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
```

The `OTEL_EXPORTER_OTLP_TRACES_ENDPOINT` variable specifies the endpoint specifically for traces. If using `OTEL_EXPORTER_OTLP_ENDPOINT`, the exporter may append a signal path such as `/v1/traces`; check the semantics of your exporter and SDK version. HTTP/protobuf typically uses port 4318, while OTLP gRPC typically uses port 4317.

Do not use a metrics property such as `management.otlp.metrics.export.url` to infer the trace endpoint. Metrics export and trace export are two separate configurations.

### Publishing Metrics and Traces Works Differently

With Prometheus, the metrics endpoint usually needs to be exposed:

```properties
management.endpoints.web.exposure.include=health,prometheus
```

The Prometheus server actively scrapes the endpoint. With push-based tracing exporters, the application or SDK sends spans to Zipkin, a Collector, or a backend via the exporter mechanism. There is no need to expose a Prometheus-style HTTP Actuator endpoint for spans to be sent.

## 8. Sampling Affects Traces, Not Normal Metric Measurements

Tracing sampling decides which traces/spans are kept and exported. Metrics have a different goal: aggregating counts, durations, and states over time windows.

For example, if the tracing sampling probability is 0.1:

- Roughly 10% of new traces may be selected by the sampler.
- The Observation metrics handler can still record Timers and Counters for instrumented Observations.
- Metrics dashboards still reflect total traffic per the meter mechanism.
- The trace backend only stores spans accepted by the sampling policy.

Do not use the rate of sampled traces to directly estimate request counts if a Counter metric is already available. Trace sampling can skip many requests; metrics are aggregated on a separate pipeline.

### Head Sampling and Tail Sampling

Head sampling decides whether to keep a trace at the start or when the trace is created. It saves resources early but does not yet know the full outcome of the request.

Tail sampling is performed after the collector has received the necessary spans of a trace. The collector can choose to keep traces based on errors, latency, or final attributes. Tail sampling requires the collector to buffer and process trace state; it cannot be achieved with just a single sampling property in the application.

If using tail sampling, the application must send enough spans to the collector for the collector to decide. Do not set head sampling too low if the goal is for the collector to pick slow or errored traces that the application cannot know before completion.

## 9. Low-Cardinality and High-Cardinality in Observation

Observation supports two groups of key-values:

- Low-cardinality key-values: suitable for metrics and trace attributes.
- High-cardinality key-values: suitable for traces; should not be turned into metric tags.

Example:

```java
Observation.createNotStarted("checkout.process", observationRegistry)
        .lowCardinalityKeyValue("channel", "web")
        .lowCardinalityKeyValue("outcome", "success")
        .highCardinalityKeyValue("order.id", orderId)
        .observe(() -> processCheckout(orderId));
```

`channel` and `outcome` have finite value sets and can be included in metric tags. `order.id` is nearly unique per operation and is only appropriate for traces if data policy permits.

| Data | Should be | Reason |
| --- | --- | --- |
| HTTP method | Low cardinality | Small value set |
| Route template | Low cardinality | Normalized by route |
| Result: success/failure | Low cardinality | Finite outcome set |
| Order ID | High cardinality | Nearly unique per order |
| Request ID | High cardinality | Unique per request |
| Trace ID | Trace context | Trace identifier, not a metric dimension |
| Email or token | Do not collect | Sensitive data |

High-cardinality does not mean any data can be placed into traces. Traces still require policies for personal data protection, secrets, retention, and access control.

### Baggage and Span Attributes

Baggage is context data propagated across service boundaries according to the propagation format. Span attributes describe a specific span. Metric tags create analysis dimensions for time series.

Do not use baggage as a replacement for metric tags when aggregate queries are needed, and do not put unbounded baggage values into metrics. Baggage can be transmitted to other services, so propagate only necessary, controlled fields.

## 10. Testing the Two Registries and Two Pipelines Separately

A test verifying that MeterRegistry works does not prove the trace exporter works. Likewise, successfully exporting traces does not prove Timers or Counters are recorded accurately.

### Testing MeterRegistry

```java
import static org.assertj.core.api.Assertions.assertThat;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

class MeterRegistryTest {

    @Test
    void recordsCounter() {
        var registry = new SimpleMeterRegistry();

        Counter counter = registry.counter(
                "checkout.completed",
                "channel", "web"
        );

        counter.increment();

        assertThat(counter.count()).isEqualTo(1.0);
    }
}
```

This test verifies that the metric is recorded in the registry. It does not test the network exporter or backend.

### Testing the Observation Lifecycle

You can use ObservationRegistry and test handlers to verify that an Observation starts, opens a scope, records errors, and stops in the proper order. To verify metrics are created from an Observation, the test must register a meter handler or use a Spring context with auto-configured handlers.

Points to check:

- Does the Observation have the right name?
- Are low-cardinality key-values placed into meter tags?
- Is the Observation stopped after the work completes?
- Are exceptions recorded into the context?
- Is the scope closed and the current Observation restored?

### Testing the Tracing Exporter

Use a test exporter or an in-memory span exporter appropriate for the tracer implementation. Verify:

- An operation creates the expected span.
- The span has the right name and parent-child relationship.
- Errors are recorded properly.
- Propagation context is passed across HTTP or Executors.
- The sampling policy is applied.
- The exporter sends spans to a test endpoint or test collector.

For integration tests, you can run OpenTelemetry Collector or Zipkin in a test environment. Do not only inspect application logs; verify that spans actually arrive at the receiver.

## 11. Diagnosing When Metrics Exist Without Traces

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| Prometheus has metrics but trace backend is empty | Missing tracing bridge or exporter | Check runtime dependencies and auto-configuration |
| Observation exists but no Timer | Meter handler not registered or Observation rejected by predicate | Check ObservationRegistry and handlers |
| Timer exists but no span | TracingObservationHandler or tracer not configured | Check bridge and Tracer bean |
| Spans appear in app logs but not in backend | Wrong exporter endpoint, protocol, or network | Check exporter errors and Collector receiver |
| Traces are partially missing | Inconsistent sampling or propagation | Check sampler and traceparent |
| Each service creates a new trace | Propagation headers not transmitted | Check HTTP client/server instrumentation |
| Metrics cardinality spikes sharply | High-cardinality key-value put into meters | Check conventions and metric tags |
| Spans created without parent | Context lost across thread or reactive boundary | Check Context Propagation |
| Only some requests have traces | Sampling is active | Check sampling probability and parent-based behavior |
| OTLP metrics reach Collector but traces do not | Only metrics exporter configured | Configure tracing bridge and span exporter separately |

## 12. Design Checklist

Before rolling out Micrometer metrics and tracing, confirm:

1. Do business components inject the shared MeterRegistry and ObservationRegistry?
2. Does MeterRegistry have the right registry implementation for the metrics backend?
3. Does ObservationRegistry have a meter handler if Observations should produce metrics?
4. Are a tracing bridge and Tracer implementation present if spans should be created?
5. Are a span exporter/reporter and trace-receiving endpoint configured?
6. Are metrics export and trace export configurations kept separate?
7. Is the sampling probability appropriate for traffic and cost?
8. Do low-cardinality key-values have finite value sets?
9. Are high-cardinality values confined to traces and free of sensitive data?
10. Is context propagated across HTTP, Executors, and reactive pipelines?
11. Do tests verify metrics and traces across two separate pipelines?
12. Does the backend receive accurate service identity, span parentage, and metric tags?

## Conclusion

MeterRegistry manages meters and connects to metrics exporters. ObservationRegistry coordinates the Observation lifecycle and invokes ObservationHandlers. A meter handler can create metrics in MeterRegistry; a tracing handler can create spans via Micrometer Tracing, a bridge, and an exporter. Both registries collaborate within the same instrumentation without replacing one another.

When implementing, configure the metrics registry and the tracing bridge/exporter as two separate pipelines. Do not confuse `micrometer-registry-otlp` with an OTLP span exporter; do not use trace sampling to infer request counts; and keep metric tags low-cardinality. Testing MeterRegistry, ObservationHandler, and the trace exporter separately verifies that data reaches the right backend and can be interpreted accurately.

## References

- [Micrometer Observation](https://docs.micrometer.io/micrometer/reference/observation.html) — ObservationRegistry, Observation lifecycle, conventions, and handlers.
- [Micrometer Tracing](https://docs.micrometer.io/tracing/reference/) — Tracer abstraction, Brave/OpenTelemetry bridges, propagation, and span export.
- [Spring Boot Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html) — tracing auto-configuration, sampling, propagation, and exporters.
- [Spring Boot Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html) — MeterRegistry, registry implementations, and metrics export.
- [OpenTelemetry OTLP Exporter Configuration](https://opentelemetry.io/docs/specs/otel/protocol/exporter/) — OTLP endpoint, transport, and protocol configuration.
