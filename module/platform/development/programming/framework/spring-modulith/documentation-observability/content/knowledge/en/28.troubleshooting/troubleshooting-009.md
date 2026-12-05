# Backend Receives Telemetry but Dashboard Displays Nothing

A Spring Boot application structured with Spring Modulith can emit metrics and traces normally, and OpenTelemetry Collector logs can show received data, yet the dashboard still displays **No data**. This is common when an observability stack spans multiple layers: JVM instrumentation, exporter, collector, storage backend, query API, data source, and dashboard. One layer **receiving** telemetry does not guarantee downstream layers **store, query, and render** it properly.

This lesson belongs to the **Troubleshooting** chapter of **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY**. It focuses on observing interactions among application modules in Spring Boot using the module graph, Actuator, event metrics, tracing, and context propagation. The goal is to gather evidence showing where telemetry stops, especially when Spring Modulith's architectural model is sound yet a module's chart or trace does not appear.

Service names, labels, metrics, addresses, and log snippets in this lesson are **illustrative examples**, not a real production system. Post-export metric and label names vary by Spring Modulith, Micrometer, OpenTelemetry, exporter, and backend versions; always inspect actual values in your system.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Distinguish collector/backend ingestion of telemetry from persisted storage and dashboard queryability.
2. Break the metrics and traces pipelines into independently verifiable steps.
3. Verify the exact data source, tenant, service name, module identifier, time range, metric name, and panel query.
4. Explain the differences among module graph/Actuator, event publication metrics, and cross-module call traces.
5. Diagnose missing traces caused by sampling, missing instrumentation, context propagation changes, or exporters.
6. Reproduce a dashboard **No data** incident, fix the root cause, and record end-to-end verification evidence.
7. Establish regression checks to catch telemetry drift early after version upgrades or deployment config changes.

## 2. Telemetry Flow Model: Where Does Data Appear?

A typical deployment includes:

```mermaid
flowchart LR
    A["Spring Boot + Spring Modulith<br/>module API / event listener"] --> B["Micrometer<br/>MeterRegistry / Tracer"]
    B --> C["Exporter or scrape endpoint"]
    C --> D["OpenTelemetry Collector<br/>receiver / processors"]
    D --> E["Storage backend<br/>metrics or traces"]
    E --> F["Query API / tenant"]
    F --> G["Dashboard data source"]
    G --> H["Panel, variables,<br/>time range, transforms"]
```

**Paths are not necessarily identical:**

- **Metrics** are commonly scraped by Prometheus via `/actuator/prometheus`, or pushed via OTLP/remote write depending on configuration. Spring Modulith event metrics must ultimately land in a queryable metrics store.
- **Traces** are usually sent to a collector/trace backend via an exporter (such as OTLP). Traces require spans to be recorded, sampled, forwarded, and indexed by trace ID or attributes.
- **Module info** from `ApplicationModules` and `/actuator/modulith` describes the architectural model. It is **not** a time series or a stored trace; seeing a module in Actuator does not mean a panel exists for that module.
- **Dashboards** like Grafana can use separate data sources: Prometheus for metrics, Tempo/Jaeger or equivalent for traces. Selecting the right data source is a prerequisite.

### 2.1. Distinguish Three Levels of "Received"

| Evidence | What Can Be Concluded | What Cannot Yet Be Concluded |
|---|---|---|
| App increments internal counter | Instrumentation was invoked | Exporter, backend, or dashboard works |
| `/actuator/prometheus` has sample | Registry exposed the sample on that JVM | Prometheus scraped/stored the sample |
| Collector receiver gets OTLP batch | Data reached the receiver | Processors/exporters kept it and backend indexed it |
| Collector exporter logs send success | Target backend acknowledged delivery at protocol level | Data is immediately queryable under tenant |
| Backend ingest API returns success | Request accepted under API contract | All samples/spans are stored with expected retention and labels |
| Query API returns actual series/trace | Data is queryable under current scope and permissions | Dashboard panel uses the same data source, tenant, and filters |
| Panel renders | Entire path serving this panel works | Every other module/event is fully observed |

Therefore, when hearing "the backend received telemetry", ask **what exact evidence exists**: collector receiver logs, ingest HTTP 2xx responses, exporter batch counts, or a non-empty query result? Each piece of evidence points to a different layer.

## 3. Three Question Groups to Narrow Scope

Before editing configuration or queries, answer:

**Which data is missing?**

- Do all panels show No data, or only one module's panel?
- Are only metrics missing, or traces too?
- Is it one service, one environment, one instance, or the whole system?
- Is the panel empty while Explore shows data, or is even the raw query empty?

**When was data expected?**

