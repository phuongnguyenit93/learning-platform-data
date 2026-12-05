# Keeping Metric and Span Names Consistent Across Environments

> **Chapter:** Environment Configuration  
> **Scope:** `SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY` — using Spring Modulith to describe and verify application module boundaries in a Spring Boot application; combining the module graph, Actuator, event metrics, distributed tracing, and context propagation to observe inter-module interactions at runtime.  
> **Lesson goal:** A single behavior in the `orders` module must emit the **same metric, observation, and span names** across `local`, `dev`, `staging`, and `prod`. Environment differences are represented via **tags/resource attributes**, never embedded into telemetry names.

Imagine a production dashboard tracking `OrderPlaced` events emitted by the `orders` module. If dev emits `dev.module.events.published` while production emits `prod.module.events.published`, each environment creates a separate metric series, forcing dashboards and alerts to be rewritten. If a span is named `orders.confirm-staging` in staging yet `orders.confirm-prod` in production, comparing traces across releases becomes harder as well. The better pattern is keeping meaningful business names constant and filtering with an `environment` label.

## 1. Distinguishing Three Types of Names Before Configuring

Micrometer Observation is the abstraction used to produce both **metrics** and **traces/spans**. An observation has a stable name for measurement tooling, an optional contextual name helping operators read traces, and key-value pairs. Spring Modulith adds module-boundary observations and event metrics.

| Component | Example | Desired Stability |
|---|---|---|
| **Observation name** | `business.order.confirm` | Keep identical across environments and releases when operation semantics stay unchanged |
| **Span name/contextual name** | `order.confirm` | Same operation should keep the same name; avoid appending pod, host, profile, or transaction IDs |
| **Raw Micrometer meter name** | `module.events.published` | Keep logical names consistent so queries/alerts remain reusable |
| **Exported series name** | E.g., `module_events_published_total` via Prometheus | Depends on registry/exporter rules; verify actual output |
| **Bounded-value tag** | `module.identifier=orders`, `environment=prod` | Stable keys; values follow a shared vocabulary with bounded cardinality |
| **Resource/service identity** | `service.name=shop-app`, `deployment.environment.name=prod` | Same application keeps `service.name`; only deployment environment varies |
| **Trace ID/span ID** | Generated at execution time | **Must change** per trace/span; never use in metric or span names |

Two easy points of confusion:

1. **Observation names and span names do not have to be identical.** Micrometer may use the observation name for meters and the contextual name for spans. When reading Tempo, Zipkin, or Jaeger, check what the exporter actually emits instead of guessing from Java class names.
2. **Meter names in Java differ from Prometheus representations.** Micrometer formats names to fit backends: dots in names or tags may normalize to underscores; counters typically gain a `_total` suffix. Keep a **pre- and post-export** name mapping table in your team's monitoring conventions.

Example naming policy:

```text
Same operation:
  observation.name     = business.order.confirm
  span/contextual name = order.confirm
  module.identifier    = orders

Dev environment:
  environment          = dev
  service.name         = shop-app

Prod environment:
  environment          = prod
  service.name         = shop-app
```

**Invariants to protect:** `business.order.confirm`, `order.confirm`, `orders`, and `shop-app` are logical identities. `environment` is allowed to vary.

## 2. Built-In Spring Modulith Metrics and Spans

In **Spring Modulith 2.2**, Micrometer-integrated module observability is enabled via `spring-modulith-starter-insight` or the corresponding observability dependency. Instrumentation observes entry into application module APIs, and the system records domain event publications.

### 2.1. Event Metrics

According to Spring Modulith 2.2 documentation, two default counter forms exist:

| Raw Meter | Meaning | Stability Implication |
|---|---|---|
| `module.events.published` | Aggregate count of domain event publications | Well suited for overview dashboards; group by module and event type tags |
| `module.events.published.${moduleIdentifier}.${simpleEventTypeName}` | Dedicated counter per module and event class name | Changing the **module identifier** or **event class name** changes this metric name |

The aggregate counter publishes important low-cardinality keys:

- `module.identifier`: technical ID of the application module.
- `module.name`: display name of the module.
- `module.event.type`: published event type.

Per-event counters carry `module.identifier` and `module.name`, and extra tags can be added via `ModulithEventMetricsCustomizer`. These are **framework-published names**; never append `.dev` or `.prod` suffixes when configuring dashboards.

