# Production Profile with Appropriate Sampling

> **Chapter:** Environment Configuration  
> **Module scope:** `SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY` — using Spring Modulith to document application module boundaries and observe interactions in a Spring Boot application.  
> **Goal:** Configure a **production** environment capable of monitoring the module graph, Actuator, event metrics, tracing, and context propagation while keeping telemetry collection costs under control.

## 1. Real-World Scenario: Why Does Production Need Sampling?

Suppose a retail system built with Spring Boot is organized into the application modules `order`, `inventory`, `payment`, and `notification`. Spring Modulith describes module boundaries, verifies dependencies, and helps observe interactions between them. When the application runs, operations engineers want to know: which modules an order-confirmation request traverses, which listener receives an event, where latency occurs, and where errors originate.

In development, recording nearly every trace is useful because traffic is low. Production may handle thousands of requests per second; exporting every span incurs extra CPU, network, storage, and tracing backend costs. **Sampling** selects a subset of traces to export, preserving diagnostic capability while bounding resource usage.

Do not conflate the three observability signals:

| Data Source | Question Answered | Directly Reduced by `management.tracing.sampling.probability`? |
|---|---|---|
| **Metrics** (Micrometer/Actuator, counters, timers, histograms) | How many events were published, error rate, p95/p99 latency, growing backlog? | **No.** Trace sampling does not alter metric recording; meters and backends still must be configured properly |
| **Traces** (request and module-interaction spans) | Which modules did a specific execution traverse, and how long did each step take? | **Yes.** The sampling rate governs which traces/spans are recorded and exported |
| **Logs** (application logs with `traceId`, `eventId`) | What error occurred, which business IDs were involved, when did the action happen? | **Not automatically.** Log levels, masking, and logging policies determine log volume |

A system sampling 5% of traces can still collect counters and histograms for **all** requests unless instrumentation explicitly filters metrics. Production SLOs and alerts should therefore rely primarily on full metrics; traces serve to inspect sampled executions.

**Learning outcomes:** after this lesson, you will be able to design a dedicated production profile, choose sampling based on traffic and risk, export traces over OTLP, secure Actuator endpoints, inspect Spring Modulith spans, recognize where traces lose correlation under async execution, and re-evaluate sampling using operational telemetry.

## 2. What Sampling Is and Is Not

In tracing, each request or business flow can form a **trace** composed of multiple **spans**: HTTP server spans, DB spans, and application module interaction spans. With probabilistic sampling at the start of a flow (*head-based sampling*), the decision to keep or drop a trace is typically made early, when the root span starts.

Example:

```text
User -> HTTP /orders/42/confirm
                 |
                 v
       TraceId = 7cf...    Root span: HTTP server
          /      |      \
         v       v       v
     order   inventory   payment
       |        |          |
       +---- event listener |
                  |
             notification

  Sampling: keep this trace?  YES => spans can be exported
                              NO  => insufficient spans to investigate in tracing backend
```

Suppose a request produces 12 spans. Choosing to keep **10% of traces** aims statistically to select roughly one out of every ten **eligible root traces**, and child spans generally inherit their parent's decision. A 10% rate does **not** mean each span is independently sampled at 10% or that strictly every 10th request is recorded.

Distinguish these concepts:

- **Head-based / probability sampling:** decides early with low overhead and simple management; the downside is that rare errors or very slow requests may not be selected.
- **Parent-based sampling:** a service typically honors the sampling decision carried in the incoming upstream trace context to avoid broken distributed traces across services. A service's configured rate therefore may not match its observed effective rate when handling traffic from multiple sources.
- **Tail-based sampling:** the collector/backend decides after seeing execution details of the trace, allowing prioritization of errors or slow requests. It requires memory and a buffering window, and **all spans must reach the collector** before a decision is made.
- **Filtering:** drops telemetry by endpoint/span type or explicit policy; not the same mechanism as probabilistic sampling.

Setting `management.tracing.sampling.probability: 0.1` in Spring Boot configures head-based sampling probability at the application side. If the application has already **dropped spans at the source**, a downstream collector cannot "recover" spans to sample by latency; true tail sampling requires designing the sampling architecture end-to-end from source to collector.

### Traffic-Based Cost Estimation Example

Assume the application handles **100 requests/second**, each request produces an average of **12 spans**, runs 24 hours a day, and each request initiates one independent root trace.

| Sampling Probability | Expected Traces per Day | Expected Spans per Day |
|---|---:|---:|
| 100% (`1.0`) | 8,640,000 | 103,680,000 |
| 10% (`0.1`) | 864,000 | 10,368,000 |
| 5% (`0.05`) | 432,000 | 5,184,000 |
| 1% (`0.01`) | 86,400 | 1,036,800 |

Planning formulas:

\[
\text{Traces/day} \approx \text{requests/sec} \times 86\,400 \times p
\]

\[
\text{Spans/day} \approx \text{traces/day} \times \text{spans/trace}
\]