- Did the service receive real requests/events in that window?
- Are trace sampling, data delay, scrape interval, aggregation window, retention, or downsampling policies involved?
- Are machine clocks and dashboard time filters aligned?

**Who/which path is querying?**

- Do Dashboard and Explore use the exact same data source?
- Are the right organization, tenant, project, namespace, and credentials selected?
- Are variables, label selectors, or panel transformations filtering out the data?

Record application version, commit/image digest, environment, UTC time range, service name, module identifier, panel name, and raw query. When comparing environments, share only permitted metadata; never send tokens, passwords, or sensitive payloads.

## 4. Prepare a Comparable Set of Evidence

Suppose we observe an e-commerce application:

```text
spring.application.name = shop-api

com.acme.shop
├── orders/           # handles order placement requests
├── inventory/        # handles inventory
└── notifications/    # reacts to order events
```

Operators report that the backend receives spans or event metrics, yet the "Orders – published events" panel shows no values. Key items to establish:

| Data | Illustrative Value | Verification Source |
|---|---|---|
| Running service | `shop-api` | Runtime config and backend resource attributes |
| Target module | `orders` | `ApplicationModules` / Actuator / live metadata |
| Telemetry type | Event counter or module interaction span | Instrumenters and backend data |
| Environment | `staging` | Resource attributes, deployment metadata |
| Check window | 10:00–10:15 UTC | Test logs, dashboard, and backend query |
| Tenant/organization | `team-apps` | Data source settings and query permissions |
| Panel | `Orders – events` | Dashboard JSON / query Inspector |
| Data source | Metrics backend for the right tenant | Data source settings and Explore |
| Business milestone | A test order placed at 10:07 UTC | Application log / correlation ID, sensitive data redacted |

**Do not guess label names:** a trace attribute might be `service.name`, whereas in Prometheus-style metrics systems label names must follow Prometheus rules and may become `service_name`. Names like `module.identifier` or `module_identifier` are also only examples; read actual labels from the backend.

## 5. Check at the Source: Is the App Actually Generating Telemetry?

### 5.1. Confirm the Spring Modulith Model

Run the architecture test within the project's test suite:

```java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void modulesAreWellDefined() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

This test catches bad package boundaries, cyclic dependencies, and module API violations. It **does not prove** a request was instrumented or the backend received telemetry.

In an environment with Modulith Actuator enabled and internal access permitted, check:

```bash
curl --fail --silent \
  http://127.0.0.1:8080/actuator/modulith
```

The output confirms modules such as `orders` and `inventory` are recognized by the framework at runtime. If the endpoint is absent, check the Spring Modulith Actuator dependency, exposure config, and access permissions; do not immediately assume the module model is empty.

**Diagnostic meaning:** if `orders` is not recognized by Spring Modulith, metadata/instrumentation for that boundary may differ from expectations. If the module is present, still check every pipeline step below.

### 5.2. Inspect Metrics Right Inside the JVM

In Spring Boot, use Micrometer `MeterRegistry` and Spring Boot Actuator to verify meters exist. Example configuration for a **secured test environment**:

```yaml
spring:
  application:
    name: shop-api

management:
  endpoints:
    web:
      exposure:
        include: health,info,metrics,prometheus,modulith
  tracing:
    sampling:
      probability: 1.0
```

Prerequisites:

- `/actuator/metrics` requires Spring Boot Actuator and a corresponding registry/instrumenter.
- `/actuator/prometheus` only exists when a compatible Prometheus registry dependency is present and exposed.
- `/actuator/modulith` requires Spring Modulith Actuator support.
- 100% sampling here is only for brief testing; production needs appropriate sampling, cost, and storage policies.
- Restrict endpoint exposure, especially in production environments.

Inspect currently registered meters:

```bash
curl --fail --silent \
  http://127.0.0.1:8080/actuator/metrics

curl --fail --silent \
  http://127.0.0.1:8080/actuator/prometheus
```

To avoid depending on version-specific Spring Modulith event metric names, create a **temporary lab-only probe metric**:

```java
package com.acme.shop.observability;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.stereotype.Component;

@Component
public class TelemetryProbe {

    private final Counter probe;

    public TelemetryProbe(MeterRegistry registry) {
        this.probe = Counter.builder("demo.telemetry.probe")
                .description("Lab-only telemetry probe")
                .tag("module", "orders")
                .register(registry);
    }

    public void mark() {
        probe.increment();
    }
}
```

Invoke `mark()` in an integration test or a controlled internal test path, then read the metrics endpoint. With the Prometheus registry, exported names go through normalization (for example, a counter can become `demo_telemetry_probe_total`); **inspect the actual scrape output** to learn the exact name rather than writing queries by guessing.

A probe metric confirms the basic metrics pipeline; it **does not prove** Spring Modulith event instrumentation is properly registered. Once the probe succeeds, return to checking the real event meter name.

### 5.3. Distinguish Event Publication from Event Handling

Example event exposed by the `orders` module's API:

```java
// File: com/acme/shop/orders/OrderPlaced.java
package com.acme.shop.orders;

