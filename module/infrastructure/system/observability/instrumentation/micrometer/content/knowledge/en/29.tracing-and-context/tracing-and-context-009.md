# Integration Scope to Know Before Diving Deep into Context Propagation or Tracing

Micrometer provides a unified instrumentation layer for Java applications to record metrics and create Observations. When integrated with tracing, Observations can also be processed by a tracing handler to create spans, propagate trace context across services, and correlate logs with traces. Before diving deep into propagation or tracing backends, it is necessary to clearly distinguish the roles of Micrometer Metrics, Micrometer Observation, Micrometer Tracing, context propagation, and the export system.

These components work together, yet they are not a single API. Metrics answer quantitative questions such as request volume and latency distribution. Tracing shows which services and dependencies a request passed through. Observation is the common instrumentation point so a single operation can produce metrics, spans, or other signals through handlers.

## Integration Layer Map

An application typically has the following data flow:

~~~mermaid
flowchart TD
    A[Business code and auto-instrumentation] --> B[Micrometer Observation]
    B --> C[ObservationRegistry]
    C --> D[Metrics handler]
    C --> E[Tracing handler]
    D --> F[MeterRegistry]
    E --> G[Micrometer Tracing]
    F --> H[Metrics registry/exporter]
    G --> I[Tracing bridge]
    I --> J[Tracing exporter/reporter]
    H --> K[Metrics backend]
    J --> L[Trace backend]
    B -.-> M[Context propagation]
    M -.-> N[Thread, executor, Reactor, or network boundary]
~~~

Role of each layer:

| Component | Responsibility | Examples |
|---|---|---|
| Micrometer Metrics | Meter API and registry for quantitative measurements | Counter, Gauge, Timer, DistributionSummary |
| Micrometer Observation | Describes operations and emits lifecycle signals | Observation, ObservationRegistry, ObservationHandler |
| Micrometer Tracing | Tracing API independent of a specific tracing implementation | Tracer, Span, Baggage |
| Tracing bridge | Connects Micrometer Tracing to a concrete tracing library | OpenTelemetry bridge or Brave bridge |
| Context Propagation | Transfers context across thread or execution-model boundaries | ThreadLocalAccessor, ContextSnapshot, Reactor Context |
| Exporter and backend | Sends, receives, stores, and queries telemetry | OTLP Collector, Prometheus, Tempo, Jaeger, Zipkin, or another observability platform |

Observation is not a tracing backend. It is an instrumentation and lifecycle API. A tracing bridge does not replace a metrics registry. Context propagation does not create spans by itself; it keeps active context available when execution moves to another thread or scheduler.

## Distinguishing Metrics, Observation, and Tracing

These three layers often appear together but answer different questions:

| Concept | Question | Typical data |
|---|---|---|
| Metrics | How is the system behaving overall? | Requests/second, error rate, p95 latency, queue depth |
| Observation | Which operation is being instrumented and what is its lifecycle? | Operation name, low/high-cardinality key-values, start, event, error, stop |
| Tracing | Which steps did one specific execution pass through? | Trace ID, span ID, parent span, duration, attributes, events |

One Observation can be processed by multiple handlers. A metrics handler creates a Timer or Counter; a tracing handler creates a span. Consequently, business instrumentation can be declared once and serve multiple telemetry signals.

Not every Observation necessarily creates a span or a metric. A predicate may reject certain Observations; a handler may not support a context; a tracing sampler may decide not to record a span. Active configuration and handlers determine which signals are produced.

## Observation Is the Shared Integration Point

When writing manual instrumentation, you can create an Observation around a business operation:

~~~java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import org.springframework.stereotype.Service;

@Service
public class CheckoutService {
    private final ObservationRegistry observationRegistry;
    private final PaymentGateway paymentGateway;

    public CheckoutService(
            ObservationRegistry observationRegistry,
            PaymentGateway paymentGateway) {
        this.observationRegistry = observationRegistry;
        this.paymentGateway = paymentGateway;
    }

    public PaymentResult pay(PaymentCommand command) {
        Observation observation = Observation.createNotStarted(
                        "checkout.payment", observationRegistry)
                .lowCardinalityKeyValue("provider", normalize(command.provider()))
                .highCardinalityKeyValue("payment.id", command.paymentId());

        return observation.observe(() -> paymentGateway.authorize(command));
    }