In practice, async listeners, scheduled jobs, incoming parent contexts, batch processing, and uneven traffic cause real numbers to diverge from estimates. Always measure **successfully exported** spans/traces and actual backend ingest costs. Sampling controls **observability granularity**, not load testing or application resource limits.

## 3. Choosing Sampling Rates Across Profiles

Use `local`, `test`, `staging`, and `production` profiles to tune telemetry for each environment's purpose:

| Environment | Suggested Starting Trace Rate | Purpose | Accompanying Conditions |
|---|---|---|---|
| `local` | `1.0` | Inspect full module flows, convenient debugging | Test data, low traffic |
| `test` | `1.0` or in-memory tracing | Verify span linkage and context propagation | No real collector dependency during unit tests |
| `staging` | `0.5`–`1.0` depending on load | Integration and deployment verification | Monitor test load and storage limits |
| `production` | Start around `0.05` or `0.1`, then tune | Balance investigation capability and cost | Based on traffic, SLOs, rare errors, capacity, and telemetry budget |

These rates are **starting suggestions**, not mandatory Spring Modulith defaults or universal industry standards. Systems with low volume and critical events may need higher rates; high-throughput systems may need lower rates combined with collector-side filtering. Establish **approval thresholds** and a dedicated tuning workflow for production.

Base rate selection on:

1. **Actual traffic:** requests/second, events/second, total spans exported per day, peak hours.
2. **Trace size:** a single request can produce 5 or 100 spans depending on architecture; request count alone is insufficient.
3. **Failure characteristics:** ultra-rare errors may not show up under low random sampling.
4. **Investigation goals:** do you need individual request traces, module boundary analysis, or overall latency trends?
5. **Resource limits:** CPU, network, exporter queues, collectors, retention, and backend spend.
6. **Security requirements:** span attributes can hold sensitive data; lowering sampling **does not replace** redacting protected data.

A sound practice is starting with a controlled rate, measuring collected telemetry, and tuning based on **observed data**. Never leave 100% tracing enabled in production indefinitely simply because a single trace is missing during debugging.

## 4. Configuring Spring Boot by Profile

Spring Boot lets you keep shared defaults in `application.yml` and environment settings in `application-{profile}.yml`. When the `production` profile is active, production settings apply according to Spring Boot's property source precedence. Environment variables or deployment arguments can override profile values.

Example logical layout:

```text
src/main/resources/
  application.yml
  application-local.yml
  application-staging.yml
  application-production.yml
```

### 4.1. `application.yml`: Shared Configuration

```yaml
spring:
  application:
    name: shop-modulith

management:
  endpoints:
    web:
      exposure:
        include: "health,info"
  endpoint:
    health:
      probes:
        enabled: true
      show-details: never
  metrics:
    tags:
      application: ${spring.application.name}
```

This example does not publicly expose all Actuator endpoints. Which endpoints to open depends on monitoring infrastructure and authorization. `management.endpoint.health.show-details: never` prevents leaking internal component details via the health endpoint when fine-grained access control is absent.

### 4.2. `application-local.yml`: Detailed Local Observability

```yaml
management:
  tracing:
    sampling:
      probability: 1.0
  endpoints:
    web:
      exposure:
        include: "health,info,metrics,prometheus"
```

Use the `local` profile in environments with synthetic data. `probability: 1.0` instructs sampling to retain all eligible root traces in the service, though a working exporter and receptive backend are still required to view those traces.

### 4.3. `application-production.yml`: Production-Appropriate Sampling

Illustrative example for **Spring Boot 3.x with Micrometer Tracing and the OTLP exporter**. Verify property names against the Spring Boot and Spring Modulith versions in your project's BOM before applying to another branch:

```yaml
management:
  tracing:
    sampling:
      probability: ${TRACING_SAMPLE_RATE:0.10}

  otlp:
    tracing:
      endpoint: ${OTLP_TRACES_ENDPOINT:http://otel-collector:4318/v1/traces}

  endpoints:
    web:
      exposure:
        include: "health,info,prometheus"

  endpoint:
    health:
      probes:
        enabled: true
      show-details: never

  metrics:
    tags:
      application: ${spring.application.name}
      environment: production
```

Meaning of each setting:

| Property | Role |
|---|---|
| `management.tracing.sampling.probability` | Probability of keeping a root trace, valued between `0.0` and `1.0` |
| `${TRACING_SAMPLE_RATE:0.10}` | Defaults to 10%, letting operators configure via environment |
| `management.otlp.tracing.endpoint` | Collector OTLP HTTP trace ingest URL; this example uses `/v1/traces` |
| `management.endpoints.web.exposure.include` | Exposes only the Actuator endpoints needed |
| `management.endpoint.health.probes.enabled` | Enables health probe groups for liveness/readiness infrastructure integration |
| `management.metrics.tags.*` | Attaches low-cardinality tags distinguishing application/environment in metrics |

The `environment: production` line is a metric tag inside the **production profile file**, not a directive activating the profile. Never put `spring.profiles.active: production` inside `application-production.yml`; active profiles must be supplied externally (or from an appropriate shared source). Deployment example:

```bash
SPRING_PROFILES_ACTIVE=production
TRACING_SAMPLE_RATE=0.10
OTLP_TRACES_ENDPOINT=http://otel-collector:4318/v1/traces
```

This illustrates **environment variables**, not a script intended to run verbatim in every shell. In Kubernetes, Docker Compose, systemd, or CI/CD systems, declare them in the respective environment configuration. To adjust sampling per situation, set `TRACING_SAMPLE_RATE=0.05` in deployment config and perform a rolling restart; do not assume changing an environment variable immediately affects a running JVM.

> Compatibility note: the Spring Boot ecosystem can change exporter property configurations across versions. The key `management.otlp.tracing.endpoint` applies to the Boot 3.x configuration model shown here; for another branch, consult the official documentation rather than copying properties and assuming the exporter sends traces.

### 4.4. Precedence Rules and Operational Risks

If production YAML sets `0.10` while the environment variable `TRACING_SAMPLE_RATE=0.05` is supplied, the effective sampling rate becomes `0.05` via the placeholder. This allows environment-level tuning without repackaging the application.

Avoid these configuration mistakes:

- Accidentally activating `local` and `production` simultaneously, leaving sampling dependent on unintended property precedence.
- Hardcoding sensitive collector hostnames, credentials, or internal endpoints in docs or logs. Addresses shown here are placeholder deployment hostnames.
- Setting `0.0` thinking Actuator metrics will also turn off. Only trace sampling is directly affected.
- Setting `1.0` to "catch every production error" without estimating cost and collector ingest capacity.
- Exposing `env`, `configprops`, `loggers`, `heapdump`, or wildcard `*` Actuator endpoints over public networks without proper access controls.

## 5. Required Observability Dependencies

Gradle Kotlin DSL example for a Spring Boot 3.x / Spring Modulith application using a compatible BOM:

```kotlin
dependencies {
    implementation("org.springframework.modulith:spring-modulith-starter-observability")
    implementation("org.springframework.boot:spring-boot-starter-actuator")

    implementation("io.micrometer:micrometer-tracing-bridge-otel")
    runtimeOnly("io.opentelemetry:opentelemetry-exporter-otlp")

    runtimeOnly("io.micrometer:micrometer-registry-prometheus")
}
```

Spring Boot / Spring Modulith BOMs manage versions; do not mix incompatible artifact releases manually. Depending on starters and versions, some dependencies may already be pulled in transitively. Inspect your project's dependency graph to avoid duplicate exporters/bridges; the snippet above illustrates **necessary roles**, not a claim that every application must declare those exact artifacts.

Typical telemetry flow:

```mermaid
flowchart LR
    A[Spring Boot Application] --> B[Spring Modulith Observability]
    B --> C[Micrometer Observation]
    C --> D[Micrometer Tracing bridge]
    D --> E[OTLP exporter]
    E --> F[OpenTelemetry Collector]
    F --> G[Tracing backend]
    C --> H[Micrometer Metrics]
    H --> I[Actuator /prometheus]
    I --> J[Prometheus]
    J --> K[Grafana]
```

**Key point:** trace sampling throttles the tracing branch, whereas the metrics branch continues recording data as long as instrumentation and the registry remain active. The module graph is derived from **source code structure**; production sampling does not erase static dependencies in module documentation. Boundary verification via `ApplicationModules.verify()` or module tests likewise does not depend on the trace sampling rate.

In complex systems, beyond traces and metrics, you still need logs containing correlation identifiers to track events omitted from the trace sample.

## 6. Observing Application Module Interactions Under Sampling

Spring Modulith identifies **application modules** via package structure and describes their dependencies. With the observability starter, instrumented interactions can emit observations/spans identifying the originating module, target module, and execution duration. Many Spring Modulith versions also provide **event publication metrics** for monitoring published events.

Example business flow:

```text
HTTP request: POST /orders
       |
       v
+----------------------+
| Application module   |
| order                |
| confirmOrder()       |
+----------------------+
       |
       | OrderConfirmed event
       v
+----------------------+
| Application module   |
| inventory            |
| @ApplicationModule   |
| Listener             |
+----------------------+
       |
       v
  Reserve inventory
```

In the module graph, `inventory` is allowed to depend on the public API of `order` to receive events. At runtime:

- **Module graph** shows **which relationships are designed/permitted**, not whether events actually processed in production.
- **Published-event counter** shows **how many events were published**, not whether the corresponding listener completed.
- **Module interaction spans** show which modules a sampled trace traversed and the timings involved; if a trace is not sampled, the backend will not hold that full span chain.
- **Application-defined business timers/counters** can capture listener outcomes, errors, queueing delays, and backlogs with much broader coverage than tracing.

Available capabilities and meter names can vary across Spring Modulith releases. When building dashboards, inspect `/actuator/metrics` in an authorized environment or check Prometheus output to **confirm actual meter names** before relying on them; never guess names from package names.