Because per-event metrics embed `simpleEventTypeName` in their name, renaming `OrderPlaced` to `OrderCreated` creates **a brand-new metric name** even if payloads are equivalent. That constitutes a telemetry contract change to treat like an observability API change. For long-lived charts that survive refactors cleanly, prefer the aggregate counter with defined tags or a **custom business meter** with a fixed name.

### 2.2. Module Entry Spans

Spring Modulith 2.2 records attributes such as:

| Span Key | Explanation | Convention |
|---|---|---|
| `module.identifier` | ID of the invoked module | `orders`, `payments`, `inventory`; no environment suffix |
| `module.name` | Display name of the module | Semantically consistent; avoid marketing names that churn |
| `module.invocation-type` | Invocation kind (e.g., bean or event listener) | Keep framework-emitted values; do not embed in span names |
| `module.method` | Invoked module method | May change on Java refactoring; do not use as a long-term alert identity |

**Do not assume a rigid span name list across every Spring Modulith version.** Default contextual names are governed by `ModulithContext` and `ModulithObservationConvention`; library versions or custom conventions can differ. For a stable span contract, record the **actual names** emitted by your pinned build, define permitted changes, and test during upgrades.

### 2.3. Modulith Actuator and the Module Graph

The `/actuator/modulith` endpoint helps inspect module structure, identifiers, display names, and dependencies. When reading telemetry, correlate them:

```mermaid
flowchart LR
    A[Module graph / Actuator] --> B[Canonical Module ID]
    B --> C[Module entry spans]
    B --> D[Event counters]
    C --> E[Trace backend]
    D --> F[Metrics backend]
    E --> G[Dashboard / Alert]
    F --> G
    H[Environment resource / tag] --> E
    H --> F
```

The graph answers **which modules exist and depend on which**; metrics/spans answer **how often an interaction happened, how long it took, and whether it failed**. Having tags reference the exact same module ID bridges architectural docs and operational telemetry.

## 3. Locking Stable Module Identifiers Even When Packages Change

Spring Modulith can infer application modules from package structure. If an identifier is inferred and the package is later renamed during refactoring, the `module.identifier` tag and per-event metric names can shift accordingly. Once an identifier is referenced by dashboards/alerts, declare the ID explicitly and treat it as a **contract name**.

Example in `src/main/java/com/example/shop/orders/package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
    id = "orders",
    displayName = "Orders"
)
package com.example.shop.orders;
```

Similarly, set `id="payments"` and `id="inventory"` for the remaining application modules.

A good ID has these qualities:

- Represents a stable functional domain: `orders`, `payments`, `inventory`.
- Uses consistent vocabulary without `dev`, `staging`, or `prod`.
- Omits release versions, team names, hosts, or deployment regions unless inherent to the module definition.
- Changes only when module semantics truly change, paired with a migration plan for dashboards, alerts, the module graph, and event counters.

`displayName` is for presentation/documentation; `id` is the more reliable key for automation. If a module genuinely splits or merges, do not keep a misleading identifier solely to keep legacy charts pretty—define clear mappings and a transition window.

## 4. Defining Profile-Independent Custom Telemetry Naming

Not every business operation is automatically instrumented by Spring Modulith. You can add observations for key business actions such as order confirmation. **One fixed name per operation** is enough; environment, tenant, order ID, or request code are separated into metadata according to cardinality.

### 4.1. Illustrative Java Code

```java
package com.example.shop.orders;

import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import org.springframework.stereotype.Service;

@Service
public class OrderConfirmationFacade {

    private static final String OBSERVATION_NAME = "business.order.confirm";
    private static final String SPAN_NAME = "order.confirm";

    private final ObservationRegistry observations;
    private final OrderApplicationService orders;

    public OrderConfirmationFacade(
            ObservationRegistry observations,
            OrderApplicationService orders) {
        this.observations = observations;
        this.orders = orders;
    }

    public void confirm(String orderId) {
        Observation.createNotStarted(OBSERVATION_NAME, observations)
                .contextualName(SPAN_NAME)
                .lowCardinalityKeyValue("module.identifier", "orders")
                .lowCardinalityKeyValue("business.operation", "confirm")
                .observe(() -> orders.confirm(orderId));
    }
}

// Illustrative business API. Actual implementation is provided by the application.
interface OrderApplicationService {
    void confirm(String orderId);
}
```

Meaning:

- `business.order.confirm` is an application-owned observation name. It never reads `spring.profiles.active`, environment variables, or hostnames.
- `order.confirm` is a readable contextual name for traces.
- `module.identifier=orders` and `business.operation=confirm` are bounded-value metadata.
- `orderId` flows into business logic, **never** concatenated into observation/span names or low-cardinality tags.