    private String normalize(String provider) {
        return switch (provider) {
            case "bank-a", "bank-b", "wallet" -> provider;
            default -> "other";
        };
    }
}
~~~

The example shows two metadata categories with different purposes:

- Low-cardinality key-value provider has a finite value set, suitable as a metric grouping dimension.
- High-cardinality key-value payment.id can be useful in traces to locate a specific operation, but is not turned into a metric label by the default metrics handler.

Do not put IDs, emails, tokens, or sensitive payment data into metric tags. High-cardinality also does not mean data is automatically safe to transmit; trace backends, access control, and retention still need governance.

## Auto-Integration vs. Manual Instrumentation

Spring Boot Actuator along with integration libraries can auto-instrument several common boundaries:

- HTTP server requests in Spring MVC or WebFlux.
- Supported HTTP clients such as RestClient, RestTemplate, or WebClient depending on versions and dependencies.
- Certain database clients, messaging systems, and other libraries when corresponding instrumentation is present.
- System and runtime meters such as JVM, process, executor, or web server when matching binders are enabled.

The scope of auto-instrumentation depends on Spring Boot, Micrometer, the web stack, and dependencies in the application. Do not assume that adding Actuator alone makes every library create spans or metrics automatically.

Manual instrumentation suits business boundaries unknown to the framework, such as checkout, file import, or processing a batch. Before adding it, check whether the framework already instruments the same operation to avoid duplicate measurement. You can keep an HTTP Observation for the overall request and create a dedicated Observation for a payment call inside that request because they represent distinct boundaries.

## Tracing Bridge and Exporter Choices

Micrometer Tracing provides a common API; a bridge connects that API to a concrete implementation. In the Spring Boot ecosystem, the two common choices are:

| Bridge | Tracing platform | Typical export component |
|---|---|---|
| micrometer-tracing-bridge-otel | OpenTelemetry | OpenTelemetry OTLP exporter or corresponding exporter |
| micrometer-tracing-bridge-brave | Brave | Zipkin reporter or corresponding export component |

Choose one tracing bridge that fits your architecture and backend. Do not add multiple bridges just to experiment; they can produce inconsistent tracing configuration or unintended multiple active handlers.

Example Gradle dependencies for Spring Boot with the OpenTelemetry bridge:

~~~kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-actuator")
    implementation("io.micrometer:micrometer-tracing-bridge-otel")
    runtimeOnly("io.opentelemetry:opentelemetry-exporter-otlp")
}
~~~

Versions should be managed by Spring Boot dependency management or a compatible BOM. Do not mix Micrometer Tracing, OpenTelemetry API, and exporter versions from different release lines without checking the compatibility matrix.

If the application only needs metrics, do not add a tracing bridge. If tracing is needed, both a bridge and proper exporter/reporter configuration are required; having ObservationRegistry alone does not send spans to a backend.

## Export Configuration Is a Separate Part

There are three distinct decisions:

1. Which instrumentation creates Observations or meters?
2. Which handlers convert Observations into metrics or spans?
3. To which endpoint and over which protocol do exporters send signals?

For instance, metrics can be scraped via a Prometheus endpoint while traces are pushed via OTLP to a Collector. Both signals can share the same Observation yet use different export paths.

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: health,prometheus
  tracing:
    sampling:
      probability: 1.0
~~~

This is an illustrative development configuration: exposing the Prometheus endpoint and sampling all traces for easier inspection. Do not default to sampling probability 1.0 in high-traffic production; choose a sampling policy based on throughput, cost, investigation needs, and backend capacity.

To send traces over OTLP, configure the tracing exporter endpoint according to your Spring Boot version and tracing bridge. An OTLP trace endpoint typically ends with /v1/traces when using OTLP/HTTP; OTLP/gRPC uses its corresponding endpoint and protocol. Do not use the /v1/metrics endpoint for traces.

## Trace Context and Parent-Child Relationships

A trace describes a distributed journey. Trace ID identifies the entire trace; span ID identifies a unit of work; parent span ID links a child span to the span that initiated it.

Example of a checkout request passing through gateway, order service, and payment service:

~~~mermaid
flowchart TD
    A[Trace: checkout request] --> B[Gateway span]
    B --> C[Order service span]
    C --> D[Payment service span]
    D --> E[Payment provider client span]
~~~

Spans share the same trace ID while having distinct span IDs. The parent-child hierarchy represents the call flow. When context is propagated properly across network boundaries, the next service can create a child span under the same trace rather than starting an independent trace.

Do not generate trace IDs or span IDs using UUIDs in business code. Use the tracing API and the implementation's propagator to create, extract, and inject standard context.

## Propagating Context Across Network Boundaries

When service A calls service B over HTTP, tracing instrumentation normally injects trace context into request headers. With W3C Trace Context, common headers are:

| Header | Role |
|---|---|
| traceparent | Carries trace ID, parent span ID, and trace flags |
| tracestate | Carries additional vendor-specific information per the standard |
| baggage | Carries key/value pairs to propagate across services if configured |

The receiving service extracts context from headers and uses it as the parent for the next span. With auto-instrumented HTTP clients, inject/extract is typically handled by instrumentation. With custom clients or proprietary protocols, configure the appropriate propagator or instrumentation.

Do not blindly copy all headers between requests. Use standard propagators to avoid corrupting parent spans, trace flags, or header formats. Also decide whether external trace context should be trusted; public systems may need to start new traces at trust boundaries or filter disallowed baggage.

## Propagating Context Within the Same Process

In a synchronous thread, an Observation can open a Scope to place the current Observation into the execution context:

~~~java
Observation observation = Observation.createNotStarted(
        "report.generate", observationRegistry);

observation.start();
try (Observation.Scope scope = observation.openScope()) {
    reportGenerator.generate();
} finally {
    observation.stop();
}
~~~

Scope is typically ThreadLocal-based. It is active on the opening thread and must be closed properly. Do not keep a Scope open and hand work off to another thread; the originating thread's ThreadLocals do not automatically follow tasks submitted to an executor.

Micrometer Context Propagation provides capture and restore for contexts with registered accessors. With a manual executor, you can use ContextSnapshot to wrap a Runnable or Callable:

~~~java
import io.micrometer.context.ContextSnapshot;
import io.micrometer.context.ContextSnapshotFactory;

ContextSnapshotFactory snapshotFactory =
        ContextSnapshotFactory.builder().build();
ContextSnapshot snapshot = snapshotFactory.captureAll();

executor.execute(snapshot.wrap(() -> {
    // Observation/trace context has been restored inside the task
    reportGenerator.generate();
}));
~~~

The example assumes ThreadLocals needing propagation already have ThreadLocalAccessors registered in ContextRegistry. Without a registered accessor, captureAll cannot automatically know how to read and restore arbitrary ThreadLocals. In Spring Boot, some integrations configure context propagation automatically; avoid duplicate accessor registration and verify your active version.

When the task ends, the wrapper restores previous context to prevent context leaks across tasks running on the same worker thread. If managing snapshots manually, ensure scopes/snapshots are closed on all execution paths.

## Context Propagation in Reactor

Reactive pipelines can switch threads between operators. Reactor Context binds data to a subscription, whereas many observability libraries pass current state via ThreadLocal. Micrometer Context Propagation provides the bridge between registered contexts and Reactor Context.

Key points to remember:

- ThreadLocal is not a reliable context source across a reactive chain.
- Reactor Context is bound to the subscription and follows the pipeline across operators.
- Context Propagation transfers only values that have matching accessors.
- Automatic context propagation mode and operator behavior depend on Reactor/Spring Boot versions.
- Do not enable multiple overlapping propagation mechanisms without understanding capture/restore order.

When using WebFlux, WebClient, or Reactor, prefer Spring Boot-supported integrations. With custom schedulers or operators, test trace parent and MDC both before and after thread switches. Do not inspect a single log line on the same thread and conclude propagation works.

## Baggage, Span Attributes, and MDC Are Not the Same

These concepts are frequently conflated:

| Concept | Scope | Used for |
|---|---|---|
| Span attribute | Belongs to a specific span | Describing an operation or dependency |
| Baggage | Context propagatable across multiple services | Passing permitted metadata between services |
| MDC | Thread logging context | Putting trace ID/span ID or correlation fields into logs |
| Metric tag | Time-series label | Grouping data with a finite value set |