import java.util.UUID;

public record OrderPlaced(UUID orderId) {}
```

```java
// File: com/acme/shop/orders/internal/OrderService.java
package com.acme.shop.orders.internal;

import com.acme.shop.orders.OrderPlaced;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
public class OrderService {

    private final ApplicationEventPublisher publisher;

    public OrderService(ApplicationEventPublisher publisher) {
        this.publisher = publisher;
    }

    public UUID placeOrder() {
        UUID id = UUID.randomUUID();
        // Illustrative example only. Production must persist the order and
        // define transaction boundaries before publishing the event.
        publisher.publishEvent(new OrderPlaced(id));
        return id;
    }
}
```

If `notifications`'s event listener was not initialized or failed during processing, **publish counts can still increment** while no "notification handled" signal exists. Never infer listener success from a publish counter. To verify handling, combine event completion/failure metrics, business outcomes, and logs/traces carrying the request ID.

When events are processed after a transaction using async listeners or Spring Modulith's event publication registry, distinguish publish, dispatch, completion, and retry times. This distinction explains why a "published events" dashboard has data while a "processed events" panel is empty.

## 6. Metrics: Trace the Sample to the Backend Query

### 6.1. Pull vs. Push Models

Two common models:

```mermaid
flowchart LR
    subgraph Pull["Pull / scrape"]
        A["/actuator/prometheus"] --> B["Prometheus scrape"]
        B --> C["TSDB"]
    end
    subgraph Push["Push / OTLP"]
        D["Micrometer/OTel exporter"] --> E["Collector"]
        E --> F["Metrics backend"]
    end
    C --> G["Dashboard metrics query"]
    F --> G
```

With **scrape**, `/actuator/prometheus` returning samples does not prove Prometheus scraped the job. Check scrape targets, HTTP responses, series counts, scrape interval, and `job`/`instance` labels.

With **OTLP push**, the collector receiver accepting requests does not prove post-processor pipelines delivered data to the metrics backend. Check internal collector telemetry (received/sent/dropped/errors) for your collector version, processor config, batching, retries, exporter, and destination responses.

When a system uses both models, avoid confusing which TSDB a panel queries. A counter exported over OTLP may not exist in a Prometheus instance that only scrapes `/actuator/prometheus` on other services.

### 6.2. Test Raw Queries Before Editing Panels

When using a Prometheus-compatible backend, start with a series name **actually observed in the backend**. For example, if the probe is stored as `demo_telemetry_probe_total`:

```promql
demo_telemetry_probe_total
```

Then inspect unfiltered and filter one dimension at a time:

```promql
sum by (job, instance) (demo_telemetry_probe_total)
```

If the dataset actually carries a `module` label, try:

```promql
sum by (module) (demo_telemetry_probe_total)
```

Only add service/environment/module selectors after seeing the raw series. Never assume every exporter attaches `service`, `environment`, or `module`; label names must come from actual backend output.

For monotonically increasing counters, usually use `rate()` or `increase()` instead of reading cumulative totals as rates:

```promql
rate(demo_telemetry_probe_total[5m])
```

```promql
increase(demo_telemetry_probe_total[15m])
```

If only **one sample** exists inside the rate window, a rate query can return empty. Account for the scrape interval and at least two eligible data points. For sparse events, try a longer window and use an instant/raw query to confirm the series exists. Never generate fake production traffic just to "fill in" charts.

### 6.3. Names and Labels May Change After Export

A dot-separated Micrometer logical meter name may export to Prometheus with underscores and instrument-specific suffixes. For Spring Modulith event metrics, some versions emit per-module/event-type meters or specialized tags. Check the **JVM meter name**, **backend name**, and **panel selector**, because they do not match by default.

| Source | Illustrative Example | What to Verify |
|---|---|---|
| Logical meter | `module.events.published` | Does the meter exist and increment on event publish? |
| Prometheus metric name | `module_events_published_total` | Is this the exact name in the current backend? |
| Module attribute label | `module_identifier="orders"` | Does the exporter produce this label, or another name? |
| Producer source label | `job="shop-api"` | Is the scrape job right, or is service only a resource attribute? |
| Environment | `deployment_environment="staging"` | Does the data actually carry this label? |

Rows in this table are **possible shapes**, not schema guarantees for any single Spring Modulith version. When troubleshooting, fetch an actual sample from the backend and copy the exact label names into the query, changing one selector at a time.

### 6.4. Temporality, Histograms, and Resolution

When exporting metrics over OTLP or converting between registries, watch for:

- Whether counters use **cumulative** or **delta temporality** and whether the backend interprets it properly.
- Whether timer/latency units (seconds, milliseconds) align across instrumenter, exporter, and panel.
- Whether histogram buckets, quantiles, and aggregations exist under the active configuration.
- Whether scrape interval, remote-write delay, query range step, min interval, and retention make data too sparse.
- Whether drop/filter/attribute-transform processors rename labels or strip metrics used by the dashboard.

If raw queries return samples while a histogram or percentile calculation yields nothing, the fault likely lies in **metric type and formula** rather than unreceived data.

## 7. Traces: Spans Exist in Backend Yet Cannot Be Found

A trace is not a metric time series. Trace backends are typically searched by **trace ID**, **service/resource attributes**, **span name**, and time range. The investigation procedure differs from PromQL.

### 7.1. Grab a Specific Trace ID

During a test request with working trace and log correlation, capture a trace ID from authorized logs or response/tracing UI. Look it up **directly by trace ID** in the right tenant's backend. If found, determine:

1. Which `service.name` and environment does the trace belong to?
2. Do span start/end timestamps fall inside the dashboard's filter window?
3. Are there spans representing Spring Modulith module interactions, or only HTTP/server/database spans?
4. What are the actual span names and module attributes?
5. Are there errors, statuses, or custom attributes causing the dashboard to exclude the trace?

If searching by trace ID finds the trace while the service table or panel does not, check **indexing/queries/filters/variables** and time range. If not even the trace ID is found, investigate sampling, exporter, tenant, retention, and indexing first.

### 7.2. Differences Between Resource and Span Attributes

In OpenTelemetry, `service.name` is typically a **resource attribute**. Attributes describing the application module may live on **span attributes**, depending on Spring Modulith instrumentation and the exporter. Trace backends may allow filtering on both, though query syntax and indexing differ.

Descriptive example (not standard query syntax for every backend):

```text
Resource:
  service.name = shop-api
  deployment.environment = staging