Spring Modulith may also emit spans at module boundaries automatically. Add the business observation above only when measuring a **distinct meaningful business step**; avoid slapping redundant observations on every method and doubling span/timer counts.

When details are needed for debugging, a sensitivity-vetted ID may be placed in a **high-cardinality trace attribute** per system policy; never pass emails, account numbers, tokens, or order IDs directly into metric labels. High-cardinality attributes serve traces and are unsuitable as time-series labels.

### 4.2. Avoid Environment-Specific Name Construction

**Avoid:**

```java
String observationName =
        "business.order.confirm." + activeProfile;
String spanName =
        "order.confirm@" + System.getenv("HOSTNAME");
```

**Prefer:**

```java
String observationName = "business.order.confirm";
String spanName = "order.confirm";
// Environment is attached via common metric tag or tracing resource.
```

Likewise, never call `Counter.builder("orders.completed." + environment)` just to filter dashboards by environment. Keep one metric name with a bounded-value `environment` tag.

## 5. Identical Names in Config, Different Environment Values

Suppose `shop-app` has modules `orders`, `payments`, and `inventory`. A shared base configuration across deployments can look like this:

```yaml
# application.yml
spring:
  application:
    name: shop-app

management:
  endpoints:
    web:
      exposure:
        include: health,info,metrics,prometheus,modulith
  metrics:
    tags:
      application: ${spring.application.name}
      environment: ${DEPLOYMENT_ENV:local}
  tracing:
    sampling:
      probability: ${TRACING_SAMPLE_PROBABILITY:0.10}
```

This example applies to **Spring Boot releases supporting these properties**; verify against the reference docs matching your BOM on major upgrades. The `modulith` endpoint appears when Spring Modulith actuator support is active; `prometheus` requires the Prometheus registry on the classpath. Listing them under `include` alone does not install required dependencies or exporters.

Supply environment variables to the same configuration file:

| Deployment | `DEPLOYMENT_ENV` | `TRACING_SAMPLE_PROBABILITY` | `spring.application.name` | Observation/Span Names |
|---|---|---|---|---|
| Local machine | `local` | `1.0` | `shop-app` | Unchanged |
| Dev | `dev` | `0.5` | `shop-app` | Unchanged |
| Staging | `staging` | `0.25` | `shop-app` | Unchanged |
| Production | `prod` | `0.10` | `shop-app` | Unchanged |

Sampling values in this table are **illustrative only**. Choose trace sampling rates based on actual load and cost; never treat collected span counts as total transaction counts when environments use different sampling rates. Metric counters are the right tool for comparing event publish rates or error rates, provided metrics collection is not sampled alongside traces.

With OpenTelemetry tracing, also ensure the backend receives matching **resource attributes**, such as:

```text
service.name                 = shop-app
deployment.environment.name  = prod
```

These two keys follow OpenTelemetry semantic conventions. How they are populated depends on your chosen exporter/agent/collector, such as OpenTelemetry Collector resource config or `OTEL_RESOURCE_ATTRIBUTES` if supported by your runtime. **Common tags under `management.metrics.tags.*` do not automatically guarantee corresponding resource attributes are attached to all traces.** Always verify records directly in the trace backend.

### 5.1. Infrastructure Dependencies

Recent Spring Modulith lines provide `spring-modulith-starter-insight`, bundling Modulith Actuator and observability. Maven example (assuming versions are managed by a compatible BOM):

```xml
<!-- Spring Modulith Insight: module actuator + module observability -->
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-starter-insight</artifactId>
    <scope>runtime</scope>
</dependency>

<!-- Export metrics via Prometheus, if using Prometheus -->
<dependency>
    <groupId>io.micrometer</groupId>
    <artifactId>micrometer-registry-prometheus</artifactId>
    <scope>runtime</scope>
</dependency>
```

Starter Insight does not provision a complete trace destination by itself. Add the appropriate bridge/exporter matching your **Spring Boot, Micrometer Tracing, and backend** stack. On older Spring Modulith lines, observability artifact names may differ; consult your exact version's docs instead of mixing 2.x starters with 1.x dependencies.

**Security:** place `/actuator/metrics`, `/actuator/prometheus`, and `/actuator/modulith` on an internal management network or guard them with access policies. Never open these endpoints to the Internet just to make a dashboard work.

## 6. From Application Meter Names to Per-Environment Dashboards