### Sampling and Reliability of Architectural Decisions

Suppose production publishes 10,000 `OrderConfirmed` events in an hour. With 10% trace sampling, the tracing backend only holds retained traces. You cannot treat "900 successful traces out of 1,000 collected" as the success rate of **all 10,000 events** without accounting for how samples were chosen, which events had traces, and non-uniform processing.

To monitor business outcomes, maintain independent metrics:

| Signal | Reasonable Source | Affected When Trace Sampling Drops? |
|---|---|---|
| `events_published_total` | Publish counter, or equivalent Spring Modulith meter | Not directly |
| `events_handled_total{outcome=...}` | Counter at listener / registry | Not directly |
| `event_handle_duration` | Micrometer `Timer` in handler | Not directly |
| `event_publish_to_start` | Timer measuring event age at listener start | Not directly |
| `event_outstanding` | Gauge/query on Event Publication Registry | Not directly |
| `order → inventory` module tracing spans | Micrometer Tracing + exporter | Yes |

The `events_*` names here are **descriptive placeholders**, not a guarantee that Spring Modulith creates all of them automatically. When defining custom meters, use stable names, consistent units, and verify actual Prometheus output; for instance, `app.module.event.handle.duration` typically exports as `app_module_event_handle_duration_seconds_*` in Prometheus (exact names depend on meter type, exporter, and configuration).

### Module Boundaries Still Need Independent Verification

Sampling **does not** replace documentation generation and structural verification. Run `ApplicationModules.of(Application.class).verify()` or Spring Modulith tests in CI to detect illegal dependencies, and emit the module graph as part of documentation. In production, spans can be absent due to sampling; thus "no edge seen in traces" cannot justify concluding "two modules have no dependency."

## 7. Asynchronous Execution: Sampling, Event Metrics, and Context Propagation

A prominent characteristic of Spring Modulith is that events are often processed after the originating transaction, on a different thread. `@ApplicationModuleListener` is a convenient integrated listener declaration combining transactional event listening and async execution in a dedicated transaction.

```java
package com.example.shop.inventory;

import com.example.shop.order.OrderConfirmed;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class InventoryEventListener {

    private final InventoryService inventory;

    InventoryEventListener(InventoryService inventory) {
        this.inventory = inventory;
    }

    @ApplicationModuleListener
    void on(OrderConfirmed event) {
        inventory.reserveOnce(event.eventId(), event.orderId());
    }
}
```

`reserveOnce` is an illustrative business API that must be implemented **idempotently** keyed by `eventId`: a listener can receive the same event again during failure recovery. A publication that already executed before the app stopped prior to registry completion marking can be replayed; trace sampling does not alter this idempotency requirement.

If tracing context does not cross the executor boundary, publisher and listener may get separate traces or the listener may lack a trace ID. This can **look like** "trace missing due to sampling" when it is actually **context loss across thread boundaries**.

### Configuring a Context-Propagating Executor

Spring Framework 6.1+ supports `ContextPropagatingTaskDecorator`; use versions compatible with Spring Boot and Micrometer Context Propagation. In real applications, explicitly select which executor runs `@Async` tasks and monitor queue depth, thread counts, and rejections.

```java
package com.example.shop.config;

import java.util.concurrent.Executor;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.support.ContextPropagatingTaskDecorator;
import org.springframework.scheduling.annotation.AsyncConfigurer;
import org.springframework.scheduling.annotation.EnableAsync;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
@EnableAsync
public class AsyncModuleConfig implements AsyncConfigurer {

    @Bean
    public ThreadPoolTaskExecutor moduleEventExecutor() {
        ThreadPoolTaskExecutor pool = new ThreadPoolTaskExecutor();
        pool.setCorePoolSize(4);
        pool.setMaxPoolSize(8);
        pool.setQueueCapacity(200);
        pool.setThreadNamePrefix("module-events-");
        pool.setTaskDecorator(new ContextPropagatingTaskDecorator());
        pool.initialize();
        return pool;
    }

    @Override
    public Executor getAsyncExecutor() {
        return moduleEventExecutor();
    }
}
```

The snippet assumes this is the default executor for `@Async` work to be observed. In projects with multiple executors, integrate with your actual configuration and verify Spring uses it. `ContextPropagatingTaskDecorator` propagates contexts registered with Micrometer/Spring; it **does not automatically carry arbitrary `ThreadLocal` values, resurrect spans from dropped traces**, or preserve request context across application restarts.

### Sampling Decisions When Handlers Run Async

When a trace is sampled at the publisher, context propagation links the listener to the root trace so the backend shows cross-module interaction. When dropped at the publisher, preserving context typically keeps the decision not to export spans. For events retried after a restart, the previous request's in-memory context is gone; carry a durable **`eventId`/`correlationId`** in the payload or metadata to correlate logs and business state rather than relying solely on `traceId`.

Separate business milestones clearly:

```text
t_publish: order calls publishEvent(...)
t_commit: source transaction commits
t_handle_start: inventory listener starts
t_handle_end: inventory listener finishes
```