Span:
  module.identifier = orders
  module.invocation-type = bean
```

If a panel filters `service="orders"` assuming each Spring Modulith module is a microservice, it can always return No data. Modules running **inside the same application process** share `service.name=shop-api`; module identifier is a separate dimension. Inspect live metadata and query using the exact fields supported by your backend.

### 7.3. Sampling and Traces Missing Spans

- **Head sampling:** requests may be dropped before spans are exported. Missing a trace for one single request does not prove the exporter is broken.
- **Tail sampling:** the collector/backend may decide to keep or drop a trace after collection; receivers can log accepted spans yet never persist the trace.
- **Partial trace:** some spans reach the backend while child module or listener spans do not. Check instrumentation and context propagation.
- **Retention/indexing delay:** the trace was ingested, yet already expired or is not yet visible in search indices.

In controlled labs, raise sampling to diagnose. Do not leave production at 100% sampling long-term without evaluating cost, storage, and sensitive data exposure.

## 8. Context Propagation and Async Event Listeners

Spring Modulith helps observe cross-module interactions when appropriately instrumented, yet if an event listener runs on another thread, the originating request's trace context may not follow unless the executor is configured to propagate context.

```mermaid
sequenceDiagram
    participant Client as API Client
    participant Orders as orders
    participant Exec as Async Executor
    participant Events as notifications
    participant Trace as Trace Backend

    Client->>Orders: placeOrder()
    Orders->>Trace: request/module span
    Orders->>Exec: dispatch OrderPlaced
    Exec->>Events: @Async event listener
    Events->>Trace: module/listener span
    Note over Trace: May split trace if context is lost
```

### 8.1. Interpreting Backend Symptoms

| Result | Likely Cause |
|---|---|
| API request trace exists, listener span missing | Listener never ran, uninstrumented, span dropped, or missing exporter |
| Listener has a span, different trace ID | Context not propagated, or async event intentionally starts a new trace |
| Listener shares trace ID, missing proper parent | Propagation mechanism or span relationship misconfigured |
| Neither API nor listener has traces | Sampling, instrumentation, exporter, tenant, or query |
| Publish metric has data, listener span missing | Publish does not equal listener execution; check bean/transaction/async |

Spring Framework supports `ContextPropagatingTaskDecorator` on compatible releases. Example executor for an async listener in a **compatible environment**:

```java
package com.acme.shop.config;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.support.ContextPropagatingTaskDecorator;
import org.springframework.scheduling.annotation.EnableAsync;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
@EnableAsync
class AsyncConfig {