Suppose both dev and production publish `OrderPlaced`. Semantically desired telemetry:

```text
Logical metric name: module.events.published

dev:
  module.identifier = orders
  module.event.type = OrderPlaced
  environment       = dev

prod:
  module.identifier = orders
  module.event.type = OrderPlaced
  environment       = prod
```

When exported to Prometheus, counter names and labels can be normalized. Before locking down queries, inspect the **actual time series** in `/actuator/prometheus` or the Prometheus UI. For instance, if exported as `module_events_published_total` with label `module_identifier`, you can write:

```promql
# Total event publish rate per module in production.
sum by (module_identifier) (
  rate(module_events_published_total{
    application="shop-app",
    environment="prod"
  }[5m])
)
```

This is a **PromQL sample after verifying exporter-generated names**, not a guarantee that every version/registry emits this exact identifier. `rate` suits counters; a raw monotonically increasing counter chart does not show per-second throughput directly.

To compare dev/staging/prod side-by-side without maintaining three queries with different metric names, keep the shared metric name and group by environment:

```promql
sum by (environment, module_identifier) (
  rate(module_events_published_total{
    application="shop-app"
  }[5m])
)
```

When comparing throughput and latency, keep different environment traffic loads in mind. Identical metric names allow shared queries, yet **do not** imply performance numbers across environments are directly comparable.

Spring Modulith's `module.events.published.orders.OrderPlaced` metric embeds the event type inside the **metric name**. That is why long-lived operational charts should prefer the labeled aggregate metric; renaming an event class starts a new series on the per-event metric.

## 7. Keeping Spans Consistent Across Async Events and Context Propagation

Span names solve **finding and grouping** operations. Stitching spans into a single cross-module trace also requires propagating trace/observation context across thread hops or message brokers.

```mermaid
sequenceDiagram
    participant API as HTTP/API
    participant O as orders module
    participant E as Event executor
    participant P as payments module
    API->>O: confirm order
    Note over O: observation: business.order.confirm
    O->>E: publish OrderPlaced
    E-->>P: on OrderPlaced
    Note over O,P: Preserve trace context across thread hop
    Note over P: module entry span: payments
```

**Common pitfall:** in dev, an event listener runs synchronously and traces connect `orders` to `payments`. In staging, the listener runs via `@Async` or a custom executor lacking context propagation. As a result, `payments` spans show up as an isolated trace even though the span name is unchanged. Here the fault lies in **context propagation**, not span naming.

When configuring an executor on Spring Boot/Spring Framework versions supporting `ContextPropagatingTaskDecorator`, attach the decorator directly to the executor the application actually uses:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.support.ContextPropagatingTaskDecorator;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration(proxyBeanMethods = false)
class ModuleExecutorConfiguration {

    @Bean
    ThreadPoolTaskExecutor moduleEventExecutor() {
        var executor = new ThreadPoolTaskExecutor();
        executor.setThreadNamePrefix("module-event-");
        executor.setCorePoolSize(4);
        executor.setTaskDecorator(new ContextPropagatingTaskDecorator());
        return executor;
    }
}
```

This is a **sample executor**; it only affects tasks actually submitted to that executor. For `@Async`, ensure the annotation selects this executor; for Reactor or Boot auto-configured executors, check the propagation properties supported by your Boot version. Spring Boot 4 offers opt-in `spring.task.execution.propagate-context` for auto-configured `AsyncTaskExecutor` beans, whereas other versions may require the decorator; never copy properties blindly across versions without checking.

In-JVM context propagation **does not** restore the original trace after restarts or database event retries; across message brokers, processes, or services, use header injection/extraction and appropriate trace-linking policies. Never use `trace.id` as a metric label either.

One extra note on consistency: sampling rates may differ across environments. Not seeing spans in production may stem from sampling or the exporter rather than the endpoint failing to run. Inspect metrics, logs, and the tracing pipeline together.

## 8. When Should You Customize `ModulithObservationConvention`?

Spring Modulith allows providing a `ModulithObservationConvention` bean to customize module observation naming and metadata. This extension point fits when an organization enforces strict telemetry naming rules across a suite of applications. However, modifying a convention changes a **system-wide observability contract**, not a production-only setting.

Rules when customizing:

1. Lock down observation names, contextual names, and tag schemas in a versioned document.
2. Run the **exact same implementation** in local, dev, staging, and production.
3. Preserve useful attributes like `module.identifier`, `module.name`, `module.invocation-type`, and `module.method` when used for tracing.
4. Never inject `spring.profiles.active` into observation or contextual names; put environment into resource attributes/tags.
5. Audit dashboards, SLOs, and alerts whenever changing a convention, because renaming telemetry is a monitoring schema change.

If framework defaults already meet your needs, **prefer keeping defaults** and pinning dependency versions. Writing a custom convention just to stuff environment names into spans is a design mistake.

## 9. Testing Naming Stability Before Deployment

A small unit test can verify that the same logic emits the **same meter name** when `environment` changes. Example using Micrometer Observation and `SimpleMeterRegistry` without starting a server:

```java
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import io.micrometer.core.instrument.observation.DefaultMeterObservationHandler;
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertNull;