Baggage can be transmitted via network headers if the propagator and configuration allow it. This gives baggage higher cost and data-exposure risk than a span attribute stored in one service. Propagate only strictly necessary keys; never use baggage to carry business payloads or secrets.

MDC is typically synchronized from tracing context so logs contain trace ID and span ID. Because MDC is usually thread-bound, it also needs context propagation when crossing executors or reactive schedulers. MDC is not a mechanism for propagating trace context over HTTP; propagators handle that.

Do not turn arbitrary baggage into metric tags. A baggage value can vary per request and cause unbounded cardinality. To group metrics, map metadata to a controlled set of low-cardinality values.

## Trace Sampling Does Not Mean Metric Sampling

The tracing sampler decides which spans are recorded/exported. The metrics handler is a separate pipeline and normally continues recording metrics for Observations even when traces are not sampled, provided the Observation is not rejected by a predicate and the meter handler is active.

This matters when analyzing data:

- Metrics dashboards can reflect all or most requests per meter instrumentation.
- The trace backend stores only a sample of requests per the sampling policy.
- Do not expect every counter increment to have a corresponding trace.
- During incident investigation, sampling policies can prioritize errors, high latency, or specific operations depending on tracing implementation capabilities.

If using ObservationPredicate to exclude operations, the predicate can affect both metrics and tracing handlers for that Observation. Do not confuse predicates with trace samplers. One decides whether an Observation is created; the other decides whether a trace is recorded.

## Controlling Cardinality and Sensitive Data

Metrics and tracing tolerate cardinality differently. Traces can carry higher-detail span attributes than metrics, yet size, retention, and sensitive data still require control. Metrics should use low-cardinality dimensions.

Examples:

| Value | Metric tag | Span attribute or log |
|---|---|---|
| provider = bank-a | Appropriate if provider count is bounded | Usable |
| operation = authorize | Appropriate | Usable |
| payment.id = p-123 | Not appropriate | Use only if data policy permits |
| customer.email | Not appropriate | Should not be placed into telemetry |
| trace ID | Not appropriate as a metric tag | Usable as a correlation field in logs/traces |

Do not put passwords, access tokens, session cookies, card numbers, or raw request bodies into Observation metadata, baggage, span attributes, or logs. Data sent to a Collector/backend may be stored and accessed by multiple operational components.

## Verifying Integration Boundary by Boundary

You do not need to start with a massive tracing setup. You can verify each layer in order:

1. **Observation:** use SimpleMeterRegistry or a test handler to verify the operation creates expected meters and lifecycle callbacks.
2. **Metrics handler:** verify Timers/Counters are created from Observations.
3. **Tracing handler:** verify spans are created and have trace ID/span ID.
4. **Context propagation:** move the operation across an executor or reactive scheduler and confirm the child span keeps the right trace ID and parent.
5. **Network propagation:** call another service and verify request headers are injected/extracted per standard.
6. **Exporter:** verify the Collector or backend receives the expected signals.
7. **Log correlation:** verify logs across threads/services carry matching trace ID/span ID when MDC integration is enabled.

A context propagation test should cover both successful tasks and tasks throwing exceptions to verify context is restored/cleaned up after callback completion. For reactive tests, include a scheduler switch to ensure context does not rely on the current thread.

## Basic Observation Test Example

An independent metrics test can verify an Observation creates a Timer without a tracing backend:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import io.micrometer.core.instrument.Timer;
import io.micrometer.core.instrument.observation.DefaultMeterObservationHandler;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import org.junit.jupiter.api.Test;

class ObservationMetricsIntegrationTest {
    @Test
    void recordsObservationAsTimer() {
        SimpleMeterRegistry meters = new SimpleMeterRegistry();
        ObservationRegistry observations = ObservationRegistry.create();
        observations.observationConfig().observationHandler(
                DefaultMeterObservationHandler.builder(meters).build());

        Observation.createNotStarted("checkout.payment", observations)
                .lowCardinalityKeyValue("provider", "bank-a")
                .observe(() -> {
                    // Perform simulated operation.
                });

        Timer timer = meters.get("checkout.payment")
                .tag("provider", "bank-a")
                .tag("error", "none")
                .timer();

        assertThat(timer.count()).isEqualTo(1);
        meters.close();
    }
}
~~~