    @Bean("moduleEventsExecutor")
    ThreadPoolTaskExecutor moduleEventsExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(2);
        executor.setMaxPoolSize(8);
        executor.setQueueCapacity(100);
        executor.setTaskDecorator(new ContextPropagatingTaskDecorator());
        executor.setThreadNamePrefix("module-event-");
        executor.initialize();
        return executor;
    }
}
```

For listeners to use this executor, the app must specify `@Async("moduleEventsExecutor")` or wire the corresponding event dispatch mechanism. This snippet **only defines an executor**; it does not automatically make all listeners async, nor replace adding Micrometer Context Propagation/Tracing and exporters. With Spring Modulith's event publication registry or `@ApplicationModuleListener`, verify the exact execution mechanism of your running release.

Do not alter context propagation when evidence shows a panel simply filters the wrong data source. First prove the listener ran and traces arrived at the backend.

## 9. Backend Has Data, Panel Shows No Data: Inspect Dashboard Outside-In

Once the Query API or Explore view displays real samples/spans, most remaining work lies in the query and presentation layers.

### 9.1. Check Data Source and Tenant

A dashboard may point to the wrong data source:

- A metrics panel uses the staging data source while the service sends metrics to production.
- A trace panel queries a metrics backend instead of a trace backend, or selects the wrong cluster.
- Data source UI names match, yet UIDs or credentials differ.
- The data source targets a different organization/project/tenant than where the backend ingested data.
- The operator's query and the dashboard query run under different tokens/permissions.

**Minimal test:** open Explore (or the corresponding Query API) **using the exact data source and query identity of the dashboard**. If Explore uses different settings than the panel, a successful Explore query is inconclusive.

### 9.2. Check Time Range and Timezone

Typical causes:

- The dashboard selects the last 5 minutes while the event occurred 30 minutes ago.
- The panel has a **relative time override** ignoring the dashboard-wide range.
- Clock skew or wrong telemetry timestamps (e.g., future timestamps, millisecond/second confusion).
- Browser timezone vs. UTC causes confusion when matching logs, even with identical underlying timestamps.
- Backend ingestion lag, or data dropped due to retention/late arrival.

Use an **absolute** time window covering the known event publication or trace. If results appear, inspect time filters, step intervals, and late-arrival policies.

### 9.3. Check Variables and Label Selectors

A Prometheus-style panel might inadvertently filter:

```promql
sum(
  rate(
    module_events_published_total{
      service="orders",
      environment="prod"
    }[5m]
  )
)
```

This is an **illustrative query** that only returns data if this metric and these labels actually exist. If the backend holds a sample like:

```text
metric: module_events_published_total
labels:
  job="shop-api"
  module_identifier="orders"
  deployment_environment="staging"