class StableObservationNamingTest {

    @Test
    void sameMeterNameForDevAndProd() {
        assertMeterNaming("dev");
        assertMeterNaming("prod");
    }

    private void assertMeterNaming(String environment) {
        try (var meters = new SimpleMeterRegistry()) {
            meters.config().commonTags("environment", environment);

            var observations = ObservationRegistry.create();
            observations.observationConfig()
                    .observationHandler(
                            new DefaultMeterObservationHandler(meters));

            Observation.createNotStarted(
                    "business.order.confirm", observations)
                    .contextualName("order.confirm")
                    .lowCardinalityKeyValue("module.identifier", "orders")
                    .observe(() -> { /* simulated operation */ });

            assertNotNull(meters.find("business.order.confirm")
                    .tag("environment", environment)
                    .tag("module.identifier", "orders")
                    .timer());

            assertNull(meters.find(
                    "business.order.confirm." + environment).timer());
        }
    }
}
```

This test verifies the **naming of the application's custom observation**. It **does not** prove Spring Modulith emitted module entry spans, `module.events.published` was exported, the tracing exporter works, or two environments run the same versions; those require integration checks.

### 9.1. Step-by-Step Integration Verification

1. Pin Spring Boot, Spring Modulith, Micrometer, and exporter versions. Run the same version set across environments you plan to compare.
2. Execute the same scenario: call `orders`'s API, publish `OrderPlaced`, and let `payments`'s listener process it.
3. Query `/actuator/modulith` if enabled; match module IDs against the module graph/documentation.
4. Query `/actuator/metrics/module.events.published` after publishing the event. Confirm the meter appears with expected `module.identifier` and `module.event.type` tags.
5. If using Prometheus, check `/actuator/prometheus` to record exact translated series/label names.
6. If using tracing, inspect spans in the collector/backend; verify span names, `module.identifier`, parent/child hierarchy, and resource attributes.
7. Repeat the scenario in dev, staging, and prod. Compare the **set of names** (and tag keys), not trace IDs or request counts.

Example verification commands against **authorized endpoints**:

```bash
curl -s http://localhost:8080/actuator/modulith
curl -s http://localhost:8080/actuator/metrics/module.events.published
curl -s http://localhost:8080/actuator/prometheus | grep 'module_events_published'
```

`localhost:8080` is illustrative. Adjust host, management port, context path, and auth if your app differs. `/actuator/metrics/module.events.published` may return nothing until the application **actually publishes an event**.

### 9.2. Test Contract to Record

| Item | Expected Value | Allowed to Differ Across Environments? |
|---|---|---|
| `spring.application.name` | `shop-app` | No, for the same service |
| Order module ID | `orders` | No |
| Base event meter | `module.events.published` | No, given same convention/version |
| Custom observation name | `business.order.confirm` | No |
| Custom contextual span name | `order.confirm` | No |
| Tag keys | `module.identifier`, `environment` | No |
| `environment` tag | `dev`, `staging`, `prod` | Yes |
| OpenTelemetry environment resource | `deployment.environment.name` | Values may differ |
| Host/pod, instance, trace ID | Generated at runtime | Yes |
| Sampling, endpoint URLs, exporter credentials | Per infrastructure config | Yes; should not rename telemetry |

The set of names/tags across all three environments can be stored as a **telemetry schema** in a dedicated observability repo. When upgrading dependencies, diff schemas before/after, review intentional changes, and only then update Grafana dashboards and alerts.

## 10. Common Mistakes That Break Telemetry Consistency

| Symptom | Possible Cause | Remediation |
|---|---|---|
| Dev Grafana has charts while production is blank | Metric names include environment suffix or different exporter | Standardize meter names; inspect actual exported names/labels and exporter version |
| Same event splits `module.events.published.*` into two lines | Module ID or `simpleEventTypeName` changed | Reconcile module ID and event class name; prefer aggregate metric for long-term dashboards |
| `payments` span is missing from `orders` trace | Executor/async listener drops context | Check `ContextPropagatingTaskDecorator`, active executor, and message headers |
| Label cardinality spikes abruptly | Order ID, request ID, or arbitrary tenant put in metric tags | Keep low-cardinality tags with bounded values; move detail to traces/logs per policy |
| Production shows metrics rising yet zero spans | Low sampling, broken exporter, or tracing unsupported | Check `management.tracing.sampling.probability` and collector pipeline |
| `/actuator/prometheus` lacks `module_events_published_total` | Missing Prometheus registry, uninitialized meter, or different normalization | Check classpath, emit a test event, inspect full output instead of guessing names |
| `/actuator/modulith` does not appear | Missing Actuator/Modulith dependency or unexposed endpoint | Check Insight/Actuator starter, exposure config, and security |
| Dashboard groups wrong module after refactor | Inferred `module.identifier` changed with package | Declare `@ApplicationModule(id = "...")` and verify graph |
| Span names differ despite identical module ID | Different custom `ModulithObservationConvention` or version mismatch | Align convention/version and compare trace names before/after deployment |
| Event type has variants `OrderPlaced`/`orderplaced` | Inconsistent Java event types or normalization | Enforce schema and migration mapping rather than silently rewriting history |

## 11. Practice Scenario

**Context:** An e-commerce Modulith app has `orders`, `payments`, and `inventory`. Dev and staging show spans across all three modules; production shows partial traces, and dashboards now show both `module.events.published.orders.OrderPlaced` and `module.events.published.ordering.OrderPlaced` after a package rename.

**Exercises:**

1. Find why `orders` turned into `ordering` and set `@ApplicationModule(id = "orders")` if it remains the same business module.
2. Configure identical `spring.application.name`, observation name `business.order.confirm`, and contextual name `order.confirm` across all three environments.
3. Use `environment` as a metric tag and `deployment.environment.name` as a tracing resource attribute per your exporter.
4. Use the aggregate `module.events.published` counter to chart event publish rates by `module.identifier`, filterable by `environment`.
5. Verify the async listener propagates trace context across thread hops; re-run with appropriate sampling to inspect the trace chain.
6. Record a mapping table of raw meter names, actual Prometheus names, span names, and tag keys before and after.
7. Try refactoring the `OrderPlaced` class name; document the impact on per-event metrics and how to protect long-term dashboards.

**Pass criteria:** identical behavior emits **identical observation/span/meter names** and tag keys, while the module graph keeps the same identifier; environment values sit in the proper metadata layer; tests confirm parent/child traces across async boundaries; dashboards use a single query varying only the `environment` filter.

## 12. Rules to Remember and References

- **Names describe what happens; tags/resources describe where it happens.** Never name a span `order.confirm.prod` when `order.confirm` is the same operation everywhere.
- **Module identifier is both an architectural and observability contract.** Stability of `@ApplicationModule(id)` links the module graph, Actuator, span tags, and event metrics.
- **Distinguish raw meter names from post-export names.** Always inspect real exported output, since backends normalize dots, labels, and counter suffixes.
- **Context propagation is separate from span naming.** Right names do not guarantee connected traces, especially across async listeners, brokers, and retries.
- **Keep framework versions/conventions aligned when comparing environments.** On upgrades, treat the telemetry schema as part of compatibility testing.

Reference materials (always select the **exact running version**):

1. [Spring Modulith — Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): Insight starter, Actuator, module entry spans, `module.events.published`, customizers, and `ModulithObservationConvention`.
2. [Spring Modulith — Fundamentals](https://docs.spring.io/spring-modulith/reference/fundamentals.html): application module boundaries and identifiers.
3. [Spring Modulith — `@ApplicationModule` API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/ApplicationModule.html): `id`, `displayName`, `allowedDependencies`.
4. [Spring Boot — Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html): Micrometer Observation, sampling, and context propagation.
5. [Spring Framework — Observability Support](https://docs.spring.io/spring-framework/reference/integration/observability.html): observation names, low/high-cardinality key values, and conventions.
6. [Micrometer — Observation Introduction](https://docs.micrometer.io/micrometer/reference/observation/introduction.html): observation lifecycle, contextual names, and key-values.
7. [OpenTelemetry Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/resource/deployment-environment/): distinguishing environment metadata from service/operation identity.