This test verifies only the Observation-to-metrics path. It does not prove the tracing bridge, context propagation, or exporter works. Those layers require separate tests for their respective boundaries.

## Common Integration Issues

| Symptom | Common cause | How to check |
|---|---|---|
| Metrics exist without traces | Missing tracing bridge/exporter, sampler drops spans, or tracing handler unconfigured | Check dependencies, ObservationRegistry, and sampling |
| Spans exist in first service but trace splits in next service | Trace context not injected/extracted or client not instrumented | Check traceparent and HTTP client instrumentation |
| Trace ID lost after submitting to executor | ThreadLocal not propagated to worker | Use Context Propagation/accessors or a configured executor |
| MDC empty after thread switch | Logging context not propagated | Check MDC accessor and context propagation |
| Baggage does not reach target service | Key not configured for propagation or unsupported by propagator | Check baggage configuration and headers |
| Metrics cardinality spikes | Trace ID, user ID, or baggage placed into metric tags | Switch back to low-cardinality key-values |
| Duplicate spans created | Auto-instrumentation and manual spans wrap the same operation | Check instrumentation boundaries and handlers |
| Traces missing in backend | Wrong exporter endpoint, protocol, TLS, or Collector pipeline | Check exporter logs and Collector receiver |
| Metrics missing when traces are sampled out | Confusing trace sampler with ObservationPredicate, or meter handler not running | Check each pipeline separately |

## Scope to Study Next

Once you understand the integration map, you can dive deeper in this order:

1. **Tracing model:** traces, spans, parent-child relationships, links, statuses, and events.
2. **Propagation:** W3C Trace Context, baggage, inject/extract, and trust boundaries.
3. **In-process context:** Observation.Scope, ThreadLocalAccessor, ContextSnapshot, and executors.
4. **Reactive context:** Reactor Context, scheduler switches, and context propagation modes.
5. **Sampling:** probability sampling, parent-based sampling, and error/latency-based policies where supported by the implementation.
6. **Export pipeline:** OTLP, Collector, retries, queues, TLS, authentication, and backends.
7. **Correlation:** linking metrics, traces, and logs without inflating cardinality or leaking data.

Each topic should be tested independently before combining them. When a trace is lost after an executor, do not tune the exporter before verifying context still exists on the worker. When spans exist yet do not appear in the backend, check the exporter and Collector. Breaking things down by boundary helps pinpoint the exact failing layer.

## Integration Checklist

- [ ] Distinguished Metrics, Observation, and Tracing.
- [ ] Identified which auto-instrumentation is active.
- [ ] Added manual instrumentation only for unmeasured operations or distinct boundaries.
- [ ] Selected one tracing bridge and exporter compatible with the Spring Boot version.
- [ ] Configured metrics and trace exports separately with the right endpoints and protocols.
- [ ] Trace context is injected/extracted over the network using standard propagators.
- [ ] Context is propagated properly across executor and reactive boundaries.
- [ ] Scopes/ThreadLocals are closed or restored after tasks.
- [ ] Baggage and span attributes contain no secrets or sensitive data.
- [ ] Metric tags use only low-cardinality values.
- [ ] Trace sampling is kept distinct from ObservationPredicate and the metrics pipeline.
- [ ] Tested metrics, tracing, context propagation, and exporters separately.

## References

- [Micrometer Tracing Reference](https://docs.micrometer.io/tracing/reference/)
- [Micrometer Context Propagation Reference](https://docs.micrometer.io/context-propagation/reference/)
- [Micrometer Observation Reference](https://docs.micrometer.io/micrometer/reference/observation.html)
- [Spring Boot Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html)
- [W3C Trace Context](https://www.w3.org/TR/trace-context/)

Micrometer Observation is the common instrumentation point; metrics and tracing are two ways of processing signals from that point. A tracing bridge connects the tracing API to an implementation, an exporter sends spans to a backend, and context propagation preserves links when execution moves across threads, reactive schedulers, or other services. Understanding each boundary helps you choose the right dependencies, configuration, and tests before going deep into tracing or propagation.