```

then the panel fails to match because:

1. `service` is not an actual label in the example.
2. `environment=prod` does not match `deployment_environment=staging`.
3. `orders` is the **module**, not the service name.

Start over from a raw query and add one filter at a time. Fixed example **strictly for the illustrative sample above**:

```promql
sum by (module_identifier) (
  rate(
    module_events_published_total{
      job="shop-api",
      deployment_environment="staging",
      module_identifier="orders"
    }[5m]
  )
)
```

When using dashboard variables, inspect the exact expanded values of `$service`, `$module`, and `$env`. Multi-value variables typically require regex matching `=~` instead of `=`, chosen according to your data source's syntax and semantics.

**Note:** metric and label names in these snippets solely illustrate mismatch relationships. Never treat them as default configuration across all Spring Modulith systems.

### 9.4. Check Panel Transformations and Aggregations

Even when the query returns data, a panel can still be blank because:

- Transformations drop all fields or apply post-query filters.
- Wrong field name selected after `sum by(...)` changed the label set.
- Legend template references a nonexistent label.
- Panel is configured for histogram/heatmap while actual data is a counter or gauge.
- Panel relies on thresholds, null-value handling, or an expression referencing another failing query.
- Range step/min interval or `rate()` window mismatches scrape interval.
- Queries return data, yet a label join between two queries finds no matching pairs.

Use Query Inspector (or equivalent) to view the **request, response/raw series, and panel errors**. Temporarily remove transformations, test a minimal query, then re-add components one by one. There is no need to touch the exporter once the backend returns right samples for the raw query.

## 10. Simulated Case: Counter Stored, Dashboard Filters Wrong Labels

### 10.1. Symptom

During a release:

- `shop-api` runs Spring Boot and Spring Modulith.
- `/actuator/modulith` shows module `orders`.
- Collector reports ingested data, and the metrics backend shows fresh samples in Explore.
- Panel `Orders published events` still shows No data.
- A developer updated dashboard labels after upgrading the exporter.

Suppose the backend holds this exact illustrative sample:

```text
module_events_published_total{
  job="shop-api",
  module_identifier="orders",
  deployment_environment="staging"
} 42
```

Meanwhile, the panel queries:

```promql
module_events_published_total{
  service="orders",
  environment="staging"
}
```

### 10.2. Root-Cause Investigation Flow

| Action | Observation | Conclusion |
|---|---|---|
| Query by metric name without filters | Series exists | Backend and Query API return data |
| Add `service="orders"` | No data | Selector does not match actual labels |
| Inspect sample in Explore | Has `job="shop-api"`, `module_identifier="orders"` | Panel confused module with service |
| Add `environment="staging"` | No data | Environment label name differs |
| Replace selectors with actual labels | Series exists | Bug is in dashboard query/variables |
| Re-open panel after updating query | Chart renders in same time range | Confirms root cause is fixed |

**Root cause:** the dashboard used an outdated label schema and treated the module identifier as a service name. Data was stored normally; the query filtered out all series.

**Fix:** update queries and dashboard variables to match backend-verified labels, and re-verify data source and time range. Document the approved metric/label schema so CI or upgrade checklists verify it on exporter updates, rather than hardcoding one ad-hoc probe into a permanent rule.

### 10.3. Post-Fix Verification

1. Run a raw query returning real samples in Explore under the right data source/tenant.
2. Run the panel query over the same time range and capture a non-empty result.
3. Verify the dashboard panel renders and all needed variables hold valid values.
4. Correlate one controlled event publication with a backend counter increase (accounting for scrape lag and aggregation).
5. Verify a cross-module trace if the screen also covers tracing; appearing metrics do not prove tracing works.

## 11. Evidence-Based Incident Triage Playbook

```mermaid
flowchart TD
    A["Dashboard No data"] --> B{"Raw query in right<br/>tenant returns data?"}
    B -- "Yes" --> C["Check data source/panel:<br/>time range, labels, variables,<br/>transforms, query expression"]
    B -- "No" --> D{"Backend ingest proves<br/>data stored/queryable?"}
    D -- "Unclear" --> E["Check collector processors,<br/>exporter, backend indexing,<br/>retention, and query permissions"]
    D -- "No" --> F{"App produces sample/span?"}
    F -- "No" --> G["Check instrumentation,<br/>real events, profile, beans,<br/>sampling, module detection"]
    F -- "Yes" --> H["Check scrape/push,<br/>network, tenant, drop/filter"]
    D -- "Yes but not queryable" --> E
    C --> I["Fix one hypothesis<br/>and verify end to end"]
    E --> I
    G --> I
    H --> I
```

Quick diagnostic table:

| Symptom | High Probability | Next Verification Step |
|---|---|---|
| `/actuator/prometheus` has sample, backend lacks it | Scrape target, service discovery, registry/export | Check target and unfiltered backend query |
| Collector receives OTLP, backend cannot find it | Processor drop, exporter retry/error, tenant, storage/index | Check pipeline counters and backend query API |
| Backend query works, panel empty | Time range, data source, selectors, variables, transforms | Copy query into Explore on same data source |
| Only `orders` panel empty | Module/service labels, no recent events | Query all raw series, compare labels |
| Publish metric exists, processing metric missing | Listener didn't run, different meter, bean condition | Check business outcome/beans/transactions |
| HTTP traces exist, module spans missing | Instrumentation/range/sampling or API boundary | Check runtime module model and span attributes |
| Listener trace has different trace ID | Context propagation or async dispatch | Check executor and context transfer mechanism |
| Trace ID exists, service search misses it | Resource mapping, index/filter, time | Query directly by ID and inspect resource attrs |
| Rate panel empty despite counter values | Too few samples in rate window | Widen test window, compare scrape interval |
| One team sees data, another does not | Tenant/org, permissions, dashboard data source | Compare query identities and permission policies |

## 12. Distinguish Telemetry Bugs from Spring Modulith Business Bugs

Spring Modulith models application modules and provides architecture verification tools. When incidents occur, distinguish:

1. **Module absent from model:** check root application package, module detection, `@ApplicationModule`, and runtime dependencies.
2. **Module in model, zero interactions:** perhaps no request/event triggered its API yet; verify with a controlled business flow.
3. **Module interacts, not instrumented:** check observability dependencies, instrumented classes/beans, and proxy/AOP limits.
4. **Spans/meters exist in JVM, never reach backend:** check scrape/exporter/collector and potential drops/sampling.
5. **Data reached backend, dashboard hides it:** check query/UI layers as in Sections 9 and 10.

**Module graph ≠ runtime call graph.** Diagrams from `Documenter` show static dependencies and boundaries; traces show calls that actually executed. An edge on the module graph does not guarantee a corresponding span always exists.

Example generating docs from source in a test:

```java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.docs.Documenter;