Emit `publish_to_start` and `handle_duration` metrics directly inside the listener to measure latency even when traces are unsampled. Example helper:

```java
Duration age = Duration.between(event.publishedAt(), clock.instant());

if (!age.isNegative()) {
    metrics.timer(
        "app.module.event.publish_to_start",
        "event", "OrderConfirmed",
        "listener", "InventoryEventListener"
    ).record(age);
} else {
    metrics.counter(
        "app.module.event.clock_anomaly",
        "event", "OrderConfirmed"
    ).increment();
}
```

The example assumes `OrderConfirmed` exposes an `Instant publishedAt` field populated right before `publishEvent`, and `Clock clock` and `MeterRegistry metrics` are injected. This age **includes the source transaction duration**, not purely executor queue time. The `Timer` records only when the handler **starts**; a stuck event that never runs will not show up in the timer, so also measure the **count and age of incomplete Event Publication Registry entries**.

### When Should You Monitor the Registry?

Spring Modulith's Event Publication Registry tracks incomplete transactional event listener publications and supports recovery depending on store/version configuration. It is a strong signal for identifying slow or failing events, especially under low sampling.

For applications requiring restart recovery, choosing a persistent store (JDBC/JPA or another version-supported option) is mandatory. Never assume `@ApplicationModuleListener` alone makes events durable; test registry configuration and real retry behavior.

Production monitoring recommendations:

- Outstanding publications and age of the oldest entry.
- Failed, in-progress, completed publication counts, and retry attempts (per your version's API/states).
- `publish_to_start` and `handle_duration` timers tagged with bounded event/listener values.
- Active executor tasks, queue depth, rejected tasks, and post-crash recovery behavior.

**Rule of thumb:** reducing trace sampling must never reduce visibility into failed or stuck events. Those cases require enough metrics, logs, and registry signals to alert even when an event's trace is not sampled.

## 8. Choosing Sampling Rates When Investigating Rare Errors

With 1% head-based sampling and errors occurring in 0.01% of requests, long intervals may pass without any **error trace** even while metrics record failures. Error detection must never rely solely on trace sampling.

Three common strategies exist:

| Strategy | Usage | Trade-off |
|---|---|---|
| **Fixed application probability** | `management.tracing.sampling.probability` in production | Simple, predictable cost; may miss rare errors |
| **Route/flow prioritization before decision** | Advanced library-specific samplers prioritizing critical flows | Requires governance, parent-context consistency, avoiding sampling bias |
| **Collector tail sampling** | Collector buffers briefly and keeps error/slow traces | Must ingest enough initial spans; increases collector memory/processing cost |

With tail sampling, you cannot drop 99% of traces at the application and expect the collector to "re-select" missing error traces. Design the trace pipeline end-to-end considering traffic and collector capacity. When tracing a specific event, logs with `eventId` and registry records remain the primary proof of occurrence and outcome.

Decision guidelines:

- Temporarily raise sampling on a **small deployment slice or narrow diagnostic route** under a cost-control process.
- Prioritize complete metrics for SLOs, business errors, and alerting; use sampled traces strictly for root-cause analysis.
- Design `span.name` and attributes around modules/operations; never put order IDs or personal data into span names.
- Align sampling across entry services and downstream services to prevent broken traces. With incoming W3C `traceparent`, understand whether the tracer honors the upstream sampled flag.
- Monitor exporter dropped spans and collector rejected spans to distinguish **sampling** from **telemetry pipeline failure**.

### Cardinality Warning

Metric tags like `module=inventory`, `event=OrderConfirmed`, and `listener=InventoryEventListener` have bounded cardinality and remain manageable. Values such as `orderId=...`, `eventId=...`, `customerEmail=...`, and `traceId=...` vary widely and blow up metric time series. Keep them in logs or trace attributes **after applying data-protection rules**; never add them as metric labels.

Trace sampling does not shrink metric series explosion if you attach high-cardinality tags. Proper sampling must always pair with strict tag/attribute discipline.

## 9. Securing Actuator and Telemetry in Production

Merely enabling tracing and Actuator is not safe enough for production. Apply these protective layers:

**Network and authentication.** Restrict `/actuator/prometheus` to Prometheus/agents inside the monitoring network via network policies, ingress rules, or firewalls; never expose all management endpoints publicly. With Spring Security, use a `SecurityFilterChain` protecting specifically permitted Actuator endpoints. A separate management port aids operations, yet still requires real network access controls—never treat "a different port" as authentication.

**Transport and secrets.** When collectors/agents sit outside the trust boundary, use TLS/mTLS or infrastructure-level exporter auth. Store tokens/credentials in secret management; never hardcode them in `application-production.yml` or print auth headers in logs.

**Telemetry content.** Spans can capture URLs, query parameters, SQL statements, or exception details. Apply masking/redaction policies supported by your instrumentation libraries. Never attach user data or raw event payloads to module span attributes merely for search convenience.

**Traffic control and exporter failures.** Exporting usually runs asynchronously with dedicated queues/batches. When the collector slows down or disconnects, enforce timeouts, queue/memory bounds, and drop policies so business traffic is never blocked. Track created, exported, dropped, and backend-rejected spans (exact meter names depend on the exporter).

**Log protection.** When trace sampling is low, engineers often raise log levels to debug. Control `DEBUG`/`TRACE` scope, duration, retention, and sensitive data; avoid logging full HTTP bodies, SQL bind values, or raw event payloads in production.

**Dashboard accuracy.** If the collector drops spans, a dip in trace volume does not mean traffic dropped or errors disappeared. Always cross-check business metrics, exported trace counts, and telemetry pipeline health.

## 10. Verifying the Profile Before Deployment

A valid production profile satisfies three conditions simultaneously: **configuration takes effect**, **telemetry is actually exported**, and **observed data aids diagnosis**. Reading a YAML file or seeing the app boot only verifies part of this.

### 10.1. Testing Properties and Precedence

Example verifying the application honors an environment override for the production sampling rate (using Spring Boot Test, JUnit 5, and AssertJ):

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.core.env.Environment;
import org.springframework.test.context.ActiveProfiles;

@SpringBootTest(properties = "TRACING_SAMPLE_RATE=0.05")
@ActiveProfiles("production")
class ProductionObservabilityProfileTest {

    @Autowired
    Environment environment;

    @Test
    void usesProductionSampleRateOverride() {
        Double probability = environment.getProperty(
            "management.tracing.sampling.probability", Double.class);

        assertThat(probability).isEqualTo(0.05);
    }
}
```

This tests **property resolution**, not whether the tracer/exporter actually consumes that value. If the application defines a custom `Sampler` bean overriding default sampling, verify the sampler bean and resulting traces in integration tests. Additional tests should confirm no local profile is active alongside production, Actuator exposure matches policy, and telemetry backends can ingest spans.

### 10.2. Verifying the Trace Path

In a test environment with an `order → inventory` flow and synthetic data:

1. Start the app with the `staging` profile and a controlled high sampling rate during testing (for instance `1.0`).
2. Send several requests generating `OrderConfirmed`, and inspect HTTP spans, module interaction spans, and listener spans in the tracing backend if corresponding instrumentation is active.
3. Confirm key spans have clear names without sensitive data. Correlate the same `eventId` in structured logs and the Event Publication Registry state.
4. Repeat with `TRACING_SAMPLE_RATE=0.10`; send **many** independent root requests and measure the exported/ingested trace ratio. Results will fluctuate probabilistically and also reflect upstream decisions, exporter drops, retention, and non-HTTP trace sources.
5. Test async execution on the thread executor; verify expected trace/context linkage or correlation IDs. Separately test listener recovery after restart.
6. Disconnect the collector or point to a mock failing endpoint in a test environment; observe exporter errors, queue/drops, and confirm business execution keeps working as designed.

If `p=0.10` across 1,000 independent root traces, the expected count is around 100—**not strictly 100**. Never conclude sampling is broken from a handful of requests. Separate "selected by sampler," "successfully exported," and "ingested/displayed by backend" when instrumented.

### 10.3. Verifying Actuator and Prometheus

In an environment authorized to reach management endpoints, check:

```http
GET /actuator/health
GET /actuator/prometheus
```

`/actuator/prometheus` exists only when the Prometheus registry is configured and the endpoint is exposed. If it returns `404`, check dependencies, exposure settings, or custom paths; if `401/403`, check auth/access policies. Never solve this by setting `include: "*"` in production.

Example custom Micrometer `Timer`:

```java
Timer.builder("app.module.event.handle.duration")
    .tag("module", "inventory")
    .tag("listener", "InventoryEventListener")
    .publishPercentileHistogram()
    .register(meterRegistry)
    .record(Duration.ofMillis(120));
```

In real code, pass the **measured handler duration** to `.record(...)`, not a hardcoded `120 ms` as shown here. With histograms enabled, Prometheus typically exposes `_bucket`, `_count`, and `_sum` series queryable like:

```promql
histogram_quantile(
  0.95,
  sum by (le, module) (
    rate(app_module_event_handle_duration_seconds_bucket[10m])
  )
)
```

This PromQL query illustrates the custom meter above. Use it only if your exporter actually emits histogram buckets with a `module` label; adjust names and labels to match real exported series. **Never use p95 computed from sampled spans as a substitute for full-traffic p95** in SLOs.

### 10.4. Configuration Test Matrix

| Scenario | Setup | Expected |
|---|---|---|
| Production default | Activate only `production`, no rate override | Effective sampling property is `0.10` |
| Deployment override | `TRACING_SAMPLE_RATE=0.05` | Effective property is `0.05` |
| Local profile | Activate only `local` | Effective sampling property is `1.0` |
| Invalid rate | Supply negative, `> 1.0`, or non-numeric string | Rejected / fails startup or caught by deployment validation; never silently accepted |
| Collector healthy | Exporter has valid endpoint and credentials | Backend receives a subset of traces with valid trace context |
| Collector unavailable | Block exporter connectivity in test environment | Errors/drops observed; business flow does not block on exporter success |
| HTTP request → async listener | Event published, executor uses task decorator | Correlation/trace context preserved; event metrics remain intact |
| Event recovery after restart | Persistent registry and idempotent listener | Safely reprocessed; traceable via `eventId` even if original trace is gone |
| Latency dashboard | Low sampling, Timer meters active | Histograms/counts continue reflecting measured executions |
| Actuator outside monitoring zone | Access attempted from unauthorized network | Internal endpoints unreachable |
| Sensitive data handling | Send synthetic request with fields requiring masking | Spans/logs/metrics omit redacted fields |

Sampling properties accept `0.0..1.0`; how Spring Boot/tracers react to out-of-range values depends on version and API, so enforce **deployment pipeline validation** before applying production changes. Organizational rules might require `0.01 ≤ p ≤ 0.20`, with temporary exceptions allowed under an approved incident process.

## 11. Production Dashboards and Alerting

A Spring Modulith application dashboard should combine three perspectives:

| Group | Example Panels | Question |
|---|---|---|
| Business health | Throughput, error rate, latency per endpoint/module | Are current features meeting SLOs? |
| Event flow | Events published, handled success/failure, outstanding, oldest publication age | Which module publishes faster than it consumes? Are events stuck? |
| Tracing pipeline | Trace export rate, collector errors/drops, traces per request, active sampling config | Is telemetry still sufficient for diagnosis? |

Before designing dashboards, identify built-in meters provided by your Spring Modulith version alongside custom business meters. For instance, a published-event metric **is not enough** to confirm successful handling; add listener or registry timers/counters.

### When to Alert?

Set thresholds from business requirements and baseline measurements. Examples:

- p95 `OrderConfirmed` delay from publish to handler start exceeds **2 seconds** over a 10-minute window with meaningful event volume.
- Outstanding publications climb steadily and the oldest publication age exceeds **60 seconds**.
- Handle failures spike over 5 minutes, or repeated retries occur for the same event type.
- Collector export failures or rejected spans jump abnormally above baseline.
- Published events keep rising while successful completions drop; investigate executor/registry health.

These figures are **illustrative discussion thresholds**, not Spring Modulith defaults. Tune them to your SLAs, business transactions, and real concurrency.

In particular, **never treat a drop in trace count as a sign of fewer application errors**: sampling may have changed `0.10 → 0.01`, the collector may be overloaded, or context propagation may have broken.

## 12. Safe Procedure for Changing Sampling Rates

Every production sampling change should have a clear objective and rollback criteria:

1. **Measure baseline:** throughput, average spans/trace, spans ingested per second, storage cost, exporter failures, CPU, GC, and application latency.
2. **Define the goal:** for example, improve visibility into a rare transaction flow or reduce over-budget trace volume. Decide whether metrics, traces, or logs solve the problem.
3. **Estimate impact:** apply the formula from Section 2 and add headroom for peak traffic, batch jobs, and variance in spans/trace.
4. **Roll out in stages:** update `TRACING_SAMPLE_RATE` on a controlled scope and perform a rolling restart if required by deployment. Verify the effective value.
5. **Reconcile:** compare spans sent by exporters, received by collectors, ingested by storage, and resource usage; business metrics must not disappear due to reduced tracing.
6. **Evaluate quality:** do operators still have enough representative traces for critical flows, are rare incidents caught by metrics/logs, and do async traces preserve context?
7. **Document and revert if needed:** update the runbook, log who decided and why; if the collector saturates or diagnostic visibility degrades, roll back to the prior rate per procedure.

For example, raising sampling from `0.05` to `0.20` **roughly quadruples** expected trace volume if other factors stay constant. This can heavily impact backends, so verify capacity even when application request rates remain flat.

Never adjust sampling by editing packaged JARs directly or exposing unguarded endpoints to mutate properties. In multi-tenant or multi-service systems, specify clearly which service serves as the sampling root, which services honor upstream `traceparent`, and which exporter is authoritative.

## 13. Common Issues and Root-Cause Analysis

| Symptom | Likely Causes to Check | Remediation |
|---|---|---|
| Zero traces despite active `production` profile | Missing tracing bridge/exporter, wrong endpoint, network error, `p=0.0`, unsampled parent context | Check dependencies and config, test with a controlled higher rate, inspect exporter/collector logs |
| Fewer traces than expected rate | Statistical variance, upstream parent-based sampling, exporter drops, non-HTTP trace origins | Measure across many independent root requests; audit sampler/exporter/collector |
| Metrics exist but traces are empty | Low sampling, exporter failure, or missing tracing implementation | Separate metric registry from tracing pipeline; verify outputs independently |
| HTTP spans appear, module spans missing | Spring Modulith observability inactive, interaction uninstrumented, context lost | Check starter, instrumentation points, and spans supported in your version |
| Listener has different `traceId` than publisher | Async executor lacks context propagation or event retried after restart | Check decorator, trace context, and durable correlation IDs |
| Event missing `publish_to_start` samples | Event never reached handler, rolled back, or listener disabled | Check transactions, outstanding publications, and handler registration |
| Traces look normal but backend fills up fast | High sampling/traffic/spans-per-trace, excessive attributes, long retention | Trim detail at source, adjust rate/retention, restrict attributes |
| Actuator `/prometheus` returns 404 | Missing registry or endpoint not exposed | Add dependency, verify configuration and security |
| Actuator `/prometheus` returns 403 | Monitoring client lacks permissions | Grant proper network/account access without opening publicly |
| SLO p95 shifts after lowering sampling | Computing p95 from sampled spans or changed metric instrumentation | Switch SLOs to full histogram/timer metrics and verify series |

### Case Analysis

**Scenario A:** Production runs at 0.05 sampling and 500 events/second. The `OrderConfirmed` counter rises steadily, yet the backlog metric climbs quickly; the tracing backend has too few listener spans to diagnose. Do not immediately switch all traffic to `p=1.0`. Inspect publication status, executor queues, listener errors, and business timers first; then raise sampling within a bounded scope if detailed traces are still needed.

**Scenario B:** After a release, the tracing backend stops receiving new spans while `/actuator/prometheus` still shows HTTP metrics and event counters; users report no errors. Check the exporter URL, authentication, connectivity to the collector, or whether sampling was reset to `0.0`. This is a telemetry pipeline failure; do not infer that the application stopped receiving traffic.

**Scenario C:** An event is reprocessed after a restart. Logs show `eventId` before and after the restart with different trace IDs. This can be normal: in-memory context was lost and the retry starts a new trace. If the registry reported the event incomplete, operators can link attempts via `eventId`; logs and registry data should suffice to explain the business timeline.

## 14. Practice Exercises and Completion Criteria

### Exercise 1 — Production Configuration

In a Spring Boot application with `order`, `inventory`, and `payment` modules, create a `production` profile with default trace sampling `0.10`, OTLP export via a collector, and only the Actuator endpoints required for operations. Use an environment variable to change sampling to `0.05` without modifying source code. Verify the effective profile setting with a test or authorized configuration check.

### Exercise 2 — Observing an Asynchronous Event

Create an `OrderConfirmed(eventId, orderId, publishedAt)` event and a listener annotated with `@ApplicationModuleListener`. Add a `publish_to_start` timer, a handling-duration timer, and an outstanding metric from the Event Publication Registry if supported by your version. Inspect trace context when the listener runs on another thread and when the event is retried after a restart.

### Exercise 3 — Choosing a Rate Based on Budget

The system averages 200 requests/second, 15 spans per trace, and has an ingest budget of at most 15 million spans/day. Assume one root trace per request and uniform average trace size. Compute the approximate maximum rate:

\[
p_{\max} \approx \frac{15\,000\,000}{200 \times 86\,400 \times 15} \approx 0.058
\]

A 5% rate is a reasonable starting point **under these assumptions**; leave headroom for peak hours and other span sources before running in production. Explain why, even within a 5% budget, the system still needs error and backlog metrics independent of sampling.

### Acceptance Criteria

The exercise is complete when:

- Spring Boot activates the production profile from the environment with an **explicit, overridable** sampling rate, and the application includes the appropriate tracing bridge, exporter, and registry.
- You can verify traces for sampled executions and **distinguish** unsampled traces from data dropped by the exporter/collector.
- Essential metrics for application modules, events, latency, and backlogs continue recording as designed even though production does not retain every trace.
- Context propagation works across supported async flows; events retried after restarts remain traceable via durable business identifiers.
- Management endpoints and telemetry data have enforced access controls, sensitive data redaction, and cost caps.
- A data-driven process exists for adjusting sampling up/down along with rollback to the prior rate when needed.

### References

1. [Spring Boot Reference — Profiles](https://docs.spring.io/spring-boot/reference/features/profiles.html): activating profiles and environment-specific configuration files.
2. [Spring Boot Reference — Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html): `management.tracing.sampling.probability`, Micrometer Tracing, and exporters.
3. [Spring Boot Reference — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): Micrometer, Actuator, and Prometheus.
4. [Spring Modulith Reference — Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): observability and application module interaction signals.
5. [Spring Modulith Reference — Application Events](https://docs.spring.io/spring-modulith/reference/events.html): asynchronous listeners and Event Publication Registry.
6. [Spring Framework Reference — Observability](https://docs.spring.io/spring-framework/reference/integration/observability.html): Observation, tracing context, and propagation notes.
7. [OpenTelemetry — Sampling](https://opentelemetry.io/docs/concepts/sampling/): sampling strategies and probability semantics.

> **Version note:** property/exporter examples focus on Spring Boot 3.x and compatible Jakarta/Micrometer libraries. For other Spring Boot or Spring Modulith branches, cross-check property names, starters, registry lifecycles, and current APIs against official documentation rather than extrapolating from older setups.