class ModuleDocumentationTests {

    @Test
    void generateDocsFromCurrentCode() {
        ApplicationModules modules =
                ApplicationModules.of(ShopApplication.class);

        modules.verify();

        new Documenter(modules)
                .writeModulesAsPlantUml()
                .writeIndividualModulesAsPlantUml()
                .writeModuleCanvases();
    }
}
```

If a module name/ID changes during refactoring, a dashboard hardcoding the old label can show No data even while instrumentation works. When changing packages or module detection settings, compare diagram/Actuator artifacts alongside telemetry schemas and dashboard variables.

## 13. Handling Version- or Config-Related Incidents

A Spring Boot, Spring Modulith, Micrometer, or exporter upgrade can alter meter names, tag sets, trace resource attributes, or auto-configuration behavior. Instead of guessing dashboard edits, build a systematic comparison:

| Component | Before Upgrade | After Upgrade | What to Verify |
|---|---|---|---|
| Module identifiers | Baseline from `ApplicationModules` | New release model | Did IDs or boundaries change? |
| Meter names/types | Populated meter list | Current list | Did counter/histogram/timer schemas change? |
| Metric label keys | Approved label key snapshot | Current backend query | Which labels were renamed or dropped? |
| Trace resource attributes | `service.name`, environment | New resource data | Still consistent? |
| Span attributes | Module name, invocation type | New spans | Is query selecting the right fields? |
| Collector pipeline | Receiver/processor/exporter | Target config | Did filters/transforms/tenants change? |
| Dashboard data sources | UID, type, tenant | Post-deploy config | Still querying the right target? |
| Sampling/retention | Old policy | New policy | Reduced trace findability? |

Sensitive data such as tokens, passwords, private endpoints, or customer IDs must never enter comparison snapshots. Record verified key names and configuration states instead.

### 13.1. Illustrative Config and Observation Snippet

In a test environment, Spring Boot can expose internal metrics endpoints:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,metrics,prometheus,modulith
  tracing:
    sampling:
      probability: 1.0
```

However, this config **does not automatically send OTLP traces**. It requires compatible tracing dependencies and exporter/collector settings, with endpoints/auth/certificates matching your version and environment. Likewise, adding `prometheus` to exposure does not substitute for adding the Prometheus registry and configuring scraping.

In deployments using OpenTelemetry Collector, processor changes can rename resource attributes or drop metric groups. During investigation, inspect the **receiver → processors → exporter** path and accepted/sent/dropped counts. Edit processors only after confirming root cause; filters may exist for valid security or cardinality limits.

## 14. Designing Telemetry Regression Tests

A sound test suite verifies multiple layers using names and label sets from the exact deployed version:

| Test | Action | Pass Criterion |
|---|---|---|
| Architecture model | Run `ApplicationModules.verify()` | Valid module boundaries |
| Modulith runtime metadata | Query internal Actuator if configured | Module list matches deployed version |
| Instrumentation smoke | Invoke probe meter or single use case | Meter/span created in app |
| Export/scrape | Check scrape target or collector exporter | No abnormal errors/drops for test signal |
| Metrics backend query | Query actual metric name, before and after filters | Series and matching timestamps appear |
| Trace ID query | Trigger traced request and look up by ID | Trace found in right tenant when sampled |
| Module trace | Call API between observed modules | Module span/attributes match instrumentation design |
| Dashboard query | Run real query/panel on right data source | Query returns data with valid range and variables |
| Dashboard rendering | Open panel with test case | Panel renders values, units, and legends properly |
| Async propagation | Publish event to async listener | Verify trace linkage per expected semantics |
| Error path | Trigger controlled error | Telemetry reflects error state without leaking sensitive data |

**Keep a "golden query" for each critical panel** as a reproducible check tied to approved metric/label names. When changing exporters or instrumentation versions, run schema and query tests before releasing updated dashboards.

With low-rate sampling in production, live checks must respect sampling policy. A test expecting "every single request always has a trace" can fail even when the system works properly. Use a test environment with adequate sampling for smoke tests, or evaluate results conditionally based on configuration.

## 15. Practical Incident Handling Workflow

Apply this sequence to any No data incident:

1. **Scope the issue:** identify panel/datasource/service/module/environment, UTC time window, and exact symptom (No data, query error, or hidden field).
2. **Capture ingestion evidence:** collector logs, exporter responses, or backend ingest; record which layer received data. Prefer evidence of backend queries returning samples/spans.
3. **Query backend directly:** drop optional filters; locate a real series or trace ID in the right tenant. If absent, investigate ingestion/indexing/retention.
4. **Check data source at app if backend is empty:** test meters/spans in the JVM, sampling config, module detection, and scrape/OTLP paths.
5. **If backend has data:** compare data source UID, time range, query text, template variables, label names, aggregations, and panel transformations.
6. **Test one hypothesis at a time:** fix only the selector or config proven wrong; avoid modifying multiple layers blindly.
7. **Verify with real signals:** record raw query output, panel screenshot if required by process, permitted request ID/trace ID, and business outcome.
8. **Close the prevention loop:** update metric/label contracts, golden queries, tests, and deployment docs. Assign clear owners for app, collector, backend, and dashboards.

### 15.1. Sample Incident Report

```text
Incident: Dashboard Orders Events displays No data
Application: shop-api / Spring Modulith
Observed module: orders
Signal: event publication counter
Ingest evidence: collector reported exporter success (insufficient)
Storage evidence: backend query returned series and timestamps
Time range: 10:00–10:15 UTC
Data source/tenant: metrics-staging / team-apps
Old panel query: service="orders", environment="staging"
Actual labels: job="shop-api",
               module_identifier="orders",
               deployment_environment="staging"
Root cause: wrong service/environment labels in selector
Fix: updated panel selectors to match current backend schema
Verification: raw query PASS, panel PASS, test event PASS
Prevention: golden query + label schema review on exporter upgrades
```

This is a **simulated** report. In real reports, attach commit/deployment image refs and redacted query evidence, never raw tokens or customer payloads.

## 16. Scenario Exercises

**Scenario A – metrics lost after switching collector.** JVM has meters, `/actuator/prometheus` has data, collector receives OTLP traces, yet Prometheus dashboards lack metrics. Determine whether the app exports metrics over OTLP or Prometheus scrape, verify each signal's storage target, and explain why "collector receives traces" does not prove metrics reached Prometheus.

**Scenario B – only child module traces vanish.** HTTP trace exists, `/actuator/modulith` detects the child module, yet async event listener spans are missing. Distinguish three hypotheses: listener did not run, instrumentation did not create a span, or context propagation broke. Propose tests for each hypothesis.

**Scenario C – dashboard intermittently empty.** Counter has samples 60 seconds apart while the panel uses `rate(metric[30s])`. Explain why a short range may lack two samples and propose testing with a window suited to the scrape interval.

**Scenario D – backend has trace ID, UI search by service fails.** Investigate `service.name` resource attribute, actual environment name, panel filters, query syntax, and permissions/tenant. Explain why you should not rename an application module to work around a label bug.

**Scenario E – production ingests data yet nobody can view it.** Multi-tenant system; exporter writes to tenant A while dashboard queries tenant B. Propose a controlled way to compare tenants/credentials without exposing tokens or secrets.

## 17. Pre-Closure Verification Checklist

- [ ] Distinguished collector batch receipt, backend ingest acceptance, and backend query results.
- [ ] Confirmed exact signal type: metrics, traces, or module metadata.
- [ ] Obtained evidence that Spring Modulith detects the module when observing module interactions.
- [ ] JVM instrumentation generates real meters/spans under a controlled business flow.
- [ ] Checked scrape/OTLP pipeline, filters/drops, exporter errors, and storage/retention.
- [ ] Direct backend query returns results in the right tenant and time range.
- [ ] Metric names, labels, and resource/span attributes come from live data, not guesswork.
- [ ] Dashboard uses the right data source, permissions, variables, queries, and transformations.
- [ ] Checked sampling and context propagation if issues involve tracing/async events.
- [ ] Captured post-fix evidence of query + panel + business behavior.
- [ ] Updated golden queries or schema/telemetry tests to prevent recurrence.
- [ ] Did not expose sensitive Actuator endpoints or log secrets/PII solely for debugging.

## References

- [Spring Modulith — Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): Actuator and observability for application modules.
- [Spring Modulith — Documenting Application Modules](https://docs.spring.io/spring-modulith/reference/documentation.html): module graph, module canvas, and documentation from code.
- [Spring Boot — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): Micrometer and metrics endpoints.
- [Spring Boot — Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html): Micrometer Tracing, sampling, and trace export configuration.
- [OpenTelemetry — Concepts](https://opentelemetry.io/docs/concepts/): telemetry signals, resource attributes, and trace/metric pipelines.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): selectors, time ranges, and metrics queries.

**Remember:** when the backend receives telemetry yet the dashboard displays nothing, determine **which layer the data reached and where it is filtered or dropped**. With Spring Modulith, checking module architecture, event metrics, and tracing provides three complementary sources of evidence. Start from a real sample or trace in the backend, query under the right tenant and time range, and only then audit panels, labels, aggregations, and context propagation.
